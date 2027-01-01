from pathlib import Path

import pytest

from dl_bot.plugins.exporters import pdf as pdf_module
from dl_bot.plugins.exporters.pdf import PdfExporter, list_numbered_images


@pytest.mark.unit
def test_list_numbered_images_sorts_numerically_and_ignores_unrelated_files(tmp_path):
    image_dir = tmp_path / "imgs"
    image_dir.mkdir()
    for name in ["10.webp", "2.webp", "1.jpg", "notes.txt", "cover.webp", "3.txt"]:
        (image_dir / name).write_bytes(b"x")
    (image_dir / "4.webp").mkdir()

    assert [p.name for p in list_numbered_images(image_dir)] == [
        "1.jpg",
        "2.webp",
        "10.webp",
    ]


@pytest.mark.unit
def test_list_numbered_images_respects_custom_extensions(tmp_path):
    image_dir = tmp_path / "imgs"
    image_dir.mkdir()
    (image_dir / "0.png").write_bytes(b"x")
    (image_dir / "1.jpg").write_bytes(b"x")
    assert [p.name for p in list_numbered_images(image_dir, exts=(".png",))] == [
        "0.png"
    ]


@pytest.mark.unit
def test_export_from_dir_converts_in_numeric_order_and_writes_pdf(
    tmp_path, monkeypatch
):
    image_dir = tmp_path / "imgs"
    image_dir.mkdir()
    (image_dir / "10.webp").write_bytes(b"ten")
    (image_dir / "2.webp").write_bytes(b"two")
    output = tmp_path / "reports" / "result.pdf"
    captured = {}

    def fake_convert(paths):
        captured["paths"] = paths
        return b"%PDF-fake-content"

    monkeypatch.setattr(pdf_module.img2pdf, "convert", fake_convert)
    result = PdfExporter.export_from_dir(image_dir, output)

    assert result == output
    assert output.read_bytes() == b"%PDF-fake-content"
    assert captured["paths"] == [str(image_dir / "2.webp"), str(image_dir / "10.webp")]
    assert image_dir.exists() is False


@pytest.mark.unit
def test_export_from_dir_rejects_empty_image_directory_and_still_cleans_it(tmp_path):
    image_dir = tmp_path / "imgs"
    image_dir.mkdir()
    with pytest.raises(ValueError, match="No numbered images"):
        PdfExporter.export_from_dir(image_dir, tmp_path / "out.pdf")
    assert image_dir.exists() is False


@pytest.mark.unit
def test_export_from_dir_cleans_images_when_conversion_fails(tmp_path, monkeypatch):
    image_dir = tmp_path / "imgs"
    image_dir.mkdir()
    (image_dir / "0.webp").write_bytes(b"x")

    def fail_conversion(_paths):
        raise RuntimeError("converter failed")

    monkeypatch.setattr(pdf_module.img2pdf, "convert", fail_conversion)
    with pytest.raises(RuntimeError, match="converter failed"):
        PdfExporter.export_from_dir(image_dir, tmp_path / "out.pdf")
    assert image_dir.exists() is False
