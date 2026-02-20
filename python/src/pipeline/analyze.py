from __future__ import annotations

from pathlib import Path

from pipeline.bubbles import bubble_candidate_status, detect_bubbles
from pipeline.clip_tags import ClipConfig, predict_clip_tags, structural_tags
from pipeline.faces import detect_faces
from pipeline.ocr import blocks_to_jsonable, run_ocr
from review.quality_rules import RulesConfig, compute_qa_flags


def _merge_tags(*tag_groups: list[tuple[str, float]]) -> list[tuple[str, float]]:
    best_scores: dict[str, float] = {}
    for group in tag_groups:
        for tag, score in group:
            best_scores[tag] = max(score, best_scores.get(tag, 0.0))
    return sorted(best_scores.items(), key=lambda item: item[1], reverse=True)


def analyze_image(
    image_path: Path,
    *,
    image_height: int | None,
    rules: RulesConfig,
    ocr_lang: str = "eng",
    clip_config: ClipConfig | None = None,
) -> dict[str, object]:
    ocr = run_ocr(image_path, lang=ocr_lang)
    faces = detect_faces(image_path)
    bubbles = detect_bubbles(image_path)
    bubble_candidate = bubble_candidate_status(image_path)

    ocr_blocks = blocks_to_jsonable(ocr.blocks)
    has_text = bool(ocr.full_text.strip())

    semantic_tags = predict_clip_tags(image_path, config=clip_config)
    structure = structural_tags(has_text=has_text, ocr_blocks=ocr_blocks, image_height=image_height)
    tags = _merge_tags(semantic_tags, structure)

    qa_flags = compute_qa_flags(
        has_text=has_text,
        ocr_confidence=ocr.avg_confidence,
        tags_count=len(tags),
        faces_count=len(faces),
        bubble_candidate=bubble_candidate,
        config=rules,
    )

    return {
        "ocr": {
            "text": ocr.full_text,
            "avg_confidence": ocr.avg_confidence,
            "engine": ocr.engine,
            "blocks": ocr_blocks,
        },
        "faces": [
            {
                "left": face.left,
                "top": face.top,
                "width": face.width,
                "height": face.height,
                "confidence": face.confidence,
                "identity": face.identity,
            }
            for face in faces
        ],
        "tags": [{"tag": tag, "score": score} for tag, score in tags],
        "bubbles": bubbles,
        "bubble_candidate": bubble_candidate,
        "qa_flags": qa_flags,
    }
