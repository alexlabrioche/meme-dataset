from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VerticalInterval:
    start: int
    end: int


def _to_int(value: object, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def _merge_intervals(intervals: list[VerticalInterval]) -> list[VerticalInterval]:
    if not intervals:
        return []

    sorted_intervals = sorted(intervals, key=lambda item: item.start)
    merged = [sorted_intervals[0]]
    for interval in sorted_intervals[1:]:
        last = merged[-1]
        if interval.start <= last.end:
            merged[-1] = VerticalInterval(start=last.start, end=max(last.end, interval.end))
        else:
            merged.append(interval)
    return merged


def _normalize(value: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return round(value / total, 6)


def compute_safe_zones(
    *,
    image_width: int | None,
    image_height: int | None,
    ocr_blocks: list[dict[str, object]] | None,
    max_zones: int = 3,
    margin_px: int = 12,
    min_height_ratio: float = 0.12,
) -> list[dict[str, object]]:
    if not image_width or not image_height or image_width <= 0 or image_height <= 0:
        return []

    width = int(image_width)
    height = int(image_height)
    blocks = ocr_blocks or []

    if not blocks:
        return [
            {
                "x": 0,
                "y": 0,
                "width": width,
                "height": height,
                "x_norm": 0.0,
                "y_norm": 0.0,
                "width_norm": 1.0,
                "height_norm": 1.0,
                "score": 1.0,
                "source": "auto_no_text",
            }
        ]

    occupied: list[VerticalInterval] = []
    for block in blocks:
        top = _to_int(block.get("top", 0), 0)
        block_height = _to_int(block.get("height", 0), 0)
        if block_height <= 0:
            continue
        start = max(0, top - margin_px)
        end = min(height, top + block_height + margin_px)
        if end > start:
            occupied.append(VerticalInterval(start=start, end=end))

    merged = _merge_intervals(occupied)
    if not merged:
        return [
            {
                "x": 0,
                "y": 0,
                "width": width,
                "height": height,
                "x_norm": 0.0,
                "y_norm": 0.0,
                "width_norm": 1.0,
                "height_norm": 1.0,
                "score": 1.0,
                "source": "auto_no_valid_ocr_boxes",
            }
        ]

    free: list[VerticalInterval] = []
    cursor = 0
    for interval in merged:
        if interval.start > cursor:
            free.append(VerticalInterval(start=cursor, end=interval.start))
        cursor = max(cursor, interval.end)
    if cursor < height:
        free.append(VerticalInterval(start=cursor, end=height))

    if not free:
        # Retry without OCR margin first, then fallback to a small center band.
        if margin_px > 0:
            return compute_safe_zones(
                image_width=image_width,
                image_height=image_height,
                ocr_blocks=ocr_blocks,
                max_zones=max_zones,
                margin_px=0,
                min_height_ratio=min(min_height_ratio, 0.08),
            )

        fallback_height = max(40, int(round(height * 0.1)))
        fallback_y = max(0, (height - fallback_height) // 2)
        return [
            {
                "x": 0,
                "y": fallback_y,
                "width": width,
                "height": fallback_height,
                "x_norm": 0.0,
                "y_norm": _normalize(fallback_y, height),
                "width_norm": 1.0,
                "height_norm": _normalize(fallback_height, height),
                "score": round(fallback_height / height, 4),
                "source": "auto_dense_text_fallback",
            }
        ]

    min_height_px = max(40, int(round(height * min_height_ratio)))
    candidates: list[dict[str, object]] = []
    for interval in free:
        zone_height = interval.end - interval.start
        if zone_height <= 0:
            continue
        if zone_height < min_height_px:
            continue

        score = zone_height / height
        candidates.append(
            {
                "x": 0,
                "y": interval.start,
                "width": width,
                "height": zone_height,
                "x_norm": 0.0,
                "y_norm": _normalize(interval.start, height),
                "width_norm": 1.0,
                "height_norm": _normalize(zone_height, height),
                "score": round(score, 4),
                "source": "auto_ocr_clear_band",
            }
        )

    if not candidates:
        # Keep at least one fallback zone: the largest free interval.
        largest = max(free, key=lambda item: item.end - item.start, default=None)
        if largest is None:
            return []
        zone_height = max(1, largest.end - largest.start)
        return [
            {
                "x": 0,
                "y": largest.start,
                "width": width,
                "height": zone_height,
                "x_norm": 0.0,
                "y_norm": _normalize(largest.start, height),
                "width_norm": 1.0,
                "height_norm": _normalize(zone_height, height),
                "score": round(zone_height / height, 4),
                "source": "auto_ocr_fallback",
            }
        ]

    candidates.sort(key=lambda item: float(item["score"]), reverse=True)
    return candidates[: max(1, int(max_zones))]
