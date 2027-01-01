from pathlib import Path
import pytest

from dl_bot.configs import Configs
from dl_bot.cli import dl_telegram as bot_module


@pytest.mark.integration
def test_run_scrape_job_uses_playwright_results_filters_downloads_and_exports_pdf(
    monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Configs, "TYPE_FORMAT", "webp")
    calls = []

    class FakeCollector:
        def collect_image_urls(self, url):
            calls.append(("collect", url))
            return [
                "https://cdn.test/a.webp",
                "https://cdn.test/b.html",
                "https://cdn.test/c.jpg",
            ]

    class FakeDownloader:
        def try_download(self, url, *, out, referer):
            calls.append(("download", url, Path(out).name, referer))
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            Path(out).write_bytes(b"img")

        def close(self):
            calls.append(("downloader-close",))

    class FakePdfExporter:
        def export_from_dir(self, image_dir, output):
            calls.append(("pdf", Path(image_dir), Path(output)))
            return Path(output)

    monkeypatch.setattr(bot_module, "PlaywrightDom", FakeCollector)
    monkeypatch.setattr(
        bot_module, "CurlCffiDOM", lambda: pytest.fail("fallback should not run")
    )
    monkeypatch.setattr(bot_module, "HttpFileExporter", FakeDownloader)
    monkeypatch.setattr(bot_module, "PdfExporter", FakePdfExporter)

    result = bot_module.run_scrape_job("https://page.test/gallery", 55)

    assert result == Path("runs/55/out.pdf")
    assert calls[0] == ("collect", "https://page.test/gallery")
    assert [call[1] for call in calls if call[0] == "download"] == [
        "https://cdn.test/a.webp",
        "https://cdn.test/c.jpg",
    ]
    assert calls[-2][0] == "downloader-close"
    assert calls[-1] == ("pdf", Path("runs/55/imgs"), Path("runs/55/out.pdf"))


@pytest.mark.integration
def test_run_scrape_job_falls_back_to_curl_cffi_when_playwright_fails(
    monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    calls = []

    class FailedPlaywright:
        def collect_image_urls(self, _url):
            raise RuntimeError("browser unavailable")

    class FallbackCollector:
        def collect_image_urls(self, url):
            calls.append(("fallback", url))
            return ["https://cdn.test/a.webp"]

    class FakeDownloader:
        def try_download(self, _url, *, out, referer):
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            Path(out).write_bytes(b"x")

        def close(self):
            calls.append(("closed",))

    class FakePdfExporter:
        def export_from_dir(self, _image_dir, output):
            return Path(output)

    monkeypatch.setattr(bot_module, "PlaywrightDom", FailedPlaywright)
    monkeypatch.setattr(bot_module, "CurlCffiDOM", FallbackCollector)
    monkeypatch.setattr(bot_module, "HttpFileExporter", FakeDownloader)
    monkeypatch.setattr(bot_module, "PdfExporter", FakePdfExporter)

    result = bot_module.run_scrape_job("https://page.test", 56)
    assert result == Path("runs/56/out.pdf")
    assert calls == [("fallback", "https://page.test"), ("closed",)]


@pytest.mark.unit
def test_dl_rejects_empty_url():
    from dl_bot.cli.main import dl

    with pytest.raises(ValueError, match="Missing URL"):
        dl("")


@pytest.mark.unit
def test_dl_requires_telegram_credentials(monkeypatch):
    from dl_bot.cli.main import dl

    monkeypatch.setattr(Configs, "TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setattr(Configs, "TELEGRAM_CHAT_ID", "")
    with pytest.raises(ValueError, match="Missing TELEGRAM_BOT_TOKEN"):
        dl("https://example.test")


@pytest.mark.integration
@pytest.mark.regression
@pytest.mark.xfail(
    strict=False,
    reason="Known defect: --fast is parsed but dl() does not switch from PlaywrightDom to CurlCffiDOM.",
)
def test_fast_flag_selects_html_collector_regression(monkeypatch, tmp_path):
    """Expected behavior for --fast; currently expected to XFAIL until implemented."""
    import dl_bot.cli.main as cli_module
    from dl_bot.plugins.collectors import curl_cffi_dom, playwright_dom
    from dl_bot.plugins.exporters import http_file, pdf, telegram

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Configs, "TELEGRAM_BOT_TOKEN", "TOKEN")
    monkeypatch.setattr(Configs, "TELEGRAM_CHAT_ID", "CHAT")
    calls = []

    class HtmlCollector:
        def collect_image_urls(self, _url):
            calls.append("html")
            return []

    class BrowserCollector:
        def collect_image_urls(self, _url):
            calls.append("browser")
            return []

    class FakeDownloader:
        def try_download(self, *_args, **_kwargs):
            pass

        def close(self):
            pass

    class FakePdf:
        @staticmethod
        def export_from_dir(_image_dir, out):
            return Path(out)

    class FakeTelegram:
        def __init__(self, **_kwargs):
            pass

        def send_document(self, _path):
            pass

        def send_message(self, _text):
            pass

        def close(self):
            pass

    monkeypatch.setattr(playwright_dom, "PlaywrightDom", BrowserCollector)
    monkeypatch.setattr(curl_cffi_dom, "CurlCffiDOM", HtmlCollector)
    monkeypatch.setattr(http_file, "HttpFileExporter", FakeDownloader)
    monkeypatch.setattr(pdf, "PdfExporter", FakePdf)
    monkeypatch.setattr(telegram, "TelegramExporter", FakeTelegram)

    cli_module.dl("https://example.test", fast=True)
    assert calls == ["html"]
