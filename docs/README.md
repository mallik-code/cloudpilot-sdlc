# Documentation

One guide per category. Each topic lives in exactly one place; other files link to it.

| Guide | Covers |
|---|---|
| [service.md](service.md) | The **echo service**: endpoints, how to call it (browser, curl, PowerShell), lab switches, response fields, configuration, local development |
| [infra.md](infra.md) | **GCP**: projects and environments, gcloud setup, identity and Workload Identity Federation, Artifact Registry, Cloud Run, cost controls, rollback, and the **load balancer guide** |
| [ci-cd.md](ci-cd.md) | **Pipelines**: CI jobs and the gate job, security scanning, the `main` ruleset, CD (build once, dev → approval → prod), Dependabot |
| [workflow.md](workflow.md) | **Working in this repo**: Git/GitHub flow, local setup without admin rights, pre-commit hooks, the project board, lessons learned |

Coming with later roadmap steps: Terraform (`iac.md`, step 6) and the AI-assisted SDLC (`ai.md`, step 7).

## Where things are

```
services/echo/         FastAPI echo service (code, tests, Dockerfile)
infra/bootstrap/       one-time, human-run GCP + GitHub setup scripts
.github/workflows/     ci.yml, codeql.yml, cd.yml, _deploy.yml
.github/rulesets/      branch protection for main, as code
docs/                  you are here
```

The roadmap and its status are in the [root README](../README.md#roadmap).
