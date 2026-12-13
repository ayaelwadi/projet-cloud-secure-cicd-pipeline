# 6. Guide du développeur

Ce guide explique comment contribuer sans casser le pipeline, et quoi faire quand il vous bloque.

## 6.1 Mise en place (une fois)

```bash
git clone https://github.com/zak-li/secure-cicd-pipeline.git && cd secure-cicd-pipeline
pip install pre-commit && pre-commit install        # gitleaks, ruff, hadolint, YAML… à chaque commit
cd app
python3.12 -m venv .venv && . .venv/bin/activate
pip install --require-hashes --no-deps -r requirements.txt
pip install --require-hashes --no-deps -r requirements-dev.txt
pytest                                               # tests + couverture (>= 85 %)
```

Signer ses commits (obligatoire sur `main`) avec une clé SSH dédiée :

```bash
ssh-keygen -t ed25519 -C "<email GitHub> (git signing)" -f ~/.ssh/id_ed25519_git_signing
git config gpg.format ssh
git config user.signingkey ~/.ssh/id_ed25519_git_signing.pub
git config commit.gpgsign true
gh auth refresh -s admin:ssh_signing_key
gh ssh-key add ~/.ssh/id_ed25519_git_signing.pub --type signing --title "git signing"
```

Lancer l'application en local (SQLite en mémoire) :

```bash
cd app && flask --app securenotes.wsgi run    # http://127.0.0.1:5000
```

## 6.2 Cycle de travail (trunk-based)

1. Créer une branche courte depuis `main` : `git switch -c feat/ma-fonction`.
2. Commiter petit et souvent ; pre-commit vérifie localement les secrets et le style.
3. Pousser et ouvrir une PR vers `main`. Les contrôles s'exécutent (environ 5 à 8 minutes) et les constats
   apparaissent **en annotations sur la PR** et dans l'onglet *Security*.
4. Corriger jusqu'au vert ; fusion en *squash* (la branche est supprimée automatiquement).
5. La fusion déclenche la livraison : image signée → staging → DAST → quality gate → **approbation** →
   promotion GitOps → production.

`main` est protégée : impossible d'y pousser directement, de forcer ou de fusionner avec un contrôle rouge.

## 6.3 Règles de code sécurisé du projet

| À faire | À ne pas faire |
|---|---|
| Requêtes SQL via SQLAlchemy (`select()`, `insert()`…) ou `text("… :p").bindparams(p=…)` | `text(f"… {x}")`, concaténation de SQL (règle Semgrep `sqlalchemy-text-with-formatting`) |
| Comparer des jetons avec `hmac.compare_digest` | `token == expected` (règle `non-constant-time-token-compare`) |
| Lire les secrets via `_secret("NOM")` (fichier monté `NOM_FILE`) | Secret en dur, en variable d'environnement dans un manifeste, ou dans un test réaliste |
| Valider type et longueur de toute entrée | Faire confiance au client |
| Insérer du contenu utilisateur avec `textContent` dans le front | `innerHTML`, scripts inline (bloqués par la CSP) |
| Erreurs génériques JSON | Traces, `debug=True` (règle `flask-debug-enabled`) |

## 6.4 Ajouter ou mettre à jour une dépendance

Les dépendances sont **épinglées avec hash** (protection contre la substitution de paquet) :

```bash
cd app
echo "nouveau-paquet==1.2.3" >> requirements.in
pipx run --spec pip-tools pip-compile --generate-hashes --strip-extras --allow-unsafe \
     -o requirements.txt requirements.in
```

Vérifier la licence (voir `04-politique-securite.md` §4.4). Dependabot propose les mises à jour chaque
semaine, avec un délai de 7 jours après publication.

## 6.5 Le pipeline me bloque : que faire ?

| Job rouge | Où regarder | Résolution |
|---|---|---|
| Secrets (Gitleaks) | Annotation de PR / onglet *Security* (catégorie `gitleaks`) | **Vrai secret : le révoquer immédiatement** (il est dans l'historique), puis réécrire l'historique de la branche. Faux positif prouvé : empreinte dans `.gitleaksignore` + justification dans la PR. |
| Lint & unit tests | Log du job | `ruff check --fix . && ruff format .` ; corriger le test ; ajouter des tests si la couverture < 85 %. |
| SAST (Semgrep) | Annotations `::error` sur la ligne | Corriger. Faux positif : `# nosemgrep: <rule-id>` + justification, revu par CODEOWNERS. |
| SCA / Image (Trivy) | Artefact `report-trivy-*`, onglet *Security* | Monter la version corrigée (dépendance ou digest de l'image de base). Risque accepté : entrée datée dans `security/trivy-ignore.yaml`. |
| Licence | Log du job (table) | Remplacer la dépendance sous licence interdite. |
| IaC (Checkov/Hadolint) | Log du job | Corriger le manifeste/Dockerfile. Exception justifiée : annotation `checkov.io/skipN` sur la ressource. |
| Deploy staging | Log Helm | Le rollback est automatique (`--atomic`). Refus Kyverno : le message dit quelle règle (signature, digest, ressources, root FS). |
| DAST (ZAP) | Artefact `report-zap` (`baseline.html`, `api.html`) | Corriger l'en-tête / la faille. Faux positif : `IGNORE` + raison dans `security/zap/rules.tsv`. |

## 6.6 Vérifier une image publiée

```bash
DIGEST=sha256:...   # visible dans le job "Image" ou l'onglet Packages
cosign verify ghcr.io/zak-li/secure-cicd-pipeline@$DIGEST \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/zak-li/secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main
cosign download attestation ghcr.io/zak-li/secure-cicd-pipeline@$DIGEST | jq -r .payload | base64 -d | jq .predicateType
```

## 6.7 Accès aux environnements (VM de laboratoire)

| | URL | Commandes |
|---|---|---|
| Staging | <http://10.10.100.135:30080> | `kubectl -n staging get pods` |
| Production | <http://10.10.100.135:30081> | `kubectl -n production get pods` |
| Argo CD | `kubectl -n argocd port-forward svc/argocd-server 8443:80` puis <http://127.0.0.1:8443> | mot de passe : `kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' \| base64 -d` |
| DefectDojo | `tools/defectdojo/` (démarrage à la demande) | voir `tools/defectdojo/README.md` |
