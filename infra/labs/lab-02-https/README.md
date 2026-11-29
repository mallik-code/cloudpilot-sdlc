# Lab 2: HTTPS, managed certificate, redirect, SSL policy, HTTP/3

Add an HTTPS frontend to the lab 1 load balancer. Nothing behind the URL map changes: the
backends, NEGs and routing are reused. Only the **frontend** (what the client connects to) grows.

```
https://34-107-133-202.nip.io ─► lab2-https-fr (lab1-ip:443) ─► lab2-https-proxy ─► lab1-map (from lab 1)
                                                                ├ lab2-cert        Google-managed certificate
                                                                └ lab2-ssl-policy  TLS 1.2+, MODERN ciphers
http://...                    ─► lab1-http-fr  (lab1-ip:80)  ─► lab1-http-proxy  ─► lab2-redirect-map  (301 → https)
```

**Why nip.io?** A managed certificate needs a domain name that resolves to the LB's IP. nip.io is
free public wildcard DNS: `34-107-133-202.nip.io` resolves to `34.107.133.202`. No domain to buy.

**Cost:** nothing extra. The first five global forwarding rules share one hourly charge, and
Google-managed certificates are free.

## Run

Lab 1 must be up first.

```bash
CONFIRM=yes ./infra/labs/lab-02-https/up.sh     # 15-60 min, mostly waiting for the certificate
CONFIRM=yes ./infra/labs/lab-02-https/down.sh   # removes lab 2 only; lab 1 keeps working
```

`up.sh` turns the HTTP→HTTPS redirect on **last**, after HTTPS answers. Turning it on earlier would
send every HTTP visitor to an HTTPS endpoint that can't complete a handshake yet.

### Optional: build it in the console first

**Network services → Load balancing → lab1-map → Edit → Frontend configuration → Add frontend IP
and port**: protocol HTTPS, IP `lab1-ip`, port 443, create a Google-managed certificate for the
nip.io domain, enable HTTP/3, pick or create an SSL policy, and tick *Enable HTTP to HTTPS
redirect*. Afterwards, compare the resources the wizard created (`gcloud compute
target-https-proxies list`, `url-maps list`) with what `up.sh` creates: the wizard's redirect is
a hidden extra URL map, the same trick as `lab2-redirect-map`.

## Experiments

Set these once: `D=34-107-133-202.nip.io` and `IP=34.107.133.202`.

### 1. Watch the certificate get issued

```bash
gcloud compute ssl-certificates describe lab2-cert --global --configuration=cloudpilot \
  --project=cloudpilot-dev-r3lx --format="yaml(managed,expireTime)"
```

Predict: how does Google prove you control the domain, when you never uploaded anything?

It requests the certificate from a public CA using an HTTP challenge answered **by the load
balancer itself**. That only works if DNS for the domain points at the LB's IP and the 443
frontend exists. `domainStatus` goes `PROVISIONING` → `ACTIVE`. If DNS were wrong, it would show
`FAILED_NOT_VISIBLE`.

### 2. Who signed it?

```bash
curl -sv https://$D/health -o /dev/null 2>&1 | grep -E "subject:|issuer:|expire date|SSL connection"
```

Predict: which CA, how long is it valid, which TLS version is negotiated?

### 3. The redirect

```bash
curl -sI http://$D/hello?x=1 | grep -iE "^HTTP|^location"
```

Predict: status code, and does the path and query string survive?

The LB answers the redirect itself: Cloud Run never sees the request (check its logs). The
`MOVED_PERMANENTLY_DEFAULT` code is 301; `PERMANENT_REDIRECT` (308) would also keep the method
for a POST.

### 4. Call it by IP instead of name

```bash
curl -sv https://$IP/health -o /dev/null 2>&1 | grep -iE "subject|no alternative|SSL"
curl -sk https://$IP/health
```

Predict: does the LB refuse, or serve the nip.io certificate to a client that asked for an IP?

The certificate is chosen by **SNI** (the name the client sends during the handshake). With no
name, the LB serves its first certificate anyway, and the client rejects it because the name
doesn't match. `-k` skips that check, and the request then works.

### 5. Is TLS 1.1 refused?

```bash
openssl s_client -connect $IP:443 -servername $D -tls1_1 -cipher 'DEFAULT@SECLEVEL=0' </dev/null 2>&1 | grep -iE "alert|protocol|Cipher is"
openssl s_client -connect $IP:443 -servername $D -tls1_2 </dev/null 2>&1 | grep -iE "protocol|Cipher is"
```

Predict: what does each return? Then look at `x-forwarded-proto` in `curl -s https://$D/hello`:
the backend still receives plain HTTP from the LB, and this header is how it knows the client
used HTTPS.

### 6. HTTP/3 (QUIC)

```bash
curl -sI https://$D/ | grep -i alt-svc
```

Predict: does curl use HTTP/3 straight away?

No. The first response is HTTP/2 over TCP and **advertises** HTTP/3 with `alt-svc: h3=":443"`.
Clients that support QUIC switch for the next requests. In Chrome DevTools → Network, right-click
the column header to add *Protocol* and reload: `h2` first, then `h3`.

## Findings

| # | Prediction | Observed | Surprise / lesson |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |
| 4 | | | |
| 5 | | | |
| 6 | | | |
