from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

from dl_bot.contracts.schemas import InboundMessage
from dl_bot.triggers.telegram_poll import TelegramPoller, extract_url


@pytest.mark.unit
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://example.test/page", "https://example.test/page"),
        ("  https://example.test/page  ", "https://example.test/page"),
        ("http://example.test/page", "http://example.test/page"),
        ("/get https://example.test/page", "https://example.test/page"),
        ("  /get   https://example.test/page  ", "https://example.test/page"),
        ("/get", None),
        ("/get ", None),
        ("hello", None),
        ("ftp://example.test/file", None),
        ("www.example.test", None),
    ],
)
def test_extract_url_accepts_only_supported_message_shapes(text, expected):
    assert extract_url(text) == expected


@pytest.mark.unit
def test_poller_builds_telegram_api_base_url_and_normalizes_chat_id(tmp_path):
    poller = TelegramPoller("TOKEN", -10022, offset_file=tmp_path / "offset")
    assert poller.base_url == "https://api.telegram.org/botTOKEN"
    assert poller.allowed_chat_id == "-10022"
    poller.close()


@pytest.mark.unit
def test_load_offset_reads_valid_integer(tmp_path):
    offset_file = tmp_path / "offset"
    offset_file.write_text("123\n", encoding="utf-8")
    poller = TelegramPoller("TOKEN", "123", offset_file=offset_file)
    assert poller.offset == 123
    poller.close()


@pytest.mark.unit
@pytest.mark.parametrize("content", ["", "abc", "-1", "12.5", "  "])
def test_load_offset_ignores_invalid_offset_content(tmp_path, content):
    offset_file = tmp_path / "offset"
    offset_file.write_text(content, encoding="utf-8")
    poller = TelegramPoller("TOKEN", "123", offset_file=offset_file)
    assert poller.offset is None
    poller.close()


@pytest.mark.unit
def test_save_offset_creates_parent_directory(tmp_path):
    offset_file = tmp_path / "runs" / "telegram" / "offset"
    poller = TelegramPoller("TOKEN", "123", offset_file=offset_file)
    poller.offset = 88
    poller._save_offset()
    assert offset_file.read_text(encoding="utf-8") == "88"
    poller.close()


@pytest.mark.unit
def test_poll_messages_applies_offset_and_filters_chat_and_empty_text(
    fake_session_cls, fake_response_cls, tmp_path
):
    payload = {
        "result": [
            {
                "update_id": 10,
                "message": {"chat": {"id": 123}, "text": "https://allowed.test"},
            },
            {
                "update_id": 11,
                "message": {"chat": {"id": 999}, "text": "https://other.test"},
            },
            {"update_id": 12, "message": {"chat": {"id": 123}, "text": "   "}},
            {
                "update_id": 13,
                "message": {"chat": {"id": 123}, "text": "/get https://allowed.test/2"},
            },
        ]
    }
    poller = TelegramPoller("TOKEN", "123", offset_file=tmp_path / "offset")
    session = fake_session_cls(responses=[fake_response_cls(payload=payload)])
    poller.session = session

    messages = poller.poll_messages(poll_timeout=17)

    assert messages == [
        InboundMessage(update_id=10, chat_id="123", text="https://allowed.test"),
        InboundMessage(update_id=13, chat_id="123", text="/get https://allowed.test/2"),
    ]
    assert session.calls[0]["url"].endswith("/getUpdates")
    assert session.calls[0]["params"] == {"timeout": 17}
    assert session.calls[0]["timeout"] == poller.timeout + 17
    assert poller.offset == 14
    assert (tmp_path / "offset").read_text(encoding="utf-8") == "14"


@pytest.mark.unit
def test_poll_messages_sends_saved_offset_to_telegram(
    fake_session_cls, fake_response_cls, tmp_path
):
    offset_file = tmp_path / "offset"
    offset_file.write_text("50", encoding="utf-8")
    poller = TelegramPoller("TOKEN", "123", offset_file=offset_file)
    poller.session = fake_session_cls(
        responses=[fake_response_cls(payload={"result": []})]
    )
    assert poller.poll_messages() == []
    assert poller.session.calls[0]["params"] == {"timeout": 25, "offset": 50}


@pytest.mark.unit
def test_poll_messages_saves_offset_for_updates_even_when_chat_is_not_allowed(
    fake_session_cls, fake_response_cls, tmp_path
):
    poller = TelegramPoller("TOKEN", "123", offset_file=tmp_path / "offset")
    poller.session = fake_session_cls(
        responses=[
            fake_response_cls(
                payload={
                    "result": [
                        {
                            "update_id": 7,
                            "message": {"chat": {"id": 999}, "text": "ignored"},
                        }
                    ]
                }
            )
        ]
    )
    assert poller.poll_messages() == []
    assert poller.offset == 8
    assert (tmp_path / "offset").read_text(encoding="utf-8") == "8"


