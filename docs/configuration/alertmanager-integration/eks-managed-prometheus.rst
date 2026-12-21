.. include:: ../_legacy_banner.rst

AWS Managed Prometheus Alerts
******************************

.. warning::

   Due to updates in the AWS Managed Prometheus API, these instructions may be outdated.
   Please contact our team for support on Slack (https://bit.ly/robusta-slack) or by email (support@robusta.dev).
   We're working on updating the documentation.

AWS Managed Prometheus has its own alert manager, but it forwards alerts only to Amazon SNS and PagerDuty, not to a webhook. To send alerts to Robusta, alert from Amazon Managed Grafana and forward its alerts.

For configuring metric querying from AWS Managed Prometheus, see :doc:`/configuration/metric-providers-aws`.

Send Alerts to Robusta
======================

Since the AWS Managed Prometheus alert manager can't forward alerts to a webhook, you'll need to:

1. Set up Amazon Managed Grafana with your AMP workspace
2. Configure Grafana alerts to send to Robusta
3. See :doc:`grafana-self-hosted` for detailed Grafana alerting setup

Configure Metric Querying
=========================

To enable Robusta to pull metrics from AWS Managed Prometheus, see :doc:`/configuration/metric-providers-aws`.
