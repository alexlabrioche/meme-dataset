from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class FaceDetection:
    left: int
    top: int
    width: int
    height: int
    confidence: float
    identity: str | None = None


def detect_faces(_image_path: Path) -> list[FaceDetection]:
    # MVP phase 1 keeps this as a stub and lets Sprint 2 replace it.
    return []
