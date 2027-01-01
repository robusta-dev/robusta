Verify it Works
^^^^^^^^^^^^^^^^^^^

Send a test alert to AlertManager. AlertManager also sends it to any other receiver its routes match, such as a paging service.

.. tab-set::

    .. tab-item:: Robusta UI

        In the Robusta UI, go to the "Clusters" tab, choose the right cluster and click "Simulate Alert".
        
        .. image:: /images/robusta-ui-simulate-alert-1.png
           :alt: Choose the cluster
           :width: 900
           :align: center

        Then 

        1. Check **Send alert with no resource**.
        2. Provide a name for the alert in the **Alert name (identifier)** field (e.g., "Testing Prod AlertManager").
        3. Select **Alert Manager** under the "Send alert to" section.
        4. Click the **Simulate Alert** button to send the test alert.

        .. image:: /images/robusta-ui-simulate-alert-2.png
           :alt: Send Test Alert
           :width: 600
           :align: center

    .. tab-item:: AlertManager API

        Find the AlertManager Service and forward a local port to it:

        .. code-block:: bash

            kubectl get svc -A | grep -i alertmanager
            kubectl port-forward -n <alertmanager-namespace> svc/<alertmanager-service> 9093:9093

        In a second terminal, send a test alert about one of your pods:

        .. code-block:: bash

            curl -X POST http://localhost:9093/api/v2/alerts \
              -H "Content-Type: application/json" \
              -d '[{"labels": {"alertname": "KubePodNotReady", "severity": "critical", "namespace": "<pod-namespace>", "pod": "<pod-name>"},
                    "annotations": {"summary": "Test alert", "description": "Nothing is wrong. This alert resolves on its own."}}]'

        If AlertManager runs outside the cluster, skip the port-forward and send the request to its address. Also add a ``cluster_name`` or ``cluster`` label to the alert's ``labels``, matching the ``clusterName`` Helm value of the cluster's Robusta installation, so the alert reaches that installation.

If everything is setup properly, this alert will reach Robusta. It will show up in the Robusta UI, Slack, and other configured sinks.

.. note::

    It might take a few minutes for the alert to arrive due to AlertManager's `group_wait` and `group_interval` settings. More info `here <https://prometheus.io/docs/alerting/latest/configuration/#:~:text=How%20long%20to%20wait%20before%20sending%20a%20notification%20about%20new%20alerts%20that%0A%23%20are%20added%20to%20a%20group%20of%20alerts%20for%20which%20an%20initial%20notification%20has%0A%23%20already%20been%20sent>`_.

.. details:: I configured AlertManager, but I'm not receiving alerts?
    :class: warning

    Try sending a test alert as described above. If nothing arrives, check:

    1. AlertManager UI status page - verify that your config was picked up
    2. kube-prometheus-operator logs (if relevant)
    3. AlertManager logs

    Reach out on `Slack <https://bit.ly/robusta-slack>`_ for assistance.

.. details:: Robusta isn't mapping alerts to Kubernetes resources
    :class: warning

    Robusta enriches alerts with Kubernetes and log data using Prometheus labels for mapping.
    Standard label names are used by default. If your setup differs, you can
    `customize this mapping </configuration/alertmanager-integration/customize-labels-priorities.html>`_ to fit your environment.
