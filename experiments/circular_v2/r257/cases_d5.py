"""Real-engine cases D5: handtraps in concrete scenarios (state changes)."""
from experiments.circular_v2.r257 import cases_common as C

BE = 89631139
VAN = 13090893


def _has(res, kind, code=None):
    for e in res.get("events") or ():
        if e.get("kind") == kind and (code is None or e.get("code") == code):
            return True
    return False


def _ash_checks(res, rec):
    neg = rec["negations"]
    return {"effect_negated": neg["effect_negated"],
            "not_activation_negated": not neg["activation_negated"],
            "chain_disabled_event": _has(res, "chain_disabled"),
            "search_blocked": 38339996 not in rec["final_state"]["zones"]["1"]["hand"],
            "opp_hand_4": len(rec["final_state"]["zones"]["1"]["hand"]) == 4,
            "ash_in_grave": 14558127 in rec["final_state"]["zones"]["0"]["grave"]}


def _g_checks(res, rec):
    draws = [e for e in res.get("events") or ()
             if e.get("kind") == "draw" and e.get("player") == 0]
    return {"g_activated": _has(res, "chain_activate", 23434538),
            "draw_by_player_0": len(draws) >= 1,
            "opp_spsummoned": any(e.get("kind") == "spsummoned"
                                  for e in res.get("events") or ()),
            "g_in_grave": 23434538 in rec["final_state"]["zones"]["0"]["grave"]}


def _skull_checks(res, rec):
    neg = rec["negations"]
    z1 = rec["final_state"]["zones"]["1"]
    return {"effect_negated": neg["effect_negated"],
            "chain_disabled_event": _has(res, "chain_disabled"),
            "gy_target_stays_grave": 14785765 in z1["grave"],
            "no_extra_spsummon": not any(e.get("kind") == "spsummoned"
                                         for e in res.get("events") or ()),
            "skull_in_grave": 67750322 in rec["final_state"]["zones"]["0"]["grave"]}


def _imperm_checks(res, rec):
    neg = rec["negations"]
    return {"effect_negated": neg["effect_negated"],
            "chain_disabled_event": _has(res, "chain_disabled"),
            "imperm_activated": _has(res, "chain_activate", 10045474),
            "target_stays_field": any(e["code"] == 85087012 for e in
                                      rec["final_state"]["zones"]["1"]["mzone"])}


def _nekroz_checks(res, rec):
    atk = [e["atk"] for e in (rec["final_state"]["atkdef"] or {}).get("0", [])
           if e.get("sequence") == 0]
    return {"atk_4300": atk == [4300],
            "hand_minus_1": rec["state_delta"]["zone_count_delta"]["0"].get("hand") == -1,
            "grave_plus_1": rec["state_delta"]["zone_count_delta"]["0"].get("grave") == 1}


def _akuryo_checks(res, rec):
    z0 = rec["final_state"]["zones"]["0"]
    z1 = rec["final_state"]["zones"]["1"]
    return {"fiend_spsummoned": _has(res, "spsummoned") and
            any(e["code"] == 28423537 for e in z0["mzone"]),
            "akuryo_in_grave": 87988305 in z0["grave"],
            "opp_spell_resolved": 38339996 in z1["hand"],
            "no_effect_negation_event": not rec["negations"]["effect_negated"]}


