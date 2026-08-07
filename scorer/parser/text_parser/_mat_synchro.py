"""_mat_synchro — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, CardType, SpellType, Effect, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,
    ScopeCondition, SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType, MaterialRequirement,
)
from database.card_db import TYPE_SYNCHRO, TYPE_FUSION, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL, TYPE_PENDULUM
T = TriggerCondition  # shorthand

def __extract_material_synchro(text: str):
    """提取同调素材行。支持标准和等级合计前缀两种格式。"""
    # ---- 3. 同调素材行 ----
    # 格式: [种族][属性][「字段」][怪兽类型]调整＋...
    m = re.match(
        r'^(?:([一-鿿]+)族)?'
        r'(?:([一-鿿]+)属性)?'
        r'(?:「([^」]+)」)?'
        r'(?:([一-鿿]+)怪兽)?'
        r'调整[^＋+]*[＋+](.+)',
        text, re.MULTILINE
    )
    if m:
        req = MaterialRequirement(
            description=m.group(0).strip(), min_count=2,
            requires_tuner=True, requires_non_tuner=True, monsters_only=True,
        )
        if m.group(1):
            req.race_restriction = m.group(1)
        if m.group(2):
            req.attribute_restriction = m.group(2)
        if m.group(3):
            req.archetype_restriction = m.group(3)
        if m.group(4):
            monster_type_str = m.group(4)
            type_map = {
                '同调': TYPE_SYNCHRO, '融合': TYPE_FUSION, '超量': TYPE_XYZ,
                '链接': TYPE_LINK, '灵摆': TYPE_PENDULUM, '仪式': TYPE_RITUAL,
            }
            for kw, type_bit in type_map.items():
                if kw in monster_type_str:
                    req.required_monster_card_type = type_bit
                    if type_bit & (TYPE_SYNCHRO | TYPE_FUSION | TYPE_XYZ | TYPE_LINK):
                        req.requires_extra_deck_monster = True
                        req.extra_deck_material_count += 1
                    break
        # 解析调整以外部分（捕获组5）
        after = m.group(5)
        count_m = re.search(r'(\d+)只(以上)?', after)
        if count_m:
            non_tuner_count = int(count_m.group(1))
            req.min_count = 1 + non_tuner_count
            req.max_count = None if count_m.group(2) else req.min_count
        arch_m = re.search(r'「([^」]+)」', after)
        if arch_m and not req.archetype_restriction:
            req.archetype_restriction = arch_m.group(1)
        for kw, type_bit in [('同调怪兽', TYPE_SYNCHRO), ('融合怪兽', TYPE_FUSION),
                              ('超量怪兽', TYPE_XYZ), ('链接怪兽', TYPE_LINK),
                              ('灵摆怪兽', TYPE_PENDULUM), ('仪式怪兽', TYPE_RITUAL)]:
            if kw in after and req.required_monster_card_type == 0:
                req.required_monster_card_type = type_bit
                if type_bit & (TYPE_SYNCHRO | TYPE_FUSION | TYPE_XYZ | TYPE_LINK):
                    req.requires_extra_deck_monster = True
                    req.extra_deck_material_count += 1
                break
        if '包含调整的怪兽' in after or '包含调整' in after:
            req.at_least_one_must_match = 'ABILITY("TUNER")'
        race_m = re.search(r'([一-鿿]+)族', after)
        if race_m and not req.race_restriction:
            req.race_restriction = race_m.group(1)
        attr_m = re.search(r'([一-鿿]+)属性', after)
        if attr_m and not req.attribute_restriction:
            req.attribute_restriction = attr_m.group(1)
        return req

    # ---- 3b. 同调素材行·等级合计前缀（P9修复） ----
    # 格式: 等级合计N(以上|以下)的? [族][属性][字段]调整...[＋+]...
    m = re.match(
        r'^等级合计(\d+)'
        r'(以上|以下)?'
        r'的?'
        r'(?:([一-鿿]+)族)?'
        r'(?:([一-鿿]+)属性)?'
        r'(?:「([^」]+)」)?'
        r'调整.*?[＋+](.+)',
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
        req = MaterialRequirement(
            description=m.group(0).strip(), min_count=2,
            requires_tuner=True, requires_non_tuner=True, monsters_only=True,
        )
        req.relational_constraints.append(RelationalConstraint(constraint_type=rel_type, sum_value=level_val))
        if m.group(3):
            req.race_restriction = m.group(3)
        if m.group(4):
            req.attribute_restriction = m.group(4)
        if m.group(5):
            req.archetype_restriction = m.group(5)
        after = m.group(6)
        count_m = re.search(r'(\d+)只(以上)?', after)
        if count_m:
            non_tuner_count = int(count_m.group(1))
            req.min_count = 1 + non_tuner_count
            req.max_count = None if count_m.group(2) else req.min_count
        arch_m = re.search(r'「([^」]+)」', after)
        if arch_m and not req.archetype_restriction:
            req.archetype_restriction = arch_m.group(1)
        return req
