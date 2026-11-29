#!/usr/bin/env bash
# Lab 2 teardown: puts port 80 back on lab1-map, then deletes the HTTPS frontend.
# Lab 1 stays up. (lab 1's down.sh calls this first, so tearing down lab 1 removes both.)
# Usage:  CONFIRM=yes ./infra/labs/lab-02-https/down.sh
set -euo pipefail
# shellcheck source=SCRIPTDIR/../lib.sh
source "$(dirname "$0")/../lib.sh"
lab_preflight "lab-02-https (down)"

step "Port 80 back to proxying (lab1-map) instead of redirecting"
if exists g compute target-http-proxies describe lab1-http-proxy --global; then
  current="$(g compute target-http-proxies describe lab1-http-proxy --global --format='value(urlMap.basename())')"
  if [[ "$current" == "lab2-redirect-map" ]]; then
    g compute target-http-proxies update lab1-http-proxy --global --url-map=lab1-map --format=none
    echo "  lab1-http-proxy: lab2-redirect-map -> lab1-map"
  else
    echo "  lab1-http-proxy already on $current"
  fi
fi

step "HTTPS frontend"
delete_if_exists "compute forwarding-rules" lab2-https-fr --global
delete_if_exists "compute target-https-proxies" lab2-https-proxy --global
delete_if_exists "compute ssl-certificates" lab2-cert --global
delete_if_exists "compute ssl-policies" lab2-ssl-policy --global
delete_if_exists "compute url-maps" lab2-redirect-map --global

remaining_forwarding_rules
