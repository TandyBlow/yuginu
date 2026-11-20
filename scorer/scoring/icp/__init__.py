"""icp — 拆分包, 公开面保持不变。"""


from ._constants import TRIGGER_SOURCE_SELF_EXCLUDED_MULTIPLIER, TARGET_SCOPE_SELF_EXCLUDED_MULTIPLIER, opponent_self_select_patterns, _COST_EVENT_TO_COMMON_TRIGGERS

from ._factors import compute_self_select_discount, diminishing_factor, removal_diminishing_factor, _marginal_factor_recover

from ._body_stats import adjust_ignore_summon_cond_bonus, dynamic_body_baseline, _calculate_battle_stat_icp

from ._effect_icp_core import calculate_effect_icp

from ._frequency import _aggregate_frequency
from ._cost_as_effect_detect import _detect_cost_as_effect

from ._timing import _get_timing_window

from ._quality import _calculate_quality, _calculate_source
from ._cost import _calculate_cost_penalty, estimate_db_delta_from_ss_upgrade, estimate_vul_improvement, estimate_combat_value_gain

from ._shared_resource import SharedResourcePool, detect_shared_resource_pools, _shared_resource_penalty, apply_shared_resource_penalty

from ._restriction import _resource_conversion_bonus, _cross_effect_constraint_penalty
from ._self_destruct import _post_success_self_destruct_cost, _self_destruct_design_cost

from ._meta_value import calculate_meta_effect_value, _persistence_factor
from ._meta_reachability import effect_can_be_useful_in_opponent_turn, calculate_reachability

from ._meta_synergy import _calc_meta_effect_synergy, calculate_meta_effect_synergy, _calc_meta_effect_synergy_non_passive_meta_grant, parse_meta_effect_grant, _meta_effect_grant_bonus, scope_matches

from ._scope_match import _scope_condition_matches_card, match_single_scope, matches, matches_group

from ._shared_opt import _detect_stat_replacement

from ._post_destruct import _check_post_destruct_synergy

from ._named_util import compute_base_ICP, infer_required_location

from ._named_scope import effect_named_card_available, named_card_slot_cost
from ._named_recompute import recompute_deckbuilding_availability_from_deck

from ._synergy_bonuses import _self_enabling_chain_bonus, _cost_reuse_bonus

from ._cost_as_effect import apply_cost_as_effect_modifications

from ._core import calculate_icp

from ._raw import get_effect_icp_raw, icp_to_raw

