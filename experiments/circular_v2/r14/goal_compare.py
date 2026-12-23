"""Goal comparison orchestration, automatic goal generation, race checks."""
import time

from . import common
from .duel_cards import DUEL_CARDS, is_spell
from .duel_decks import OPPONENT_DECK
from .goal_metrics import (goal_suite_analysis, lethal_goal_metrics,
                           survive_next_turn_metrics,
                           win_within_turns_metrics)
from .race import race_prob, scan_non_additivity
from .vgame_types import make_rules


def auto_generate_goals():
    """Generate tactical goals from card definitions and opponent threats."""
    generated = []
    for name, d in DUEL_CARDS.items():
        if d.get("spell") == "burn2":
            generated.append({
                "goal": "lethal_damage", "condition": {
                    "lp_opp_le": 2000,
                    "hand_has_any": [name]},
                "source_card": name,
                "source_rule": "burn2 deals 2000 damage",
            })
        if d.get("spell") == "altwin":
            generated.append({
                "goal": "special_victory", "condition": {
                    "field_count_ge": 2, "hand_has_any": [name]},
                "source_card": name,
                "source_rule": "altwin wins immediately when 2 monsters controlled",
            })
        if d.get("kind") == "monster" and d.get("atk", 0) >= 3000:
            generated.append({
                "goal": "lethal_damage", "condition": {
                    "field_has": {name: 1}, "opp_field_empty": True,
                    "lp_opp_le": d["atk"]},
                "source_card": name,
                "source_rule": "direct attack ATK=%d" % d["atk"],
            })
    opponent_spells = sorted({c for c in OPPONENT_DECK
                              if is_spell(c)})
    stop_events = [{
        "goal": "stop_opponent_event", "event": ("activate:" + c),
        "opponent_card": c,
        "source_rule": "opponent deck contains playable spell",
    } for c in opponent_spells]
    return {"generated_from_my_win_condition": generated,
            "generated_from_opponent_tactics": stop_events,
            "note_zh": "以上由虚拟卡规则自动枚举；真实卡池的复杂终场仍需要路线/搜索生成，"
                       "不能仅靠这些模板覆盖。"}



def race_analysis():
    rows = scan_non_additivity()
    # Flip examples: same (Ns,Ms,Mo), ordering reverses across horizons.
    from collections import defaultdict
    by = defaultdict(list)
    for r in rows:
        by[(r["Ns"], r["Ms"], r["Mo"])].append(r)
    flips = []
    for key, vals in by.items():
        self_better = [v for v in vals if v["self_improve_better"]]
        opp_better = [v for v in vals if v["opp_delay_better"]]
        if self_better and opp_better:
            flips.append({
                "params": {"Ns": key[0], "Ms": key[1], "Mo": key[2]},
                "self_wins_at": [v for v in vals if v["self_improve_better"]],
                "opp_wins_at": [v for v in vals if v["opp_delay_better"]],
            })
    equal_distance_examples = [
        r for r in rows
        if r["delta_E_T_self"] is not None and r["delta_E_T_opp"] is not None
        and abs(r["delta_E_T_self"] + r["delta_E_T_opp"]) < 1e-9]
    base_example = race_prob(8, 2, 1, 8, 2, 1, 4)
    return {
        "n_configs": len(rows),
        "self_improve_better_count": sum(r["self_improve_better"] for r in rows),
        "opp_delay_better_count": sum(r["opp_delay_better"] for r in rows),
        "equal_count": sum(r["equal"] for r in rows),
        "horizon_flip_groups": len(flips),
        "flip_examples": flips[:5],
        "equal_absolute_distance_shift_examples": equal_distance_examples[:5],
        "base_race_example": base_example,
        "note_zh": "同样（甚至绝对值相等）的期望等待变化，在不同 H/牌堆下对胜率的影响不同；"
                   "H 较小时先手/已抽数量使顺序翻转，因此不能把双方距离直接相加。",
    }


def run(out_dir=None, verbose=True):
    out_dir = common.ensure_dir(out_dir or common.OUT_DIR)
    t0 = time.perf_counter()
    res = {
        "schema": "r14_goal_compare_v1",
        "goal_suite": goal_suite_analysis(),
        "auto_generated_goals": auto_generate_goals(),
        "G5_lethal": lethal_goal_metrics(),
        "G6_survive_next_turn": survive_next_turn_metrics(),
        "G7_win_within_turns": win_within_turns_metrics(),
        "race_non_additivity": race_analysis(),
        "conclusion_boundary": (
            "G1-G3 are compared inside one virtual deck with exact hand sets; "
            "G4 uses minimax negate tables; G5-G7 are independent duel outcomes. "
            "No artificial weights are added across these goals."),
        "run": common.Timer().stats(elapsed_sec=round(time.perf_counter() - t0, 3)),
    }
    common.write_json(out_dir / "goal_compare.json", res)
    if verbose:
        print("R14 目标比较完成:")
        print("  dominance:", res["goal_suite"]["dominance"])
        print("  G5 F3:", {k: v["G5_lethal_this_turn_F3"] for k, v in res["G5_lethal"].items()})
        print("  G6:", {k: v["G6_survival_probability"]
                        for k, v in res["G6_survive_next_turn"].items()})
        print("  race flips:", res["race_non_additivity"]["horizon_flip_groups"],
              "configs:", res["race_non_additivity"]["n_configs"])
    return res


if __name__ == "__main__":
    run(verbose=True)
