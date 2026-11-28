"""pytest loads this first: make the ch24 and ch26 modules importable."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ch24"))
sys.path.insert(0, str(HERE.parent / "ch26"))
