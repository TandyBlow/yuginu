"""Shared experiment helpers: DB loading, class lists and sweeps."""
from . import deck as D
from . import paths as P
from . import sweep as SW

CLASS5 = list(D.CANDIDATES_5) + [D.EQUATION, D.MAGE, D.FILLER_PROXY]
CLASS6 = list(D.CANDIDATES_5) + [D.ADDON, D.EQUATION, D.MAGE,
                                 D.FILLER_PROXY]
SUPPORT_CIDS = (D.EQUATION, D.MAGE)

_CACHE = {}


def load_db(name="tactics_db.json"):
    return P.read_json(name)


def get_sweep(tactics, class_cids, db_version="x"):
    key = (db_version, tuple(class_cids))
    if key not in _CACHE:
        dup = [i for i, c in enumerate(class_cids)
               if int(c) != D.FILLER_PROXY]
        _CACHE[key] = SW.Sweep(tactics, class_cids,
                               extra_c={D.TARGET: 1}, dup_idx=dup)
    return _CACHE[key]


def row_of(x, s_eq, s_m, class_cids, sw):
    xd = {c: x[i] for i, c in enumerate(D.CANDIDATES_5)}
    if len(x) > 5:
        xd[D.ADDON] = x[5]
    sup = {D.EQUATION: s_eq, D.MAGE: s_m}
    vec = D.deck_class_vector(xd, sup, class_cids)
    r = sw.evaluate(vec)
    fb = r["failure_breakdown"]
    dm = fb.get("hand_satisfied_deck_missing", 0)
    hm = fb.get("hand_pattern_miss", 0)
    pattern = (r["numerator"] + dm) / r["denominator"] if r["denominator"] else 0.0
    return {
        "x": list(x), "s_eq": int(s_eq), "s_m": int(s_m),
        "slots": sum(x) + int(s_eq) + int(s_m),
        "numerator": r["numerator"], "denominator": r["denominator"],
        "probability": r["probability"], "pattern_probability": pattern,
        "pattern_numerator": r["numerator"] + dm,
        "deck_missing_weight": dm, "hand_miss_weight": hm,
        "overlap_weight": r["overlap_weight"],
    }


def x_tuple_from_dict(xd, with_addon=False):
    out = [int(xd.get(c, 0)) for c in D.CANDIDATES_5]
    if with_addon:
        out.append(int(xd.get(D.ADDON, 0)))
    return tuple(out)


def x_dict(x):
    d = {c: int(x[i]) for i, c in enumerate(D.CANDIDATES_5)}
    if len(x) > 5:
        d[D.ADDON] = int(x[5])
    return d


def max_row(rows, key="probability"):
    best = None
    for r in rows:
        if best is None or (r[key], -r["slots"]) > (best[key], -best["slots"]):
            best = r
    return best
