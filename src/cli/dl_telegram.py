from pathlib import Path

from src.configs import Configs
from src.plugins.collectors.playwright_dom import PlaywrightDom
from src.plugins.exporters.http_file import HttpFileExporter
from src.plugins.exporters.pdf import PdfExporter
from src.plugins.exporters.telegram import TelegramExporter
from src.plugins.filters.ext_filter import ImageExtensionFilter
from src.triggers.telegram_poll import TelegramPoller
from src.utils.app.logger import console


def run_scrape_job(url: str, run_id: int) -> Path:

    work_dir = Path("runs") / str(run_id)
    img_dir = work_dir / "imgs"
    pdf_path = work_dir / "out.pdf"

    img_urls = PlaywrightDom().collect_image_urls(url)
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