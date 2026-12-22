"""Staged generic extension of auto-verified extra pairs with S/T and hand."""
import json
import time

from . import core
from .executor import PlanExecutor
from .goalcheck import normalize_goal
from .planner import plan_search
from .semantics import SemanticSource
from .targets import extension_resources


def _solve(spec, goal, source, facts, max_exp=1800, tlim=10.0):
    t0 = time.perf_counter()
    res = plan_search(spec, goal, source=source, facts=facts,
                      algorithm="greedy", heuristic="goal_count",
                      max_expansions=max_exp, time_limit=tlim)
    st = res.get("stats") or {}
    out = {"goal": goal, "solved_abstract": bool(res.get("solved")),
           "engine_verified": False, "expansions": st.get("expansions"),
           "stop_reason": st.get("stop_reason"),
           "abstract_seconds": st.get("abstract_seconds"),
           "wall_seconds": round(time.perf_counter() - t0, 4)}
    if res.get("solved"):
        ex = PlanExecutor(spec, res["plan"], goal, facts,
                          corpus=source.corpus, script_source="lua")
        er = ex.run()
        out["engine_verified"] = bool(er.get("solved"))
        out["failure"] = er.get("failure")
        out["steps_done"] = er.get("steps_done")
        out["plan_length"] = er.get("plan_length")
        out["plan"] = res["plan"]
        if er.get("solved"):
            out["final"] = er.get("final")
    return out


def run_extension_pairs(out_sub="r8_extension_pairs"):
    spec = core.starter_spec(core.ELF_CAND, 13597785)
    src = SemanticSource("hybrid")
    facts = src.load_all(core.semantic_scope(spec))
    ext = extension_resources(facts, core.semantic_scope(spec))
    s_all = sorted(ext["faceup_szone_candidates"])
    h_all = sorted(ext["hand_keep_candidates"])
    pairs = []
    for p in sorted(glob_glob()):
        row = json.loads(open(p, encoding="utf-8").read())
        if row.get("size") == 2 and row.get("outcome") == "engine_verified":
            pairs.append(row)
    stage1 = []
    for row in pairs:
        g = {"field": list(row["codes"]), "faceup_szone": s_all}
        r = _solve(spec, normalize_goal(g), src, facts,
                   max_exp=1000, tlim=3.0)
        r["base_codes"] = row["codes"]
        stage1.append(r)
    stage2 = []
    for base in stage1:
        if not base["engine_verified"]:
            continue
        for h in h_all:
            g = {"field": list(base["base_codes"]),
                 "faceup_szone": list(s_all), "hand": [h]}
            r = _solve(spec, normalize_goal(g), src, facts,
                       max_exp=500, tlim=1.0)
            r["base_codes"] = base["base_codes"]
            stage2.append(r)
    verified = [x for x in stage1 + stage2 if x["engine_verified"]]
    out = {
        "schema": "r8_extension_pairs_v1",
        "candidates": {"faceup_szone": s_all, "hand": h_all},
        "verified_pair_count": len(pairs),
        "stage1_goals": len(stage1), "stage2_goals": len(stage2),
        "stage1_verified": sum(1 for x in stage1 if x["engine_verified"]),
        "stage2_verified": sum(1 for x in stage2 if x["engine_verified"]),
        "verified": verified,
        "stage1": stage1, "stage2": stage2,
    }
    path = core.R8_DIR / out_sub / "pairs_extension.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, out)
    src.close()
    return path


def glob_glob():
    return sorted(str(p) for p in
                  (core.R8_DIR / "r8_independent" / "elf_s12" / "targets")
                  .glob("*.json"))


def main():
    print(json.dumps({"pairs_extension": str(run_extension_pairs())}))


if __name__ == "__main__":
    main()
