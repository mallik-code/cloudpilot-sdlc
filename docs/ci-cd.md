# CI/CD

How a change gets from a branch to production. Workflows live in
[`.github/workflows/`](../.github/workflows/); the GCP side is in [infra.md](infra.md).

```mermaid
flowchart LR
  PR["Pull request"] --> CI{"CI + CodeQL"}
  CI -- "red" --> FIX["fix and push"] --> CI
  CI -- "green + up to date" --> M["squash merge to main"]
  M --> B["build image once<br/>(push by digest)"] --> D["deploy dev<br/>3 services"] --> A{"approval"} --> P["deploy prod<br/>same image"]
```

## CI: every pull request

Workflow [`ci.yml`](../.github/workflows/ci.yml) runs on every PR to `main` and every push to `main`.

| Job | Runs when | Checks |
|---|---|---|
| Detect changes | always | Which areas changed (`dorny/paths-filter`) |
| Hygiene and secrets | always | pre-commit hooks + **gitleaks over the full git history** |
| echo / lint, types, tests | `services/echo/**` changed | ruff, ruff format, mypy strict, pytest with a 90% coverage gate |
| echo / image build and scan | `services/echo/**` changed | Docker build (cached), container smoke test, **Trivy** (fails on fixable HIGH/CRITICAL) |
| Dependency review | PRs | Blocks newly added dependencies with HIGH+ vulnerabilities |
| **CI result** | always | The gate: fails if any job above failed or was cancelled |

### Why a single gate job

Path-filtered jobs are **skipped** when their area didn't change. If each one were a required check,
a docs-only PR would wait forever for checks that never run. So the ruleset requires only
**`CI result`**, which treats *skipped* as fine and *failure* as failure. Adding or renaming jobs
never needs a ruleset change.

## Security scanning

| Tool | Where | Catches |
|---|---|---|
| gitleaks | pre-commit (staged files) + CI (full history) | Committed credentials |
| GitHub secret scanning + push protection | GitHub | Known token formats; blocks the push itself |
| Trivy | CI image job; results in **Security → Code scanning** | Vulnerable OS and Python packages in the image |
| CodeQL | [`codeql.yml`](../.github/workflows/codeql.yml): PRs, `main`, weekly | Security bugs in Python and in the workflow files themselves |
| Dependency review | CI on PRs | New dependencies with known vulnerabilities |
| Dependabot alerts + security updates | GitHub | Vulnerabilities in existing dependencies, with fix PRs |

Supply-chain rules:
- Every third-party action is pinned to a **full commit SHA** (a tag can be moved by an attacker).
  Dependabot updates the SHAs.
- Container tools (Trivy, gitleaks) are pinned **by digest**.
- Workflow tokens default to `contents: read`; jobs ask for more only when needed.

**Fix the cause rather than suppress the finding.** The first CI run found 6 HIGH vulnerabilities
in the image: one Debian package (fixed by applying OS security updates in the runtime stage) and
five libraries bundled inside **pip**, which the service never runs (fixed by removing pip from the
runtime image).

## Protected `main`

The ruleset [`protect-main`](../.github/rulesets/README.md) is applied to GitHub from the file in the repo:

| Rule | Effect |
|---|---|
| Pull request required | No direct pushes; review threads must be resolved; squash merge only |
| Required status check `CI result` | Must pass, and the branch must be up to date with `main` |
| Code scanning (CodeQL) | Blocks new high/critical security alerts |
| No deletion, no force push, linear history | `main`'s history can't be rewritten |

There are no bypass actors, so the rules apply to admins too. A direct push is refused with
`GH013: Repository rule violations`.

## CD: after merge

Workflow [`cd.yml`](../.github/workflows/cd.yml) runs on pushes to `main` that touch
`services/echo/**` (except Markdown files and `tests/`, which aren't in the image) or the CD
workflows. It can also be started by hand (**Run workflow**). A docs-only or test-only merge
doesn't deploy.

1. **Build once**: the image is built in the `dev` environment, pushed to Artifact Registry tagged
   with the git SHA, and passed on **by digest**. The git SHA and build time are baked in, so
   `/version` shows them.
2. **Deploy dev**: [`_deploy.yml`](../.github/workflows/_deploy.yml) rolls out to `svc-a`
   (us-central1, europe-west1) and `svc-b` (us-central1). For each one:
   - deploy a new revision with **no traffic**, tagged `sha-<7>`
   - smoke-test the tag URL: `/health`, `/version` must equal the merged commit, `?status=418` must return 418
   - move **100%** of traffic to it
3. **Approval**: the run pauses at **Deploy prod**.
4. **Deploy prod**: the same reusable workflow, the same image digest.

### Approving a prod deployment

**Actions → CD → the run → Review deployments → tick `prod` → Approve and deploy.**
A pending approval expires after 30 days.

### GitHub environments

| Environment | Deploys from | Protection | Variables |
|---|---|---|---|
| `dev` | `main` only | none | `GCP_PROJECT_ID`, `GCP_WIF_PROVIDER`, `GCP_DEPLOYER_SA`, `GCP_RUNTIME_SA`, `GCP_IMAGE_REPO` |
| `prod` | `main` only | required reviewer | same names, prod values |

These are **variables, not secrets**: they identify resources but grant nothing on their own.
There are no GCP keys in GitHub, and none should ever be added.

## Dependabot

Weekly grouped PRs (Mondays) for Python packages (uv), the Docker base image and GitHub Actions.
Each one goes through full CI like any other PR. Merge when it's green; read the changelog for
major-version bumps.

## Troubleshooting

| Symptom | Meaning / fix |
|---|---|
| PR shows **BLOCKED** | A required check failed or is still running, or the branch is behind `main` (**Update branch**) |
| `CI result` failed | Open the failed job above it; the gate only summarises |
| CD stuck on **Waiting** | A prod approval is pending |
| CD smoke test: `/version does not report <sha>` | The tag URL served an old image; check the build job's digest |
| Workflow edits not picked up on a PR | `cd.yml` runs only on `main`; CI and CodeQL run on PRs |
