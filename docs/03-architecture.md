# 3. Dossier d'architecture

Ce document décrit les composants de la chaîne, le chemin que suit un commit jusqu'à la production et les raisons de chaque choix technique. Il se termine par la reconstruction de l'environnement et par les évolutions envisagées.

## 3.1 Vue d'ensemble

La chaîne s'appuie sur quatre ensembles qui ont chacun un rôle précis.

- `Poste du développeur.` Les hooks [`pre-commit`](../.pre-commit-config.yaml) lancent Gitleaks, Ruff et Hadolint avant chaque commit, et les commits sont signés par une clé SSH.
- `GitHub.` Le dépôt public est protégé par des rulesets, `CODEOWNERS` et la push protection. Les jobs de contrôle et de construction tournent sur des runners hébergés et éphémères. Leurs résultats SARIF alimentent l'onglet Security, et les images, avec leurs signatures et attestations, sont publiées sur GHCR.
- `Sigstore public.` Fulcio délivre le certificat de signature à partir du jeton OIDC du workflow, et Rekor garde la trace publique de chaque signature.
- `VM de laboratoire.` Une VM Ubuntu 24.04 héberge le runner auto-hébergé, qui tourne sous l'utilisateur `gh-runner` avec le ServiceAccount `ci-deployer`, le conteneur OWASP ZAP, un cluster k3d avec Kyverno, Argo CD et les namespaces `staging` et `production`, ainsi que DefectDojo à la demande.

Le flux est le suivant. Un commit poussé sur GitHub passe par les contrôles statiques, puis l'image est construite, signée par OIDC auprès de Fulcio et inscrite dans Rekor. Sur `main`, le runner de la VM déploie l'image en staging avec Helm, puis ZAP l'attaque. Si la quality gate est verte et que la production est approuvée, la CI pousse un commit sur `env/production`. Argo CD tire ce commit et met à jour la production. À chaque création de pod, Kyverno vérifie la signature et l'attestation SBOM de l'image sur GHCR.

## 3.2 Flux de livraison

| Étape | Déclencheur | Où | Bloque si |
|---|---|---|---|
| pre-commit | `git commit` | Poste | un secret, une erreur de lint ou de Dockerfile |
| Secrets, Gitleaks | PR et push | Hébergé | un secret, sur tout l'historique |
| Lint et tests | PR et push | Hébergé | Ruff, un test en échec, une couverture sous 85 % |
| SAST, Semgrep | PR et push | Hébergé | un constat de sévérité `ERROR` |
| SCA, Trivy fs | PR et push | Hébergé | une CVE `CRITICAL` ou `HIGH` qui a un correctif |
| IaC, Checkov, Hadolint, Trivy config | PR et push | Hébergé | tout échec non justifié |
| Image | PR et push | Hébergé | une CVE `CRITICAL` ou `HIGH` corrigeable dans l'image, une licence interdite |
| Publication, SBOM, signature | push sur `main` | Hébergé, avec OIDC | ne bloque pas |
| Staging | push sur `main` | Runner de la VM | une signature invalide, un rollout en échec avec retour arrière automatique, un smoke test raté |
| DAST, ZAP | push sur `main` | Runner de la VM | une règle `FAIL` de [`rules.tsv`](../security/zap/rules.tsv) |
| Quality gate | toujours | Hébergé | un seul contrôle en échec, avec blocage et notification |
| Approbation | environnement `production` | GitHub | le refus du relecteur |
| Promotion GitOps | après approbation | Hébergé | ne bloque pas, c'est un commit sur `env/production` |
| Production | Argo CD | Cluster | un refus de Kyverno, une application qui n'est pas *Healthy* |

## 3.3 Choix techniques

### Application et image

L'application utilise Flask, SQLAlchemy Core et PostgreSQL. Cette pile garde une petite surface d'attaque et permet des requêtes entièrement paramétrées. Les entrées sont validées strictement, les erreurs sont renvoyées en JSON générique et les en-têtes de sécurité sont posés sur chaque réponse, dont une CSP `default-src 'none'` et `X-Frame-Options`. L'interface n'insère le contenu des utilisateurs qu'avec `textContent`, jamais avec `innerHTML`, ce qui supprime le XSS côté client et permet une CSP sans `unsafe-inline`. Les secrets sont lus dans des fichiers montés, désignés par les variables `*_FILE`, et jamais dans des variables d'environnement.

Le [`Dockerfile`](../Dockerfile) est multi-stage. Sa base Alpine, épinglée par digest, avait 0 CVE `CRITICAL` ou `HIGH` au moment du choix, contre 56 pour `python:3.12-slim`. Les dépendances sont installées avec `--require-hashes`, l'image s'exécute sous l'utilisateur non-root `10001`, `pip` et `apk` sont supprimés de l'image finale, et un `HEALTHCHECK` est déclaré.

