"""P0 audit of R25 targetless discovery (problems A-E)."""
import time

from experiments.circular_v2.r25 import discover_plan as DP

from . import paths as P
from . import status as ST


def _strip(res):
    modes = res.get("modes") or {}
    c = modes.get("C") or {}
    best = c.get("best") or {}
    return {"reached": c.get("reached"), "nodes": c.get("nodes"),
            "budget_exhausted": c.get("budget_exhausted"),
            "steps": len(best.get("steps") or []),
            "step_types": [s.get("type") for s in (best.get("steps") or [])],
            "independent": c.get("constraints", {}).get(
                "independent_effect_units")
            if isinstance(c.get("constraints"), dict) else None,
            "providers": len(c.get("providers") or []),
            "elapsed_s": c.get("elapsed_s")}


def _reversed_children(orig):
    def children(s, score_fn, allow_extra=True, protect=()):
        out = orig(s, score_fn, allow_extra, protect)
        return list(reversed(out))
    return children


def run():
    t0 = time.time()
    zdeck = P.read_ydk(P.R25_OUT / "decks" / "zhanji_r25_40_15.ydk")
    ydeck = P.read_ydk(P.R25_OUT / "decks" / "yaosheng_r25_40_15.ydk")
    five = [36521307, 27182739, 17946349, 87804365, 74652966]
    single = [36521307, 14558127, 23434538, 59438930, 42141493]
    out = {"schema": "r251_r25_audit_v1", "target_units_ablation": {},
           "ordering_ablation": {}, "reached_counterexamples":
           ST.counterexamples()}
    for label, deck, hand in (("zhanji_five_card_combo", zdeck, five),
                              ("zhanji_yuuwu_single", zdeck, single),
                              ("yaosheng_huashi_single", ydeck,
                               [13597785, 14558127, 23434538, 59438930,
                                42141493])):
        rows = {}
        for tu in (1, 2, 3, 4, 6):
            res = DP.discover(deck, hand, target_units=tu, budget=500,
                              modes=("C",))
            rows[str(tu)] = _strip(res)
        out["target_units_ablation"][label] = rows
    orig = DP._children
    base = _strip(DP.discover(zdeck, five, target_units=6, budget=500,
                              modes=("C",)))
    DP._children = _reversed_children(orig)
    try:
        rev = _strip(DP.discover(zdeck, five, target_units=6, budget=500,
                                 modes=("C",)))
    finally:
        DP._children = orig
    out["ordering_ablation"]["zhanji_five_card_combo"] = {
        "original": base, "reversed_children": rev}
    out["elapsed_s"] = round(time.time() - t0, 2)
    return out
