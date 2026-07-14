"""
parser/lock_extractor.py — 封锁/自肃提取
从卡片效果文本中提取 Lock 对象列表。
P54-FIX-6: 后置自肃提取鲁棒性强化
P54-FIX-8: "对方"主语的自肃豁免
P18: 自肃时间窗口提取——duration + timing 双维度提取
"""

import re
from model.card import Lock


def _parse_duration(text: str) -> str:
    """§4.3: 从自肃文本提取持续时间（duration）

    返回 TURN_END / THIS_TURN / WHILE_ON_FIELD / DUEL
    """
    if re.search(r'直到回合结束时|直到结束阶段', text):
        return "TURN_END"
    if re.search(r'决斗中', text):
        return "DUEL"
    if re.search(r'只要这张卡在场上[存表]|表侧表示存在期间', text):
        return "WHILE_ON_FIELD"
    if re.search(r'这个回合', text):
        return "THIS_TURN"
    return "THIS_TURN"  # 默认


def _parse_timing(text: str) -> str:
    """§4.3: 从自肃文本提取时间窗口（timing）

    返回 POST_ACTIVATION / TURN_LOCK / IMMEDIATE

    提取规则（§4.3 / P18修复）：
    - "这个效果的发动后" → POST_ACTIVATION（发动后开始生效，可在发动前先做其他操作）
    - "发动的回合" / "这个回合" → TURN_LOCK（全局回合锁定，无顺序灵活性）
    - "直到回合结束时" / "直到结束阶段"（且无"发动后"）→ TURN_LOCK（回合约束）
    - 其余 → IMMEDIATE（立即生效）
    """
    if re.search(r'这个效果的发动后', text):
        return "POST_ACTIVATION"
    if re.search(r'发动的回合', text):
        return "TURN_LOCK"
    if re.search(r'这个回合', text):
        return "TURN_LOCK"
    # P18: "仅含'直到回合结束时'且无'发动后'→ timing=TURN_LOCK"
    if re.search(r'直到回合结束时|直到结束阶段', text):
        return "TURN_LOCK"
    return "IMMEDIATE"  # 默认


def _parse_duration_and_timing(text: str) -> tuple[str, str]:
    """§4.3 / P18修复: 联合提取 duration + timing
    
    POST_ACTIVATION + THIS_TURN 持续时间歧义消解：
    - 同时含"这个效果的发动后"和"直到回合结束时"→ timing=POST_ACTIVATION, duration=TURN_END
    - 仅含"这个效果的发动后"且无"直到"→ timing=POST_ACTIVATION, duration=THIS_TURN（默认）
    - 仅含"直到回合结束时"且无"发动后"→ timing=TURN_LOCK, duration=TURN_END
    """
    dur = _parse_duration(text)
    timing = _parse_timing(text)
    return dur, timing


