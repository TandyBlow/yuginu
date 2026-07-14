"""
parser/anaphoric_resolver.py — 效果文本照应词指代链解析（P54-ARCH-3）

解析效果文本中的照应词（"那些怪兽"、"那些卡"、"那个怪兽"等），
将照应词替换为原实体的scope条件，解决scope提取丢失目标的问题。

P55-FIX-2: consumed_entities 追踪——"逐次消费"语义，防止同词多指错误回溯。
"""

import re
import logging
from typing import Optional
from model.card import AtomEffect, ScopeCondition


logger = logging.getLogger(__name__)


# ===== 常量定义 =====

DEFAULT_SCOPE_GENERIC_ALL: list[ScopeCondition] = [
    ScopeCondition(scope_type="GENERIC_ALL", value="ALL"),
]
"""照应词无可用antecedent时的fallback scope条件。"""

# 照应词前缀集合——用于排除非实体描述的匹配（§2.6.1）
ANAPHORA_PREFIXES: set[str] = {
    '那些', '那只', '那个', '这张', '这类', '该', '其',
    '这些', '这个', '该怪兽', '该卡',
}

# 照应词完整后缀集合——用于排除匹配到照应词本身的实体描述
# 当 find_recent_countable_entity / _find_nearest_entity_description 匹配的文本
# 以这些已知照应词结尾时，表示匹配到了照应词而非前置实体，应排除。
# 例如 (\d+)张.{0,20}卡 匹配到 "2张以上存在的场合，这张卡" 末端 "这张卡" 是照应词。
ANAPHORA_SUFFIXES: set[str] = {
    '那些怪兽', '那只怪兽', '那个怪兽', '那些卡', '那张卡',
    '那个效果', '这张卡', '这些怪兽', '这些卡',
}


def log_warning(message: str) -> None:
    """记录照应词解析警告。"""
    logger.warning(f"[AnaphoricResolver] {message}")


# ===== P55-FIX-2 新增辅助函数 =====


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
        (r'这(?:些|张)卡', 'CARD_PLURAL'),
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
        (r'这(?:些|张)卡', 'CARD_PLURAL'),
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

def resolve_anaphoric_reference(effect_text: str, condition_text: str,
                                 cost_text: str = "") -> tuple[str, dict]:
    """向后兼容包装器，委托给 resolve_anaphoric_references"""
    result = resolve_anaphoric_references(effect_text, condition_text, cost_text)
    return result["modified_text"], {"consumed_count": result["consumed_count"]}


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
        scopes.append(ScopeCondition(scope_type="CONTROL", value="OWN"))
    if re.search(r'表侧表示', combined):
        scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEUP"))
    if re.search(r'里侧表示', combined):
        scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEDOWN"))
    
    return scopes


def resolve_anaphoric_references_in_atoms(
    amplification_atoms: list[AtomEffect],
    condition_text: str,
    cost_text: str = ""
) -> list[AtomEffect]:
    """P55-ARCH-4: 解析 amplification 原子中的照应词引用

    对 AmplificationCondition 中的照应词（如"那些怪兽"）进行 antecedent 解析，
    将解析出的 scope 条件注入到对应的 AtomEffect 中。

    与 resolve_anaphoric_references_consuming 不同之处：
    - 输入为已解析的原子列表（而非原始文本）
    - 返回原子列表（附加 scope 条件），供调用者直接替换 amplification_atoms

    Args:
        amplification_atoms: 从 amplification_text 解析出的原子列表
        condition_text: condition_text 字段（作为 antecedent 搜索域）
        cost_text: cost_text 字段（作为 antecedent 搜索域）

    Returns:
        注入 scope 条件后的原子列表
    """
    # 委托给 resolve_anaphoric_references 获取 scope
    anaphoric_result = resolve_anaphoric_references(
        "", condition_text, cost_text
    )
    if anaphoric_result["consumed_count"] > 0:
        resolved_scope = anaphoric_result.get("resolved_scope", [])
        if resolved_scope:
            for atom in amplification_atoms:
                if resolved_scope not in atom.scopes_groups:
                    atom.scopes_groups.append(resolved_scope)
    return amplification_atoms
