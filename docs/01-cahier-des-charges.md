# 1. Cahier des charges

Ce document fixe ce que le projet doit livrer : le contexte, les objectifs mesurables, le périmètre, les exigences et les contraintes. Il sert de référence pour vérifier, à la fin, que chaque demande du [sujet](00-sujet.md) a bien une réalisation dans le dépôt [`zak-li/secure-cicd-pipeline`](https://github.com/zak-li/secure-cicd-pipeline).

`Projet.` Mise en place d'une chaîne CI/CD sécurisée (DevSecOps), PFA de 5e année, filière CIR, année 2026-2027.

## 1.1 Contexte

Les équipes livrent plusieurs fois par jour grâce à la CI/CD. Quand la sécurité n'intervient qu'en fin de cycle, les vulnérabilités sont découvertes tard, coûtent cher à corriger et finissent en production. La chaîne elle-même est en plus devenue une cible : secrets oubliés dans les dépôts, dépendances compromises, runners mal configurés, images que personne ne vérifie.

## 1.2 Problématique

> Comment concevoir et mettre en œuvre une chaîne CI/CD qui détecte automatiquement les vulnérabilités, bloque les livraisons non conformes et se protège elle-même, sans ralentir les équipes de développement ?

## 1.3 Objectifs

Chaque objectif a un critère d'acceptation que l'on peut vérifier sur le dépôt ou sur un run du pipeline.

| # | Objectif | Critère d'acceptation |
|---|---|---|
| O1 | Chaîne CI/CD complète pour une application de démonstration | Un commit sur `main` est construit, testé, déployé en staging puis en production, avec pour seule action manuelle l'approbation |
| O2 | Contrôles de sécurité à chaque étape | Secrets, SAST, SCA, licences, image, IaC et DAST s'exécutent à chaque PR ou livraison |
| O3 | Quality gates et politique de vulnérabilités | Une CVE `CRITICAL` ou `HIGH` corrigeable, un secret, un constat SAST `ERROR`, un échec Checkov ou une alerte ZAP `FAIL` bloquent la livraison |
| O4 | Sécuriser la chaîne elle-même | Actions épinglées par SHA, permissions minimales, OIDC sans clé statique, runner durci, branches protégées, commits signés, SBOM, images signées et vérifiées à l'admission |
| O5 | Centraliser et mesurer | Résultats dans l'onglet Security de GitHub et dans DefectDojo, avec les vulnérabilités par sévérité, le MTTR, la durée du pipeline, les faux positifs et la couverture |
| O6 | Ne pas ralentir les développeurs | Retour sur une PR en moins de 10 minutes, garde-fous locaux avec pre-commit |

## 1.4 Périmètre

Le projet inclut l'application de démonstration `SecureNotes` (interface web, API REST, PostgreSQL et [`Dockerfile`](../Dockerfile)), le pipeline as code [`devsecops.yml`](../.github/workflows/devsecops.yml), l'infrastructure par code avec Terraform pour la base du cluster, Helm pour l'application et k3d pour le cluster de laboratoire, deux environnements (un staging déployé par la CI et une production en GitOps avec Argo CD), la politique de sécurité du pipeline, le rapport de tests avant et après, la documentation et la démonstration.

Il exclut un cloud public payant : le laboratoire tourne sur une VM locale, et l'architecture se transpose à EKS ou AKS avec ECR ou ACR. La haute disponibilité de la plateforme, le TLS de bout en bout et la gestion des identités des utilisateurs de l'application sont décrits comme des évolutions.

## 1.5 Exigences

### Fonctionnelles

- `EF1.` Chaque PR déclenche la recherche de secrets, le lint et les tests, le SAST, la SCA, le contrôle de l'IaC, puis la construction et le scan de l'image.
- `EF2.` Chaque fusion sur `main` produit en plus une image publiée et signée, avec un SBOM attesté, déployée en staging, testée en DAST, puis promue en production après approbation.
- `EF3.` L'échec d'un contrôle bloquant arrête la livraison et le signale dans le résumé du job, avec une notification Telegram facultative.
- `EF4.` Les exceptions, qu'il s'agisse de faux positifs ou de risques acceptés, sont déclarées dans le dépôt, justifiées, revues par `CODEOWNERS` et datées. Pour Trivy, elles expirent automatiquement.

### Non fonctionnelles

- `Sécurité.` Moindre privilège partout : jobs, runner, ServiceAccount Kubernetes, projet Argo CD.
- `Traçabilité.` Tout est versionné, du code aux exceptions. Chaque image est reliée à son commit par la signature Sigstore, la provenance SLSA et le journal de transparence Rekor.
- `Reproductibilité.` L'environnement se recrée par le code, avec `k3d cluster create` puis `terraform apply`.
- `Performance.` Le pipeline d'une PR dure moins de 10 minutes, le pipeline complet avec DAST moins de 25 minutes.
- `Coût.` Nul : dépôt GitHub public, GHCR, outils open source et VM locale.

## 1.6 Contraintes

La VM de laboratoire tourne sous Ubuntu 24.04 avec 2 vCPU et 3,8 Go de RAM. Ce dimensionnement impose des composants réduits : Kyverno sans contrôleurs de fond, Argo CD sans Dex ni ApplicationSet, et DefectDojo démarré seulement à la demande. Le compte GitHub est gratuit, ce qui oblige à un dépôt public pour disposer des rulesets, du Code Scanning et des environnements protégés. Enfin, un point d'avancement hebdomadaire avec l'encadrant est prévu.

## 1.7 Livrables

| # | Livrable du sujet | Emplacement |
|---|---|---|
| 1 | Cahier des charges et état de l'art | [`01-cahier-des-charges.md`](01-cahier-des-charges.md), [`02-etat-de-l-art.md`](02-etat-de-l-art.md) |
| 2 | Application de démonstration et Dockerfile | [`app/`](../app), [`Dockerfile`](../Dockerfile) |
| 3 | Pipeline CI/CD as code | [`devsecops.yml`](../.github/workflows/devsecops.yml), [`scorecard.yml`](../.github/workflows/scorecard.yml) |
| 4 | Infrastructure par code | [`infra/terraform/`](../infra/terraform), [`infra/k3d/`](../infra/k3d), [`deploy/`](../deploy) |
| 5 | Politique de sécurité du pipeline | [`04-politique-securite.md`](04-politique-securite.md) et les fichiers de [`security/`](../security) |
| 6 | Rapport de tests avant et après | [`07-rapport-tests.md`](07-rapport-tests.md) |
| 7 | Documentation | [`README.md`](../README.md), [`03-architecture.md`](03-architecture.md), [`06-guide-developpeur.md`](06-guide-developpeur.md) |
| 8 | Rapport final, présentation, démonstration | [`08-demonstration.md`](08-demonstration.md) pour le scénario |

## 1.8 Planning

Le projet suit les sept phases de la roadmap du sujet.

| Phase | Contenu | Résultat |
|---|---|---|
| 0 | Cadrage, culture DevSecOps, choix des outils | Ce document et l'état de l'art |
| 1 | Application, conteneurisation, CI de base | Un pipeline qui construit, teste et produit une image |
| 2 | Sécurité du code source : secrets, SAST, SCA, licences | Des rapports à chaque commit et les premiers seuils bloquants |
| 3 | Conteneurs et infrastructure : scan, SBOM, signature, IaC | Seules les images signées et conformes sont déployables |
| 4 | Déploiement continu sécurisé et DAST | Staging automatique, rapport ZAP intégré, production en GitOps |
| 5 | Sécurisation de la chaîne | La liste des contrôles CI/CD et leurs preuves dans [`05-controles-cicd.md`](05-controles-cicd.md) |
| 6 | Centralisation, métriques, finalisation | DefectDojo, métriques, rapport et démonstration |

## 1.9 Risques

| Risque | Impact | Réponse |
|---|---|---|
| Un pipeline trop lent, que l'on finit par contourner | Fort | Jobs en parallèle, cache Buildx, DAST seulement sur `main` |
| Trop de faux positifs, qui font perdre confiance dans les alertes | Fort | Démarrage en mode audit, seuils limités aux sévérités hautes corrigeables, exceptions justifiées |
| Un runner auto-hébergé compromis par une PR | Critique | Jobs auto-hébergés seulement sur `push` vers `main`, approbation des PR externes, utilisateur dédié, RBAC limité |
| Une RAM insuffisante sur la VM | Moyen | Composants minimaux, DefectDojo à la demande |
| Un secret qui fuit dans l'historique | Critique | pre-commit, Gitleaks sur tout l'historique et push protection GitHub |
