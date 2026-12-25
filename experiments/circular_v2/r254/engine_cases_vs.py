"""VS reveal / firefighter attribute counterfactual engine scenarios."""
from . import verify_engine as VE
from .engine_cases_common import (FF, FIGHTER, FILL, MILL, LUOCHAN,
                                  JIAOLONG, LOVE, GHOST, GHOST_BASE, G,
                                  codes, ff_chain_opp, idle_labels_after, rec,
                                  reveal_e3_script, trace_chosen, trace_labels,
                                  vs_deck)


def case_vs_reveal_not_consumed_then_handtrap():
    oh, od = ff_chain_opp()
    script = reveal_e3_script() + [
        {"name": "SELECT_IDLECMD", "player": 0, "pass": True},
        {"name": "SELECT_IDLECMD", "player": 1, "prefix": "activate:c85087012"},
        {"name": "ANNOUNCE_NUMBER", "prefix": "number_option:"},
        {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c38339996"},
        {"name": "SELECT_CARD", "prefix": "select:c64612053"},
        {"name": "SELECT_PLACE", "prefix": "place:0/"},
        {"name": "SELECT_POSITION", "prefix": "position:1"},
    ]
    res = VE.run(vs_deck(), [FF, LOVE, FILL, FILL, FILL], opp_hand=oh,
                 opp_deck=od,
                 mzone=[{"code": LUOCHAN, "position": 1, "sequence": 0}],
                 opp_mzone=[{"code": MILL, "position": 1, "sequence": 0}],
                 script=script, max_prompts=28,
                 label="vs_reveal_then_handtrap")
    c = codes(res)
    z0 = res["zones"]["0"]
    checks = {
        "reveal_activated": LUOCHAN in c,
        "handtrap_still_usable_after_reveal": FF in c,
        "fighter_summoned": FIGHTER in z0["mzone"],
        "ff_in_grave": FF in z0["grave"],
    }
    return rec("vs_reveal_then_handtrap", res, checks)


def _attr_script(use_trap):
    s = [{"name": "SELECT_IDLECMD", "player": 0, "pass": True},
         {"name": "SELECT_IDLECMD", "player": 1, "prefix": "activate:c85087012"},
         {"name": "ANNOUNCE_NUMBER", "prefix": "number_option:"}]
    if use_trap:
        s += [{"name": "SELECT_CHAIN", "player": 0,
               "prefix": "chain:0:c38339996"},
              {"name": "SELECT_CARD", "prefix": "select:c64612053"},
              {"name": "SELECT_PLACE", "prefix": "place:0/"},
              {"name": "SELECT_POSITION", "prefix": "position:1"}]
    else:
        s += [{"name": "SELECT_CHAIN", "player": 0, "exact": "no_chain"}]
    return s


def _has_luochan_reveal(labels):
    return any(any(str(x).startswith("activate:c29302858") for x in ls)
               for ls in labels)


def case_vs_attribute_lost_after_handtrap():
    oh, od = ff_chain_opp()
    res = VE.run(vs_deck(), [FF, LOVE, FILL, FILL, FILL], opp_hand=oh,
                 opp_deck=od,
                 mzone=[{"code": LUOCHAN, "position": 1, "sequence": 0}],
                 opp_mzone=[{"code": MILL, "position": 1, "sequence": 0}],
                 script=_attr_script(True), max_prompts=45,
                 label="vs_attr_lost_after_handtrap")
    labels = idle_labels_after(res, "chain:0:c38339996")
    checks = {"our_turn2_idle_prompts": len(labels),
              "luochan_fire_reveal_offered": _has_luochan_reveal(labels),
              "ff_used": FF in codes(res)}
    return rec("vs_attr_lost_after_handtrap", res, checks)


def case_vs_reveal_available_baseline():
    oh, od = ff_chain_opp()
    res = VE.run(vs_deck(), [FF, LOVE, FILL, FILL, FILL], opp_hand=oh,
                 opp_deck=od,
                 mzone=[{"code": LUOCHAN, "position": 1, "sequence": 0}],
                 opp_mzone=[{"code": MILL, "position": 1, "sequence": 0}],
                 script=_attr_script(False), max_prompts=45,
                 label="vs_reveal_available_baseline")
    labels = idle_labels_after(res, "activate:c85087012")
    checks = {"our_turn2_idle_prompts": len(labels),
              "luochan_fire_reveal_offered": _has_luochan_reveal(labels),
              "ff_used": FF in codes(res)}
    return rec("vs_reveal_available_baseline", res, checks)


def case_vs_same_card_two_reveals():
    script = reveal_e3_script() + [
        {"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c9091064"},
        {"name": "SELECT_CARD", "prefix": "select:c38339996"},
    ]
    res = VE.run(vs_deck(), [FF, LOVE, FILL, FILL, FILL],
                 opp_hand=[FILL] * 5, opp_deck=[FILL] * 40,
                 mzone=[{"code": LUOCHAN, "position": 1, "sequence": 0},
                        {"code": JIAOLONG, "position": 1, "sequence": 1}],
                 script=script, max_prompts=20,
                 label="vs_same_card_two_reveals")
    c = codes(res)
    picks = [x for x in trace_chosen(res, "SELECT_CARD")
             if str(x).startswith("select:c38339996")]
    z0 = res["zones"]["0"]
    checks = {"luochan_reveal": LUOCHAN in c,
              "jiaolong_reveal": JIAOLONG in c,
              "same_card_picked_twice": len(picks) >= 2,
              "ff_still_in_hand": FF in z0["hand"],
              "hand_count": len(z0["hand"])}
    return rec("vs_same_card_two_reveals", res, checks)


def case_vs_multi_attr_reveal_e4():
    script = [
        {"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c29302858",
         "index": 1},
        {"name": "SELECT_UNSELECT_CARD", "prefix": "unselect_pick:c38339996"},
        {"name": "SELECT_UNSELECT_CARD", "prefix": "unselect_pick:c29280200"},
    ]
    res = VE.run(vs_deck(), [FF, LOVE, FILL, FILL, FILL],
                 opp_hand=[FILL] * 5, opp_deck=[FILL] * 40,
                 mzone=[{"code": LUOCHAN, "position": 1, "sequence": 0}],
                 opp_mzone=[{"code": FILL, "position": 1, "sequence": 4}],
                 script=script, max_prompts=16,
                 label="vs_multi_attr_reveal_e4")
    z0, z1 = res["zones"]["0"], res["zones"]["1"]
    checks = {"e4_activated": LUOCHAN in codes(res),
              "opp_monster_destroyed": FILL not in z1["mzone"]
              and FILL in z1["grave"],
              "hand_count_unchanged": len(z0["hand"]) == 5,
              "ff_still_in_hand": FF in z0["hand"],
              "love_still_in_hand": LOVE in z0["hand"]}
    return rec("vs_multi_attr_reveal_e4", res, checks)


def case_vs_swap_fire_handtrap():
    script = [
        {"name": "SELECT_IDLECMD", "player": 0,
         "exact": "activate:c29302858:4:0:d468845729"},
        {"name": "SELECT_CARD", "prefix": "select:c14558128"},
    ]
    res = VE.run(vs_deck(), [GHOST, LOVE, FILL, FILL, FILL],
                 opp_hand=[FILL] * 5, opp_deck=[FILL] * 40,
                 mzone=[{"code": LUOCHAN, "position": 1, "sequence": 0}],
                 script=script, max_prompts=12,
                 label="vs_swap_fire_handtrap_huiliu")
    z0 = res["zones"]["0"]
    picks = trace_chosen(res, "SELECT_CARD")
    checks = {"luochan_reveal_activated": LUOCHAN in codes(res),
              "huiliu_offered_as_fire": any(
                  str(x).startswith("select:c14558128") for x in picks),
              "huiliu_still_in_hand": GHOST in z0["hand"]
              or GHOST_BASE in z0["hand"]}
    return rec("vs_swap_fire_handtrap_huiliu", res, checks)


def case_vs_swap_earth_handtrap():
    script = [{"name": "SELECT_IDLECMD", "player": 0, "pass": True}]
    res = VE.run(vs_deck(), [G, LOVE, FILL, FILL, FILL],
                 opp_hand=[FILL] * 5, opp_deck=[FILL] * 40,
                 mzone=[{"code": LUOCHAN, "position": 1, "sequence": 0}],
                 script=script, max_prompts=8,
                 label="vs_swap_earth_handtrap_g")
    labels = trace_labels(res, "SELECT_IDLECMD", 0)
    checks = {"luochan_reveal_offered": _has_luochan_reveal(labels),
              "idle_prompt_seen": bool(labels)}
    return rec("vs_swap_earth_handtrap_g", res, checks)


VS_CASES = [
    case_vs_reveal_not_consumed_then_handtrap,
    case_vs_attribute_lost_after_handtrap,
    case_vs_reveal_available_baseline,
    case_vs_same_card_two_reveals,
    case_vs_multi_attr_reveal_e4,
    case_vs_swap_fire_handtrap,
    case_vs_swap_earth_handtrap,
]
