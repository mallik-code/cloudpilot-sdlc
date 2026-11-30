# GCP hands-on: load balancers → modern SDLC

[![CI](https://github.com/mallik-code/cloudpilot-sdlc/actions/workflows/ci.yml/badge.svg)](https://github.com/mallik-code/cloudpilot-sdlc/actions/workflows/ci.yml)
[![CodeQL](https://github.com/mallik-code/cloudpilot-sdlc/actions/workflows/codeql.yml/badge.svg)](https://github.com/mallik-code/cloudpilot-sdlc/actions/workflows/codeql.yml)

A learning repository, built up step by step. Work is tracked on the
[project board](https://github.com/users/mallik-code/projects/3); see [CONTRIBUTING.md](CONTRIBUTING.md)
for the workflow.

## Documentation

| Guide | Covers |
|---|---|
| [docs/service.md](docs/service.md) | Echo service API: how to call it, lab switches, response fields, local dev |
| [docs/infra.md](docs/infra.md) | GCP: projects, identity/WIF, Cloud Run, costs, rollback, **load balancer guide** |
| [docs/ci-cd.md](docs/ci-cd.md) | CI jobs, security scanning, protected `main`, CD and prod approvals |
| [docs/workflow.md](docs/workflow.md) | Git/GitHub flow, local setup, hooks, lessons learned |
| [docs/fta.md](docs/fta.md) | FTA Benefit Navigator: fta-service + fta-web, design, deploy, CI gates |

```
services/echo/       FastAPI echo service, deployed to Cloud Run as svc-a and svc-b
services/fta-service/ FTA origin-check API (FastAPI, rules engine, Gemini)
services/fta-web/    FTA web app (React + Mantine, nginx)
infra/fta/           FTA GCP bootstrap and local compose stack
infra/bootstrap/     one-time GCP + GitHub setup (keyless deploy identities)
.github/workflows/   CI, CodeQL, CD
.github/rulesets/    branch protection for main, as code
docs/                guides by category
```

## Roadmap

| Step | Topic | Issue | Status |
|---|---|---|---|
| 1 | Echo service: FastAPI, tests, lint, types, container | [#2](https://github.com/mallik-code/cloudpilot-sdlc/issues/2) | ✅ |
| 2 | Repo foundations: PR flow, pre-commit, Dependabot, templates | [#3](https://github.com/mallik-code/cloudpilot-sdlc/issues/3) | ✅ |
| 3 | CI with GitHub Actions, security scanning, protected `main` | [#4](https://github.com/mallik-code/cloudpilot-sdlc/issues/4) | ✅ |
| 4 | CD to Cloud Run: Workload Identity Federation (no keys), Artifact Registry | [#5](https://github.com/mallik-code/cloudpilot-sdlc/issues/5) | ✅ dev live; prod awaiting approval |
| 5 | Load balancer labs (external + internal), scripted up/down | [#6](https://github.com/mallik-code/cloudpilot-sdlc/issues/6) | |
| 6 | Infrastructure as Code (Terraform) | [#7](https://github.com/mallik-code/cloudpilot-sdlc/issues/7) | |
| 7 | AI-assisted SDLC: AI code review on PRs, agentic workflows, services that call LLMs | [#8](https://github.com/mallik-code/cloudpilot-sdlc/issues/8) | |
