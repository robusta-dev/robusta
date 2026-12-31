Deploying Behind Proxies
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

If your Kubernetes cluster is behind an HTTP proxy or firewall, follow the instructions below to ensure Robusta and HolmesGPT have the necessary access.

Configuring Proxy Settings
----------------------------------------

Set the ``HTTP_PROXY`` and ``HTTPS_PROXY`` environment variables in your Helm values:

.. code-block:: yaml

    runner:
      additional_env_vars:
        - name: HTTP_PROXY
          value: "http://your-proxy:port"
        - name: HTTPS_PROXY
          value: "http://your-proxy:port"

    holmes:
      additionalEnvVars:
        - name: HTTP_PROXY
          value: "http://your-proxy:port"
        - name: HTTPS_PROXY
          value: "http://your-proxy:port"

To set many variables at once, ``runner.additional_env_froms`` accepts a Kubernetes ``envFrom`` source. See `this GitHub issue <https://github.com/robusta-dev/robusta/pull/450>`_ for details and examples.

.. _firewall-allowlist:

Firewall / DNS Allowlist
----------------------------------------

When deploying Robusta in a tightly restricted environment, the runner needs outbound access to a number of external endpoints. The lists below are split by when the access is needed — at runtime, during installation, or only for optional add-ons — so you can allow only what you actually use. Under each wildcard, the specific hosts it expands to are listed indented so you can pick exact hostnames instead of a wildcard if your firewall requires it.

.. note::
   Traffic is **always initiated outbound from the runner**. No inbound connections to your cluster are required. All endpoints are reached over HTTPS (TCP/443) unless noted otherwise.

Runtime
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Required whenever the runner is running. The Robusta platform addresses depend on the region your account is hosted in — select your region to see the correct values:

.. robusta-code:: text

    # Robusta SaaS platform (required if robusta_sink enabled)
    *.robusta.dev
        api.robusta.dev          # platform REST API: cluster registration, action relay, telemetry
        relay.robusta.dev        # WebSocket relay (wss://); override with WEBSOCKET_RELAY_ADDRESS
        platform.robusta.dev     # Robusta UI (links rendered into Slack/Teams/email)
        sp.robusta.dev           # platform storage
        docs.robusta.dev         # doc links embedded in notifications (not strictly required)
    *.supabase.co                # cluster data store; exact subdomain comes from your token's store_url

Installation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: text

    # Install / upgrade (only needed during helm install/upgrade and image pulls)
    robusta-charts.storage.googleapis.com   # Robusta Helm chart repository
    us-central1-docker.pkg.dev              # Robusta, kubewatch, KRR and HolmesGPT MCP server images
    *.docker.io                             # HolmesGPT, chart versions that pull robustadev/* images, and the bundled kube-prometheus-stack subchart
        registry-1.docker.io
        auth.docker.io
        production.cloudflare.docker.com
    quay.io                                 # only with bundled kube-prometheus-stack subchart
    ghcr.io                                 # only with bundled kube-prometheus-stack subchart
    registry.k8s.io                         # only with bundled kube-prometheus-stack subchart

Add-ons
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Only needed for the integrations and features you actually enable.

.. code-block:: text

    # Error reporting (only if runner.sentry_dsn / holmes.sentryDSN is set; default points to .de.sentry.io)
    *.sentry.io
        *.ingest.sentry.io
        *.ingest.de.sentry.io

    # Sinks (only those you enable)
    *.slack.com
        slack.com
        hooks.slack.com
        files.slack.com
    slack-files.com                         # Slack file uploads
    *.office.com                            # Microsoft Teams Incoming Webhook
    *.logic.azure.com                       # Microsoft Teams Workflows / Power Automate
    graph.microsoft.com                     # Microsoft Teams Graph API
    *.pagerduty.com
        events.pagerduty.com
        api.pagerduty.com
    *.opsgenie.com
        api.opsgenie.com
        api.eu.opsgenie.com                 # if host: eu
    *.atlassian.net                         # Jira (your tenant subdomain)
    *.service-now.com                       # ServiceNow (your instance subdomain)
    *.datadoghq.com
        api.datadoghq.com
        api.us3.datadoghq.com
        api.us5.datadoghq.com
        api.ap1.datadoghq.com
    *.datadoghq.eu                          # Datadog EU region
    discord.com                             # webhooks under discord.com/api/webhooks/...
    api.telegram.org                        # override with TELEGRAM_BASE_URL for self-hosted Bot API
    api.pushover.net
    api.incident.io
    webexapis.com
    alert.victorops.com                     # VictorOps / Splunk OnCall
    botapi.messenger.yandex.net             # Yandex (override with YM_API_BASE_URL)
    # Mattermost, RocketChat, Zulip, generic Webhook, Kafka: allow the host you configured

    # HolmesGPT LLM providers (only those you use)
    api.openai.com                          # OpenAI
    api.anthropic.com                       # Anthropic
    *.openai.azure.com                      # Azure OpenAI (your resource subdomain)
    login.microsoftonline.com               # Azure AD OAuth (Azure OpenAI / Azure Managed Prometheus)
    *.amazonaws.com                         # AWS Bedrock
        bedrock-runtime.<region>.amazonaws.com
        sts.amazonaws.com
    *.googleapis.com                        # Google Vertex AI / Gemini
        aiplatform.googleapis.com
        generativelanguage.googleapis.com
        oauth2.googleapis.com

    # Cloud / observability auth (only if you use these managed backends)
    prometheus.monitor.azure.com            # Azure Managed Prometheus query endpoint
    169.254.169.254                         # cloud instance metadata (Azure/AWS/GCP managed identity)

