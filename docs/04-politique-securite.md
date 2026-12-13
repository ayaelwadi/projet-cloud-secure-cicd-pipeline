# 4. Politique de sécurité du pipeline

Cette politique définit **ce qui bloque une livraison**, comment sont traités les **faux positifs** et les
**risques acceptés**, et comment la politique évolue. Elle est appliquée par le code du pipeline ; toute
modification passe par une PR revue par CODEOWNERS (`.github/CODEOWNERS`).

## 4.1 Seuils bloquants (quality gates)

| Contrôle | Outil | Bloque si… | Visible sans bloquer |
|---|---|---|---|
| Secrets | Gitleaks (historique complet) + push protection GitHub | **tout** secret détecté | — |
| Qualité / tests | Ruff, pytest | erreur de lint ou de format, test en échec, **couverture < 85 %** | — |
| SAST | Semgrep (règles publiques + `security/semgrep/`) | constat de sévérité **ERROR** | WARNING / INFO (annotations de PR + SARIF) |
| SCA | Trivy fs | CVE **CRITICAL ou HIGH avec correctif disponible** | toutes les autres sévérités (SARIF) |
| Image | Trivy image | CVE **CRITICAL ou HIGH avec correctif disponible** | idem |
| Licences | Trivy (`security/trivy-license.yaml`) | licence **interdite** (AGPL, SSPL, BUSL, Commons Clause, CC-BY-NC) | licences *restricted* (GPL/LGPL) |
| Dockerfile | Hadolint | règle de niveau **warning** ou plus | info/style |
| Dockerfile | Trivy config (DS-0002…) | **CRITICAL/HIGH**, dont l'absence d'`USER` non-root | MEDIUM/LOW |
| IaC | Checkov | **tout** échec non couvert par une exception | — |
| DAST | OWASP ZAP | règle classée **FAIL** dans `security/zap/rules.tsv` (injections, XSS, en-têtes manquants, divulgation d'erreurs) | WARN |
| Admission | Kyverno | image non signée par le pipeline de `main`, sans attestation SBOM, tag au lieu de digest, registre non approuvé, ressources ou root FS en écriture manquants | — |
| Pod Security | PSS *restricted* | conteneur privilégié, root, capacités, hostPath… | — |

**Pourquoi « avec correctif disponible » ?** Bloquer sur une CVE que personne ne peut corriger paralyse les
livraisons sans réduire le risque. Ces CVE restent visibles dans l'onglet *Security* ; elles sont suivies et
revues à chaque mise à jour de l'image de base (Dependabot `docker`).

## 4.2 Priorisation et délais de correction (SLA)

La priorité combine **gravité** (CVSS), **exploitabilité** (EPSS, présence dans le catalogue CISA KEV) et
**exposition** (composant atteignable depuis le réseau ou non).

| Priorité | Critère | Délai de correction (production) |
|---|---|---|
| P0 | Dans CISA KEV, ou CRITICAL avec EPSS ≥ 0,1, exposé | 48 h |
| P1 | CRITICAL ou HIGH avec correctif | 7 jours (bloque toute nouvelle livraison immédiatement) |
| P2 | MEDIUM | 30 jours |
| P3 | LOW / sans correctif | revue mensuelle ou à la mise à jour de l'image de base |

Le **MTTR** (délai moyen entre la détection et la livraison du correctif) est suivi dans
`07-rapport-tests.md`.

## 4.3 Faux positifs et exceptions

Principe : **une exception est du code**. Elle se trouve dans le dépôt, à côté de ce qu'elle concerne, avec une
justification, un responsable et, si l'outil le permet, une **date d'expiration**. Elle passe par une PR
revue par CODEOWNERS. Jamais de désactivation globale d'une règle pour « faire passer » un build.

| Outil | Mécanisme | Exigence |
|---|---|---|
| Trivy | `security/trivy-ignore.yaml` (`id`, `paths`, `statement`, **`expired_at`**) | Expiration obligatoire (≤ 90 jours). À échéance, la CVE redevient bloquante. |
| Semgrep | commentaire `# nosemgrep: <rule-id>` sur la ligne + justification | Règle nommée explicitement (jamais `nosemgrep` seul) |
| Checkov | annotation `checkov.io/skipN: CKV_…=raison` (Kubernetes) / `#checkov:skip=CKV_…:raison` (Terraform) | À côté de la ressource ; pas de `skip-check` global |
| Gitleaks | `.gitleaksignore` (empreinte du constat) | Uniquement pour un faux positif prouvé ; un **vrai** secret est **révoqué** puis retiré de l'historique |
| ZAP | `security/zap/rules.tsv` (`IGNORE` + raison) | Justification dans la ligne |

### Exceptions en vigueur (revue du 2026-12-12)

| Outil | Élément | Justification |
|---|---|---|
| Checkov | `CKV_K8S_40` sur `StatefulSet` PostgreSQL | L'image officielle `postgres:alpine` utilise l'uid 70 pour son répertoire de données ; le conteneur reste non-root, sans privilèges, root FS en lecture seule. |
| ZAP | `10202` Absence de jetons anti-CSRF | API JSON sans cookie ni session : pas de vecteur CSRF. |
| ZAP | `10035` Strict-Transport-Security | Laboratoire servi en HTTP ; en production réelle le TLS (et HSTS) est terminé en amont (Ingress / LB). |
| ZAP | `10049`, `10096` | Informatifs (contenu « cacheable », horodatage métier `created_at`). |
| Licences | GPL/LGPL (*restricted*) | Composants Alpine utilisés sans modification ; `psycopg` (LGPL-3.0) chargé dynamiquement par l'application : conforme. |

## 4.4 Licences

| Catégorie Trivy | Exemples | Politique |
|---|---|---|
| *forbidden* (CRITICAL) | AGPL, SSPL, BUSL, Commons Clause, CC-BY-NC | **bloquant** |
| *restricted* (HIGH) | GPL, LGPL | autorisé si non modifié / lien dynamique ; revu à l'ajout d'une dépendance |
| *reciprocal*, *notice*, *permissive* | MPL, Apache-2.0, MIT, BSD | autorisé |
| *unknown* | — | revue manuelle à l'ajout |

## 4.5 Gestion des secrets

- **Aucun secret dans Git**, même pour un test (il resterait dans l'historique) : pre-commit + Gitleaks +
  push protection GitHub.
- **Aucune clé statique** dans la CI : publication sur GHCR avec le `GITHUB_TOKEN` éphémère, signature Sigstore
  par **OIDC**.
- Secrets applicatifs **générés dans le cluster** au premier déploiement, montés en fichiers en lecture seule,
  chiffrés au repos par k3s. La CI ne les voit jamais.
- Seuls secrets GitHub éventuels : `TELEGRAM_TOKEN` / `TELEGRAM_CHAT_ID` (notification), non nécessaires au
  fonctionnement.
- En cas de fuite : **révoquer d'abord**, puis nettoyer l'historique, puis analyser (journaux d'audit).

## 4.6 Mode audit puis mode bloquant

Introduire un contrôle directement en mode bloquant produit des builds rouges sur de la dette existante et
pousse à contourner le pipeline. Chaque nouveau contrôle suit donc trois étapes :

1. **Audit** : le contrôle s'exécute et publie ses résultats (SARIF, annotations) sans échouer. Exemple :
   Kyverno `failureAction: Audit`, Trivy sans `exit-code`.
2. **Bloquant sur le critique** : on corrige ou on justifie l'existant, puis on bloque CRITICAL/HIGH
   corrigeables (état actuel du projet).
3. **Durcissement** : on abaisse le seuil (MEDIUM), on réduit les exceptions, on raccourcit les SLA.

Les deux modes sont des paramètres : `BLOCKING_SEVERITIES` (workflow), `policy_failure_action`
(`Audit` | `Enforce`, Terraform), `failureAction` (chart des politiques).

## 4.7 Revue de la politique

- À chaque modification des fichiers de politique (CODEOWNERS obligatoire).
- Mensuellement : exceptions arrivant à échéance, métriques (faux positifs, MTTR, durée du pipeline).
- Après chaque incident ou vulnérabilité majeure publiée (retour d'expérience).
