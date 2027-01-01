from pathlib import Path
import pytest

from dl_bot.configs import Configs
from dl_bot.cli import dl_telegram as bot_entry


@pytest.mark.unit
def test_bot_entry_rejects_missing_token_or_chat_id(monkeypatch):
    monkeypatch.setattr(Configs, "TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setattr(Configs, "TELEGRAM_CHAT_ID", "123")
    with pytest.raises(
        ValueError, match="Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID"
    ):
        bot_entry.dl_telegram()


@pytest.mark.integration
def test_bot_entry_starts_poller_and_closes_poller_and_exporter(monkeypatch):
    monkeypatch.setattr(Configs, "TELEGRAM_BOT_TOKEN", "TOKEN")
    monkeypatch.setattr(Configs, "TELEGRAM_CHAT_ID", "-1001")
    calls = []

    class FakePoller:
        def __init__(self, **kwargs):
            calls.append(("poller-init", kwargs))

        def run_forever(self, **kwargs):
            calls.append(("run", kwargs))

        def close(self):
            calls.append(("poller-close",))

    class FakeExporter:
        def __init__(self, **kwargs):
            calls.append(("exporter-init", kwargs))

        def close(self):
            calls.append(("exporter-close",))

    monkeypatch.setattr(bot_entry, "TelegramPoller", FakePoller)
    monkeypatch.setattr(bot_entry, "TelegramExporter", FakeExporter)
    bot_entry.dl_telegram()

    assert calls[0][0] == "poller-init"
    assert calls[0][1]["bot_token"] == "TOKEN"
    assert calls[0][1]["allowed_chat_id"] == "-1001"
    assert calls[0][1]["offset_file"] == Path("runs") / ".telegram_offset"
    assert calls[1][0] == "exporter-init"
    assert calls[2][0] == "run"
    assert calls[3:] == [("poller-close",), ("exporter-close",)]


@pytest.mark.integration
def test_bot_entry_closes_resources_even_when_polling_raises(monkeypatch):
    monkeypatch.setattr(Configs, "TELEGRAM_BOT_TOKEN", "TOKEN")
    monkeypatch.setattr(Configs, "TELEGRAM_CHAT_ID", "-1001")
    closed = []

    class FakePoller:
        def __init__(self, **_kwargs):
            pass

        def run_forever(self, **_kwargs):
            raise RuntimeError("poller failed")

        def close(self):
            closed.append("poller")

    class FakeExporter:
        def __init__(self, **_kwargs):
            pass

        def close(self):
            closed.append("exporter")

    monkeypatch.setattr(bot_entry, "TelegramPoller", FakePoller)
    monkeypatch.setattr(bot_entry, "TelegramExporter", FakeExporter)
    with pytest.raises(RuntimeError, match="poller failed"):
        bot_entry.dl_telegram()
    assert closed == ["poller", "exporter"]
