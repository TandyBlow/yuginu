"""Generic Extra Deck special-summon lock extraction from raw Lua."""
import re
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r8.filter_consts import RACE_BITS

_TYPE_BITS = {
    "TYPE_MONSTER": 1, "TYPE_SPELL": 2, "TYPE_TRAP": 4,
    "TYPE_NORMAL": 0x10, "TYPE_EFFECT": 0x20, "TYPE_FUSION": 0x40,
    "TYPE_RITUAL": 0x80, "TYPE_SYNCHRO": 0x2000, "TYPE_XYZ": 0x800000,
    "TYPE_LINK": 0x4000000,
}
_BLOCK_RE = re.compile(r"local\s+(\w+)\s*=\s*Effect\.CreateEffect")
_FN_RE = re.compile(r"function\s+(\w+)\.(\w+)\s*\([^)]*\)(.*?)\nend", re.S)
_LOCK_RE = re.compile(r"not\s+[\w.]+:(IsRace|IsType|IsSetCard)\(([^)]*)\)")


def _bits(text, table):
    out = 0
    for name in re.findall(r"[A-Z][A-Z0-9_]+", text or ""):
        out |= int(table.get(name, 0))
    return out


def _parse_lock_body(body, fn, eid):
    races = types = 0
    sets = []
    for kind, arg in _LOCK_RE.findall(body or ""):
        if kind == "IsRace":
            races |= _bits(arg, RACE_BITS)
        elif kind == "IsType":
            types |= _bits(arg, _TYPE_BITS)
        elif kind == "IsSetCard":
            for tok in re.findall(r"0x[0-9a-fA-F]+|\d+", arg or ""):
                try:
                    sets.append(int(tok, 16) if tok.lower().startswith("0x")
                                else int(tok))
                except Exception:
                    pass
    if not (races or types or sets):
        return None
    return {"allowed_races": races, "allowed_types": types,
            "allowed_setcards": sorted(set(sets)),
            "scope": "EXTRA" if "LOCATION_EXTRA" in (body or "") else "ANY",
            "fn": fn, "effect": eid,
            "raw": " ".join((body or "").split())[:160]}


@lru_cache(maxsize=20000)
def parse_locks(cid):
    raw = C.raw_lua(int(cid)) or ""
    if "EFFECT_CANNOT_SPECIAL_SUMMON" not in raw:
        return ()
    fns = {m.group(2): m.group(3) for m in _FN_RE.finditer(raw)}
    starts = [m.start() for m in _BLOCK_RE.finditer(raw)]
    out = []
    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else len(raw)
        blk = raw[s:e]
        if "EFFECT_CANNOT_SPECIAL_SUMMON" not in blk:
            continue
        eid = _BLOCK_RE.match(raw[s:]).group(1)
        names = re.findall(r"SetTarget\(\s*(?:[\w]+\.)?(\w+)\s*\)", blk)
        parsed = False
        for nm in names:
            body = fns.get(nm)
            if body is None:
                continue
            lk = _parse_lock_body(body, nm, eid)
            if lk:
                out.append(lk)
                parsed = True
        if not parsed and _LOCK_RE.search(blk):
            # inline target function inside the same effect block
            lk = _parse_lock_body(blk, "inline", eid)
            if lk:
                out.append(lk)
    return tuple(out)


def extra_locks(cid):
    return parse_locks(cid)


@lru_cache(maxsize=20000)
def locks_for_effect(cid, eid):
    return tuple(lk for lk in parse_locks(int(cid))
                 if str(lk.get("effect")) == str(eid)
                 or str(lk.get("effect")) == str(eid).split("@")[0])


def _type_bits(cid):
    return int(C.meta(int(cid)).get("type") or 0)


def _race_bits(cid):
    return int(C.meta(int(cid)).get("race") or 0)


def target_allows_locks(target_cid, locks):
    """True when target can be special summoned under every collected lock."""
    target_cid = int(target_cid)
    tb, rb = _type_bits(target_cid), _race_bits(target_cid)
    for lock in locks:
        scope = lock.get("scope")
        ar = int(lock.get("allowed_races") or 0)
        at = int(lock.get("allowed_types") or 0)
        asc = lock.get("allowed_setcards") or ()
        if scope == "EXTRA":
            if ar and not (rb & ar):
                return False, lock
            if at and not (tb & at):
                return False, lock
            if asc and not any(C.in_setcode(target_cid, sc) for sc in asc):
                return False, lock
        else:
            if ar and not (rb & ar):
                return False, lock
            if at and not (tb & at):
                return False, lock
            if asc and not any(C.in_setcode(target_cid, sc) for sc in asc):
                return False, lock
    return True, None


def describe(filters):
    return " AND ".join(str(f) for f in filters or ())
