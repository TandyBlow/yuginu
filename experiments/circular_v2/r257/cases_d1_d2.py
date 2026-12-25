"""Real-engine cases D1 (dead/starter hand) and D2 (Blue-Eyes battle)."""
from experiments.circular_v2.r257 import cases_common as C

BE = 89631139
VAN = 13090893


def d1_dead_checks(res, rec):
    k = C.kinds(C.labels0(res))
    return {"idle_exactly_5_sset": k.get("sset") == 5,
            "no_activate_or_summon": k.get("activate", 0) == 0 and
            k.get("summon", 0) == 0,
            "no_move_events": not any(e.get("kind") == "move"
                                      for e in res.get("events") or ())}


def d1_starter_checks(res, rec):
    k = C.kinds(C.labels0(res))
    return {"activate_5": k.get("activate") == 5,
            "summon_5": k.get("summon") == 5, "mset_5": k.get("mset") == 5}


def d1_maru_checks(res, rec):
    sd = rec["state_delta"]
    zd = sd["zone_count_delta"]["0"]
    cost = [t.get("labels") for t in res["trace"]
            if t.get("prompt") == "SELECT_CARD"][0]
    return {"cost_offers_3_mathmech": len(cost) == 3 and all(
                any(code in lab for lab in cost)
                for code in ("52354896", "17946349", "16360142")),
            "special_summoned": any(e.get("kind") == "spsummoned"
                                    for e in res.get("events") or ()),
            "hand_minus_1": zd.get("hand") == -1,
            "mzone_plus_1": zd.get("mzone") == 1,
            "grave_plus_1": zd.get("grave") == 1,
            "deck_minus_1": rec["initial_state"]["deck_counts"][0] -
            rec["final_state"]["deck_counts"][0] == 1}


def run_d1():
    deck = C.make_deck([14025912, 16360142, 17946349, 36521307, 52354896,
                        80965043])
    out = {}
    _, out["dead"] = C.run_spec(
        "d1_dead5", "D1 dead 5-card hand",
        "5 copies of a GY-revive spell with no 斩机 target: legal actions?",
        deck, [14025912] * 5, [{"name": "SELECT_IDLECMD", "player": 0, "pass": True}],
        d1_dead_checks, "prediction: hand size 5 != action capacity",
        classification=["legal_action_set"], max_prompts=3,
        opp_hand=[BE] * 5, opp_deck=[38339996] * 40)
    _, out["starter"] = C.run_spec(
        "d1_starter5", "D1 starter 5-card hand",
        "5 copies of 圆武: actions offered per copy?",
        deck, [36521307] * 5, [{"name": "SELECT_IDLECMD", "player": 0, "pass": True}],
        d1_starter_checks, "prediction: 5 activate + 5 summon + 5 mset",
        classification=["legal_action_set"], max_prompts=3,
        opp_hand=[BE] * 5, opp_deck=[38339996] * 40)
    deck3 = C.make_deck([36521307, 16360142, 17946349, 52354896, 88021907],
                        extra=[88021907])
    _, out["maru"] = C.run_spec(
        "d1_maru_activate", "D1 圆武 cost + special summon",
        "single-card activation: which state changes appear?",
        deck3, [36521307] + [VAN] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c36521307"},
         {"name": "SELECT_CARD", "player": 0, "prefix": "select:c16360142"}],
        d1_maru_checks, "prediction: deck-1 grave+1 mzone+1 hand-1 atk 1500",
        classification=["state_delta_observed", "resource_conversion"],
        max_prompts=10, opp_hand=[BE] * 5, opp_deck=[38339996] * 40)
    return {k: v["engine_verification"] for k, v in out.items()}


