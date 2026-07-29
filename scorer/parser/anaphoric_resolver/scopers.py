"""scopers — 由 anaphoric_resolver.py 拆出"""

import re
import logging
from typing import Optional
from model.card import AtomEffect, ScopeCondition

def build_scope_from_description(description: str) -> list[ScopeCondition]:
    """
    从实体描述文本构建ScopeCondition列表（§2.6.2）。

    示例：
    "对方场上连接状态的表侧表示怪兽" →
      [ScopeCondition("CONTROL", "OPPONENT"),
       ScopeCondition("LOCATION", "FIELD"),
       ScopeCondition("LINK_STATE", "LINKED"),
       ScopeCondition("BATTLE_POSITION", "FACEUP"),
       ScopeCondition("CARD_TYPE", "MONSTER")]
    """
    scopes: list[ScopeCondition] = []

    if '对方' in description:
        scopes.append(ScopeCondition("CONTROL", "OPPONENT"))
    elif '自己' in description:
        scopes.append(ScopeCondition("CONTROL", "OWN"))

    if '场上' in description:
        scopes.append(ScopeCondition("LOCATION", "FIELD"))
    elif '墓地' in description:
        scopes.append(ScopeCondition("LOCATION", "GY"))

    if '连接状态' in description:
        scopes.append(ScopeCondition("LINK_STATE", "LINKED"))

    if '表侧表示' in description:
        scopes.append(ScopeCondition("BATTLE_POSITION", "FACEUP"))
    elif '里侧表示' in description:
        scopes.append(ScopeCondition("BATTLE_POSITION", "FACEDOWN"))

    if '怪兽' in description:
        scopes.append(ScopeCondition("CARD_TYPE", "MONSTER"))
    elif '魔法' in description:
        scopes.append(ScopeCondition("CARD_TYPE", "SPELL"))
    elif '陷阱' in description:
        scopes.append(ScopeCondition("CARD_TYPE", "TRAP"))

    return scopes


def _build_scope_from_antecedent(antecedent: dict, condition_text: str,
                                  effect_text: str) -> list[ScopeCondition]:
    """从antecedent实体描述中构建ScopeCondition列表
    
    支持: CONTROL (OWN/OPPONENT), BATTLE_POSITION (FACEUP/FACEDOWN),
          LINK_STATE (LINKED), LOCATION (FIELD/GY/BANISH), CARD_TYPE
    """
    scopes: list[ScopeCondition] = []
    entity_desc = antecedent.get("entity_desc", "")
    combined = condition_text + ' ' + effect_text
    
    # 控制权
    if '对方场上' in entity_desc or '对方场上' in combined:
        scopes.append(ScopeCondition(scope_type="CONTROL", value="OPPONENT"))
    elif '自己场上' in entity_desc or '自己场上' in combined:
        scopes.append(ScopeCondition(scope_type="CONTROL", value="OWN"))
    
    # 表示形式
    if re.search(r'表侧表示', entity_desc) or re.search(r'表侧表示', combined):
        scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEUP"))
    elif re.search(r'里侧表示', entity_desc) or re.search(r'里侧表示', combined):
        scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEDOWN"))
    
    # 连接状态
    if re.search(r'连接状态', entity_desc) or re.search(r'连接状态', combined):
        scopes.append(ScopeCondition(scope_type="LINK_STATE", value="LINKED"))
    if re.search(r'互相连接', entity_desc) or re.search(r'互相连接', combined):
        scopes.append(ScopeCondition(scope_type="LINK_STATE", value="MUTUAL_LINKED"))
    
    # 位置
    if '墓地' in entity_desc:
        scopes.append(ScopeCondition(scope_type="LOCATION", value="GY"))
    if '除外' in entity_desc:
        scopes.append(ScopeCondition(scope_type="LOCATION", value="BANISH"))
    if '场上' in entity_desc:
        scopes.append(ScopeCondition(scope_type="LOCATION", value="FIELD"))
    
    # 卡片类型
    if '魔法' in entity_desc:
        scopes.append(ScopeCondition(scope_type="CARD_TYPE", value="SPELL"))
    if '陷阱' in entity_desc:
        scopes.append(ScopeCondition(scope_type="CARD_TYPE", value="TRAP"))
    if '怪兽' in entity_desc:
        scopes.append(ScopeCondition(scope_type="CARD_TYPE", value="MONSTER"))
    
    return scopes


