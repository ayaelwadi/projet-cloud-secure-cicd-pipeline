import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from securenotes import create_app
from securenotes.db import metadata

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


def test_health_and_ready(client):
    assert client.get("/healthz").json == {"status": "ok"}
    assert client.get("/readyz").json == {"status": "ready"}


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
    assert client.get("/api/notes").json == []


def test_index_served(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"SecureNotes" in res.data


def test_security_headers(client):
    h = client.get("/").headers
    assert "default-src 'none'" in h["Content-Security-Policy"]
    assert h["X-Content-Type-Options"] == "nosniff"
    assert h["X-Frame-Options"] == "DENY"


def test_create_get_list(client):
    res = client.post("/api/notes", json={"title": "Hello", "body": "World"})
    assert res.status_code == 201
    note_id = res.json["id"]
    assert client.get(f"/api/notes/{note_id}").json["title"] == "Hello"
    assert [n["id"] for n in client.get("/api/notes").json] == [note_id]


def test_search_is_parameterized(client):
    client.post("/api/notes", json={"title": "alpha", "body": "x"})
    client.post("/api/notes", json={"title": "beta", "body": "y"})
    assert [n["title"] for n in client.get("/api/notes?q=alp").json] == ["alpha"]
    # classic SQL injection payload must be treated as plain text
    assert client.get("/api/notes?q=' OR '1'='1").json == []


@pytest.mark.parametrize(
    "payload",
    [None, {"title": ""}, {"title": "x" * 121}, {"title": 1}, {"title": "ok", "body": "x" * 4001}],
)
def test_create_validation(client, payload):
    res = client.post("/api/notes", json=payload) if payload is not None else client.post("/api/notes", data="nope")
    assert res.status_code == 400


def test_delete_requires_token(client):
    note_id = client.post("/api/notes", json={"title": "t"}).json["id"]
    assert client.delete(f"/api/notes/{note_id}").status_code == 401
    assert client.delete(f"/api/notes/{note_id}", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.delete(f"/api/notes/{note_id}", headers={"X-API-Key": TOKEN}).status_code == 204
    assert client.get(f"/api/notes/{note_id}").status_code == 404


def test_delete_disabled_without_configured_token():
    app = create_app({"DATABASE_URL": DB_URL, "API_TOKEN": ""})
    c = app.test_client()
    note_id = c.post("/api/notes", json={"title": "t"}).json["id"]
    assert c.delete(f"/api/notes/{note_id}", headers={"X-API-Key": ""}).status_code == 401


def test_config_from_mounted_secret_files(tmp_path, monkeypatch):
    from securenotes import _database_url, _secret

    (tmp_path / "pw").write_text("p@ss/word\n")
    (tmp_path / "tok").write_text("file-token\n")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_HOST", "db")
    monkeypatch.setenv("DB_PASSWORD_FILE", str(tmp_path / "pw"))
    monkeypatch.setenv("API_TOKEN_FILE", str(tmp_path / "tok"))
    assert _database_url() == "postgresql+psycopg://securenotes:p%40ss%2Fword@db:5432/securenotes"
    assert _secret("API_TOKEN") == "file-token"
    monkeypatch.delenv("DB_HOST")
    assert _database_url().startswith("sqlite")


# --- regressions found by OWASP ZAP against PostgreSQL (SQLite did not reproduce them) ---


@pytest.mark.parametrize("q", ["\x00", "a\x00b", "\x1b[31m"])
def test_search_rejects_control_chars(client, q):
    assert client.get("/api/notes", query_string={"q": q}).status_code == 400


@pytest.mark.parametrize("field", ["title", "body"])
def test_create_rejects_nul_byte(client, field):
    payload = {"title": "ok", "body": "ok"} | {field: "bad\x00value"}
    assert client.post("/api/notes", json=payload).status_code == 400


def test_multiline_body_still_allowed(client):
    assert client.post("/api/notes", json={"title": "t", "body": "line1\nline2\tok"}).status_code == 201


@pytest.mark.parametrize("note_id", [0, 2**31, 1198909341003702104])
def test_out_of_range_ids_are_404(client, note_id):
    assert client.get(f"/api/notes/{note_id}").status_code == 404
    assert client.delete(f"/api/notes/{note_id}", headers={"X-API-Key": TOKEN}).status_code == 404


def test_json_escapes_html_characters(client):
    client.post("/api/notes", json={"title": "<script>alert(1)</script>", "body": "a & b's"})
    raw = client.get("/api/notes").get_data(as_text=True)
    assert "<script>" not in raw and "&" not in raw and "'" not in raw
    assert "\\u003cscript\\u003e" in raw
    # still the same data once parsed
    assert client.get("/api/notes").json[0]["title"] == "<script>alert(1)</script>"


def test_unhandled_error_is_generic_json(client, monkeypatch):
    from securenotes import db

    def boom(*_a, **_k):
        raise RuntimeError("database exploded with secret details")

    monkeypatch.setattr(db, "list_notes", boom)
    client.application.config["PROPAGATE_EXCEPTIONS"] = False
    res = client.get("/api/notes")
    assert res.status_code == 500
    assert res.json == {"error": "Internal Server Error", "detail": None}
    assert b"secret details" not in res.data


def test_errors_are_generic_json(client):
    res = client.get("/api/notes/999")
    assert res.status_code == 404
    assert res.json["error"] == "Not Found"
    assert b"Traceback" not in res.data
