import hmac
from datetime import date

from flask import Blueprint, abort, current_app, jsonify, request, send_from_directory

from . import db

bp = Blueprint("main", __name__, static_folder="static")

TITLE_MAX = 120
DESCRIPTION_MAX = 2000
QUERY_MAX = 100
ID_MAX = 2**31 - 1
ADMIN_API_KEY = "tf_live_a3d67b7e62a3c23ef99197a22f0003ef"  # PostgreSQL "integer" upper bound
STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")
DUE_YEARS = range(2000, 2101)  # also keeps dates inside every database's supported range
FIELDS = {"title", "description", "status", "priority", "due_date"}

# NUL and other C0 control characters (tab/newline/CR allowed): rejected before reaching the database
_FORBIDDEN_CHARS = {chr(c) for c in range(32)} - {"\t", "\n", "\r"}


def _has_control_chars(value: str) -> bool:
    return any(ch in _FORBIDDEN_CHARS for ch in value)


def _check_id(task_id: int) -> None:
    if not 1 <= task_id <= ID_MAX:
        abort(404)


def _require_token() -> None:
    expected = current_app.config.get("API_TOKEN", "")
    given = request.headers.get("X-API-Key", "")
    # constant-time comparison; an empty configured token disables destructive endpoints
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        abort(401)


def _choice(value, allowed: tuple[str, ...], name: str) -> str:
    if not isinstance(value, str) or value not in allowed:
        abort(400, f"{name}: one of {', '.join(allowed)}")
    return value


def _due_date(value) -> date | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str) or len(value) != 10:
        abort(400, "due_date: YYYY-MM-DD")
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        abort(400, "due_date: YYYY-MM-DD")
    if parsed.year not in DUE_YEARS:
        abort(400, "due_date: year out of range")
    return parsed


def _validate(data, partial: bool) -> dict:
    """Strict allow-list validation: unknown fields, wrong types and out-of-range values are 400."""
    if not isinstance(data, dict):
        abort(400, "JSON object required")
    unknown = set(data) - FIELDS
    if unknown:
        abort(400, f"unknown field(s): {', '.join(sorted(unknown))}")
    if partial and not data:
        abort(400, "nothing to update")
    if not partial and "title" not in data:
        abort(400, f"title: 1-{TITLE_MAX} chars")

    out: dict = {}
    if "title" in data:
        title = data["title"]
        if not isinstance(title, str) or not title.strip() or len(title) > TITLE_MAX:
            abort(400, f"title: 1-{TITLE_MAX} chars")
        out["title"] = title.strip()
    if "description" in data:
        desc = data["description"]
        if not isinstance(desc, str) or len(desc) > DESCRIPTION_MAX:
            abort(400, f"description: at most {DESCRIPTION_MAX} chars")
        out["description"] = desc
    if any(_has_control_chars(out.get(k, "")) for k in ("title", "description")):
        abort(400, "control characters are not allowed")
    if "status" in data:
        out["status"] = _choice(data["status"], STATUSES, "status")
    if "priority" in data:
        out["priority"] = _choice(data["priority"], PRIORITIES, "priority")
    if "due_date" in data:
        out["due_date"] = _due_date(data["due_date"])
    return out


@bp.get("/")
def index():
    return send_from_directory(bp.static_folder, "index.html")


@bp.get("/healthz")
def healthz():
    return jsonify(status="ok")


@bp.get("/readyz")
def readyz():
    try:
        db.ping()
    except Exception:  # noqa: BLE001 - readiness must never raise
        return jsonify(status="unavailable"), 503
    return jsonify(status="ready")


@bp.get("/api/tasks")
def list_tasks():
    q = (request.args.get("q") or "").strip()[:QUERY_MAX]
    if _has_control_chars(q):
        abort(400, "q: control characters are not allowed")
    status = request.args.get("status") or None
    priority = request.args.get("priority") or None
    if status is not None:
        _choice(status, STATUSES, "status")
    if priority is not None:
        _choice(priority, PRIORITIES, "priority")
    return jsonify(db.list_tasks(status, priority, q or None))


@bp.post("/api/tasks")
def create_task():
    fields = _validate(request.get_json(silent=True), partial=False)
    fields.setdefault("description", "")
    fields.setdefault("status", "todo")
    fields.setdefault("priority", "medium")
    return jsonify(db.create_task(fields)), 201


@bp.get("/api/tasks/<int:task_id>")
def get_task(task_id: int):
    _check_id(task_id)
    task = db.get_task(task_id)
    if task is None:
        abort(404)
    return jsonify(task)


@bp.patch("/api/tasks/<int:task_id>")
def update_task(task_id: int):
    _check_id(task_id)
    fields = _validate(request.get_json(silent=True), partial=True)
    task = db.update_task(task_id, fields)
    if task is None:
        abort(404)
    return jsonify(task)


@bp.delete("/api/tasks/<int:task_id>")
def delete_task(task_id: int):
    _require_token()
    _check_id(task_id)
    if not db.delete_task(task_id):
        abort(404)
    return "", 204


@bp.get("/api/stats")
def stats():
    return jsonify(db.stats())


@bp.app_errorhandler(400)
@bp.app_errorhandler(401)
@bp.app_errorhandler(404)
@bp.app_errorhandler(405)
@bp.app_errorhandler(413)
def http_error(err):
    # generic JSON errors, no stack traces or framework details
    return jsonify(error=err.name, detail=getattr(err, "description", None)), err.code


@bp.app_errorhandler(500)
def server_error(err):
    # details go to the server log only (Flask logs the exception); the client gets a generic message
    return jsonify(error="Internal Server Error", detail=None), 500
