from pathlib import Path

from dl_bot.configs import Configs
from dl_bot.plugins.collectors.playwright_dom import PlaywrightDom
from dl_bot.plugins.collectors.curl_cffi_dom import CurlCffiDOM
from dl_bot.plugins.exporters.http_file import HttpFileExporter
from dl_bot.plugins.exporters.pdf import PdfExporter
from dl_bot.plugins.exporters.telegram import TelegramExporter
from dl_bot.plugins.filters.ext_filter import ImageExtensionFilter
from dl_bot.triggers.telegram_poll import TelegramPoller
from dl_bot.utils.app.logger import console


def run_scrape_job(url: str, run_id: int) -> Path:

    work_dir = Path("runs") / str(run_id)
    img_dir = work_dir / "imgs"
    pdf_path = work_dir / "out.pdf"

    try:
        img_urls = PlaywrightDom().collect_image_urls(url)
        raise RuntimeError("force fallback to curl_cffi")
    except Exception as e:
        console.error(e)
        img_urls = CurlCffiDOM().collect_image_urls(url)

    allow_urls, _ = ImageExtensionFilter().filter_urls(img_urls)

    exporter = HttpFileExporter()
    try:
        for idx, img_url in enumerate[str](allow_urls):
            out_file = img_dir / f"{idx}.{Configs.TYPE_FORMAT}"
            exporter.try_download(img_url, out=out_file, referer=url)
    finally:
        console.warning("Closing downloaded files")
        exporter.close()

    return PdfExporter().export_from_dir(img_dir, pdf_path)


def dl_telegram() -> None:

    token = Configs.TELEGRAM_BOT_TOKEN
    chat_id = Configs.TELEGRAM_CHAT_ID

    if not token or not chat_id:
        raise ValueError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID")

    poller = TelegramPoller(
        bot_token=token,
        allowed_chat_id=chat_id,
        offset_file=Path("runs/.telegram_offset"),
    )
    exporter = TelegramExporter(bot_token=token, chat_id=chat_id)

    try:
        poller.run_forever(exporter=exporter, handle_url=run_scrape_job)
    finally:
        console.warning("Closing poller")
        poller.close()
        exporter.close()
