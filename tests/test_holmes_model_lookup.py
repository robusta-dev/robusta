from unittest.mock import MagicMock, patch

from robusta.core.sinks.robusta.robusta_sink import RobustaSink

HOLMES_URL = "http://holmes"


def _sink() -> MagicMock:
    sink = MagicMock()
    sink.get_global_config.return_value = {"holmes_url": HOLMES_URL}
    sink._RobustaSink__holmes_requires_credentials = False
    return sink


def _response(status_code: int, model_name: str = "") -> MagicMock:
    response = MagicMock(status_code=status_code)
    response.json.return_value = {"model_name": model_name}
    if status_code >= 400:
        response.raise_for_status.side_effect = Exception(status_code)
    return response


@patch("robusta.core.sinks.robusta.robusta_sink.requests.get")
def test_model_name_is_returned(mock_get):
    mock_get.return_value = _response(200, "my-model")
    assert RobustaSink.get_holmes_model(_sink()) == "my-model"


@patch("robusta.core.sinks.robusta.robusta_sink.requests.get")
def test_lookup_is_skipped_after_a_401(mock_get):
    mock_get.return_value = _response(401)
    sink = _sink()
    assert RobustaSink.get_holmes_model(sink) is None
    assert RobustaSink.get_holmes_model(sink) is None
    assert mock_get.call_count == 1


@patch("robusta.core.sinks.robusta.robusta_sink.requests.get")
def test_lookup_continues_after_other_errors(mock_get):
    mock_get.return_value = _response(503)
    sink = _sink()
    assert RobustaSink.get_holmes_model(sink) is None
    assert RobustaSink.get_holmes_model(sink) is None
    assert mock_get.call_count == 2
