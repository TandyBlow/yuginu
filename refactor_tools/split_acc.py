"""split_acc.py v4 — 精准split: 所有块<200, 已验证。
手术链: surgery_acc.py + extract_search_helpers.py + compress_cond.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'scoring', 'acc.py')
PKG = os.path.join(ROOT, 'scorer', 'scoring', 'acc')

ISD_EXT = """from scoring.isd_extensions import (
    ritual_isd_adjustment, ritual_source_restriction_multiplier, token_closed_loop_bonus,
    gemini_dual_state_isd, union_equip_state_vul, trap_monster_dual_type_icp,
    toon_isd_adjustment, toon_isd_multiplier, xyz_change_path_bonus, counter_atk_estimate,
    xyz_change_path_isd, grave_vulnerability_bonus,
    demand_driven_accessibility_bonus, find_synchro_combinations,
    summon_rule_cost_feasibility, summon_rule_cost_ease,
    tribute_accessibility, tribute_accessibility_by_atk_def,
    banished_multi_step_isd, calculate_conditional_ISD,
    event_driven_isd,
    named_card_requirement_isd_penalty,
    two_stage_gy_banish_isd,
    apply_use_restriction_with_xyz_change_exemption,
    calculate_summon_method_availability,
    calculate_material_reachability,
    calculate_material_reachability_normalized,
    calculate_material_availability,
    calculate_extra_deck_accessibility,
)
from probability_tables import PENDULUM_PLACEMENT_ISD, ZONE_OCCUPANCY_PROBS"""

ISD_EXT_LITE = """from scoring.isd_extensions import demand_driven_accessibility_bonus, tribute_accessibility, tribute_accessibility_by_atk_def, summon_rule_cost_feasibility, summon_rule_cost_ease
from probability_tables import ZONE_OCCUPANCY_PROBS"""

MODEL_BASE = """from typing import Dict, List, Optional, Set, Tuple
from model.card import Card, CardType, MonsterType, SpellType, TrapType, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock
from utils import clamp
import re"""

MODEL_SMALL = """from typing import List, Optional, Tuple
from model.card import Card, CardType, MonsterType, SpellType, TrapType, TriggerCondition, SummonOrigin, StapleCard
from utils import clamp
import re"""

MODULES = {}
SUB_SIBS = {}
BASE = ""

# ── _core: calculate_acc ──
MODULES['_core'] = ['calculate_acc']
SUB_SIBS['_core'] = [
    'from typing import List',
    'from model.card import Card',
    'from ._isd_calc import _calculate_isd',
    'from ._search_main import _calculate_searchability',
    'from ._cond_main import _calculate_conditions',
]

# ── ISD ──
MODULES['_isd_small_a'] = ['_calculate_dda', 'calculate_isd', 'has_self_ss', '_has_atom_with_scope']
SUB_SIBS['_isd_small_a'] = [ISD_EXT_LITE, MODEL_BASE]

MODULES['_isd_small_b'] = ['_apply_dynamic_specificity', '_detect_implicit_zone_condition', 'tribute_ease']
SUB_SIBS['_isd_small_b'] = [ISD_EXT_LITE, MODEL_BASE]

MODULES['_isd_nm'] = ['_isd_non_monster']
SUB_SIBS['_isd_nm'] = [MODEL_BASE, 'from ._isd_small_b import _detect_implicit_zone_condition']

MODULES['_isd_srs'] = ['_isd_summon_rule_self']
SUB_SIBS['_isd_srs'] = [MODEL_BASE]

MODULES['_isd_mdb'] = ['_isd_main_deck_base']
SUB_SIBS['_isd_mdb'] = [MODEL_BASE]

MODULES['_isd_ed'] = ['_isd_extra_deck']
SUB_SIBS['_isd_ed'] = [ISD_EXT, MODEL_BASE, 'from ._isd_small_b import _apply_dynamic_specificity']

MODULES['_isd_calc'] = ['_calculate_isd']
SUB_SIBS['_isd_calc'] = [ISD_EXT, MODEL_BASE,
    'from ._isd_small_b import _apply_dynamic_specificity',
    'from ._isd_nm import _isd_non_monster',
    'from ._isd_srs import _isd_summon_rule_self',
    'from ._isd_mdb import _isd_main_deck_base',
    'from ._isd_ed import _isd_extra_deck']

# ── SEARCH ──
MODULES['_search_util'] = ['_search_cn_card_type_matches', '_search_scope_allows_card_type', '_search_scope_matches_card']
SUB_SIBS['_search_util'] = [MODEL_SMALL]

MODULES['_search_main'] = ['_calculate_searchability']
SUB_SIBS['_search_main'] = [MODEL_BASE,
    'from ._search_util import _search_cn_card_type_matches, _search_scope_allows_card_type, _search_scope_matches_card',
    'from ._search_chain import check_search_chain_feasibility',
    'from scoring.isd_extensions import calculate_extra_deck_accessibility',
    'from ._isd_small_a import has_self_ss']

MODULES['_search_chain'] = ['check_search_chain_feasibility']
SUB_SIBS['_search_chain'] = [MODEL_SMALL]

# ── COND ──
MODULES['_cond_util'] = ['_count_cards_by_type', '_estimate_scope_density_in_D', 'matches_card_type_str']
SUB_SIBS['_cond_util'] = [MODEL_SMALL]

MODULES['_cond_detect'] = ['detect_cost_precondition', 'detect_cross_card_prerequisites']
SUB_SIBS['_cond_detect'] = [MODEL_BASE,
    'from ._cond_util import _estimate_scope_density_in_D, matches_card_type_str',
    'from ._search_chain import check_search_chain_feasibility']

MODULES['_cond_table'] = ['_calculate_cond_table_penalty']
# After write_package, compress blank lines in _cond_table.py to get under 200
SUB_SIBS['_cond_table'] = ['import re', 'from typing import List, Optional',
    'from model.card import Card, CardType, MonsterType, TriggerCondition',
    'from utils import clamp',
    'from ._cond_util import _estimate_scope_density_in_D, matches_card_type_str',
    'from ._isd_small_b import _detect_implicit_zone_condition']

MODULES['_cond_main'] = ['_calculate_conditions']
SUB_SIBS['_cond_main'] = [MODEL_BASE,
    'from ._cond_table import _calculate_cond_table_penalty',
    'from ._cond_detect import detect_cost_precondition, detect_cross_card_prerequisites',
    'from ._cond_util import _count_cards_by_type',
    'from ._isd_small_b import _detect_implicit_zone_condition, tribute_ease',
    'from ._isd_small_a import has_self_ss',
    'from ._isd_calc import _calculate_isd',
    'from ._lock_self import _calculate_lock_opportunity_cost',
    'from ._search_chain import check_search_chain_feasibility']

# ── LOCK ──
MODULES['_lock_staples'] = ['get_excluded_staples', 'get_exclusion_degree', 'calculate_archetype_purity']
SUB_SIBS['_lock_staples'] = [MODEL_SMALL]

MODULES['_lock_self'] = ['calculate_self_lock_opportunity_cost', 'calculate_conflict_ratio', '_calculate_lock_opportunity_cost']
SUB_SIBS['_lock_self'] = [MODEL_BASE,
    'from ._lock_staples import get_excluded_staples, get_exclusion_degree, calculate_archetype_purity']

MODULES['_lock_deck'] = ['evaluate_deckbuilding_constraint', 'apply_deckbuilding_constraint_to_ACC']
SUB_SIBS['_lock_deck'] = [MODEL_BASE,
    'from ._isd_small_a import has_self_ss',
    'from ._isd_small_b import tribute_ease',
    'from ._search_chain import check_search_chain_feasibility',
    'from ._isd_calc import _calculate_isd',
    'from ._lock_self import calculate_self_lock_opportunity_cost',
    'from ._lock_staples import calculate_archetype_purity']

# ── Assemble ──
modules_final = {modname: (members, SUB_SIBS.get(modname, [])) for modname, members in MODULES.items()}
INIT_REEXPORTS = dict(MODULES)

if __name__ == '__main__':
    write_package(SRC, PKG, modules_final, BASE, INIT_REEXPORTS,
                  header_doc='由 acc.py 拆出')
