import os

import pytest


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    """Every test gets its own empty database and upload folder, never the developer's real one.

    Default: a fresh SQLite file. To run the same tests on PostgreSQL, set TEST_DATABASE_URL to an
    EMPTY throwaway database (its tables are dropped and re-created before every test)."""
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    test_url = os.getenv("TEST_DATABASE_URL")
    if test_url:
        monkeypatch.setenv("DATABASE_URL", test_url)
        from src.storage.database import get_engine
        from src.storage.schema import metadata
        eng = get_engine()
        metadata.drop_all(eng)
        metadata.create_all(eng)
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
        monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    yield
