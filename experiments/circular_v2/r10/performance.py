"""Collect R10 experiment timings and result artifact sizes."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "r10_results"
FILES = {
    "discovery": "discovery/matrix_r10.json",
    "reoptimize": "reoptimize/decks.json",
    "ablation": "ablation/ablation.json",
    "exchange": "exchange/exchange.json",
    "synergy": "synergy/synergy.json",
    "synergy_engine": "synergy/synergy_engine.json",
    "deadcard": "deadcard/deadcard.json",
    "selfbias": "selfbias/selfbias.json",
    "selfbias_recompute": "selfbias/recompute_after_new_tactics.json",
    "yushen": "yushen/yushen_diagnosis.json",
    "coverage_compare": "audit/coverage_comparison.json",
    "constraints": "constraints/monotonicity.json",
    "engine_verify": "engine_verify/engine_verify.json",
    "engine_verify_dev20": "engine_verify/dev20/engine_verify.json",
}


def run():
    out = {"schema": "r10_performance_v1", "artifacts": {}}
    for key, rel in FILES.items():
        p = ROOT / rel
        if not p.exists():
            out["artifacts"][key] = {"path": str(p), "exists": False}
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        rec = {"path": str(p), "exists": True,
               "size_bytes": p.stat().st_size}
        for k in ("elapsed_sec", "elapsed", "eval_sec", "opt_sec",
                  "elapsed_note"):
            if k in d:
                rec[k] = d[k]
        for k in ("unique_decks_evaluated", "affordable_combinations",
                  "matrix_rows_count", "marginal_rows_count",
                  "full_routes_E", "route_count_r10"):
            if k in d:
                rec[k] = d[k]
        out["artifacts"][key] = rec
    path = ROOT / "performance.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return out, path


if __name__ == "__main__":
    r, p = run()
    print(json.dumps({"path": str(p),
                      "timings": {k: v.get("elapsed_sec", v.get("elapsed"))
                                  for k, v in r["artifacts"].items()
                                  if v.get("exists")}}))
