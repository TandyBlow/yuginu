"""Validation samples, negative controls and real-engine checks for handtraps."""
import json

from experiments.circular_v2.r258 import handtrap as HT
from experiments.circular_v2.r258 import ht_probe as HP
from experiments.circular_v2.r258 import paths as P

# Validation config only: never imported by the generic evaluator/builder.
SAMPLES = (
    {"cid": 14558127, "role": "hand_effect_negate",
     "expect_cats": ["hand_activation_effect_negate"]},
    {"cid": 23434538, "role": "draw_resource_trade",
     "expect_cats": ["draw", "resource_exchange"], "expect_interf": False},
    {"cid": 10045474, "role": "hand_trap_from_hand_activates",
     "expect_cats": ["hand_activation_effect_negate"]},
    {"cid": 97268402, "role": "hand_effect_negate",
     "expect_cats": ["hand_activation_effect_negate"]},
    {"cid": 59438930, "role": "hand_destroy", "expect_cats": ["destroy"]},
    {"cid": 24508238, "role": "gy_banish",
     "expect_cats": ["banish", "gy_disruption"]},
    {"cid": 73642296, "role": "gy_activation_negate",
     "expect_cats": ["hand_activation_negate_activation", "gy_disruption"]},
    {"cid": 27204311, "role": "summon_count_self_special",
     "expect_cats": ["self_special_or_indirect"]},
    {"cid": 94145021, "role": "add_lock",
     "expect_cats": ["continuous_lock"]},
    {"cid": 62015408, "role": "extra_banish",
     "expect_cats": ["banish"]},
    {"cid": 52038441, "role": "spsummon_negate",
     "expect_cats": ["hand_activation_effect_negate"]},
    {"cid": 38339996, "role": "hand_release_deck_summon",
     "expect_cats": ["self_special_or_indirect"], "expect_interf": False,
     "targeted": {"mzone": [], "grave": [], "deck_cards": [37617348]}},
    {"cid": 87988305, "role": "conditional_gv_fiend_revive",
     "expect_cats": ["self_special_or_indirect"], "expect_interf": False,
     "targeted": {"mzone": [], "grave": [28423537]}},
    {"cid": 88240999, "role": "conditional_own_archetype_buff",
     "expect_cats": ["other_opponent_turn_hand_effect"],
     "expect_interf": False,
     "targeted": {"mzone": [{"code": 88240999, "position": 1,
                             "sequence": 0}], "grave": []}},
    {"cid": 67750322, "role": "gy_effect_negate",
     "expect_cats": ["hand_activation_effect_negate"]},
    {"cid": 84192580, "role": "hand_draw_resource",
     "expect_cats": ["draw"], "expect_interf": False},
    {"cid": 32807846, "role": "neg_own_turn_spell",
     "negative": True, "expect_handtrap_like": False},
    {"cid": 53129443, "role": "neg_own_turn_spell",
     "negative": True, "expect_handtrap_like": False},
    {"cid": 37520316, "role": "neg_own_turn_spell",
     "negative": True, "expect_handtrap_like": False},
)


def _extractor_summary(cap):
    return {k: cap[k] for k in (
        "cid", "name", "hand_activation", "can_activate_in_opponent_turn",
        "handtrap_like", "categories", "interference_effect",
        "indirect_interference", "opponent_ability_change", "own_benefit",
        "resolution", "timing", "costs", "target_scope",
        "resource_requirements", "needed_other_hand", "opponent_field_conditions",
        "use_counts", "confidence", "unmodeled")}


def run_validation(seeds=(1, 2, 3), run_engine=True):
    out = []
    for item in SAMPLES:
        cid = int(item["cid"])
        cap = HT.capability(cid)
        rec = {"sample": item, "extractor": _extractor_summary(cap)}
        checks = {}
        if "expect_cats" in item:
            checks["cats_present"] = all(
                c in cap["categories"] for c in item["expect_cats"])
        if "expect_interf" in item:
            checks["interference_match"] = (
                cap["interference_effect"] == bool(item["expect_interf"]))
        if "expect_handtrap_like" in item:
            checks["handtrap_like_match"] = (
                cap["handtrap_like"] == bool(item["expect_handtrap_like"]))
        if run_engine:
            rec["probe"] = HP.probe_card(cid, seeds=seeds)
            if item.get("targeted"):
                rec["targeted"] = HP.probe_setup(
                    cid, mzone=item["targeted"].get("mzone") or (),
                    grave=item["targeted"].get("grave") or (),
                    deck_cards=item["targeted"].get("deck_cards") or (),
                    seeds=seeds[:2])
        rec["checks"] = checks
        rec["checks_ok"] = all(checks.values()) if checks else None
        out.append(rec)
    summary = {
        "n": len(out),
        "extractor_checks_ok": sum(1 for r in out if r["checks_ok"]),
        "engine_offered": sum(1 for r in out
                              if (r.get("probe") or {}).get("offered", 0) > 0),
        "negative_engine_offered": sum(
            1 for r in out if r["sample"].get("negative") and
            (r.get("probe") or {}).get("offered", 0) > 0),
    }
    return {"schema": "r258_handtrap_validate_v1", "summary": summary,
            "samples": out}


if __name__ == "__main__":
    doc = run_validation()
    P.write_json("handtrap_validation.json", doc)
    print(json.dumps(doc["summary"], ensure_ascii=False))
    for r in doc["samples"]:
        s = r["sample"]
        print(s["cid"], r["extractor"]["name"], "ok", r["checks_ok"],
              "cats", r["extractor"]["categories"],
              "probe", (r.get("probe") or {}).get("offered"),
              "/", (r.get("probe") or {}).get("windows"),
              "targeted", (r.get("targeted") or {}).get("offered"))
