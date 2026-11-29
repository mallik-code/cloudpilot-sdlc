# Working in this repo

The Git/GitHub workflow, local setup, and lessons learned along the way. The short contributor
rules are in [CONTRIBUTING.md](../CONTRIBUTING.md); this guide explains them in more depth.

## The flow

```
issue  →  branch  →  commits  →  pull request  →  CI + review  →  squash merge  →  issue closes
```

1. Pick an issue on the [project board](https://github.com/users/mallik-code/projects/3) and move it to *In Progress*.
2. `git switch main && git pull`, then `git switch -c <type>/<issue>-<slug>`.
3. Commit small, in [Conventional Commits](https://www.conventionalcommits.org) format.
4. Open a PR with `Closes #<issue>` in the description.
5. When CI is green, **Squash and merge**. The PR title becomes the one commit on `main`.
6. Clean up locally: `git switch main && git pull && git branch -D <branch> && git fetch --prune`.

| Branch prefix | For |
|---|---|
| `feat/` `fix/` `docs/` `chore/` `ci/` | the matching commit type |
| `infra/` | Terraform / GCP resources |
| `lab/` | load balancer and other hands-on labs |
| `test/` | throwaway demos (closed, never merged) |

## Project board and issues

- Board: https://github.com/users/mallik-code/projects/3, with columns **Todo → In Progress → Done**.
  Moving a card to Done closes its issue.
- New issues come from forms (feature, bug, lab) that add the issue to the board automatically.
- Roadmap **step N is issue #(N+1)**: Dependabot's first PR took #1 when the repo was recreated.

## Local setup (no admin rights needed)

| Tool | Install |
|---|---|
| uv | https://docs.astral.sh/uv/ (installs per user) |
| pre-commit | `uv tool install pre-commit`, then `pre-commit install` in the repo |
| GitHub CLI | Portable zip from github.com/cli/cli releases, unpacked to `%LOCALAPPDATA%\Programs\gh`, with `bin` added to the **user** PATH. `winget` needs admin rights for gh. |
| gcloud | Use the `cloudpilot` configuration; see [infra.md](infra.md#gcloud-always-use-the-cloudpilot-configuration) |
| Commit identity | Repo-local `git config user.email <id>+<login>@users.noreply.github.com`, so personal or work emails never enter the public history |

## Pre-commit hooks

| Hook | Catches |
|---|---|
| trailing-whitespace, end-of-file-fixer, mixed-line-ending | Diff noise, CRLF from Windows |
| check-yaml / toml / merge-conflict / added-large-files | Broken config, leftover markers, binaries |
| detect-private-key, **gitleaks** | Credentials |
| no-commit-to-branch | Committing straight to `main` |
| actionlint | Workflow syntax and expression errors |
| shellcheck | Bugs in shell scripts |
| ruff, ruff format, mypy | Lint, format and type errors, with the versions from `uv.lock` |
| conventional-pre-commit | Commit messages not in Conventional Commits format |

Run everything with `pre-commit run --all-files`. Don't skip hooks with `--no-verify`: CI runs the
same checks, so skipping only moves the failure later.

## Lessons learned

**Two different push rejections**

| Message | Who refused | Fix |
|---|---|---|
| `! [rejected] main -> main (fetch first)` | git, on your machine: your branch is behind | `git pull` |
| `GH013: Repository rule violations` | GitHub's ruleset | No pull fixes it: open a PR |

**`git branch -d` refuses after a squash merge.** `main` got one new combined commit, not your
branch's commits, so git thinks the branch is unmerged. When GitHub shows the PR as merged,
`git branch -D` is safe.

**Stage explicit paths, not `git add -A`.** `-A` also picks up unrelated files (another tool's
output, notes, generated files). Use `git add <paths>` and check `git status` before committing.

**`Your pre-commit configuration is unstaged`.** pre-commit won't run while
`.pre-commit-config.yaml` has unstaged changes, so the commit fails. Commit the hook-config change
first, or stage it with your other changes.

**Don't hide hook output.** Filtering commit output (`-q`, `grep`) can hide why a commit didn't
happen. When a commit "silently" fails, run it again unfiltered.

**Personal and work data in public history.** Commit emails, PR commit lists and `.patch` URLs are
public on a public repo, and GitHub keeps PR commits permanently. Rewriting `main` doesn't remove
them. Set the noreply email *before* the first commit.
