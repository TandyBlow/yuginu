"""Paths and small IO helpers for R25.10."""
import hashlib
import io
import json
import sqlite3
import sys
from pathlib import Path

R2510 = Path(__file__).resolve().parent
V2 = R2510.parent
OUT = V2 / "r2510_results"
CACHE = OUT / "cache"
POOLS = OUT / "pools"
RESULTS = OUT / "results"
ENGINE = OUT / "engine"
REPORTS = OUT / "reports"
R259_OUT = V2 / "r259_results"
R259_POOLS = R259_OUT / "pools"
ROOT = R2510.parents[2]
CARD_DB = ROOT / "cards.cdb"
V2_INDEX = V2 / "r12_cache" / "index_v2.sqlite3"


def ensure(path=None):
    p = Path(path or OUT)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_json(name, obj):
    p = Path(name)
    if not p.is_absolute():
        p = OUT / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1,
                            default=str), encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size,
            "sha256": sha_file(p)}


def write_text(name, text):
    p = Path(name)
    if not p.is_absolute():
        p = OUT / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size}


def read_json(path):
    p = Path(path)
    if not p.is_absolute():
        p = OUT / p
    return json.loads(p.read_text(encoding="utf-8"))


def sha_file(path):
    h = hashlib.sha256()
    with open(Path(path), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha_obj(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False,
                     separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def short_hash(*parts):
    return sha_obj(list(parts))[:12]


def card_name(cid):
    try:
        from experiments.circular_v2.r251 import cards as C
        return C.name(int(cid))
    except Exception:
        return str(cid)


def card_desc(cid):
    try:
        from experiments.circular_v2.r251 import cards as C
        return C.meta(int(cid)).get("desc") or ""
    except Exception:
        return ""


def card_meta(cid):
    try:
        from experiments.circular_v2.r251 import cards as C
        return C.meta(int(cid))
    except Exception:
        return {}


def resolve_card(ref):
    if ref is None:
        return None
    s = str(ref).strip()
    if s.isdigit():
        return int(s)
    con = sqlite3.connect(f"file:{CARD_DB}?mode=ro", uri=True)
    try:
        row = con.execute("select id from texts where name=? limit 1",
                          (s,)).fetchone()
        if row:
            return int(row[0])
        row = con.execute("select id from texts where name like ? limit 1",
                          ("%" + s + "%",)).fetchone()
        return int(row[0]) if row else None
    finally:
        con.close()


def cdb_row(cid):
    con = sqlite3.connect(f"file:{CARD_DB}?mode=ro", uri=True)
    try:
        r = con.execute(
            "select d.id,d.type,d.attribute,d.race,d.level,d.atk,d.def,"
            "d.setcode,t.name,t.desc from datas d join texts t "
            "on t.id=d.id where d.id=?", (int(cid),)).fetchone()
        if not r:
            return None
        return {"cid": int(r[0]), "type": int(r[1]), "attr": int(r[2]),
                "race": int(r[3]), "level": int(r[4] or 0),
                "atk": int(r[5] or 0), "def": int(r[6] or 0),
                "setcode": int(r[7] or 0), "name": r[8], "desc": r[9]}
    finally:
        con.close()


def utf8_stdio():
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
    except Exception:
        pass
