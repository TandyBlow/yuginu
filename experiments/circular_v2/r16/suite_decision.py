"""Suite sections: finite horizon, incremental transfer and search study."""
import json
import os

from .battle_cases import make_spec, card
from .battle_helpers import BE, turn2
from .incremental import coverage_study, transfer_study
from .interval_real import chance_self_check, evaluate_horizons
from .search_study import study as search_study


def _save(out_dir, name, data):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name), "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1, default=str)


def run_interval(out_dir):
    s3 = make_spec(mzone=[card(BE, 1, i) for i in range(3)])
    h3 = evaluate_horizons(s3, prefix=turn2(s3), player=1,
                           horizons=(1, 2, 3, 4), budget_nodes=10,
                           information_mode="public_info")
    s2 = make_spec(mzone=[card(BE, 1, i) for i in range(2)])
    h2 = evaluate_horizons(s2, prefix=turn2(s2), player=1,
                           horizons=(1, 2, 3, 4), budget_nodes=24,
                           information_mode="public_info")
    out = {
        "schema": "r16_interval_v1",
        "chance_self_check": chance_self_check(),
        "three_be": h3,
        "two_be": h2,
        "notes": [
            "horizon_turns counts turn boundaries from the root turn; "
            "cutoff_turn = start_turn + horizon_turns - 1",
            "horizon-expired non-win is reported as event not occurring by T; "
            "the same continuing state is not a loss for future whole-game "
            "win rate, so future_win_interval includes continuing mass",
            "unresolved branches are BUDGET_EXHAUSTED-like unknown mass, "
            "never reported as equal win rates",
        ],
    }
    _save(out_dir, "interval_results.json", out)
    def brief(h):
        return {t: {"complete": v["complete"],
                    "win": v["win"], "win_by_T": v["win_by_T"],
                    "loss_by_T": v["loss_by_T"],
                    "draw_by_T": v["draw_by_T"],
                    "continue_at_T": v["continue_at_T"],
                    "search_unknown": v["search_unknown"],
                    "expansions": v["stats"]["expansions"]}
                for t, v in h["horizons"].items()}
    return {"chance": out["chance_self_check"]["chance_interval_check"],
            "three_be": brief(h3), "two_be": brief(h2)}


def run_incremental(out_dir):
    out = {
        "schema": "r16_incremental_v1",
        "transfer": transfer_study(),
        "coverage": coverage_study(),
    }
    _save(out_dir, "incremental.json", out)
    c = out["transfer"]["cases"]
    return {
        "base": out["transfer"]["base"],
        "unused_card": {
            "direct": c["unused_deck_card_replaced"]["direct_replay"],
            "semantic": c["unused_deck_card_replaced"]["semantic_replay"]},
        "attacker_replaced": {
            "local_status": c["attacker_code_replaced_same_atk"][
                "local_replan_status"],
            "local_exp": c["attacker_code_replaced_same_atk"][
                "local_replan_expansions"],
            "scratch_exp": c["attacker_code_replaced_same_atk"][
                "from_scratch_expansions"],
            "node_savings": c["attacker_code_replaced_same_atk"][
                "node_savings"],
            "time_savings": c["attacker_code_replaced_same_atk"][
                "time_savings_sec"]},
        "coverage": out["coverage"]["rows"],
    }


def run_search(out_dir):
    out = search_study()
    out["schema"] = "r16_search_study_v1"
    _save(out_dir, "search_study.json", out)
    return {k: (v if "ordered" not in v else {
        "ordered": v["ordered"]["status"],
        "naive": v["naive"]["status"],
        "ordered_exp": v["ordered"]["expansions"],
        "naive_exp": v["naive"]["expansions"]})
        for k, v in out["cases"].items()}
