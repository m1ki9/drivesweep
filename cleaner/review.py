"""Recheck folder contents immediately before deleting a selected recommendation."""
import os
from pathlib import Path
from cleaner.scan import nc, under, NOT_ON_DISK
from cleaner.delete import protected_reason, onedrive_roots


def snapshot(path):
    """Recheck every entry before removal, including files changed since scanning."""
    root = Path(path)
    if not root.is_absolute() or str(root).startswith(chr(92)) or protected_reason(path):
        raise ValueError("Protected or unsupported location.")
    if any(under(nc(path), p) or under(p, nc(path)) for p in onedrive_roots()):
        raise ValueError("Synced location. Review it in Explorer.")
    for parent in root.parents:
        if os.lstat(parent).st_file_attributes & 0x400:
            raise ValueError("A parent is a link or sync location.")
    todo = [root]
    total = count = 0
    newest = 0
    while todo:
        p = todo.pop()
        st = os.lstat(p)
        if st.st_file_attributes & (0x400 | NOT_ON_DISK) or protected_reason(str(p)):
            raise ValueError("Protected, linked or cloud content found.")
        directory = bool(st.st_file_attributes & 16)
        if directory and p.name.lower() in {'.git','.ssh','.aws','.gnupg'}:
            raise ValueError("Source history or account data found.")
        if directory:
            todo.extend(p.iterdir())
        else:
            if st.st_nlink > 1:
                raise ValueError("Shared hard-linked file found.")
            count += 1
            total += st.st_size
            newest = max(newest, st.st_mtime)
    return total, count, newest
