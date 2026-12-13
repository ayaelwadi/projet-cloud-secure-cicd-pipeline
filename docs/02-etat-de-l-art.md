# 2. État de l'art DevSecOps

Ce document présente les notions, les référentiels et les outils sur lesquels repose le projet. Il explique d'où vient la démarche DevSecOps, ce que demandent les principaux cadres de référence, quelles attaques ont rendu la chaîne d'approvisionnement logicielle si sensible, et pourquoi chaque outil du pipeline a été retenu plutôt qu'un autre.

## 2.1 De DevOps à DevSecOps

DevOps rapproche le développement et l'exploitation pour livrer plus souvent et de façon plus fiable, grâce à l'automatisation, à l'infrastructure as code et à un retour rapide. DevSecOps ajoute la sécurité à cette boucle comme une responsabilité partagée et automatisée, au lieu d'un audit isolé à la fin du cycle.

Trois principes structurent la démarche.

- `Shift left.` Les contrôles se déplacent vers le début du cycle, sur le poste du développeur et dans la PR, là où une correction prend quelques minutes au lieu de plusieurs jours en production.
- `Security as code.` Les contrôles, les seuils, les exceptions et les politiques sont du code versionné, relu et testé comme le reste.
- `Retour rapide et exploitable.` Un contrôle lent ou bruyant finit contourné. Il faut des seuils réalistes, qui bloquent d'abord le critique, des résultats affichés là où travaille le développeur et un traitement explicite des faux positifs.

Le cycle de développement sécurisé associe une activité à chaque phase : exigences et modélisation des menaces à la conception, revue de code et SAST au développement, SCA et scan d'image au build, DAST à la validation, durcissement et contrôle d'admission au déploiement, supervision et gestion des vulnérabilités en exploitation.

## 2.2 Référentiels

### OWASP SAMM v2

Le Software Assurance Maturity Model est un modèle de maturité organisé en 5 fonctions (gouvernance, conception, implémentation, vérification, opérations), 15 pratiques et 3 niveaux. Il sert à situer une organisation et à planifier sa progression. Ce projet couvre surtout l'implémentation, avec le build sécurisé, le déploiement sécurisé et la gestion des défauts, ainsi que la vérification, avec les tests de sécurité.

### OWASP DevSecOps Guideline

Ce guide pratique décrit, étape par étape, les contrôles à intégrer dans un pipeline : pre-commit, détection de secrets, SAST, SCA, scan d'IaC, scan de conteneurs, DAST, politique et supervision. Le pipeline du projet suit cet ordre.

### NIST SSDF, SP 800-218 v1.1

Le Secure Software Development Framework regroupe ses pratiques en quatre familles.

- `PO, préparer l'organisation.` Rôles, exigences et outillage. Ici, la politique de sécurité et `CODEOWNERS`.
- `PS, protéger le logiciel.` Protéger le code et l'intégrité des livrables. Ici, les rulesets, la signature Cosign, le SBOM et la provenance.
- `PW, produire un logiciel sûr.` Conception, revue, tests et configuration sûre par défaut. Ici, le SAST, la SCA, le DAST, le Dockerfile et le chart durcis.
- `RV, répondre aux vulnérabilités.` Identifier, analyser et corriger. Ici, Dependabot, le triage et [`SECURITY.md`](../SECURITY.md).

### SLSA v1.0

Le cadre Supply-chain Levels for Software Artifacts de l'OpenSSF porte sur l'intégrité des artefacts. Sa piste Build définit trois niveaux : au niveau 1, une provenance indique qui a construit quoi et à partir de quelles sources ; au niveau 2, le build se fait sur une plateforme hébergée qui signe cette provenance ; au niveau 3, la plateforme est durcie, les builds sont isolés les uns des autres et les secrets de signature restent hors de portée des étapes utilisateur.

Le projet produit une provenance avec `provenance: mode=max` de Buildx et une signature sans clé liée à l'identité du workflow, sur un runner hébergé par GitHub. Il vise donc le niveau 2, et le niveau 3 reste une évolution possible avec des workflows réutilisables isolés.

