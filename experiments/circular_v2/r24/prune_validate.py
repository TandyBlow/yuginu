"""Validate conservative dominance pruning on small exhaustive toy cases."""
from collections import Counter

from . import dominance as DOM
from . import toy as T
from . import toy_state as TS
from . import virtual_cards as VC

C = VC.CIDS
CHECK_FEATURES = ("terminal", "pending", "szone", "removed", "hand", "field",
                  "grave", "locks", "normal_slots", "extra_consumed",
                  "deck_consumed")


def _counts(tup):
    return Counter(tup)


def toy_outcome(st, init):
    cids = lambda z: [c for _, c in getattr(st, z)]
    deck_used, extra_used = {}, {}
    ic, ec = _counts(init["deck"]), _counts(init["extra"])
    dc, xc = _counts(st.deck), _counts(st.extra)
    for c, n in ic.items():
        if n - dc.get(c, 0) > 0:
            deck_used[c] = n - dc.get(c, 0)
    for c, n in ec.items():
        if n - xc.get(c, 0) > 0:
            extra_used[c] = n - xc.get(c, 0)
    acts = T.actions(st)
    hand = cids("hand")
    usable = len({a[1] for a in acts if a[0] in ("ns", "effect", "set")
                  and any(u == a[1] for u, _ in st.hand)})
    return {
        "remaining_hand": [{"cid": c} for c in hand],
        "field": [{"cid": c} for c in cids("field")],
        "grave": cids("grave"), "szone": cids("szone"), "removed": [],
        "field_empty": not st.field, "grave_empty": not st.grave,
        "locks": sorted(st.locks), "extra_consumed": extra_used,
        "deck_consumed": deck_used,
        "interaction_count": 1 if T.terminal_potential(st) else 0,
        "usable_hand_count": usable,
        "cap_count": len(acts),
        "normal_slots": T.normal_slots(st),
        "hand_count": len(hand), "field_count": len(st.field),
        "extra_count_left": len(st.extra), "deck_total": len(st.deck),
        "pending": len(st.pending),
        "terminal": T.terminal_potential(st),
        "toy_sig": T.signature(st),
    }


def _better_feature(b, a):
    """Features on which b beats a (a claimed to dominate b)."""
    bad = []
    if b["terminal"] and not a["terminal"]:
        bad.append("terminal")
    if b["pending"] > a["pending"]:
        bad.append("pending")
    for k in ("szone", "removed"):
        if not DOM._superset(a.get(k, []), b.get(k, [])):
            bad.append(k)
    if not DOM._superset([h["cid"] for h in a["remaining_hand"]],
                         [h["cid"] for h in b["remaining_hand"]]):
        bad.append("hand")
    if not DOM._superset([f["cid"] for f in a["field"]],
                         [f["cid"] for f in b["field"]]):
        bad.append("field")
    if not DOM._superset(a["grave"], b["grave"]):
        bad.append("grave")
    if not set(a["locks"]) <= set(b["locks"]):
        bad.append("locks")
    if a["normal_slots"] < b["normal_slots"]:
        bad.append("normal_slots")
    for k in ("extra_consumed", "deck_consumed"):
        if not DOM._consumed_le(a[k], b[k]):
            bad.append(k)
    if b["field_empty"] and not a["field_empty"]:
        bad.append("field_empty")
    if b["grave_empty"] and not a["grave_empty"]:
        bad.append("grave_empty")
    return bad


def _scenarios():
    base = [C["S_NS_SEARCH"], C["S_NS_SEARCH"], C["S_NS_SUMMON"],
            C["S_SS_EMPTY"], C["S_SS_FREE"], C["EXT_FIELD"], C["BODY"],
            C["BODY"], C["TERM_TRAP"], C["HANDTRAP"], C["D_A"], C["D_B"],
            C["D_B_USE"], C["D_DISCARD"]] + [C["BODY"]] * 4
    return [
        ("ns_or_ss_empty", base, [C["S_NS_SEARCH"], C["S_SS_EMPTY"],
                                  C["BODY"], C["HANDTRAP"], C["TERM_TRAP"]],
         []),
        ("d_a_d_b", base + [C["D_B"], C["D_B_USE"]],
         [C["D_A"], C["BODY"], C["BODY"], C["BODY"], C["BODY"]], []),
        ("ext_field", base, [C["EXT_FIELD"], C["S_SS_FREE"], C["BODY"],
                             C["TERM_TRAP"], C["HANDTRAP"]], []),
    ]


def validate(max_states=160, depth=3, budget=700):
    rows, counterexamples = [], []
    pair_total = 0
    for name, main, hand, extra in _scenarios():
        try:
            st0 = T.start(main, hand, extra)
            res = T.reach(st0, depth=depth, budget=budget)
        except Exception as exc:
            rows.append({"scenario": name, "error": repr(exc)})
            continue
        init = {"deck": list(st0.deck), "extra": list(st0.extra)}
        outs = [toy_outcome(s, init) for s in res["states"][:max_states]]
        dropped, kept = 0, 0
        for i, b in enumerate(outs):
            doms = [a for j, a in enumerate(outs)
                    if i != j and DOM.dominates(a, b)[0]]
            if doms:
                dropped += 1
                a = doms[0]
                bad = _better_feature(b, a)
                if bad:
                    counterexamples.append({
                        "scenario": name, "dropped_index": i,
                        "better_features": bad,
                        "dropped_sig": str(b["toy_sig"])[:200],
                        "dominator_sig": str(a["toy_sig"])[:200]})
            else:
                kept += 1
        pair_total += sum(1 for i, b in enumerate(outs)
                          for j, a in enumerate(outs)
                          if i != j and DOM.dominates(a, b)[0])
        rows.append({"scenario": name, "states": len(res["states"]),
                     "sampled": len(outs), "nodes": res["nodes"],
                     "truncated": res["truncated"],
                     "dropped_states": dropped, "kept_states": kept,
                     "frontier": len(DOM.pareto_frontier(outs))})
    return {"scenarios": rows, "pairs_dominated": pair_total,
            "counterexamples": counterexamples,
            "passed": not counterexamples,
            "note": "dominance(a,b) must never drop a state with a feature "
                    "absent in its dominator"}


if __name__ == "__main__":
    VC.register()
    try:
        r = validate()
    finally:
        VC.cleanup()
    for s in r["scenarios"]:
        print(s)
    print("pairs", r["pairs_dominated"], "counterexamples",
          len(r["counterexamples"]), "passed", r["passed"])
    for c in r["counterexamples"][:3]:
        print(c["scenario"], c["better_features"])
