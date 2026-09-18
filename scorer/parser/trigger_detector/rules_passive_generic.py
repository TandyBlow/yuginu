"""rules_passive_generic — 由 trigger_detector.py 拆出"""

from database.card_db import TYPE_SPELL, TYPE_TRAP, TYPE_PENDULUM
import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, EffectMeta, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)
from database.card_db import TYPE_CONTINUOUS, TYPE_FIELD, TYPE_EQUIP

from ._registry import register_rule, TriggerRule
from ._activation_gate import has_activation_gate

@register_rule("PASSIVE / 代破", 3)
def _rule_passive(rule, text, card):
    # P??-FIX: 扩展匹配「可以作为...的代替」句式（如"寄生融合虫"6205579的①效果）
    # 原匹配仅检查连续"作为代替"或"可以作为代替"，但部分卡片使用
    # 「可以作为<对象>的代替」句式（"作为"和"代替"之间插入了替代对象）。
    # 用正则统一匹配两种模式。
    if ('作为代替' in text or '可以作为代替' in text or '可以代替' in text or re.search(r'可以作为[^。，\n]*?的代替', text)) and not has_activation_gate(text):
        return TC.PASSIVE_SUBSTITUTE
    # 标准PASSIVE
    if re.search(r'(?:只要|若).{0,40}(?:存在|限)', text) and not has_activation_gate(text):
        # P??-FIX: 文本含主动发动描述（"可以...发动"等）→ 非PASSIVE
        # 如"自己·对方回合自己可以把「魔弹」魔法·陷阱卡从手卡发动"
        # 这类文本应交由IGNITION/Quick Effect规则处理
        if re.search(r'可以.{0,80}发动', text):
            pass
        elif card.ctype & TYPE_SPELL and not (card.ctype & (TYPE_CONTINUOUS | TYPE_FIELD | TYPE_EQUIP)):
            pass  # Non-continuous spells are one-shot activated effects, not PASSIVE
        elif card.ctype & TYPE_TRAP and not (card.ctype & TYPE_CONTINUOUS):
            pass  # Non-continuous traps are one-shot activated effects, not PASSIVE
        else:
            return TC.PASSIVE
    # PASSIVE: 只要基本分条件——LP-based永续效果（如「只要自己基本分是2000以下…变成不需要」）
    # 条件用「基本分…以下/以上」而非「存在/限」表达，属于永续规则修改效果
    if (re.search(r'只要.{0,60}(?:基本分|LP).{0,20}(?:以下|以上)', text)
        and not has_activation_gate(text)
        and '可以发动' not in text):
        return TC.PASSIVE
    # PASSIVE_CONDITIONAL_SELF_DESTROY: "没有XX的场合这张卡破坏/送去墓地"
    # P??-FIX: 支持「这只怪兽送去墓地」变体——例：高等宝玉兽 青玉飞马(71620241)①
    if re.search(r'没有.{0,30}(?:的场合|时).{0,5}(?:这张卡|这只怪兽)(?:破坏|送去墓地)', text) and not has_activation_gate(text):
        return TC.PASSIVE_CONDITIONAL_SELF_DESTROY
    # AUTO_APPLY stat: "用原本攻击力上升" / "用原本攻击力和原本守备力上升"
    if re.search(r'用原本(?:攻击力|守备力|攻击力和原本守备力)(?:上升|变成)', text) and not has_activation_gate(text):
        return TC.PASSIVE
    # 条件性自肃: "没有...的场合，这张卡不能攻击"
    if re.search(r'没有.{0,20}(?:的场合|时).{0,5}这张卡不能', text) and not has_activation_gate(text):
        return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    # PASSIVE immunity: "不受XX影响"/"不会成为XX对象"/"不会被XX破坏"/"以...为对象的XX无效"
    if (re.search(r'(?:不受|不会成为|不会被|以[^。，\n]{0,40}为对象[^。，\n]{0,40}(?:效果)?无效[化]?)', text)
        and not has_activation_gate(text)
        and '可以发动' not in text):
        return TC.PASSIVE
    # PASSIVE attack restriction: "对方不能选择...作为攻击对象"（被动攻击限制）
    # 卡例：协议守卫者 5329790 ①“对方不能选择这张卡所连接区的怪兽作为攻击对象”
    if (re.search(r'不能选择.{0,80}作为攻击对象', text)
        and not has_activation_gate(text)
        and '可以发动' not in text):
        return TC.PASSIVE
    # PASSIVE effect target immunity: "不能把...作为效果的对象"（被动效果对象免疫）
    # 卡例：码丽丝<兵卒>三月兔 20938824 ②“对方不能把有这张卡位于所连接区的「码丽丝」连接怪兽作为效果的对象。”
    if (re.search(r'不能把[^。，\n]{0,80}作为[^。，\n]{0,30}效果的对象', text)
        and not has_activation_gate(text)
        and '可以发动' not in text):
        return TC.PASSIVE
    # PENDULUM_SCALE_PASSIVE: 灵摆区持续自肃效果（无"发动"关键词、无触发条件）
    # 如"自己不是X属性怪兽不能灵摆召唤"、"自己不是X属性不能灵摆召唤"
    if (card.ctype & TYPE_PENDULUM
        and '发动' not in text
        and re.search(r'(?:不是|没有).{0,20}(?:不能灵摆召唤|不能特殊召唤|不能召唤)', text)):
        return TC.PENDULUM_SCALE_PASSIVE
    # PASSIVE conditional state: "有X存在的场合" = continuous passive condition
    # E.g., "自己墓地有魔法·陷阱卡存在的场合，这张卡的灵摆刻度变成4"
    # Negative lookbehind for 没 to exclude "没有X存在的场合" patterns
    # Exclude summon conditions by checking for "特殊召唤" or "召唤" + action patterns
    # P??-FIX: 支持逗号分隔复合条件——「有...存在，...的场合」模式
    # 例：力之代行者 玛尔斯(91123920)②「自己场上有「天空的圣域」存在，自己基本分比对方多的场合」
    _passive_exist_cond = (
        # Direct: 有...存在的场合 (no comma between 存在 and 的场合)
        re.search(r'(?<!没)有[^。，\n]{0,40}存在的?的场合', text)
        or
        # Compound: 有...存在，...的场合 (comma-separated chained conditions)
        re.search(r'(?<!没)有[^。，\n]{0,40}存在[，,]\s*[^。\n]{0,60}的场合', text)
    )
    if (_passive_exist_cond
        and not has_activation_gate(text)
        and '可以发动' not in text
        and not re.search(r'(?:从[^。，\n]{0,15}(?:手卡|墓地|卡组|额外卡组)[^。，\n]{0,15}特殊召唤|通常召唤|特殊召唤[\u3002])', text)):
        return TC.PASSIVE
    # PASSIVE: 永续置换效果——"不去[位置]而[动作]"（如"战斗破坏的怪兽不去墓地而除外"）
    # 匹配「不去墓地而除外」「不去墓地回到卡组」「不去墓地从游戏中除外」等无发动关键词的永续置换效果
    if re.search(r'不去[^。，\n]{0,15}(?:墓地|手卡|卡组|场上)(?:而|回到|返回|从[^。，\n]{0,15}除外)', text):
        if not has_activation_gate(text) and '可以发动' not in text:
            return TC.PASSIVE
    # PXX-FIX: 「当作魔法卡使用」——怪兽作为魔法卡在魔法与陷阱区域盖放的永续效果
    # 如「古遗物-死镰」(20292186) ① / 「古遗物-环刃」(8873112) ①
    if re.search(r'当作魔法卡使用', text) and not has_activation_gate(text):
        return TC.PASSIVE
    # PASSIVE: 守备表示攻击——「这张卡可以用表侧守备表示的状态作出攻击」
    # 永续效果：允许这张卡以表侧守备表示状态攻击（如超重剑圣 武藏-C②）
    if (re.search(r'可以.{0,30}?(?:表侧守备表示|守备表示).{0,20}?(?:作出攻击|进行攻击|攻击)', text)
        and not has_activation_gate(text)
        and '可以发动' not in text):
        return TC.PASSIVE
    # PASSIVE: 通用「不能攻击」永续限制——主体不能攻击的被动效果
    # 例：魔导之圣像骑士(72228247)②「这张卡所连接区的怪兽不能攻击」
    # 例：No.63 机关人偶-小矮蛋(40091528)「这张卡不能攻击」
    # 排除：「这个回合」语境（回合限制是效果副产物，非永续PASSIVE）
    if (re.search(r'不能攻击', text)
        and not has_activation_gate(text)
        and '可以发动' not in text
        and '这个回合' not in text):
        return TC.PASSIVE
    # PASSIVE: 永续控制权变更限制——「不能把控制权变更」「控制权不能变更」
    # 例：魔龙星-饕餮(99946920)③「这张卡为同调素材的同调怪兽不能把控制权变更。」
    if (re.search(r'不能把控制权变更|控制权不能变更', text)
        and not has_activation_gate(text)
        and '可以发动' not in text):
        return TC.PASSIVE
    # PASSIVE: 装备中永续效果——「这张卡装备中的场合，[永续效果]」
    # 例：破坏剑-龙破坏之剑(76218313)②「这张卡装备中的场合，对方不能从额外卡组把怪兽特殊召唤」
    # 「装备中」= 永续条件，等价于「只要这张卡装备中」，无触发动作
    if (re.search(r'这张卡装备中', text)
        and not has_activation_gate(text)
        and '可以发动' not in text):
        return TC.PASSIVE
    # PASSIVE: 场地型永续种族/属性变更——"场上的「妖精王子」变成魔法师族"等
    # 永续效果，无条件地将场上的指定卡片变为特定种族或属性
    if (re.search(r'场上的[^。，\n]{0,60}变成[^。，\n]{0,20}(?:族|属性)', text)
        and not has_activation_gate(text)
        and '可以发动' not in text
        and '回合' not in text):
        return TC.PASSIVE
    return None


