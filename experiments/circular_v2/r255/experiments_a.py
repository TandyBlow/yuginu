"""Experiment A: Foolish Burial (81439173) start-card discovery and hosts."""
import time
import sqlite3
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from experiments.circular_v2.r254 import profile as PR
from experiments.circular_v2.r255 import counterfactual as CF
from experiments.circular_v2.r255 import deckbuild as DB
from experiments.circular_v2.r255 import incremental as INC, output as OUT
from experiments.circular_v2.r255 import paths as P, planner as PL
from experiments.circular_v2.r255 import probability as PRB, semantics as SM
from experiments.circular_v2.r255 import support_index as SI, synthesize as SY

FOOLISH = 81439173
PAYOFFS = ("search", "summon_deck", "revive", "summon_from_hand",
           "summon_self", "destroy", "draw", "set_szone")


def foolish_info():
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        row = con.execute("select t.name,t.desc from datas d join texts t "
                          "on t.id=d.id where d.id=?", (FOOLISH,)).fetchone()
    finally:
        con.close()
    acts = [{"eid": a["eid"], "moves": [(m["op"], m.get("from"))
                                       for m in a["moves"]]}
            for a in SM.card_actions(FOOLISH)]
    return {"cid": FOOLISH, "name": row[0] if row else P.name(FOOLISH),
            "text": row[1] if row else "", "actions": acts}


from .experiments_a_parts import (FOOLISH, classify_target, candidate_targets, run_a2, run_a5)


def step_sequence_zh(plan):
    lines = []
    for i, s in enumerate(plan.get("steps") or ()):
        cid = s.get("card")
        extra = []
        for x in s.get("search") or ():
            extra.append("卡组选%d" % int(x))
        for x in s.get("targets") or ():
            extra.append("对象%d" % int(x))
        for x in s.get("discard") or ():
            extra.append("丢弃%d" % int(x) if x else "丢弃1张手卡")
        for c in s.get("costs") or ():
            extra.append("支付%d" % int(c["cid"]))
        lines.append("%d. %s %s %s %s" % (
            i + 1, "通常召唤" if s.get("op") == "normal_summon" else
            ("发动" if s.get("op") == "activate" else "触发"),
            P.name(int(cid)), s.get("effect") or "", " ".join(extra)))
    return lines


def _summarize_plan(p, v):
    tac = v["tactic"]
    meta = tac.get("meta") or {}
    eng = tac.get("engine") or {}
    return {
        "plan": p, "level": v["level"], "status": v["status"],
        "failure": v["failure"], "checks": eng.get("checks"),
        "engine_ok": eng.get("executed"), "tactic": tac,
        "required_main": meta.get("required_main"),
        "required_extra": meta.get("required_extra"),
        "cards": p.get("cards"), "start": p.get("start"),
        "external": p.get("external"),
    }


def run_a1(opts=None):
    o = dict({"max_targets": 60, "engine_limit": 30,
              "planner_opts": {"max_depth": 3, "max_states": 60,
                               "max_plans": 2, "target_cap": 3},
              "do_engine": True, "do_counterfactual": True}, **(opts or {}))
    t0 = time.time()
    targets = candidate_targets()
    target_recs, verified, engine_used = [], [], 0
    for cid in targets["sendable"]:
        if len(target_recs) >= int(o["max_targets"]):
            break
        if not any(a["tkind"] == "grave" or (
                a["tkind"] is None and any(
                    str(z).upper() == "GRAVE" for z in a["zones"]))
                   for a in SM.card_actions(cid)):
            continue
        r = PL.plan_from_start([FOOLISH], [FOOLISH, cid],
                               dict(o["planner_opts"]))
        out_plans = []
        for p in (r.get("plans") or ())[:2]:
            if len(p.get("steps") or ()) <= 1:
                out_plans.append({"plan": p, "level": "T3",
                                  "status": "plan", "ok": False,
                                  "failure": "send_only", "tactic": None})
                continue
            if o["do_engine"] and engine_used < int(o["engine_limit"]):
                engine_used += 1
                v = SY.verify_plan(p)
                if o["do_counterfactual"] and v["ok"]:
                    v["counterfactual"] = CF.counterfactual_suite(v)
                rec = _summarize_plan(p, v)
                rec["ok"] = bool(v["ok"])
                rec["counterfactual"] = v.get("counterfactual")
                out_plans.append(rec)
                if v["ok"]:
                    verified.append(rec)
            else:
                out_plans.append({"plan": p, "level": "T3",
                                  "status": "plan", "ok": False,
                                  "failure": "engine_budget",
                                  "tactic": None})
        meta = classify_target(cid, out_plans)
        meta["plans"] = out_plans
        meta["n_plans"] = len(out_plans)
        target_recs.append(meta)
    cats = Counter(x["category"] for x in target_recs)
    return {
        "schema": "r255_exp_a1_v1", "card": foolish_info(),
        "target_scan": {"sendable": len(targets["sendable"]),
                        "unsendable": len(targets["unsendable"]),
                        "mechanism_sendable": len(targets["mechanism_members"]),
                        "pool_sendable": len(targets["pool_members"])},
        "evaluated_targets": len(target_recs),
        "engine_attempts": engine_used,
        "categories": dict(cats),
        "verified_count": len(verified),
        "verified": verified,
        "targets": target_recs,
        "timing_sec": round(time.time() - t0, 2),
    }


