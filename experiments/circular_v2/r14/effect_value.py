"""Effect-level and card-inclusion value decomposition (R14 section E)."""
import time

from . import common
from .effect_ops import (_deck_metrics, fixed_state_effect_value,
                         mdp_state_value, paired_mc_variants, reoptimize_deck,
                         rules_without_effect)
from .hand_combos import replace_card
from .model_reach import reach_exists_fraction


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    from .vgame_types import make_rules
    rules = make_rules()
    t0 = time.perf_counter()
    goal_fin = {"field_has": {"fin": 1}}
    # 1-2. Fixed-state effect value, allowed vs forbidden.
    fixed_examples = {
        "starter_activation": fixed_state_effect_value(
            rules, {"starter": 1, "blank": 1},
            {"fin": 1, "blank": 2}, goal_fin, "starter", "e1"),
        "burn_at_lp1000": fixed_state_effect_value(
            rules, {"burn": 1}, {"blank": 3}, {"lp_opp_le": 0},
            "burn", "e1", lp_opp=1000),
        "burn_at_lp8000": fixed_state_effect_value(
            rules, {"burn": 1}, {"blank": 3}, {"lp_opp_le": 0},
            "burn", "e1", lp_opp=8000),
        "starter_with_substitute": fixed_state_effect_value(
            rules, {"starter": 1, "starter2": 1},
            {"fin": 1, "blank": 2}, goal_fin, "starter", "e1"),
    }
    # 3. Deck inclusion vs blank / identical substitute / other available card.
    base_deck = {"starter": 1, "p2": 1, "fin": 1, "blank": 3}
    variants = {
        "baseline_starter": base_deck,
        "replace_with_blank": replace_card(base_deck, "starter", "blank"),
        "replace_with_starter2": replace_card(base_deck, "starter", "starter2"),
        "replace_with_p1": replace_card(base_deck, "starter", "p1"),
    }
    inclusion = {name: _deck_metrics(rules, deck, goal_fin)
                 for name, deck in variants.items()}
    # 4. Marginal copies 0..3 (deck size fixed by blank replacement).
    copy_rows = []
    for k in range(0, 4):
        deck = {"starter": k, "fin": 1, "blank": 7 - k}
        m = _deck_metrics(rules, deck, goal_fin,
                          hs=(1, 2, 3, 4, 5))
        copy_rows.append({"copies": k, "F_h3": m["F_by_h"]["3"],
                          "F_h5": m["F_by_h"]["5"], "K": m["K"],
                          "R_H4": m["R_H4"], "deck": m["deck"]})
    for i in range(1, len(copy_rows)):
        copy_rows[i]["F_h3_marginal"] = round(
            copy_rows[i]["F_h3"] - copy_rows[i - 1]["F_h3"], 10)
        copy_rows[i]["R_H4_marginal"] = round(
            copy_rows[i]["R_H4"] - copy_rows[i - 1]["R_H4"], 10)
    # HOPT duplicate deck-level comparison via MDP at fixed h=2.
    from .model_reach import reach_mdp_probability
    hopt_rows = []
    for k in range(0, 4):
        deck = {"hopt_draw": k, "starter": 2, "blank": 5 - k}
        row = {"copies": k, "deck": deck,
               "F_exists_h2": reach_exists_fraction(
                   rules, deck, {"hand_has": {"starter": 2}}, 2)["probability"]}
        hopt_rows.append(row)
    # 5. Synergy (positive for p1+p2; negative for substitutes).
    syn_comp = {
        "00": {"fin": 1, "blank": 5},
        "A": {"p1": 1, "fin": 1, "blank": 4},
        "B": {"p2": 1, "fin": 1, "blank": 4},
        "AB": {"p1": 1, "p2": 1, "fin": 1, "blank": 3},
    }
    syn_sub = {
        "00": {"fin": 1, "blank": 5},
        "A": {"starter": 1, "fin": 1, "blank": 4},
        "B": {"starter2": 1, "fin": 1, "blank": 4},
        "AB": {"starter": 1, "starter2": 1, "fin": 1, "blank": 3},
    }
    synergy = {}
    for label, vs in [("complementary_p1_p2", syn_comp),
                      ("substitutes_starter_starter2", syn_sub)]:
        h2 = {k: reach_exists_fraction(rules, d, goal_fin, 2)["probability"]
              for k, d in vs.items()}
        h3 = {k: reach_exists_fraction(rules, d, goal_fin, 3)["probability"]
              for k, d in vs.items()}
        inter2 = h2["AB"] - h2["A"] - h2["B"] + h2["00"]
        inter3 = h3["AB"] - h3["A"] - h3["B"] + h3["00"]
        mc = paired_mc_variants(rules, vs, goal_fin, 2, samples=3000, seed=7)
        synergy[label] = {
            "F_h2": h2, "F_h3": h3,
            "interaction_h2": round(inter2, 10),
            "interaction_h3": round(inter3, 10),
            "paired_mc": mc,
        }
    # 6. Re-optimization keeping deck size fixed.
    reopt_base = {"starter": 1, "fin": 1, "blank": 4}
    reopt_after_remove = {"fin": 1, "blank": 5}
    fixed_counts = {"fin": 1}
    pool = ["starter", "starter2", "p1", "p2", "search_start", "blank"]
    reopt = reoptimize_deck(rules, goal_fin, fixed_counts, pool, 6,
                            h_metric=3, max_solutions=6)
    reopt_compare = {
        "base_with_starter": _deck_metrics(rules, reopt_base, goal_fin),
        "removed_to_blank_no_replan": _deck_metrics(
            rules, reopt_after_remove, goal_fin),
        "best_reoptimized": reopt,
    }
    # Local effect contribution vs deck inclusion worth.
    local_vs_inclusion = {
        "starter_fixed_state_activation_delta":
            fixed_examples["starter_activation"]["delta_probability"],
        "starter_single_slot_inclusion_F_h3_delta":
            round(inclusion["baseline_starter"]["F_by_h"]["3"] -
                  inclusion["replace_with_blank"]["F_by_h"]["3"], 10),
        "starter_single_slot_inclusion_R_H4_delta":
            round(inclusion["baseline_starter"]["R_H4"] -
                  inclusion["replace_with_blank"]["R_H4"], 10),
        "note": ("fixed-state activation says the effect converts an already "
                 "drawn card to goal with probability 1; deck inclusion only "
                 "adds the chance that the card is in the opening hand and "
                 "competes for slots with substitutes."),
    }
    result = {
        "schema": "r14_effect_value_v1",
        "fixed_state_effect_values": fixed_examples,
        "deck_inclusion_and_substitution": inclusion,
        "copy_marginals_starter": copy_rows,
        "hopt_copy_marginals": hopt_rows,
        "synergy": synergy,
        "reoptimization": {
            "compare": reopt_compare,
            "note": "all decks keep 6 cards; removing starter was first "
                    "replaced by blank, then the freed slot was re-optimized "
                    "over the same pool without shrinking the deck.",
        },
        "local_vs_inclusion": local_vs_inclusion,
        "run": common.Timer().stats(elapsed_sec=round(time.perf_counter() - t0, 4)),
    }
    common.write_json(out_dir / "effect_value.json", result)
    rows = []
    for name, m in inclusion.items():
        rows.append({"variant": name, "F_h3": m["F_by_h"]["3"],
                     "K": m["K"], "R_H4": m["R_H4"]})
    for row in copy_rows:
        rows.append({"variant": "copies_%d" % row["copies"],
                     "F_h3": row["F_h3"], "K": row["K"],
                     "R_H4": row["R_H4"]})
    common.write_csv(out_dir / "effect_value.csv", rows)
    if verbose:
        print("R14 效果/投入价值分解完成:",
              {"fixed_starter_delta":
               fixed_examples["starter_activation"]["delta_probability"],
               "copy_marginals": [r.get("F_h3_marginal") for r in copy_rows],
               "reopt_best": reopt["top"][0] if reopt["top"] else None})
    return result


if __name__ == "__main__":
    run(verbose=True)
