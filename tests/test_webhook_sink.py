import logging
from unittest.mock import MagicMock, patch

import pytest
import requests

from robusta.core.reporting.base import Finding
from robusta.core.sinks.webhook.webhook_sink import WebhookSink
from robusta.core.sinks.webhook.webhook_sink_params import WebhookSinkConfigWrapper

AUTHORIZATION_VALUE = "Bearer example-value-1234"


def _sink(output_format: str) -> WebhookSink:
    registry = MagicMock()
    registry.get_global_config.return_value = {"cluster_name": "test-cluster", "account_id": "test-account"}
    config = WebhookSinkConfigWrapper(
        webhook_sink={
            "name": "webhook_sink",
            "url": "http://webhook.example.com/hook",
            "authorization": AUTHORIZATION_VALUE,
            "format": output_format,
        }
    )
    return WebhookSink(config, registry)


@pytest.mark.parametrize("output_format", ["text", "json"])
def test_webhook_error_logging(output_format, caplog):
    sink = _sink(output_format)
    finding = Finding(title="test finding", aggregation_key="test_key")
    with patch(
        "robusta.core.sinks.webhook.webhook_sink.requests.post",
        side_effect=requests.ConnectionError("connection refused"),
    ) as post, caplog.at_level(logging.DEBUG):
        sink.write_finding(finding, platform_enabled=False)

    assert post.call_args.kwargs["headers"] == {"Authorization": AUTHORIZATION_VALUE}
    assert "Webhook request error" in caplog.text
    assert AUTHORIZATION_VALUE not in caplog.text