@pytest.mark.unit
def test_poll_messages_propagates_telegram_http_error(
    fake_session_cls, fake_response_cls
):
    poller = TelegramPoller("TOKEN", "123")
    poller.session = fake_session_cls(responses=[fake_response_cls(status_code=401)])
    with pytest.raises(requests.HTTPError):
        poller.poll_messages()
    poller.close()


@pytest.mark.integration
def test_run_forever_handles_valid_url_sends_pdf_and_cleans_update_directory(
    monkeypatch, tmp_path
):
    import dl_bot.triggers.telegram_poll as module

    poller = TelegramPoller("TOKEN", "123")
    messages = [InboundMessage(77, "123", "https://example.test/page")]
    calls = []
    poll_count = 0

    def next_poll(**_kwargs):
        nonlocal poll_count
        poll_count += 1
        if poll_count == 1:
            return messages
        raise KeyboardInterrupt

    poller.poll_messages = next_poll
    exporter = SimpleNamespace(
        send_message=lambda text: calls.append(("message", text)),
        send_document=lambda path: calls.append(("document", path)),
    )
    handle = lambda url, run_id: (
        calls.append(("handle", url, run_id)) or tmp_path / "x.pdf"
    )
    removed = []
    monkeypatch.setattr(
        module.shutil,
        "rmtree",
        lambda path, ignore_errors=False: removed.append((str(path), ignore_errors)),
    )

    with pytest.raises(KeyboardInterrupt):
        poller.run_forever(exporter=exporter, handle_url=handle)

    assert calls == [
        ("message", "Đang xử lý: https://example.test/page"),
        ("handle", "https://example.test/page", 77),
        ("document", tmp_path / "x.pdf"),
    ]
    assert removed == [(str(Path("runs") / "77"), True)]
    poller.close()


@pytest.mark.integration
def test_run_forever_sends_help_for_message_without_url(monkeypatch):
    poller = TelegramPoller("TOKEN", "123")
    count = 0
    sent = []

    def next_poll(**_kwargs):
        nonlocal count
        count += 1
        if count == 1:
            return [InboundMessage(2, "123", "please download")]
        raise KeyboardInterrupt

    poller.poll_messages = next_poll
    exporter = SimpleNamespace(send_message=sent.append, send_document=lambda *_: None)
    with pytest.raises(KeyboardInterrupt):
        poller.run_forever(exporter=exporter, handle_url=lambda *_: Path("unused.pdf"))
    assert sent == ["Gửi link http(s) hoặc /get <url> để tải."]
    poller.close()


@pytest.mark.integration
def test_run_forever_reports_processing_error_and_still_cleans_directory(monkeypatch):
    import dl_bot.triggers.telegram_poll as module

    poller = TelegramPoller("TOKEN", "123")
    count = 0
    sent = []

    def next_poll(**_kwargs):
        nonlocal count
        count += 1
        if count == 1:
            return [InboundMessage(3, "123", "https://example.test")]
        raise KeyboardInterrupt

    poller.poll_messages = next_poll
    exporter = SimpleNamespace(send_message=sent.append, send_document=lambda *_: None)
    removed = []
    monkeypatch.setattr(
        module.shutil,
        "rmtree",
        lambda path, ignore_errors=False: removed.append(str(path)),
    )

    def fail_handler(*_args):
        raise RuntimeError("scrape failed")

    with pytest.raises(KeyboardInterrupt):
        poller.run_forever(exporter=exporter, handle_url=fail_handler)
    assert sent[0] == "Đang xử lý: https://example.test"
    assert "scrape failed" in sent[1]
    assert removed == [str(Path("runs") / "3")]
    poller.close()


@pytest.mark.integration
def test_run_forever_waits_three_seconds_after_request_error(monkeypatch):
    import dl_bot.triggers.telegram_poll as module

    poller = TelegramPoller("TOKEN", "123")
    count = 0
    sleeps = []

    def next_poll(**_kwargs):
        nonlocal count
        count += 1
        if count == 1:
            raise requests.ConnectionError("temporary failure")
        raise KeyboardInterrupt

    poller.poll_messages = next_poll
    monkeypatch.setattr(module.time, "sleep", sleeps.append)
    with pytest.raises(KeyboardInterrupt):
        poller.run_forever(
            exporter=SimpleNamespace(
                send_message=lambda *_: None, send_document=lambda *_: None
            ),
            handle_url=lambda *_: Path("x"),
        )
    assert sleeps == [3]
    poller.close()
