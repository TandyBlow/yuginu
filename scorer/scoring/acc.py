"""
scoring/acc.py — D₂ 可出性 (Accessibility)
衡量卡片在己方卡组中被成功打出/召唤/发动的容易程度。

ACC = 0.35 × ISD + 0.35 × Searchability + 0.30 × Conditions
"""

from model.card import Card, CardType, MonsterType, TriggerCondition
from probability_tables import clamp
from scoring.isd_extensions import (
    ritual_isd_adjustment, token_closed_loop_bonus,
    gemini_dual_state_isd, union_equip_state_vul, trap_monster_dual_type_icp,
    toon_isd_adjustment, xyz_change_path_bonus, counter_atk_estimate,
    xyz_overlay_alternative_isd, grave_vulnerability_bonus,
    demand_driven_accessibility_bonus,
)


def calculate_acc(card: Card, deck: list[Card]) -> float:
    """计算D₂ ACC (0~10)"""
    isd = _calculate_isd(card, deck)
    search_acc = _calculate_searchability(card, deck)
    cond = _calculate_conditions(card, deck)
    
    acc = 0.35 * isd + 0.35 * search_acc + 0.30 * cond
    return round(clamp(acc, 0, 10), 1)


def _calculate_isd(card: Card, deck: list[Card]) -> float:
    """出场难度 (Inherent Summoning Difficulty)，得分越高越容易出场"""
    base = 10.0
    
    if card.card_type != CardType.MONSTER:
        # 魔法/陷阱卡
        base = 9.5
        if card.card_type == CardType.TRAP:
            base -= 1.5  # 陷阱卡延迟发动
        return base
    
    if card.monster_type in (MonsterType.FUSION, MonsterType.SYNCHRO,
                               MonsterType.XYZ, MonsterType.LINK):
        # 额外卡组怪兽 — 基于素材数量/约束粗略判断
        base = 5.0
        # P47-SYSFIX-GAP11: 融合怪兽ISD根据素材约束细化
        if card.monster_type == MonsterType.FUSION:
            # 从效果文本中检测素材行特征
            et = card.effect_text
            # 精确卡名素材（如"「双天脚之鸿鹄」"）→ 每张-1.0
            exact_names = len(re.findall(r'\u300c([^\u300d]+)\u300d', et.split('\u3000')[0] if '\u3000' in et else et[:100]))
            # 字段约束素材（如"「双天」怪兽"）→ 每张-0.5
            archetype_mats = len(re.findall(r'\u300c[^\u300d]+\u300d怪兽', et))
            # 素材总数
            m_count = re.search(r'[×x](\d+)', et)
            mat_total = int(m_count.group(1)) if m_count else 2
            
            # 精确卡名素材惩罚
            base -= exact_names * 1.0
            # 字段约束素材惩罚（比泛用素材更窄）
            base -= min(archetype_mats * 0.5, 1.5)
            # 素材总数惩罚
            if mat_total >= 3:
                base -= (mat_total - 2) * 0.8
            
            # P47-SYSFIX-GAP12: 融合魔法可达性——D中是否有融合手段
            fusion_enablers = sum(1 for other in deck
                                 if other.name != card.name
                                 for eff in other.effects
                                 for a in eff.atoms
                                 if a.type in ("FUSION_SUMMON",) or 
                                    ('融合' in (eff.effect_text + eff.condition_text)))
            has_fusion_spell = any(
                '融合' in (other.effect_text) or '融合' in other.name
                for other in deck if other.name != card.name
            )
            if fusion_enablers > 0 or has_fusion_spell:
                base += min(fusion_enablers * 0.3 + (0.5 if has_fusion_spell else 0), 1.5)
        
        # 自我出场手段
        for eff in card.effects:
            if eff.trigger_condition == TriggerCondition.IGNITION_FROM_HAND:
                base = max(base, 7.5)
        if card.monster_type == MonsterType.LINK:
            base += 0.5  # 链接召唤素材最灵活
        return base
    
    # 主卡组怪兽
    level = card.level or 4
    
    # P30-ISSUE-3: 低等级固定密度分化修正
    if level == 1: level_isd_bonus = 1.0  # Lv1独享专属支援
    elif level == 2: level_isd_bonus = 0.5
    else: level_isd_bonus = 0.0
    
    if card.cannot_be_normal_summoned:
        # 只能特召
        has_self_ss = any(
            a.type in ("SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY")
            for eff in card.effects for a in eff.atoms
        )
        if has_self_ss:
            base = 8.0
        else:
            base = 5.0
    else:
        if level <= 4:
            base = 9.5
        elif level <= 6:
            base = 7.0
        else:
            base = 5.0
    
    # 自跳手段覆盖
    has_self_ss = any(
        a.type in ("SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH")
        for eff in card.effects for a in eff.atoms
    )
    if has_self_ss:
        base = max(base, 8.5)
    
    # Spirit折扣
    if card.is_spirit or card.inferred_spirit:
        base -= 0.5
    
    # D中祭品供给修正
    tribute_support = sum(
        1 for other in deck
        if other.name != card.name
        for eff in other.effects
        for a in eff.atoms
        if a.type == "SS_TOKEN"
    )
    base += level_isd_bonus
    if level and level >= 5:
        base += min(tribute_support * 0.3, 1.5)
    
    # ISD扩展修正
    base += ritual_isd_adjustment(card, deck)
    base += token_closed_loop_bonus(card, deck)
    if card.is_gemini:
        base = gemini_dual_state_isd(card, deck)  # 二重怪兽使用专用ISD
    base += union_equip_state_vul(card, deck)
    base += trap_monster_dual_type_icp(card, deck)
    base += toon_isd_adjustment(card, deck)
    base += xyz_change_path_bonus(card, deck)
    base += xyz_overlay_alternative_isd(card, deck)
    base += grave_vulnerability_bonus(card, deck)
    base += demand_driven_accessibility_bonus(card, deck)
    
    return clamp(base, 1, 10)