def _build_scope_from_antecedent_text(description: str) -> list[ScopeCondition]:
    """
    从antecedent文本（可数实体描述）构建ScopeCondition列表。
    与 build_scope_from_description 逻辑一致，供 resolve_anaphoric_references_consuming 使用。

    示例：
    "3只自己的机械族怪兽" →
      [ScopeCondition("CONTROL", "OWN"),
       ScopeCondition("CARD_TYPE", "MONSTER")]
    "对方场上连接状态的表侧表示怪兽" →
      [ScopeCondition("CONTROL", "OPPONENT"),
       ScopeCondition("LOCATION", "FIELD"),
       ScopeCondition("LINK_STATE", "LINKED"),
       ScopeCondition("BATTLE_POSITION", "FACEUP"),
       ScopeCondition("CARD_TYPE", "MONSTER")]
    """
    scopes: list[ScopeCondition] = []

    if '对方' in description:
        scopes.append(ScopeCondition("CONTROL", "OPPONENT"))
    elif '自己' in description:
        scopes.append(ScopeCondition("CONTROL", "OWN"))

    if '场上' in description:
        scopes.append(ScopeCondition("LOCATION", "FIELD"))
    elif '墓地' in description:
        scopes.append(ScopeCondition("LOCATION", "GY"))
    elif '除外' in description:
        scopes.append(ScopeCondition("LOCATION", "BANISH"))

    if '连接状态' in description:
        scopes.append(ScopeCondition("LINK_STATE", "LINKED"))
    if '互相连接' in description:
        scopes.append(ScopeCondition("LINK_STATE", "MUTUAL_LINKED"))

    if '表侧表示' in description:
        scopes.append(ScopeCondition("BATTLE_POSITION", "FACEUP"))
    elif '里侧表示' in description:
        scopes.append(ScopeCondition("BATTLE_POSITION", "FACEDOWN"))

    if '怪兽' in description:
        scopes.append(ScopeCondition("CARD_TYPE", "MONSTER"))
    elif '魔法' in description:
        scopes.append(ScopeCondition("CARD_TYPE", "SPELL"))
    elif '陷阱' in description:
        scopes.append(ScopeCondition("CARD_TYPE", "TRAP"))

    if '效果' in description:
        scopes.append(ScopeCondition("EFFECT", "ACTIVATED_EFFECT"))

    return scopes


# ===== 保留原 resolve_anaphoric_reference 别名以确保向后兼容 =====


def extract_antecedent_scope(effect_text: str, condition_text: str) -> list[ScopeCondition]:
    """从照应词的antecedent中提取scope条件
    
    当检测到照应词被解析后，从原实体描述中提取scope条件（含LINKED_STATE、
    CONTROL:OPPONENT、BATTLE_POSITION:FACEUP等）
    """
    scopes: list[ScopeCondition] = []
    combined = condition_text + effect_text
    
    # 检测各种scope条件
    if re.search(r'连接状态', combined):
        scopes.append(ScopeCondition(scope_type="LINK_STATE", value="LINKED"))
    if re.search(r'互相连接', combined):
        scopes.append(ScopeCondition(scope_type="LINK_STATE", value="MUTUAL_LINKED"))
    if '对方场上' in combined:
        scopes.append(ScopeCondition(scope_type="CONTROL", value="OPPONENT"))
    elif '自己场上' in combined:
        scopes.append(ScopeCondition(scope_type="CONTROL", value="OWN"))
    if re.search(r'表侧表示', combined):
        scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEUP"))
    if re.search(r'里侧表示', combined):
        scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEDOWN"))
    
    return scopes
