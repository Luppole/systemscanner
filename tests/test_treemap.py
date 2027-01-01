import json
import os
import re

from disk_scanner import main
from scanner import scan
from treemap import page, tree


def write(path, size):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


def data_in(text):
    return json.loads(re.search(r"^const DATA = (.*);$", text, re.MULTILINE).group(1))


def test_the_tree_has_every_folder_and_file(tmp_path):
    write(tmp_path / "big.bin", 500)
    write(tmp_path / "photos" / "one.jpg", 300)
    name, size, files, items = tree(scan(tmp_path))
    assert (name, size, files) == (str(tmp_path), 800, 2)
    assert [item[:2] for item in items] == [["big.bin", 500], ["photos", 300]]
    assert items[1][3][0][0] == "one.jpg"


def test_tiny_items_are_put_together(tmp_path):
    write(tmp_path / "huge", 100_000)
    write(tmp_path / "a", 1)
    write(tmp_path / "many" / "b", 2)
    write(tmp_path / "many" / "c", 1)
    items = tree(scan(tmp_path))[3]
    assert items[-1] == [None, 4, 3, 2]
    assert sum(item[1] for item in items) == 100_004


def test_file_names_cannot_break_the_page(tmp_path):
    name = "a<!--{{data}}.txt" if os.name != "nt" else "a{{data}}.txt"
    write(tmp_path / name, 10)
    text = page(scan(tmp_path))
    assert data_in(text)["root"][3][0][0] == name
    assert "a<!--" not in text


def test_an_empty_folder(tmp_path):
    assert data_in(page(scan(tmp_path)))["root"] == [str(tmp_path), 0, 0, []]


def test_the_command_writes_the_page(tmp_path, capsys):
    write(tmp_path / "scan" / "a.txt", 10)
    target = tmp_path / "map.html"
    assert main([str(tmp_path / "scan"), "--map", str(target)]) == 0
    assert "map.html" in capsys.readouterr().out.replace("\n", "")
    assert data_in(target.read_text(encoding="utf-8"))["root"][1] == 10
    assert main([str(tmp_path / "scan"), "--map", str(tmp_path / "no" / "map.html")]) == 1
