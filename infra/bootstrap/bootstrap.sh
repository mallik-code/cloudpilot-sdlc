#!/usr/bin/env bash
# One-time, human-run bootstrap of a cloudpilot environment project (dev or prod).
#
# Creates what CD needs but must NOT be able to create for itself:
#   - APIs, a runtime service account with no roles, a deployer service account
#   - a Workload Identity pool trusting ONLY this GitHub repo + GitHub environment
#     (keyless: GitHub's OIDC token is exchanged for a short-lived Google token)
#   - the Artifact Registry repo (dev only; prod pulls the same image from dev)
#   - placeholder Cloud Run services with public invoker IAM, so CD only needs
#     run.developer and never manages IAM itself
#
# Idempotent: re-running skips what already exists. Step 6 (Terraform) takes this over.
#
# Usage:  CONFIRM=yes ./infra/bootstrap/bootstrap.sh dev|prod
set -euo pipefail

ENV="${1:?usage: bootstrap.sh dev|prod}"
CONFIG="${GCLOUD_CONFIG:-cloudpilot}"   # never the default gcloud config

GITHUB_REPO="mallik-code/cloudpilot-sdlc"
GITHUB_REPO_ID="1476784950"            # immutable; survives renames, unlike the name
DEV_PROJECT="cloudpilot-dev-r3lx"
PROD_PROJECT="cloudpilot-prod-r3lx"
REGION="us-central1"
AR_REPO="cloudpilot"                   # lives in the dev project
POOL="github"
PROVIDER="cloudpilot-sdlc"
DEPLOYER="github-deployer"
RUNTIME="echo-runtime"
PLACEHOLDER_IMAGE="us-docker.pkg.dev/cloudrun/container/hello"
# service:region pairs that CD deploys to
SERVICES=("svc-a:us-central1" "svc-a:europe-west1" "svc-b:us-central1")

case "$ENV" in
  dev) PROJECT="$DEV_PROJECT" ;;
  prod) PROJECT="$PROD_PROJECT" ;;
  *) echo "ENV must be dev or prod" >&2; exit 2 ;;
esac

g() { gcloud --configuration="$CONFIG" --project="$PROJECT" --quiet "$@"; }
step() { printf '\n==> %s\n' "$*"; }
exists() { "$@" >/dev/null 2>&1; }

# ---------------------------------------------------------------- safety check
ACCOUNT="$(gcloud config get account --configuration="$CONFIG" 2>/dev/null)"
PROJECT_NUMBER="$(g projects describe "$PROJECT" --format='value(projectNumber)')"
echo "gcloud config : $CONFIG"
echo "account       : $ACCOUNT"
echo "project       : $PROJECT ($PROJECT_NUMBER), env=$ENV"
if [[ "${CONFIRM:-}" != "yes" ]]; then
  read -r -p "Proceed with this account and project? [y/N] " answer
  [[ "$answer" == [yY] ]] || { echo "Aborted."; exit 1; }
fi

DEPLOYER_EMAIL="$DEPLOYER@$PROJECT.iam.gserviceaccount.com"
RUNTIME_EMAIL="$RUNTIME@$PROJECT.iam.gserviceaccount.com"
POOL_PRINCIPAL_SET="principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL/attribute.environment/$ENV"

# ---------------------------------------------------------------- APIs
step "Enable APIs"
g services enable run.googleapis.com artifactregistry.googleapis.com iam.googleapis.com \
  iamcredentials.googleapis.com sts.googleapis.com

# ---------------------------------------------------------------- service accounts
step "Service accounts"
exists g iam service-accounts describe "$RUNTIME_EMAIL" || g iam service-accounts create "$RUNTIME" \
  --display-name="echo service runtime" \
  --description="Identity the echo service runs as. Deliberately has no roles."
exists g iam service-accounts describe "$DEPLOYER_EMAIL" || g iam service-accounts create "$DEPLOYER" \
  --display-name="GitHub Actions deployer ($ENV)" \
  --description="Impersonated by GitHub Actions ($GITHUB_REPO, environment $ENV) via WIF."

# ---------------------------------------------------------------- workload identity federation
step "Workload Identity pool + GitHub OIDC provider"
exists g iam workload-identity-pools describe "$POOL" --location=global || \
  g iam workload-identity-pools create "$POOL" --location=global --display-name="GitHub Actions"
