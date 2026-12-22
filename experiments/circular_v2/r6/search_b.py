"""Experiment B: goal-directed reachability (separate from A artifacts)."""
from pathlib import Path

from ..r4.search import run_search
from ..r5.io_utils import save_json, to_jsonable
from .acceptance_eval import _match_spec
from .core import (ELF_CAND, MATH_CAND, R6_ACCEPTANCE, ensure_results, read_json,
                   r6_cfg, sha256_file, write_json)
from .incremental import snapshot_state
from .inputs import build_runs
from .search_a import compact_terminal


def goal_order(codes):
    goal = set(codes)

    def fn(legal):
        def key(pair):
            idx, c = pair
            label = c["label"]
            pref = label.split(":", 1)[0]
            hit = any(f"c{g}" in label for g in goal)
            is_pass = pref in ("no_chain", "no", "cancel", "finish",
                               "to_ep", "to_bp", "shuffle_hand")
            act = {"activate": 0, "chain": 1, "spsummon": 2, "summon": 3,
                   "sset": 4, "mset": 4, "select": 5, "select_sum": 5,
                   "tribute": 5, "unselect_pick": 6}.get(pref, 9)
            return (0 if hit else 1, 1 if is_pass else 0, act, idx)
        return [c for _, c in sorted(enumerate(legal), key=key)]
    return fn


def _goals(cases):
    m = cases["mathmech"]
    e = cases["elfnote"]
    return [
        ("math_field_core", "math_cand_nat_7",
         [{"field": m["field"]}],
         [64211118, 39138610, 36521307, 59859086, 46947713, 52698008]),
        ("math_full_board", "math_cand_nat_7",
         [{"field": m["field"], "szone": m["set"],
           "grave": [m["spell_trap_negate_via"]]}],
         [64211118, 39138610, 87804365, 92422871, 36521307, 59859086]),
        ("math_field_pair64865", "math_cand_pair_36521307_64865",
         [{"field": m["field"]}],
         [64211118, 39138610, 36521307, 64865, 59859086]),
        ("math_dump_negate_dragon", "math_cand_nat_7",
         [{"field": [64211118],
           "grave": [m["spell_trap_negate_via"]]}],
         [64211118, 92422871, 36521307]),
        ("math_laplacian_material", "math_orig_nat_7",
         [{"field": [m["opponent_turn"]["xyz"]],
           "overlay": [m["opponent_turn"]["material"]]}],
         [88021907, 17946349, 87804365, 36521307, 27182739]),
        ("math_grave_74652966_link_13203964", "math_cand_nat_7",
         [{"grave": [74652966], "field": [13203964]}],
         [13203964, 74652966, 68934651, 64211118]),
        ("elf_base_nat_3", "elf_cand_nat_3",
         [{"field": e["base"]["field"], "szone": e["base"]["backrow"]}],
         list(e["base"]["field"]) + list(e["base"]["backrow"]) +
         [13597785, 59581480, 56651978, 64491754, 12375297, 5559570]),
        ("elf_g1_unprotected_13597785", "elf_cand_single_13597785",
         [{"field": e["base"]["field"] + [79606837],
           "szone": e["base"]["backrow"]}],
         [84815190, 50954680, 79606837, 24092792, 12375297, 13597785,
          5559570, 5914858]),
        ("elf_g1_playaround_13597785", "elf_cand_single_13597785",
         [{"field": e["base"]["field"], "szone": e["base"]["backrow"],
           "hand": [56651978]}],
         [84815190, 50954680, 24092792, 56651978, 12375297, 13597785,
          5559570, 5914858]),
        ("elf_g1_base_59581480", "elf_cand_single_59581480",
         [{"field": e["base"]["field"], "szone": e["base"]["backrow"]}],
         [84815190, 50954680, 24092792, 12375297, 59581480, 5559570]),
        ("elf_g1_base_64491754", "elf_cand_single_64491754",
         [{"field": e["base"]["field"], "szone": e["base"]["backrow"]}],
         [84815190, 50954680, 24092792, 12375297, 64491754, 56651978,
          5559570]),
        ("elf_g2_97556336", "elf_cand_single_97556336",
         [{"field": e["base"]["field"] + [33158448],
           "szone": e["base"]["backrow"], "hand": [56651978]}],
         [84815190, 50954680, 33158448, 24092792, 56651978, 12375297,
          97556336, 5559570]),
        ("elf_g2_25661743", "elf_cand_single_25661743",
         [{"field": e["base"]["field"] + [33158448],
           "szone": e["base"]["backrow"], "hand": [56651978]}],
         [84815190, 50954680, 33158448, 24092792, 56651978, 12375297,
          25661743, 5559570]),
    ]


def run_search_b(root, corpus, results_dir=None, keys=None, cfg=None):
    results_dir = Path(results_dir or ensure_results())
    out_dir = results_dir / "search_b"
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = read_json(R6_ACCEPTANCE / "cases.json")
    runs = {r["key"]: r for r in build_runs(root)}
    goals = _goals(cases)
    if keys:
        goals = [g for g in goals if g[0] in set(keys)]
    cfg = cfg or r6_cfg(node_budget=600, time_budget=30.0, action_order="default")
    index = {"schema": "r6_search_b_index_v1", "config": cfg.as_dict(),
             "acceptance_used_for_goals": True, "runs": []}
    for name, base_key, reqs, codes in goals:
        base = runs[base_key]
        spec = dict(base["spec"])
        spec["name"] = name
        order_fn = goal_order(codes)
        res = run_search(spec, cfg, root=root, corpus=corpus,
                         order_fn=order_fn)["result"]
        hits = [compact_terminal(t) for t in res.get("terminals", ())
                if any(_match_spec(t, req) for req in reqs)]
        data = {"schema": "r6_search_b_run_v1", "key": name,
                "base_a_run": base_key, "hand": base["hand"],
                "seed": base["seed"], "goal_requirements": reqs,
                "goal_codes_priority": codes, "config": cfg.as_dict(),
                "spec": to_jsonable(spec),
                "stats": to_jsonable(res.get("stats") or {}),
                "matched_count": len(hits), "found": bool(hits),
                "matched_terminals": hits}
        path = out_dir / f"{name}.json"
        save_json(path, data)
        rec = {"key": name, "base_a_run": base_key, "found": bool(hits),
               "matched_count": len(hits), "path": str(path.relative_to(results_dir)),
               "sha256": sha256_file(path), "bytes": path.stat().st_size,
               "nodes": res.get("stats", {}).get("nodes_explored"),
               "elapsed_sec": res.get("stats", {}).get("elapsed_sec"),
               "budget": res.get("stats", {}).get("budget")}
        index["runs"].append(rec)
        print(f"[B] {name}: found={rec['found']} matched={rec['matched_count']} "
              f"nodes={rec['nodes']} sec={rec['elapsed_sec']}")
    index["index"] = write_json(results_dir / "search_b_index.json", index)
    return index


if __name__ == "__main__":
    import sys
    from ..native_duel import find_root
    from .card_overlay import make_overlay_corpus
    root = find_root()
    corpus = make_overlay_corpus(root=root)
    try:
        out = run_search_b(root, corpus, keys=sys.argv[1:] or None)
        print("B runs", len(out["runs"]), "found",
              sum(1 for r in out["runs"] if r["found"]))
    finally:
        corpus.close()
