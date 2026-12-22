"""Individual real-engine interference A/B cases."""
from .scripted import base_spec, choose_by_prefix
from .test_cards import (
    POT_OF_GREED, STRATOS, HERO_BURSTINATRIX, ASH_BLOSSOM,
    BARONNE, SANGAN, RAIGEKI, CYBER_DRAGON, SOLEMN_WARNING, NUMBER_38,
)
from ..card_data import FILLERS
from .interference_base import Script, run_target


def pot_number38(negate):
    spec = base_spec(mzone=[{"code": NUMBER_38, "position": 1, "sequence": 0}],
                     opp_hand=[POT_OF_GREED], opp_deck=FILLERS * 3,
                     turn_limit=2)
    def h(p, raw, s, i, snap, st):
        name, pl = p["name"], p.get("player")
        if name == "SELECT_IDLECMD" and pl == 1:
            for c in raw:
                if c["label"].startswith("activate:c55144522"):
                    st["acted"] = True
                    return c
            return choose_by_prefix(raw, ["to_ep"])
        if name == "SELECT_PLACE":
            return choose_by_prefix(raw, ["place:"])
        if name == "SELECT_CHAIN":
            if pl == 0 and negate:
                for c in raw:
                    if "c63767246" in c["label"]:
                        return c
            return choose_by_prefix(raw, ["no_chain"])
        if name == "SELECT_CARD":
            return choose_by_prefix(raw, ["select:"])
        return choose_by_prefix(raw, ["to_ep", "no_chain", "place:", "select:", "position:1"])
    return run_target(spec, Script(h))


def baronne_stratos(negate):
    spec = base_spec(mzone=[{"code": BARONNE, "position": 1, "sequence": 0}],
                     opp_hand=[STRATOS], opp_deck=[HERO_BURSTINATRIX] + FILLERS * 3,
                     turn_limit=2)
    def h(p, raw, s, i, snap, st):
        name, pl = p["name"], p.get("player")
        if name == "SELECT_IDLECMD" and pl == 1:
            for c in raw:
                if c["label"].startswith("summon:c40044918"):
                    st["acted"] = True
                    return c
            return choose_by_prefix(raw, ["to_ep"])
        if name == "SELECT_CHAIN":
            if pl == 0 and negate:
                for c in raw:
                    if "c84815190" in c["label"]:
                        return c
            return choose_by_prefix(raw, ["no_chain"])
        if name == "SELECT_PLACE":
            return choose_by_prefix(raw, ["place:"])
        if name == "SELECT_CARD":
            return choose_by_prefix(raw, ["select:"])
        return choose_by_prefix(raw, ["to_ep", "no_chain", "yes:", "position:1"])
    return run_target(spec, Script(h))


def baronne_ash(negate):
    spec = base_spec(hand=[POT_OF_GREED],
                     mzone=[{"code": BARONNE, "position": 1, "sequence": 0}],
                     opp_hand=[ASH_BLOSSOM], opp_deck=FILLERS * 4, turn_limit=1)
    def h(p, raw, s, i, snap, st):
        name, pl = p["name"], p.get("player")
        if name == "SELECT_IDLECMD" and pl == 0:
            for c in raw:
                if c["label"].startswith("activate:c55144522"):
                    st["acted"] = True
                    return c
            return choose_by_prefix(raw, ["to_ep"])
        if name == "SELECT_PLACE":
            return choose_by_prefix(raw, ["place:"])
        if name == "SELECT_CHAIN":
            if pl == 1:
                for c in raw:
                    if "c14558127" in c["label"]:
                        return c
                return choose_by_prefix(raw, ["no_chain"])
            if pl == 0 and negate:
                for c in raw:
                    if "c84815190" in c["label"]:
                        return c
            return choose_by_prefix(raw, ["no_chain"])
        return choose_by_prefix(raw, ["to_ep", "no_chain", "place:", "select:", "position:1"])
    return run_target(spec, Script(h))


def raigeki_sangan(play):
    spec = base_spec(hand=[RAIGEKI],
                     opp_mzone=[{"code": SANGAN, "position": 1, "sequence": 0}],
                     opp_deck=[HERO_BURSTINATRIX] + FILLERS * 3, turn_limit=1)
    def h(p, raw, s, i, snap, st):
        name, pl = p["name"], p.get("player")
        if name == "SELECT_IDLECMD" and pl == 0:
            if play:
                for c in raw:
                    if c["label"].startswith("activate:c12580477"):
                        st["acted"] = True
                        return c
            st["acted"] = True
            return choose_by_prefix(raw, ["to_ep"])
        if name == "SELECT_PLACE":
            return choose_by_prefix(raw, ["place:"])
        if name == "SELECT_CHAIN":
            return choose_by_prefix(raw, ["no_chain"])
        if name == "SELECT_CARD":
            return choose_by_prefix(raw, ["select:"])
        return choose_by_prefix(raw, ["to_ep", "no_chain", "place:", "select:", "position:1"])
    return run_target(spec, Script(h))


def solemn_cyber(negate):
    spec = base_spec(
        mzone=[{"code": FILLERS[1], "position": 1, "sequence": 0}],
        szone=[{"code": SOLEMN_WARNING, "position": 0x0A, "sequence": 0}],
        opp_hand=[CYBER_DRAGON], opp_deck=FILLERS * 3, turn_limit=2)
    def h(p, raw, s, i, snap, st):
        name, pl = p["name"], p.get("player")
        if name == "SELECT_IDLECMD" and pl == 1:
            for c in raw:
                if c["label"].startswith("spsummon:c70095154"):
                    st["acted"] = True
                    return c
            return choose_by_prefix(raw, ["to_ep"])
        if name == "SELECT_CHAIN":
            if pl == 0 and negate:
                for c in raw:
                    if "c84749824" in c["label"]:
                        return c
            return choose_by_prefix(raw, ["no_chain"])
        if name == "SELECT_PLACE":
            return choose_by_prefix(raw, ["place:"])
        if name == "SELECT_POSITION":
            return choose_by_prefix(raw, ["position:1"])
        return choose_by_prefix(raw, ["to_ep", "no_chain", "place:", "select:", "position:1"])
    return run_target(spec, Script(h))
