"""TaskFlow: Kanban-style task board (web UI + REST API + PostgreSQL) used to exercise the DevSecOps pipeline."""

import os
from urllib.parse import quote

from flask import Flask
from flask.json.provider import DefaultJSONProvider

from .db import init_db
from .routes import bp


def _secret(name: str, default: str = "") -> str:
    """Read NAME_FILE (mounted Kubernetes secret) first, then NAME, then default."""
    path = os.environ.get(f"{name}_FILE")
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip()
    return os.environ.get(name, default)


def _database_url() -> str:
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    host = os.environ.get("DB_HOST")
    if not host:
        return "sqlite+pysqlite:///:memory:"
    user = os.environ.get("DB_USER", "taskflow")
    name = os.environ.get("DB_NAME", "taskflow")
    password = quote(_secret("DB_PASSWORD"), safe="")
    return f"postgresql+psycopg://{user}:{password}@{host}:{os.environ.get('DB_PORT', '5432')}/{name}"


class HtmlSafeJSONProvider(DefaultJSONProvider):
    """Escape HTML-significant characters in every JSON response (defense in depth against
    content sniffing / JSON injected into HTML). The JSON stays equivalent for any parser."""

    def dumps(self, obj, **kwargs) -> str:
        out = super().dumps(obj, **kwargs)
        return out.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").replace("'", "\\u0027")


class TaskFlowApp(Flask):
    json_provider_class = HtmlSafeJSONProvider


def create_app(config: dict | None = None) -> Flask:
    app = TaskFlowApp(__name__)
    app.config.update(
        DATABASE_URL=_database_url(),
        API_TOKEN=_secret("API_TOKEN"),
        # Seconds to wait for the database at startup (pods may start before PostgreSQL is ready)
        DB_STARTUP_TIMEOUT=float(os.environ.get("DB_STARTUP_TIMEOUT", "60")),
        MAX_CONTENT_LENGTH=64 * 1024,
        JSON_SORT_KEYS=False,
    )
    if config:
        app.config.update(config)

    init_db(app)
    app.register_blueprint(bp)

    @app.after_request
    def security_headers(resp):
        resp.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "img-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        resp.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        resp.headers["Cross-Origin-Embedder-Policy"] = "require-corp"
        resp.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    return app
