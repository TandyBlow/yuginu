"""P9 full-hand interference: real-engine windows, post-state, re-solve."""
import argparse
import copy
import json

from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import engine_hand as EH
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25102 import interrupt_engine as IE
from experiments.circular_v2.r25102 import interrupt_rebuild as IR
from experiments.circular_v2.r25102 import paths as P

DEFAULT_ROUTES = "interrupt_routes.json"
TRAP_ORDER = ["ash", "veiler", "imperm", "ghost_ogre", "dd_crow",
              "ghost_belle", "droll", "nibiru", "maxx_c"]


def _tags(caps):
    out = set()
    for k in caps or ():
        s = str(k)
        if s.startswith("tag:"):
            p = s.split(":")
            if len(p) >= 3:
                out.add(p[1] + ":" + p[2])
    return sorted(out)


def _route_tags(route):
    t = set(_tags(route.get("capability_set") or []))
    t |= set(((route.get("terminal") or {}).get("units") or {}).keys())
    return sorted(t)


def _step_spec(s):
    op = s.get("op")
    out = {"op": op}
    if op in ("activate", "trigger"):
        out["card"] = s.get("card")
        out["effect"] = s.get("effect")
    elif op == "normal_summon":
        out["card"] = s.get("card")
    else:
        out["target"] = s.get("target")
    return out


def _compact_replan(r):
    if not r:
        return None
    agg = r.get("aggregate") or {}
    return {
        "status": r.get("status"), "stats": r.get("stats"),
        "quick_tags": _tags(r.get("quick_capability_union") or []),
        "best_units": r.get("best_units") or {},
        "prefix_satisfied_states": r.get("prefix_satisfied_states"),
        "hand_cards_used": agg.get("hand_cards_used") or [],
        "hand_cards_never_used": agg.get("hand_cards_never_used") or [],
        "roles": agg.get("role_sets") or {},
        "ops": agg.get("ops") or {},
        "n_routes": len(r.get("routes") or []),
        "routes": [EU.compact_route(x) for x in (r.get("routes") or [])[:2]],
    }


def _make_jobs(tag, trap_key, k, deck, hand, base_opts, st, opts_add,
               remaining_specs, args):
    opts = dict(base_opts)
    opts.update(opts_add)
    jobs = [{
        "job_id": "%s|%s|%d|free" % (tag, trap_key, k),
        "tag": "free", "hand_name": tag, "deck": deck, "hand": list(hand),
        "opts": opts, "initial_state": st, "max_depth": 8,
        "max_expansions": args.expansions, "time_limit": args.time_limit,
        "max_states": 2000, "route_cap": 3,
        "compute_capabilities": "routes",
        "experiment": "P9:%s:%s:free" % (tag, trap_key)}]
    if remaining_specs:
        jobs.append({
            "job_id": "%s|%s|%d|local" % (tag, trap_key, k),
            "tag": "local", "hand_name": tag, "deck": deck,
            "hand": list(hand), "opts": opts, "initial_state": st,
            "max_depth": 8, "max_expansions": args.expansions,
            "time_limit": args.time_limit, "max_states": 1000,
            "route_cap": 2, "prefix": remaining_specs,
            "prefix_at_start": True, "compute_capabilities": "routes",
            "experiment": "P9:%s:%s:local" % (tag, trap_key)})
    return jobs


