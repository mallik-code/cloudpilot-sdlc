#!/usr/bin/env bash
# Creates the GitHub environments CD deploys through, and stores bootstrap outputs as
# environment variables. Run after bootstrap.sh for both dev and prod.
#
#   dev  : deploys only from main, no approval
#   prod : deploys only from main, needs approval from a required reviewer
#
# Usage:  ./infra/bootstrap/github-environments.sh
set -euo pipefail

REPO="mallik-code/cloudpilot-sdlc"
REVIEWER_LOGIN="mallik-code"
CONFIG="${GCLOUD_CONFIG:-cloudpilot}"
REGION="us-central1"
DEV_PROJECT="cloudpilot-dev-r3lx"

reviewer_id="$(gh api "users/$REVIEWER_LOGIN" --jq .id)"

create_env() {
  local env="$1" reviewers="$2"
  gh api -X PUT "repos/$REPO/environments/$env" --input - --silent <<EOF
{
  "reviewers": $reviewers,
  "prevent_self_review": false,
  "deployment_branch_policy": { "protected_branches": false, "custom_branch_policies": true }
}
EOF
  # Only main may deploy. Ignore "already exists".
  gh api -X POST "repos/$REPO/environments/$env/deployment-branch-policies" \
    -f name=main -f type=branch --silent 2>/dev/null || true
  echo "environment $env: ready"
}

set_vars() {
  local env="$1" project="$2"
  local number
  number="$(gcloud projects describe "$project" --configuration="$CONFIG" --format='value(projectNumber)')"
  gh variable set GCP_PROJECT_ID -R "$REPO" --env "$env" --body "$project"
  gh variable set GCP_WIF_PROVIDER -R "$REPO" --env "$env" \
    --body "projects/$number/locations/global/workloadIdentityPools/github/providers/cloudpilot-sdlc"
  gh variable set GCP_DEPLOYER_SA -R "$REPO" --env "$env" --body "github-deployer@$project.iam.gserviceaccount.com"
  gh variable set GCP_RUNTIME_SA -R "$REPO" --env "$env" --body "echo-runtime@$project.iam.gserviceaccount.com"
  gh variable set GCP_IMAGE_REPO -R "$REPO" --env "$env" \
    --body "$REGION-docker.pkg.dev/$DEV_PROJECT/cloudpilot/echo-service"
  echo "environment $env: variables set"
}

create_env dev '[]'
create_env prod "[{\"type\": \"User\", \"id\": $reviewer_id}]"
set_vars dev cloudpilot-dev-r3lx
set_vars prod cloudpilot-prod-r3lx
