## Documentation

> La documentation du projet, rangée dans l'ordre où elle se lit : du sujet à la démonstration.

Chaque document correspond à un livrable de la section 4 du [sujet](00-sujet.md).

| # | Document | Livrable du sujet |
|---|---|---|
| 0 | [Sujet du projet](00-sujet.md) | Énoncé |
| 1 | [Cahier des charges](01-cahier-des-charges.md) | 1 |
| 2 | [État de l'art DevSecOps](02-etat-de-l-art.md) | 1 |
| 3 | [Dossier d'architecture](03-architecture.md) | 4 et 7 |
| 4 | [Politique de sécurité du pipeline](04-politique-securite.md) | 5 |
| 5 | [Sécurisation de la chaîne, contrôles et preuves](05-controles-cicd.md) | Phase 5 |
| 6 | [Guide du développeur](06-guide-developpeur.md) | 7 |
| 7 | [Rapport de tests avant et après DevSecOps](07-rapport-tests.md) | 6 |
| 8 | [Scénario de démonstration](08-demonstration.md) | 8 |

## Preuves

Les rapports bruts se trouvent dans [`evidence/`](evidence) : la sortie de [kube-bench](evidence/kube-bench-k3s-cis-1.11.txt), celle de [Docker Bench](evidence/docker-bench.txt) et la [synthèse DefectDojo](evidence/defectdojo.md).

## Outils complémentaires

| Outil | Rôle |
|---|---|
| [`tools/defectdojo/`](../tools/defectdojo/README.md) | Centralisation et triage des constats |
| [`scripts/metrics.py`](../scripts/metrics.py) | Métriques du pipeline : durées, taux de blocage, MTTR |
| [`scripts/demo-vulnerable.sh`](../scripts/demo-vulnerable.sh) | PR piégée de la démonstration |
| [`infra/runner/setup-runner.sh`](../infra/runner/setup-runner.sh) | Installation du runner durci |
| [`infra/host/harden-docker.sh`](../infra/host/harden-docker.sh) | Durcissement CIS de l'hôte Docker |
