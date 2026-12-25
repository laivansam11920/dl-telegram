import shutil
from pathlib import Path
import img2pdf

from dl_bot.configs import Configs
from dl_bot.utils.app.logger import console

__all__ = ["PdfExporter"]


def list_numbered_images(
    img_dir: Path,
    exts: tuple[str, ...] = Configs.DEFAULT_IMAGE_EXTS,
) -> list[Path]:
    files = [
        p
        for p in img_dir.iterdir()
        if p.is_file() and p.suffix.lower() in exts and p.stem.isdigit()
    ]
    return sorted(files, key=lambda p: int(p.stem))


class PdfExporter:

    @staticmethod
    def export_from_dir(img_dir: Path, out_pdf: Path) -> Path:

        try:
            paths: list[Path] = list_numbered_images(img_dir)

            if not paths:
                raise ValueError(f"No numbered images found in {img_dir}")

            out_pdf.parent.mkdir(parents=True, exist_ok=True)
            pdf_bytes = img2pdf.convert([str(p) for p in paths])
            out_pdf.write_bytes(pdf_bytes)

            console.info(f"Exported {len(paths)} images to {out_pdf}")

            return out_pdf
        finally:
            console.info(f"Cleaning up {img_dir}")
            shutil.rmtree(img_dir)
