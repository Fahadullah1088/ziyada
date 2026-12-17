"""Database session. SQLite for the local prototype; Postgres when DATABASE_URL says so.

A process-wide lock is the single writer for the local SQLite file. On Postgres the
bid path also takes SELECT … FOR UPDATE on the lot row.
"""

from __future__ import annotations

import os
import threading
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DATA_DIR = Path(os.environ.get("ZIYADA_DATA_DIR", Path.home() / ".local/share/ziyada"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DEFAULT_URL = f"sqlite:///{DATA_DIR / 'ziyada.db'}"
DATABASE_URL = os.environ.get("DATABASE_URL", DEFAULT_URL)

connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args["check_same_thread"] = False

engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)


@event.listens_for(engine, "connect")
def _sqlite_pragmas(dbapi_connection, _record) -> None:
    if DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)
# A plain lock, not a re-entrant one. FastAPI runs the start and the end of a
# request on different worker threads, and only a plain lock can be released
# by the thread that did not acquire it.
WRITE_LOCK = threading.Lock()


@contextmanager
def session_scope():
    with WRITE_LOCK:
        session = SessionLocal()
        try:
            yield session
            broadcasts = list(session.info.get("broadcast", []))
            session.commit()
        except Exception:
            session.rollback()
            raise
        else:
            from .hub import hub

            for channel, message in broadcasts:
                hub.publish(channel, message)
        finally:
            session.close()


def lock_lot(session: Session, lot_id: str):
    from .models import Lot

    query = session.query(Lot).filter(Lot.id == lot_id)
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        query = query.with_for_update()
    return query.one()
