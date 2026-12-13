{{- define "sn.name" -}}{{ .Release.Name }}{{- end -}}

{{- define "sn.labels" -}}
app.kubernetes.io/part-of: securenotes
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}

{{/* Restricted Pod Security Standard: shared container hardening */}}
{{- define "sn.containerSecurity" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
runAsNonRoot: true
capabilities:
  drop: ["ALL"]
seccompProfile:
  type: RuntimeDefault
{{- end -}}

{{/* Secret values are generated once in-cluster and kept across upgrades: nothing secret lives in Git or CI */}}
{{- define "sn.secretValue" -}}
{{- $s := lookup "v1" "Secret" .ctx.Release.Namespace (printf "%s-secrets" .ctx.Release.Name) -}}
{{- if and $s (index $s.data .key) -}}{{ index $s.data .key }}{{- else -}}{{ randAlphaNum 32 | b64enc }}{{- end -}}
{{- end -}}
