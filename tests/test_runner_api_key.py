from unittest.mock import MagicMock

import pytest

from robusta.runner.web import Web, app

API_KEY = "test-key"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("robusta.runner.web.RUNNER_API_KEY", API_KEY)
    Web.event_handler = MagicMock()
    Web.loader = MagicMock()
    return app.test_client()


@pytest.mark.parametrize("headers", [{"X-API-Key": API_KEY}, {"Authorization": f"bearer {API_KEY}"}])
def test_request_with_api_key(client, headers):
    assert client.post("/api/playbooks/reload", headers=headers).status_code == 200


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "other"}, {"Authorization": "Bearer é"}])
@pytest.mark.parametrize("path", ["/api/handle", "/api/trigger", "/api/playbooks/reload"])
def test_request_without_api_key(client, path, headers):
    response = client.post(path, headers=headers, json={})
    assert response.status_code == 401
    assert response.get_json() == {"detail": "Invalid or missing API key"}


def test_request_when_api_key_is_not_configured(client, monkeypatch):
    monkeypatch.setattr("robusta.runner.web.RUNNER_API_KEY", "")
    assert client.post("/api/playbooks/reload", headers={"X-API-Key": ""}).status_code == 401


def test_request_when_api_key_is_turned_off(client, monkeypatch):
    monkeypatch.setattr("robusta.runner.web.RUNNER_API_AUTH_ENABLED", False)
    assert client.post("/api/playbooks/reload").status_code == 200


def test_alerts_without_api_key_are_logged(client, caplog):
    assert client.post("/api/alerts", json={"alerts": []}).status_code != 401
    assert "Request without the API key" in caplog.text


def test_healthz_without_api_key(client):
    assert client.get("/healthz").status_code == 200
