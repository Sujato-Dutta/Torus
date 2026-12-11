"""Explicit encryption migration. Stop Torus before invoking this command."""

import argparse
from pathlib import Path
import sqlite3

from . import db
from .locking import InstanceLock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path(".data"))
    parser.add_argument("--encrypt-existing", action="store_true", required=True)
    args = parser.parse_args()
    database = db.Database(args.data_dir / "torus.sqlite3")
    if not database.path.exists():
        parser.error("No existing database to migrate")
    lock = InstanceLock(args.data_dir)
    try:
        migrate(database, args.data_dir)
    finally:
        lock.close()


def migrate(database, directory):
    database.initialize()
    backup_path = directory / ("pre-encryption-" + db.uid() + ".backup.enc")
    with database.connect() as con:
        backup = sqlite3.connect(":memory:")
        try:
            con.backup(backup)
            encrypted = database.cipher.fernet.encrypt(backup.serialize())
            backup_path.write_bytes(encrypted)
            backup_path.chmod(0o600)
        finally:
            backup.close()
    with database.transaction() as con:
        con.execute("PRAGMA secure_delete=ON")
        pids = [r[0] for r in con.execute("SELECT id FROM projects")]
        for pid in pids:
            if not db.verify_events(db.events(con, pid)):
                raise RuntimeError("Audit integrity failed before migration; original database retained")
        con.execute("DROP TRIGGER events_no_update")
        for table, column in (("projects", "body"), ("objects", "body"), ("events", "payload")):
            con.execute(f"UPDATE {table} SET {column}=torus_seal({column}) WHERE {column} NOT LIKE 'fernet:%'")
        con.execute("CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'Events are immutable'); END")
        for pid in pids:
            if not db.verify_events(db.events(con, pid)):
                raise RuntimeError("Audit integrity failed after migration; transaction rolled back")
    con = database.connect()
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        con.execute("VACUUM")
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        con.close()
    print(f"Encrypted existing records. Encrypted rollback backup: {backup_path}. Keep storage.key separately backed up.")


if __name__ == "__main__":
    main()
