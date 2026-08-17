"""syn — 拆分包, 公开面保持不变。"""


from ._constants import _CORE_ROLES, _OTHER_ROLE_SCORES, _ATOM_TO_TRIGGER_MAP, _TRIGGER_INHERENT_SPECIFICITY, _TRIGGER_SCOPE_SPECIFICITY_BONUS

from ._roles_core import classify_roles_full, _classify_core_roles

from ._roles_aux import _classify_aux_roles

from ._roles_material import _classify_material_roles

from ._scope_match import _scope_matches, _scope_condition_matches_card, _trigger_source_scope_matches, _card_in_atom_scope, _get_atom_scope_specificity, _atom_produces_event

from ._ti import _calc_ti

from ._to import _calc_to

from ._ns import _calc_ns

from ._role_counts import _count_cards_with_role, count_cards_with_role, count_synchro_in_D, count_cards_triggered_by_mill

from ._role_quality import _assess_searcher_quality, _assess_endboard_quality, _assess_breaker_quality, _assess_generic_role_quality, _has_self_constraint_trigger

from ._role_score_core import _calc_role_score, _covers_other_monsters, _score_core_roles

from ._role_score_r9 import _score_r9_r12, _score_r13_r16

from ._role_score_extra import _score_generic_material_fodder, _score_sacrifice_outlet, _apply_flat_other_roles

from ._role_score_bonus import _calc_soft_endboard_bonus, _calc_passive_lock_bonus, _calc_event_summon_bonus, _calc_endboard_coverage

from ._role_score_fusion import _score_fusion_payout, _score_link_climber

from ._role_score_tribute import _score_tribute_fodder

from ._trait_core import _calc_trait_synergy, _extract_delta_level, _trait_overlap_core

from ._trait_bonus import _trait_archetype_synergy_bonus, _trait_apply_scarcity_bonus, _trait_apply_ability_tag_penalty

from ._trait_penalty import _trait_apply_field_cycle_penalty, _trait_apply_lone_attacker_discount

from ._trait_reference import _trait_named_reference_synergy, _populate_reference_graph_edges

from ._causal_role import detect_causal_role, estimate_dependency_severity, estimate_supporter_scope, estimate_condition_satisfaction

from ._synergy_asymmetry import calculate_synergy_asymmetry, calc_ability_tag_contradiction_penalty, count_cards_in_D_needing_combo

from ._cost_synergy import _populate_cost_synergy_rebate, _calc_cost_synergy_bonus, calculate_cost_synergy_bonus, _calc_pendulum_scale_synergy

from ._deck_density import _compute_density_metrics

from ._deck_strategy import classify_deck_strategy

from ._ti_matching import atom_matches_trigger, get_effect_value, get_trigger_probability, get_effect_raw_value, scope_matches_card

from ._cost_ti_bridge import cost_matches_trigger, trigger_matches_cost_event, violates_cost_event_constraint

from ._cost_ti_locations import get_scope_locations, get_cost_target_location, extract_target_card_info_from_cost, effect_uses_location_as_source, scope_matches_target_card

from ._cost_ti_util import estimate_expected_targets, calculate_reachability_for_target, calculate_active_utilization_synergy

from ._cost_ti_score import get_cost_ti_events, calculate_cost_ti_score

from ._reveal_dependency import _calc_reveal_dependency_synergy

from ._orchestrator import calculate_syn, _sigmoid_scale

