# dl_bot/cli/main.py
import argparse
from pathlib import Path
from typing import Optional
import getpass
import os

from dl_bot.utils.app.logger import console

ENV_TEMPLATE = "TELEGRAM_BOT_TOKEN=\n" "TELEGRAM_CHAT_ID=\n"


def _common_auth_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument("--token", help="Telegram bot token (ghi vào .env nếu chưa có)")
    p.add_argument("--chat-id", help="Telegram chat ID (ghi vào .env nếu chưa có)")
    p.add_argument(
        "--env-file",
        default=".env",
        help="Đường dẫn file .env để đọc/ghi (mặc định: .env)",
    )
    return p


def build_parser() -> argparse.ArgumentParser:
    common = _common_auth_parser()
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

    # Tùy chọn: chỉ nhập/lưu token & chat_id rồi thoát
    sub.add_parser(
        "config", parents=[common], help="Nhập và lưu token/chat_id vào .env"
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
    from dl_bot.plugins.collectors.curl_cffi_dom import CurlCffiDOM
    from dl_bot.plugins.filters.ext_filter import ImageExtensionFilter

    from uuid import uuid4

    work_dir: Path = Path("runs") / str(uuid4())
    img_dir: Path = work_dir / "imgs"

    pdf_path: Path = Path(out) if out is not None else (Path("export_pdf") / "out.pdf")

    if kwargs.get("fast", False):
        ...

    try:
        img_urls = PlaywrightDom().collect_image_urls(url)
    except Exception as e:
        console.error(e)
        img_urls = CurlCffiDOM().collect_image_urls(url)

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

        exporter_t.close()


def _parse_env_lines(env_path: Path) -> list[str]:
    if not env_path.exists():
        return []
    return env_path.read_text(encoding="utf-8").splitlines()


def _upsert_env_keys(env_path: Path, updates: dict[str, str]) -> None:
    if not updates:
        return

    env_path.parent.mkdir(parents=True, exist_ok=True)
    lines = _parse_env_lines(env_path)
    seen: set[str] = set()
    new_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            new_lines.append(line)
            continue

        key = line.split("=", 1)[0].strip()
        if key in updates:
            new_lines.append(f"{key}={updates[key]}")
            seen.add(key)
        else:
            new_lines.append(line)

    for key, value in updates.items():
        if key not in seen:
            new_lines.append(f"{key}={value}")

    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def _resolve_env_path(raw: Optional[str]) -> Path:
    target = Path(raw or ".env").expanduser()
    if not target.is_absolute():
        target = Path.cwd() / target
    return target.resolve()


def _ensure_env_file(
    env_path: Path,
    token: Optional[str] = None,
    chat_id: Optional[str] = None,
    prompt_if_missing: bool = True,
    *args,
    **kwargs,
) -> bool:

    updates: dict[str, str] = {}
    if token:
        updates["TELEGRAM_BOT_TOKEN"] = token.strip()
    if chat_id:
        updates["TELEGRAM_CHAT_ID"] = chat_id.strip()

    if not env_path.exists():
        env_path.parent.mkdir(parents=True, exist_ok=True)

        resolved_token = (token or "").strip()
        resolved_chat_id = (chat_id or "").strip()

        if prompt_if_missing:
            if not resolved_token:
                resolved_token = getpass.getpass(
                    "TELEGRAM_BOT_TOKEN (Enter để bỏ qua): "
                ).strip()
            if not resolved_chat_id:
                resolved_chat_id = input("TELEGRAM_CHAT_ID (Enter để bỏ qua): ").strip()

        final_updates: dict[str, str] = {}
        if resolved_token:
            final_updates["TELEGRAM_BOT_TOKEN"] = resolved_token
        if resolved_chat_id:
            final_updates["TELEGRAM_CHAT_ID"] = resolved_chat_id

        content = (
            f"TELEGRAM_BOT_TOKEN={resolved_token}\n"
            f"TELEGRAM_CHAT_ID={resolved_chat_id}\n"
            if final_updates
            else ENV_TEMPLATE
        )
        env_path.write_text(content, encoding="utf-8")
        os.environ.update(final_updates)
        return True

    if updates:
        _upsert_env_keys(env_path, updates)
        os.environ.update(updates)
        return True

    return False


def main() -> None:

    args = build_parser().parse_args()

    env_path: Path = _resolve_env_path(getattr(args, "env_file", None))

    created: bool = _ensure_env_file(
        env_path=env_path,
        token=getattr(args, "token", None),
        chat_id=getattr(args, "chat_id", None),
        prompt_if_missing=True,
    )

    if args.command == "config":
        status = "Đã tạo mới" if created else "Đã tồn tại (giữ nguyên)"
        print(f"{status}: {env_path}")
        return

    if args.command == "bot":
        from dl_bot.cli.dl_telegram import dl_telegram

        dl_telegram()
        console.info("Bot is already for using")
    elif args.command == "get":
        console.info(
            f"Crawling data with {args.url} | fast={args.fast} | out={args.out}"
        )
        dl(args.url, out=args.out, cleanup_pdf=args.cleanup_pdf)


if __name__ == "__main__":
    main()
