"""Automatic single/two-card deck modification attempt with frozen tests."""
import json
import os
import time

from . import decks, deck_ops
from .autodeck_candidates import (enumerate_candidates, rollout_deck,
                                  score_rows)

DISCOVERY_SEEDS = (11, 12)
FROZEN_SEEDS = (101, 102, 103, 104, 105, 106, 107, 108)


def _paired_frozen(base_path, cand_path, opp_path, seeds):
    base_rows, cand_rows = [], []
    for seed in seeds:
        base_rows.append(rollout_deck(base_path, opp_path, seed, 5))
        cand_rows.append(rollout_deck(cand_path, opp_path, seed, 5))
    known_diff = 0
    unknown_pairs = 0
    changes = []
    for seed, b, m in zip(seeds, base_rows, cand_rows):
        if b["status"] in ("WIN_SELF", "WIN_OPP", "DRAW") and m["status"] in (
                "WIN_SELF", "WIN_OPP", "DRAW"):
            known_diff += ((1 if m["status"] == "WIN_SELF" else 0)
                           - (1 if b["status"] == "WIN_SELF" else 0))
        else:
            unknown_pairs += 1
        if b["status"] != m["status"] or b["self_lp_margin"] != m["self_lp_margin"]:
            changes.append({"seed": seed, "base_status": b["status"],
                            "mod_status": m["status"],
                            "base_lp": b["final_lp"], "mod_lp": m["final_lp"],
                            "base_margin": b["self_lp_margin"],
                            "mod_margin": m["self_lp_margin"]})
    n = len(seeds)
    diff = (known_diff / n) if n else 0.0
    lower = (known_diff - unknown_pairs) / n if n else 0.0
    upper = (known_diff + unknown_pairs) / n if n else 0.0
    verdict = "cannot_determine_with_frozen_samples"
    if lower > 0:
        verdict = "supported_improvement_on_frozen_samples"
    elif upper < 0:
        verdict = "supported_regression_on_frozen_samples"
    return {
        "base": score_rows(base_rows), "candidate": score_rows(cand_rows),
        "base_rows": base_rows, "candidate_rows": cand_rows,
        "paired_win_rate_diff": {
            "observed": round(diff, 4), "known_pairs": n - unknown_pairs,
            "incomplete_pairs": unknown_pairs,
            "lower_bound": round(lower, 4), "upper_bound": round(upper, 4)},
        "outcome_changes": changes,
        "verdict": verdict,
    }


def run(out_dir="experiments/circular_v2/r16_results/autodeck",
        base_key="原神.ydk", opp_key="耀圣.ydk"):
    t0 = time.perf_counter()
    os.makedirs(out_dir, exist_ok=True)
    base_path = deck_ops.find_key(base_key)
    opp_path = deck_ops.find_key(opp_key)
    candidates, pool_meta = enumerate_candidates(base_path, opp_path, out_dir)
    base_discovery = [rollout_deck(base_path, opp_path, s)
                      for s in DISCOVERY_SEEDS]
    discovery_rows = []
    for cand in candidates:
        rows = [rollout_deck(cand["path"], opp_path, s)
                for s in DISCOVERY_SEEDS]
        discovery_rows.append({
            "name": cand["name"], "kind": cand["kind"],
            "removals": cand["removals"], "additions": cand["additions"],
            "diff": cand["diff"], "rows": rows,
            "score": score_rows(rows)})
    ranked = sorted(discovery_rows,
                    key=lambda r: (-r["score"]["wins"],
                                   -r["score"]["lp_margin_sum"], r["name"]))
    top = ranked[:1]
    frozen = []
    for chosen in top:
        cand_path = next(c["path"] for c in candidates
                         if c["name"] == chosen["name"])
        acc = _paired_frozen(base_path, cand_path, opp_path, FROZEN_SEEDS)
        frozen.append({
            "name": chosen["name"], "kind": chosen["kind"],
            "candidate_ydk": cand_path,
            "removed": [{"code": c, "name": decks.card_name(c)}
                        for c in chosen["removals"]],
            "added": [{"code": c, "name": decks.card_name(c)}
                      for c in chosen["additions"]],
            "diff": chosen["diff"], "discovery_score": chosen["score"],
            "frozen_acceptance": acc,
        })
    return {
        "base_deck": base_path, "opponent_deck": opp_path,
        "candidate_pool": pool_meta,
        "discovery": {
            "definition": "program-enumerated single/two-card swaps from the "
                          "pool, scored only by real greedy rollouts",
            "seeds": list(DISCOVERY_SEEDS), "base_rows": base_discovery,
            "base_score": score_rows(base_discovery),
            "candidates": discovery_rows},
        "plan_selection": [{"name": r["name"], "score": r["score"],
                            "diff": r["diff"]} for r in ranked[:5]],
        "frozen_acceptance": {
            "definition": "independent seeds, base vs selected candidate, "
                          "win-rate delta bounds keep unresolved pairs",
            "seeds": list(FROZEN_SEEDS), "selected": frozen},
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = run()
    os.makedirs("experiments/circular_v2/r16_results", exist_ok=True)
    with open("experiments/circular_v2/r16_results/autodeck.json", "w",
              encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({
        "candidates": len(out["discovery"]["candidates"]),
        "top": out["plan_selection"][:3],
        "frozen": [{"name": f["name"],
                    "verdict": f["frozen_acceptance"]["verdict"],
                    "diff": f["frozen_acceptance"]["paired_win_rate_diff"],
                    "changes": f["frozen_acceptance"]["outcome_changes"]}
                   for f in out["frozen_acceptance"]["selected"]],
        "elapsed_sec": out["elapsed_sec"],
    }, ensure_ascii=False, indent=1, default=str))
