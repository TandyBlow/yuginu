"""Axis component extraction and Mathmech budget compression analysis."""
from collections import Counter

from experiments.circular_v2.r253 import prob as P3
from . import paths as P, profile as PR

KEY_CARDS = [("圆武", 36521307), ("径武", 17946349), ("减武", 16360142),
             ("西格玛", 27182739), ("挖矿", 57160136)]
BUDGETS = [5, 8, 10, 12, 15, 16, 20]
CONSTRUCTED = "zhanji_r25_40_15.ydk"


def extract_axis_components(axis):
    """Split axis cards into essential / substitutable / optional roles."""
    m = axis.get("meta") or {}
    kind = m.get("kind")
    cards = set(axis["cards"])
    essential, substitutable, optional = set(), set(), set()
    if kind in ("conditional_chain", "search_entry_chain"):
        essential.add(int(m.get("enabler") or m.get("searcher")))
        targets = set(int(t) for t in m.get("targets") or ())
        if len(targets) == 1:
            essential |= targets
        else:
            substitutable |= targets
        optional |= cards - essential - substitutable
    elif kind == "attribute_reveal_network":
        consumers = set(int(c) for c in m.get("consumers") or ())
        providers = set(int(c) for c in m.get("providers") or ())
        essential |= consumers
        substitutable |= providers - consumers
        optional |= cards - essential - substitutable
    elif kind == "extra_material_hyperedge":
        essential.add(int(m["target"]))
        essential |= set(int(c) for c in m.get("essential_materials") or ())
        substitutable |= set(int(c) for c in
                             m.get("substitutable_materials") or ())
        optional |= cards - essential - substitutable
    elif kind == "solver_xyz_tactic":
        essential.add(int(m["target"]))
        hands = [set(int(c) for c in h) for h in m.get("hands") or ()]
        if hands:
            common = set.intersection(*hands) if len(hands) > 1 else set(
                hands[0])
            essential |= common
            substitutable |= set.union(*hands) - common
        optional |= cards - essential - substitutable
    else:
        optional |= cards
    return {"axis_id": axis["id"], "kind": kind,
            "essential": sorted(essential),
            "substitutable": sorted(substitutable),
            "optional": sorted(optional)}


def _load_budgets():
    raw = P.read_json(P.R253_OUT / "results_exp_b.json")
    by_b = {}
    for row in raw.get("budgets") or ():
        b = int(row["budget"])
        by_b.setdefault(b, {})[row.get("mode")] = row
    return raw, by_b


def _eval_deck(deck, tactics):
    return P3.evaluate(Counter(int(x) for x in deck["main"]),
                       Counter(int(x) for x in deck["extra"]), tactics,
                       per_tactic=True)


def _compact_eval(res):
    return {k: res.get(k) for k in
            ("n_active_tactics", "probability", "numerator", "denominator",
             "n_classes", "n_multisets", "overlap_weight", "unique_weight",
             "failure_breakdown", "weight_sum_ok")}


def mathmech_compression():
    raw, by_b = _load_budgets()
    db = P.read_json(P.TACTICS_DB)
    tactics = db.get("tactics") or []
    out_rows = []
    for b in BUDGETS:
        row = (by_b.get(b) or {}).get("le") or (by_b.get(b) or {}).get("eq")
        ydk = P.R253_OUT / ("budget_le_%02d.ydk" % b)
        deck = P.read_ydk(ydk) if ydk.exists() else None
        counts = Counter(int(x) for x in deck["main"]) if deck else {}
        ev = _eval_deck(deck, tactics) if deck else None
        key_counts = {name: counts.get(cid, 0) for name, cid in KEY_CARDS}
        x = row.get("x") if row else None
        row_out = {
            "budget": b,
            "x_vector": x,
            "x_names": {name: (x[i] if x else None)
                        for i, (name, _c) in enumerate(KEY_CARDS)},
            "ydk": ydk.name if ydk.exists() else None,
            "ydk_counts": key_counts,
            "ydk_matches_x": bool(x and [key_counts[n] for n, _ in
                                         KEY_CARDS] == list(x)),
            "slots": row.get("slots") if row else None,
            "s_eq": row.get("s_eq") if row else None,
            "s_m": row.get("s_m") if row else None,
            "probability_r253": row.get("probability") if row else None,
            "numerator_r253": row.get("numerator") if row else None,
            "denominator_r253": row.get("denominator") if row else None,
            "active_tactics_r253": row.get("n_active_tactics") if row else None,
            "verified_tactics_r253": row.get("n_active_verified")
            if row else None,
            "tie_count": row.get("tie_count") if row else None,
            "tied_configs": (row.get("tied_configs") or [])[:6]
            if row else [],
            "new_tactics_count": row.get("new_tactics_count") if row else None,
            "new_tactics": row.get("new_tactics") if row else None,
            "independent_eval": _compact_eval(ev) if ev else None,
            "prob_match_r253": bool(
                ev and row and abs(ev["probability"] -
                                   float(row.get("probability") or 0)) < 1e-9),
            "ratio_to_slots": ({n: (round(x[i] / row["slots"], 4)
                                    if row.get("slots") else None)
                                for i, (n, _c) in enumerate(KEY_CARDS)}
                               if x else None),
        }
        out_rows.append(row_out)
    full = {}
    for name, path in (("r23_zhanji", P.R23_DECKS / "zhanji.ydk"),
                       ("constructed", P.V5_DECKS / CONSTRUCTED
                        if hasattr(P, "V5_DECKS") else
                        P.V2 / "r25_results" / "decks" / CONSTRUCTED)):
        if path.exists():
            d = P.read_ydk(path)
            full[name] = {
                "path": str(path), "main": len(d["main"]),
                "key_counts": {n: Counter(d["main"]).get(c, 0)
                               for n, c in KEY_CARDS},
                "evaluation": _compact_eval(_eval_deck(d, tactics))}
    claims = []
    for b in range(10, 19):
        row = (by_b.get(b) or {}).get("le") or (by_b.get(b) or {}).get("eq")
        actual = int(row["x"][1]) if row else None
        claims.append({"budget": b, "reported_in_round253": 1,
                       "actual_x_jingwu": actual,
                       "mismatch": actual != 1,
                       "x": row.get("x") if row else None})
    return {
        "schema": "r254_mathmech_compression_v1",
        "tactics_db_version": db.get("version"),
        "n_tactics": len(tactics),
        "budgets": out_rows, "full_decks": full,
        "r253_jingwu_claim_check": {
            "claim": "径武 stays 1 from B=10 to B=18",
            "rows": claims,
            "mismatched_budgets": [c["budget"] for c in claims
                                   if c["mismatch"]],
            "correct_summary": "径武=1 at B=10..12; =2 at B=13..15; "
                               "=3 at B=16..20"},
        "key_card_names": [{"name": n, "cid": c, "card": PR.P.name(c)}
                           for n, c in KEY_CARDS],
    }
