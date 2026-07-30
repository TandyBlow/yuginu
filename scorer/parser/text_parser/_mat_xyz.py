"""_mat_xyz — 由 text_parser.py 拆出"""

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

def __extract_material_xyz(text: str):
    # ---- 1a. 超量素材行·相同种族·属性变体 ----
    # 格式: "相同种族·属性的N星怪兽×M只以上"
    m = re.match(
        r'^相同[^。\n]*?の?(\d+)星[^。\n]*?怪兽×(\d+)只?(以上)?',
        text, re.MULTILINE
    )
    if m:
        rank = int(m.group(1))
        min_count = int(m.group(2))
        max_count = None if m.group(3) else min_count
        req = MaterialRequirement(
            description=m.group(0).strip(),
            min_count=min_count,
            max_count=max_count,
            rank=rank,
            requires_same_level=True,
            monsters_only=True,
        )
        # "相同种族·属性" implies the materials must have same attribute and race
        req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_ATTRIBUTE))
        req.relational_constraints.append(RelationalConstraint(constraint_type=RelationalConstraintType.RELATION_SAME_RACE))
        return req

    m = re.match(

        r'^(?:([\u4e00-\u9fff]+)属性)?'   # 捕获组1: 属性前缀

        r'(?:([\u4e00-\u9fff]+)族)?'      # 捕获组2: 种族前缀

        r'(\d+)星'                          # 捕获组3: 等级

        r'(?:「([^」]+)」)?'                 # 捕获组4: 字段中缀

        r'(?:通常)?'                         # 通常怪兽标记

        r'怪兽×?(\d+)'                      # 捕获组5: 最小素材数

        r'只?'                               # 单位词（「只」在数字和以上之间）

        r'(以上)?',                          # 捕获组6: 以上标记

        text, re.MULTILINE

    )

    if m:

        rank = int(m.group(3))

        min_count = int(m.group(5))

        max_count = None if m.group(6) else min_count

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=min_count,

            max_count=max_count,

            rank=rank,

            requires_same_level=True,

            monsters_only=True,

        )

        if m.group(1):

            req.attribute_restriction = m.group(1)

        if m.group(2):

            req.race_restriction = m.group(2)

        if m.group(4):

            req.archetype_restriction = m.group(4)

        if '通常' in m.group(0) and '通常怪兽' in m.group(0):

            req.extra_constraints = ['必须是通常怪兽']

        return req