def _calculate_searchability(card: Card, deck: list[Card]) -> float:
    """检索可达性 — D中有多少卡能检索C"""
    searchers = 0
    for other in deck:
        if other.name == card.name:
            continue
        for eff in other.effects:
            for atom in eff.atoms:
                if atom.type and atom.type.startswith("SEARCH"):
                    # 粗略判定：有检索能力的卡
                    searchers += 1
                    break
    
    # P45-GAP-SEARCHCARD: SEARCH_ACC card_type filter
    # 检查检索scope是否精确匹配C的卡片类型
    archetype_searchers = 0
    card_type_searchers = 0
    for other in deck:
        if other.name == card.name:
            continue
        if card.archetypes & other.archetypes:
            for eff in other.effects:
                for atom in eff.atoms:
                    if "SEARCH" in (atom.type or ""):
                        archetype_searchers += 1
                        # 检查scope内card_type是否匹配
                        for sg in (atom.scopes_groups or []):
                            for s in sg:
                                if hasattr(s, 'scope_type') and s.scope_type == 'CARD_TYPE':
                                    if (s.value == 'MONSTER' and card.card_type.name == 'MONSTER') or                                        (s.value == card.card_type.name):
                                        card_type_searchers += 1
                        break
    
    base = 5.0 + searchers * 0.8 + archetype_searchers * 0.4 + card_type_searchers * 0.3
    return clamp(base, 0, 10)


def _calculate_conditions(card: Card, deck: list[Card]) -> float:
    """条件约束扣分 — 效果发动所需的场上/墓地/手卡条件"""
    base = 10.0
    
    for eff in card.effects:
        if eff.trigger_condition in (
            TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
            TriggerCondition.ON_ACTIVATION_CONDITIONAL,
        ):
            base -= 1.5
        if eff.trigger_condition == TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH:
            base -= 2.0
    
    # 自肃扣分
    for eff in card.effects:
        for lock in eff.self_lock:
            base -= 0.5
    
    return clamp(base, 0, 10)
