"""Freeze manifest and performance helpers for R25.6."""
import platform
import sys
import time
from datetime import datetime, timezone

from . import paths as P


def file_hash(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def manifest(extra=None):
    files = sorted(P.R256.glob("*.py"))
    pools = sorted(P.POOL_DIR.glob("*.json")) if P.POOL_DIR.exists() else []
    tacs = sorted((P.OUT / "tactics").glob("*.json")) \
        if (P.OUT / "tactics").exists() else []
    return {
        "schema": "r256_freeze_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version, "platform": platform.platform(),
        "code_files": {f.name: file_hash(f) for f in files},
        "pool_files": {f.name: file_hash(f) for f in pools},
        "tactic_db_files": {f.name: file_hash(f) for f in tacs},
        "card_db": str(P.CARD_DB),
        "lflist": str(P.LFLIST),
        "extra": extra or {},
    }


def peak_memory_mb():
    try:
        import psutil
        return round(psutil.Process().memory_info().rss / (1024 * 1024), 1)
    except Exception:
        return None


class Timer:
    def __init__(self):
        self.t0 = time.time()
    def ms(self):
        return round((time.time() - self.t0) * 1000.0, 2)
