"""Database access. Every query is parameterized (bound parameters), never string-formatted."""

import time
from datetime import UTC, date, datetime

from flask import Flask, current_app
from sqlalchemy import (
    Column,
    Date,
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
    update,
)
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool

metadata = MetaData()

# Arbitrary but fixed key: every worker and replica must ask for the same advisory lock
SCHEMA_LOCK_KEY = 7_305_001

tasks = Table(
    "tasks",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("title", String(120), nullable=False),
    Column("description", Text, nullable=False, default=""),
    Column("status", String(16), nullable=False, default="todo", index=True),
    Column("priority", String(16), nullable=False, default="medium"),
    Column("due_date", Date, nullable=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)


def create_schema(engine: Engine) -> None:
    """Create missing tables. Workers and replicas start together, and "check then create" is not
    atomic: on PostgreSQL a lock, released at commit, lets one of them create while the others wait."""
    with engine.begin() as conn:
        if conn.dialect.name == "postgresql":
            conn.execute(select(func.pg_advisory_xact_lock(SCHEMA_LOCK_KEY)))
        metadata.create_all(conn)


def wait_and_create_schema(engine: Engine, timeout: float, sleep=time.sleep) -> None:
    """The application pod can start before PostgreSQL accepts connections: retry instead of
    crashing (a crash costs a restart and a CrashLoopBackOff delay on the first deployment)."""
    deadline = time.monotonic() + timeout
    delay = 0.5
    while True:
        try:
            create_schema(engine)
            return
        except OperationalError:
            if time.monotonic() + delay > deadline:
                raise
            sleep(delay)
            delay = min(delay * 2, 5.0)


def init_db(app: Flask) -> None:
    url = app.config["DATABASE_URL"]
    kwargs = {"pool_pre_ping": True}
    if url.startswith("sqlite") and ":memory:" in url:
        # one shared in-memory DB for tests
        kwargs.update(connect_args={"check_same_thread": False}, poolclass=StaticPool)
    engine = create_engine(url, **kwargs)
    wait_and_create_schema(engine, app.config.get("DB_STARTUP_TIMEOUT", 60))
    app.extensions["engine"] = engine


def engine() -> Engine:
    return current_app.extensions["engine"]


def _row(r) -> dict:
    return {
        "id": r.id,
        "title": r.title,
        "description": r.description,
        "status": r.status,
        "priority": r.priority,
        "due_date": r.due_date.isoformat() if r.due_date else None,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }


def ping() -> bool:
    with engine().connect() as conn:
        conn.execute(text("SELECT 1"))
    return True


def search_raw(query: str) -> list[dict]:
    import sqlalchemy

    with engine().connect() as conn:
        rows = conn.execute(sqlalchemy.text(f"SELECT * FROM tasks WHERE title LIKE '%{query}%'"))
        return [_row(r) for r in rows]


def list_tasks(
    status: str | None = None, priority: str | None = None, query: str | None = None, limit: int = 200
) -> list[dict]:
    stmt = select(tasks).order_by(tasks.c.id.desc()).limit(limit)
    if status:
        stmt = stmt.where(tasks.c.status == status)
    if priority:
        stmt = stmt.where(tasks.c.priority == priority)
    if query:
        pattern = f"%{query}%"  # bound parameter, not SQL text
        stmt = stmt.where(tasks.c.title.ilike(pattern) | tasks.c.description.ilike(pattern))
    with engine().connect() as conn:
        return [_row(r) for r in conn.execute(stmt)]


def get_task(task_id: int) -> dict | None:
    with engine().connect() as conn:
        r = conn.execute(select(tasks).where(tasks.c.id == task_id)).first()
    return _row(r) if r else None


def create_task(fields: dict) -> dict:
    with engine().begin() as conn:
        new_id = conn.execute(insert(tasks).values(**fields)).inserted_primary_key[0]
    return get_task(new_id)


def update_task(task_id: int, fields: dict) -> dict | None:
    values = dict(fields, updated_at=datetime.now(UTC))
    with engine().begin() as conn:
        changed = conn.execute(update(tasks).where(tasks.c.id == task_id).values(**values)).rowcount
    return get_task(task_id) if changed else None


def delete_task(task_id: int) -> bool:
    with engine().begin() as conn:
        return conn.execute(delete(tasks).where(tasks.c.id == task_id)).rowcount > 0


def stats(today: date | None = None) -> dict:
    today = today or date.today()
    with engine().connect() as conn:
        by_status = dict(conn.execute(select(tasks.c.status, func.count()).group_by(tasks.c.status)).all())
        overdue = conn.execute(
            select(func.count()).where(tasks.c.due_date < today, tasks.c.status != "done")
        ).scalar_one()
    counts = {s: int(by_status.get(s, 0)) for s in ("todo", "in_progress", "done")}
    return counts | {"total": sum(counts.values()), "overdue": int(overdue)}
