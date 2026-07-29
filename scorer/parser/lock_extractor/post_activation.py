"""post_activation — 由 lock_extractor.py 拆出"""

import re
from typing import Optional
from model.card import Lock

from .classify import classify_lock_from_text, detect_lock_subject, classifiy_opponent_lock, classify_self_lock

POST_ACTIVATION_LOCK_PATTERNS = [
    # 模式1："这个效果的发动后，直到回合结束时[自肃内容]"（自奏标准模板）
    (r'这个效果的发动后[,，]直到回合结束时(.+?)(?:。|$)',
     'POST_ACTIVATION', 'TURN_END'),

    # 模式2："这个效果的发动后，[自肃内容]"（不含时间窗声明）
    (r'这个效果的发动后[,，](.+?)(?:。|$)',
     'POST_ACTIVATION', 'IMPLICIT_PERMANENT'),

    # 模式3："发动后，这个回合[自肃内容]"（旧式措辞）
    (r'(?:效果)?发动后[,，](?:这个回合|直到回合结束时)(.+?)(?:。|$)',
     'POST_ACTIVATION', 'TURN_END'),
]


def extract_post_activation_lock(effect_text: str) -> Optional[dict]:
    """
    §4.3.0.2: 从效果文本末尾提取后置自肃。

    关键规则：
    1. 后置自肃始终位于effect_text的**末尾**（在效果产出描述之后）
    2. 以"这个效果的发动后"或"发动后"开头
    3. 与效果本体的正收益产出独立——不在同一句号内

    Returns:
        如果未找到后置自肃则返回None，否则返回包含以下键的字典：
        - lock_type: 自肃类型
        - lock_value: 自肃取值
        - timing: 时间窗口（POST_ACTIVATION）
        - duration: 持续时间（TURN_END等）
        - raw_text: 原始自肃文本
        - position_in_effect: 'TAIL'
    """
    for pattern, timing, duration in POST_ACTIVATION_LOCK_PATTERNS:
        match = re.search(pattern, effect_text)
        if match:
            lock_raw_text = match.group(1)

            # §4.3.0.3 主语方向检测
            subject = detect_lock_subject(lock_raw_text)
            if subject == 'OPPONENT':
                # 正面LOCK原子（非自肃）→ 使用classifiy_opponent_lock分类并返回
                lock_type = classifiy_opponent_lock(lock_raw_text)
                return {
                    'lock_type': lock_type,
                    'lock_value': lock_raw_text,
                    'timing': timing,
                    'duration': duration,
                    'raw_text': lock_raw_text,
                    'position_in_effect': 'TAIL',
                    'scope': 'OPPONENT_ONLY',
                }

            # 自肃 → 使用classify_self_lock精确分类
            lock_type = classify_self_lock(lock_raw_text)
            # 同时获取lock_value（classify_self_lock仅返回type，需从原始分类获取value）
            _, lock_value = classify_lock_from_text(lock_raw_text)
            if lock_value is None:
                lock_value = lock_raw_text

            return {
                'lock_type': lock_type,
                'lock_value': lock_value,
                'scope': 'SELF',
                'timing': timing,          # POST_ACTIVATION
                'duration': duration,      # TURN_END / IMPLICIT_PERMANENT
                'raw_text': lock_raw_text,
                'position_in_effect': 'TAIL',  # 位于效果末尾
            }
    return None  # 无后置自肃
