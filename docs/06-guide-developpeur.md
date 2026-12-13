# 6. Guide du développeur

Ce guide explique comment contribuer sans casser le pipeline, et quoi faire quand il vous bloque. Il suppose un poste Linux ou macOS avec Git, Python 3.12 et la CLI `gh`.

## 6.1 Mise en place

Clonez le dépôt, installez les garde-fous locaux et l'application, puis lancez les tests :

```bash
git clone https://github.com/zak-li/secure-cicd-pipeline.git && cd secure-cicd-pipeline
pip install pre-commit && pre-commit install
cd app
python3.12 -m venv .venv && . .venv/bin/activate
pip install --require-hashes --no-deps -r requirements.txt
pip install --require-hashes --no-deps -r requirements-dev.txt
pytest
```

Les hooks de [`.pre-commit-config.yaml`](../.pre-commit-config.yaml) lancent ensuite Gitleaks, Ruff, Hadolint et la vérification du YAML à chaque commit. `pytest` exige une couverture d'au moins 85 %.

Les commits sur `main` doivent être signés. Créez une clé SSH dédiée à la signature et déclarez-la sur votre compte :

```bash
ssh-keygen -t ed25519 -C "<email GitHub> (git signing)" -f ~/.ssh/id_ed25519_git_signing
git config gpg.format ssh
git config user.signingkey ~/.ssh/id_ed25519_git_signing.pub
git config commit.gpgsign true
gh auth refresh -s admin:ssh_signing_key
gh ssh-key add ~/.ssh/id_ed25519_git_signing.pub --type signing --title "git signing"
```

Pour lancer l'application en local, sur une base SQLite en mémoire, à l'adresse `http://127.0.0.1:5000` :

```bash
cd app && flask --app securenotes.wsgi run
```

## 6.2 Cycle de travail

Le projet suit le trunk-based development.

- `Branche.` Partez de `main` avec une branche courte, par exemple `git switch -c feat/ma-fonction`.
- `Commits.` Commitez petit et souvent. Les hooks pre-commit vérifient localement les secrets et le style.
- `Pull request.` Poussez puis ouvrez une PR vers `main`. Les contrôles durent de 5 à 8 minutes, et leurs constats s'affichent en annotations sur la PR et dans l'onglet Security.
- `Fusion.` Corrigez jusqu'à obtenir le vert, puis fusionnez en *squash*. La branche est supprimée automatiquement.
- `Livraison.` La fusion déclenche la suite : image signée, staging, DAST, quality gate, approbation, promotion GitOps et production.

`main` est protégée : il est impossible d'y pousser directement, de forcer l'historique ou de fusionner avec un contrôle rouge.

## 6.3 Règles de code sécurisé

| À faire | À éviter |
|---|---|
| Écrire le SQL avec SQLAlchemy, par `select()` et `insert()`, ou avec `text(":p").bindparams(p=valeur)` | Construire du SQL par f-string ou par concaténation, ce que détecte la règle Semgrep `sqlalchemy-text-with-formatting` |
| Comparer des jetons avec `hmac.compare_digest` | Écrire `token == expected`, détecté par la règle `non-constant-time-token-compare` |
| Lire les secrets avec `_secret("NOM")`, depuis le fichier monté `NOM_FILE` | Écrire un secret en dur, dans une variable d'environnement d'un manifeste ou dans un test réaliste |
| Valider le type et la longueur de toute entrée | Faire confiance au client |
| Insérer le contenu des utilisateurs avec `textContent` dans l'interface | Utiliser `innerHTML` ou des scripts inline, bloqués par la CSP |
| Renvoyer des erreurs JSON génériques | Exposer des traces ou activer `debug=True`, détecté par la règle `flask-debug-enabled` |

## 6.4 Ajouter ou mettre à jour une dépendance

Les dépendances sont épinglées avec leur hash, ce qui protège contre la substitution d'un paquet :

```bash
cd app
echo "nouveau-paquet==1.2.3" >> requirements.in
pipx run --spec pip-tools pip-compile --generate-hashes --strip-extras --allow-unsafe \
     -o requirements.txt requirements.in
```

Vérifiez ensuite la licence, selon la section 4.4 de la [politique de sécurité](04-politique-securite.md). Dependabot propose les mises à jour chaque semaine, avec un délai de 7 jours après leur publication.

## 6.5 Quand le pipeline bloque

| Job rouge | Où regarder | Que faire |
|---|---|---|
| Secrets, Gitleaks | Annotation de la PR, onglet Security, catégorie `gitleaks` | Un vrai secret se révoque immédiatement, puisqu'il est déjà dans l'historique, puis l'historique de la branche se réécrit. Pour un faux positif prouvé, ajoutez l'empreinte dans `.gitleaksignore` et justifiez-la dans la PR. |
| Lint et tests | Journal du job | Lancez `ruff check --fix .` puis `ruff format .`, corrigez le test, et ajoutez des tests si la couverture passe sous 85 %. |
| SAST, Semgrep | Annotations `::error` sur la ligne | Corrigez le code. Pour un faux positif, ajoutez `# nosemgrep: <rule-id>` avec une justification, qui sera relue par `CODEOWNERS`. |
| SCA ou image, Trivy | Artefact `report-trivy-*`, onglet Security | Montez la version corrigée de la dépendance ou le digest de l'image de base. Un risque accepté s'inscrit, daté, dans [`trivy-ignore.yaml`](../security/trivy-ignore.yaml). |
| Licence | Tableau dans le journal du job | Remplacez la dépendance dont la licence est interdite. |
| IaC, Checkov ou Hadolint | Journal du job | Corrigez le manifeste ou le Dockerfile. Une exception justifiée se déclare par l'annotation `checkov.io/skipN` sur la ressource. |
| Déploiement en staging | Journal Helm | Le retour arrière est automatique grâce à `--atomic`. En cas de refus de Kyverno, le message indique la règle en cause : signature, digest, ressources ou système de fichiers racine. |
| DAST, ZAP | Artefact `report-zap`, avec `baseline.html` et `api.html` | Corrigez l'en-tête ou la faille. Pour un faux positif, ajoutez `IGNORE` et la raison dans [`rules.tsv`](../security/zap/rules.tsv). |

## 6.6 Vérifier une image publiée

Le digest est affiché dans le job `Image` et dans l'onglet Packages :

```bash
DIGEST=sha256:<digest>
cosign verify ghcr.io/zak-li/secure-cicd-pipeline@$DIGEST \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/zak-li/secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main
cosign download attestation ghcr.io/zak-li/secure-cicd-pipeline@$DIGEST | jq -r .payload | base64 -d | jq .predicateType
```

## 6.7 Accès aux environnements de la VM

| Environnement | Adresse | Commande utile |
|---|---|---|
| Staging | <http://10.10.100.135:30080> | `kubectl -n staging get pods` |
| Production | <http://10.10.100.135:30081> | `kubectl -n production get pods` |
| Argo CD | `kubectl -n argocd port-forward svc/argocd-server 8443:80`, puis <http://127.0.0.1:8443> | `kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' \| base64 -d` pour le mot de passe |
| DefectDojo | Démarré à la demande depuis [`tools/defectdojo/`](../tools/defectdojo) | Voir son [README](../tools/defectdojo/README.md) |
