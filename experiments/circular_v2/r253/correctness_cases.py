"""Synthetic oracle and edge-case checks for R25.3 probability engine."""
from collections import Counter

from . import common as CM
from . import deck as D
from . import oracle as OR
from . import prob as PR
from . import sweep as SW
from . import tactic as T

TARGET = D.TARGET
A, B, C, Dd = 36521307, 16360142, 17946349, 27182739
S, F = 14025912, 126218
E_SLOT = [{"slot": "e0", "zone": "EXTRA", "k": "named", "cid": TARGET}]


def _t(tid, H, Dslots, E=None):
    return {"id": tid, "goal": {"target": TARGET}, "H": H, "D": Dslots,
            "E": E_SLOT if E is None else E, "S": {}, "C": {},
            "R": {"normal_summons": 0, "locks": [], "assumptions": []},
            "A": {"steps": [], "target": TARGET}, "meta": {}}


def synthetic_tactics():
    n = T.named
    anyc = T.match("m0", "HAND", [], "generic")
    return [
        _t("t1", [n("h0", "HAND", A), n("h1", "HAND", B)],
           [n("d0", "DECK", C)]),
        _t("t2", [n("h0", "HAND", A), anyc], []),
        _t("t3", [n("h0", "HAND", A), n("h1", "HAND", C)],
           [n("d0", "DECK", Dd)]),
        _t("t4", [anyc, T.match("m1", "HAND", [], "generic")],
           [n("d0", "DECK", A), n("d1", "DECK", A)]),
        _t("t5", [n("h0", "HAND", Dd), n("h1", "HAND", Dd)], []),
    ]


def _eval_all(vec, ts):
    deck_c = Counter(vec)
    deck_list = list(deck_c.elements())
    o = OR.brute_force(deck_list, Counter({TARGET: 1}), ts)
    p = PR.evaluate(deck_c, Counter({TARGET: 1}), ts)
    classes = sorted(deck_c)
    sw = SW.Sweep(ts, classes, extra_c=Counter({TARGET: 1}))
    s = sw.evaluate([deck_c[c] for c in classes])
    return {
        "deck": {str(k): v for k, v in sorted(deck_c.items())},
        "denominator": o["total"],
        "oracle": o["favorable"], "prob": p["numerator"],
        "sweep": s["numerator"],
        "agree": (o["favorable"] == p["numerator"] == s["numerator"] and
                  p["denominator"] == s["denominator"] == o["total"]),
        "weight_ok": p["weight_sum_ok"] and s["weight_sum_ok"],
        "overlap": p["overlap_weight"],
        "failure_breakdown": p["failure_breakdown"]}


def oracle_checks():
    ts = synthetic_tactics()
    vecs = [
        {A: 2, B: 1, C: 1, Dd: 1, S: 1, F: 6},
        {A: 0, B: 1, C: 1, Dd: 1, F: 9},
        {A: 2, B: 1, C: 0, Dd: 2, F: 7},
        {A: 3, B: 2, C: 2, Dd: 2, F: 3},
        {A: 1, B: 1, C: 1, Dd: 2, F: 7},
        {A: 1, B: 0, C: 0, Dd: 0, F: 11},
    ]
    rows = [_eval_all(v, ts) for v in vecs]
    return {"rows": rows, "all_agree": all(r["agree"] for r in rows)}


def edge_checks():
    ts = synthetic_tactics()
    deck_c = Counter({A: 2, B: 1, C: 1, Dd: 1, S: 1, F: 6})
    hand = [A, B, F, F, F]
    r_unknown = T.feasible(ts[0], deck_c, hand, extra=None)
    r_missing = T.feasible(ts[0], deck_c, hand, extra=Counter())
    r_ok = T.feasible(ts[0], deck_c, hand, extra=Counter({TARGET: 1}))
    hand_ex = [A, B, C, F, F]
    r_ex = T.feasible(ts[0], deck_c, hand_ex, extra=Counter({TARGET: 1}))
    big = Counter({A: 3, B: 3, C: 3, Dd: 3, S: 3, F: 26})
    p41 = PR.evaluate(big, Counter({TARGET: 1}), ts)
    pz = PR.evaluate(Counter({F: 40}), Counter({TARGET: 1}), ts)
    deck_dup = Counter({A: 2, B: 1, C: 1, Dd: 2, S: 1, F: 5})
    sw = SW.Sweep(ts, sorted(deck_dup), extra_c=Counter({TARGET: 1}))
    ev = sw.evaluate([deck_dup[c] for c in sorted(deck_dup)])
    hand_t5 = [Dd, Dd, F, F, F]
    r_t5 = T.feasible(ts[4], deck_dup, hand_t5, extra=Counter({TARGET: 1}))
    db = CM.load_db()
    unverified = [t["id"] for t in db["tactics"]
                  if not t.get("meta", {}).get("engine_verified")]
    no_support = Counter({A: 2, B: 1, Dd: 1, F: 6})
    pm = PR.evaluate(no_support, Counter({TARGET: 1}), [ts[0]])
    pd = PR.evaluate(deck_dup, Counter({TARGET: 1}), [ts[4]])
    po = PR.evaluate(deck_c, Counter({TARGET: 1}), [ts[0], ts[1]])
    return {
        "extra_none_status": r_unknown["status"],
        "extra_empty_status": r_missing["status"],
        "normal_ok_status": r_ok["status"],
        "exhausted_status": r_ex["status"],
        "exhausted_reasons": r_ex["reasons"],
        "support_missing_plan": pm["numerator"],
        "support_missing_pattern": pm["numerator"] +
        pm["failure_breakdown"].get("hand_satisfied_deck_missing", 0),
        "support_missing_breakdown": pm["failure_breakdown"],
        "dup_t5_only_num": pd["numerator"],
        "dup_t5_only_den": pd["denominator"],
        "overlap_generic_specific": po["overlap_weight"],
        "deck41_denominator": p41["denominator"],
        "deck41_expected": 749398,
        "deck41_weight_ok": p41["weight_sum_ok"],
        "zero_copy_prob": pz["probability"],
        "zero_copy_num": pz["numerator"],
        "dup_t5_status": r_t5["status"],
        "dup_sweep_num": ev["numerator"],
        "db_n_tactics": len(db["tactics"]),
        "db_unverified": unverified,
    }
