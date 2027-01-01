"""Walks a folder once and works out where the space goes. No printing here."""
import hashlib
import heapq
import os
import stat
import time
from collections import defaultdict
from dataclasses import dataclass, field
from fnmatch import fnmatch


@dataclass
class File:
    path: str
    size: int
    modified: float


@dataclass
class Folder:
    path: str
    name: str
    size: int = 0
    files: int = 0
    folders: list = field(default_factory=list)


@dataclass
class Scan:
    root: Folder
    largest: list
    types: dict
    unreadable: list
    seconds: float
    all_files: list

    def duplicates(self):
        """Groups of files with the same content, most wasted space first."""
        by_size = defaultdict(list)
        for file in self.all_files:
            if file.size:
                by_size[file.size].append(file)

        groups = []
        for same_size in by_size.values():
            if len(same_size) < 2:
                continue
            # The first few kilobytes rule out most files without reading all of them.
            for start in _group(same_size, lambda f: _digest(f.path, limit=16384)):
                groups += _group(start, lambda f: _digest(f.path))
        return sorted(groups, key=lambda g: g[0].size * (len(g) - 1), reverse=True)

    def older_than(self, days, now=None):
        """Files not changed for this many days, largest first."""
        limit = (now or time.time()) - days * 86400
        old = [f for f in self.all_files if f.modified < limit]
        return sorted(old, key=lambda f: f.size, reverse=True)


def _group(files, key):
    groups = defaultdict(list)
    for file in files:
        value = key(file)
        if value is not None:
            groups[value].append(file)
    return [g for g in groups.values() if len(g) > 1]


def _digest(path, limit=None):
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            if limit:
                digest.update(f.read(limit))
            else:
                while chunk := f.read(1 << 20):
                    digest.update(chunk)
    except OSError:
        return None
    return digest.digest()


def scan(path, top=10, exclude=(), on_progress=None):
    """Scan a folder. `on_progress` is called with the number of files seen so far.

    Links are not followed, other disks mounted inside the folder are skipped, and a
    file with several names (hard links) is counted once.
    """
    started = time.perf_counter()
    path = os.path.abspath(path)
    device = os.stat(path).st_dev
    root = Folder(path, path)
    files, unreadable = [], []
    types = defaultdict(lambda: [0, 0])
    seen = set()
    order = []  # parents come before their children

    stack = [(root, None)]
    while stack:
        folder, parent = stack.pop()
        order.append((folder, parent))
        try:
            with os.scandir(folder.path) as entries:
                entries = list(entries)
        except OSError:
            unreadable.append(folder.path)
            continue
        for entry in entries:
            if any(fnmatch(entry.name, pattern) for pattern in exclude):
                continue
            try:
                info = os.lstat(entry.path)
                if stat.S_ISDIR(info.st_mode):
                    if info.st_dev == device and not _is_junction(entry):
                        child = Folder(entry.path, entry.name)
                        folder.folders.append(child)
                        stack.append((child, folder))
                    continue
                if not stat.S_ISREG(info.st_mode):
                    continue
                if info.st_nlink > 1:
                    identity = (info.st_dev, info.st_ino)
                    if identity in seen:
                        continue
                    seen.add(identity)
            except OSError:
                unreadable.append(entry.path)
                continue
            folder.size += info.st_size
            folder.files += 1
            files.append(File(entry.path, info.st_size, info.st_mtime))
            kind = types[os.path.splitext(entry.name)[1].lower() or "(none)"]
            kind[0] += info.st_size
            kind[1] += 1
            if on_progress and len(files) % 500 == 0:
                on_progress(len(files))

    # Children come after their parents, so going backwards adds them up in one pass.
    for folder, parent in reversed(order):
        folder.folders.sort(key=lambda f: f.size, reverse=True)
        if parent:
            parent.size += folder.size
            parent.files += folder.files

    return Scan(
        root=root,
        largest=heapq.nlargest(top, files, key=lambda f: f.size),
        types=dict(sorted(types.items(), key=lambda t: t[1][0], reverse=True)),
        unreadable=unreadable,
        seconds=time.perf_counter() - started,
        all_files=files,
    )


def _is_junction(entry):
    """Windows junctions look like folders but point somewhere else (Python 3.12+)."""
    return getattr(entry, "is_junction", lambda: False)()


def size_text(size):
    """1536 -> "1.5 KB"."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
