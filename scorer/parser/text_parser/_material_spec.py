"""_material_spec — 由 _material.py 拆出: 素材段specificity计算"""

import re
from model.card import MaterialRequirement, RelationalConstraintType

def _compute_segment_specificity(req: MaterialRequirement, exclude_archetype: bool = False) -> float:
    """计算单一素材段specificity（用于融合材料逐段计算）。
    P56-FIX-6: 对齐material_specificity property——精确卡名=0.10，字段=0.30，
    种族+属性联合=0.50，仅种族=0.55，种族替代OR=0.60基准，等级范围=0.85。
    不检查min_count>2（素材数约束在段级聚合时处理）。
    """
    specs = []
    if req.named_material is not None or req.named_materials:
        specs.append(0.10)
    if not exclude_archetype and req.archetype_restriction:
        specs.append(0.30)
    if req.attribute_restriction and req.race_restriction:
        specs.append(0.50)
    elif req.attribute_restriction and not req.race_restriction:
        specs.append(0.80)
    elif req.race_restriction:
        specs.append(0.55)
    if req.race_alternatives:
        n_alt = len(req.race_alternatives)
        alt_spec = 0.60 + (1.0 - 0.60) * (1.0 - 0.5 ** n_alt)
        specs.append(alt_spec)
    if req.required_monster_card_type is not None:
        specs.append(0.50)
    if req.level_min is not None or req.level_max is not None:
        specs.append(0.85)
    if req.atk_min is not None and req.atk_max is not None:
        specs.append(0.85)
    elif req.atk_min is not None:
        specs.append(0.80)
    elif req.atk_max is not None:
        specs.append(0.90)
    if req.def_min is not None or req.def_max is not None:
        specs.append(0.85)
    if req.at_least_one_must_match:
        cond = req.at_least_one_must_match
        base_spec = 0.60 if cond.startswith('ABILITY(') else 0.30
        composite_spec = base_spec * 0.5 + 1.0 * 0.5
        specs.append(composite_spec)
    if not specs:
        if req.min_count >= 2:
            if req.max_count is not None:
                effective_n = (req.min_count + req.max_count + 1) // 2
            else:
                effective_n = (req.min_count + req.min_count + 2) // 2
            base = 0.7 * (1.0 - 0.1 * (effective_n - 2))
            base = max(base, 0.25)
        else:
            base = 1.0
    else:
        base = min(specs)
        if len(specs) > 1:
            base *= 0.85 ** (len(specs) - 1)
    if req.rank is not None:
        level_density_factor = {1: 0.85, 2: 0.92, 3: 0.97, 4: 1.0}.get(req.rank, 1.02)
        base *= level_density_factor
    if req.min_count >= 2:
        quantity_factor = 2.0 / max(req.min_count, 2)
        quantity_factor = max(quantity_factor, 0.25)
        base *= quantity_factor
    if req.requires_extra_deck_monster:
        extra_deck_cap = 0.20 if req.extra_deck_material_count >= 2 else 0.35
        base = min(base, extra_deck_cap)
    if req.summon_origin_constraints:
        summon_origin_quality = {
            "FROM_EXTRA_DECK": 0.65, "FROM_HAND": 0.80, "FROM_GY": 0.25,
            "FROM_BANISH": 0.30, "FROM_MAIN_DECK": 0.85, "RITUAL_SUMMONED": 0.40,
        }
        min_quality = min(
            summon_origin_quality.get(sc.value, 1.0)
            for sc in req.summon_origin_constraints
        )
        base *= min_quality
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
