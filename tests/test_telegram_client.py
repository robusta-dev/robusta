"""Unit tests for TelegramClient Markdown fallback retry behavior."""

import json
import logging
from unittest.mock import patch

import pytest
import requests

import robusta.core.sinks.telegram.telegram_client as telegram_client_module
from robusta.core.sinks.telegram.telegram_client import TelegramClient


def _make_response(status_code: int, reason: str, body: str) -> requests.Response:
    """Create a requests.Response with the given HTTP status and UTF-8 body."""
    response = requests.Response()
    response.status_code = status_code
    response.reason = reason
    response._content = body.encode("utf-8")
    response.encoding = "utf-8"
    return response


@pytest.fixture
def telegram_client() -> TelegramClient:
    """Return a TelegramClient configured with test credentials."""
    return TelegramClient(chat_id=123456, thread_id=7, bot_token="test-token")


def test_send_message_success_without_retry(telegram_client: TelegramClient, caplog: pytest.LogCaptureFixture):
    """Send message once with Markdown parse_mode when Telegram returns 200 OK."""
    ok_response = _make_response(200, "OK", json.dumps({"ok": True}))

    with caplog.at_level(logging.WARNING), patch(
        "robusta.core.sinks.telegram.telegram_client.requests.post", return_value=ok_response
    ) as mock_post:
        telegram_client.send_message("*Alert*: pod healthy")

    mock_post.assert_called_once_with(
        "https://api.telegram.org/bottest-token/sendMessage",
        json={
            "chat_id": 123456,
            "message_thread_id": 7,
            "disable_web_page_preview": True,
            "parse_mode": "Markdown",
            "text": "*Alert*: pod healthy",
        },
        timeout=telegram_client_module.TELEGRAM_REQUEST_TIMEOUT,
    )
    assert caplog.records == []


def test_send_message_retries_without_parse_mode_on_entity_parse_error(
    telegram_client: TelegramClient, caplog: pytest.LogCaptureFixture
):
    """Retry once without parse_mode when Telegram returns 400 entity parse error JSON."""
    parse_error_response = _make_response(
        400,
        "Bad Request",
        json.dumps(
            {
                "ok": False,
                "error_code": 400,
                "description": (
                    "Bad Request: can't parse entities: Can't find end of the entity starting at byte offset 18"
                ),
            }
        ),
    )
    ok_response = _make_response(200, "OK", json.dumps({"ok": True}))
    text = "Pod crowdsec-agent_k8vkt crashed"

    with caplog.at_level(logging.WARNING), patch(
        "robusta.core.sinks.telegram.telegram_client.requests.post",
        side_effect=[parse_error_response, ok_response],
    ) as mock_post:
        telegram_client.send_message(text, disable_links_preview=False)

    assert mock_post.call_count == 2
    first_call, second_call = mock_post.call_args_list

    assert first_call.kwargs["timeout"] == telegram_client_module.TELEGRAM_REQUEST_TIMEOUT
    assert first_call.kwargs["json"] == {
        "chat_id": 123456,
        "message_thread_id": 7,
        "disable_web_page_preview": False,
        "parse_mode": "Markdown",
        "text": text,
    }

    assert second_call.kwargs["timeout"] == telegram_client_module.TELEGRAM_REQUEST_TIMEOUT
    assert second_call.kwargs["json"] == {
        "chat_id": 123456,
        "message_thread_id": 7,
        "disable_web_page_preview": False,
        "text": text,
    }
    assert "parse_mode" not in second_call.kwargs["json"]

    assert [r.levelno for r in caplog.records] == [logging.WARNING]
    assert "Retrying without parse_mode" in caplog.records[0].message


def test_send_message_retries_on_plain_text_entity_parse_error_and_logs_if_retry_fails(
    telegram_client: TelegramClient, caplog: pytest.LogCaptureFixture
):
    """Match plain-text case-insensitive entity parse errors and log error when fallback also fails."""
    parse_error_response = _make_response(400, "Bad Request", "Bad Request: Can't Parse Entities in message")
    retry_failure_response = _make_response(500, "Internal Server Error", "upstream failure")

    with caplog.at_level(logging.WARNING), patch(
        "robusta.core.sinks.telegram.telegram_client.requests.post",
        side_effect=[parse_error_response, retry_failure_response],
    ) as mock_post:
        telegram_client.send_message("broken_markdown_*text")

    assert mock_post.call_count == 2
    assert "parse_mode" not in mock_post.call_args_list[1].kwargs["json"]
    assert [r.levelno for r in caplog.records] == [logging.WARNING, logging.ERROR]
    assert "upstream failure" in caplog.records[1].message


@pytest.mark.parametrize(
    "status_code,reason,body",
    [
        (
            400,
            "Bad Request",
            json.dumps({"ok": False, "error_code": 400, "description": "Bad Request: chat not found"}),
        ),
        (
            401,
            "Unauthorized",
            json.dumps({"ok": False, "error_code": 401, "description": "Unauthorized"}),
        ),
        (
            403,
            "Forbidden",
            json.dumps({"ok": False, "error_code": 403, "description": "Forbidden: bot was blocked by the user"}),
        ),
        (
            429,
            "Too Many Requests",
            json.dumps({"ok": False, "error_code": 429, "description": "Too Many Requests: retry after 30"}),
        ),
        (500, "Internal Server Error", "Internal Server Error"),
    ],
)
def test_send_message_does_not_retry_on_non_parse_errors(
    telegram_client: TelegramClient,
    caplog: pytest.LogCaptureFixture,
    status_code: int,
    reason: str,
    body: str,
):
    """Do not retry without parse_mode on rate limits, auth errors, invalid chat_id, or 5xx errors."""
    error_response = _make_response(status_code, reason, body)

    with caplog.at_level(logging.WARNING), patch(
        "robusta.core.sinks.telegram.telegram_client.requests.post", return_value=error_response
    ) as mock_post:
        telegram_client.send_message("normal message")

    mock_post.assert_called_once()
    assert mock_post.call_args.kwargs["timeout"] == telegram_client_module.TELEGRAM_REQUEST_TIMEOUT
    assert mock_post.call_args.kwargs["json"]["parse_mode"] == "Markdown"
    assert [r.levelno for r in caplog.records] == [logging.ERROR]
    assert "Failed to send telegram message:" in caplog.records[0].message


@pytest.mark.parametrize(
    "responses",
    [
        [requests.Timeout()],
        [_make_response(400, "Bad Request", "can't parse entities"), requests.ConnectionError()],
    ],
)
def test_send_message_returns_after_transport_error(telegram_client: TelegramClient, responses, caplog):
    """Allow the sink to continue with attachments without retrying a transport failure."""
    with patch.object(requests, "post", side_effect=responses) as mock_post:
        telegram_client.send_message("Pod foo_bar crashed")

    assert mock_post.call_count == len(responses)
    assert "Failed to send telegram message" in caplog.text
    assert type(responses[-1]).__name__ in caplog.text


def test_send_file_skips_failed_svg_conversion(telegram_client: TelegramClient):
    with patch.object(telegram_client_module, "convert_svg_to_png", return_value=None), patch.object(
        requests, "post"
    ) as mock_post:
        telegram_client.send_file("chart.svg", b"invalid")

    mock_post.assert_not_called()
