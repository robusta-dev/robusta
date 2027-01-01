import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from robusta.core.model.base_params import PrometheusParams
from robusta.integrations.prometheus import utils as prometheus_utils
from robusta.integrations.prometheus.utils import get_prometheus_connect


class LocalPrometheusServer:
    """Small in-process Prometheus stub; no Kubernetes cluster or real credentials."""

    def __init__(self, expected_path: str):
        self.expected_path = expected_path
        self.requests = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self._record()

            def do_POST(self):
                content_length = int(self.headers.get("Content-Length", "0"))
                self.rfile.read(content_length)
                self._record()

            def _record(self):
                parsed = urlsplit(self.path)
                owner.requests.append(
                    {
                        "method": self.command,
                        "path": parsed.path,
                        "query": parse_qs(parsed.query),
                        "headers": {key.lower(): value for key, value in self.headers.items()},
                    }
                )
                if parsed.path != owner.expected_path:
                    body = b"not found"
                    self.send_response(404)
                else:
                    body = json.dumps(
                        {"status": "success", "data": {"resultType": "vector", "result": []}}
                    ).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def port(self) -> int:
        return self.server.server_address[1]

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.server.shutdown()
        self.thread.join(timeout=5)
        self.server.server_close()


def test_prometheus_url_with_trailing_slash_queries_without_double_slash(monkeypatch, tmp_path):
    # Synthetic values only; this test never contacts a cluster or an external service.
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    # Requests would otherwise use a host netrc entry for 127.0.0.1 and replace the synthetic bearer auth.
    netrc_file = tmp_path / "netrc"
    netrc_file.write_text("")
    monkeypatch.setenv("NETRC", str(netrc_file))
    # Isolate provider selection from the host environment; these constants are read at import time.
    monkeypatch.setattr(prometheus_utils, "CORALOGIX_PROMETHEUS_TOKEN", None)
    monkeypatch.setattr(prometheus_utils, "AWS_REGION", None)
    monkeypatch.setattr(prometheus_utils, "VICTORIA_METRICS_CONFIGURED", False)
    monkeypatch.delenv("AZURE_USE_MANAGED_ID", raising=False)
    monkeypatch.delenv("AZURE_CLIENT_SECRET", raising=False)
    with LocalPrometheusServer(expected_path="/prometheus/api/v1/query") as server:
        params = PrometheusParams(
            **{
                "prometheus_url": f"http://127.0.0.1:{server.port}/prometheus/",
                "prometheus_url_query_string": "tenant=synthetic-a20-tenant",
                "prometheus_auth": "Bearer synthetic-a20-not-a-real-token",
                "prometheus_additional_headers": {
                    "X-Synthetic-Header": "synthetic-a20-header-value"
                },
            }
        )

        prom = get_prometheus_connect(params)
        prom.check_prometheus_connection(params={})
        result = prom.safe_custom_query("up", params={})

        assert result == {"resultType": "vector", "result": []}
        assert [request["path"] for request in server.requests] == [
            "/prometheus/api/v1/query",
            "/prometheus/api/v1/query",
        ]
        for request in server.requests:
            assert request["query"] == {"tenant": ["synthetic-a20-tenant"]}
            assert request["headers"].get("authorization") == "Bearer synthetic-a20-not-a-real-token"
            assert request["headers"].get("x-synthetic-header") == "synthetic-a20-header-value"