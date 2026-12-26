"""P4 generic re-planning when a search/dump/summon target is naturally in hand."""
import argparse
import json

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import hand_patch as HP
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25102 import hand_state as HST
from experiments.circular_v2.r25102 import paths as P


def _route_facts(r):
    steps = r.get("steps") or []
    searches, discards, normals, triggers = [], [], [], []
    for s in steps:
        op = s.get("op")
        if op == "normal_summon":
            normals.append(int(s.get("card") or 0))
        if s.get("search"):
            searches.extend(int(c) for c in s["search"] if c is not None)
        if s.get("discard"):
            discards.extend(int(c) for c in s["discard"] if c is not None)
        if op == "trigger":
            triggers.append((int(s.get("card") or 0), s.get("effect")))
    return {"searches": searches, "discards": discards,
            "normals": normals, "triggers": triggers,
            "steps": steps, "final_zones": r.get("final_zones"),
            "units": r.get("units"), "route_id": r.get("route_id"),
            "depth": r.get("depth"), "normal_used": r.get("normal_used")}


def run_case(pool, deck, hand, inert, tag, args):
    opts = {"inert_cids": inert, "inert_mode": "strict"}
    res = HS.solve_hand(pool, deck, hand, opts=opts, max_depth=12,
                        max_expansions=args.expansions,
                        time_limit=args.time_limit, max_states=3000,
                        route_cap=args.route_cap, experiment="P4:" + tag,
                        compute_capabilities="routes")
    routes = [EU.compact_route(r) for r in res.get("routes") or []]
    facts = [_route_facts(r) for r in routes]
    return {"tag": tag, "hand": hand, "status": res.get("status"),
            "stats": res.get("stats"), "n_routes": len(routes),
            "routes": facts,
            "aggregate": res.get("aggregate"),
            "quick_caps": len(res.get("quick_capability_union") or [])}


def summarize(facts, target_cids, hand):
    out = {
        "routes": len(facts),
        "search_other_than_in_hand": 0,
        "discard_in_hand_target": 0,
        "search_then_discard_same_entity": 0,
        "in_hand_target_used_directly": 0,
        "in_hand_target_never_used": 0,
        "examples": [],
    }
    handset = set(hand)
    for f in facts:
        if any((not f["searches"]) or
               any(s not in target_cids for s in f["searches"])
               for _ in [0]):
            pass
        if any(s not in handset for s in f["searches"]) and \
                any(t in handset for t in target_cids):
            out["search_other_than_in_hand"] += 1
        if any(d in target_cids for d in f["discards"]):
            out["discard_in_hand_target"] += 1
        if any(s in f["discards"] for s in f["searches"]):
            out["search_then_discard_same_entity"] += 1
        used_direct = any(c in target_cids for c in f["normals"]) or \
            any(c in target_cids for c, _ in f["triggers"]) or \
            any(c in target_cids for c in f["discards"])
        if used_direct:
            out["in_hand_target_used_directly"] += 1
        if not any(c in target_cids for c in
                   f["searches"] + f["discards"] + f["normals"] +
                   [c for c, _ in f["triggers"]]):
            out["in_hand_target_never_used"] += 1
        if len(out["examples"]) < 3:
            out["examples"].append({
                "route_id": f["route_id"], "searches": f["searches"],
                "discards": f["discards"], "normals": f["normals"],
                "triggers": f["triggers"],
                "final_field": (f["final_zones"] or {}).get("field"),
                "final_grave": (f["final_zones"] or {}).get("grave"),
                "final_hand": (f["final_zones"] or {}).get("hand"),
                "steps": [(s.get("op"), s.get("card"), s.get("effect"),
                           s.get("search"), s.get("discard"),
                           s.get("targets"), s.get("materials"))
                          for s in f["steps"]]})
    return out


