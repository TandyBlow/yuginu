"""Check R15 extended MiniDuel preserves R14's 14-deck exact outcomes."""
from concurrent.futures import ProcessPoolExecutor
import os

from . import common
from .ref_solver import evaluate_opening
from ..r14.duel_decks import CANDIDATE_DECKS, OPPONENT_DECK

TOL = 1e-6
CONFIGS = (
    ("greedy_vs_random", "true_win_vs_random", "random"),
    ("greedy_vs_own_win_max", "true_win_vs_adversarial", "optimal"),
)


def _job(payload):
    name, deck, cfg_name, old_key, opp_policy = payload
    r = evaluate_opening(
        deck, OPPONENT_DECK, hand_size=3, horizon=4, lp=4000,
        self_policy="greedy", opp_policy=opp_policy)
    vals = {
        "p_self_win": round(r["p_self_win"], 8),
        "p_opp_win": round(r["p_opp_win"], 8),
        "p_draw": round(r["p_draw"] + r["p_unresolved"], 8),
    }
    return name, cfg_name, old_key, vals


def run(out_dir=None, workers=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    suite = common.read_json(common.R14_RESULTS / "duel_suite.json")
    payloads = []
    for name, deck in sorted(CANDIDATE_DECKS.items()):
        for cfg_name, old_key, opp_policy in CONFIGS:
            payloads.append((name, deck, cfg_name, old_key, opp_policy))
    workers = workers or min(8, os.cpu_count() or 4)
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for name, cfg_name, old_key, vals in ex.map(_job, payloads):
            old = suite["results"][name]["true"][old_key]
            old_vals = {k: old[k] for k in vals}
            ok = all(abs(vals[k] - old_vals[k]) <= TOL for k in vals)
            rows.append({"deck": name, "config": cfg_name, "ok": ok,
                         "old": old_vals, "new": vals})
    rows.sort(key=lambda r: (r["deck"], r["config"]))
    mismatches = [r for r in rows if not r["ok"]]
    out = {
        "schema": "r15_r14_regression_v1",
        "checked_decks": len(CANDIDATE_DECKS),
        "checked_configs": len(rows),
        "all_match": len(mismatches) == 0,
        "tolerance": TOL,
        "mismatches": mismatches,
        "rows": rows,
    }
    common.write_json(out_dir / "r14_regression.json", out)
    if verbose:
        print("R14 regression decks=%d configs=%d all_match=%s" %
              (len(CANDIDATE_DECKS), len(rows), out["all_match"]))
    return out
