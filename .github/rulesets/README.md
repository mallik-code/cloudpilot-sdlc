# Rulesets as code

GitHub rulesets are configured in the UI or the API, not read from the repo. This folder keeps
the source of truth, so a change to the protection rules is reviewed in a PR like any other change.

## `protect-main.json`

| Rule | Effect |
|---|---|
| `deletion`, `non_fast_forward` | `main` can't be deleted or force-pushed |
| `required_linear_history` | No merge commits; matches squash-only merging |
| `pull_request` | Every change arrives through a PR; review threads must be resolved. 0 approvals because a solo owner can't approve their own PR. Raise it when collaborators join. |
| `required_status_checks` | The `CI result` gate job must pass, and the branch must be up to date with `main`. `integration_id` 15368 = GitHub Actions, so no other app can fake the check. |
| `code_scanning` | Merging is blocked if CodeQL finds new high/critical security alerts or errors |

No bypass actors: the rules apply to admins too. In an emergency, temporarily set
`enforcement` to `evaluate`. That's visible in the audit log, which is the point.

## Apply or update

```bash
R=mallik-code/cloudpilot-sdlc
ID=$(gh api repos/$R/rulesets --jq '.[] | select(.name=="protect-main") | .id')
if [ -z "$ID" ]; then
  gh api -X POST repos/$R/rulesets --input .github/rulesets/protect-main.json
else
  gh api -X PUT repos/$R/rulesets/$ID --input .github/rulesets/protect-main.json
fi
```

Check what is enforced on a branch: `gh api repos/$R/rules/branches/main`.
