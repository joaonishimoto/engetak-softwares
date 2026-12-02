import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "shared", ROOT / "windows"):
    sys.path.insert(0, str(folder))