"""P7 backward demand propagation and terminal realization (CLI)."""
import argparse
import json
import time

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r2510 import state as ST

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import hand_patch as HP
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25102 import hand_state as HST
from experiments.circular_v2.r25102 import record as REC
from experiments.circular_v2.r25102 import paths as P


def fusion_demand(pool, deck, hand, st, opts, trap_cid=71593652):
    from experiments.circular_v2.r2510 import extra as EX
    o = dict(opts)
    o["allow_external"] = True
    act = next((a for a in pool.actions(trap_cid) if a.get("eid") == "e1"), None)
    if act is None:
        return {"ok": False, "reason": "no_fusion_action"}
    targets = EX.extra_targets_for_effect(pool, act)
    grave_fiends = []
    for cid in st["grave"]:
        m = C.meta(int(cid))
        if C.is_monster(int(cid)) and int(m.get("race") or 0) in (4, 8):
            grave_fiends.append({
                "cid": int(cid), "name": DK.name_of(int(cid)),
                "count": int(st["grave"][cid]),
                "race": int(m.get("race") or 0),
                "attr": int(m.get("attribute") or 0),
                "light_fiend": int(m.get("race") or 0) == 8 and
                int(m.get("attribute") or 0) == 16})
    avail_now, missing = [], []
    for tgt in targets:
        combos = EX.combo_refs_for_fusion_effect(pool, st, act, tgt, cap=2)
        extra_left = int((opts.get("extra_avail") or {}).get(tgt, 0)) - \
            int((st.get("extra_req") or {}).get(tgt, 0))
        row = {"cid": int(tgt), "name": DK.name_of(int(tgt)),
               "in_extra_deck": tgt in (opts.get("extra_pool") or []),
               "extra_copies_left": extra_left,
               "combos_now": len(combos),
               "sample_materials": [[r.get("cid") for r in combo]
                                    for combo in combos[:2]]}
        if combos and extra_left > 0:
            avail_now.append(row)
        else:
            missing.append(row)
    # synthetic material probe: how many Light Fiend materials unlock 46640168
    probe = {}
    if 46640168 in targets:
        base = {z: dict(st[z]) for z in ST.ZONES}
        for n_lf in (0, 1, 2):
            s2 = HST.from_snapshot(base, hopt={}, normal_used=st["normal_used"],
                                   deck_used={}, extra_used={})
            for i, cid in enumerate((2463794, 96576187)[:n_lf]):
                s2["grave"][cid] = int(s2["grave"].get(cid, 0)) + 1
            combos = EX.combo_refs_for_fusion_effect(pool, s2, act, 46640168,
                                                     cap=1)
            probe["light_fiends_%d" % n_lf] = {
                "combos": len(combos),
                "materials": [[r.get("cid") for r in combo]
                              for combo in combos]}
    return {"ok": True, "action": "天国之乱 e1 fusion",
            "pool_target_count": len(targets),
            "grave_fiend_fairy": grave_fiends,
            "targets_usable_now": avail_now,
            "targets_missing": missing[:25],
            "n_missing": len(missing),
            "light_fiend_probe_for_46640168": probe}


def run_search(pool, deck, hand, opts, goal, expansions, time_limit,
               experiment, route_cap=4):
    t0 = time.time()
    res = HS.solve_hand(
        pool, deck, hand, opts=opts, max_depth=12,
        max_expansions=expansions, time_limit=time_limit, max_states=4000,
        route_cap=route_cap, experiment=experiment, goal=goal,
        compute_capabilities="routes")
    routes = [EU.compact_route(r) for r in res.get("routes") or []]
    goal_routes = [EU.compact_route(r) for r in res.get("goal_routes") or []]
    return {"status": res.get("status"), "goal_met": res.get("goal_met"),
            "n_goal_states": res.get("n_goal_states"),
            "stats": res.get("stats"), "seconds": round(time.time() - t0, 2),
            "routes": routes, "goal_routes": goal_routes}


