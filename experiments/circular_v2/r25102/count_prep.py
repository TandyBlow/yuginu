"""P11 count-optimization data structures and k=0..3 local experiments."""
import argparse
import json
import time

from experiments.circular_v2.r25102 import capabilities as CAP
from experiments.circular_v2.r25102 import count_models as CM
from experiments.circular_v2.r25102 import decks as DK
from experiments.circular_v2.r25102 import experiment_util as EU
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25102 import paths as P


def hand_capability(deck_id, hand, res):
    return {
        "deck_id": deck_id, "hand": [int(c) for c in hand],
        "status": res.get("status"), "quick_tags": _tags(
            res.get("quick_capability_union") or []),
        "best_units": res.get("best_units") or {},
        "n_states": res.get("n_states"),
        "stats": res.get("stats")}


def route_requirement(route):
    req = {"hand": {}, "deck": {}, "extra": {}, "normal_used": bool(
        route.get("normal_used")), "hopt_used": route.get("hopt_used") or {},
        "locks": [x.get("kind") if isinstance(x, dict) else x
                  for x in route.get("locks") or ()],
        "steps": len(route.get("steps") or [])}
    for s in route.get("steps") or ():
        if s.get("card") is not None:
            req["deck"][str(s["card"])] = req["deck"].get(
                str(s["card"]), 0) + 1
    for k, v in (route.get("deck_used") or {}).items():
        req["deck"][str(k)] = max(int(req["deck"].get(str(k), 0)), int(v))
    for k, v in (route.get("extra_used") or {}).items():
        req["extra"][str(k)] = int(v)
    return req


def card_contribution(cid, base, changed, tag):
    bt, ct = set(base.get("quick_tags") or []), set(
        changed.get("quick_tags") or [])
    bu, cu = base.get("best_units") or {}, changed.get("best_units") or {}
    return {
        "card": int(cid), "change": tag,
        "gained_tags": sorted(ct - bt), "lost_tags": sorted(bt - ct),
        "unit_delta": {k: int(cu.get(k, 0)) - int(bu.get(k, 0))
                       for k in sorted(set(bu) | set(cu))
                       if int(cu.get(k, 0)) != int(bu.get(k, 0))},
        "base_status": base.get("status"),
        "changed_status": changed.get("status")}


def _tags(caps):
    out = set()
    for c in caps or ():
        s = str(c)
        if s.startswith("tag:"):
            p = s.split(":")
            if len(p) >= 3:
                out.add(p[1] + ":" + p[2])
    return sorted(out)


