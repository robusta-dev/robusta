import logging

from robusta.core.sinks.msteams.msteams_sink_params import MsTeamsSinkParams

WEBHOOK_URL = "https://example.webhook.office.com/webhookb2/abc"


def test_sink_params_load_with_webhook_url_only(caplog):
    with caplog.at_level(logging.WARNING):
        params = MsTeamsSinkParams(name="main_ms_teams_sink", webhook_url=WEBHOOK_URL)
    assert params.webhook_url == WEBHOOK_URL
    assert not caplog.records


def test_sink_params_load_when_webhook_override_is_set(caplog):
    with caplog.at_level(logging.WARNING):
        params = MsTeamsSinkParams(
            name="main_ms_teams_sink", webhook_url=WEBHOOK_URL, webhook_override="annotations.ms-team-alerts-sink"
        )
    assert params.webhook_url == WEBHOOK_URL
    assert not hasattr(params, "webhook_override")
    assert "webhook_override is no longer supported" in caplog.text
