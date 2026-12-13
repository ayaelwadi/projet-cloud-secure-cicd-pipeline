# 3. Dossier d'architecture

## 3.1 Vue d'ensemble

```mermaid
flowchart TB
  subgraph DEV[Poste développeur]
    PC[pre-commit<br/>gitleaks · ruff · hadolint]
  end
  subgraph GH[GitHub]
    REPO[(Dépôt public<br/>rulesets · CODEOWNERS<br/>push protection)]
    subgraph HOSTED[Runners hébergés, éphémères]
      CI[Secrets · Lint/tests · SAST · SCA · IaC]
      IMG[Build · scan · licences<br/>SBOM · signature]
      GATE{Quality gate}
      PROMO[Promotion GitOps<br/>env/production]
    end
    SEC[Onglet Security<br/>SARIF]
    GHCR[(GHCR<br/>images + signatures<br/>+ attestations)]
  end
  subgraph SIG[Sigstore public]
    FUL[Fulcio CA]
    REK[(Rekor<br/>journal de transparence)]
  end
  subgraph VM[VM de laboratoire Ubuntu 24.04]
    RUN[Runner auto-hébergé<br/>utilisateur gh-runner<br/>SA ci-deployer]
    ZAP[OWASP ZAP<br/>conteneur]
    subgraph K3D[Cluster k3d / k3s]
      KY[Kyverno<br/>admission]
      ARGO[Argo CD]
      STG[ns staging<br/>PSS restricted · default-deny]
      PRD[ns production<br/>PSS restricted · default-deny]
    end
    DD[DefectDojo<br/>à la demande]
  end

  PC --> REPO --> CI --> IMG --> GHCR
  IMG -- OIDC --> FUL
  IMG --> REK
  CI & IMG --> SEC
  IMG --> RUN -- helm --atomic --> STG
  RUN --> ZAP -- DAST --> STG
  ZAP --> GATE --> PROMO --> REPO
  ARGO -- pull env/production --> REPO
  ARGO --> PRD
  KY -. vérifie signature + SBOM .-> GHCR
  KY -. contrôle .-> STG & PRD
```

## 3.2 Flux de livraison

| Étape | Déclencheur | Où | Bloquant si… |
|---|---|---|---|
| pre-commit | `git commit` | poste | secret détecté, lint, Dockerfile |
| Secrets (Gitleaks) | PR + push | hébergé | un secret dans **tout l'historique** |
| Lint & tests | PR + push | hébergé | ruff, test en échec, couverture < 85 % |
| SAST (Semgrep) | PR + push | hébergé | constat de sévérité ERROR |
| SCA (Trivy fs) | PR + push | hébergé | CVE CRITICAL/HIGH **avec correctif** |
| IaC (Checkov, Hadolint, Trivy config) | PR + push | hébergé | tout échec non justifié |
| Image | PR + push | hébergé | CVE CRITICAL/HIGH corrigeable dans l'image, licence interdite |
| Publication, SBOM, signature | push `main` | hébergé (OIDC) | — |
| Staging | push `main` | runner VM | signature invalide, rollout KO (rollback auto), smoke test |
| DAST (ZAP) | push `main` | runner VM | règle FAIL (`security/zap/rules.tsv`) |
| Quality gate | toujours | hébergé | un contrôle en échec → blocage + notification |
| Approbation | environnement `production` | GitHub | refus du relecteur |
| Promotion GitOps | après approbation | hébergé | — (commit sur `env/production`) |
| Production | Argo CD | cluster | Kyverno refuse l'image ; Argo CD non *Healthy* |

## 3.3 Choix techniques justifiés

### Application et image
- **Flask + SQLAlchemy Core + PostgreSQL** : petite surface, requêtes 100 % paramétrées, validation d'entrée
  stricte, erreurs JSON génériques, en-têtes de sécurité (CSP `default-src 'none'`, `X-Frame-Options`…).
- Le front n'utilise que `textContent` (pas d'`innerHTML`) : pas de XSS côté client, CSP sans `unsafe-inline`.
- Secrets lus depuis des **fichiers montés** (`*_FILE`), jamais depuis des variables d'environnement.
- **Dockerfile** multi-stage, base **Alpine épinglée par digest** (0 CVE CRITICAL/HIGH contre 56 pour
  `python:3.12-slim` au moment du choix), dépendances installées avec `--require-hashes`, utilisateur non-root
  10001, **pip et apk supprimés** de l'image finale, `HEALTHCHECK`.

