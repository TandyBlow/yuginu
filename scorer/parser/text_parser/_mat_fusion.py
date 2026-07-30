"""_mat_fusion — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from ._material_spec import _compute_segment_specificity
from ._material_helpers import _extract_fusion_material2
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

def __extract_material_fusion(text: str):
    # ---- 4. 融合素材行（模式A优先：「XX」怪兽＋...） ----

    m = re.match(

        r'^「([^」]+)」怪兽[＋+×](.+)',

        text, re.MULTILINE

    )

    if m:

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=2,

            monsters_only=True,

        )

        req.archetype_restriction = m.group(1)

        # # 第二段约束提取

        _extract_fusion_material2(req, m.group(2))

        # # 计算各素材段specificity（供ISD按§4.1.2 fusion公式使用）

        seg1_spec = 0.30  # 字段约束

        seg2_spec = _compute_segment_specificity(req, exclude_archetype=True)

        req.material_specificities = [seg1_spec, seg2_spec]

        return req



    # ---- 5. 融合素材行（模式B：种族/属性/通常怪兽[×N] 无加号） ----

    # 格式: 「XX」怪兽×N 或 种族族(·属性)怪兽×N 或 通常怪兽×N（单一素材带数量）

    m = re.match(

        r'^(?:([\u4e00-\u9fff]+)族(?:·([\u4e00-\u9fff]+)属性)?(?:怪兽)?'

        r'|通常怪兽|效果怪兽)'

        r'[×x](\d+)',

        text, re.MULTILINE

    )

    if m:

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=int(m.group(3)),

            monsters_only=True,

        )

        if m.group(1):

            req.race_restriction = m.group(1)

        if m.group(2):

            req.attribute_restriction = m.group(2)

        if '通常怪兽' in m.group(0):

            req.extra_constraints = ['必须是通常怪兽']

        # 单一素材段
        
        req.material_specificities = [req.material_specificity]

        return req



    # ---- 6. 融合素材行（模式C：种族/属性/通常怪兽＋... 有加号，两素材） ----

    m = re.match(

        r'^(?:([\u4e00-\u9fff]+)族(?:·([\u4e00-\u9fff]+)属性)?(?:怪兽)?'

        r'|通常怪兽|效果怪兽)'

        r'[＋+](.+)',

        text, re.MULTILINE

    )

    if m:

        req = MaterialRequirement(

            description=m.group(0).strip(),

            min_count=2,

            monsters_only=True,

        )

        if m.group(1):

            req.race_restriction = m.group(1)

        if m.group(2):

            req.attribute_restriction = m.group(2)

        if '通常怪兽' in m.group(0):

            req.extra_constraints = ['必须是通常怪兽']

        # 计算seg1 specificity（基于第一段设置过的约束字段）
        
        seg1_spec = _compute_segment_specificity(req, exclude_archetype=False)

        _extract_fusion_material2(req, m.group(3))

        # 计算seg2 specificity（第二段添加的约束）

        seg2_spec = _compute_segment_specificity(req, exclude_archetype=bool(req.archetype_restriction))

        req.material_specificities = [seg1_spec, seg2_spec]

        return req
