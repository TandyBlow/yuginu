"""D6 extra: cards found by scanner that create or cancel 魔女 trigger windows."""
from experiments.circular_v2.r257 import cases_common as C
from experiments.circular_v2.r257 import cases_d6 as D6

BE = 89631139
WITCH = 36458063


def _c_strike(res, rec):
    neg = rec["negations"]
    return {"activation_negated": neg["activation_negated"],
            "effect_negated": not neg["effect_negated"],
            "chain_negated_event": D6._has(res, "chain_negated"),
            "witch_offered_and_activated": D6._witch_offered(res) and
            D6._has(res, "chain_activate", WITCH),
            "opp_lp_6500": rec["final_state"]["lp"][1] == 6500,
            "opp_hand_destroyed": len(rec["final_state"]["zones"]["1"]["hand"]) == 0,
            "maru_in_grave": 36521307 in rec["final_state"]["zones"]["0"]["grave"],
            "strike_in_grave": 40605147 in rec["final_state"]["zones"]["1"]["grave"]}


def _c_reboot(res, rec):
    ev = res.get("events") or ()
    idx = next((i for i, e in enumerate(ev) if e.get("kind") == "chain_activate"
                and e.get("code") == WITCH), None)
    neg_after = any(e.get("kind") == "chain_negated"
                    for e in ev[idx + 1:]) if idx is not None else False
    return {"witch_activated": D6._has(res, "chain_activate", WITCH),
            "reboot_activated": D6._has(res, "chain_activate", 23002292),
            "witch_activation_negated": neg_after,
            "hand_not_destroyed": len(rec["final_state"]["zones"]["0"]["hand"]) == 4,
            "opp_lp_2000": rec["final_state"]["lp"][1] == 2000,
            "reboot_in_opp_grave": 23002292 in rec["final_state"]["zones"]["1"]["grave"]}


def run_all():
    out = {}
    _, out["strike"] = C.run_spec(
        "d6_solemn_strike_triggers_witch", "D6 神之通告 negates activation -> 魔女",
        "another activation-negating card (found by scan) triggers 魔女",
        C.make_deck([36521307, 16360142, 38339996]), [36521307] + [BE] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c36521307"},
         {"name": "SELECT_CARD", "player": 0, "prefix": "select:"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c40605147"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c36458063"}],
        _c_strike, "prediction: chain_negated; 圆武 destroyed; 魔女 triggers",
        classification=["negation_event", "related_card_engine_check"],
        max_prompts=16, szone=[{"code": WITCH, "position": 8, "sequence": 0}],
        opp_szone=[{"code": 40605147, "position": 8, "sequence": 0}],
        opp_hand=[BE] * 5, opp_deck=[BE] * 40)
    _, out["reboot"] = C.run_spec(
        "d6_red_reboot_negates_witch", "D6 红色重启 negates 魔女 activation",
        "another card can negate 魔女's own activation and stop its effect",
        C.make_deck([32807846, 38339996, 36458063]), [32807846] + [BE] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c32807846"},
         {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c41420027"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c36458063"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c23002292"}],
        _c_reboot, "prediction: chain_negated on 魔女; opponent hand survives",
        classification=["negation_event", "related_card_engine_check"],
        max_prompts=18, szone=[{"code": WITCH, "position": 8, "sequence": 0}],
        opp_szone=[{"code": 41420027, "position": 8, "sequence": 0}],
        opp_hand=[23002292] + [BE] * 4, opp_deck=[BE] * 40)
    return {k: v["engine_verification"] for k, v in out.items()}
