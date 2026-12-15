"""Create a private data transfer archive. Exclude passwords and session secrets."""
import datetime
import os
from pathlib import Path
import sqlite3
import tarfile
import tempfile

root = Path(__file__).resolve().parents[1]
source = root / 'data'
os.umask(0o077)
backup_dir = root / 'backups'
backup_dir.mkdir(exist_ok=True)
output = backup_dir / datetime.datetime.now().strftime('wedding-%Y%m%d-%H%M%S.tar.gz')
with tempfile.TemporaryDirectory() as folder:
    snapshot = Path(folder) / 'site.db'
    with sqlite3.connect((source / 'site.db').as_uri() + '?mode=ro', uri=True) as db, sqlite3.connect(snapshot) as copy:
        db.backup(copy)
        if copy.execute('PRAGMA integrity_check').fetchone() != ('ok',):
            raise RuntimeError('SQLite integrity check failed')
    with tarfile.open(output, 'x:gz') as archive:
        archive.add(snapshot, 'data/site.db')
        for path in (source / 'media').glob('*'):
            if path.is_file() and not path.is_symlink() and not path.name.startswith('.'):
                archive.add(path, 'data/media/' + path.name)
print(output)
