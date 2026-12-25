"""Firefighter axis engine scenarios (real ocgcore)."""
from . import verify_engine as VE
from .engine_cases_common import (FF, FIGHTER, FILL, AIRMAN, MILL, REINFORCE,
                                  codes, draw_cards, ff_chain_hand,
                                  ff_chain_opp, ff_chain_script, rec,
                                  trace_labels, vs_deck)


def case_ff_chain_draw():
    oh, od = ff_chain_opp()
    res = VE.run(vs_deck(), ff_chain_hand(), opp_hand=oh, opp_deck=od,
                 opp_mzone=[{"code": MILL, "position": 1, "sequence": 0}],
                 script=ff_chain_script(), max_prompts=22,
                 label="ff_chain_summon_draw")
    c = codes(res)
    z0 = res["zones"]["0"]
    checks = {
        "ff_handtrap_chained": FF in c,
        "fighter_summoned_from_deck": FIGHTER in z0["mzone"],
        "ff_released_to_grave": FF in z0["grave"],
        "fighter_draw_trigger": FIGHTER in c,
        "draw_cards": draw_cards(res),
        "final_hand_count": len(z0["hand"]),
        "discard_in_grave": FILL in z0["grave"],
    }
    return rec("ff_chain_summon_draw", res, checks)


def case_ff_no_deck_target():
    oh, od = ff_chain_opp()
    res = VE.run(vs_deck(), [FF, FIGHTER, FILL, FILL, FILL], opp_hand=oh,
                 opp_deck=od,
                 opp_mzone=[{"code": MILL, "position": 1, "sequence": 0}],
                 script=ff_chain_script()[:3], max_prompts=12,
                 label="ff_no_deck_target")
    chains = trace_labels(res, "SELECT_CHAIN", 0)
    offered = any(any(str(x).startswith("chain:0:c38339996") for x in ls)
                  for ls in chains)
    z0 = res["zones"]["0"]
    checks = {
        "handtrap_offered": offered,
        "fighter_in_hand": FIGHTER in z0["hand"],
        "fighter_on_field": FIGHTER in z0["mzone"],
        "ff_still_in_hand": FF in z0["hand"],
    }
    return rec("ff_no_deck_target", res, checks)


def case_ff_normal_summon_trigger():
    script = [
        {"name": "SELECT_IDLECMD", "player": 0, "prefix": "summon:c38339996"},
        {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c64612053"},
        {"name": "SELECT_PLACE", "prefix": "place:0/"},
        {"name": "SELECT_POSITION", "prefix": "position:1"},
    ]
    res = VE.run(vs_deck(), [FF, FIGHTER, FILL, FILL, FILL],
                 opp_hand=[FILL] * 5, opp_deck=[FILL] * 40,
                 script=script, max_prompts=14,
                 label="ff_normal_summon_trigger")
    z0 = res["zones"]["0"]
    checks = {"normal_summon_ff": FF in z0["mzone"],
              "fighter_self_special_from_hand": FIGHTER in z0["mzone"],
              "fighter_triggered": FIGHTER in codes(res)}
    return rec("ff_normal_summon_trigger", res, checks)


def _f4_run(hand, mzone=(), grave=(), deck=None, label="f4"):
    from . import paths as P
    dk = deck if deck is not None else P.read_ydk(vs_deck())
    oh, od = ff_chain_opp()
    script = ff_chain_script()[:4] + [
        {"name": "SELECT_CARD", "prefix": "select:c64612053"},
        {"name": "SELECT_PLACE", "prefix": "place:0/"},
        {"name": "SELECT_POSITION", "prefix": "position:1"},
    ]
    res = VE.run(dk, hand, opp_hand=oh, opp_deck=od, mzone=list(mzone),
                 grave=list(grave),
                 opp_mzone=[{"code": MILL, "position": 1, "sequence": 0}],
                 script=script, max_prompts=20, label=label)
    offered = any(any(str(x).startswith("chain:0:c38339996") for x in ls)
                  for ls in trace_labels(res, "SELECT_CHAIN", 0))
    return res, offered


def case_ff_target_in_hand_only():
    res, offered = _f4_run([FF, FIGHTER, FILL, FILL, FILL],
                           label="ff_f4_target_in_hand")
    return rec("ff_f4_target_in_hand", res,
               {"handtrap_offered": offered,
                "fighter_in_hand": FIGHTER in res["zones"]["0"]["hand"]})


def case_ff_target_in_grave_only():
    res, offered = _f4_run([FF, FILL, FILL, FILL, FILL], grave=[FIGHTER],
                           label="ff_f4_target_in_grave")
    return rec("ff_f4_target_in_grave", res,
               {"handtrap_offered": offered,
                "fighter_in_grave": FIGHTER in res["zones"]["0"]["grave"]})


def case_ff_target_on_field_only():
    res, offered = _f4_run([FF, FILL, FILL, FILL, FILL],
                           mzone=[{"code": FIGHTER, "position": 1,
                                   "sequence": 0}],
                           label="ff_f4_target_on_field")
    return rec("ff_f4_target_on_field", res,
               {"handtrap_offered": offered,
                "fighter_on_field": FIGHTER in res["zones"]["0"]["mzone"]})


def case_ff_two_copies_one_in_hand():
    from . import paths as P
    dk = P.read_ydk(vs_deck())
    main = list(dk["main"])
    drop = next(x for x in main if x not in (FF, FIGHTER))
    main.remove(drop)
    main.append(FIGHTER)
    dk = {"main": main, "extra": dk["extra"], "side": dk["side"]}
    res, offered = _f4_run([FF, FIGHTER, FILL, FILL, FILL], deck=dk,
                           label="ff_f4_two_copies_one_in_hand")
    z0 = res["zones"]["0"]
    return rec("ff_f4_two_copies_one_in_hand", res,
               {"handtrap_offered": offered,
                "fighter_summoned": FIGHTER in z0["mzone"],
                "ff_released": FF in z0["grave"]})


FF_CASES = [case_ff_chain_draw, case_ff_no_deck_target,
            case_ff_normal_summon_trigger, case_ff_target_in_hand_only,
            case_ff_target_in_grave_only, case_ff_target_on_field_only,
            case_ff_two_copies_one_in_hand]
