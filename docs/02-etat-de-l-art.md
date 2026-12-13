# 2. État de l'art DevSecOps

## 2.1 De DevOps à DevSecOps

**DevOps** rapproche développement et exploitation pour livrer plus souvent et de façon plus fiable :
automatisation (CI/CD), infrastructure as code, feedback rapide, responsabilité partagée.
**DevSecOps** ajoute la sécurité à cette boucle comme une responsabilité **partagée et automatisée**, au lieu
d'un audit en fin de cycle.

Trois principes structurent la démarche :

1. **Shift left** : déplacer les contrôles vers le début du cycle (poste du développeur, PR) où une correction
   coûte quelques minutes, au lieu de la découvrir en production.
2. **Automatisation et « security as code »** : les contrôles, seuils, exceptions et politiques sont du code
   versionné, revu et testé comme le reste.
3. **Feedback rapide et actionnable** : un contrôle lent ou bruyant est contourné. Il faut des seuils réalistes
   (bloquer d'abord le critique), des résultats dans l'outil du développeur (annotations de PR, onglet
   *Security*) et un traitement explicite des faux positifs.

Le **SDLC sécurisé** associe à chaque phase des activités : exigences et modélisation des menaces (conception),
revue de code et SAST (développement), SCA et scan d'image (build), tests DAST (validation), durcissement et
admission (déploiement), supervision et gestion des vulnérabilités (exploitation).

## 2.2 Référentiels

### OWASP SAMM (Software Assurance Maturity Model) v2
Modèle de maturité en **5 fonctions** (Gouvernance, Conception, Implémentation, Vérification, Opérations),
**15 pratiques** et **3 niveaux**. Il sert à évaluer où en est une organisation et à planifier une progression.
Ce projet couvre surtout *Implementation* (Secure Build, Secure Deployment, Defect Management) et
*Verification* (Security Testing, Requirements-driven Testing).

### OWASP DevSecOps Guideline
Guide pratique qui décrit, étape par étape, les contrôles à intégrer dans un pipeline : pre-commit, détection
de secrets, SAST, SCA, scan d'IaC, scan de conteneurs, DAST, politique et supervision. La structure du
pipeline de ce projet en suit l'ordre.

### NIST SSDF — SP 800-218 (Secure Software Development Framework) v1.1
Ensemble de pratiques regroupées en **4 familles** :
- **PO** (*Prepare the Organization*) : rôles, exigences, outillage (ici : politique de sécurité, CODEOWNERS).
- **PS** (*Protect the Software*) : protéger le code et l'intégrité des livrables (ici : rulesets, signature
  Cosign, SBOM, provenance).
- **PW** (*Produce Well-Secured Software*) : conception, revue, tests, configuration sûre par défaut (SAST, SCA,
  DAST, Dockerfile et chart durcis).
- **RV** (*Respond to Vulnerabilities*) : identifier, analyser, corriger (Dependabot, triage, SECURITY.md).

### SLSA (Supply-chain Levels for Software Artifacts) v1.0
Cadre de l'OpenSSF centré sur l'**intégrité des artefacts**. La piste *Build* définit des niveaux :
- **L1** : une provenance (qui a construit quoi, à partir de quelles sources) existe ;
- **L2** : build sur une plateforme hébergée, provenance **signée** par cette plateforme ;
- **L3** : plateforme de build durcie, isolement entre builds, secrets de signature inaccessibles aux étapes
  utilisateur.

Le projet produit une provenance (`provenance: mode=max` de Buildx) et une signature keyless liée à l'identité
du workflow sur un runner hébergé GitHub (niveau L2 visé, L3 en évolution via les *reusable workflows* isolés).

### OWASP Top 10 CI/CD Security Risks
Les dix risques propres aux chaînes CI/CD (correspondance détaillée dans `05-controles-cicd.md`) :

