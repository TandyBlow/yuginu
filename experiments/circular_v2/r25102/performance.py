"""P13 performance measurements and independent-switch ablations."""
import argparse
import json
import time
import tracemalloc

from experiments.circular_v2.r2510 import engine_bind as EB
from experiments.circular_v2.r25102 import capabilities as CAP
from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import engine_hand as EH
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25102 import paths as P
from experiments.circular_v2.r252 import engine_exec as EE
from experiments.circular_v2.r259 import engine_choose as EC

EFFECTIVE = [98567237, 96576187, 97651498, 60764609, 19000848]


def _tags(caps):
    out = set()
    for c in caps or ():
        s = str(c)
        if s.startswith("tag:") and len(s.split(":")) >= 3:
            p = s.split(":")
            out.add(p[1] + ":" + p[2])
    return sorted(out)


def _job(label, deck, hand, opts, expansions, time_limit, max_depth=8,
         route_cap=3, prefix=None, prefix_at_start=False,
         compute_capabilities="routes"):
    return {
        "job_id": label, "label": label, "deck": deck, "hand": hand,
        "opts": opts, "expansions": expansions, "time_limit": time_limit,
        "max_depth": max_depth, "route_cap": route_cap,
        "prefix": prefix, "prefix_at_start": prefix_at_start,
        "compute_capabilities": compute_capabilities}


def _run_job(job):
    pool = EU.worker_pool()
    for cid in sorted(set(int(c) for c in job["deck"]["main"]) |
                      set(int(c) for c in job["deck"].get("extra") or ())):
        pool.actions(cid)
    t0 = time.time()
    tracemalloc.start()
    res = HS.solve_hand(
        pool, job["deck"], job["hand"], opts=job["opts"],
        max_depth=job["max_depth"], max_expansions=job["expansions"],
        time_limit=job["time_limit"], max_states=4000,
        prefix=job["prefix"], prefix_at_start=job["prefix_at_start"],
        route_cap=job["route_cap"],
        compute_capabilities=job["compute_capabilities"],
        experiment=job["label"])
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    stats = res.get("stats") or {}
    routes = res.get("routes") or []
    return {
        "label": job["label"], "status": res.get("status"),
        "seconds": round(time.time() - t0, 3),
        "stats_seconds": stats.get("seconds"),
        "peak_kb": round(peak / 1024.0, 1),
        "expanded": stats.get("expanded"), "visited": stats.get("visited"),
        "dedup_merges": stats.get("dedup_merges"),
        "dominated_prunes": stats.get("dominated_prunes"),
        "frontier_prunes": stats.get("frontier_prunes"),
        "stop_reason": stats.get("stop_reason"),
        "n_states": res.get("n_states"),
        "n_all_states": res.get("n_all_states"),
        "n_routes": len(routes),
        "quick_tags": _tags(res.get("quick_capability_union") or []),
        "best_units": res.get("best_units") or {},
        "prefix_satisfied_states": res.get("prefix_satisfied_states"),
        "first_route": EU.compact_route(routes[0]) if routes else None,
        "opts_summary": res.get("opts_summary")}


