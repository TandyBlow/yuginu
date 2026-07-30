"""_helpers — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
import re
from ._enums_field import RelationalConstraintType, MaterialConditionType
from ._enums_scope import ScopeConditionType

@dataclass
class MaterialCondition:
    """P35: 素材持续存在条件——用于ConditionalEffectGrant"""
    type: MaterialConditionType = MaterialConditionType.HAS_SPECIFIC_MATERIAL
    card_name: str = ""                       # 指定素材的卡名（如"机装天使 引擎天兵"）
    location: str = "ATTACHED_AS_XYZ_MATERIAL"  # 素材附着的场所
    is_continuous_check: bool = True          # True=持续检查素材是否存在；False=仅召唤时判定一次


# ===== P41-2: 效果文本推断 is_spirit 独立函数 =====


def infer_spirit_from_effect_text(C: 'Card') -> bool:
    """
    当 C.is_spirit == False 但效果文本含Spirit特征模式时，
    将 C.inferred_spirit 设为 True。
    """
    if C.is_spirit is True:
        C.inferred_spirit = False  # 已有标志位，无需推断
        return False

    import re
    spirit_patterns = [
        # 模式1：结束阶段回手 + 自身（经典Spirit模式）
        r'(?:这张卡|此卡).{0,20}(?:召唤|反转|特殊召唤)的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
        # 模式2：特殊召唤的回合结束阶段回手（仪式Spirit怪兽②效果）
        r'(?:这张卡|此卡)特殊召唤的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
        # 模式3：召唤·反转的回合结束阶段回手（下级灵魂怪兽标准模式）
        r'(?:这张卡|此卡)召唤·反转的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
        # 模式4："不能特殊召唤" + 结束阶段回手（早期灵魂怪兽双特征）
        r'这张卡不能特殊召唤.*?(?:这张卡|此卡).{0,10}(?:召唤|反转)的回合的结束阶段发动.*回到持有者手卡',
        # 模式5："自己结束阶段发动"简短句式——早期Spirit效果文本中省去召唤条件提及
        r'自己结束阶段发动[。．.].*(?:这张卡|此卡)回到持有者手卡',
    ]

    C.inferred_spirit = any(re.search(pat, C.effect_text) for pat in spirit_patterns)
    return C.inferred_spirit


# ===== P52-ARCH-5: 文档枚举表对应的代码Enum（供sync_check.py验证） =====


def _normalize_scope_key(v: str) -> str:
    """将字符串scope_type转为ScopeConditionType枚举名（兼容函数）"""
    try:
        return ScopeConditionType[v].name
    except KeyError:
        return v


def _compute_material_specificity(mr) -> float:
    """§4.1.2: 计算素材约束specificity（约束越具体→值越小→ISD越低）。
    用于ISD计算中体现素材约束带来的出场难度。
    specificity ∈ [0.0, 1.0]，值越低表示约束越具体（更难满足）。
    P56-FIX-6: 参考值——精确卡名=0.10，字段=0.30，种族+属性=0.50，仅种族=0.55（P28 GAP-3），
    种族或属性=0.60，等级范围=0.85，ATK范围=0.80~0.90，任意怪兽=1.0。
    P30: 等级密度分化修正。P35: min_monsters数量折扣。
    """
    constraint_specificities = []
    # P56-FIX-6: 精确卡名素材约束（指定卡名→0.1，极难凑）
    if mr.named_material is not None or mr.named_materials:
        constraint_specificities.append(0.10)
    # 超量素材：等级约束
    if mr.rank is not None:
        constraint_specificities.append(0.75)  # 固定等级N→0.75
    # 等级范围约束（融合/同调）
    if mr.level_min is not None or mr.level_max is not None:
        constraint_specificities.append(0.85)  # 等级范围约束
    # P56-FIX-6: 属性+种族联合约束→0.5（仅当无字段干扰时）
    if mr.attribute_restriction and mr.race_restriction:
        constraint_specificities.append(0.50)
    elif mr.attribute_restriction and not mr.race_restriction:
        constraint_specificities.append(0.80)  # 仅属性→0.80
    elif mr.race_restriction and not mr.attribute_restriction and not mr.archetype_restriction:
        constraint_specificities.append(0.55)
    elif mr.race_restriction and not mr.attribute_restriction:
        constraint_specificities.append(0.55)
    # 种族替代约束（OR型：任意满足即可，比单种族更宽松）
    if mr.race_alternatives:
        n_alt = len(mr.race_alternatives)
        alt_spec = 0.60 + (1.0 - 0.60) * (1.0 - 0.5 ** n_alt)
        constraint_specificities.append(alt_spec)
    # 字段约束
    if mr.archetype_restriction:
        constraint_specificities.append(0.30)
    # 怪兽卡类型约束
    if mr.required_monster_card_type is not None:
        constraint_specificities.append(0.50)
    # 同调：调整约束
    if mr.requires_tuner:
        constraint_specificities.append(0.60)
    # P56-FIX-6: ATK范围约束
    if mr.atk_min is not None and mr.atk_max is not None:
        constraint_specificities.append(0.85)
    elif mr.atk_min is not None:
        constraint_specificities.append(0.80)
    elif mr.atk_max is not None:
        constraint_specificities.append(0.90)
    # P56-FIX-6: DEF范围约束
    if mr.def_min is not None or mr.def_max is not None:
        constraint_specificities.append(0.85)

    # P56-FIX-6: at_least_one_must_match composite specificity（spec §4.1.2）
    if mr.at_least_one_must_match:
        cond = mr.at_least_one_must_match
        if cond.startswith('ABILITY('):
            base_spec = 0.60
        else:
            base_spec = 0.30
        composite_spec = base_spec * 0.5 + 1.0 * 0.5
        constraint_specificities.append(composite_spec)

    if not constraint_specificities:
        if mr.min_count >= 2:
            if mr.max_count is not None:
                effective_n = (mr.min_count + mr.max_count + 1) // 2
            else:
                effective_n = (mr.min_count + mr.min_count + 2) // 2
            base = 0.7 * (1.0 - 0.1 * (effective_n - 2))
            base = max(base, 0.25)
        else:
            base = 1.0
    else:
        base = min(constraint_specificities)
        n_constraints = len(constraint_specificities)
        if n_constraints >= 2:
            compact_penalty = 0.85 ** (n_constraints - 1)
            base = base * compact_penalty

    # P30: 等级密度分化修正
    if mr.rank is not None:
        level_density_factor = {
            1: 0.85, 2: 0.92, 3: 0.97, 4: 1.0,
        }.get(mr.rank, 1.02)
        base *= level_density_factor

    # P35: min_monsters数量折扣
    if mr.min_count >= 2:
        quantity_factor = 2.0 / max(mr.min_count, 2)
        quantity_factor = max(quantity_factor, 0.25)
        base *= quantity_factor

    # P56-FIX-6: 额外卡组素材阶跃惩罚（§2.6 规则4b）
    if mr.requires_extra_deck_monster:
        extra_deck_cap = 0.20 if mr.extra_deck_material_count >= 2 else 0.35
        base = min(base, extra_deck_cap)

    # P56-FIX-6: SUMMON_ORIGIN quality multiplier
    if mr.summon_origin_constraints:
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
            for sc in mr.summon_origin_constraints
        )
        base *= min_quality

    # P56-FIX-6: 关系性约束specificity折扣（spec §4.1.2）
    if mr.relational_constraints:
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
        for rc in mr.relational_constraints:
            discount = RELATION_DISCOUNT_MAP.get(rc.constraint_type, 1.0)
            total_relational_discount *= discount
        base *= total_relational_discount

    return base
