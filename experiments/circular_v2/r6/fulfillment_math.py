"""Real-engine Mathmech endboard fulfillment scenarios."""
import copy

from .card_overlay import make_overlay_corpus
from .continuation import Driver, make_controlled_spec
from .core import (MATH_CAND, R6_RESULTS, load_r6_deck, read_json)
from .fulfillment_common import run_single, state_summary
from .fulfillment_math_extra import (accel_link_13203964, _math_deck,
                                     darkfluid_counter_negate, superfact_flow)


def b_route_spell_trap_negate(root, corpus):
    bd = read_json(R6_RESULTS / "search_b" / "math_dump_negate_dragon.json")
    t = bd["matched_terminals"][0]
    sp = copy.deepcopy(bd["spec"])
    sp["forbidden"] = set(sp.get("forbidden") or [])
    if 12580477 in sp["opp_deck"]:
        sp["opp_deck"].remove(12580477)
    sp["opp_hand"] = [12580477] + list(sp["opp_hand"][1:])
    rec = run_single(
        "math.spell_trap_negate_via_grave", MATH_CAND, sp, 12580477,
        (92422871,), root, corpus, replay=t["prefix"],
        source="discovered_B_route:math_dump_negate_dragon",
        notes="64211118 field + 92422871 grave from B route; opponent Raigeki")
    st = rec.get("state") or {}
    rec["checks"] = {
        "opponent_spell_activation_negated": rec.get("chain_negated", 0) >= 1,
        "chain_disabled_effect_negate": rec.get("chain_disabled", 0) >= 1,
        "our_field_kept": any(e["code"] == 64211118
                              for e in st.get("our_field", ())),
        "92422871_left_grave": 92422871 not in st.get("our_grave", ()),
        "92422871_banished": 92422871 in st.get("our_removed", ()),
    }
    return rec


def accord_three_color(root, corpus):
    deck = _math_deck(root)
    out = []
    base = [{"code": 39138610, "position": 1, "sequence": 2},
            {"code": 59859086, "position": 1, "sequence": 1}]
    cases = [
        ("monster", 23434538, "opponent Maxx C monster effect from hand"),
        ("spell", 12580477, "opponent Raigeki spell activation"),
        ("trap", 10045474, "opponent Impermanence trap activation from hand"),
    ]
    for kind, code, note in cases:
        sp = make_controlled_spec(
            deck, [89631139] * 5, mzone=base,
            opp_hand=[code, 89631139, 89631139, 89631139, 89631139])
        rec = run_single(
            f"math.accord_{kind}_negate", MATH_CAND, sp, code,
            (39138610,), root, corpus,
            source="controlled_reconstructed",
            notes="39138610 in linked zone with 59859086; " + note)
        st = rec.get("state") or {}
        rec["checks"] = {
            "opponent_activation_negated": rec.get("chain_negated", 0) >= 1,
            "released_link_in_linked_zone": 59859086 in st.get("our_grave", ()),
            "link_remains_on_field": any(e["code"] == 39138610
                                         for e in st.get("our_field", ())),
        }
        out.append(rec)
    sp = make_controlled_spec(
        deck, [89631139] * 5,
        mzone=[{"code": 39138610, "position": 1, "sequence": 2}],
        opp_hand=[12580477, 89631139, 89631139, 89631139, 89631139])
    rec = run_single(
        "math.accord_unlinked_no_cost", MATH_CAND, sp, 12580477,
        (39138610,), root, corpus, source="controlled_reconstructed",
        notes="39138610 without Link monster in linked zone")
    rec["checks"] = {
        "no_accord_activation": not any(
            a["code"] == 39138610 for a in rec.get("activations", ())),
        "opponent_spell_resolved": rec.get("chain_negated", 0) == 0,
    }
    out.append(rec)
    sp = make_controlled_spec(
        deck, [89631139] * 5,
        mzone=[{"code": 39138610, "position": 1, "sequence": 2},
               {"code": 59859086, "position": 1, "sequence": 1},
               {"code": 30342076, "position": 1, "sequence": 3}],
        opp_hand=[12580477, 12580477, 89631139, 89631139, 89631139])
    drv = Driver(sp, root, corpus)
    rec = {"id": "math.accord_once_per_turn", "deck": MATH_CAND,
           "source": "controlled_reconstructed",
           "notes": "two opponent spells; Accord SetCountLimit(1,id)"}
    try:
        rec["reached_opponent_main"] = drv.end_to_opp_main().get("ok")
        o1 = drv.opponent_activate(12580477, our_codes=(39138610,))
        o2 = drv.opponent_activate(12580477, our_codes=(39138610,))
        rec["first"] = {k: o1.get(k) for k in
                        ("ok", "activations", "chain_negated",
                         "chain_disabled", "chain_offers")}
        rec["second"] = {k: o2.get(k) for k in
                         ("ok", "activations", "chain_negated",
                          "chain_disabled", "chain_offers")}
        rec["checks"] = {
            "first_negated": o1.get("chain_negated", 0) >= 1,
            "second_accord_not_offered": not any(
                a["code"] == 39138610 for a in o2.get("activations", ())),
        }
        rec["state"] = state_summary(o2.get("snapshot"))
    finally:
        drv.close()
    out.append(rec)
    return out


def run_math_fulfillment(root=None, corpus=None):
    own = corpus is None
    if root is None:
        from .core import root_path
        root = root_path()
    if corpus is None:
        corpus = make_overlay_corpus(root=root)
    try:
        out = {
            "spell_trap_negate_via_grave": b_route_spell_trap_negate(root, corpus),
            "accord": accord_three_color(root, corpus),
            "superfact": superfact_flow(root, corpus),
            "accel_link_13203964": accel_link_13203964(root, corpus),
            "darkfluid_counter_negate": darkfluid_counter_negate(root, corpus),
        }
        return out
    finally:
        if own:
            corpus.close()


if __name__ == "__main__":
    import json
    r = run_math_fulfillment()
    print(json.dumps(r, ensure_ascii=False, indent=1, default=str)[:6000])
