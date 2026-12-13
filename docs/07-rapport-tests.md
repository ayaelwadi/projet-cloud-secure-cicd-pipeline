# 7. Rapport de tests : avant et après DevSecOps

Ce rapport mesure ce que la chaîne détecte, bloque et corrige, comme le demande la phase 6 du sujet. Chaque chiffre vient d'une exécution réelle, soit un run GitHub Actions du dépôt, soit une commande lancée sur la VM `vm-k3d`. La colonne Preuve indique où le retrouver.

## 7.1 Synthèse

| Indicateur | Avant | Après | Preuve |
|---|---|---|---|
| CVE `CRITICAL` et `HIGH` dans l'image | 56, dont 9 corrigeables, avec la base `python:3.12-slim` | 0, toutes sévérités confondues, avec une base Alpine épinglée par digest | Trivy image, job `Image` |
| Taille de l'image | 261 Mo | 154 Mo | `docker images` |
| Erreurs 500 et XSS trouvées par le DAST | 3 erreurs 500 et 1 XSS stockée | 0, il ne reste que des alertes `Low` et `Info` | ZAP et correctif applicatif, section 7.3 |
| Défauts de la PR piégée bloqués avant la fusion | Sans objet | 4 sur 4, par 5 contrôles | [PR #1](https://github.com/zak-li/secure-cicd-pipeline/pull/1), section 7.4 |
| Checkov sur Terraform, les manifestes rendus et le Dockerfile | Sans objet | 184 réussis, 0 échec, 1 exception justifiée | Job `IaC` |
| Benchmarks CIS, kube-bench et Docker Bench | Sans objet | 63 réussis et 1 sans objet pour kube-bench, score Docker passé de 3 à 30 | [`evidence/`](evidence) |
| Centralisation dans DefectDojo | Sans objet | 17 constats importés de 2 runs, aucun `High` ni `Critical` sur `main` | [`evidence/defectdojo.md`](evidence/defectdojo.md) |
| Durée médiane du pipeline sur une PR | Sans objet | 1,0 minute, 2,0 au maximum | [`metrics.py`](../scripts/metrics.py) |
| Durée médiane du pipeline sur `main`, jusqu'au staging et au DAST | Sans objet | 9,1 minutes, 18,8 au maximum | [`metrics.py`](../scripts/metrics.py) |
| MTTR, du blocage au run vert sur la même branche | Sans objet | 6,3 minutes en médiane, sur 2 corrections | [`metrics.py`](../scripts/metrics.py) |

## 7.2 Image de base du conteneur

La mesure a été faite avec Trivy sur l'image construite, avec les mêmes dépendances Python dans les deux cas.

| | `python:3.12-slim`, Debian | `python:3.12-alpine`, épinglée par digest |
|---|---|---|
| CVE `CRITICAL` et `HIGH` | 56, dont 9 avec un correctif | 0 |
| Toutes sévérités, image finale | Non mesuré | 0 |
| Taille | 261 Mo | 154 Mo |

L'image finale est en plus durcie : elle tourne sous l'utilisateur non-root `10001`, `pip` et `apk` en sont retirés, les dépendances sont installées avec `--require-hashes` et `--no-deps`, et un `HEALTHCHECK` est déclaré.

Le seuil bloquant, qui porte sur les CVE `CRITICAL` et `HIGH` corrigeables, aurait arrêté la base Debian à cause de ses 9 CVE corrigeables. Plutôt que d'empiler des exceptions, nous avons changé de base.

## 7.3 DAST et tests de régression

Le premier passage de ZAP, en baseline puis en scan d'API piloté par OpenAPI, a bloqué un run de `main` sur le staging.

| Constat de ZAP | Cause | Correction |
|---|---|---|
| Erreur 500 sur une entrée contenant un octet NUL | `psycopg` refuse `\x00` et lève `DataError` | Les caractères de contrôle C0 sont rejetés avec une erreur 400, sauf la tabulation, le saut de ligne et le retour chariot |
| Erreur 500 sur un identifiant hors de la plage `int4` | Dépassement côté PostgreSQL | L'identifiant est borné par `ID_MAX = 2**31 - 1`, et la route répond 404 au-delà |
| XSS stockée renvoyée dans le JSON | `<`, `>`, `&` et `'` n'étaient pas échappés | Un `HtmlSafeJSONProvider` échappe ces caractères en séquences Unicode |

Les tests unitaires ne l'avaient pas vu, parce qu'ils tournaient seulement sur SQLite, qui accepte ces entrées. La correction a donc été remontée au plus tôt : le job `Lint & unit tests` lance aussi pytest sur un service PostgreSQL 17. Sur le code d'avant, les 9 nouveaux tests échouent avec PostgreSQL, et ils passent après la correction. Le projet compte aujourd'hui 25 cas de test, avec une couverture d'au moins 85 % imposée.

Après correction, ZAP ne remonte plus que des alertes `Low` et `Info`, documentées dans [`rules.tsv`](../security/zap/rules.tsv).

## 7.4 PR piégée

Le script [`demo-vulnerable.sh`](../scripts/demo-vulnerable.sh) ouvre une PR qui introduit quatre défauts classiques. Le résultat se consulte sur la [PR #1](https://github.com/zak-li/secure-cicd-pipeline/pull/1), fermée sans fusion.

| Défaut introduit | Constat et règle | Contrôle rouge |
|---|---|---|
| Injection SQL par f-string dans `text()`, à `db.py:68` | `sqlalchemy-text-with-formatting`, règle du projet, `avoid-sqlalchemy-text` et Ruff `S608` | SAST avec Semgrep, Lint et tests |
| Clé d'API en dur, à `routes.py:13` | Gitleaks `generic-api-key` et `hardcoded-credential-assignment`, règle du projet | Secrets avec Gitleaks, SAST |
| Dépendance vulnérable `requests==2.19.1` | `CVE-2018-18074`, `HIGH`, corrigée en 2.20.0 | SCA avec Trivy fs |
| `USER` supprimé du Dockerfile | Semgrep `dockerfile.security.missing-user` et Trivy `DS-0002`, `HIGH` | SAST, IaC et Dockerfile |

La quality gate est passée au rouge avec le message « Delivery blocked by », la fusion est devenue impossible grâce au ruleset `main-protection`, et aucune image n'a été poussée ni déployée.

## 7.5 Admission dans le cluster

Ces essais ont été faits avec `kubectl apply --dry-run=server` dans le namespace `staging`.

| Pod soumis | Résultat | Couche qui refuse |
|---|---|---|
| Pod root, sans `securityContext` | Refusé | Pod Security `restricted`, sur `allowPrivilegeEscalation` et `capabilities.drop` notamment |
| Pod conforme, image `docker.io/library/nginx:1.27` désignée par un tag | Refusé avec le message « untrusted registry » | Kyverno, `pod-supply-chain-and-hardening` |
| Pod conforme, image du registre du projet, digest non signé | Refusé | Kyverno, `verify-image-signature`, qui échoue en position fermée |
| Pod conforme, image signée par le pipeline | Accepté | Aucune |

Le runner auto-hébergé est lui aussi limité. Ces résultats viennent de `kubectl auth can-i` lancé sous l'identité `gh-runner`.

| Action | Autorisée |
|---|---|
| Créer des ressources dans `staging` | Oui |
| Créer des ressources ou lire les Secrets dans `production` | Non |
| Créer un ClusterRole | Non |
| Mettre à jour l'Application Argo CD avec `patch`, pour la rafraîchir | Oui |
| Supprimer l'Application Argo CD | Non |

## 7.6 Benchmarks CIS

Les rapports complets sont dans [`evidence/`](evidence).

| Benchmark | Avant | Après | Correction |
|---|---|---|---|
| kube-bench, profil `k3s-cis-1.11` | 41 réussis, 21 échecs, dont 19 faux positifs | 63 réussis, 1 échec sans objet | Détaillée ci-dessous |
| Docker Bench, CIS Docker, sur l'hôte de la VM | Score de 3 sur 117 contrôles | Score de 30 | [`harden-docker.sh`](../infra/host/harden-docker.sh) |

Pour kube-bench, les écarts se répartissent ainsi.

- `Faux positifs.` Le profil k3s lit les options de l'API avec `journalctl -u k3s`. Dans un nœud k3d, qui fait tourner k3s dans Docker sans systemd, cette commande ne renvoie rien. Les vraies options, lues dans le journal du nœud, sont conformes : `--anonymous-auth=false`, `--authorization-mode=Node,RBAC`, `NodeRestriction` et `--profiling=false`. Le benchmark a été relancé en lui fournissant ce journal.
- `Vrai écart corrigé.` Le contrôle 1.2.30, `--service-account-extend-token-expiration=false`, a été corrigé dans [`cluster.yaml`](../infra/k3d/cluster.yaml) pour toute recréation du cluster, et appliqué au cluster en place.
- `Sans objet.` Le contrôle 1.2.26, `--etcd-cafile`, ne s'applique pas : le datastore est kine sur SQLite, sans etcd.
- `Avertissements.` Ce sont surtout des contrôles manuels de la section 5, sur les politiques. Ils sont couverts par Kyverno, Pod Security `restricted`, les NetworkPolicies et le RBAC du runner.

Pour Docker Bench, les corrections portent sur l'audit `auditd` du démon et de ses fichiers (contrôles 1.1.3 à 1.1.18), sur `live-restore` (2.15), sur la désactivation de `userland-proxy` (2.16) et sur la rotation des journaux. Les risques suivants sont acceptés, car ils tiennent au fait de faire tourner k3s dans Docker.

| Contrôle | Raison |
|---|---|
| 2.9 `userns-remap`, 2.14 et 5.26 `no-new-privileges`, 5.5 conteneurs privilégiés, 4.1 root | Le nœud k3d doit être privilégié pour faire tourner k3s. Les pods de l'application, eux, sont non-root, sans élévation de privilèges et sans capacités, grâce au profil `restricted`. |
| 2.12 plugin d'autorisation, 2.13 journalisation distante | Hors du périmètre du laboratoire, qui n'a pas de collecteur. L'accès à Docker est limité au groupe `docker`. |
| 4.5 Docker Content Trust | Remplacé par Cosign et Sigstore, vérifiés avant le déploiement et à l'admission par Kyverno. |
| 5.11, 5.12 et 5.29, limites du conteneur nœud | Les limites sont posées au niveau Kubernetes, par ResourceQuota, LimitRange et les requests et limits. |
| 1.1.1 partition dédiée | La VM de laboratoire n'a qu'une seule partition LVM. |

## 7.7 Incidents détectés par la chaîne elle-même

Ces cas ne viennent pas de la démonstration : la chaîne les a trouvés pendant sa propre mise en place.

| Incident | Effet observé | Correction |
|---|---|---|
| Quota `limits.cpu = 1` trop bas pour le pod supplémentaire d'une mise à jour progressive | `helm upgrade --atomic` a échoué puis rétabli la version précédente, et le staging est resté servi | Quotas revus dans Terraform, à 2 CPU et 1536 Mi pour le staging |
| Sondes de vie trop strictes sous la charge de ZAP | 8 redémarrages du pod | `timeoutSeconds` à 3 et `failureThreshold` à 5 |
| Clé factice écrite en clair dans le script de démonstration | Gitleaks a bloqué la PR qui l'introduisait | Clé générée à l'exécution et historique de la branche réécrit |
| Gitleaks parcourait toutes les branches avec `git log --all` | La branche de démonstration bloquait des PR sans rapport | Scan limité à l'historique du commit testé |
| Image ZAP d'environ 1,6 Go téléchargée à froid sur un lien lent | Le job DAST a dépassé son délai de 20 minutes, sans livraison | Téléchargement dans une étape séparée avec son propre délai, et image gardée en cache sur le runner |
| Scan actif de ZAP plus lent sur la VM chargée, après un redémarrage du cluster | L'étape DAST a été arrêtée à 20 minutes, sans rapport de scan actif | Durée bornée dans ZAP, à 12 minutes au total et 3 minutes par règle, si bien que le rapport est toujours produit |
| Checkov ne lance pas `CKV_DOCKER_3` quand `FROM` utilise un `ARG`, et Hadolint n'a pas de règle sur un `USER` manquant | Le job IaC restait vert sur un Dockerfile sans `USER`, que seul Semgrep signalait | Ajout d'un contrôle Trivy config bloquant sur `DS-0002` dans le job IaC |

## 7.8 Performance du pipeline

Ces mesures ont été produites par `python scripts/metrics.py` sur les 13 premiers runs du dépôt.

| Job | Durée médiane des runs réussis |
|---|---|
| Déploiement en staging, sur le runner de la VM | 3,8 minutes |
| Image : build, scan, SBOM et signature | 1,0 minute |
| IaC et Dockerfile | 0,6 minute |
| SAST, Semgrep | 0,6 minute |
| SCA, Trivy fs | 0,4 minute |
| Lint et tests | 0,4 minute |
| Secrets, Gitleaks | 0,3 minute |

Les contrôles qui ont bloqué au moins un run sont Gitleaks 5 fois, l'IaC 3 fois, la SCA, le lint et les tests et le SAST 2 fois chacun, le DAST et le déploiement en staging une fois chacun. Sur ces 13 runs, 9 ont été bloqués et 4 ont réussi, la plupart des blocages venant de la PR piégée et de la mise au point.

Les contrôles d'une PR prennent environ une minute, car les jobs tournent en parallèle. La partie la plus longue du pipeline de `main` est le DAST, puisque ZAP tourne sur une VM qui n'a que 4 Go de RAM.

## 7.9 Limites des mesures

Il n'existe pas de mesure du pipeline avant DevSecOps, car le projet a été créé avec la chaîne dès le départ. La comparaison porte donc sur les artefacts, c'est-à-dire l'image et l'application, et sur la PR piégée. L'historique compte encore peu de runs, et le MTTR, calculé sur 2 corrections, reste indicatif. Enfin, la durée de ZAP dépend de la mémoire de la VM et du cache d'images Docker du runner.
