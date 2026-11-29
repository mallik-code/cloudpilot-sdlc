# Infrastructure (GCP)

Everything about the Google Cloud side: projects, access, Cloud Run, costs, and the load
balancer guide. How code gets deployed is in [ci-cd.md](ci-cd.md); the scripts are in
[`infra/bootstrap/`](../infra/bootstrap/).

## Projects and environments

| Project ID | Display name | Holds |
|---|---|---|
| `cloudpilot-dev-r3lx` | cloudpilot dev | dev services, the Artifact Registry (images for **both** environments), dev identities |
| `cloudpilot-prod-r3lx` | cloudpilot prod | prod services and identities; pulls images from the dev registry |

One project per environment means separate IAM, quotas and blast radius. Deleting a project
removes everything in it, which is the cleanest teardown.

**Finding them in the console:** the project picker opens on **Recent**, which only lists projects
you've opened before. Use the **All** tab (or star the projects), or go directly to
`https://console.cloud.google.com/run?project=cloudpilot-dev-r3lx`.

### gcloud: always use the `cloudpilot` configuration

The laptop has several gcloud configurations for other accounts. This project uses a named
configuration so commands can never hit another account's projects:

```bash
gcloud config configurations create cloudpilot --no-activate
gcloud auth login --configuration=cloudpilot            # the account that owns the trial org
gcloud config set project cloudpilot-dev-r3lx --configuration=cloudpilot
gcloud config set run/region us-central1 --configuration=cloudpilot
```

- VS Code terminals opened in this repo set `CLOUDSDK_ACTIVE_CONFIG_NAME=cloudpilot`
  automatically (see `.vscode/settings.json`).
- Anywhere else, pass `--configuration=cloudpilot` on every command.
- Check before anything that changes state: `gcloud config list` must show the right account.

## Organization policies (secure by default)

| Policy | Effect here |
|---|---|
| `iam.disableServiceAccountKeyCreation`, `…KeyUpload` | No service-account keys can exist, so CI/CD must be keyless (WIF) |
| `iam.automaticIamGrantsForDefaultServiceAccounts` | Default SAs don't get Editor; we use dedicated least-privilege SAs |
| `storage.uniformBucketLevelAccess` | Buckets are IAM-only (relevant for Terraform state, step 6) |
| `compute.restrictProtocolForwardingCreationForTypes` | Limits protocol forwarding (target-instance) rules; standard LB forwarding rules are unaffected |
| *not set:* `iam.allowedPolicyMemberDomains` | Public (`allUsers`) Cloud Run invokers are allowed |

## Identity and access

```mermaid
flowchart LR
  GH["GitHub Actions job<br/>environment: dev | prod"] -- "OIDC token<br/>(repo_id, environment, ref)" --> WIF["Workload Identity pool 'github'<br/>provider 'cloudpilot-sdlc'"]
  WIF -- "short-lived token" --> DEP["github-deployer@&lt;project&gt;"]
  DEP -- "deploys revisions running as" --> RT["echo-runtime@&lt;project&gt;<br/>(no roles)"]
  DEP -- "push images (dev only)" --> AR[("Artifact Registry<br/>cloudpilot")]
```

| Identity | Roles | Why |
|---|---|---|
| `github-deployer@<project>` | `run.developer` (project), `iam.serviceAccountUser` on `echo-runtime` only, `artifactregistry.writer` on the registry (dev) or `artifactregistry.reader` on it (prod: Cloud Run checks the deployer can read the image) | Deploys code; can't change IAM or make services public |
| `echo-runtime@<project>` | **none** | The service needs no GCP access, so a compromise can't reach anything |
| Prod Cloud Run service agent | `artifactregistry.reader` on the dev registry | Pulls the dev-built image when starting prod instances |

The WIF provider accepts a token only if `repository_id == 1476784950` **and**
`environment == dev|prod` (one provider per project). The numeric repository ID survives renames;
the repository name doesn't.

