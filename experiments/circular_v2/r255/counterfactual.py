"""Generic counterfactual checks for R25.5 verified tactics (T6)."""
from collections import Counter

from experiments.circular_v2.r251 import cards as C
from . import compile_plan as CP, deckbuild as DB, engine_verify as EV
from . import semantics as SM, support_index as SI


def _variant_deck(comp, remove_cids):
    rm = set(int(c) for c in remove_cids)
    main = Counter({int(k): int(v) for k, v in
                    (comp.get("required_main") or {}).items()})
    extra = Counter({int(k): int(v) for k, v in
                     (comp.get("required_extra") or {}).items()})
    for c in rm:
        main.pop(c, None)
        extra.pop(c, None)
    # drop hand requirements of removed cards (replaced by neutral filler)
    hand_req = [int(x) for x in (comp.get("hand_required") or ())
                if int(x) not in rm]
    try:
        deck, _ = DB.build_deck(main, extra)
        hand, _ = DB.deal_hand(deck, hand_req)
    except ValueError as exc:
        return None, None, str(exc)
    return deck, hand, None


def remove_card_test(comp, cid, engine_steps, checks, opp_env):
    deck, hand, err = _variant_deck(comp, [cid])
    if deck is None:
        return {"cid": int(cid), "removed": True, "counterfactual_fails": True,
                "reason": "variant_deck_error:" + err}
    env = opp_env or {}
    res = EV.replay(
        deck, hand, engine_steps,
        opp_actions=env.get("opp_actions") or (),
        opp_hand=env.get("opp_hand") or (),
        opp_mzone=env.get("opp_mzone") or (),
        opp_szone=env.get("opp_szone") or (),
        opp_deck=env.get("opp_deck"), seed=7,
        label="cf_remove_%s" % cid)
    ck = EV.check_outcome(res, checks)
    executed = bool(res.get("ok") and res.get("unclosed_steps", 0) == 0 and
                    res.get("unclosed_opp", 0) == 0 and
                    not res.get("core_errors"))
    passed = bool(executed and checks and all(ck.values()))
    return {
        "cid": int(cid), "removed": True,
        "counterfactual_fails": not passed,
        "variant_passed": passed,
        "executed": executed,
        "failure": None if passed else _reason(res, ck, checks),
        "mismatch": (res.get("mismatch") or {}).get("reason"),
        "checks": ck,
    }


def _reason(res, ck, checks):
    if not res.get("ok"):
        mm = (res.get("mismatch") or {}).get("reason")
        if mm:
            return "engine_" + str(mm)
    if res.get("unclosed_steps", 0) or res.get("unclosed_opp", 0):
        return "plan_steps_unfinished"
    failed = [k for k, v in ck.items() if not v]
    if failed:
        return "expected_payoff_missing:" + ",".join(failed[:4])
    if not checks:
        return "no_checks"
    return "unknown"


def remove_card_suite(verify_res, engine_steps=None, checks=None):
    comp = verify_res.get("compile") or {}
    eng = (verify_res.get("tactic") or {}).get("engine") or {}
    if not eng:
        return {"status": "not_attempted", "tests": []}
    steps = engine_steps or eng.get("engine_steps") or comp.get("engine_steps")
    ck = checks or comp.get("checks") or eng.get("checks") or []
    env = comp.get("opp_env") or {}
    plan = verify_res.get("plan") or {}
    cards = [int(c) for c in plan.get("cards") or ()]
    start = [int(x) for x in (plan.get("start") or ())]
    tests = []
    for cid in cards:
        if cid in start:
            continue
        tests.append(remove_card_test(comp, cid, steps, ck, env))
    failed_any = any(t.get("counterfactual_fails") for t in tests)
    return {
        "status": "tested", "tests": tests,
        "confirmed": bool(failed_any and tests),
        "components_removed_failing": [t["cid"] for t in tests
                                       if t.get("counterfactual_fails")],
        "components_removed_still_passing": [t["cid"] for t in tests
                                             if not t.get("counterfactual_fails")],
    }


