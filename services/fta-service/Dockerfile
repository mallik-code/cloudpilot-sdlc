# syntax=docker/dockerfile:1.7
# Multi-stage build: uv resolves locked dependencies in a builder stage; the runtime
# image gets the virtualenv plus the source and its read-only data (rules, HS list,
# Q&A corpus). No compilers, no uv, runs as a non-root user.

FROM ghcr.io/astral-sh/uv:0.13.10 AS uv

FROM python:3.13-slim AS builder
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /srv
# Dependencies only: this layer stays cached until pyproject.toml/uv.lock change.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.13-slim AS runtime
# Apply Debian security updates; remove pip/ensurepip (unused at runtime, and they
# bundle libraries that show up in image scans).
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && rm -rf /usr/local/lib/python3.13/site-packages/pip \
              /usr/local/lib/python3.13/site-packages/pip-*.dist-info \
              /usr/local/lib/python3.13/ensurepip \
              /usr/local/bin/pip* \
    && useradd --create-home --uid 10001 app
WORKDIR /srv
COPY --from=builder /srv/.venv /srv/.venv
COPY rules ./rules
COPY data ./data
COPY corpus ./corpus
COPY app ./app
ENV PATH="/srv/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8080

# Build provenance, so /version reports what is actually running.
ARG GIT_SHA=unknown
ARG BUILD_TIME=unknown
ENV GIT_SHA=$GIT_SHA \
    BUILD_TIME=$BUILD_TIME
USER app
EXPOSE 8080
CMD ["python", "-m", "app"]
