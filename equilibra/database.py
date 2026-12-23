import os
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import URL, create_engine, event, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from .models import Account, Budget, Category, Goal, Movement
from .services import validate


def connect(path):
    engine = create_engine(URL.create("sqlite", database=str(path)), poolclass=NullPool)

    @event.listens_for(engine, "connect")
    def setup(db, _):
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA trusted_schema=OFF")

    return engine


def migrate(path):
    engine = connect(path)
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).parent / "migrations").replace("%", "%%")
    )
    with engine.begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        config.attributes["connection"] = conn
        command.upgrade(config, "head")
    return engine


def snapshot(src, dst):
    if not src.is_file() or src.stat().st_size == 0:
        raise ValueError("Archivio assente o vuoto.")
    with (
        closing(sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True)) as a,
        closing(sqlite3.connect(dst)) as b,
    ):
        a.backup(b)


def backup(src, dst):
    with dst.open("xb"):
        pass
    try:
        snapshot(src, dst)
    except Exception:
        dst.unlink(missing_ok=True)
        raise


def schema(path):
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if (
            db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or db.execute("PRAGMA foreign_key_check").fetchall()
        ):
            raise ValueError("Archivio danneggiato.")
        if db.execute("select version_num from alembic_version").fetchall() != [
            ("0001",)
        ]:
            raise ValueError("Versione del backup incompatibile.")
        return db.execute(
            "select type,name,sql from sqlite_master order by type,name"
        ).fetchall()


def restore(current, source):
    if current.samefile(source):
        raise ValueError("Scegli un backup diverso dal database attivo.")
    with tempfile.TemporaryDirectory(dir=current.parent) as tmp:
        candidate = Path(tmp) / "candidate.sqlite"
        snapshot(source, candidate)
        if schema(candidate) != schema(current):
            raise ValueError("Struttura del backup incompatibile.")
        with Session(connect(candidate)) as session:
            for model in (Account, Category, Movement, Budget, Goal):
                for row in session.scalars(select(model)):
                    validate(session, row)
        safety = current.with_name(
            datetime.now().strftime("prima-ripristino-%Y%m%d-%H%M%S-%f.sqlite")
        )
        backup(current, safety)
        if any(
            Path(str(current) + ext).exists() for ext in ("-wal", "-shm", "-journal")
        ):
            raise ValueError("Database in uso. Chiudi le altre applicazioni e riprova.")
        os.replace(candidate, current)
        return safety
