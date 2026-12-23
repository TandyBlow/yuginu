"""CLI: discover a tactic for an arbitrary target card, optionally engine-verified."""
import argparse
import json
import sys
from pathlib import Path

from .common import Ctx, card_name, read_json, write_json, OUT
from .exp_util import base_cfg
from .planner import Solver
from .engine_verify import verify_plan, compact_record
from .cegar import cegar_discover

STATE_MAP = {
    "empty": "D", "both-empty": "D", "D": "D",
    "opp-generic": "C", "C": "C",
    "our-given": "B_our_only", "B_our_only": "B_our_only",
    "directed": "B", "B": "B",
    "abstract": "A", "A": "A",
}


def candidate_effects(ctx, cid, effect_id=None):
    card = ctx.card(cid) or {}
    out = []
    for e in card.get("effects") or ():
        eid = e.get("effect_id")
        if effect_id is not None and eid != effect_id:
            continue
        prof = Solver(ctx, base_cfg("D")).profile_of(cid, eid)
        if prof is None:
            continue
        if effect_id is None and not (prof["active"] and
                                      (prof["events"] or
                                       prof["events_any"])):
            continue
        out.append(eid)
    if effect_id is not None and not out:
        out = [effect_id]
    return out


def make_cfg(args):
    group = STATE_MAP[args.state]
    cfg = base_cfg(group, max_hand=args.max_hand, max_turns=args.max_turns,
                   max_nodes=args.max_nodes, time_limit=args.time_limit,
                   max_plans=args.max_plans)
    if args.opp_hand is not None:
        cfg["opp_hand"] = args.opp_hand
    return cfg


def process_effect(ctx, cid, eff, args, cfg):
    res = {"effect": eff}
    if args.cegar:
        cg = cegar_discover(ctx, cid, cfg, effect_id=eff,
                            max_iter=args.cegar_iters,
                            max_plans=args.max_plans,
                            verify_replay=args.replay)
        res["cegar"] = {"log": cg["log"], "rules": cg["rules"]}
        fin = cg["final"]
        if fin:
            res["plan"] = fin["plan"]
            res["verification"] = fin["verification"]
            res["verified"] = True
        else:
            res["verified"] = False
            res["failure_reason"] = "cegar_no_verified_plan"
        return res
    solver = Solver(ctx, cfg)
    plans = solver.plan_target(cid, effect_id=eff, max_plans=args.max_plans)
    res["solver_stats"] = solver.budget.stats()
    res["plans_found"] = len(plans)
    if not plans:
        res["verified"] = False
        res["failure_reason"] = ("budget_exhausted_no_plan"
                                 if solver.budget.exhausted
                                 else "no_plan_complete")
        return res
    best = None
    attempts = []
    if not (args.verify_engine or args.replay):
        res["plan"] = plans[0]
        res["plan_found"] = True
        res["verified"] = False
        res["failure_reason"] = None
        return res
    for pl in plans:
        if True:
            v = verify_plan(pl, replay=args.replay, keep_record=args.replay,
                            seed=args.seed)
            lv = v["verification"]
            attempts.append({"rank": pl.get("rank"),
                             "verified_level": lv["verified_level"],
                             "failure_reason": lv["failure_reason"],
                             "levels": lv["levels"]})
            if lv["levels"]["L5"] and lv["levels"]["L4"]:
                best = (pl, lv)
                if args.replay and "record" in v:
                    res["engine_record"] = compact_record(v["record"])
                break
            if best is None and lv["levels"]["L4"]:
                best = (pl, lv)
        else:
            best = (pl, None)
            break
    if best is None:
        res["attempts"] = attempts
        res["verified"] = False
        res["failure_reason"] = (attempts[-1]["failure_reason"] if attempts
                                 else "no_plan")
        res["plan"] = plans[0]
        return res
    pl, lv = best
    res["plan"] = pl
    res["attempts"] = attempts
    if lv is not None:
        res["verification"] = lv
    res["verified"] = bool(lv and lv["levels"]["L5"])
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--card", type=int, required=True)
    ap.add_argument("--effect", default=None)
    ap.add_argument("--state", default="empty", choices=sorted(STATE_MAP))
    ap.add_argument("--max-hand", type=int, default=5)
    ap.add_argument("--max-turns", type=int, default=3)
    ap.add_argument("--max-nodes", type=int, default=1000)
    ap.add_argument("--time-limit", type=float, default=20.0)
    ap.add_argument("--max-plans", type=int, default=3)
    ap.add_argument("--opp-hand", type=int, default=5)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--verify-engine", action="store_true")
    ap.add_argument("--replay", action="store_true")
    ap.add_argument("--cegar", action="store_true")
    ap.add_argument("--cegar-iters", type=int, default=4)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args(argv)
    ctx = Ctx()
    cfg = make_cfg(args)
    out_path = Path(args.json_out) if args.json_out else (
        OUT / ("discover_%d.json" % args.card))
    cfg_key = {"card": args.card, "effect": args.effect, "state": args.state,
               "max_hand": cfg["max_hand"], "max_turns": cfg["max_turns"],
               "max_nodes": cfg["max_nodes"],
               "time_limit": cfg["time_limit"], "seed": args.seed,
               "cegar": args.cegar}
    state = {"config": cfg_key, "card": args.card,
             "card_name": card_name(args.card), "effects": {},
             "status": "in_progress"}
    if args.resume and out_path.exists():
        try:
            old = read_json(out_path)
            if old.get("config") == cfg_key:
                state = old
                if state.get("status") == "complete":
                    print(state.get("summary_zh", "already complete"))
                    return 0
        except Exception:
            pass
    effects = candidate_effects(ctx, args.card, args.effect)
    for eff in effects:
        key = eff
        prev = state["effects"].get(key)
        if args.resume and prev and (prev.get("plan") or
                                     prev.get("failure_reason") or
                                     prev.get("verified") is not None):
            continue
        res = process_effect(ctx, args.card, eff, args, cfg)
        state["effects"][key] = res
        state["status"] = "in_progress"
        write_json(out_path, state)
    state["status"] = "complete"
    lines = ["目标卡：%s(%d)" % (state["card_name"], args.card)]
    any_ok = False
    for eff, res in state["effects"].items():
        lv = (res.get("verification") or {}).get("verified_level")
        if res.get("plan_found") and not res.get("verified"):
            status = "发现抽象计划（未做引擎验证）"
        else:
            status = ("通过 " + lv if res.get("verified") else
                      "未通过（%s）" % res.get("failure_reason", "no_plan"))
        lines.append("效果 %s：%s" % (eff, status))
        if res.get("plan"):
            lines.append(res["plan"].get("explanation_zh", ""))
        if res.get("verified") or res.get("plan_found"):
            any_ok = True
    state["summary_zh"] = "\n".join(lines)
    write_json(out_path, state)
    print(state["summary_zh"])
    print("JSON: %s" % out_path)
    return 0 if any_ok or not (args.verify_engine or args.cegar) else 1


if __name__ == "__main__":
    sys.exit(main())
