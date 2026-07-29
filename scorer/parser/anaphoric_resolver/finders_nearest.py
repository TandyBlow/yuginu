"""finders_nearest — 由 anaphoric_resolver.py 拆出"""

import re
import logging
from typing import Optional
from model.card import AtomEffect, ScopeCondition

from .constants import ANAPHORA_PREFIXES, ANAPHORA_SUFFIXES

def _find_nearest_entity_description(search_domain: str, anaphora_type: str,
                                      consumed: list[dict]) -> Optional[dict]:
    """在搜索域中找最近的可数实体描述
    受consumed_entities状态管理约束（P55-FIX-2）
    """
    # 各种实体描述的正则模板
    entity_patterns = [
        (r'(\d+)只.{0,30}怪兽', 'monster_group'),
        (r'(\d+)张.{0,20}卡', 'card_group'),
        (r'对方场上.{0,30}怪兽', 'opponent_field_monster'),
        (r'自己场上.{0,30}怪兽', 'self_field_monster'),
        (r'除外的.{0,20}(\d+)只.{0,20}怪兽', 'banished_monster'),
        (r'墓地的.{0,20}(\d+)只.{0,20}怪兽', 'gy_monster'),
        (r'那张.{0,10}卡', 'card_singular'),
        (r'那只.{0,10}怪兽', 'monster_singular'),
        # 效果描述（用于 EFFCT_SINGULAR 类型）
        (r'发动.{0,20}效果', 'effect_activation'),
        (r'.{0,15}效果.{0,10}发动', 'effect_activation'),
        (r'.{0,20}效果的?', 'effect_generic'),
        # 泛用回退：搜索域末尾的实体性名词的裸模式
        (r'(?:那只|那个|这张|该).{0,8}(?:怪兽|卡|效果)', 'generic_singular'),
    ]
    
    found_candidates = []
    for entity_re, entity_type in entity_patterns:
        matches = list(re.finditer(entity_re, search_domain))
        for m in matches:
            entity_desc = m.group(0)
            # P54-ARCH-3 FIX: 排除照应词前缀（如"这张卡"→"这张"为自我指代，非前置实体）
            if any(entity_desc.startswith(prefix) for prefix in ANAPHORA_PREFIXES):
                continue
            # P54-ARCH-3 FIX: 排除照应词后缀——匹配到的文本以已知照应词结尾（如"2张以上存在的场合，这张卡"）
            if any(entity_desc.endswith(suffix) for suffix in ANAPHORA_SUFFIXES):
                continue
            already_consumed = any(
                c.get("entity_desc") == entity_desc and c.get("offset") == m.start()
                for c in consumed
            )
            if not already_consumed:
                found_candidates.append({
                    "offset": m.start(),
                    "entity_desc": entity_desc,
                    "entity_type": entity_type,
                    "match_end": m.end(),
                })
    
    # 返回最近的（offset最大的）候选
    if found_candidates:
        return max(found_candidates, key=lambda x: x["offset"])
    return None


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
