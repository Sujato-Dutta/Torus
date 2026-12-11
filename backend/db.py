"""SQLite transactions, versioned schema, and a hash-linked append-only event log."""

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .security import RecordCipher


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def uid() -> str:
    return uuid4().hex


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def digest(value) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class Database:
    def __init__(self, path: Path):
        self.path = path
        self.cipher = None

    def connect(self):
        con = sqlite3.connect(self.path, timeout=15)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        if self.cipher is None:
            self.cipher = RecordCipher(self.path.parent)
        con.create_function("torus_seal", 1, self.cipher.seal)
        con.create_function("torus_open", 1, self.cipher.open)
        return con

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.executescript("""
                CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY);
                INSERT OR IGNORE INTO schema_version VALUES (1);
                CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS objects (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL REFERENCES projects(id),
                    kind TEXT NOT NULL,
                    body TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS objects_project_kind ON objects(project_id, kind);
                CREATE TABLE IF NOT EXISTS credentials (
                    token_hash TEXT PRIMARY KEY,
                    agent_id TEXT NOT NULL REFERENCES objects(id),
                    project_id TEXT NOT NULL REFERENCES projects(id)
                );
                CREATE TABLE IF NOT EXISTS events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    id TEXT UNIQUE NOT NULL,
                    project_id TEXT NOT NULL REFERENCES projects(id),
                    actor TEXT NOT NULL,
                    time TEXT NOT NULL,
                    type TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    hash TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS events_project ON events(project_id, sequence);
                CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
                    BEGIN SELECT RAISE(ABORT, 'Events are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
                    BEGIN SELECT RAISE(ABORT, 'Events are immutable'); END;
            """)

    @contextmanager
    def transaction(self):
        con = self.connect()
        try:
            # Serialize read/validate/write so two workers cannot both acquire a lease.
            con.execute("BEGIN IMMEDIATE")
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()


def project(con, project_id):
    row = con.execute("SELECT torus_open(body) FROM projects WHERE id=?", (project_id,)).fetchone()
    return json.loads(row[0]) if row else None


PRIVATE_KINDS = {"run_files", "run_state", "review_packet"}


def storage_id(kind, object_id):
    # Private companions share a logical run/review ID, but objects.id is globally unique.
    return f"{kind}:{object_id}" if kind in PRIVATE_KINDS else object_id


def get(con, project_id, kind, object_id):
    row = con.execute("SELECT torus_open(body) FROM objects WHERE id=? AND project_id=? AND kind=?",
                      (storage_id(kind, object_id), project_id, kind)).fetchone()
    return json.loads(row[0]) if row else None


def all_objects(con, project_id, kind):
    return [json.loads(row[0]) for row in con.execute(
        "SELECT torus_open(body) FROM objects WHERE project_id=? AND kind=? ORDER BY rowid", (project_id, kind))]


def put(con, project_id, kind, body):
    con.execute("INSERT INTO objects(id, project_id, kind, body) VALUES(?,?,?,torus_seal(?)) "
                "ON CONFLICT(id) DO UPDATE SET body=excluded.body",
                (storage_id(kind, body["id"]), project_id, kind, canonical(body)))


def event(con, project_id, actor, event_type, payload):
    previous = con.execute("SELECT hash FROM events WHERE project_id=? ORDER BY sequence DESC LIMIT 1",
                           (project_id,)).fetchone()
    record = {"id": uid(), "project_id": project_id, "actor": actor, "time": now(),
              "type": event_type, "payload": payload, "previous_hash": previous[0] if previous else ""}
    record["hash"] = digest(record)
    con.execute("INSERT INTO events(id,project_id,actor,time,type,payload,previous_hash,hash) "
                "VALUES(?,?,?,?,?,torus_seal(?),?,?)", (record["id"], project_id, actor, record["time"], event_type,
                                          canonical(payload), record["previous_hash"], record["hash"]))
    return record


def events(con, project_id):
    rows = [dict(row) for row in con.execute(
        "SELECT * FROM events WHERE project_id=? ORDER BY sequence", (project_id,))]
    for row in rows:
        row["payload"] = json.loads(con.execute("SELECT torus_open(?)", (row["payload"],)).fetchone()[0])
    return rows


def verify_events(records):
    previous = ""
    for row in records:
        body = {k: v for k, v in row.items() if k not in ("sequence", "hash")}
        if row["previous_hash"] != previous or digest(body) != row["hash"]:
            return False
        previous = row["hash"]
    return True
