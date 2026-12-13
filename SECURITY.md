## Politique de sécurité

> Comment signaler une vulnérabilité de `secure-cicd-pipeline`, et comment vérifier qu'une image publiée vient bien de ce dépôt.

## Signaler une vulnérabilité

Merci de ne pas ouvrir de ticket public. Utilisez le signalement privé de GitHub, dans l'onglet *Security*, rubrique *Report a vulnerability*. Nous accusons réception sous 72 heures.

## Versions maintenues

Seule la dernière image construite depuis `main`, publiée sous `ghcr.io/zak-li/secure-cicd-pipeline`, est maintenue.

## Vérifier une image

Le pipeline signe chaque image sans clé avec Sigstore et lui attache une attestation SBOM CycloneDX. Ces deux commandes vérifient que l'image a été produite par le workflow de `main` :

```bash
cosign verify ghcr.io/zak-li/secure-cicd-pipeline@sha256:<digest> \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/zak-li/secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main

cosign verify-attestation --type cyclonedx ghcr.io/zak-li/secure-cicd-pipeline@sha256:<digest> \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/zak-li/secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main
```

Les règles de sécurité du pipeline, avec ses seuils bloquants, ses exceptions et le traitement des faux positifs, sont décrites dans [`docs/04-politique-securite.md`](docs/04-politique-securite.md).