def _run_job(job):
    t0 = time.time()
    pool = EU.worker_pool()
    st0 = dict(CAP._STATIC_STATS)
    res = HS.solve_hand(
        pool, job["deck"], job["hand"], opts=job["opts"],
        max_depth=8, max_expansions=job["expansions"],
        time_limit=job["time_limit"], max_states=1500, route_cap=2,
        experiment=job["job_id"], compute_capabilities="routes")
    st1 = dict(CAP._STATIC_STATS)
    return {
        "job_id": job["job_id"], "card": job["card"], "k": job["k"],
        "hand_tag": job["hand_tag"], "hand": job["hand"],
        "deck_id": DK.deck_id(job["deck"]),
        "status": res.get("status"), "stats": res.get("stats"),
        "n_states": res.get("n_states"),
        "quick_tags": _tags(res.get("quick_capability_union") or []),
        "best_units": res.get("best_units") or {},
        "routes": [{"route_id": r.get("route_id"),
                    "steps": r.get("steps"),
                    "requirement": route_requirement(r),
                    "final_zones": r.get("final_zones")}
                   for r in (res.get("routes") or [])[:1]],
        "static_cache_hits": st1["hits"] - st0["hits"],
        "static_cache_misses": st1["misses"] - st0["misses"],
        "static_cache_entries": len(CAP._STATIC),
        "seconds": round(time.time() - t0, 2)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--expansions", type=int, default=300)
    ap.add_argument("--time-limit", type=float, default=6.0)
    ap.add_argument("--out", default="count_preparation.json")
    ap.add_argument("--md", default="COUNT_OPTIMIZATION_PREPARATION.md")
    args = ap.parse_args(argv)
    P.utf8_stdio()
    P.ensure()
    pool = DK.fresh_pool()
    fillers = DK.neutral_fillers(pool, 80)
    f = [int(c) for c in fillers[:5]]
    hands = {
        "H_rich": [98567237, 96576187, 97651498, f[0], f[1]],
        "H_one_wei": [98567237, f[0], f[1], f[2], f[3]],
    }
    extra = list(DK.EXTRA_CORE) + list(DK.EXTRA_UNLOCK) * 2
    filler_set = set(int(c) for c in fillers)
    jobs = []
    for cid in DK.COMPONENT_CIDS:
        for k in range(4):
            counts = {c: 3 for c in DK.COMPONENT_CIDS}
            counts[int(cid)] = k
            deck = DK.build_component_deck(
                pool, counts=counts, extra=extra, size=40, fillers=fillers)
            for tag, hand0 in hands.items():
                hand = list(hand0)
                excess = hand.count(int(cid)) - k
                if excess > 0:
                    n = 0
                    for i, c in enumerate(hand):
                        if int(c) == int(cid) and n < excess:
                            hand[i] = int(fillers[10 + n])
                            n += 1
                inert = [c for c in hand if c in filler_set]
                jobs.append({
                    "job_id": "%d|k%d|%s" % (int(cid), k, tag),
                    "card": int(cid), "k": k, "hand_tag": tag,
                    "deck": deck, "hand": hand,
                    "opts": {"inert_cids": inert, "inert_mode": "strict"},
                    "expansions": args.expansions,
                    "time_limit": args.time_limit})
    print("jobs=%d" % len(jobs), flush=True)
    results = EU.parallel_map(jobs, workers=args.workers, fn=_run_job,
                              progress=20)
    grid = {}
    for r in results:
        grid.setdefault(str(r["card"]), {}).setdefault(
            r["hand_tag"], {})[str(r["k"])] = r
    non_mono = []
    for cid, byh in grid.items():
        for htag, byk in byh.items():
            seq = [byk[str(k)] for k in range(4)]
            tags_seq = [set(x["quick_tags"]) for x in seq]
            units_seq = [x["best_units"] for x in seq]
            inc = any(tags_seq[i] < tags_seq[i + 1]
                      for i in range(3)) or any(
                int(units_seq[i + 1].get(t, 0)) > int(units_seq[i].get(t, 0))
                for i in range(3) for t in set(units_seq[i]) |
                set(units_seq[i + 1]))
            dec = any(tags_seq[i] > tags_seq[i + 1]
                      for i in range(3)) or any(
                int(units_seq[i + 1].get(t, 0)) < int(units_seq[i].get(t, 0))
                for i in range(3) for t in set(units_seq[i]) |
                set(units_seq[i + 1]))
            non_mono.append({
                "card": int(cid), "hand_tag": htag,
                "non_monotonic": bool(inc and dec),
                "tags_by_k": {str(k): seq[k]["quick_tags"]
                              for k in range(4)},
                "units_by_k": {str(k): seq[k]["best_units"]
                               for k in range(4)},
                "status_by_k": {str(k): seq[k]["status"] for k in range(4)}})
    for r in results:
        if r.get("routes"):
            r["sample_route_requirement"] = r["routes"][0]["requirement"]
    contrib = {}
    for cid in DK.COMPONENT_CIDS:
        byh = grid[str(cid)]
        for htag, byk in byh.items():
            contrib.setdefault(htag, []).append(
                card_contribution(cid, byk["0"], byk["3"], "k0_to_k3"))
    prep = {
        "types": {
            "HandCapability": "deck_id+hand -> status/tags/units/stats",
            "RouteRequirement": "route -> hand/deck/extra/normal/hopt/locks",
            "CardContribution": "card+hand -> gained/lost tags and unit deltas",
            "ReplacementResult": "target_in_hand.json 中的替换/重分配结果",
            "ResourceCounterfactual": "remaining_resource.json 中的资源禁用结果",
            "InterruptionOutcome": "interference.json 中的窗口与重排结果",
            "TerminalCapability": "terminal_capability.json 中的多维能力向量"},
        "cache": {
            "applicability_key": "(pool.base, cid) -> static_card_caps",
            "count_independent": "卡牌动作/能力与投入数量无关，数量只改可用副本",
            "observed_cache_hits": sum(x["static_cache_hits"]
                                       for x in results),
            "observed_cache_misses": sum(x["static_cache_misses"]
                                         for x in results)},
        "non_monotonic": non_mono,
        "card_contribution_k0_k3": contrib,
        "results": results,
    }
    def _load(name):
        p = P.OUT / name
        if not p.exists():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return None
    repl = CM.load_replacement_results(_load("target_in_hand.json"))
    res_cf = CM.load_resource_counterfactuals(
        _load("remaining_resource.json"))
    int_out = CM.load_interruption_outcomes(_load("interference.json"))
    term = CM.load_terminal_capabilities(
        _load("terminal_capability.json"))
    prep["typed_models"] = {
        "ReplacementResult": {"n": len(repl),
                              "sample": CM.as_dict(repl[0]) if repl else None},
        "ResourceCounterfactual": {"n": len(res_cf),
                                   "sample": CM.as_dict(res_cf[0])
                                   if res_cf else None},
        "InterruptionOutcome": {"n": len(int_out),
                                "sample": CM.as_dict(int_out[0])
                                if int_out else None},
        "TerminalCapability": {"n": len(term),
                               "sample": CM.as_dict(term[0])
                               if term else None}}
    out = {"budget": {"expansions": args.expansions,
                      "time_limit": args.time_limit},
           "hands": hands, "grid": grid, "prepared": prep,
           "non_monotonic": non_mono}
    P.write_json(args.out, out)
    P.write_text(args.md, render_md(out))
    print(json.dumps({"jobs": len(results),
                      "non_monotonic": sum(
                          1 for x in non_mono if x["non_monotonic"]),
                      "cache_hits": prep["cache"]["observed_cache_hits"]},
                     ensure_ascii=False))
    return 0


def render_md(out):
    lines = ["# 数量优化数据准备（R25.10.2 P11）", "",
             "- 预算: `%s`" % json.dumps(out["budget"]),
             "- 跨数量缓存: `%s`" % json.dumps(
                 out["prepared"]["cache"], ensure_ascii=False),
             "- 本实验不使用任何人类投入比例/人工排序启发式。", "",
             "## 数据结构接口", ""]
    for k, v in out["prepared"]["types"].items():
        lines.append("- `%s`: %s" % (k, v))
    lines += ["", "## k=0..3 局部实验摘要", "",
              "| 组件 | 手牌 | k=0 标签/状态 | k=1 | k=2 | k=3 | 非单调 |",
              "|---|---|---|---|---|---|---|"]
    nm = {(x["card"], x["hand_tag"]): x["non_monotonic"]
          for x in out["non_monotonic"]}
    for cid, byh in out["grid"].items():
        for htag, byk in byh.items():
            cells = ["%s/%s" % (byk[str(k)]["quick_tags"],
                                byk[str(k)]["status"]) for k in range(4)]
            lines.append("| %s %s | %s | %s | %s |" % (
                cid, DK.name_of(int(cid)), htag, " | ".join(cells),
                nm.get((int(cid), htag), False)))
    lines += ["", "## 非单调数量效应（逐项列出）", ""]
    for x in out["non_monotonic"]:
        if x["non_monotonic"]:
            lines.append("- %s %s k0..3: tags=`%s` units=`%s`" % (
                x["card"], x["hand_tag"], x["tags_by_k"], x["units_by_k"]))
    lines += ["", "## 限制", "",
              "- k 是同一固定 40 张底座中某组件副本数；若固定手牌含该组件超过 k 张，"
              "超出部分替换为中性填充卡以保持手牌合法（实际手牌见 grid 记录）。",
              "- 非单调条目同时可能受手牌替换与预算截断影响，不能只归因于副本数量。",
              "- 预算有限时状态/标签差异只能作为下一轮真实数量搜索的输入特征，"
              "不能直接当最终最优投入数。", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
