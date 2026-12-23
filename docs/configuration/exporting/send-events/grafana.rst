Grafana
========

Forward alerts from Grafana (Cloud or self-hosted) to Robusta via a Grafana contact point of type ``Webhook``.

Prerequisites
-------------

* A Robusta account with API access.
* Your Robusta ``account_id``, found in the Robusta UI under **Settings → Workspace**.
* A Robusta API key with ``Read/Write`` access to alerts.
* Grafana 9.0+ with Grafana-managed alerting enabled.

Webhook URL
-----------

.. robusta-code::

    https://api.robusta.dev/webhooks?type=alert&origin=grafana&account_id=<ACCOUNT_ID>&cluster=<CLUSTER_NAME>

Replace ``<ACCOUNT_ID>`` with your Robusta account id and ``<CLUSTER_NAME>`` with your cluster's name exactly as it appears in the Robusta UI. If ``cluster`` is omitted, alerts are filed under a generic ``external`` cluster.

Configure Grafana
-----------------

1. In Grafana, go to **Alerting → Contact points → Add contact point**.
2. Set the integration to **Webhook** and name it ``Robusta``.
3. Set the **URL** to the webhook URL above.
4. Under **Optional Webhook settings → HTTP method**, leave ``POST``. Under **Authorization Header**, set:

   * **Scheme**: ``Bearer``
   * **Credentials**: ``<ROBUSTA_API_KEY>``

5. Save the contact point.
6. Update your **Notification policy** so the desired alert rules route to ``Robusta``.

Verify
------

Use Grafana's **Test** button on the contact point. The event should appear on the **Incoming events** page and on the Robusta timeline.
