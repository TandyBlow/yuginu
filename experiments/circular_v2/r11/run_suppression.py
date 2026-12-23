"""Run paired suppression experiments on stored real endboards."""
import json
import time

from ..r8.semantics import SemanticSource
from ..r10 import verify_summary as VS
from . import common, semantics_r11, suppression as SUP


def load_records(path=None):
    path = path or (common.OUT / "endboards" / "endboards_E.jsonl")
    return [json.loads(line) for line in
            path.read_text(encoding="utf-8").splitlines() if line.strip()]


def paired_wilson(a_rows, b_rows, key="solved"):
    n = len(a_rows)
    if not n:
        return None
    a_s = sum(1 for r in a_rows if r.get("a_exec_solved"))
    b_s = sum(1 for r in b_rows if r.get(key))
    return {"n": n, "a_success": a_s, "b_success": b_s,
            "a_rate": round(a_s / n, 6), "b_rate": round(b_s / n, 6),
            "a_ci95": VS.wilson(a_s, n), "b_ci95": VS.wilson(b_s, n),
            "suppression": round((a_s - b_s) / n, 6)}


def run(records=None, goals=("yaosheng_hana", "math_laplace"),
        out_dir=None, policies_extra=True):
    out_dir = out_dir or common.ensure("suppression")
    records = records if records is not None else load_records()
    semantics_r11.apply()
    src = SemanticSource("raw_lua_only")
    t0 = time.perf_counter()
    results = {}
    for gname in goals:
        od = "斩机" if gname.startswith("math") else None
        rows = []
        for rec in records:
            try:
                row = SUP.evaluate_sample(rec, gname, src,
                                          opp_deck_name=od,
                                          policies_extra=policies_extra)
            except Exception as exc:
                row = {"endboard_id": rec.get("id"), "goal_name": gname,
                       "error": str(exc), "a_verified": False,
                       "outcome_class": "runner_error"}
            rows.append(row)
        summary = SUP.summarize(rows)
        paired = {}
        for bkey in sorted(summary["budgets"]):
            b_rows = [r for r in rows if bkey in (r.get("budgets") or {})]
            paired[bkey] = paired_wilson(rows, [r["budgets"][bkey]
                                                for r in b_rows])
        results[gname] = {"rows": rows, "summary": summary,
                          "paired": paired}
    out = {"schema": "r11_suppression_v1",
           "endboard_file": "r11_results/endboards/endboards_E.jsonl",
           "endboard_ids": [r.get("id") for r in records],
           "goals": list(goals), "results": results,
           "elapsed_sec": round(time.perf_counter() - t0, 3)}
    path = common.write_json(out_dir / "suppression.json", out)
    csv_rows = []
    for gname, block in results.items():
        s = block["summary"]
        for bkey, bv in (s.get("budgets") or {}).items():
            csv_rows.append({
                "goal": gname, "budget": bkey, "n": s["n"],
                "a_verified": s["a_verified"], "a_unknown": s["a_unknown"],
                "a_lower": s["a_lower"], "a_upper": s["a_upper"],
                **{k: v for k, v in bv.items()
                   if not isinstance(v, (dict, list))}})
    common.write_csv(out_dir / "suppression.csv", csv_rows)
    src.close()
    return out, path


if __name__ == "__main__":
    res, p = run()
    out = {"path": str(p), "elapsed": res["elapsed_sec"]}
    for g, b in res["results"].items():
        out[g] = {"summary": {k: v for k, v in b["summary"].items()
                              if k != "budgets"},
                  "budgets": {k: {"rate": v["rate"],
                                  "outcomes": v["outcomes"],
                                  "suppression_point":
                                      v["suppression_point"],
                                  "suppression_lower":
                                      v["suppression_lower"],
                                  "suppression_upper":
                                      v["suppression_upper"]}
                              for k, v in b["summary"]["budgets"].items()}}
    print(json.dumps(out, ensure_ascii=False))
