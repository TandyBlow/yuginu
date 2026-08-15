"""isd_extensions.material — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from database.card_db import TYPE_MONSTER
from utils import clamp
from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, ROW_MAIN, material_requirement, has_declaration, iter_effect_groups_full
import re

from .summon_method import calculate_summon_method_availability

def calculate_material_reachability(card: Card, deck: list[Card]) -> float:
    """
    计算额外卡组怪兽的素材可达性（spec §4.1.2.2）:
    分析D中满足各素材约束条件的卡密度，返回原始可达性值（未标准化）。

    包含四个维度：
    1. 命名素材可达性（named_materials）
    2. ATK范围素材可达性（atk_min/atk_max）
    3. 字段素材可达性（archetype_restriction）
    4. 种族/属性约束素材可达性（race_restriction/attribute_restriction）

    返回值 ∈ [0.0, +∞)，由调用方标准化到 [0, 1]。
    """
    mat = material_requirement(card)
    if mat is None:
        return 0.0

    material_reachability = 0.0

    # --- 1. 命名素材可达性 ---
    named_materials = mat.named_materials
    if mat.named_material and mat.named_material not in named_materials:
        named_materials = [mat.named_material] + named_materials
    if named_materials:
        for named in named_materials:
            # 检查D中是否有该卡名的卡
            found_in_D = False
            for X in deck:
                if X.cname == named:
                    material_reachability += 1.0
                    found_in_D = True
                    break
            # 检查D中是否有卡能检索该命名素材
            has_searcher_for_named = False
            for X in deck:
                if X.cname == card.cname:
                    continue
                for _, _, atoms in iter_effect_groups_full(X, ROW_MAIN):
                    for a in atoms:
                        if a.type and a.type.startswith('SEARCH'):
                            if named in str(a.target or '') or named in str(a.scopes_groups or ''):
                                material_reachability += 1.5
                                has_searcher_for_named = True
                                break
                    if has_searcher_for_named:
                        break
            # 若该命名素材自身可从卡组被检索
            if found_in_D:
                for X in deck:
                    if X.cname == named:
                        continue
                    for _, _, atoms in iter_effect_groups_full(X, ROW_MAIN):
                        for a in atoms:
                            if a.type and a.type.startswith('SEARCH'):
                                if named in str(a.target or '') or named in str(a.scopes_groups or ''):
                                    material_reachability += 2.0
                                    break
                        else:
                            continue
                        break

    # --- 2. ATK范围素材可达性 ---
    if mat.atk_min is not None or mat.atk_max is not None:
        qualifying_count = 0
        monsters_in_D = [m for m in deck if m.ctype & TYPE_MONSTER]
        for X in monsters_in_D:
            atk = X.catk if X.catk != "?" and X.catk is not None else 1500
            if (mat.atk_min is None or atk >= mat.atk_min) and (mat.atk_max is None or atk <= mat.atk_max):
                qualifying_count += 1
        material_reachability += min(3.0, qualifying_count) * 0.5  # 最多+1.5

    # --- 3. 字段素材可达性 ---
    if mat.archetype_restriction:
        arch_count = sum(
            1 for c in deck
            if c.ctype & TYPE_MONSTER
            and mat.archetype_restriction in c.carchetypes
        )
        material_reachability += min(2.0, arch_count * 0.4)

    # --- 4. 种族/属性约束素材可达性 ---
    if mat.race_restriction or mat.attribute_restriction:
        qualifying = 0
        for X in deck:
            if not (X.ctype & TYPE_MONSTER):
                continue
            race_ok = not mat.race_restriction or mat.race_restriction in X.crace
            attr_ok = not mat.attribute_restriction or mat.attribute_restriction in X.cattr
            if race_ok and attr_ok:
                qualifying += 1
        material_reachability += min(2.0, qualifying * 0.3)

    return material_reachability


def calculate_material_reachability_normalized(card: Card, deck: list[Card]) -> float:
    """
    计算标准化素材可达性（spec §4.1.2.2）:
    material_reachability_normalized = clamp(material_reachability / 5.0, 0, 1)

    返回值 ∈ [0, 1]。
    """
    raw = calculate_material_reachability(card, deck)
    from utils import clamp as _clamp
    return _clamp(raw / 5.0, 0.0, 1.0)


def calculate_material_availability(
    card: Card,
    deck: list[Card],
    specificity: float = 1.0,
    summon_method_avail: float | None = None,
) -> float:
    """
    计算额外卡组怪兽的综合素材可用性（spec §4.1.2.2）:

    material_availability =
        (specificity × 0.3 + summon_method_availability × 0.4 + material_reachability_normalized × 0.3)
        × (1 if 该卡有自己的特殊召唤手段 else 0.5)
        × (1 if 该卡无SUMMON_RULE约束 else 1.0)

    参数:
        card: 目标额外卡组怪兽
        deck: 卡组
        specificity: 素材约束specificity（由MaterialRequirement.specificity提供）
        summon_method_avail: 召唤方式可用性（若为None则自动计算）

    返回值 ∈ [0.0, 1.0]。
    """
    # summon_method_availability
    if summon_method_avail is None:
        sma = calculate_summon_method_availability(card, deck)
    else:
        sma = summon_method_avail
    # sma ∈ [0.0, 1.5]，映射到[0.0, 1.0]以参与加权
    sma_normalized = min(sma / 1.5, 1.0)

    # material_reachability_normalized
    mrn = calculate_material_reachability_normalized(card, deck)

    # 基础加权
    availability = specificity * 0.3 + sma_normalized * 0.4 + mrn * 0.3

    # 自己有特殊召唤手段 → 不折扣；否则 ×0.5
    has_self_ss = any(
        a.type in ('SS_SELF_FROM_HAND', 'SS_SELF_FROM_GY', 'SS_SELF_FROM_HAND_GY',
                   'SS_SELF_FROM_BANISH', 'SS_SELF_FROM_PENDULUM_ZONE',
                   'SS_SELF_FROM_EXTRA_DECK')
        for _, _, atoms in iter_effect_groups_full(card, ROW_MAIN)
        for a in atoms
    )
    if not has_self_ss:
        availability *= 0.5

    # 禁止替代出场路径（2026-08-11 Type1 声明原子 hook，acc.md §4.1.2）：
    # CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD（"用X召唤才能从额外卡组特殊召唤"/
    # "不用X召唤不能特殊召唤"/"只能通过xx的特殊召唤"）→ 该卡只能按自身方式出场，
    # 泛用"从额外卡组特殊召唤"无法代出场。框架判定该约束已在 specificity 与
    # material_reachability 中体现（融合/同调/超量/链接的召唤方式窄度即 specificity），
    # 此处维持 ×1.0 不重复扣分——声明原子作为显式 hook 供未来精化读取。
    if has_declaration(card, "CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD"):
        pass  # ×1.0：specificity 已体现（框架 acc.md §4.1.2 明确不重复扣）

    from utils import clamp as _clamp
    return _clamp(availability, 0.0, 1.0)


# ===== §4.1.2: 灵摆召唤可出性 =====
