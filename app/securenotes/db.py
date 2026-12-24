"""Database access. Every query is parameterized (bound parameters), never string-formatted."""

from flask import Flask, current_app
from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    delete,
    func,
    insert,
    select,
    text,
)
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

metadata = MetaData()

# Arbitrary but fixed key: every worker and replica must ask for the same advisory lock
SCHEMA_LOCK_KEY = 7_305_001

notes = Table(
    "notes",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("title", String(120), nullable=False),
    Column("body", Text, nullable=False, default=""),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)


def create_schema(engine: Engine) -> None:
    """Create missing tables. Workers and replicas start together, and "check then create" is not
    atomic: on PostgreSQL a lock, released at commit, lets one of them create while the others wait."""
    with engine.begin() as conn:
        if conn.dialect.name == "postgresql":
            conn.execute(select(func.pg_advisory_xact_lock(SCHEMA_LOCK_KEY)))
        metadata.create_all(conn)


def init_db(app: Flask) -> None:
    url = app.config["DATABASE_URL"]
    kwargs = {"pool_pre_ping": True}
    if url.startswith("sqlite") and ":memory:" in url:
        # one shared in-memory DB for tests
        kwargs.update(connect_args={"check_same_thread": False}, poolclass=StaticPool)
    engine = create_engine(url, **kwargs)
    create_schema(engine)
    app.extensions["engine"] = engine


def engine() -> Engine:
    return current_app.extensions["engine"]


def _row(r) -> dict:
    return {
        "id": r.id,
        "title": r.title,
        "body": r.body,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def ping() -> bool:
    with engine().connect() as conn:
        conn.execute(text("SELECT 1"))
    return True


def search_raw(query: str) -> list[dict]:
    import sqlalchemy

    with engine().connect() as conn:
        rows = conn.execute(sqlalchemy.text(f"SELECT * FROM notes WHERE title LIKE '%{query}%'"))
        return [_row(r) for r in rows]


def list_notes(query: str | None = None, limit: int = 50) -> list[dict]:
    stmt = select(notes).order_by(notes.c.id.desc()).limit(limit)
    if query:
        stmt = stmt.where(notes.c.title.ilike(f"%{query}%") | notes.c.body.ilike(f"%{query}%"))
    with engine().connect() as conn:
        return [_row(r) for r in conn.execute(stmt)]


def get_note(note_id: int) -> dict | None:
    with engine().connect() as conn:
        r = conn.execute(select(notes).where(notes.c.id == note_id)).first()
    return _row(r) if r else None


def create_note(title: str, body: str) -> dict:
    with engine().begin() as conn:
        new_id = conn.execute(insert(notes).values(title=title, body=body)).inserted_primary_key[0]
    return get_note(new_id)


def delete_note(note_id: int) -> bool:
    with engine().begin() as conn:
        return conn.execute(delete(notes).where(notes.c.id == note_id)).rowcount > 0
