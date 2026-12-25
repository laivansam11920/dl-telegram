# dl_bot/cli/main.py
import argparse
from pathlib import Path
from typing import Optional

from dl_bot.utils.app.logger import console
from dl_bot.cli.dl_telegram import dl_telegram


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dl-telegram",
        description="Telegram bot & CLI tool to scrape images to PDF.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # Lệnh: bot
    sub.add_parser("bot", help="Chạy Telegram bot polling")

    # Lệnh: get <url> [--fast] [--out file.pdf]
    p_scrape = sub.add_parser("get", help="Cào ảnh từ 1 URL và xuất PDF")
    p_scrape.add_argument("url", help="URL trang cần cào ảnh")
    p_scrape.add_argument(
        "--fast", "-f", action="store_true", help="Dùng HTML parser thay vì Playwright"
    )
    p_scrape.add_argument(
        "-o", "--out", default="runs/out.pdf", help="Đường dẫn file PDF đầu ra"
    )
    p_scrape.add_argument(
        "--cleanup-pdf",
        action="store_true",
        help="Xóa file PDF sau khi gửi Telegram",
    )

    return parser


def dl(
    url: str, out: Optional[str] = None, cleanup_pdf: bool = False, *args, **kwargs
) -> None:

    if not url:
        raise ValueError("Missing URL")

    from dl_bot.configs import Configs

    if not Configs.TELEGRAM_BOT_TOKEN or not Configs.TELEGRAM_CHAT_ID:
        raise ValueError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID")

    from dl_bot.plugins.exporters.pdf import PdfExporter
    from dl_bot.plugins.exporters.http_file import HttpFileExporter
    from dl_bot.plugins.exporters.telegram import TelegramExporter
    from dl_bot.plugins.collectors.playwright_dom import PlaywrightDom
    from dl_bot.plugins.filters.ext_filter import ImageExtensionFilter

    from uuid import uuid4

    work_dir = Path("runs") / str(uuid4())
    img_dir = work_dir / "imgs"

    pdf_path = Path(out) if out is not None else work_dir / "out.pdf"

    if kwargs.get("fast", False):
        ...

    img_urls = PlaywrightDom().collect_image_urls(url)
    allow_urls, _ = ImageExtensionFilter().filter_urls(img_urls)

    exporter = HttpFileExporter()

    try:
        for idx, img_url in enumerate(allow_urls):
            out_file = img_dir / f"{idx}.{Configs.TYPE_FORMAT}"
            exporter.try_download(img_url, out=out_file, referer=url)
    finally:
        console.warning("Closing downloaded files")
        exporter.close()

    exporter_t = TelegramExporter(
        bot_token=Configs.TELEGRAM_BOT_TOKEN,
        chat_id=Configs.TELEGRAM_CHAT_ID,
    )

    try:
        exporter_t.send_document(PdfExporter().export_from_dir(img_dir, pdf_path))
        exporter_t.send_message("Successfully sent pdf")
    except Exception as exc:
        exporter_t.send_message(f"Error: {exc}")
        console.error(exc)
    finally:
        if cleanup_pdf:
            pdf_path.unlink(missing_ok=True)
        import shutil

        shutil.rmtree(work_dir, ignore_errors=True)


def main() -> None:

    args = build_parser().parse_args()

    if args.command == "bot":
        dl_telegram()
        console.info("Bot is already for using")
    elif args.command == "get":
        console.info(
            f"Crawling data with {args.url} | fast={args.fast} | out={args.out}"
        )
        dl(args.url, out=args.out, cleanup_pdf=args.cleanup_pdf)


if __name__ == "__main__":
    main()
