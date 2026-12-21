.. include:: ../_legacy_banner.rst

Grafana Cloud
*************

For configuring metric querying and advanced settings, see :doc:`/configuration/metric-providers-grafana-cloud`.

Send Alerts to Robusta
=======================

To forward Grafana Cloud alerts to Robusta through a ``Webhook`` contact point, follow :doc:`/configuration/exporting/send-events/grafana`.

.. details:: Why do I see a banner in the UI that "Alerts won't show up"?
    :class: warning

    This notification is displayed until the first alert arrives at Robusta.

Configure Metric Querying
==========================

To enable Robusta to pull metrics from Grafana Cloud's Mimir, see :doc:`/configuration/metric-providers-grafana-cloud`.
