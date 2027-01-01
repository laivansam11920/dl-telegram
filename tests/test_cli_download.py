from pathlib import Path

import pytest

from dl_bot.configs import Configs


@pytest.fixture
def fake_cli_pipeline(monkeypatch, tmp_path):
    """Replace every I/O boundary used by cli.main.dl()."""
    import dl_bot.cli.main as cli_module
    from dl_bot.plugins.collectors import playwright_dom, curl_cffi_dom
    from dl_bot.plugins.exporters import http_file, pdf, telegram

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Configs, "TELEGRAM_BOT_TOKEN", "TOKEN")
    monkeypatch.setattr(Configs, "TELEGRAM_CHAT_ID", "CHAT")

    calls = []

    class FakeCollector:
        def collect_image_urls(self, url):
            calls.append(("collect", url))
            return ["https://cdn.test/image.webp"]

    class FakeFallbackCollector:
        def collect_image_urls(self, url):
            calls.append(("fallback-collect", url))
            return ["https://cdn.test/image.webp"]

    class FakeDownloader:
        def try_download(self, url, *, out, referer):
            calls.append(("download", url, Path(out), referer))
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            Path(out).write_bytes(b"image")

        def close(self):
            calls.append(("download-close",))

    class FakePdfExporter:
        def export_from_dir(self, image_dir, output):
            calls.append(("make-pdf", Path(image_dir), Path(output)))
            Path(output).parent.mkdir(parents=True, exist_ok=True)
            Path(output).write_bytes(b"%PDF-fake")
            return Path(output)

    class FakeTelegramExporter:
        def __init__(self, **kwargs):
            calls.append(("telegram-init", kwargs))
            self.closed = False

        def send_document(self, path):
            calls.append(("send-document", Path(path)))

        def send_message(self, text):
            calls.append(("send-message", text))

        def close(self):
            self.closed = True
            calls.append(("telegram-close",))

    monkeypatch.setattr(playwright_dom, "PlaywrightDom", FakeCollector)
    monkeypatch.setattr(curl_cffi_dom, "CurlCffiDOM", FakeFallbackCollector)
    monkeypatch.setattr(http_file, "HttpFileExporter", FakeDownloader)
    monkeypatch.setattr(pdf, "PdfExporter", FakePdfExporter)
    monkeypatch.setattr(telegram, "TelegramExporter", FakeTelegramExporter)
    return cli_module, calls


@pytest.mark.integration
def test_dl_pipeline_downloads_images_creates_and_sends_pdf(
    fake_cli_pipeline, monkeypatch, tmp_path
):
    cli_module, calls = fake_cli_pipeline
    import uuid

    monkeypatch.setattr(uuid, "uuid4", lambda: "fixed-run-id")

    cli_module.dl("https://page.test/gallery", out="exports/result.pdf")

    assert ("collect", "https://page.test/gallery") in calls
    assert any(
        call[0] == "download" and call[1] == "https://cdn.test/image.webp"
        for call in calls
    )
    assert ("send-document", Path("exports/result.pdf")) in calls
    assert ("send-message", "Successfully sent pdf") in calls
    assert Path("exports/result.pdf").read_bytes() == b"%PDF-fake"


@pytest.mark.integration
def test_dl_cleanup_pdf_removes_requested_output(
    fake_cli_pipeline, monkeypatch, tmp_path
):
    cli_module, calls = fake_cli_pipeline
    import uuid

    monkeypatch.setattr(uuid, "uuid4", lambda: "cleanup-run")

    cli_module.dl("https://page.test", out="exports/to-remove.pdf", cleanup_pdf=True)

    assert not Path("exports/to-remove.pdf").exists()
    assert any(call[0] == "send-document" for call in calls)


@pytest.mark.integration
def test_dl_reports_telegram_send_failure_to_chat(fake_cli_pipeline, monkeypatch):
    cli_module, calls = fake_cli_pipeline
    import uuid
    from dl_bot.plugins.exporters import telegram

    monkeypatch.setattr(uuid, "uuid4", lambda: "failed-send")

    class FailingTelegramExporter:
        def __init__(self, **_kwargs):
            pass

        def send_document(self, _path):
            raise RuntimeError("telegram unavailable")

        def send_message(self, text):
            calls.append(("failure-message", text))

        def close(self):
            pass

    monkeypatch.setattr(telegram, "TelegramExporter", FailingTelegramExporter)
    cli_module.dl("https://page.test", out="exports/error.pdf")
    assert any(
        call[0] == "failure-message" and "telegram unavailable" in call[1]
        for call in calls
    )


@pytest.mark.integration
@pytest.mark.regression
@pytest.mark.xfail(
    strict=False,
    reason="Known resource-management gap: cli.main.dl() does not close TelegramExporter in a finally block.",
)
def test_dl_closes_telegram_exporter_regression(fake_cli_pipeline):
    cli_module, calls = fake_cli_pipeline
    cli_module.dl("https://page.test", out="exports/result.pdf")
    assert ("telegram-close",) in calls
