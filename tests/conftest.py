from __future__ import annotations

import os
import tempfile

TEST_DB = os.path.join(tempfile.gettempdir(), "zoningiq_test.db")
if os.path.exists(TEST_DB):
    os.remove(TEST_DB)
os.environ["ZONINGIQ_DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["ZONINGIQ_GEOCODE_ENABLED"] = "false"

import pytest


@pytest.fixture(scope="session", autouse=True)
def _database():
    from app.data.seed import seed_if_empty
    from app.db import SessionLocal, init_db

    init_db()
    with SessionLocal() as db:
        seed_if_empty(db)
