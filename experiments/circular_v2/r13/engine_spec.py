"""Build a native-engine spec from a finalized planner initial state."""
from ..r12.v2_filters import match_filter

FILL = 12580477  # generic filler card for stock decks/hands


def _pos(entry, loc):
    if entry.get("set"):
        return 0x0A
    if not entry.get("faceup", True):
        return 0x0A
    return 0x01 if loc == "mzone" else 0x04


def _zones(items, loc, generic_card):
    out = []
    for seq, x in enumerate(items or ()):
        cid = x.get("card")
        if x.get("generic") or isinstance(cid, str):
            if generic_card is None:
                raise ValueError("generic initial card needs harness card")
            cid = generic_card
        out.append({"code": int(cid), "position": _pos(x, loc),
                    "sequence": seq})
    return out


def spec_from_plan(plan, seed=7, generic_opp_monster=None,
                   generic_our_monster=None, opp_hand=None, extra=None):
    init = plan.get("initial") or {}
    hand = [int(c) for c in init.get("hand_ids") or ()]
    oh = (init.get("opp_hand_count") if opp_hand is None else opp_hand) or 0
    spec = {
        "name": "r13_%s_%s" % (plan.get("target_card"),
                               plan.get("target_effect")),
        "seed": seed, "self_player": 0, "lp": 8000, "opp_lp": 8000,
        "hand": hand, "deck": [FILL] * 35, "extra": [],
        "mzone": _zones(init.get("our_mzone"), "mzone",
                        generic_our_monster),
        "szone": _zones(init.get("our_szone"), "szone",
                        generic_our_monster),
        "fzone": _zones(init.get("our_fzone"), "fzone",
                        generic_our_monster),
        "grave": [],
        "opp_hand": [FILL] * oh, "opp_deck": [FILL] * 40,
        "opp_extra": [], "opp_grave": [],
        "opp_mzone": _zones(init.get("opp_mzone"), "mzone",
                            generic_opp_monster),
        "opp_szone": _zones(init.get("opp_szone"), "szone",
                            generic_opp_monster),
    }
    if extra:
        spec.update(extra)
    return spec


def meta_matches(cid, filt, meta=None):
    return match_filter(meta or {}, filt or {})
