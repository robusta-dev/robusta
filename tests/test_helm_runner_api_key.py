import base64
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional

import pytest
import yaml

CHART_PATH = Path(__file__).parent.parent / "helm" / "robusta"
SECRET_NAME = "robusta-runner-api-auth"
KEY_FROM_SECRET = {"secretKeyRef": {"name": SECRET_NAME, "key": "apiKey"}}

pytestmark = pytest.mark.skipif(shutil.which("helm") is None, reason="helm binary not available")


def render_chart(extra_args: Optional[List[str]] = None) -> List[dict]:
    cmd = [
        "helm",
        "template",
        "robusta",
        str(CHART_PATH),
        "--set",
        "clusterName=test",
        "--set",
        "sinksConfig[0].robusta_sink.name=robusta_ui_sink",
        "--set",
        "enablePlatformPlaybooks=true",
        "--set",
        "enablePrometheusStack=true",
    ] + (extra_args or [])
    return [doc for doc in yaml.safe_load_all(subprocess.check_output(cmd, text=True)) if doc]


def container_env(docs: List[dict], kind: str, name: str) -> dict:
    doc = next(doc for doc in docs if doc["kind"] == kind and doc["metadata"]["name"] == name)
    pod_spec = doc["spec"]["jobTemplate"]["spec"]["template"]["spec"] if kind == "CronJob" else doc["spec"]["template"]["spec"]
    return {env["name"]: env for env in pod_spec["containers"][0]["env"]}


@pytest.mark.parametrize(
    "kind,name", [("Deployment", "robusta-runner"), ("Deployment", "robusta-forwarder"), ("CronJob", "robusta-krr")]
)
def test_senders_and_runner_read_the_same_key(kind, name):
    assert container_env(render_chart(), kind, name)["RUNNER_API_KEY"]["valueFrom"] == KEY_FROM_SECRET


def test_forwarder_sends_the_key():
    config_map = next(doc for doc in render_chart() if doc["metadata"]["name"] == "robusta-kubewatch-config")
    forwarder_config = yaml.safe_load(config_map["data"][".kubewatch.yaml"])
    assert forwarder_config["handler"]["cloudevent"]["headers"] == {"X-API-Key": "{{ env.RUNNER_API_KEY }}"}


def test_bundled_alertmanager_sends_the_key():
    docs = render_chart()
    alertmanager = next(doc for doc in docs if doc["kind"] == "Alertmanager")
    config_secret = next(
        doc for doc in docs if doc["kind"] == "Secret" and doc["metadata"]["name"].startswith("alertmanager-")
    )
    config = yaml.safe_load(base64.b64decode(config_secret["data"]["alertmanager.yaml"]))
    webhook = config["receivers"][1]["webhook_configs"][0]
    assert alertmanager["spec"]["secrets"] == [SECRET_NAME]
    assert webhook["http_config"]["authorization"]["credentials_file"] == f"/etc/alertmanager/secrets/{SECRET_NAME}/apiKey"


def test_api_key_from_values():
    docs = render_chart(["--set", "runner.apiAuth.apiKey=my-key"])
    secret = next(doc for doc in docs if doc["kind"] == "Secret" and doc["metadata"]["name"] == SECRET_NAME)
    assert base64.b64decode(secret["data"]["apiKey"]).decode() == "my-key"


def test_existing_secret():
    docs = render_chart(["--set", "runner.apiAuth.existingSecret=my-secret"])
    env = container_env(docs, "Deployment", "robusta-runner")
    assert env["RUNNER_API_KEY"]["valueFrom"]["secretKeyRef"]["name"] == "my-secret"
    assert not [doc for doc in docs if doc["kind"] == "Secret" and doc["metadata"]["name"] == SECRET_NAME]


def test_api_key_turned_off():
    env = container_env(render_chart(["--set", "runner.apiAuth.enabled=false"]), "Deployment", "robusta-runner")
    assert env["RUNNER_API_AUTH_ENABLED"]["value"] == "false"
    assert "RUNNER_API_KEY" not in env


def test_values_reused_from_an_older_chart():
    env = container_env(render_chart(["--set", "runner.apiAuth=null"]), "Deployment", "robusta-runner")
    assert env["RUNNER_API_KEY"]["valueFrom"] == KEY_FROM_SECRET
