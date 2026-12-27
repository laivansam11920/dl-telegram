import shutil
from pathlib import Path
import img2pdf
from PIL import Image, ImageOps
import tempfile

from dl_bot.configs import Configs
from dl_bot.utils.app.logger import console

__all__ = ["PdfExporter"]


def _flatten_to_rgb_file(src: Path, out_dir: Path, bg_color: tuple[int, ...] = (255, 255, 255)) -> Path:
    #TODO: them quyen chinh sua qua dl-bot --convert-jpeg
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        has_alpha = im.mode in ("RGBA", "LA") or (
            im.mode == "P" and "transparency" in im.info
        )
        if not has_alpha and im.mode == "RGB":
            return src

        rgba = im.convert("RGBA") if has_alpha else im.convert("RGB")
        if has_alpha:
            canvas = Image.new("RGB", rgba.size, bg_color)
            canvas.paste(rgba, mask=rgba.getchannel("A"))
            rgb = canvas
        else:
            rgb = rgba

        out_path = out_dir / f"{src.stem}.jpg"
        rgb.save(out_path, format="JPEG", quality=92, optimize=True)
        console.info(f"Successfully converted {src} to {out_path}")
        return out_path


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
    def export_from_dir(
        img_dir: Path, out_pdf: Path, *, cleanup_dir: bool = True
    ) -> Path:

        paths: list[Path] = list_numbered_images(img_dir)
        if not paths:
            raise ValueError(f"No numbered images found in {img_dir}")

        out_pdf.parent.mkdir(parents=True, exist_ok=True)
        staging_dir: Path = Path(
            tempfile.mkdtemp(prefix="pdf_rgb_", dir=out_pdf.parent)
        )

        try:
            prepared = [_flatten_to_rgb_file(p, staging_dir) for p in paths]
            pdf_bytes = img2pdf.convert([str(p) for p in prepared])
            try:
                out_pdf.write_bytes(pdf_bytes)
            finally:
                del pdf_bytes

            console.info(f"Exported {len(paths)} images to {out_pdf}")

            if cleanup_dir:
                console.info(f"Cleaning up {img_dir}")
                shutil.rmtree(img_dir, ignore_errors=True)

            return out_pdf
        finally:
            shutil.rmtree(staging_dir, ignore_errors=True)
