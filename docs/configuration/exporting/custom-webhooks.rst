.. include:: ../_legacy_banner.rst

Custom Webhooks
===============

Send alerts from any monitoring system to Robusta via HTTP webhooks.

.. note::
    This feature requires Robusta Pro (SaaS or self-hosted commercial plans).

Overview
--------

Forward alerts from any system that can send HTTP POST requests. Robusta will automatically enrich these alerts with Kubernetes context and apply your automation rules.

Webhook Endpoint
----------------

Send alerts to Robusta using the following endpoint:

.. robusta-code:: bash

    POST https://api.robusta.dev/api/alerts

Authentication
--------------

You'll need your API key and account ID:

1. **Account ID**: Found in the Robusta platform under **Settings** → **Workspace**
2. **API Key**: Generate this in the Robusta platform under **Settings** → **API Keys** → **New API Key**

For detailed API documentation including request format, authentication, and examples, see :doc:`Send Alerts API <send-alerts-api>`.

Quick Example
-------------

Here's a simple example of sending a custom alert:

.. robusta-code:: bash

    curl --location --request POST 'https://api.robusta.dev/api/alerts' \
        --header 'Authorization: Bearer YOUR_API_KEY' \
        --header 'Content-Type: application/json' \
        --data-raw '{
            "account_id": "YOUR_ACCOUNT_ID",
            "alerts": [
                {
                    "title": "Test Service Down",
                    "description": "The Test Service is not responding.",
                    "source": "monitoring-system",
                    "priority": "high",
                    "aggregation_key": "test-service-issues"
                }
            ]
        }'

Next Steps
----------

For complete API documentation including all available fields and response formats, see :doc:`Send Alerts API <send-alerts-api>`.