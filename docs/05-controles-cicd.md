# 5. Sécurisation de la chaîne : contrôles appliqués et preuves

Correspondance entre l'**OWASP Top 10 CI/CD Security Risks** et les contrôles du projet. Chaque contrôle
renvoie à sa preuve : fichier du dépôt, réglage GitHub (vérifiable avec `gh api`), ou commande.

## 5.1 Correspondance OWASP Top 10 CI/CD

| Risque | Contrôles appliqués | Preuve |
|---|---|---|
| **CICD-SEC-1** Flow control insuffisant | Ruleset `main-protection` : PR obligatoire, 7 contrôles requis à jour (*strict*), historique linéaire, **commits signés obligatoires** (`required_signatures`), pas de force-push ni de suppression, fils de discussion résolus. Environnement `production` : relecteur requis, branche `main` seulement. Branche `env/production` append-only. | `gh api repos/zak-li/secure-cicd-pipeline/rulesets` ; `…/environments/production` |
| **CICD-SEC-2** IAM inadéquat | Un seul compte administrateur (projet individuel) ; jeton CI éphémère ; SA Kubernetes `ci-deployer` limité ; projet Argo CD restreint | `infra/terraform/ci-rbac.tf`, `deploy/argocd/templates/project.yaml` |
| **CICD-SEC-3** Abus de la chaîne de dépendances | Dépendances Python **épinglées avec hash** (`--require-hashes`) ; images par **digest** ; Dependabot avec **délai de 7 jours** ; SCA Trivy | `app/requirements*.txt`, `Dockerfile`, `.github/dependabot.yml` |
| **CICD-SEC-4** Poisoned Pipeline Execution | Pas de `pull_request_target` ; jobs auto-hébergés uniquement sur `push` vers `main` ; **approbation obligatoire** des workflows de PR de tout contributeur externe ; aucune donnée d'événement non fiable interpolée dans `run:` | `.github/workflows/devsecops.yml` ; `gh api …/actions/permissions/fork-pr-contributor-approval` |
| **CICD-SEC-5** PBAC insuffisant | `permissions: contents: read` par défaut, élévation par job ; `GITHUB_TOKEN` en lecture seule par défaut au niveau du dépôt et incapable d'approuver des PR ; `persist-credentials: false` sauf dans le job de promotion | workflow ; `gh api …/actions/permissions/workflow` |
| **CICD-SEC-6** Hygiène des identifiants | **Aucun secret statique** : OIDC pour Sigstore, `GITHUB_TOKEN` éphémère pour GHCR ; secret scanning + **push protection** ; Gitleaks sur tout l'historique ; secrets applicatifs générés dans le cluster | `gh api repos/zak-li/secure-cicd-pipeline --jq .security_and_analysis` |
| **CICD-SEC-7** Configuration non sûre | Runner durci (utilisateur dédié sans sudo, binaire vérifié par SHA-256, espace de travail vidé à chaque job) ; API k3s liée à `127.0.0.1` ; secrets chiffrés au repos ; Pod Security *restricted* ; default-deny réseau | `infra/runner/setup-runner.sh`, `infra/k3d/cluster.yaml`, `infra/terraform/main.tf` |
| **CICD-SEC-8** Services tiers non gouvernés | **Liste blanche d'actions** au niveau du dépôt (`allowed_actions: selected`) ; **SHA pinning obligatoire** ; outils en conteneurs épinglés par digest | `gh api …/actions/permissions` et `…/selected-actions` |
| **CICD-SEC-9** Intégrité des artefacts | SBOM CycloneDX **attesté** ; **signature keyless** Cosign (Rekor) ; provenance SLSA ; vérification avant staging (`cosign verify`) **et à l'admission** (Kyverno) ; déploiement par digest uniquement | job `image`, `deploy/policies/` |
| **CICD-SEC-10** Journalisation et visibilité | Résultats SARIF dans l'onglet *Security* ; artefacts de rapports (30–90 jours) ; résumé de la quality gate ; historique des déploiements GitHub ; historique Git de `env/production` ; journal Rekor ; OpenSSF Scorecard | onglet *Security*, *Actions*, *Deployments* |

## 5.2 Réglages GitHub appliqués

```bash
R=zak-li/secure-cicd-pipeline
gh api repos/$R --jq '.security_and_analysis'                 # secret scanning + push protection
gh api repos/$R/actions/permissions                           # allowed_actions: selected, sha_pinning_required: true
gh api repos/$R/actions/permissions/selected-actions          # liste blanche
gh api repos/$R/actions/permissions/workflow                  # GITHUB_TOKEN read, ne peut pas approuver de PR
gh api repos/$R/actions/permissions/fork-pr-contributor-approval
gh api repos/$R/rulesets                                      # main-protection, env-branches-append-only
gh api repos/$R/environments --jq '.environments[] | {name, protection_rules}'
```

| Réglage | Valeur |
|---|---|
| Secret scanning / push protection | activés |
| Dependabot alerts / security updates | activés |
| Signalement privé de vulnérabilités | activé (`SECURITY.md`) |
| Actions autorisées | GitHub + liste blanche explicite ; SHA obligatoire |
| Permissions par défaut du `GITHUB_TOKEN` | lecture ; ne peut pas approuver de PR |
| Workflows de PR externes | approbation requise pour tout contributeur externe |
| Fusion | *squash* uniquement, branche supprimée après fusion |
| Commits signés | exigés sur `main` ; commits du développeur signés par clé SSH (`gpg.format ssh`, `commit.gpgsign true`), clé déclarée comme *signing key* sur le compte ; fusions signées par GitHub |

## 5.3 Runner auto-hébergé

| Mesure | Détail |
|---|---|
| Isolation des déclencheurs | Seuls les jobs `deploy-staging`, `dast` et `verify-production` utilisent le label `vm-k3d`, et uniquement sur `push` vers `main` (code déjà revu et fusionné). |
| Utilisateur | `gh-runner`, compte système sans mot de passe ni sudo, shell `nologin`. |
| Kubernetes | kubeconfig dédié au ServiceAccount `ci-deployer` : `edit` dans `staging` uniquement, `get/patch` sur l'Application Argo CD de production (rafraîchissement), **aucun droit sur `production`**. Vérifié par `kubectl auth can-i`. |
| Intégrité | Binaire du runner vérifié par SHA-256 (digest publié par GitHub) avant installation. |
| Hygiène | Espace de travail vidé au démarrage de chaque job (`ACTIONS_RUNNER_HOOK_JOB_STARTED`). |
| Risque accepté | Le groupe `docker` (nécessaire au conteneur ZAP) équivaut à root sur la VM. Mitigation : déclencheurs limités à `main`. Évolution : runners éphémères (Actions Runner Controller) ou Docker rootless. |

Vérification du moindre privilège (sortie réelle) :

```text
can-i create deploy -n staging                             yes
can-i create deploy -n production                          no
can-i get secrets -n production                            no
can-i create clusterrole                                   no
can-i patch application/securenotes-production -n argocd   yes
can-i delete application/securenotes-production -n argocd  no
```

## 5.4 Écarts connus et évolutions

| Écart | Raison | Évolution |
|---|---|---|
| Revue de PR à 0 approbation | Projet individuel : GitHub interdit d'approuver sa propre PR | 1 à 2 approbations + revue CODEOWNERS obligatoire en équipe |
| Runner persistant | RAM de la VM | Runners éphémères (un pod par job) |
| SLSA Build L2 | Build et signature dans le même workflow | Reusable workflow isolé (L3) + vérification de provenance à l'admission |