Full rationale and the bootstrap commands: [`infra/bootstrap/README.md`](../infra/bootstrap/README.md).

## Artifact Registry

- Repo: `us-central1-docker.pkg.dev/cloudpilot-dev-r3lx/cloudpilot/echo-service`
- **Immutable tags**: a tag (the git SHA) can never point to a different image.
- Deployments reference images **by digest** (`@sha256:…`), so prod runs byte-for-byte what dev tested.
- Built-in vulnerability scanning is **off** (charged per image); Trivy scans in CI instead.

## Cloud Run

| Setting | Value | Why |
|---|---|---|
| Services | `svc-a` (us-central1, europe-west1), `svc-b` (us-central1) | Two services and two regions give the LB labs something to route between |
| Ingress | `all` (for now) | The LB labs switch to `internal-and-cloud-load-balancing` |
| Invoker | `allUsers` (public) | Set once by bootstrap; CD can't change IAM |
| CPU / memory / concurrency | 1 / 512Mi / 80, startup CPU boost | Small Python service |
| Instances | min 0, **max 2** | Scales to zero when idle; caps cost from runaway traffic |
| Revisions | tagged `sha-<7>` | Every deployment stays addressable, for smoke tests and rollback |

### Rollback

```bash
P=cloudpilot-prod-r3lx; S=svc-a; R=us-central1; C=--configuration=cloudpilot
gcloud run revisions list --service=$S --region=$R --project=$P $C --limit=5
gcloud run services update-traffic $S --region=$R --project=$P $C --to-revisions=<previous-revision>=100
```

Roll back first, then fix forward with a normal PR. The next CD run moves traffic to the fix.

## Cost controls

| Control | Detail |
|---|---|
| Free trial | Ends around **26 Dec 2026**. Load balancer labs are planned to finish before then. |
| Budget **cloudpilot** | ₹2,000 across both projects; email alerts at 50%, 90%, 100% of actual spend and at 100% of forecast |
| Scale to zero | Idle Cloud Run costs nothing; max 2 instances |
| LB labs | Forwarding rules are the main cost (~$0.025/hour each); every lab has a `down` script |

## Load balancer guide

