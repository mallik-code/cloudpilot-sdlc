# GCP hands-on: load balancers → modern SDLC

A learning repository, built up step by step.

```
services/
  echo/        FastAPI echo service, deployed to Cloud Run as svc-a and svc-b
```

## Roadmap

| Step | Topic | Status |
|---|---|---|
| 1 | Echo service: FastAPI, tests, lint, types, container | ✅ |
| 2 | Git + GitHub: repo, branch protection, PR flow, conventional commits | ⏭ next |
| 3 | CI with GitHub Actions: lint, type-check, test, build image | |
| 4 | CD to Cloud Run: Workload Identity Federation (no keys), Artifact Registry | |
| 5 | Load balancer labs (external + internal), scripted up/down | |
| 6 | Infrastructure as Code (Terraform) | |
| 7 | AI-assisted SDLC: AI code review on PRs, agentic workflows, services that call LLMs | |