| ID | Risque |
|---|---|
| CICD-SEC-1 | Insufficient Flow Control Mechanisms (pousser en production sans revue) |
| CICD-SEC-2 | Inadequate Identity and Access Management |
| CICD-SEC-3 | Dependency Chain Abuse (typosquatting, dependency confusion) |
| CICD-SEC-4 | Poisoned Pipeline Execution (PPE : code malveillant exécuté par le pipeline) |
| CICD-SEC-5 | Insufficient Pipeline-Based Access Controls (PBAC) |
| CICD-SEC-6 | Insufficient Credential Hygiene |
| CICD-SEC-7 | Insecure System Configuration |
| CICD-SEC-8 | Ungoverned Usage of 3rd Party Services |
| CICD-SEC-9 | Improper Artifact Integrity Validation |
| CICD-SEC-10 | Insufficient Logging and Visibility |

## 2.3 Types de tests de sécurité

| Type | Principe | Quand | Forces | Limites |
|---|---|---|---|---|
| **Scan de secrets** | Motifs (regex) + entropie sur le code et **tout l'historique** Git | pre-commit, CI | Rapide, très efficace | Faux positifs sur valeurs aléatoires de test |
| **SAST** (Static AST) | Analyse du code source sans l'exécuter (flux de données, motifs) | PR | Tôt, localise la ligne | Faux positifs, ne voit pas la configuration d'exécution |
| **SCA** (Software Composition Analysis) | Inventaire des dépendances comparé aux bases de CVE ; licences | PR, quotidien | Couvre le code qu'on n'a pas écrit (souvent > 80 % d'une application) | Ne dit pas si le code vulnérable est atteignable |
| **Scan de conteneur** | Paquets OS + bibliothèques de l'image vs bases de CVE | Build | Couvre l'image de base | Bruit sur les CVE sans correctif |
| **Scan d'IaC** | Règles sur Terraform, manifestes Kubernetes, Dockerfile | PR | Évite les mauvaises configurations avant déploiement | Règles génériques à ajuster au contexte |
| **DAST** (Dynamic) | Attaque de l'application **en cours d'exécution** (boîte noire) | Staging | Trouve ce qui est réellement exploitable, en-têtes, configuration | Lent, couverture dépend de l'exploration |
| **IAST** | Agent dans l'application pendant les tests | Tests | Précis, peu de faux positifs | Dépend du langage, intrusif |

Ces approches sont **complémentaires** : la défense en profondeur du pipeline les enchaîne.

### Notions de gestion des vulnérabilités
- **CVE** : identifiant public d'une vulnérabilité ; **NVD** : base du NIST qui les enrichit.
- **CVSS** (v3.1 / v4.0) : score de **gravité** de 0 à 10 (*Critical* ≥ 9, *High* 7–8,9…).
- **EPSS** (FIRST) : **probabilité d'exploitation** dans les 30 jours ; complète CVSS pour prioriser.
- **CISA KEV** : catalogue des vulnérabilités **activement exploitées** : priorité maximale.
- Une bonne politique combine gravité, exploitabilité, correctif disponible et exposition (voir
  `04-politique-securite.md`).

## 2.4 Menaces sur la chaîne d'approvisionnement logicielle

| Incident | Ce qui s'est passé | Leçon / contrôle |
|---|---|---|
| **SolarWinds** (2020) | Le **système de build** d'Orion a été compromis ; une porte dérobée (SUNBURST) a été insérée pendant la compilation et distribuée, signée, à environ 18 000 clients. | Le build est une cible : plateforme de build isolée, **provenance** vérifiable, builds reproductibles (SLSA). |
| **Codecov** (2021) | Le script *Bash Uploader* a été modifié par un attaquant ; pendant environ deux mois il a **exfiltré les variables d'environnement** (secrets) des pipelines CI de ses utilisateurs. | Ne pas exécuter de scripts distants non vérifiés, **épingler et vérifier** (hash, signature), secrets éphémères (OIDC) et à portée minimale. |
| **event-stream** (2018) | Un mainteneur npm a cédé un paquet populaire ; le nouveau mainteneur a ajouté une dépendance malveillante ciblant un portefeuille bitcoin. | Abus de la chaîne de dépendances : **verrouillage** (lockfile + hash), délai avant adoption des nouvelles versions, SCA. |
| **Log4Shell** CVE-2021-44228 (2021) | RCE (CVSS 10) dans Log4j 2 via les lookups JNDI ; les organisations ne savaient pas **où** la bibliothèque était utilisée. | Importance du **SBOM** : inventaire exact de chaque artefact pour répondre en heures, pas en semaines. |
| **xz-utils** CVE-2024-3094 (2024) | Porte dérobée insérée dans une bibliothèque de compression après des années d'ingénierie sociale d'un contributeur. | Même les dépendances « de confiance » peuvent être compromises : défense en profondeur, réduction de surface (images minimales). |

## 2.5 Intégrité des artefacts : SBOM, signature, provenance

- **SBOM** (*Software Bill of Materials*) : liste des composants d'un artefact. Deux formats standard :
  **CycloneDX** (OWASP, orienté sécurité, standard ECMA-424) et **SPDX** (Linux Foundation, ISO/IEC 5962:2021,
  orienté licences). Le projet produit un SBOM CycloneDX (Syft) **attesté** et attaché à l'image.
- **Sigstore** : signature **sans clé à gérer** (*keyless*). Le job CI obtient un jeton OIDC ; **Fulcio** émet un
  certificat de courte durée lié à l'identité du workflow (`repo/.github/workflows/devsecops.yml@refs/heads/main`) ;
  la signature est enregistrée dans le journal de transparence public **Rekor**. Aucun secret de signature ne
  peut fuiter.
- **Vérification à l'admission** : Kyverno (ou Sigstore policy-controller, Connaisseur) refuse dans le cluster
  toute image dont la signature ou l'attestation ne correspond pas à l'identité attendue.

## 2.6 Déploiement continu sécurisé

### Stratégies de déploiement
- **Rolling update** : remplacement progressif des pods (utilisé ici, avec sondes de disponibilité).
- **Blue/green** : deux environnements, bascule instantanée et retour arrière immédiat.
- **Canary** : une fraction du trafic sur la nouvelle version, élargie si les indicateurs sont bons (Argo
  Rollouts, Flagger).
- **Rollback automatique** : `helm upgrade --atomic` annule la release si les pods ne deviennent pas prêts ;
  Argo CD réapplique l'état Git (*self-heal*).

### GitOps
Principes OpenGitOps : l'état désiré est **déclaratif**, **versionné et immuable** dans Git, **tiré** (*pull*)
automatiquement par un agent dans le cluster et **réconcilié en continu**. Avantages sécurité : la CI n'a plus
besoin d'identifiants sur le cluster de production, chaque changement est une révision Git auditable, la
dérive manuelle est corrigée. Outils : **Argo CD** (interface, projets RBAC, multi-cluster) ou **Flux**
(plus léger, contrôleurs CLI). Choix : Argo CD, recommandé par le sujet et lisible en démonstration.

### Policy as code dans Kubernetes
- **Pod Security Standards** (privileged / baseline / **restricted**), appliqués nativement par *Pod Security
  Admission* via des labels de namespace.
- **OPA Gatekeeper** : politiques en Rego, très expressif, courbe d'apprentissage plus forte.
- **Kyverno** : politiques Kubernetes natives (YAML / **CEL** depuis 1.14), vérification de signatures Sigstore
  intégrée. Choix : Kyverno, pour la vérification d'images sans composant supplémentaire. Les politiques
  utilisent l'API CEL `policies.kyverno.io/v1` (`ClusterPolicy` étant dépréciée).

## 2.7 Sécurité de la chaîne elle-même

- **Gestion des secrets** : coffre (HashiCorp Vault, secrets dynamiques), chiffrement dans Git (SOPS), ou secrets
  chiffrés de la plateforme. Le plus sûr est de **ne pas avoir de secret** : fédération **OIDC** entre la CI et
  le cloud/registre/Sigstore (jetons de quelques minutes).
- **Runners** : les runners hébergés sont éphémères et isolés ; un runner auto-hébergé doit être isolé, à
  privilèges minimaux et ne jamais exécuter de code non revu (PR de forks).
- **Dépôt** : protection de branches / rulesets, revue obligatoire, commits signés, CODEOWNERS.
- **Dépendances de la CI** : épingler les actions et images **par SHA / digest** (un tag est mutable), restreindre
  la liste des actions autorisées, Dependabot pour les mettre à jour.
- **Audit automatisé** : OpenSSF **Scorecard** (dépôt), **Legitify** (configuration GitHub/GitLab).

## 2.8 Stratégies de branches

| Stratégie | Principe | Adapté à |
|---|---|---|
| GitFlow | Branches longues `develop`, `release/*`, `hotfix/*` | Livraisons planifiées, plusieurs versions maintenues |
| **Trunk-based** | Branches courtes, fusion fréquente dans `main` protégée, `main` toujours déployable | **CI/CD continue** (choix du projet) |

## 2.9 Comparatif et choix des outils

| Besoin | Retenu | Alternatives étudiées | Justification |
|---|---|---|---|
| CI/CD | **GitHub Actions** | GitLab CI, Jenkins | Hébergé, OIDC natif, Code Scanning, environnements protégés, gratuit en public |
| Secrets | **Gitleaks** | TruffleHog | Rapide, SARIF, hook pre-commit officiel ; push protection GitHub en complément |
| SAST | **Semgrep** (+ Ruff `S` = règles Bandit) | SonarQube Community, Bandit | Règles personnalisables en YAML, multi-langage, pas de serveur à héberger (RAM de la VM) |
| SCA / image | **Trivy** | Grype, OWASP Dependency-Check, Snyk | Un seul outil pour dépendances, OS, licences, IaC ; ignore-file avec expiration ; Grype disponible pour contre-vérification |
| SBOM | **Syft** (CycloneDX) | Trivy SBOM | Référence du domaine, intégré à Cosign pour l'attestation |
| Signature | **Cosign keyless** | Notation (Notary v2), clé Cosign | Aucune clé à protéger, identité du workflow vérifiable |
| Dockerfile | **Hadolint** | Checkov Dockerfile | Spécialisé (ShellCheck intégré) |
| IaC | **Checkov** | tfsec, KICS | Terraform + Kubernetes + Dockerfile, exceptions par annotation |
| DAST | **OWASP ZAP** (baseline + API) | Nuclei | Standard OWASP, scan d'API piloté par OpenAPI, règles FAIL/WARN configurables |
| Admission | **Kyverno** + PSS | OPA Gatekeeper | Vérification Sigstore intégrée, politiques CEL |
| GitOps | **Argo CD** | Flux | Projets RBAC, interface pour la démonstration |
| Registre | **GHCR** | Harbor, Docker Hub | Gratuit, intégré aux permissions du dépôt ; Harbor serait trop lourd pour la VM |
| Secrets runtime | **Secrets Kubernetes chiffrés au repos** (k3s `--secrets-encryption`) générés dans le cluster | Vault, SOPS | Le sujet admet les « secrets chiffrés de la plateforme » ; aucun secret applicatif dans Git ni dans la CI |
| Centralisation | **GitHub Security (SARIF)** + **DefectDojo** | SonarQube, Grafana | Code Scanning sans serveur ; DefectDojo pour le triage et les métriques |

## 2.10 Sources

- OWASP DevSecOps Guideline ; OWASP Top 10 CI/CD Security Risks ; OWASP SAMM v2.
- NIST SP 800-218 *Secure Software Development Framework* v1.1.
- SLSA v1.0, <https://slsa.dev> ; OpenSSF Scorecard.
- Sigstore (Cosign, Fulcio, Rekor) ; CycloneDX ; SPDX.
- CIS Docker Benchmark, CIS Kubernetes Benchmark ; Kubernetes Pod Security Standards.
- FIRST EPSS ; CISA Known Exploited Vulnerabilities ; NVD.
- Documentation officielle : GitHub Actions, Trivy, Semgrep, Checkov, OWASP ZAP, Kyverno, Argo CD.
