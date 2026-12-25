"""Command-line interface for R25.2 backward solving and engine verification."""
import argparse
import json
import sys
from collections import Counter

from experiments.circular_v2.r251 import cards as C

from . import backward as B
from . import backward_setup as BS
from . import goals as G
from . import paths as P
from . import verify as V


def _ints(text):
    return [int(x) for x in str(text or "").replace(" ", "").split(",") if x]


def _cards(mapping):
    return "、".join(f"{C.name(int(k))}({k})x{v}" for k, v in mapping.items()) or "无"


def _step_zh(step):
    op = step.get("op")
    if op == "normal_summon":
        return f"通常召唤 {C.name(step['card'])}({step['card']})"
    if op == "xyz_summon":
        mats = "、".join(f"{C.name(c)}({c})" for c in step.get("materials") or ())
        return f"用 {mats} 超量召唤 {C.name(step['target'])}({step['target']})"
    card = step.get("card")
    who = f"{C.name(card)}({card})"
    extra = []
    for c in step.get("costs") or ():
        if c.get("cid") is not None:
            extra.append(f"支付 {C.name(c['cid'])}({c['cid']}) 从{c.get('zone')}")
    for t in step.get("targets") or ():
        extra.append(f"对象 {C.name(t)}({t})")
    for s in step.get("search") or ():
        extra.append(f"检索 {C.name(s)}({s})")
    verb = "触发" if op == "trigger" else "发动"
    tail = ("；" + "，".join(extra)) if extra else ""
    return f"{verb} {who} 的效果 {step.get('effect')}{tail}"


def route_zh(plan, vr=None):
    lines = []
    if plan.get("hand_req") is not None:
        lines.append("推导起手：" + _cards(plan.get("hand_req") or {}))
    lines.append("步骤：")
    for i, s in enumerate(plan.get("steps") or (), 1):
        lines.append(f"  {i}. {_step_zh(s)}")
    if plan.get("final"):
        fin = plan["final"]
        field = "、".join(
            f"{C.name(e.get('code', e.get('cid')))}({e.get('code', e.get('cid'))})"
            f"[素材:{','.join(str(x) for x in (e.get('overlays') or e.get('mats') or ()))}]"
            for e in fin.get("mzone") or ()) or "空"
        lines.append("抽象终场：" + field)
    if vr is not None:
        lines.append(
            f"引擎校验：G1={vr.get('g1_legal_xyz')} G2={vr.get('g2_material_condition')} "
            f"G3={vr.get('g3_granted_negate')} 存活={vr.get('target_survived_probe')}")
        pr = vr.get("probe") or {}
        lines.append(
            f"赋予效果探针：offered={pr.get('offered')} used={pr.get('used')} "
            f"negated={pr.get('negated')}")
    return "\n".join(lines)


def _goal(args, deck):
    if args.generic_goal:
        gs = G.infer_goals(deck, capability="negate", scope="omni")
        if args.target is not None:
            gs = [g for g in gs if int(g["target"]) == int(args.target)]
        return gs
    if args.target is None:
        raise SystemExit("--target is required unless --generic-goal")
    goal = {"target": int(args.target)}
    if args.granted_by is not None:
        goal.update({"goal_level": "G3", "granted_by": int(args.granted_by),
                     "material_card": int(args.material_card or args.granted_by)})
    else:
        goal["goal_level"] = args.goal_level
        if args.material_card is not None:
            goal["material_card"] = int(args.material_card)
    return [goal]


def _solve_one(goal, dex, args, hand, field, grave, szone):
    res = B.solve(dex, goal, hand=hand, field=field, grave=grave, szone=szone,
                  normal_used=args.normal_used,
                  max_hand=args.max_hand, budget=args.budget,
                  max_order_nodes=args.max_order_nodes,
                  max_solutions=args.max_solutions,
                  max_material_sets=args.max_material_sets,
                  opp_field=args.opp_field)
    plans = res.get("solutions") or []
    if not plans:
        return {"goal": goal, "solver": res, "selected": None,
                "route_zh": "未找到合法路线"}
    best = min(plans, key=lambda s: (sum((s.get("hand_req") or {}).values()),
                                     len(s.get("steps") or ()), s["plan_hash"]))
    ph_before = BS._plan_hash(best["steps"])
    out = {"goal": goal, "solver_stats": res.get("stats"),
           "solutions_found": len(plans), "plan_hash_pre_engine": ph_before,
           "selected": best}
    vr = None
    if args.verify:
        verify_hand = hand if hand is not None else None
        vr = V.verify_plan(
            dex, best, hand=verify_hand, field=field, grave=grave, szone=szone,
            material_card=goal.get("material_card"),
            material_filter=goal.get("material_filter"),
            opp_hand=_ints(args.opp_hand) if args.opp_hand else None,
            probe=(goal.get("goal_level") == "G3"),
            probe_detach_cid=args.probe_detach, seed=args.seed)
        out["verification"] = vr
    out["route_zh"] = route_zh(best, vr)
    return out


def build_parser():
    ap = argparse.ArgumentParser(description="R25.2 backward resource solver")
    ap.add_argument("--deck", required=True)
    ap.add_argument("--target", type=int)
    ap.add_argument("--granted-by", type=int)
    ap.add_argument("--material-card", type=int)
    ap.add_argument("--goal-level", default="G2", choices=("G1", "G2", "G3"))
    ap.add_argument("--generic-goal", action="store_true")
    ap.add_argument("--hand", help="fixed starting hand, comma separated IDs")
    ap.add_argument("--infer-hand", action="store_true")
    ap.add_argument("--max-hand", type=int, default=5)
    ap.add_argument("--field", default="")
    ap.add_argument("--grave", default="")
    ap.add_argument("--szone", default="")
    ap.add_argument("--opp-field", default="")
    ap.add_argument("--opp-hand", default="")
    ap.add_argument("--normal-used", action="store_true")
    ap.add_argument("--budget", type=int, default=150000)
    ap.add_argument("--max-solutions", type=int, default=24)
    ap.add_argument("--max-material-sets", type=int, default=2000)
    ap.add_argument("--max-order-nodes", type=int, default=30000)
    ap.add_argument("--verify", dest="verify", action="store_true", default=True)
    ap.add_argument("--no-verify", dest="verify", action="store_false")
    ap.add_argument("--probe-detach", type=int)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    dex = P.read_ydk(args.deck)
    if args.infer_hand:
        hand = None
    elif args.hand is not None:
        hand = _ints(args.hand)
    else:
        raise SystemExit("pass --hand or --infer-hand")
    field, grave, szone = _ints(args.field), _ints(args.grave), _ints(args.szone)
    args.opp_field = _ints(args.opp_field) if args.opp_field else None
    goals = _goal(args, dex)
    if not goals:
        raise SystemExit("no matching goal inferred")
    results = [_solve_one(g, dex, args, hand, field, grave, szone)
               for g in goals]
    payload = {"deck": args.deck, "hand_mode": "infer" if hand is None else "fixed",
               "hand": hand, "field": field, "grave": grave, "szone": szone,
               "results": results}
    if args.out:
        P.ensure(P.Path(args.out).parent)
        P.write_json(args.out, payload)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=1, default=str))
    else:
        for r in results:
            print(r["route_zh"])
            if r.get("verification") is not None:
                print("引擎日志尾：",
                      [(t.get("prompt"), t.get("label"), t.get("note"))
                       for t in (r["verification"].get("trace") or [])[-6:]])
            print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