def apply_first_goal_move(pool, deck, hand, opts, goal_route):
    import copy
    st = HST.from_snapshot(
        goal_route["final_zones"], hopt=goal_route.get("hopt_used") or {},
        normal_used=bool(goal_route.get("normal_used")),
        locks=goal_route.get("locks") or [],
        deck_used=goal_route.get("deck_used") or {},
        extra_used=goal_route.get("extra_used") or {})
    st["steps"] = copy.deepcopy(goal_route.get("steps") or [])
    view = HP.make_view(pool, deck)
    o = HP.hand_opts(deck, hand, **opts)
    outs = []
    for mv in HP.hand_expand(st, view, o):
        if mv[0] == "action" and int(mv[1]) == 71593652:
            for ns in HP.hand_apply(st, view, mv, o):
                outs.append(REC.record_route(pool, ns, hand, deck, o,
                                             target=None,
                                             experiment="P7:tian_apply"))
    return outs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--hand", default="")
    ap.add_argument("--expansions", type=int, default=9000)
    ap.add_argument("--time-limit", type=float, default=60.0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default="demand_realization.json")
    ap.add_argument("--md", default="TERMINAL_CAPABILITY_REPORT.md")
    ap.add_argument("--engine-verify", action="store_true")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    fillers = DK.neutral_fillers(pool, 80)
    hand = ([int(x) for x in args.hand.split(",") if x.strip()] if args.hand
            else [98567237, 96576187, fillers[0], fillers[1], fillers[2]])
    inert = [c for c in hand if c in fillers]
    opts = {"inert_cids": inert, "inert_mode": "strict"}
    goal = HS.goal_effect_legal(71593652, "e1")
    out = {"hand": hand, "fillers": fillers[:5]}
    # demand analysis on a state where 天国之乱 is searched but no material
    zones = {"hand": {fillers[0]: 1, fillers[1]: 1, 71593652: 1},
             "field": {28143384: 1, 49867899: 1},
             "grave": {19000848: 1, 98567237: 1}, "banished": {}, "szone": {}}
    st = HST.from_snapshot(zones, extra_used={2463794: 1, 49867899: 1,
                                              28143384: 1})
    st["normal_used"] = True
    d0, _ = EU.component_deck(extra_copies=1, counts=3)
    out["demand_state_no_target_or_material"] = fusion_demand(
        pool, d0, hand, st, HP.hand_opts(d0, hand, **opts))
    # case A: one extra copy of 46640168
    deck1 = dict(d0, extra=[2463794, 49867899, 28143384, 46640168])
    out["case_A_no_new_components"] = run_search(
        pool, deck1, hand, opts, goal, args.expansions, args.time_limit,
        "P7:caseA")
    # case B: second extra copy of 46640168
    deck2 = dict(d0, extra=[2463794, 49867899, 28143384, 46640168,
                            46640168])
    out["case_B_add_extra"] = run_search(
        pool, deck2, hand, opts, goal, args.expansions, args.time_limit,
        "P7:caseB")
    applied = []
    for gr in out["case_B_add_extra"].get("goal_routes") or []:
        applied.extend(apply_first_goal_move(pool, deck2, hand, opts, gr))
    applied_a = []
    for gr in out["case_A_no_new_components"].get("goal_routes") or []:
        applied_a.extend(apply_first_goal_move(pool, deck1, hand, opts, gr))
    out["case_A_applied_routes"] = applied_a[:4]
    out["case_B_applied_routes"] = applied[:4]
    # case C: add main deck candidate + extra copy
    cand = None
    for cid in pool.query({"race_groups": [{"bits": 8}],
                           "attr_groups": [{"bits": 16}]}, zone="DECK"):
        cid = int(cid)
        if cid in set(DK.COMPONENT_CIDS) | set(fillers) | set(DK.EXTRA_CORE):
            continue
        f = pool.feat(cid)
        if f.get("gy_actions") or f.get("hand_self_special"):
            cand = cid
            break
    main2 = list(deck2["main"])
    if cand is not None:
        for i in range(len(main2) - 1, -1, -1):
            if main2[i] in set(fillers):
                main2[i] = cand
                break
    deck3 = dict(deck2, main=main2)
    out["case_C_add_main_and_extra"] = {
        "candidate": {"cid": cand, "name": DK.name_of(cand) if cand else None,
                      "provenance": "pool query: Fiend/Light monster with "
                                    "grave action or hand self-special",
                      "placed_in": "main deck (1 copy, replaces a neutral "
                                   "filler; not placed in hand)"},
        **run_search(pool, deck3, hand, opts, goal, max(args.expansions, 4000),
                     args.time_limit, "P7:caseC")}
    # engine verify the best applied route if requested
    if args.engine_verify and (applied_a or applied):
        from experiments.circular_v2.r25102 import engine_hand as EH
        eng = {}
        for tag, rlist, dk in (("A", applied_a, deck1),
                               ("B", applied, deck2)):
            if not rlist:
                continue
            r = rlist[0]
            ev = EH.verify_route(dk, hand, r)
            adv = EH.advance_turns(dk, hand, r) if ev.get("ok") else None
            if ev.get("ok") and not (adv or {}).get("ok"):
                adv2 = EH.advance_turns(dk, hand, r, option_mode="last")
                if (adv2 or {}).get("ok"):
                    adv = adv2
            eng[tag] = {
                "route_id": r.get("route_id"), "verify_ok": ev.get("ok"),
                "chosen": {k: (ev.get("chosen") or {}).get(k) for k in
                           ("executed", "checks_all", "zones_match_model",
                            "zone_diffs", "mismatch")},
                "zones_engine": (ev.get("chosen") or {}).get("zones_engine"),
                "advance": {k: (adv or {}).get(k) for k in
                            ("ok", "mismatch", "milestones")}}
        out["engine_verify"] = eng
    P.write_json(args.out, out)
    P.write_text(args.md, render_md(out))
    print(json.dumps({
        "demand_pool_targets": out["demand_state_no_target_or_material"]
        .get("pool_target_count"),
        "A_goal": out["case_A_no_new_components"]["goal_met"],
        "B_goal": out["case_B_add_extra"]["goal_met"],
        "C_goal": out["case_C_add_main_and_extra"]["goal_met"],
        "applied": len(applied)}, ensure_ascii=False))
    return 0


