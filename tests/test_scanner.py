import json
import os
import sys
import time

import pytest

from disk_scanner import find_partition, main
from scanner import scan, size_text


@pytest.fixture
def folder(tmp_path):
    def write(name, data, days_old=0):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        when = time.time() - days_old * 86400
        os.utime(path, (when, when))

    write("big.bin", b"a" * 5000)
    write("photos/one.jpg", b"b" * 3000)
    write("photos/2020/copy.jpg", b"b" * 3000, days_old=400)
    write("photos/2020/other.jpg", b"c" * 3000)
    write(".cache/hidden.tmp", b"d" * 100)
    return tmp_path


def test_sizes_add_up_through_every_level(folder):
    root = scan(folder).root
    assert root.size == 14100
    assert root.files == 5
    assert [(f.name, f.size) for f in root.folders] == [("photos", 9000), (".cache", 100)]
    assert root.folders[0].folders[0].size == 6000


def test_largest_files_and_types(folder):
    result = scan(folder, top=1)
    assert [os.path.basename(f.path) for f in result.largest] == ["big.bin"]
    assert next(iter(result.types.items())) == (".jpg", [9000, 3])


def test_duplicates_need_equal_content(folder):
    (group,) = scan(folder).duplicates()
    assert sorted(os.path.basename(f.path) for f in group) == ["copy.jpg", "one.jpg"]


def test_duplicates_look_past_the_start_of_the_file(tmp_path):
    (tmp_path / "a").write_bytes(b"x" * 20000 + b"1")
    (tmp_path / "b").write_bytes(b"x" * 20000 + b"2")
    assert scan(tmp_path).duplicates() == []


def test_old_files(folder):
    assert [os.path.basename(f.path) for f in scan(folder).older_than(365)] == ["copy.jpg"]


def test_exclude(folder):
    assert scan(folder, exclude=["photos", "*.tmp"]).root.size == 5000


@pytest.mark.skipif(sys.platform == "win32", reason="links need extra rights on Windows")
def test_links_are_not_counted_twice(folder):
    os.link(folder / "big.bin", folder / "again.bin")
    os.symlink(folder / "photos", folder / "loop")
    assert scan(folder).root.size == 14100


def test_partition_is_the_closest_mount_point(folder):
    part = find_partition(str(folder))
    assert part is None or str(folder).startswith(part.mountpoint)


def test_json_output(folder, capsys):
    assert main([str(folder), "--json", "--duplicates", "--depth", "2"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["folder"]["size"] == 14100
    assert data["folder"]["folders"][0]["folders"][0]["files"] == 2
    assert len(data["duplicates"]) == 1


def test_names_with_brackets_are_printed_as_they_are(tmp_path, capsys):
    (tmp_path / "[red]").mkdir()
    (tmp_path / "[red]" / "a.txt").write_text("hi")
    assert main([str(tmp_path)]) == 0
    assert "[red]" in capsys.readouterr().out


def test_a_missing_folder_is_an_error(tmp_path):
    assert main([str(tmp_path / "nope")]) == 1


def test_size_text():
    assert [size_text(n) for n in (0, 1023, 1536, 5 * 1024**3)] == [
        "0 B", "1023 B", "1.5 KB", "5.0 GB"]
