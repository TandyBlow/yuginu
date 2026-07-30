"""split_text_parser_v2.py — 终极版: 按调用亲和度分 ~14 模块, 手动精确导入。

经过多次尝试, 最稳定的方案: 中等粒度模块(每个1-4个函数), 手动维护精确的兄弟导入。
接受 _effect(592), _segment_text(211), _patterns(279-data), _mat_synchro(201) 暂超200,
后续手术收尾。

调用图分析:
- segment_effects 被外部调用, 内部调用几乎所有其他函数
- _segment_effect_text 调用 text_utils, preamble, cardname_freq, material, segment_text, select, effect
- _segment_text 调用 parse_choose_one, parse_bullets, parse_numbered, effect
- _parse_bullets 调用 parse_numbered, effect, extract_atoms
- _parse_single_effect 调用 post_amplification, post_meta, activation, 很多 parser externals
- material helpers 互相独立, 被 _extract_material_requirement 调用

模块分组(按调用亲和度, 减少跨模块调用):
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'text_parser.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'text_parser')

# === Base imports ===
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

# === Parser-level imports (used by multiple modules) ===
PARSER_IMP = """from parser.trigger_detector import (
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

# === Module definitions: (module_name, [blocks], [sibling_imports]) ===

MODULES = [
    # _core: segment_effects entry point + its direct pipeline helpers
    ('_core', ['T', 'segment_effects', '_detect_stat_resolution_path',
               '_segment_effect_text', '_extract_cardlevel_use_restriction'], [
        PARSER_IMP,
        'from ._text_utils import _normalize_newlines, _filter_psct_notes',
        'from ._preamble import _strip_preamble',
        'from ._freq import _extract_cardname_frequency, _extract_selective_hard_opt, _apply_selective_hard_opt',
        'from ._segment_group import _segment_text',
        'from ._effect import _parse_single_effect',
        'from ._material import _extract_material_requirement',
        'from ._post_activation import _extract_activation_source',
    ]),

    # _text_utils: small text normalization helpers (no cross-calls)
    ('_text_utils', ['_normalize_newlines', '_filter_psct_notes'], []),

    # _preamble: stripped preamble (+ depends on _patterns)
    ('_preamble', ['_strip_preamble'], [
        'from ._patterns import _PREAMBLE_PATTERNS',
    ]),

    # _freq: frequency/selective opt extraction
    ('_freq', ['_extract_cardname_frequency', '_extract_selective_hard_opt',
               '_apply_selective_hard_opt'], []),

    # _segment_group: text→effects segmentation
    ('_segment_group', ['_segment_text', '_parse_choose_one',
                         '_parse_bullets', '_parse_numbered'], [
        'from ._effect import _parse_single_effect',
        'from parser.atom_extractor import extract_atoms',
    ]),

    # _effect: single effect parsing (MASSIVE, ~592 lines, needs follow-up surgery)
    ('_effect', ['_parse_single_effect'], [
        PARSER_IMP,
        'from ._post_amplification import extract_amplification_condition, extract_conditional_amplification',
        'from ._post_meta import _default_meta_base_value',
        'from ._post_activation import _extract_activation_source',
    ]),

    # _post_activation: activation source extraction
    ('_post_activation', ['_extract_activation_source'], []),

    # _post_amplification: conditional amplification extraction
    ('_post_amplification', ['extract_amplification_condition',
                              'extract_conditional_amplification',
                              '_detect_conditional_amplification'], [
        'from parser.atom_extractor import extract_atoms',
        'from probability_tables import estimate_P_material',
    ]),

    # _post_meta: meta effect base value
    ('_post_meta', ['_default_meta_base_value'], []),

    # _material: material requirement extraction (+ calls helpers)
    ('_material', ['_extract_material_requirement', '_extract_fusion_material2',
                   '_compute_segment_specificity'], [
        'from ._mat_xyz import __extract_material_xyz',
        'from ._mat_link import __extract_material_link',
        'from ._mat_link_variants import __extract_material_link_variants',
        'from ._mat_synchro import __extract_material_synchro',
        'from ._mat_fusion import __extract_material_fusion',
        'from ._mat_other import __extract_material_other',
    ]),

    # Individual material helpers (independent, each <200)
    ('_mat_xyz', ['__extract_material_xyz'], []),
    ('_mat_link', ['__extract_material_link'], []),
    ('_mat_link_variants', ['__extract_material_link_variants'], []),
    ('_mat_synchro', ['__extract_material_synchro'], []),  # 201 lines, borderline
    ('_mat_fusion', ['__extract_material_fusion'], []),
    ('_mat_other', ['__extract_material_other'], []),

    # _patterns: preamble regex patterns (data, 279 lines)
    ('_patterns', ['_PREAMBLE_PATTERNS'], []),
]

# Convert to write_package format
mod_dict = {}
init_reexports = {}
for modname, members, siblings in MODULES:
    mod_dict[modname] = (members, siblings)
    if modname == '_core':
        init_reexports[modname] = ['segment_effects']

if __name__ == '__main__':
    write_package(SRC, PKG, mod_dict, BASE, init_reexports,
                  header_doc='由 text_parser.py 拆出')

    # Add T re-export to __init__.py
    init_path = os.path.join(PKG, '__init__.py')
    with open(init_path, encoding='utf-8') as f:
        content = f.read()
    content = content.replace(
        '"""parser/text_parser',
        '\nfrom model.card import TriggerCondition\nT = TriggerCondition  # shorthand\n\n"""parser/text_parser'
    )
    with open(init_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("  __init__.py: added T re-export")
