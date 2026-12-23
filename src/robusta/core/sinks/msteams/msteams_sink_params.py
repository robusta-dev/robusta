import logging
from typing import Optional

from pydantic.v1 import root_validator

from robusta.core.sinks.sink_base_params import SinkBaseParams
from robusta.core.sinks.sink_config import SinkConfigBase


class MsTeamsSinkParams(SinkBaseParams):
    webhook_url: str
    send_files: Optional[bool] = None  # Auto-detect: False for Power Automate, True for legacy

    @classmethod
    def _get_sink_type(cls):
        return "msteams"

    @root_validator(pre=True)
    def warn_on_webhook_override(cls, values: dict):
        if values.get("webhook_override"):
            logging.warning(
                f"ms_teams_sink {values.get('name')}: webhook_override is no longer supported and is ignored. "
                "Alerts are sent to webhook_url. To send alerts to several channels, define one sink per channel."
            )
        return values


class MsTeamsSinkConfigWrapper(SinkConfigBase):
    ms_teams_sink: MsTeamsSinkParams

    def get_params(self) -> SinkBaseParams:
        return self.ms_teams_sink
