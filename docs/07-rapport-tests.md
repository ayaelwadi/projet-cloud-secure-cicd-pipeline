# 7. Rapport de tests : avant / après DevSecOps

Objectif (sujet §6, phase 6) : mesurer ce que la chaîne détecte, bloque et corrige. Chaque chiffre ci-dessous
vient d'une exécution réelle (runs GitHub Actions du dépôt, ou commandes lancées sur la VM `vm-k3d`). La
colonne *Preuve* indique où le retrouver.

## 7.1 Synthèse

| Indicateur | Avant | Après | Preuve |
|---|---|---|---|
| CVE CRITICAL/HIGH dans l'image | 56 (dont 9 corrigeables), base `python:3.12-slim` | **0** (toutes sévérités), base Alpine épinglée par digest | Trivy image, job *Image* |
| Taille de l'image | 261 Mo | **154 Mo** | `docker images` |
| Erreurs 500 / XSS trouvées par DAST | 3 erreurs 500 + 1 XSS stockée | **0** (seulement des alertes Low/Info) | ZAP, correctif applicatif (§7.3) |
| Défauts de la PR piégée bloqués avant fusion | — | **4 défauts sur 4**, par **5 contrôles** | [PR #1](https://github.com/zak-li/secure-cicd-pipeline/pull/1) (§7.4) |
| Checkov (Terraform + manifestes rendus + Dockerfile) | — | **184 réussis, 0 échec**, 1 exception justifiée | job *IaC* |
| Benchmarks CIS : kube-bench / Docker Bench | — | **63 / 1** (sans objet) ; score Docker **3 → 30** | `docs/evidence/` |
| Centralisation (DefectDojo) | — | 17 constats importés de 2 runs ; **0 High/Critical sur `main`** | `docs/evidence/defectdojo.md` |
| Durée médiane du pipeline sur PR | — | **1,0 min** (max 2,0) | `scripts/metrics.py` |
| Durée médiane du pipeline sur `main` (jusqu'à staging + DAST) | — | **9,1 min** (max 18,8) | `scripts/metrics.py` |
| MTTR (blocage → run vert sur la même branche) | — | **6,3 min** (médiane, 2 corrections) | `scripts/metrics.py` |

## 7.2 Conteneur : image de base

Mesure faite avec Trivy sur l'image construite, avec les mêmes dépendances Python dans les deux cas.

| | `python:3.12-slim` (Debian) | `python:3.12-alpine@sha256:bc21…` |
|---|---|---|
| CRITICAL + HIGH | 56 (dont 9 avec correctif) | 0 |
| Toutes sévérités, image finale | — | 0 |
| Taille | 261 Mo | 154 Mo |

Durcissements supplémentaires dans l'image finale : utilisateur non-root `10001`, `pip` et `apk` supprimés,
dépendances installées avec `--require-hashes` et `--no-deps`, `HEALTHCHECK`.

**Décision** : le gate (CRITICAL/HIGH avec correctif) aurait bloqué la base Debian à cause de 9 CVE
corrigeables. Plutôt que d'ajouter des exceptions, la base a été changée.

## 7.3 Application : DAST et tests de régression

Premier passage de ZAP (baseline + scan d'API via OpenAPI) sur le staging, run `main` bloqué :

| Constat ZAP | Cause | Correction |
|---|---|---|
| 500 sur une entrée contenant un octet NUL | `psycopg` refuse `\x00` (`DataError`) | rejet des caractères de contrôle C0 (sauf tabulation, saut de ligne, retour chariot) → 400 |
| 500 sur un identifiant hors de la plage `int4` | dépassement côté PostgreSQL | borne `ID_MAX = 2^31 − 1` → 404 |
| XSS stockée renvoyée dans le JSON | `<`, `>`, `&`, `'` non échappés | `HtmlSafeJSONProvider` (`<`…) |

**Pourquoi les tests unitaires ne l'avaient pas vu** : ils tournaient seulement sur SQLite, qui accepte
ces entrées. Correction en amont (*shift-left*) : le job *Lint & unit tests* lance aussi pytest sur un
service PostgreSQL 17. Sur le code d'avant, **les 9 nouveaux tests échouent** avec PostgreSQL ; ils passent
après la correction. Total aujourd'hui : 25 cas de test, couverture ≥ 85 % imposée.

Après correction, ZAP ne remonte que des alertes Low/Info, documentées dans `security/zap/rules.tsv`.

## 7.4 PR piégée : `scripts/demo-vulnerable.sh`

Résultat consultable : [PR #1](https://github.com/zak-li/secure-cicd-pipeline/pull/1), fermée sans fusion.

| Défaut introduit | Constat (règle) | Contrôle rouge |
|---|---|---|
| Injection SQL : f-string dans `text()` (`db.py:68`) | `sqlalchemy-text-with-formatting` (règle projet), `avoid-sqlalchemy-text` ; Ruff `S608` | SAST (Semgrep), Lint & unit tests |
| Clé d'API en dur (`routes.py:13`) | Gitleaks `generic-api-key` ; `hardcoded-credential-assignment` (règle projet) | Secrets (Gitleaks), SAST |
| Dépendance vulnérable `requests==2.19.1` | `CVE-2018-18074` HIGH, corrigée en 2.20.0 | SCA (Trivy fs) |
| `USER` supprimé du Dockerfile | Semgrep `dockerfile.security.missing-user` ; Trivy `DS-0002` HIGH | SAST, IaC & Dockerfile |

Résultat : *Quality gate* rouge (« Delivery blocked by: … »), fusion impossible (ruleset `main-protection`),
aucune image poussée ni déployée. La PR est fermée sans fusion.

## 7.5 Admission dans le cluster (Kyverno + Pod Security Standards)

Essais faits avec `kubectl apply --dry-run=server` dans le namespace `staging` :

| Pod soumis | Résultat | Couche qui refuse |
|---|---|---|
| Pod root, sans `securityContext` | **refusé** | PSS *restricted* (`allowPrivilegeEscalation`, `capabilities.drop`, …) |
| Pod conforme PSS, image `docker.io/library/nginx:1.27` (tag) | **refusé** : « untrusted registry » | Kyverno `pod-supply-chain-and-hardening` |
| Pod conforme PSS, image du registre du projet, digest non signé | **refusé** | Kyverno `verify-image-signature` (échec fermé) |
| Pod conforme PSS, image signée par le pipeline | accepté | — |

Le runner auto-hébergé est aussi limité (`kubectl auth can-i` sous l'identité `gh-runner`) :

| Action | Autorisé |
|---|---|
| créer des ressources dans `staging` | oui |
| créer des ressources ou lire les Secrets dans `production` | non |
| créer un ClusterRole | non |
| mettre à jour (`patch`) l'Application Argo CD (rafraîchissement) | oui |
| supprimer l'Application Argo CD | non |

## 7.6 Benchmarks CIS (Docker et Kubernetes)

Les rapports complets sont dans [`evidence/`](evidence/).

| Benchmark | Avant | Après | Correction |
|---|---|---|---|
| **kube-bench**, profil `k3s-cis-1.11` | 41 réussis, **21 échecs** (dont 19 faux positifs) | **63 réussis, 1 échec** (sans objet) | voir ci-dessous |
| **Docker Bench** (CIS Docker), hôte VM | score **3** / 117 contrôles | score **30** | `infra/host/harden-docker.sh` |

kube-bench :
- **Faux positifs.** Le profil k3s lit les options de l'API avec `journalctl -u k3s`. Dans un nœud k3d (k3s
  dans Docker, sans systemd), cette commande ne renvoie rien. Les vraies options, lues dans le journal du nœud,
  sont conformes : `--anonymous-auth=false`, `--authorization-mode=Node,RBAC`, `NodeRestriction`,
  `--profiling=false`. Le benchmark a été relancé en lui fournissant ce journal.
- **Vrai écart corrigé.** 1.2.30, `--service-account-extend-token-expiration=false` : corrigé dans
  `infra/k3d/cluster.yaml` (recréation du cluster) et appliqué au cluster en place.
- **Sans objet.** 1.2.26, `--etcd-cafile` : le datastore est kine/SQLite, il n'y a pas d'etcd.
- **WARN.** Ce sont surtout des contrôles manuels de la section 5 (politiques), couverts par Kyverno, PSS
  *restricted*, les NetworkPolicies et le RBAC du runner.

Docker Bench, corrigés : audit `auditd` du démon et de ses fichiers (1.1.3 à 1.1.18), `live-restore` (2.15),
`userland-proxy` désactivé (2.16), rotation des journaux. Risques acceptés, propres à « k3s dans Docker » :

| Contrôle | Raison |
|---|---|
| 2.9 `userns-remap`, 2.14 / 5.26 `no-new-privileges`, 5.5 conteneurs privilégiés, 4.1 root | le nœud k3d doit être privilégié pour faire tourner k3s ; les pods applicatifs, eux, sont non-root, sans élévation de privilèges et sans capacités (PSS *restricted*) |
| 2.12 plugin d'autorisation, 2.13 journalisation distante | hors périmètre du laboratoire (pas de collecteur) ; accès Docker limité au groupe `docker` |
| 4.5 Docker Content Trust | remplacé par Cosign/Sigstore, vérifié avant le déploiement et à l'admission (Kyverno) |
| 5.11 / 5.12 / 5.29 limites du conteneur nœud | les limites sont posées au niveau Kubernetes (ResourceQuota, LimitRange, requests/limits) |
| 1.1.1 partition dédiée | VM de laboratoire à une seule partition LVM |

## 7.7 Incidents détectés par la chaîne elle-même

Ces cas ne viennent pas de la démo : la chaîne les a trouvés pendant sa propre mise en place.

| Incident | Effet observé | Correction |
|---|---|---|
| Quota `limits.cpu = 1` trop bas pour le pod en plus d'une mise à jour progressive | `helm upgrade --atomic` a échoué et rétabli la version précédente ; le staging est resté servi | quotas revus dans Terraform (staging 2 CPU / 1536 Mi) |
| Sondes *liveness* trop strictes sous la charge de ZAP | 8 redémarrages du pod | `timeoutSeconds` 3, `failureThreshold` 5 |
| Clé factice écrite en clair dans le script de démo | Gitleaks a bloqué la PR qui l'introduisait | clé générée à l'exécution ; historique de la branche réécrit |
| Gitleaks parcourait toutes les branches (`git log --all`) | la branche de démo bloquait des PR sans rapport | scan limité à l'historique du commit testé |
| Image ZAP (~1,6 Go) retéléchargée à froid sur un lien lent | le job DAST a dépassé son délai de 20 min, sans livraison | téléchargement dans une étape séparée avec son propre délai ; l'image reste en cache sur le runner |
| Scan actif ZAP plus lent sur la VM chargée (après redémarrage du cluster) | l'étape DAST a été arrêtée à 20 min, sans rapport de scan actif | durée bornée dans ZAP (12 min au total, 3 min par règle) : le rapport est toujours produit |
| Checkov n'exécute pas `CKV_DOCKER_3` quand `FROM` utilise un `ARG`, et Hadolint n'a pas de règle « USER manquant » | le job IaC restait vert sur un Dockerfile sans `USER` (seul Semgrep le signalait) | gate Trivy config (`DS-0002`) dans le job IaC |

## 7.8 Performance du pipeline

Mesures produites par `python scripts/metrics.py` sur les 13 premiers runs du dépôt.

| Job | Durée médiane (runs réussis) |
|---|---|
| Deploy staging (runner VM) | 3,8 min |
| Image (build, scan, SBOM, signature) | 1,0 min |
| IaC & Dockerfile | 0,6 min |
| SAST (Semgrep) | 0,6 min |
| SCA (Trivy fs) | 0,4 min |
| Lint & unit tests | 0,4 min |
| Secrets (Gitleaks) | 0,3 min |

Contrôles ayant bloqué au moins un run : Gitleaks 5, IaC 3, SCA 2, Lint & tests 2, SAST 2, DAST 1,
Deploy staging 1. Sur ces 13 runs, 9 ont été bloqués et 4 ont réussi : la plupart venaient de la PR piégée et de la mise au point.

Les contrôles d'une PR prennent environ une minute, car les jobs s'exécutent en parallèle. La partie la plus longue
du pipeline `main` est le DAST : ZAP tourne sur la VM, qui n'a que 4 Go de RAM.

## 7.9 Limites des mesures

- Il n'y a pas de mesure « avant » du pipeline, car le projet a été créé avec la chaîne dès le départ. La
  comparaison avant/après porte donc sur les artefacts (image, application) et sur la PR piégée.
- L'historique compte peu de runs : le MTTR (2 corrections) est indicatif.
- La durée de ZAP dépend de la mémoire de la VM et du cache d'images Docker du runner.
