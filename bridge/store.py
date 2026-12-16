"""Single-workspace transactional metadata store. Source bytes stay on disk."""

from contextlib import contextmanager
from pathlib import Path
import os, json, sqlite3
from datetime import datetime, timezone
from threading import RLock

ROOT = Path(os.getenv("BRIDGE_HOME", "state"))
LOCK = RLock()


def audit(state, actor, action, subject):
    state["history"].insert(
        0,
        dict(
            time=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            actor=actor,
            action=action,
            subject=subject,
        ),
    )


@contextmanager
def workspace():
    ROOT.mkdir(exist_ok=True, parents=True)
    with LOCK:
        url = os.getenv("DATABASE_URL")
        if url:
            import psycopg

            db = psycopg.connect(url)
        else:
            db = sqlite3.connect(ROOT / "catalog.db")
        try:
            if not url:
                db.execute("BEGIN IMMEDIATE")
            db.execute(
                "CREATE TABLE IF NOT EXISTS workspace(id INTEGER PRIMARY KEY, body TEXT NOT NULL)"
            )
            db.execute(
                "INSERT INTO workspace VALUES (1,'{}') ON CONFLICT(id) DO NOTHING"
            )
            raw = db.execute(
                "SELECT body FROM workspace WHERE id=1" + (" FOR UPDATE" if url else "")
            ).fetchone()[0]
            state = json.loads(raw) or dict(
                files={}, runs=[], history=[], live={}, versions={}
            )
            yield state
            body = json.dumps(state)
            if raw != body:
                db.execute(
                    "UPDATE workspace SET body="
                    + ("%s" if url else "?")
                    + " WHERE id=1",
                    (body,),
                )
            db.commit()
        finally:
            db.close()
