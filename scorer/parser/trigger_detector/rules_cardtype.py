"""rules_cardtype — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, Effect, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

from ._registry import register_rule, TriggerRule

@register_rule("仪式召唤条件", 0)
def _rule_ritual(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.search(r'\u300c[^\u300d]+\u300d\u964d\u4e34', text):
        return TC.RITUAL_CONDITION
    return None


@register_rule("召唤规则", 1)
def _rule_summon_rule(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    # === Type 2 固有自召（INHERENT_SUMMON）：召唤句含玩家动作/cost → 不入连锁的召唤效果 ===
    # 判据：动作动词（送去墓地/除外/解放/祭品/丢弃/重叠） + 特殊召唤句式。
    # 注意顺序：必须在 Type 1 纯限制（SUMMON_RULE）返回之前检测——"不能通常召唤。
    # 把自己墓地1只光属性怪兽除外才能特殊召唤"同时含"不能通常召唤"+"才能特殊召唤"，
    # 但动作句应归 INHERENT_SUMMON（原子保留计分），而非被当纯限制剥空。
    if re.search(r'(?:解放|除外|送去墓地|丢弃|回到手卡|回到卡组)[^。]{0,40}的场合(?:才能|可以)[^。]{0,20}特殊召唤', text):
        return TC.INHERENT_SUMMON
    # "做/作祭品特殊召唤"（旧式，无"的场合"）
    if re.search(r'(?:做|作)祭品[^。，\n]{0,30}特殊召唤', text):
        return TC.INHERENT_SUMMON
    # XYZ 叠放变体："也能在自己场上...重叠来超量召唤"
    if re.search(r'也能[^。]*?重叠来(?:超量|XYZ|エクシーズ)召唤', text):
        return TC.INHERENT_SUMMON
    # 解放作召唤变体："也能把N只怪兽解放作召唤"
    if re.search(r'也能把[^。，\n]*解放[^。，\n]*(?:作召唤|上级召唤)', text):
        return TC.INHERENT_SUMMON

    # === Type 1 纯限制（SUMMON_RULE）：无玩家动作的方法限制声明 ===
    # PXX-FIX: 特殊召唤怪兽——不能通常召唤 + 把...除外/解放/送去墓地/回到/丢弃 才能特殊召唤
    # 例：巨岩龙(71544954) — "不能通常召唤。把自己墓地存在的岩石族怪兽除外才能特殊召唤。"
    if '不能通常召唤' in text and '才能特殊召唤' in text:
        return TC.SUMMON_RULE
    if re.search(r'(?:才能从额外卡组特殊召唤|不能通常召唤.{0,20}必须用)', text):
        return TC.SUMMON_RULE
    if re.search(r'不用.{0,10}(?:召唤|特殊召唤).{0,5}不能(?:特殊召唤|召唤)', text):
        return TC.SUMMON_RULE
    # P??-FIX: 允许中间文本（如"不能从卡组特殊召唤"）——卡6616912 时械神 加百利恩
    if re.search(r'(?:这张卡|此卡)不能[^，。\n]{0,30}(?:特殊召唤|被特殊召唤|召唤·特殊召唤)', text):
        return TC.SUMMON_RULE
    # "不是从XX不能特殊召唤"（如"这张卡不是从墓地中不能特殊召唤"=cannot be Special Summoned except from GY）
    if re.search(r'(?:这张卡|此卡)不是从[^，。\n]{0,20}不能(?:特殊召唤|召唤)', text):
        return TC.SUMMON_RULE
    if re.search(r'只能通过.{0,20}(?:来召唤|才能特殊召唤|来特殊召唤)', text):
        return TC.SUMMON_RULE
    # PXX-FIX: 扩展到40字符以覆盖"用以上记的卡为融合素材的融合召唤才能特殊召唤"等长条件
    if re.search(r'这张卡用.{0,40}才能(?:从.{0,40})?特殊召唤', text):
        return TC.SUMMON_RULE
    if re.search(r'(?:解放|除外|送去墓地).{0,20}的场合才能(?:特殊召唤|通常召唤|召唤)', text):
        return TC.SUMMON_RULE
    # P53-FIX-1: "把.{0,50}"的场合才能特殊召唤"——万物创世龙变体
    # "场合"不代表触发式效果，整句语义是"只有通过解放满足条件才能特殊召唤"
    if re.search(r'把.{0,50}"的场合才能特殊召唤', text):
        # 确保前面无"发动"关键词
        prefix = text[:text.find('的场合才能特殊召唤')] if '的场合才能特殊召唤' in text else ''
        if '发动' not in prefix:
            return TC.SUMMON_RULE
    if re.search(r'把自己场上.*?解放.{0,20}才能(?:特殊召唤|通常召唤)', text):
        return TC.SUMMON_RULE
    # 素材行残余，按召唤规则处理
    if re.match(r'^[\u300c\+×x\d\s怪兽只族属性]+$', text):
        return TC.SUMMON_RULE
    # XYZ叠放召唤变体：「这张卡也能从自己场上的...超量怪兽...重叠来超量召唤」
    # PXX-FIX: 支持「在自己场上」变体（如「银河眼光波刃龙」使用「在」而非「从」）
    if re.search(r'也能[^。]*?自己(?:场上|的).{0,30}(?:超量|XYZ|エクシーズ).{0,20}重叠来超量召唤', text):
        return TC.SUMMON_RULE
    # P??-FIX: XYZ叠放召唤变体（卡名开头·条件分散式）：
    # 「卡名」在[条件]的回合[有N次]也能在自己场上...重叠来超量召唤
    # 如「征服斗魂 洛克斯」: 在「征服斗魂」怪兽进行过战斗的回合有1次也能在自己场上的...重叠来超量召唤
    if re.search(r'「[^」]+」[^。]*?也能[^。]*?自己场上[^。]*?重叠来(?:超量|XYZ|エクシーズ)召唤', text):
        return TC.SUMMON_RULE
    # P??-FIX: 通过解放作通常召唤变体——「这张卡也能把N只怪兽解放作召唤」
    # 如「守护神 艾克佐迪亚」①效果：这张卡也能把5只怪兽解放作召唤。
    if re.search(r'也能把[^，。\n]*解放[^，。\n]*作召唤', text):
        return TC.SUMMON_RULE
    # P??-FIX: 「可以把N只[种族]怪兽解放表侧表示上级召唤」（大太郎法师69133798）
    if re.search(r'(?:也能|可以)把[^，。\n]*解放[^，。\n]*(?:作召唤|上级召唤)', text):
        return TC.SUMMON_RULE
    # 召唤时机限制：「这张卡的连接召唤不在主要阶段2不能进行」
    if re.search(r'召唤不在.{0,40}不能进行', text):
        return TC.SUMMON_RULE
    # P??-FIX: 旧式特殊召唤怪兽——"...做祭品特殊召唤上场"（旧卡"祭品"替代"解放"）
    if re.search(r'祭品[^。，]{0,30}特殊召唤', text):
        return TC.SUMMON_RULE
    # P??-FIX: 使用「卡名」特殊召唤——特殊召唤条件（无"才能"变体）
    # 例：骷髅骑手（99721536）"使用「骷髅骑手的复活」特殊召唤。"
    # 也支持「卡名」和特殊召唤之间有中间文本（如"使用「仪式」的效果特殊召唤"）
    if re.search(r'使用\u300c[^\u300d]+\u300d[^。\n]{0,30}?特殊召唤', text):
        return TC.SUMMON_RULE
    return None


@register_rule("使用限制", 2)
def _rule_use_restriction(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    # P92-FIX: Guard — if the text has a trigger pattern ("...时，可以..." or "...的场合，从...")
    # BEFORE a USE_RESTRICTION clause, the restriction is secondary to a primary effect.
    # Check: if the text contains a trigger-condition + action pattern in the first sentence
    # (before the first 。), the USE_RESTRICTION clause is a modifier, not the main purpose.
    _first_sentence = text.split('。')[0] if '。' in text else text
    _has_trigger_action = bool(re.search(
        r'(?:被破坏|被除外|被送去墓地|召唤|特殊召唤|放置|发动|作为素材).{0,15}时[，,].{0,10}(?:可以|从|把|给与|回复|选)',
        _first_sentence
    )) or bool(re.search(
        r'(?:的场合|时)[，,].{0,10}(?:可以|从)(?:自己)?(?:卡组|手卡|墓地|除外|额外卡组)',
        _first_sentence
    ))
    if _has_trigger_action and re.search(r'(?:作为.{0,20}素材.{0,30}不能|不是.{0,30}不能)', text):
        return None

    if re.search(r'(?:不能作为|不能当作).{0,10}(?:素材|召唤)', text):
        # §P??-FIX: Avoid false positive on token restrictions.
        # When "不能作为" is in a sentence about a named token (containing
        # "衍生物" in「」), skip USE_RESTRICTION.
        m = re.search(r'(?:不能作为|不能当作).{0,10}(?:素材|召唤)', text)
        if m:
            pre = text[:m.start()]
            if re.search(r'「[^」]*衍生物[^」]*」', pre):
                return None
            # §2.4.1.5(框架行1412)主语约束:USE_RESTRICTION "只限制该卡自身的素材路径"。
            # 排除"限制别的怪兽"的误识别——如"这个效果特殊召唤的怪兽...不能作为素材"
            # (主语是特召出的别的怪兽,非这张卡自身)。只有当前句主语是这张卡/此卡/本卡
            # 才保留;若"这张卡"仅作为修饰语(后接"的怪兽"),也排除。
            cur_sentence = re.split(r'[。\n]', pre)[-1]
            has_self_subject = bool(re.search(r'(?:这张卡|此卡|本卡)', cur_sentence))
            self_used_as_modifier = bool(
                re.search(r'(?:这张卡|此卡|本卡)[^，。\n]{0,15}的怪兽', cur_sentence)
            )
            if not has_self_subject or self_used_as_modifier:
                return None
        return TC.USE_RESTRICTION
    # P??-FIX: 不能用...为素材...特殊召唤 → USE_RESTRICTION（素材条件限制）
    # 例：「不能用这张卡为素材把「龙剑士」怪兽以外的融合·同调·超量怪兽特殊召唤。」
    if re.search(r'不能用[^，。\n]{0,40}为素材[^，。\n]{0,100}(?:特殊召唤|融合|同调|超量|XYZ|链接|连接)', text):
        m = re.search(r'不能用[^，。\n]{0,40}为素材[^，。\n]{0,100}(?:特殊召唤|融合|同调|超量|XYZ|链接|连接)', text)
        if m:
            pre = text[:m.start()]
            if re.search(r'「[^」]*衍生物[^」]*」', pre):
                return None
        return TC.USE_RESTRICTION
    # §2.4.1.5: 把这张卡作为[同调/融合/链接/超量]素材的场合...不能使用
    if re.search(r'作为.{0,15}(?:同调|融合|超量|链接|连接|XYZ)素材.{0,30}不能使用', text):
        return TC.USE_RESTRICTION
    # 变体: 作为超量素材...不是[XX]不能使用 / 不是[XX]怪兽的[XX]召唤不能使用
    if re.search(r'(?:作为.{0,20}素材|不能作为.{0,20}素材).{0,30}不是.{0,20}(?:不能使用|不能.{0,10}召唤)', text):
        return TC.USE_RESTRICTION
    if re.search(r'不是.{0,20}(?:昆虫族|龙族|魔法师族|战士族|机械族|不死族|水族|炎族|岩石族|鸟兽族|植物族|雷族|兽族|兽战士族|恐龙族|鱼族|海龙族|爬虫类族|念动力族|幻神兽族|创造神族|幻龙族|电子界族|幻想魔族).{0,10}(?:超量|同调|融合|链接|连接|XYZ).{0,10}不能使用', text):
        return TC.USE_RESTRICTION
    if re.search(r'(?:可以作为|可以当作)\d+只(?:份)?(?:的)?(?:数量解放|解放|祭品)', text):
        # 当文本含"才能发动"时，该模式若出现在"才能发动"之后则属于效果动作描述，
        # 而非规则声明（如"始源的帝王"②效果）。仅当匹配在"才能发动"之前或文本无"才能发动"时
        # 才视为USE_FACILITATION。
        if '才能发动' not in text:
            return TC.USE_FACILITATION
        m = re.search(r'(?:可以作为|可以当作)\d+只(?:份)?(?:的)?(?:数量解放|解放|祭品)', text)
        if m and m.end() <= text.find('才能发动'):
            return TC.USE_FACILITATION
    # P27新增·GAP-2 MATERIAL_ROLE_FLEX: 素材角色翻转——当作调整以外的怪兽使用
    # §2.4.1.5b: 正则覆盖「把这张卡当作调整以外的怪兽使用」「可以当作调整怪兽使用/作为素材」
    # P??-FIX: 支持「当作调整使用」变体（省略「的怪兽/怪兽」，如强袭黑羽-神立之鬼丸刀鸟①）
    m = re.search(r'(?:可以)?(?:把这张卡)?当作调整(?:以外)?(?:的怪兽)?使用', text)
    if not m:
        m = re.search(r'(?:可以)?当作(?:调整|非调整)(?:怪兽)?(?:使用|作为素材)', text)
    if m:
        preceding = text[:m.start()]
        if '不能' not in preceding:
            return TC.USE_FACILITATION
    # PXX-FIX: 素材等级替代效果——"把这张卡在...使用的场合，可以把这张卡的等级当作N星使用"
    # 如「切割鲨」(7150545) ②
    if re.search(r'把这张卡在[^。]*使用的场合[，]?\s*可以把这张卡[^。]*当作\d+星', text):
        return TC.USE_FACILITATION
    # PXX-FIX: 素材种族替代效果——"把这张卡在...使用的场合，可以把这张卡的种族当作XX使用"
    # 如「弹丸编码员」(77189532) ②
    if re.search(r'把这张卡在[^。]*使用的场合[，]?\s*可以把这张卡[^。]*当作[^。\d星][^。]*使用', text):
        return TC.USE_FACILITATION
    return None
