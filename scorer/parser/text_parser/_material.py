"""_material — 由 text_parser.py 拆出"""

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

from ._mat_xyz import __extract_material_xyz
from ._mat_link import __extract_material_link
from ._mat_link_variants import __extract_material_link_variants
from ._mat_synchro import __extract_material_synchro
from ._mat_fusion import __extract_material_fusion
from ._mat_other import __extract_material_other

def _extract_material_requirement(text: str) -> Optional[MaterialRequirement]:

    """从卡片文本中提取素材需求结构化数据。

    P28扩展·GAP-1修复：匹配超量/融合/链接/同调素材行，

    提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2）。

    返回 MaterialRequirement 或 None（若无匹配）。

    注意：此函数仅提取数据，不修改文本。文本剥离由 _strip_preamble 处理。

    """

    # --- material extraction dispatcher (surgery) ---
    for _helper in [
        __extract_material_xyz,
        __extract_material_link,
        __extract_material_link_variants,
        __extract_material_synchro,
        __extract_material_fusion,
        __extract_material_other,
    ]:
        _req = _helper(text)
        if _req is not None:
            return _req
    return None

    # --- material extraction dispatcher (surgery) ---
    for _helper in [
        __extract_material_xyz,
        __extract_material_link,
        __extract_material_link_variants,
        __extract_material_synchro,
        __extract_material_fusion,
        __extract_material_other,
    ]:
        _req = _helper(text)
        if _req is not None:
            return _req
    return None

    # --- material extraction dispatcher (surgery) ---
    for _helper in [
        __extract_material_xyz,
        __extract_material_link,
        __extract_material_link_variants,
        __extract_material_synchro,
        __extract_material_fusion,
        __extract_material_other,
    ]:
        _req = _helper(text)
        if _req is not None:
            return _req
    return None

    # --- material extraction dispatcher (surgery) ---
    for _helper in [
        __extract_material_xyz,
        __extract_material_link,
        __extract_material_link_variants,
        __extract_material_synchro,
        __extract_material_fusion,
        __extract_material_other,
    ]:
        _req = _helper(text)
        if _req is not None:
            return _req
    return None

    # --- material extraction dispatcher (surgery) ---
    for _helper in [
        __extract_material_xyz,
        __extract_material_link,
        __extract_material_link_variants,
        __extract_material_synchro,
        __extract_material_fusion,
        __extract_material_other,
    ]:
        _req = _helper(text)
        if _req is not None:
            return _req
    return None

    # --- material extraction dispatcher (surgery) ---
    for _helper in [
        __extract_material_xyz,
        __extract_material_link,
        __extract_material_link_variants,
        __extract_material_synchro,
        __extract_material_fusion,
        __extract_material_other,
    ]:
        _req = _helper(text)
        if _req is not None:
            return _req
    return None
    return None


def _extract_fusion_material2(req: MaterialRequirement, after: str):

    """提取融合素材第二段约束（等级/属性/种族等）。

    注意：仅在第一段未设置对应约束时填充，避免覆盖第一段的约束。

    """

    # 等级约束

    level_m = re.search(r'(\d+)星(以上|以下)?(的)?', after)

    if level_m:

        level_val = int(level_m.group(1))

        if level_m.group(2) == '以上':

            req.level_min = level_val

            req.level_max = None

        elif level_m.group(2) == '以下':

            req.level_min = None

            req.level_max = level_val

        else:

            req.level_min = level_val

            req.level_max = level_val

    # 属性约束（仅第一段未设置时填充）

    attr_m = re.search(r'(暗|光|地|水|炎|风|神)属性', after)

    if attr_m and not req.attribute_restriction:

        req.attribute_restriction = attr_m.group(1)

    # 种族约束（仅第一段未设置时填充；若已设则追加到extra_constraints）

    race_m = re.search(r'([\u4e00-\u9fff]+)族', after)

    if race_m:

        if not req.race_restriction:

            req.race_restriction = race_m.group(1)

        else:

            # 两素材不同种族→extra记录

            req.extra_constraints.append(f'种族={race_m.group(1)}族')

    # 素材数（×N）

    count_m = re.search(r'[×x](\d+)', after)

    if count_m:

        req.min_count = int(count_m.group(1))

    # 字段约束（仅第一段未设置时填充）

    arch_m = re.search(r'「([^」]+)」', after)

    if arch_m and not req.archetype_restriction:

        req.archetype_restriction = arch_m.group(1)


