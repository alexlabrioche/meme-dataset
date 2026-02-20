from __future__ import annotations

import shutil
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None


def _save_optimized(
    img: "Image.Image",
    destination: Path,
    *,
    jpeg_quality: int,
    webp_quality: int,
) -> bool:
    suffix = destination.suffix.lower()

    if suffix in {".jpg", ".jpeg"}:
        if img.mode not in {"RGB", "L"}:
            img = img.convert("RGB")
        img.save(
            destination,
            format="JPEG",
            quality=jpeg_quality,
            optimize=True,
            progressive=True,
        )
        return True

    if suffix == ".png":
        img.save(destination, format="PNG", optimize=True, compress_level=9)
        return True

    if suffix == ".webp":
        if img.mode == "P":
            img = img.convert("RGBA")
        img.save(destination, format="WEBP", quality=webp_quality, method=6)
        return True

    # GIF/BMP and other formats are copied as-is for now.
    return False


def normalize_image(
    source: Path,
    raw_root: Path,
    processed_root: Path,
    *,
    max_width: int = 1024,
    jpeg_quality: int = 82,
    webp_quality: int = 80,
) -> Path:
    relative = source.relative_to(raw_root)
    destination = processed_root / relative
    destination.parent.mkdir(parents=True, exist_ok=True)

    if Image is None:
        shutil.copy2(source, destination)
        return destination

    try:
        with Image.open(source) as img:
            width, height = img.size
            resized = img
            if width > max_width:
                target_height = max(1, round((height * max_width) / width))
                resized = img.resize((max_width, target_height), Image.Resampling.LANCZOS)

            saved = _save_optimized(
                resized,
                destination,
                jpeg_quality=jpeg_quality,
                webp_quality=webp_quality,
            )
            if not saved:
                shutil.copy2(source, destination)
    except Exception:
        shutil.copy2(source, destination)

    return destination
