# 4. Politique de sécurité du pipeline

Cette politique fixe ce qui bloque une livraison, la manière de traiter les faux positifs et les risques acceptés, et la façon dont la politique elle-même évolue. Elle est appliquée par le code du pipeline, et toute modification passe par une PR relue par les propriétaires déclarés dans [`CODEOWNERS`](../.github/CODEOWNERS).

## 4.1 Seuils bloquants

| Contrôle | Outil | Bloque si | Visible sans bloquer |
|---|---|---|---|
| Secrets | Gitleaks sur tout l'historique, push protection GitHub | un secret, quel qu'il soit | rien, tout bloque |
| Qualité et tests | Ruff, pytest | une erreur de lint ou de format, un test en échec, une couverture sous 85 % | rien, tout bloque |
| SAST | Semgrep, règles publiques et [règles du projet](../security/semgrep/securenotes.yml) | un constat de sévérité `ERROR` | `WARNING` et `INFO`, en annotations de PR et en SARIF |
| SCA | Trivy fs | une CVE `CRITICAL` ou `HIGH` qui a un correctif | toutes les autres sévérités, en SARIF |
| Image | Trivy image | une CVE `CRITICAL` ou `HIGH` qui a un correctif | toutes les autres sévérités |
| Licences | Trivy avec [`trivy-license.yaml`](../security/trivy-license.yaml) | une licence interdite : AGPL, SSPL, BUSL, Commons Clause, CC-BY-NC | les licences restreintes, GPL et LGPL |
| Dockerfile | Hadolint | une règle de niveau `warning` ou plus | `info` et `style` |
| Dockerfile | Trivy config, dont `DS-0002` | un constat `CRITICAL` ou `HIGH`, dont l'absence d'un `USER` non-root | `MEDIUM` et `LOW` |
| IaC | Checkov | tout échec qui n'a pas d'exception déclarée | rien, tout bloque |
| DAST | OWASP ZAP | une règle classée `FAIL` dans [`rules.tsv`](../security/zap/rules.tsv) : injections, XSS, en-têtes manquants, fuite d'erreurs | les règles `WARN` |
| Admission | Kyverno | une image qui n'est pas signée par le pipeline de `main`, sans attestation SBOM, désignée par un tag, venue d'un registre non approuvé, ou un pod sans ressources ou avec un système de fichiers racine en écriture | rien, tout bloque |
| Pod Security | Profil `restricted` | un conteneur privilégié, root, avec des capacités ou un `hostPath` | rien, tout bloque |

Le seuil ne porte que sur les CVE qui ont un correctif. Bloquer sur une CVE que personne ne peut corriger paralyse les livraisons sans réduire le risque. Ces CVE restent visibles dans l'onglet Security, et elles sont revues à chaque mise à jour de l'image de base proposée par Dependabot.

## 4.2 Priorisation et délais de correction

La priorité combine trois critères : la gravité, mesurée par CVSS, l'exploitabilité, estimée par EPSS et par la présence dans le catalogue KEV de la CISA, et l'exposition, selon que le composant est joignable depuis le réseau ou non.

| Priorité | Critère | Délai de correction en production |
|---|---|---|
| P0 | Dans le catalogue KEV, ou `CRITICAL` avec un EPSS d'au moins 0,1 et exposé | 48 heures |
| P1 | `CRITICAL` ou `HIGH` avec un correctif | 7 jours, et toute nouvelle livraison est bloquée tout de suite |
| P2 | `MEDIUM` | 30 jours |
| P3 | `LOW`, ou sans correctif | Revue mensuelle, ou à la mise à jour de l'image de base |

Le MTTR, c'est-à-dire le délai moyen entre la détection et la livraison du correctif, est suivi dans le [rapport de tests](07-rapport-tests.md).

## 4.3 Faux positifs et exceptions

Une exception est du code. Elle vit dans le dépôt, à côté de ce qu'elle concerne, avec une justification, un responsable et, quand l'outil le permet, une date d'expiration. Elle passe par une PR relue par `CODEOWNERS`. Une règle n'est jamais désactivée globalement pour faire passer un build.

