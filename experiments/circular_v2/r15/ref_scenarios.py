"""Run exact R15 reference scenarios and persist outcomes."""
import time

from ..r14.vgame_state import freeze
from . import common
from .ref_actions import legal_decisions
from .ref_scenario_defs import FIXED, OPENING
from .ref_solver import evaluate_opening, value_of_state
from .ref_state import RefState


def _fixed_state(sc):
    return RefState(
        active=0, ply=0, horizon=int(sc.get("horizon", 2)),
        lp=(int(sc.get("lp", 4000)), int(sc.get("lp", 4000))),
        hand=(freeze(sc.get("hand0", {})), freeze(sc.get("hand1", {}))),
        deck=(freeze(sc.get("deck0", {})), freeze(sc.get("deck1", {}))),
        field=(freeze(sc.get("field0", {})), freeze(sc.get("field1", {}))),
        gy=(freeze(sc.get("gy0", {})), freeze(sc.get("gy1", {}))),
        banished=(freeze(sc.get("banished0", {})),
                  freeze(sc.get("banished1", {}))),
        normal_used=bool(sc.get("normal_used", False)),
        special_used=bool(sc.get("special_used", False)))


def _outcome_fields(v):
    return {"p_self_win": round(v[0], 10), "p_opp_win": round(v[1], 10),
            "p_draw": round(v[2], 10), "p_unresolved": round(v[3], 10),
            "p_target_resolved": round(v[4], 10)}


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    t0 = time.perf_counter()
    fixed = []
    for sc in FIXED:
        st = _fixed_state(sc)
        v = value_of_state(st, sc["self_policy"], sc["opp_policy"])
        row = dict(sc)
        row.update(_outcome_fields(v))
        row["sum_outcomes"] = round(sum(v[:4]), 10)
        row["exact_sum_ok"] = abs(sum(v[:4]) - 1.0) < 1e-9
        row["initial_legal_actions"] = [l for l, _ in legal_decisions(st)]
        fixed.append(row)
    opening = []
    for sc in OPENING:
        r = evaluate_opening(sc["deck0"], sc["deck1"],
                             hand_size=sc["hand_size"],
                             horizon=sc["horizon"], lp=sc["lp"],
                             self_policy=sc["self_policy"],
                             opp_policy=sc["opp_policy"])
        row = dict(sc)
        row.update(r)
        row["sum_outcomes"] = round(r["p_self_win"] + r["p_opp_win"] +
                                    r["p_draw"] + r["p_unresolved"], 10)
        row["exact_sum_ok"] = abs(row["sum_outcomes"] - 1.0) < 1e-8
        opening.append(row)
    out = {
        "schema": "r15_reference_scenarios_v1",
        "semantics": {
            "horizon": "winner=3 (unresolved) at horizon; never counted as loss",
            "rule_draw": "winner=2 only from simultaneous-LP<=0 rule",
            "fixed_decks": "remaining decks after hand/field setup",
            "policies": "optimal=max own win; minimax=opp min self win;"
                        " greedy=public-view deterministic; random=uniform legal"},
        "fixed_scenarios": fixed, "opening_scenarios": opening,
        "timing": common.Timer().stats(),
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }
    common.write_json(out_dir / "reference_scenarios.json", out)
    if verbose:
        print("reference scenarios:", len(fixed) + len(opening),
              "elapsed", out["elapsed_sec"])
    return out
