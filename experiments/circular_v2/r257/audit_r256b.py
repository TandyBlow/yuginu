"""R25.6 audit part B: copy counts, route duplication, coverage bias, lexicographic."""
from collections import Counter
from math import comb

from experiments.circular_v2.r256 import eval_sem as ES, eval_slots as ES2
from experiments.circular_v2.r256 import deckspace as DS, paths as P256, search as SR

from . import audit_copy_counts as ACC
from . import audit_helpers as AH


def _endpoint(t):
    g = t.get("goal") or {}
    es = tuple(sorted(int(s.get("cid") if s.get("k") == "named"
                            else s.get("source_cid"))
                      for s in (t.get("E") or ())
                      if (s.get("cid") if s.get("k") == "named"
                          else s.get("source_cid")) is not None))
    return (g.get("target"), g.get("goal_level"), g.get("granted_by"),
            g.get("material_card"), es)


def _hand_hits(hand, classes, pre):
    counts = [c["count"] for c in classes]
    h = [0] * len(classes)
    for c in hand:
        found = None
        for i, cl in enumerate(classes):
            if c in cl["cids"]:
                found = i
                break
        if found is None:
            return None
        h[found] += 1
    rem = tuple(counts[i] - h[i] for i in range(len(classes)))
    hits = [ti for ti, p in enumerate(pre)
            if ES2.alloc(p["H"], h) and ES2.alloc(p["D"], rem)]
    return hits


def exp_route_duplicates():
    pool, sem, tactics, rules = AH.load_small()
    rr, main, extra = AH.counts_from_run("exp_A_target_laplace")
    active = ES2.active_tactics(tactics, Counter(extra))
    classes, pre, _ = ES2.build_classes(main, active, sem=sem)
    counts = [c["count"] for c in classes]
    hands = ES2.enumerate_hands(counts, 5)
    denom = sum(w for _, w in hands)
    exp_hits = exp_sig = 0.0
    multi_same_sig = 0
    sig_by_ti = [_endpoint(p["tactic"]) for p in pre]
    for h, w in hands:
        rem = tuple(counts[i] - h[i] for i in range(len(classes)))
        hits = [ti for ti, p in enumerate(pre)
                if ES2.alloc(p["H"], h) and ES2.alloc(p["D"], rem)]
        exp_hits += len(hits) * w
        sigs = {sig_by_ti[ti] for ti in hits}
        exp_sig += len(sigs) * w
        if len(hits) > len(sigs):
            multi_same_sig += w
    groups = {}
    for i, p in enumerate(pre):
        groups.setdefault(str(sig_by_ti[i]), []).append(p["tactic"]["id"])
    example_hand = [36521307, 16360142, 17946349, 3723262, 13090893]
    hits = _hand_hits(example_hand, classes, pre) or []
    return {
        "expected_routes": round(exp_hits / denom, 6),
        "expected_distinct_endpoint_signatures": round(exp_sig / denom, 6),
        "ratio": round((exp_hits / exp_sig) if exp_sig else 0.0, 4),
        "prob_hands_with_same_endpoint_repeat": round(multi_same_sig / denom, 6),
        "tactics_per_endpoint": {k: v for k, v in groups.items() if len(v) > 1},
        "example_hand": example_hand,
        "example_hits": [pre[ti]["tactic"]["id"] for ti in hits],
        "example_distinct_endpoints": len({sig_by_ti[ti] for ti in hits}),
        "note": "endpoint signature = (goal target, level, granted_by, material, E); "
                "R25.6 never computes successor states, so count is witness count",
    }


