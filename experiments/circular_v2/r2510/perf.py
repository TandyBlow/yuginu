"""P14 performance, ablation and determinism measurements."""
import time

from experiments.circular_v2.r251 import cards as C

from . import extra as EX, forward as FW, paths as P, pool as PL, providers as PV, search as S, semantics as SM


def _summ_search(res, seconds):
    routes = res["routes"]
    return {
        "seconds": round(seconds, 2), "n_routes": res["n_routes"],
        "max_tier": max([r["yield"]["tier"] for r in routes] or [0]),
        "stop_reason": res["stats"]["stop_reason"],
        "expanded": res["stats"]["expanded"],
        "visited": res["stats"]["visited"],
        "dedup_merges": res["stats"]["dedup_merges"],
        "pruned_beam": res["stats"]["pruned_beam"],
        "top_route": routes[0]["route_id"] if routes else None,
        "top_core": routes[0]["core_relevance"] if routes else 0,
        "top_depth": routes[0]["depth"] if routes else 0,
    }


def _run_search(pool, target, opts=None, beam=30, depth=8, seconds=10):
    t = time.time()
    res = S.run_search(pool, target, opts=opts, beam=beam, max_depth=depth,
                       time_limit=seconds, max_routes=40)
    return res, _summ_search(res, time.time() - t)


def _best_provider(pool, target):
    doc = PV.derive_demands(pool, target, max_depth=1, expand_limit=4)
    cands = []
    for n in doc["nodes"]:
        for p in n.get("providers") or []:
            score = len(p.get("ops") or []) + \
                (2 if p.get("hand_actions") else 0) + \
                (2 if p.get("gy_actions") else 0)
            if p["cid"] != int(target) and p.get("main"):
                cands.append((score, p["cid"]))
    cands.sort(key=lambda x: (-x[0], x[1]))
    return (cands[0][1] if cands else None), doc


def ablations(pool, target, seconds=10):
    out = {}
    res0, base = _run_search(pool, target, opts={}, seconds=seconds)
    out["forward_only"] = base
    pid, doc = _best_provider(pool, target)
    t = time.time()
    back = {"seconds": round(time.time() - t, 3),
            "n_nodes": doc["n_nodes"], "n_edges": doc["n_edges"],
            "expanded_cards": len(doc["expanded_cards"]),
            "best_provider": pid,
            "best_provider_name": C.name(pid) if pid else None}
    out["backward_only"] = back
    if pid:
        _, bi = _run_search(pool, target, opts={
            "extra_opening_cids": [pid]}, seconds=seconds)
        out["bidirectional"] = dict(bi, provider_seed=pid,
                                    provider_name=C.name(pid))
    else:
        out["bidirectional"] = dict(base, provider_seed=None)
    for name, opts in (
            ("no_extra", {"allow_extra": False}),
            ("no_gy_event", {"no_gy_event": True}),
            ("no_cost_payoff", {"no_cost_payoff": True}),
            ("no_multi_card", {"max_opening": 1, "allow_new_slots": False,
                               "allow_generic_slots": False})):
        _, s = _run_search(pool, target, opts=opts, seconds=seconds)
        out[name] = s
    orig = (EX.summon_blocked, EX.parse_link_desc,
            EX._fusion_desc_constraints)
    EX.summon_blocked = lambda t: None
    EX.parse_link_desc = lambda t: None
    EX._fusion_desc_constraints = lambda t: set()
    try:
        resn, sn = _run_search(pool, target, opts={}, seconds=seconds)
    finally:
        EX.summon_blocked, EX.parse_link_desc, \
            EX._fusion_desc_constraints = orig
    out["no_engine_feedback"] = sn
    return out, res0, doc