def run_d2():
    deck = C.make_deck([BE, VAN])
    hand = [VAN, VAN, BE, BE, BE]
    mz = [{"code": BE, "position": 1, "sequence": i} for i in range(3)]

    def hand_checks(res, rec):
        lab = C.labels0(res)
        return {"no_blue_eyes_action": not any(
                    "c89631139" in x and x.split(":")[0] in ("summon", "mset", "activate")
                    for x in lab),
                "vanilla_actions_offered": any(x.startswith("summon:c13090893")
                                               for x in lab)}

    def empty_checks(res, rec):
        return {"damage_9000": C.damage_total(res) == 9000,
                "win_player_0": 0 in C.win_players(res),
                "opp_lp_le_zero": rec["final_state"]["lp"][1] <= 0}

    def make_def_checks(lp):
        def f(res, rec):
            ev = res.get("events") or ()
            wins = C.win_players(res)
            return {
                "damage_6000": C.damage_total(res) == 6000,
                "defender_sent_grave": rec["final_state"]["zones"]["1"]["mzone"] == []
                and len(rec["final_state"]["zones"]["1"]["grave"]) == 1,
                "win_matches_lp": (0 in wins) == (lp <= 6000),
                "final_lp_matches": rec["final_state"]["lp"][1] == lp - 6000,
                "first_attack_no_damage": not any(
                    e.get("kind") == "damage" for e in ev[:8])}
        return f

    def grave_checks(res, rec):
        lab = C.labels0(res)
        return {"no_blue_eyes_action": not any("c89631139" in x for x in lab),
                "no_brief_events": not rec["events_brief"],
                "grave_has_3": len(rec["final_state"]["zones"]["0"]["grave"]) == 3}

    out = {}
    _, out["hand"] = C.run_spec(
        "d2_hand", "D2 3 Blue-Eyes in hand", "tributes missing: legal actions?",
        deck, hand, [{"name": "SELECT_IDLECMD", "player": 0, "pass": True}],
        hand_checks, "prediction: Blue-Eyes need tributes; no summon/set offered",
        classification=["legal_action_set", "zone_dependence"], max_prompts=3,
        opp_hand=[], opp_deck=[38339996] * 40)
    atk_script = [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "to_bp"},
                  {"name": "SELECT_BATTLECMD", "player": 0, "prefix": "attack:c89631139:0"},
                  {"name": "SELECT_BATTLECMD", "player": 0, "prefix": "attack:c89631139:1"},
                  {"name": "SELECT_BATTLECMD", "player": 0, "prefix": "attack:c89631139:2"}]
    _, out["empty"] = C.run_spec(
        "d2_field_empty_lp8000", "D2 3 Blue-Eyes field vs empty LP 8000",
        "direct attacks: ATK vs opponent LP",
        deck, hand, atk_script, empty_checks,
        "prediction: 3 direct = 9000 >= 8000 -> win; direct attacks only if field empty",
        classification=["combat_win_condition"], max_prompts=120, mzone=mz,
        opp_mzone=[], opp_lp=8000, opp_hand=[], opp_deck=[38339996] * 40)
    def_script = [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "to_bp"},
                  {"name": "SELECT_BATTLECMD", "player": 0, "prefix": "attack:c89631139:0"},
                  {"name": "SELECT_CARD", "player": 0, "prefix": "select:c89631139@p1"},
                  {"name": "SELECT_BATTLECMD", "player": 0, "prefix": "attack:c89631139:1"},
                  {"name": "SELECT_BATTLECMD", "player": 0, "prefix": "attack:c89631139:2"}]
    for lp in (8000, 5500):
        name = "d2_field_def_lp%d" % lp
        _, out["def%d" % lp] = C.run_spec(
            name, "D2 3 Blue-Eyes vs 3000 DEF monster, LP %d" % lp,
            "blocked direct attacks: reachable win / damage?",
            deck, hand, def_script, make_def_checks(lp),
            "prediction: destroy defender 0 damage, 2 direct = 6000; win iff LP<=6000",
            classification=["combat_win_condition", "blocker_effect"],
            max_prompts=150, mzone=mz,
            opp_mzone=[{"code": BE, "position": 4, "sequence": 0}], opp_lp=lp,
            opp_hand=[], opp_deck=[38339996] * 40)
    _, out["grave"] = C.run_spec(
        "d2_grave", "D2 3 Blue-Eyes in grave", "same 3 cards in grave: actions?",
        deck, hand, [{"name": "SELECT_IDLECMD", "player": 0, "pass": True}],
        grave_checks, "prediction: grave copies have no attack/summon action",
        classification=["legal_action_set", "zone_dependence"], max_prompts=3,
        grave=[BE, BE, BE], opp_hand=[], opp_deck=[38339996] * 40)
    return {k: v["engine_verification"] for k, v in out.items()}


def run_all():
    return {"d1": run_d1(), "d2": run_d2()}
