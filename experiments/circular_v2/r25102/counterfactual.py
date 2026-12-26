"""P2 remaining-resource counterfactuals and complementarity (CLI)."""
import argparse
import json

from experiments.circular_v2.r25102 import cf_resources as CFR
from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import hand_patch as HP
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25102 import hand_state as HST
from experiments.circular_v2.r25102 import paths as P


def _tags(caps):
    out = set()
    for k in caps or ():
        s = str(k)
        if s.startswith("tag:"):
            p = s.split(":")
            if len(p) >= 3:
                out.add(p[1] + ":" + p[2])
    return sorted(out)


def _state_from_route(route):
    return HST.from_snapshot(
        route.get("final_zones") or {}, hopt=route.get("hopt_used") or {},
        normal_used=bool(route.get("normal_used")),
        locks=route.get("locks") or [],
        deck_used=route.get("deck_used") or {},
        extra_used=route.get("extra_used") or {})


def _cont_job(job_id, deck, hand, st, base_opts, restriction, expansions,
              time_limit, route_cap=2):
    opts = dict(base_opts)
    opts.update(restriction or {})
    return {"job_id": job_id, "tag": job_id, "hand_name": "cf",
            "deck": deck, "hand": list(hand), "opts": opts,
            "initial_state": st, "max_depth": 8,
            "max_expansions": int(expansions), "time_limit": float(time_limit),
            "max_states": 1500, "route_cap": int(route_cap),
            "compute_capabilities": "routes", "experiment": "P2:" + job_id}


def _delta(base_res, res):
    bc = set(base_res.get("quick_capability_union") or [])
    rc = set(res.get("quick_capability_union") or [])
    lost = sorted(bc - rc)
    gained = sorted(rc - bc)
    return {
        "status": res.get("status"), "n_states": res.get("n_states"),
        "caps_lost": lost, "caps_gained": gained,
        "tags_lost": _tags(lost), "tags_gained": _tags(gained),
        "units_base": base_res.get("best_units") or {},
        "units_alt": res.get("best_units") or {},
        "n_routes": len(res.get("routes") or []),
        "normal_unused_possible": any(
            not r.get("normal_used") for r in res.get("routes") or []),
        "max_hand_remaining": max(
            [sum((r.get("final_zones") or {}).get("hand", {}).values())
             for r in res.get("routes") or []] or [None]),
        "stats": res.get("stats"),
    }


