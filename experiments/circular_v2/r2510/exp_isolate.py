"""P11 H-I: same-archetype isolation and upstream starter discovery."""
from experiments.circular_v2.r251 import cards as C

from . import engine_verify as EV, grow as GR, pool as PL, search as S


def isolation_pool(pool, target):
    tgt = int(target)
    sc = set(C.setcodes(tgt))
    blocked_main, blocked_extra = [], []
    main = []
    for cid in pool.main:
        if cid != tgt and set(C.setcodes(cid)) & sc:
            blocked_main.append(int(cid))
        else:
            main.append(int(cid))
    extra = []
    for cid in pool.extra:
        if set(C.setcodes(cid)) & sc:
            blocked_extra.append(int(cid))
        else:
            extra.append(int(cid))
    iso = PL.Pool("isolated", main, extra, actions=pool._actions,
                  source="full minus target setcode")
    return iso, {"blocked_main": blocked_main,
                 "blocked_extra": blocked_extra,
                 "n_main": len(main), "n_extra": len(extra),
                 "blocked_main_names": [C.name(c) for c in blocked_main[:40]],
                 "blocked_extra_names": [C.name(c) for c in blocked_extra[:40]]}


def exp_H(pool, target, time_limit=15):
    iso, info = isolation_pool(pool, target)
    res = S.run_search(iso, target, opts={}, beam=35, max_depth=9,
                       time_limit=time_limit)
    verified = []
    for r in res["routes"][:1]:
        v = EV.verify_route(iso, r)
        verified.append({"route_id": r["route_id"], "ok": bool(v["ok"]),
                         "attempts": v.get("attempts")})
    return {"experiment": "H_isolation", "isolation": info,
            "n_routes": res["n_routes"], "stats": res["stats"],
            "routes": [{"route_id": r["route_id"],
                        "route_class": r["route_class"],
                        "yield_tier": r["yield"]["tier"],
                        "deck_req": r["deck_req"],
                        "extra_req": r["extra_req"],
                        "final_zones": r["final_zones"]}
                       for r in res["routes"][:10]],
            "verified": verified,
            "unavailable_effects": {
                "e2_fusion_targets_in_full_pool": len(
                    [t for t in pool.extra
                     if set(C.setcodes(t)) & set(C.setcodes(int(target)))]),
                "comment": "隔离池中目标同 setcode 的额外融合目标与主卡组件均不可用"}}


def _search_step(pool, starter, target):
    for a in pool.actions(int(starter)):
        for mv in a.get("moves") or ():
            if mv.get("op") in ("search", "to_hand") and \
                    "DECK" in (mv.get("from") or []) and \
                    pool.matches(int(target), mv.get("filter") or {}):
                return a
    return None


def engine_starter_test(pool, target, starter, limit=6):
    act = _search_step(pool, starter, target)
    if act is None:
        return {"starter": int(starter), "name": C.name(int(starter)),
                "semantic_search": False}
    used = {int(target), int(starter)}
    fills = EV._neutral_fillers(pool, exclude_cids=used)
    hf = fills[:4]
    df = fills[4:41]
    main = ([int(starter)] + hf + [int(target)] + df)[:40]
    hand = [int(starter)] + hf
    step = {"op": "activate", "card": int(starter), "effect": act.get("eid"),
            "search": [int(target)]}
    r = EV.run_once({"main": main, "extra": []}, hand, [step],
                    [{"id": "in_hand", "kind": "in_hand",
                      "cid": int(target)}])
    return {"starter": int(starter), "name": C.name(int(starter)),
            "semantic_search": True, "effect": act.get("eid"),
            "zones": act.get("zones"), "ok": bool(r["ok"]),
            "executed": bool(r["executed"]), "checks": r["checks"],
            "mismatch": r["mismatch"]}


def exp_I(pool, target, scan_searchers=None, top=10):
    starters = GR.starter_candidates(pool, target, limit=120)
    tsc = set(C.setcodes(int(target)))
    starters.sort(key=lambda s: (
        0 if set(C.setcodes(int(s["cid"]))) & tsc else 1, s["cid"]))
    tests = []
    for s in starters[:top]:
        tests.append(engine_starter_test(pool, target, s["cid"]))
    return {"experiment": "I_upstream", "n_starters": len(starters),
            "starters": starters,
            "engine_tests": tests,
            "n_engine_ok": sum(1 for t in tests if t.get("ok")),
            "notes": ["检索到目标即证明上游入口可把目标加入手卡",
                      "仅对同 setcode 优先的排序前 %d 张做引擎验证" % top,
                      "其余语义检索入口未逐一满足其发动条件"]}
