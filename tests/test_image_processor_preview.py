from pathlib import Path

from PIL import Image

from src.services.image_processor import ImageProcessor


def test_create_document_preview_from_image(tmp_path: Path) -> None:
    src = tmp_path / "source.png"
    out = tmp_path / "preview.jpg"

    # Oversized source image to verify downscaling to max_side.
    Image.new("RGB", (3200, 1800), color=(255, 255, 255)).save(src)

    processor = ImageProcessor()
    result = processor.create_document_preview(src, out, max_side=2000, quality=90)

    assert result is not None
    assert out.exists()

    with Image.open(out) as img:
        assert max(img.size) <= 2000
