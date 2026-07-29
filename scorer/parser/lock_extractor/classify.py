"""classify — 由 lock_extractor.py 拆出"""

import re
from typing import Optional
from model.card import Lock

def classify_lock_from_text(lock_text: str) -> tuple:
    """
    §4.3.0.2: 从自肃文本中分类自肃类型。
    例：
    - "不是暗属性怪兽不能特殊召唤" → ('LOCK_SS_ONLY_ATTRIBUTE', '暗')
    - "不是「自奏圣乐」怪兽不能特殊召唤" → ('LOCK_SS_ONLY_ARCHETYPE', '自奏圣乐')
    - "不是融合怪兽不能特殊召唤" → ('LOCK_SS_ONLY_TYPE', '融合')
    - "不能特殊召唤" → ('LOCK_SS_ALL', None)
    """
    # 字段自肃（卡名级，优先于属性）
    arch_match = re.search(r'不是「([^」]+)」怪兽不能特殊召唤', lock_text)
    if arch_match:
        return ('LOCK_SS_ONLY_ARCHETYPE', arch_match.group(1))

    # 额外卡组类型自肃："不是[融合/同调/超量/链接]怪兽不能从额外卡组特殊召唤"
    ed_type_match = re.search(r'不是(融合|同调|超量|链接|エクシーズ|シンクロ)怪兽不能从额外卡组特殊召唤', lock_text)
    if ed_type_match:
        return ('LOCK_SS_FROM_ED_ONLY_TYPE', ed_type_match.group(1))

    # 类型自肃："不是[融合/同调/超量/链接]怪兽不能特殊召唤"
    type_match = re.search(r'不是(融合|同调|超量|链接|エクシーズ|シンクロ)怪兽不能特殊召唤', lock_text)
    if type_match:
        return ('LOCK_SS_ONLY_TYPE', type_match.group(1))

    # 种族自肃："不是[种族]族怪兽不能特殊召唤"
    race_match = re.search(r'不是(.{1,4})族怪兽不能特殊召唤', lock_text)
    if race_match:
        return ('LOCK_SS_ONLY_RACE', race_match.group(1).strip())

    # 属性自肃："不是[属性]属性][怪兽不能特殊召唤"（排除已被ARCHETYPE/TYPE/RACE匹配的文本）
    attr_match = re.search(r'不是(?!「[^」]+」|(?:融合|同调|超量|链接|エクシーズ|シンクロ)|.{1,4}族)(.+?)(?:的)?怪兽不能特殊召唤', lock_text)
    if attr_match:
        attr_name_raw = attr_match.group(1).strip()
        # 去除"属性"后缀（"暗属性"→"暗"）
        attr_name = attr_name_raw.replace('属性', '').strip()
        if attr_name in {'光', '暗', '地', '水', '炎', '风', '神'}:
            return ('LOCK_SS_ONLY_ATTRIBUTE', attr_name)

    # 字段卡自肃："不是[字段]卡不能特殊召唤"
    card_arch_match = re.search(r'不是(.+?)卡不能特殊召唤', lock_text)
    if card_arch_match:
        return ('LOCK_ONLY_ARCHETYPE_SS', card_arch_match.group(1).strip())

    # 不能把怪兽特殊召唤
    if re.search(r'不能把怪兽特殊召唤', lock_text):
        return ('LOCK_NO_SS_AT_ALL', None)

    # 纯文本自肃："不能特殊召唤"（无修饰）
    if '不能特殊召唤' in lock_text:
        return ('LOCK_SS_ALL', None)

    # 召唤·特殊召唤双重自肃
    if re.search(r'不能把怪兽召唤[·.．]特殊召唤', lock_text):
        return ('LOCK_NO_NS_SS_THIS_TURN', None)

    # 1回合效果发动次数限制
    if re.search(r'只能有1次把效果发动', lock_text):
        return ('LOCK_ONLY_ONE_EFFECT_PER_TURN', None)

    return ('UNKNOWN_LOCK', lock_text)


def detect_lock_subject(lock_text: str) -> str:
    """
    §4.3.0.3: 检测LOCK文本的主语方向（spec §4.3.0.3精确实现）。

    # 若LOCK文本含"双方" → 双方封锁
    if '双方' in lock_text:
        return 'BOTH_PLAYERS'  # 双方封锁，对称影响

    # 若LOCK文本含"对方"且非"自己不是...对方..."等复合主语
    if '对方' in lock_text:
        if '自己' not in lock_text:
            return 'OPPONENT'  # 纯对方封锁 → 正面LOCK原子
        elif lock_text.index('对方') < lock_text.index('自己'):
            return 'OPPONENT'  # 主语是对方 → 正面LOCK原子

    # 若LOCK文本含"自己"或"这张卡"
    if '自己' in lock_text or '这张卡' in lock_text:
        return 'SELF'  # 自肃

    # 默认（无主语）→ 自肃
    return 'SELF'

    返回: 'BOTH_PLAYERS'（双方封锁）、'OPPONENT'（正面LOCK原子）、'SELF'（自肃）
    """
    # P54-FIX-8: 精确实现spec §4.3.0.3的主语检测逻辑
    # spec §4.3.0.3增强：双方封锁检测
    if '双方' in lock_text:
        return 'BOTH_PLAYERS'
    if '对方' in lock_text:
        if '自己' not in lock_text:
            return 'OPPONENT'
        elif lock_text.index('对方') < lock_text.index('自己'):
            return 'OPPONENT'
    if '自己' in lock_text or '这张卡' in lock_text:
        return 'SELF'
    return 'SELF'


def classifiy_opponent_lock(lock_text: str) -> str:
    """
    §4.3.0.3: 对方LOCK分类——将正面LOCK原子归类到具体LOCK类型。
    返回LOCK类型字符串（如LOCK_SS_ONLY_ATTRIBUTE/LOCK_NO_SS_AT_ALL等）。
    """
    # 委托classify_lock_from_text提取类型
    lock_type, lock_value = classify_lock_from_text(lock_text)
    if lock_type == 'UNKNOWN_LOCK':
        lock_type = 'LOCK_SS_ONLY_ATTRIBUTE'
    return lock_type


def classify_self_lock(lock_text: str) -> str:
    """
    §4.3.0.3: 自肃LOCK分类——将自肃归类到具体LOCK类型。
    返回LOCK类型字符串。
    """
    lock_type, lock_value = classify_lock_from_text(lock_text)
    if lock_type == 'UNKNOWN_LOCK':
        lock_type = 'LOCK_SS_ONLY_ATTRIBUTE'
    return lock_type
