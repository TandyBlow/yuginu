"""R25.3 filter matching, ability heuristics, summon legality and locks."""
import re
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import filters as F
from experiments.circular_v2.r8.filter_consts import RACE_BITS

TYPE_MONSTER = 1
TYPE_EXTRA = 0x40 | 0x2000 | 0x800000 | 0x4000000
_FN_RE = re.compile(r"function\s+\w+\.(\w+)\s*\(([^)]*)\)(.*?)(?=\nend\b|\Z)",
                    re.S)


def meta(cid):
    return C.meta(int(cid))


def is_monster(cid):
    return bool(int(meta(cid).get("type") or 0) & TYPE_MONSTER)


def is_extra(cid):
    return C.is_extra(int(cid))


def level(cid):
    return C.level(int(cid))


def race_bits(cid):
    return int(meta(cid).get("race") or 0)


def normal_summonable(cid):
    cid = int(cid)
    return bool(is_monster(cid) and not is_extra(cid) and 1 <= level(cid) <= 4)


def ability_ok(cid, ab):
    """Heuristic checks for R25.1 ability predicates ignored by F.match."""
    cid = int(cid)
    for a in ab or ():
        if a in ("IsAbleToGraveAsCost", "IsAbleToGrave", "IsAbleToHand"):
            if is_extra(cid):
                return False
        elif a == "IsCanBeSpecialSummoned":
            if not (is_monster(cid) and not is_extra(cid)):
                return False
    return True


@lru_cache(maxsize=100000)
def _match_impl(cid, sig):
    return True


def match_one(cid, f):
    cid = int(cid)
    f = f or {}
    if f.get("normal_summonable") and not normal_summonable(cid):
        return False
    unm = list(f.get("unmodeled") or ())
    if any(u != "GetSequence" for u in unm):
        return False
    if not F.match(meta(cid), f):
        return False
    if not ability_ok(cid, f.get("abilities")):
        return False
    return True


def match_filters(cid, filters):
    return all(match_one(cid, f) for f in filters or ())


def has_assumption(filters):
    """Return True when a filter relies on unmodeled/ability assumptions."""
    for f in filters or ():
        if (f or {}).get("abilities"):
            return True
        if (f or {}).get("unmodeled"):
            return True
    return False


def _parse_race(text):
    out = 0
    for m in re.findall(r"RACE_[A-Z]+", text or ""):
        out |= RACE_BITS.get(m, 0)
    return out


@lru_cache(maxsize=20000)
def extra_locks(cid):
    """Extract 'cannot Special Summon except ...' locks from raw Lua text."""
    raw = C.raw_lua(int(cid)) or ""
    if "EFFECT_CANNOT_SPECIAL_SUMMON" not in raw:
        return ()
    locks = []
    for fn, args, body in _FN_RE.findall(raw):
        if "IsRace" not in body:
            continue
        m = re.search(r"not\s+\w+:IsRace\(([^)]*)\)", body)
        if not m:
            continue
        races = _parse_race(m.group(1))
        if not races:
            continue
        scope = "EXTRA" if "LOCATION_EXTRA" in body else "ANY"
        locks.append({"allowed_races": races, "scope": scope,
                      "fn": fn, "raw": " ".join(body.split())[:120]})
    return tuple(locks)



@lru_cache(maxsize=20000)
def locks_for_effect(cid, eid):
    """Locks registered by the operation of one effect id (e.g. e1)."""
    raw = C.raw_lua(int(cid)) or ""
    if "EFFECT_CANNOT_SPECIAL_SUMMON" not in raw:
        return ()
    fns = {name: body for name, _, body in _FN_RE.findall(raw)}
    m = re.search(r"local\s+%s\s*=\s*Effect\.CreateEffect.*?"
                  r"RegisterEffect\(\s*%s\s*\)" % (re.escape(str(eid)),
                                                     re.escape(str(eid))),
                  raw, re.S)
    bodies = []
    if m:
        blk = m.group(0)
        for fn in re.findall(r"SetOperation\([\w.]+\.(\w+)\)", blk):
            bodies.append(fns.get(fn, ""))
        bodies.append(blk)
    out = []
    for body in bodies:
        if "EFFECT_CANNOT_SPECIAL_SUMMON" not in body:
            continue
        for fn in re.findall(r"SetTarget\([\w.]+\.(\w+)\)", body):
            sb = fns.get(fn, "")
            mm = re.search(r"not\s+\w+:IsRace\(([^)]*)\)", sb)
            if not mm:
                continue
            races = _parse_race(mm.group(1))
            if not races:
                continue
            scope = "EXTRA" if "LOCATION_EXTRA" in sb else "ANY"
            out.append({"allowed_races": races, "scope": scope,
                        "fn": fn, "effect": eid,
                        "raw": " ".join(sb.split())[:120]})
    return tuple(out)


def target_allows_locks(target_cid, locks):
    """Check an Extra deck target against collected locks."""
    rb = race_bits(target_cid)
    for lock in locks:
        if lock.get("scope") == "EXTRA":
            if not (rb & int(lock.get("allowed_races") or 0)):
                return False, lock
        else:
            if not (rb & int(lock.get("allowed_races") or 0)):
                return False, lock
    return True, None


def describe(filters):
    return " AND ".join(F.describe(f) or "any" for f in filters or ())