def extract_locks(text: str) -> list[Lock]:
    """从效果文本提取自肃/封锁条件
    P54-FIX-6: 后置自肃提取鲁棒性强化——"这个效果的发动后"模式
    P54-FIX-8: "对方"主语的自肃豁免——"对方不能..."是正面封锁非自肃
    P18: duration + timing 双维度提取
    """
    locks = []
    
    # P54-FIX-8: "对方不能..."→对方行为的封锁(正面效果)，非自肃
    if re.search(r'对方不能', text):
        return locks
    
    # P54-FIX-6: 后置自肃检测——"这个效果的发动后，直到回合结束时"
    # 模式A："不是X怪兽不能特殊召唤" → 检测X中是否含卡名/属性/种族/类型
    m = re.search(
        r'这个效果的发动后[,，]直到回合结束时(?:自己)?不是(.+?)怪兽不能特殊召唤',
        text
    )
    if m:
        captured = m.group(1)
        if '「' in captured:
            lt = "LOCK_SS_ONLY_ARCHETYPE"
            m_arch = re.search(r'「(.+?)」', captured)
            lock_val = m_arch.group(1) if m_arch else captured
        elif re.search(r'融合|同调|超量|链接|エクシーズ|シンクロ', captured):
            lt = "LOCK_SS_ONLY_TYPE"
            lock_val = captured.strip()
        elif re.search(r'.{1,4}族', captured):
            lt = "LOCK_SS_ONLY_RACE"
            lock_val = captured.strip()
        else:
            lt = "LOCK_SS_ONLY_ATTRIBUTE"
            lock_val = captured.strip()
        dur, timing = _parse_duration_and_timing(text)
        locks.append(Lock(lock_type=lt, lock_value=lock_val, duration=dur, timing=timing,
                          activation_window="TURN_END"))
        return locks
    # 模式A2：后置额外卡组类型自肃——"不是[融合/同调/...]怪兽不能从额外卡组特殊召唤"
    m = re.search(
        r'这个效果的发动后[,，]直到回合结束时(?:自己)?不是(.+?)怪兽不能从额外卡组特殊召唤',
        text
    )
    if m:
        dur, timing = _parse_duration_and_timing(text)
        locks.append(Lock(lock_type="LOCK_SS_FROM_ED_ONLY_TYPE", duration=dur, timing=timing,
                          activation_window="TURN_END"))
        return locks
    # 模式B："不能把X特殊召唤" → 泛用禁止
    if re.search(r'这个效果的发动后[,，]直到回合结束时(?:自己)?不能把(.+?)特殊召唤', text):
        dur, timing = _parse_duration_and_timing(text)
        locks.append(Lock(lock_type="LOCK_NO_SS_AT_ALL", duration=dur, timing=timing,
                          activation_window="TURN_END"))
        return locks
    # 模式C："不是X卡不能特殊召唤" → 字段自肃（卡级别）
    if re.search(r'这个效果的发动后[,，]直到回合结束时(?:自己)?不是(.+?)卡不能特殊召唤', text):
        dur, timing = _parse_duration_and_timing(text)
        locks.append(Lock(lock_type="LOCK_ONLY_ARCHETYPE_SS", duration=dur, timing=timing,
                          activation_window="TURN_END"))
        return locks
    # 模式D：后置召唤·特殊召唤双重自肃——"不能把怪兽召唤·特殊召唤"
    if re.search(r'这个效果的发动后[,，]直到回合结束时(?:自己)?不能把怪兽召唤[·.．]特殊召唤', text):
        dur, timing = _parse_duration_and_timing(text)
        locks.append(Lock(lock_type="LOCK_NO_NS_SS_THIS_TURN", duration=dur, timing=timing,
                          activation_window="TURN_END"))
        return locks
    
    # 标准自肃模式
    # 按特化→通用顺序匹配，确保LOCK_SS_ONLY_ARCHETYPE/TYPE/RACE先于LOCK_SS_ONLY_ATTRIBUTE
    lp = [
        # §4.3: 召唤·特殊召唤双重自肃——"这个回合不能把怪兽召唤·特殊召唤"
        (r'这个回合不能把怪兽召唤[·.．]特殊召唤', "LOCK_NO_NS_SS_THIS_TURN", None),
        (r'不能把怪兽特殊召唤', "LOCK_NO_SS_AT_ALL", None),
        (r'不能从卡组特殊召唤', "LOCK_NO_SS_FROM_DECK", None),
        (r'不能从额外卡组特殊召唤', "LOCK_NO_SS_FROM_EXTRA", None),
        (r'不能从墓地特殊召唤', "LOCK_NO_SS_FROM_GY", None),
        (r'不能从手卡特殊召唤', "LOCK_NO_SS_FROM_HAND", None),
        (r'不能发动怪兽的效果', "LOCK_NO_MONSTER_EFFECT", None),
        (r'不能把魔法.{0,3}陷阱卡发动', "LOCK_NO_SPELL_TRAP", None),
        (r'不能攻击', "LOCK_NO_ATTACK", None),
        # §4.3: 战斗伤害封锁——"这个回合造成的战斗伤害变成0" / "这个回合对方受到的效果伤害变成0"
        (r'这个回合[造成的]*战斗伤害变成0', "LOCK_NO_BATTLE_DAMAGE", None),
        (r'这个回合对方受到的效果伤害变成0', "LOCK_NO_EFFECT_DAMAGE", None),
        (r'不能通常召唤', "LOCK_NO_NORMAL_SUMMON", None),
        # §4.3: 额外卡组类型自肃——"不是[融合/同调/...]怪兽不能从额外卡组特殊召唤"
        (r'不是(?:融合|同调|超量|链接|エクシーズ|シンクロ)怪兽不能从额外卡组特殊召唤', "LOCK_SS_FROM_ED_ONLY_TYPE", None),
        # §4.3: 类型自肃——"不是[融合/同调/超量/链接]怪兽不能特殊召唤"
        (r'不是(?:融合|同调|超量|链接|エクシーズ|シンクロ)怪兽不能特殊召唤', "LOCK_SS_ONLY_TYPE", None),
        # §4.3: 种族自肃——"不是[种族]族怪兽不能特殊召唤"
        (r'不是(.{1,4})族怪兽不能特殊召唤', "LOCK_SS_ONLY_RACE", 1),
        # §4.3: 字段自肃——"不是[字段]怪兽不能特殊召唤"（比ATTRIBUTE更特化）
        (r'不是「([^」]+)」怪兽不能特殊召唤', "LOCK_SS_ONLY_ARCHETYPE", 1),
        # P54-FIX-1: 属性自肃——排除已被ARCHETYPE/TYPE/RACE匹配的文本
        (r'不是(?!「[^」]+」|(?:融合|同调|超量|链接|エクシーズ|シンクロ)|.{1,4}族)(.+?)怪兽不能特殊召唤', "LOCK_SS_ONLY_ATTRIBUTE", 1),
        # 字段卡自肃
        (r'不是(.+?)卡不能特殊召唤', "LOCK_ONLY_ARCHETYPE_SS", 1),
        # §2.4.1.4 / §4.3: 灵摆召唤自肃
        (r'不是(.{1,4})族怪兽不能灵摆召唤', "LOCK_PENDULUM_SUMMON_ONLY_RACE", 1),
        (r'不是(.+?)怪兽不能灵摆召唤', "LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE", 1),
        (r'不是(.+?)卡不能灵摆召唤', "LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE", 1),
        (r'(?:^|[。，])\s*不能灵摆召唤(?!.*才能发动)', "LOCK_NO_PENDULUM_SS_AT_ALL", None),
        # §4.3: 使用方式限制——"这张卡不能作为[XX]素材"
        (r'这张卡不能作为.{0,6}素材', "LOCK_USE_AS_MATERIAL_RESTRICTION", None),
        # §4.3: 1回合效果发动次数限制——"这个回合只能有1次把效果发动"
        (r'这个回合只能有1次把效果发动', "LOCK_ONLY_ONE_EFFECT_PER_TURN", None),
        # §4.3: 条件性离场方式修改——"从额外卡组特殊召唤的这张卡被同调召唤使用的场合除外"
        (r'从额外卡组特殊召唤的这张卡被(?:同调|融合|链接|超量)召唤使用的场合除外', "LOCK_LEAVE_FIELD_MODIFY", None),
    ]
    
    for pat, lt, val_spec in lp:
        m = re.search(pat, text)
        if m:
            dur, timing = _parse_duration_and_timing(text)
            if val_spec is not None:
                lock_val = m.group(val_spec).strip()
            else:
                lock_val = ''
            locks.append(Lock(lock_type=lt, lock_value=lock_val, duration=dur, timing=timing))
    
    return locks