def exp_coverage_bias():
    pool, sem, tactics, rules = AH.load_small()
    human = P256.read_ydk(P256.R25_DECKS / "zhanji_r25_40_15.ydk")
    hm, he = Counter(human["main"]), Counter(human["extra"])
    mains, extras = set(DS.main_cids(pool)), set(DS.extra_cids(pool))
    ae = P256.read_json(P256.OUT / "experiments" / "exp_analysis_extra.json")
    hv = ae["human_zhanji"]["vec"]
    sem2 = {c: ES.card_sem(c) for c in sorted(set(hm) | set(he))}
    hs = Counter({c: n for c, n in hm.items()
                  if (sem2[c] or {}).get("hand_trap")})
    miss = [c for c in hm if not (sem2[c] or {}).get("hand_trap")
            and c == 10045474]
    support = [t["id"] for t in tactics if DS.tactic_support(hm, t)]
    extra_ok = [t["id"] for t in tactics if all(
        int(s.get("cid") if s.get("k") == "named" else s.get("source_cid"))
        in he for s in (t.get("E") or ())
        if (s.get("cid") if s.get("k") == "named" else s.get("source_cid")) is not None)]
    brick_rows = [(c, n, P256.name(c), sem2[c]["brick"],
                   sem2[c]["unidentified"], sem2[c]["hand_trap"])
                  for c, n in sorted(hm.items())
                  if sem2[c]["brick"] or sem2[c]["unidentified"]]
    ht_plus = Counter(hs)
    ht_plus[10045474] = hm[10045474]
    total, k = sum(hm.values()), 5
    p_corr = 1.0 - (comb(total - sum(ht_plus.values()), k) / comb(total, k)
                    if total - sum(ht_plus.values()) >= k else 0)
    return {
        "human_main_copies_in_pool": sum(n for c, n in hm.items() if c in mains),
        "human_main_outside_pool": sorted((c, n, P256.name(c))
                                           for c, n in hm.items() if c not in mains),
        "human_extra_copies_in_pool": sum(n for c, n in he.items() if c in extras),
        "tactics_named_support_in_human": len(support),
        "tactics_with_E_in_human_extra": len(extra_ok),
        "tactics_total": len(tactics),
        "reported_handtrap_prob": round(hv.get("handtrap", 0), 4),
        "handtrap_prob_if_impermanence_counted": round(p_corr, 4),
        "brick_and_unidentified_cards": brick_rows,
        "reported_bricks": round(hv.get("bricks", 0), 4),
        "note": "无限泡影 (10045474) is in the human deck, outside the small pool, "
                "and its semantic flag is hand_trap=False/brick=True",
    }


def exp_lexicographic():
    pool, sem, tactics, rules = AH.load_small()
    groups = {"target": AH.target_ids(tactics)}
    rr, main, extra = AH.counts_from_run("exp_A_target_laplace")
    base_r, base_v = AH.eval_counts(main, extra, tactics, sem, groups)
    m = Counter(main)
    m[14025912] = 2
    m[14558127] = m.get(14558127, 0) + 1
    r2, v2 = AH.eval_counts(m, extra, tactics, sem, groups)
    m3 = Counter(main)
    m3[52354896] = 2
    m3[14558127] = m3.get(14558127, 0) + 1
    r3, v3 = AH.eval_counts(m3, extra, tactics, sem, groups)
    pareto = rr.get("pareto") or []
    trade = None
    if pareto:
        a = max(pareto, key=lambda p: p["vec"].get("target", 0))
        b = max(pareto, key=lambda p: p["vec"].get("handtrap", 0))
        trade = {"best_target_vec": {k: round(a["vec"].get(k, 0), 4)
                                     for k in ("target", "startup", "handtrap",
                                               "routes", "caps")},
                 "best_handtrap_vec": {k: round(b["vec"].get(k, 0), 4)
                                       for k in ("target", "startup", "handtrap",
                                                 "routes", "caps")}}
    return {
        "axes_target": SR.AXES["target"],
        "base": AH.vec_brief(base_v),
        "equation_2_vs_3": {
            "vec_2": AH.vec_brief(v2), "vec_3": AH.vec_brief(base_v),
            "delta": {k: round(base_v[k] - v2[k], 6)
                      for k in ("target", "handtrap", "routes", "startup")}},
        "joubu_2_vs_3": {
            "vec_2": AH.vec_brief(v3), "vec_3": AH.vec_brief(base_v),
            "delta": {k: round(base_v[k] - v3[k], 6)
                      for k in ("target", "handtrap", "routes", "startup")}},
        "pareto_extreme_trade": trade,
        "note": "target is first key in AXES['target']; climb accepts any "
                "lexicographic strict improvement, so tiny target gains trade "
                "against handtrap/robust/routes without compensation",
    }


def run_all():
    return {"copy_counts": ACC.exp_copy_counts(),
            "route_duplicates": exp_route_duplicates(),
            "coverage_bias": exp_coverage_bias(),
            "lexicographic": exp_lexicographic()}
