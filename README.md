# Disk Scanner

A simple command-line tool to scan and display disk storage information for a given path.

## Features

- Display total, used, and free space
- Show partition information
- Human-readable file sizes
- Support for both Windows and Unix-like systems

## Installation

1. Make sure you have Python 3.6 or higher installed
2. Install the required dependencies:
   ```
   pip install -r requirements.txt
   ```

## Usage

Run the script with a path as an argument:

```bash
python disk_scanner.py <path>
```

Examples:
```bash
# Windows
python disk_scanner.py C:\

# Linux/Mac
python disk_scanner.py /home/user
```

## Output

The program will display:
- Scan time
- Path information
- Partition details (device, mount point, file system type)
- Storage information (total, used, and free space)
- Usage percentage 