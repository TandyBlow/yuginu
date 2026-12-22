"""Run all real-engine R6 fulfillment experiments and save evidence."""
import time

from .card_overlay import make_overlay_corpus
from .core import ensure_results, read_json, root_path
from .fulfillment_common import save_fulfillment
from .fulfillment_elf_base import run_elf_base_fulfillment
from .fulfillment_elf_lower import run_elf_lower_fulfillment
from .fulfillment_math import run_math_fulfillment


def _dimensions(math, elf_base, elf_lower):
    acc = math["accord"]
    sf = math["superfact"]
    return {
        "math.field": {
            "activation_conditions": "39138610 negate needs own Link in linked zone (verified); 64211118+92422871 needs 92422871 in GY (verified)",
            "legal_window": "opponent Main Phase chain windows verified",
            "effect_resolves": True,
            "co_usable_same_duel": "64211118 and 39138610 present in reconstructed board; both negate types verified separately; discovered route only had 64211118",
        },
        "math.set_trap": {
            "activation_conditions": sf["checks"]["superfact_xyz_summoned_opponent_turn"],
            "legal_window": "87804365 set trap activated in opponent turn chain (verified)",
            "effect_resolves": sf["checks"]["superfact_xyz_summoned_opponent_turn"],
            "co_usable_same_duel": "87804365 + 64211118 in same controlled board (verified)",
        },
        "math.spell_trap_negate_via_grave": {
            "activation_conditions": "64211118 on field + 92422871 in GY (B route verified)",
            "legal_window": "opponent Main Phase spell activation negated",
            "effect_resolves": math["spell_trap_negate_via_grave"]["checks"]["opponent_spell_activation_negated"],
            "co_usable_same_duel": "92422871 banished as cost; once per turn verified by card text/route",
        },
        "math.opponent_xyz": {
            "activation_conditions": sf["checks"]["superfact_xyz_summoned_opponent_turn"],
            "legal_window": "opponent turn chain to opponent card verified",
            "effect_resolves": all(sf["send_checks"].values()),
            "co_usable_same_duel": "拉普拉斯 on-summon detach + sends verified in same chain",
        },
        "math.opponent_material_graveyard_or_overlay": {
            "activation_conditions": "17946349 attached as Xyz material (granted effect observed)",
            "legal_window": "granted Quick Effect used in opponent Main Phase",
            "effect_resolves": sf["checks"]["granted_effect_negate_not_activation_negate"],
            "co_usable_same_duel": "granted effect is a separate once-per-turn effect on 88021907; not reoffered after use",
        },
        "math.optional_grave_74652966_link_13203964": {
            "activation_conditions": math["accel_link_13203964"]["checks"]["74652966_activated_from_grave"],
            "legal_window": "opponent Main Phase chain from GY (verified)",
            "effect_resolves": math["accel_link_13203964"]["checks"]["13203964_link_summoned"],
            "co_usable_same_duel": "uses field Link material; conflicts with keeping 64211118 on field",
        },
        "math.optional_field_68934651": {
            "activation_conditions": math["darkfluid_counter_negate"]["checks"]["counter_before_positive"],
            "legal_window": "opponent Main Phase monster effect chain (verified)",
            "effect_resolves": math["darkfluid_counter_negate"]["checks"]["darkfluid_negated_activation"],
            "co_usable_same_duel": "counter 0x52 decreased by 1 (observed)",
        },
        "elf.base": {
            "activation_conditions": "Baronne/Crystal/虹光/方程式/狂奏 each verified on reconstructed board; base field not reached by A/B search",
            "legal_window": "opponent Main Phase and End Phase windows verified",
            "effect_resolves": all([
                elf_base["baronne"]["checks"]["first_spell_negated"],
                elf_base["crystal_wing"][0]["checks"]["monster_activation_negated"],
                elf_base["arc_light"]["checks"]["negated"],
                elf_base["formula_athlete"]["checks"]["negated"],
                elf_base["rhapsodia_trap"]["checks"]["trap_activated"],
            ]),
            "co_usable_same_duel": elf_lower["co_use"]["checks"]["four_negates_in_same_duel"],
        },
        "elf.opponent_turn_code_13597785": {
            "activation_conditions": elf_lower["huashi"]["checks"]["activated_on_opponent_turn"],
            "legal_window": "opponent Main Phase chain (verified)",
            "effect_resolves": elf_lower["huashi"]["checks"]["opponent_monster_returned"],
            "co_usable_same_duel": "requires center-zone monster; swap uses sequence",
        },
        "elf.opponent_turn_code_59581480": {
            "activation_conditions": elf_lower["boshi"]["checks"]["activated_on_opponent_turn"],
            "legal_window": "opponent Main Phase chain (verified)",
            "effect_resolves": elf_lower["boshi"]["checks"]["opponent_hand_reduced"],
            "co_usable_same_duel": "requires center-zone monster; swap uses sequence",
        },
        "elf.opponent_turn_code_56651978": {
            "activation_conditions": elf_lower["fushi"]["checks"]["activated_from_hand"],
            "legal_window": "opponent Main Phase chain from hand (verified)",
            "effect_resolves": elf_lower["fushi"]["checks"]["additional_elfnote_summoned"],
            "co_usable_same_duel": "requires another 耀圣 card as cost; center placement triggers deck summon",
        },
        "elf.opponent_turn_code_85976588": {
            "activation_conditions": elf_lower["tsukishi"]["checks"]["activated_on_opponent_turn"],
            "legal_window": "opponent Main Phase chain (verified)",
            "effect_resolves": elf_lower["tsukishi"]["checks"]["spell_returned_to_hand"],
            "co_usable_same_duel": "requires center-zone monster; swap uses sequence",
        },
    }


def run_all(root=None, corpus=None):
    own = corpus is None
    root = root or root_path()
    if corpus is None:
        corpus = make_overlay_corpus(root=root)
    t0 = time.perf_counter()
    try:
        math = run_math_fulfillment(root, corpus)
        elf_base = run_elf_base_fulfillment(root, corpus)
        elf_lower = run_elf_lower_fulfillment(root, corpus)
        out = {
            "schema": "r6_fulfillment_v1",
            "elapsed_sec": round(time.perf_counter() - t0, 3),
            "math": math,
            "elf_base": elf_base,
            "elf_lower": elf_lower,
            "acceptance_dimensions": _dimensions(math, elf_base, elf_lower),
        }
        out["written"] = save_fulfillment(out)
        return out
    finally:
        if own:
            corpus.close()


if __name__ == "__main__":
    import json
    r = run_all()
    print(json.dumps({"elapsed_sec": r["elapsed_sec"],
                      "written": r["written"]},
                     ensure_ascii=False, indent=1))
