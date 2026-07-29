"""resolvers_text — 由 anaphoric_resolver.py 拆出"""

import re
import logging
from typing import Optional
from model.card import AtomEffect, ScopeCondition

from .constants import log_warning, DEFAULT_SCOPE_GENERIC_ALL
from .finders_scan import find_all_anaphora_in_order, find_recent_countable_entity, replace_anaphora_with_scopes
from .finders_nearest import _find_nearest_entity_description
from .scopers import _build_scope_from_antecedent, _build_scope_from_antecedent_text

def resolve_anaphoric_references_consuming(effect_text: str, condition_text: str,
                                            cost_text: str = "") -> list[dict]:
    """
    P55-FIX-2升级版解析算法：显式追踪已消费的antecedent实体。

    按照照应词在effect_text中出现的先后顺序逐一解析，
    按文本顺序（condition_text → cost_text → effect_text片段）合并后从后向前
    搜索最近的可数非指代实体描述（§2.6.1 "最近的可数实体"规则）。

    与P54-ARCH-3的顺序回溯算法兼容：回溯搜索域为文本顺序合并的全文，
    从照应词位置向前回溯，而非按字段优先级硬编码搜索。

    返回 consumed_entities 列表，每个元素为：
      {"source": str, "offset": int, "entity_text": str, "entity_scopes": list[ScopeCondition]}
    """
    # 初始化已消费实体列表
    consumed_entities: list[dict] = []  # List[{source, offset, entity_text, entity_scopes}]
    # 保存对effect_text的修改追踪（用于多轮替换位置偏移校正）
    text_shift = 0
    modified_effect = effect_text

    # 文本顺序合并的基偏移量
    cond_base = 0
    cost_base = len(condition_text)
    eff_base = len(condition_text) + len(cost_text)

    # 按照照应词在effect_text中出现的先后顺序逐一解析
    anaphora_occurrences = find_all_anaphora_in_order(effect_text)

    for anaphora in anaphora_occurrences:
        # === 按文本顺序合并回溯域：condition_text + cost_text + effect_text[:position] ===
        anaphora_combined_pos = eff_base + anaphora['position']

        # 从三个字段分别搜素候选，记录其在合并文本中的绝对位置
        candidates = []

        # effect_text前缀片段
        text_before_anaphora = effect_text[:anaphora['position']]
        candidate = find_recent_countable_entity(text_before_anaphora, exclude=consumed_entities)
        if candidate:
            candidate['combined_pos'] = eff_base + candidate['offset']
            candidate['source_field'] = 'effect_text'
            candidates.append(candidate)

        # condition_text
        if condition_text:
            candidate = find_recent_countable_entity(condition_text, search_from_end=True,
                                                      exclude=consumed_entities)
            if candidate:
                candidate['combined_pos'] = cond_base + candidate['offset']
                candidate['source_field'] = 'condition_text'
                candidates.append(candidate)

        # cost_text
        if cost_text:
            candidate = find_recent_countable_entity(cost_text, search_from_end=True,
                                                      exclude=consumed_entities)
            if candidate:
                candidate['combined_pos'] = cost_base + candidate['offset']
                candidate['source_field'] = 'cost_text'
                candidates.append(candidate)

        # 选择距离照应词最近（combined_pos最大且小于照应词位置）的候选
        antecedent = None
        valid_candidates = [c for c in candidates if c['combined_pos'] < anaphora_combined_pos]
        if valid_candidates:
            antecedent = max(valid_candidates, key=lambda c: c['combined_pos'])

        if antecedent:
            # 从antecedent文本构建scope条件
            antecedent_scopes = _build_scope_from_antecedent_text(antecedent['text'])
            # 解析成功→标记为已消费
            consumed_entities.append({
                'source': antecedent['source_field'],
                'offset': antecedent['offset'],
                'entity_text': antecedent['text'],
                'entity_scopes': antecedent_scopes,
            })
            # 替换照应词为原实体的scope条件
            replacement, repl_len = replace_anaphora_with_scopes(anaphora, antecedent_scopes)
            pos = anaphora['position'] + text_shift
            modified_effect = modified_effect[:pos] + replacement + modified_effect[anaphora['end'] + text_shift:]
            text_shift += repl_len - (anaphora['end'] - anaphora['position'])
        else:
            # 无可用antecedent→warning→使用GENERIC_ALL
            log_warning(f"Unresolved anaphora '{anaphora['text']}' at position {anaphora['position']}")
            replacement, repl_len = replace_anaphora_with_scopes(anaphora, DEFAULT_SCOPE_GENERIC_ALL)
            pos = anaphora['position'] + text_shift
            modified_effect = modified_effect[:pos] + replacement + modified_effect[anaphora['end'] + text_shift:]
            text_shift += repl_len - (anaphora['end'] - anaphora['position'])

    return consumed_entities


def resolve_anaphoric_references(effect_text: str, condition_text: str,
                                   cost_text: str = "") -> dict:
    """解析效果文本中的照应词指代链（P54-ARCH-3）
    
    算法:
    1. 扫描effect_text中的照应词
    2. 回溯condition_text（或effect_text前半段）找最近的可数实体描述
    3. 将照应词替换为原实体的scope条件
    
    返回: {
        'resolved_scope': list[ScopeCondition],  # 从 antecedent 提取的 scope 条件
        'apply_to_atoms_after_position': int,     # 照应词位置——该位置之后的原子受此scope约束
        'consumed_count': int,                     # 成功解析的照应词数量
        'modified_text': str,                      # 解析后的文本（照应词已被替换标记）
    }
    
    P55-FIX-2: consumed_entities 追踪——"逐次消费"语义，防止同词多指错误回溯。
    """
    consumed_entities: list[dict] = []
    first_anaphora_match = None
    first_antecedent = None
    
    # 照应词正则（按优先级，匹配 §2.6.1 照应词类型表）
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
    
    result = effect_text
    
    for pattern, anaphora_type in anaphora_patterns:
        match = re.search(pattern, result)
        if match:
            # 确定回溯搜索域
            search_domain = condition_text + ' ' + result[:match.start()]
            
            # 在搜索域中找最近的可数实体描述
            antecedent = _find_nearest_entity_description(search_domain, anaphora_type, consumed_entities)
            
            if antecedent:
                consumed_entities.append(antecedent)
                if first_anaphora_match is None:
                    first_anaphora_match = match
                    first_antecedent = antecedent
                    # 构建scope条件
                    scope_conditions = _build_scope_from_antecedent(antecedent, condition_text, result)
                    # 替换照应词为空（scope由 caller 通过 atom scope 注入）
                    result = result[:match.start()] + result[match.end():]
                    return {
                        'resolved_scope': scope_conditions,
                        'apply_to_atoms_after_position': match.start(),
                        'consumed_count': len(consumed_entities),
                        'modified_text': result,
                    }
    
    return {
        'resolved_scope': [],
        'apply_to_atoms_after_position': -1,
        'consumed_count': len(consumed_entities),
        'modified_text': result,
    }


def resolve_anaphoric_reference(effect_text: str, condition_text: str,
                                 cost_text: str = "") -> tuple[str, dict]:
    """向后兼容包装器，委托给 resolve_anaphoric_references"""
    result = resolve_anaphoric_references(effect_text, condition_text, cost_text)
    return result["modified_text"], {"consumed_count": result["consumed_count"]}
