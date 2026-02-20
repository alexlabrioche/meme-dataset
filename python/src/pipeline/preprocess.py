from __future__ import annotations

import shutil
from pathlib import Path


# For MVP phase 1 we only copy to processed/ as a stable artifact.
def normalize_image(source: Path, raw_root: Path, processed_root: Path) -> Path:
    relative = source.relative_to(raw_root)
    destination = processed_root / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    return destination
