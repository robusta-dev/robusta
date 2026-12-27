Jira Service Management
========================

Forward Jira Service Management (JSM) alerts to Robusta via the JSM outgoing webhook integration.

Prerequisites
-------------

* A Jira Service Management **Premium** or **Enterprise** plan — outgoing webhook integrations are not available on lower tiers.
* A Robusta account with API access.
* Your Robusta ``account_id``, found in the Robusta UI under **Settings → Workspace**.
* A Robusta API key with ``Read/Write`` access to alerts, generated under **Settings → API Keys → New API Key**.
* Admin access to Operations in Jira Service Management.

Webhook URL
-----------

.. robusta-code::

    https://api.robusta.dev/webhooks?type=alert&origin=jsm&account_id=<ACCOUNT_ID>&cluster=<CLUSTER_NAME>

Replace ``<ACCOUNT_ID>`` with your Robusta account id and ``<CLUSTER_NAME>`` with your cluster's name exactly as it appears in the Robusta UI. If ``cluster`` is omitted, alerts are filed under a generic ``external`` cluster.

Configure Jira Service Management
---------------------------------

1. In Jira Service Management, go to **Operations → Integrations → Add integration**.
2. Search for **Webhook** and select the outgoing webhook integration.
3. Set the **Webhook URL** to the URL above.
4. Add a custom **Header**:

   .. code-block::

       Authorization: Bearer <ROBUSTA_API_KEY>

5. Choose which alert actions (``Create``, ``Acknowledge``, ``Close``, …) trigger the webhook and turn the integration on.

Verify
------

Create a test alert in Jira Service Management. The event should appear on the **Incoming events** page and on the Robusta timeline.
