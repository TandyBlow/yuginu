"""Real-engine cases D6: 魔女的一击 trigger conditions over negation kinds."""
from experiments.circular_v2.r257 import cases_common as C

BE = 89631139
WITCH = 36458063


def _has(res, kind, code=None):
    for e in res.get("events") or ():
        if e.get("kind") == kind and (code is None or e.get("code") == code):
            return True
    return False


def _witch_offered(res):
    for t in res.get("trace") or ():
        if t.get("prompt") == "SELECT_CHAIN" and any(
                "c36458063" in str(lab) for lab in (t.get("labels") or ())):
            return True
    return False


def _common_checks(res, rec, neg_kind, offered):
    neg = rec["negations"]
    return {
        "summon_negated": neg["summon_negated"] == (neg_kind == "summon"),
        "activation_negated": neg["activation_negated"] == (neg_kind in ("activation",)),
        "effect_negated": neg["effect_negated"] == (neg_kind == "effect"),
        "chain_negated_event": _has(res, "chain_negated") if neg_kind == "activation"
        else not _has(res, "chain_negated"),
        "chain_disabled_event": _has(res, "chain_disabled") if neg_kind == "effect"
        else not _has(res, "chain_disabled"),
        "witch_offered": _witch_offered(res) == offered,
        "witch_activated": _has(res, "chain_activate", WITCH) == offered,
    }


def _c_summon(res, rec):
    ch = _common_checks(res, rec, "summon", True)
    ch.update({"opp_lp_4000": rec["final_state"]["lp"][1] == 4000,
               "opp_hand_destroyed": len(rec["final_state"]["zones"]["1"]["hand"]) == 0,
               "monster_sent_grave": 38339996 in rec["final_state"]["zones"]["0"]["grave"]})
    return ch


def _c_spell_act(res, rec):
    ch = _common_checks(res, rec, "activation", True)
    ch.update({"opp_lp_4000": rec["final_state"]["lp"][1] == 4000,
               "opp_hand_destroyed": len(rec["final_state"]["zones"]["1"]["hand"]) == 0,
               "spell_in_grave": 32807846 in rec["final_state"]["zones"]["0"]["grave"]})
    return ch


def _c_tenfa(res, rec):
    ch = _common_checks(res, rec, "activation", True)
    ch.update({"opp_hand_destroyed": len(rec["final_state"]["zones"]["1"]["hand"]) == 0,
               "maru_in_grave": 36521307 in rec["final_state"]["zones"]["0"]["grave"],
               "tenfa_sent_grave": 49010598 in rec["final_state"]["zones"]["1"]["grave"]})
    return ch


def _c_effect(res, rec):
    ch = _common_checks(res, rec, "effect", False)
    ch.update({"no_witch_label_anywhere": not any(
                   "c36458063" in " ".join(t.get("labels") or [])
                   for t in res.get("trace") or ()),
               "unused_witch_script": any("c36458063" in str(x)
                                          for x in res.get("unused_script") or ()),
               "spell_in_grave": 32807846 in rec["final_state"]["zones"]["0"]["grave"]})
    return ch


def _c_yashiki(res, rec):
    ch = _common_checks(res, rec, "activation", True)
    ch.update({"opp_hand_destroyed": len(rec["final_state"]["zones"]["1"]["hand"]) == 0,
               "spell_in_grave": 14025912 in rec["final_state"]["zones"]["0"]["grave"],
               "no_spsummon": not any(e.get("kind") == "spsummoned"
                                      for e in res.get("events") or ()),
               "yashiki_in_opp_grave": 73642296 in rec["final_state"]["zones"]["1"]["grave"]})
    return ch


def run_all():
    out = {}
    _, out["summon"] = C.run_spec(
        "d6_summon_negated", "D6 魔女的一击 after summon negation (神之宣告)",
        "summon negated by 神之宣告; is 魔女 offered and what does it destroy?",
        C.make_deck([38339996, 36458063]), [38339996] + [BE] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "summon:c38339996"},
         {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c41420027"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c36458063"}],
        _c_summon, "prediction: no chain_negated event; summoning without summoned; "
        "witch triggers on summon negation",
        classification=["negation_event", "trigger_condition"],
        max_prompts=16, szone=[{"code": WITCH, "position": 8, "sequence": 0}],
        opp_szone=[{"code": 41420027, "position": 8, "sequence": 0}],
        opp_hand=[BE] * 5, opp_deck=[BE] * 40)
    _, out["spell_act"] = C.run_spec(
        "d6_activation_negated_spell", "D6 魔女的一击 after spell activation negation",
        "神之宣告 negates the activation of our spell 增援",
        C.make_deck([32807846, 38339996, 36458063]), [32807846] + [BE] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c32807846"},
         {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c41420027"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c36458063"}],
        _c_spell_act, "prediction: chain_negated event; witch triggers",
        classification=["negation_event", "trigger_condition"],
        max_prompts=14, szone=[{"code": WITCH, "position": 8, "sequence": 0}],
        opp_szone=[{"code": 41420027, "position": 8, "sequence": 0}],
        opp_hand=[BE] * 5, opp_deck=[BE] * 40)
    _, out["tenfa"] = C.run_spec(
        "d6_activation_negated_monster", "D6 魔女的一击 after 天罚 negates 圆武 effect",
        "天罚 negates activation of a hand-activated monster effect",
        C.make_deck([36521307, 16360142, 36458063]), [36521307] + [BE] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c36521307"},
         {"name": "SELECT_CARD", "player": 0, "prefix": "select:"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c49010598"},
         {"name": "SELECT_CARD", "player": 1, "prefix": "select:"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c36458063"}],
        _c_tenfa, "prediction: chain_negated; 圆武 sent to grave; witch triggers",
        classification=["negation_event", "trigger_condition"],
        max_prompts=14, szone=[{"code": WITCH, "position": 8, "sequence": 0}],
        opp_szone=[{"code": 49010598, "position": 8, "sequence": 0}],
        opp_hand=[BE] * 5, opp_deck=[BE] * 40)
    _, out["effect"] = C.run_spec(
        "d6_effect_negated_no_witch", "D6 魔女的一击 not offered after effect negation",
        "灰流丽 negates only the effect, not the activation",
        C.make_deck([32807846, 38339996, 36458063]), [32807846] + [BE] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c32807846"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c14558127"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c36458063"}],
        _c_effect, "prediction: chain_disabled only; witch never offered",
        classification=["negation_event", "trigger_condition", "negative_case"],
        max_prompts=12, szone=[{"code": WITCH, "position": 8, "sequence": 0}],
        opp_hand=[14558127] + [BE] * 4, opp_deck=[BE] * 40)
    _, out["yashiki"] = C.run_spec(
        "d6_yashiki_activation_negated", "D6 魔女的一击 after 屋敷童 negates 方程式",
        "屋敷童 negates the activation of a GY-special-summon spell",
        C.make_deck([14025912, 36458063, 73642296]), [14025912] + [BE] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c14025912"},
         {"name": "SELECT_CARD", "player": 0, "prefix": "select:c16360142"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c73642296"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c36458063"}],
        _c_yashiki, "prediction: chain_negated; 方程式 to grave without summon; witch triggers",
        classification=["negation_event", "trigger_condition"],
        max_prompts=14, szone=[{"code": WITCH, "position": 8, "sequence": 0}],
        grave=[16360142], opp_hand=[73642296] + [BE] * 4, opp_deck=[BE] * 40)
    return {k: v["engine_verification"] for k, v in out.items()}
