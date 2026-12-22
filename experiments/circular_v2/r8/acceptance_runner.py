"""Post-freeze targeted acceptance evaluation; never part of independent search."""
import json
import time

from . import core
from .acceptance import (case_condition_check, load_cases, load_r7_replay,
                         targeted_solve)
from .goalcheck import normalize_goal
from .provenance import verify
from .semantics import SemanticSource


def _classify(res):
    if res["engine_verified"]:
        chk = res.get("snapshot_check") or {}
        return "full" if chk.get("satisfied", True) else "partial"
    if res["solved_abstract"]:
        return "partial_abstract_only"
    st = res.get("plan_stats") or {}
    if st.get("stop_reason") in ("expansion_limit", "time_limit",
                                 "max_depth"):
        return "budget_exhausted"
    return "not_found"


def _elf_targets(cases):
    t = [
        ("elf_base", {"field": [84815190, 50954680],
                      "faceup_szone": [24092792]}),
        ("elf_lucina_full", {"field": [84815190, 50954680],
                             "faceup_szone": [24092792, 64491754],
                             "hand": [56651978],
                             "normal_used": True}),
        ("elf_hana", {"field": [84815190], "faceup_szone": [24092792]}),
        ("elf_crystal", {"field": [50954680]}),
        ("elf_both", {"field": [84815190, 50954680]}),
        ("elf_both_red", {"field": [84815190, 50954680],
                          "faceup_szone": [24092792]}),
        ("elf_both_red_green_greenhand",
         {"field": [84815190, 50954680],
          "faceup_szone": [24092792, 64491754],
          "hand": [56651978]}),
        ("elf_hongguang", {"field": [79606837]}),
        ("elf_equation", {"field": [33158448]}),
    ]
    base = cases.get("elfnote", {}).get("base") or {}
    if base:
        t.append(("case_elf_base", {
            "field": base.get("field", []),
            "faceup_szone": base.get("backrow", [])}))
    for grp in cases.get("elfnote", {}).get("groups", ()):
        for starter in grp.get("starters", ()):
            for var in grp.get("variants", ()):
                pol = var.get("policy") or "variant"
                goal = {}
                if var.get("field"):
                    goal["field"] = var["field"]
                if var.get("field_candidate"):
                    goal["field"] = list(goal.get("field", [])) + \
                        var["field_candidate"]
                if var.get("hand"):
                    goal["hand"] = var["hand"]
                if goal:
                    t.append((f"case_{starter}_{pol}", goal))
    return t


def _math_targets(cases):
    m = cases.get("mathmech", {})
    t = []
    if m.get("field"):
        t.append(("math_field", {"field": m["field"]}))
    if m.get("set"):
        t.append(("math_set", {"set": m["set"]}))
    opp = m.get("opponent_turn") or {}
    if opp.get("xyz"):
        t.append(("math_opponent_xyz", {
            "field": [opp["xyz"]],
            "overlays_contains": [opp["material"]]}))
    for i, opt in enumerate(m.get("optional") or ()):
        if opt.get("link"):
            t.append((f"math_optional_{i}_link",
                      {"field": [opt["link"]]}))
        elif opt.get("field"):
            t.append((f"math_optional_{i}_field",
                      {"field": [opt["field"]]}))
    return t


def _finish(name, cond, res, t0):
    snap = res.pop("snapshot", None)
    res["snapshot_check"] = (case_condition_check(cond, snap)
                             if snap is not None else None)
    res["status"] = _classify(res)
    res["wall_seconds"] = round(time.perf_counter() - t0, 4)
    res.pop("plan", None)
    res.update({"name": name, "condition": cond})
    return res


def run_acceptance(manifest_path, out_sub="r8_acceptance_results",
                   max_expansions=2500, time_limit=20.0):
    check = verify(manifest_path, check_source=True)
    if not check.get("ok"):
        out = {"schema": "r8_acceptance_v1", "frozen": False,
               "manifest_check": check}
        path = core.R8_DIR / out_sub / "targeted.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        core.write_json(path, out)
        return path
    cases = load_cases()
    r7 = load_r7_replay()
    rows = []
    elf_spec = core.starter_spec(core.ELF_CAND, 13597785)
    math_spec = core.starter_spec(core.MATH_CAND, 36521307)
    src = SemanticSource("hybrid")
    elf_facts = src.load_all(core.semantic_scope(elf_spec))
    math_facts = src.load_all(core.semantic_scope(math_spec))
    for name, cond in _elf_targets(cases):
        goal = normalize_goal(cond)
        t0 = time.perf_counter()
        res = targeted_solve(elf_spec, goal, src, elf_facts,
                             max_expansions=max_expansions,
                             time_limit=time_limit)
        rows.append(_finish(name, cond, res, t0))
    for name, cond in _math_targets(cases):
        goal = normalize_goal(cond)
        t0 = time.perf_counter()
        res = targeted_solve(math_spec, goal, src, math_facts,
                             max_expansions=max_expansions,
                             time_limit=time_limit)
        rows.append(_finish(name, cond, res, t0))
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    out = {"schema": "r8_acceptance_v1", "frozen": True,
           "manifest_check": {"ok": True, "path": str(manifest_path)},
           "r7_replay_expected": r7.get("expected"),
           "rows": rows, "status_counts": counts,
           "cases_version": cases.get("version")}
    path = core.R8_DIR / out_sub / "targeted.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, out)
    src.close()
    return path


def main(manifest_path):
    print(json.dumps({"acceptance": str(run_acceptance(manifest_path))}))


if __name__ == "__main__":
    import sys
    main(sys.argv[1])
