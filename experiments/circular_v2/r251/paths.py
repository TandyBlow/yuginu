"""Paths and JSON helpers for R25.1."""
import hashlib
import json
from pathlib import Path

R251 = Path(__file__).resolve().parent
V2 = R251.parent
OUT = V2 / "r251_results"
R25_OUT = V2 / "r25_results"
R12_INDEX = V2 / "r12_cache" / "index_v2.sqlite3"
R13_OUT = V2 / "r13_results"
R24_OUT = V2 / "r24_results"
R6_OUT = V2 / "r6_results"
R6_DATA = V2 / "r6_data"
R6_ACCEPT = V2 / "r6_acceptance"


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


def read_ydk(path):
    main, extra, side = [], [], []
    cur = main
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("#main"):
            cur = main
        elif s.startswith("#extra"):
            cur = extra
        elif s.startswith("!side"):
            cur = side
        elif s.isdigit():
            cur.append(int(s))
    return {"main": main, "extra": extra, "side": side}
