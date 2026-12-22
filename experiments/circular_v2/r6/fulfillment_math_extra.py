"""Additional Mathmech fulfillment scenarios (Xyz flow, accel, counters)."""
import copy

from .continuation import Driver, make_controlled_spec
from .core import (MATH_CAND, R6_RESULTS, load_r6_deck, read_json)
from .fulfillment_common import (max_cards_picker, run_single, state_summary)


def _math_deck(root):
    return load_r6_deck(MATH_CAND, root)


def superfact_flow(root, corpus):
    deck = _math_deck(root)
    sp = make_controlled_spec(
        deck, [89631139] * 5,
        mzone=[{"code": 64211118, "position": 1, "sequence": 5}],
        szone=[{"code": 87804365, "position": 0x0A, "sequence": 0}],
        grave=[36521307, 27182739, 17946349],
        opp_hand=[55144522, 23434538, 23434538, 23434538, 55144522],
        opp_mzone=[{"code": 89631139, "position": 1, "sequence": 0}],
        opp_szone=[{"code": 10045474, "position": 0x0A, "sequence": 0}])
    drv = Driver(sp, root, corpus)
    rec = {"id": "math.superfact_laplacian_flow", "deck": MATH_CAND,
           "source": "controlled_reconstructed",
           "notes": "opponent Pot of Greed; chain 87804365; Xyz 88021907"}
    try:
        drv.end_to_opp_main()
        o = drv.opponent_activate(
            55144522, picker=max_cards_picker,
            our_codes=(87804365, 88021907, 17946349, 27182739, 36521307),
            our_prefixes=("chain", "activate"), max_steps=90)
        rec["summon_chain"] = {k: o.get(k) for k in
                               ("ok", "activations", "chain_negated",
                                "chain_disabled", "chain_offers",
                                "core_errors")}
        s1 = state_summary(o.get("snapshot"))
        rec["after_summon"] = s1
        rec["send_checks"] = {
            "opponent_hand_card_sent": len(s1["opp_hand"]) == 5,
            "opponent_monster_sent": len(s1["opp_field"]) == 0
            and 89631139 in s1["opp_grave"],
            "opponent_spell_trap_sent": len(s1["opp_szone"]) == 0
            and 10045474 in s1["opp_grave"],
            "xyz_88021907_on_our_field": any(
                e["code"] == 88021907 for e in s1["our_field"]),
        }
        g = drv.opponent_activate(23434538, our_codes=(88021907,),
                                  max_steps=60)
        rec["granted_negate"] = {
            k: g.get(k) for k in ("ok", "activations", "chain_negated",
                                  "chain_disabled", "chain_offers",
                                  "core_errors")}
        rec["granted_negate"]["state"] = state_summary(g.get("snapshot"))
        g2 = drv.opponent_activate(55144522, our_codes=(88021907,),
                                   max_steps=60)
        rec["second_use_same_turn"] = {
            k: g2.get(k) for k in ("ok", "activations", "chain_negated",
                                   "chain_disabled", "core_errors")}
        rec["checks"] = {
            "superfact_xyz_summoned_opponent_turn": (
                any(a["code"] == 87804365 for a in o.get("activations", ()))
                and any(a["code"] == 88021907 for a in o.get("activations", ()))),
            "granted_effect_negate_not_activation_negate": (
                g.get("chain_disabled", 0) >= 1
                and g.get("chain_negated", 0) == 0),
            "granted_once_per_turn_not_reoffered": not any(
                a["code"] == 88021907
                for a in g2.get("activations", ())),
            "xyz_kept": any(e["code"] == 88021907
                            for e in state_summary(g.get("snapshot"))["our_field"]),
        }
        return rec
    finally:
        drv.close()


def accel_link_13203964(root, corpus):
    deck = _math_deck(root)
    sp = make_controlled_spec(
        deck, [89631139] * 5,
        mzone=[{"code": 64211118, "position": 1, "sequence": 5}],
        grave=[74652966],
        opp_hand=[55144522, 89631139, 89631139, 89631139, 89631139],
        opp_mzone=[{"code": 89631139, "position": 1, "sequence": 0},
                   {"code": 89631139, "position": 1, "sequence": 1}])
    rec = run_single(
        "math.accel_link_13203964", MATH_CAND, sp, 55144522,
        (74652966, 13203964), root, corpus,
        source="controlled_reconstructed",
        notes="74652966 in GY; opponent Pot; Link Summon 13203964")
    st = rec.get("state") or {}
    rec["checks"] = {
        "74652966_activated_from_grave": any(
            a["code"] == 74652966 for a in rec.get("activations", ())),
        "13203964_link_summoned": any(
            a["code"] == 13203964 for a in rec.get("activations", ())),
        "our_field_has_13203964": any(
            e["code"] == 13203964 for e in st.get("our_field", ())),
        "opponent_monsters_destroyed": len(st.get("opp_field", ())) == 0,
        "74652966_banished_cost": 74652966 in st.get("our_removed", ()),
    }
    return rec


def darkfluid_counter_negate(root, corpus):
    ad = read_json(R6_RESULTS / "search_a" /
                   "math_cand_pair_36521307_64865.json")
    hit = None
    for t in ad["terminals"]:
        st = t.get("state") or {}
        if any(e["code"] == 68934651 for e in st.get("field_entries") or ()):
            hit = t
            break
    sp = copy.deepcopy(ad["spec"])
    sp["forbidden"] = set(sp.get("forbidden") or [])
    rec = run_single(
        "math.darkfluid_counter_negate", MATH_CAND, sp,
        23434538, (68934651,), root, corpus, replay=hit["prefix"],
        source="discovered_A_route:math_cand_pair_36521307_64865",
        notes="68934651 on field from A route; injected Maxx C; counter 0x52",
        query_counter=True, pre_inject=[(23434538, 1, 0x02, 0, 0x0A)])
    rec["checks"] = {
        "counter_before_positive": any(
            c["code"] == 68934651 and c["counter"] > 0
            for c in rec.get("counters_before", ())),
        "darkfluid_negated_activation": rec.get("chain_negated", 0) >= 1,
        "counter_decreased_after_use": (
            {c["code"]: c["counter"] for c in rec.get("counters_before", ())}.get(68934651, 0)
            > {c["code"]: c["counter"] for c in rec.get("counters_after", ())}.get(68934651, 0)),
    }
    return rec
