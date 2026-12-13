# 8. Scénario de démonstration

Ce scénario montre, en une quinzaine de minutes, le parcours demandé par la phase 6 du sujet : un commit vulnérable, un pipeline bloqué, une correction, puis un déploiement réussi. Il se termine par la preuve que la chaîne se protège elle-même.

## 8.1 Préparation

Avant la séance, vérifiez sur la VM que le cluster, le runner et la production répondent :

```bash
k3d cluster start devsecops && kubectl get pods -A | grep -vE 'Running|Completed'
systemctl status actions.runner.zak-li-secure-cicd-pipeline.vm-k3d --no-pager | head -3
curl -s http://10.10.100.135:30081/readyz
```

Gardez ouverts les onglets Actions, Security et Pull requests du dépôt, l'application en staging et en production, et Argo CD, accessible avec `kubectl -n argocd port-forward svc/argocd-server 8443:80`.

## 8.2 Un commit vulnérable bloque le pipeline

```bash
./scripts/demo-vulnerable.sh
```

Le script crée une branche `demo/vulnerable-<date>`, y introduit volontairement quatre défauts classiques et ouvre une PR.

| Défaut introduit | Contrôle qui le bloque |
|---|---|
| Recherche SQL construite par f-string dans `text()`, soit une injection SQL | Semgrep, avec la règle du projet `sqlalchemy-text-with-formatting`, et Ruff `S608` |
| Jeton d'API écrit en dur dans le code | Gitleaks `generic-api-key` et Semgrep `hardcoded-credential-assignment` |
| Dépendance vulnérable `requests==2.19.1`, une CVE `HIGH` qui a un correctif | Trivy en SCA |
| Conteneur exécuté en root, après suppression du `USER` dans le Dockerfile | Semgrep `missing-user` et Trivy config `DS-0002` dans le job IaC, puis à l'exécution le profil `restricted` et `runAsNonRoot` |

Montrez la PR rouge, les annotations posées sur les lignes fautives, l'onglet Security, le résumé de la quality gate avec son message « Delivery blocked by », et le bouton de fusion bloqué par le ruleset. Lors de la mesure réelle sur la [PR #1](https://github.com/zak-li/secure-cicd-pipeline/pull/1), cinq contrôles sont passés au rouge : Secrets, SAST, SCA, Lint et tests, IaC et Dockerfile. Le détail se trouve dans le [rapport de tests](07-rapport-tests.md).

## 8.3 La correction est livrée

```bash
git switch demo/vulnerable-<date> && git revert --no-edit HEAD && git push
```

La PR repasse au vert. Après la fusion, le run de `main` construit l'image, la signe et atteste son SBOM, la déploie en staging puis la fait attaquer par ZAP. La quality gate passe, et la production attend l'approbation dans l'environnement `production`, avec le bouton *Review deployments*. Une fois approuvée, la CI pousse le commit de promotion sur `env/production`, et Argo CD synchronise la production. Montrez dans Argo CD la révision promue, et dans GitHub l'historique des déploiements.

## 8.4 La chaîne se protège elle-même

Chaque commande ci-dessous montre une protection différente.

```bash
# Une image non signée est refusée par Kyverno, même pour un administrateur
kubectl -n production run pirate --image=docker.io/library/nginx:latest

# Une image venue d'un autre registre est refusée, même désignée par digest
kubectl -n staging run x --image=ghcr.io/someone/else@sha256:0000000000000000000000000000000000000000000000000000000000000000

# Une dérive manuelle en production est corrigée par Argo CD, qui remet 2 réplicas
kubectl -n production scale deploy securenotes-app --replicas=0
kubectl -n production get deploy securenotes-app -w

# Le runner de CI n'a aucun droit en production, la réponse est no
sudo -u gh-runner kubectl auth can-i create deploy -n production

# Pousser directement sur main est refusé par le ruleset main-protection
git push origin HEAD:main

# L'origine d'une image publiée se vérifie avec Cosign
cosign verify ghcr.io/zak-li/secure-cicd-pipeline@<digest> \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/zak-li/secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main
```

Les deux premières commandes échouent avec un message de Kyverno qui nomme la règle en cause : registre non approuvé, digest manquant ou image non signée.

## 8.5 Mesures et centralisation

Terminez par les chiffres. `python scripts/metrics.py` affiche les durées, le taux de blocage et le MTTR. Dans DefectDojo, l'import du run bloqué puis du run corrigé fait passer les constats à l'état *Mitigated*. Le workflow [`scorecard.yml`](../.github/workflows/scorecard.yml) publie enfin l'évaluation OpenSSF Scorecard du dépôt.

## 8.6 Plan de secours

Si le réseau ou la VM font défaut, montrez la vidéo de secours de la démonstration, les runs déjà enregistrés dans l'onglet Actions et les preuves rangées dans [`evidence/`](evidence).