def _outcome(base_tags, base_units, act, free_r, local_r):
    ftags = set((free_r or {}).get("quick_tags") or [])
    funits = (free_r or {}).get("best_units") or {}
    base_t = set(base_tags or [])
    dropped_tags = sorted(base_t - ftags)
    gained_tags = sorted(ftags - base_t)
    units_dropped = {k: int(v) > int(funits.get(k, 0))
                     for k, v in (base_units or {}).items()}
    units_gained = {k: int(v) > int((base_units or {}).get(k, 0))
                    for k, v in funits.items()}
    strict_drop = bool(dropped_tags) or (
        any(units_dropped.values()) and not gained_tags and
        not any(units_gained.values()))
    tradeoff = (bool(dropped_tags) or any(units_dropped.values())) and \
        not strict_drop
    changed = bool(act.get("baseline_diff")) or bool(
        (act.get("flags") or {}).get("no_add_from_deck")) or bool(
        (act.get("flags") or {}).get("disabled_mzone"))
    has_route = int((free_r or {}).get("n_routes") or 0) > 0
    expands = bool(has_route and (
        (free_r or {}).get("quick_tags") or
        any(int(v) > 0 for v in ((free_r or {}).get("ops") or {}).values())))
    cannot = not has_route and not (free_r or {}).get("quick_tags") and \
        not any((free_r or {}).get("ops") or {}).values()
    sem = []
    if act.get("trap") == "maxx_c":
        sem.append("draw_pressure_not_self_resource_change")
    if act.get("trap") == "nibiru":
        sem.append("opponent_nibiru_on_field_unmodeled")
    pp = act.get("post_prompt") or {}
    if pp and pp.get("prompt") != "SELECT_IDLECMD":
        labs = [str(x) for x in (pp.get("labels") or [])
                if str(x) not in ("no_chain", "no", "cancel", "finish")]
        if labs:
            sem.append("pending_trigger_prompt_after_chain_not_in_snapshot")
    fl = act.get("flags") or {}
    if fl.get("deck_negative") or fl.get("extra_negative") or \
            fl.get("extra_over_avail"):
        sem.append("zone_rebuild_inconsistent")
    if (act.get("post_zones") or {}).get("core_errors"):
        sem.append("engine_core_errors")
    return {
        "legal_window_exists": True,
        "opponent_can_activate": True,
        "activated_and_resolved": bool(act.get("post_zones")),
        "resources_changed": changed,
        "original_plan_interrupted": not bool(act.get("plan_completed")),
        "plan_completed_if_keep_original": bool(act.get("plan_completed")),
        "replan_expands": expands,
        "replan_terminal_dropped": strict_drop,
        "replan_terminal_tradeoff": tradeoff,
        "tags_dropped": dropped_tags,
        "tags_gained": gained_tags,
        "units_dropped": {k: v for k, v in units_dropped.items() if v},
        "units_gained": {k: v for k, v in units_gained.items() if v},
        "cannot_continue_in_budget": cannot,
        "budget_exhausted": (free_r or {}).get("status") ==
        "BUDGET_EXHAUSTED",
        "local_repair_prefix_satisfied": int(
            (local_r or {}).get("prefix_satisfied_states") or 0),
        "local_repair_possible": int(
            (local_r or {}).get("prefix_satisfied_states") or 0) > 0,
        "semantic_unknown": sem,
        "draw_pressure": act.get("trap") == "maxx_c",
        "opp_draw_estimate": _special_summon_count(free_r)
        if act.get("trap") == "maxx_c" else 0,
    }


def _special_summon_count(r):
    n = 0
    for rt in (r or {}).get("routes") or []:
        extra = sum(1 for s in rt.get("steps") or []
                    if str(s.get("op", "")).endswith("_summon") and
                    s.get("op") != "normal_summon")
        n = max(n, extra)
    return n


def ensure_routes_file(pool, name, force=False):
    path = P.OUT / name
    if path.exists() and not force:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    deck, fillers = EU.component_deck(extra_copies=2, counts=3)
    hands = {
        "WL": [98567237, 96576187, 97651498, fillers[0], fillers[1]],
        "L": [98567237, 97651498, fillers[0], fillers[1], fillers[2]],
        "W": [98567237, 96576187, fillers[0], fillers[1], fillers[2]],
    }
    out = {"deck": {"main": deck["main"], "extra": deck["extra"]},
           "fillers": list(fillers[:3]), "hands": hands, "routes": {}}
    for tag, hand in hands.items():
        inert = [c for c in hand if c in set(fillers)]
        res = HS.solve_hand(
            pool, deck, hand, opts={"inert_cids": inert,
                                    "inert_mode": "strict"},
            max_depth=12, max_expansions=1200, time_limit=30.0,
            max_states=4000, route_cap=8,
            experiment="P9:route_" + tag)
        chosen = None
        for r in res.get("routes") or []:
            ev = EH.verify_route(deck, hand, r)
            if ev.get("ok"):
                chosen = r
                break
        out["routes"][tag] = {"hand": hand, "verified_route": chosen}
    P.write_json(name, out)
    return out


