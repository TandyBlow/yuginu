"""G: re-express frozen R25.6 metrics through R25.7 objects on frozen decks."""
from collections import Counter
from math import comb

from experiments.circular_v2.r256 import eval_sem as ES, paths as P256

from experiments.circular_v2.r257 import audit_helpers as AH, paths as P

D5_CARDS = (14558127, 23434538, 10045474, 67750322, 87988305, 88240999,
            73642296, 94145021, 97268402, 84192580)
RUNS = {"program_A": "exp_A_target_laplace", "program_B": "exp_B_theme_mathmech",
        "program_C": "exp_C_free"}


def _counts_field(v):
    if isinstance(v, dict):
        return Counter({int(k): int(n) for k, n in v.items()})
    return Counter(int(x) for x in v)


def _hypergeo_no(copies, n=40, draw=5):
    if n - copies < draw:
        return 1.0
    return 1.0 - comb(n - copies, draw) / comb(n, draw)


def _deck_row(name, main, extra, vec, sem, cache, vs):
    total = sum(main.values())
    k_flag = sum(n for c, n in main.items()
                 if (cache.get(c) or ES.card_sem(c) or {}).get("hand_trap"))
    k_d5 = sum(main.get(c, 0) for c in D5_CARDS)
    vrow = (vs.get("decks") or {}).get(name) or {}
    return {
        "r256_vec": {k: vec.get(k) for k in (
            "target", "startup", "handtrap", "routes", "caps", "extra_used",
            "robust", "bricks")},
        "r257_physical": {
            "main_cards": total, "extra_cards": sum(extra.values()),
            "physical_total": total + sum(extra.values()),
            "distinct_main": len(main), "distinct_extra": len(extra),
            "d5_tested_copies": {str(c): main.get(c, 0) for c in D5_CARDS
                                 if main.get(c, 0)},
            "d5_tested_copies_total": k_d5},
        "handtrap_check": {
            "r256_reported": vec.get("handtrap"),
            "sem_flagged_copies": k_flag,
            "sem_flagged_hypergeo": round(_hypergeo_no(k_flag), 6),
            "d5_tested_hypergeo": round(_hypergeo_no(k_d5), 6),
            "matches_reported": abs((vec.get("handtrap") or 0) -
                                    _hypergeo_no(k_flag)) < 1e-4},
        "engine_reachability_sample": {
            "n_hands": vrow.get("n_hands"), "static_coverage": vrow.get("static_coverage"),
            "engine_ok": vrow.get("engine_ok"), "engine_fail": vrow.get("engine_fail"),
            "uncovered": vrow.get("uncovered"),
            "note": "R25.6 sampled 200 hands; engine_ok = line executed on "
                    "ocgcore -> R0 reachable successor exists; uncovered hands "
                    "are unknown, not proven empty"},
    }


