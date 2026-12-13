## DefectDojo

> Le tableau de bord des vulnérabilités du projet : il rassemble les rapports de tous les outils du pipeline et suit chaque constat de sa détection à sa correction.

DefectDojo agrège les rapports de Gitleaks, Semgrep, Trivy, Checkov et ZAP. Il déduplique les constats d'un run à l'autre, suit leur cycle de vie (actif, corrigé, faux positif, risque accepté) et calcule les métriques, comme le nombre de constats par sévérité et le délai de correction.

## Démarrage

Il se lance à la demande sur la VM, car il occupe environ 1,5 Go de RAM et ne tient pas en même temps que le cluster sur 3,8 Go :

```bash
k3d cluster stop devsecops
./tools/defectdojo/start.sh
DD_URL=http://10.10.100.135:8080 DD_PASSWORD='<voir .env>' ./scripts/defectdojo-import.sh <run-id>
docker compose -f tools/defectdojo/docker-compose.yml down
k3d cluster start devsecops
```

[`start.sh`](start.sh) génère un fichier `.env` avec des secrets aléatoires, ignoré par Git, puis démarre les services. L'arrêt du cluster est facultatif, mais il libère la mémoire. [`defectdojo-import.sh`](../../scripts/defectdojo-import.sh) importe ensuite les rapports d'un run du pipeline, depuis un poste équipé de `gh`.

## Import des rapports

| Rapport, artefact du run | Type d'import DefectDojo |
|---|---|
| `gitleaks.sarif`, `semgrep.sarif`, `trivy-fs.sarif`, `trivy-image.sarif`, `checkov.sarif` | `SARIF` |
| `baseline.xml`, `api.xml`, produits par ZAP | `ZAP Scan` |

L'import utilise `reimport-scan` avec `auto_create_context` : un produit `SecureNotes`, un engagement CI/CD par branche et un test par outil. Les réimports successifs ferment automatiquement les constats corrigés, ce qui donne le délai de correction, ou MTTR.

Les images viennent de Docker Hub et sont épinglées par version et par digest. Le registre par défaut de DefectDojo journalise les adresses IP des téléchargements.
