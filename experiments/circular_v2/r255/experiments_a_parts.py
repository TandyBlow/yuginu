"""Helpers for Experiment A: target scan, A2 unguided, A5 hosts."""
import sqlite3
import time
from collections import Counter

from experiments.circular_v2.r255 import deckbuild as DB
from experiments.circular_v2.r255 import incremental as INC, paths as P
from experiments.circular_v2.r255 import planner as PL, probability as PRB
from experiments.circular_v2.r255 import semantics as SM, support_index as SI
from experiments.circular_v2.r255 import synthesize as SY

FOOLISH = 81439173
PAYOFFS = ("search", "summon_deck", "revive", "summon_from_hand",
           "summon_self", "destroy", "draw", "set_szone")


def send_filter():
    for a in SM.card_actions(FOOLISH):
        for m in a.get("moves") or ():
            if m.get("op") == "send_to_grave":
                return m.get("filter") or {}
    return {}


def candidate_targets(max_mechanism=194):
    pools = P.read_json(P.R254_OUT / "cross_archetype_pools.json")["pools"]
    pool200 = [int(c["cid"]) for c in pools["200"]["cards"]]
    mp = SI.load_mechanism_pool()
    mp_cids = [int(c) for c in mp["cids"]][:max_mechanism]
    flt = send_filter()
    seen, sendable, unsendable = set(), [], []
    for cid in pool200 + mp_cids:
        if cid in seen or cid == FOOLISH:
            continue
        seen.add(cid)
        if SM.matches(cid, flt):
            sendable.append(cid)
        else:
            unsendable.append(cid)
    return {"sendable": sendable, "unsendable": unsendable,
            "mechanism_members": [c for c in mp_cids if c in sendable],
            "pool_members": [c for c in pool200 if c in sendable]}


def classify_target(cid, plans_verified):
    acts = SM.card_actions(cid)
    gy_tr = any(a["tkind"] == "grave" for a in acts)
    gy_ign = any(a["tkind"] is None and any(
        str(z).upper() == "GRAVE" for z in a["zones"]) for a in acts)
    has_trigger = gy_tr or gy_ign
    if not has_trigger:
        cat = "no_legal_followup_in_this_deck_or_no_GY_effect"
    elif not plans_verified:
        cat = "potential_only_or_requires_unmodeled_resource"
    else:
        verified = [x for x in plans_verified if x["ok"]]
        if any(len(x["plan"]["steps"]) >= 2 for x in verified):
            if any(x["plan"].get("external") for x in verified):
                cat = "needs_other_phase_or_opponent_event"
            elif any(x["plan"].get("support") for x in verified):
                cat = "immediate_payoff_needs_extra_resource"
            else:
                cat = "immediate_payoff"
        else:
            cat = "send_only_no_further_payoff"
    return {"cid": int(cid), "name": P.name(int(cid)), "has_gy_trigger": gy_tr,
            "has_gy_ignition": gy_ign, "category": cat}


def run_a2(opts=None):
    o = dict({"engine_limit": 12,
              "planner_opts": {"max_depth": 3, "max_states": 120,
                               "max_plans": 4, "target_cap": 25},
              "starter_limit": 30, "engine_limit": 24,
              "plans_per_starter": 4}, **(opts or {}))
    t0 = time.time()
    pools = P.read_json(P.R254_OUT / "cross_archetype_pools.json")["pools"]
    pool50 = [int(c["cid"]) for c in pools["50"]["cards"]]
    mixed = [FOOLISH] + [c for c in pool50 if c != FOOLISH]
    findings, attempted, engine_used = [], 0, 0
    for starter in mixed:
        if attempted >= int(o["starter_limit"]):
            break
        acts = SM.card_actions(starter)
        if not acts:
            continue
        attempted += 1
        r = PL.plan_from_start([starter], mixed, dict(o["planner_opts"]))
        for p in (r.get("plans") or ())[:int(o.get("plans_per_starter") or 4)]:
            if len(p.get("steps") or ()) < 2:
                continue
            if engine_used >= int(o["engine_limit"]):
                findings.append({
                    "starter": int(starter), "level": "T3",
                    "status": "not_attempted", "failure": "engine_budget",
                    "involves_foolish": FOOLISH in (p.get("cards") or []),
                    "plan": p, "tactic": None, "checks": None})
                continue
            engine_used += 1
            v = SY.verify_plan(p)
            findings.append({
                "starter": int(starter), "level": v["level"],
                "status": v["status"], "failure": v["failure"],
                "involves_foolish": FOOLISH in (p.get("cards") or []),
                "plan": p, "tactic": v.get("tactic"),
                "checks": (v.get("tactic") or {}).get("engine", {}).get(
                    "checks") if (v.get("tactic") or {}).get("engine") else
                None,
            })
    fool = [f for f in findings if f["involves_foolish"]]
    return {
        "schema": "r255_exp_a2_v1", "mode": "no_start_card_specified",
        "mixed_pool": {"size": len(mixed),
                       "provenance": "frozen r254 pool50 + Foolish Burial",
                       "sha256": P.canonical_sha(mixed)},
        "starters_attempted": attempted,
        "findings": findings,
        "foolish_auto_discovered": len(fool),
        "foolish_verified": [f for f in fool if f["status"] == "engine_verified"],
        "timing_sec": round(time.time() - t0, 2),
    }


