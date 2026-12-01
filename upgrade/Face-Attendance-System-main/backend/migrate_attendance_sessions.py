"""Safely migrate SQLite attendance to support multiple sessions per student/day.

Run from backend/: python migrate_attendance_sessions.py
A timestamped database backup is created before any schema change.
"""
import os
import shutil
import sqlite3
from datetime import datetime
from config import Config


def database_path():
    uri = Config.SQLALCHEMY_DATABASE_URI
    if not uri.startswith("sqlite:///"):
        raise RuntimeError("This migration script supports SQLite only; use Flask-Migrate for PostgreSQL.")
    raw = uri.replace("sqlite:///", "", 1)
    if not os.path.isabs(raw):
        raw = os.path.join(os.path.dirname(__file__), raw)
    return os.path.abspath(raw)


def migrate():
    path = database_path()
    if not os.path.exists(path):
        raise SystemExit(f"Database not found: {path}. Confirm DATABASE_URL before migrating.")
    backup = path + ".backup-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(path, backup)
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA foreign_keys=OFF")
        cols = {row[1] for row in conn.execute("PRAGMA table_info(attendance)")}
        if not cols:
            print("No attendance table found; no migration required.")
            return
        unique_day = False
        for idx in conn.execute("PRAGMA index_list(attendance)"):
            if idx[2]:
                names = [r[2] for r in conn.execute(f"PRAGMA index_info('{idx[1]}')")]
                if names == ["student_id", "attendance_date"]:
                    unique_day = True
        if unique_day:
            conn.execute("ALTER TABLE attendance RENAME TO attendance_pre_sessions")
            conn.execute("""CREATE TABLE attendance (
                id INTEGER PRIMARY KEY, student_id INTEGER NOT NULL REFERENCES students(id),
                session_id INTEGER REFERENCES attendance_sessions(id), attendance_date DATE NOT NULL,
                check_in DATETIME, check_out DATETIME, last_seen DATETIME,
                duration_seconds INTEGER NOT NULL DEFAULT 0, status VARCHAR(20) NOT NULL DEFAULT 'Present',
                confidence FLOAT, source VARCHAR(30) NOT NULL DEFAULT 'face', created_at DATETIME NOT NULL)""")
            available = {r[1] for r in conn.execute("PRAGMA table_info(attendance_pre_sessions)")}
            fields = ["id", "student_id", "session_id", "attendance_date", "check_in", "check_out",
                      "last_seen", "duration_seconds", "status", "confidence", "source", "created_at"]
            expressions = []
            for field in fields:
                if field == "last_seen" and field not in available:
                    expressions.append("check_in")
                elif field in available:
                    expressions.append(field)
                elif field == "duration_seconds":
                    expressions.append("0")
                elif field == "status":
                    expressions.append("'Present'")
                elif field == "source":
                    expressions.append("'legacy'")
                elif field == "created_at":
                    expressions.append("CURRENT_TIMESTAMP")
                else:
                    expressions.append("NULL")
            conn.execute(f"INSERT INTO attendance ({','.join(fields)}) SELECT {','.join(expressions)} FROM attendance_pre_sessions")
            conn.execute("DROP TABLE attendance_pre_sessions")
        elif "last_seen" not in cols:
            conn.execute("ALTER TABLE attendance ADD COLUMN last_seen DATETIME")
            conn.execute("UPDATE attendance SET last_seen=check_in WHERE last_seen IS NULL AND check_out IS NULL")
        conn.execute("UPDATE attendance SET duration_seconds=CAST(ROUND((julianday(check_out)-julianday(check_in))*86400) AS INTEGER) WHERE duration_seconds=0 AND check_in IS NOT NULL AND check_out IS NOT NULL")
        conn.execute("CREATE INDEX IF NOT EXISTS ix_attendance_student_date ON attendance(student_id, attendance_date)")
        conn.commit()
        print("Migration complete. Existing attendance rows preserved; multiple sessions/day enabled.")
        print(f"Backup: {backup}")
    except Exception:
        conn.rollback()
        print(f"Migration failed. Original backup: {backup}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    migrate()
