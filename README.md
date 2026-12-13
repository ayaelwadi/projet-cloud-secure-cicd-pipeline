# Chaîne CI/CD sécurisée (DevSecOps)

[![devsecops](https://github.com/zak-li/secure-cicd-pipeline/actions/workflows/devsecops.yml/badge.svg?branch=main)](https://github.com/zak-li/secure-cicd-pipeline/actions/workflows/devsecops.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/zak-li/secure-cicd-pipeline/badge)](https://scorecard.dev/viewer/?uri=github.com/zak-li/secure-cicd-pipeline)

PFA 5ᵉ année – CIR – *Mise en place d'une chaîne CI/CD sécurisée (DevSecOps)*. L'énoncé complet est dans
[docs/00-sujet.md](docs/00-sujet.md).

Le projet livre une application de démonstration, **SecureNotes** (interface web, API REST et PostgreSQL),
au moyen d'une chaîne CI/CD qui **détecte automatiquement les vulnérabilités, bloque les livraisons non
conformes et se protège elle-même**.

```mermaid
flowchart LR
  A[Commit] --> B[Pre-commit<br/>gitleaks, ruff, hadolint]
  B --> C[CI : secrets · lint/tests · SAST · SCA · IaC]
  C --> D[Image : build · scan · licences<br/>SBOM · signature Cosign]
  D --> E[Staging k3d<br/>Helm --atomic]
  E --> F[DAST OWASP ZAP]
  F --> G{Quality gate}
  G -- KO --> H[Blocage + notification]
  G -- OK --> I[Approbation manuelle]
  I --> J[Promotion GitOps<br/>branche env/production]
  J --> K[Argo CD → production<br/>Kyverno : images signées seulement]
```

## Contrôles de sécurité

| Étape | Outils |
|---|---|
| Secrets | Gitleaks (pre-commit, puis historique complet en CI) |
| SAST | Semgrep (règles publiques + règles projet), Ruff (règles Bandit `S`) |
| SCA / licences | Trivy, Dependabot (délai de 7 jours avant une nouvelle version) |
| Conteneur | Hadolint, Trivy (vulnérabilités et configuration), Syft (SBOM CycloneDX), Cosign sans clé (Sigstore), provenance SLSA |
| IaC | Terraform, Helm, Checkov |
| Déploiement | k3d (k3s), Helm, Argo CD (GitOps), Kyverno + Pod Security Standards |
| DAST | OWASP ZAP (baseline + scan d'API OpenAPI) |
| Benchmarks CIS | kube-bench (k3s), Docker Bench |
| Centralisation | DefectDojo, métriques du pipeline (`scripts/metrics.py`) |
| Chaîne elle-même | Actions épinglées par SHA, permissions minimales, OIDC, CODEOWNERS, rulesets, environnements protégés, OpenSSF Scorecard |

## Organisation du dépôt

```
.
├── app/                     Application SecureNotes (Flask) : code, tests, dépendances épinglées avec hash
├── Dockerfile               Image multi-stage, Alpine épinglée par digest, non-root, sans pip ni apk à l'exécution
├── .github/
│   ├── workflows/           Pipeline DevSecOps (devsecops.yml) et OpenSSF Scorecard
│   ├── dependabot.yml       Mises à jour des dépendances, actions et images
│   └── CODEOWNERS           Revue obligatoire des fichiers sensibles
├── security/                Politiques des outils de sécurité (policy as code)
│   ├── checkov.yaml         Périmètre Checkov (Terraform, manifestes rendus, Dockerfile)
│   ├── trivy-ignore.yaml    Exceptions Trivy (justifiées et datées)
│   ├── trivy-license.yaml   Licences interdites
│   ├── semgrep/             Règles SAST propres au projet
│   └── zap/                 Règles DAST et spécification OpenAPI de l'API
├── deploy/
│   ├── helm/securenotes/    Chart de l'application (PSS restricted, FS en lecture seule, NetworkPolicies)
│   ├── policies/            Politiques d'admission Kyverno (signature, registre, digest, durcissement)
│   ├── argocd/              Projet et Application Argo CD de production
│   └── envs/                État désiré de la production (réécrit sur la branche env/production)
├── infra/
│   ├── terraform/           Namespaces, quotas, default-deny, Kyverno, Argo CD, RBAC du runner
│   ├── k3d/                 Cluster de laboratoire
│   ├── runner/              Installation du runner auto-hébergé (moindre privilège)
│   └── host/                Durcissement CIS de l'hôte Docker
├── tools/defectdojo/        Tableau de bord de vulnérabilités (à la demande)
├── scripts/                 Démonstration, import DefectDojo, métriques
└── docs/                    Sujet, cahier des charges, état de l'art, architecture, politique, rapports, preuves
```

## Démarrage rapide

Pour un développeur :

```bash
pip install pre-commit && pre-commit install      # garde-fous locaux (secrets, lint)
cd app && python -m venv .venv && . .venv/bin/activate
pip install --require-hashes -r requirements.txt -r requirements-dev.txt
pytest                                             # tests + couverture >= 85 %
```

Pour reconstruire l'environnement de laboratoire (VM Linux avec Docker), voir le
[dossier d'architecture](docs/03-architecture.md) et le [guide du développeur](docs/06-guide-developpeur.md) :

```bash
k3d cluster create --config infra/k3d/cluster.yaml
terraform -chdir=infra/terraform init -backend-config="path=$HOME/.tfstate/devsecops.tfstate"
terraform -chdir=infra/terraform apply
```

## Documentation

| Document | Contenu |
|---|---|
| [Sujet](docs/00-sujet.md) | Énoncé du projet |
| [Cahier des charges](docs/01-cahier-des-charges.md) | Périmètre, exigences, correspondance avec le sujet |
| [État de l'art](docs/02-etat-de-l-art.md) | DevSecOps, référentiels, attaques de la chaîne d'approvisionnement, comparatif d'outils |
| [Architecture](docs/03-architecture.md) | Schémas, flux, choix techniques |
| [Politique de sécurité](docs/04-politique-securite.md) | Seuils bloquants, exceptions, faux positifs, délais de correction |
| [Contrôles de la chaîne](docs/05-controles-cicd.md) | OWASP Top 10 CI/CD : contrôles appliqués et preuves |
| [Guide du développeur](docs/06-guide-developpeur.md) | Travailler avec la chaîne, corriger un blocage |
| [Rapport de tests](docs/07-rapport-tests.md) | Avant / après, métriques, benchmarks CIS |
| [Démonstration](docs/08-demonstration.md) | Scénario de soutenance |

## Licence

[MIT](LICENSE)
