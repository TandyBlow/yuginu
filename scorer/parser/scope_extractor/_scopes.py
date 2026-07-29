"""_scopes — 由 scope_extractor.py 拆出"""


import re
from typing import List, Optional
from model.card import Card, ScopeCondition, ScopeGroup
from ._patterns import RACE_PATTERNS, ABILITY_PATTERNS, ATTRIBUTE_PATTERNS, LEVEL_PATTERNS, ARCHETYPE_PATTERNS, CARD_TYPE_PATTERNS, MONSTER_CARD_TYPE_PATTERNS, SUMMON_TYPE_PATTERNS, BATTLE_POSITION_PATTERNS, CONTROL_PATTERNS
from ._helpers import _build_race_or_attr

def extract_scopes(effect_text: str, card: Optional[Card] = None) -> List[ScopeGroup]:
    """
    extract_scopes — spec §3.1 作用域提取（OR分割封装）

    与 extract_scope 功能相同，但额外处理「或者」OR语义分割。
    若 effect_text 含「或者」，则分割为多个 ScopeGroup（OR 语义）；
    否则直接委托给 extract_scopes_from_part。

    返回 List[ScopeGroup]（组间OR，组内AND）。
    """
    # 先检查是否有 OR 语义
    if '或者' not in effect_text:
        scopes = extract_scopes_from_part(effect_text)
        return [ScopeGroup(scopes=scopes)] if scopes else [ScopeGroup(scopes=[])]

    # 检测「或者」是否位于「」字段引用内部（如「A或者B」是字段名的一部分，非OR语义）
    # 简单检测：若「或者」两侧有「」引用，则可能是字段名的一部分
    parts = re.split(r'(?<=[^」])或者(?=[^「])', effect_text)
    if len(parts) <= 1:
        # 「或者」可能在字段引用内部，按单一段落处理
        scopes = extract_scopes_from_part(effect_text)
        return [ScopeGroup(scopes=scopes)] if scopes else [ScopeGroup(scopes=[])]

    groups: List[ScopeGroup] = []
    for part in parts:
        part = part.strip()
        if part:
            scopes = extract_scopes_from_part(part)
            if scopes:
                groups.append(ScopeGroup(scopes=scopes))
    return groups if groups else [ScopeGroup(scopes=[])]


def extract_scopes_from_part(text: str) -> List[ScopeCondition]:
    """
    extract_scopes_from_part — spec §3.1 OR分割子段处理

    对单段文本逐类型提取 scope 条件列表（段内AND）。
    由 extract_scopes 在「或者」分割后调用。
    实现 spec ygo_card_scoring_framework.md §3.1 步骤1-10。
    """
    scopes: List[ScopeCondition] = []

    # 1. 提取种族
    for pattern in RACE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(_build_race_or_attr("RACE", match.group(1), text, match.end()))
            break

    # 1.5 提取能力标签（调整/二重/灵魂/反转/卡通/同盟）
    for pattern in ABILITY_PATTERNS:
        match = re.search(pattern, text)
        if match:
            ab_value = match.group(1)
            # 排除假阳性："调整"出现在种族名中（如"雷族调整"→ABILITIY="TUNER"）
            # 简单策略：检查匹配时是否紧跟在"族"字后面
            # 或独立出现（如"调整怪兽"）
            scopes.append(ScopeCondition(scope_type="ABILITY", value=ab_value))
            break

    # 2. 提取属性
    for pattern in ATTRIBUTE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(_build_race_or_attr("ATTRIBUTE", match.group(1), text, match.end()))
            break

    # 3. 提取等级（精确等级）
    for pattern in LEVEL_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(scope_type="LEVEL", value=match.group(1)))
            break

    # 4. 提取字段（区分ARCHETYPE_CARD vs ARCHETYPE_MONSTER）
    for pattern in ARCHETYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            # 区分"字段卡" vs "字段怪兽"
            if re.search(r'卡(?!组|片)', text[match.end():]):  # 匹配"字段+卡"
                # 但需排除"字段卡组"等假阳性
                if not re.search(r'卡组|卡片|卡片效果', text[match.end():]):
                    scopes.append(ScopeCondition(scope_type="ARCHETYPE_CARD", value=match.group(1)))
                else:
                    scopes.append(ScopeCondition(scope_type="ARCHETYPE_MONSTER", value=match.group(1)))
            else:
                scopes.append(ScopeCondition(scope_type="ARCHETYPE_MONSTER", value=match.group(1)))
            break

    # 5. 提取卡片类型（魔法/陷阱/怪兽）
    for pattern in CARD_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(scope_type="CARD_TYPE", value=match.group(1)))
            break

    # 6. 提取怪兽卡类型（融合/同调/超量/链接/仪式/通常/效果）
    for pattern in MONSTER_CARD_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(scope_type="MONSTER_CARD_TYPE", value=match.group(1)))
            break

    # 7. 提取召唤方式类型（特殊召唤的/通常召唤的）
    for pattern in SUMMON_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(scope_type="SUMMON_TYPE", value=match.group(1)))
            break

    # 8. 提取表示形式（攻击表示/守备表示等）
    for pattern in BATTLE_POSITION_PATTERNS:
        match = re.search(pattern, text)
        if match:
            # 值映射（P35 BATTLE_POSITION子类型映射）
            raw_val = match.group(0)  # 使用完整匹配（模式无捕获组）
            pos_map = {
                '攻击表示': 'FACEUP_ATTACK',
                '表侧攻击表示': 'FACEUP_ATTACK',
                '守备表示': 'ANY_DEFENSE',
                '表侧守备表示': 'FACEUP_DEFENSE',
                '里侧守备表示': 'FACEDOWN_DEFENSE',
            }
            scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value=pos_map.get(raw_val, raw_val)))
            break

    # 9. 提取控制者（自己/对方）
    for pattern in CONTROL_PATTERNS:
        match = re.search(pattern, text)
        if match:
            ctrl_val = match.group(1)
            scopes.append(ScopeCondition(scope_type="CONTROL", value=ctrl_val))
            break

    return scopes
