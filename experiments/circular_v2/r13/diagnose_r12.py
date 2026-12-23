"""R13: diagnose why R12 reverse retrieval missed the validated 魔女的一击 routes."""
import json
import sqlite3
import sys
from pathlib import Path

from ..r12 import common
from .diagnose_ablate import run_all_ablations
from .diagnose_report import build_report
from .diagnose_sem import card_semantics
from .diagnose_trace import KNOWN, run_instrumented_baseline


def _log(msg):
    print(msg, flush=True)


def main(argv=None):
    out_dir = common.V2_DIR / "r13_results"
    out_dir.mkdir(parents=True, exist_ok=True)
    freeze = json.loads((common.OUT / "wuzhi_freeze.json").read_text(encoding="utf-8"))
    frozen = json.loads((common.OUT / "wuzhi_discover_d3.json").read_text(encoding="utf-8"))
    conn = sqlite3.connect(str(common.CACHE / "index_v2.sqlite3"))
    try:
        per_card = {str(cid): card_semantics(cid, conn) for cid in KNOWN}
    finally:
        conn.close()
    _log("[r13] running instrumented baseline (depth=3, frozen config) ...")
    base = run_instrumented_baseline(3)
    _log("  baseline routes=%s expansions=%s elapsed=%.1fs budget=%s" % (
        base["summary"]["n_routes"], base["summary"]["expansions"],
        base["summary"]["elapsed_sec"], base["summary"]["budget_exhausted"]))
    _log("[r13] running ablation experiments ...")
    ablations = run_all_ablations(log=_log)
    report = build_report(frozen, freeze, per_card, base, ablations)
    out_path = out_dir / "r12_diagnosis.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    _log("[r13] wrote %s (%.1f KB)" % (out_path, out_path.stat().st_size / 1024.0))
    _s = base["summary"]
    _log("baseline: routes=%s known_hits=%s" % (_s["n_routes"], _s["route_known_card_hits"]))
    for r in report["ablation_results"]:
        _log("  %-40s routes=%-4s 79473793=%-3s 41420027=%-3s 31036355=%-3s 29762407=%-3s elapsed=%.1fs budget=%s" % (
            r["config"]["name"], r["n_routes"], r["route_hit_79473793"], r["route_hit_41420027"],
            r["route_hit_31036355"], r["route_hit_29762407"], r["elapsed_sec"], r["budget_exhausted"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
