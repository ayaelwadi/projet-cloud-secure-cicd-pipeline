## DefectDojo

> The project's vulnerability dashboard: it gathers the reports of every pipeline tool and tracks each finding from detection to fix.

DefectDojo aggregates the reports from Gitleaks, Semgrep, Trivy, Checkov and ZAP. It deduplicates findings from one run to the next, tracks their lifecycle (active, fixed, false positive, accepted risk) and computes metrics such as findings by severity and time to fix.

## Starting it

It runs on demand on the VM, because it needs about 1.5 GB of RAM and does not fit alongside the cluster on 3.8 GB:

```bash
k3d cluster stop devsecops
./tools/defectdojo/start.sh
DD_URL=http://10.10.100.135:8080 DD_PASSWORD='<see .env>' ./scripts/defectdojo-import.sh <run-id>
docker compose -f tools/defectdojo/docker-compose.yml down
k3d cluster start devsecops
```

[`start.sh`](start.sh) generates a `.env` file with random secrets, ignored by Git, then starts the services. Stopping the cluster is optional, but it frees memory. [`defectdojo-import.sh`](../../scripts/defectdojo-import.sh) then imports the reports of a pipeline run, from a machine with `gh` installed.

## Importing reports

| Report, run artifact | DefectDojo import type |
|---|---|
| `gitleaks.sarif`, `semgrep.sarif`, `trivy-fs.sarif`, `trivy-image.sarif`, `checkov.sarif` | `SARIF` |
| `baseline.xml`, `api.xml`, produced by ZAP | `ZAP Scan` |

The import uses `reimport-scan` with `auto_create_context`: one `SecureNotes` product, one CI/CD engagement per branch and one test per tool. Successive reimports close fixed findings automatically, which gives the time to fix, or MTTR.

Images come from Docker Hub and are pinned by version and digest. DefectDojo's default registry logs the IP addresses of pulls.
