#!/usr/bin/env python3
import psutil
import argparse
import os
from datetime import datetime
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.panel import Panel
from rich import box
import humanize
import time

class DiskScanner:
    def __init__(self):
        self.console = Console()
        
    def get_size(self, bytes):
        """Convert bytes to human readable format"""
        return humanize.naturalsize(bytes, binary=True)
    
    def get_directory_size(self, path, progress, task_id):
        """Calculate total size of a directory"""
        total_size = 0
        try:
            for dirpath, dirnames, filenames in os.walk(path):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    if not os.path.islink(fp):
                        try:
                            total_size += os.path.getsize(fp)
                            progress.update(task_id, advance=1)
                        except (PermissionError, FileNotFoundError):
                            continue
        except PermissionError:
            pass
        return total_size

    def scan_directory(self, path, max_depth=2, current_depth=0, progress=None, task_id=None):
        """Scan directory and its subdirectories"""
        if current_depth > max_depth:
            return []

        results = []
        try:
            with os.scandir(path) as entries:
                entries = list(entries)  # Convert to list to get total count
                if progress and task_id:
                    progress.update(task_id, total=len(entries))
                
                for entry in entries:
                    if entry.is_dir() and not entry.name.startswith('.'):
                        try:
                            dir_path = os.path.join(path, entry.name)
                            size = self.get_directory_size(dir_path, progress, task_id)
                            results.append({
                                'name': entry.name,
                                'path': dir_path,
                                'size': size,
                                'type': 'directory'
                            })
                        except PermissionError:
                            continue
                    if progress and task_id:
                        progress.update(task_id, advance=1)
        except PermissionError:
            pass
        return results

    def create_storage_table(self, data, title):
        """Create a rich table for displaying storage information"""
        table = Table(title=title, box=box.ROUNDED)
        table.add_column("Name", style="cyan")
        table.add_column("Size", justify="right", style="green")
        table.add_column("Path", style="yellow")
        
        for item in data:
            table.add_row(
                item['name'],
                self.get_size(item['size']),
                item['path']
            )
        return table

    def scan_disk(self, path):
        """Scan disk usage for the given path"""
        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=self.console
            ) as progress:
                # Get disk usage statistics
                disk_task = progress.add_task("Getting disk usage...", total=1)
                usage = psutil.disk_usage(path)
                progress.update(disk_task, advance=1)
                
                # Get disk partition information
                partition_task = progress.add_task("Getting partition information...", total=1)
                partition = psutil.disk_partitions()
                target_partition = None
                for part in partition:
                    if path.startswith(part.mountpoint):
                        target_partition = part
                        break
                progress.update(partition_task, advance=1)

                # Get directory information
                dir_task = progress.add_task("Scanning directories...", total=None)
                directories = self.scan_directory(path, progress=progress, task_id=dir_task)
                directories.sort(key=lambda x: x['size'], reverse=True)

                # Display information
                self.console.print("\n")
                self.console.print(Panel.fit(
                    f"[bold blue]Disk Usage Information[/bold blue]\n"
                    f"Scan Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                    f"Path: {path}",
                    title="System Information",
                    border_style="blue"
                ))

                if target_partition:
                    self.console.print(Panel.fit(
                        f"Device: {target_partition.device}\n"
                        f"Mount Point: {target_partition.mountpoint}\n"
                        f"File System Type: {target_partition.fstype}",
                        title="Partition Information",
                        border_style="green"
                    ))

                # Create storage usage table
                storage_table = Table(box=box.ROUNDED)
                storage_table.add_column("Metric", style="cyan")
                storage_table.add_column("Value", justify="right", style="green")
                
                storage_table.add_row("Total Space", self.get_size(usage.total))
                storage_table.add_row("Used Space", self.get_size(usage.used))
                storage_table.add_row("Free Space", self.get_size(usage.free))
                storage_table.add_row("Usage Percentage", f"{usage.percent}%")
                
                self.console.print(Panel(storage_table, title="Storage Information", border_style="yellow"))

                # Display directory information
                if directories:
                    dir_table = self.create_storage_table(directories, "Directory Storage Usage")
                    self.console.print(Panel(dir_table, title="Directory Information", border_style="magenta"))

        except Exception as e:
            self.console.print(f"[bold red]Error scanning disk: {str(e)}[/bold red]")

def main():
    parser = argparse.ArgumentParser(description='Disk Scanner - Get storage information for a given path')
    parser.add_argument('path', help='Path to scan (e.g., C:\\ or /home/user)')
    parser.add_argument('--depth', type=int, default=1, help='Maximum directory depth to scan (default: 1)')
    
    args = parser.parse_args()
    
    # Validate path exists
    if not os.path.exists(args.path):
        print(f"Error: Path '{args.path}' does not exist")
        return
    
    scanner = DiskScanner()
    scanner.scan_disk(args.path)

if __name__ == "__main__":
    main() 