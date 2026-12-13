## Documentation

> The project documentation, in reading order: from the brief to the demo.

Each document matches a deliverable from section 4 of the [subject](00-subject.md).

| # | Document | Deliverable |
|---|---|---|
| 0 | [Project subject](00-subject.md) | Brief |
| 1 | [Requirements](01-requirements.md) | 1 |
| 2 | [DevSecOps state of the art](02-state-of-the-art.md) | 1 |
| 3 | [Architecture](03-architecture.md) | 4 and 7 |
| 4 | [Pipeline security policy](04-security-policy.md) | 5 |
| 5 | [Securing the pipeline, controls and evidence](05-cicd-controls.md) | Phase 5 |
| 6 | [Developer guide](06-developer-guide.md) | 7 |
| 7 | [Before and after test report](07-test-report.md) | 6 |
| 8 | [Demo scenario](08-demo.md) | 8 |

## Evidence

Raw reports live in [`evidence/`](evidence): the [kube-bench](evidence/kube-bench-k3s-cis-1.11.txt) output, the [Docker Bench](evidence/docker-bench.txt) output and the [DefectDojo summary](evidence/defectdojo.md).

## Supporting tools

| Tool | Role |
|---|---|
| [`tools/defectdojo/`](../tools/defectdojo/README.md) | Centralising and triaging findings |
| [`scripts/metrics.py`](../scripts/metrics.py) | Pipeline metrics: durations, block rate, MTTR |
| [`scripts/demo-vulnerable.sh`](../scripts/demo-vulnerable.sh) | Trapped pull request for the demo |
| [`infra/runner/setup-runner.sh`](../infra/runner/setup-runner.sh) | Hardened runner setup |
| [`infra/host/harden-docker.sh`](../infra/host/harden-docker.sh) | Docker host CIS hardening |
