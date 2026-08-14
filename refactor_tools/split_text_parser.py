"""split_text_parser.py — 把 parser/text_parser.py 切成 text_parser/ 包（最终版）。

Post-surgery: _extract_material_requirement 754→99, _strip_preamble 290→9.
尚超200: _parse_single_effect(592), _segment_text(211), _PREAMBLE_PATTERNS(278-data).

策略: ~15 模块, 尽量<200。_effect, _segment_text, _patterns 接受暂超, 后续收尾。
跨模块引用用显式 from ._mod import name。

公开面: from parser.text_parser import segment_effects
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'text_parser.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'text_parser')

# ---- common imports for cross-module references ----
# These go as additional sibling imports in each module
IMPORT_T = 'T = TriggerCondition  # shorthand'

CROSS_CORE = """
from ._text_utils import _normalize_newlines, _filter_psct_notes
from ._preamble import _strip_preamble
from ._cardname_freq import _extract_cardname_frequency
from ._selective_opt import _extract_selective_hard_opt, _apply_selective_hard_opt
from ._segment_text import _segment_text
from ._parse_choose_one import _parse_choose_one
from ._parse_bullets import _parse_bullets
from ._parse_numbered import _parse_numbered
from ._effect import _parse_single_effect
from ._material import _extract_material_requirement
from ._activation_source import _extract_activation_source
from ._detect_stat import _detect_stat_resolution_path
from ._segment_eff import _segment_effect_text
from ._cardlevel_use import _extract_cardlevel_use_restriction
"""

CROSS_SEGMENT_EFF = """
from ._cardlevel_use import _extract_cardlevel_use_restriction
from ._text_utils import _filter_psct_notes, _normalize_newlines
from ._preamble import _strip_preamble
from ._cardname_freq import _extract_cardname_frequency
from ._material import _extract_material_requirement
from ._segment_text import _segment_text
from ._effect import _parse_single_effect
"""

CROSS_SEGMENT_TEXT = """
from ._parse_choose_one import _parse_choose_one
from ._parse_bullets import _parse_bullets
from ._parse_numbered import _parse_numbered
from ._effect import _parse_single_effect
"""

CROSS_EFFECT = """
from ._post_amplification import extract_amplification_condition, extract_conditional_amplification
from ._post_meta import _default_meta_base_value
"""

CROSS_PARSE_BULLETS = """
from ._parse_numbered import _parse_numbered
from ._effect import _parse_single_effect
"""

CROSS_PARSE_CHOOSE_ONE = """
from ._parse_numbered import _parse_numbered
"""

CROSS_MATERIAL = """
from ._mat_xyz import __extract_material_xyz
from ._mat_link import __extract_material_link
from ._mat_link_variants import __extract_material_link_variants
from ._mat_synchro import __extract_material_synchro
from ._mat_fusion import __extract_material_fusion
from ._mat_other import __extract_material_other
"""

# ---- module assignments ----
M_CORE = ['T', 'segment_effects']
M_DETECT_STAT = ['_detect_stat_resolution_path']
M_SEGMENT_EFF = ['_segment_effect_text']
M_CARDLEVEL_USE = ['_extract_cardlevel_use_restriction']
M_TEXT_UTILS = ['_normalize_newlines', '_filter_psct_notes']
M_PREAMBLE = ['_strip_preamble']
M_CARDNAME_FREQ = ['_extract_cardname_frequency']
M_SELECTIVE_OPT = ['_extract_selective_hard_opt', '_apply_selective_hard_opt']
M_SEGMENT_TEXT = ['_segment_text']
M_PARSE_CHOOSE_ONE = ['_parse_choose_one']
M_PARSE_BULLETS = ['_parse_bullets']
M_PARSE_NUMBERED = ['_parse_numbered']
M_EFFECT = ['_parse_single_effect']
M_ACTIVATION_SOURCE = ['_extract_activation_source']
M_POST_AMPLIFICATION = ['extract_amplification_condition', 'extract_conditional_amplification',
                         '_detect_conditional_amplification']
M_POST_META = ['_default_meta_base_value']
M_MATERIAL = ['_extract_material_requirement']
M_MAT_FUSION_HELPERS = ['_extract_fusion_material2', '_compute_segment_specificity']
M_MAT_XYZ = ['__extract_material_xyz']
M_MAT_LINK = ['__extract_material_link']
M_MAT_LINK_VARIANTS = ['__extract_material_link_variants']
M_MAT_SYNCHRO = ['__extract_material_synchro']
M_MAT_FUSION = ['__extract_material_fusion']
M_MAT_OTHER = ['__extract_material_other']
M_PATTERNS = ['_PREAMBLE_PATTERNS']

# ---- sibling imports per module ----
PARSER_IMPORTS = """
from parser.trigger_detector import (
    detect_trigger, detect_rule_declaration,
    spell_speed, timing_word, is_mandatory, is_quick_effect,
    frequency, targeting, trigger_constraint,
    build_compound_trigger, build_alternative_trigger,
    parse_effect_parts, classify_trigger_subject,
    restriction_duration,
)
from parser.atom_extractor import extract_atoms
from parser.scope_extractor import extract_scope
from parser.cost_extractor import extract_costs
from parser.lock_extractor import extract_locks
from parser.legacy_parser import apply_legacy_fallback
from parser.meta_effect_detector import detect_passive_meta_grant
"""

SIB_CORE = [CROSS_CORE + PARSER_IMPORTS]
SIB_DETECT_STAT = []
SIB_SEGMENT_EFF = [CROSS_SEGMENT_EFF + PARSER_IMPORTS]
SIB_CARDLEVEL_USE = []
SIB_TEXT_UTILS = []
SIB_PREAMBLE = ['from ._patterns import _PREAMBLE_PATTERNS']
SIB_CARDNAME_FREQ = []
SIB_SELECTIVE_OPT = []
SIB_SEGMENT_TEXT = [CROSS_SEGMENT_TEXT]
SIB_PARSE_CHOOSE_ONE = [CROSS_PARSE_CHOOSE_ONE]
SIB_PARSE_BULLETS = [CROSS_PARSE_BULLETS + '\nfrom parser.atom_extractor import extract_atoms']
SIB_PARSE_NUMBERED = []
SIB_EFFECT = [CROSS_EFFECT + PARSER_IMPORTS]
SIB_ACTIVATION_SOURCE = []
# _post_amplification needs parser externals for extract_conditional_amplification
SIB_POST_AMPLIFICATION = ['\nfrom parser.atom_extractor import extract_atoms\nfrom probability_tables import estimate_P_material']
SIB_POST_META = []
SIB_MATERIAL = [CROSS_MATERIAL]
SIB_MAT_FUSION_HELPERS = []
SIB_MAT_XYZ = []
SIB_MAT_LINK = []
SIB_MAT_LINK_VARIANTS = []
SIB_MAT_SYNCHRO = []
SIB_MAT_FUSION = []
SIB_MAT_OTHER = []
SIB_PATTERNS = []

# ---- base imports ----
BASE = """import re
from typing import Dict, List, Optional
from model.card import (
    Card, CardType, MonsterType, SpellType, Effect, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,
    ScopeCondition,
    SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType,
    MaterialRequirement,
)
T = TriggerCondition  # shorthand
"""

MODULES = {
    '_core': (M_CORE, SIB_CORE),
    '_detect_stat': (M_DETECT_STAT, SIB_DETECT_STAT),
    '_segment_eff': (M_SEGMENT_EFF, SIB_SEGMENT_EFF),
    '_cardlevel_use': (M_CARDLEVEL_USE, SIB_CARDLEVEL_USE),
    '_text_utils': (M_TEXT_UTILS, SIB_TEXT_UTILS),
    '_preamble': (M_PREAMBLE, SIB_PREAMBLE),
    '_cardname_freq': (M_CARDNAME_FREQ, SIB_CARDNAME_FREQ),
    '_selective_opt': (M_SELECTIVE_OPT, SIB_SELECTIVE_OPT),
    '_segment_text': (M_SEGMENT_TEXT, SIB_SEGMENT_TEXT),
    '_parse_choose_one': (M_PARSE_CHOOSE_ONE, SIB_PARSE_CHOOSE_ONE),
    '_parse_bullets': (M_PARSE_BULLETS, SIB_PARSE_BULLETS),
    '_parse_numbered': (M_PARSE_NUMBERED, SIB_PARSE_NUMBERED),
    '_effect': (M_EFFECT, SIB_EFFECT),
    '_activation_source': (M_ACTIVATION_SOURCE, SIB_ACTIVATION_SOURCE),
    '_post_amplification': (M_POST_AMPLIFICATION, SIB_POST_AMPLIFICATION),
    '_post_meta': (M_POST_META, SIB_POST_META),
    '_material': (M_MATERIAL, SIB_MATERIAL),
    '_mat_fusion_helpers': (M_MAT_FUSION_HELPERS, SIB_MAT_FUSION_HELPERS),
    '_mat_xyz': (M_MAT_XYZ, SIB_MAT_XYZ),
    '_mat_link': (M_MAT_LINK, SIB_MAT_LINK),
    '_mat_link_variants': (M_MAT_LINK_VARIANTS, SIB_MAT_LINK_VARIANTS),
    '_mat_synchro': (M_MAT_SYNCHRO, SIB_MAT_SYNCHRO),
    '_mat_fusion': (M_MAT_FUSION, SIB_MAT_FUSION),
    '_mat_other': (M_MAT_OTHER, SIB_MAT_OTHER),
    '_patterns': (M_PATTERNS, SIB_PATTERNS),
}

INIT_REEXPORTS = {
    '_core': ['segment_effects'],
}

INIT_EXTRA = """
from model.card import TriggerCondition
T = TriggerCondition  # shorthand
"""

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 text_parser.py 拆出')

    init_path = os.path.join(PKG, '__init__.py')
    with open(init_path, encoding='utf-8') as f:
        content = f.read()
    content = content.replace(
        '"""parser/text_parser',
        INIT_EXTRA + '\n"""parser/text_parser'
    )
    with open(init_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("  __init__.py: added T re-export")
