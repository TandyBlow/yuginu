"""Extra-deck summon planning for Xyz/Link/Synchro/Fusion from a pool."""
import itertools
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r255 import deckbuild as DB


MAX_SETS = 160


def _upper(xs):
    return [str(x).upper() for x in (xs or ())]


def body_option(index, cid):
    """Single-card way to put cid on field from hand; None if none."""
    f = index.feat[cid]
    opts = []
    if f["normal_summonable"]:
        opts.append({"steps": [{"op": "normal_summon", "card": cid}],
                     "normal": 1, "needs_target": False, "order": 0})
    for a in f["actions"]:
        if a.get("tkind") is not None:
            continue
        if "HAND" not in _upper(a.get("zones")):
            continue
        conds = set(str(x) for x in a.get("conditions") or ())
        if a.get("external") or conds & {"opponent_turn", "window:chain"}:
            continue
        if not any(m.get("op") in ("summon_self", "special_summon")
                   and m.get("self") for m in a.get("moves") or ()):
            continue
        costs = a.get("costs") or []
        if any(_upper(c.get("zones")) and "HAND" not in _upper(c.get("zones"))
               for c in costs):
            continue
        needs = any(cl.get("role") == "target" and
                    set(_upper(cl.get("zones"))) & {"MZONE", "ONFIELD"}
                    for grp in a.get("reqs") or () for cl in grp)
        step = {"op": "activate", "card": cid, "effect": a.get("eid")}
        opts.append({"steps": [step], "normal": 0, "needs_target": needs,
                     "order": 1 + int(needs)})
    for a in f["actions"]:
        if a.get("tkind") != "summon" or "HAND" not in _upper(a.get("zones")):
            continue
        if not any(m.get("op") == "summon_self" for m in a.get("moves") or ()):
            continue
        opts.append({"steps": [{"op": "trigger", "card": cid,
                                "effect": a.get("eid")}],
                     "normal": 0, "needs_target": True, "order": 3,
                     "needs_summon_event": True})
    return opts


def playable(index):
    return [c for c in index.main if body_option(index, c)]


def _combo_sets(cands, k, max_sets=MAX_SETS):
    if k <= 0 or not cands:
        return []
    out = []
    pool = list(cands[:60])
    for ms in itertools.combinations(pool, k):
        out.append(list(ms))
        if len(out) >= max_sets:
            return out
    for ms in itertools.combinations_with_replacement(pool, k):
        if len(set(ms)) == k:
            continue
        out.append(list(ms))
        if len(out) >= max_sets:
            return out
    return out


def material_sets(index, target, play=None, max_sets=MAX_SETS):
    """Enumerate candidate material multisets for an extra-deck target."""
    f = index.feat.get(target) or {}
    spec = f.get("proc_spec") or {}
    kind = f.get("proc")
    play = play if play is not None else playable(index)
    if (spec.get("filter") or {}).get("unmodeled"):
        return []
    if kind == "xyz":
        lv, cnt = spec.get("level"), spec.get("count")
        if not isinstance(lv, int) or not isinstance(cnt, int):
            return []
        ms = [c for c in play if index.matches(c, spec.get("filter") or {})
              and C.level(c) == lv]
        return _combo_sets(ms, cnt, max_sets)
    if kind == "link":
        rating = C.level(target)
        mn = int(spec.get("min") or 1)
        mx = int(spec.get("max") or rating or mn)
        ms = [c for c in play if index.matches(c, spec.get("filter") or {})]
        out = []
        for k in range(mn, min(mx, rating, 5) + 1):
            for combo in _combo_sets(ms, k, max_sets):
                if _link_rating_ok(combo, rating):
                    out.append(combo)
                    if len(out) >= max_sets:
                        return out
        return out
    if kind == "synchro":
        lv = C.level(target)
        f_t = spec.get("filter") or {}
        f_n = spec.get("non_tuner_filter") or {}
        nmin = int(spec.get("non_tuner_min") or 1)
        tuners = [c for c in play if C.is_tuner(c) and index.matches(c, f_t)]
        non = [c for c in play if not C.is_tuner(c) and index.matches(c, f_n)]
        out = []
        for t in tuners:
            for k in range(nmin, 4):
                for combo in _combo_sets(non, k, max_sets):
                    if C.level(t) + sum(C.level(c) for c in combo) == lv:
                        out.append([t] + combo)
                        if len(out) >= max_sets:
                            return out
        return out
    if kind in ("fusion", "contact_fusion"):
        parts = spec.get("parts") or []
        lists = []
        for p in parts:
            flt = p.get("filter") or {}
            ms = [c for c in play if index.matches(c, flt)]
            lists.append(ms * int(p.get("count") or 1))
        if not lists:
            return []
        out = []
        for combo in itertools.product(*lists):
            out.append(list(combo))
            if len(out) >= max_sets:
                break
        return out
    return []


def _link_rating_ok(combo, rating):
    links = [C.level(c) for c in combo if C.type_bits(c) & C.TYPE_LINK]
    if not links:
        return len(combo) == rating
    base = len(combo) - len(links) + sum(1 for _ in links)
    for r in links:
        base += (r - 1)
        if base == rating:
            return True
    return sum([len(combo) - len(links)] + links) == rating or len(combo) == rating
