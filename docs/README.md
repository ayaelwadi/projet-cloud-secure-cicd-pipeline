# Documentation

| # | Document | Livrable du sujet (§4) |
|---|---|---|
| 0 | [Sujet du projet](00-sujet.md) | — |
| 1 | [Cahier des charges](01-cahier-des-charges.md) | 1 |
| 2 | [État de l'art DevSecOps](02-etat-de-l-art.md) | 1 |
| 3 | [Dossier d'architecture](03-architecture.md) | 4, 7 |
| 4 | [Politique de sécurité du pipeline](04-politique-securite.md) | 5 |
| 5 | [Sécurisation de la chaîne : contrôles et preuves](05-controles-cicd.md) | Phase 5 |
| 6 | [Guide du développeur](06-guide-developpeur.md) | 7 |
| 7 | [Rapport de tests avant / après DevSecOps](07-rapport-tests.md) | 6 |
| 8 | [Scénario de démonstration](08-demonstration.md) | 8 |

Preuves brutes : [`evidence/`](evidence/) (kube-bench, Docker Bench, synthèse DefectDojo).

Outils complémentaires : [`tools/defectdojo/`](../tools/defectdojo/README.md) (centralisation),
[`scripts/metrics.py`](../scripts/metrics.py) (métriques), [`scripts/demo-vulnerable.sh`](../scripts/demo-vulnerable.sh)
(démonstration), [`infra/runner/setup-runner.sh`](../infra/runner/setup-runner.sh) (runner durci),
[`infra/host/harden-docker.sh`](../infra/host/harden-docker.sh) (durcissement CIS de l'hôte Docker).
