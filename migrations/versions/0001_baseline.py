"""baseline schema

Revision ID: 0001_baseline
Revises:
Create Date: 2026-11-29
"""

from __future__ import annotations

from alembic import op
from sqlalchemy import text

from app.models import Base

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    bind.execute(text("CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT)"))
    if bind.dialect.name == "sqlite":
        bind.execute(text("INSERT OR REPLACE INTO schema_meta (key, value) VALUES ('version', '2.1.0')"))
    else:
        bind.execute(
            text(
                "INSERT INTO schema_meta (key, value) VALUES ('version', '2.1.0') "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value"
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
    bind.execute(text("DROP TABLE IF EXISTS schema_meta"))