def _move_filter_for(plan, target_cid, op):
    for s in plan.get("steps") or ():
        for o in plan.get("outcomes") or ():
            if o.get("card") != s.get("card") or o.get("eid") != s.get("effect"):
                continue
            for mv in o.get("moves") or ():
                if mv.get("op") == op and int(mv.get("target") or 0) == int(target_cid):
                    for a in SM.card_actions(s.get("card")):
                        if a["eid"] == s.get("effect"):
                            for m in a.get("moves") or ():
                                if m.get("op") == op:
                                    return m.get("filter") or {}
    return None


def substitution_candidates(plan, cid, limit=2):
    """Alternative card ids matching the semantic filter that selected cid."""
    for o in plan.get("outcomes") or ():
        for mv in o.get("moves") or ():
            if int(mv.get("target") or 0) != int(cid):
                continue
            flt = _move_filter_for(plan, cid, mv.get("op"))
            if not flt:
                return []
            ex = tuple([int(c) for c in (plan.get("cards") or ())])
            alts = SI.first_support(flt, exclude=ex, limit=limit, zone="DECK")
            return alts
    return []


def substitution_test(verify_res, cid, alt_cid):
    comp = verify_res.get("compile") or {}
    eng = (verify_res.get("tactic") or {}).get("engine") or {}
    plan = verify_res.get("plan") or {}
    steps = eng.get("engine_steps") or []
    ck = comp.get("checks") or []

    def swap(v):
        if isinstance(v, list):
            return [swap(x) for x in v]
        if isinstance(v, dict):
            return {k: swap(x) for k, x in v.items()}
        if isinstance(v, int) and v == int(cid):
            return int(alt_cid)
        return v

    swapped_steps = swap(steps)
    swapped_ck = swap(ck)
    comp2 = dict(comp)
    req_main = Counter({int(k): int(v) for k, v in
                        comp["required_main"].items()})
    req_main.pop(int(cid), None)
    req_main[int(alt_cid)] += 1
    req_extra = Counter({int(k): int(v) for k, v in
                         comp["required_extra"].items()})
    req_extra.pop(int(cid), None)
    comp2["required_main"] = {str(k): int(v) for k, v in req_main.items()}
    comp2["required_extra"] = {str(k): int(v) for k, v in req_extra.items()}
    hand_req = [int(alt_cid) if int(x) == int(cid) else int(x)
                for x in (comp.get("hand_required") or ())]
    comp2["hand_required"] = hand_req
    deck, hand, err = _variant_deck(comp2, [])
    if deck is None:
        return {"alt": int(alt_cid), "works": False, "reason": err}
    env = comp.get("opp_env") or {}
    res = EV.replay(
        deck, hand, swapped_steps,
        opp_actions=env.get("opp_actions") or (),
        opp_hand=env.get("opp_hand") or (),
        opp_mzone=env.get("opp_mzone") or (),
        opp_szone=env.get("opp_szone") or (),
        opp_deck=env.get("opp_deck"), seed=7,
        label="cf_sub_%s_%s" % (cid, alt_cid))
    out = EV.check_outcome(res, swapped_ck)
    executed = bool(res.get("ok") and res.get("unclosed_steps", 0) == 0 and
                    res.get("unclosed_opp", 0) == 0 and
                    not res.get("core_errors"))
    passed = bool(executed and swapped_ck and all(out.values()))
    return {"alt": int(alt_cid), "works": passed, "executed": executed,
            "mismatch": (res.get("mismatch") or {}).get("reason"),
            "checks": out}


def counterfactual_suite(verify_res):
    rem = remove_card_suite(verify_res)
    subs = []
    if rem.get("status") == "tested":
        plan = verify_res.get("plan") or {}
        for cid in plan.get("cards") or ():
            if int(cid) in [int(x) for x in plan.get("start") or ()]:
                continue
            alts = substitution_candidates(plan, cid, limit=1)
            for alt in alts:
                subs.append(substitution_test(verify_res, cid, alt))
    return {"removal": rem, "substitutions": subs,
            "confirmed": rem.get("confirmed"),
            "substitute_works": [s for s in subs if s.get("works")]}
