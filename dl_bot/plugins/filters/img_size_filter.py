from dl_bot.contracts.schemas import ImageCheckResult

from pathlib import Path
from PIL import Image, ImageOps

__all__ = ["check_image_for_pdf"]


def check_image_for_pdf(
    path: Path, *, min_pt: float = 3.0, max_pt: float = 14400.0
) -> ImageCheckResult:
    if not path.exists() or path.stat().st_size == 0:
        return ImageCheckResult(path, False, "empty_or_missing")

    try:
        with Image.open(path) as im:
            im.verify()
    except Exception as exc:
        return ImageCheckResult(path, False, f"verify_failed:{exc}")

    try:
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            im.load()

            w, h = im.size
            if w <= 0 or h <= 0:
                return ImageCheckResult(path, False, "invalid_dimensions")

            dpi_x, dpi_y = im.info.get("dpi", (96.0, 96.0))
            dpi_x = float(dpi_x) if dpi_x and dpi_x > 0 else 96.0
            dpi_y = float(dpi_y) if dpi_y and dpi_y > 0 else 96.0

            width_pt = w * 72.0 / dpi_x
            height_pt = h * 72.0 / dpi_y

            has_alpha = im.mode in ("RGBA", "LA", "PA") or (
                im.mode == "P"
                and ("transparency" in im.info or "transparency" in im.encoderinfo)
            )

            if not (min_pt <= width_pt <= max_pt and min_pt <= height_pt <= max_pt):
                return ImageCheckResult(
                    path,
                    False,
                    f"pdf_size_out_of_range:{width_pt:.1f}x{height_pt:.1f}pt",
                    has_alpha=has_alpha,
                    width_pt=width_pt,
                    height_pt=height_pt,
                )

            return ImageCheckResult(
                path,
                True,
                has_alpha=has_alpha,
                width_pt=width_pt,
                height_pt=height_pt,
            )
    except Exception as exc:
        return ImageCheckResult(path, False, f"load_failed:{exc}")