def run_hand(pool, deck, hand, base_opts, args):
    base = HS.solve_hand(
        pool, deck, hand, opts=base_opts, max_depth=12,
        max_expansions=args.expansions, time_limit=args.time_limit,
        max_states=3000, route_cap=args.route_cap,
        experiment="P2:terminal", compute_capabilities="routes")
    if not base.get("routes"):
        return {"ok": False, "base_status": base.get("status"),
                "base_stats": base.get("stats")}
    route = base["routes"][0]
    st = _state_from_route(route)
    opts = HP.hand_opts(deck, hand, **base_opts)
    base_job = _cont_job("base", deck, hand, st, base_opts, {},
                         args.expansions, args.time_limit)
    base_res = EU.run_job(base_job)
    resources = CFR.enumerate_resources(pool, deck, hand, st, opts)
    jobs = []
    for res in resources:
        jobs.append(_cont_job(res["rid"], deck, hand, st, base_opts,
                              res["restriction"], args.expansions,
                              args.time_limit))
    results = EU.parallel_map(jobs, workers=args.workers)
    rows = []
    base_routes = base_res.get("routes") or []
    for res, rj in zip(resources, results):
        d = _delta(base_res, rj)
        used_any = any(CFR.uses_resource(r, res) for r in base_routes)
        first = any(CFR.uses_resource({"steps": (r.get("steps") or [])[:1]},
                                      res) for r in base_routes)
        rows.append({**res, "delta": d, "used_in_continuation": used_any,
                     "used_at_first_step": first,
                     "no_use_found": not d["caps_lost"] and not used_any})
    # complementarity among resources with no individual capability loss
    zero = [r for r in rows if not r["delta"]["caps_lost"]][:6]
    pair_jobs = []
    for i in range(len(zero)):
        for j in range(i + 1, len(zero)):
            a, b = zero[i], zero[j]
            pid = "pair:%s+%s" % (a["rid"], b["rid"])
            pair_jobs.append(_cont_job(
                pid, deck, hand, st, base_opts,
                CFR.merge_restrictions([a, b]),
                args.expansions, args.time_limit))
    if not pair_jobs and len(rows) >= 2:
        a, b = rows[0], rows[1]
        pair_jobs.append(_cont_job(
            "pair:%s+%s" % (a["rid"], b["rid"]), deck, hand, st,
            base_opts, CFR.merge_restrictions([a, b]),
            args.expansions, args.time_limit))
    pair_results = EU.parallel_map(pair_jobs, workers=args.workers)
    pairs = []
    for pj, pr in zip(pair_jobs, pair_results):
        d = _delta(base_res, pr)
        pairs.append({"pair": pj["tag"], "delta": d,
                      "complementarity": bool(d["caps_lost"])})
    eng = None
    if args.engine_verify:
        from experiments.circular_v2.r25102 import engine_hand as EH
        eng = EH.verify_route(deck, hand, route)
        adv = EH.advance_turns(deck, hand, route) if eng.get("ok") else None
        eng = {"verify_ok": eng.get("ok"),
               "chosen": {k: eng.get("chosen", {}).get(k) for k in
                          ("executed", "checks_all", "zones_match_model",
                           "zone_diffs", "mismatch")},
               "zones_engine": (eng.get("chosen") or {}).get("zones_engine"),
               "advance": {k: (adv or {}).get(k) for k in
                           ("ok", "mismatch", "milestones")}}
    return {"ok": True, "route_id": route.get("route_id"),
            "route_zones": route.get("final_zones"),
            "route_steps": route.get("steps"),
            "terminal_resources": HST.ledger(st),
            "base_continuation": {
                "status": base_res.get("status"),
                "n_states": base_res.get("n_states"),
                "caps": len(base_res.get("quick_capability_union") or []),
                "tags": _tags(base_res.get("quick_capability_union") or []),
                "units": base_res.get("best_units") or {},
                "routes": base_res.get("routes") or []},
            "resources": rows, "pairs": pairs,
            "engine_verify": eng}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--hand", default="")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--expansions", type=int, default=600)
    ap.add_argument("--time-limit", type=float, default=20.0)
    ap.add_argument("--route-cap", type=int, default=4)
    ap.add_argument("--out", default="remaining_resource.json")
    ap.add_argument("--md", default="REMAINING_RESOURCE_REPORT.md")
    ap.add_argument("--engine-verify", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    deck, fillers = EU.component_deck(extra_copies=2, counts=3)
    if args.hand:
        hand = [int(x) for x in args.hand.split(",") if x.strip()]
    else:
        hand = [98567237, 96576187, 97651498, fillers[0], fillers[1]]
    inert = [int(c) for c in hand if int(c) in set(fillers)]
    base_opts = {"inert_cids": inert, "inert_mode": "strict"}
    res = run_hand(pool, deck, hand, base_opts, args)
    res["hand"] = hand
    res["deck_id"] = DK.deck_id(deck)
    P.write_json(args.out, res)
    P.write_text(args.md, render_md(res))
    print(json.dumps({"ok": res.get("ok"),
                      "resources": len(res.get("resources") or []),
                      "pairs": len(res.get("pairs") or [])},
                     ensure_ascii=False))
    return 0


def render_md(res):
    lines = ["# 剩余资源实际价值（R25.10.2 P2）", "",
             "手牌: `%s`；终场路线: `%s`" % (res.get("hand"),
                                          res.get("route_id")), ""]
    if not res.get("ok"):
        lines += ["基础求解未找到终场：`%s`" % res.get("base_status"), ""]
        return "\n".join(lines)
    lines += ["## 终场", "```json",
              json.dumps(res.get("route_zones"), ensure_ascii=False),
              "```", "",
              "## 资源反事实", "",
              "| rid | kind | 资源 | 首步使用 | 继续使用 | 未发现用途 | 能力损失标签 | 新增方向 |",
              "|---|---|---|---|---|---|---|---|"]
    for r in res.get("resources") or []:
        d = r["delta"]
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["rid"], r["kind"], r.get("label") or r["rid"],
            r.get("used_at_first_step"), r.get("used_in_continuation"),
            r.get("no_use_found"),
            ",".join(d.get("tags_lost") or []) or "无",
            ",".join(d.get("tags_gained") or []) or "无"))
    lines += ["", "未发现用途不等于毫无价值；记录为未发现用途。", "",
              "## 互补性反事实", ""]
    for p in res.get("pairs") or []:
        lines.append("- %s: 联合损失=%s complementarity=%s" % (
            p["pair"], p["delta"].get("tags_lost"), p["complementarity"]))
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
