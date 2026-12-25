"""Subsumption pruning of compiled tactics over a finite card universe."""
import functools

from . import filters as FL
from . import tactic as T


def _implies(sb, sa, universe):
    if sa.get("k") == "named":
        return sb.get("k") == "named" and int(sb["cid"]) == int(sa["cid"])
    if sb.get("k") == "named":
        return FL.match_filters(int(sb["cid"]), sa.get("filters") or [])
    return _implies_match(T.slot_key(sb)[1], T.slot_key(sa)[1],
                          tuple(universe))


@functools.lru_cache(maxsize=5000)
def _implies_match(sb_json, sa_json, universe):
    sb = {"k": "match", "filters": __import__("json").loads(sb_json)}
    sa = {"k": "match", "filters": __import__("json").loads(sa_json)}
    return all(not T.slot_matches(sb, c) or T.slot_matches(sa, c)
               for c in universe)


def _inject(a_slots, b_slots, universe):
    if len(a_slots) > len(b_slots):
        return False
    n = len(b_slots)

    @functools.lru_cache(maxsize=None)
    def bt(i, used):
        if i == len(a_slots):
            return True
        for j in range(n):
            if used & (1 << j):
                continue
            if _implies(b_slots[j], a_slots[i], universe) and \
                    bt(i + 1, used | (1 << j)):
                return True
        return False
    return bt(0, 0)


def subsumes(a, b, universe):
    if a is b:
        return False
    if len(a.get("H") or []) > len(b.get("H") or []) or \
            len(a.get("D") or []) > len(b.get("D") or []) or \
            len(a.get("E") or []) > len(b.get("E") or []):
        return False
    return (_inject(a.get("H") or [], b.get("H") or [], universe) and
            _inject(a.get("D") or [], b.get("D") or [], universe) and
            _inject(a.get("E") or [], b.get("E") or [], universe))


def prune(tactics, universe):
    universe = tuple(int(c) for c in sorted(set(universe)))
    keep = []
    for i, a in enumerate(tactics):
        sa = len(a.get("H") or []) + len(a.get("D") or [])
        dropped = False
        for j, b in enumerate(tactics):
            if i == j:
                continue
            sb = len(b.get("H") or []) + len(b.get("D") or [])
            if sb > sa:
                continue
            if subsumes(b, a, universe):
                if not subsumes(a, b, universe) or j < i:
                    dropped = True
                    break
        if not dropped:
            keep.append(a)
    return keep
