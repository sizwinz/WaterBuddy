"""Allow running Water Buddy via `python -m water_buddy`."""
from __future__ import annotations

import sys
from pathlib import Path

repo_root = str(Path(__file__).resolve().parent.parent)
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

from main import main

if __name__ == "__main__":
    raise SystemExit(main())
