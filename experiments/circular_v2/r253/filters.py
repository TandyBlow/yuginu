"""R25.3 filter matching, ability heuristics, summon legality and locks."""
from functools import lru_cache

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r251 import filters as F
from .locks import describe, extra_locks, locks_for_effect, \
    target_allows_locks

TYPE_MONSTER = 1
TYPE_EXTRA = 0x40 | 0x2000 | 0x800000 | 0x4000000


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