The plan for roadmap **step 5** ([#6](https://github.com/mallik-code/cloudpilot-sdlc/issues/6)). Each lab
will get `up.sh` / `down.sh` under `infra/labs/` and its findings recorded here.

### Which load balancers work with Cloud Run

Cloud Run plugs into load balancers through **serverless NEGs**, which only work with
**Application** (HTTP/S) load balancers:

| Load balancer | Cloud Run backend | Lab |
|---|---|---|
| Global external Application LB (`EXTERNAL_MANAGED`) | ✅ | 1–5 |
| Regional external Application LB | ✅ | 6 |
| Regional internal Application LB | ✅ | 6 |
| Cross-region internal Application LB | ✅ | 6 |
| Classic Application LB (`EXTERNAL`) | ✅ but legacy | skipped |
| Passthrough / proxy **Network** LBs | ❌ need VM backends | 7 (e2-micro VMs) |

### The building blocks

```mermaid
flowchart LR
  C((Client)) --> FR["Forwarding rule<br/>IP:port"] --> TP["Target proxy<br/>HTTP / HTTPS + cert"] --> UM["URL map<br/>host / path / header rules"]
  UM --> BSA["Backend service be-a"] --> NA1["Serverless NEG<br/>svc-a us-central1"] & NA2["Serverless NEG<br/>svc-a europe-west1"]
  UM --> BSB["Backend service be-b"] --> NB["Serverless NEG<br/>svc-b us-central1"]
```

Serverless NEGs have **no ports and no health checks**. The NEG must be in the same region as its
Cloud Run service. `EXTERNAL_MANAGED` (Envoy-based) is required for advanced routing.

### Labs

| # | Lab | What you'll see |
|---|---|---|
| 1 | Global external ALB: NEGs, backend services, URL map, proxy, forwarding rule, static IP. Switch Cloud Run ingress to `internal-and-cloud-load-balancing` | `forwarded_for` gains the LB IP; `Via: 1.1 google`; the run.app URL is now refused |
| 2 | HTTPS: managed certificate on `<ip-with-dashes>.nip.io`, HTTP→HTTPS redirect, SSL policy (TLS ≥ 1.2), QUIC | `request.scheme` = `https`; old TLS versions refused |
| 3 | Advanced routing: path/host/header/query rules, URL rewrite, redirect, weighted split, fault injection, custom headers (`{client_region}`), serverless NEG URL masks | Route to svc-b with `X-Canary: true`; `/split` lands ~80/20; `/chaos` returns injected 503s |
| 4 | Multi-region backend + outlier detection | Requests from India go to the nearest region; with `FAIL_RATE=1` in one region, traffic moves to the other |
| 5 | Edge: Cloud CDN (`cache_control` switch, `Age` header, invalidation), Cloud Armor (IP/geo rules, OWASP WAF, rate limiting, preview mode), IAP | Cache hits in LB logs; `403` from Armor; Google sign-in in front of svc-b |
| 6 | Regional external ALB, regional and cross-region internal ALB, service-to-service via the internal LB | Proxy-only subnets; private IPs reachable only from inside the VPC |
| 7 | Network LBs on e2-micro VMs; Internet NEG | Client IP preserved by passthrough LBs; health checks; TCP proxy |

### Lab 1 skeleton

All commands use the `cloudpilot` configuration and the dev project.

```bash
P=cloudpilot-dev-r3lx; C="--configuration=cloudpilot --project=$P"

# One serverless NEG per Cloud Run service per region
gcloud compute network-endpoint-groups create neg-a-uc --region=us-central1 \
  --network-endpoint-type=serverless --cloud-run-service=svc-a $C
gcloud compute network-endpoint-groups create neg-a-ew --region=europe-west1 \
  --network-endpoint-type=serverless --cloud-run-service=svc-a $C

# Backend service spanning both regions, with request logging
gcloud compute backend-services create be-a --global --load-balancing-scheme=EXTERNAL_MANAGED \
  --enable-logging --logging-sample-rate=1.0 $C
gcloud compute backend-services add-backend be-a --global \
  --network-endpoint-group=neg-a-uc --network-endpoint-group-region=us-central1 $C
gcloud compute backend-services add-backend be-a --global \
  --network-endpoint-group=neg-a-ew --network-endpoint-group-region=europe-west1 $C

# Frontend
gcloud compute addresses create lb-ip --global $C
gcloud compute url-maps create lb-map --default-service=be-a --global $C
gcloud compute target-http-proxies create lb-http-proxy --url-map=lb-map --global $C
gcloud compute forwarding-rules create lb-http-fr --global --load-balancing-scheme=EXTERNAL_MANAGED \
  --address=lb-ip --target-http-proxy=lb-http-proxy --ports=80 $C
```

Expect 404/502 for a few minutes while the configuration propagates.

### Teardown order

Delete in reverse dependency order: **forwarding rules → target proxies → URL maps → backend
services → NEGs → addresses → certificates / security policies.** Then check nothing is left:

```bash
gcloud compute forwarding-rules list --configuration=cloudpilot --project=cloudpilot-dev-r3lx --format="value(name)"
```

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Services missing in the console | Wrong project selected. Use **All** in the project picker, or the direct link above. |
| `Reauthentication failed. cannot prompt during non-interactive execution` | The gcloud token expired: run `gcloud auth login --configuration=cloudpilot` in a terminal. |
| `API … has not been used in project … or it is disabled` | Enable it on the project named in the error (it may be the quota project, not the target). |
| CD deploy job: `Permission denied` on `iam.serviceAccounts.getAccessToken` | The job isn't in the GitHub environment the WIF provider expects, or IAM is still propagating (retry after a minute). |
