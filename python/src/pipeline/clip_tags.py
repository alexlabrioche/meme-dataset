from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    Image = None

try:
    from transformers import pipeline
    from transformers.utils import logging as transformers_logging
except ImportError:  # pragma: no cover
    pipeline = None
    transformers_logging = None

try:
    from huggingface_hub.utils import disable_progress_bars
except ImportError:  # pragma: no cover
    disable_progress_bars = None


DEFAULT_CANDIDATE_LABELS = (
    "reaction face",
    "comic panel",
    "rage comic",
    "anime",
    "gaming",
    "politics",
    "sports",
    "movie",
    "television",
    "internet culture",
    "social media",
    "argument",
    "sarcasm",
    "irony",
    "dark humor",
    "wholesome",
    "relatable",
    "cringe",
    "fail",
    "success",
    "confusion",
    "surprise",
    "anger",
    "sadness",
    "happiness",
    "fear",
    "disgust",
    "troll",
    "brain meme",
    "galaxy brain",
    "drake format",
    "expanding brain",
    "wojak",
    "pepe",
    "spongebob",
    "simpsons",
    "cat",
    "dog",
    "crowd",
    "person",
    "screenshot",
    "captioned image",
    "text heavy",
    "low quality",
    "high contrast",
)


@dataclass(frozen=True)
class ClipConfig:
    model_name: str = "openai/clip-vit-base-patch32"
    score_threshold: float = 0.2
    top_k: int = 8
    candidate_labels: tuple[str, ...] = DEFAULT_CANDIDATE_LABELS


def _slugify_tag(label: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "_", label.strip().lower()).strip("_")
    return value or "clip_unclassified"


@lru_cache(maxsize=4)
def _get_classifier(model_name: str):
    if pipeline is None:
        return None
    if transformers_logging is not None:
        transformers_logging.set_verbosity_error()
        try:
            transformers_logging.disable_progress_bar()
        except Exception:
            pass
    if disable_progress_bars is not None:
        disable_progress_bars()
    try:
        return pipeline("zero-shot-image-classification", model=model_name)
    except Exception:
        return None


def _fallback_tags_from_filename(image_path: Path, max_tags: int) -> list[tuple[str, float]]:
    tokens = [token for token in re.split(r"[^a-z0-9]+", image_path.stem.lower()) if token]
    tags: list[tuple[str, float]] = []
    for index, token in enumerate(tokens[:max_tags]):
        score = max(0.15, 0.5 - (index * 0.05))
        tags.append((token, round(score, 3)))
    return tags or [("clip_unclassified", 0.1)]


def predict_clip_tags(image_path: Path, *, config: ClipConfig | None = None) -> list[tuple[str, float]]:
    resolved = config or ClipConfig()

    if Image is None:
        return _fallback_tags_from_filename(image_path, max_tags=max(1, resolved.top_k))

    classifier = _get_classifier(resolved.model_name)
    if classifier is None:
        return _fallback_tags_from_filename(image_path, max_tags=max(1, resolved.top_k))

    try:
        with Image.open(image_path) as image:
            image = image.convert("RGB")
            raw_predictions = classifier(
                image,
                candidate_labels=list(resolved.candidate_labels),
                hypothesis_template="This meme is about {}.",
            )
    except Exception:
        return _fallback_tags_from_filename(image_path, max_tags=max(1, resolved.top_k))

    tags: list[tuple[str, float]] = []
    seen: set[str] = set()

    for item in raw_predictions:
        label = str(item.get("label", "")).strip()
        score = float(item.get("score", 0.0))
        if score < resolved.score_threshold:
            continue

        tag = _slugify_tag(label)
        if tag in seen:
            continue
        seen.add(tag)
        tags.append((tag, round(score, 4)))

        if len(tags) >= max(1, resolved.top_k):
            break

    if tags:
        return tags

    if raw_predictions:
        label = str(raw_predictions[0].get("label", "clip_unclassified"))
        score = float(raw_predictions[0].get("score", 0.0))
        return [(_slugify_tag(label), round(score, 4))]

    return [("clip_unclassified", 0.1)]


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
