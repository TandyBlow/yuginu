"""Real-engine Elfnote lower-monster and co-use interrupt scenarios."""
from .card_overlay import make_overlay_corpus
from .continuation import Driver, make_controlled_spec
from .core import ELF_CAND, load_r6_deck, root_path
from .fulfillment_common import (run_single, state_summary, yes_center_picker,
                                 yes_picker)


def _elf(root):
    return load_r6_deck(ELF_CAND, root)


def _swap_case(root, corpus, name, code, notes, extra_zone=None, picker=yes_picker):
    elf = _elf(root)
    sp = make_controlled_spec(
        elf, [89631139] * 5,
        mzone=[{"code": code, "position": 1, "sequence": 1},
               {"code": 5559570, "position": 1, "sequence": 2}],
        opp_hand=[55144522, 89631139, 89631139, 89631139, 89631139],
        opp_mzone=([{"code": 9742784, "position": 1, "sequence": 0}]
                   if extra_zone == "monster" else []),
        opp_szone=([{"code": 64491754, "position": 1, "sequence": 0}]
                   if extra_zone == "spell" else []))
    return run_single(name, ELF_CAND, sp, 55144522, (code,), root, corpus,
                      picker=picker, source="controlled_reconstructed",
                      notes=notes)


def huashi(root, corpus):
    rec = _swap_case(root, corpus, "elf.huashi_opponent_turn_swap",
                     13597785, "opponent turn; swap with center; return Lv<=6 opponent monster",
                     extra_zone="monster")
    st = rec.get("state") or {}
    seq = {e["code"]: e["sequence"] for e in st.get("our_field", ())}
    rec["checks"] = {
        "activated_on_opponent_turn": any(
            a["code"] == 13597785 for a in rec.get("activations", ())),
        "swapped_to_center": seq.get(13597785) == 2,
        "center_monster_moved": seq.get(5559570) == 1,
        "opponent_monster_returned": (
            len(st.get("opp_field", ())) == 0
            and 9742784 in st.get("opp_hand", ())),
    }
    return rec


def boshi(root, corpus):
    rec = _swap_case(root, corpus, "elf.boshi_opponent_turn_swap",
                     59581480, "opponent turn; swap with center; random banish 1 hand card")
    st = rec.get("state") or {}
    seq = {e["code"]: e["sequence"] for e in st.get("our_field", ())}
    rec["checks"] = {
        "activated_on_opponent_turn": any(
            a["code"] == 59581480 for a in rec.get("activations", ())),
        "swapped_to_center": seq.get(59581480) == 2,
        "opponent_hand_reduced": len(st.get("opp_hand", ())) == 5,
        "opponent_hand_card_banished_or_removed": (
            len(st.get("opp_hand", ())) == 5
            and st.get("opp_removed", ()) != []),
    }
    return rec


def tsukishi(root, corpus):
    rec = _swap_case(root, corpus, "elf.tsukishi_opponent_turn_swap",
                     85976588, "opponent turn; swap with center; return face-up S/T",
                     extra_zone="spell")
    st = rec.get("state") or {}
    seq = {e["code"]: e["sequence"] for e in st.get("our_field", ())}
    rec["checks"] = {
        "activated_on_opponent_turn": any(
            a["code"] == 85976588 for a in rec.get("activations", ())),
        "swapped_to_center": seq.get(85976588) == 2,
        "opponent_szone_empty": len(st.get("opp_szone", ())) == 0,
        "spell_returned_to_hand": 64491754 in st.get("opp_hand", ()),
    }
    return rec


def fushi(root, corpus):
    elf = _elf(root)
    sp = make_controlled_spec(
        elf, [56651978, 13597785, 89631139, 89631139, 89631139],
        opp_hand=[55144522, 89631139, 89631139, 89631139, 89631139])
    rec = run_single(
        "elf.fushi_hand_quick_center_summon", ELF_CAND, sp, 55144522,
        (56651978,), root, corpus, picker=yes_center_picker,
        source="controlled_reconstructed",
        notes="风诗 in hand; cost send another 耀圣; place in center; summon from deck")
    st = rec.get("state") or {}
    field = st.get("our_field", ())
    seq = {e["code"]: e["sequence"] for e in field}
    rec["checks"] = {
        "activated_from_hand": any(
            a["code"] == 56651978 for a in rec.get("activations", ())),
        "cost_elfnote_sent_to_grave": 13597785 in st.get("our_grave", ()),
        "in_center_zone": seq.get(56651978) == 2,
        "additional_elfnote_summoned": len(field) >= 2,
    }
    return rec


def co_use_matrix(root, corpus):
    elf = _elf(root)
    sp = make_controlled_spec(
        elf, [89631139] * 5,
        mzone=[{"code": 84815190, "position": 1, "sequence": 1},
               {"code": 50954680, "position": 1, "sequence": 2},
               {"code": 79606837, "position": 1, "sequence": 3},
               {"code": 33158448, "position": 1, "sequence": 4}],
        opp_hand=[12580477, 12580477, 42141493, 10045474, 89631139])
    drv = Driver(sp, root, corpus)
    rec = {"id": "elf.co_use_matrix", "source": "controlled_reconstructed",
           "notes": "four negate sources vs four opponent actions in one duel"}
    try:
        rec["reached_opponent_main"] = drv.end_to_opp_main().get("ok")
        steps = [
            ("baronne_vs_spell", 12580477, (84815190,)),
            ("crystal_vs_monster", 42141493, (50954680,)),
            ("formula_vs_spell", 12580477, (33158448,)),
            ("arc_light_vs_trap", 10045474, (79606837,)),
        ]
        rows = []
        for tag, code, ours in steps:
            out = drv.opponent_activate(code, our_codes=ours, max_steps=70)
            rows.append({
                "step": tag, "ok": out.get("ok"), "code": code,
                "activations": out.get("activations"),
                "chain_negated": out.get("chain_negated"),
                "chain_disabled": out.get("chain_disabled"),
                "chain_offers": out.get("chain_offers"),
                "core_errors": out.get("core_errors"),
            })
        rec["rows"] = rows
        rec["state"] = state_summary(out.get("snapshot"))
        rec["checks"] = {
            "four_negates_in_same_duel": all(
                r["chain_negated"] >= 1 for r in rows),
            "four_distinct_sources_used": [
                next((a["code"] for a in r["activations"]
                      if a["controller"] == 0), None) for r in rows],
            "arc_light_paid_tribute": 79606837 in rec["state"]["our_grave"],
            "baronne_crystal_formula_remain": all(
                any(e["code"] == c for e in rec["state"]["our_field"])
                for c in (84815190, 50954680, 33158448)),
        }
        return rec
    finally:
        drv.close()


def run_elf_lower_fulfillment(root=None, corpus=None):
    own = corpus is None
    root = root or root_path()
    if corpus is None:
        corpus = make_overlay_corpus(root=root)
    try:
        return {
            "huashi": huashi(root, corpus),
            "boshi": boshi(root, corpus),
            "tsukishi": tsukishi(root, corpus),
            "fushi": fushi(root, corpus),
            "co_use": co_use_matrix(root, corpus),
        }
    finally:
        if own:
            corpus.close()
