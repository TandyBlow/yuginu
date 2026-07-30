"""_mat_link_variants — 由 text_parser.py 拆出"""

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

def __extract_material_link_variants(text: str):
    # ---- 2b. 链接素材行·种族OR种族（独立检测，因标准regex不匹配"族·族"模式） ----

    # 格式: 种族族·种族族怪兽N只[以上]（如"昆虫族·植物族怪兽2只"）

    m = re.match(

        r'^(?:([\u4e00-\u9fff]+)族)'            # 捕获组1: 第一种族

        r'·([\u4e00-\u9fff]+)族'                  # 捕获组2: 第二种族（OR语义）

        r'怪兽(\d+)只'                            # 捕获组3: 素材数

        r'(以上)?',                                # 捕获组4: 以上标记

        text, re.MULTILINE

    )

    if m:

        min_count = int(m.group(3))

        max_count = None if m.group(4) else min_count

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=min_count,

            max_count=max_count,

            monsters_only=True,

            race_alternatives=[m.group(1), m.group(2)],

        )

        return req



    # ---- 2c. 链接素材行·"包含...的怪兽"格式（独立检测） ----

    # 格式: 包含[条件]的怪兽N只[以上]（如"包含「字段」怪兽的怪兽2只"）
    # P??-FIX: extended to handle "包含X怪兽的Y怪兽N只" variant (e.g. "包含风属性「战华」怪兽的兽战士族怪兽2只")

    m = re.match(

        r'^包含(.+?)(?:的|怪兽[^。\n]*的)[^。\n]*?怪兽(\d+)只'

        r'(以上)?',

        text, re.MULTILINE

    )

    if m:

        min_count = int(m.group(2))

        max_count = None if m.group(3) else min_count

        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=min_count,
            max_count=max_count,
            monsters_only=True,
        )
        cond = m.group(1).strip()
        # 包含调整 → ABILITY("TUNER") 標準化
        if cond == "调整":
            cond = 'ABILITY("TUNER")'
        req.material_specificities = []
        req.at_least_one_must_match = cond
        return req

    # ---- 2d. 链接素材行·关系性约束前缀（P9修复） ----
    # 格式: [关系性约束]的?怪兽N只[以上]（如"属性相同的怪兽2只"）
    m = re.match(
        r'^(?:'
        r'属性相同|相同属性|'
        r'种族不同|'
        r'等级相同|相同等级'
        r')?'
        r'的?'
        r'怪兽(\d+)只'
        r'(以上)?',
        text, re.MULTILINE
    )
    if m:
        min_count = int(m.group(1))
        max_count = None if m.group(2) else min_count
        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=min_count,
            max_count=max_count,
            monsters_only=True,
        )
        full_text = m.group(0)
        if '属性相同' in full_text or '相同属性' in full_text:
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_ATTRIBUTE))
        if '种族不同' in full_text:
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_DIFFERENT_RACE))
        if '等级相同' in full_text or '相同等级' in full_text:
            req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_LEVEL))
        return req
