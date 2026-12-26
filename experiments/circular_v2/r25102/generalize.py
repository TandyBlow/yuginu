"""P14 frozen-algorithm cross-theme acceptance on real YDK decks."""
import argparse
import hashlib
import json
import random
from collections import Counter

from experiments.circular_v2.r25102 import capabilities as CAP
from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import engine_hand as EH
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import hand_patch as HP
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25102 import interrupt_engine as IE
from experiments.circular_v2.r25102 import interrupt_rebuild as IR
from experiments.circular_v2.r25102 import paths as P

DECK_NAMES = ["zhanji", "yaosheng", "icebarrier_40", "vs"]


def _tags(caps):
    out = set()
    for c in caps or ():
        s = str(c)
        if s.startswith("tag:") and len(s.split(":")) >= 3:
            p = s.split(":")
            out.add(p[1] + ":" + p[2])
    return sorted(out)


def _sample_hands(deck, n=3, seed=25102):
    main = list(deck["main"])
    rng = random.Random(seed)
    hands = []
    for _ in range(n):
        rng.shuffle(main)
        hands.append(sorted(main[:5]))
    return hands


def _freeze(deck_paths):
    files = []
    base = P.V2 / "r25102"
    for p in sorted(base.glob("*.py")):
        b = p.read_bytes()
        files.append({"file": p.name, "sha1": hashlib.sha1(b).hexdigest()[:12],
                      "bytes": len(b)})
    for rel in ("r2510/semantics_fix.py", "r2510/forward_rules.py",
                "r2510/forward_costs.py", "r2510/forward_extra.py",
                "r2510/forward_fusion.py", "r25101/formal_triggers.py"):
        p = P.V2 / rel
        if p.exists():
            b = p.read_bytes()
            files.append({"file": rel,
                          "sha1": hashlib.sha1(b).hexdigest()[:12],
                          "bytes": len(b)})
    return {"files": files, "decks": deck_paths,
            "params": {"max_depth": 7, "max_expansions": 260,
                       "time_limit": 7.0, "route_cap": 2,
                       "sample_seed": 25102,
                       "inert_mode": "none-opt-in-only"},
            "cache_version": "fresh-semantics-r25102-v1"}


def _first_unsupported(pool, deck):
    for cid in sorted(set(deck["main"]) | set(deck.get("extra") or [])):
        for a in pool.actions(int(cid)):
            um = list(a.get("unmodeled") or ())
            if um:
                return {"cid": int(cid), "name": DK.name_of(int(cid)),
                        "eid": a.get("eid"), "kind": a.get("kind"),
                        "unmodeled": um}
    return None


def _solve_job(label, deck, hand, expansions, time_limit):
    return {"job_id": label, "tag": label, "hand_name": label,
            "deck": deck, "hand": [int(c) for c in hand], "opts": {},
            "max_depth": 7, "max_expansions": int(expansions),
            "time_limit": float(time_limit), "max_states": 1500,
            "route_cap": 2, "compute_capabilities": "routes",
            "experiment": "P14:" + label}


def _compact(r):
    agg = r.get("aggregate") or {}
    return {"status": r.get("status"), "stats": r.get("stats"),
            "n_states": r.get("n_states"),
            "quick_tags": _tags(r.get("quick_capability_union") or []),
            "best_units": r.get("best_units") or {},
            "aggregate": {k: agg.get(k) for k in (
                "ever_used", "hand_cards_used", "hand_cards_never_used",
                "first_steps", "role_sets", "normal_unused_states")},
            "routes": [EU.compact_route(x) for x in
                       (r.get("routes") or [])[:2]]}


def _route_features(res):
    feats = {"n_routes": len(res.get("routes") or []),
             "has_multi_action": False, "normal_summon_routes": 0,
             "normal_saved_routes": 0, "special_summon_routes": 0,
             "extra_targets": {}, "material_changes": [],
             "searched_targets": [], "other_uses": []}
    for rt in res.get("routes") or []:
        steps = rt.get("steps") or []
        acts = [s for s in steps if s.get("op") in (
            "activate", "trigger", "normal_summon")]
        if len(acts) >= 2:
            feats["has_multi_action"] = True
        if any(s.get("op") == "normal_summon" for s in steps):
            feats["normal_summon_routes"] += 1
        if rt.get("normal_used") is False:
            feats["normal_saved_routes"] += 1
        if any(str(s.get("op", "")).endswith("_summon") and
               s.get("op") != "normal_summon" for s in steps):
            feats["special_summon_routes"] += 1
        for s in steps:
            if s.get("op", "").endswith("_summon") and s.get("target"):
                tgt = str(s["target"])
                mats = tuple(sorted(int(c) for c in (s.get("materials") or [])
                                    if c is not None))
                arr = feats["extra_targets"].setdefault(tgt, [])
                if list(mats) not in arr:
                    arr.append(list(mats))
            for c in s.get("search") or ():
                if c is not None and int(c) not in feats["searched_targets"]:
                    feats["searched_targets"].append(int(c))
            cost_items = list(s.get("costs") or ()) + [
                {"cid": x} for x in (s.get("discard") or [])]
            for c in cost_items:
                cid = c.get("cid") if isinstance(c, dict) else c
                if cid is not None and int(cid) not in feats["other_uses"]:
                    feats["other_uses"].append(int(cid))
    for tgt, mats in feats["extra_targets"].items():
        if len(mats) > 1:
            feats["material_changes"].append({"target": tgt,
                                              "material_sets": mats})
    return feats


