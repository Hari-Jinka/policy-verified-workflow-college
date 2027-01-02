"""Engine management. DATABASE_URL (PostgreSQL) wins; otherwise a local SQLite file at DB_PATH."""
import os
from contextlib import contextmanager

from sqlalchemy import create_engine, inspect, text

from .schema import metadata

_engines = {}


def database_url():
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        return url
    path = os.getenv("DB_PATH", "data/app.db")
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    return f"sqlite:///{path}"


def database_label():
    """Safe to print: no password."""
    url = database_url()
    if url.startswith("sqlite"):
        return url
    from sqlalchemy.engine import make_url
    return make_url(url).render_as_string(hide_password=True)


def _add_missing_columns(engine):
    """Tiny additive migration: databases created by an older version get the new columns."""
    insp = inspect(engine)
    for table in metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        have = {c["name"] for c in insp.get_columns(table.name)}
        for col in table.columns:
            if col.name not in have:
                ddl = col.type.compile(dialect=engine.dialect)
                with engine.begin() as con:
                    con.execute(text(f'ALTER TABLE {table.name} ADD COLUMN {col.name} {ddl}'))


def get_engine():
    url = database_url()
    eng = _engines.get(url)
    if eng is None:
        kwargs = {"pool_pre_ping": True}
        if url.startswith("sqlite"):
            kwargs["connect_args"] = {"timeout": 30}
        eng = create_engine(url, **kwargs)
        metadata.create_all(eng)
        _add_missing_columns(eng)
        _engines[url] = eng
    return eng


@contextmanager
def connect():
    """One transaction: commits on success, rolls back on error."""
    with get_engine().begin() as con:
        yield con
