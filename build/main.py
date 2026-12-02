# Prizma © 2026 kultHERE. All rights reserved.
import os, sys
from pathlib import Path
cache = Path.home() / ".beatinfo" / "numba_cache"
cache.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("NUMBA_CACHE_DIR", str(cache))
log = Path.home() / ".beatinfo" / "log.txt"
try:
    sys.stdout = sys.stderr = open(log, "a", buffering=1)
except Exception:
    pass
import app
app.main()
