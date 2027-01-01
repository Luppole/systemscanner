#!/usr/bin/env python3
"""Shows what fills a folder or a disk. Run: python disk_scanner.py <path>"""
import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

import psutil
from rich import box
from rich.console import Console
from rich.markup import escape
from rich.table import Table
from rich.tree import Tree

from scanner import scan, size_text
from treemap import page


def find_partition(path):
    """The disk that holds `path`: the longest mount point that contains it."""
    path = os.path.realpath(path)
    best = None
    for part in psutil.disk_partitions(all=True):
        try:
            inside = os.path.commonpath([path, part.mountpoint]) == os.path.normpath(
                part.mountpoint)
        except ValueError:  # another drive on Windows
            continue
        if inside and (best is None or len(part.mountpoint) > len(best.mountpoint)):
            best = part
    return best


def bar(part, width, color=None):
    filled = round(part * width)
    if part > 0 and filled == 0:
        filled = 1
    color = color or ("red" if part > 0.85 else "yellow" if part > 0.6 else "green")
    return f"[{color}]{'█' * filled}[/][bright_black]{'░' * (width - filled)}[/]"


def table(title, *columns):
    made = Table(title=title, box=box.SIMPLE_HEAD, title_justify="left", title_style="bold",
                 header_style="bright_black")
    for name in columns:
        made.add_column(name, justify="right" if name in ("Size", "Files", "Share", "Wasted")
                        else "left", overflow="fold", no_wrap=name in ("Size", "Share"))
    return made


def show_disk(console, path):
    usage = shutil.disk_usage(path)
    part = find_partition(path)
    share = usage.used / usage.total if usage.total else 0
    where = f"{part.device} ({part.fstype}) on {part.mountpoint}" if part else "Disk"
    console.print(f"\n[bold]{escape(where)}[/]")
    console.print(f"{bar(share, 40)}  {share:.0%} used, {size_text(usage.free)} free "
                  f"of {size_text(usage.total)}\n")


def folder_tree(root, depth, top):
    def label(folder, total):
        part = folder.size / total if total else 0
        return (f"{bar(part, 12, 'cyan')} {size_text(folder.size):>9}  {part:>4.0%}  "
                f"[cyan]{escape(folder.name)}[/]")

    tree = Tree(f"[bold]{escape(root.path)}[/]  {size_text(root.size)} in {root.files:,} files")

    def add(branch, folder, level):
        for child in folder.folders[:top]:
            node = branch.add(label(child, root.size))
            if level < depth:
                add(node, child, level + 1)
        rest = folder.folders[top:]
        if rest:
            branch.add(f"[bright_black]{len(rest)} smaller folders, "
                       f"{size_text(sum(f.size for f in rest))}[/]")

    add(tree, root, 1)
    return tree


def show(console, result, args):
    root = result.root
    show_disk(console, root.path)
    console.print(folder_tree(root, args.depth, args.top))
    console.print()

    def short(path):
        return escape(os.path.relpath(path, root.path))

    files = table("Largest files", "Size", "File")
    for file in result.largest:
        files.add_row(size_text(file.size), short(file.path))
    console.print(files)

    types = table("By file type", "Type", "Size", "Share", "Files")
    for name, (size, count) in list(result.types.items())[:args.top]:
        types.add_row(escape(name), size_text(size),
                      f"{size / root.size:.0%}" if root.size else "0%", f"{count:,}")
    console.print(types)

    if args.duplicates:
        groups = result.duplicates()
        wasted = sum(g[0].size * (len(g) - 1) for g in groups)
        same = table(f"Identical files, {size_text(wasted)} wasted", "Wasted", "Files")
        same.columns[1].justify = "left"
        for group in groups[:args.top]:
            same.add_row(size_text(group[0].size * (len(group) - 1)),
                         "\n".join(short(f.path) for f in group))
        console.print(same if groups else "No identical files.\n")

    if args.older_than is not None:
        old = result.older_than(args.older_than)
        total = size_text(sum(f.size for f in old))
        rows = table(f"Not changed for {args.older_than} days: {len(old):,} files, {total}",
                     "Size", "Changed", "File")
        for file in old[:args.top]:
            rows.add_row(size_text(file.size),
                         time.strftime("%Y-%m-%d", time.localtime(file.modified)),
                         short(file.path))
        console.print(rows if old else f"Every file changed in the last {args.older_than} days.\n")

    if result.unreadable:
        console.print(f"[yellow]{len(result.unreadable)} items could not be read, so the "
                      "real size is larger.[/]")
    console.print(f"[bright_black]Scanned in {result.seconds:.1f} seconds.[/]")


def as_json(result, args):
    def folder(f, level):
        data = {"path": f.path, "size": f.size, "files": f.files}
        if level < args.depth:
            data["folders"] = [folder(c, level + 1) for c in f.folders]
        return data

    def files(items):
        return [{"path": f.path, "size": f.size, "modified": f.modified} for f in items]

    usage = shutil.disk_usage(result.root.path)
    data = {
        "disk": {"total": usage.total, "used": usage.used, "free": usage.free},
        "folder": folder(result.root, 0),
        "largest": files(result.largest),
        "types": {k: {"size": v[0], "files": v[1]} for k, v in result.types.items()},
        "unreadable": result.unreadable,
    }
    if args.duplicates:
        data["duplicates"] = [
            {"size": g[0].size, "paths": [f.path for f in g]} for g in result.duplicates()]
    if args.older_than is not None:
        data["old"] = files(result.older_than(args.older_than))
    return data


def positive(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description="Show what fills a folder or a disk.")
    parser.add_argument("path", nargs="?", default=".", help="folder to scan (default: this one)")
    parser.add_argument("--depth", type=positive, default=1,
                        help="how many levels of folders to show (default 1)")
    parser.add_argument("--top", type=positive, default=10,
                        help="how many rows to show in each list (default 10)")
    parser.add_argument("--exclude", action="append", default=[], metavar="PATTERN",
                        help="skip names like this, such as node_modules or *.iso (repeatable)")
    parser.add_argument("--duplicates", action="store_true", help="find files with equal content")
    parser.add_argument("--older-than", type=positive, metavar="DAYS",
                        help="list files that have not changed for this many days")
    parser.add_argument("--json", action="store_true", help="print JSON for other programs")
    parser.add_argument("--map", metavar="FILE", help="write a map to click through, as a web page")
    args = parser.parse_args(argv)

    console = Console(highlight=False)
    errors = Console(stderr=True, highlight=False)
    if not os.path.isdir(args.path):
        errors.print(f"[red]{escape(args.path)} is not a folder.[/]")
        return 1
    try:
        with errors.status("Scanning...") as status:
            result = scan(args.path, args.top, args.exclude,
                          lambda n: status.update(f"Scanning... {n:,} files"))
    except KeyboardInterrupt:
        errors.print("Stopped.")
        return 130
    if args.map:
        try:
            Path(args.map).write_text(page(result), encoding="utf-8")
        except OSError as error:
            errors.print(f"[red]Could not write {escape(args.map)}: {error.strerror}.[/]")
            return 1
    if args.json:
        print(json.dumps(as_json(result, args), indent=2))
    else:
        show(console, result, args)
        if args.map:
            console.print(f"The map is in {escape(os.path.abspath(args.map))}. "
                          "Open it in a browser.", soft_wrap=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
