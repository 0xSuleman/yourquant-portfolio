import os
from pathlib import Path

ROOT = Path(os.environ["YOURQUANT_ENA_RUN_ROOT"])
CACHE = ROOT / "cache"
OUT = ROOT / "results"
