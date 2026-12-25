"""Experiment B helpers: card info, discovery, copy vectors."""
import time
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r254 import profile as PR
from experiments.circular_v2.r255 import counterfactual as CF
from experiments.circular_v2.r255 import deckbuild as DB
from experiments.circular_v2.r255 import paths as P, planner as PL
from experiments.circular_v2.r255 import probability as PRB
from experiments.circular_v2.r255 import semantics as SM, synthesize as SY

FF = 38339996
FIGHTER = 64612053
FIRE_BIT = 4


def card_info(cid):
    con = None
    import sqlite3
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        r = con.execute("select t.name,t.desc from datas d join texts t "
                        "on t.id=d.id where d.id=?", (int(cid),)).fetchone()
    finally:
        con.close()
    acts = [{"eid": a["eid"], "kind": a["kind"], "tkind": a["tkind"],
             "zones": a["zones"], "external": a["external"],
             "costs": [(c.get("kind"), c.get("self")) for c in a["costs"]],
             "moves": [(m["op"], m.get("from")) for m in a["moves"]]}
            for a in SM.card_actions(cid)]
    return {"cid": int(cid), "name": r[0] if r else P.name(int(cid)),
            "text": r[1] if r else "", "actions": acts}


def discover_mixed(opts=None):
    o = dict({"max_states": 400, "max_depth": 4, "max_plans": 24,
              "target_cap": 2, "engine_limit": 30}, **(opts or {}))
    t0 = time.time()
    dk = P.read_ydk(P.R23_DECKS / "vs.ydk")
    uni = []
    for c in [FF, FIGHTER] + list(dk["main"]):
        c = int(c)
        if c not in uni:
            uni.append(c)
    found, attempts = [], 0
    seen = set()
    for start in ([FF], [FF, FIGHTER]):
        r = PL.plan_from_start(start, uni, {
            "max_depth": o["max_depth"], "max_states": o["max_states"],
            "max_plans": o["max_plans"], "target_cap": o["target_cap"]})
        for p in r.get("plans") or ():
            key = tuple((s.get("op"), s.get("card"), s.get("effect"),
                         tuple(s.get("search") or ()),
                         tuple(s.get("targets") or ()))
                        for s in p.get("steps") or ())
            if key in seen:
                continue
            seen.add(key)
            if len(p.get("steps") or ()) < 2:
                continue
            if attempts >= int(o["engine_limit"]):
                found.append({"start": start, "plan": p, "level": "T3",
                              "status": "engine_budget",
                              "failure": "budget_exhausted",
                              "ok": False})
                continue
            attempts += 1
            v = SY.verify_plan(p)
            rec = {"start": start, "plan": p, "level": v["level"],
                   "status": v["status"], "failure": v["failure"],
                   "ok": bool(v["ok"]),
                   "checks": (v.get("tactic") or {}).get("engine", {}).get(
                       "checks") if (v.get("tactic") or {}).get("engine")
                   else None,
                   "required_main": (v.get("tactic") or {}).get("meta", {}).get(
                       "required_main"),
                   "external": p.get("external")}
            if v["ok"]:
                rec["counterfactual"] = CF.counterfactual_suite(v) \
                    if len(found) < 4 else None
                rec["tactic"] = v["tactic"]
            found.append(rec)
    ok = [f for f in found if f.get("ok")]
    return {
        "schema": "r255_exp_b_discovery_v1",
        "universe_size": len(uni),
        "planner_timing_sec": round(time.time() - t0, 2),
        "attempts": attempts, "plans_total": len(found),
        "verified_count": len(ok),
        "verified": ok,
        "failed": [f for f in found if not f.get("ok")][:20],
        "all": found[:40],
    }


def _base_host():
    return P.read_ydk(P.R23_DECKS / "vs.ydk")


def _template34():
    dk = _base_host()
    main = [int(x) for x in dk["main"] if int(x) not in (FF, FIGHTER)]
    drop = Counter()
    for cid in sorted(set(main), reverse=True):
        if sum(drop.values()) >= 2:
            break
        if cid in (FF, FIGHTER):
            continue
        take = min(main.count(cid), 2 - sum(drop.values()))
        drop[cid] += take
    out = list(main)
    for cid, n in drop.items():
        for _ in range(n):
            out.remove(cid)
    return out, drop


def _replace_copies(host, old, new, max_n=None):
    main = [int(x) for x in host.get("main") or ()]
    n = main.count(int(old))
    if max_n is not None:
        n = min(n, int(max_n))
    for _ in range(n):
        main.remove(int(old))
        main.append(int(new))
    return {"main": main, "extra": list(host.get("extra") or ()),
            "side": []}
