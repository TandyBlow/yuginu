"""Real-engine Elfnote base endboard and negate fulfillment."""
from .card_overlay import make_overlay_corpus
from .continuation import Driver, make_controlled_spec
from .core import ELF_CAND, load_r6_deck, root_path
from .fulfillment_common import state_summary, yes_picker
from .fulfillment_elf_trap import rhapsodia_trap


def _elf(root):
    return load_r6_deck(ELF_CAND, root)


def _simple(root, corpus, name, field_code, opp_code, notes, picker=None):
    elf = _elf(root)
    sp = make_controlled_spec(
        elf, [89631139] * 5,
        mzone=[{"code": field_code, "position": 1, "sequence": 2}],
        opp_hand=[opp_code, 89631139, 89631139, 89631139, 89631139])
    from .fulfillment_common import run_single
    return run_single(name, ELF_CAND, sp, opp_code, (field_code,), root, corpus,
                      picker=picker, source="controlled_reconstructed",
                      notes=notes)


def baronne(root, corpus):
    elf = _elf(root)
    sp = make_controlled_spec(
        elf, [89631139] * 5,
        mzone=[{"code": 84815190, "position": 1, "sequence": 2}],
        opp_hand=[12580477, 12580477, 89631139, 89631139, 89631139])
    drv = Driver(sp, root, corpus)
    rec = {"id": "elf.baronne_spell_negate_once",
           "source": "controlled_reconstructed",
           "notes": "two Raigeki copies in opponent hand; Baronne once per duel while face-up"}
    try:
        drv.end_to_opp_main()
        o1 = drv.opponent_activate(12580477, our_codes=(84815190,))
        s1 = state_summary(o1.get("snapshot"))
        o2 = drv.opponent_activate(12580477, our_codes=(84815190,))
        rec["first"] = {k: o1.get(k) for k in
                        ("ok", "activations", "chain_negated", "chain_offers")}
        rec["second"] = {k: o2.get(k) for k in
                         ("ok", "activations", "chain_negated", "chain_offers")}
        rec["state_after_first"] = s1
        rec["state"] = state_summary(o2.get("snapshot"))
        rec["checks"] = {
            "first_spell_negated": o1.get("chain_negated", 0) >= 1,
            "baronne_remains_after_first": any(
                e["code"] == 84815190 for e in s1["our_field"]),
            "baronne_not_reoffered_same_faceup": not any(
                a["code"] == 84815190 for a in o2.get("activations", ())),
        }
        return rec
    finally:
        drv.close()


def crystal_wing(root, corpus):
    out = []
    rec_m = _simple(root, corpus, "elf.crystal_wing_monster_negate",
                    50954680, 23434538, "opponent Maxx C monster effect")
    rec_m["checks"] = {
        "monster_activation_negated": rec_m.get("chain_negated", 0) >= 1,
        "crystal_wing_remains": any(
            e["code"] == 50954680 for e in rec_m["state"]["our_field"]),
    }
    out.append(rec_m)
    rec_s = _simple(root, corpus, "elf.crystal_wing_spell_control",
                    50954680, 12580477, "opponent Raigeki spell; Crystal Wing needs monster effect")
    rec_s["checks"] = {
        "crystal_not_offered_against_spell": not any(
            a["code"] == 50954680 for a in rec_s.get("activations", ())),
        "spell_resolved": rec_s.get("chain_negated", 0) == 0,
    }
    out.append(rec_s)
    return out


def arc_light(root, corpus):
    rec = _simple(root, corpus, "elf.arc_light_negate", 79606837, 12580477,
                  "opponent Raigeki; 虹光 tributes itself as cost")
    rec["checks"] = {
        "negated": rec.get("chain_negated", 0) >= 1,
        "tributed_to_grave": 79606837 in rec["state"]["our_grave"],
    }
    return rec


def formula_athlete(root, corpus):
    rec = _simple(root, corpus, "elf.formula_athlete_negate",
                  33158448, 12580477, "opponent Raigeki spell")
    rec["checks"] = {
        "negated": rec.get("chain_negated", 0) >= 1,
        "remains_on_field": any(
            e["code"] == 33158448 for e in rec["state"]["our_field"]),
    }
    return rec


def elfnote_june_pride(root, corpus):
    elf = _elf(root)
    sp = make_controlled_spec(
        elf, [59581480, 89631139, 89631139, 89631139, 89631139],
        mzone=[{"code": 5559570, "position": 1, "sequence": 2}],
        grave=[13597785],
        opp_hand=[55144522, 89631139, 89631139, 89631139, 89631139])
    from .fulfillment_common import run_single
    rec = run_single(
        "elf.5559570_center_swap_summon", ELF_CAND, sp, 55144522,
        (5559570,), root, corpus, source="controlled_reconstructed",
        notes="5559570 in center zone; opponent Pot of Greed; summon from deck/hand/GY")
    st = rec.get("state") or {}
    codes = {e["code"] for e in st.get("our_field", ())}
    rec["checks"] = {
        "activated_on_opponent_turn": rec.get("ok") and any(
            a["code"] == 5559570 for a in rec.get("activations", ())),
        "returned_self_to_extra_not_field": 5559570 not in codes,
        "deck_component_12375297": 12375297 in codes,
        "hand_component_59581480": 59581480 in codes,
        "grave_component_13597785": 13597785 in codes,
    }
    return rec


def run_elf_base_fulfillment(root=None, corpus=None):
    own = corpus is None
    root = root or root_path()
    if corpus is None:
        corpus = make_overlay_corpus(root=root)
    try:
        return {
            "baronne": baronne(root, corpus),
            "crystal_wing": crystal_wing(root, corpus),
            "arc_light": arc_light(root, corpus),
            "formula_athlete": formula_athlete(root, corpus),
            "june_pride": elfnote_june_pride(root, corpus),
            "rhapsodia_trap": rhapsodia_trap(root, corpus),
        }
    finally:
        if own:
            corpus.close()
