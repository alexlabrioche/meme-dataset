from __future__ import annotations

import re
from pathlib import Path


STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "meme",
    "image",
    "img",
    "photo",
    "template",
}


def predict_clip_tags(image_path: Path, max_tags: int = 8) -> list[tuple[str, float]]:
    # Sprint 2 should replace this with real CLIP inference.
    stem = image_path.stem.lower()
    tokens = [token for token in re.split(r"[^a-z0-9]+", stem) if token and token not in STOPWORDS]
    tags: list[tuple[str, float]] = []
    for index, token in enumerate(tokens[:max_tags]):
        score = max(0.2, 0.95 - (index * 0.07))
        tags.append((token, round(score, 3)))

    if not tags:
        tags.append(("unclassified", 0.2))

    return tags


def structural_tags(
    *,
    has_text: bool,
    ocr_blocks: list[dict[str, object]],
    image_height: int | None,
) -> list[tuple[str, float]]:
    tags: list[tuple[str, float]] = []
    tags.append(("has_text" if has_text else "no_text", 1.0))

    if not has_text or not ocr_blocks or not image_height:
        return tags

    top_values = [int(block.get("top", 0)) for block in ocr_blocks]
    avg_top = sum(top_values) / len(top_values)
    normalized = avg_top / image_height if image_height > 0 else 0.5

    if normalized < 0.33:
        tags.append(("text_top", 0.9))
    elif normalized > 0.67:
        tags.append(("text_bottom", 0.9))
    else:
        tags.append(("text_center", 0.9))

    return tags