### Pipeline

Les permissions par défaut se limitent à `contents: read`, et chaque job demande explicitement ce dont il a besoin : `packages: write`, `id-token: write`, `security-events: write`, ou `contents: write` pour la seule promotion. Les actions sont épinglées par SHA, limitées à une liste blanche au niveau du dépôt, et l'épinglage par SHA est imposé par GitHub. Gitleaks, Semgrep, Checkov et ZAP tournent dans des conteneurs épinglés par digest. Trivy passe deux fois : une passe SARIF qui montre toutes les sévérités et une passe bloquante qui applique le seuil. Enfin, les jobs auto-hébergés ne tournent que sur un `push` vers `main`, si bien qu'une PR, même venue d'un fork, ne s'exécute jamais sur la VM.

### Kubernetes

k3d fait tourner k3s dans Docker. Le cluster se crée en quelques secondes et se recrée à volonté. Son API n'écoute que sur `127.0.0.1`, ses secrets sont chiffrés au repos avec `--secrets-encryption`, et Traefik et metrics-server sont désactivés pour économiser la RAM.

[Terraform](../infra/terraform) gère la base du cluster : les namespaces avec Pod Security `restricted` en mode enforce, audit et warn, les quotas et LimitRange, une NetworkPolicy default-deny, Kyverno, Argo CD et le RBAC de la CI.

Le [chart Helm](../deploy/helm/securenotes) est durci : système de fichiers racine en lecture seule, `drop: [ALL]`, `seccompProfile: RuntimeDefault`, `automountServiceAccountToken: false`, ressources et sondes déclarées, NetworkPolicies entre l'application et la base. Il n'accepte qu'une image par digest et échoue sinon. Le mot de passe de la base est généré dans le cluster au premier déploiement puis conservé, grâce à `lookup` côté Helm et à `ignoreDifferences` côté Argo CD.

Les [politiques Kyverno](../deploy/policies) sont écrites en CEL.

- `verify-image-signature.` Cette ImageValidatingPolicy exige une signature sans clé de l'identité `devsecops.yml@refs/heads/main` et une attestation SBOM CycloneDX, toutes deux vérifiées dans Rekor.
- `pod-supply-chain-and-hardening.` Cette ValidatingPolicy impose un registre de confiance, un digest, des requests et limits, et un système de fichiers racine en lecture seule.
- `Autogen.` Les règles s'appliquent aussi aux Deployments, StatefulSets et ReplicaSets, si bien que le refus apparaît dès le `helm upgrade`.

### Staging poussé, production tirée

Le staging est déployé par la CI, car le DAST a besoin d'un retour rapide. Le runner utilise pour cela un ServiceAccount limité au namespace `staging`.

La CI ne touche jamais la production. Elle ajoute un commit à la branche `env/production`, protégée en ajout seul, qui contient l'arbre testé et le digest signé. Argo CD tire ce commit et le réconcilie. Le projet Argo CD `securenotes` n'autorise que ce dépôt, ce namespace et une liste fermée de types de ressources.

## 3.4 Environnements

| | Staging | Production |
|---|---|---|
| Namespace | `staging` | `production` |
| Accès | NodePort `30080` | NodePort `30081` |
| Déploiement | Helm par la CI, avec `--atomic` | Argo CD, avec synchronisation automatique, prune et self-heal |
| Réplicas de l'application | 1 | 2 |
| Quotas | 2 CPU et 1,5 Gi | 3 CPU et 2 Gi |
| Approbation | aucune | un relecteur, dans l'environnement GitHub |

## 3.5 Reconstruction de l'environnement

```bash
k3d cluster create --config infra/k3d/cluster.yaml
cd infra/terraform
terraform init -backend-config="path=$HOME/.tfstate/devsecops.tfstate"
terraform apply
sudo infra/runner/setup-runner.sh "$(gh api -X POST repos/zak-li/secure-cicd-pipeline/actions/runners/registration-token --jq .token)"
```

## 3.6 Évolutions possibles

- `Cloud managé.` EKS ou AKS, avec une fédération OIDC entre GitHub et le cloud pour n'avoir aucune clé statique, et un registre privé.
- `Runners éphémères.` Actions Runner Controller, avec un pod par job à la place d'un runner persistant.
- `SLSA Build L3.` Un workflow réutilisable et isolé pour le build et la signature, et une vérification de la provenance à l'admission.
- `Déploiement canary.` Argo Rollouts, avec une analyse automatique des métriques.
- `Exposition et supervision.` TLS avec cert-manager, Ingress, WAF, puis Prometheus, Grafana et des alertes.