def extra_copy_check(pool, hand, fillers):
    """Check 天国之乱 fusion legality when extra copy is consumed or not."""
    from experiments.circular_v2.r25102 import hand_patch as HP2
    zones = {"hand": {fillers[0]: 1, fillers[1]: 1, 71593652: 1},
             "field": {28143384: 1, 49867899: 1},
             "grave": {2463794: 1, 19000848: 1, 96576187: 1},
             "banished": {98567237: 1}, "szone": {}}
    out = {}
    for copies in (1, 2):
        deck, fl = EU.component_deck(extra_copies=2, counts=3)
        extra = [2463794, 49867899, 28143384] + [46640168] * copies
        deck = dict(deck, extra=extra)
        h2 = [fillers[0], fillers[1], fillers[2], fillers[3], 71593652]
        st = HST.from_snapshot(
            zones, extra_used={2463794: 1, 49867899: 1, 28143384: 1,
                               46640168: 1} if copies >= 1 else {})
        st["normal_used"] = True
        o = HP.hand_opts(deck, h2, inert_cids=fillers[:4],
                         inert_mode="strict")
        view = HP.make_view(pool, deck)
        mv = [m for m in HP.hand_expand(st, view, o)
              if m[0] == "action" and int(m[1]) == 71593652]
        applied = sum(len(HP.hand_apply(st, view, m, o)) for m in mv)
        out["extra_copies_%d" % copies] = {
            "extra": extra,
            "action_offered": bool(mv),
            "applied_states": applied,
            "reason": "target 46640168 still in extra" if copies > 1 else
                      "only copy 46640168 already used"}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--hand", default="")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--expansions", type=int, default=800)
    ap.add_argument("--time-limit", type=float, default=25.0)
    ap.add_argument("--route-cap", type=int, default=6)
    ap.add_argument("--out", default="target_in_hand.json")
    ap.add_argument("--md", default="TARGET_IN_HAND_REPORT.md")
    ap.add_argument("--engine-verify", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    fillers = DK.neutral_fillers(pool, 80)
    deck, _ = EU.component_deck(extra_copies=2, counts=3)
    cases = []
    specs = [
        ("lurrie_in_hand", [98567237, 97651498, fillers[0], fillers[1],
                            fillers[2]], [97651498]),
        ("wei_in_hand", [98567237, 96576187, fillers[0], fillers[1],
                         fillers[2]], [96576187]),
        ("buuy_in_hand", [98567237, 19000848, fillers[0], fillers[1],
                          fillers[2]], [19000848]),
        ("search_target_already_in_hand_both",
         [98567237, 96576187, 97651498, fillers[0], fillers[1]],
         [96576187, 97651498]),
        ("single_keisheng_self_discard",
         [98567237, fillers[0], fillers[1], fillers[2], fillers[3]],
         [98567237]),
    ]
    for tag, hand, targets in specs:
        if args.hand and tag != args.hand:
            continue
        inert = [c for c in hand if c in fillers]
        r = run_case(pool, deck, hand, inert, tag, args)
        r["summary"] = summarize(r["routes"], set(targets), hand)
        r["target_cids"] = targets
        cases.append(r)
    extra = extra_copy_check(pool, None, fillers)
    out = {"cases": cases, "extra_copy_check": extra,
           "deck_id": DK.deck_id(deck)}
    P.write_json(args.out, out)
    P.write_text(args.md, render_md(out))
    print(json.dumps({"cases": [c["tag"] for c in cases],
                      "extra": extra}, ensure_ascii=False))
    return 0


def render_md(out):
    lines = ["# 检索目标自然上手后的重新规划（R25.10.2 P4）", ""]
    for c in out["cases"]:
        lines.append("## " + c["tag"])
        lines.append("hand=`%s` status=%s routes=%s" % (
            c["hand"], c["status"], c["n_routes"]))
        lines.append("summary=`%s`" % json.dumps(c["summary"],
                                                ensure_ascii=False))
        lines.append("")
    lines += ["## 额外卡组目标已被使用（天国之乱融合目标 46640168）",
              "```json",
              json.dumps(out.get("extra_copy_check"), ensure_ascii=False,
                         indent=1), "```", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
