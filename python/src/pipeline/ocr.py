from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

try:
    import pytesseract
    from PIL import Image
except ImportError:  # pragma: no cover
    pytesseract = None
    Image = None


@dataclass
class OCRBlock:
    text: str
    left: int
    top: int
    width: int
    height: int
    confidence: float


@dataclass
class OCRResult:
    full_text: str
    avg_confidence: float
    blocks: list[OCRBlock]
    engine: str


def _empty_result() -> OCRResult:
    return OCRResult(full_text="", avg_confidence=0.0, blocks=[], engine="none")


def run_ocr(image_path: Path, *, lang: str = "eng") -> OCRResult:
    if pytesseract is None or Image is None:
        return _empty_result()

    try:
        with Image.open(image_path) as img:
            data = pytesseract.image_to_data(
                img,
                lang=lang,
                output_type=pytesseract.Output.DICT,
            )
    except Exception:
        return OCRResult(full_text="", avg_confidence=0.0, blocks=[], engine=f"tesseract_error:{lang}")

    blocks: list[OCRBlock] = []
    confidences: list[float] = []

    for index, raw_text in enumerate(data.get("text", [])):
        text = (raw_text or "").strip()
        conf_raw = data.get("conf", ["-1"])[index]

        try:
            conf_value = float(conf_raw)
        except Exception:
            conf_value = -1.0

        if not text or conf_value < 0:
            continue

        block = OCRBlock(
            text=text,
            left=int(data["left"][index]),
            top=int(data["top"][index]),
            width=int(data["width"][index]),
            height=int(data["height"][index]),
            confidence=round(conf_value / 100.0, 4),
        )
        blocks.append(block)
        confidences.append(block.confidence)

    full_text = " ".join(block.text for block in blocks).strip()
    avg_confidence = round(sum(confidences) / len(confidences), 4) if confidences else 0.0

    return OCRResult(
        full_text=full_text,
        avg_confidence=avg_confidence,
        blocks=blocks,
        engine=f"tesseract:{lang}",
    )


def blocks_to_jsonable(blocks: list[OCRBlock]) -> list[dict[str, object]]:
    return [asdict(block) for block in blocks]
