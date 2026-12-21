Miscellaneous
########################

These actions are useful for general Kubernetes troubleshooting and everything else.

Slack-OpsGenie sync
^^^^^^^^^^^^^^^^^^^^^^^^

.. robusta-action:: playbooks.robusta_playbooks.sink_enrichments.opsgenie_slack_enricher

Simulating Alerts
---------------------------------------------

.. robusta-action:: playbooks.robusta_playbooks.prometheus_simulation.prometheus_alert
    :manual-trigger-only:

Simulating an alert from the Robusta UI is off by default. To turn it on, add ``prometheus_alert`` to ``lightActions`` in your Helm values. Keep the other entries of the default list when you override it.

Adding Slack user/group mentions to k8s/Prometheus events
---------------------------------------------------------
.. robusta-action:: playbooks.robusta_playbooks.alerts_integration.mention_enricher

Robusta Platform Triggered Workflows
---------------------------------------------------------

.. robusta-action:: playbooks.robusta_playbooks.workflow_trigger.trigger_workflow on_prometheus_alert