def run_all(write=True):
    ae = P256.read_json(P256.OUT / "experiments" / "exp_analysis_extra.json")
    vs = P256.read_json(P256.OUT / "validation_summary.json")
    audit = P257_json("audit_r256.json")
    pool, sem, tactics, rules = AH.load_small()
    cache = dict(sem)
    decks = {}
    for name, run in RUNS.items():
        _, main, extra = AH.counts_from_run(run)
        decks[name] = _deck_row(name, main, extra,
                                ae[name.replace("program_", "")]["vec"],
                                sem, cache, vs)
    human = P256.read_ydk(P256.R25_DECKS / "zhanji_r25_40_15.ydk")
    hm, he = Counter(human["main"]), Counter(human["extra"])
    decks["human_zhanji"] = _deck_row("human_zhanji", hm, he,
                                      ae["human_zhanji"]["vec"], sem, cache, vs)
    ctrl = ae["r253_control"]
    cm, ce = _counts_field(ctrl["main"]), _counts_field(ctrl["extra"])
    decks["r253_control"] = _deck_row("r253_control", cm, ce, ctrl["vec"],
                                      sem, cache, vs)
    # human Imperm discrepancy (audit coverage bias)
    cb = audit["part_b"]["coverage_bias"]
    decks["human_zhanji"]["imperm_handtrap_gap"] = {
        "reported": cb["reported_handtrap_prob"],
        "if_imperm_counted": cb["handtrap_prob_if_impermanence_counted"],
        "outside_pool_main": cb["human_main_outside_pool"],
        "brick_flagged_cards": cb["brick_and_unidentified_cards"]}
    out = {
        "decks": decks,
        "agreements": {
            "A_B_C_handtrap_is_hypergeometric_over_sem_flag":
                all(decks[k]["handtrap_check"]["matches_reported"]
                    for k in RUNS),
            "human_handtrap_undercounts_imperm":
                abs(cb["handtrap_prob_if_impermanence_counted"] -
                    cb["reported_handtrap_prob"]) > 1e-4,
            "copy_count_non_additivity":
                audit["part_b"]["copy_counts"]["equation"]["rows"]},
        "r257_only_evidence": {
            "negation_kinds": {
                "r256": "CardSem.negate flag only (one boolean); handtrap "
                        "counterfactual swap 怨念x3+影灵衣 -> 灰流丽x3+G gives "
                        "identical ranked vector",
                "r257": "activation vs summon vs effect negation separated by "
                        "engine events; 魔女的一击 fires on summon/activation "
                        "negation only (d6_effect_negated_no_witch)",
                "audit_ref": "audit_r256.json:handtraps.counterfactual_replace_"
                             "87988305_88240999_by_14558127_23434538"},
            "battle_and_lp": {
                "r256": "no ATK/DEF/LP/battle transition; card_sem has no "
                        "attack fields; card value = static capability flags",
                "r257": "3 Blue-Eyes: 15 card actions on field+LP8000 empty -> "
                        "win; 0 Blue-Eyes actions from hand (no tributes) or "
                        "grave; 6000 damage vs 3000 DEF blocker -> win iff "
                        "LP<=6000 (d2_field_empty_lp8000, d2_field_def_lp8000, "
                        "d2_field_def_lp5500, d2_hand, d2_grave)",
                "r257_lp_trade": "Heatsoul LP 8000/1500/1000: pay 1000 -> draw; "
                                 "LP<=2000 -> banish+summon; LP=1000 -> pay to "
                                 "0 loses (d3_heatsoul_*)"},
            "duplicate_marginals": {
                "r256": "target marginal copies 0..3 = "
                        "[.197978, .021823, .001716] under lexicographic AXES "
                        "with replacement card; handtrap drops -0.041647 at "
                        "2->3",
                "r257_toy": "solo duplicate game marginals 0.4,0.3,0.2 "
                            "(diminishing); synergy game marginal of A grows "
                            "with copies of B (.0667->.1333->.2) => value is "
                            "not additive in card copies",
                "audit_ref": "audit_r256.json:part_b.copy_counts"},
            "zone_and_state": {
                "r256": "card_sem flags (normal_summonable, has_actions, "
                        "self_special) are card-level and opponent-state free",
                "r257": "same 3 cards differ by zone (hand/field/grave) and "
                        "opponent LP; same 5-card count gives 5 sset-only vs "
                        "15 card actions (d1_dead5 vs d1_starter5)"},
            "bricks_artifact": {
                "r256": "prob_any_brick=0 for A and 0.3376 for human from "
                        "per-card flag; prob_no_tactic=0.573 for A",
                "r257": "legal action set is measured per state; brick flag "
                        "is not a state reachability fact"},
            "route_duplicates": {
                "r256": "expected_routes 4.270 vs distinct endpoint signatures "
                        "3.641 (ratio 1.173); same endpoint witness counted "
                        "multiple times",
                "audit_ref": "audit_r256.json:part_b.route_duplicates"},
        },
        "still_unknown_in_r257": [
            "full-pool evaluation of arbitrary decks (only toy games + sampled "
            "engine cases this round)",
            "opponent strategy distribution / equilibrium selection in R2-R3",
            "R0 value for hands not covered by verified lines",
            "continuous state space / unbounded loops (finite games only)"],
    }
    if write:
        P.write_json(P.OUT / "compare_r256.json", out)
    return out


def P257_json(name):
    return P.read_json(P.OUT / name)


if __name__ == "__main__":
    r = run_all()
    for k, v in r["decks"].items():
        print(k, v["r256_vec"]["handtrap"], v["handtrap_check"],
              v["r257_physical"]["main_cards"], v["r257_physical"]["extra_cards"])
