"""Shared paths, card metadata, JSON/CSV writers and timers for R12."""
import csv
import hashlib
import json
import sqlite3
import time
from pathlib import Path

from ..native_duel import find_root

R12_DIR = Path(__file__).resolve().parent
V2_DIR = R12_DIR.parent
OUT = V2_DIR / "r12_results"
CACHE = R12_DIR.parent / "r12_cache"
V2_DB = "script_model/_out/v2.sqlite3"
ROOT = Path(find_root())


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


def write_jsonl(path, rows):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    return p


def write_csv(path, rows, fields=None):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        p.write_text("", encoding="utf-8")
        return p
    fields = fields or list(rows[0].keys())
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return p


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class Timer:
    def __init__(self):
        self.t0 = time.perf_counter()
        self.marks = {}

    def mark(self, key):
        v = round(time.perf_counter() - self.t0, 3)
        self.marks[key] = v
        return v

    def elapsed(self):
        return round(time.perf_counter() - self.t0, 3)


_CARD_NAMES = {}


def card_meta(cid, root=None):
    """Return {id,name,desc,type,race,attribute,level_raw,setcode,atk,def}."""
    cid = int(cid)
    if cid in _CARD_NAMES:
        return _CARD_NAMES[cid]
    root = Path(root or ROOT)
    db = sqlite3.connect(f"file:{root / 'cards.cdb'}?mode=ro", uri=True)
    db.text_factory = bytes
    try:
        row = db.execute(
            "select d.id,t.name,t.desc,d.type,d.race,d.attribute,d.level,"
            "d.setcode,d.atk,d.def from datas d join texts t on d.id=t.id "
            "where d.id=?", (cid,)).fetchone()
    finally:
        db.close()
    if not row:
        meta = {"id": cid, "name": str(cid), "desc": "", "type": 0,
                "race": 0, "attribute": 0, "level_raw": 0, "setcode": 0,
                "atk": 0, "def": 0}
    else:
        dec = lambda x: x.decode("utf-8", "replace") if isinstance(x, bytes) else x
        meta = {"id": row[0], "name": dec(row[1]), "desc": dec(row[2]),
                "type": int(row[3]), "race": int(row[4]),
                "attribute": int(row[5]), "level_raw": int(row[6]),
                "setcode": int(row[7]), "atk": int(row[8]),
                "def": int(row[9])}
    _CARD_NAMES[cid] = meta
    return meta


def card_name(cid):
    return card_meta(cid)["name"]


def card_desc(cid):
    return card_meta(cid)["desc"]


def connect_v2(root=None):
    root = Path(root or ROOT)
    return sqlite3.connect(f"file:{root / V2_DB}?mode=ro", uri=True)


def v2_build_meta(conn):
    return {k: v for k, v in conn.execute("select key,value from meta")}
