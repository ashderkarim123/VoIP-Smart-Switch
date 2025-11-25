{{- define "kamailio.name" -}}
{{ include "kamailio.fullname" . }}
{{- end -}}

{{- define "kamailio.fullname" -}}
{{ printf "%s-%s" .Release.Name "kamailio" | trunc 63 | trimSuffix "-" }}
{{- end -}}
