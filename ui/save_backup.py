"""Safe saving of ES2 save files: backup first, then write via a temporary file.

Backups go next to the save files, in  <save folder>/MWE Backups/<date_time>/<file>,
one folder per save action (Save All puts every file of that moment together).
The newest KEEP_BACKUPS folders are kept, older ones are removed.

Writing: the data is written to <file>.mwe-tmp, read back and compared (same keys),
and only then moved over the real file, so a crash or a full disk never leaves a
half-written save behind.
"""

import os
import shutil
import time

BACKUP_DIR_NAME = "MWE Backups"
KEEP_BACKUPS = 20


def backup_root(save_path):
    return os.path.join(os.path.dirname(os.path.abspath(save_path)), BACKUP_DIR_NAME)


def new_backup_stamp():
    """One stamp per save action: all files saved together share a backup folder."""
    return time.strftime("%Y-%m-%d_%H-%M-%S")


def backup_file(save_path, stamp):
    """Copy the current file into the backup folder of `stamp`. Returns the copy's path
    (None when there is nothing to back up yet)."""
    if not os.path.isfile(save_path):
        return None
    folder = os.path.join(backup_root(save_path), stamp)
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, os.path.basename(save_path))
    if not os.path.exists(dest):          # first copy of this save action wins
        shutil.copy2(save_path, dest)
    return dest


def prune_backups(save_path, keep=KEEP_BACKUPS):
    root = backup_root(save_path)
    if not os.path.isdir(root):
        return
    folders = sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))
    for old in folders[:-keep] if keep > 0 else []:
        shutil.rmtree(os.path.join(root, old), ignore_errors=True)


def safe_save(reader, data, save_path):
    """Write `data` with the ES2 `reader` through a verified temporary file."""
    tmp = save_path + ".mwe-tmp"
    try:
        reader.save_file(data, tmp)
        check = type(reader)().read_file(tmp)
        if list(check.keys()) != list(data.keys()):
            raise IOError(f"verification failed for {os.path.basename(save_path)}: "
                          f"wrote {len(check)} entries, expected {len(data)}")
        os.replace(tmp, save_path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def save_with_backup(reader, data, save_path, make_backup, stamp=None):
    """Back up (optionally) and save. Returns the backup path or None."""
    copy = None
    if make_backup:
        copy = backup_file(save_path, stamp or new_backup_stamp())
    safe_save(reader, data, save_path)
    if make_backup:
        prune_backups(save_path)
    return copy
