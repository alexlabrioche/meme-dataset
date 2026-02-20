from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RulesConfig:
    ocr_min_confidence: float = 0.6
    max_tags: int = 12


def compute_qa_flags(
    *,
    has_text: bool,
    ocr_confidence: float,
    tags_count: int,
    faces_count: int,
    bubble_candidate: str,
    config: RulesConfig,
) -> list[dict[str, str]]:
    flags: list[dict[str, str]] = []

    if has_text and ocr_confidence < config.ocr_min_confidence:
        flags.append(
            {
                "flag": "low_ocr_confidence",
                "severity": "warning",
                "reason": f"OCR confidence {ocr_confidence:.2f} < {config.ocr_min_confidence:.2f}",
            }
        )

    if tags_count > config.max_tags:
        flags.append(
            {
                "flag": "too_many_tags",
                "severity": "warning",
                "reason": f"{tags_count} tags > max {config.max_tags}",
            }
        )

    if not has_text and faces_count == 0:
        flags.append(
            {
                "flag": "empty_template_candidate",
                "severity": "info",
                "reason": "No OCR text and no detected faces",
            }
        )

    if bubble_candidate == "unknown":
        flags.append(
            {
                "flag": "bubble_candidate_unknown",
                "severity": "info",
                "reason": "Bubble detection not enabled yet",
            }
        )

    if any(flag["severity"] in {"warning", "error"} for flag in flags):
        flags.append(
            {
                "flag": "needs_manual_review",
                "severity": "warning",
                "reason": "At least one quality warning was raised",
            }
        )

    return flags