### OWASP Top 10 CI/CD Security Risks

Ce référentiel liste les dix risques propres aux chaînes CI/CD. Leur correspondance avec les contrôles du projet est détaillée dans [`05-controles-cicd.md`](05-controles-cicd.md).

| ID | Risque |
|---|---|
| CICD-SEC-1 | Insufficient Flow Control Mechanisms, pousser en production sans revue |
| CICD-SEC-2 | Inadequate Identity and Access Management |
| CICD-SEC-3 | Dependency Chain Abuse, typosquatting et dependency confusion |
| CICD-SEC-4 | Poisoned Pipeline Execution, du code malveillant exécuté par le pipeline |
| CICD-SEC-5 | Insufficient Pipeline-Based Access Controls |
| CICD-SEC-6 | Insufficient Credential Hygiene |
| CICD-SEC-7 | Insecure System Configuration |
| CICD-SEC-8 | Ungoverned Usage of 3rd Party Services |
| CICD-SEC-9 | Improper Artifact Integrity Validation |
| CICD-SEC-10 | Insufficient Logging and Visibility |

## 2.3 Types de tests de sécurité

| Type | Principe | Quand | Forces | Limites |
|---|---|---|---|---|
| Scan de secrets | Motifs et entropie sur le code et tout l'historique Git | pre-commit, CI | Rapide et très efficace | Faux positifs sur des valeurs aléatoires de test |
| SAST | Analyse du code source sans l'exécuter | PR | Intervient tôt et pointe la ligne fautive | Faux positifs, ne voit pas la configuration d'exécution |
| SCA | Inventaire des dépendances comparé aux bases de CVE, avec les licences | PR, chaque jour | Couvre le code que l'on n'a pas écrit, souvent plus de 80 % d'une application | Ne dit pas si le code vulnérable est réellement appelé |
| Scan de conteneur | Paquets système et bibliothèques de l'image comparés aux bases de CVE | Build | Couvre l'image de base | Bruit sur les CVE sans correctif |
| Scan d'IaC | Règles sur Terraform, les manifestes Kubernetes et le Dockerfile | PR | Évite les mauvaises configurations avant le déploiement | Règles génériques à adapter au contexte |
| DAST | Attaque de l'application en cours d'exécution, en boîte noire | Staging | Trouve ce qui est réellement exploitable | Lent, et la couverture dépend de l'exploration |
| IAST | Agent placé dans l'application pendant les tests | Tests | Précis, peu de faux positifs | Dépend du langage, intrusif |

Ces approches se complètent, et le pipeline les enchaîne pour obtenir une défense en profondeur.

### Gestion des vulnérabilités

Une CVE est l'identifiant public d'une vulnérabilité, que la base NVD du NIST enrichit. Le score CVSS, en version 3.1 ou 4.0, en mesure la gravité de 0 à 10 : *Critical* à partir de 9, *High* de 7 à 8,9. Le score EPSS du FIRST estime la probabilité qu'elle soit exploitée dans les 30 jours, et complète CVSS pour prioriser. Le catalogue KEV de la CISA recense les vulnérabilités activement exploitées, qui passent en priorité absolue. Une bonne politique combine gravité, exploitabilité, disponibilité d'un correctif et exposition, comme le fait la [politique du projet](04-politique-securite.md).

## 2.4 Menaces sur la chaîne d'approvisionnement logicielle

