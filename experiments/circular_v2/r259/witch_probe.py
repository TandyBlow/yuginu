"""Targeted real-engine probes for 魔女的一击 trigger and opponent-negation lines."""
from experiments.circular_v2.r257 import cases_common as C
from . import paths as P

C.CASES = P.ENGINE / "cases"
P.ensure(C.CASES)

BE = 89631139
WITCH = 36458063
WARRIOR = 40044918


def _has(res, kind, code=None):
    for e in res.get("events") or ():
        if e.get("kind") == kind and (code is None or e.get("code") == code):
            return True
    return False


def _witch_chain(res):
    for t in res.get("trace") or ():
        if t.get("prompt") == "SELECT_CHAIN" and any(
                "c36458063" in str(x) for x in (t.get("labels") or ())):
            return True
    return False


def _checks(res, rec):
    fs = rec.get("final_state") or {}
    z = (fs.get("zones") or {}).get("1", {})
    return {
        "chain_negated_event": _has(res, "chain_negated"),
        "witch_offered": _witch_chain(res),
        "witch_activated": _has(res, "chain_activate", WITCH),
        "opp_hand_destroyed": len(z.get("hand") or []) == 0,
        "no_opp_hand_before": len(C.summarize(res.get("initial_state"))
                                  ["zones"]["1"]["hand"]) == 5,
    }


def probe_activation_negated():
    """Preloaded: Witch set, opponent 神之宣告 set; negate our 增援 activation."""
    res, rec = C.run_spec(
        "r259_witch_activation_negated",
        "R25.9 魔女的一击 after 神之宣告 negates 增援 activation",
        "preloaded set Witch + opp set 神之宣告; does Witch trigger and destroy "
        "opponent hand?",
        C.make_deck([32807846, 38339996, WITCH]), [32807846] + [BE] * 4,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c32807846"},
         {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
         {"name": "SELECT_CHAIN", "player": 1, "prefix": "chain:0:c41420027"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c36458063"}],
        _checks, "Witch triggers on activation negation",
        classification=["negation_event", "trigger_condition", "preloaded"],
        max_prompts=14,
        szone=[{"code": WITCH, "position": 8, "sequence": 0}],
        opp_szone=[{"code": 41420027, "position": 8, "sequence": 0}],
        opp_hand=[BE] * 5, opp_deck=[BE] * 40)
    return rec


def probe_doomcaliber_gift():
    """Doomcaliber already on our field; Shien's Spy gifts it, then we activate
    a monster effect so the opponent's mandatory Doomcaliber negates it."""
    res, rec = C.run_spec(
        "r259_witch_doomcaliber_gift",
        "R25.9 魔女的一击 via gifted 死灵骑士 mandatory negate",
        "preloaded Witch set + own 死灵骑士; 紫烟的间者 gifts it, then normal "
        "summon 召唤僧 so opponent Doomcaliber negates -> Witch destroys hand",
        C.make_deck([WITCH, 78700060, 7672244, 423585, 32807846, WARRIOR]),
        [7672244, 423585, 32807846] + [BE] * 2,
        [{"name": "SELECT_IDLECMD", "player": 0, "prefix": "activate:c7672244"},
         {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
         {"name": "SELECT_CARD", "player": 0, "prefix": "select:c78700060"},
         {"name": "SELECT_IDLECMD", "player": 0, "prefix": "summon:c423585"},
         {"name": "SELECT_PLACE", "player": 0, "prefix": "place:"},
         {"name": "SELECT_CHAIN", "player": 0, "prefix": "chain:0:c36458063"}],
        _checks, "gifted Doomcaliber negative effect feeds Witch",
        classification=["negative_effect_use", "trigger_condition",
                        "preloaded"],
        max_prompts=24,
        szone=[{"code": WITCH, "position": 8, "sequence": 0}],
        mzone=[{"code": 78700060, "position": 1, "sequence": 0}],
        opp_hand=[BE] * 5, opp_deck=[BE] * 40)
    return rec


def run_all():
    out = {"activation_negated": probe_activation_negated(),
           "doomcaliber_gift": probe_doomcaliber_gift()}
    return out
