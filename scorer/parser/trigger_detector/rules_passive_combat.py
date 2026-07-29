"""rules_passive_combat — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, CardType, MonsterType, SpellType, TrapType, Effect, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

from ._registry import register_rule, TriggerRule

@register_rule("PASSIVE贯通伤害", 2)  # 总线独角仙等
def _rule_passive_piercing(rule, text, card):
    """「这张卡向守备表示怪兽攻击的场合，给与...战斗伤害」→PASSIVE（贯通）"""
    # 匹配「向守备表示怪兽攻击(的场合|时)…给与…战斗伤害」——贯通伤害
    # 卡例：「自己场上存在的爬虫类族怪兽向守备表示怪兽攻击时，若攻击力超过那个守备力，给与对方基本分那个数值的战斗伤害」（狮头短吻鳄 4611269）
    # P??-FIX: 支持「攻击时」变体，并允许「若攻击力超过那个守备力」等中间文本
    # P??-FIX: 支持「攻击守备表示怪兽时」等直接动宾结构（如「幻兽 野角驼鹿」7576264）
    # 「攻击守备表示怪兽时」vs「向守备表示怪兽攻击时」两种日语语序
    if re.search(r'(?:攻击守备表示的?怪兽|向守备表示怪兽攻击)(?:的场合|时)[^。]{0,60}?(?:给与|给予|受到)', text):
        if not re.search(r'才能发动', text):
            return TC.PASSIVE
    return None


@register_rule("PASSIVE直接破坏(守备攻击)", 2)
def _rule_passive_destroy_on_attack(rule, text, card):
    """「这张卡攻击表侧守备表示的怪兽的场合，不进入伤害计算，那只怪兽直接破坏」→PASSIVE（直接破坏）
    P??-FIX: 扩展支持「向...怪兽攻击的场合，不进行伤害计算」模式（如"独家新闻摄影师"5244497）
    """
    # Pattern 1: 攻击表侧守备表示的怪兽的场合，不进入伤害计算
    if re.search(r'攻击(?:表侧)?守备表示[的]?怪兽的场合[,，]不(?:进入|进行)(?:伤害计算|战斗计算)', text):
        if not re.search(r'才能发动', text):
            return TC.PASSIVE
    # Pattern 2: 向...怪兽攻击的场合，不进行伤害计算（把那只怪兽破坏/除外等）
    # 如「独家新闻摄影师」：向持有比这张卡的攻击力高的守备力的场上表侧表示存在的怪兽攻击的场合，不进行伤害计算把那只怪兽破坏。
    if re.search(r'向[^，。\n]{0,80}怪兽攻击的场合[,，]不(?:进入|进行)(?:伤害计算|战斗计算)', text):
        if not re.search(r'才能发动', text):
            return TC.PASSIVE
    # Pattern 3: 对...守备表示怪兽进行攻击时/的场合，不经过/不进行/不进入损伤/伤害/战斗计算
    # 如「圆盘斗士」19612721：这张卡对守备力2000以上的守备表示怪兽进行攻击时，不经过损伤计算而直接将其破坏。
    if re.search(r'对[^，。\n]{0,80}守备表示怪兽进行攻击(?:时|的场合)[，]?\s*(?:不经过|不进入|不进行)(?:损伤计算|伤害计算|战斗计算)', text):
        if not re.search(r'才能发动', text):
            return TC.PASSIVE
    # Pattern 4: 攻击[target]怪兽的场合，不进行伤害计算（直接宾语语序，不限守备表示）
    # 如「纳米破坏者」70948327：这张卡攻击3星以下的表侧表示怪兽的场合，不进行伤害计算把那只怪兽直接破坏。
    # 匹配直接宾语语序「攻击...怪兽的场合，不进行伤害计算」
    if re.search(r'攻击[^，。\n]{0,80}怪兽的场合[,，]?不(?:进入|进行)(?:伤害计算|战斗计算)', text):
        if not re.search(r'才能发动', text):
            return TC.PASSIVE
    return None


@register_rule("PASSIVE直接攻击", 2)  # 电气长颈鹿等
def _rule_passive_direct_attack(rule, text, card):
    """「这张卡可以直接攻击」→PASSIVE（永续效果）
        「这张卡不能直接攻击」→PASSIVE（永续效果·自肃）
        P??-FIX: 「在同1次的战斗阶段中可以作2次攻击」→PASSIVE（永续效果·多段攻击）"""
    if re.search(r'(?:可以|不能)[^，。\n]{0,30}?直接攻击', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            # P??-FIX: 「场合」是直接攻击的发动条件（如「的场合，这张卡可以直接攻击」）而非主动触发标记
            # 移除「场合」排除——场合可能是条件状语（直接攻击前出现）而非触发关键词
            # P??-FIX: 「这个回合」语境下直接攻击是回合限制效果描述，而非永续PASSIVE
            # 例：「羽翼散射」的「不能直接攻击对方玩家」是发动后的回合限制
            if re.search(r'这个回合', text):
                return None
            return TC.PASSIVE
    # P??-FIX: 多段攻击——「这张卡可以作N次攻击」「这张卡可以进行N次攻击」
    if re.search(r'(?:可以|进行|能).{0,50}(?:[2-9]|两|多|二|三|四|五|六|七|八|九)+(?:次|回).{0,10}攻击', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 多段攻击——数量词前置模式「最多N次可以向怪兽攻击」
    if re.search(r'(?:[2-9]|两|多|二|三|四|五|六|七|八|九)+(?:次|回).{0,50}(?:可以|进行|能).{0,20}攻击', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 各多段攻击——「各作1次攻击」（「各」=每只各攻击1次=总计多段攻击）
    # 例：龙仪巧-天龙流星DRA(69815951)②：「可以向特殊召唤的对方怪兽全部各作1次攻击」
    if re.search(r'(?:可以|进行|能).{0,50}各.{0,15}\d+(?:次|回).{0,10}攻击', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 变量多段攻击——「最多有那个数量的攻击」「最多有这个次数的攻击」
    # 攻击次数由場上/素材等状态变量决定（如持有超量素材的这张卡在同1次的战斗阶段中最多有那个数量的攻击）
    if re.search(r'(?:可以|进行|能).{0,50}最多.{0,30}(?:那个|这个)(?:数量|次数).{0,15}攻击', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # PXX-FIX: 追加多段攻击——「在通常攻击之上追加...数量/次数...攻击」
    # 攻击次数由装备卡等场上状态变量决定，使用「追加」代替「可以/进行」
    # 如重装武者-弁庆(84430950): 「在通常攻击之上追加、这张卡装备的装备卡数量的攻击次数」
    if re.search(r'在通常攻击之上追加[^，。\n]{0,60}(?:数量|次数)[^，。\n]{0,20}攻击', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 追加多段攻击·「之外/再增加」变体——「在通常的攻击之外再增加...数目...进行攻击」
    # 链击者(88190453): 「这张卡可以在通常的攻击之外再增加和自己墓地存在的「链击者」相同的数目，在同1次的战斗阶段中进行攻击。」
    if re.search(r'在通常的攻击?之外[^，。\n]{0,20}(?:再增加|追加).{0,80}(?:数目|数量|次数).{0,60}(?:进行|作出)?攻击', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    return None


@register_rule("PASSIVE战斗伤害免除", 2)  # 武僧战士等
def _rule_passive_battle_damage_immunity(rule, text, card):
    """「这张卡进行战斗使控制者受到的战斗伤害为0」→PASSIVE（永续战斗伤害变更）"""
    if re.search(r'进行战斗.{0,40}(?:战斗伤害|伤害)(?:变成|[为是])0', text):
        if not re.search(r'(?:发动|才能)', text):
            return TC.PASSIVE
    # P??-FIX: 泛用伤害归零被动效果——不限于战斗伤害
    # 如「混沌No.6 先史遗产 混沌大西洲巨人」①：这张卡的效果发动过的回合，对方受到的全部伤害变成0。
    # 排除条件用「才能发动/可以发动」而非「发动」，因为「发动过的回合」中的「发动」是条件描述词而非激活标记。
    if re.search(r'(?:受到.{0,40})?(?:战斗|效果)?伤害(?:变成|[为是])0', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 伤害反射/共有——「对自己的战斗伤害让对方也承受」等被动伤害转移效果
    # 如「抒情歌鸲-吟诵椋鸟」③：超量召唤的这张卡的战斗发生的对自己的战斗伤害让对方也承受。
    if re.search(r'(?:自己受到的?|对自己的)[^，。\n]{0,40}伤害[让使][^，。\n]{0,15}也(?:承受|受到)', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 战斗伤害倍数变更——「这张卡的战斗发生的对对方的战斗伤害变成2倍」等
    # 永续战斗伤害乘法/除法修改效果
    if re.search(r'战斗伤害变[成位]\d+倍', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 伤害共有/均分——「战斗伤害由双方玩家承受」等双方分摊承受效果
    # 如「极星邪狼 芬里尔」③：这张卡的战斗发生的战斗伤害由双方玩家承受。
    if re.search(r'战斗伤害由[^，。\n]{0,20}(?:双方|两方|彼此|全部).{0,10}(?:承受|受到)', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # 伤害转移/代受——「由对方代受」「由对手承受」等被动伤害替换转移效果
    # 如「亚马逊剑士」94004268①：这张卡的战斗发生的对自己的战斗伤害由对方代受。
    if re.search(r'战斗伤害由[^，。\n]{0,20}(?:对方|对手)[^，。\n]{0,10}(?:代受|承受|受到)', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    # P??-FIX: 伤害自担/代受——「对对方的...战斗伤害由自己代受」
    # 如「让步小快马」97637162 ③：…对对方的战斗伤害由自己代受。
    if re.search(r'对(?:方|对手)的[^，。\n]{0,40}(?:战斗)?伤害由(?:自己|自身)(?:代受|承受|承担)', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE
    return None
