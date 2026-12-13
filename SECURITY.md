# Politique de sécurité

## Signaler une vulnérabilité

Merci de **ne pas ouvrir de ticket public**. Utilisez le signalement privé de GitHub :
onglet *Security* → *Report a vulnerability*. Accusé de réception sous 72 heures.

## Versions maintenues

Seule la dernière image construite depuis `main` (`ghcr.io/zak-li/secure-cicd-pipeline`) est maintenue.

## Vérifier une image

Les images sont signées sans clé (Sigstore) par le pipeline et portent une attestation SBOM CycloneDX :

```bash
cosign verify ghcr.io/zak-li/secure-cicd-pipeline@sha256:<digest> \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/zak-li/secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main

cosign verify-attestation --type cyclonedx ghcr.io/zak-li/secure-cicd-pipeline@sha256:<digest> \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/zak-li/secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main
```

Les règles de sécurité du pipeline (seuils bloquants, exceptions, faux positifs) sont décrites dans
[docs/04-politique-securite.md](docs/04-politique-securite.md).
