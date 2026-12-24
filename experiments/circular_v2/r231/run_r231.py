"""Run all R23.1 experiments and write consolidated metrics."""
import argparse
import json
import time

from . import acceptance_eval as AE
from . import audit_r23 as AU
from . import counterfactual_v2 as CF
from . import engine_lab as EL
from . import hand_api as HA
from . import paths
from . import starter_quality as SQ
from . import virtual_cards as VC
from . import virtual_identity as VI

STEPS = {
    "acceptance": AE.run, "audit": AU.run, "counterfactual": CF.run,
    "virtual_cards": VC._run, "virtual_identity": VI.run,
    "starter_quality": SQ.run, "engine": EL.run, "hand_api": HA.run,
}


def _rss():
    try:
        import psutil
        return psutil.Process().memory_info().rss
    except Exception:
        return None


def _load(name):
    p = paths.OUT / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def metrics():
    acc = _load("acceptance_r231_results.json")
    eng = _load("engine_validation_r231.json")
    sq = _load("starter_quality_r231.json")
    cf = _load("counterfactual_r231.json")
    vc = _load("virtual_cards_r231.json")
    vi = _load("virtual_identity_r231.json")
    ha = _load("hand_analysis_r231.json")
    au = _load("r23_acceptance_audit.json")
    out = {}
    if acc:
        s = acc.get("summary") or {}
        rows = acc.get("user") or []
        u = s.get("user") or {}
        nd = s.get("heldout_non_disputed") or {}
        dd = s.get("heldout_disputed") or {}
        out["acceptance"] = {
            "user_entries": u.get("entries"), "user_passed": u.get("passed"),
            "heldout_non_disputed_entries": nd.get("entries"),
            "heldout_non_disputed_passed": nd.get("passed"),
            "heldout_disputed_entries": dd.get("entries"),
            "heldout_disputed_passed": dd.get("passed"),
            "unknown": u.get("unknown"),
            "role_metrics_n": {k: v.get("n") for k, v in
                               (u.get("role_metrics") or {}).items()},
        }
        all_rows = rows + (acc.get("heldout_all") or [])
        out["acceptance"]["nodes"] = sum(r.get("nodes") or 0 for r in all_rows)
        out["acceptance"]["budget_exhausted_rows"] = sum(
            1 for r in all_rows if r.get("budget_exhausted"))
        out["acceptance"]["semantic_status"] = {
            s: sum(1 for r in all_rows if r.get("semantic_status") == s)
            for s in {r.get("semantic_status") for r in all_rows}}
    if eng:
        out["engine"] = eng.get("stats")
    if sq:
        out["starter_quality"] = {
            "environments": len(sq.get("matrix") or {}),
            "dimensions": len(sq.get("dimensions") or []),
            "pairwise": sq.get("pairwise_env"),
        }
    if cf:
        out["counterfactual"] = {"rows": len(cf.get("rows") or [])}
    if vc:
        out["virtual_cards"] = {"rows": len(vc.get("rows") or [])}
    if vi:
        out["virtual_identity"] = {k: list(v.keys()) for k, v in vi.items()
                                   if isinstance(v, dict) and k not in (
                                       "schema", "note")}
    if ha:
        out["hand_api"] = {"sample_envs": len(ha.get("sample_envs") or {}),
                           "r24_cases": len(ha.get("r24_cases") or [])}
    if au:
        out["audit"] = au.get("summary")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    names = [x.strip() for x in args.only.split(",") if x.strip()] or list(STEPS)
    t0 = time.perf_counter()
    rss0 = _rss()
    for name in names:
        t1 = time.perf_counter()
        STEPS[name]()
        print("%s %.3fs" % (name, time.perf_counter() - t1), flush=True)
    summary = metrics()
    summary["run"] = {"steps": names,
                      "elapsed_s": round(time.perf_counter() - t0, 3),
                      "rss_before": rss0, "rss_after": _rss()}
    paths.write_json(paths.OUT / "r231_summary.json", summary)
    print(json.dumps(summary.get("run"), ensure_ascii=False))


if __name__ == "__main__":
    main()