def engine_greedy_rollout(deck, hand, seed=7, max_actions=6,
                          max_prompts=200):
    EB._patch_choose()
    sp = EE.make_controlled_spec(
        deck, list(hand), mzone=[], szone=[], grave=[],
        opp_hand=[89631139] * 5, opp_mzone=[], opp_szone=[],
        opp_deck=[89631139] * 30, opp_extra=[], seed=seed)
    sp["turn_limit"] = max(int(sp.get("turn_limit") or 2), 12)
    root = EE.root_path()
    corpus = EE.make_overlay_corpus(root=root)
    d = EE.Driver(sp, root, corpus)
    st = {"steps": [], "idx": 0, "started": False, "pending": []}
    actions, t0, prompts = [], time.time(), 0
    try:
        for _ in range(max_prompts):
            ev = d.ev
            if ev.get("kind") != "prompt":
                break
            prompts += 1
            p = ev["prompt"]
            name, pl = p["name"], p.get("player")
            raw, err = d.raw()
            if err or not raw:
                break
            is_self = pl == d.self_player
            if name == "SELECT_IDLECMD" and is_self:
                if len(actions) >= max_actions:
                    ch = EH._pick_to_ep(raw)
                else:
                    ch = None
                    for pref in ("activate:", "spsummon:", "summon:",
                                 "mset:"):
                        ch = next((c for c in raw
                                   if str(c.get("label", "")).startswith(pref)),
                                  None)
                        if ch is not None:
                            break
                    if ch is None:
                        ch = EH._pick_to_ep(raw)
                    if str(ch.get("label", "")).startswith("to_ep"):
                        actions.append({"label": ch["label"], "to_ep": True})
                d.respond(ch, "greedy")
                continue
            ch, note = EC.choose(name, raw, st, is_self, st, st)
            if ch is None:
                ch = EH._respond_pass(raw) or raw[0]
            d.respond(ch, note or "greedy_pass")
        zones = EH._zone_lists(__import__(
            "experiments.circular_v2.r255.engine_verify",
            fromlist=["_zones"])._zones(d), "0")
        return {"ok": True, "prompts": prompts, "actions": actions[:10],
                "zones": zones, "seconds": round(time.time() - t0, 3),
                "core_errors": list(d.session.core.errors)}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ":" + str(exc),
                "prompts": prompts, "actions": actions,
                "seconds": round(time.time() - t0, 3)}
    finally:
        try:
            d.close()
            corpus.close()
        except Exception:
            pass


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default="performance.json")
    ap.add_argument("--md", default="PERFORMANCE_REPORT.md")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    deck, fillers = EU.component_deck(extra_copies=2, counts=3)
    f = [int(c) for c in fillers[:5]]
    rich = [98567237, 96576187, 97651498, f[0], f[1]]
    inert = [f[0], f[1]]
    base_opts = {"inert_cids": inert, "inert_mode": "strict"}
    jobs = []
    growth_hands = {}
    for k in range(1, 6):
        hand = EFFECTIVE[:k] + f[:5 - k]
        growth_hands[str(k)] = hand
        inert_k = [c for c in hand if c in set(f)]
        jobs.append(_job("growth_%d" % k, deck, hand,
                         {"inert_cids": inert_k, "inert_mode": "strict"},
                         400, 12.0, max_depth=8, route_cap=3))
    # ablations on rich hand
    jobs += [
        _job("ab_base", deck, rich, base_opts, 400, 12.0),
        _job("ab_no_dominance", deck, rich,
             dict(base_opts, disable_dominance=True), 400, 12.0),
        _job("ab_no_merge", deck, rich,
             dict(base_opts, disable_merge=True), 400, 12.0),
        _job("ab_no_alt_search", deck, rich,
             dict(base_opts, disable_alt_search=True), 400, 12.0),
        _job("ab_no_material_reselect", deck, rich,
             dict(base_opts, disable_material_reselect=True), 400, 12.0),
        _job("ab_budget_100", deck, rich, base_opts, 100, 12.0),
        _job("ab_budget_200", deck, rich, base_opts, 200, 12.0),
        _job("ab_abstract_only", deck, rich, base_opts, 400, 12.0,
             route_cap=0, compute_capabilities="none"),
        _job("ab_prefix_first_step", deck, rich, base_opts, 400, 12.0,
             prefix=[{"op": "activate", "card": 98567237,
                      "effect": "e1"}], prefix_at_start=True),
    ]
    print("jobs=%d" % len(jobs), flush=True)
    results = EU.parallel_map(jobs, workers=args.workers, fn=_run_job)
    by = {r["label"]: r for r in results}
    # stop-at-base-end depth vs continue (base route depth from ab_base)
    rt = by["ab_base"].get("first_route") or {}
    base_depth = int(rt.get("depth") or 0)
    depth_jobs = [
        _job("ab_stop_at_original_depth", deck, rich, base_opts, 400, 12.0,
             max_depth=max(1, base_depth)),
        _job("ab_continue_past_original_depth", deck, rich, base_opts, 400,
             12.0, max_depth=min(12, base_depth + 2))]
    depth_res = EU.parallel_map(depth_jobs, workers=2, fn=_run_job)
    for r in depth_res:
        by[r["label"]] = r
    # stability: repeat base once
    rep = _run_job(_job("ab_base_repeat", deck, rich, base_opts, 400, 12.0))
    by["ab_base_repeat"] = rep
    # engine verify cost + real-engine greedy rollout
    ev = EH.verify_route(deck, rich, rt) if rt else {"ok": False}
    ch = ev.get("chosen") or {}
    eng_sec = ch.get("seconds")
    eng_prompts = len(ch.get("trace") or [])
    greedy = engine_greedy_rollout(deck, rich)
    # safe cross-hand cache hits in one process
    st0 = dict(CAP._STATIC_STATS)
    t_cache = time.time()
    cache_runs = []
    for k in range(1, 6):
        h = growth_hands[str(k)]
        ik = [c for c in h if c in set(f)]
        r = _run_job(_job("cache_%d" % k, deck, h,
                          {"inert_cids": ik, "inert_mode": "strict"},
                          150, 5.0, max_depth=6, route_cap=1))
        cache_runs.append({"k": k, "seconds": r["seconds"],
                           "tags": r["quick_tags"]})
    st1 = dict(CAP._STATIC_STATS)
    cache_stats = {
        "seconds": round(time.time() - t_cache, 3),
        "static_cache_hits": st1["hits"] - st0["hits"],
        "static_cache_misses": st1["misses"] - st0["misses"],
        "entries": len(CAP._STATIC),
        "safe": "card capability/actions are count-independent"}
    growth = []
    for k in range(1, 6):
        r = dict(by["growth_%d" % k])
        r["effective_cards"] = k
        r["hand"] = growth_hands[str(k)]
        growth.append(r)
    out = {
        "budget": {"growth_expansions": 400, "time_limit": 12.0,
                   "ablation_expansions": 400},
        "effective_card_growth": growth,
        "base_depth": base_depth,
        "ablations": {k: v for k, v in by.items()
                      if k.startswith("ab_")},
        "engine_verify": {
            "route_id": rt.get("route_id"), "executed": ch.get("executed"),
            "checks_all": ch.get("checks_all"),
            "zones_match_model": ch.get("zones_match_model"),
            "seconds": eng_sec, "prompts_or_trace_steps": eng_prompts,
            "prompts_per_second": round(eng_prompts / max(eng_sec or 1e-6, 1e-6), 1)
            if eng_sec else None},
        "engine_direct_greedy_rollout": greedy,
        "cross_hand_cache": cache_stats,
        "cache_runs": cache_runs,
        "not_applicable_switches": {
            "disable_demand_propagation":
                "full-hand solver has no backward demand propagation; P7 demand "
                "is an external query over extra/grave, not a search switch",
            "real_engine_direct_search":
                "measured engine verification + greedy real-engine rollout; "
                "exhaustive real-engine branching search not implemented here"},
        "stability": {
            "same_tags": by["ab_base"]["quick_tags"] ==
            by["ab_base_repeat"]["quick_tags"],
            "same_units": by["ab_base"]["best_units"] ==
            by["ab_base_repeat"]["best_units"],
            "same_n_states": by["ab_base"]["n_states"] ==
            by["ab_base_repeat"]["n_states"]}}
    P.write_json(args.out, out)
    P.write_text(args.md, render_md(out))
    print(json.dumps({"growth": len(growth),
                      "engine_verify_ok": out["engine_verify"]["zones_match_model"],
                      "stability": out["stability"]}, ensure_ascii=False))
    return 0


