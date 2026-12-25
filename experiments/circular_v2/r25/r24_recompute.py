"""R24.1: recompute R24 hands with layered evidence, never overwrite R24."""
import time

from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r231 import decks as DK

from . import layers as LY
from . import paths
from . import r24_eval_util as U

FOCUS = ("zhanji", "yaosheng")
OTHER = ("hero", "icebarrier_built", "fiendsmith", "labrynth",
         "floowandereeze_built", "dogmatika", "vs")
DEPTH, BUDGET, CHOICE = 2, 60, 1


def _replay_map():
    p = paths.R24_OUT / "engine_replay_r24.json"
    if not p.exists():
        return {}
    d = paths.read_json(p)
    out = {}
    for r in d.get("rows") or ():
        full = (bool(r.get("match", {}).get("matched"))
                and not r["match"].get("missing")
                and not r["match"].get("type_mismatches"))
        out[tuple(int(x) for x in r.get("hand") or ())] = {
            "label": r.get("label"), "full_plan": full,
            "matched": len(r["match"].get("matched") or ()),
            "missing": len(r["match"].get("missing") or ())}
    return out


def _eval(deck, hand, roles, solver, replay, old_row):
    from experiments.circular_v2.r24 import model as MD
    from experiments.circular_v2.r24 import solver as SV
    st = MD.build_state(deck, hand)
    res = solver.dfs(st, depth=DEPTH, budget=BUDGET)
    try:
        legal = len(list(AC.enumerate_actions(st)))
    except Exception:
        legal = res.get("nodes", 0)
    layer = LY.eval_hand_records(res.get("records") or (), hand, roles)
    best = layer.get("best_record") or {}
    rp = replay.get(tuple(int(x) for x in hand))
    row = {
        "hand": [int(x) for x in hand],
        "names": [ID.name(int(x)) for x in hand],
        "legal_actions": legal,
        "legal_action": legal > 0,
        "effect_activation": layer.get("effect_activation", False),
        "resource_conversion": layer.get("resource_conversion", False),
        "follow_up": layer.get("follow_up", False),
        "concrete_terminal_capability": layer.get(
            "concrete_terminal_capability", False),
        "hand_interference": layer.get("hand_interference", False),
        "direct_win": layer.get("direct_win", False),
        "max_concrete_impedance": layer.get("max_concrete_impedance", 0),
        "max_hand_interference": layer.get("max_hand_interference", 0),
        "max_concrete_any": layer.get("max_concrete_any", 0),
        "max_retained_hand": layer.get("max_retained_hand", 0),
        "max_newly_generated": layer.get("max_newly_generated", 0),
        "field_impedance": best.get("field_impedance_units", 0),
        "backrow_impedance": best.get("backrow_impedance_units", 0),
        "grave_impedance": best.get("grave_impedance_units", 0),
        "field_cids": best.get("field_cids", []),
        "backrow_cids": best.get("backrow_cids", []),
        "grave_cids": best.get("grave_cids", []),
        "retained_hand": best.get("retained_hand", []),
        "consumed": best.get("consumed", []),
        "newly_generated": best.get("newly_generated", []),
        "nodes": res.get("nodes"), "records": layer.get("records", 0),
        "search_incomplete": bool((res.get("truncated") or {}).get("budget")
                                  or (res.get("truncated") or {}).get("depth")),
        "known_route_complete": not bool(
            (res.get("truncated") or {}).get("budget")
            or (res.get("truncated") or {}).get("depth")),
        "old_effective": bool(old_row.get("effective")) if old_row else None,
        "old_terminal": bool(old_row.get("terminal")) if old_row else None,
        "engine_confirmed": None,
        "engine_status": "not_replayed",
    }
    if rp:
        row["engine_confirmed"] = rp["full_plan"]
        row["engine_status"] = "replayed_full" if rp["full_plan"] \
            else "replayed_partial"
        row["engine_matched"] = rp["matched"]
        row["engine_missing"] = rp["missing"]
    return row


def run():
    t0 = time.perf_counter()
    real = paths.read_json(paths.R24_OUT / "real_hands_r24.json")
    replay = _replay_map()
    from experiments.circular_v2.r24 import solver as SV
    from experiments.circular_v2.r24 import probability as PB
    sv = SV.Solver(choice_cap=CHOICE)
    out = {"schema": "r25_r24_corrected_v1", "seed": real.get("seed"),
           "config": {"depth": DEPTH, "budget": BUDGET,
                      "choice_cap": CHOICE},
           "natural": {}, "specified": {}, "aggregate": {},
           "specified_aggregate": {}, "probability_audit": {}}
    for name in FOCUS + OTHER:
        deck = DK.load_deck(name)
        roles = PB.static_roles_for_deck(deck)
        rows = []
        for old in real["natural"][name]:
            rows.append(_eval(deck, old["hand"], roles, sv, replay, old))
        out["natural"][name] = rows
        out["aggregate"][name] = U.aggregate(rows)
    for name in FOCUS:
        deck = DK.load_deck(name)
        roles = PB.static_roles_for_deck(deck)
        srows, rows = {}, []
        for sname, old in real["specified"][name].items():
            r = _eval(deck, old["hand"], roles, sv, replay, old)
            srows[sname] = r
            rows.append(r)
        out["specified"][name] = srows
        out["specified_aggregate"][name] = U.aggregate(rows)
    hp = paths.read_json(paths.R24_OUT / "hand_probability_r24.json")
    for name, row in (hp.get("exact") or {}).items():
        m = row.get("metrics") or {}
        agg = out["aggregate"].get(name) or {}
        out["probability_audit"][name] = {
            "static_starter_label_coverage": m.get("any_starter_lower"),
            "static_starter_or_conditional_coverage": m.get(
                "any_starter_upper"),
            "static_two_starters": m.get("two_starters"),
            "corrected_legal_rate": agg.get("p_legal_action"),
            "corrected_effect_activation_rate": agg.get(
                "p_effect_activation"),
            "corrected_concrete_terminal_rate": agg.get(
                "p_concrete_terminal_capability"),
            "old_p_effective": (real.get("aggregate", {}).get(name, {}) or {}).get(
                "p_effective"),
            "note": "label coverage only; inclusion into true startup not proven",
        }
    out["notes"] = [
        "R24 field_power ATK>=2500 predicate removed from corrected layers.",
        "R24 effective boolean replaced by layered evidence per hand.",
        "Hand-trap / retained-hand capabilities are potential, not realized.",
        "Static starter coverage is not proven as a lower/upper bound.",
    ]
    out["elapsed_s"] = round(time.perf_counter() - t0, 3)
    paths.write_json(paths.OUT / "r24_corrected.json", out)
    return out


if __name__ == "__main__":
    d = run()
    for k, v in d["aggregate"].items():
        print(k, v["n"], "legal", v["p_legal_action"],
              "act", v["p_effect_activation"], "term",
              v["p_concrete_terminal_capability"],
              "hand", v["p_hand_interference"],
              "old_eff", v["p_old_effective"],
              "old_eff_no_term", v["old_effective_without_concrete_terminal"])
    print("elapsed", d["elapsed_s"])