def _alt_dump_card():
    con = sqlite3.connect(f"file:{P.CARD_DB}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "select d.id from datas d join texts t on t.id=d.id "
            "where t.desc like '%从卡组把%送去墓地%' "
            "and (d.type & 0x2)=2 and d.id<>? order by d.id limit 80",
            (FOOLISH,)).fetchall()
    finally:
        con.close()
    for (cid,) in rows:
        for a in SM.card_actions(int(cid)):
            for m in a.get("moves") or ():
                if m.get("op") == "send_to_grave" and \
                        "DECK" in (m.get("from") or ()):
                    return int(cid)
    return None


def _host_from_neutral(add_main, remove_main=None, add_extra=None):
    base, _ = DB.build_deck({}, {})
    return INC.mutate_host(base, add_main=add_main,
                           remove_main=remove_main, add_extra=add_extra)


def run_a5(verified_tactic, opts=None):
    """Host variants and incremental slot cost for one verified Foolish tactic."""
    meta = (verified_tactic.get("tactic") or {}).get("meta") or {}
    req_main = meta.get("required_main") or {}
    req_extra = meta.get("required_extra") or {}
    plan = verified_tactic.get("plan") or {}
    hand_req = plan.get("hand_init") or []
    hosts = {}
    hosts["all_components"] = _host_from_neutral(req_main)
    no_fool = {k: v for k, v in req_main.items() if int(k) != FOOLISH}
    hosts["target_no_foolish"] = _host_from_neutral(no_fool)
    target_only = {k: v for k, v in req_main.items() if int(k) != FOOLISH}
    hosts["foolish_no_target"] = _host_from_neutral({str(FOOLISH): 1})
    hosts["neither"] = _host_from_neutral({})
    alt = _alt_dump_card()
    alt_rec = None
    if alt is not None:
        alt_counts = {str(alt): 1}
        for k, v in target_only.items():
            alt_counts[str(k)] = alt_counts.get(str(k), 0) + int(v)
        hosts["alternative_dump_host"] = _host_from_neutral(alt_counts)
        alt_rec = {"alt_cid": alt, "name": P.name(alt)}
    rows = {}
    for name, h in hosts.items():
        inc = INC.incremental(h["deck"], req_main, req_extra)
        rm = INC.add_remove_plan(h["deck"], req_main, req_extra)
        cov = PRB.prob_tactic(Counter(h["deck"]["main"]),
                              req_main, hand_req, req_extra,
                              Counter(h["deck"]["extra"]))
        rows[name] = {
            "incremental": inc, "remove_plan": rm,
            "start_probability": cov["probability"],
            "host_main_size": len(h["deck"]["main"]),
            "host_validation_ok": h["ok"],
        }
    return {
        "schema": "r255_exp_a5_v1",
        "tactic_cards": plan.get("cards"),
        "required_main": req_main, "required_extra": req_extra,
        "hand_req": hand_req, "alternative_dump": alt_rec,
        "hosts": rows,
    }
