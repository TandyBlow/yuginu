"""Paths and IO helpers for R25.7 (results root is r257_results)."""
import hashlib
import json
from pathlib import Path

R257 = Path(__file__).resolve().parent
V2 = R257.parent
ROOT = R257.parents[2]
OUT = V2 / "r257_results"
R256_OUT = V2 / "r256_results"
R25_DECKS = V2 / "r25_results" / "decks"
R23_DECKS = V2 / "r23" / "decks"
CARD_DB = ROOT / "cards.cdb"
ENGINE_SCRIPT_ZIP = Path("D:/software/MDPro3/Data/script.zip")


def ensure(path=None):
    p = Path(path or OUT)
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(name, obj):
    p = Path(name)
    if not p.is_absolute():
        p = ensure() / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


def write_text(name, text):
    p = Path(name)
    if not p.is_absolute():
        p = ensure() / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size}


def read_ydk(path):
    main, extra, side = [], [], []
    cur = main
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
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


def name(cid):
    import sqlite3
    con = sqlite3.connect(f"file:{CARD_DB}?mode=ro", uri=True)
    try:
        row = con.execute("select name from texts where id=?",
                          (int(cid),)).fetchone()
        return row[0] if row else str(int(cid))
    finally:
        con.close()
