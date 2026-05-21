{{- define "portal-service.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "portal-service.fullname" -}}
{{- printf "%s-%s" .Release.Name (include "portal-service.name" .) | trunc 63 | trimSuffix "-" }}
{{- end }}

{{- define "portal-service.labels" -}}
app.kubernetes.io/name: {{ include "portal-service.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{- define "portal-service.selectorLabels" -}}
app.kubernetes.io/name: {{ include "portal-service.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}