If you mirror images to a private registry, override ``image.registry`` (and the per-component ``image:`` fields) in your Helm values and you can drop the public registries from the allowlist.

If your private registry requires authentication, set ``global.imagePullSecrets``. This applies the
pull secret to the runner, kubewatch, the KRR CronJob, and the pods the runner launches at runtime
(via the runner ServiceAccount). To also cover HolmesGPT, set ``holmes.imagePullSecrets`` — HolmesGPT
is a subchart, so set it explicitly alongside the global value:

.. code-block:: yaml

    global:
      imagePullSecrets:
        - name: my-registry-secret

    # HolmesGPT is a subchart — set its pull secret as well
    holmes:
      imagePullSecrets:
        - name: my-registry-secret

A per-component value (e.g. ``runner.imagePullSecrets``, ``kubewatch.imagePullSecrets``,
``holmes.imagePullSecrets``) overrides the global one for that component. Leaving
``global.imagePullSecrets`` empty keeps the previous behavior.

Verifying the Allowlist
----------------------------------------

After applying firewall rules, you can sanity-check connectivity from inside the runner pod. Select your region to get the correct addresses:

.. robusta-code:: bash

    kubectl exec -n <robusta-ns> deploy/robusta-runner -- \
      sh -c 'for host in api.robusta.dev relay.robusta.dev platform.robusta.dev sp.robusta.dev; do
        echo "== $host =="; curl -sS -o /dev/null -w "%{http_code}\n" https://$host/ || true
      done'

A non-zero HTTP code (including ``401``/``404``) confirms TCP + TLS reach the host. Connection timeouts indicate the firewall is still blocking.

.. _runner-network-policy:

Runner Network Policy
----------------------------------------

A Kubernetes NetworkPolicy is a firewall for pods: once a pod is selected by a policy, only the connections the policy allows are let through. Policies are enforced by the cluster's network plugin (Calico, Cilium, GKE Dataplane V2, OpenShift, AWS VPC CNI with policies enabled); without one they have no effect. Policies are additive: a pod can reach whatever any policy selecting it allows, so this policy does not change other policies that select the runner, but what it allows is added to what they allow.

The chart creates a NetworkPolicy for the runner by default, at the basic level. It has two levels:

.. code-block:: yaml

    runner:
      networkPolicy:
        enabled: true   # false to remove the policy
        strict: false   # true for the strict level

**Basic** (``strict: false``) limits inbound traffic to the runner's port (TCP 5000) from the pods the chart bundles that call it (kubewatch, Alertmanager, Prometheus and the KRR CronJob), and adds no outbound restrictions, so it does not break outbound connectivity.

**Strict** (``strict: true``) also limits outbound traffic to pods in the Robusta namespace, DNS (53, 5353) and HTTPS (443, 6443 for the Kubernetes API). Everything the chart bundles (HolmesGPT, Prometheus, Alertmanager, Grafana) stays reachable, including when moved with ``namespaceOverride``. The Robusta platform, relay and data store are reached over HTTPS, so they stay allowed too; a self-hosted platform served over plain HTTP needs its address in ``allowedCidrs``. Standard NetworkPolicies cannot filter by hostname, so HTTPS is allowed to any address — use the :ref:`firewall-allowlist` for per-host filtering.

Allow addresses outside the cluster with ``allowedCidrs``: the runner accepts alerts from them on port 5000 and, with the strict level, can reach them on any port. For example, an external Alertmanager and Prometheus:

