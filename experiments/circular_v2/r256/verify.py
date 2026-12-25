"""Build witness decks and engine-verify R25.6 tactics."""
import time
from collections import Counter

from experiments.circular_v2.r252 import verify as V
from experiments.circular_v2.r253 import tactic as T
from experiments.circular_v2.r255 import compile_checks as CC
from experiments.circular_v2.r255 import compile_plan as CP
from experiments.circular_v2.r255 import deckbuild as DB
from experiments.circular_v2.r255 import engine_verify as EV


def build_witness_deck(tactic, fillers=None, max_copies=3, size=40,
                       extra_override=None):
    req = Counter({int(k): int(v) for k, v in
                   (tactic.get("required_main") or {}).items()})
    extra = Counter({int(k): int(v) for k, v in
                     (tactic.get("required_extra") or {}).items()})
    if extra_override is not None:
        extra = Counter(int(x) for x in extra_override)
    for cid, n in list(req.items()):
        if n > max_copies:
            return None, {"stage": "copy_limit", "cid": cid, "count": n}
    fl = list(fillers) if fillers is not None else list(DB.neutral_fillers())
    main = Counter(req)
    for f in fl:
        need = size - sum(main.values())
        if need <= 0:
            break
        if main.get(f, 0) >= max_copies:
            continue
        take = min(max_copies - main.get(f, 0), need)
        main[f] += take
    if sum(main.values()) < size:
        return None, {"stage": "filler_short", "size": sum(main.values())}
    try:
        deck, used = DB.build_deck(main, extra, size=size,
                                   max_copies=max_copies, fillers=False)
    except Exception as exc:
        return None, {"stage": "deck_build", "error": str(exc)}
    return deck, {"fillers": used}


def forced_assignment(tactic):
    out = {}
    for z in ("H", "D", "E"):
        for s in tactic.get(z) or ():
            c = s.get("source_cid")
            if c is None:
                c = s.get("cid")
            if c is None:
                return None
            out[s["slot"]] = int(c)
    return out


def witness_hand(tactic, deck, fillers=None):
    deck_c = Counter(int(c) for c in deck["main"])
    assign = forced_assignment(tactic)
    if assign is None:
        return None
    hand = [int(assign[s["slot"]]) for s in tactic["H"]]
    avail = Counter(deck_c)
    if any(avail.get(c, 0) <= 0 for c in hand):
        return None
    for c in hand:
        avail[c] -= 1
    fl = list(fillers) if fillers is not None else list(DB.neutral_fillers())
    for c in fl:
        if len(hand) >= 5:
            break
        while len(hand) < 5 and avail.get(int(c), 0) > 0:
            avail[int(c)] -= 1
            hand.append(int(c))
    for c in sorted(avail):
        while len(hand) < 5 and avail[c] > 0:
            avail[c] -= 1
            hand.append(c)
    return hand if len(hand) == 5 else None


