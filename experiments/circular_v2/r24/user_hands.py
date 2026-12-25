"""User construction-theory hands A-E and variations over virtual cards."""
import time

from . import capability_set as CS
from . import conflicts as CF
from . import counterfactual as CFT
from . import model as MD
from . import paths
from . import solver as SV
from . import usage as US
from . import virtual_cards as VC
from . import virtual_scenarios as VS

B = VC.CIDS["BODY"]
T = VC.CIDS["TERM_TRAP"]
GROUP_OF = {"G_A": "A", "G_B": "B", "G_C": "C", "G_D": "D", "G_E": "E",
            "G6": "A_var", "G7": "A_var", "G8": "B_var", "G9": "D_var",
            "G10": "E_var"}


def _deck_for(hand, term_copies=6):
    main = list(hand) + [T] * int(term_copies) + [B] * 8
    return VC.deck(main, name="r24_user_hand")


def run_hand(name, spec, depth=4, budget=150, cf_depth=3, cf_budget=60,
             solver=None, do_cf=True):
    hand = [int(x) for x in spec["hand"]]
    ow = bool(spec.get("opp_window"))
    deck = _deck_for(hand, spec.get("term_copies", 6))
    opts = {"opp_field": [B]} if ow else None
    st = MD.build_state(deck, hand, opts)
    sv = solver or SV.Solver(choice_cap=2)
    res = sv.dfs(st, depth=depth, budget=budget)
    conf = CF.analyze(st, solver=sv)
    outs = CS.capability_set(res, st)
    best = max(outs, key=lambda o: (o["cap_count"], -o["depth"])) if outs \
        else None
    usage = US.analyze_usage(res, st, max_records=8)
    cf = None
    if do_cf:
        c = CFT.analyze_hand(deck, hand, opts=opts, depth=cf_depth,
                             budget=cf_budget, choice_cap=1)
        cf = {"minimal_winning": c["minimal_winning"],
              "shapley_cap": c["shapley"]["cap_count"],
              "card_summary": c["card_summary"],
              "negative_deltas": c["negative_deltas"]}
    parts = name.split("_")
    prefix = (parts[0] + "_" + parts[1]) if parts[1] in (
        "A", "B", "C", "D", "E") else parts[0]
    return {
        "name": name, "group": GROUP_OF.get(prefix, prefix),
        "hand": hand, "opp_window": ow, "nodes": res["nodes"],
        "truncated": res["truncated"], "outcomes": len(outs),
        "max_field": max((o["field_count"] for o in outs), default=0),
        "terminal_reachable": any(o["interaction_count"] > 0 for o in outs),
        "retained_handtrap_max": max(
            (o["retained_handtrap_count"] for o in outs), default=0),
        "usable_hand_max": max((o["usable_hand_count"] for o in outs),
                               default=0),
        "normal_slots_max": max((o["normal_slots"] for o in outs),
                                default=0),
        "best_outcome": None if not best else {
            "depth": best["depth"], "cap_count": best["cap_count"],
            "field_count": best["field_count"],
            "remaining_hand": [h["name"] for h in best["remaining_hand"]],
            "retained_handtraps": best["retained_handtrap_count"],
            "usable_hand_count": best["usable_hand_count"],
            "normal_slots": best["normal_slots"],
            "locks": best["locks"], "status": best["status"]},
        "conflict_types": sorted(conf["by_type"]),
        "conflicts": [{"type": x["type"],
                       "resource": x["contested_resource"],
                       "genuine": x["genuine_incompatibility"]}
                      for x in conf["conflicts"]],
        "usage": usage["entities"], "counterfactual": cf,
    }


def run():
    t0 = time.perf_counter()
    VC.register()
    rows = []
    try:
        for name, spec in VS.USER_HAND_SPECS.items():
            sp = dict(spec)
            if name.startswith("G8"):
                sp["term_copies"] = 2
            rows.append(run_hand(name, sp))
    finally:
        VC.cleanup()
    by_group = {}
    for r in rows:
        by_group.setdefault(r["group"], []).append({
            "name": r["name"], "retained_handtrap_max":
            r["retained_handtrap_max"], "max_field": r["max_field"],
            "usable_hand_max": r["usable_hand_max"],
            "conflict_types": r["conflict_types"]})
    out = {"schema": "r24_user_hands_v1", "hands": rows,
           "by_group": by_group,
           "note": "virtual-card proxy hands for the user's A/B/C/D/E "
                   "construction theory; no composite score",
           "elapsed_s": round(time.perf_counter() - t0, 3)}
    paths.write_json(paths.OUT / "user_hands_r24.json", out)
    return out


if __name__ == "__main__":
    d = run()
    for r in d["hands"]:
        print(r["name"], "field", r["max_field"],
              "ret_ht", r["retained_handtrap_max"], "usable",
              r["usable_hand_max"], "conf", r["conflict_types"],
              "cf_min", (r["counterfactual"] or {}).get("minimal_winning", {})
              .get("terminal_interaction"))
    print(d["elapsed_s"])
