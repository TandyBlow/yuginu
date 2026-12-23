"""Compatibility aggregator for R14 Section H counterexample searches."""
from .counterexamples_duel import (model_true_win_gap, more_negates_case,
                                   tactical_equal_true_win_gap)
from .counterexamples_model import (already_achieved_case, duplicate_waste_case,
                                    equiv_hand_case, goal_reversal_case)
from .counterexamples_small import (all_diff_case, brick_improves_case,
                                    draw_lower_case, remove_strong_case)

__all__ = ["model_true_win_gap", "tactical_equal_true_win_gap",
           "more_negates_case", "draw_lower_case", "brick_improves_case",
           "remove_strong_case", "all_diff_case", "duplicate_waste_case",
           "equiv_hand_case", "already_achieved_case", "goal_reversal_case"]
