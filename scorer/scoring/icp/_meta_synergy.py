from model.card import get_trigger_condition

"""_meta_synergy — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import List, Optional

from model.card import (
    Card, TriggerCondition, ScopeCondition, MetaEffectType, ROW_MAIN,
    iter_effect_groups,

)


from ._meta_value import calculate_meta_effect_value, calculate_reachability
from ._scope_match import _scope_condition_matches_card
from ._cost import estimate_db_delta_from_ss_upgrade, estimate_vul_improvement, estimate_combat_value_gain

def _calc_meta_effect_synergy(card: Card, deck: List[Card]) -> float:
    """SYN阶段完整D-scan元效果价值（§2.3.2.2精确公式）

    遍历card的所有元效果原子，对每个元效果使用calculate_meta_effect_value
    进行完整的卡组扫描，计算被影响卡的价值增量总和。
    """
    total = 0.0
    for _, atoms in iter_effect_groups(card, ROW_MAIN):
        for atom in atoms:
            if atom.meta_effect_type is not None:
                mt = atom.meta_effect_type
                scope = atom.meta_effect_scope
                total += calculate_meta_effect_value(card, deck, mt, scope)
    return total


def calculate_meta_effect_synergy(C: Card, D: List[Card]) -> float:
    """§5.10: 计算C的元效果对D中其他卡的协同贡献（spec公开接口）

    元效果是"赋能型"TO——C不是直接触发X的效果，
    而是让X的效果变得更有价值。这不同于传统TO的"C对X提供支援/检索/苏生"。

    §5.10 spec算法实现。遍历C的effects，对每条效果检查其是否为
    PASSIVE_META_GRANT类型，若是对D中每张X评估元效果赋能的价值增量。
    对于非PASSIVE_META_GRANT但含meta effect atom的效果，委托_comprehensive
    版本全面处理。
    """
    meta_synergy = 0.0

    # §5.10 spec精确路径：仅处理effect.trigger_condition == PASSIVE_META_GRANT
    for m, atoms in iter_effect_groups(C, ROW_MAIN):
        if get_trigger_condition(m) == TriggerCondition.PASSIVE_META_GRANT:
            meta = parse_meta_effect_grant(m, atoms)
            if meta is None:
                continue
            for X in D:
                if X.cname == C.cname:
                    continue
                if scope_matches(X, meta["affected_scope"]):
                    mt = meta["meta_type"]
                    if mt == MetaEffectType.META_SPELL_SPEED_UPGRADE:
                        db_delta = estimate_db_delta_from_ss_upgrade(X)
                        meta_synergy += db_delta * calculate_reachability(C, X, meta["affected_scope"])
                    elif mt == MetaEffectType.META_PROTECTION_GRANT:
                        vul_improvement = estimate_vul_improvement(X, meta)
                        meta_synergy += vul_improvement * 0.5
                    elif mt == MetaEffectType.META_ATK_DEF_AURA:
                        combat_gain = estimate_combat_value_gain(X, meta)
                        meta_synergy += combat_gain * 0.3

    # 非PASSIVE_META_GRANT但含meta effect atom的效果 → 全面扫描兜底
    meta_synergy += _calc_meta_effect_synergy_non_passive_meta_grant(C, D)

    meta_synergy /= max(len(D), 1)
    return meta_synergy


def _calc_meta_effect_synergy_non_passive_meta_grant(card: Card, deck: List[Card]) -> float:
    """扫描非PASSIVE_META_GRANT效果中的meta_effect_type原子（兜底路径）"""
    total = 0.0
    for m, atoms in iter_effect_groups(card, ROW_MAIN):
        if get_trigger_condition(m) == TriggerCondition.PASSIVE_META_GRANT:
            continue  # 已在calculate_meta_effect_synergy主路径处理
        for atom in atoms:
            if atom.meta_effect_type is not None:
                total += calculate_meta_effect_value(card, deck, atom.meta_effect_type, atom.meta_effect_scope)
    return total


def parse_meta_effect_grant(meta, atoms) -> Optional[dict]:
    """§5.10 spec: 从效果中提取元效果信息（meta.meta_type, meta.affected_scope）

    从效果的atoms中查找第一个带meta_effect_type的atom，
    返回 {"meta_type": MetaEffectType, "affected_scope": List[ScopeCondition]}。
    若无任何atom携带meta_effect_type，返回None。

    与原detect_passive_meta_grant的区别：后者从原始文本检测元效果模式
    （parser阶段），而此函数在scoring阶段从已解析的原子中提取信息。
    """
    for atom in atoms:
        if atom.meta_effect_type is not None:
            return {
                "meta_type": atom.meta_effect_type,
                "affected_scope": atom.meta_effect_scope or [],
                "source_text": meta.effect_text or "",
            }
    return None


def _meta_effect_grant_bonus(card: Card) -> float:
    """计算C通过元效果赋予D中其他卡的价值
    P54-ARCH-1: 精确公式 = Σ(被影响卡i的价值增量 × reachability_i / D_size)
    P57-FIX-3: META_COUNTER_PROTECTION特殊计算
    
    保守基线：在ICP阶段(D未传入)使用默认估值。
    SYN阶段的完整D-scan通过 _calc_meta_effect_synergy 给出精确值。
    """
    bonus = 0.0
    for m, atoms in iter_effect_groups(card, ROW_MAIN):
        for atom in atoms:
            if atom.meta_effect_type is not None:
                mt = atom.meta_effect_type.name if hasattr(atom.meta_effect_type, 'name') else str(atom.meta_effect_type)
                base = atom.base_value if atom.base_value != 0.0 else 2.5
                
                # scope quality: 字段级=0.55, 场上连接怪兽=0.70, 墓地怪兽=0.65
                scope_q = 0.65
                if atom.meta_effect_scope:
                    for sc in atom.meta_effect_scope:
                        if sc.scope_type == "ARCHETYPE":
                            scope_q = 0.55
                        elif sc.scope_type == "SELF_ONLY":
                            scope_q = 1.0
                        elif sc.scope_type == "CARD_TYPE" and sc.value in ("LINK", "LINKED"):
                            scope_q = 0.70
                        elif sc.scope_type == "LOCATION" and sc.value == "GY":
                            scope_q = 0.65
                        elif sc.scope_type == "LOCATION" and sc.value == "FIELD":
                            scope_q = 0.70
                
                # P57-FIX-3: META_COUNTER_PROTECTION——通过反制主动保护队友
                if mt == "META_COUNTER_PROTECTION":
                    counter_rate = getattr(atom, 'counter_success_rate', 0.85)
                    # 此处使用ICP阶段保守估值：约1~3只D中卡片受益
                    expected_beneficiaries = 3
                    base = expected_beneficiaries * 0.35 * counter_rate / 1.0
                
                # condition_satisfaction概率：P(C在场且元效果活跃)
                atk = card.catk or 1500
                if atk >= 3000: P_persist = 0.90
                elif atk >= 2500: P_persist = 0.85
                elif atk >= 2000: P_persist = 0.75
                elif atk >= 1500: P_persist = 0.65
                else: P_persist = 0.50
                # PASSIVE_META_GRANT: 只要卡在场上一直适用
                if get_trigger_condition(m).name == "PASSIVE_META_GRANT":
                    P_affected = P_persist  # 持续适用，但C越脆弱有效期越短
                else:
                    P_affected = 0.70
                
                # 归一化：base × scope质量 × 存活概率 × ICP缩放
                bonus += base * scope_q * P_affected * 0.6
    return bonus


# ===== P54-ARCH-1: 元效果子系统 精确公式（§2.3.2.2规范）=====


def scope_matches(X: Card, affected_scope: List[ScopeCondition]) -> bool:
    """§5.10 spec: 检查卡X是否匹配元效果的affected_scope范围

    对affected_scope中的每条ScopeCondition逐一检查，
    全部匹配才返回True（AND语义）。
    """
    if not affected_scope:
        return True
    for sc in affected_scope:
        if not _scope_condition_matches_card(X, sc):
            return False
    return True
