#!/usr/bin/env bash
# Imports the security reports of a pipeline run into DefectDojo (reimport = dedup + auto-close fixed findings).
# Usage: DD_URL=http://10.10.100.135:8080 DD_PASSWORD=... ./scripts/defectdojo-import.sh <run-id> [repo]
#   Offline (reports already downloaded with `gh run download <run-id> -p 'report-*' -D <dir>`):
#   REPORTS_DIR=<dir> BRANCH=<branch> SHA=<sha> DATE=YYYY-MM-DD ./scripts/defectdojo-import.sh <run-id>
# Needs: curl, python3 (JSON), and gh (authenticated, read access) unless REPORTS_DIR is set.
set -euo pipefail

RUN_ID="${1:?run id required (gh run list)}"
REPO="${2:-ayaelwadi/projet-cloud-secure-cicd-pipeline}"
DD_URL="${DD_URL:?DD_URL required}"
DD_USER="${DD_USER:-admin}"
DD_PASSWORD="${DD_PASSWORD:?DD_PASSWORD required}"

if [ -n "${REPORTS_DIR:-}" ]; then
  WORK="$REPORTS_DIR"
  : "${BRANCH:?BRANCH required with REPORTS_DIR}" "${SHA:?SHA required with REPORTS_DIR}" "${DATE:?DATE required with REPORTS_DIR}"
else
  WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
  echo "downloading reports of run $RUN_ID..."
  gh run download "$RUN_ID" -R "$REPO" -D "$WORK" -p 'report-*'
  BRANCH=$(gh run view "$RUN_ID" -R "$REPO" --json headBranch --jq .headBranch)
  SHA=$(gh run view "$RUN_ID" -R "$REPO" --json headSha --jq .headSha)
  DATE=$(gh run view "$RUN_ID" -R "$REPO" --json createdAt --jq '.createdAt[0:10]')
fi

TOKEN=$(curl -fsS -X POST "$DD_URL/api/v2/api-token-auth/" \
          -d "username=$DD_USER" --data-urlencode "password=$DD_PASSWORD" \
        | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')

import() {   # <file> <scan_type> <test_title>
  [ -s "$1" ] || { echo "  skip $3 (no report)"; return; }
  curl -fsS -o /dev/null -X POST "$DD_URL/api/v2/reimport-scan/" \
    -H "Authorization: Token $TOKEN" \
    -F "file=@$1" -F "scan_type=$2" -F "test_title=$3" \
    -F "product_type_name=Web applications" -F "product_name=SecureNotes" \
    -F "engagement_name=CI/CD $BRANCH" -F "auto_create_context=true" \
    -F "deduplication_on_engagement=true" -F "close_old_findings=true" \
    -F "scan_date=$DATE" -F "commit_hash=$SHA" -F "branch_tag=$BRANCH" \
    -F "build_id=$RUN_ID" -F "minimum_severity=Info" -F "active=true" -F "verified=false"
  echo "  imported $3"
}

import "$WORK/report-gitleaks/gitleaks.sarif"       SARIF      "Gitleaks (secrets)"
import "$WORK/report-semgrep/semgrep.sarif"         SARIF      "Semgrep (SAST)"
import "$WORK/report-trivy-fs/trivy-fs.sarif"       SARIF      "Trivy fs (SCA)"
import "$WORK/report-checkov/checkov.sarif"         SARIF      "Checkov (IaC)"
import "$WORK/report-trivy-image/trivy-image.sarif" SARIF      "Trivy image"
import "$WORK/report-zap/baseline.xml"              "ZAP Scan" "ZAP baseline (DAST)"
import "$WORK/report-zap/api.xml"                   "ZAP Scan" "ZAP API scan (DAST)"
echo "done: $DD_URL/product"
