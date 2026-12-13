#!/usr/bin/env bash
# Starts DefectDojo on the lab VM (on demand: ~1.5 GB RAM). UI/API: http://<vm>:8080
# Secrets are generated locally on first start into .env (git-ignored, mode 600), never committed.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  umask 077
  rnd() { head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c "$1"; }
  cat > .env <<EOF
DD_SECRET_KEY=$(rnd 50)
DD_CREDENTIAL_AES_256_KEY=$(rnd 32)
DD_DB_PASSWORD=$(rnd 24)
DD_ADMIN_PASSWORD=$(rnd 20)
EOF
  echo ".env created (admin password inside)"
fi

docker compose up -d
echo "waiting for DefectDojo..."
for _ in $(seq 1 90); do
  curl -fsS -o /dev/null http://127.0.0.1:8080/login && { echo "DefectDojo is up: http://$(hostname -I | awk '{print $1}'):8080  (user: admin, password: see tools/defectdojo/.env)"; exit 0; }
  sleep 5
done
echo "DefectDojo did not become ready"; docker compose logs --tail 30; exit 1
