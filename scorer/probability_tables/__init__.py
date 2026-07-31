"""probability_tables — 拆分包, 公开面保持不变。"""


from .weights import WEIGHTS_WITH_OPPONENT, WEIGHTS_WITHOUT_OPPONENT, ICP_SCALE_FACTOR

from .timing import TIMING_WORD, get_timing_word_multiplier, TIMING_WINDOW, PHASE_SURVIVAL, FLOAT_TRIGGER_PROB, FLOAT_TEXT_PATTERNS

from .frequency_quality import SPELL_SPEED, QUALITY, AND_COMPACT_PENALTY, FREQUENCY, SOURCE_LOCATION, OPPONENT_ZONE_PREFERENCE

from .opponent_estimates import OPPONENT_REMOVAL_EXPECTED_TURN, MONSTER_NATURAL_SURVIVAL, LEAVE_FIELD_PROB, OPPONENT_ATK_ESTIMATES, OPPONENT_DEF_ESTIMATE, ZONE_OCCUPANCY_PROBS

from .atom_values import ATOM_BASE_VALUES

from .lock_penalties import SELF_LOCK_PENALTIES, FIELD_STATE_CONSTRAINT_PENALTIES, DURATION_MODIFIERS, DURATION_PENALTY_MODIFIERS, TIMING_MODIFIERS

from .stat_norm import ATK_NORM, DEF_NORM, LEVEL_NORMALIZATION, LEVEL_NORM, STAT_EXPECT, EXPECTED_STATS_BY_LEVEL

from .ti_trigger import TI_TRIGGER_PROBABILITY, TI_PRECISION_DISCOUNT, TI_TIMING_MODIFIER, PROACTIVE_TRIGGERS, DEFAULT_PROACTIVE_CORRECTION, GENERIC_GY_THREAT_LEVELS

from .pendulum import PENDULUM_PLACEMENT_ISD, PENDULUM_MATCHUP_FACTOR_BASE, PENDULUM_S_T_REMOVAL_FACTOR, PENDULUM_GENERIC_REMOVAL_FACTOR, PENDULUM_MAX_G_DRAW_PENALTY

from .threshold_estimates import estimate_tributes_for_threshold, LP_DAMAGE_THRESHOLDS, RETURN_TO_DECK_POSITION_MODIFIERS

from .link_probability import estimate_linked_probability, estimate_mutual_linked_probability, estimate_P_linked, estimate_P_mutual_linked, estimate_P_extra_linked, DIAGONAL_ARROWS

from .trigger_subject_location import TRIGGER_SUBJECT_TIMING_MODIFIERS, TRIGGER_SUBJECT_SURPRISE_PREMIUM, DEFAULT_LOCATION_PROBS, NAMED_CARD_LOCATION_PROB, SUMMON_ORIGIN_FIELD_PRESENCE

from .state_material_estimates import estimate_P_state, estimate_P_material

from .constraint_misc import TRIGGER_CONSTRAINT, ZERO_SELF_RESTRICTION_THRESHOLD, DEFAULT_HANDTRAP_RATE, DEFAULT_BOARD_BREAKER_RATE, MONSTER_AVERAGE_FIELD_TURNS, AVERAGE_DUEL_TURNS

from .compat import estimate_variable_cost


# 后向兼容: 从 utils / parser.regex_library 重导出 (原文件 L419/L425)
from utils import expected_uses_per_turn, resolve_unknown_atk  # noqa: F401
from parser.regex_library import REGEX_ZH, REGEX_EN, REGEX_JP, get_regex  # noqa: F401
