"""
parser/lock_extractor.py — 封锁/自肃提取
从卡片效果文本中提取 Lock 对象列表。
P54-FIX-6: 后置自肃提取鲁棒性强化
P54-FIX-8: "对方"主语的自肃豁免
P18: 自肃时间窗口提取——duration + timing 双维度提取
"""

import re
from typing import Optional
from model.card import Lock

# P54增强·后置自肃精确提取
# 与§4.3.0.2 spec完全对齐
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
    # 使用§4.3.0.3 detect_lock_subject增强检测
    # spec §4.3.0.3 使用规则：
    #   subject=OPPONENT → 正面LOCK原子，调用classifiy_opponent_lock分类
    #   subject=SELF     → 自肃，按§4.3常规流程处理
    lock_subject = detect_lock_subject(text)
    if lock_subject == 'OPPONENT':
        # 正面LOCK原子（非自肃）→ 归类为LOCK_POSITIVE
        lock_type = classifiy_opponent_lock(text)
        # 作为Lock返回（scope=OPPONENT_ONLY标记对手向封锁）
        # 注：此Lock被标记为对手向，ICP扣分循环中会跳过
        dur, timing = _parse_duration_and_timing(text)
        locks.append(Lock(lock_type=lock_type, lock_value='',
                          duration=dur, timing=timing, scope='OPPONENT_ONLY'))
        return locks
    elif lock_subject == 'BOTH_PLAYERS':
        # 双方封锁——同时影响自己和对手，symmetry_multiplier=0.80
        # 让标准模式处理匹配（scope由后续标准模式统一设置）
        # 仅设置标记，不提前return
        _both_scope = True
    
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
    
    # §4.3.0.2 P54-FIX-6增强: 后置自肃精确提取（补充覆盖特定模式A-D未匹配的情况）
    # 使用extract_post_activation_lock匹配模式2（无时间窗）和模式3（旧式措辞）
    # 若匹配成功则直接返回（避免与标准模式重复——后置自肃文本应从effect_text中剥离后再进入标准模式）
    post_lock = extract_post_activation_lock(text)
    if post_lock is not None:
        locks.append(Lock(
            lock_type=post_lock['lock_type'],
            lock_value=post_lock['lock_value'],
            duration=post_lock['duration'],
            timing=post_lock['timing'],
            scope=post_lock.get('scope', 'SELF'),
        ))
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
        (r'(?:这张卡|此卡|自己).{0,25}不能攻击', "LOCK_NO_ATTACK", None),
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
        (r'不是(?!「[^」]+」|(?:融合|同调|超量|链接|エクシーズ|シンクロ)|.{1,4}族)(.+?)(?:的)?怪兽不能特殊召唤', "LOCK_SS_ONLY_ATTRIBUTE", 1),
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
    
    # 检测BOTH_PLAYERS范围（symmetry_multiplier用）
    # 前面BOTH_PLAYERS分支已设置_both_scope=True，否则检查文本中的双方关键词
    both_scope_flag = False
    try:
        both_scope_flag = _both_scope
    except NameError:
        both_scope_flag = bool(re.search(r'双方(?:不能|无法)', text))
    both_players_scope = 'BOTH_PLAYERS' if both_scope_flag else 'SELF'
    for pat, lt, val_spec in lp:
        m = re.search(pat, text)
        if m:
            dur, timing = _parse_duration_and_timing(text)
            if val_spec is not None:
                lock_val = m.group(val_spec).strip()
            else:
                lock_val = ''
            # P??-FIX: Detect "其他的/其它的" + "不能攻击" → scope should be DECK_WIDE
            # because it restricts OTHER monsters from attacking, not just this card.
            # e.g. "其它的自己怪兽不能攻击" means "other monsters you control cannot attack"
            if lt == "LOCK_NO_ATTACK":
                # Check if the text just before the match has "其他的/其它的"
                match_start = m.start()
                pre_context = text[max(0, match_start - 15):match_start]
                if re.search(r'(?:其他的|其它的)', pre_context):
                    locks.append(Lock(lock_type=lt, lock_value=lock_val, duration=dur,
                                      timing=timing, scope='DECK_WIDE'))
                else:
                    locks.append(Lock(lock_type=lt, lock_value=lock_val, duration=dur,
                                      timing=timing, scope=both_players_scope))
            else:
                locks.append(Lock(lock_type=lt, lock_value=lock_val, duration=dur, timing=timing,
                                  scope=both_players_scope))

    # Deduplicate: if both LOCK_NO_SS_FROM_EXTRA and a more specific
    # LOCK_SS_FROM_ED_ONLY_TYPE match (e.g. "不是融合怪兽不能从额外卡组特殊召唤"
    # matching both patterns), keep only the specific one.
    has_ed_only_type = any(l.lock_type == 'LOCK_SS_FROM_ED_ONLY_TYPE' for l in locks)
    if has_ed_only_type:
        locks = [l for l in locks if l.lock_type != 'LOCK_NO_SS_FROM_EXTRA']

    # §4.3.0.3 fallback: 无模式匹配时使用classify_self_lock兜底
    # 仅当文本确实含有自肃关键词时才应用fallback
    if not locks and re.search(r'(?:不能|不是|只能|不可|禁止)', text):
        lt = classify_self_lock(text)
        # 跳过UNKNOWN_LOCK假阳性——文本不含任何已知自肃模式时不应添加惩罚
        if lt != 'LOCK_SS_ONLY_ATTRIBUTE' or re.search(r'(?:不是|不能|不可)(?:.{1,4}族|.{1,4}属性|融合|同调|超量|链接)', text):
            dur, timing = _parse_duration_and_timing(text)
            locks.append(Lock(lock_type=lt, duration=dur, timing=timing, scope='SELF'))

    return locks
