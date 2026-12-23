"""R10 discovery matrix with corrected general semantics."""
import json
import time
from pathlib import Path

from ..r8 import core
from ..r8.semantics import SemanticSource
from ..r9 import specs, solver, tactics_db
from . import routes as routes_lib, semantics_r10

OUT = Path(__file__).resolve().parent.parent / "r10_results" / "discovery"
SINGLE_YUSHEN = [97556336, 70488851, 25661743, 10266279, 12375297]
KEY_STARTERS = [13597785, 59581480, 56651978, 64491754, 85976588]
TARGETED_HANDS = [
    [97556336, 13597785], [97556336, 59581480], [97556336, 64491754],
    [97556336, 56651978], [25661743, 13597785], [25661743, 59581480],
    [25661743, 64491754], [25661743, 97556336], [10266279, 13597785],
    [10266279, 12375297], [70488851, 25661743], [70488851, 97556336],
    [10266279, 97556336], [25661743, 12375297], [97556336, 12375297],
    [97556336, 10266279, 70488851], [25661743, 10266279, 70488851],
]


def _goals(include_single=False):
    g = {"hana": routes_lib.HANA, "crystal": routes_lib.CRYSTAL,
         "pair": routes_lib.PAIR, "full": routes_lib.FULL,
         "full_normal": routes_lib.FULL_NORMAL,
         "user_end": routes_lib.USER_ENDBOARD}
    if include_single:
        matrix = routes_lib.load_matrix()
        for name, goal in (matrix.get("goals") or {}).items():
            if name.startswith("t"):
                g[name] = {"field": list(goal.get("field") or ())}
    return g


def _compact(row):
    rec = {k: row.get(k) for k in (
        "goal", "declared_hand", "actual_hand", "engine_initial_hand",
        "remaining_main_deck", "extra_deck", "deck_hash", "config_hash",
        "seed", "script_source", "status", "engine_verified",
        "solved_abstract", "final_summary", "snapshot_check", "goal_missing",
        "timings", "witness_entries", "witness_trace")}
    rec["plan_stats"] = (row.get("plan") or {}).get("stats")
    if row["engine_verified"]:
        rec["plan_steps"] = (row.get("plan") or {}).get("steps") or []
    rec["exec"] = {k: (row.get("exec") or {}).get(k) for k in (
        "solved", "end_status", "steps_done", "plan_length", "prompts",
        "failure", "notes", "goal_missing", "core_errors")}
    return rec


def _configs():
    out = []
    for st in SINGLE_YUSHEN:
        out.append(("single_strict", st, [st], True))
        out.append(("single_plus_any_cost", st, [st, 14558127], True))
        out.append(("single_plus_archetype", st, [st, 12375297], True))
    pairs = set()
    for y in SINGLE_YUSHEN:
        for k in KEY_STARTERS:
            pairs.add(tuple(sorted((y, k))))
        for y2 in SINGLE_YUSHEN:
            if y != y2:
                pairs.add(tuple(sorted((y, y2))))
    for a, b in sorted(pairs):
        out.append(("pair_matrix", a, [a, b], False))
    for hand in TARGETED_HANDS:
        out.append(("targeted_hand", hand[0], list(hand), False))
    return out


def run(out_dir=None, natural_seeds=range(10000, 10010),
        max_expansions=1000, time_limit=6.0):
    out_dir = Path(out_dir or OUT)
    out_dir.mkdir(parents=True, exist_ok=True)
    semantics_r10.apply()
    src = SemanticSource("raw_lua_only")
    facts_cache = {}
    t0 = time.perf_counter()
    rows = []

    def facts_for(sp):
        key = tuple(sorted(core.semantic_scope(sp)))
        if key not in facts_cache:
            fx = src.load_all(list(key))
            semantics_r10._r9_patches.enrich_facts(src, fx)
            facts_cache[key] = fx
        return facts_cache[key]

    def solve_one(sp, goals, cfg, starter, hand, gname, goal, extra=None):
        fx = facts_for(sp)
        row = solver.solve_goal(
            sp, goal, src, fx, declared_hand=sp["hand"],
            max_expansions=max_expansions, time_limit=time_limit)
        rec = _compact(row)
        rec.update({"config": cfg, "config_starter": starter,
                    "config_hand_cards": list(hand), "goal_name": gname})
        if extra:
            rec.update(extra)
        if row["engine_verified"]:
            rec["tactic"] = tactics_db.extract(
                row, sp, fx, {"starter": starter, "target_id": gname})
        rows.append(rec)

    for cfg, starter, hand, singles in _configs():
        sp = specs.strict_hand_spec(core.ELF_CAND, hand, seed=7)
        goals = _goals(include_single=singles)
        for gname, goal in goals.items():
            solve_one(sp, goals, cfg, starter, hand, gname, goal)

    natural = []
    for deck_name in (core.ELF_CAND, core.ELF_ORIG):
        for seed in natural_seeds:
            sp = specs.natural_spec(deck_name, seed)
            for gname, goal in _goals(False).items():
                fx = facts_for(sp)
                row = solver.solve_goal(
                    sp, goal, src, fx, declared_hand=sp["hand"],
                    max_expansions=1200, time_limit=6.0)
                rec = _compact(row)
                rec.update({"config": "natural_5", "config_starter": None,
                            "config_hand_cards": sorted(int(x) for x in sp["hand"]),
                            "goal_name": gname, "natural_seed": seed,
                            "natural_deck": deck_name})
                if row["engine_verified"]:
                    rec["tactic"] = tactics_db.extract(
                        row, sp, fx, {"starter": None, "target_id": gname})
                natural.append(rec)

    out = {"schema": "r10_discovery_matrix_v1",
           "goals": _goals(True),
           "max_expansions": max_expansions, "time_limit": time_limit,
           "rows": rows, "natural_rows": natural,
           "elapsed_sec": round(time.perf_counter() - t0, 4)}
    path = out_dir / "matrix_r10.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    src.close()
    return out, path


if __name__ == "__main__":
    res, p = run()
    from collections import Counter
    print(json.dumps({
        "path": str(p), "rows": len(res["rows"]),
        "natural": len(res["natural_rows"]),
        "status": dict(Counter(r["status"] for r in
                               res["rows"] + res["natural_rows"])),
        "verified": sum(1 for r in res["rows"] + res["natural_rows"]
                        if r.get("engine_verified")),
        "elapsed": res["elapsed_sec"]}))
