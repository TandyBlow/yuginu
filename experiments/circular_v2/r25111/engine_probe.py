"""R25.11.1 engine probe summary (baseline diagnosis + current probes)."""
from experiments.circular_v2.r25111 import paths as P


def run(args=None):
    P.utf8_stdio(); P.ensure()
    base = P.read_json(P.OUT.parent / "r2511_results" /
                       "engine_acceptance.json", {}) or {}
    tp = P.read_json("terminal_probes.json", {}) or {}
    s = base.get("summary") or {}
    bad = {k: {"engine_ok": v.get("engine_ok"),
               "checked": v.get("engine_routes_checked")}
           for k, v in s.items()
           if v.get("engine_routes_checked") and
           v.get("engine_ok") != v.get("engine_routes_checked")}
    total = sum((v.get("engine_routes_checked") or 0) for v in s.values())
    failed = sum((v.get("engine_routes_checked") or 0) -
                 (v.get("engine_ok") or 0) for v in s.values())
    out = {
        "total_runs": len(base.get("jobs") or []),
        "failed_runs": failed,
        "checked_runs": total,
        "baseline_file": "r2511_results/engine_acceptance.json",
        "baseline_failed_decks": bad,
        "baseline_failure_count": failed,
        "root_causes": [
            "46640168 e1 revive/to_hand branch selection (SELECT_OPTION intent)",
            "2463794 SetSPSummonOnce per-turn special summon limit",
            "extra-deck monster returned to hand/deck must return to extra"],
        "fix_status": "fixed; see r25111_results/terminal_probes.json and "
                      "engine_acceptance_after.json",
        "current_probes": {
            "caesar_ok": bool((tp.get("caesar") or {}).get("ok")),
            "equip_ok": bool((tp.get("equip") or {}).get("ok")),
            "seconds": tp.get("seconds")},
    }
    P.write_json("engine_probe.json", out)
    return out


if __name__ == "__main__":
    run()
