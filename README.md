# GCP hands-on: load balancers → modern SDLC

[![CI](https://github.com/mallik-code/cloudpilot-sdlc/actions/workflows/ci.yml/badge.svg)](https://github.com/mallik-code/cloudpilot-sdlc/actions/workflows/ci.yml)
[![CodeQL](https://github.com/mallik-code/cloudpilot-sdlc/actions/workflows/codeql.yml/badge.svg)](https://github.com/mallik-code/cloudpilot-sdlc/actions/workflows/codeql.yml)

A learning repository, built up step by step. Work is tracked on the
[project board](https://github.com/users/mallik-code/projects/3); see [CONTRIBUTING.md](CONTRIBUTING.md)
for the workflow.

```
services/
  echo/        FastAPI echo service, deployed to Cloud Run as svc-a and svc-b
.github/
  workflows/   CI and CodeQL
  rulesets/    branch protection for main, as code
```

## Roadmap

| Step | Topic | Issue | Status |
|---|---|---|---|
| 1 | Echo service: FastAPI, tests, lint, types, container | [#2](https://github.com/mallik-code/cloudpilot-sdlc/issues/2) | ✅ |
| 2 | Repo foundations: PR flow, pre-commit, Dependabot, templates | [#3](https://github.com/mallik-code/cloudpilot-sdlc/issues/3) | ✅ |
| 3 | CI with GitHub Actions, security scanning, protected `main` | [#4](https://github.com/mallik-code/cloudpilot-sdlc/issues/4) | ✅ |
| 4 | CD to Cloud Run: Workload Identity Federation (no keys), Artifact Registry | [#5](https://github.com/mallik-code/cloudpilot-sdlc/issues/5) | 🔄 |
| 5 | Load balancer labs (external + internal), scripted up/down | [#6](https://github.com/mallik-code/cloudpilot-sdlc/issues/6) | |
| 6 | Infrastructure as Code (Terraform) | [#7](https://github.com/mallik-code/cloudpilot-sdlc/issues/7) | |
| 7 | AI-assisted SDLC: AI code review on PRs, agentic workflows, services that call LLMs | [#8](https://github.com/mallik-code/cloudpilot-sdlc/issues/8) | |
