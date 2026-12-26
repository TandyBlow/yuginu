"""Paths, IO and YDK helpers for R25.8."""
import hashlib
import json
import sqlite3
from pathlib import Path

R258 = Path(__file__).resolve().parent
V2 = R258.parent
ROOT = R258.parents[2]
OUT = V2 / "r258_results"
R256_OUT = V2 / "r256_results"
R25_DECKS = V2 / "r25_results" / "decks"
R23_DECKS = V2 / "r23" / "decks"
CARD_DB = ROOT / "cards.cdb"
V2_DB = ROOT / "script_model/_out/v2.sqlite3"
SCRIPT_ZIP = Path("D:/software/MDPro3/Data/script.zip")

YAOSHENG_YDK = R23_DECKS / "yaosheng.ydk"
ZHANJI_YDK = R23_DECKS / "zhanji.ydk"
LABRYNTH_YDK = R23_DECKS / "labrynth.ydk"
FLOOW_YDK = R23_DECKS / "floowandereeze_40.ydk"
VS_YDK = R23_DECKS / "vs.ydk"
ENV_DECKS = {"yaosheng": YAOSHENG_YDK, "zhanji": ZHANJI_YDK,
             "labrynth": LABRYNTH_YDK, "floowandereeze": FLOOW_YDK,
             "vs": VS_YDK}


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


def sha_obj(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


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


def write_ydk(path, main, extra=(), side=()):
    lines = ["#main"] + [str(int(c)) for c in main]
    lines += ["#extra"] + [str(int(c)) for c in extra]
    lines += ["!side"] + [str(int(c)) for c in side]
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def card_name(cid):
    try:
        from experiments.circular_v2.r22 import card_meta as CM
        return CM.name(int(cid))
    except Exception:
        con = sqlite3.connect(f"file:{CARD_DB}?mode=ro", uri=True)
        try:
            row = con.execute("select name from texts where id=?",
                              (int(cid),)).fetchone()
            return row[0] if row else str(int(cid))
        finally:
            con.close()


def card_names(cids):
    return {str(int(c)): card_name(c) for c in cids}
