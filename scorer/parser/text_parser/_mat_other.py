"""_mat_other — 由 text_parser.py 拆出"""

import re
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

def __extract_material_other(text: str):
    # ---- 7. 召唤起源约束素材行（P56-FIX-6/ARCH-1） ----
    # 格式: 从额外卡组特殊召唤/从手卡特殊召唤/仪式召唤的怪兽[×N][以上]
    m = re.match(
        r'^(从额外卡组特殊召唤|从手卡特殊召唤|仪式召唤)的怪兽'
        r'(?:[×x](\d+))?'
        r'(以上)?',
        text, re.MULTILINE
    )
    if m:
        source_type = m.group(1)
        count = int(m.group(2)) if m.group(2) else 1
        max_count = None if m.group(3) else count
        _origin_map = {
            '从额外卡组特殊召唤': 'FROM_EXTRA_DECK',
            '从手卡特殊召唤': 'FROM_HAND',
            '仪式召唤': 'RITUAL_SUMMONED',
        }
        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=count,
            max_count=max_count,
            monsters_only=True,
            summon_origin_constraints=[
                ScopeCondition(scope_type="SUMMON_ORIGIN", value=_origin_map[source_type])
            ],
        )
        return req

    # ---- 8. 通用等级合计约束素材行（P9修复·非同步类型） ----
    # 格式: 等级合计N(以上|以下)的? [前缀]怪兽N只 (链接/融合素材)
    m = re.match(
        r'^等级合计(\d+)'
        r'(以上|以下)?'
        r'的?'
        r'(?:([\u4e00-\u9fff]+)族)?'
        r'(?:([\u4e00-\u9fff]+)属性)?'
        r'(?:「([^」]+)」)?'
        r'怪兽(\d+)只'
        r'(以上)?',
        text, re.MULTILINE
    )
    if m:
        level_val = int(m.group(1))
        level_suffix = m.group(2)
        if level_suffix == '以上':
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_GE
        elif level_suffix == '以下':
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_LE
        else:
            rel_type = RelationalConstraintType.RELATION_LEVEL_SUM_EQ

        min_count = int(m.group(6))
        max_count = None if m.group(7) else min_count

        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=min_count,
            max_count=max_count,
            monsters_only=True,
        )
        req.relational_constraints.append(RelationalConstraint(constraint_type=rel_type, sum_value=level_val))

        if m.group(3):
            req.race_restriction = m.group(3)
        if m.group(4):
            req.attribute_restriction = m.group(4)
        if m.group(5):
            req.archetype_restriction = m.group(5)
        return req

# === surgery extraction: preamble patterns ===
