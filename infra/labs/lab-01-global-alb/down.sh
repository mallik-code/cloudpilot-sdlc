#!/usr/bin/env bash
# Lab 1 teardown. Deletes in reverse dependency order, then restores Cloud Run ingress to
# `all` (CD's smoke tests call the run.app tag URLs, which a locked ingress would refuse).
# Usage:  CONFIRM=yes ./infra/labs/lab-01-global-alb/down.sh
set -euo pipefail
# shellcheck source=SCRIPTDIR/../lib.sh
source "$(dirname "$0")/../lib.sh"
lab_preflight "lab-01-global-alb (down)"

# Lab 2's HTTPS frontend uses lab1-map and lab1-ip, so it has to go first.
if exists g compute target-https-proxies describe lab2-https-proxy --global || \
   exists g compute url-maps describe lab2-redirect-map --global; then
  step "Lab 2 is built on lab 1: tearing it down first"
  CONFIRM=yes "$(dirname "$0")/../lab-02-https/down.sh"
fi

step "Frontend"
delete_if_exists "compute forwarding-rules" lab1-http-fr --global
delete_if_exists "compute target-http-proxies" lab1-http-proxy --global
delete_if_exists "compute url-maps" lab1-map --global

step "Backends"
delete_if_exists "compute backend-services" lab1-be-svc-a --global
delete_if_exists "compute backend-services" lab1-be-svc-b --global
delete_if_exists "compute network-endpoint-groups" lab1-neg-svc-a-usc1 --region=us-central1
delete_if_exists "compute network-endpoint-groups" lab1-neg-svc-a-euw1 --region=europe-west1
delete_if_exists "compute network-endpoint-groups" lab1-neg-svc-b-usc1 --region=us-central1

step "Static IP (reserved but unused IPs are billed too)"
delete_if_exists "compute addresses" lab1-ip --global

step "Cloud Run ingress back to 'all'"
for pair in "svc-a us-central1" "svc-a europe-west1" "svc-b us-central1"; do
  read -r svc region <<< "$pair"
  current="$(g run services describe "$svc" --region="$region" \
    --format='value(metadata.annotations."run.googleapis.com/ingress")')"
  if [[ "$current" != "all" ]]; then
    g run services update "$svc" --region="$region" --ingress=all --format=none
    echo "  $svc ($region): $current -> all"
  else
    echo "  $svc ($region): already all"
  fi
done

remaining_forwarding_rules
