# Lab 1: Global external Application Load Balancer

Put one global anycast IP in front of three Cloud Run services in two regions, route by path,
and see what the load balancer adds to every request.

```
client ─► lab1-http-fr (lab1-ip:80) ─► lab1-http-proxy ─► lab1-map
                                                            ├─ /b, /b/*  ─► lab1-be-svc-b ─► lab1-neg-svc-b-usc1 ─► svc-b (us-central1)
                                                            └─ default   ─► lab1-be-svc-a ─┬► lab1-neg-svc-a-usc1 ─► svc-a (us-central1)
                                                                                           └► lab1-neg-svc-a-euw1 ─► svc-a (europe-west1)
```

**Cost:** about $0.025/hour for the forwarding rule, plus a few cents of logging. Run `down.sh`
when you finish a session.

## Run

```bash
CONFIRM=yes ./infra/labs/lab-01-global-alb/up.sh     # ~3 min to create, then 2-5 min to start serving
CONFIRM=yes ./infra/labs/lab-01-global-alb/down.sh   # deletes everything, restores ingress
```

## Experiments

For each one: **write your prediction first**, then run it, then compare.

### 1. What the load balancer adds

```bash
curl -s http://<IP>/hello | python -m json.tool
```

Predict: how many entries will `client.forwarded_for` have? Which new headers will appear?

Look at `client.forwarded_for` (now `<your IP>, <LB IP>`), `likely_client_ip`, and in
`request.headers`: `via: 1.1 google`, `x-forwarded-proto`, `x-cloud-trace-context`.
Compare with calling the run.app URL directly (one entry, no `via`).

### 2. Which region answers you

```bash
curl -s http://<IP>/hello | python -c "import json,sys; print(json.load(sys.stdin)['service'])"
```

Predict: you're in India; `svc-a` runs in us-central1 and europe-west1. Which one answers?

A global load balancer sends each client to the **closest healthy backend region** (by
network latency from the Google edge where you entered), not round-robin. Run it 10 times: does it
ever change?

### 3. Path routing without rewriting

```bash
curl -s http://<IP>/b/orders | python -c "import json,sys; d=json.load(sys.stdin); print(d['service']['service'], d['request']['path'])"
```

Predict: which service answers, and what `path` does it see?

`svc-b` answers but sees `/b/orders`: the URL map **chooses** a backend, it doesn't
**change** the path. Rewriting is lab 3.

### 4. Lock the front door (ingress)

Right now the run.app URLs still work, so anyone can bypass the load balancer (and later its
Cloud Armor rules). Lock them:

```bash
C="--configuration=cloudpilot --project=cloudpilot-dev-r3lx"
for r in us-central1 europe-west1; do gcloud run services update svc-a --region=$r --ingress=internal-and-cloud-load-balancing $C; done
gcloud run services update svc-b --region=us-central1 --ingress=internal-and-cloud-load-balancing $C
```

Predict: what does the run.app URL return now? And the LB IP?

The direct URL returns **404** (Cloud Run hides that the service exists); the LB keeps working.

> **While ingress is locked, CD's smoke tests fail**: they call the run.app tag URLs from a
> GitHub runner on the internet. `down.sh` restores `--ingress=all`. Making CD work with a locked
> ingress (smoke testing through the LB) is a follow-up for this step.

### 5. Read the load balancer's logs

In the console: **Logging → Logs Explorer**, query:

```
resource.type="http_load_balancer"
resource.labels.forwarding_rule_name="lab1-http-fr"
```

Find your request. Note `httpRequest.latency`, `jsonPayload.statusDetails`
(`response_sent_by_backend`), and the backend service name. Click the trace link: the LB log
line and the echo service's own log lines share one trace.

### 6. What happens on an error?

```bash
curl -s -o /dev/null -w "%{http_code}\n" "http://<IP>/x?status=503"
```

Predict: does the LB retry, change the status, or pass it through? Check `statusDetails` in the log.

## Findings

Record what actually happened (fill in as you go):

| # | Prediction | Observed (2026-11-30) | Surprise / lesson |
|---|---|---|---|
| 1 | LB adds itself to `X-Forwarded-For` | Through LB: `forwarded_for = [client, LB IP]`, `via: 1.1 google`, `x-forwarded-proto: http`. Direct: one entry, no `via`, `https` | The LB is a proxy: it terminates the client connection and opens a new one to Cloud Run. Port 80 only means plain HTTP (browser shows "Not secure"); fixed in lab 2. |
| 2 | From India, `svc-a` answers from europe-west1 | 10/10 from **us-central1** | The client reached the LB over **IPv4 via a corporate VPN/proxy egress** (direct calls used the home ISP's IPv6). "Nearest" means nearest to where traffic **enters Google's network**, not where the user sits. The LB IP is IPv4-only, so the IPv6 path wasn't available. |
| 3 | `svc-b` answers `/b/orders` | `svc-b` answered and saw path `/b/orders` | The URL map selects a backend; it does not rewrite the path (lab 3). |
| 4 | | | |
| 5 | | | |
| 6 | LB might retry or mask a 503 | LB returned the backend's **503** unchanged | No retries or custom error pages unless configured (labs 3-4). |

Startup sequence after creating the forwarding rule: `000` (no answer) → `502` (edge reachable,
backends not wired yet) → `200`, about 3 minutes in total.
