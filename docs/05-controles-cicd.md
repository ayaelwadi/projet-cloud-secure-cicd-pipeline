# 5. Sécurisation de la chaîne : contrôles et preuves

Ce document fait correspondre chaque risque de l'OWASP Top 10 CI/CD aux contrôles du projet. Chaque contrôle renvoie à sa preuve, qui peut être un fichier du dépôt, un réglage GitHub que l'on vérifie avec `gh api`, ou une commande.

## 5.1 Correspondance avec l'OWASP Top 10 CI/CD

| Risque | Contrôles appliqués | Preuve |
|---|---|---|
| CICD-SEC-1, contrôle de flux insuffisant | Le ruleset `main-protection` impose une PR, sept contrôles requis et à jour, un historique linéaire et des commits signés (`required_signatures`). Il interdit le force-push et la suppression, et exige que les discussions soient résolues. L'environnement `production` exige un relecteur et n'accepte que `main`. La branche `env/production` est en ajout seul. | `gh api repos/zak-li/secure-cicd-pipeline/rulesets`, puis `environments/production` |
| CICD-SEC-2, gestion des identités inadaptée | Un seul compte administrateur pour un projet individuel, un jeton de CI éphémère, un ServiceAccount `ci-deployer` limité et un projet Argo CD restreint | [`ci-rbac.tf`](../infra/terraform/ci-rbac.tf), [`project.yaml`](../deploy/argocd/templates/project.yaml) |
| CICD-SEC-3, abus de la chaîne de dépendances | Dépendances Python épinglées avec hash et `--require-hashes`, images épinglées par digest, Dependabot avec un délai de 7 jours, SCA avec Trivy | [`requirements.txt`](../app/requirements.txt), [`Dockerfile`](../Dockerfile), [`dependabot.yml`](../.github/dependabot.yml) |
| CICD-SEC-4, exécution d'un pipeline empoisonné | Aucun `pull_request_target`, jobs auto-hébergés seulement sur un `push` vers `main`, approbation obligatoire des workflows de tout contributeur externe, aucune donnée d'événement non fiable interpolée dans un `run:` | [`devsecops.yml`](../.github/workflows/devsecops.yml), `actions/permissions/fork-pr-contributor-approval` |
| CICD-SEC-5, contrôle d'accès du pipeline insuffisant | `contents: read` par défaut et élévation job par job, `GITHUB_TOKEN` en lecture seule au niveau du dépôt et incapable d'approuver une PR, `persist-credentials: false` sauf pour la promotion | Le workflow, et `actions/permissions/workflow` |
| CICD-SEC-6, hygiène des identifiants | Aucun secret statique : OIDC pour Sigstore et `GITHUB_TOKEN` éphémère pour GHCR. Secret scanning et push protection, Gitleaks sur tout l'historique, secrets applicatifs générés dans le cluster | `gh api repos/zak-li/secure-cicd-pipeline --jq .security_and_analysis` |
| CICD-SEC-7, configuration non sûre | Runner durci (utilisateur dédié sans sudo, binaire vérifié par SHA-256, espace de travail vidé à chaque job), API k3s limitée à `127.0.0.1`, secrets chiffrés au repos, Pod Security `restricted`, réseau en default-deny | [`setup-runner.sh`](../infra/runner/setup-runner.sh), [`cluster.yaml`](../infra/k3d/cluster.yaml), [`main.tf`](../infra/terraform/main.tf) |
| CICD-SEC-8, services tiers non gouvernés | Liste blanche d'actions au niveau du dépôt avec `allowed_actions: selected`, épinglage par SHA obligatoire, outils en conteneurs épinglés par digest | `actions/permissions` et `actions/permissions/selected-actions` |
| CICD-SEC-9, intégrité des artefacts mal vérifiée | SBOM CycloneDX attesté, signature Cosign sans clé inscrite dans Rekor, provenance SLSA, vérification avant le staging avec `cosign verify` puis à l'admission avec Kyverno, déploiement par digest uniquement | Job `image`, [`deploy/policies/`](../deploy/policies) |
| CICD-SEC-10, journalisation et visibilité insuffisantes | Résultats SARIF dans l'onglet Security, rapports conservés de 30 à 90 jours, résumé de la quality gate, historique des déploiements GitHub, historique Git de `env/production`, journal Rekor, OpenSSF Scorecard | Onglets Security, Actions et Deployments |

## 5.2 Réglages GitHub appliqués

Ces commandes relisent chaque réglage directement depuis l'API de GitHub :

```bash
R=zak-li/secure-cicd-pipeline
gh api repos/$R --jq '.security_and_analysis'
gh api repos/$R/actions/permissions
gh api repos/$R/actions/permissions/selected-actions
gh api repos/$R/actions/permissions/workflow
gh api repos/$R/actions/permissions/fork-pr-contributor-approval
gh api repos/$R/rulesets
gh api repos/$R/environments --jq '.environments[] | {name, protection_rules}'
```

| Réglage | Valeur |
|---|---|
| Secret scanning et push protection | Activés |
| Alertes et mises à jour de sécurité Dependabot | Activées |
| Signalement privé de vulnérabilités | Activé, voir [`SECURITY.md`](../SECURITY.md) |
| Actions autorisées | Actions GitHub et une liste blanche explicite, avec épinglage par SHA obligatoire |
| Permissions par défaut du `GITHUB_TOKEN` | Lecture seule, sans droit d'approuver une PR |
| Workflows de PR externes | Approbation requise pour tout contributeur externe |
| Fusion | *Squash* uniquement, branche supprimée après la fusion |
| Commits signés | Exigés sur `main`. Les commits du développeur sont signés par une clé SSH déclarée comme clé de signature sur le compte, et les fusions sont signées par GitHub. |

## 5.3 Runner auto-hébergé

| Mesure | Détail |
|---|---|
| Déclencheurs | Seuls les jobs `deploy-staging`, `dast` et `verify-production` utilisent le label `vm-k3d`, et seulement sur un `push` vers `main`, donc sur du code déjà relu et fusionné. |
| Utilisateur | `gh-runner`, un compte système sans mot de passe ni sudo, avec le shell `nologin`. |
| Kubernetes | Un kubeconfig dédié au ServiceAccount `ci-deployer`, avec le rôle `edit` dans `staging` uniquement, `get` et `patch` sur l'Application Argo CD de la production pour la rafraîchir, et aucun droit sur `production`. Vérifié avec `kubectl auth can-i`. |
| Intégrité | Le binaire du runner est vérifié par SHA-256, avec l'empreinte publiée par GitHub, avant l'installation. |
| Hygiène | L'espace de travail est vidé au démarrage de chaque job, grâce à `ACTIONS_RUNNER_HOOK_JOB_STARTED`. |
| Risque accepté | Le groupe `docker`, nécessaire au conteneur ZAP, équivaut à root sur la VM. Les déclencheurs limités à `main` réduisent ce risque, et les runners éphémères ou Docker rootless le supprimeraient. |

Voici la vérification du moindre privilège, telle qu'elle s'affiche réellement :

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
| Revue de PR à 0 approbation | Le projet est individuel, et GitHub interdit d'approuver sa propre PR | Une à deux approbations et la relecture `CODEOWNERS` obligatoire dans une équipe |
| Runner persistant | La RAM de la VM est limitée | Des runners éphémères, avec un pod par job |
| SLSA Build niveau 2 | Le build et la signature se font dans le même workflow | Un workflow réutilisable isolé pour le niveau 3, et la vérification de la provenance à l'admission |
