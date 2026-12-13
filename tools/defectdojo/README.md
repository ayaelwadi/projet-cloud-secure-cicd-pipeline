# DefectDojo : centralisation des constats

DefectDojo agrège les rapports de tous les outils du pipeline (Gitleaks, Semgrep, Trivy, Checkov, ZAP),
**déduplique** les constats d'un run à l'autre, suit leur cycle de vie (actif, corrigé, faux positif, risque
accepté) et calcule les métriques (constats par sévérité, délai de correction).

Il est démarré **à la demande** sur la VM : environ 1,5 Go de RAM, ce qui ne tient pas en même temps que le
cluster sur 3,8 Go.

```bash
k3d cluster stop devsecops          # libère la RAM (optionnel)
./tools/defectdojo/start.sh         # génère .env (secrets aléatoires) puis démarre
# depuis un poste avec gh : importer les rapports d'un run du pipeline
DD_URL=http://10.10.100.135:8080 DD_PASSWORD='<voir .env>' ./scripts/defectdojo-import.sh <run-id>
docker compose -f tools/defectdojo/docker-compose.yml down
k3d cluster start devsecops
```

| Rapport (artefact du run) | Type d'import DefectDojo |
|---|---|
| `gitleaks.sarif`, `semgrep.sarif`, `trivy-fs.sarif`, `trivy-image.sarif`, `checkov.sarif` | `SARIF` |
| `baseline.xml`, `api.xml` (ZAP) | `ZAP Scan` |

L'import utilise `reimport-scan` avec `auto_create_context` : un produit *SecureNotes*, un engagement CI/CD
par branche, un test par outil. Les réimports successifs ferment automatiquement les constats corrigés, ce qui
donne le **délai de correction** (MTTR).

Les images sont tirées de Docker Hub (`docker.io`), épinglées par version et digest. Le registre par défaut
de DefectDojo journalise les adresses IP des téléchargements.