### Pipeline
- **Permissions** : `contents: read` par défaut, élévation explicite par job (`packages: write`,
  `id-token: write`, `security-events: write`, `contents: write` pour la seule promotion).
- **Actions épinglées par SHA** + liste blanche d'actions au niveau du dépôt + *SHA pinning required*.
- Outils lancés en conteneurs **épinglés par digest** (Gitleaks, Semgrep, Checkov, ZAP).
- Double passe Trivy : une passe SARIF (toutes sévérités, visibilité) et une passe *gate* (seuil bloquant).
- Jobs auto-hébergés uniquement sur `push` vers `main` : une PR (même d'un fork) ne s'exécute jamais sur la VM.

### Kubernetes
- **k3d** (k3s dans Docker) : cluster complet en quelques secondes, recréable, API liée à `127.0.0.1`,
  secrets chiffrés au repos (`--secrets-encryption`), Traefik et metrics-server désactivés (RAM).
- **Terraform** gère la base du cluster : namespaces avec **PSS restricted** (enforce/audit/warn), quotas,
  LimitRange, **NetworkPolicy default-deny**, Kyverno, Argo CD, RBAC de la CI.
- **Chart Helm** durci : `readOnlyRootFilesystem`, `drop: [ALL]`, `seccompProfile: RuntimeDefault`,
  `automountServiceAccountToken: false`, ressources, sondes, NetworkPolicies app↔db, image **par digest
  uniquement** (le chart échoue sinon). Le secret de la base est **généré dans le cluster** au premier
  déploiement et conservé (`lookup` Helm / `ignoreDifferences` Argo CD).
- **Kyverno (CEL)** :
  - `verify-image-signature` (ImageValidatingPolicy) : signature keyless de l'identité
    `…/devsecops.yml@refs/heads/main` **et** attestation SBOM CycloneDX, vérifiées via Rekor ;
  - `pod-supply-chain-and-hardening` (ValidatingPolicy) : registres de confiance, digest obligatoire,
    requests/limits, root FS en lecture seule ;
  - autogen sur Deployments/StatefulSets/ReplicaSets : le refus apparaît dès le `helm upgrade`.

### Staging *push* vs production *pull*
- **Staging** est déployé par la CI (feedback rapide, nécessaire au DAST) avec un ServiceAccount limité au
  namespace `staging`.
- **Production** n'est jamais touchée par la CI : la CI ajoute un commit à la branche **append-only**
  `env/production` (arbre testé + digest signé) ; **Argo CD** le tire et le réconcilie. Le projet Argo CD
  `securenotes` n'autorise que ce dépôt, ce namespace et une liste fermée de types de ressources.

## 3.4 Environnements

| | Staging | Production |
|---|---|---|
| Namespace | `staging` | `production` |
| Accès | NodePort 30080 | NodePort 30081 |
| Déploiement | Helm par la CI (`--atomic`) | Argo CD (auto-sync, prune, self-heal) |
| Réplicas app | 1 | 2 |
| Quotas | 1 CPU / 1 Gi | 2 CPU / 1,5 Gi |
| Approbation | non | relecteur requis (environnement GitHub) |

## 3.5 Reconstruction de l'environnement

```bash
k3d cluster create --config infra/k3d/cluster.yaml
cd infra/terraform
terraform init -backend-config="path=$HOME/.tfstate/devsecops.tfstate"
terraform apply
sudo infra/runner/setup-runner.sh "$(gh api -X POST repos/zak-li/secure-cicd-pipeline/actions/runners/registration-token --jq .token)"
```

## 3.6 Évolutions possibles
- Cloud managé (EKS/AKS) avec fédération OIDC GitHub → cloud (aucune clé statique), registre privé.
- Runners éphémères (Actions Runner Controller, un pod par job) au lieu d'un runner persistant.
- SLSA Build L3 : reusable workflow isolé pour build + signature, vérification de provenance à l'admission.
- Déploiement *canary* avec Argo Rollouts et analyse automatique des métriques.
- TLS (cert-manager), Ingress, WAF ; supervision Prometheus/Grafana et alerting.
