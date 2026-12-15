import os
import secrets
from pathlib import Path

import psycopg

data = Path(__file__).resolve().parent / 'data'
data.mkdir(mode=0o700, exist_ok=True)


def db():
    return psycopg.connect(connect_timeout=5)


def secret(name):
    path = data / name
    if not path.exists():
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w') as f:
            f.write(secrets.token_urlsafe(32))
    value = path.read_text().strip()
    if not value:
        raise RuntimeError(f'Empty {name}')
    return value


def initialize():
    with db() as con:
        con.execute('SELECT pg_advisory_xact_lock(721805)')
        con.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                email text UNIQUE NOT NULL, password_hash text NOT NULL,
                version integer NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS cards (
                id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                slug text UNIQUE NOT NULL, owner_id bigint NOT NULL REFERENCES accounts,
                title text NOT NULL);
            CREATE TABLE IF NOT EXISTS site (
                card_id bigint REFERENCES cards ON DELETE CASCADE,
                id int, content text NOT NULL, PRIMARY KEY(card_id,id));
            CREATE TABLE IF NOT EXISTS guests (
                id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                card_id bigint NOT NULL REFERENCES cards ON DELETE CASCADE,
                name text, seats integer, message text, party text DEFAULT '');
            CREATE TABLE IF NOT EXISTS invites (
                id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                card_id bigint NOT NULL REFERENCES cards ON DELETE CASCADE,
                code text UNIQUE NOT NULL, name text, side text, seats integer,
                message text DEFAULT '', party text DEFAULT '');
            CREATE TABLE IF NOT EXISTS wishes (
                id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                card_id bigint NOT NULL REFERENCES cards ON DELETE CASCADE,
                name text, message text, visible integer DEFAULT 0);
            CREATE INDEX IF NOT EXISTS cards_by_owner ON cards(owner_id);
            CREATE INDEX IF NOT EXISTS guests_by_card ON guests(card_id);
            CREATE INDEX IF NOT EXISTS invites_by_card ON invites(card_id);
            CREATE INDEX IF NOT EXISTS wishes_by_card ON wishes(card_id);
        """)
