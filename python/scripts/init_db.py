from __future__ import annotations

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from main import main


if __name__ == "__main__":
    main(["init-db", *sys.argv[1:]])
