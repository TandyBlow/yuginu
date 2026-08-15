"""_isd_small_b — 由 acc.py 拆出"""


from database.card_db import TYPE_MONSTER
from scoring.isd_extensions import demand_driven_accessibility_bonus, tribute_accessibility, tribute_accessibility_by_atk_def, summon_rule_cost_feasibility, summon_rule_cost_ease
from probability_tables import ZONE_OCCUPANCY_PROBS
from typing import Dict, List, Optional, Set, Tuple

from model.card import effect_heads
from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, ROW_MAIN, iter_effect_groups_full, meta_value
from utils import clamp
import re

def _apply_dynamic_specificity(spec: float, mat, card: Card, deck: List[Card]) -> float:
    """P56-FIX-6: 基于D中符合条件的怪兽密度对specificity做动态修正（spec §4.1.2）。
    当D可用时，对非精确卡名的素材约束做密度修正。

    公式：
    - 种族/属性/等级/ATK范围：dynamic_spec = static_spec × (1 + 0.5 × min(density, 1.0))，上限×1.5
    - 字段约束：dynamic_spec = static_spec × (1 + 0.4 × min(arch_density, 1.0))，上限×1.4
    """
    if not deck or mat is None or mat.named_material or mat.named_materials:
        return spec  # 无名精确卡名约束→不调整

    total_monsters = sum(1 for c in deck if c.ctype & TYPE_MONSTER)
    if total_monsters == 0:
        return spec

    # 字段约束：按字段密度调整
    if mat.archetype_restriction:
        arch_count = sum(1 for c in deck
                         if c.ctype & TYPE_MONSTER
                         and mat.archetype_restriction in c.carchetypes)
        arch_density = arch_count / total_monsters
        spec *= (1.0 + 0.4 * min(arch_density, 1.0))
        spec = min(spec, 0.30 * 1.4)  # 字段静态下限0.30 → 上限×1.4=0.42
        return spec

    # 种族约束：按种族密度调整
    if mat.race_restriction:
        race_count = sum(1 for c in deck
                         if c.ctype & TYPE_MONSTER
                         and mat.race_restriction in c.crace)
        density = race_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.55 * 1.5)  # 种族静态下限0.55 → 上限×1.5=0.825
        return spec

    # 属性约束：按属性密度调整
    if mat.attribute_restriction:
        attr_count = sum(1 for c in deck
                         if c.ctype & TYPE_MONSTER
                         and mat.attribute_restriction in c.cattr)
        density = attr_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.80 * 1.5)  # 属性静态下限0.80 → 上限×1.5=1.20
        return spec

    # 等级/ATK/DEF范围约束（按对应范围密度调整）
    # 等级约束
    if mat.level_min is not None or mat.level_max is not None:
        level_count = sum(1 for c in deck
                          if c.ctype & TYPE_MONSTER
                          and c.clevel is not None
                          and (mat.level_min is None or c.clevel >= mat.level_min)
                          and (mat.level_max is None or c.clevel <= mat.level_max))
        density = level_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.85 * 1.5)
        return spec

    # ATK下限
    if mat.atk_min is not None:
        atk_count = sum(1 for c in deck
                        if c.ctype & TYPE_MONSTER
                        and c.catk is not None
                        and c.catk >= mat.atk_min)
        density = atk_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.80 * 1.5)
        return spec

    # ATK上限
    if mat.atk_max is not None:
        atk_count = sum(1 for c in deck
                        if c.ctype & TYPE_MONSTER
                        and c.catk is not None
                        and c.catk <= mat.atk_max)
        density = atk_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.90 * 1.5)
        return spec

    # DEF范围
    if mat.def_min is not None or mat.def_max is not None:
        def_count = sum(1 for c in deck
                        if c.ctype & TYPE_MONSTER
                        and c.defense is not None
                        and (mat.def_min is None or c.defense >= mat.def_min)
                        and (mat.def_max is None or c.defense <= mat.def_max))
        density = def_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.85 * 1.5)
        return spec

    return spec


def _detect_implicit_zone_condition(card: Card) -> Tuple[Optional[str], bool]:
    """
    §4.1.3: 检测隐式发动条件（P20修复·§4.1.3·spec lines 9002-9007）
    检查魔法/陷阱卡的效果文本，推断是否隐含区域条件：
    - 若效果的前段操作指定了特定区域（如"灵摆区域"、"主要怪兽区域"等）
    - 且操作是破坏/去除/弹回
    - 且无显式"才能发动"条件
    → 推断隐式条件："该区域至少需要1张卡"

    返回值: (zone_name, has_all)
        zone_name: ZONE_OCCUPANCY_PROBS中的区域键名，None表示无隐式条件
        has_all: 是否含"全部"关键词（加强隐式条件）
    """
    et = card.cdesc or ''
    # 如果已有显式条件（ON_ACTIVATION_CONDITIONAL），无需重复检测
    for m in effect_heads(card, ROW_MAIN):
        if m.trigger_condition == TriggerCondition.ON_ACTIVATION_CONDITIONAL:
            return (None, False)
    # 检测模式：区域 + 破坏/去除/弹回
    # ordered: 更具体的模式优先（如"双方场上"在"场上"之前）
    zone_patterns: List[Tuple[str, str]] = [
        (r'灵摆区域', 'PENDULUM_ZONE'),
        (r'魔法与陷阱区域', 'SPELL_TRAP_ZONE'),
        (r'魔法陷阱区域', 'SPELL_TRAP_ZONE'),
        (r'主要怪兽区域', 'FIELD_MONSTER'),
        (r'怪兽区域', 'FIELD_MONSTER'),
        (r'双方场上', 'BOTH_FIELD_MONSTER'),
        (r'场上(?!的这张卡)', 'FIELD'),
    ]
    operation_patterns = [
        r'破坏',
        r'除外',
        r'弹回',
        r'回到手卡',
        r'回到卡组',
        r'送去墓地',
    ]
    for zone_re, zone_name in zone_patterns:
        if not re.search(zone_re, et):
            continue
        for op in operation_patterns:
            if re.search(op, et):
                # 检查是否已有"才能发动"条件覆盖
                if re.search(r'的场合才能发动|才能发动', et):
                    return (None, False)
                has_all = bool(re.search(r'全部', et))
                return (zone_name, has_all)
    return (None, False)


def tribute_ease(card: Card, deck: List[Card]) -> float:
    """
    祭品供给便利性修正 (spec §补充 16 tribute_ease)。
    检查 D 中是否有能提供额外祭品/代用祭品的卡。
    返回值 clamp 到 [-1.0, 2.0]。
    """
    bonus = 0.0
    for other in deck:
        if other.cname == card.cname:
            continue
        for m, full, atoms in iter_effect_groups_full(other, ROW_MAIN):
            # Token生成（提供祭品）
            if _has_atom_with_scope(atoms, "SS_TOKEN", "SELF_ONLY"):
                bonus += 0.5
            # 双重祭品（USE_FACILITATION + TRIBUTE_SUBSTITUTE_DOUBLE）
            if m.trigger_condition == TriggerCondition.USE_FACILITATION:
                if any(cost.type == "TRIBUTE_SUBSTITUTE_DOUBLE" for cost in meta_value(full, 'COSTS', [])):
                    bonus += 0.8
    return clamp(bonus, -1.0, 2.0)
