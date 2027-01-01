"""Turns a scan into one HTML page with a map of the folder: bigger things get bigger tiles."""
import html
import json
import os
import time
from collections import defaultdict
from pathlib import Path

TEMPLATE = Path(__file__).with_name("treemap.html")
SMALLEST = 1 / 20000  # of the whole: anything below this is put together with its neighbours
DEEPEST = 100


def tree(result):
    """The folder as nested lists, which keeps the page small.

    A folder is [name, size, files, [items]], a file is [name, size, day it changed], and
    [null, size, files, n] stands for n items that are too small to see.
    """
    inside = defaultdict(list)
    for file in result.all_files:
        inside[os.path.dirname(file.path)].append(file)
    limit = result.root.size * SMALLEST

    def add(folder, level):
        items, size, files, count = [], 0, 0, 0
        for child in folder.folders:
            if child.size > limit and level < DEEPEST:
                items.append(add(child, level + 1))
            else:
                size, files, count = size + child.size, files + child.files, count + 1
        for file in inside[folder.path]:
            if file.size > limit:
                items.append([os.path.basename(file.path), file.size, int(file.modified // 86400)])
            else:
                size, files, count = size + file.size, files + 1, count + 1
        items.sort(key=lambda item: item[1], reverse=True)
        if count:
            items.append([None, size, files, count])
        return [folder.name, folder.size, folder.files, items]

    return add(result.root, 0)


def page(result, now=None):
    data = {"separator": os.sep, "today": int((now or time.time()) // 86400), "root": tree(result)}
    # "<" is written as \u003c, so that a file name can't end the script.
    text = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    made = TEMPLATE.read_text(encoding="utf-8")
    title = result.root.path.encode("utf-8", "replace").decode()
    return made.replace("{{data}}", text, 1).replace("{{title}}", html.escape(title), 1)