def run_all():
    out = {}
    deck_a = C.make_deck([14558127, 32807846, 38339996])
    _, out["ash"] = C.run_spec(
        "d5_ash_vs_reinforcement", "D5 灰流丽 vs opponent 增援",
        "discard from hand negates the effect activation of 增援",
        deck_a, [14558127] + [VAN] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "pass": True},
         {"name": "SELECT_IDLECMD", "player": 1, "prefix": "activate:c32807846"},
         {"name": "SELECT_PLACE", "player": 1, "prefix": "place:"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c14558127"}],
        _ash_checks, "prediction: chain_disabled, no Warrior added, 灰流丽 to GY",
        classification=["negation_event", "opponent_turn_interaction"],
        max_prompts=12, opp_hand=[32807846] + [BE] * 4,
        opp_deck=[38339996] + [BE] * 39, opp_szone=[])

    deck_g = C.make_deck([23434538, 36521307, 16360142, 17946349])
    _, out["g"] = C.run_spec(
        "d5_maxx_g_opponent_turn", "D5 增殖的G chained to 圆武",
        "activate G during opponent turn -> draw on their special summon",
        deck_g, [23434538] + [VAN] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "pass": True},
         {"name": "SELECT_IDLECMD", "player": 1, "prefix": "activate:c36521307"},
         {"name": "SELECT_CARD", "player": 1, "prefix": "select:c16360142"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c23434538"}],
        _g_checks, "prediction: G resolves, opponent 圆武 special summons, player 0 draws 1",
        classification=["negation_event", "resource_generation", "opponent_turn_interaction"],
        max_prompts=16, opp_hand=[36521307] + [BE] * 4,
        opp_deck=[16360142] + [BE] * 39)

    deck_s = C.make_deck([67750322, 14785765])
    _, out["skull"] = C.run_spec(
        "d5_skull_meister_gy_effect", "D5 骷髅大王 vs GY effect 14785765",
        "negate a GY-activated effect",
        deck_s, [67750322] + [VAN] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "pass": True},
         {"name": "SELECT_IDLECMD", "player": 1, "prefix": "activate:c14785765"},
         {"name": "SELECT_CARD", "player": 1, "prefix": "select:"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c67750322"}],
        _skull_checks, "prediction: chain_disabled, GY effect negated, no summon",
        classification=["negation_event", "opponent_turn_interaction"],
        max_prompts=14, opp_hand=[BE] * 5, opp_deck=[BE] * 40,
        opp_mzone=[{"code": BE, "position": 1, "sequence": 0}],
        opp_grave=[14785765])

    deck_i = C.make_deck([10045474, 85087012])
    _, out["imperm"] = C.run_spec(
        "d5_impermanence_vs_mill_card", "D5 无限泡影 vs 卡片炮击士",
        "chain to opponent ignition effect on their turn",
        deck_i, [10045474] + [VAN] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "pass": True},
         {"name": "SELECT_IDLECMD", "player": 1, "prefix": "activate:c85087012"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c10045474"},
         {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
         {"name": "SELECT_CARD", "player": 0, "prefix": "select:c85087012@p1"}],
        _imperm_checks, "prediction: chain_disabled; cost already paid before negation",
        classification=["negation_event", "opponent_turn_interaction"],
        max_prompts=16, opp_hand=[BE] * 5, opp_deck=[BE] * 40,
        opp_mzone=[{"code": 85087012, "position": 1, "sequence": 0}])

    deck_n = C.make_deck([88240999])
    _, out["nekroz"] = C.run_spec(
        "d5_nekroz_decisive_armor", "D5 决战兵器之影灵衣 ATK boost",
        "discard self from hand -> target gains +1000 ATK until end of turn",
        deck_n, [88240999] + [VAN] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c88240999:2:0:d1411855984"},
         {"name": "SELECT_CARD", "player": 0, "prefix": "select:"}],
        _nekroz_checks, "prediction: atk 3300->4300 same turn; hand-1 grave+1",
        classification=["state_delta_observed", "stat_change"],
        max_prompts=9, mzone=[{"code": 88240999, "position": 1, "sequence": 0}],
        opp_hand=[BE] * 5, opp_deck=[BE] * 40)

    deck_k = C.make_deck([87988305, 28423537, 32807846])
    _, out["akuryo"] = C.run_spec(
        "d5_akuryo_evil_spirit", "D5 怨念之邪恶灵 chains to opponent spell",
        "send self from hand + revive lvl8 Fiend from GY",
        deck_k, [87988305, 28423537] + [VAN] * 3,
        [{"name": "SELECT_IDLECMD", "player": 0, "pass": True},
         {"name": "SELECT_IDLECMD", "player": 1, "prefix": "activate:c32807846"},
         {"name": "SELECT_PLACE", "player": 1, "prefix": "place:"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c87988305"},
         {"name": "SELECT_CARD", "player": 0, "prefix": "select:c28423537"}],
        _akuryo_checks, "prediction: 28423537 revived (atk 3000); opponent 增援 still resolves",
        classification=["state_delta_observed", "opponent_turn_interaction"],
        max_prompts=22, grave=[28423537, 36458063],
        opp_hand=[32807846] + [BE] * 4, opp_deck=[38339996] + [BE] * 39,
        opp_grave=[])
    return {k: v["engine_verification"] for k, v in out.items()}
