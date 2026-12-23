"""CLI: full-pool reverse retrieval for a target card.

Usage:
  python -m experiments.circular_v2.r12.discover --card 36458063 --depth 3
"""
import argparse
import json
import sys

from . import common
from .retrieve_target import discover


def _ret_kwargs(a):
    return {
        "max_options": a.max_options,
        "max_providers": a.max_providers,
        "max_cards": a.max_cards,
        "max_expansions": a.max_expansions,
        "time_limit": a.time_limit,
        "max_combo": a.max_combo,
        "keep_child_options": a.keep_child_options,
        "max_transform": a.max_transform,
    }


def failure_summary(res):
    stages = {
        "card_missing_v2": bool(res.get("error")),
        "no_activated_effects": len(res.get("effects") or ()) == 0,
        "no_route": len(res.get("routes") or ()) == 0,
        "routes_unsatisfied": sum(1 for r in res.get("routes") or ()
                                  if not r.get("satisfied")),
        "candidates_unsatisfied": sum(1 for c in res.get("candidates") or ()
                                      if not c.get("satisfied")),
        "requirements_no_provider": [],
        "budget_exhausted": bool((res.get("meta") or {}).get(
            "budget_exhausted")),
        "depth_exhausted_goals": sum(
            1 for e in res.get("effects") or ()
            for gi in e.get("goal_info") or ()
            if gi.get("reason") == "depth_exhausted"),
        "no_option_goals": sum(
            1 for e in res.get("effects") or ()
            for gi in e.get("goal_info") or ()
            if gi.get("reason") == "no_option"),
    }
    for e in res.get("effects") or ():
        for gi in e.get("goal_info") or ():
            if gi.get("n_options") == 0:
                stages["requirements_no_provider"].append({
                    "effect_id": e.get("effect_id"),
                    "goal": gi.get("goal"),
                    "reason": gi.get("reason")})
    return stages


def main(argv=None):
    ap = argparse.ArgumentParser(description="R12 target-card tactic discovery")
    ap.add_argument("--card", type=int, required=True, help="target card id")
    ap.add_argument("--depth", type=int, default=3)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--json-stdout", action="store_true")
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--max-options", type=int, default=8)
    ap.add_argument("--max-providers", type=int, default=120)
    ap.add_argument("--max-cards", type=int, default=40)
    ap.add_argument("--max-expansions", type=int, default=4000)
    ap.add_argument("--time-limit", type=float, default=30.0)
    ap.add_argument("--max-combo", type=int, default=4)
    ap.add_argument("--keep-child-options", type=int, default=3)
    ap.add_argument("--max-transform", type=int, default=40)
    a = ap.parse_args(argv)
    res = discover(a.card, depth=a.depth, ret_kwargs=_ret_kwargs(a))
    res["cli"] = {"seed": a.seed, "args": vars(a)}
    res["failure_stages"] = failure_summary(res)
    out = a.out or str(common.OUT / ("discover_%d_d%d.json" % (a.card,
                                                                a.depth)))
    common.write_json(out, res)
    if a.json_stdout:
        print(json.dumps(res, ensure_ascii=False))
    else:
        meta = res.get("meta") or {}
        print("目标卡: %s (%s) depth=%d" % (res.get("card_name"),
                                          res.get("card_id"), a.depth))
        print("耗时=%.2fs RSS=%sMB 展开=%s 候选=%s 路线=%s budget=%s" % (
            meta.get("elapsed_sec", 0), meta.get("rss_mb"),
            meta.get("expansions"), meta.get("n_candidates_raw"),
            res.get("n_routes_total"), meta.get("budget_exhausted")))
        print("输出: %s" % out)
        for r in (res.get("routes") or [])[:a.top]:
            print("  [%s] %s" % (r.get("effect_id"), r.get("explanation_zh")))
        fs = res["failure_stages"]
        if fs["requirements_no_provider"]:
            print("无提供者的需求: %s" % json.dumps(
                fs["requirements_no_provider"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
