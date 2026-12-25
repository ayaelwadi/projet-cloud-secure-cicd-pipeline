# syntax=docker/dockerfile:1.7
# Base images are pinned by digest (immutable); Dependabot proposes digest updates.
# Alpine (musl): 0 CRITICAL/HIGH CVE vs 56 for python:3.12-slim at the time of choice (Trivy, 2026-12-12)
ARG PYTHON_IMAGE=python:3.12-alpine@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc

# ---- build stage: install pinned, hash-verified dependencies into a venv ----
FROM ${PYTHON_IMAGE} AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY app/requirements.txt .
RUN python -m venv /opt/venv \
 && /opt/venv/bin/pip install --require-hashes --no-deps -r requirements.txt \
 && /opt/venv/bin/pip uninstall -y pip

# ---- runtime stage: no build tools, non-root user, read-only friendly ----
FROM ${PYTHON_IMAGE}
LABEL org.opencontainers.image.source="https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline" \
      org.opencontainers.image.title="taskflow" \
      org.opencontainers.image.licenses="MIT"
# Non-root user; apk and pip are removed (no package manager at runtime) but its database
# (/lib/apk/db) is kept so Trivy/Syft can still inventory OS packages for scans and the SBOM.
# Security fixes published by Alpine after the base image was built are applied first.
RUN apk upgrade --no-cache \
 && addgroup -S -g 10001 app \
 && adduser -S -D -H -u 10001 -G app -h /app -s /sbin/nologin app \
 && rm -f /sbin/apk \
 && rm -rf /usr/local/lib/python3.12/site-packages/pip* /usr/local/bin/pip*
COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
COPY app/taskflow ./taskflow
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"]
# --no-control-socket: gunicorn >= 26 opens a runtime management socket by default; not needed
# here (smaller attack surface) and it cannot be created on the read-only root filesystem anyway.
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--worker-tmp-dir", "/tmp", \
     "--no-control-socket", "--access-logfile", "-", "--forwarded-allow-ips", "*", "taskflow.wsgi:app"]
