Yandex Messenger
#################

.. admonition:: This page documents a legacy sink in Robusta classic
   :class: warning

   For new setups, we recommend `HolmesGPT <https://holmesgpt.dev/>`_ instead.

   HolmesGPT triages your alerts instead of just forwarding them. Sinks are deterministic: they send every notification, unchanged, to a fixed destination, leaving you to read and prioritize each one yourself.

   HolmesGPT instead uses AI to investigate each alert, surface the likely root cause, and escalate only what needs attention — so you get fewer, more actionable notifications. Set this up with `Alerts Triage <https://platform.robusta.dev/holmes/alerts-triage>`_ for alerts, or `Triggered Workflows <https://platform.robusta.dev/holmes/triggered-workflows>`_ for custom events.


Robusta can report issues and events in your Kubernetes cluster to Yandex Messenger chats, channels or private conversations.

.. note::

    Tables (alert labels, events etc.) are sent as file attachments because they are not rendered properly in Yandex Messenger clients.

    2-way interactivity (``CallbackBlock``) is not implemented in this sink.

Obtaining your Bot token
------------------------------------------------
Follow the quickstart guide in the Yandex Messenger `docs <https://botapi.messenger.yandex.net/docs/#quickstart-guide>`_ to create a new Yandex Messenger bot, and obtain its OAuth token.

Adding your Bot to your chat/channel and obtaining the chat ID
------------------------------------------------------------------
Before using the sink, you must add your Bot to the target chat or channel as an administrator.

You also need to get the chat ID. It has the following format ``<integer>/<integer>/<uuid>`` and can be obtained by opening the chat or channel in the web version of Yandex Messenger and url-decoding the last fragment of the page URL path.

Configuring the Yandex Messenger sink
------------------------------------------------

.. admonition:: Add this to your generated_values.yaml

    .. code-block:: yaml

        sinksConfig:
        - yamessenger_sink:
            name: my_yamessenger_sink
            bot_token: <YOUR BOT TOKEN>
            chat_id: <YOUR CHAT ID>
            user_name: # Send messages to a private conversation with a user (user@domain), mutually exclusive with chat_id, optional
            disable_notifications: # Disable notifications for sent messages, default = false
            disable_links_preview: # Disable links preview, dafault = true
            mark_important: # Mark sent messages as important, default = false
            send_files: # Send files (logs, images), default = true
            send_images_as_gallery: false
            send_documents: true

File attachments
------------------------------------------------
This sink sends file attachments (text files and images) by default.
Here are some examples of how that might look in your chat or channel:

.. image:: /images/yamessenger_sink/yamessenger-file-attachment.png
  :width: 600
  :align: center

.. image:: /images/yamessenger_sink/yamessenger-image-attachment.png
  :width: 600
  :align: center

If you don't want Robusta to send file attachments, set ``send_files`` to ``False`` in your Yandex Messenger sink configuration.

To send the alert text and graphs in one Telemost message, set
``send_images_as_gallery: true`` and keep ``send_files: true``. This uses the
Telemost `sendGallery API <https://yandex.ru/dev/messenger/doc/ru/api-requests/message-send-gallery>`_.
Findings without images use a regular text message. If the API explicitly
rejects a gallery, Robusta sends the alert text without the images.

Set ``send_documents: false`` to skip separate document and table attachments
while keeping image delivery enabled. Both options preserve the existing
behavior by default. Telemost's gallery endpoint doesn't offer a link-preview
setting, so ``disable_links_preview`` applies only to regular text messages.

After you have configured the sink in your ``generated_values.yaml`` save the file and run:

.. code-block:: bash
   :name: cb-add-yamessenger-sink

    helm upgrade robusta robusta/robusta --values=generated_values.yaml

You should now get playbooks results in Yandex Messenger!
