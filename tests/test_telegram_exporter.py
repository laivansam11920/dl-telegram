from pathlib import Path

import pytest

from dl_bot.plugins.exporters.telegram import TelegramExporter


@pytest.mark.unit
def test_send_message_posts_expected_payload_and_timeout(
    fake_session_cls, fake_response_cls
):
    session = fake_session_cls(responses=[fake_response_cls()])
    exporter = TelegramExporter("TEST_TOKEN", "-100123", timeout=9)
    exporter.session = session

    exporter.send_message("hello")

    assert session.calls == [
        {
            "method": "POST",
            "url": "https://api.telegram.org/botTEST_TOKEN/sendMessage",
            "json": {"chat_id": "-100123", "text": "hello"},
            "timeout": 9,
        }
    ]


@pytest.mark.unit
def test_send_document_posts_file_and_optional_caption(
    tmp_path, fake_session_cls, fake_response_cls
):
    document = tmp_path / "result.pdf"
    document.write_bytes(b"pdf-data")
    session = fake_session_cls(responses=[fake_response_cls()])
    exporter = TelegramExporter("TOKEN", "123")
    exporter.session = session

    exporter.send_document(document, caption="Generated PDF")

    call = session.calls[0]
    assert call["url"] == "https://api.telegram.org/botTOKEN/sendDocument"
    assert call["data"] == {"chat_id": "123", "caption": "Generated PDF"}
    assert call["files"]["document"][0] == "result.pdf"
    assert call["files"]["document"][1].closed is True


@pytest.mark.unit
def test_send_document_omits_caption_when_not_provided(
    tmp_path, fake_session_cls, fake_response_cls
):
    document = tmp_path / "result.pdf"
    document.write_bytes(b"pdf")
    session = fake_session_cls(responses=[fake_response_cls()])
    exporter = TelegramExporter("TOKEN", "123")
    exporter.session = session
    exporter.send_document(document)
    assert session.calls[0]["data"] == {"chat_id": "123"}


@pytest.mark.unit
def test_send_document_raises_for_missing_local_file(tmp_path, fake_session_cls):
    session = fake_session_cls()
    exporter = TelegramExporter("TOKEN", "123")
    exporter.session = session
    with pytest.raises(FileNotFoundError):
        exporter.send_document(tmp_path / "absent.pdf")
    assert session.calls == []


@pytest.mark.unit
def test_telegram_exporter_propagates_api_errors(fake_session_cls, fake_response_cls):
    session = fake_session_cls(responses=[fake_response_cls(status_code=400)])
    exporter = TelegramExporter("TOKEN", "123")
    exporter.session = session
    with pytest.raises(Exception):
        exporter.send_message("hello")


@pytest.mark.unit
def test_close_closes_session(fake_session_cls):
    session = fake_session_cls()
    exporter = TelegramExporter("TOKEN", "123")
    exporter.session = session
    exporter.close()
    assert session.closed is True
