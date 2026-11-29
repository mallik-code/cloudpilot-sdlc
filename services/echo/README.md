# echo-service

A FastAPI service that reflects every request back, deployed to Cloud Run as `svc-a` and `svc-b`
so GCP load balancer behaviour is visible in each response.

**Full guide** (endpoints, how to call it, lab switches, configuration, logging, code layout):
[docs/service.md](../../docs/service.md)

## Quick start

```bash
uv sync
uv run uvicorn --factory echo_service.main:create_app --reload --port 8080
curl "localhost:8080/orders/42?status=201" -H "X-Canary: true"

uv run pytest                                          # tests + 90% coverage gate
uv run ruff check . && uv run ruff format --check . && uv run mypy src tests
```