| Outil | Mécanisme | Exigence |
|---|---|---|
| Trivy | [`trivy-ignore.yaml`](../security/trivy-ignore.yaml), avec `id`, `paths`, `statement` et `expired_at` | Une expiration d'au plus 90 jours est obligatoire. À l'échéance, la CVE redevient bloquante. |
| Semgrep | Commentaire `# nosemgrep: <rule-id>` sur la ligne, avec une justification | La règle est toujours nommée, jamais un `nosemgrep` seul |
| Checkov | Annotation `checkov.io/skipN: CKV_<id>=raison` pour Kubernetes, `#checkov:skip=CKV_<id>:raison` pour Terraform | À côté de la ressource, sans `skip-check` global |
| Gitleaks | `.gitleaksignore`, avec l'empreinte du constat | Seulement pour un faux positif prouvé. Un vrai secret est révoqué, puis retiré de l'historique. |
| ZAP | [`rules.tsv`](../security/zap/rules.tsv), avec `IGNORE` et une raison | La justification figure sur la ligne |

### Exceptions en vigueur, revue du 12 décembre 2026

| Outil | Élément | Justification |
|---|---|---|
| Checkov | `CKV_K8S_40` sur le StatefulSet PostgreSQL | L'image officielle `postgres:alpine` utilise l'UID 70 pour son répertoire de données. Le conteneur reste non-root, sans privilèges et avec un système de fichiers racine en lecture seule. |
| ZAP | `10202`, absence de jetons anti-CSRF | L'API JSON n'utilise ni cookie ni session, il n'y a donc pas de vecteur CSRF. |
| ZAP | `10035`, Strict-Transport-Security | Le laboratoire est servi en HTTP. En production réelle, le TLS et HSTS sont terminés en amont, par l'Ingress ou le répartiteur de charge. |
| ZAP | `10049` et `10096` | Alertes informatives : un contenu que l'on peut mettre en cache et l'horodatage métier `created_at`. |
| Licences | GPL et LGPL, catégorie restreinte | Les composants Alpine sont utilisés sans modification, et `psycopg`, sous LGPL-3.0, est chargé dynamiquement par l'application. L'usage est conforme. |

## 4.4 Licences

| Catégorie Trivy | Exemples | Politique |
|---|---|---|
| Interdite, `CRITICAL` | AGPL, SSPL, BUSL, Commons Clause, CC-BY-NC | Bloquante |
| Restreinte, `HIGH` | GPL, LGPL | Autorisée sans modification ou en lien dynamique, revue à l'ajout d'une dépendance |
| Réciproque, notice, permissive | MPL, Apache-2.0, MIT, BSD | Autorisée |
| Inconnue | Aucun exemple type | Revue manuelle à l'ajout |

## 4.5 Gestion des secrets

Aucun secret n'entre dans Git, même pour un test, car il resterait dans l'historique. Les hooks pre-commit, Gitleaks et la push protection de GitHub y veillent. La CI n'utilise aucune clé statique : elle publie sur GHCR avec le `GITHUB_TOKEN` éphémère et signe avec Sigstore grâce à OIDC.

Les secrets de l'application sont générés dans le cluster au premier déploiement, montés en fichiers en lecture seule et chiffrés au repos par k3s. La CI ne les voit jamais. Les seuls secrets GitHub possibles sont `TELEGRAM_TOKEN` et `TELEGRAM_CHAT_ID`, pour la notification, et le pipeline fonctionne sans eux.

En cas de fuite, l'ordre est toujours le même : révoquer d'abord, nettoyer l'historique ensuite, analyser enfin avec les journaux d'audit.

## 4.6 Mode audit, puis mode bloquant

Un contrôle introduit directement en mode bloquant rend les builds rouges à cause de la dette existante et pousse à contourner le pipeline. Chaque nouveau contrôle suit donc trois étapes.

- `Audit.` Le contrôle s'exécute et publie ses résultats en SARIF et en annotations, sans faire échouer le build. Par exemple Kyverno avec `failureAction: Audit`, ou Trivy sans `exit-code`.
- `Blocage du critique.` L'existant est corrigé ou justifié, puis les constats `CRITICAL` et `HIGH` corrigeables deviennent bloquants. C'est l'état actuel du projet.
- `Durcissement.` Le seuil descend à `MEDIUM`, les exceptions se réduisent et les délais de correction raccourcissent.

Ces modes sont des paramètres : `BLOCKING_SEVERITIES` dans le workflow, `policy_failure_action` dans Terraform, avec les valeurs `Audit` ou `Enforce`, et `failureAction` dans le chart des politiques.

## 4.7 Revue de la politique

La politique est revue à chaque modification de ses fichiers, avec la relecture `CODEOWNERS` obligatoire. Chaque mois, la revue porte sur les exceptions qui arrivent à échéance et sur les métriques : faux positifs, MTTR et durée du pipeline. Elle est enfin revue après chaque incident ou après la publication d'une vulnérabilité majeure, sous forme de retour d'expérience.
