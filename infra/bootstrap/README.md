# Bootstrap: one-time, human-run setup

CD (`.github/workflows/cd.yml`) deploys code. It deliberately **can't** create identities,
grant IAM or open services to the internet. Those changes are made once, here, by a person.
Step 6 moves all of this into Terraform.

## What gets created

```
                    GitHub Actions job (environment: dev | prod)
                                  │  OIDC token: repo_id, environment, ref, sha …
                                  ▼
   Workload Identity pool "github" ─ provider "cloudpilot-sdlc"
       condition: repository_id == 1476784950 && environment == <env>
                                  │  short-lived Google token (~1h)
                                  ▼
   github-deployer@<project>  ── roles/run.developer (project)
                              ── roles/iam.serviceAccountUser (on echo-runtime only)
                              ── roles/artifactregistry.writer (dev registry; dev deployer)
                              ── roles/artifactregistry.reader (dev registry; prod deployer)
                                  │ deploys revisions that run as
                                  ▼
   echo-runtime@<project>     ── no roles at all
```

| Resource | dev (`cloudpilot-dev-r3lx`) | prod (`cloudpilot-prod-r3lx`) |
|---|---|---|
| WIF pool + provider | trusts environment `dev` only | trusts environment `prod` only |
| Artifact Registry `cloudpilot` | ✅ immutable tags | – (prod's deployer **and** Cloud Run agent read from dev) |
| Cloud Run `svc-a` | us-central1, europe-west1 | us-central1, europe-west1 |
| Cloud Run `svc-b` | us-central1 | us-central1 |

### Why it's built this way

- **No keys.** The org policy `iam.disableServiceAccountKeyCreation` forbids them anyway. A leaked
  GitHub OIDC token expires in minutes and only works for this repo and environment.
- **`repository_id`, not the repo name.** Names can be renamed and re-registered by someone else;
  the numeric ID can't. (This repo was recreated once, so this isn't theoretical.)
- **Environment-scoped trust.** A job can only become the *prod* deployer if it runs in the GitHub
  `prod` environment, which only allows `main` and requires approval. A PR branch can't deploy
  to prod, even if someone edits the workflow.
- **CD doesn't manage IAM.** The services and their public-invoker IAM are created here, so the
  deployer only needs `run.developer`, not `run.admin`.
- **The runtime identity has no roles.** If the service were compromised, it couldn't touch
  anything in GCP.

## Run it

Uses the `cloudpilot` gcloud configuration, never your default one.

```bash
./infra/bootstrap/bootstrap.sh dev
./infra/bootstrap/bootstrap.sh prod
./infra/bootstrap/github-environments.sh   # GitHub environments + variables
```

## Rollback runbook

Every deployed revision keeps its `sha-<7>` tag. To move traffic back to the previous revision:

```bash
P=cloudpilot-prod-r3lx; S=svc-a; R=us-central1
gcloud run revisions list --service=$S --region=$R --project=$P --configuration=cloudpilot --limit=5
gcloud run services update-traffic $S --region=$R --project=$P --configuration=cloudpilot \
  --to-revisions=<previous-revision-name>=100
```

Then fix forward with a normal PR. The next CD run moves traffic to the fixed revision.
