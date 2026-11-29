# Echo service

A FastAPI service that reflects every request back: who answered, the client IP chain, headers,
query and body. One image is deployed as **`svc-a`** (two regions) and **`svc-b`**, so load
balancer behaviour (routing, rewrites, splits, failover, CDN, Cloud Armor) is visible in the
response.

Code: [`services/echo/`](../services/echo/). Deployment: [ci-cd.md](ci-cd.md) and [infra.md](infra.md).

## Deployments

| Env | Service | Region | URL |
|---|---|---|---|
| dev | svc-a | us-central1 | https://svc-a-eiv2sjkmya-uc.a.run.app |
| dev | svc-a | europe-west1 | https://svc-a-eiv2sjkmya-ew.a.run.app |
| dev | svc-b | us-central1 | https://svc-b-eiv2sjkmya-uc.a.run.app |
| prod | svc-a, svc-b | same regions | see the CD run summary, or `gcloud run services list --project=cloudpilot-prod-r3lx` |

The URLs are direct Cloud Run URLs. Once the load balancer labs restrict ingress (see
[infra.md](infra.md#load-balancer-guide)), traffic goes through the load balancer instead.

## Endpoints

| Method and path | Purpose |
|---|---|
| `GET /health` | Liveness: the process is up |
| `GET /ready` | Readiness: able to serve (checks dependencies once there are any) |
| `GET /version` | `version`, `git_sha`, `build_time`, baked into the image at build time |
| `ANY /{any/path}` | **Echo**: GET, POST, PUT, PATCH, DELETE, OPTIONS, HEAD |
| `GET /docs` | Interactive OpenAPI (Swagger) UI |
| `GET /openapi.json` | OpenAPI schema |

Probes are `/health` and `/ready`, **not** `/healthz`: Cloud Run reserves some paths ending in `z`,
so a `/healthz` route may never reach the container.

## How to call it

### Browser

Open `<URL>/docs`, pick an endpoint, **Try it out**, then **Execute**. It shows the response and the
equivalent `curl` command. Any path also works directly, e.g. `<URL>/orders/42?x=1`.

### curl (cmd, PowerShell or Git Bash)

```bat
set U=https://svc-a-eiv2sjkmya-uc.a.run.app

curl %U%/health
curl %U%/version
curl "%U%/orders/42?x=1&x=2" -H "X-Canary: true"
curl -X POST %U%/orders -H "Content-Type: application/json" -d "{\"id\": 1, \"item\": \"book\"}"
curl -I %U%/anything
```

In `cmd`, quote URLs that contain `&`, and escape quotes inside a JSON body as `\"`.
In Git Bash use `U=...` and `$U` instead of `set U=` and `%U%`.

### PowerShell

```powershell
$u = "https://svc-a-eiv2sjkmya-uc.a.run.app"
Invoke-RestMethod "$u/version"
(Invoke-RestMethod "$u/orders/42?x=1").service
Invoke-RestMethod "$u/orders" -Method Post -ContentType "application/json" -Body '{"id": 1}'
```

## Lab switches

Query parameters that change the response. Every other query parameter is simply echoed.

| Parameter | Effect | Example | Used in |
|---|---|---|---|
| `status` | Respond with this status (200–599, not 204/304) | `?status=503` | Outlier detection, custom error pages |
| `delay_ms` | Wait before answering (0–30000) | `?delay_ms=2000` | Timeouts, fault injection |
| `cache_control` | `Cache-Control` value (default `no-store`) | `?cache_control=public,max-age=60` | Cloud CDN |

Environment variable **`FAIL_RATE`** (0.0–1.0) makes that fraction of requests return **503**,
for the failover and outlier-detection labs. Invalid values are rejected with **422**.

## Reading the response

```jsonc
{
  "service": { "service": "svc-a", "revision": "svc-a-00002-pan",
               "region": "us-central1", "project_id": "cloudpilot-dev-r3lx" },
  "client":  { "peer_ip": "…", "forwarded_for": ["<your IP>"], "likely_client_ip": "<your IP>" },
  "request": { "method": "GET", "scheme": "https", "host": "…", "path": "/orders/42",
               "query": { "x": ["1"] }, "headers": { … }, "body": null },
  "received_at": "2026-11-30T…Z"
}
```

| Field | What it tells you |
|---|---|
| `service.*` | Which service, revision and region answered. The region is looked up from the metadata server at startup. |
| `client.forwarded_for` | The `X-Forwarded-For` chain. Direct to Cloud Run: one entry (you). Behind a Google load balancer: `…, <client IP>, <LB IP>`. |
| `client.likely_client_ip` | Best-effort client IP: the second-to-last entry when there are two or more. Entries further left are client-supplied and **can be spoofed**. |
| `request.scheme` | Taken from `X-Forwarded-Proto`, because the container always sees plain http. |
| `request.headers` | Everything that arrived, including what Google's front end added (`x-cloud-trace-context`, …). `Authorization`, `Cookie` and similar values are `[redacted]`. |
| `request.body` | Size, content type and text. Bodies over 64 KiB are truncated in the echo but counted in full. |

Response headers `x-echo-service`, `x-echo-revision` and `x-echo-region` carry the same identity,
so `curl -I` shows which backend served a request. `x-echo-trace-id` appears when a trace header
was received.

## Configuration

| Variable | Default | Notes |
|---|---|---|
| `K_SERVICE` / `SERVICE_NAME` | `echo-local` | Cloud Run sets `K_SERVICE` |
| `K_REVISION` | `local` | Cloud Run sets it |
| `REGION` | metadata server | Looked up automatically on Cloud Run |
| `GOOGLE_CLOUD_PROJECT` | metadata server | Used for log/trace correlation |
| `GIT_SHA`, `BUILD_TIME` | `unknown` | Baked into the image by CD |
| `FAIL_RATE` | `0.0` | See lab switches |
| `LOG_LEVEL` | `INFO` | |
| `MAX_ECHO_BODY_BYTES` | `65536` | |

## Logging and tracing

Each line on stdout is one JSON object that Cloud Logging understands natively:
`severity`, `message`, an `httpRequest` access-log block, and
`logging.googleapis.com/trace` taken from `traceparent` or `X-Cloud-Trace-Context`. In Logs
Explorer, one request's load balancer log line and service log lines are linked by that trace.

## Local development

Requires [uv](https://docs.astral.sh/uv/).

```bash
cd services/echo
uv sync
uv run uvicorn --factory echo_service.main:create_app --reload --port 8080
uv run pytest                     # tests + 90% coverage gate
uv run ruff check . && uv run ruff format --check . && uv run mypy src tests
docker build -t echo-service . && docker run --rm -p 8080:8080 echo-service
```

## Code layout

```
src/echo_service/
  main.py          app factory: lifespan (resolves identity), middleware, routers
  __main__.py      container entrypoint; reads PORT
  core/            settings, JSON logging + trace parsing, identity lookup, request middleware
  api/             dependencies and routes (thin HTTP layer)
  schemas/         Pydantic request/response models
  services/        logic with no HTTP code: echo building, failure simulation
tests/             API tests (TestClient) + unit tests
```
