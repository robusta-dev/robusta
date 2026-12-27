from types import SimpleNamespace

from robusta.core.playbooks.prometheus_enrichment_utils import get_node_internal_ip


def test_get_node_internal_ip_returns_none_when_node_has_no_internal_ip():
    node = SimpleNamespace(
        status=SimpleNamespace(
            addresses=[SimpleNamespace(type="Hostname", address="worker-1")]
        )
    )

    assert get_node_internal_ip(node) is None


def test_get_node_internal_ip_returns_internal_ip():
    node = SimpleNamespace(
        status=SimpleNamespace(
            addresses=[
                SimpleNamespace(type="Hostname", address="worker-1"),
                SimpleNamespace(type="InternalIP", address="10.0.0.5"),
            ]
        )
    )

    assert get_node_internal_ip(node) == "10.0.0.5"
