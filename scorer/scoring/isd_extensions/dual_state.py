from model.card import effect_heads
from model.card import get_trigger_condition

"""isd_extensions.dual_state — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from database.card_db import TYPE_MONSTER, TYPE_GEMINI, TYPE_UNION, TYPE_TRAP_MONSTER
from utils import clamp

from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, declaration_first_name, ROW_MAIN, iter_effect_groups_full, meta_value
from database.card_db import TYPE_RITUAL

def extract_token_level(card: Card) -> int:
    """
    P41-10: 从C的SS_TOKEN原子中提取衍生物等级。
    若C有多个SS_TOKEN原子，返回第一个有明确等级的；
    若均无明确等级，返回0。
    """
    for _, _, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for a in atoms:
            if a.type == "SS_TOKEN" and a.token_level > 0:
                return a.token_level
    return 0


def extract_token_count(card: Card) -> float:
    """
    P41-10: 从C的SS_TOKEN原子中提取衍生物生成数量。
    若C有多个SS_TOKEN原子，求和。
    """
    total = 0.0
    for _, _, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for a in atoms:
            if a.type == "SS_TOKEN":
                total += a.quantity
    return total


def token_closed_loop_bonus(card: Card, deck: list[Card]) -> float:
    """
    Token→仪式解放闭环建模 (P41-10):
    如果C有SS_TOKEN原子且生成的token有明确level，
    则检查D中的仪式怪兽和上级召唤怪兽是否能被这些token满足解放/祭品需求。
    形成"仪式出场→弹怪→结束阶段回手+生token→下回合用token再次仪式召唤"的封闭循环。
    
    返回值合并到ACC score，对应spec中的TO_score。
    """
    if not (card.ctype & TYPE_MONSTER):
        return 0.0

    # 检查C是否有SS_TOKEN原子且token有明确等级
    generates_tokens = False
    token_level = 0
    token_count = 0.0
    for _, _, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for a in atoms:
            if a.type == "SS_TOKEN":
                generates_tokens = True
                if a.token_level > 0:
                    token_level = a.token_level
                token_count += a.quantity

    if not generates_tokens or token_level == 0:
        return 0.0

    bonus = 0.0

    # 遍历D中的仪式怪兽
    for ritual in deck:
        if not (ritual.ctype & TYPE_RITUAL):
            continue
        # 检查是否需要仪式魔法（RITUAL_SPELL_REQUIRED声明原子非空=有指定仪式魔法）
        if not declaration_first_name(ritual, "RITUAL_SPELL_REQUIRED"):
            continue
        required_level_sum = ritual.clevel or 0
        if required_level_sum <= 0:
            continue
        if token_level * token_count >= required_level_sum:
            closed_loop_bonus = min(1.5, (token_level * token_count) / required_level_sum * 0.8)
            # 自我闭环额外溢价：C→token→C再次出场
            if ritual.cname == card.cname:
                closed_loop_bonus += 0.5
            bonus += closed_loop_bonus * 0.8
            break

    # 遍历D中的上级召唤地狱怪兽（token作为祭品的通用价值）
    # spec: for each tribute_monster in D where tribute_monster.level >= 5
    for tribute_monster in deck:
        tribute_level = tribute_monster.clevel or 0
        if tribute_level < 5:
            continue
        if token_level * token_count >= tribute_level:
            bonus += 0.3
            break

    return bonus


def gemini_dual_state_isd(card: Card, deck: list[Card]) -> float:
    """
    二重怪兽双态ISD建模 (P45-GAP-GEMINI):
    - 通常态: 作为通常怪兽出场，低门槛
    - 效果态: 需要再度召唤（额外通召权消耗）
    """
    if not bool(card.ctype & TYPE_GEMINI):
        return 0.0
    
    # 通常态ISD基本同等级通常怪兽
    level = card.clevel or 4
    if level <= 4:
        normal_isd = 8.5
    elif level <= 6:
        normal_isd = 6.5
    else:
        normal_isd = 4.5
    
    # 效果态ISD = 通常态 - 再度召唤成本
    effect_isd = normal_isd - 2.0  # 额外通召权消耗
    
    # 双态取max（玩家可选择性停留于通常态）
    return max(normal_isd, effect_isd)


def union_equip_state_vul(card: Card, deck: list[Card]) -> float:
    """
    同盟怪兽装备态VUL修正 (P45-GAP-UNION):
    - 装备态留在魔陷区→不被怪兽攻击
    - 但可被魔陷去除
    """
    if not bool(card.ctype & TYPE_UNION):
        return 0.0
    
    vul_bonus = 0.0
    
    # 装备态: 免疫战斗破坏（SELF_EQUIP_ABILITY 原子读，4b-18）
    has_equip_ability = any(
        meta_value(full, 'SELF_EQUIP_ABILITY', None) is not None
        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
    )
    if has_equip_ability:
        vul_bonus += 0.5  # 战斗免疫
        vul_bonus -= 0.3  # 魔陷区更易被风除去

    # 代破能力
    has_substitute = any(
        get_trigger_condition(m) == TriggerCondition.PASSIVE_SUBSTITUTE
        for m in effect_heads(card, ROW_MAIN)
    )
    if has_substitute:
        vul_bonus += 0.8  # 代破 = 双倍生存
    
    return vul_bonus


def trap_monster_dual_type_icp(card: Card, deck: list[Card]) -> float:
    """
    陷阱怪兽双重卡片类型ICP修正 (P45-GAP-TRAPMON):
    - 既是陷阱卡也是怪兽卡
    - 免疫针对怪兽/陷阱的单类型去除
    """
    if not bool(card.ctype & TYPE_TRAP_MONSTER):
        return 0.0
    
    bonus = 0.0
    
    # 双类型免疫
    # 不会被"选场上1只效果怪兽"类效果选取（陷阱状态下不算怪兽）
    # 但会被"选场上1张魔法·陷阱卡"类效果选取
    # 净效果：略正向（对手需要更泛用的去除）
    bonus += 0.4
    
    # 陷阱态ATK/DEF
    if card.catk and card.catk >= 2000:
        bonus += 0.3
    
    return bonus

# P45-GAP-TOON: Toon怪兽ISD/OBB机制（GAP-15修复）
