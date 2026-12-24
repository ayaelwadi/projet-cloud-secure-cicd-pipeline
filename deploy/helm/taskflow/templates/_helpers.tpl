{{- define "taskflow.name" -}}{{ .Release.Name }}{{- end -}}

{{- define "taskflow.labels" -}}
app.kubernetes.io/part-of: taskflow
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}

{{/* Restricted Pod Security Standard: shared container hardening */}}
{{- define "taskflow.containerSecurity" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
runAsNonRoot: true
capabilities:
  drop: ["ALL"]
seccompProfile:
  type: RuntimeDefault
{{- end -}}

{{/* Secret values are generated once in-cluster and kept across upgrades: nothing secret lives in Git or CI */}}
{{- define "taskflow.secretValue" -}}
{{- $s := lookup "v1" "Secret" .ctx.Release.Namespace (printf "%s-secrets" .ctx.Release.Name) -}}
{{- if and $s (index $s.data .key) -}}{{ index $s.data .key }}{{- else -}}{{ randAlphaNum 32 | b64enc }}{{- end -}}
{{- end -}}
