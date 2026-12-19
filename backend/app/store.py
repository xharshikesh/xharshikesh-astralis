"""Saves projects so links keep working.

SQLite on your laptop. If DATABASE_URL is set (on Render) it uses Postgres, so links are not
lost when the free server restarts. Both use the same simple SQL.
"""
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path


def _connect():
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        import psycopg

        return psycopg.connect(url), "%s"
    return sqlite3.connect(os.getenv("SQLITE_PATH", Path(__file__).parent.parent / "scopeline.db")), "?"


def _run(sql, params=(), fetch=False):
    conn, mark = _connect()
    with closing(conn):
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
        cur.execute("CREATE TABLE IF NOT EXISTS seals (fingerprint TEXT PRIMARY KEY, project_id TEXT NOT NULL)")
        cur.execute("CREATE TABLE IF NOT EXISTS ai_cache (key TEXT PRIMARY KEY, data TEXT NOT NULL)")
        cur.execute(sql.replace("?", mark), params)
        row = cur.fetchone() if fetch else None
        conn.commit()
        return row


def put(project: dict) -> None:
    _run("INSERT INTO projects (id, data) VALUES (?, ?) ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data",
         (project["id"], json.dumps(project, ensure_ascii=False)))


def get(project_id: str):
    row = _run("SELECT data FROM projects WHERE id = ?", (project_id,), fetch=True)
    return json.loads(row[0]) if row else None


def index_seal(fingerprint: str, project_id: str) -> None:
    _run("INSERT INTO seals (fingerprint, project_id) VALUES (?, ?) ON CONFLICT (fingerprint) DO NOTHING",
         (fingerprint, project_id))


def project_for_seal(fingerprint: str):
    row = _run("SELECT project_id FROM seals WHERE fingerprint = ?", (fingerprint,), fetch=True)
    return row[0] if row else None


def cache_get(key: str):
    row = _run("SELECT data FROM ai_cache WHERE key = ?", (key,), fetch=True)
    return row[0] if row else None


def cache_put(key: str, data: str) -> None:
    _run("INSERT INTO ai_cache (key, data) VALUES (?, ?) ON CONFLICT (key) DO NOTHING", (key, data))
