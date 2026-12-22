"""Real-engine interference outcomes and joint three-negate experiment."""
from .scripted import base_spec, run_scripted, choose_by_prefix
from .test_cards import (
    POT_OF_GREED, SOLEMN_JUDGMENT, HERO_BUBBLEMAN, ASH_BLOSSOM,
)
from ..card_data import FILLERS, DIA, DAL
from .interference_base import Script, run_target
from .interference_cases import (
    pot_number38, baronne_stratos, baronne_ash, raigeki_sangan, solemn_cyber,
)


def three_negates(negate_limit):
    spec = base_spec(
        szone=[{"code": SOLEMN_JUDGMENT, "position": 0x0A, "sequence": i}
               for i in range(3)],
        opp_hand=[POT_OF_GREED] * 3, opp_deck=FILLERS * 4, turn_limit=2)
    st = {"acted": False, "pots": 0, "neg": 0, "just_negated": False}

    def h(p, raw, s, i, snap, st):
        name, pl = p["name"], p.get("player")
        if name == "SELECT_IDLECMD" and pl == 1:
            for c in raw:
                if c["label"].startswith("activate:c55144522"):
                    st["acted"] = True
                    st["pots"] += 1
                    st["just_negated"] = False
                    return c
            if st["pots"] >= 3:
                st["done"] = True
            return choose_by_prefix(raw, ["to_ep"])
        if name == "SELECT_PLACE":
            return choose_by_prefix(raw, ["place:"])
        if name == "SELECT_CHAIN":
            if pl == 0 and st["neg"] < negate_limit and not st["just_negated"]:
                for c in raw:
                    if "c41420027" in c["label"]:
                        st["neg"] += 1
                        st["just_negated"] = True
                        return c
            return choose_by_prefix(raw, ["no_chain"])
        return choose_by_prefix(raw, ["to_ep", "no_chain", "place:", "select:", "position:1"])

    out = run_target(
        spec, Script(h, st), max_steps=60,
        stop_fn=lambda rec, s, snap: (
            rec.get("stable") and rec.get("prompt") == "SELECT_IDLECMD"
            and st.get("done") and rec.get("player") == 1))
    out["pots_activated"] = st["pots"]
    out["negates_used"] = st["neg"]
    return out


def diameter_negate(negate):
    spec = base_spec(
        hand=[POT_OF_GREED],
        mzone=[{"code": DIA, "position": 1, "sequence": 0},
               {"code": HERO_BUBBLEMAN, "position": 1, "sequence": 1}],
        extra=[DAL], opp_hand=[ASH_BLOSSOM], opp_deck=FILLERS * 2,
        deck=FILLERS * 3, turn_limit=1)
    def h(p, raw, s, i, snap, st):
        name, pl = p["name"], p.get("player")
        if name == "SELECT_IDLECMD" and pl == 0:
            for c in raw:
                if c["label"].startswith("spsummon:c85692042"):
                    return c
            for c in raw:
                if c["label"].startswith("activate:c55144522"):
                    st["acted"] = True
                    return c
            return choose_by_prefix(raw, ["to_ep"])
        if name == "SELECT_CHAIN":
            if pl == 1:
                for c in raw:
                    if "c14558127" in c["label"]:
                        return c
                return choose_by_prefix(raw, ["no_chain"])
            if pl == 0 and negate:
                for c in raw:
                    if "d287141585" in c["label"]:
                        return c
            return choose_by_prefix(raw, ["no_chain"])
        return choose_by_prefix(raw, ["select:c17946349", "select:", "place:0/4/",
                                      "place:", "position:1", "no:", "no_chain", "yes:"])
    return run_target(spec, Script(h))


def run_interference():
    cases = {}
    for neg in (False, True):
        key = "negate" if neg else "no_negate"
        cases[f"pot_vs_number38_{key}"] = pot_number38(neg)
        cases[f"baronne_vs_stratos_{key}"] = baronne_stratos(neg)
        cases[f"baronne_vs_ash_{key}"] = baronne_ash(neg)
        cases[f"solemn_warning_vs_cyber_{key}"] = solemn_cyber(neg)
        cases[f"diameter_granted_negate_{key}"] = diameter_negate(neg)
    cases["raigeki_vs_sangan_no_play"] = raigeki_sangan(False)
    cases["raigeki_vs_sangan_play"] = raigeki_sangan(True)
    cases["three_negates_joint"] = {str(k): three_negates(k) for k in range(4)}
    return {
        "cases": cases,
        "differences": {
            "pot_number38": cases["pot_vs_number38_negate"]["target_ca"]
            - cases["pot_vs_number38_no_negate"]["target_ca"],
            "baronne_stratos": cases["baronne_vs_stratos_negate"]["target_ca"]
            - cases["baronne_vs_stratos_no_negate"]["target_ca"],
            "baronne_ash": cases["baronne_vs_ash_negate"]["target_ca"]
            - cases["baronne_vs_ash_no_negate"]["target_ca"],
            "solemn_cyber": cases["solemn_warning_vs_cyber_negate"]["target_ca"]
            - cases["solemn_warning_vs_cyber_no_negate"]["target_ca"],
            "raigeki_sangan": cases["raigeki_vs_sangan_play"]["target_ca"]
            - cases["raigeki_vs_sangan_no_play"]["target_ca"],
            "diameter_granted_negate": cases["diameter_granted_negate_negate"]["target_ca"]
            - cases["diameter_granted_negate_no_negate"]["target_ca"],
        },
        "note": "Fixed opponent action sequences; no probabilities or weights.",
    }