def render_md(out):
    lines = ["# 终场能力与后续需求反推（R25.10.2 P7/P8）", ""]
    d = out.get("demand_state_no_target_or_material") or {}
    lines += ["## 天国之乱已检索但无素材/目标时的需求反查", "",
              "- 池内满足天国之乱①条件的融合怪兽数: `%s`" % d.get("pool_target_count"),
              "- 当前墓地可用素材: `%s`" % json.dumps(d.get("grave_fiend_fairy"),
                                                      ensure_ascii=False),
              "- 当前可直接使用的目标: `%s`" % json.dumps(d.get("targets_usable_now"),
                                                          ensure_ascii=False),
              "- 缺少条件的目标数: `%s`；示例: `%s`" % (
                  d.get("n_missing"),
                  json.dumps((d.get("targets_missing") or [])[:3],
                             ensure_ascii=False)),
              "- 光属性恶魔族素材探针: `%s`" % json.dumps(
                  d.get("light_fiend_probe_for_46640168"), ensure_ascii=False),
              ""]
    for k in ("case_A_no_new_components", "case_B_add_extra",
              "case_C_add_main_and_extra"):
        c = out.get(k) or {}
        lines += ["## " + k, "status=`%s` goal_met=`%s` n_goal=`%s` seconds=`%s`" % (
            c.get("status"), c.get("goal_met"), c.get("n_goal_states"),
            c.get("seconds"))]
        if k == "case_C_add_main_and_extra":
            lines.append("candidate=`%s`" % json.dumps(c.get("candidate"),
                                                      ensure_ascii=False))
        for r in (c.get("goal_routes") or [])[:2]:
            lines.append("goal route `%s` steps=`%s`" % (
                r.get("route_id"),
                [(s.get("op"), s.get("card"), s.get("effect"),
                  s.get("search"), s.get("target"), s.get("materials"))
                 for s in (r.get("steps") or [])]))
        lines.append("")
    for tag, key in (("A", "case_A_applied_routes"),
                     ("B", "case_B_applied_routes")):
        rs = out.get(key) or []
        lines += ["## 天国之乱①实际兑现路线 case " + tag,
                  "routes=%d" % len(rs)]
        if rs:
            r = rs[0]
            lines += ["route `%s` steps=`%s` final=`%s`" % (
                r.get("route_id"),
                [(s.get("op"), s.get("card"), s.get("effect"),
                  s.get("target"), s.get("materials"))
                 for s in (r.get("steps") or [])],
                json.dumps(r.get("final_zones"), ensure_ascii=False))]
        lines.append("")
    if out.get("engine_verify"):
        lines += ["## 真实引擎验证", "```json",
                  json.dumps(out["engine_verify"], ensure_ascii=False)[:6000],
                  "```", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
