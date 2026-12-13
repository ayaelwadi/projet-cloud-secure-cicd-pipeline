# 1. Cahier des charges

**Projet** : Mise en place d'une chaîne CI/CD sécurisée (DevSecOps) — PFA 5ᵉ année CIR, 2026-2027
**Dépôt** : <https://github.com/zak-li/secure-cicd-pipeline>

## 1.1 Contexte

Les équipes livrent plusieurs fois par jour grâce à la CI/CD. Quand la sécurité n'intervient qu'en fin de
cycle, les vulnérabilités sont découvertes tard, coûtent cher à corriger et atteignent la production. De plus,
la chaîne elle-même est une cible : secrets dans les dépôts, dépendances compromises (attaques de la chaîne
d'approvisionnement), runners mal configurés, images non vérifiées.

## 1.2 Problématique

> Comment concevoir et mettre en œuvre une chaîne CI/CD qui détecte automatiquement les vulnérabilités,
> bloque les livraisons non conformes et se protège elle-même, sans ralentir les équipes de développement ?

## 1.3 Objectifs

| # | Objectif | Critère d'acceptation (mesurable) |
|---|---|---|
| O1 | Chaîne CI/CD complète pour une application de démonstration | Un commit sur `main` est construit, testé, déployé en staging puis en production sans action manuelle autre que l'approbation |
| O2 | Contrôles de sécurité à chaque étape | Secrets, SAST, SCA, licences, image, IaC, DAST exécutés à chaque PR / livraison |
| O3 | Quality gates et politique de vulnérabilités | Une vulnérabilité CRITICAL/HIGH corrigeable, un secret, une règle SAST ERROR, un échec Checkov ou une alerte ZAP FAIL bloquent la livraison |
| O4 | Sécuriser la chaîne elle-même | Actions épinglées par SHA, permissions minimales, OIDC (aucune clé statique), runner durci, branches protégées, SBOM, images signées et vérifiées à l'admission |
| O5 | Centraliser et mesurer | Résultats dans l'onglet *Security* de GitHub et DefectDojo ; métriques : vulnérabilités par sévérité, MTTR, durée du pipeline, faux positifs, couverture |
| O6 | Ne pas ralentir les développeurs | Retour sur une PR (contrôles statiques + image) en moins de 10 min ; garde-fous locaux (pre-commit) |

## 1.4 Périmètre

**Inclus**
- Application de démonstration *SecureNotes* : interface web, API REST, PostgreSQL, Dockerfile.
- Pipeline as code GitHub Actions (`.github/workflows/devsecops.yml`).
- Infrastructure as code : Terraform (cluster baseline), Helm (application), k3d (cluster de laboratoire).
- Environnements *staging* (déploiement poussé par la CI) et *production* (GitOps, Argo CD).
- Politique de sécurité du pipeline : seuils, exceptions, faux positifs, licences.
- Rapport de tests avant / après DevSecOps, documentation, démonstration.

**Exclus**
- Cloud public payant (le laboratoire tourne sur une VM locale ; l'architecture est transposable : EKS/AKS, ECR/ACR).
- Haute disponibilité de la plateforme et TLS de bout en bout (documentés comme évolutions).
- SSO / gestion des identités des utilisateurs de l'application.

## 1.5 Exigences

### Fonctionnelles
- **EF1** : chaque PR déclenche secrets → lint/tests → SAST → SCA → IaC → build et scan d'image.
- **EF2** : chaque fusion sur `main` produit en plus une image publiée, signée, avec SBOM attesté, déployée en
  staging, testée en DAST, puis promue en production après approbation.
- **EF3** : un échec d'un contrôle bloquant arrête la livraison et notifie (résumé du job, Telegram optionnel).
- **EF4** : les exceptions (faux positifs, risques acceptés) sont déclarées dans le dépôt, justifiées, revues
  par CODEOWNERS et datées (expiration automatique pour Trivy).

### Non fonctionnelles
- **ENF1 Sécurité** : moindre privilège partout (jobs, runner, ServiceAccount, AppProject Argo CD).
- **ENF2 Traçabilité** : tout est versionné (code, pipeline, politiques, infrastructure, exceptions) ; chaque
  image est reliée à son commit (signature Sigstore, provenance SLSA, journal de transparence Rekor).
- **ENF3 Reproductibilité** : l'environnement se recrée par code (`k3d cluster create` + `terraform apply`).
- **ENF4 Performance** : pipeline PR < 10 min ; pipeline complet (avec DAST) < 25 min.
- **ENF5 Coût** : 0 € (GitHub public, GHCR, outils open source, VM locale).

## 1.6 Contraintes

- VM de laboratoire Ubuntu 24.04, 2 vCPU, 3,8 Go de RAM : dimensionnement minimal (Kyverno sans contrôleurs
  de fond, Argo CD sans Dex/ApplicationSet, DefectDojo démarré à la demande).
- Compte GitHub gratuit : dépôt **public** requis pour rulesets, Code Scanning et environnements protégés.
- Point d'avancement hebdomadaire avec l'encadrant.

## 1.7 Livrables

| # | Livrable (sujet §4) | Emplacement |
|---|---|---|
| 1 | Cahier des charges et état de l'art | `docs/01-cahier-des-charges.md`, `docs/02-etat-de-l-art.md` |
| 2 | Application de démonstration + Dockerfile | `app/`, `Dockerfile` |
| 3 | Pipeline CI/CD as code | `.github/workflows/devsecops.yml`, `scorecard.yml` |
| 4 | Infrastructure par code | `infra/terraform/`, `infra/k3d/`, `deploy/helm/`, `deploy/argocd/`, `deploy/policies/` |
| 5 | Politique de sécurité du pipeline | `docs/04-politique-securite.md`, `security/checkov.yaml`, `security/trivy-ignore.yaml`, `security/trivy-license.yaml`, `security/zap/rules.tsv` |
| 6 | Rapport de tests avant / après | `docs/07-rapport-tests.md` |
| 7 | Documentation (README, schémas, guide développeur) | `README.md`, `docs/03-architecture.md`, `docs/06-guide-developpeur.md` |
| 8 | Rapport final, présentation, démonstration | `docs/08-demonstration.md` (scénario) |

## 1.8 Planning (roadmap du sujet)

| Phase | Contenu | Résultat |
|---|---|---|
| 0 | Cadrage, culture DevSecOps, choix des outils | Ce document + état de l'art |
| 1 | Application, conteneurisation, CI de base | Pipeline build/tests/lint produisant une image |
| 2 | Sécurité du code source (secrets, SAST, SCA, licences) | Rapports à chaque commit, premiers seuils bloquants |
| 3 | Conteneurs et infrastructure (scan, SBOM, signature, IaC) | Seules les images signées et conformes sont déployables |
| 4 | Déploiement continu sécurisé et DAST | Staging automatique, rapport ZAP intégré, GitOps production |
| 5 | Sécurisation de la chaîne | Liste des contrôles CI/CD + preuves (`docs/05-controles-cicd.md`) |
| 6 | Centralisation, métriques, finalisation | DefectDojo, métriques, rapport, démonstration |

## 1.9 Risques

| Risque | Impact | Mitigation |
|---|---|---|
| Pipeline trop lent → contourné | Fort | Jobs parallèles, cache Buildx, DAST seulement sur `main` |
| Trop de faux positifs → perte de confiance | Fort | Démarrage en mode audit, seuils sur sévérités hautes et vulnérabilités corrigeables, exceptions justifiées |
| Runner auto-hébergé compromis via une PR | Critique | Jobs auto-hébergés uniquement sur `push` vers `main`, approbation des PR de forks, utilisateur dédié, RBAC limité |
| RAM insuffisante sur la VM | Moyen | Composants minimaux, DefectDojo à la demande |
| Fuite de secret dans l'historique | Critique | pre-commit + Gitleaks sur tout l'historique + push protection GitHub |
