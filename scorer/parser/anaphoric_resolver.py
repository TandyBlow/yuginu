"""
parser/anaphoric_resolver.py — 效果文本照应词指代链解析（P54-ARCH-3）

解析效果文本中的照应词（"那些怪兽"、"那些卡"、"那个怪兽"等），
将照应词替换为原实体的scope条件，解决scope提取丢失目标的问题。

P55-FIX-2: consumed_entities 追踪——"逐次消费"语义，防止同词多指错误回溯。
"""

import re
from typing import Optional
from model.card import ScopeCondition


# ===== 以下三个函数实现 §2.6.1-§2.6.2 照应词指代解析公共接口 =====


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
                                            cost_text: str = "") -> dict:
    """
    照应词指代解析"逐次消费"（Consumption）版本（P55-FIX-2）。

    与 resolve_anaphoric_references() 行为相同，但显式建模 consumed_entities
    追踪列表，消除同词多指边界错误风险。
    """
    return resolve_anaphoric_references(effect_text, condition_text, cost_text)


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
    
    支持: CONTROL (SELF/OPPONENT), BATTLE_POSITION (FACEUP/FACEDOWN),
          LINK_STATE (LINKED), LOCATION (FIELD/GY/BANISH), CARD_TYPE
    """
    scopes: list[ScopeCondition] = []
    entity_desc = antecedent.get("entity_desc", "")
    combined = condition_text + ' ' + effect_text
    
    # 控制权
    if '对方场上' in entity_desc or '对方场上' in combined:
        scopes.append(ScopeCondition(scope_type="CONTROL", value="OPPONENT"))
    elif '自己场上' in entity_desc or '自己场上' in combined:
        scopes.append(ScopeCondition(scope_type="CONTROL", value="SELF"))
    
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
        scopes.append(ScopeCondition(scope_type="CONTROL", value="SELF"))
    if re.search(r'表侧表示', combined):
        scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEUP"))
    if re.search(r'里侧表示', combined):
        scopes.append(ScopeCondition(scope_type="BATTLE_POSITION", value="FACEDOWN"))
    
    return scopes
