"""split_legacy_parser.py — 把 parser/legacy_parser.py 切成 legacy_parser/ 包。

分组(按职责):
- cost_detect: COST_VERB_PATTERNS + _is_match_inside_quotes + detect_legacy_cost_need
  (cost 动词表 + cost 回退判定的核心逻辑)
- parse_apply: legacy_parse_cost_effect + legacy_is_mandatory + apply_legacy_fallback
  (cost 句子切分 + is_mandatory + 对 Effect 应用回退)

跨模块依赖:
- parse_apply 的 legacy_parse_cost_effect 使用 COST_VERB_PATTERNS → from .cost_detect import COST_VERB_PATTERNS
- parse_apply 的 apply_legacy_fallback 调用 detect_legacy_cost_need → from .cost_detect import detect_legacy_cost_need
(legacy_is_mandatory 与 legacy_parse_cost_effect 同在 parse_apply, 无需 sibling import)

公开面保持不变: __init__.py 重新导出 COST_VERB_PATTERNS / legacy_parse_cost_effect /
legacy_is_mandatory / apply_legacy_fallback / detect_legacy_cost_need。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'legacy_parser.py')
PKG = os.path.join(ROOT, 'scorer', 'parser', 'legacy_parser')

BASE = (
    "import re\n"
    "from model.card import Card, Effect, TriggerCondition, CostAtom\n"
)

# parse_apply 需要从 cost_detect 获取 COST_VERB_PATTERNS 与 detect_legacy_cost_need
PA = ['from .cost_detect import COST_VERB_PATTERNS, detect_legacy_cost_need']

MODULES = {
    'cost_detect': (
        ['COST_VERB_PATTERNS', '_is_match_inside_quotes', 'detect_legacy_cost_need'],
        []),
    'parse_apply': (
        ['legacy_parse_cost_effect', 'legacy_is_mandatory', 'apply_legacy_fallback'],
        PA),
}

INIT_REEXPORTS = {
    'cost_detect': ['COST_VERB_PATTERNS', 'detect_legacy_cost_need'],
    'parse_apply': ['legacy_parse_cost_effect', 'legacy_is_mandatory', 'apply_legacy_fallback'],
}

INIT_SIDE_EFFECTS = []

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS, INIT_SIDE_EFFECTS,
                  header_doc='由 legacy_parser.py 拆出')
