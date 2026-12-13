# DefectDojo : synthèse des constats importés (produit SecureNotes)

Instance lancée à la demande sur la VM (`tools/defectdojo/start.sh`), version 3.6.1. Import fait le 2026-12-12 avec
`scripts/defectdojo-import.sh` (réimport : déduplication et fermeture des constats corrigés) pour deux runs :

- le run de la PR piégée (branche `demo/vulnerable-…`), **bloquée** ;
- un run de `main`, **vert et déployé en production**.

Le tableau compte les constats importés, actifs ou non.

| Engagement | Test | Critical | High | Medium | Low | Info | Total |
|---|---|---|---|---|---|---|---|
| CI/CD demo/vulnerable-20261212-1920 | Gitleaks (secrets) | 0 | 0 | 1 | 0 | 0 | 1 |
| CI/CD demo/vulnerable-20261212-1920 | Semgrep (SAST) | 0 | 4 | 0 | 0 | 0 | 4 |
| CI/CD demo/vulnerable-20261212-1920 | Trivy fs (SCA) | 0 | 1 | 4 | 0 | 0 | 5 |
| CI/CD main | Checkov (IaC) | 0 | 0 | 1 (risque accepté) | 0 | 0 | 1 |
| CI/CD main | Gitleaks (secrets) | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | Semgrep (SAST) | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | Trivy fs (SCA) | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | Trivy image | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | ZAP API scan (DAST) | 0 | 0 | 0 | 1 | 2 | 3 |
| CI/CD main | ZAP baseline (DAST) | 0 | 0 | 0 | 0 | 3 | 3 |

Total : 17 constats importés, dont 16 actifs. Le constat Checkov `CKV_K8S_40` (PostgreSQL tourne avec l'UID 70 de
l'image officielle) est l'exception documentée dans [la politique](../04-politique-securite.md) : il est passé en
*risk accepted* dans DefectDojo, avec une note.

Constats High/Critical, tous dans la PR piégée ; aucun sur `main` :

- [High] CI/CD demo/vulnerable-20261212-1920 / Semgrep (SAST) : By Not Specifying a USER, a Program in the Container May Run as 'Root'. This Is a Security Hazard. If an Attac
- [High] CI/CD demo/vulnerable-20261212-1920 / Semgrep (SAST) : sqlalchemy.text Passes the Constructed SQL Statement to the Database Mostly Unchanged. This Means That the Usu
- [High] CI/CD demo/vulnerable-20261212-1920 / Semgrep (SAST) : SQL Built With String Formatting Passed to sqlalchemy.text(): SQL Injection Risk. Use Bound Parameters, e.g. T
- [High] CI/CD demo/vulnerable-20261212-1920 / Semgrep (SAST) : Credential-Like Variable Assigned a String Literal; Load It From a Mounted Secret Instead.
- [High] CI/CD demo/vulnerable-20261212-1920 / Trivy fs (SCA) : Package: Requests Installed Version: 2.19.1 Vulnerability CVE-2018-18074 Severity: HIGH Fixed Version: 2.20.0 

Sur `main`, il ne reste que des alertes ZAP Low/Info (déjà documentées dans `security/zap/rules.tsv`) et l'exception
acceptée. Chaque constat High de la PR piégée correspond à un contrôle qui a bloqué la fusion
(voir [rapport de tests §7.4](../07-rapport-tests.md)).
