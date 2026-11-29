# echo-service

A FastAPI service that reflects every request back. It is deployed twice on Cloud Run
(`svc-a`, `svc-b`) so GCP load balancer behaviour — routing, rewrites, headers, splits,
failover, CDN, Cloud Armor, IAP — is visible in the response.

## Endpoints

| Path | Purpose |
|---|---|
| `GET /health` | Liveness probe |
| `GET /ready` | Readiness probe (checks dependencies once there are any) |
| `GET /version` | Version, git SHA and build time (set by CI/CD) |
| `ANY /{path}` | Echo: service identity, client IP chain, headers, query, body |
| `GET /docs` | OpenAPI UI |

Probes are `/health` and `/ready`, **not** `/healthz`: Cloud Run reserves some paths ending in `z`.

### Echo query parameters (for LB labs)

| Param | Example | Effect | Lab |
|---|---|---|---|
| `status` | `?status=503` | Respond with that status (200–599, not 204/304) | Outlier detection, custom error pages |
| `delay_ms` | `?delay_ms=3000` | Wait before answering (max 30000) | Timeouts, fault injection |
| `cache_control` | `?cache_control=public,max-age=60` | Set `Cache-Control` (default `no-store`) | Cloud CDN |

Each response also has the headers `x-echo-service`, `x-echo-revision` and `x-echo-region`, so `curl -I` shows which backend served it.

## Configuration (environment variables)

| Variable | Default | Notes |
|---|---|---|
| `K_SERVICE` / `SERVICE_NAME` | `echo-local` | Cloud Run sets `K_SERVICE` |
| `K_REVISION` | `local` | Cloud Run sets it |
| `REGION` | metadata server | Looked up automatically on Cloud Run |
| `GOOGLE_CLOUD_PROJECT` | metadata server | Used to correlate logs with traces |
| `FAIL_RATE` | `0.0` | Fraction of requests answered with 503 |
| `LOG_LEVEL` | `INFO` | |
| `MAX_ECHO_BODY_BYTES` | `65536` | Bodies larger than this are truncated in the echo |
| `GIT_SHA`, `BUILD_TIME` | `unknown` | Injected by CI/CD later |

## Develop

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync                                                     # create .venv with dev tools
uv run uvicorn --factory echo_service.main:create_app --reload --port 8080
curl -s "localhost:8080/orders/42?status=201" -H "X-Canary: true"

uv run pytest                     # tests + coverage gate (90%)
uv run ruff check . && uv run ruff format --check .
uv run mypy src
```

## Container

```bash
docker build -t echo-service .
docker run --rm -p 8080:8080 -e SERVICE_NAME=svc-a -e REGION=local echo-service
```

## Deploy to Cloud Run

`--source .` builds this Dockerfile with Cloud Build. Ingress is limited to the load balancer.

```bash
gcloud run deploy svc-a --source . --region=us-central1 \
  --ingress=internal-and-cloud-load-balancing --allow-unauthenticated --project=$PROJECT_ID
```

## Layout

```
src/echo_service/
  main.py              app factory: lifespan, middleware, routers
  __main__.py          container entrypoint (reads PORT)
  core/                config, JSON logging + trace correlation, identity, middleware
  api/                 dependencies and route modules (thin: HTTP in/out only)
  schemas/             Pydantic request/response models
  services/            logic with no HTTP concerns (echo building, failure simulation)
tests/                 API tests (TestClient) + unit tests
```
