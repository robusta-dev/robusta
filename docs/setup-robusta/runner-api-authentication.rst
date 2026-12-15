Runner API Authentication
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

All endpoints of the robusta-runner HTTP API (except ``/healthz`` and ``/metrics``) require authentication with an API key. For one release, ``/api/alerts`` also :ref:`accepts requests without it <Sending Alerts From Your Own AlertManager>`.

The Helm chart sets it by default, the same way the Grafana and Bitnami PostgreSQL and RabbitMQ charts create their admin password. On first install it creates the Secret ``robusta-runner-api-auth`` with a random key, and on upgrades it reads that Secret back with Helm ``lookup`` and keeps the key.

.. code-block:: yaml

    runner:
      apiAuth:
        enabled: true            # false turns authentication off
        apiKey: ""               # generated when empty
        existingSecret: ""       # your own Secret with the key "apiKey"

The Robusta forwarder, the KRR CronJob and the bundled ``kube-prometheus-stack`` AlertManager read the key from the same Secret and send it.

**ArgoCD and other GitOps tools:** these render the chart with ``helm template``, which cannot read the cluster, so ``lookup`` finds nothing and every sync would generate a new key. As with Grafana, PostgreSQL and RabbitMQ, set ``runner.apiAuth.apiKey`` or ``runner.apiAuth.existingSecret``.

**Changing the key:** change ``runner.apiAuth.apiKey`` and upgrade; the runner and the forwarder restart with the new value. If you edit the Secret directly, or rotate your own ``existingSecret``, restart both yourself:

.. code-block:: bash

    kubectl rollout restart deployment/<release>-runner deployment/<release>-forwarder -n <namespace>

**Reading the generated key:**

.. code-block:: bash

    kubectl get secret robusta-runner-api-auth -n <namespace> -o jsonpath="{.data.apiKey}" | base64 -d

**Include the API key in requests using either header:**

.. code-block:: bash

    # Option 1: X-API-Key header
    curl -H "X-API-Key: your-key" -X POST http://<helm-release-name>-runner.<namespace>.svc.cluster.local/api/alerts \
      -H "Content-Type: application/json" \
      -d @alerts.json

    # Option 2: Bearer token
    curl -H "Authorization: Bearer your-key" -X POST http://<helm-release-name>-runner.<namespace>.svc.cluster.local/api/alerts \
      -H "Content-Type: application/json" \
      -d @alerts.json

If authentication is enabled and the credentials are missing or incorrect, the API returns:

.. code-block:: json

    {"detail": "Invalid or missing API key"}

with HTTP status ``401 Unauthorized``, except on ``/api/alerts`` during that release.

Sending Alerts From Your Own AlertManager
-------------------------------------------

For one release, ``/api/alerts`` still accepts requests without the key, and the runner logs each one:

.. code-block:: text

    Request without the API key: POST /api/alerts from 10.0.0.12. A future release will answer 401, see https://docs.robusta.dev/master/setup-robusta/runner-api-authentication.html

Add the key to the Robusta receiver of every AlertManager that is not the one bundled with Robusta:

.. code-block:: yaml

    receivers:
      - name: 'robusta'
        webhook_configs:
          - url: 'http://<helm-release-name>-runner.<namespace>.svc.cluster.local/api/alerts'
            send_resolved: true
            http_config:
              authorization:
                credentials: '<your-key>'

Alerts sent to ``https://api.robusta.dev`` are not affected.

Bundled AlertManager
-------------------------------------

The bundled AlertManager mounts the Secret ``robusta-runner-api-auth`` and sends its key. Keep these two settings if you override ``kube-prometheus-stack.alertmanager.config.receivers`` or ``kube-prometheus-stack.alertmanager.alertmanagerSpec.secrets``, and change the Secret name in both when you use ``runner.apiAuth.existingSecret``:

.. code-block:: yaml

    kube-prometheus-stack:
      alertmanager:
        config:
          receivers:
            - name: 'null'
            - name: 'robusta'
              webhook_configs:
                - url: 'http://{{ .Release.Name }}-runner.{{ .Release.Namespace }}.svc.{{ .Values.global.clusterDomain }}/api/alerts'
                  send_resolved: true
                  http_config:
                    authorization:
                      credentials_file: /etc/alertmanager/secrets/robusta-runner-api-auth/apiKey
        alertmanagerSpec:
          secrets:
            - robusta-runner-api-auth

The Secret must be in the namespace the AlertManager runs in.

Custom Forwarder and KRR Images
-------------------------------------

The forwarder and the KRR CronJob send the key from the image versions this chart sets by default. If you set ``kubewatch.image``, ``kubewatch.imageName`` or ``runner.krrCronJob.image``, update them to those versions, otherwise Kubernetes change events and KRR scan results are answered with ``401``.
