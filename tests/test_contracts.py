from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from dl_bot.contracts.schemas import CollectorOptions, ExportResult, InboundMessage


@pytest.mark.unit
def test_collector_options_defaults_are_stable():
    options = CollectorOptions()
    assert options.container_selector == "body"
    assert options.include_network_tail is False
    assert options.goto_timeout_ms == 30_000
    assert options.headless is True


@pytest.mark.unit
def test_collector_options_are_immutable():
    options = CollectorOptions()
    with pytest.raises(FrozenInstanceError):
        options.headless = False


@pytest.mark.unit
def test_export_result_represents_success_and_failure():
    saved_path = Path("runs/image.webp")
    success = ExportResult(url="https://example.test/a.webp", path=saved_path, ok=True)
    failure = ExportResult(
        url="https://example.test/b.webp",
        path=None,
        ok=False,
        status_code=403,
        error="Forbidden",
    )
    assert success.path == saved_path and success.ok is True
    assert failure.path is None
    assert failure.status_code == 403
    assert failure.error == "Forbidden"


@pytest.mark.unit
def test_inbound_message_keeps_telegram_update_fields():
    message = InboundMessage(
        update_id=123, chat_id="-10001", text="https://example.test"
    )
    assert (message.update_id, message.chat_id, message.text) == (
        123,
        "-10001",
        "https://example.test",
    )
