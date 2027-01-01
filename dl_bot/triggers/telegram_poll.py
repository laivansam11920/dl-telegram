from collections.abc import Callable
from typing import Optional
from pathlib import Path
import time
import requests
import shutil
import re

from dl_bot.plugins.exporters.telegram import TelegramExporter
from dl_bot.contracts.schemas import InboundMessage
from dl_bot.utils.app.logger import console


def extract_url(text: str) -> Optional[str]:
    text = text.strip()
    if text.startswith("/get "):
        return text.removeprefix("/get ").strip() or None
    if text.startswith(("http://", "https://")):
        return text
    return None


class TelegramPoller:
    def __init__(
        self,
        bot_token: str,
        allowed_chat_id: str | int,
        offset_file: Optional[Path] = None,
        timeout: float = 30.0,
    ) -> None:

        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        self.allowed_chat_id = str(allowed_chat_id)
        self.offset_file = offset_file
        self.timeout = timeout
        self.session = requests.Session()
        self.offset: Optional[int] = self._load_offset()

    def _load_offset(self) -> Optional[int]:
        if self.offset_file and self.offset_file.exists():
            raw = self.offset_file.read_text(encoding="utf-8").strip()
            if raw.isdigit():
                return int(raw)
        return None

    def _save_offset(self) -> None:
        if self.offset_file and self.offset is not None:
            self.offset_file.parent.mkdir(parents=True, exist_ok=True)
            self.offset_file.write_text(str(self.offset), encoding="utf-8")

    def poll_messages(self, poll_timeout: int = 25) -> list[InboundMessage]:
        params: dict[str, int] = {"timeout": poll_timeout}
        if self.offset is not None:
            params["offset"] = self.offset

        resp = self.session.get(
            f"{self.base_url}/getUpdates",
            params=params,
            timeout=self.timeout + poll_timeout,
        )
        resp.raise_for_status()

        messages: list[InboundMessage] = []
        for upd in resp.json().get("result", []):
            update_id = int(upd["update_id"])
            self.offset = update_id + 1
            self._save_offset()

            msg = upd.get("message") or {}
            chat_id = str((msg.get("chat") or {}).get("id", ""))
            text = (msg.get("text") or "").strip()
            if not text or chat_id != self.allowed_chat_id:
                continue

            messages.append(
                InboundMessage(update_id=update_id, chat_id=chat_id, text=text)
            )
        return messages

    def run_forever(
        self,
        exporter: TelegramExporter,
        handle_url: Callable[[str, int], Path],
        poll_timeout: int = 25,
    ) -> None:
        while True:
            try:
                for msg in self.poll_messages(poll_timeout=poll_timeout):

                    url = extract_url(msg.text)

                    if not url:
                        exporter.send_message(
                            "Gửi link http(s) hoặc /get <url> để tải.",
                        )
                        continue

                    exporter.send_message(f"In process: {url}")
                    try:

                        pdf_path = handle_url(url, msg.update_id)
                        exporter.send_document(pdf_path)
                        console.info("Successfully sent pdf")

                    except Exception as exc:
                        from dl_bot.configs import Configs

                        raw = str(exc)
                        token = (Configs.TELEGRAM_BOT_TOKEN or "").strip()
                        chat_id = str(Configs.TELEGRAM_CHAT_ID or "").strip()

                        safe_mes = re.sub(
                            r"(https?://api\.telegram\.org/bot)[^/\s:]+",
                            r"\1<REDACTED>",
                            raw,
                        )

                        if token:
                            safe_mes = safe_mes.replace(token, "<REDACTED>")
                        if chat_id:
                            safe_mes = safe_mes.replace(chat_id, "<CHAT_ID>")

                        exporter.send_message(f"Error: {safe_mes}")
                        console.error(f"[poll-warn] {safe_mes}")

                    finally:
                        clean_path: Path = Path("runs") / str(msg.update_id)

                        console.info(f"Cleaning up {str(clean_path)}")
                        shutil.rmtree(clean_path, ignore_errors=True)

            except requests.RequestException as exc:
                console.error(f"[poll-warn] {exc}")
                time.sleep(3)

    def close(self) -> None:
        self.session.close()
