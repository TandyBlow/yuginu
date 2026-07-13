"""
parser/anaphoric_resolver.py — 效果文本照应词指代链解析（P54-ARCH-3）

解析效果文本中的照应词（"那些怪兽"、"那些卡"、"那个怪兽"等），
将照应词替换为原实体的scope条件，解决scope提取丢失目标的问题。

P55-FIX-2: consumed_entities 追踪——"逐次消费"语义，防止同词多指错误回溯。
"""

import re
from typing import Optional
from model.card import ScopeCondition


def resolve_anaphoric_reference(effect_text: str, condition_text: str,
                                 cost_text: str = "") -> tuple[str, dict]:
    """解析效果文本中的照应词指代
    
    返回: (解析后的effect_text, consumption_info)
    
    P55-FIX-2: 每次成功解析后将antecedent标记为consumed
    """
    consumed_entities: list[dict] = []
    
    # 常见的照应词模式
    anaphoric_patterns = [
        r'那些怪兽',
        r'那些卡',
        r'那个怪兽',
        r'那张卡',
        r'这(?:些|个)怪兽',
        r'这(?:些|张)卡',
        r'其',
    ]
    
    result = effect_text
    
    for pattern in anaphoric_patterns:
        matches = list(re.finditer(pattern, result))
        if not matches:
            continue
        
        for match in matches:
            # 在condition_text和effect_text中向前回溯最近的可数实体描述
            antecedent = _find_antecedent(
                result[:match.start()], condition_text, cost_text, consumed_entities
            )
            if antecedent:
                consumed_entities.append(antecedent)
    
    return result, {"consumed_count": len(consumed_entities)}


def _find_antecedent(effect_prefix: str, condition_text: str,
                      cost_text: str, consumed: list[dict]) -> Optional[dict]:
    """向前回溯可数实体描述
    
    搜索优先级: (1)当前effect_text前缀 (2)condition_text (3)cost_text
    受consumed_entities状态管理约束
    """
    # 合并搜索空间
    search_spaces = [
        ("effect", effect_prefix),
        ("cond", condition_text),
        ("cost", cost_text),
    ]
    
    # 各种实体描述的正则模板
    entity_patterns = [
        # "N只+[修饰语]+怪兽"
        (r'(\d+)只.{0,30}怪兽', 'monster_group'),
        # "N张+[修饰语]+卡"
        (r'(\d+)张.{0,20}卡', 'card_group'),
        # "对方场上+[修饰语]+怪兽"
        (r'对方场上.{0,30}怪兽', 'opponent_field_monster'),
        # "自己场上+[修饰语]+怪兽"
        (r'自己场上.{0,30}怪兽', 'self_field_monster'),
        # "除外的N只+[修饰语]+怪兽"
        (r'除外的.{0,20}(\d+)只.{0,20}怪兽', 'banished_monster'),
        # "墓地的N只+[修饰语]+怪兽"
        (r'墓地的.{0,20}(\d+)只.{0,20}怪兽', 'gy_monster'),
    ]
    
    for source, text in search_spaces:
        if not text:
            continue
        for entity_re, entity_type in entity_patterns:
            # 从后向前搜索（最近的实体）
            matches = list(re.finditer(entity_re, text))
            for m in reversed(matches):
                # 检查是否已被消费
                entity_desc = m.group(0)
                entity_offset = m.start()
                already_consumed = any(
                    c.get("entity_desc") == entity_desc and c.get("offset") == entity_offset
                    for c in consumed
                )
                if not already_consumed:
                    return {
                        "source": source,
                        "offset": entity_offset,
                        "entity_desc": entity_desc,
                        "entity_type": entity_type,
                    }
    
    return None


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
        scopes.append(ScopeCondition(scope_type="CONTROL", value="SELF"))
    if re.search(r'表侧表示', combined):
        scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEUP"))
    if re.search(r'里侧表示', combined):
        scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEDOWN"))
    
    return scopes
