# DefectDojo : synthèse des constats importés

Cette synthèse résume les constats du produit `SecureNotes` importés dans DefectDojo 3.6.1, lancé à la demande sur la VM avec [`start.sh`](../../tools/defectdojo/start.sh). L'import a été fait le 12 décembre 2026 avec [`defectdojo-import.sh`](../../scripts/defectdojo-import.sh), en mode réimport, ce qui déduplique les constats et ferme ceux qui ont été corrigés. Il porte sur deux runs : celui de la PR piégée, sur la branche `demo/vulnerable-20261212-1920`, qui a été bloqué, et un run de `main`, vert et déployé en production.

## Constats par test

Le tableau compte tous les constats importés, qu'ils soient actifs ou non.

| Engagement | Test | Critical | High | Medium | Low | Info | Total |
|---|---|---|---|---|---|---|---|
| CI/CD demo/vulnerable-20261212-1920 | Gitleaks, secrets | 0 | 0 | 1 | 0 | 0 | 1 |
| CI/CD demo/vulnerable-20261212-1920 | Semgrep, SAST | 0 | 4 | 0 | 0 | 0 | 4 |
| CI/CD demo/vulnerable-20261212-1920 | Trivy fs, SCA | 0 | 1 | 4 | 0 | 0 | 5 |
| CI/CD main | Checkov, IaC | 0 | 0 | 1, risque accepté | 0 | 0 | 1 |
| CI/CD main | Gitleaks, secrets | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | Semgrep, SAST | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | Trivy fs, SCA | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | Trivy image | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | ZAP, scan d'API | 0 | 0 | 0 | 1 | 2 | 3 |
| CI/CD main | ZAP, baseline | 0 | 0 | 0 | 0 | 3 | 3 |

Au total, 17 constats ont été importés, dont 16 sont actifs. Le constat Checkov `CKV_K8S_40`, qui vient de l'UID 70 de l'image officielle de PostgreSQL, est l'exception documentée dans [la politique de sécurité](../04-politique-securite.md). Il est passé à l'état *risk accepted* dans DefectDojo, avec une note.

## Constats High et Critical

Tous viennent de la PR piégée, et aucun ne concerne `main`.

| Test | Constat |
|---|---|
| Semgrep, SAST | Dockerfile sans `USER` : le programme du conteneur peut tourner en root |
| Semgrep, SAST | `sqlalchemy.text` reçoit la requête construite presque sans transformation |
| Semgrep, SAST | SQL construit par formatage de chaîne et passé à `sqlalchemy.text()`, risque d'injection SQL |
| Semgrep, SAST | Variable de type identifiant affectée à une chaîne littérale au lieu d'un secret monté |
| Trivy fs, SCA | `requests` 2.19.1, `CVE-2018-18074`, sévérité `HIGH`, corrigée en 2.20.0 |

Sur `main`, il ne reste que des alertes ZAP `Low` et `Info`, déjà documentées dans [`rules.tsv`](../../security/zap/rules.tsv), et l'exception acceptée. Chaque constat `High` de la PR piégée correspond à un contrôle qui a bloqué la fusion, comme le montre la section 7.4 du [rapport de tests](../07-rapport-tests.md).
