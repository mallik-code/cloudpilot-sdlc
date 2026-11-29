#!/usr/bin/env bash
# Shared helpers for the load balancer labs. Sourced by each lab's up.sh / down.sh.
#
# Safety:
# - always the `cloudpilot` gcloud configuration, never your default one
# - the dev project by default; refuses prod unless LAB_ALLOW_PROD=yes
# - shows account + project and asks before doing anything (CONFIRM=yes skips the prompt)

CONFIG="${GCLOUD_CONFIG:-cloudpilot}"
PROJECT="${LAB_PROJECT:-cloudpilot-dev-r3lx}"

g() { gcloud --configuration="$CONFIG" --project="$PROJECT" --quiet "$@"; }
step() { printf '\n==> %s\n' "$*"; }
exists() { "$@" >/dev/null 2>&1; }

lab_preflight() {
  local lab="$1"
  if [[ "$PROJECT" == *prod* && "${LAB_ALLOW_PROD:-}" != "yes" ]]; then
    echo "Refusing to run a lab in $PROJECT (set LAB_ALLOW_PROD=yes to override)." >&2
    exit 1
  fi
  echo "lab           : $lab"
  echo "gcloud config : $CONFIG"
  echo "account       : $(gcloud config get account --configuration="$CONFIG" 2>/dev/null)"
  echo "project       : $PROJECT"
  if [[ "${CONFIRM:-}" != "yes" ]]; then
    read -r -p "Proceed? [y/N] " answer
    [[ "$answer" == [yY] ]] || { echo "Aborted."; exit 1; }
  fi
}

# delete_if_exists "<gcloud group>" <name> [scope flags...]
#   e.g. delete_if_exists "compute forwarding-rules" lab1-fr --global
delete_if_exists() {
  local -a group
  read -r -a group <<< "$1"
  local name="$2"
  shift 2
  if exists g "${group[@]}" describe "$name" "$@"; then
    g "${group[@]}" delete "$name" "$@" --format=none
    echo "  deleted ${group[*]} $name"
  else
    echo "  (no ${group[*]} $name)"
  fi
}

# add_neg_backend <backend-service> <neg> <region>   (idempotent)
add_neg_backend() {
  local bs="$1" neg="$2" region="$3"
  if g compute backend-services describe "$bs" --global --format="value(backends[].group)" | grep -q "/$neg\$\|/$neg;"; then
    echo "  $neg already a backend of $bs"
  else
    g compute backend-services add-backend "$bs" --global \
      --network-endpoint-group="$neg" --network-endpoint-group-region="$region" --format=none
    echo "  added $neg to $bs"
  fi
}

# create_serverless_neg <name> <region> <cloud-run-service>   (idempotent)
create_serverless_neg() {
  local name="$1" region="$2" service="$3"
  if exists g compute network-endpoint-groups describe "$name" --region="$region"; then
    echo "  $name exists"
  else
    g compute network-endpoint-groups create "$name" --region="$region" \
      --network-endpoint-type=serverless --cloud-run-service="$service" --format=none
    echo "  created $name -> $service ($region)"
  fi
}

remaining_forwarding_rules() {
  step "Forwarding rules still in $PROJECT (each one costs money while it exists)"
  local rules
  rules="$(g compute forwarding-rules list --format='value(name)')"
  if [[ -z "$rules" ]]; then
    echo "  none - nothing is being billed for load balancing"
  else
    while read -r rule; do echo "  $rule"; done <<< "$rules"
  fi
}
