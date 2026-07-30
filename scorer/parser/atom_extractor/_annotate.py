"""_annotate — 由 atom_extractor.py 拆出"""

import re
from model.card import (
    Card, CardType, AtomEffect, ScopeCondition, Rider, BattlePosition, TargetOwner,
)
from parser.scope_extractor import extract_scope
from parser.anaphoric_resolver import resolve_anaphoric_references, extract_antecedent_scope

def _annotate_return_position(atoms: list, text: str):
    """为 RETURN_TO_DECK 类型原子标记精确位置子类型
    
    框架指定的精确正则：
    - 回到卡组最上面 / 返回卡组最上方 / 在卡组最上面放置 → TOP (×0.75)
    - 回到卡组最下面 / 返回卡组最下方 → BOTTOM (×0.45)
    - 无位置修饰 → RANDOM (×0.60)
    """
    from model.card import ReturnPosition
    for atom in atoms:
        if atom.type in ('SPIN', 'SPIN_TO_BOTTOM', 'RETURN_TO_EXTRA_DECK', 'RECOVER_TO_DECK'):
            if re.search(r'回到(?:自己|对方|持有者)?卡组最上面|返回(?:自己|对方|持有者)?卡组最上方|放回(?:自己|对方|持有者)?卡组最上面|弹回(?:自己)?(?:的)?卡组最上面|在卡组最上面放置', text):
                atom.return_position = ReturnPosition.TOP
            elif re.search(r'回到(?:自己|对方|持有者)?卡组最下面|返回(?:自己|对方|持有者)?卡组最下方|放回(?:自己|对方|持有者)?卡组最下面|放回(?:自己|对方|持有者)?卡组最下方', text):
                atom.return_position = ReturnPosition.BOTTOM
                if atom.type == 'SPIN':
                    atom.type = 'SPIN_TO_BOTTOM'
            elif re.search(r'(?:回到|返回|放回|弹回)(?:自己|对方|持有者)?卡组(?!最)', text):
                atom.return_position = ReturnPosition.RANDOM


# ===== P56-ARCH-4: L0/L1/L2透明度标记后处理 =====


_ATOM_SOURCE_LAYERS: dict[str, str] = {
    # L0: 直接从C的效果文本机械提取
    "DRAW_PURE": "L0_TEXT_EXTRACTABLE", "SEARCH_EXACT_NAME": "L0_TEXT_EXTRACTABLE",
    "DESTROY": "L0_TEXT_EXTRACTABLE", "BANISH": "L0_TEXT_EXTRACTABLE",
    "NEGATE_EFFECT_AND_DESTROY": "L0_TEXT_EXTRACTABLE",
    "SS_FROM_DECK": "L0_TEXT_EXTRACTABLE", "SS_FROM_GY": "L0_TEXT_EXTRACTABLE",
    "SS_SELF_FROM_HAND": "L0_TEXT_EXTRACTABLE", "SS_TOKEN": "L0_TEXT_EXTRACTABLE",
    "LP_DAMAGE": "L0_TEXT_EXTRACTABLE", "LP_RECOVER": "L0_TEXT_EXTRACTABLE",
    "ATK_GAIN": "L0_TEXT_EXTRACTABLE", "DEF_GAIN": "L0_TEXT_EXTRACTABLE",
    "TARGET_IMMUNE": "L0_TEXT_EXTRACTABLE", "EFFECT_DESTROY_IMMUNE": "L0_TEXT_EXTRACTABLE",
    "DESTROY_SUBSTITUTE": "L0_TEXT_EXTRACTABLE",
    "PLACE_IN_PENDULUM_ZONE": "L0_TEXT_EXTRACTABLE",
    "DESTROY_SUBSTITUTE_SEND_SELF": "L0_TEXT_EXTRACTABLE",
    "DESTROY_SUBSTITUTE_TRIBUTE_SELF": "L0_TEXT_EXTRACTABLE",
    "DESTROY_SUBSTITUTE_BANISH_SELF": "L0_TEXT_EXTRACTABLE",
    "DESTROY_SUBSTITUTE_DETACH": "L0_TEXT_EXTRACTABLE",
    "LEVEL_MODULATION": "L0_TEXT_EXTRACTABLE",
    "ATTRIBUTE_GRANT_ALL": "L0_TEXT_EXTRACTABLE",
    "ATTRIBUTE_CHANGE": "L0_TEXT_EXTRACTABLE",    # 补充24
    "RACE_GRANT": "L0_TEXT_EXTRACTABLE",
    "RACE_GRANT_ALL": "L0_TEXT_EXTRACTABLE",
    "RACE_CHANGE": "L0_TEXT_EXTRACTABLE",          # 补充24

    # L1: 通过D扫描重新计算
    "META_SPELL_SPEED_UPGRADE": "L1_D_COMPUTABLE",
    "META_PROTECTION_GRANT": "L1_D_COMPUTABLE",
    "META_ATK_DEF_AURA": "L1_D_COMPUTABLE",
    "META_COUNTER_PROTECTION": "L1_D_COMPUTABLE",
    "META_ACTIVATION_TIMING_EXPAND": "L1_D_COMPUTABLE",
    "COUNTER_PLACE": "L1_D_COMPUTABLE",
    # L2: 基于环境元知识的估算
    "LP_DAMAGE_EQUAL_TO_ATK": "L2_ENV_ESTIMATED",
    "OPPONENT_DRAW": "L2_ENV_ESTIMATED",
    "DICE_ROLL": "L2_ENV_ESTIMATED",
    "COIN_TOSS": "L2_ENV_ESTIMATED",
}


def annotate_data_source(atoms: list) -> list:
    """后处理：为原子标记数据来源层级"""
    from model.card import AtomEffect
    for atom in atoms:
        if isinstance(atom, AtomEffect) and atom.data_source_layer == "L0_TEXT_EXTRACTABLE":
            atom.data_source_layer = _ATOM_SOURCE_LAYERS.get(atom.type, "L0_TEXT_EXTRACTABLE")
    return atoms


def _annotate_source_locations_and(text: str, atoms: list) -> None:
    """P44-GAP-3C: 检测"各"AND来源模式，标记source_locations_and

    当效果文本包含"从手卡·卡组·墓地各把1只"等AND关系来源描述时，
    将对应原子的source_locations_and标记为True。
    """
    # 对应spec中的"各"提取正则：`从.{0,30}各.{0,5}(把|将)`
    if not re.search(r'从.{0,30}各.{0,5}(?:把|将)', text):
        return
    for atom in atoms:
        if isinstance(atom, AtomEffect) and len(atom.source_locations) >= 2:
            atom.source_locations_and = True



# === surgery: atom extraction helpers ===
