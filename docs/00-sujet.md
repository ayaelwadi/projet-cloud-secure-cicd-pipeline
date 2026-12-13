## Sujet : mise en place d'une chaîne CI/CD sécurisée (DevSecOps)

> PFA, filière CIR, année universitaire 2026-2027.

Ce document reprend le sujet tel qu'il a été remis. La correspondance entre chaque exigence et sa réalisation se
trouve dans le [cahier des charges](01-cahier-des-charges.md).

## 1. Contexte et problématique

Les équipes de développement livrent aujourd'hui plusieurs fois par jour grâce aux chaînes d'intégration et de
déploiement continus (CI/CD). Quand la sécurité n'intervient qu'à la fin du cycle, les vulnérabilités sont
découvertes tard, coûtent cher à corriger et arrivent en production.

La démarche **DevSecOps** consiste à intégrer la sécurité à chaque étape du cycle (*shift left*) et à
l'automatiser. De plus, la chaîne CI/CD est elle-même une cible : secrets exposés dans les dépôts, dépendances
compromises (attaques sur la chaîne d'approvisionnement logicielle), runners mal configurés, images de conteneurs
non vérifiées.

**Problématique :** *Comment concevoir et mettre en œuvre une chaîne CI/CD qui détecte automatiquement les
vulnérabilités, bloque les livraisons non conformes et se protège elle-même, sans ralentir les équipes de
développement ?*

## 2. Objectifs du projet

- Comprendre la culture et les principes DevOps / DevSecOps.
- Mettre en place une chaîne CI/CD complète pour une application de démonstration.
- Y intégrer les contrôles de sécurité à chaque étape : secrets, SAST, SCA, analyse des conteneurs, IaC, DAST.
- Définir des *quality gates* (critères bloquants) et une politique de gestion des vulnérabilités.
- Sécuriser la chaîne elle-même : runners, secrets, signature des artefacts, SBOM.
- Centraliser les résultats et mesurer l'efficacité (métriques DevSecOps).

## 3. Architecture cible de la chaîne

La chaîne visée enchaîne les étapes suivantes : code et commit, pre-commit (secrets, lint), build, puis SAST,
SCA et recherche de secrets, construction de l'image avec scan et signature, déploiement en staging par IaC,
DAST et tests, et enfin une *quality gate*. Si elle est validée, la livraison part en production, suivie d'une
supervision et d'un retour d'expérience. Sinon, la livraison est bloquée et une notification est envoyée.

**Composants :**

1. **Dépôt de code** : GitLab ou GitHub (protection de branches, revue de code obligatoire, commits signés).
2. **Orchestrateur CI/CD** : GitLab CI, GitHub Actions ou Jenkins.
3. **Registre d'images** : Harbor, GitLab Registry ou Docker Hub privé.
4. **Cible de déploiement** : Docker Compose, Kubernetes (k3s / minikube / cluster Cloud) ou VM.
5. **Gestion des secrets** : HashiCorp Vault ou secrets chiffrés de la plateforme.
6. **Tableau de bord sécurité** : DefectDojo, SonarQube, Grafana.

## 4. Livrables attendus

1. Cahier des charges et état de l'art DevSecOps.
2. Application de démonstration (web + API + base de données) avec Dockerfile.
3. Pipeline CI/CD as code (fichier versionné) avec toutes les étapes de sécurité.
4. Infrastructure déployée par code (Terraform / Ansible / Helm).
5. Politique de sécurité du pipeline : seuils, exceptions, gestion des faux positifs.
6. Rapport de tests : comparaison avant / après DevSecOps (vulnérabilités détectées, temps de correction, temps
   d'exécution du pipeline).
7. Documentation (README, schémas, guide pour les développeurs).
8. Rapport final, présentation et démonstration en direct.

## 5. Prérequis

- Linux, Git, notions de réseau.
- Docker et notions de conteneurisation.
- Un langage de programmation (Python, Java, Node.js ou autre) et une application web simple.
- Notions de sécurité applicative (OWASP Top 10).
- YAML et scripting (Bash / Python).

## 6. Roadmap détaillée

### Phase 0 : Cadrage et culture DevSecOps

**Quoi faire :** définir le périmètre, choisir l'outil de CI/CD, créer le dépôt, planifier le projet.

**Quoi chercher :**

- DevOps vs DevSecOps, principe du *shift left*, cycle de vie SDLC sécurisé.
- Modèles et référentiels : OWASP SAMM, OWASP DevSecOps Guideline, NIST SSDF (SP 800-218), SLSA.
- Types de tests de sécurité : SAST, DAST, IAST, SCA, scan de secrets, scan de conteneurs, scan d'IaC.
- Menaces sur la chaîne d'approvisionnement (SolarWinds, Codecov, event-stream, Log4Shell).

**Outils :** GitLab / GitHub, Trello / Notion, draw.io.

**Résultat :** cahier des charges + état de l'art (5 à 10 pages).

### Phase 1 : Application et pipeline CI de base

**Quoi faire :** choisir ou développer une application volontairement vulnérable ou simple, la conteneuriser et
construire un pipeline CI classique (build, tests unitaires, lint).

**Quoi chercher :**

- Syntaxe du pipeline as code (`.gitlab-ci.yml`, workflows GitHub Actions ou Jenkinsfile).
- Bonnes pratiques Dockerfile (multi-stage, utilisateur non root, images minimales).
- Stratégies de branches (GitFlow, trunk-based).

**Outils :** applications d'entraînement (OWASP Juice Shop, DVWA, WebGoat, NodeGoat) ou application maison,
Docker, runners auto-hébergés.

**Résultat :** pipeline qui compile, teste et produit une image.

### Phase 2 : Sécurité du code source

**Quoi faire :** ajouter les contrôles statiques et les contrôles sur les dépendances.

**Quoi chercher :**

- Différence entre SAST et SCA, notion de CVE, score CVSS, EPSS, base NVD.
- Détection de secrets (patterns, entropie), hooks *pre-commit*.
- Gestion des faux positifs et fichiers d'exceptions.

**Outils :**

- Secrets : Gitleaks, TruffleHog, pre-commit.
- SAST : SonarQube Community, Semgrep, Bandit (Python), SpotBugs (Java).
- SCA : OWASP Dependency-Check, Trivy, Snyk (version gratuite), Dependabot / Renovate.
- Licences : ScanCode, Trivy license scanning.

**Résultat :** rapports de sécurité générés à chaque commit, premiers seuils bloquants.

### Phase 3 : Sécurité des conteneurs et de l'infrastructure

**Quoi faire :** scanner l'image, signer les artefacts, produire un SBOM et analyser le code d'infrastructure.

**Quoi chercher :**

- Vulnérabilités des images de base, choix d'images *distroless* / Alpine.
- SBOM (formats CycloneDX et SPDX), signature d'images, provenance (SLSA).
- Mauvaises configurations IaC fréquentes : ports ouverts, stockage public, privilèges excessifs.
- CIS Docker Benchmark, CIS Kubernetes Benchmark.

**Outils :** Trivy, Grype, Syft (SBOM), Hadolint (lint Dockerfile), Cosign / Sigstore (signature), Checkov,
tfsec, KICS (IaC), Docker Bench, kube-bench, Harbor (registre avec scan intégré).

**Résultat :** seules les images signées et conformes sont déployables.

### Phase 4 : Déploiement continu sécurisé et DAST

**Quoi faire :** déployer automatiquement en préproduction et attaquer l'application en cours d'exécution.

**Quoi chercher :**

- Stratégies de déploiement : blue/green, canary, rollback automatique.
- GitOps (Argo CD, Flux) et déploiement déclaratif.
- Politiques d'admission Kubernetes (Pod Security Standards, politiques OPA).
- Tests DAST : injections, XSS, authentification, en-têtes de sécurité.

**Outils :** Terraform, Ansible, Helm, Argo CD, OWASP ZAP (mode automatisé), Nuclei, OPA Gatekeeper ou Kyverno,
Kubernetes (k3s / minikube).

**Résultat :** déploiement automatique en staging, rapport DAST intégré au pipeline.

### Phase 5 : Sécurisation de la chaîne elle-même

**Quoi faire :** durcir le dépôt, les runners et la gestion des secrets.

**Quoi chercher :**

- Gestion des secrets : rotation, secrets dynamiques, authentification OIDC entre CI et Cloud (pas de clés
  statiques).
- Durcissement des runners (isolés, éphémères, moindre privilège).
- Protection des branches, approbations, commits signés, CODEOWNERS.
- Risques OWASP Top 10 CI/CD Security.
- Verrouillage des versions d'actions et d'images (pin par digest).

**Outils :** HashiCorp Vault, SOPS, OIDC GitLab / GitHub, scorecard (OpenSSF Scorecard), Legitify.

**Résultat :** liste de contrôles CI/CD appliqués + preuves (captures, configuration).

### Phase 6 : Centralisation, métriques et finalisation

**Quoi faire :** agréger les résultats, mesurer, comparer, rédiger et préparer la soutenance.

**Quoi chercher :**

- Métriques DevSecOps : nombre de vulnérabilités par sévérité, temps moyen de correction (MTTR), durée du
  pipeline, taux de faux positifs, couverture des tests.
- Processus de triage et de correction des vulnérabilités.

**Outils :** DefectDojo, SonarQube, Grafana, Prometheus, notifications Slack / Telegram / e-mail.

**Résultat :** tableau de bord, rapport final, démonstration (commit vulnérable, pipeline bloqué, correction, puis
déploiement réussi).

## 7. Pile technologique recommandée (résumé)

- **Code et CI/CD :** GitLab CI ou GitHub Actions (Jenkins en alternative)
- **Conteneurs :** Docker, Harbor, Kubernetes (k3s)
- **Secrets :** Gitleaks, TruffleHog, HashiCorp Vault
- **SAST :** SonarQube, Semgrep, Bandit
- **SCA / SBOM :** Trivy, Grype, Syft, Dependency-Check
- **IaC :** Terraform, Ansible, Helm, Checkov, tfsec
- **Signature :** Cosign (Sigstore)
- **DAST :** OWASP ZAP, Nuclei
- **Politiques :** OPA Gatekeeper, Kyverno
- **GitOps :** Argo CD
- **Gestion des vulnérabilités et dashboards :** DefectDojo, Grafana

## 8. Mots-clés pour la recherche documentaire

`DevSecOps pipeline`, `shift left security`, `GitLab CI security scanning`, `GitHub Actions security hardening`,
`SAST vs DAST vs SCA`, `SBOM CycloneDX`, `Sigstore Cosign`, `software supply chain security`, `SLSA framework`,
`OWASP Top 10 CI/CD`, `Trivy container scanning`, `GitOps Argo CD security`, `policy as code OPA`.

## 9. Ressources conseillées

- OWASP DevSecOps Guideline, OWASP Top 10 CI/CD Security Risks, OWASP SAMM.
- NIST SP 800-218 (SSDF), SLSA (slsa.dev), OpenSSF.
- Documentation officielle : GitLab CI/CD, GitHub Actions, Trivy, SonarQube, Semgrep, OWASP ZAP, Sigstore,
  Argo CD.
- CIS Benchmarks (Docker, Kubernetes).
- Laboratoires et applications d'entraînement : OWASP Juice Shop, WebGoat, TryHackMe, Kubernetes Goat.

## 10. Conseils

- Commencez par un pipeline simple qui fonctionne, puis ajoutez une brique de sécurité à la fois.
- Ne bloquez pas tout dès le début : commencez en mode *audit* (alerte), puis passez en mode *bloquant* sur les
  sévérités critiques et hautes.
- Mesurez la durée du pipeline : une chaîne trop lente sera contournée par les développeurs.
- Ne mettez jamais de secrets dans le dépôt, même pour un test : ils restent dans l'historique Git.
- Conservez des preuves (captures, journaux, rapports) pour chaque contrôle mis en place.
- Un point d'avancement hebdomadaire avec l'encadrant est obligatoire.