def _compute_segment_specificity(req: MaterialRequirement, exclude_archetype: bool = False) -> float:

    """计算单一素材段specificity（用于融合材料逐段计算）。

    P56-FIX-6: 对齐material_specificity property——精确卡名=0.10，字段=0.30，
    种族+属性联合=0.50，仅种族=0.55，种族替代OR=0.60基准，等级范围=0.85。
    不检查min_count>2（素材数约束在段级聚合时处理）。
    若exclude_archetype=True，跳过archetype_restriction（已在另一段计入）。

    """

    specs = []

    # P56-FIX-6: 精确卡名素材约束
    if req.named_material is not None or req.named_materials:
        specs.append(0.10)

    if not exclude_archetype and req.archetype_restriction:
        specs.append(0.30)

    # P56-FIX-6: 种族+属性联合约束
    if req.attribute_restriction and req.race_restriction:
        specs.append(0.50)
    elif req.attribute_restriction and not req.race_restriction:
        specs.append(0.80)
    elif req.race_restriction:
        # P28 GAP-3: 仅种族约束→0.55
        specs.append(0.55)

    if req.race_alternatives:
        n_alt = len(req.race_alternatives)
        alt_spec = 0.60 + (1.0 - 0.60) * (1.0 - 0.5 ** n_alt)  # 2种→0.70, 3+→~0.80
        specs.append(alt_spec)

    if req.required_monster_card_type is not None:
        specs.append(0.50)

    # 从level_min/level_max字段检测等级约束
    if req.level_min is not None or req.level_max is not None:
        specs.append(0.85)

    # P56-FIX-6: ATK范围约束
    if req.atk_min is not None and req.atk_max is not None:
        specs.append(0.85)
    elif req.atk_min is not None:
        specs.append(0.80)
    elif req.atk_max is not None:
        specs.append(0.90)
    # P56-FIX-6: DEF范围约束
    if req.def_min is not None or req.def_max is not None:
        specs.append(0.85)

    # P56-FIX-6: at_least_one_must_match composite specificity（对齐material_specificity）
    if req.at_least_one_must_match:
        cond = req.at_least_one_must_match
        if cond.startswith('ABILITY('):
            base_spec = 0.60
        else:
            base_spec = 0.30
        composite_spec = base_spec * 0.5 + 1.0 * 0.5
        specs.append(composite_spec)

    if not specs:
        if req.min_count >= 2:
            # P56-FIX-6: N只以上怪兽 → 0.7×(1-0.1×(N-2))
            if req.max_count is not None:
                effective_n = (req.min_count + req.max_count + 1) // 2  # ceil((min+max)/2)
            else:
                effective_n = (req.min_count + req.min_count + 2) // 2  # floor((2*min+2)/2)
            base = 0.7 * (1.0 - 0.1 * (effective_n - 2))
            base = max(base, 0.25)
        else:
            base = 1.0
    else:
        base = min(specs)
        if len(specs) > 1:
            base *= 0.85 ** (len(specs) - 1)
    # P30: 等级密度分化修正（对齐material_specificity property）
    if req.rank is not None:
        level_density_factor = {1: 0.85, 2: 0.92, 3: 0.97, 4: 1.0}.get(req.rank, 1.02)
        base *= level_density_factor
    # P35: min_monsters数量折扣
    if req.min_count >= 2:
        quantity_factor = 2.0 / max(req.min_count, 2)
        quantity_factor = max(quantity_factor, 0.25)
        base *= quantity_factor
    # 额外卡组素材阶跃惩罚（§2.6 规则4b）→ 对齐material_specificity property
    # 同调怪兽1只以上等单一额外卡组怪兽素材→0.35；多个额外卡组怪兽素材→0.20
    if req.requires_extra_deck_monster:
        extra_deck_cap = 0.20 if req.extra_deck_material_count >= 2 else 0.35
        base = min(base, extra_deck_cap)

    # P56-FIX-6: SUMMON_ORIGIN quality multiplier（对齐material_specificity）
    if req.summon_origin_constraints:
        summon_origin_quality = {
            "FROM_EXTRA_DECK": 0.65,
            "FROM_HAND": 0.80,
            "FROM_GY": 0.25,
            "FROM_BANISH": 0.30,
            "FROM_MAIN_DECK": 0.85,
            "RITUAL_SUMMONED": 0.40,
        }
        min_quality = min(
            summon_origin_quality.get(sc.value, 1.0)
            for sc in req.summon_origin_constraints
        )
        base *= min_quality

    # P56-FIX-6: 关系性约束specificity折扣（spec §4.1.2）
    # 同一关系性约束影响所有素材段，折扣乘数均匀应用到各段
    if req.relational_constraints:
        RELATION_DISCOUNT_MAP = {
            RelationalConstraintType.RELATION_SAME_RACE: 0.70,
            RelationalConstraintType.RELATION_DIFFERENT_ATTRIBUTE: 0.75,
            RelationalConstraintType.RELATION_SAME_ATTRIBUTE: 0.65,
            RelationalConstraintType.RELATION_LEVEL_SUM_EQ: 0.60,
            RelationalConstraintType.RELATION_LEVEL_SUM_GE: 0.75,
            RelationalConstraintType.RELATION_LEVEL_SUM_LE: 0.75,
            RelationalConstraintType.RELATION_DIFFERENT_RACE: 0.70,
            RelationalConstraintType.RELATION_DIFFERENT_NAME: 0.80,
            RelationalConstraintType.RELATION_SAME_LEVEL: 0.65,
            RelationalConstraintType.RELATION_ATK_SUM_GE: 0.60,
        }
        total_relational_discount = 1.0
        for rc in req.relational_constraints:
            discount = RELATION_DISCOUNT_MAP.get(rc.constraint_type, 1.0)
            total_relational_discount *= discount
        base *= total_relational_discount

    return base
