"""isd_extensions.synchro_demand — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from utils import clamp
from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, ROW_MAIN, material_requirement, iter_effect_groups_full, meta_value
from database.card_db import (TYPE_MONSTER, TYPE_NORMAL, TYPE_EFFECT, TYPE_FUSION,
                              TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL, TYPE_PENDULUM, TYPE_TUNER)
import re

def find_synchro_combinations(card: Card, deck: list[Card]) -> float:
    """§2.4.1.5b: MATERIAL_ROLE_FLEX — 同调素材角色翻转供给修正
    若D中有怪兽具有MATERIAL_ROLE_FLEX原子（可当作非调整使用），
    则为同调怪兽提供等效非调整素材供给，降低出场难度。
    """
    if not (card.ctype & TYPE_SYNCHRO):
        return 0.0
    # 查找D中具有MATERIAL_ROLE_FLEX的怪兽
    flex_providers = [
        other for other in deck
        if other.cname != card.cname
        for _, _, atoms in iter_effect_groups_full(other, ROW_MAIN)
        for a in atoms
        if a.type == 'MATERIAL_ROLE_FLEX'
    ]
    if not flex_providers:
        return 0.0
    # 每个提供者提供约0.3~0.5的等效非调整供给价值，上限1.2
    return min(len(flex_providers) * 0.4, 1.2)


def _synchro_subset_count(cards: list[Card], target: int, n: int) -> int:
    """从 cards 中取恰好 n 张、等级和 == target 的子集数量（DP，卡对象去重）"""
    dp = {(0, 0): 1}
    for c in cards:
        lv = c.clevel or 0
        if lv <= 0:
            continue
        ndp = dict(dp)
        for (s, k), cnt in dp.items():
            if k < n and s + lv <= target:
                ndp[(s + lv, k + 1)] = ndp.get((s + lv, k + 1), 0) + cnt
        dp = ndp
    return dp.get((target, n), 0)


def synchro_material_availability(card: Card, deck: list[Card]) -> float:
    """§9.5 同调素材组合枚举——1调整 + N非调整求和目标等级的可达性。

    替代此前"同调 ISD 无素材检查"（_isd_ed.py SYNCHRO 分支 base -= 0.0）。
    对 D 中每只调整 t，检查非调整中取 N 张等级和 == target - t.level 的组合
    （N 起于 material_requirement.min_count-1，至多 N+1 只非调整）。
    任一组合可达 → 返回 1.0（素材可凑）；否则 0.0（难出场）。
    """
    if not (card.ctype & TYPE_SYNCHRO):
        return 0.0
    target = card.clevel or 0
    if target <= 1:
        return 0.0
    mat = material_requirement(card)
    min_non = 1
    if mat is not None and getattr(mat, 'min_count', 1) and mat.min_count >= 2:
        min_non = mat.min_count - 1  # min_count 通常含调整："调整+X只非调整"→非调整=X
    tuners = [c for c in deck if c.cname != card.cname and bool(c.ctype & TYPE_TUNER)
              and (c.clevel or 0) > 0 and (c.clevel or 0) < target]
    non_tuners = [c for c in deck if c.cname != card.cname and not bool(c.ctype & TYPE_TUNER)
                  and (c.clevel or 0) > 0 and (c.clevel or 0) < target
                  and c.ctype and c.card_type_name == 'MONSTER']
    if not tuners or not non_tuners:
        return 0.0
    for t in tuners:
        rem = target - (t.clevel or 0)
        if rem <= 0:
            continue
        for n in range(min_non, min_non + 2):
            if _synchro_subset_count(non_tuners, rem, n) > 0:
                return 1.0
    return 0.0


def _cost_scope_matches_card(scope_type: str, scope_value: str, card: Card) -> bool:
    """检查cost的scope条件是否匹配卡C（用于DDA cost需求计算）。
    spec例: 凡人的施舍（要求通常怪兽作为cost）→ 钢铁巨神像(通常怪兽)匹配。
    """
    if scope_type == 'EXACT_NAME':
        return scope_value == card.cname
    if scope_type == 'ARCHETYPE':
        return card.carchetypes and scope_value in card.carchetypes
    if scope_type == 'RACE':
        return scope_value in card.crace
    if scope_type == 'ATTRIBUTE':
        return scope_value in card.cattr
    if scope_type == 'LEVEL_EXACT':
        return str(card.clevel or 0) == scope_value
    if scope_type == 'CARD_TYPE':
        if scope_value == 'MONSTER':
            return card.card_type_name == 'MONSTER'
        return card.card_type_name == scope_value
    if scope_type in ('MONSTER_CARD_TYPE', 'MONSTER_CARD_TYPE_SINGLE'):
        MONSTER_MAP = {
            '通常怪兽': TYPE_NORMAL, '效果怪兽': TYPE_EFFECT,
            '融合怪兽': TYPE_FUSION, '同调怪兽': TYPE_SYNCHRO,
            '超量怪兽': TYPE_XYZ, '链接怪兽': TYPE_LINK,
            '连接怪兽': TYPE_LINK, '仪式怪兽': TYPE_RITUAL,
            '灵摆怪兽': TYPE_PENDULUM,
            'NORMAL': TYPE_NORMAL, 'EFFECT': TYPE_EFFECT,
            'FUSION': TYPE_FUSION, 'SYNCHRO': TYPE_SYNCHRO,
            'XYZ': TYPE_XYZ, 'LINK': TYPE_LINK,
            'RITUAL': TYPE_RITUAL, 'PENDULUM': TYPE_PENDULUM,
        }
        bit = MONSTER_MAP.get(scope_value, 0)
        return bool(card.ctype & TYPE_MONSTER) and bool(card.ctype & bit)
    if scope_type == 'ANY_MONSTER':
        return card.card_type_name == 'MONSTER'
    if scope_type == 'ANY_CARD':
        return True
    # 其他scope类型：保守视为不匹配（仅泛用cost）
    return False


def demand_driven_accessibility_bonus(card: Card, deck: list[Card]) -> float:
    """ACC需求驱动可达性: D中卡是否需要C?

    涵盖三种需求来源:
    1. 原子作用域需求（ARCHETYPE / RACE / LEVEL_EXACT / EXACT_NAME）
    2. 素材需求（其他额外卡组怪兽的召唤素材约束中需要C的种族/属性/字段等）
    3. Cost需求（其他卡的cost需要C作为cost载体——如凡人的施舍的丢弃cost）
    """
    bonus = 0.0
    for other in deck:
        if other.cname == card.cname:
            continue
        # --- 素材需求（检查其他卡的 MaterialRequirement） ---
        mat = material_requirement(other)
        if mat is not None:
            # 指名素材需求
            if hasattr(mat, 'named_material') and mat.named_material == card.cname:
                bonus += 0.25
            if hasattr(mat, 'named_materials') and card.cname in mat.named_materials:
                bonus += 0.25
            # 种族素材需求（spec例: 需要机械族素材的怪兽）
            if hasattr(mat, 'race_restriction') and mat.race_restriction and mat.race_restriction in card.crace:
                bonus += 0.2
            # 属性素材需求
            if hasattr(mat, 'attribute_restriction') and mat.attribute_restriction and mat.attribute_restriction in card.cattr:
                bonus += 0.15
            # 字段素材需求
            if hasattr(mat, 'archetype_restriction') and mat.archetype_restriction:
                if card.carchetypes and mat.archetype_restriction in card.carchetypes:
                    bonus += 0.2

        for _m, full, atoms in iter_effect_groups_full(other, ROW_MAIN):
            # --- 原子作用域需求 ---
            for a in atoms:
                for sg in (a.scopes_groups or []):
                    for s in sg:
                        st = s.scope_type if hasattr(s, 'scope_type') else ''
                        sv = s.value if hasattr(s, 'value') else ''
                        if st == 'ARCHETYPE' and sv in card.carchetypes:
                            bonus += 0.2
                        if st == 'RACE' and sv in card.crace:
                            bonus += 0.1
                        if st == 'LEVEL_EXACT' and sv == str(card.clevel or 0):
                            bonus += 0.1
                        if st == 'EXACT_NAME' and sv == card.cname:
                            bonus += 0.3  # 精确指名需求
            # --- Cost需求 ---
            for cost in meta_value(full, 'COSTS', []):
                # 泛用cost（丢弃、解放、送墓等）——任何卡都可以作为cost载体
                if cost.type in (
                    'COST_DISCARD',
                    'COST_TRIBUTE',
                    'COST_SEND_TO_GY',
                    'COST_SEND_SELF_TO_GY_FROM_HAND',
                ):
                    # spec例: 凡人的施舍→DDA += 0.8（高需求cost卡）
                    # 需要检查cost scope中是否有具体的卡匹配条件，非泛型cost才有高需求值
                    has_specific_match = False
                    # 检查cost.scope是否匹配C
                    if cost.scope and hasattr(cost.scope, 'scope_type') and hasattr(cost.scope, 'value'):
                        sc_st = cost.scope.scope_type
                        sc_sv = cost.scope.value
                        if _cost_scope_matches_card(sc_st, sc_sv, card):
                            bonus += 0.8
                            has_specific_match = True
                    # 检查cost.scope_constraints中是否有匹配C的
                    if not has_specific_match:
                        for sc in getattr(cost, 'scope_constraints', []):
                            if hasattr(sc, 'scope_type') and hasattr(sc, 'value'):
                                sc_st = sc.scope_type
                                sc_sv = sc.value
                                if _cost_scope_matches_card(sc_st, sc_sv, card):
                                    bonus += 0.8
                                    has_specific_match = True
                                    break
                    if not has_specific_match:
                        bonus += 0.1  # 泛用cost载体（无特定scope约束）
                # 精确指名cost
                if cost.scope and hasattr(cost.scope, 'scope_type') and cost.scope.scope_type == 'EXACT_NAME':
                    if cost.scope.value == card.cname:
                        bonus += 0.3
                # cost scope_constraints 中的EXACT_NAME
                for sc in getattr(cost, 'scope_constraints', []):
                    if hasattr(sc, 'scope_type') and sc.scope_type == 'EXACT_NAME' and sc.value == card.cname:
                        bonus += 0.3
    return min(bonus, 2.0)
