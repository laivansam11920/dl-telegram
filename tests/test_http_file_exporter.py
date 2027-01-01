from pathlib import Path

import requests
import pytest

from dl_bot.plugins.exporters.http_file import HttpFileExporter


@pytest.mark.unit
def test_download_writes_binary_content_and_creates_parent_directories(
    tmp_path, fake_session_cls, fake_response_cls
):
    session = fake_session_cls(responses=[fake_response_cls(content=b"image-bytes")])
    destination = tmp_path / "nested" / "downloads" / "photo.webp"
    exporter = HttpFileExporter(timeout=7, session=session)

    saved = exporter.download(
        "https://cdn.test/photo.webp", destination, referer="https://page.test"
    )

    assert saved == destination
    assert destination.read_bytes() == b"image-bytes"
    assert session.calls == [
        {
            "method": "GET",
            "url": "https://cdn.test/photo.webp",
            "headers": {"Referer": "https://page.test"},
            "timeout": 7,
        }
    ]


@pytest.mark.unit
def test_download_uses_empty_headers_when_referer_is_not_given(
    tmp_path, fake_session_cls, fake_response_cls
):
    session = fake_session_cls(responses=[fake_response_cls(content=b"x")])
    exporter = HttpFileExporter(session=session)
    exporter.download("https://cdn.test/a.png", tmp_path / "a.png")
    assert session.calls[0]["headers"] == {}


@pytest.mark.unit
def test_custom_user_agent_is_added_without_overwriting_existing_header(
    fake_session_cls,
):
    session = fake_session_cls()
    session.headers["User-Agent"] = "existing-agent"
    HttpFileExporter(session=session, user_agent="custom-agent")
    assert session.headers["User-Agent"] == "existing-agent"


@pytest.mark.unit
def test_custom_user_agent_is_set_when_not_already_present(fake_session_cls):
    session = fake_session_cls()
    HttpFileExporter(session=session, user_agent="custom-agent")
    assert session.headers["User-Agent"] == "custom-agent"


@pytest.mark.unit
def test_try_download_returns_success_result_for_downloaded_file(
    tmp_path, fake_session_cls, fake_response_cls
):
    session = fake_session_cls(responses=[fake_response_cls(content=b"abc")])
    exporter = HttpFileExporter(session=session)
    result = exporter.try_download("https://cdn.test/a.png", tmp_path / "a.png")
    assert result.ok is True
    assert result.path == tmp_path / "a.png"
    assert result.status_code is None
    assert result.error is None


@pytest.mark.unit
def test_try_download_converts_http_error_into_failure_result(
    tmp_path, fake_session_cls, fake_response_cls
):
    session = fake_session_cls(responses=[fake_response_cls(status_code=403)])
    exporter = HttpFileExporter(session=session)
    result = exporter.try_download(
        "https://cdn.test/blocked.png", tmp_path / "blocked.png"
    )
    assert result.ok is False
    assert result.path is None
    assert result.status_code == 403
    assert "403" in (result.error or "")


@pytest.mark.unit
def test_try_download_converts_connection_error_into_failure_result(
    tmp_path, fake_session_cls
):
    session = fake_session_cls()
    session.get = lambda *_args, **_kwargs: (_ for _ in ()).throw(
        requests.ConnectionError("offline")
    )
    exporter = HttpFileExporter(session=session)
    result = exporter.try_download("https://cdn.test/a.png", tmp_path / "a.png")
    assert result.ok is False
    assert result.status_code is None
    assert "offline" in (result.error or "")


@pytest.mark.unit
def test_close_does_not_close_a_session_owned_by_the_caller(fake_session_cls):
    session = fake_session_cls()
    exporter = HttpFileExporter(session=session)
    exporter.close()
    assert session.closed is False
    assert exporter._owns_session is False


@pytest.mark.unit
def test_close_closes_an_internally_created_session(monkeypatch, fake_session_cls):
    from dl_bot.plugins.exporters import http_file as module

    session = fake_session_cls()
    monkeypatch.setattr(module.requests, "Session", lambda: session)
    exporter = HttpFileExporter()
    exporter.close()
    assert session.closed is True
