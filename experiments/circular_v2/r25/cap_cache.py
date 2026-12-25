"""Lazy per-card capability cache shared by R24 correction and discovery."""
import json
import sqlite3
from functools import lru_cache
from pathlib import Path

from . import v2_db as DB
from . import v2_extract as EX
from . import v2_raw as RW

_META = None
_CONN = None


def meta():
    global _META
    if _META is None:
        _META = DB.load_meta()
    return _META


def _doc(cid):
    global _CONN
    if _CONN is None:
        _CONN = sqlite3.connect(f"file:{DB.V2_DB}?mode=ro", uri=True)
    row = _CONN.execute(
        "select json,status from v2_script where path like ?",
        ("%%c%d.lua" % int(cid),)).fetchone()
    if not row:
        return None, "missing"
    return json.loads(row[0]), row[1]


def _raw(cid):
    p = DB.OVERLAY_DIR / ("c%d.lua" % int(cid))
    if p.exists():
        return p.read_text(encoding="utf-8", errors="ignore")
    return None


@lru_cache(maxsize=4096)
def caps_for(cid):
    cid = int(cid)
    m = meta().get(cid) or {"id": cid, "name": str(cid), "type": 0}
    doc, status = _doc(cid)
    raw = _raw(cid) if doc is None else None
    caps = EX.extract_card(cid, doc, m, raw, status)
    if raw and doc is not None and not caps:
        caps = EX.extract_card(cid, None, m, raw, "missing")
    return tuple(caps)


def cap_dicts(cid):
    return [c.to_dict() for c in caps_for(cid)]


def name(cid):
    return (meta().get(int(cid)) or {}).get("name", str(cid))


def clear():
    caps_for.cache_clear()
