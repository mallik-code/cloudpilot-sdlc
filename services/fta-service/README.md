# fta-service

FastAPI origin-check API for the FTA Benefit Navigator (India–UK CETA). Overview, design
decisions and deployment: [docs/fta.md](../../docs/fta.md).

## Run locally

```bash
cd services/fta-service
uv sync
uv run python -m app            # http://localhost:8080/docs
```

Defaults need no cloud access: in-memory storage, the deterministic fake model and dev
sign-in. Call the API with `Authorization: Bearer dev:you@example.com`. All settings are
listed in [.env.example](.env.example) and read only by `app/core/config.py`.

## Layout

```
app/
  core/          config, auth (Identity Platform / dev), middleware, envelope, routes, bootstrap
  handlers/      one endpoint per file; thin, call one service method
  services/      business rules: products, BOM, classification, assessments, worksheet, AI
  repositories/  persistence behind DocumentStore (memory / Firestore), HS catalogue, passages
  engine/        pure origin engine: criteria, tolerance, value content, explanation
  rules/         rules-data schema and loader
  ai/            AiGateway port, Vertex (Gemini) and fake adapters, versioned prompts
  clients/       Firestore and Cloud Storage adapters
rules/uk-ceta/   product-specific rules, one YAML file per HS chapter (⚠️ illustrative)
corpus/uk-ceta/  passages for rules Q&A (⚠️ illustrative summaries)
data/hs6.csv.gz  HS6 nomenclature (UN Comtrade HS reference), used to reject invented codes
tests/           unit, golden (cases.yaml), integration (through the HTTP API)
```

## Checks

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy app tests
uv run pytest                                  # coverage gate 80%
uv run python scripts/export_openapi.py        # refresh openapi.json after API changes
```

## Changing a rule

1. Edit or add `rules/uk-ceta/chNN.yaml`; cite the annex and page in `source`.
2. Add or update golden cases in `tests/golden/cases.yaml` worked by hand.
3. Bump `rules_version` in `rules/uk-ceta/agreement.yaml`.
4. A second person reviews the PR against the agreement text.
