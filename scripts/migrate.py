"""Run once against a new database, before deploying the application."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from storage import initialize, db

if not os.getenv('DATABASE_URL'):
    raise SystemExit('Set DATABASE_URL before running this command.')

initialize()
# Application authentication is enforced by Flask over a server-only SQL
# connection. Anonymous Supabase Data API clients must not read these tables.
with db() as con:
    for table in ('accounts', 'cards', 'site', 'guests', 'invites', 'wishes'):
        con.execute(f'ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY')
print('Database schema is ready.')