def _interference_once(pool, deck, hand, route, args):
    if not route:
        return {"attempted": False, "reason": "no_route"}
    ev = EH.verify_route(deck, hand, route)
    ch = ev.get("chosen") or {}
    out = {"attempted": True, "verified": bool(ev.get("ok")),
           "verify": {k: ch.get(k) for k in (
               "executed", "checks_all", "zones_match_model", "mismatch",
               "zone_diffs", "seconds")},
           "first_unsupported_engine": (
               (ch.get("mismatch") or {}).get("reason")
               if not ev.get("ok") else None)}
    if not ev.get("ok"):
        return out
    tcid = IE.TRAP_CIDS["ash"]
    scan = IE.probe_trap(deck, hand, route, tcid, activate_index=None)
    out["offers"] = len(scan.get("offers") or [])
    if not scan.get("offers"):
        out["post_interference"] = "no_legal_window"
        return out
    off = scan["offers"][0]
    ex = len(IR.executed_indices(off))
    hopt, locks = IR.hopt_locks_from_prefix(pool, route, off)
    eng_steps = EH._route_steps(route)
    res = IE.probe_trap(deck, hand, route, tcid, activate_index=0,
                        continue_steps=eng_steps[ex:])
    out["activated"] = bool(res.get("activated"))
    out["plan_completed"] = res.get("plan_completed")
    out["post_prompt"] = res.get("post_prompt")
    if not res.get("post_zones"):
        out["post_interference"] = "no_post_snapshot"
        return out
    st, opts_add, flags = IR.rebuild_state(
        pool, deck, hand, res["post_zones"], res["post_meta"], hopt, locks,
        "ash")
    out["flags"] = flags
    out["zone_diff"] = IR.zone_diff(off.get("no_trap_after"),
                                    res.get("post_zones"))
    sol = HS.solve_hand(
        pool, deck, hand, opts=opts_add, max_depth=7,
        max_expansions=args.expansions, time_limit=args.time_limit,
        max_states=1500, route_cap=2, compute_capabilities="routes",
        initial_state=st, experiment="P14:interference")
    out["replan"] = {
        "status": sol.get("status"), "n_states": sol.get("n_states"),
        "quick_tags": _tags(sol.get("quick_capability_union") or []),
        "best_units": sol.get("best_units") or {},
        "n_routes": len(sol.get("routes") or []),
        "hand_cards_used": (sol.get("aggregate") or {}).get(
            "hand_cards_used")}
    out["post_interference"] = "replanned"
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--expansions", type=int, default=260)
    ap.add_argument("--time-limit", type=float, default=7.0)
    ap.add_argument("--out", default="generalization.json")
    ap.add_argument("--md", default="GENERALIZATION_REPORT.md")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    freeze = _freeze(DECK_NAMES)
    decks = {}
    for name in DECK_NAMES:
        d = DK.load_ydk(name)
        d["fillers"] = []
        decks[name] = d
    hands = {n: _sample_hands(d, 3) for n, d in decks.items()}
    jobs = []
    for n in DECK_NAMES:
        for i, h in enumerate(hands[n]):
            jobs.append(_solve_job("%s|h%d" % (n, i), decks[n], h,
                                   args.expansions, args.time_limit))
    print("decks=%d hands=%d jobs=%d" % (len(DECK_NAMES),
                                        sum(len(x) for x in hands.values()),
                                        len(jobs)), flush=True)
    results = EU.parallel_map(jobs, workers=args.workers, fn=EU.run_job)
    raw = {r["job_id"]: _compact(r) for r in results}
    # target-in-hand variants from first searched target of a route
    ti_jobs = []
    for n in DECK_NAMES:
        for i, h in enumerate(hands[n]):
            res = raw["%s|h%d" % (n, i)]
            feats = _route_features(res)
            if not feats["searched_targets"]:
                continue
            tgt = int(feats["searched_targets"][0])
            nh = list(h)
            repl = None
            for c in reversed(nh):
                if c != tgt:
                    repl = c
                    break
            if repl is None:
                continue
            nh[nh.index(repl)] = tgt
            nh = sorted(nh)
            if not DK.validate_hand(decks[n], nh).get("ok"):
                continue
            ti_jobs.append(_solve_job("ti_%s|h%d" % (n, i), decks[n], nh,
                                      args.expansions, args.time_limit))
            raw["%s|h%d" % (n, i)]["target_in_hand_variant"] = {
                "target": tgt, "hand": nh}
            break
    ti_results = EU.parallel_map(ti_jobs, workers=args.workers,
                                 fn=EU.run_job)
    ti_raw = {r["job_id"]: _compact(r) for r in ti_results}
    out = {"freeze": freeze, "decks": {}, "target_in_hand": ti_raw}
    for n in DECK_NAMES:
        d = decks[n]
        rows = []
        for i, h in enumerate(hands[n]):
            r = raw["%s|h%d" % (n, i)]
            feats = _route_features(r)
            r["features"] = feats
            r["hand"] = h
            r["interference"] = _interference_once(
                pool, d, h, (r.get("routes") or [None])[0], args) \
                if i == 0 else None
            rows.append(r)
        out["decks"][n] = {
            "main": len(d["main"]), "extra": len(d["extra"]),
            "deck_id": DK.deck_id(d),
            "unique_main": len(set(d["main"])),
            "first_unsupported_static": _first_unsupported(pool, d),
            "hands": rows}
    P.write_json(args.out, out)
    P.write_text(args.md, render_md(out))
    print(json.dumps({"decks": len(out["decks"]),
                      "ti_variants": len(ti_raw)}, ensure_ascii=False))
    return 0


