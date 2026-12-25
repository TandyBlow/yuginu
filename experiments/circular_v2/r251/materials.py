"""Material solver for extra-deck summon procedures (link/xyz/synchro/fusion/ritual)."""
from itertools import combinations

from . import cards as C
from . import filters as F
from . import procedures as P

_META_CACHE = {}


def _m(cid):
    if cid not in _META_CACHE:
        m = C.meta(cid)
        _META_CACHE[cid] = dict(m, code=cid, id=cid)
    return _META_CACHE[cid]


def _ok(entry, filt, target):
    if int(entry["cid"]) == int(target):
        return False
    filt = filt or {}
    if "IsSummonType" in (filt.get("unmodeled") or ()):
        if not entry.get("normal"):
            return False
    return F.match(_m(int(entry["cid"])), filt)


def _link_values(entries, rating):
    """Can entries (all link monsters or not) sum to target link rating?"""
    possible = {0}
    for e in entries:
        cid = int(e["cid"])
        vals = [1]
        if C.type_bits(cid) & C.TYPE_LINK:
            lr = C.level(cid)
            if lr > 1:
                vals.append(lr)
        possible = {s + v for s in possible for v in vals if s + v <= rating}
    return rating in possible


def _combos(cands, lo, hi, limit=4):
    out = []
    n = len(cands)
    for k in range(max(0, lo), min(hi, n) + 1):
        for idx in combinations(range(n), k):
            out.append([cands[i] for i in idx])
            if len(out) >= limit:
                return out
    return out


def _xyz(spec, pool, target, limit):
    lv = spec.get("level")
    cnt = spec.get("count")
    filt = spec.get("filter") or {}
    if not isinstance(lv, int) or not isinstance(cnt, int):
        return {"legal": None, "unmodeled": ["xyz_args_unresolved"]}
    cands = [e for e in pool if C.level(int(e["cid"])) == lv
             and _ok(e, filt, target)]
    out = _combos(cands, cnt, cnt, limit)
    return {"legal": bool(out), "combinations": out,
            "candidate_count": len(cands), "unmodeled": []}


def _link(spec, pool, target, limit):
    rating = C.level(target)
    if not rating:
        return {"legal": None, "unmodeled": ["link_rating_missing"]}
    mn = spec.get("min") or 1
    mx = spec.get("max") or rating
    filt = spec.get("filter") or {}
    cands = [e for e in pool if _ok(e, filt, target)]
    out = []
    for combo in _combos(cands, mn, min(mx, 6), 64):
        if _link_values(combo, rating):
            out.append(combo)
            if len(out) >= limit:
                break
    return {"legal": bool(out), "combinations": out,
            "candidate_count": len(cands), "unmodeled": list(spec.get("unmodeled") or [])}


def _synchro(spec, pool, target, limit):
    need = C.level(target)
    if not need:
        return {"legal": None, "unmodeled": ["synchro_level_missing"]}
    mf = spec.get("filter") or {}
    nf = spec.get("non_tuner_filter") or {}
    mn = spec.get("non_tuner_min") or 1
    tuners = [e for e in pool if C.is_tuner(int(e["cid"])) and _ok(e, mf, target)]
    non = [e for e in pool if not C.is_tuner(int(e["cid"])) and _ok(e, nf, target)]
    out = []
    for t in tuners:
        tl = C.level(int(t["cid"]))
        for combo in _combos(non, mn, 5, 64):
            if tl + sum(C.level(int(x["cid"])) for x in combo) == need:
                out.append([t] + combo)
                if len(out) >= limit:
                    return {"legal": True, "combinations": out,
                            "candidate_count": len(tuners) + len(non),
                            "unmodeled": list(spec.get("unmodeled") or [])}
    return {"legal": bool(out), "combinations": out,
            "candidate_count": len(tuners) + len(non),
            "unmodeled": list(spec.get("unmodeled") or [])}


def _part_ok(e, part, target):
    if part.get("codes"):
        return int(e["cid"]) in [int(x) for x in part["codes"] if x]
    return _ok(e, part.get("filter") or {}, target)


def _fusion(spec, pool, target, limit):
    parts = spec.get("parts") or []
    if not parts:
        return {"legal": None, "unmodeled": ["fusion_parts_missing"]}
    slots = []
    for part in parts:
        cnt = part.get("count") or 1
        slots.extend([part] * int(cnt))
    out = []

    def bt(i, chosen, used):
        if len(out) >= limit:
            return
        if i == len(slots):
            out.append(list(chosen))
            return
        for j, e in enumerate(pool):
            if j in used:
                continue
            if _part_ok(e, slots[i], target):
                bt(i + 1, chosen + [e], used | {j})

    if len(slots) <= 6:
        bt(0, [], frozenset())
    return {"legal": bool(out), "combinations": out,
            "candidate_count": len(pool),
            "unmodeled": list(spec.get("unmodeled") or [])}


def _ritual(spec, pool, target, limit):
    need = C.level(target)
    filt = spec.get("filter") or {}
    mode = spec.get("mode") or "greater"
    cands = [e for e in pool if _ok(e, filt, target)]
    out = []
    for combo in _combos(cands, 1, 5, 128):
        total = sum(C.level(int(x["cid"])) for x in combo)
        if (mode == "greater" and total >= need) or \
                (mode == "equal" and total == need):
            out.append(combo)
            if len(out) >= limit:
                break
    return {"legal": bool(out), "combinations": out,
            "candidate_count": len(cands),
            "unmodeled": ["ritual_spell_required"]}


def _contact(spec, pool, target, limit):
    filt = spec.get("filter") or {}
    cands = [e for e in pool if _ok(e, filt, target)]
    out = [[e] for e in cands[:limit]]
    return {"legal": bool(out), "combinations": out,
            "candidate_count": len(cands),
            "unmodeled": ["contact_fusion_count", "contact_fusion_op"]}


def check(target, pool, limit=4, spec=None):
    """Check whether pool can supply materials for a legal summon of target."""
    spec = spec or P.procedure(int(target))
    kind = spec.get("kind")
    handlers = {"xyz": _xyz, "link": _link, "synchro": _synchro,
                "fusion": _fusion, "ritual": _ritual,
                "contact_fusion": _contact}
    fn = handlers.get(kind)
    if fn is None:
        return {"legal": None, "combinations": [], "candidate_count": 0,
                "unmodeled": list(spec.get("unmodeled") or [kind or "none"]),
                "kind": kind, "source": spec.get("source")}
    res = fn(spec, list(pool), int(target), limit)
    res["kind"] = kind
    res["source"] = spec.get("source")
    res["requires_spell"] = kind in ("fusion", "ritual")
    return res


def pool_from_state(state, zones=("field",)):
    out = []
    for z in zones:
        items = state.get(z) or []
        if isinstance(items, dict):
            for cid, n in items.items():
                out.extend([{"cid": int(cid), "zone": z}] * int(n))
        else:
            for x in items:
                out.append(dict(x, zone=z))
    return out
