"""Engine-validated checks of visible card-advantage accounting."""
from .scripted import base_spec, run_scripted, choose_by_prefix
from .test_cards import (
    POT_OF_GREED, HARPIES_FEATHER_DUSTER, CYBER_DRAGON,
    EMERGENCY_TELEPORT, LOW_PSYCHIC, STRATOS, HERO_BURSTINATRIX,
    HERO_BUBBLEMAN, CALL_OF_THE_HAUNTED, MIND_CONTROL, SCAPEGOAT,
    DAL, MST, SANGAN,
)
from ..card_data import FILLERS, LAP


def _chooser(prefs):
    return lambda p, raw, s, i, snap: choose_by_prefix(raw, prefs)


def _pick_after(steps, start, prompt="SELECT_IDLECMD"):
    for s in steps[start:]:
        if s.get("stable") and s.get("prompt") == prompt:
            return s
    return None


def _case(name, spec, prefs, target_after, max_steps=40):
    res = run_scripted(spec, _chooser(prefs), mode="lua", max_steps=max_steps)
    target = _pick_after(res["steps"], target_after)
    return {
        "name": name, "initial_ca": res["initial_ca"],
        "final_ca": res["final_ca"], "final_delta": res["delta"],
        "target": target, "steps": res["steps"],
    }


def run_accounting():
    out = {}
    out["pot_of_greed"] = _case(
        "pot_of_greed",
        base_spec(hand=[POT_OF_GREED], turn_limit=1),
        ["activate:c55144522"], 1)
    out["harpies_destroy_two"] = _case(
        "harpies_destroy_two",
        base_spec(hand=[HARPIES_FEATHER_DUSTER], turn_limit=1,
                  opp_szone=[{"code": MST, "position": 0x0A, "sequence": 0},
                             {"code": MST, "position": 0x0A, "sequence": 1}]),
        ["activate:c18144506"], 3)
    out["cyber_dragon_from_hand"] = _case(
        "cyber_dragon_from_hand",
        base_spec(hand=[CYBER_DRAGON], turn_limit=1,
                  opp_mzone=[{"code": FILLERS[1], "position": 1, "sequence": 0}]),
        ["spsummon:c70095154"], 1)
    out["call_of_the_haunted_from_grave"] = _case(
        "call_of_the_haunted_from_grave",
        base_spec(grave=[HERO_BURSTINATRIX], turn_limit=1,
                  szone=[{"code": CALL_OF_THE_HAUNTED, "position": 0x0A, "sequence": 0}]),
        ["activate:c97077563"], 3)
    out["stratos_search"] = _case(
        "stratos_search",
        base_spec(hand=[STRATOS], deck=[HERO_BURSTINATRIX] + FILLERS * 3, turn_limit=1),
        ["summon:c40044918", "yes:c40044918", "option:", "select:c98266377"], 1)
    out["emergency_teleport"] = _case(
        "emergency_teleport",
        base_spec(hand=[EMERGENCY_TELEPORT],
                  deck=[LOW_PSYCHIC] + FILLERS * 3, turn_limit=2),
        ["activate:c67723438", "select:c3233859"], 3)
    out["xyz_two_to_one"] = _case(
        "xyz_two_to_one",
        base_spec(extra=[DAL], turn_limit=1,
                  mzone=[{"code": HERO_BURSTINATRIX, "position": 1, "sequence": 0},
                         {"code": HERO_BUBBLEMAN, "position": 1, "sequence": 1}]),
        ["spsummon:c85692042", "select:", "place:0/4/", "position:1"], 1)
    out["xyz_three_to_one"] = _case(
        "xyz_three_to_one",
        base_spec(extra=[LAP], turn_limit=1,
                  mzone=[{"code": HERO_BURSTINATRIX, "position": 1, "sequence": i}
                         for i in range(3)]),
        ["spsummon:c88021907", "select:", "place:0/4/", "position:1"], 1)
    out["tour_guide_deck_ss"] = _case(
        "tour_guide_deck_ss",
        base_spec(hand=[10802915], deck=[SANGAN] + FILLERS * 3, turn_limit=1),
        ["summon:c10802915", "yes:c10802915", "select:c26202165",
         "place:0/4/", "position:1"], 3)
    out["card_trooper_mill"] = _case(
        "card_trooper_mill",
        base_spec(mzone=[{"code": 85087012, "position": 1, "sequence": 0}],
                  deck=FILLERS * 3, turn_limit=1),
        ["activate:c85087012", "number_option:0:3"], 1)
    out["scapegoat_tokens"] = _case(
        "scapegoat_tokens",
        base_spec(hand=[SCAPEGOAT], turn_limit=1),
        ["activate:c73915051"], 3)
    out["mind_control_steal"] = _case(
        "mind_control_steal",
        base_spec(hand=[MIND_CONTROL], turn_limit=2,
                  opp_mzone=[{"code": FILLERS[1], "position": 1, "sequence": 0}]),
        ["activate:c37520316", "select:c4035199"], 3)
    return out