def render_md(out):
    lines = ["# 跨主题真实卡组迁移（R25.10.2 P14）", "",
             "- 算法冻结参数: `%s`" % json.dumps(
                 out.get("freeze", {}).get("params"), ensure_ascii=False),
             "- 冻结文件数: `%s`" % len(
                 (out.get("freeze") or {}).get("files") or []),
             "- 未使用卡号特判；YDK 只读输入；手牌为固定种子确定性抽样。", ""]
    for n, d in (out.get("decks") or {}).items():
        lines += ["## %s" % n,
                  "- main=%s extra=%s unique_main=%s deck_id=`%s`" % (
                      d.get("main"), d.get("extra"), d.get("unique_main"),
                      d.get("deck_id")),
                  "- 静态首个未支持动作: `%s`" % json.dumps(
                      d.get("first_unsupported_static"), ensure_ascii=False),
                  ""]
        for i, h in enumerate(d.get("hands") or []):
            f = h.get("features") or {}
            agg = h.get("aggregate") or {}
            lines.append("- 手牌%s `%s`: status=`%s` states=`%s` tags=`%s` "
                         "多动作路线=%s 保存通召路线=%s 检索目标=%s 素材变化=%s "
                         "手牌使用=%s 未用=%s" % (
                             i, h.get("hand"), h.get("status"),
                             h.get("n_states"), h.get("quick_tags"),
                             f.get("has_multi_action"),
                             f.get("normal_saved_routes"),
                             f.get("searched_targets"),
                             f.get("material_changes"),
                             agg.get("hand_cards_used"),
                             agg.get("hand_cards_never_used")))
            if h.get("interference"):
                intf = h["interference"]
                lines.append("  - 干扰测试: verified=`%s` offers=`%s` "
                             "post=`%s` replan=`%s`" % (
                                 intf.get("verified"), intf.get("offers"),
                                 intf.get("post_interference"),
                                 json.dumps(intf.get("replan"),
                                            ensure_ascii=False)))
                vd = (intf.get("verify") or {}).get("zone_diffs")
                if vd:
                    lines.append("  - 首个引擎区域差异（未支持规则）: `%s`" %
                                 json.dumps(vd, ensure_ascii=False))
        lines.append("")
    lines += ["## 目标上手反事实", ""]
    for k, v in (out.get("target_in_hand") or {}).items():
        lines.append("- %s: status=`%s` tags=`%s` routes=`%s`" % (
            k, v.get("status"), v.get("quick_tags"), len(v.get("routes") or [])))
    lines += ["", "## 限制", "",
              "- 真实 YDK 采样每副仅 3 手；未发现路线不等于卡组不可玩。",
              "- 真实引擎直接搜索未实现；验证/干扰使用真实引擎 replay + 快照重建。",
              "- 未找到 Rescue-ACE YDK，使用 vs.ydk 作为第四类机制卡组。", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
