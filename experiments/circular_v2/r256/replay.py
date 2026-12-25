"""Replay a verified tactic on a concrete deck + natural hand (real engine)."""
from collections import Counter

from experiments.circular_v2.r252 import verify as V
from experiments.circular_v2.r253 import tactic as T
from experiments.circular_v2.r255 import compile_checks as CC
from experiments.circular_v2.r255 import compile_plan as CP
from experiments.circular_v2.r255 import engine_verify as EV

from . import eval_slots as ES, tactics as TA


def deck_dict(main_arr, extra_arr):
    return {"main": [int(x) for x in main_arr],
            "extra": [int(x) for x in extra_arr], "side": []}


def feasible_for_hand(tactic, deck_main_c, deck_extra_c, hand):
    hc = Counter(int(x) for x in hand)
    forced = {}
    ok = True
    for z in ("H", "D", "E"):
        for sl in tactic.get(z) or ():
            c = sl.get("source_cid")
            if c is None:
                c = sl.get("cid")
            if c is None:
                ok = False
                break
            forced[sl["slot"]] = int(c)
        if not ok:
            break
    if ok:
        need_h = Counter(forced[s["slot"]] for s in tactic["H"])
        rem = Counter(deck_main_c) - hc
        need_d = Counter(forced[s["slot"]] for s in tactic["D"])
        need_e = Counter(forced[s["slot"]] for s in tactic["E"])
        if all(hc[c] >= n for c, n in need_h.items()) and                 all(rem[c] >= n for c, n in need_d.items()) and                 all(deck_extra_c[c] >= n for c, n in need_e.items()):
            return forced
    mini = {"H": tactic["H"], "D": tactic["D"], "E": tactic["E"],
            "S": {}, "R": {}, "id": tactic["id"]}
    res = T.feasible(mini, deck_main_c, hc, extra=deck_extra_c)
    if res["status"] in (T.VIOLATED, T.UNKNOWN):
        return None
    return res["assignment"]


def _zones_brief(z):
    z0 = (z or {}).get("0") or {}
    return {k: list(z0.get(k) or ()) for k in
            ("hand", "mzone", "szone", "grave", "removed", "extra")}


def replay_tactic(tactic, deck, hand, assignment, max_prompts=120):
    plan = TA.bind(tactic, assignment)
    hand = [int(x) for x in hand]
    if tactic["source"] == "r253":
        goal = tactic.get("goal") or {}
        probe = bool(goal.get("granted_by") or goal.get("goal_level") == "G3")
        vr = V.verify_plan(deck, plan, hand=hand, field=[], grave=[],
                           material_card=goal.get("material_card"),
                           material_filter=goal.get("material_filter"),
                           probe=probe, max_prompts=max_prompts)
        g1 = bool(vr.get("g1_legal_xyz"))
        g2 = bool(vr.get("g2_material_condition"))
        g3 = bool(vr.get("g3_granted_negate"))
        survived = bool(vr.get("target_survived_probe"))
        need_g2 = goal.get("material_card") is not None
        ok = bool(vr.get("ok") and g1 and (g2 if need_g2 else True) and
                  (g3 and survived if probe else True))
        return {
            "ok": ok, "source": "r253", "tactic_id": tactic["id"],
            "steps": plan["steps"], "hand_sent": hand,
            "ok_engine": bool(vr.get("ok")),
            "g1_legal_xyz": g1, "g2_material_condition": g2,
            "g3_granted_negate": g3, "target_survived_probe": survived,
            "mismatch": vr.get("mismatch"),
            "core_errors": vr.get("core_errors"),
            "final_zones": _zones_brief(vr.get("final")),
            "trace": (vr.get("trace") or [])[-15:],
            "probe_events": (vr.get("probe_events") or [])[-6:],
        }
    pl = tactic["plan"]
    env = CP._opp_env(pl)
    checks = CC._checks(pl)
    res = EV.replay(deck, hand, plan["steps"],
                    opp_actions=env.get("opp_actions") or (),
                    opp_hand=env.get("opp_hand") or (),
                    opp_mzone=env.get("opp_mzone") or (),
                    opp_szone=env.get("opp_szone") or (),
                    opp_deck=env.get("opp_deck"), seed=7, label=tactic["id"],
                    max_prompts=max_prompts)
    ck = EV.check_outcome(res, checks) if res is not None else {}
    executed = bool(res and res.get("ok") and
                    res.get("unclosed_steps", 0) == 0 and
                    res.get("unclosed_opp", 0) == 0 and
                    not res.get("core_errors"))
    ok = bool(executed and checks and all(ck.values()))
    return {
        "ok": ok, "source": "r255", "tactic_id": tactic["id"],
        "steps": plan["steps"], "hand_sent": hand,
        "ok_engine": bool(res and res.get("ok")), "executed": executed,
        "checks": ck, "checks_all": ok,
        "mismatch": (res or {}).get("mismatch"),
        "error": (res or {}).get("error"),
        "core_errors": (res or {}).get("core_errors"),
        "final_zones": _zones_brief((res or {}).get("zones")),
        "events": ((res or {}).get("events") or [])[-12:],
        "trace": ((res or {}).get("trace") or [])[-15:],
    }


def ordered_hits(tactics, deck_main_c, deck_extra_c, hand):
    hits = []
    for t in tactics:
        if not t.get("engine_verified", True):
            continue
        if t.get("E") and T.assign_slots(t["E"], deck_extra_c)[0] is None:
            continue
        asg = feasible_for_hand(t, deck_main_c, deck_extra_c, hand)
        if asg is not None:
            hits.append((t, asg))
    hits.sort(key=lambda x: (len(x[0].get("H") or ()),
                             0 if x[0]["source"] == "r253" else 1,
                             x[0]["id"]))
    return hits
