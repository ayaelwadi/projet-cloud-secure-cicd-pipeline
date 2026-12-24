#!/usr/bin/env bash
# Demo: opens a PR that deliberately introduces 4 classic flaws, so the pipeline blocks it.
# Revert the commit (git revert HEAD) to show the fix path. Never merge this branch.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

BRANCH="demo/vulnerable-$(date +%Y%m%d-%H%M)"
git switch -c "$BRANCH" origin/main

python3 - <<'PY'
from pathlib import Path

# 1) SQL injection: f-string SQL in sqlalchemy.text()
p = Path("app/taskflow/db.py")
s = p.read_text()
SIG = (
    "def list_tasks(\n"
    "    status: str | None = None, priority: str | None = None, query: str | None = None, limit: int = 200\n"
    ") -> list[dict]:"
)
assert SIG in s, "list_tasks signature not found"
s = s.replace(
    SIG,
    '''def search_raw(query: str) -> list[dict]:
    import sqlalchemy

    with engine().connect() as conn:
        rows = conn.execute(sqlalchemy.text(f"SELECT * FROM tasks WHERE title LIKE '%{query}%'"))
        return [_row(r) for r in rows]


''' + SIG,
)
p.write_text(s)

# 2) hard-coded credential: a random value generated now (no secret-like literal is stored in this repo)
import secrets
p = Path("app/taskflow/routes.py")
s = p.read_text()
s = s.replace("ID_MAX = 2**31 - 1", f'ID_MAX = 2**31 - 1\nADMIN_API_KEY = "tf_live_{secrets.token_hex(16)}"')
p.write_text(s)

# 3) vulnerable dependency (HIGH CVEs with fixes available), hash-pinned like the others
p = Path("app/requirements.txt")
p.write_text(p.read_text() + (
    "requests==2.19.1 \\\n"
    "    --hash=sha256:63b52e3c866428a224f97cab011de738c36aec0185aa91cfacd418b5d58911d1 \\\n"
    "    --hash=sha256:ec22d826a36ed72a7358ff3fe56cbd4ba69dd7a6718ffd450ff0e9df7a47ce6a\n"
))

# 4) container runs as root
p = Path("Dockerfile")
p.write_text(p.read_text().replace("USER 10001:10001\n", ""))
PY

git add -A
# --no-verify: skips the local pre-commit hooks on purpose, to show that the CI is the enforcement
# point (local hooks are a convenience and can always be bypassed).
git commit -m "demo: deliberately vulnerable change (SQLi, hard-coded key, vulnerable dep, root container)" --no-verify
git push -u origin "$BRANCH"
gh pr create --base main --head "$BRANCH" \
  --title "DEMO - vulnerable change (must be blocked)" \
  --body "Demonstration PR: introduces SQL injection, a hard-coded API key, a vulnerable dependency and a root container. The pipeline must block it. **Do not merge.**"