exists g iam workload-identity-pools providers describe "$PROVIDER" --location=global \
  --workload-identity-pool="$POOL" || \
  g iam workload-identity-pools providers create-oidc "$PROVIDER" \
    --location=global --workload-identity-pool="$POOL" \
    --display-name="$GITHUB_REPO" \
    --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.repository_id=assertion.repository_id,attribute.environment=assertion.environment,attribute.ref=assertion.ref" \
    --attribute-condition="assertion.repository_id == '$GITHUB_REPO_ID' && assertion.environment == '$ENV'"

step "Let GitHub jobs in environment '$ENV' impersonate the deployer"
g iam service-accounts add-iam-policy-binding "$DEPLOYER_EMAIL" \
  --role=roles/iam.workloadIdentityUser --member="$POOL_PRINCIPAL_SET" --format=none

# ---------------------------------------------------------------- deployer permissions
step "Deployer: deploy Cloud Run revisions, run them as the runtime SA"
g projects add-iam-policy-binding "$PROJECT" --role=roles/run.developer \
  --member="serviceAccount:$DEPLOYER_EMAIL" --condition=None --format=none
g iam service-accounts add-iam-policy-binding "$RUNTIME_EMAIL" --role=roles/iam.serviceAccountUser \
  --member="serviceAccount:$DEPLOYER_EMAIL" --format=none

# ---------------------------------------------------------------- artifact registry
if [[ "$ENV" == "dev" ]]; then
  step "Artifact Registry repo (dev project, immutable tags)"
  exists g artifacts repositories describe "$AR_REPO" --location="$REGION" || \
    g artifacts repositories create "$AR_REPO" --location="$REGION" --repository-format=docker \
      --immutable-tags --disable-vulnerability-scanning \
      --description="cloudpilot images; built once, promoted to prod by digest"
  g artifacts repositories add-iam-policy-binding "$AR_REPO" --location="$REGION" \
    --role=roles/artifactregistry.writer --member="serviceAccount:$DEPLOYER_EMAIL" --format=none
else
  # Both identities need read access to the dev-built image:
  # - the prod Cloud Run service agent pulls it when starting instances
  # - the prod deployer: Cloud Run checks the deploying identity can read the image
  #   (otherwise PERMISSION_DENIED on artifactregistry.repositories.downloadArtifacts)
  step "Prod deployer and Cloud Run service agent may read images from the dev registry"
  g beta services identity create --service=run.googleapis.com --format=none
  for member in \
    "serviceAccount:service-$PROJECT_NUMBER@serverless-robot-prod.iam.gserviceaccount.com" \
    "serviceAccount:$DEPLOYER_EMAIL"; do
    gcloud --configuration="$CONFIG" --project="$DEV_PROJECT" --quiet \
      artifacts repositories add-iam-policy-binding "$AR_REPO" --location="$REGION" \
      --role=roles/artifactregistry.reader --member="$member" --format=none
  done
fi

# ---------------------------------------------------------------- placeholder services
step "Placeholder Cloud Run services (public; CD replaces the image)"
for pair in "${SERVICES[@]}"; do
  svc="${pair%%:*}" region="${pair##*:}"
  if exists g run services describe "$svc" --region="$region"; then
    echo "  $svc ($region) exists"
  else
    g run deploy "$svc" --region="$region" --image="$PLACEHOLDER_IMAGE" \
      --service-account="$RUNTIME_EMAIL" --allow-unauthenticated --ingress=all \
      --min-instances=0 --max-instances=2 --labels="app=cloudpilot,env=$ENV" --format=none
    echo "  $svc ($region) created"
  fi
done

# ---------------------------------------------------------------- outputs for GitHub
step "GitHub environment '$ENV' variables (not secrets: none of these grant access by themselves)"
echo "GCP_PROJECT_ID=$PROJECT"
echo "GCP_WIF_PROVIDER=projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/$POOL/providers/$PROVIDER"
echo "GCP_DEPLOYER_SA=$DEPLOYER_EMAIL"
echo "GCP_RUNTIME_SA=$RUNTIME_EMAIL"
echo "GCP_IMAGE_REPO=$REGION-docker.pkg.dev/$DEV_PROJECT/$AR_REPO/echo-service"
