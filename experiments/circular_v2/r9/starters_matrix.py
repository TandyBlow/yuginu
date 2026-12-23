"""R9 starter matrix: strict single, +cost, +archetype, pairs and natural openings."""
import json
import time
from collections import Counter

from ..r8 import core
from ..r8.experiment_starters import initial_actions
from ..r8.semantics import SemanticSource
from ..r8.targets import enumerate_targets
from . import patches, solver, specs, tactics_db

STARTERS = [13597785, 59581480, 56651978, 64491754, 97556336, 70488851,
            25661743]
GENERIC_COST = 14558127  # Ash Blossom: generic monster card, no archetype tag
ARCH_PARTNER = 12375297  # 耀圣 tuner, also satisfies 风诗 archetype cost
PAIR_POOL = STARTERS + [12375297]
CORE_GOALS = {
    "pair": {"field": [84815190, 50954680]},
    "full": {"field": [84815190, 50954680],
             "faceup_szone": [24092792, 64491754],
             "hand": [56651978], "normal_used": True},
}
NATURAL_GOALS = {
    "hana": {"field": [84815190]},
    "crystal": {"field": [50954680]},
    "pair": {"field": [84815190, 50954680]},
    "full": CORE_GOALS["full"],
}


def extra_goals():
    spec = specs.strict_hand_spec(core.ELF_CAND, [STARTERS[0]], seed=7)
    targets = enumerate_targets(Counter(spec["extra"]), sizes=(1,))
    out = {}
    for t in targets:
        out[t["id"]] = t["goal"]
    out.update(CORE_GOALS)
    return out


def _spec_for_config(deck, starter, cfg_name):
    if cfg_name == "single_strict":
        return specs.strict_hand_spec(deck, [starter], seed=7)
    if cfg_name == "single_plus_any_cost":
        return specs.strict_hand_spec(deck, [starter, GENERIC_COST], seed=7)
    if cfg_name == "single_plus_archetype":
        return specs.strict_hand_spec(deck, [starter, ARCH_PARTNER], seed=7)
    raise ValueError(cfg_name)


def _compact_row(row, spec, facts, cfg_name, goal_name):
    rec = {
        "config": cfg_name, "goal_name": goal_name, "goal": row["goal"],
        "declared_hand": row["declared_hand"],
        "actual_hand": row["actual_hand"],
        "remaining_main_deck_count": len(row["remaining_main_deck"]),
        "remaining_main_deck": row["remaining_main_deck"],
        "extra_deck": row["extra_deck"],
        "deck_hash": row["deck_hash"],
        "config_hash": row["config_hash"],
        "seed": row["seed"],
        "script_source": row["script_source"],
        "status": row["status"],
        "engine_verified": row["engine_verified"],
        "solved_abstract": row["solved_abstract"],
        "plan_stats": (row.get("plan") or {}).get("stats"),
        "plan_steps": (row.get("plan") or {}).get("steps") or [],
        "exec": row.get("exec"),
        "final_summary": row.get("final_summary"),
        "snapshot_check": row.get("snapshot_check"),
        "goal_missing": row.get("goal_missing"),
        "timings": row.get("timings"),
        "witness_entries": row.get("witness_entries") or [],
        "witness_trace": row.get("witness_trace") or [],
    }
    if row["engine_verified"]:
        tac = tactics_db.extract(row, spec, facts,
                                 {"starter": row["declared_hand"][0]
                                  if row["declared_hand"] else None,
                                  "target_id": goal_name})
        rec["tactic"] = tac
    return rec


def run_configs(max_expansions=800, time_limit=5.0, include_pairs=True,
                natural_samples=20):
    patches.apply()
    goals = extra_goals()
    src = SemanticSource("raw_lua_only")
    specs_by = {}
    facts_by = {}
    t0 = time.perf_counter()
    rows = []

    def ensure(hand, deck=core.ELF_CAND):
        key = (tuple(sorted(hand)), deck)
        if key not in specs_by:
            sp = specs.strict_hand_spec(deck, list(hand), seed=7)
            specs_by[key] = sp
            facts_by[key] = src.load_all(core.semantic_scope(sp))
        return key, specs_by[key], facts_by[key]

    configs = []
    for cfg_name in ("single_strict", "single_plus_any_cost",
                     "single_plus_archetype"):
        for starter in STARTERS:
            if cfg_name == "single_plus_any_cost":
                hand = [starter, GENERIC_COST]
            elif cfg_name == "single_plus_archetype":
                hand = [starter, ARCH_PARTNER]
            else:
                hand = [starter]
            configs.append((cfg_name, starter, hand))
    if include_pairs:
        for i, a in enumerate(PAIR_POOL):
            for b in PAIR_POOL[i + 1:]:
                configs.append(("pair_matrix", a, [a, b]))

    for cfg_name, starter, hand in configs:
        key, sp, facts = ensure(hand)
        for gname, goal in goals.items():
            # Pair matrix runs single-extra goals + core pair/full only.
            if cfg_name == "pair_matrix" and gname.startswith("t"):
                pass
            row = solver.solve_goal(
                sp, goal, src, facts, declared_hand=sp["hand"],
                max_expansions=max_expansions, time_limit=time_limit)
            rec = _compact_row(row, sp, facts, cfg_name, gname)
            rec["config_starter"] = starter
            rec["config_hand_cards"] = hand
            rows.append(rec)

    natural = []
    for deck_name in (core.ELF_CAND, core.ELF_ORIG):
        for seed in range(1000, 1000 + natural_samples):
            sp = specs.natural_spec(deck_name, seed)
            facts = src.load_all(core.semantic_scope(sp))
            for gname, goal in NATURAL_GOALS.items():
                row = solver.solve_goal(
                    sp, goal, src, facts, declared_hand=sp["hand"],
                    max_expansions=1200, time_limit=6.0)
                rec = _compact_row(row, sp, facts, "natural_5", gname)
                rec["config_starter"] = None
                rec["config_hand_cards"] = sorted(int(x) for x in sp["hand"])
                rec["natural_deck"] = deck_name
                rec["natural_seed"] = seed
                natural.append(rec)

    out = {
        "schema": "r9_starters_matrix_v1",
        "mode": "raw_lua_only", "script_source": "lua",
        "max_expansions": max_expansions, "time_limit": time_limit,
        "goals": goals, "configs": [
            {"config": c, "starter": s, "hand": h}
            for c, s, h in configs],
        "rows": rows, "natural_rows": natural,
        "elapsed_sec": round(time.perf_counter() - t0, 4),
    }
    path = core.R8_DIR.parent / "r9_results" / "r9_starters" / "matrix.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, out)
    src.close()
    return path


def main():
    print(json.dumps({"matrix": str(run_configs())}))


if __name__ == "__main__":
    main()