| Incident | Ce qui s'est passé | Leçon retenue |
|---|---|---|
| SolarWinds, 2020 | Le système de build d'Orion a été compromis. Une porte dérobée, SUNBURST, a été insérée pendant la compilation puis distribuée, signée, à environ 18 000 clients. | Le build est une cible : il faut une plateforme isolée, une provenance vérifiable et des builds reproductibles. |
| Codecov, 2021 | Un attaquant a modifié le script Bash Uploader, qui a exfiltré pendant environ deux mois les variables d'environnement des pipelines de ses utilisateurs. | Ne jamais exécuter un script distant sans le vérifier, épingler par hash ou signature, préférer des secrets éphémères à portée minimale. |
| event-stream, 2018 | Un mainteneur npm a cédé un paquet populaire, et le nouveau mainteneur y a ajouté une dépendance malveillante visant un portefeuille bitcoin. | Verrouiller les dépendances avec un lockfile et des hash, attendre avant d'adopter une nouvelle version, faire de la SCA. |
| Log4Shell, CVE-2021-44228, 2021 | Une exécution de code à distance notée 10 dans Log4j 2, et des organisations incapables de dire où la bibliothèque était utilisée. | Le SBOM donne l'inventaire exact de chaque artefact et permet de répondre en heures plutôt qu'en semaines. |
| xz-utils, CVE-2024-3094, 2024 | Une porte dérobée insérée dans une bibliothèque de compression après des années d'ingénierie sociale. | Même une dépendance de confiance peut être compromise : défense en profondeur et images minimales. |

## 2.5 Intégrité des artefacts : SBOM, signature et provenance

Un SBOM, ou *Software Bill of Materials*, liste les composants d'un artefact. Deux formats dominent : CycloneDX, porté par l'OWASP, orienté sécurité et normalisé ECMA-424, et SPDX, porté par la Linux Foundation, orienté licences et normalisé ISO/IEC 5962:2021. Le projet produit avec Syft un SBOM CycloneDX, attesté et attaché à l'image.

Sigstore permet de signer sans gérer de clé. Le job de CI obtient un jeton OIDC, Fulcio émet un certificat de courte durée lié à l'identité du workflow, et la signature est inscrite dans Rekor, un journal de transparence public. Comme il n'existe aucun secret de signature, aucun ne peut fuiter.

La signature n'a de valeur que si elle est vérifiée. Dans le cluster, Kyverno refuse toute image dont la signature ou l'attestation ne correspond pas à l'identité attendue. Sigstore policy-controller et Connaisseur jouent le même rôle.

## 2.6 Déploiement continu sécurisé

### Stratégies de déploiement

La mise à jour progressive remplace les pods un par un et s'appuie sur les sondes de disponibilité ; c'est la stratégie utilisée ici. Le déploiement blue/green garde deux environnements et bascule de l'un à l'autre, avec un retour arrière immédiat. Le canary envoie une fraction du trafic vers la nouvelle version et l'élargit si les indicateurs restent bons, avec Argo Rollouts ou Flagger. Le retour arrière automatique vient de `helm upgrade --atomic`, qui annule la release si les pods ne deviennent pas prêts, et d'Argo CD, qui réapplique l'état Git.

### GitOps

Selon les principes OpenGitOps, l'état désiré est déclaratif, versionné et immuable dans Git, tiré automatiquement par un agent du cluster et réconcilié en continu. Pour la sécurité, la CI n'a plus besoin d'identifiants sur la production, chaque changement devient une révision Git que l'on peut auditer, et une dérive manuelle est corrigée d'elle-même. Argo CD et Flux sont les deux outils de référence. Argo CD a été retenu : le sujet le recommande, et son interface rend la démonstration lisible.

### Policy as code dans Kubernetes

Les Pod Security Standards définissent trois profils, *privileged*, *baseline* et *restricted*, appliqués nativement par l'admission Pod Security grâce à des labels de namespace. OPA Gatekeeper écrit ses politiques en Rego, un langage très expressif mais plus difficile à prendre en main. Kyverno écrit des politiques natives Kubernetes, en YAML ou en CEL depuis la version 1.14, et vérifie les signatures Sigstore sans composant supplémentaire. C'est pour cette raison qu'il a été retenu. Les politiques utilisent l'API CEL `policies.kyverno.io/v1`, puisque `ClusterPolicy` est désormais dépréciée.

## 2.7 Sécurité de la chaîne elle-même

