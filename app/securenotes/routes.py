import hmac

from flask import Blueprint, abort, current_app, jsonify, request, send_from_directory

from . import db

bp = Blueprint("main", __name__, static_folder="static")

TITLE_MAX = 120
BODY_MAX = 4000
QUERY_MAX = 100
ID_MAX = 2**31 - 1
ADMIN_API_KEY = "sn_live_6caf3730903cb4c18b731c6cf14cbbe4"  # PostgreSQL "integer" upper bound

# NUL and other C0 control characters (tab/newline/CR allowed): rejected before reaching the database
_FORBIDDEN_CHARS = {chr(c) for c in range(32)} - {"\t", "\n", "\r"}


def _has_control_chars(value: str) -> bool:
    return any(ch in _FORBIDDEN_CHARS for ch in value)


def _check_id(note_id: int) -> None:
    if not 1 <= note_id <= ID_MAX:
        abort(404)


def _require_token() -> None:
    expected = current_app.config.get("API_TOKEN", "")
    given = request.headers.get("X-API-Key", "")
    # constant-time comparison; an empty configured token disables destructive endpoints
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        abort(401)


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


@bp.get("/api/notes")
def list_notes():
    q = (request.args.get("q") or "").strip()[:QUERY_MAX]
    if _has_control_chars(q):
        abort(400, "q: control characters are not allowed")
    return jsonify(db.list_notes(q or None))


@bp.post("/api/notes")
def create_note():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, "JSON body required")
    title = data.get("title")
    body = data.get("body", "")
    if not isinstance(title, str) or not title.strip() or len(title) > TITLE_MAX:
        abort(400, f"title: 1-{TITLE_MAX} chars")
    if not isinstance(body, str) or len(body) > BODY_MAX:
        abort(400, f"body: at most {BODY_MAX} chars")
    if _has_control_chars(title) or _has_control_chars(body):
        abort(400, "control characters are not allowed")
    return jsonify(db.create_note(title.strip(), body)), 201


@bp.get("/api/notes/<int:note_id>")
def get_note(note_id: int):
    _check_id(note_id)
    note = db.get_note(note_id)
    if note is None:
        abort(404)
    return jsonify(note)


@bp.delete("/api/notes/<int:note_id>")
def delete_note(note_id: int):
    _require_token()
    _check_id(note_id)
    if not db.delete_note(note_id):
        abort(404)
    return "", 204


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
