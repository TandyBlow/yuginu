"""P15: migrate the frozen solver to named and random holdout targets."""
import json
import random

from experiments.circular_v2.r251 import cards as C

from . import engine_verify as EV, forward as FW, paths as P, providers as PV, search as S

NAMED_TARGETS = [
    (81439173, "愚蠢的埋葬"), (36521307, "斩机圆武"),
    (9396662, "冰结界的镜魔师"), (36458063, "魔女的一击"),
]


def _unmodeled(act):
    out = []

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "unmodeled" and v:
                    out.extend([str(i) for i in v])
                elif k in ("owner",) and v == "opponent":
                    out.append("opponent_clause")
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(act)
    return sorted(set(out))


def semantic_summary(pool, cid):
    acts = pool.actions(int(cid))
    ops, zones, unmod = set(), set(), set()
    opp = False
    for a in acts:
        ops |= {m.get("op") for m in (a.get("moves") or ())}
        if a.get("fusion"):
            ops.add("fusion")
        zones |= set(a.get("zones") or ())
        um = _unmodeled(a)
        unmod |= set(um)
        if "opponent_clause" in um:
            opp = True
    m = C.meta(int(cid))
    return {"cid": int(cid), "name": C.name(int(cid)),
            "desc": m.get("desc"), "type": m.get("type"),
            "attr": m.get("attribute"), "race": m.get("race"),
            "setcodes": C.setcodes(int(cid)),
            "n_actions": len(acts), "ops": sorted(x for x in ops if x),
            "zones": sorted(zones), "triggers": sorted({
                a.get("tkind") for a in acts if a.get("tkind")}),
            "opponent_clause": opp, "unmodeled": sorted(unmod),
            "has_fusion_extra": any(a.get("fusion") for a in acts),
            "external": any(a.get("external") for a in acts)}


def _layers(pool, target, routes):
    base = set()
    for a in pool.actions(int(target)):
        for m in a.get("moves") or ():
            f = m.get("filter") or {}
            if m.get("op") in ("search", "to_hand", "summon_deck", "revive",
                               "send_to_grave"):
                for cid in pool.query(f, zone="DECK", cap=80):
                    base.add(int(cid))
            for cid in pool.query(f, zone="EXTRA", cap=80):
                base.add(int(cid))
        if a.get("fusion"):
            for cid in pool.query((a.get("fusion") or {}).get(
                    "target_filter") or {}, zone="EXTRA", cap=80):
                base.add(int(cid))
    comp = set()
    for r in routes:
        for k in ("deck_req", "extra_req"):
            comp |= {int(x) for x in (r.get(k) or {})}
        comp.add(int(r.get("target", target)))
    sc = set(C.setcodes(int(target)))
    l1 = sorted(comp & base)
    l2 = sorted(c for c in comp - base
                if set(C.setcodes(c)) & sc)
    l3 = sorted(c for c in comp - base
                if not (set(C.setcodes(c)) & sc))
    return {"layer1_direct": l1, "layer2_same_theme": l2,
            "layer3_cross_theme": l3,
            "counts": {"l1": len(l1), "l2": len(l2), "l3": len(l3)}}


def _gaps(pool, sem, res):
    gaps = []
    if not sem["n_actions"]:
        gaps.append("parser: no actions extracted")
    if sem["opponent_clause"]:
        gaps.append("opponent-event model missing")
    if sem["unmodeled"]:
        gaps.append("unmodeled: " + ",".join(sem["unmodeled"][:6]))
    if not res["routes"]:
        gaps.append("no route found within search budget: " +
                    res["stats"]["stop_reason"])
    if not any(r.get("extra_req") for r in res["routes"]):
        gaps.append("no auto extra-deck route")
    if sem["n_actions"] and not any("trigger" in (a.get("tkind") or "")
                                    for a in pool.actions(int(sem["cid"]))):
        pass
    return gaps


def analyze_target(pool, target, seconds=10, verify=True):
    sem = semantic_summary(pool, target)
    t0 = __import__("time").time()
    res = S.run_search(pool, target, opts={}, beam=30, max_depth=8,
                       time_limit=seconds, max_routes=30)
    verified = []
    if verify and res["routes"]:
        v = EV.verify_route(pool, res["routes"][0])
        verified.append({"route_id": res["routes"][0]["route_id"],
                         "ok": bool(v["ok"]),
                         "mismatch": v.get("variants", [{}])[0].get(
                             "mismatch") if v.get("variants") else None,
                         "attempts": v.get("attempts")})
    layers = _layers(pool, target, res["routes"])
    comps = set()
    for r in res["routes"]:
        comps |= {int(x) for x in (r.get("deck_req") or {})}
        comps |= {int(x) for x in (r.get("extra_req") or {})}
        comps.add(int(r.get("target", target)))
    return {
        "target": int(target), "name": sem["name"],
        "semantics": sem, "search_stats": res["stats"],
        "n_routes": res["n_routes"],
        "route_classes": sorted({r["route_class"] for r in res["routes"]}),
        "max_yield_tier": max([r["yield"]["tier"]
                               for r in res["routes"]] or [0]),
        "auto_extra_routes": sum(1 for r in res["routes"]
                                 if r.get("extra_req")),
        "layers": layers,
        "n_components": len(comps), "components": sorted(comps),
        "verified": verified,
        "useful_components": bool(comps),
        "gaps": _gaps(pool, sem, res),
        "stop_reason": res["stats"]["stop_reason"],
        "seconds": round(__import__("time").time() - t0, 2),
    }


def holdout_targets(pool, n=5, seed=2510):
    rng = random.Random(seed)
    pool_ids = sorted(int(c) for c in pool.main)
    picks = rng.sample(pool_ids, n)
    return [(c, C.name(c)) for c in picks]


def run(pool, seconds=10, verify=True, include_holdout=True):
    FW._proc_groups(pool)
    named = []
    for cid, nm in NAMED_TARGETS:
        rec = analyze_target(pool, cid, seconds=seconds, verify=verify)
        rec["label"] = nm
        named.append(rec)
    hold = []
    if include_holdout:
        for cid, nm in holdout_targets(pool):
            rec = analyze_target(pool, cid, seconds=seconds, verify=verify)
            rec["label"] = nm
            hold.append(rec)
    return {"named": named, "holdout": hold,
            "notes": ["随机抽卡种子固定 2510，从 full pool 主卡组无放回抽 5 张",
                      "魔女的一击依赖对手事件，当前模型仅识别为缺失能力"]}
