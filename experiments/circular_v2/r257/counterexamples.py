"""F: counterexample set collected from toy games and real-engine cases."""
from experiments.circular_v2.r257 import equivalence as EQ, paths as P
from experiments.circular_v2.r257 import regimes as RG, toy_experiments as TE
from experiments.circular_v2.r257 import toy_models as TM


def _name_game(card_code, rule_required):
    """Solo game: 'use' wins iff the hand card code passes the rule check."""
    hand = [card_code] if card_code == rule_required else []
    win = "WIN" if hand else "LOSE"
    states = {
        "start": TM.D(0, {"use": win, "skip": "LOSE"}, obs={0: "start"}),
        "WIN": TM.T("win"), "LOSE": TM.T("lose"),
    }
    return {"name": "name_rule", "start": "start", "states": states,
            "rule": {"required_card_code": rule_required},
            "state_content": {"hand": [card_code]}}


def exp_rename_preserving_rules():
    base = RG.solo(_name_game(101, 101), "start")["win_prob"]
    renamed_ok = RG.solo(_name_game(999, 999), "start")["win_prob"]
    renamed_bad = RG.solo(_name_game(999, 101), "start")["win_prob"]
    return {"base": base, "rename_rule_and_state": renamed_ok,
            "rename_state_only": renamed_bad,
            "invariant_iff_rule_refs_updated": base == renamed_ok and
            base != renamed_bad,
            "note": "E7: renaming must update every rule reference; a rename "
                    "that leaves rule ids stale changes the game"}


def run_all():
    te = TE.run_all()
    flip = te["regime_flip"]
    r2 = te["r2_fixed_deck"]
    lp = te["lp_card"]
    dup = te["duplicates"]
    loops = te["loops_equiv"]
    hid = te["hidden_info"]
    ren = exp_rename_preserving_rules()
    out = {
        "E1_action_order_differs": {
            "claim": "same zone multiset can differ in future behaviour "
                     "(chain/restrictions/public info); bisimulation keeps them apart",
            "evidence": {
                "engine_activation_vs_effect_negation": "d6_activation_negated_spell"
                " (魔女 triggers) vs d6_effect_negated_no_witch (魔女 not offered)",
                "toy_same_obs_different_actions": hid},
        },
        "E2_repeated_path": {
            "claim": "a repeated state on a path is a loop, not a new outcome",
            "noop_self_loop": loops["noop"],
            "noop_A_vs_LOSE_bisimilar": loops["noop_A_vs_LOSE_bisimilar"]},
        "E3_productive_loops": {
            "claim": "legal loops that accumulate resources must not be merged "
                     "with no-gain loops",
            "gain_G0_win_prob": loops["gain0"],
            "gain_G1_win_prob": loops["gain1"],
            "G0_vs_G1_bisimilar": loops["gain_G0_vs_G1_bisimilar"]},
        "E4_repetition_accumulation": {
            "claim": "repeated copies/actions change marginal value",
            "duplicates": dup},
        "E5_sure_win_vs_not": {
            "claim": "sure win (min over opponent strategies == 1) differs "
                     "from positive win probability under a fixed opponent",
            "regime_flip": flip, "burn_opponent": lp["burn_opponent"]},
        "E6_information_insufficient": {
            "claim": "indistinguishable observations cap what a policy can do",
            "hidden_info": hid,
            "hybrid_interval_s": flip["model_flip"]["hybrid_interval_s"],
            "hybrid_interval_t": flip["model_flip"]["hybrid_interval_t"]},
        "E7_rename_preserving_rules": ren,
        "E8_unknown_cannot_be_used": {
            "claim": "an observed-information policy cannot condition on hidden "
                     "state; prophet value strictly exceeds observed best",
            "observed_best": hid["observed_best"],
            "prophet_best": hid["prophet_best"],
            "gap": round(hid["prophet_best"] - hid["observed_best"], 6)},
        "E9_no_single_scalar_fit": {
            "claim": "flipping two opponent situations reverses s vs t, and "
                     "hybrid makes them incomparable; a single scalar fit to "
                     "all opponent models is refuted (not existence of any "
                     "universal function outside tested models)",
            "combo_s_gt_t": flip["model_flip"]["combo_s_gt_t"],
            "beatdown_t_gt_s": flip["model_flip"]["beatdown_t_gt_s"],
            "hybrid_incomparable": flip["model_flip"]["hybrid_incomparable"],
            "r2_flip_between_decks": r2["flip_between_decks"]},
        "B8_available_resources_undefined": {
            "claim": "available resource count is not a direct state quantity",
            "evidence": "state.available_resource_count raises NotDefinedError; "
                        "same physical card count 5 gives 5 sset-only actions vs "
                        "15 card actions (d1_dead5 vs d1_starter5)"},
    }
    P.write_json(P.OUT / "counterexamples" / "counterexamples.json", out)
    return out


if __name__ == "__main__":
    o = run_all()
    print(list(o))
    print(o["E7_rename_preserving_rules"])
