## Security Policy

> How to report a vulnerability in `secure-cicd-pipeline`, and how to check that a published image really comes from this repository.

## Reporting a vulnerability

Please do not open a public issue. Use GitHub's private reporting, in the *Security* tab, under *Report a vulnerability*. We acknowledge reports within 72 hours.

## Supported versions

Only the latest image built from `main`, published as `ghcr.io/ayaelwadi/projet-cloud-secure-cicd-pipeline`, is supported.

## Verifying an image

The pipeline signs every image keylessly with Sigstore and attaches a CycloneDX SBOM attestation to it. These two commands check that the image was produced by the `main` workflow:

```bash
cosign verify ghcr.io/ayaelwadi/projet-cloud-secure-cicd-pipeline@sha256:<digest> \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main

cosign verify-attestation --type cyclonedx ghcr.io/ayaelwadi/projet-cloud-secure-cicd-pipeline@sha256:<digest> \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main
```

The pipeline's security rules, with its blocking thresholds, exceptions and false-positive handling, are described in [`docs/04-security-policy.md`](docs/04-security-policy.md).
