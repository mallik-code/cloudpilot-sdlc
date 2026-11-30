#!/usr/bin/env bash
# One-time GCP setup for the FTA Benefit Navigator (fta-service + fta-web), per environment.
# Idempotent: safe to re-run; every step checks before it creates.
#
#   CONFIRM=yes infra/fta/bootstrap-fta.sh dev
#
# Prerequisite: infra/bootstrap/bootstrap.sh has run for the same environment (WIF pool,
# github-deployer identity, Artifact Registry). This script adds only what FTA needs:
#   - APIs: Firestore, Vertex AI, Identity Platform, API Keys
#   - Firestore (Native) database, region-pinned (the location can never change)
#   - one private bucket for BOM uploads and generated worksheets
#   - runtime identities: fta-service-runtime (least privilege), fta-web-runtime (no roles)
#   - placeholder Cloud Run services so CD (run.developer) can roll out without IAM admin
#   - Identity Platform with email-link sign-in, and a browser API key restricted to it
set -euo pipefail

ENV="${1:?usage: bootstrap-fta.sh dev|prod}"
CONFIG="${GCLOUD_CONFIG:-cloudpilot}"   # never the default gcloud config

DEV_PROJECT="cloudpilot-dev-r3lx"
PROD_PROJECT="cloudpilot-prod-r3lx"
DATA_REGION="us-central1"               # Firestore + bucket; services in other regions read across
SERVICE_REGIONS=("us-central1" "europe-west1")
DEPLOYER="github-deployer"
SERVICE_RUNTIME="fta-service-runtime"
WEB_RUNTIME="fta-web-runtime"
PLACEHOLDER_IMAGE="us-docker.pkg.dev/cloudrun/container/hello"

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

BUCKET="$PROJECT-fta-files"
DEPLOYER_EMAIL="$DEPLOYER@$PROJECT.iam.gserviceaccount.com"
SERVICE_RUNTIME_EMAIL="$SERVICE_RUNTIME@$PROJECT.iam.gserviceaccount.com"
WEB_RUNTIME_EMAIL="$WEB_RUNTIME@$PROJECT.iam.gserviceaccount.com"

# ---------------------------------------------------------------- APIs
step "Enable APIs"
g services enable firestore.googleapis.com aiplatform.googleapis.com \
  identitytoolkit.googleapis.com apikeys.googleapis.com secretmanager.googleapis.com

# ---------------------------------------------------------------- data
step "Firestore (Native) in $DATA_REGION"
exists g firestore databases describe --database="(default)" || \
  g firestore databases create --database="(default)" --location="$DATA_REGION" \
    --type=firestore-native --delete-protection

step "Bucket gs://$BUCKET (private, uniform access)"
exists g storage buckets describe "gs://$BUCKET" || \
  g storage buckets create "gs://$BUCKET" --location="$DATA_REGION" \
    --uniform-bucket-level-access --public-access-prevention

# ---------------------------------------------------------------- identities
step "Runtime service accounts"
exists g iam service-accounts describe "$SERVICE_RUNTIME_EMAIL" || \
  g iam service-accounts create "$SERVICE_RUNTIME" --display-name="fta-service runtime" \
    --description="Identity fta-service runs as: Firestore user, one bucket, Vertex AI user."
exists g iam service-accounts describe "$WEB_RUNTIME_EMAIL" || \
  g iam service-accounts create "$WEB_RUNTIME" --display-name="fta-web runtime" \
    --description="Identity fta-web (static nginx) runs as. Deliberately has no roles."

step "Least-privilege roles for $SERVICE_RUNTIME"
for role in roles/datastore.user roles/aiplatform.user; do
  g projects add-iam-policy-binding "$PROJECT" --role="$role" \
    --member="serviceAccount:$SERVICE_RUNTIME_EMAIL" --condition=None --format=none
done
g storage buckets add-iam-policy-binding "gs://$BUCKET" --role=roles/storage.objectUser \
  --member="serviceAccount:$SERVICE_RUNTIME_EMAIL" --format=none

step "Let the deployer run services as the FTA runtime identities"
for sa in "$SERVICE_RUNTIME_EMAIL" "$WEB_RUNTIME_EMAIL"; do
  g iam service-accounts add-iam-policy-binding "$sa" --role=roles/iam.serviceAccountUser \
    --member="serviceAccount:$DEPLOYER_EMAIL" --format=none
done

