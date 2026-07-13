"""
parser/lock_extractor.py — 封锁/自肃提取
从卡片效果文本中提取 Lock 对象列表。
P54-FIX-6: 后置自肃提取鲁棒性强化
P54-FIX-8: "对方"主语的自肃豁免
"""

import re
from model.card import Lock


def extract_locks(text: str) -> list[Lock]:
    """从效果文本提取自肃/封锁条件
    P54-FIX-6: 后置自肃提取鲁棒性强化——"这个效果的发动后"模式
    P54-FIX-8: "对方"主语的自肃豁免——"对方不能..."是正面封锁非自肃
    """
    locks = []
    
    # P54-FIX-8: "对方不能..."→对方行为的封锁(正面效果)，非自肃
    # 若LOCK文本的主语为"对方"→不归类为self_lock
    if re.search(r'对方不能', text):
        return locks  # 正面封锁，非自肃
    
    # P54-FIX-6: 后置自肃检测——"这个效果的发动后，直到回合结束时"
    # 此模板始终位于effect_text末尾，作为独立句子
    post_activation_patterns = [
        (r'这个效果的发动后[,，]直到回合结束时(?:自己)?不是(.+?)怪兽不能特殊召唤', "LOCK_SS_ONLY_ATTRIBUTE"),
        (r'这个效果的发动后[,，]直到回合结束时(?:自己)?不能把(.+?)特殊召唤', "LOCK_NO_SS_AT_ALL"),
        (r'这个效果的发动后[,，]直到回合结束时(?:自己)?不是(.+?)卡不能特殊召唤', "LOCK_ONLY_ARCHETYPE_SS"),
    ]
    for pat, lt in post_activation_patterns:
        if re.search(pat, text):
            locks.append(Lock(lock_type=lt, duration="POST_ACTIVATION", activation_window="TURN_END"))
            return locks  # 找到后置自肃即返回
    
    # 标准自肃模式
    lp = {
        r'不能把怪兽特殊召唤': "LOCK_NO_SS_AT_ALL",
        r'不能从卡组特殊召唤': "LOCK_NO_SS_FROM_DECK",
        r'不能从额外卡组特殊召唤': "LOCK_NO_SS_FROM_EXTRA",
        r'不能从墓地特殊召唤': "LOCK_NO_SS_FROM_GY",
        r'不能从手卡特殊召唤': "LOCK_NO_SS_FROM_HAND",
        r'不能发动怪兽的效果': "LOCK_NO_MONSTER_EFFECT",
        r'不能把魔法.{0,3}陷阱卡发动': "LOCK_NO_SPELL_TRAP",
        r'不能攻击': "LOCK_NO_ATTACK",
        r'不能通常召唤': "LOCK_NO_NORMAL_SUMMON",
        # P54-FIX-1: 属性自肃
        r'不是(.+?)怪兽不能特殊召唤': "LOCK_SS_ONLY_ATTRIBUTE",
        # 字段自肃
        r'不是(.+?)卡不能特殊召唤': "LOCK_ONLY_ARCHETYPE_SS",
        # §2.4.1.4: 灵摆召唤自肃（PENDULUM_SCALE_PASSIVE专用）—— 范围仅限灵摆召唤
        r'不是(.+?)怪兽不能灵摆召唤': "LOCK_PENDULUM_SS_ONLY_ATTRIBUTE",
        r'不是(.+?)卡不能灵摆召唤': "LOCK_PENDULUM_SS_ONLY_ARCHETYPE",
        # §2.4.1.4: 全局灵摆召唤禁止（独立语句，非条件式「不是/没有...不能灵摆召唤」）
        r'(?:^|[。，])\s*不能灵摆召唤(?!.*才能发动)': "LOCK_NO_PENDULUM_SS_AT_ALL",
    }
    
    for pat, lt in lp.items():
        if re.search(pat, text):
            dur = "THIS_TURN"
            if '只要这张卡在场上存在' in text:
                dur = "WHILE_ON_FIELD"
            elif re.search(r'这个效果的发动后', text):
                dur = "POST_ACTIVATION"
            # P54-FIX-6: 后置自肃时间窗检测
            if '直到回合结束时' in text:
                dur = "POST_ACTIVATION"
            locks.append(Lock(lock_type=lt, duration=dur))
    
    return locks
