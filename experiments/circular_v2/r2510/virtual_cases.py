"""P4 synthetic resource-model counterexamples and pruning verification."""
from .virtual_cases_defs import _mk_cases
from .virtual_toy import (_apply, _key, _score, _score_path, _latent_reachable,
                          solve_exhaustive, solve_pruned)


def run(max_depth=6):
    out = {}
    for name, case in _mk_cases().items():
        # cycle cases allow reuse: give each action a unique repeat token
        ex = solve_exhaustive(case, max_depth=max_depth)
        pr = solve_pruned(case, max_depth=max_depth)
        out[name] = {
            "exhaustive": ex, "pruned": pr,
            "equal_best": ex["best"] == pr["best"],
            "no_worse_path": _score_path(case, pr["path"]) >= ex["best"],
            "pruned_less_nodes": pr["nodes"] <= ex["nodes"],
        }
    positives = ["1_lose_1_gain_3", "2_lose_field_gy_effect",
                 "3_pair_joint_only", "4_triple_no_pair",
                 "5_profitable_cycle"]
    out["_verification"] = {
        "all_equal": all(out[k]["equal_best"] for k in out
                         if not k.startswith("_")),
        "positive_cases_positive": all(
            out[k]["pruned"]["best"] > 0 for k in positives),
        "no_gain_cycle_not_profitable": (
            out["6_cycle_no_gain"]["pruned"]["best"] == 1),
        "path_valid": all(out[k]["no_worse_path"] for k in out
                          if not k.startswith("_")),
    }
    return out