@register_rule("反转", 4)
def _rule_flip(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.match(r'^反转[：∶:]', text):
        return TC.ON_FLIP
    # 新卡格式：这张卡反转的场合发动 / 此卡反转的场合发动
    # P??-FIX: 允许中间文本（如「这张卡在主要阶段反转的场合发动」→卡80551022）
    if re.search(r'(?:这张卡|此卡)[^，。\n]*?反转的(?:场合|时)(?:，|,)?\s*发动', text):
        return TC.ON_FLIP
    # PXX-FIX: 反转事件通用触发——「每次怪兽反转」「怪兽反转时」「反转的场合」等
    # 卡例：纠罪巧-欲蛛(71801447) ①「每次怪兽反转，给这张卡放置1个纠罪指示物」
    # 匹配反转后接逗号/句号标记（反转的场合/时/后+逗号句号），
    # 排除「反转过的」（被动描述）、「反转召唤」（召唤行为）等非触发用词。
    if re.search(r'反转[，,。]', text):
        return TC.ON_FLIP
    # P??-FIX: 旧卡反转效果无（反转时 + 直接效果动作，无"发动"关键词）
    # P??-FIX: 添加"选择"动作词——如「雪人食人怪」"反转时，选择场上表侧表示存在的1只怪兽破坏。"
    if re.search(r'(?:这张卡|此卡)反转(?:的)?(?:场合|时)[，,]\s*(?:给与|给予|把|特殊召唤|破坏|除外|无效|丢弃|选择)', text):
        return TC.ON_FLIP
    # 选发型反转触发：反转的场合，可以...（无"发动"关键词的选发反转效果）
    # 如「伤炎星-狼武松」①：这张卡反转的场合，可以从卡组选1张陷阱卡盖放。
    # ②：用反转召唤反转的场合，可以再从卡组选1张魔法卡盖放。
    if re.search(r'反转的(?:场合|时)[，,]\s*可以', text):
        return TC.ON_FLIP
    return None


@register_rule("复合触发(阶段)", 5)
def _rule_compound_phase(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    # §2.4.1: 被动事件→阶段复合触发（"被送去墓地的回合的结束阶段才能发动"）
    if re.search(r'(?:被[^的]+)的回合的(?:结束阶段|准备阶段|战斗阶段|主要阶段)才能发动', text):
        return TC.AUTO_APPLY_FLAG_THEN_TRIGGER
    if re.search(r'(?:同调召唤|融合召唤|超量召唤|链接召唤|连接召唤|仪式召唤|特殊召唤)的回合的(?:结束阶段|准备阶段|战斗阶段|主要阶段)才能发动', text):
        return TC.AUTO_APPLY_FLAG_THEN_TRIGGER
    if re.search(r'(?:这张卡|此卡)(?:召唤·反转|召唤·特殊召唤|召唤·反转召唤·特殊召唤|召唤)的回合的(?:结束阶段|准备阶段|战斗阶段|主要阶段)', text):
        return TC.AUTO_APPLY_FLAG_THEN_TRIGGER
    if re.search(r'(?:被[^的]+)的下(?:个|一)(?:准备阶段|结束阶段|战斗阶段|主要阶段)才能发动', text):
        return TC.AUTO_APPLY_FLAG_THEN_TRIGGER
    return None
