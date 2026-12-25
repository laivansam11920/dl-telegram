from pathlib import Path
import requests
from typing import Optional

from dl_bot.utils.app.logger import console


class TelegramExporter:
    def __init__(self, bot_token: str, chat_id: str, timeout: float = 30.0) -> None:
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        self.chat_id = chat_id
        self.timeout = timeout
        self.session = requests.Session()

    def send_message(self, text: str) -> None:
        resp = self.session.post(
            f"{self.base_url}/sendMessage",
            json={"chat_id": self.chat_id, "text": text},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        console.info(f"Sent message to {self.chat_id}")

    def send_document(self, file_path: Path, caption: Optional[str] = None) -> None:
        payload = {"chat_id": self.chat_id}
        if caption:
            payload["caption"] = caption

        with file_path.open("rb") as f:
            resp = self.session.post(
                f"{self.base_url}/sendDocument",
                data=payload,
                files={"document": (file_path.name, f)},
                timeout=self.timeout,
            )
        resp.raise_for_status()
        console.info(f"Sent document to {self.chat_id}")

    def close(self) -> None:
        console.warning(f"Closing {self.chat_id}")
        self.session.close()
