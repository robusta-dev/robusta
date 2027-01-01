.. include:: ../_legacy_banner.rst

AlertManager - in-cluster
**************************

This guide shows how to send alerts from an existing AlertManager to Robusta in the same cluster.

If your AlertManager is in a different cluster, refer to :doc:`AlertManager - external <outofcluster-prometheus>`.

Send Alerts to Robusta
============================

.. include:: ./_alertmanager-config.rst

.. _send-alertmanager-test-alert:

.. include:: ./_testing_integration.rst

.. include:: ./_pull_integration.rst
