# 9. Rapport final — Pipeline CI/CD sécurisé (DevSecOps)

> Projet de fin d'études, filière CIR, année 2026-2027 — Sujet 2 : *Mise en place d'un pipeline CI/CD sécurisé*.
> Dépôt : <https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline> — Auteur : `ayaelwadi`.

## Résumé

Ce projet répond à la problématique du sujet : *comment concevoir un pipeline CI/CD qui détecte automatiquement les vulnérabilités, bloque les livraisons non conformes et se protège lui-même, sans ralentir les développeurs ?*

Le livrable est un pipeline GitHub Actions complet, versionné dans [`devsecops.yml`](../.github/workflows/devsecops.yml), qui livre une application de démonstration, **TaskFlow** (tableau Kanban : interface web, API REST, base PostgreSQL), jusqu'à un cluster Kubernetes de laboratoire. Chaque commit traverse la détection de secrets, l'analyse statique (SAST), l'analyse des dépendances (SCA) et des licences, l'analyse de l'infrastructure as code, la construction et l'analyse de l'image. Sur `main`, l'image est en plus signée sans clé (Cosign / Sigstore), accompagnée d'un SBOM et d'une provenance SLSA, déployée en staging puis attaquée par OWASP ZAP. Une *quality gate* agrège tous les résultats : un seul contrôle rouge bloque la livraison. La production n'est jamais touchée par la CI : après approbation humaine, un commit est ajouté à la branche `env/production` et Argo CD synchronise le cluster (GitOps). À l'admission, Kyverno refuse toute image non signée par le pipeline.

Les résultats mesurés sur l'environnement de ce dépôt (VM Kali, cluster k3d) sont résumés au [chapitre 7](#7-résultats) et détaillés dans le [rapport de tests](07-test-report.md).

## 1. Contexte et origine du projet

### 1.1 Problématique

Les équipes livrent plusieurs fois par jour grâce à la CI/CD. Si la sécurité n'intervient qu'en fin de cycle, les failles sont découvertes tard, coûtent cher à corriger et atteignent la production. Le pipeline lui-même est devenu une cible : secrets exposés, dépendances compromises, runners mal configurés, images non vérifiées. Les attaques SolarWinds (2020), Codecov (2021), 3CX (2023) ou la porte dérobée de `xz-utils` (2024) montrent que compromettre la chaîne de construction suffit à compromettre tous ses utilisateurs.

### 1.2 Point de départ et travail réalisé

Par transparence : le squelette du pipeline provient d'un projet open source publié sous licence MIT. Sa mention de copyright est conservée dans [`LICENSE`](../LICENSE), comme l'exige la licence. Ce dépôt est un travail distinct qui s'appuie sur cette base. Les apports propres à ce dépôt sont les suivants.

