"""R25 result paths and small IO helpers."""
import hashlib
import json
from pathlib import Path

R25 = Path(__file__).resolve().parent
V2 = R25.parent
OUT = V2 / "r25_results"
R24_OUT = V2 / "r24_results"
R6_OUT = V2 / "r6_results"
R6_ACCEPT = V2 / "r6_acceptance"
R6_DATA = V2 / "r6_data"


def ensure(path=None):
    p = Path(path or OUT)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, indent=1, default=str)
    path.write_text(text, encoding="utf-8")
    return {"path": str(path), "sha256": sha256_file(path),
            "bytes": path.stat().st_size}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path):
    p = Path(path).resolve()
    try:
        return str(p.relative_to(V2.parent.parent)).replace("\\", "/")
    except ValueError:
        return str(p)
