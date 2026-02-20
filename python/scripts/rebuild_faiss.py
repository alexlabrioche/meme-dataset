from __future__ import annotations

import json
from pathlib import Path


# MVP placeholder so the command exists in Sprint 1.
def main() -> None:
    root = Path(__file__).resolve().parents[2]
    embeddings_dir = root / "data" / "embeddings"
    embeddings_dir.mkdir(parents=True, exist_ok=True)

    placeholder = {
        "status": "todo",
        "message": "Replace this script with real CLIP/face embedding indexing in Sprint 2.",
    }
    (embeddings_dir / "faiss_rebuild_status.json").write_text(
        json.dumps(placeholder, indent=2) + "\n",
        encoding="utf-8",
    )
    print("FAISS rebuild placeholder executed.")


if __name__ == "__main__":
    main()
