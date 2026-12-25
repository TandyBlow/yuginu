"""Paths, YDK/JSON IO and Chinese names for R25.4."""
import hashlib
import json
import sqlite3
from pathlib import Path

R254 = Path(__file__).resolve().parent
V2 = R254.parent
ROOT = R254.parents[2]
OUT = V2 / "r254_results"
R253_OUT = V2 / "r253_results"
R252_OUT = V2 / "r252_results"
R23_DECKS = V2 / "r23" / "decks"
R25_DECKS = V2 / "r25_results" / "decks"
CARD_DB = ROOT / "cards.cdb"
STRINGS = ROOT / "strings.conf"
TACTICS_DB = R253_OUT / "tactics_db.json"
_NAMES = None
_ALIAS = None


def ensure(path=None):
    p = Path(path or OUT)
    p.mkdir(parents=True, exist_ok=True)
    return p


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_sha(obj):
    text = json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(name, obj):
    p = Path(name)
    if not p.is_absolute():
        p = ensure() / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str),
                 encoding="utf-8")
    return {"path": str(p), "sha256": sha256_file(p),
            "bytes": p.stat().st_size}


def write_text(name, text):
    p = Path(name)
    if not p.is_absolute():
        p = ensure() / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return {"path": str(p), "sha256": sha256_file(p),
            "bytes": p.stat().st_size}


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


def write_ydk(name, deck):
    lines = ["#main"] + [str(int(c)) for c in deck["main"]]
    lines += ["#extra"] + [str(int(c)) for c in deck["extra"]]
    lines += ["!side"] + [str(int(c)) for c in deck.get("side") or ()]
    return write_text(name, "\n".join(lines) + "\n")


def _load_names():
    global _NAMES, _ALIAS
    if _NAMES is not None:
        return
    con = sqlite3.connect(f"file:{CARD_DB}?mode=ro", uri=True)
    try:
        _NAMES = {int(i): n for i, n in
                  con.execute("select id,name from texts")}
        _ALIAS = {int(i): int(a or 0) for i, a in
                  con.execute("select id,alias from datas")}
    finally:
        con.close()


def name(cid):
    _load_names()
    return _NAMES.get(int(cid)) or str(cid)


def base_cid(cid):
    """Resolve alt-art alias chain to the base card id."""
    _load_names()
    seen, cur = set(), int(cid)
    while cur in _ALIAS and _ALIAS[cur] and cur not in seen:
        seen.add(cur)
        cur = _ALIAS[cur]
    return cur


def label(cid):
    return f"{name(cid)}({int(cid)})"


def cards_text():
    _load_names()
    con = sqlite3.connect(f"file:{CARD_DB}?mode=ro", uri=True)
    try:
        return {int(i): (d or "") for i, d in
                con.execute("select id,desc from texts")}
    finally:
        con.close()