- `Secrets.` Un coffre comme HashiCorp Vault, un chiffrement dans Git avec SOPS ou les secrets chiffrés de la plateforme. Le plus sûr reste de ne pas avoir de secret du tout, grâce à une fédération OIDC entre la CI et le cloud, le registre ou Sigstore, avec des jetons valables quelques minutes.
- `Runners.` Les runners hébergés sont éphémères et isolés. Un runner auto-hébergé doit être isolé, réduit au strict nécessaire et ne jamais exécuter de code non relu, comme celui d'une PR venant d'un fork.
- `Dépôt.` Rulesets, revue obligatoire, commits signés et `CODEOWNERS`.
- `Dépendances de la CI.` Épingler les actions et les images par SHA ou par digest, car un tag peut être déplacé, limiter la liste des actions autorisées et laisser Dependabot les mettre à jour.
- `Audit automatisé.` OpenSSF Scorecard pour le dépôt, Legitify pour la configuration de GitHub ou GitLab.

## 2.8 Stratégies de branches

GitFlow repose sur des branches longues, `develop`, `release/*` et `hotfix/*`, et convient aux livraisons planifiées avec plusieurs versions maintenues. Le trunk-based development repose sur des branches courtes fusionnées souvent dans une branche `main` protégée et toujours déployable. Il correspond à la livraison continue, et c'est le choix du projet.

## 2.9 Comparatif et choix des outils

| Besoin | Retenu | Alternatives étudiées | Justification |
|---|---|---|---|
| CI/CD | GitHub Actions | GitLab CI, Jenkins | Hébergé, OIDC natif, Code Scanning, environnements protégés, gratuit en public |
| Secrets | Gitleaks | TruffleHog | Rapide, sortie SARIF, hook pre-commit officiel, complété par la push protection de GitHub |
| SAST | Semgrep et Ruff avec les règles Bandit `S` | SonarQube Community, Bandit | Règles personnalisables en YAML, multi-langage, aucun serveur à héberger sur une VM limitée |
| SCA et image | Trivy | Grype, OWASP Dependency-Check, Snyk | Un seul outil pour les dépendances, le système, les licences et l'IaC, avec des exceptions qui expirent |
| SBOM | Syft, en CycloneDX | Trivy SBOM | Référence du domaine, intégré à Cosign pour l'attestation |
| Signature | Cosign sans clé | Notation, Cosign avec clé | Aucune clé à protéger, identité du workflow vérifiable |
| Dockerfile | Hadolint | Checkov | Spécialisé, avec ShellCheck intégré |
| IaC | Checkov | tfsec, KICS | Couvre Terraform, Kubernetes et Dockerfile, exceptions par annotation |
| DAST | OWASP ZAP, baseline et API | Nuclei | Standard de l'OWASP, scan d'API piloté par OpenAPI, règles `FAIL` ou `WARN` configurables |
| Admission | Kyverno et Pod Security Standards | OPA Gatekeeper | Vérification Sigstore intégrée, politiques CEL |
| GitOps | Argo CD | Flux | Projets avec RBAC, interface utile pour la démonstration |
| Registre | GHCR | Harbor, Docker Hub | Gratuit et lié aux permissions du dépôt, alors que Harbor serait trop lourd pour la VM |
| Secrets d'exécution | Secrets Kubernetes chiffrés au repos et générés dans le cluster | Vault, SOPS | Le sujet admet les secrets chiffrés de la plateforme, et aucun secret applicatif ne passe par Git ni par la CI |
| Centralisation | Onglet Security de GitHub et DefectDojo | SonarQube, Grafana | Code Scanning sans serveur, DefectDojo pour le triage et les métriques |

## 2.10 Sources

- OWASP DevSecOps Guideline, OWASP Top 10 CI/CD Security Risks, OWASP SAMM v2.
- NIST SP 800-218, *Secure Software Development Framework*, version 1.1.
- SLSA v1.0 sur <https://slsa.dev>, OpenSSF Scorecard.
- Sigstore (Cosign, Fulcio, Rekor), CycloneDX, SPDX.
- CIS Docker Benchmark, CIS Kubernetes Benchmark, Kubernetes Pod Security Standards.
- FIRST EPSS, catalogue CISA Known Exploited Vulnerabilities, NVD.
- Documentation officielle de GitHub Actions, Trivy, Semgrep, Checkov, OWASP ZAP, Kyverno et Argo CD.