def run_hand(pool, tag, v, deck, args):
    hand = [int(c) for c in v["hand"]]
    route = v["verified_route"]
    fillers = set(int(c) for c in deck.get("fillers") or [])
    inert = [c for c in hand if c in fillers]
    base_opts = {"inert_cids": inert, "inert_mode": "strict"}
    base_tags = _route_tags(route)
    base_units = (route.get("terminal") or {}).get("units") or {}
    steps = route.get("steps") or []
    eng_steps = EH._route_steps(route)
    scans, activations, jobs = {}, [], []
    for tk in args.traps:
        if tk not in IE.TRAP_CIDS:
            continue
        tcid = IE.TRAP_CIDS[tk]
        scan = IE.probe_trap(deck, hand, route, tcid, activate_index=None)
        scans[tk] = {
            "ok": scan.get("ok"), "n_offers": len(scan.get("offers") or []),
            "offers": scan.get("offers") or [],
            "mismatch": scan.get("mismatch"), "error": scan.get("error")}
        if not scan.get("offers"):
            continue
        for k, off in enumerate(scan["offers"]):
            ex = len(IR.executed_indices(off))
            hopt, locks = IR.hopt_locks_from_prefix(pool, route, off)
            res = IE.probe_trap(deck, hand, route, tcid, activate_index=k,
                                continue_steps=eng_steps[ex:])
            act = {
                "trap": tk, "trap_cid": tcid, "trap_name": IE.TRAP_NAMES.get(tk),
                "hand_tag": tag, "activate_index": k, "offer": off,
                "ok": res.get("ok"), "error": res.get("error"),
                "plan_ok": res.get("plan_ok"),
                "plan_completed": res.get("plan_completed"),
                "keep_plan_mismatch": res.get("mismatch"),
                "post_zones": res.get("post_zones"),
                "post_meta": res.get("post_meta"),
                "zone_diff": IR.zone_diff(res.get("pre_zones"),
                                          res.get("post_zones")),
                "baseline_diff": IR.zone_diff(
                    off.get("no_trap_after"), res.get("post_zones")),
                "post_prompt": res.get("post_prompt"),
                "core_errors": res.get("core_errors"),
                "trace": (res.get("trace") or [])[:60],
                "seconds": res.get("seconds")}
            if not res.get("post_zones"):
                act["flags"] = {}
                act["outcome"] = {
                    "legal_window_exists": True,
                    "opponent_can_activate": True,
                    "activated_and_resolved": False,
                    "semantic_unknown": ["activation_no_post_snapshot"],
                    **{k2: False for k2 in (
                        "resources_changed", "original_plan_interrupted",
                        "replan_expands", "replan_terminal_dropped",
                        "cannot_continue_in_budget", "budget_exhausted",
                        "local_repair_possible", "draw_pressure")}}
                activations.append(act)
                continue
            st, opts_add, flags = IR.rebuild_state(
                pool, deck, hand, res["post_zones"], res["post_meta"],
                hopt, locks, tk)
            act["flags"] = flags
            act["rebuild"] = {
                "hand": {str(k2): v2 for k2, v2 in st["hand"].items()},
                "field": {str(k2): v2 for k2, v2 in st["field"].items()},
                "grave": {str(k2): v2 for k2, v2 in st["grave"].items()},
                "banished": {str(k2): v2 for k2, v2 in
                             st["banished"].items()},
                "szone": {str(k2): v2 for k2, v2 in st["szone"].items()},
                "normal_used": st["normal_used"],
                "deck_req": {str(k2): v2 for k2, v2 in
                             st["deck_req"].items()},
                "extra_req": {str(k2): v2 for k2, v2 in
                              st["extra_req"].items()},
                "hopt_used": dict(hopt), "locks": locks}
            remaining_specs = [_step_spec(s) for s in steps[ex:]]
            act["remaining_original_steps"] = remaining_specs
            js = _make_jobs(tag, tk, k, deck, hand, base_opts, st,
                            opts_add, remaining_specs, args)
            for j in js:
                j["_act_idx"] = len(activations)
            jobs.extend(js)
            activations.append(act)
    if jobs:
        print("engine activations=%d solve_jobs=%d" % (len(activations),
                                                       len(jobs)),
              flush=True)
        results = EU.parallel_map(jobs, workers=args.workers, progress=20)
        by_id = {r["job_id"]: r for r in results}
        for act in activations:
            k = act["activate_index"]
            tk = act["trap"]
            if "outcome" in act and act["outcome"].get(
                    "activated_and_resolved") is False:
                continue
            fr = by_id.get("%s|%s|%d|free" % (tag, tk, k))
            lr = by_id.get("%s|%s|%d|local" % (tag, tk, k))
            fc, lc = _compact_replan(fr), _compact_replan(lr)
            act["free_replan"] = fc
            act["local_repair"] = lc
            ph = (act.get("rebuild") or {}).get("hand", {})
            post_hand = [int(c) for c, n in ph.items()
                         for _ in range(int(n))]
            ex_steps = steps[:len(IR.executed_indices(act["offer"]))]
            act["new_uses_after"] = IR.new_uses_after(
                post_hand, ex_steps, (fr or {}).get("aggregate"))
            act["outcome"] = _outcome(base_tags, base_units, act, fc, lc)
            act["outcome"]["normal_saved"] = not bool(
                (act.get("rebuild") or {}).get("normal_used"))
            roles = ((fr or {}).get("aggregate") or {}).get(
                "role_sets") or {}
            act["outcome"]["normal_used_in_replan"] = any(
                "normal_summon" in (roles.get(str(c)) or {})
                for c in post_hand)
    for tk in args.traps:
        if tk not in scans:
            continue
        if scans[tk]["n_offers"] == 0:
            scans[tk]["outcome"] = {"legal_window_exists": False,
                                    "opponent_can_activate": False,
                                    "semantic_unknown": []}
    return {"hand_tag": tag, "hand": hand, "route_id": route.get("route_id"),
            "base_tags": base_tags, "base_units": base_units,
            "base_final_zones": route.get("final_zones"),
            "scans": scans, "activations": activations}


