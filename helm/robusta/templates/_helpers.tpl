{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "robusta.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- .Release.Name | trunc 63 }}
{{- end }}
{{- end }}

{{/*
Render dnsPolicy (+ optional dnsConfig) for a component.
Pass the component's dnsConfig dict as the context, e.g.:
  {{- include "robusta.dnsConfig" .Values.runner.dnsConfig | nindent 6 }}
When disabled (or unset) it falls back to dnsPolicy: ClusterFirst.
*/}}
{{- define "robusta.dnsConfig" -}}
{{- if and . .enabled -}}
{{- $policy := default "ClusterFirst" .policy -}}
{{- $hasConfig := or .nameservers .searches .options -}}
{{- if and (eq $policy "None") (not .nameservers) -}}
{{- fail "dnsConfig: when dnsPolicy is 'None', you must provide at least one nameserver (Kubernetes requires it)" -}}
{{- end -}}
dnsPolicy: {{ $policy | quote }}
{{- if $hasConfig }}
dnsConfig:
  {{- with .nameservers }}
  nameservers:
    {{- toYaml . | nindent 4 }}
  {{- end }}
  {{- with .searches }}
  searches:
    {{- toYaml . | nindent 4 }}
  {{- end }}
  {{- with .options }}
  options:
    {{- toYaml . | nindent 4 }}
  {{- end }}
{{- end }}
{{- else -}}
dnsPolicy: ClusterFirst
{{- end -}}
{{- end -}}

{{- define "robusta.apiAuthEnv" -}}
{{- $apiAuth := .Values.runner.apiAuth | default dict }}
{{- if dig "enabled" true $apiAuth }}
- name: RUNNER_API_KEY
  valueFrom:
    secretKeyRef:
      name: {{ $apiAuth.existingSecret | default "robusta-runner-api-auth" }}
      key: apiKey
- name: RUNNER_API_AUTH_CHECKSUM  # rolls the pods when apiAuth changes
  value: {{ toYaml $apiAuth | sha256sum }}
{{- else }}
- name: RUNNER_API_AUTH_ENABLED
  value: "false"
{{- end }}
{{- end }}

{{- define "robusta.krrCronJobEnabled" -}}
{{- $hasRobustaSink := false }}
{{- range .Values.sinksConfig }}
{{- $hasRobustaSink = or $hasRobustaSink .robusta_sink }}
{{- end }}
{{- $cronJobEnabled := .Values.runner.krrCronJob.enabled }}
{{- if kindIs "invalid" $cronJobEnabled }}
{{- $cronJobEnabled = and .Values.enablePlatformPlaybooks (not .Values.runner.rbac.disableCreateFromServiceAccount) }}
{{- end }}
{{- if and (dig "enabled" true .Values.runner) $cronJobEnabled (not (has "WeeklyKRRScan" .Values.disabledPlaybooks)) $hasRobustaSink }}true{{ end -}}
{{- end -}}

{{ define "robusta.configfile" -}}
playbook_repos:
{{ toYaml .Values.playbookRepos | indent 2 }}

{{- if and (eq (len .Values.sinksConfig) 0) (and (not .Values.slackApiKey) (not .Values.robustaApiKey)) }}
{{- fail "At least one sink must be defined!" }}
{{- end }}

{{- if or .Values.slackApiKey .Values.robustaApiKey }}
{{- /* support old values files, prior to chart version 0.8.9 */}}
sinks_config:
{{- if .Values.slackApiKey }}
- slack_sink:
    name: slack sink
    api_key: {{ .Values.slackApiKey }}
    slack_channel: {{ required "A valid .Values.slackChannel entry is required!" .Values.slackChannel }}
{{- end }}
{{- if .Values.robustaApiKey }}
- robusta_sink:
    name: robusta_ui_sink
    token: {{ .Values.robustaApiKey }}
{{- end }}

{{ else }}
sinks_config:
{{ toYaml .Values.sinksConfig }}
{{- end }}

global_config:
  cluster_name: {{ required "A valid .Values.clusterName entry is required!" .Values.clusterName }}
  {{- if .Values.clusterZone }}
  cluster_zone: {{ .Values.clusterZone }}
  {{- end }}
  {{- if and .Values.enableHolmesGPT (not .Values.globalConfig.holmes_url) }}
  holmes_url: "http://{{ include "robusta.fullname" . }}-holmes.{{ .Release.Namespace }}.svc.{{ .Values.global.clusterDomain }}:80"
  {{- end }}
  {{- if .Values.globalConfig }}
{{ toYaml .Values.globalConfig | indent 2 }}
  {{- end }}

alert_relabel:
{{ toYaml  .Values.alertRelabel | indent 2 }}

{{- $rbac := .Values.runner.rbac }}
{{- $lightActions := .Values.lightActions }}
{{- if not $rbac.enablePodDelete }}
{{- $lightActions = without $lightActions "delete_pod" }}
{{- end }}
{{- if not $rbac.enableJobDelete }}
{{- $lightActions = without $lightActions "delete_job" }}
{{- end }}
{{- if not $rbac.enableNodeEdit }}
{{- $lightActions = without $lightActions "drain" "cordon" "uncordon" }}
{{- end }}
{{- if not $rbac.enablePodEvict }}
{{- $lightActions = without $lightActions "drain" }}
{{- end }}
light_actions:
{{ toYaml $lightActions | indent 2 }}

command_actions:
{{ toYaml .Values.commandActions | indent 2 }}

active_playbooks:
{{- if .Values.playbooks }}
  {{- fail "The `playbooks` value is deprecated. Rename `playbooks`  to `customPlaybooks` and remove builtin playbooks which are now defined separately" -}}
{{- end }}

{{- $disabledPlaybooks := .Values.disabledPlaybooks }}

{{- $priorityPlaybooks := .Values.priorityBuiltinPlaybooks }}
{{- $enabledPriorityPlaybooks := list }}
{{- range $myplaybook := $priorityPlaybooks }}
{{- if or ( not (hasKey $myplaybook "name") ) (not (has $myplaybook.name $disabledPlaybooks)) }}
{{- $enabledPriorityPlaybooks = append $enabledPriorityPlaybooks $myplaybook }}
{{- end }}
{{- end }}

{{- if $enabledPriorityPlaybooks }}
{{ toYaml $enabledPriorityPlaybooks | indent 2 }}
{{- end }}

{{- $customPlaybooks := .Values.customPlaybooks | default list }}
{{- range $playbooks := .Values.namedCustomPlaybooks }}
{{- $customPlaybooks = concat $customPlaybooks ($playbooks | default list) }}
{{- end }}

{{- if $customPlaybooks }}
{{ toYaml $customPlaybooks | indent 2 }}
{{- end }}

{{- $builtinPlaybooks := .Values.builtinPlaybooks }}
{{- $enabledBuiltinPlaybooks := list }}
{{- range $myplaybook := $builtinPlaybooks }}
{{- if or ( not (hasKey $myplaybook "name") ) (not (has $myplaybook.name $disabledPlaybooks)) }}
{{- $enabledBuiltinPlaybooks = append $enabledBuiltinPlaybooks $myplaybook }}
{{- end }}
{{- end }}

{{- if $enabledBuiltinPlaybooks }}
{{ toYaml $enabledBuiltinPlaybooks | indent 2 }}
{{- end }}

{{- if and .Values.enablePlatformPlaybooks .Values.platformPlaybooks }}

{{- $platformPlaybooks := .Values.platformPlaybooks }}
{{- $enabledPlatformPlaybooks := list }}
{{- range $myplaybook := $platformPlaybooks }}
{{- if or ( not (hasKey $myplaybook "name") ) (not (has $myplaybook.name $disabledPlaybooks)) }}
{{- $enabledPlatformPlaybooks = append $enabledPlatformPlaybooks $myplaybook }}
{{- end }}
{{- end }}

{{- if $enabledPlatformPlaybooks }}
{{ toYaml $enabledPlatformPlaybooks | indent 2 }}
{{- end }}

{{- end }}
{{ end }}

{{/*
Config file for a Holmes-only install (runner.enabled=false). Holmes reads its Robusta token from
the robusta_sink and cluster_name / signing_key from global_config, so only those are kept.
*/}}
{{- define "robusta.holmesOnlyConfigfile" -}}
{{- if not .Values.enableHolmesGPT }}
{{- fail "runner.enabled=false requires enableHolmesGPT=true: with neither the runner nor Holmes there is nothing to install" }}
{{- end }}
{{- if .Values.enablePrometheusStack }}
{{- $alertmanager := index .Values "kube-prometheus-stack" "alertmanager" | default dict }}
{{- $receivers := dig "config" "receivers" list $alertmanager | toYaml }}
{{- if contains "-runner." $receivers }}
{{- fail "runner.enabled=false: the kube-prometheus-stack Alertmanager 'robusta' receiver still sends alerts to the runner service. Override kube-prometheus-stack.alertmanager.config.receivers to send alerts to the Robusta platform instead (see the Holmes-only install docs)" }}
{{- end }}
{{- end }}
{{- $robustaSinks := list }}
{{- if .Values.robustaApiKey }}
{{- /* same precedence as robusta.configfile: robustaApiKey replaces sinksConfig */}}
{{- $robustaSinks = list (dict "robusta_sink" (dict "name" "robusta_ui_sink" "token" .Values.robustaApiKey)) }}
{{- else }}
{{- range .Values.sinksConfig }}
{{- if .robusta_sink }}
{{- $robustaSinks = append $robustaSinks (dict "robusta_sink" .robusta_sink) }}
{{- end }}
{{- end }}
{{- end }}
{{- if not $robustaSinks }}
{{- fail "runner.enabled=false: a robusta_sink is required in sinksConfig, Holmes uses its token to connect to the Robusta platform" }}
{{- end }}
global_config:
  cluster_name: {{ required "A valid .Values.clusterName entry is required!" .Values.clusterName | toYaml }}
  {{- with .Values.globalConfig.account_id }}
  account_id: {{ . | toYaml }}
  {{- end }}
  {{- with .Values.globalConfig.signing_key }}
  signing_key: {{ . | toYaml }}
  {{- end }}
sinks_config:
{{ toYaml $robustaSinks }}
{{ end }}

{{/*
The config stored in robusta-playbooks-config-secret: the Holmes-only one when runner.enabled=false.
*/}}
{{- define "robusta.activeConfigfile" -}}
{{- include (ternary "robusta.configfile" "robusta.holmesOnlyConfigfile" (dig "enabled" true .Values.runner)) . }}
{{- end -}}

{{/*
Determine if this is a Robusta SaaS environment.
Returns "true" if ROBUSTA_UI_DOMAIN is not set OR ends with ".robusta.dev"
*/}}
{{- define "robusta.isSaasEnvironment" -}}
{{- $robustaUiDomain := "" -}}
{{- range .Values.runner.additional_env_vars -}}
  {{- if eq .name "ROBUSTA_UI_DOMAIN" -}}
    {{- $robustaUiDomain = .value -}}
  {{- end -}}
{{- end -}}
{{- if or (eq $robustaUiDomain "") (hasSuffix ".robusta.dev" $robustaUiDomain) -}}
true
{{- else -}}
false
{{- end -}}
{{- end -}}

{{/*
Determine the Sentry DSN value.
Returns the user-provided value if set, otherwise returns the default SaaS DSN if in a SaaS environment, otherwise returns empty string.
*/}}
{{- define "robusta.sentryDsn" -}}
{{- if .Values.runner.sentry_dsn -}}
{{ .Values.runner.sentry_dsn }}
{{- else if eq (include "robusta.isSaasEnvironment" .) "true" -}}
https://18ac614b2d7fbbb3c7a7789b946506e1@o4510692373299200.ingest.de.sentry.io/4510707940982864
{{- else -}}
{{- end -}}
{{- end -}}

{{/*
Where the configured Prometheus, Alertmanager and Robusta store live, one per line: namespace=NAME for in-cluster services, port=NUMBER for the rest.
*/}}
{{- define "robusta.runnerConfiguredEndpoints" -}}
{{- $urls := list .Values.globalConfig.prometheus_url .Values.globalConfig.alertmanager_url -}}
{{- range .Values.sinksConfig }}
{{- $urls = append $urls (dig "token" "" (.robusta_sink | default dict) | b64dec | fromJson | dig "store_url" "") }}
{{- end -}}
{{- range compact $urls }}
{{- $host := regexReplaceAll "^https?://([^/@]*@)?" . "" | regexFind "^[A-Za-z0-9.-]+(:[0-9]+)?" -}}
{{- if regexMatch "^[^.]+\\.[^.]+\\.svc([.:]|$)" $host }}
{{- printf "namespace=%s\n" (index (splitList "." $host) 1) }}
{{- else if $host }}
{{- printf "port=%s\n" (regexFind ":[0-9]+$" $host | trimPrefix ":" | default (ternary "80" "443" (hasPrefix "http://" .))) }}
{{- end }}
{{- end }}
{{- end -}}

{{/*
Peers the runner NetworkPolicy allows besides the release namespace: namespaces of bundled charts and configured in-cluster integrations, and allowedCidrs.
*/}}
{{- define "robusta.runnerNetworkPolicyPeers" -}}
{{- $prometheusStack := index .Values "kube-prometheus-stack" -}}
{{- $namespaces := list $prometheusStack.namespaceOverride (dig "alertmanager" "namespaceOverride" "" $prometheusStack) (dig "grafana" "namespaceOverride" "" $prometheusStack) -}}
{{- range regexFindAll "namespace=[^\n]+" (include "robusta.runnerConfiguredEndpoints" .) -1 }}
{{- $namespaces = append $namespaces (trimPrefix "namespace=" .) }}
{{- end -}}
{{- range $namespaces | compact | uniq }}
- namespaceSelector:
    matchLabels:
      kubernetes.io/metadata.name: {{ . | quote }}
{{- end }}
{{- range .Values.runner.networkPolicy.allowedCidrs }}
- ipBlock:
    cidr: {{ . }}
{{- end }}
{{- end -}}
