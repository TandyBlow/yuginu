"""R24 paths, IO helpers and constants."""
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R24 = Path(__file__).resolve().parent
OUT = ROOT / "experiments/circular_v2/r24_results"
CACHE = ROOT / "experiments/circular_v2/r24_cache"
FROZEN = OUT / "frozen"
R231_OUT = ROOT / "experiments/circular_v2/r231_results"


def ensure(path):
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return p


def read_json(path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def write_text(path, text):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def rel(path):
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except Exception:
        return str(path)


def timer():
    return time.perf_counter()
