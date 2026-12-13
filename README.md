## Secure CI/CD Pipeline

> `secure-cicd-pipeline` : une chaîne CI/CD sécurisée de bout en bout, qui détecte les vulnérabilités à chaque commit, bloque les livraisons non conformes et se protège elle-même, sans ralentir les développeurs.

Le projet répond au sujet 2 du PFA, *Mise en place d'une chaîne CI/CD sécurisée (DevSecOps)*, dont l'énoncé complet se trouve dans [`docs/00-sujet.md`](docs/00-sujet.md). Il livre une application de démonstration, [`SecureNotes`](app/securenotes/routes.py), composée d'une interface web, d'une API REST et d'une base PostgreSQL, au moyen d'une chaîne [`GitHub Actions`](.github/workflows/devsecops.yml) qui enchaîne contrôles statiques, analyse de l'image, déploiement en staging, test dynamique et promotion GitOps vers la production.

## Sommaire

- [Fonctionnement](#fonctionnement)
- [Contrôles de sécurité](#contrôles-de-sécurité)
- [Démarrage rapide](#démarrage-rapide)
- [API de l'application](#api-de-lapplication)
- [Organisation du dépôt](#organisation-du-dépôt)
- [Documentation](#documentation)
- [Licence](#licence)

## Fonctionnement

Chaque commit passe d'abord par des garde-fous locaux déclarés dans [`.pre-commit-config.yaml`](.pre-commit-config.yaml) : Gitleaks, Ruff et Hadolint arrêtent un secret ou une erreur évidente avant même le premier push. Une pull request déclenche ensuite, en parallèle sur des runners hébergés et éphémères, la recherche de secrets sur tout l'historique, le lint et les tests, l'analyse statique du code, l'analyse des dépendances, le contrôle de l'infrastructure et la construction de l'image. La PR ne peut être fusionnée que si les sept contrôles requis sont verts et si ses commits sont signés.

Une fois le code fusionné sur `main`, l'image est publiée sur GHCR par digest, accompagnée d'un SBOM CycloneDX attesté, d'une provenance SLSA et d'une signature Cosign sans clé liée à l'identité du workflow. Le runner auto-hébergé de la VM de laboratoire vérifie cette signature, déploie l'image en staging avec [`Helm --atomic`](deploy/helm/securenotes), puis lance OWASP ZAP contre l'application en cours d'exécution.

Le job `Quality gate` rassemble alors tous les résultats. Si un seul contrôle échoue, la livraison s'arrête et le résumé du run indique lequel. Sinon, la production attend l'approbation d'un relecteur dans l'environnement GitHub `production`. Après approbation, la CI n'agit jamais directement sur la production : elle ajoute un commit sur la branche `env/production`, et [`Argo CD`](deploy/argocd) tire ce commit puis réconcilie le cluster. À l'admission, [`Kyverno`](deploy/policies) refuse toute image qui n'a pas été signée par le workflow de `main` ou qui n'a pas d'attestation SBOM.

## Contrôles de sécurité

Les seuils bloquants, les exceptions et le traitement des faux positifs sont décrits dans la [politique de sécurité](docs/04-politique-securite.md). Les politiques des outils sont versionnées dans [`security/`](security).

| Étape | Outils | Bloque si |
|---|---|---|
| Secrets | `Gitleaks` en pre-commit puis sur tout l'historique en CI, push protection GitHub | un secret est détecté |
| Qualité et tests | `Ruff` avec les règles Bandit `S`, `pytest` sur SQLite et PostgreSQL 17 | un test échoue ou la couverture passe sous 85 % |
| SAST | `Semgrep`, règles publiques et [règles du projet](security/semgrep/securenotes.yml) | un constat de sévérité `ERROR` |
| SCA et licences | `Trivy`, `Dependabot` avec un délai de 7 jours | une CVE `CRITICAL` ou `HIGH` corrigeable, une [licence interdite](security/trivy-license.yaml) |
| Image | `Trivy`, `Syft`, `Cosign` sans clé, provenance SLSA | une CVE `CRITICAL` ou `HIGH` corrigeable dans l'image |
| Infrastructure | `Checkov`, `Hadolint`, `Trivy config` | une mauvaise configuration non justifiée |
| DAST | `OWASP ZAP` baseline et scan d'API piloté par [OpenAPI](security/zap/openapi.yaml) | une règle classée `FAIL` dans [`rules.tsv`](security/zap/rules.tsv) |
| Admission | `Kyverno`, Pod Security Standards `restricted` | une image non signée, sans digest ou d'un registre non approuvé |
| Benchmarks CIS | `kube-bench` profil k3s, `Docker Bench` | contrôles relancés et documentés dans [`docs/evidence`](docs/evidence) |
| Centralisation | `DefectDojo`, onglet Security de GitHub, [`scripts/metrics.py`](scripts/metrics.py) | sans objet |

La chaîne elle-même est protégée : actions épinglées par SHA et limitées à une liste blanche, permissions minimales par job, OIDC à la place de toute clé statique, `CODEOWNERS` sur les fichiers sensibles, rulesets sur `main` et `env/production`, commits signés obligatoires et environnement de production protégé. La correspondance complète avec l'OWASP Top 10 CI/CD se trouve dans [`docs/05-controles-cicd.md`](docs/05-controles-cicd.md).

## Démarrage rapide

### 1. Poste du développeur

Installez les garde-fous locaux puis l'application, avec des dépendances vérifiées par hash :

```bash
git clone https://github.com/zak-li/secure-cicd-pipeline.git
cd secure-cicd-pipeline
pip install pre-commit && pre-commit install
cd app
python3.12 -m venv .venv && . .venv/bin/activate
pip install --require-hashes --no-deps -r requirements.txt -r requirements-dev.txt
pytest
```

Lancez l'application en local, sur une base SQLite en mémoire :

```bash
flask --app securenotes.wsgi run
```

La signature des commits, obligatoire sur `main`, est expliquée dans le [guide du développeur](docs/06-guide-developpeur.md).

### 2. Environnement de laboratoire

Sur une VM Linux équipée de Docker, le cluster et sa base se recréent entièrement par le code, à partir de [`infra/k3d/cluster.yaml`](infra/k3d/cluster.yaml) et de [`infra/terraform`](infra/terraform) :

```bash
k3d cluster create --config infra/k3d/cluster.yaml
terraform -chdir=infra/terraform init -backend-config="path=$HOME/.tfstate/devsecops.tfstate"
terraform -chdir=infra/terraform apply
```

Le runner auto-hébergé s'installe ensuite avec [`infra/runner/setup-runner.sh`](infra/runner/setup-runner.sh), sous un utilisateur dédié sans sudo. Le [dossier d'architecture](docs/03-architecture.md) détaille chaque composant.

## API de l'application

Les routes sont définies dans [`app/securenotes/routes.py`](app/securenotes/routes.py). Toutes les entrées sont validées en type et en longueur, les requêtes SQL sont paramétrées et les erreurs sont renvoyées en JSON générique.

| Méthode | Route | Description |
|---|---|---|
| GET | `/` | Interface web |
| GET | `/healthz` | Sonde de vie |
| GET | `/readyz` | Sonde de disponibilité, vérifie la base |
| GET | `/api/notes?q=` | Liste des notes, avec recherche facultative |
| POST | `/api/notes` | Crée une note (`title` jusqu'à 120 caractères, `body` jusqu'à 4000) |
| GET | `/api/notes/{id}` | Lit une note |
| DELETE | `/api/notes/{id}` | Supprime une note, exige l'en-tête `X-API-Key` |

Les deux environnements de la VM exposent l'application sur le port `30080` pour le staging et `30081` pour la production.

## Organisation du dépôt

```
.
├── app/                     Application SecureNotes (Flask), tests et dépendances épinglées avec hash
├── Dockerfile               Image multi-stage, Alpine épinglée par digest, non-root, sans pip ni apk
├── .github/                 Pipeline DevSecOps, OpenSSF Scorecard, Dependabot et CODEOWNERS
├── security/                Politiques des outils : Checkov, Trivy, Semgrep, ZAP
├── deploy/
│   ├── helm/securenotes/    Chart de l'application, durci (PSS restricted, NetworkPolicies)
│   ├── policies/            Politiques d'admission Kyverno
│   ├── argocd/              Projet et Application Argo CD de la production
│   └── envs/                État désiré de la production, promu sur env/production
├── infra/
│   ├── terraform/           Namespaces, quotas, default-deny, Kyverno, Argo CD, RBAC du runner
│   ├── k3d/                 Cluster de laboratoire
│   ├── runner/              Installation du runner auto-hébergé
│   └── host/                Durcissement CIS de l'hôte Docker
├── tools/defectdojo/        Tableau de bord des vulnérabilités, démarré à la demande
├── scripts/                 Démonstration, import DefectDojo, métriques du pipeline
└── docs/                    Sujet, conception, politique, rapports et preuves
```

## Documentation

| Document | Contenu |
|---|---|
| [Sujet](docs/00-sujet.md) | Énoncé du projet |
| [Cahier des charges](docs/01-cahier-des-charges.md) | Objectifs, périmètre, exigences et livrables |
| [État de l'art](docs/02-etat-de-l-art.md) | DevSecOps, référentiels, attaques de la chaîne d'approvisionnement, choix des outils |
| [Architecture](docs/03-architecture.md) | Composants, flux de livraison et choix techniques |
| [Politique de sécurité](docs/04-politique-securite.md) | Seuils bloquants, exceptions, faux positifs et délais de correction |
| [Contrôles de la chaîne](docs/05-controles-cicd.md) | OWASP Top 10 CI/CD, contrôles appliqués et preuves |
| [Guide du développeur](docs/06-guide-developpeur.md) | Travailler avec la chaîne et corriger un blocage |
| [Rapport de tests](docs/07-rapport-tests.md) | Comparaison avant et après, métriques, benchmarks CIS |
| [Démonstration](docs/08-demonstration.md) | Scénario de la soutenance |

Les vulnérabilités se signalent en privé, comme l'explique [`SECURITY.md`](SECURITY.md).

## Licence

Ce projet est distribué sous licence [MIT](LICENSE).
