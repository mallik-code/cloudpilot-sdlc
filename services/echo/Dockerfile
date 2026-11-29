# syntax=docker/dockerfile:1.7
# Multi-stage build: uv resolves the locked dependencies in a builder stage, and the
# runtime image gets only the virtualenv. No compilers, no uv, runs as a non-root user.

FROM ghcr.io/astral-sh/uv:0.13.10 AS uv

FROM python:3.13-slim AS builder
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app

# Dependencies first: this layer stays cached until pyproject.toml/uv.lock change.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.13-slim AS runtime
# Harden the runtime image:
# - apply Debian security updates published after the base image was built
# - remove pip/ensurepip: never used at runtime, and they bundle their own libraries
#   (msgpack, urllib3, ...) that show up as vulnerabilities in image scans
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* \
    && rm -rf /usr/local/lib/python3.13/site-packages/pip \
              /usr/local/lib/python3.13/site-packages/pip-*.dist-info \
              /usr/local/lib/python3.13/ensurepip \
              /usr/local/bin/pip* \
    && useradd --create-home --uid 10001 app
COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8080

# Build provenance, baked into the image so /version reports what is actually running
# wherever the image is promoted. Declared last so the layers above stay cacheable.
ARG GIT_SHA=unknown
ARG BUILD_TIME=unknown
ENV GIT_SHA=$GIT_SHA \
    BUILD_TIME=$BUILD_TIME
USER app
EXPOSE 8080
CMD ["python", "-m", "echo_service"]
