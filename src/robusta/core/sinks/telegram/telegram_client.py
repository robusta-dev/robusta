import logging
import os
from typing import Union

import requests

from robusta.core.reporting.utils import PNG_SUFFIX, SVG_SUFFIX, convert_svg_to_png, is_image

TELEGRAM_BASE_URL = os.environ.get("TELEGRAM_BASE_URL", "https://api.telegram.org")
TELEGRAM_REQUEST_TIMEOUT = 30

logger = logging.getLogger(__name__)


class TelegramClient:
    def __init__(self, chat_id: Union[int, str], thread_id: int, bot_token: str):
        self.chat_id = int(chat_id)
        self.thread_id = thread_id
        self.bot_token = bot_token

    @staticmethod
    def _is_markdown_parse_error(response: requests.Response) -> bool:
        """Return True when Telegram rejects a message due to Markdown entity parsing errors."""
        if response.status_code != 400:
            return False
        try:
            payload = response.json()
        except ValueError:
            payload = None
        if (
            isinstance(payload, dict)
            and isinstance(payload.get("description"), str)
            and "can't parse entities" in payload["description"].lower()
        ):
            return True
        return isinstance(response.text, str) and "can't parse entities" in response.text.lower()

    def send_message(self, message: str, disable_links_preview: bool = True):
        """Send a Telegram message as Markdown, falling back to plain text on entity parse errors."""
        url = f"{TELEGRAM_BASE_URL}/bot{self.bot_token}/sendMessage"
        message_json = {
            "chat_id": self.chat_id,
            "message_thread_id": self.thread_id,
            "disable_web_page_preview": disable_links_preview,
            "parse_mode": "Markdown",
            "text": message,
        }
        try:
            response = requests.post(url, json=message_json, timeout=TELEGRAM_REQUEST_TIMEOUT)
            if self._is_markdown_parse_error(response):
                logger.warning(
                    f"Failed to send telegram message with Markdown parse_mode: chat_id - {self.chat_id} "
                    f"reason - {response.reason} {response.text}. Retrying without parse_mode."
                )
                # Retry without parse_mode to handle messages with unescaped Markdown characters
                retry_message_json = {k: v for k, v in message_json.items() if k != "parse_mode"}
                response = requests.post(url, json=retry_message_json, timeout=TELEGRAM_REQUEST_TIMEOUT)
        except requests.RequestException as exc:
            logger.error("Failed to send telegram message: chat_id - %s reason - %s", self.chat_id, type(exc).__name__)
            return

        if response.status_code != 200:
            logger.error(
                f"Failed to send telegram message: chat_id - {self.chat_id} "
                f"reason - {response.reason} {response.text}"
            )

    def send_file(self, file_name: str, contents: bytes):
        file_type = "Photo" if is_image(file_name) else "Document"
        url = f"{TELEGRAM_BASE_URL}/bot{self.bot_token}/send{file_type}?chat_id={self.chat_id}"
        if file_name.endswith(SVG_SUFFIX):
            png = convert_svg_to_png(contents)
            if png is None:
                return
            contents = png
            file_name = file_name.replace(SVG_SUFFIX, PNG_SUFFIX)

        files = {file_type.lower(): (file_name, contents)}
        response = requests.post(url, files=files)

        if response.status_code != 200:
            logging.error(
                f"Failed to send telegram file: chat_id - {self.chat_id} reason - {response.reason} {response.text}"
            )
