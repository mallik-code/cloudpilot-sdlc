#!/usr/bin/env bash
# Lab 2 - HTTPS on top of lab 1: Google-managed certificate, SSL policy, QUIC, HTTP->HTTPS redirect.
#
#   https://<ip>.nip.io ─► lab2-https-fr (lab1-ip:443) ─► lab2-https-proxy ─► lab1-map (unchanged)
#                                                          ├ lab2-cert        (Google-managed)
#                                                          └ lab2-ssl-policy  (TLS >= 1.2, MODERN)
#   http://...          ─► lab1-http-fr  (lab1-ip:80)  ─► lab1-http-proxy  ─► lab2-redirect-map (301 to https)
#
# Needs lab 1 to be up. The redirect is switched on only once HTTPS works, so plain HTTP keeps
# working while the certificate provisions (15-60 minutes). Idempotent: re-run to resume.
# Usage:  CONFIRM=yes ./infra/labs/lab-02-https/up.sh
set -euo pipefail
# shellcheck source=SCRIPTDIR/../lib.sh
source "$(dirname "$0")/../lib.sh"
lab_preflight "lab-02-https (up)"

step "Lab 1 must be up (this lab reuses its IP, URL map and backends)"
for r in "addresses lab1-ip" "url-maps lab1-map" "target-http-proxies lab1-http-proxy"; do
  read -r kind name <<< "$r"
  exists g compute "$kind" describe "$name" --global || {
    echo "  missing $name: run CONFIRM=yes ./infra/labs/lab-01-global-alb/up.sh first" >&2; exit 1; }
done
IP="$(g compute addresses describe lab1-ip --global --format='value(address)')"
DOMAIN="${IP//./-}.nip.io"   # nip.io is public wildcard DNS: 34-107-133-202.nip.io -> 34.107.133.202
echo "  IP $IP, domain $DOMAIN"

step "Google-managed certificate for $DOMAIN"
exists g compute ssl-certificates describe lab2-cert --global || \
  g compute ssl-certificates create lab2-cert --global --domains="$DOMAIN" --format=none

step "SSL policy: MODERN profile, TLS 1.2 minimum"
exists g compute ssl-policies describe lab2-ssl-policy --global || \
  g compute ssl-policies create lab2-ssl-policy --global --profile=MODERN --min-tls-version=1.2 --format=none

step "Target HTTPS proxy (same URL map as lab 1, QUIC/HTTP3 enabled) + forwarding rule on 443"
exists g compute target-https-proxies describe lab2-https-proxy --global || \
  g compute target-https-proxies create lab2-https-proxy --global --url-map=lab1-map \
    --ssl-certificates=lab2-cert --ssl-policy=lab2-ssl-policy --quic-override=ENABLE --format=none
exists g compute forwarding-rules describe lab2-https-fr --global || \
  g compute forwarding-rules create lab2-https-fr --global --load-balancing-scheme=EXTERNAL_MANAGED \
    --address=lab1-ip --target-https-proxy=lab2-https-proxy --ports=443 --format=none

step "Waiting for the certificate (Google checks that $DOMAIN resolves to $IP; usually 15-60 min)"
last=""
for i in $(seq 1 90); do
  status="$(g compute ssl-certificates describe lab2-cert --global \
    --format='value(managed.status,managed.domainStatus)')"
  [[ "$status" != "$last" ]] && printf '  %s  %s\n' "$(date +%H:%M:%S)" "$status" && last="$status"
  [[ "$status" == ACTIVE* ]] && break
  [[ "$i" == 90 ]] && { echo "  still not ACTIVE after 90 min; re-run this script later" >&2; exit 1; }
  sleep 60
done

step "Waiting for https://$DOMAIN to answer (the new certificate takes a few minutes to reach every edge)"
for i in $(seq 1 40); do
  code="$(curl -s -o /dev/null -w '%{http_code}' "https://$DOMAIN/health" || true)"
  printf '  attempt %2d: HTTP %s\n' "$i" "$code"
  [[ "$code" == "200" ]] && break
  [[ "$i" == 40 ]] && { echo "  HTTPS not answering yet; re-run this script later" >&2; exit 1; }
  sleep 15
done

step "HTTP -> HTTPS redirect (port 80 now answers 301 instead of proxying)"
if ! exists g compute url-maps describe lab2-redirect-map --global; then
  spec="$(mktemp)"
  cat > "$spec" <<YAML
name: lab2-redirect-map
defaultUrlRedirect:
  httpsRedirect: true
  redirectResponseCode: MOVED_PERMANENTLY_DEFAULT
YAML
  g compute url-maps import lab2-redirect-map --global --source="$spec" --format=none
  rm -f "$spec"
fi
g compute target-http-proxies update lab1-http-proxy --global --url-map=lab2-redirect-map --format=none

cat <<EOF2

Lab 2 is up:  https://$DOMAIN
Try:
  curl -sI http://$DOMAIN/hello                  # 301 -> https (redirect can take a few minutes)
  curl -s  https://$DOMAIN/hello | python -m json.tool
  curl -sI https://$DOMAIN/ | grep -i alt-svc    # HTTP/3 advertised
Tear down when done:  CONFIRM=yes ./infra/labs/lab-02-https/down.sh   (lab 1 stays up)
EOF2
