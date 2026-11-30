# FTA Benefit Navigator

**Version:** 1.0
**Date:** 2026-11-30
**Status:** Draft
**Verified against:** feat/21-fta-navigator
**Revision history:** [history/fta.md](history/fta.md)

Checks whether an Indian exporter's product qualifies as originating under the India–UK
CETA, explains why, and produces an origin worksheet for expert review. Tracked on the
[FTA board](https://github.com/users/mallik-code/projects/4), issue
[#21](https://github.com/mallik-code/cloudpilot-sdlc/issues/21).

> ⚠️ UNVERIFIED (2026-11-30): the rules data (`services/fta-service/rules/uk-ceta`), the
> Q&A corpus and the golden cases are illustrative. A second person must transcribe each
> rule from the CETA annex, record its page, and sign off the golden cases before any
> verdict is relied on. Every rule response carries `is_verified: false` until then.

## Services

| Service | What it is | Code |
|---|---|---|
| `fta-service` | FastAPI API: rules engine, BOM validation, HS suggestions, Q&A, worksheet | [services/fta-service](../services/fta-service/README.md) |
| `fta-web` | React 18 + Mantine single-page app, served by nginx | [services/fta-web](../services/fta-web/README.md) |

```
browser ──► fta-web (nginx, static)        Identity Platform (email link / Google)
   │                                            │ ID token
   └──── HTTPS + Bearer ID token ─────► fta-service ──► Firestore (exporters/{id}/...)
                                            │      ──► Cloud Storage (uploads, PDFs)
                                            └────────► Vertex AI Gemini (suggest, read, answer)
```

**The one hard rule:** AI may suggest an HS code, read a document or answer from passages.
It never decides origin. Verdicts come only from `app/engine` (pure, deterministic
functions over versioned rules data) applied to inputs a person confirmed.

## Design decisions

| Decision | Choice | Why |
|---|---|---|
| Layers | Handler → service → repository, all synchronous | HatchPay code standards; FastAPI runs sync handlers in its threadpool |
| Isolation | Every document lives under `exporters/{exporter_id}`; the id comes only from the verified token | Another exporter's data is unreachable by path; cross-exporter reads return 404 |
| Contract | `{data, meta}` envelope, fixed error messages, `openapi.json` committed | `fta-web` generates its types from it; CI fails on drift |
| Money | Whole paise in storage and engine; decimal strings in the API | No floats anywhere in a calculation |
| Verdict logic | Three-valued criteria (pass, fail, unknown); missing evidence is re-tested optimistically to separate `INSUFFICIENT_EVIDENCE` from `DOES_NOT_QUALIFY` | Unknown inputs never pass silently |
| AI | Gemini on Vertex `global` endpoint (`gemini-3.8-flash`); swappable `AiGateway`; deterministic fake for local and CI | Regional endpoints returned 404 for this project; `global` serves the model |
| Data region | Firestore and bucket in `us-central1`; services in `us-central1` and `europe-west1` | Chosen 2026-11-30; `asia-south1` was not required |
| Sign-in | Identity Platform email link (Google optional); `AUTH_MODE=dev` only for local and tests | One identity provider for web and API |

## Local development

```bash
docker compose -f infra/fta/compose.yaml up --build   # web :5174, API :8080/docs
```

Or run each service on its own (see the service READMEs). Local runs use in-memory
storage, the fake model and dev sign-in, so no cloud access is needed.

## Deployment

1. `CONFIRM=yes infra/fta/bootstrap-fta.sh dev` creates Firestore, the bucket, runtime
   identities, placeholder Cloud Run services, Identity Platform and the browser API key
   (idempotent). It prints the GitHub `dev` environment variables to set.
2. On merge to `main`, [`fta-cd.yml`](../.github/workflows/fta-cd.yml) builds both images
   once, then deploys each to `us-central1` and `europe-west1` with a tagged no-traffic
   revision, smoke-tests it, and moves traffic. Dev only; prod is not wired yet.

| Dev URL | |
|---|---|
| Web (us-central1) | https://fta-web-610821158178.us-central1.run.app |
| Web (europe-west1) | https://fta-web-610821158178.europe-west1.run.app |
| API (us-central1) | https://fta-service-610821158178.us-central1.run.app |

**Google sign-in (optional, console only):** Identity Platform → Providers → Add Google,
using an OAuth client from APIs & Services → Credentials. Then set the `dev` variable
`FTA_GOOGLE_SIGN_IN=true` and redeploy `fta-web`.

## Quality gates (CI)

| Job | Checks |
|---|---|
| `fta-service / lint, types, tests, contract` | ruff (complexity ≤ 10, ≤ 5 args), strict mypy, 98 tests incl. 16 golden cases, coverage ≥ 80%, `openapi.json` drift |
| `fta-service / image build and scan` | container smoke (health, 401 without token), Trivy HIGH/CRITICAL gate |
| `fta-web / lint, types, tests, contract` | API types match `openapi.json`, ESLint strict, tsc, 51 Vitest tests, coverage ≥ 80%, initial JS < 300 KB gzipped |
| `fta / end-to-end` | both containers via compose, Playwright: six-step journey + keyboard-only sign-in, Trivy on the web image |

## Known gaps

- Rules data, corpus and golden cases need expert transcription and sign-off (see the warning above). Target: 30+ golden cases, 10 signed off independently.
- The rate limiter is per instance; production needs per-exporter quotas at an API gateway.
- The end-to-end test runs against the local stack with dev sign-in; running it against dev needs an Identity Platform test user.
- Excel BOM uploads read the first sheet only.
