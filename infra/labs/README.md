# Load balancer labs

Hands-on labs for roadmap step 5 ([#6](https://github.com/mallik-code/cloudpilot-sdlc/issues/6)).
The theory and the full lab list are in the [load balancer guide](../../docs/infra.md#load-balancer-guide).

| Lab | Topic | Status |
|---|---|---|
| [lab-01-global-alb](lab-01-global-alb/) | Global external ALB, serverless NEGs, path routing, ingress lock, LB logs | ready |
| [lab-02-https](lab-02-https/) | HTTPS, managed certificate, HTTP→HTTPS redirect, SSL policy, HTTP/3 | ready |
| lab-03 | Advanced routing: header/query rules, rewrites, weighted split, fault injection | planned |
| lab-04 | Multi-region failover and outlier detection | planned |
| lab-05 | Cloud CDN, Cloud Armor, IAP | planned |
| lab-06 | Regional and internal ALBs | planned |
| lab-07 | Network LBs on VMs, Internet NEG | planned |

## Rules for every lab

- **Dev project only.** `lib.sh` refuses prod unless `LAB_ALLOW_PROD=yes`.
- **`cloudpilot` gcloud configuration only**: never your default one.
- **`up.sh` is idempotent**: safe to re-run after a failure.
- **Always run `down.sh` when you stop.** It ends by listing any forwarding rules left, since
  each one is billed by the hour.
- **Write your prediction before each experiment**, then record what happened in the lab's
  *Findings* table.

Scripts are bash. On Windows, run them from Git Bash or a VS Code terminal (which uses the
`cloudpilot` configuration automatically).
