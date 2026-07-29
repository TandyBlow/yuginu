"""finders_scan — 由 anaphoric_resolver.py 拆出"""

import re
import logging
from typing import Optional
from model.card import AtomEffect, ScopeCondition

from .constants import ANAPHORA_PREFIXES, ANAPHORA_SUFFIXES

def find_all_anaphora_in_order(effect_text: str) -> list[dict]:
    """
    按照照应词在effect_text中出现的先后顺序逐一提取。
    
    返回: list[{"text": str, "position": int, "anaphora_type": str}]
          按出现位置升序排列。
    """
    # 照应词正则（按匹配原文的pattern列表）
    anaphora_patterns = [
        (r'那些怪兽', 'MONSTER_PLURAL'),
        (r'那只怪兽', 'MONSTER_SINGULAR'),
        (r'那个怪兽', 'MONSTER_SINGULAR'),
        (r'那些卡', 'CARD_PLURAL'),
        (r'那张卡', 'CARD_SINGULAR'),
        (r'那个效果', 'EFFECT_SINGULAR'),
        (r'这(?:些|个)怪兽', 'MONSTER_PLURAL'),
        (r'这些卡', 'CARD_PLURAL'),
        (r'其', 'GENERIC'),
    ]
    
    occurrences = []
    for pattern, ana_type in anaphora_patterns:
        for m in re.finditer(pattern, effect_text):
            occurrences.append({
                'text': m.group(),
                'position': m.start(),
                'anaphora_type': ana_type,
                'end': m.end(),
            })
    
    # 按位置升序排列
    occurrences.sort(key=lambda x: x['position'])
    return occurrences


def is_consumed(entity_info: dict, consumed_entities: list[dict]) -> bool:
    """
    检查实体是否已被之前解析的照应词消费。
    """
    for consumed in (consumed_entities or []):
        # 同一source_field且offset匹配→已消费
        if (consumed.get('source') == entity_info.get('source_field')
                and abs(consumed.get('offset', -1) - entity_info.get('offset', -1)) < 5):
            return True
    return False


def replace_anaphora_with_scopes(anaphora: dict, scopes: list[ScopeCondition]) -> tuple[str, int]:
    """
    将照应词替换为scope条件的标记文本。
    返回 (replacement_text, replacement_end_position)。
    """
    # 构建scope描述文本
    scope_parts = []
    for s in scopes:
        if s.value:
            scope_parts.append(f"{s.scope_type}:{s.value}")
        else:
            scope_parts.append(s.scope_type)
    
    if scope_parts:
        replacement = f"[SCOPE:{':'.join(scope_parts)}]"
    else:
        replacement = "[SCOPE:GENERIC_ALL]"
    
    return replacement, len(replacement)


def find_recent_countable_entity(text: str, search_from_end: bool = False,
                                  exclude: Optional[list[dict]] = None) -> Optional[dict]:
    """
    从文本中搜索最近的可数实体描述，排除已消费实体和照应词本身。
    
    可数实体描述模式：
    - "[数量]只[scope]怪兽" (如"3只自己的机械族怪兽")
    - "[数量]张[scope]卡" (如"1张对方场上的魔法卡")
    - "[条件]的[类型]怪兽" (如"连接状态的表侧表示怪兽")
    
    排除：以照应词前缀（那些/那只/那个等）开头的匹配，避免将照应词误认为实体描述。
    
    返回: dict {"text": str, "offset": int, "source_field": str} | None
    """
    # 可数实体描述通用模式
    pattern = r'(?:\d+只)?(?:.{0,30}?)(?:怪兽|卡)(?:之[中内])?'
    
    matches = list(re.finditer(pattern, text))
    if not matches:
        return None
    
    # 从后向前遍历（找"最近"的），跳过已消费和照应词
    for m in reversed(matches):
        matched_text = m.group(0)
        # 跳过照应词匹配（如"那些怪兽"→非实体描述）
        if any(matched_text.startswith(prefix) for prefix in ANAPHORA_PREFIXES):
            continue
        # 跳过以照应词结尾的匹配（如"2张以上存在的场合，这张卡"→末端"这张卡"是照应词）
        if any(matched_text.endswith(suffix) for suffix in ANAPHORA_SUFFIXES):
            continue
        entity_info = {
            'text': matched_text,
            'offset': m.start(),
            'source_field': '...',  # caller填充真实source
        }
        if not is_consumed(entity_info, exclude):
            return entity_info
    
    return None


# ===== 以下函数实现 §2.6.1-§2.6.2 照应词指代解析公共接口 =====


def find_nearest_entity_description(text: str, anaphora_type: str) -> Optional[str]:
    """
    在文本中找最近的可数实体描述（§2.6.1）。

    可数实体描述的特征：
    - "[条件]的[类型]怪兽" (如"连接状态的表侧表示怪兽")
    - "[数量]只[类型]怪兽"
    - "[scope]的[类型]卡"

    从右向左扫描（取最近的）。
    """
    if anaphora_type in ('MONSTER_PLURAL', 'MONSTER_SINGULAR'):
        # 怪兽实体模式："[修饰词]+怪兽"
        entity_pattern = r'((?:.{0,30}?的)?(?:.{0,20}?)(?:怪兽))'
    elif anaphora_type in ('CARD_PLURAL', 'CARD_SINGULAR'):
        entity_pattern = r'((?:.{0,30}?的)?(?:.{0,20}?)(?:卡))'
    else:
        return None

    matches = list(re.finditer(entity_pattern, text))
    if matches:
        # 返回最后一个（最近的）匹配
        last_match = matches[-1]
        return last_match.group(1)
    return None