| Domaine | Travail réalisé |
|---|---|
| Application | Remplacement complet de l'application de démonstration par **TaskFlow** : modèle de données, API (CRUD, filtres, statistiques, `PATCH`), validation par liste blanche, interface Kanban en français, 54 tests (SQLite et PostgreSQL 17, couverture 98 %) |
| Adaptation de la chaîne | Chart Helm, application et projet Argo CD, release des politiques Kyverno, Terraform, règles Semgrep, contrat OpenAPI de ZAP et script de démonstration adaptés à TaskFlow |
| Environnement | Nouveau dépôt, nouvel environnement de laboratoire (VM Kali Linux sous VMware), runner auto-hébergé, rulesets, environnements GitHub protégés, identité de signature propre au dépôt |
| Corrections | Course critique à l'initialisation de la base (verrou consultatif PostgreSQL), CVE `HIGH` de l'image de base, sonde de démarrage PostgreSQL, socket de contrôle gunicorn, exclusion `check-yaml`, commits signés (détails au [chapitre 8](#8-incidents-rencontrés-et-corrections)) |
| Preuves | Benchmarks CIS (Docker Bench, kube-bench) rejoués sur la VM de ce dépôt avec un script reproductible, [`scripts/cis-benchmarks.sh`](../scripts/cis-benchmarks.sh), tests d'admission et de RBAC rejoués, métriques recalculées |
| Livrables | Mise à jour de la documentation, ce rapport final et la présentation de soutenance |

## 2. Objectifs et exigences

Les objectifs du sujet ([`00-subject.md`](00-subject.md)) et leur traçabilité sont dans le [document d'exigences](01-requirements.md). En synthèse :

| Livrable demandé | Réponse |
|---|---|
| 1. Cahier des charges et état de l'art | [`01-requirements.md`](01-requirements.md), [`02-state-of-the-art.md`](02-state-of-the-art.md) |
| 2. Application de démonstration avec Dockerfile | [`app/taskflow`](../app/taskflow), [`Dockerfile`](../Dockerfile) |
| 3. Pipeline as code avec toutes les étapes de sécurité | [`.github/workflows/devsecops.yml`](../.github/workflows/devsecops.yml) |
| 4. Infrastructure as code | [`infra/terraform`](../infra/terraform), [`deploy/helm`](../deploy/helm), [`infra/k3d`](../infra/k3d) |
| 5. Politique de sécurité du pipeline | [`04-security-policy.md`](04-security-policy.md) |
| 6. Rapport de tests avant / après | [`07-test-report.md`](07-test-report.md) |
| 7. Documentation | [`README.md`](../README.md), [`03-architecture.md`](03-architecture.md), [`06-developer-guide.md`](06-developer-guide.md) |
| 8. Rapport final, présentation, démo | Ce document, [`presentation/`](presentation), [`08-demo.md`](08-demo.md) |

Exigences non fonctionnelles retenues : contrôles de PR en quelques minutes (parallélisme), zéro secret statique (OIDC), environnement entièrement reconstructible depuis le code, et coût nul (outils open source, GitHub public, VM locale).

## 3. État de l'art (synthèse)

Le [document complet](02-state-of-the-art.md) détaille les points suivants.

- **DevSecOps et *shift left*** : intégrer et automatiser la sécurité à chaque étape, au plus tôt, là où une correction coûte le moins.
- **Référentiels** : OWASP SAMM v2 (maturité), NIST SSDF SP 800-218 (pratiques de développement sécurisé), **SLSA v1.0** (intégrité de la chaîne de construction), **OWASP Top 10 CI/CD Security Risks** (menaces propres aux pipelines), auquel le projet est entièrement confronté dans [`05-cicd-controls.md`](05-cicd-controls.md).
- **Types de tests** : secrets, SAST, SCA, analyse de conteneurs, IaC, DAST — chacun couvre une classe de failles que les autres ne voient pas. Exemple réel du projet : les erreurs 500 sur octet NUL ne se manifestaient qu'avec PostgreSQL et ont été trouvées par le DAST, puis transformées en tests unitaires.
- **Intégrité des artefacts** : SBOM (CycloneDX), signature sans clé (Sigstore : Fulcio, Rekor), provenance SLSA, vérification à l'admission.
- **Déploiement continu sécurisé** : GitOps (*pull* plutôt que *push*), politique as code (Kyverno, en CEL), Pod Security Standards.
- **Choix d'outils** : outils open source, maintenus, intégrables en SARIF dans l'onglet Security de GitHub (Gitleaks, Semgrep, Trivy, Checkov, Hadolint, Syft, Cosign, ZAP, Kyverno, Argo CD).

## 4. Architecture

| Zone | Composants | Rôle |
|---|---|---|
| Poste développeur (Windows) | pre-commit : Gitleaks, Ruff, Hadolint, check-yaml | Arrêter un secret ou une erreur avant même le push |
| GitHub | Rulesets, Actions sur runners hébergés, GHCR, Sigstore (Fulcio, Rekor) | Contrôles de PR, image signée avec SBOM et provenance |
| VM Kali (VMware, 4 Go) | Runner auto-hébergé, cluster k3d : staging (`:30080`), OWASP ZAP, Argo CD, production (`:30081`), Kyverno | Déploiement du staging, DAST, GitOps, contrôle d'admission |

**Flux d'une livraison** : commit → contrôles de la PR (secrets, tests, SAST, SCA, IaC, image) → fusion sur `main` → image publiée, signée, SBOM attesté → staging (Helm `--atomic`) → OWASP ZAP → quality gate → approbation humaine → commit sur `env/production` → Argo CD synchronise la production → Kyverno vérifie la signature à chaque pod.

Le flux détaillé, les seuils de blocage par étape et les choix techniques sont décrits dans [`03-architecture.md`](03-architecture.md). Points clés :

- **Staging poussé, production tirée** : la CI déploie le staging avec un compte de service limité au namespace `staging` ; elle n'a aucun droit en production, où Argo CD réconcilie l'état décrit dans Git.
- **Défense en profondeur sur l'image** : vérification Cosign avant le déploiement par la CI, puis vérification par Kyverno à chaque création de pod, y compris pour un administrateur.
- **Le pipeline se protège** : actions épinglées par SHA et limitées à une liste blanche, permissions minimales par job, OIDC au lieu de secrets, `CODEOWNERS`, rulesets sur `main` (PR, 7 contrôles requis, historique linéaire, commits signés) et `env/production` (ajout seul), environnement `production` avec relecteur obligatoire.

## 5. Application de démonstration : TaskFlow

TaskFlow est un tableau Kanban minimaliste : des tâches avec un titre, une description, un statut (`todo`, `in_progress`, `done`), une priorité (`low`, `medium`, `high`) et une échéance facultative. L'interface affiche trois colonnes (À faire, En cours, Terminé), un compteur de tâches en retard, une recherche et un filtre par priorité.

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/tasks?q=&status=&priority=` | Lister et filtrer |
| POST | `/api/tasks` | Créer |
| GET / PATCH | `/api/tasks/{id}` | Lire, modifier partiellement (par exemple avancer une tâche) |
| DELETE | `/api/tasks/{id}` | Supprimer, avec l'en-tête `X-API-Key` |
| GET | `/api/stats` | Compteurs par statut, total, en retard |
| GET | `/healthz`, `/readyz` | Sondes Kubernetes |

Sécurité applicative intégrée dès la conception :

- **Validation par liste blanche** : champs autorisés, statuts et priorités énumérés, longueurs maximales, dates bornées (2000–2100), identifiants bornés à `2**31 - 1`, caractères de contrôle refusés (`\x00` faisait échouer PostgreSQL).
- **Injection SQL impossible par construction** : SQLAlchemy Core, aucune requête construite par concaténation ; une règle Semgrep propre au projet le vérifie.
- **XSS** : l'interface n'utilise que `textContent`, la CSP est `default-src 'none'` sans `unsafe-inline`, et le JSON échappe `<`, `>`, `&`, `'`.
- **Secrets** lus depuis des fichiers montés (`*_FILE`), jamais depuis des variables d'environnement ; jeton comparé en temps constant (`hmac.compare_digest`).
- **Erreurs génériques** en JSON (400, 401, 404, 405, 413, 500), sans trace de pile.
- **Démarrage robuste** : création du schéma sous verrou consultatif PostgreSQL (plusieurs workers ou pods démarrent en même temps) et attente bornée de la base.

Image : multi-étapes, Alpine épinglée par digest, dépendances installées avec `--require-hashes`, utilisateur non root `10001`, `pip` et `apk` supprimés, système de fichiers en lecture seule dans Kubernetes, `HEALTHCHECK`.

## 6. Pipeline, infrastructure et politique

### 6.1 Étapes et seuils

| Étape | Outils | Bloque si |
|---|---|---|
| Secrets | Gitleaks (pre-commit puis tout l'historique en CI), push protection | un secret est trouvé |
| Qualité et tests | Ruff avec règles Bandit `S`, pytest sur SQLite et PostgreSQL 17 | un test échoue ou la couverture < 85 % |
| SAST | Semgrep, règles publiques et [règles du projet](../security/semgrep/taskflow.yml) | un résultat de sévérité `ERROR` |
| SCA et licences | Trivy fs, Dependabot (délai de 7 jours) | CVE `CRITICAL`/`HIGH` corrigeable, licence interdite |
| IaC | Checkov, Hadolint, Trivy config | une mauvaise configuration non justifiée |
| Image | Trivy, Syft (SBOM), Cosign, provenance SLSA | CVE `CRITICAL`/`HIGH` corrigeable dans l'image |
| Staging | Helm `--atomic`, test de fumée | signature invalide, déploiement en échec (retour arrière automatique) |
| DAST | OWASP ZAP baseline + scan d'API piloté par [OpenAPI](../security/zap/openapi.yaml) | une règle `FAIL` de [`rules.tsv`](../security/zap/rules.tsv) |
| Quality gate | agrégation | un seul contrôle en échec |
| Production | approbation, GitOps Argo CD, Kyverno | refus du relecteur, image non signée, application non *Healthy* |

### 6.2 Infrastructure as code

- **k3d** ([`cluster.yaml`](../infra/k3d/cluster.yaml)) : k3s dans Docker, API sur `127.0.0.1`, chiffrement des secrets au repos.
- **Terraform** ([`infra/terraform`](../infra/terraform)) : namespaces avec Pod Security `restricted`, quotas, LimitRange, NetworkPolicy *default deny*, Kyverno et ses politiques, Argo CD, RBAC minimal du runner.
- **Helm** ([`deploy/helm/taskflow`](../deploy/helm/taskflow)) : conteneurs non root, `drop: [ALL]`, seccomp, racine en lecture seule, ressources et sondes déclarées, NetworkPolicies application ↔ base, déploiement par digest uniquement.
- **Hôte Docker** : [`harden-docker.sh`](../infra/host/harden-docker.sh) applique le benchmark CIS Docker (audit, `live-restore`, `icc` désactivé, rotation des journaux) ; [`tune-lab-vm.sh`](../infra/host/tune-lab-vm.sh) adapte le noyau de la petite VM de laboratoire.

### 6.3 Politique de sécurité

La [politique](04-security-policy.md) fixe les seuils de blocage (CVE `CRITICAL`/`HIGH` corrigeables, secrets, résultats SAST `ERROR`), les délais de correction (P0 : 48 h, P1 : 7 jours, P2 : 30 jours), la gestion des exceptions (datées, justifiées, expiration de 90 jours au plus dans [`trivy-ignore.yaml`](../security/trivy-ignore.yaml)) et le traitement des faux positifs (`.gitleaksignore`, `# nosemgrep` revu par `CODEOWNERS`, `IGNORE` motivé dans `rules.tsv`).

## 7. Résultats

Toutes les valeurs proviennent d'exécutions réelles sur ce dépôt et sur la VM de laboratoire ; le [rapport de tests](07-test-report.md) donne la source de chaque chiffre.

| Indicateur | Résultat |
|---|---|
| Tests applicatifs | 54 cas, sur SQLite et PostgreSQL 17, couverture 98,5 % |
| CVE `CRITICAL`/`HIGH` corrigeables dans l'image livrée | 0 (après correction de 4 CVE `HIGH` de l'image de base bloquées par Trivy) |
| Checkov (Terraform, manifestes rendus, Dockerfile) | 200 contrôles réussis, 0 échec, 1 exception justifiée |
| PR piégée (4 failles classiques) | 4 sur 4 bloquées par 5 contrôles, image jamais construite ([PR #6](https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/pull/6)) |
| DAST sur TaskFlow (ZAP baseline et API) | 0 alerte `HIGH` ou `MEDIUM` ; 1 `LOW` expliquée (page HTML servie à la racine), le reste informatif ; face aux requêtes malformées du scan actif, 132 réponses 4xx et aucune erreur 5xx |
| Admission Kubernetes | pod root, image hors registre, image non signée : refusés ; image signée par le pipeline : acceptée |
| RBAC du runner | crée en `staging` ; aucun droit en `production`, ni sur les secrets, ni pour créer un ClusterRole |
| CIS Docker Bench (hôte de la VM) | score 2 avant, 25 après durcissement (1.1.5 retirée volontairement, voir § 8) |
| kube-bench, profil `k3s-cis-1.11` | 57 réussis, 1 échec non applicable (pas d'etcd) |
| Durée des contrôles de PR | médiane 2,1 min sur 8 runs ; PR piégée bloquée en 52 s |
| Durée du pipeline `main` | 8 min 20 s jusqu'au staging, puis 22 min de DAST sur la VM ; 1 min 34 s entre l'approbation et la production synchronisée par Argo CD |

## 8. Incidents rencontrés et corrections

Ces incidents sont survenus pendant la mise en place de ce dépôt. Ils montrent le pipeline en action : chaque fois, un contrôle a arrêté la livraison avant qu'un défaut n'atteigne la production.

| Incident | Effet observé | Correction |
|---|---|---|
| Deux workers gunicorn créaient le schéma en même temps | Erreur de contrainte unique au premier démarrage | Création du schéma sous `pg_advisory_xact_lock`, test de démarrage concurrent sur PostgreSQL |
| Nouvelles CVE `HIGH` (busybox, krb5, sqlite) dans l'image de base épinglée | Le job Image a bloqué la livraison | Digest de base mis à jour et `apk upgrade` dans l'étape finale |
| Hook *pre-install* de Kyverno expiré (téléchargements lents) | `terraform apply` en échec | Images pré-téléchargées et importées dans k3d, puis réapplication |
| `PATH` du service runner sans `/usr/local/bin` | Jobs auto-hébergés sans `kubectl`/`helm` | Fichier `.path` du runner corrigé |
| Image ZAP de 2,3 Go sur une connexion lente | Délai d'extraction dépassé | Image conservée en cache sur le runner, étape d'extraction séparée |
| Premier déploiement de TaskFlow : PostgreSQL tué pendant `initdb` par sa sonde de vivacité | `helm --atomic` a annulé le staging, la quality gate a bloqué la promotion, la production n'a pas été touchée | `startupProbe` PostgreSQL, fenêtre de démarrage de l'application alignée sur l'attente de la base, délai Helm porté à 8 min |
| Socket de contrôle de gunicorn 27 sur une racine en lecture seule | Erreur au démarrage | `--no-control-socket` (surface d'attaque réduite) |
| Ruleset exigeant des commits signés | Fusion refusée pour un commit non signé | Commits vérifiés par GitHub ; la signature SSH locale est documentée dans le [guide développeur](06-developer-guide.md) |
| Renommage de l'application Argo CD : projet supprimé avant l'application | Application bloquée par son *finalizer* | Nettoyage manuel ; leçon : séparer le cycle de vie du projet de celui des applications |
| Règle d'audit CIS sur `/var/lib/docker` (k3s tourne dans Docker) et réglages mémoire du noyau Kali, sous la charge de ZAP | Nœud k3d « NotReady », scan ZAP en erreur, quality gate rouge, production non promue | Règle 1.1.5 retirée et documentée comme risque accepté, réglage du noyau versionné dans [`tune-lab-vm.sh`](../infra/host/tune-lab-vm.sh) |
| Conteneur ZAP sans limite mémoire sur la VM de 4 Go : swap saturé, runner auto-hébergé figé, conteneur resté actif après l'annulation du job | DAST annulé, quality gate rouge, production restée sur la version précédente | Conteneurs ZAP plafonnés (1280 Mo sans swap, 1,5 CPU), tas JVM fixé à 768 Mo, conteneurs nommés et supprimés même en cas d'annulation |
| kube-bench dans k3d : options lues via `journalctl`, absent du nœud | 21 faux échecs | Le script fournit le journal réel du nœud ; 57 réussis, 1 non applicable |

## 9. Limites et perspectives

- **Pas de mesure « avant » du pipeline** : le projet a été construit avec le pipeline dès le départ ; la comparaison avant / après porte sur les artefacts (image, application, PR piégée, benchmarks CIS).
- **Laboratoire mono-nœud** : la VM a 4 Go de RAM ; le DAST et les redémarrages sont plus lents qu'en environnement réel, et l'historique de runs est court, donc les métriques (MTTR notamment) restent indicatives.
- **Centralisation** : DefectDojo est fourni à la demande ([`tools/defectdojo`](../tools/defectdojo)) mais trop lourd pour la VM pendant la démonstration ; l'onglet Security de GitHub (SARIF) et [`scripts/metrics.py`](../scripts/metrics.py) jouent ce rôle.
- **Perspectives** : cluster managé (EKS/AKS) avec fédération OIDC, runners éphémères (Actions Runner Controller), SLSA Build L3 avec workflow réutilisable isolé, déploiement canari (Argo Rollouts), TLS, WAF et supervision (Prometheus, Grafana).

## 10. Conclusion

Le pipeline répond à la problématique : il détecte automatiquement les vulnérabilités à chaque étape, bloque toute livraison non conforme grâce à la quality gate et aux rulesets, et se protège lui-même (signature, admission, GitOps, moindre privilège), tout en gardant des contrôles de PR rapides. Les incidents réels rencontrés pendant le projet, tous arrêtés par un contrôle avant la production, en sont la meilleure démonstration.

## Annexes

- Démonstration pas à pas : [`08-demo.md`](08-demo.md)
- Contrôles OWASP Top 10 CI/CD : [`05-cicd-controls.md`](05-cicd-controls.md)
- Preuves brutes : [`evidence/`](evidence)
- Présentation : [`presentation/`](presentation)
