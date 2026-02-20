from __future__ import annotations

from pathlib import Path
from typing import Iterator

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}


def iter_image_files(raw_dir: Path) -> Iterator[Path]:
    if not raw_dir.exists():
        return
    for path in sorted(raw_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def get_image_metadata(file_path: Path) -> dict[str, int | None]:
    size = file_path.stat().st_size
    width: int | None = None
    height: int | None = None

    if Image is not None:
        try:
            with Image.open(file_path) as img:
                width, height = img.size
        except Exception:
            width, height = None, None

    return {
        "file_size": size,
        "width": width,
        "height": height,
    }
