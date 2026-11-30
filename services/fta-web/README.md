# fta-web

React 18 + TypeScript + Mantine single-page app for the FTA Benefit Navigator. Overview
and deployment: [docs/fta.md](../../docs/fta.md).

## Run locally

```bash
cd services/fta-web
npm ci
npm run dev                      # http://localhost:5173, API expected on :8080
```

`public/config.js` holds local defaults (dev sign-in). In the container,
`nginx/40-fta-runtime-config.sh` rewrites it from environment variables (`API_BASE_URL`,
`AUTH_MODE`, `FIREBASE_*`, `GOOGLE_SIGN_IN`) and renders the Content-Security-Policy, so
one image runs in every environment.

## Layout

```
src/api/         generated OpenAPI types (schema.d.ts), fetch client, TanStack Query hooks
src/auth/        AuthBackend (dev / Identity Platform, lazy-loaded), provider, protected route
src/pages/       Login, Products, ProductForm, workspace (BOM → HS → check), Assessment, Ask, Profile
src/components/  VerdictBanner, MaterialsTable, HsSuggestionCard, BomUploader, ExtractPanel, states
src/lib/         formatting (₹ with Indian grouping), labels, Zod schemas
src/strings/     every user-facing string
e2e/             Playwright smoke (page objects) against infra/fta/compose.yaml
```

## Checks

```bash
npm run api:check     # types match ../fta-service/openapi.json (npm run api:types to refresh)
npm run lint && npm run typecheck
npm test              # Vitest + MSW, coverage gate 80%
npm run e2e           # needs: docker compose -f ../../infra/fta/compose.yaml up --build
```

On Windows, run Vitest from a path with an upper-case drive letter (`C:\...`); a
lower-case `c:` loads Vitest twice and fails with "failed to find the runner".

## UX rules applied

Verdicts use icon + word + colour; every money value is ₹ with Indian grouping; AI output
is labelled and never pre-selected; errors say what to do and include a reference; focus
moves to the page heading on navigation; forms validate on blur and submit with an error
summary; the disclaimer appears on sign-in, results and downloads.
