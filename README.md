# Disk Scanner

Shows what fills a folder or a disk, right in the terminal: the biggest folders and files, which file types take the space, copies of the same file, and files nobody has touched in years.

![A scan of a home folder](docs/scan.svg)

## Install

You need Python 3.8 or newer.

```bash
git clone https://github.com/Luppole/systemscanner.git
cd systemscanner
pip install -r requirements.txt
```

## Use

```bash
python disk_scanner.py                      # this folder
python disk_scanner.py C:\ --depth 2        # a whole disk, two levels deep
python disk_scanner.py ~ --duplicates       # also find identical files
python disk_scanner.py ~ --older-than 365   # also list files not changed for a year
python disk_scanner.py . --exclude node_modules --exclude "*.iso"
python disk_scanner.py . --json > scan.json
```

| Option | What it does |
| --- | --- |
| `--depth N` | How many levels of folders to show. The default is 1. |
| `--top N` | How many rows to show in each list. The default is 10. |
| `--exclude PATTERN` | Skip files and folders with a matching name. You can repeat it. |
| `--duplicates` | Find files with the same content and the space they waste. |
| `--older-than DAYS` | List files that have not changed for this many days. |
| `--json` | Print JSON for other programs. |

It only reads. It never deletes or changes a file.

## How it counts

- Each folder is read once, and its size includes everything below it, hidden files too.
- Links are not followed, and a file with several names is counted once.
- Other disks mounted inside the folder are skipped.
- Files are compared by size first, then by their first 16 KB, and only then in full, so `--duplicates` stays quick.
- If something can't be read, the scan goes on and tells you how many items it missed.

## Development

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

`scanner.py` does the scanning and has no printing in it. `disk_scanner.py` is the command line.