def render_md(out):
    lines = ["# 性能与消融（R25.10.2 P13）", "",
             "- 预算: `%s`" % json.dumps(out["budget"]),
             "- 稳定性(重复运行): `%s`" % json.dumps(out["stability"]), "",
             "## 1-5 张有效牌手牌增长", "",
             "| 有效牌数 | 手牌 | 状态 | 扩展 | 访问 | 去重 | 支配剪枝 | 求解s | 墙钟s | 峰值KB | 终场路线 | 标签数 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in out["effective_card_growth"]:
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["effective_cards"], r["hand"], r["status"], r["expanded"],
            r["visited"], r["dedup_merges"], r["dominated_prunes"],
            r.get("stats_seconds"), r["seconds"], r["peak_kb"], r["n_routes"],
            len(r["quick_tags"])))
    lines += ["", "## 独立开关消融", "",
              "| 配置 | 状态 | 扩展 | 访问 | 去重 | 支配剪枝 | 求解s | 墙钟s | 路线 | 标签 | 备注 |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, r in sorted(out["ablations"].items()):
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            k, r["status"], r["expanded"], r["visited"],
            r["dedup_merges"], r["dominated_prunes"], r.get("stats_seconds"),
            r["seconds"], r["n_routes"], r["quick_tags"],
            "prefix=" + str(r.get("prefix_satisfied_states"))
            if k == "ab_prefix_first_step" else ""))
    lines += ["", "## 引擎与缓存", "",
              "- 抽象+引擎验证: `%s`" % json.dumps(
                  out["engine_verify"], ensure_ascii=False),
              "- 真实引擎贪心 rollout: `%s`" % json.dumps(
                  out["engine_direct_greedy_rollout"], ensure_ascii=False)[:1200],
              "- 跨手牌静态能力缓存: `%s`" % json.dumps(
                  out["cross_hand_cache"], ensure_ascii=False),
              "- 未接入开关说明: `%s`" % json.dumps(
                  out["not_applicable_switches"], ensure_ascii=False), "",
              "## 备注", "",
              "- 纯抽象求解不调用引擎；引擎验证成本按单路线 replay 计。",
              "- 求解s 取 `stats.seconds`；墙钟s 含 `tracemalloc` 跟踪开销，"
              "用于内存峰值测量。",
              "- 消融只用于定位开销，不将任何人工经验写入正式求解。", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