def render_md(out, args):
    lines = ["# 完整手牌干扰实验（R25.10.2 P9）", "",
             "- 真实引擎窗口扫描 + 引擎结算后快照重建 + 完整手牌重求解",
             "- 预算: expansions=%s time_limit=%s" % (args.expansions,
                                                    args.time_limit),
             "- 未补回任何已消耗资源/通召/次数/锁定；预算内结果不外推。", ""]
    for tag, h in (out.get("hands") or {}).items():
        lines += ["## 手牌 " + tag, "手牌: `%s`；原路线: `%s`" % (
            h.get("hand"), h.get("route_id")), ""]
        for tk in TRAP_ORDER:
            sc = (h.get("scans") or {}).get(tk)
            if not sc:
                continue
            lines += ["### %s %s" % (tk, IE.TRAP_NAMES.get(tk)), ""]
            lines.append("- 合法窗口数: `%s`；扫描ok=`%s`" % (
                sc.get("n_offers"), sc.get("ok")))
            if sc.get("n_offers") == 0:
                lines.append("- 结论: 无合法发动窗口。")
                lines.append("")
                continue
            for o in sc.get("offers") or []:
                lines.append("  - 窗口 %d: prompt=%s label=`%s` self_idx=%s "
                             "started=%s step=%s" % (
                                 o["offer_index"], o["prompt"],
                                 o["label"], o["self_idx"],
                                 o["self_started"],
                                 (o.get("step") or {}).get("op")))
            acc = [a for a in h.get("activations") or []
                   if a["trap"] == tk]
            lines += ["", "| 窗口 | 已结算 | 资源改变 | 原计划中断 | 重排展开 | 终场降级 | 无法继续 | 预算耗尽 | 新用途 | 保存通召 |",
                      "|---|---|---|---|---|---|---|---|---|---|"]
            for a in acc:
                oc = a.get("outcome") or {}
                lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    a["activate_index"], oc.get("activated_and_resolved"),
                    oc.get("resources_changed"),
                    oc.get("original_plan_interrupted"),
                    oc.get("replan_expands"),
                    oc.get("replan_terminal_dropped"),
                    oc.get("cannot_continue_in_budget"),
                    oc.get("budget_exhausted"),
                    ",".join(str(x) for x in
                             (a.get("new_uses_after") or [])),
                    oc.get("normal_saved")))
                if oc.get("tags_dropped"):
                    lines.append("- 窗口 %s 丢失标签: `%s`" % (
                        a["activate_index"], oc["tags_dropped"]))
                if oc.get("tags_gained") or oc.get("units_gained"):
                    lines.append("- 窗口 %s 新得标签/单位: `%s` `%s`" % (
                        a["activate_index"], oc.get("tags_gained"),
                        oc.get("units_gained")))
                if oc.get("units_dropped"):
                    lines.append("- 窗口 %s 降低的单位数: `%s` tradeoff=%s" % (
                        a["activate_index"], oc["units_dropped"],
                        oc.get("replan_terminal_tradeoff")))
                if oc.get("opp_draw_estimate"):
                    lines.append("- 窗口 %s 增殖的G抽牌压力估计: `%s`"
                                 % (a["activate_index"],
                                    oc["opp_draw_estimate"]))
                if oc.get("semantic_unknown"):
                    lines.append("- 窗口 %s 语义未知/限制: `%s`" % (
                        a["activate_index"], oc["semantic_unknown"]))
                fr = a.get("free_replan") or {}
                rt = (fr.get("routes") or [None])[0]
                if rt:
                    lines.append("  - 重排路线: `%s` 步骤 `%s`" % (
                        rt.get("route_id"),
                        [(s.get("op"), s.get("card"), s.get("effect"),
                          s.get("target"), s.get("materials"))
                         for s in (rt.get("steps") or [])]))
            lines.append("")
    lines += ["## 关键结论", "",
              "- 增殖的G：合法窗口存在，处理后自身资源/墓地/通召不一定改变；"
              "其代价是后续每次特殊召唤让对手抽1张，属于抽牌压力，"
              "不能当作普通一次干扰。",
              "- 其余手坑：逐窗口记录真实引擎快照，再以该快照为起点从零"
              "重求解，所有已消耗资源不补回。", ""]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--expansions", type=int, default=450)
    ap.add_argument("--time-limit", type=float, default=10.0)
    ap.add_argument("--traps", default=",".join(TRAP_ORDER))
    ap.add_argument("--hands", default="WL,L,W")
    ap.add_argument("--routes-json", default=DEFAULT_ROUTES)
    ap.add_argument("--out", default="interference.json")
    ap.add_argument("--md", default="INTERFERENCE_REPORT.md")
    ap.add_argument("--rebuild-routes", action="store_true")
    args = ap.parse_args(argv)
    args.traps = [x.strip() for x in args.traps.split(",") if x.strip()]
    args.hands = [x.strip() for x in args.hands.split(",") if x.strip()]
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    rj = ensure_routes_file(pool, args.routes_json,
                            force=args.rebuild_routes)
    deck = dict(rj["deck"])
    deck.setdefault("name", "r25102_interrupt40")
    deck["fillers"] = rj.get("fillers") or []
    out = {"budget": {"expansions": args.expansions,
                      "time_limit": args.time_limit},
           "traps": {k: {"cid": IE.TRAP_CIDS[k],
                         "name": IE.TRAP_NAMES[k]} for k in args.traps},
           "hands": {}}
    for tag in args.hands:
        v = rj["routes"].get(tag)
        if not v or not v.get("verified_route"):
            print("skip missing route", tag, flush=True)
            continue
        print("hand", tag, flush=True)
        out["hands"][tag] = run_hand(pool, tag, v, deck, args)
    P.write_json(args.out, out)
    P.write_text(args.md, render_md(out, args))
    print(json.dumps({"hands": len(out["hands"]),
                      "activations": sum(len(h["activations"])
                                         for h in out["hands"].values())},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