.. code-block:: yaml

    runner:
      networkPolicy:
        enabled: true
        strict: true
        allowedCidrs:
          - 203.0.113.10/32   # a single IP
          - 10.20.0.0/16

Standard NetworkPolicies cannot match hostnames or URLs, so list the IP ranges they resolve to. Pod IPs change and some network plugins (Cilium) do not match pods by IP, so allow pods in other namespaces with ``extraIngress`` and ``extraEgress`` (standard NetworkPolicy rules). For example, an Alertmanager in the ``monitoring`` namespace sending alerts and a Prometheus there being queried:

.. code-block:: yaml

    runner:
      networkPolicy:
        enabled: true
        strict: true
        extraIngress:
          - from:
              - namespaceSelector:
                  matchLabels:
                    kubernetes.io/metadata.name: monitoring
            ports:
              - port: 5000
        extraEgress:
          - to:
              - namespaceSelector:
                  matchLabels:
                    kubernetes.io/metadata.name: monitoring
            ports:
              - port: 9090
              - port: 9093

Connections to review. Inbound rows apply to both levels, outbound rows to the strict level only:

.. list-table::
   :header-rows: 1
   :widths: 15 45 40

   * - Direction
     - Connection
     - How it is allowed
   * - Inbound
     - Bundled Alertmanager, kubewatch, the KRR CronJob and Prometheus scraping the runner
     - Allowed, matched by pod label
   * - Inbound
     - Other pods in the Robusta namespace, such as your own Alertmanager or webhook sender
     - ``extraIngress`` with a ``podSelector`` on port 5000 (example below)
   * - Inbound
     - ``kubectl port-forward``
     - Allowed by most network plugins, as the connection comes from the node
   * - Inbound
     - Alertmanager or Prometheus in another namespace, set in ``globalConfig`` with its ``.svc`` address
     - Allowed, the namespace is read from ``prometheus_url`` and ``alertmanager_url``
   * - Inbound
     - Alertmanager in another namespace that is not set in ``globalConfig`` (found by discovery)
     - ``extraIngress`` on port 5000 (example above)
   * - Inbound
     - Alertmanager or webhook senders outside the cluster
     - ``allowedCidrs`` (example above)
   * - Outbound
     - Robusta platform, Kubernetes API, HTTPS sinks (Slack, MS Teams, PagerDuty...), git over HTTPS
     - Allowed, ports 443 and 6443
   * - Outbound
     - Bundled Prometheus, Alertmanager, Grafana and HolmesGPT
     - Allowed, same namespace
   * - Outbound
     - Prometheus or Alertmanager in another namespace, set in ``globalConfig`` with its ``.svc`` address
     - Allowed, to that namespace on any port
   * - Outbound
     - Prometheus or Alertmanager outside the cluster, set in ``globalConfig``
     - Allowed, on the port in the URL
   * - Outbound
     - Self-hosted Robusta data store outside the cluster, read from the Robusta sink token
     - Allowed, on the port in its URL
   * - Outbound
     - Self-hosted Robusta platform or relay outside the cluster on a port other than 443
     - ``extraEgress`` or ``allowedCidrs``
   * - Outbound
     - Self-hosted Robusta platform running in the same cluster
     - ``extraEgress`` to the platform namespace (example below). Traffic to a load balancer address of the same cluster goes straight to the platform pods, so a port or ``allowedCidrs`` rule does not match it
   * - Outbound
     - Mail sink, Kafka sink, playbook repositories over SSH, Grafana in another namespace or outside the cluster
     - ``extraEgress`` (example below)
   * - Outbound
     - Prometheus, Alertmanager, VictoriaMetrics or HolmesGPT in another namespace found by discovery, without a URL in the Helm values
     - ``extraEgress`` (example above), or for Prometheus and Alertmanager set the URL in ``globalConfig``
   * - Outbound
     - Cloud metadata endpoint for managed identity (``169.254.169.254``, port 80), e.g. Azure Managed Prometheus
     - ``allowedCidrs``
   * - Outbound
     - Kubernetes API on another port, webhook or other sinks on a port other than 443, addresses set through environment variables or Secrets instead of the Helm values
     - ``extraEgress`` or ``allowedCidrs``

For your own Alertmanager running in the Robusta namespace:

.. code-block:: yaml

    runner:
      networkPolicy:
        extraIngress:
          - from:
              - podSelector:
                  matchLabels:
                    app.kubernetes.io/name: vmalertmanager
            ports:
              - port: 5000

