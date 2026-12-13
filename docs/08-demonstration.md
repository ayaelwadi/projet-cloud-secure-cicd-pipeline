# 8. Scénario de démonstration (soutenance)

Objectif (sujet §6, phase 6) : **commit vulnérable → pipeline bloqué → correction → déploiement réussi**,
puis preuve que la chaîne se protège elle-même. Durée : environ 15 minutes.

## 8.0 Préparation (avant la séance)

```bash
# VM : cluster et runner démarrés
k3d cluster start devsecops && kubectl get pods -A | grep -vE 'Running|Completed'
systemctl status actions.runner.zak-li-secure-cicd-pipeline.vm-k3d --no-pager | head -3
curl -s http://10.10.100.135:30081/readyz        # production répond
```

Onglets ouverts : dépôt GitHub (*Actions*, *Security*, *Pull requests*), application staging et production,
Argo CD (`kubectl -n argocd port-forward svc/argocd-server 8443:80`).

## 8.1 Commit vulnérable → pipeline bloqué

```bash
./scripts/demo-vulnerable.sh          # crée la branche demo/vulnerable-<date> et ouvre une PR
```

Le script introduit volontairement quatre défauts classiques :

| Défaut introduit | Contrôle qui le bloque |
|---|---|
| Recherche SQL construite par f-string dans `text()` (injection SQL) | Semgrep (règle projet `sqlalchemy-text-with-formatting`) + Ruff `S608` |
| Jeton d'API en dur dans le code | Gitleaks (`generic-api-key`) + Semgrep `hardcoded-credential-assignment` |
| Dépendance vulnérable `requests==2.19.1` (CVE HIGH avec correctif) | Trivy SCA |
| Conteneur exécuté en root (`USER` supprimé du Dockerfile) | Semgrep `dockerfile...missing-user` + Trivy config `DS-0002` (job IaC) ; à l'exécution, PSS *restricted* + `runAsNonRoot` |

À montrer : la PR rouge, les annotations sur les lignes fautives, l'onglet *Security*, le résumé
*Quality gate* (« Delivery blocked by: … »), et le bouton *Merge* bloqué par le ruleset.
Résultat mesuré ([PR #1](https://github.com/zak-li/secure-cicd-pipeline/pull/1)) : **5 contrôles rouges** (Secrets, SAST, SCA, Lint & tests, IaC & Dockerfile) — voir [rapport de tests](07-rapport-tests.md).

## 8.2 Correction → livraison

```bash
git switch demo/vulnerable-... && git revert --no-edit HEAD && git push
```

La PR repasse au vert. Fusion → run `main` : image construite, **signée**, SBOM attesté → staging → ZAP →
quality gate → **approbation** (environnement `production`, bouton *Review deployments*) → commit de promotion
sur `env/production` → Argo CD synchronise → production. Montrer dans Argo CD la révision promue et dans
GitHub l'historique des *Deployments*.

## 8.3 La chaîne se protège elle-même

```bash
# a) Une image non signée est refusée par Kyverno, même par un administrateur
kubectl -n production run pirate --image=docker.io/library/nginx:latest
#   -> denied: untrusted registry / digest required / image not signed

# b) Une image d'un autre registre, même par digest : refusée
kubectl -n staging run x --image=ghcr.io/someone/else@sha256:0000000000000000000000000000000000000000000000000000000000000000

# c) Dérive manuelle en production : Argo CD la corrige (self-heal)
kubectl -n production scale deploy securenotes-app --replicas=0
kubectl -n production get deploy securenotes-app -w     # revient à 2 réplicas

# d) Le runner CI n'a aucun droit en production
sudo -u gh-runner kubectl auth can-i create deploy -n production    # no

# e) Pousser directement sur main est impossible
git push origin HEAD:main     # refusé : ruleset main-protection

# f) Vérifier l'origine d'une image publiée
cosign verify ghcr.io/zak-li/secure-cicd-pipeline@<digest> \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/zak-li/secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main
```

## 8.4 Mesures et centralisation

- `python scripts/metrics.py` : durées, taux de blocage, MTTR.
- DefectDojo : import du run bloqué puis du run corrigé → les constats passent à l'état *Mitigated*.
- OpenSSF Scorecard : badge du README.

## 8.5 Plan B

Si le réseau ou la VM font défaut : vidéo de secours de la démonstration et captures dans `docs/preuves/`.
