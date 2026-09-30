"""core — 由 lock_extractor.py 拆出"""

import re
from typing import Optional
from model.card import Lock

from .classify import detect_lock_subject, classifiy_opponent_lock, classify_self_lock, classify_lock_from_text
from .post_activation import extract_post_activation_lock
from .parse import _parse_duration_and_timing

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
        # bug4: 仅当"对方"紧邻封锁动词时才判对方封锁——"给与对方伤害"
        # 这类文本"对方"是伤害对象不是封锁主语，不应产出正面LOCK原子
        if not re.search(r'对方(?:[^。]{0,8})?(?:不能|不可|禁止|不得)', text):
            pass  # 落到标准流程，不产出对方向Lock
        else:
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
        # §4.3 变体（不带"这个回合"前缀）：如「真红眼融合」"自己不能用这张卡的效果以外把怪兽召唤·特殊召唤"
        # atom_extractor 的对应 pattern 用 `不能.{1,60}把怪兽召唤[·.．]特殊召唤` 已捕获此变体，
        # 这里补上使 SELF 自肃正确产出 self_lock（原子路径已按 §4.3.0.3 跳过 SELF 主语正面原子）。
        (r'不能.{1,60}把怪兽召唤[·.．]特殊召唤', "LOCK_NO_NS_SS_THIS_TURN", None),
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
        # §2.4.1.4 / §4.3: 灵摆召唤自肃（2026-08-14 特化→通用排序，对齐特殊召唤自肃 130-138：
        # "不是「XX」怪兽不能灵摆召唤"应为 ARCHETYPE 而非 ATTRIBUTE。多字段"「影灵衣」怪兽以及
        # 「神数」怪兽"仍落通用 ATTRIBUTE（保持既有行为）。
        (r'不是(.{1,4})族怪兽不能灵摆召唤', "LOCK_PENDULUM_SUMMON_ONLY_RACE", 1),
        (r'不是「([^」]+)」怪兽不能灵摆召唤', "LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE", 1),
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