def index_metrics(pool, res0):
    t = time.time()
    p2 = PL.Pool("reload", pool.main, pool.extra)
    load_s = time.time() - t
    t = time.time()
    q1 = p2.query({}, zone="DECK")
    q_cold = time.time() - t
    t = time.time()
    q2 = p2.query({}, zone="DECK")
    q_hot = time.time() - t
    sem = P.read_json(P.CACHE / "sem_full.json")
    cards = sem.get("cards") or {}
    hit = len(cards) / max(1, int(sem.get("n_cids") or 1))
    sample = pool.main[:30]
    SM.build_actions.cache_clear()
    t = time.time()
    for cid in sample:
        SM.build_actions(cid)
    per_card = (time.time() - t) / max(1, len(sample))
    seq_est = per_card * int(sem.get("n_cids") or 0)
    elapsed = float(sem.get("elapsed_s") or 0)
    try:
        import psutil
        rss = psutil.Process().memory_info().rss / 1e6
    except Exception:
        rss = None
    st = res0["stats"]
    return {
        "cache_file_mb": round((P.CACHE / "sem_full.json").stat().st_size /
                               1e6, 2),
        "cache_load_seconds": round(load_s, 3),
        "cache_cards": len(cards), "cache_hit_rate": round(hit, 4),
        "query_cold_seconds": round(q_cold, 4),
        "query_hot_seconds": round(q_hot, 4),
        "index_full_build_seconds": elapsed,
        "index_workers": sem.get("workers"),
        "index_n_cids": sem.get("n_cids"),
        "index_errors": sem.get("errors"),
        "sample_extract_seconds_per_card": round(per_card, 4),
        "sequential_estimate_seconds": round(seq_est, 1),
        "multiprocess_speedup_est": round(seq_est / elapsed, 2)
        if elapsed else None,
        "rss_mb": round(rss, 1) if rss else None,
        "levels": st.get("levels"),
        "dedup_ratio": round(st["dedup_merges"] /
                             max(1, st["visited"] + st["dedup_merges"]), 4),
        "pruned_beam": st["pruned_beam"],
        "first_route_depth": st.get("first_route_depth"),
        "first_route_seconds": st.get("first_route_seconds"),
    }


def determinism(pool, target, seconds=30):
    a = S.run_search(pool, target, opts={}, beam=25, max_depth=7,
                     time_limit=seconds)
    b = S.run_search(pool, target, opts={}, beam=25, max_depth=7,
                     time_limit=seconds)
    ia = [r["route_id"] for r in a["routes"]]
    ib = [r["route_id"] for r in b["routes"]]
    return {"equal_route_ids": ia == ib, "n_routes": len(ia),
            "expanded_equal": a["stats"]["expanded"] ==
            b["stats"]["expanded"],
            "visited_equal": a["stats"]["visited"] == b["stats"]["visited"],
            "seconds_a": a["stats"]["seconds"],
            "seconds_b": b["stats"]["seconds"]}


FEEDBACK_CORRECTIONS = [
    "link_desc: parse 描述首行 包含/每只/或/setcode 条件 (48835607 等)",
    "summon_blocked: 拦截需灵摆指示物/非连接召唤不能特殊召唤的额外怪",
    "filter_match: Link/Xyz 不再把连接值/阶级当等级匹配",
    "fusion_parts: 从描述补全光属性/恶魔族素材条件 (大气吸收者/巴风特)",
    "fusion_constraints: 种族不同/相同属性/等级不同等描述约束校验",
    "trigger_match: 丢弃/从卡组/从手卡/融合召唤 事件条件过滤",
    "effect_text: 按 V2 desc_idx 取对应效果文本修复 其他 排除自身",
    "cost_repair: 干扰后从真实墓地状态重选合法代价与融合素材",
]


def run(pool, target, seconds=10, verified_ok=0, verified_total=0):
    FW._proc_groups(pool)
    abl, res0, doc = ablations(pool, target, seconds=seconds)
    return {
        "target": int(target), "ablations": abl,
        "index": index_metrics(pool, res0),
        "determinism": determinism(pool, target, seconds=30),
        "engine_verification": {
            "verified_ok": verified_ok, "verified_total": verified_total,
            "success_rate": round(verified_ok / verified_total, 4)
            if verified_total else None},
        "feedback_corrections": FEEDBACK_CORRECTIONS,
        "n_feedback_corrections": len(FEEDBACK_CORRECTIONS),
        "notes": ["所有消融共享同一 beam/depth/time_budget，差异只来自开关",
                  "no_engine_feedback 临时移除描述约束，用于量化引擎反馈修正的收益",
                  "multiprocess_speedup_est 由 30 卡顺序抽样外推，非全池顺序实测"],
    }