For a mail sink and playbook repositories over SSH:

.. code-block:: yaml

    runner:
      networkPolicy:
        enabled: true
        strict: true
        extraEgress:
          - ports:
              - port: 587
              - port: 22

For a self-hosted Robusta platform installed in the ``robusta-platform`` namespace of the same cluster:

.. code-block:: yaml

    runner:
      networkPolicy:
        enabled: true
        strict: true
        extraEgress:
          - to:
              - namespaceSelector:
                  matchLabels:
                    kubernetes.io/metadata.name: robusta-platform

.. note::
   Alerts are sent to the runner Service on port 80, which forwards to pod port 5000. NetworkPolicies match the pod port, so always use 5000 in ``extraIngress``.

To verify, check that ``kubectl logs deployment/robusta-runner`` shows no connection errors, then :doc:`send a test alert </configuration/alertmanager-integration/alert-manager>`.

Copying Images to a Private Image Registry
------------------------------------------

If you are running the Robusta **self-hosted platform** (the ``robusta-platform`` Helm chart) in an environment that cannot pull from public registries (Docker Hub, ``us-central1-docker.pkg.dev``, ``quay.io``), mirror the images below to your internal registry and override the registry fields in your Helm values.

The list reflects the images pulled by the chart at the versions shipped in the current release. Image tags change between chart versions — re-check ``values.yaml`` of the chart version you are installing.

**Images from the Robusta registry** (default: ``us-central1-docker.pkg.dev/genuine-flight-317411/devel``)

.. code-block:: text

    robusta-db:14.1.1            # Supabase Postgres 14 (default DB image)
    robusta-db:15.0.0            # Supabase Postgres 15 (only if usePostgres15=true)
    db-migration:0.0.66          # DB migration init Job
    realtime:v2.96.0             # Robusta fork of supabase/realtime (JWT_REQUIRE_EXP)
    platform-relay:0.22.0        # Relay (WebSocket + API)  — only if enableRelay=true
    robusta-ui:0.2.87            # Platform UI              — only if enableRobustaUI=true
    rbac-import:0.3.0            # Optional RBAC import CronJob (rbacImport.enabled)

**Images from Docker Hub** (controlled by ``dockerRegistry``)

.. code-block:: text

    supabase/gotrue:v2.189.0
    supabase/postgres-meta:v0.96.5
    supabase/studio:2026.05.11-sha-5a5099a
    postgrest/postgrest:v14.6
    kong:3.9.1
    postgres:15-alpine                  # realtime schema-init container
    busybox:1.37                        # init containers for rest/meta/migration

**Optional images** (only if the corresponding feature is enabled)

.. code-block:: text

    quay.io/prometheuscommunity/postgres-exporter:v0.15.0   # monitoring.postgresExporter.enabled

After mirroring, point the chart at your registry by overriding the following values:

.. code-block:: yaml

    # Robusta-built images
    robustaRegistry: my-registry.example.com/robusta

    # Public images — value is used as a prefix, so include the trailing slash
    dockerRegistry: my-registry.example.com/

    # Subchart registries (robusta-ui and robusta-relay are dependencies)
    robusta-ui:
      registry: my-registry.example.com/robusta
    robusta-relay:
      registry: my-registry.example.com/robusta

    # Monitoring image is a full path — override directly if enabled
    monitoring:
      postgresExporter:
        image: my-registry.example.com/prometheuscommunity/postgres-exporter:v0.15.0

    # If your registry requires auth
    imagePullSecrets:
      - name: my-registry-secret

.. tip::

    **Override the registry, not the tags.** The chart exposes per-image fields
    (``dbImage``, ``authImage``, ``realtimeImage``, ``migrationImage``, etc.) but
    these are intended for internal use — they pin the exact tags that have been
    tested with the current chart version. If you pin them yourself, every chart
    upgrade will silently roll your images back to the tags you hard-coded, and
    you will need to bump each one by hand on every release.

    For mirrored-registry setups, override only ``robustaRegistry`` /
    ``dockerRegistry`` (and the matching subchart ``registry`` fields). The chart
    will continue to use the image tags shipped with each version, just pulled
    from your private registry — so ``helm upgrade`` keeps working seamlessly.
    Your mirroring workflow only needs to re-pull the new tags from
    ``values.yaml`` before each upgrade.

Running Robusta in Air-Gapped or Offline Environments
------------------------------------------------------------------------------

Contact support@robusta.dev for self-hosted deployment options that work in fully air-gapped or offline environments (private image registry, on-prem platform, no SaaS dependency).
