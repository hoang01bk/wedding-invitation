"""Back up PostgreSQL and current card uploads, excluding service credentials."""
import datetime
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

root = Path(__file__).resolve().parents[1]
os.umask(0o077)
backup_dir = root / 'backups'
backup_dir.mkdir(exist_ok=True)
output = backup_dir / datetime.datetime.now().strftime('wedding-%Y%m%d-%H%M%S.tar.gz')
with tempfile.TemporaryDirectory() as folder:
    snapshot = Path(folder) / 'wedding.dump'
    with snapshot.open('wb') as dump:
        subprocess.run(['docker','compose','exec','-T','db','pg_dump','-U','wedding',
                        '-Fc','--no-owner','wedding'],cwd=root,stdout=dump,check=True)
    with tarfile.open(output, 'x:gz') as archive:
        archive.add(snapshot, 'wedding.dump')
        media = Path(folder) / 'media'
        subprocess.run(['docker','compose','cp','web:/app/data/media',str(media)],cwd=root,check=True)
        archive.add(media, 'media')
print(output)
