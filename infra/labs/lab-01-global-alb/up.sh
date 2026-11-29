#!/usr/bin/env bash
# Lab 1 - Global external Application Load Balancer in front of Cloud Run.
#
#   client ─► forwarding rule (lab1-ip:80) ─► target HTTP proxy ─► URL map
#                                                                   ├─ /b, /b/*  ─► lab1-be-svc-b ─► NEG svc-b (us-central1)
#                                                                   └─ default   ─► lab1-be-svc-a ─► NEG svc-a (us-central1)
#                                                                                                  └► NEG svc-a (europe-west1)
# Idempotent: re-running skips what already exists.
# Usage:  CONFIRM=yes ./infra/labs/lab-01-global-alb/up.sh
set -euo pipefail
# shellcheck source=SCRIPTDIR/../lib.sh
source "$(dirname "$0")/../lib.sh"
lab_preflight "lab-01-global-alb (up)"

step "Compute Engine API (load balancers live in Compute)"
g services enable compute.googleapis.com

step "Serverless NEGs: one per Cloud Run service per region"
create_serverless_neg lab1-neg-svc-a-usc1 us-central1 svc-a
create_serverless_neg lab1-neg-svc-a-euw1 europe-west1 svc-a
create_serverless_neg lab1-neg-svc-b-usc1 us-central1 svc-b

step "Backend services (global, Envoy-based EXTERNAL_MANAGED, request logging on)"
for bs in lab1-be-svc-a lab1-be-svc-b; do
  exists g compute backend-services describe "$bs" --global || \
    g compute backend-services create "$bs" --global --load-balancing-scheme=EXTERNAL_MANAGED \
      --enable-logging --logging-sample-rate=1.0 --format=none
done
add_neg_backend lab1-be-svc-a lab1-neg-svc-a-usc1 us-central1
add_neg_backend lab1-be-svc-a lab1-neg-svc-a-euw1 europe-west1
add_neg_backend lab1-be-svc-b lab1-neg-svc-b-usc1 us-central1

step "Static global IP"
exists g compute addresses describe lab1-ip --global || g compute addresses create lab1-ip --global --format=none
IP="$(g compute addresses describe lab1-ip --global --format='value(address)')"
echo "  $IP"

step "URL map: /b and /b/* -> svc-b, everything else -> svc-a"
if ! exists g compute url-maps describe lab1-map --global; then
  g compute url-maps create lab1-map --global --default-service=lab1-be-svc-a --format=none
  g compute url-maps add-path-matcher lab1-map --global --path-matcher-name=main \
    --default-service=lab1-be-svc-a --new-hosts='*' --path-rules='/b=lab1-be-svc-b,/b/*=lab1-be-svc-b' \
    --format=none
fi

step "Target HTTP proxy + forwarding rule on port 80"
exists g compute target-http-proxies describe lab1-http-proxy --global || \
  g compute target-http-proxies create lab1-http-proxy --global --url-map=lab1-map --format=none
exists g compute forwarding-rules describe lab1-http-fr --global || \
  g compute forwarding-rules create lab1-http-fr --global --load-balancing-scheme=EXTERNAL_MANAGED \
    --address=lab1-ip --target-http-proxy=lab1-http-proxy --ports=80 --format=none

step "Waiting for the load balancer to start answering (usually 2-5 minutes)"
for i in $(seq 1 40); do
  code="$(curl -s -o /dev/null -w '%{http_code}' "http://$IP/health" || true)"
  printf '  attempt %2d: HTTP %s\n' "$i" "$code"
  [[ "$code" == "200" ]] && break
  sleep 15
done

cat <<EOF

Lab 1 is up:  http://$IP
Try:
  curl http://$IP/hello                    # svc-a, nearest region
  curl http://$IP/b/orders                 # svc-b (note: path is NOT rewritten)
  curl -I http://$IP/anything              # x-echo-* headers show who answered
Tear down when done:  CONFIRM=yes ./infra/labs/lab-01-global-alb/down.sh
EOF
