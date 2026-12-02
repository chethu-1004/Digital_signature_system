"""SQLite connection helpers and schema initialization."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from flask import current_app, g


def _database_path(app=None):
    config = app.config if app else current_app.config
    return Path(config.get("DATABASE", Path(config["DATA_DIR"]) / "signsecure.db"))


def get_db():
    """Return the request-scoped SQLite connection."""
    if "db" not in g:
        connection = sqlite3.connect(_database_path(), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


def close_db(_error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db(app=None):
    """Create tables and indexes when the application starts."""
    path = _database_path(app)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS signatures (
                id TEXT PRIMARY KEY,
                file_name TEXT NOT NULL,
                file_size INTEGER NOT NULL CHECK(file_size >= 0),
                sha256 TEXT NOT NULL,
                signature_file TEXT NOT NULL UNIQUE,
                algorithm TEXT NOT NULL,
                hash_algorithm TEXT NOT NULL,
                key_size INTEGER NOT NULL,
                key_fingerprint TEXT NOT NULL,
                created_at TEXT NOT NULL,
                signing_location_json TEXT,
                last_verified_at TEXT,
                last_verification_status TEXT
            );
            CREATE TABLE IF NOT EXISTS verification_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                signature_id TEXT,
                file_name TEXT NOT NULL,
                signed_file_name TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                current_hash TEXT NOT NULL,
                signed_hash TEXT NOT NULL,
                result TEXT NOT NULL CHECK(result IN ('valid', 'invalid')),
                verified_at TEXT NOT NULL,
                key_size INTEGER NOT NULL,
                signature_created_at TEXT NOT NULL,
                explanation TEXT NOT NULL,
                signing_location_json TEXT,
                verification_location_json TEXT,
                FOREIGN KEY(signature_id) REFERENCES signatures(id) ON DELETE SET NULL
            );
            CREATE INDEX IF NOT EXISTS idx_signatures_created_at ON signatures(created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_verifications_verified_at ON verification_history(verified_at DESC);
            """
        )
        for table, column in (
            ("signatures", "signing_location_json"),
            ("verification_history", "signing_location_json"),
            ("verification_history", "verification_location_json"),
        ):
            columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
            if column not in columns:
                connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
        connection.commit()
    finally:
        connection.close()
    if app is not None:
        app.teardown_appcontext(close_db)


@contextmanager
def transaction():
    """Yield the request connection with commit/rollback semantics."""
    connection = get_db()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
