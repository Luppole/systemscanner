# Disk Scanner

Shows what fills a folder or a disk, right in the terminal: the biggest folders and files, which file types take the space, copies of the same file, and files nobody has touched in years.

![A scan of a home folder](docs/scan.svg)

Or as a map in the browser, where bigger things get bigger tiles:

![A map of a home folder: a disk image and an installer fill a third of it](docs/map.png)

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
python disk_scanner.py ~ --map map.html     # also write the map
python disk_scanner.py . --json > scan.json
```

| Option | What it does |
| --- | --- |
| `--depth N` | How many levels of folders to show. The default is 1. |
| `--top N` | How many rows to show in each list. The default is 10. |
| `--exclude PATTERN` | Skip files and folders with a matching name. You can repeat it. |
| `--duplicates` | Find files with the same content and the space they waste. |
| `--older-than DAYS` | List files that have not changed for this many days. |
| `--map FILE` | Write a web page with a map of the folder. |
| `--json` | Print JSON for other programs. |

It only reads. It never deletes or changes a file of yours.

## The map

- Press a folder to go into it. The back button and `Esc` go out again
- Color the tiles by type, or by age to see what nobody touched in years
- **Find** dims everything that doesn't match and adds up what does, such as all `.mp4` files
- Press a file to copy its path
- It is one file that needs no internet, and it follows the dark mode of your computer

The page contains the names of your files, so think before you share it.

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

`scanner.py` does the scanning and has no printing in it. `treemap.py` makes the data for the map and `treemap.html` is the page that draws it. `disk_scanner.py` is the command line.
