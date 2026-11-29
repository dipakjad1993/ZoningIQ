from __future__ import annotations

import os
import tempfile

import pytest

worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
TEST_DB = os.path.join(tempfile.gettempdir(), f"zoningiq_test_{worker}.db")
if os.path.exists(TEST_DB):
    os.remove(TEST_DB)
os.environ["ZONINGIQ_DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["ZONINGIQ_GEOCODE_ENABLED"] = "false"
os.environ["ZONINGIQ_REQUIRE_API_KEY"] = "false"


@pytest.fixture(scope="session", autouse=True)
def _database():
    from app.data.seed import seed_if_empty
    from app.db import SessionLocal, init_db
    from app.law_registry import seed_law_freshness

    init_db()
    with SessionLocal() as db:
        seed_if_empty(db)
        seed_law_freshness(db)
