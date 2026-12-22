"""Goal extension and endboard resource experiments on independent results."""
import glob
import json
import time
from collections import Counter

from . import core
from .executor import PlanExecutor
from .goalcheck import normalize_goal
from .planner import plan_search
from .semantics import SemanticSource
from .targets import extension_resources


def _row_signature(row):
    final = (row.get("exec") or {}).get("final") or {}
    return {
        "field": sorted(final.get("field_codes") or ()),
        "faceup_szone": sorted(final.get("faceup_szone") or ()),
        "set_szone": sorted(final.get("set_szone") or ()),
        "hand": sorted(final.get("hand_codes") or ()),
        "grave": sorted(set(final.get("grave") or ())),
        "normal_used": bool(final.get("normal_used")),
    }


def _resource_subset(a, b):
    for k in ("field", "faceup_szone", "set_szone", "hand", "grave"):
        if not set(a.get(k) or ()) <= set(b.get(k) or ()):
            return False
    return True


def run_extension(out_sub="r8_extension"):
    spec = core.starter_spec(core.ELF_CAND, 13597785)
    src = SemanticSource("hybrid")
    facts = src.load_all(core.semantic_scope(spec))
    ext = extension_resources(facts, core.semantic_scope(spec))
    rows = []
    base_rows = []
    for p in sorted(glob.glob(str(
            core.R8_DIR / "r8_independent" / "elf_s12" / "targets" / "*.json"))):
        r = json.loads(open(p, encoding="utf-8").read())
        if r["outcome"] == "engine_verified" and r["size"] == 1:
            base_rows.append(r)
    goals = []
    sz_c = ext["faceup_szone_candidates"][:2]
    hand_c = ext["hand_keep_candidates"][:2]
    for r in base_rows:
        code = int(r["codes"][0])
        for s in sz_c:
            goals.append(("field+faceup_szone", [code], [s], [], r))
        for h in hand_c:
            goals.append(("field+hand", [code], [], [h], r))
    for kind, field, sz, hand, base in goals:
        g = {"field": field}
        if sz:
            g["faceup_szone"] = sz
        if hand:
            g["hand"] = hand
        goal = normalize_goal(g)
        t0 = time.perf_counter()
        res = plan_search(spec, goal, source=src, facts=facts,
                          algorithm="greedy", heuristic="goal_count",
                          max_expansions=1200, time_limit=8.0)
        stats = res.get("stats") or {}
        rec = {"kind": kind, "base_codes": base["codes"], "goal": g,
               "solved_abstract": bool(res.get("solved")),
               "expansions": stats.get("expansions"),
               "stop_reason": stats.get("stop_reason"),
               "plan_seconds": stats.get("abstract_seconds"),
               "engine_verified": False}
        if res.get("solved"):
            ex = PlanExecutor(spec, res["plan"], goal, facts,
                              corpus=src.corpus, script_source="lua")
            er = ex.run()
            rec["engine_verified"] = bool(er.get("solved"))
            rec["failure"] = er.get("failure")
            rec["steps_done"] = er.get("steps_done")
            rec["plan_steps"] = res["plan"]
            if er.get("solved"):
                rec["final"] = er.get("final")
                rec["extended_resources"] = {
                    "faceup_szone_added": sorted(
                        set((er.get("final") or {}).get("faceup_szone") or ()) -
                        set((base.get("exec") or {}).get("final", {}).get(
                            "faceup_szone") or ())),
                    "hand_added": sorted(
                        set((er.get("final") or {}).get("hand_codes") or ()) -
                        set((base.get("exec") or {}).get("final", {}).get(
                            "hand_codes") or ())),
                }
        rec["wall_seconds"] = round(time.perf_counter() - t0, 4)
        rows.append(rec)
    verified = [x for x in rows if x.get("engine_verified")]
    sigs = []
    for x in verified:
        sig = _row_signature({"exec": {"final": x.get("final")}})
        retained = x.get("final") or {}
        sigs.append({"base": x["base_codes"], "goal": x["goal"],
                     "field": retained.get("field_codes"),
                     "faceup_szone": retained.get("faceup_szone"),
                     "set_szone": retained.get("set_szone"),
                     "hand_special": [c for c in retained.get("hand_codes", ())
                                      if c not in set(core.FILLERS)],
                     "grave": retained.get("grave"),
                     "normal_used": retained.get("normal_used"),
                     "locks": retained.get("locks")})
    pareto = []
    for i, s in enumerate(sigs):
        dominated = False
        for j, t in enumerate(sigs):
            if i == j:
                continue
            if (set(s["field"]) <= set(t["field"]) and
                    set(s["faceup_szone"]) <= set(t["faceup_szone"]) and
                    set(s["set_szone"]) <= set(t["set_szone"]) and
                    set(s["hand_special"]) <= set(t["hand_special"]) and
                    (set(s["field"]) | set(s["faceup_szone"]) |
                     set(s["set_szone"]) | set(s["hand_special"])) <
                    (set(t["field"]) | set(t["faceup_szone"]) |
                     set(t["set_szone"]) | set(t["hand_special"]))):
                dominated = True
                break
        if not dominated:
            pareto.append(s)
    out = {
        "schema": "r8_extension_v1",
        "extension_candidates": ext,
        "base_single_verified": [r["codes"] for r in base_rows],
        "rows": rows,
        "verified_count": len(verified),
        "goal_count": len(rows),
        "resource_signatures": sigs,
        "pareto_resource_signatures": pareto,
    }
    path = core.R8_DIR / out_sub / "extension.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    core.write_json(path, out)
    return path


def main():
    print(json.dumps({"extension": str(run_extension())}))


if __name__ == "__main__":
    main()
