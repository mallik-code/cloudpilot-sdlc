# Contributing

How work flows in this repo. Short on purpose: each rule here is either enforced by a tool
or explained by why it exists. Longer explanations and lessons learned are in
[docs/workflow.md](docs/workflow.md) and [docs/ci-cd.md](docs/ci-cd.md).

## The flow

```
issue  →  branch  →  commits  →  pull request  →  checks + review  →  squash merge  →  issue closes
```

1. **Start from an issue.** Every change traces back to one. Pick it on the
   [project board](https://github.com/users/mallik-code/projects/3) and move it to *In Progress*.
2. **Branch from an up-to-date `main`**, named `<type>/<issue>-<short-slug>`:
   ```bash
   git switch main && git pull
   git switch -c feat/3-ci-pipeline
   ```
3. **Commit small and often** using [Conventional Commits](https://www.conventionalcommits.org).
4. **Open a PR early** (a draft is fine). Put `Closes #<issue>` in the description so merging closes the issue.
5. **Merge with "Squash and merge"** once checks are green. The PR title becomes the single commit
   on `main`, so the PR title must also follow Conventional Commits.
6. **Delete the branch** after merging (GitHub can do this automatically).

`main` is always releasable. Direct commits to `main` are blocked locally by pre-commit and,
from step 3, on GitHub by a ruleset.

## Branch names

| Prefix | Use for |
|---|---|
| `feat/` | New capability |
| `fix/` | Bug fix |
| `docs/` | Documentation only |
| `chore/` | Tooling, deps, housekeeping |
| `ci/` | Pipelines |
| `infra/` | Terraform / GCP resources |
| `lab/` | Load balancer and other hands-on labs |

## Commit messages

```
<type>(<optional scope>): <imperative summary, lower case, no period>

<optional body: why, not what>

<optional footer: Closes #12, BREAKING CHANGE: …>
```

Types: `feat` `fix` `docs` `style` `refactor` `perf` `test` `build` `ci` `chore` `revert`.
Scopes are optional; use the service or area, e.g. `feat(echo):`, `ci(deps):`.

Why it matters: in step 4 these messages drive the version number (`feat` → minor,
`fix` → patch, `BREAKING CHANGE` → major) and the changelog. The `commit-msg` hook rejects
messages that don't follow the format.

## Local setup (once per clone)

Requires [uv](https://docs.astral.sh/uv/). No admin rights needed.

```bash
uv tool install pre-commit        # user-level install
pre-commit install                # installs the pre-commit and commit-msg hooks
cd services/echo && uv sync       # service environment (ruff, mypy, pytest)
```

## What runs on every commit

| Hook | Catches |
|---|---|
| trailing-whitespace, end-of-file, mixed-line-ending | Noise in diffs, CRLF from Windows |
| check-yaml / check-toml / check-merge-conflict | Broken config, leftover `<<<<<<<` markers |
| check-added-large-files, detect-private-key | Binaries and keys that don't belong in git |
| **gitleaks** | API keys, tokens, passwords, service-account JSON |
| no-commit-to-branch | Committing straight to `main` |
| ruff, ruff format, mypy | Lint, formatting and type errors (same versions as `uv.lock`) |
| conventional-pre-commit | Commit messages not in Conventional Commits format |

Run everything manually with `pre-commit run --all-files`.

**Don't use `git commit --no-verify`** to skip the hooks. CI runs the same checks, so it only
moves the failure later. If a hook is wrong, fix the hook in a PR.

### If gitleaks blocks a commit

1. Remove the secret from the file. Use an environment variable or Secret Manager instead.
2. If the secret was ever pushed anywhere, **rotate it**. Deleting it from git is not enough.
3. Only for a confirmed false positive: add `# gitleaks:allow` to that line and say why in the PR.

## What runs on every PR (CI)

| Workflow / job | Checks |
|---|---|
| CI → Hygiene and secrets | The pre-commit hooks above, plus a gitleaks scan of the **full git history** |
| CI → echo / lint, types, tests | ruff, ruff format, mypy, pytest with the 90% coverage gate (only when `services/echo` changes) |
| CI → echo / image build and scan | Docker build, container smoke test, Trivy scan (fails on fixable HIGH/CRITICAL) |
| CI → Dependency review | Blocks PRs that add dependencies with known HIGH+ vulnerabilities |
| CI → **CI result** | Gate job: the only check the ruleset requires; fails if any job above failed |
| CodeQL | Static security analysis of the Python code and of the workflow files |

`main` is protected by the [`protect-main` ruleset](.github/rulesets/README.md): changes only
through PRs, `CI result` must pass, the branch must be up to date, and CodeQL must not report new
high/critical alerts. These rules apply to admins too.

If CI fails, open the failed job, fix the cause on your branch and push again. The PR re-runs
automatically.

## What happens after merge (CD)

Merging to `main` (when `services/echo/**` or the CD workflows change) runs **CD**:

```
build image once ──► deploy dev ──► ⏸ approval ──► deploy prod
  (pushed by digest)   (3 services)    (you, in the      (same image)
                                        Actions UI)
```

Each service rollout deploys a revision with **no traffic**, smoke-tests its tag URL (`/health`,
and `/version` must report the merged commit), and only then moves 100% of traffic to it.

To approve prod: open the CD run under **Actions**, click **Review deployments**, tick `prod`,
then **Approve and deploy**. To roll back, see the
[runbook](infra/bootstrap/README.md#rollback-runbook).

Authentication is keyless (Workload Identity Federation). There are no GCP keys in GitHub
secrets, and none should ever be added. See [infra/bootstrap](infra/bootstrap/README.md).

## Tests and quality bar

- New or changed behaviour comes with tests; the coverage gate is 90%.
- `uv run pytest`, `uv run ruff check .`, `uv run mypy src tests` all pass in the service folder.

## Dependencies

Dependabot opens grouped update PRs every Monday. Review the changelog of anything that bumps
a major version, and let CI prove the update is safe before merging.
