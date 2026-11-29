from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models import Base


def _configure_engine() -> Engine:
    url = make_url(settings.database_url)
    kwargs: dict = {"future": True}
    if url.get_backend_name() == "sqlite":
        database = url.database
        if database and database != ":memory:":
            Path(database).parent.mkdir(parents=True, exist_ok=True)
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
    else:
        kwargs["pool_pre_ping"] = True
        kwargs["pool_recycle"] = 1800
    return create_engine(settings.database_url, **kwargs)


engine = _configure_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


SCHEMA_VERSION = "2.0.0"


def _read_schema_version() -> str | None:
    if engine.dialect.name != "sqlite":
        return None
    database = engine.url.database
    if not database or not Path(database).exists():
        return None
    try:
        with engine.connect() as connection:
            exists = connection.execute(
                text("SELECT name FROM sqlite_master WHERE type='table' AND name='schema_meta'")
            ).first()
            if not exists:
                return "legacy"
            row = connection.execute(text("SELECT value FROM schema_meta WHERE key='version'")).first()
            return str(row[0]) if row else None
    except Exception:
        return None


def _write_schema_version() -> None:
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT)"))
        connection.execute(
            text(
                "INSERT INTO schema_meta (key, value) VALUES ('version', :version) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value"
            ),
            {"version": SCHEMA_VERSION},
        )


def init_db() -> None:
    if _read_schema_version() not in {None, SCHEMA_VERSION}:
        database = engine.url.database
        if database and Path(database).exists():
            engine.dispose()
            Path(database).rename(str(Path(database)) + ".bak")
    Base.metadata.create_all(bind=engine)
    _write_schema_version()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
