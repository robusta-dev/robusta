from types import SimpleNamespace

import pytest

from robusta.core.playbooks.prometheus_enrichment_utils import get_node_internal_ip


@pytest.mark.parametrize(
    "status",
    [
        None,
        SimpleNamespace(addresses=None),
        SimpleNamespace(addresses=[]),
        SimpleNamespace(addresses=[SimpleNamespace(type="Hostname", address="worker-1")]),
    ],
)
def test_get_node_internal_ip_returns_none_when_internal_ip_is_unavailable(status):
    node = SimpleNamespace(status=status)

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
