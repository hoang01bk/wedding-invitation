import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
env = root / '.env'
env.touch(mode=0o600, exist_ok=True)
settings = dict(line.split('=', 1) for line in env.read_text().splitlines() if '=' in line)
if 'DB_PASSWORD' not in settings:
    with env.open('a') as f:
        f.write(f'\nDB_PASSWORD={secrets.token_urlsafe(32)}\n')
env.chmod(0o600)
