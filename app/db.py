from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine, inspect, make_url, text
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models import Base

SCHEMA_VERSION = "2.1.0"

_ADDITIONS: dict[str, dict[str, str]] = {
    "law_freshness": {
        "quote_sha256": "VARCHAR(64)",
        "raw_sha256": "VARCHAR(64)",
        "raw_text": "TEXT",
        "quote_start": "INTEGER",
        "quote_end": "INTEGER",
        "reviewed_at": "DATETIME",
        "reviewed_by": "VARCHAR(120)",
        "review_decision": "VARCHAR(48)",
    },
    "law_change_events": {
        "old_quote": "TEXT",
        "new_quote": "TEXT",
    },
    "verification_queue": {
        "rule_key": "VARCHAR(80)",
        "law_change_event_id": "INTEGER",
    },
    "api_keys": {
        "expires_at": "DATETIME",
        "revoked_at": "DATETIME",
    },
    "audit_logs": {
        "prev_hash": "VARCHAR(64)",
        "entry_hash": "VARCHAR(64)",
    },
    "analyses": {
        "owner_key_id": "INTEGER",
    },
    "idempotency_records": {
        "principal": "VARCHAR(120)",
    },
}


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


def _schema_version() -> str | None:
    try:
        with engine.connect() as connection:
            exists = connection.execute(
                text("SELECT name FROM sqlite_master WHERE type='table' AND name='schema_meta'")
            ).first()
            if not exists:
                return None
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


def _add_missing_columns() -> None:
    inspector = inspect(engine)
    for table, columns in _ADDITIONS.items():
        if table not in inspector.get_table_names():
            continue
        existing = {column["name"] for column in inspector.get_columns(table)}
        for name, column_type in columns.items():
            if name in existing:
                continue
            with engine.begin() as connection:
                connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {column_type}"))


_STALE_RESULT_MARKER = "%wilson-unweighted-v2%"


_STALE_DEPENDENT_DELETES = (
    "DELETE FROM fact_atoms WHERE analysis_id IN (SELECT id FROM analyses WHERE result_json LIKE :marker)",
    "DELETE FROM audit_logs WHERE analysis_id IN (SELECT id FROM analyses WHERE result_json LIKE :marker)",
    "DELETE FROM idempotency_records WHERE analysis_id IN "
    "(SELECT id FROM analyses WHERE result_json LIKE :marker)",
)


def _purge_stale_demo_analyses() -> None:
    with engine.begin() as connection:
        for statement in _STALE_DEPENDENT_DELETES:
            connection.execute(text(statement), {"marker": _STALE_RESULT_MARKER})
        connection.execute(
            text("DELETE FROM analyses WHERE result_json LIKE :marker"),
            {"marker": _STALE_RESULT_MARKER},
        )
        connection.execute(text("DELETE FROM audit_logs WHERE entry_hash IS NULL OR prev_hash IS NULL"))


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _add_missing_columns()
    _purge_stale_demo_analyses()
    _write_schema_version()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