# ---------------------------------------------------------------- placeholder services
# Public invoker: fta-web is a static site and fta-service checks ID tokens itself.
# Created here so CD only needs run.developer (no IAM admin) to roll out new revisions.
step "Placeholder Cloud Run services"
for region in "${SERVICE_REGIONS[@]}"; do
  for pair in "fta-service:$SERVICE_RUNTIME_EMAIL" "fta-web:$WEB_RUNTIME_EMAIL"; do
    svc="${pair%%:*}"; sa="${pair#*:}"
    exists g run services describe "$svc" --region="$region" || \
      g run deploy "$svc" --region="$region" --image="$PLACEHOLDER_IMAGE" \
        --service-account="$sa" --min-instances=0 --max-instances=1 \
        --labels="app=fta,env=$ENV" --allow-unauthenticated
    g run services add-iam-policy-binding "$svc" --region="$region" \
      --member=allUsers --role=roles/run.invoker --format=none
  done
done

# ---------------------------------------------------------------- Identity Platform
TOKEN="$(gcloud auth print-access-token --configuration="$CONFIG")"
idp() {
  curl -fsS -H "Authorization: Bearer $TOKEN" -H "x-goog-user-project: $PROJECT" \
    -H "Content-Type: application/json" "$@"
}
IDP_ADMIN="https://identitytoolkit.googleapis.com/admin/v2/projects/$PROJECT"

step "Identity Platform: initialise (no-op if already done)"
idp -X POST "https://identitytoolkit.googleapis.com/v2/projects/$PROJECT/identityPlatform:initializeAuth" \
  -d '{}' >/dev/null 2>&1 || echo "    already initialised"

step "Identity Platform: email-link sign-in and authorised domains"
WEB_DOMAINS=()
for region in "${SERVICE_REGIONS[@]}"; do
  WEB_DOMAINS+=("fta-web-$PROJECT_NUMBER.$region.run.app")
done
DOMAINS_JSON="$(printf '"%s",' localhost "$PROJECT.firebaseapp.com" "$PROJECT.web.app" "${WEB_DOMAINS[@]}")"
idp -X PATCH "$IDP_ADMIN/config?updateMask=signIn.email,authorizedDomains" -d "{
  \"signIn\": {\"email\": {\"enabled\": true, \"passwordRequired\": false}},
  \"authorizedDomains\": [${DOMAINS_JSON%,}]
}" >/dev/null

step "Browser API key, restricted to the sign-in APIs and the web app's origins"
# --allowed-referrers takes ONE comma-separated list; repeating the flag keeps only the last.
REFERRERS="http://localhost:5173/*,https://$PROJECT.firebaseapp.com/*"
for d in "${WEB_DOMAINS[@]}"; do REFERRERS+=",https://$d/*"; done
KEY_TARGETS=(--api-target=service=identitytoolkit.googleapis.com
             --api-target=service=securetoken.googleapis.com)
KEY_NAME="$(g services api-keys list --filter='displayName=fta-web' --format='value(name)' | head -n1)"
if [[ -z "$KEY_NAME" ]]; then
  # The create output includes the key string; keep it out of terminal logs.
  g services api-keys create --display-name=fta-web "${KEY_TARGETS[@]}" \
    --allowed-referrers="$REFERRERS" >/dev/null 2>&1
  KEY_NAME="$(g services api-keys list --filter='displayName=fta-web' --format='value(name)' | head -n1)"
else
  g services api-keys update "$KEY_NAME" "${KEY_TARGETS[@]}" \
    --allowed-referrers="$REFERRERS" >/dev/null 2>&1
fi

# ---------------------------------------------------------------- outputs
cat <<EOF

Done. Values for the GitHub '$ENV' environment variables (gh variable set --env $ENV):
  FTA_PROJECT_ID=$PROJECT
  FTA_BUCKET=$BUCKET
  FTA_SERVICE_RUNTIME_SA=$SERVICE_RUNTIME_EMAIL
  FTA_WEB_RUNTIME_SA=$WEB_RUNTIME_EMAIL
  FTA_FIREBASE_AUTH_DOMAIN=$PROJECT.firebaseapp.com
  FTA_FIREBASE_API_KEY=\$(gcloud --configuration=$CONFIG services api-keys get-key-string $KEY_NAME --format='value(keyString)')
(The browser API key is public by design; it is restricted to the sign-in APIs and the web origins.)

Google sign-in (optional, console only): Identity Platform > Providers > Add Google,
using an OAuth client from APIs & Services > Credentials. Then set FTA_GOOGLE_SIGN_IN=true.
EOF
