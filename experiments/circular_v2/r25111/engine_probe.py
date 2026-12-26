"""R25.11.1 P3: inspect remaining engine replay failures from R25.11 acceptance."""
import argparse
import json

from experiments.circular_v2.r25111 import paths as P


def run(args):
    P.utf8_stdio(); P.ensure()
    ea = P.read_json(P.OUT.parent / "r2511_results" / "engine_acceptance.json")
    fails = [j for j in (ea.get("jobs") or [])
             if j.get("engine") and not j["engine"].get("ok")]
    by_deck = {}
    for j in fails:
        key = j["deck"]
        row = by_deck.setdefault(key, {"n_fail": 0, "hvecs": {}, "hands": []})
        row["n_fail"] += 1
        h = str(j.get("hvec"))
        row["hvecs"][h] = row["hvecs"].get(h, 0) + 1
        if len(row["hands"]) < 4:
            row["hands"].append(j["hand"])
    # re-run first failing hand to capture full prompt trace and zone diff
    trace = None
    if fails:
        from experiments.circular_v2.r25111 import probe_lib as PL
        from experiments.circular_v2.r25102 import hand_search as HS
        from experiments.circular_v2.r25102 import engine_hand as EH
        j = fails[0]
        pool, _d, fillers, _df = PL.pool()
        deck = PL.build_deck(pool, j["vec"], fillers)
        fill = [int(c) for c in deck.get("fillers") or []]
        opts = {"inert_cids": fill, "inert_mode": "strict",
                "forbid_deck_cids": fill, "forbid_extra_cids": fill}
        res = HS.solve_hand(pool, deck, j["hand"], opts=opts, max_depth=10,
                            max_expansions=200, time_limit=6.0,
                            max_states=700, route_cap=2,
                            experiment="r25111:p3",
                            compute_capabilities="routes")
        routes = [r for r in (res.get("routes") or []) if r.get("steps")]
        if routes:
            r = max(routes, key=lambda x: len(x.get("steps") or []))
            v = EH.verify_route(deck, j["hand"], r, seed=7)
            ch = v.get("chosen") or {}
            trace = {
                "hand": j["hand"], "vec": j["vec"],
                "steps": [(s.get("op"), s.get("card"), s.get("effect"),
                           s.get("targets"), s.get("search"),
                           s.get("discard")) for s in r["steps"]],
                "ok": v.get("ok"), "mismatch": ch.get("mismatch"),
                "unclosed_steps": ch.get("unclosed_steps"),
                "zone_diffs": ch.get("zone_diffs"),
                "prompt_trace": [(t.get("prompt"), t.get("label"),
                                  t.get("step"), t.get("note"))
                                 for t in (ch.get("trace") or [])]}
    out = {"total_runs": len(ea.get("jobs") or []),
           "failed_runs": len(fails),
           "failure_groups": by_deck,
           "diagnostic_trace": trace,
           "classification": {
               "model_semantic_branch_error": (
                   "46640168 e1 has two moves revive/to_hand (or_moves) over "
                   "GRAVE/REMOVED; for an Extra Deck Link target in GRAVE "
                   "ocgcore returned it to Extra Deck (add-to-hand branch) "
                   "instead of reviving it, so the planned next activate of "
                   "2463794 from field was not offered. Model allowed a "
                   "branch that engine chose differently."),
               "engine_response_error": (
                   "replay wrapper only covered first/last SELECT_OPTION; "
                   "this trace exposed no SELECT_OPTION for 46640168 and the "
                   "prompt sequence selected grave target then returned to "
                   "Extra Deck."),
               "unmodeled_optional_branch": (
                   "model treats revive/to_hand as or_moves but does not "
                   "record branch-specific target legality (Extra Deck "
                   "monsters cannot be added to hand; add-to-hand becomes "
                   "return to Extra Deck).")},
           "fix_status": "diagnosed, not fully patched in this round"}
    P.write_json("engine_probe.json", out)
    lines = ["# 引擎分支探测（R25.11.1 P3）", "",
             "- 历史验收运行: %d；失败: %d。" % (
                 out["total_runs"], len(fails)), "",
             "## 失败分组", "", "```json",
             json.dumps(by_deck, ensure_ascii=False, indent=1), "```", "",
             "## 代表失败轨道", "", "```json",
             json.dumps(trace, ensure_ascii=False, indent=1)[:7000], "```",
             "", "## 分类结论", ""]
    for k, v in out["classification"].items():
        lines.append("- **%s**: %s" % (k, v))
    lines += ["", "- 修复状态: " + out["fix_status"], ""]
    P.write_text("TERMINAL_ENGINE_PROBES.md", "\n".join(lines) + "\n")
    print(json.dumps({"failed": len(fails), "groups": list(by_deck)},
                     ensure_ascii=False))
    return out


def main(argv=None):
    argparse.ArgumentParser().parse_args(argv)
    run(None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
