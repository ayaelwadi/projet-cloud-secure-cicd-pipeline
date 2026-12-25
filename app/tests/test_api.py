import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier

import pytest
from sqlalchemy.exc import OperationalError

from taskflow import create_app
from taskflow.db import metadata

TOKEN = "test-token-not-a-secret"
# CI also runs the suite against a real PostgreSQL (service container): engine-specific
# behaviour (NUL bytes, integer bounds...) is then caught at PR time, not only by DAST.
DB_URL = os.environ.get("TEST_DATABASE_URL", "sqlite+pysqlite:///:memory:")


@pytest.fixture()
def client():
    app = create_app({"DATABASE_URL": DB_URL, "API_TOKEN": TOKEN, "TESTING": True})
    engine = app.extensions["engine"]
    metadata.drop_all(engine)
    metadata.create_all(engine)
    return app.test_client()


def new_task(client, **fields):
    res = client.post("/api/tasks", json={"title": "Task"} | fields)
    assert res.status_code == 201, res.json
    return res.json


# --- health, UI, headers ---


def test_health_and_ready(client):
    assert client.get("/healthz").json == {"status": "ok"}
    assert client.get("/readyz").json == {"status": "ready"}


def test_ready_reports_database_failure(client, monkeypatch):
    from taskflow import db

    def down():
        raise RuntimeError("db down")

    monkeypatch.setattr(db, "ping", down)
    res = client.get("/readyz")
    assert res.status_code == 503
    assert res.json == {"status": "unavailable"}


def test_index_served(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"TaskFlow" in res.data


def test_security_headers(client):
    h = client.get("/").headers
    assert "default-src 'none'" in h["Content-Security-Policy"]
    assert h["X-Content-Type-Options"] == "nosniff"
    assert h["X-Frame-Options"] == "DENY"
    assert h["Cache-Control"] == "no-store"


# --- CRUD ---


def test_create_with_defaults_get_and_list(client):
    task = new_task(client, title="Write report")
    assert task["status"] == "todo"
    assert task["priority"] == "medium"
    assert task["description"] == ""
    assert task["due_date"] is None
    assert client.get(f"/api/tasks/{task['id']}").json["title"] == "Write report"
    assert [t["id"] for t in client.get("/api/tasks").json] == [task["id"]]


def test_create_with_all_fields(client):
    task = new_task(
        client, title="Deploy", description="to staging", status="in_progress", priority="high", due_date="2030-06-15"
    )
    assert (task["status"], task["priority"], task["due_date"]) == ("in_progress", "high", "2030-06-15")


def test_update_moves_task_and_keeps_other_fields(client):
    task = new_task(client, title="Review", priority="low")
    res = client.patch(f"/api/tasks/{task['id']}", json={"status": "done"})
    assert res.status_code == 200
    assert (res.json["status"], res.json["priority"], res.json["title"]) == ("done", "low", "Review")
    res = client.patch(f"/api/tasks/{task['id']}", json={"due_date": "2031-01-02", "title": "  Reviewed  "})
    assert (res.json["due_date"], res.json["title"]) == ("2031-01-02", "Reviewed")
    assert client.patch(f"/api/tasks/{task['id']}", json={"due_date": None}).json["due_date"] is None


def test_update_unknown_task_is_404(client):
    assert client.patch("/api/tasks/999", json={"status": "done"}).status_code == 404


def test_filters_and_search_are_parameterized(client):
    new_task(client, title="alpha", priority="high")
    new_task(client, title="beta", description="contains alpha", status="done")
    new_task(client, title="gamma", priority="low")
    assert [t["title"] for t in client.get("/api/tasks?q=alp").json] == ["beta", "alpha"]
    assert [t["title"] for t in client.get("/api/tasks?priority=high").json] == ["alpha"]
    assert [t["title"] for t in client.get("/api/tasks?status=done").json] == ["beta"]
    # classic SQL injection payload must be treated as plain text
    assert client.get("/api/tasks?q=' OR '1'='1").json == []


@pytest.mark.parametrize("query", ["status=open", "priority=urgent", "status=' OR 1=1--"])
def test_invalid_filters_rejected(client, query):
    assert client.get(f"/api/tasks?{query}").status_code == 400


def test_stats(client):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    new_task(client, title="late", due_date=yesterday)
    new_task(client, title="late but done", due_date=yesterday, status="done")
    new_task(client, title="doing", status="in_progress", due_date="2099-01-01")
    assert client.get("/api/stats").json == {"todo": 1, "in_progress": 1, "done": 1, "total": 3, "overdue": 1}


# --- validation ---


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 121},
        {"title": 1},
        {"title": "ok", "description": "x" * 2001},
        {"title": "ok", "description": 5},
        {"title": "ok", "status": "blocked"},
        {"title": "ok", "priority": "urgent"},
        {"title": "ok", "priority": None},
        {"title": "ok", "due_date": "15/06/2030"},
        {"title": "ok", "due_date": "2030-02-30"},
        {"title": "ok", "due_date": "1899-01-01"},
        {"title": "ok", "due_date": 20300615},
        {"title": "ok", "owner": "admin"},
    ],
)
def test_create_validation(client, payload):
    res = client.post("/api/tasks", json=payload) if payload is not None else client.post("/api/tasks", data="nope")
    assert res.status_code == 400


@pytest.mark.parametrize("payload", [{}, {"status": "archived"}, {"id": 5}, {"title": ""}, ["done"]])
def test_update_validation(client, payload):
    task = new_task(client)
    assert client.patch(f"/api/tasks/{task['id']}", json=payload).status_code == 400


def test_empty_due_date_means_none(client):
    assert new_task(client, due_date="")["due_date"] is None


