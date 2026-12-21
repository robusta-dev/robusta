MS Teams
##########

.. admonition:: This page documents a legacy sink in Robusta classic
   :class: warning

   For new setups, we recommend connecting HolmesGPT to MS Teams instead of using this legacy sink.

   Open the `MS Teams settings page <https://platform.robusta.dev/settings/slack-and-teams>`_ in the Robusta platform to connect HolmesGPT to MS Teams. This adds a single HolmesGPT bot that powers all of the flows below:

   - **Chat** — ``@mention`` the bot in any channel to investigate issues on demand; it replies in the thread.
   - **Alerts** — let :robusta-url:`Alerts Triage <https://platform.robusta.dev/holmes/alerts-triage>` automatically investigate incoming alerts and post the findings to MS Teams.
   - **Custom events** — use :robusta-url:`Triggered Workflows <https://platform.robusta.dev/holmes/triggered-workflows>` to react to arbitrary events and notify MS Teams.

   These are separate flows that share the same bot: chat is interactive, while Alerts Triage and Triggered Workflows run automatically.

Robusta can report issues and events in your Kubernetes cluster to a MS Teams webhook.

.. image:: /images/msteams_sink/deployment-babysitter-teams.png
    :width: 600
    :align: center

To configure a MS Teams sink we need a webhook URL for the target teams channel. You can configure it in MS Teams channel connectors.

Configuring the MS Teams sink
------------------------------------------------

.. admonition:: Add this to your generated_values.yaml

    .. code-block:: yaml

        sinksConfig:
        - ms_teams_sink:
            name: main_ms_teams_sink
            webhook_url: teams-incoming-webhook  # see instructions below

Then do a :ref:`Helm Upgrade <Simple Upgrade>`.

Obtaining a webhook URL
-----------------------------------

- Click '...' on the channel you want to add the webhook to.
- Click 'Workflows'.
- In the search box type 'webhook'.
- Select ``webhook template``.
- Name the webhook as 'Robusta Webhook'.
- Click 'Next'.
- Make sure the right Team & Channel is selected
- Click 'Add workflow'.
- Copy the ``webhook_url``.

.. image:: /images/msteams_sink/msteam_get_webhook_url.gif
    :width: 1024
    :align: center


Sending Alerts to Several Channels
-------------------------------------------------------------------

Each MS Teams sink posts to one channel, the one its ``webhook_url`` belongs to. To send alerts to different
channels, define one sink per channel and give each a ``scope``, as described in :ref:`sink-scope-matching`.
Below, alerts from the ``payments`` namespace go to one channel and all other alerts go to another:

.. code-block:: yaml

    sinksConfig:
    - ms_teams_sink:
        name: payments_ms_teams_sink
        webhook_url: payments-channel-webhook
        scope:
          include:
            - namespace: [payments]
    - ms_teams_sink:
        name: main_ms_teams_sink
        webhook_url: teams-incoming-webhook
        scope:
          exclude:
            - namespace: [payments]

Redirect to Platform
-------------------------------------------------------------------

By default, MS Teams notifications include buttons to view more information in the Robusta SaaS platform.
If you don't use Robusta SaaS you can modify these links to point at Prometheus instead.
To do so, set prefer_redirect_to_platform: false.

For example:

.. code-block:: yaml

     sinks_config:
     - ms_teams_sink:
        name: main_ms_teams_sink
        webhook_url: teams-incoming-webhook
        prefer_redirect_to_platform: false

File Attachments
-------------------------------------------------------------------

MS Teams Power Automate workflow webhooks have a strict 28KB payload size limit.
Robusta automatically detects Power Automate URLs and disables file attachments
to avoid exceeding this limit.

**Auto-detection behavior:**

- Power Automate URLs (``*.api.powerplatform.com``): files disabled by default
- Legacy webhook URLs (``*.webhook.office.com``): files enabled by default

**Override auto-detection:**

You can explicitly control file attachments using the ``send_files`` parameter:

.. code-block:: yaml

     sinksConfig:
     - ms_teams_sink:
        name: main_ms_teams_sink
        webhook_url: teams-incoming-webhook
        send_files: true   # Force enable files (override auto-detection)
        # send_files: false  # Force disable files

.. note::

    When ``send_files`` is false (or auto-detected as false for Power Automate),
    all file attachments (images, logs, graphs, etc.) will not be included in
    the MS Teams message. Text-based content will still be sent normally.