def _verify_r253(tactic, deck, hand):
    goal = tactic.get("goal") or {}
    orig = tactic["orig"]
    deck_c = Counter(int(c) for c in deck["main"])
    extra_c = Counter(int(c) for c in deck["extra"])
    assign = forced_assignment(tactic)
    rem = Counter(deck_c)
    for c in hand:
        rem[c] -= 1
    for s in tactic["D"]:
        c = int(assign[s["slot"]])
        if rem.get(c, 0) <= 0:
            res = T.feasible(orig, deck_c, hand, extra=extra_c)
            if res["status"] in (T.VIOLATED, T.UNKNOWN):
                return {"ok": False, "level": "T3", "stage": "feasible",
                        "reasons": res["reasons"], "hand": hand}
            assign = res["assignment"]
            break
        rem[c] -= 1
    else:
        for s in tactic["E"]:
            if extra_c.get(int(assign[s["slot"]]), 0) <= 0:
                res = T.feasible(orig, deck_c, hand, extra=extra_c)
                if res["status"] in (T.VIOLATED, T.UNKNOWN):
                    return {"ok": False, "level": "T3",
                            "stage": "feasible", "reasons": res["reasons"],
                            "hand": hand}
                assign = res["assignment"]
                break
    plan = T.bind_plan(orig, assign)
    probe = bool(goal.get("granted_by") or goal.get("goal_level") == "G3")
    vr = V.verify_plan(deck, plan, hand=hand, field=[], grave=[],
                       material_card=goal.get("material_card"),
                       material_filter=goal.get("material_filter"),
                       probe=probe)
    g1 = bool(vr.get("g1_legal_xyz"))
    g2 = bool(vr.get("g2_material_condition"))
    g3 = bool(vr.get("g3_granted_negate"))
    survived = bool(vr.get("target_survived_probe"))
    need_g2 = goal.get("material_card") is not None
    ok = bool(vr.get("ok") and g1 and (g2 if need_g2 else True) and
              (g3 and survived if probe else True))
    eng = {
        "ok": bool(vr.get("ok")), "mismatch": vr.get("mismatch"),
        "g1_legal_xyz": g1, "g2_material_condition": g2,
        "g3_granted_negate": g3, "target_survived_probe": survived,
        "g3_grant_chain_link": vr.get("g3_grant_chain_link"),
        "core_errors": vr.get("core_errors"),
        "final": vr.get("final"), "hand_sent": vr.get("hand_sent"),
        "trace": (vr.get("trace") or [])[-12:],
        "probe_events": (vr.get("probe_events") or [])[-8:],
    }
    return {"ok": ok, "level": "T5" if ok else "T3",
            "status": "engine_verified" if ok else "engine_failed",
            "hand": hand, "plan": plan, "steps": plan["steps"],
            "engine": eng, "probe": probe}


def _verify_r255(tactic, deck, hand):
    plan = tactic["plan"]
    env = CP._opp_env(plan)
    if env.get("error"):
        return {"ok": False, "level": "T3", "stage": "external",
                "error": env["error"], "hand": hand}
    checks = CC._checks(plan)
    res = EV.replay(
        deck, hand, plan.get("steps") or (),
        opp_actions=env.get("opp_actions") or (),
        opp_hand=env.get("opp_hand") or (),
        opp_mzone=env.get("opp_mzone") or (),
        opp_szone=env.get("opp_szone") or (),
        opp_deck=env.get("opp_deck"), seed=7, label=tactic["id"])
    ck = EV.check_outcome(res, checks) if res is not None else {}
    executed = bool(res and res.get("ok") and
                    res.get("unclosed_steps", 0) == 0 and
                    res.get("unclosed_opp", 0) == 0 and
                    not res.get("core_errors"))
    passed = bool(executed and checks and all(ck.values()))
    eng = {
        "ok": bool(res and res.get("ok")),
        "executed": executed,
        "mismatch": (res or {}).get("mismatch"),
        "error": (res or {}).get("error"),
        "core_errors": (res or {}).get("core_errors"),
        "checks": ck, "checks_all": passed,
        "trace": ((res or {}).get("trace") or [])[-12:],
        "events": ((res or {}).get("events") or [])[-12:],
        "zones": (res or {}).get("zones"),
    }
    return {"ok": passed,
            "level": "T5" if passed else ("T4" if executed else "T3"),
            "status": "engine_verified" if passed else "engine_failed",
            "hand": hand, "plan": plan, "steps": plan.get("steps") or (),
            "engine": eng}


def verify_tactic(tactic, max_copies=3, time_limit_s=None):
    t0 = time.time()
    deck, info = build_witness_deck(tactic, max_copies=max_copies)
    if deck is None:
        return {"ok": False, "level": "T3", "stage": "compile",
                "compile": info, "elapsed_s": round(time.time() - t0, 3)}
    hand = witness_hand(tactic, deck)
    if hand is None:
        return {"ok": False, "level": "T3", "stage": "witness_hand",
                "hand": None, "elapsed_s": round(time.time() - t0, 3)}
    if tactic["source"] == "r253":
        out = _verify_r253(tactic, deck, hand)
    else:
        out = _verify_r255(tactic, deck, hand)
    out["deck"] = deck
    out["required_main"] = dict(tactic.get("required_main") or {})
    out["required_extra"] = dict(tactic.get("required_extra") or {})
    out["elapsed_s"] = round(time.time() - t0, 3)
    return out