# --- authorization ---


def test_delete_requires_token(client):
    task_id = new_task(client)["id"]
    assert client.delete(f"/api/tasks/{task_id}").status_code == 401
    assert client.delete(f"/api/tasks/{task_id}", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.delete(f"/api/tasks/{task_id}", headers={"X-API-Key": TOKEN}).status_code == 204
    assert client.get(f"/api/tasks/{task_id}").status_code == 404
    assert client.delete(f"/api/tasks/{task_id}", headers={"X-API-Key": TOKEN}).status_code == 404


def test_delete_disabled_without_configured_token():
    app = create_app({"DATABASE_URL": DB_URL, "API_TOKEN": ""})
    c = app.test_client()
    task_id = c.post("/api/tasks", json={"title": "t"}).json["id"]
    assert c.delete(f"/api/tasks/{task_id}", headers={"X-API-Key": ""}).status_code == 401


# --- configuration and startup ---


def test_config_from_mounted_secret_files(tmp_path, monkeypatch):
    from taskflow import _database_url, _secret

    (tmp_path / "pw").write_text("p@ss/word\n")
    (tmp_path / "tok").write_text("file-token\n")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_HOST", "db")
    monkeypatch.setenv("DB_PASSWORD_FILE", str(tmp_path / "pw"))
    monkeypatch.setenv("API_TOKEN_FILE", str(tmp_path / "tok"))
    assert _database_url() == "postgresql+psycopg://taskflow:p%40ss%2Fword@db:5432/taskflow"
    assert _secret("API_TOKEN") == "file-token"
    monkeypatch.delenv("DB_HOST")
    assert _database_url().startswith("sqlite")


def test_startup_waits_for_database(monkeypatch):
    """The pod may start before PostgreSQL: the schema creation is retried instead of crashing."""
    from taskflow import db

    calls, sleeps = [], []
    real = db.create_schema

    def flaky(engine):
        calls.append(1)
        if len(calls) < 3:
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))
        real(engine)

    monkeypatch.setattr(db, "create_schema", flaky)
    engine = db.create_engine("sqlite+pysqlite:///:memory:")
    db.wait_and_create_schema(engine, timeout=30, sleep=sleeps.append)
    assert len(calls) == 3
    assert sleeps == [0.5, 1.0]


def test_startup_gives_up_after_timeout(monkeypatch):
    from taskflow import db

    def down(engine):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(db, "create_schema", down)
    with pytest.raises(OperationalError):
        db.wait_and_create_schema(db.create_engine("sqlite+pysqlite:///:memory:"), timeout=0, sleep=lambda _: None)


@pytest.mark.skipif(not DB_URL.startswith("postgresql"), reason="needs a database shared between processes")
def test_concurrent_startup_on_empty_database(client):
    """Gunicorn workers start together: none may crash because another one created the table first."""
    workers = 8
    barrier = Barrier(workers)

    def start(_):
        barrier.wait(timeout=30)
        create_app({"DATABASE_URL": DB_URL, "TESTING": True}).extensions["engine"].dispose()

    metadata.drop_all(client.application.extensions["engine"])
    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(start, range(workers)))  # re-raises any startup error
    assert client.get("/api/tasks").json == []


# --- regressions found by OWASP ZAP against PostgreSQL (SQLite did not reproduce them) ---


@pytest.mark.parametrize("q", ["\x00", "a\x00b", "\x1b[31m"])
def test_search_rejects_control_chars(client, q):
    assert client.get("/api/tasks", query_string={"q": q}).status_code == 400


@pytest.mark.parametrize("field", ["title", "description"])
def test_create_and_update_reject_nul_byte(client, field):
    payload = {"title": "ok", "description": "ok"} | {field: "bad\x00value"}
    assert client.post("/api/tasks", json=payload).status_code == 400
    task = new_task(client)
    assert client.patch(f"/api/tasks/{task['id']}", json={field: "bad\x00value"}).status_code == 400


def test_multiline_description_still_allowed(client):
    assert new_task(client, description="line1\nline2\tok")["description"] == "line1\nline2\tok"


@pytest.mark.parametrize("task_id", [0, 2**31, 1198909341003702104])
def test_out_of_range_ids_are_404(client, task_id):
    assert client.get(f"/api/tasks/{task_id}").status_code == 404
    assert client.patch(f"/api/tasks/{task_id}", json={"status": "done"}).status_code == 404
    assert client.delete(f"/api/tasks/{task_id}", headers={"X-API-Key": TOKEN}).status_code == 404


def test_json_escapes_html_characters(client):
    new_task(client, title="<script>alert(1)</script>", description="a & b's")
    raw = client.get("/api/tasks").get_data(as_text=True)
    assert "<script>" not in raw and "&" not in raw and "'" not in raw
    assert "\\u003cscript\\u003e" in raw
    # still the same data once parsed
    assert client.get("/api/tasks").json[0]["title"] == "<script>alert(1)</script>"


def test_unhandled_error_is_generic_json(client, monkeypatch):
    from taskflow import db

    def boom(*_a, **_k):
        raise RuntimeError("database exploded with secret details")

    monkeypatch.setattr(db, "list_tasks", boom)
    client.application.config["PROPAGATE_EXCEPTIONS"] = False
    res = client.get("/api/tasks")
    assert res.status_code == 500
    assert res.json == {"error": "Internal Server Error", "detail": None}
    assert b"secret details" not in res.data


def test_errors_are_generic_json(client):
    res = client.get("/api/tasks/999")
    assert res.status_code == 404
    assert res.json["error"] == "Not Found"
    assert b"Traceback" not in res.data
    assert client.put("/api/tasks/1", json={}).status_code == 405
