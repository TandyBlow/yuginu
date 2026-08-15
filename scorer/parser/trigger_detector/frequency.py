"""frequency — 由 trigger_detector.py 拆出"""

from database.card_db import TYPE_SPELL, TYPE_TRAP
import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, EffectMeta, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)
from database.card_db import TYPE_CONTINUOUS, TYPE_COUNTER, TYPE_EQUIP, TYPE_FIELD

def frequency(text: str, card: Card) -> FrequencyRestriction:
    """判定频率限制
    P57-FIX-6: PER_ZONE_ENTRY_ONE_TIME_USE——"只在灵摆区域存在才有1次"
    """
    # P57-FIX-6: PER_ZONE_ENTRY_ONE_TIME_USE
    if re.search(r'只在?这张卡在(?:灵摆|魔法与陷阱)区域存在才有\d次', text):
        return FrequencyRestriction.PER_ZONE_ENTRY_ONE_TIME_USE
    if '这个卡名的效果1回合只能使用1次' in text:
        return FrequencyRestriction.HARD_OPT_CARDNAME
    # 2026-08-14 [怪兽|灵摆]效果限定词频率变体（区域级/编号级，嵌入效果文本时）——须在 SOFT_OPT
    # 兜底前判定。含「卡名」前缀变体（"「XX」的怪兽/灵摆效果1回合只能使用1次"）。
    if re.search(r'(?:这个卡名的|「[^」]+」的)(?:怪兽|灵摆)?效果1回合只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_CARDNAME
    if re.search(r'(?:这个卡名的|「[^」]+」的)[①-⑳]+的?(?:怪兽|灵摆)?效果1回合只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE
    if re.search(r'(?:这个卡名的|「[^」]+」的)[①-⑳]+的?(?:怪兽|灵摆)?效果1回合各能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT
    # HARD_OPT_CARDNAME_VARIANT2——全卡选发HARD OPT（"这个卡名的效果1回合只能有1次使用其中任意1个"）
    if re.search(r'这个卡名的效果1回合只能有1次使用其中任意1个', text):
        return FrequencyRestriction.HARD_OPT_CARDNAME
    # P27: HARD_OPT_PER_EFFECT_SELECTIVE——单个编号单向频率限制
    if re.search(r'这个卡名的[\u2460-\u2473]的效果1回合只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE
    # P??-FIX: 「卡名」的①的效果1回合只能使用1次（「卡名」前缀变体）
    if re.search(r'「[^」]+」的[\u2460-\u2473]的效果1回合只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE
    # P54-FIX-5: 共享OPT——"这个卡名的①②的效果1回合只能有1次使用其中任意1个"
    if re.search(r'这个卡名的[\u2460-\u2473]+的效果1回合只能有1次使用其中任意1个', text):
        return FrequencyRestriction.SHARED_OPT
    # HARD_OPT_CARDNAME_VARIANT——"这个卡名的效果在决斗中只能使用1次"（卡名级决斗限制）
    if re.search(r'这个卡名的效果在决斗中只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_DUEL
    # HARD_OPT_DUEL——"决斗中只能使用1次"（一场决斗一次）
    if re.search(r'(?:决斗中|在决斗中)只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_DUEL
    if '这个卡名的卡在1回合只能发动1张' in text:
        return FrequencyRestriction.HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF
    # HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF_V2——"这张卡名的卡1回合只能发动1张"（旧式翻译变体）
    if re.search(r'这张卡名的卡1回合只能发动1张', text):
        return FrequencyRestriction.HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF
    if re.search(r'\u300c[^\u300d]+\u300d在1回合只能发动1张', text):
        return FrequencyRestriction.HARD_OPT_CARDNAME_VARIANT_LAUNCH
    if re.search(r'这个卡名的[\u2460-\u2473]+的?效果1回合各能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT
    # P??-FIX: 「卡名」的①②...的效果1回合各能使用1次（「卡名」前缀变体）
    if re.search(r'「[^」]+」的[\u2460-\u2473]+的?效果1回合各能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT
    # HARD_OPT_PER_EFFECT_VARIANT——"可以各使用1次"措辞变体（交换"各"位置）
    if re.search(r'这个卡名的[\u2460-\u2473]+的?效果1回合可以各使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT
    # P52-FIX-8: TWICE_PER_TURN——"1回合最多2次"
    if re.search(r'1回合(?:最多|可以)2次', text):
        return FrequencyRestriction.TWICE_PER_TURN
    # OPT_OPPONENT_TURN——"对方回合1次"（仅在对方回合可用1次）
    if re.search(r'对方回合1次', text):
        return FrequencyRestriction.OPT_OPPONENT_TURN
    # SOFT_OPT_PER_EFFECT——"这个效果1回合只能使用1次"(单个效果软限制)
    if re.search(r'这个效果1回合只能使用(\d+)次', text):
        return FrequencyRestriction.SOFT_OPT_PER_EFFECT
    # OR_OUTPUT_ONE_PER_TURN——产出侧二选一（"加入手卡或特殊召唤"等，非"从以下效果选择"格式）
    # §2.5: 匹配A或B模式（A=动作/产出, B=动作/产出），排除scopes的"从A或B"来源选择
    # 需二次确认——要求"或"前后均为动作词（特殊召唤/加入手卡/送去墓地/除外/回到/破坏等），
    # 而非位置词（手卡/墓地/卡组/场上等），以区分"从手卡或墓地"这类来源选择
    # P??-FIX: 排除仪式/融合/同调/超量/链接召唤流程的或然cost——如仪式魔法中
    # "把怪兽解放或者作为代替而除外"是召唤代价的二择，非效果产出的二选一。
    # 特征：文本含仪式召唤/融合召唤等正规召唤关键词时，或前后的动作词为
    # 召唤素材/代价的替代选项，不计为OR_OUTPUT。
    _or_output_m = re.search(r'(加入手卡或特殊召唤|(?:特殊召唤|加入手卡|送去墓地|除外|回到|破坏|解放|丢弃|抽卡).*?或.*?(?:特殊召唤|加入手卡|送去墓地|除外|回到|破坏|解放|丢弃|抽卡))', text)
    if _or_output_m:
        # 检查或模式之后是否紧跟正规召唤关键词——若是，则或选项为召唤代价/素材
        _or_after = text[_or_output_m.end():]
        if re.search(r'(?:仪式召唤|融合召唤|同调召唤|超量召唤|链接召唤|连接召唤)', _or_after):
            pass  # 召唤代价的二择，不归类为OR_OUTPUT
        else:
            return FrequencyRestriction.OR_OUTPUT_ONE_PER_TURN
    # P49-FIX-5: HARD_OPT_PER_EFFECT_SINGLE——"那个效果1回合只能使用1次"
    if re.search(r'那个效果1回合只能使用1次', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT_SINGLE
    # P49-FIX-5 变体："那个效果1回合只能有1次使用"（措辞变体）
    if re.search(r'那个效果1回合只能有1次使用', text):
        return FrequencyRestriction.HARD_OPT_PER_EFFECT_SINGLE
    # P49-FIX-4: SUMMON_FREQ——召唤频率限制由Card.summon_frequency_restriction管理
    # （在card_db.py的Card加载阶段提取，非效果层面）
    # CHOOSE_ONE_PER_TURN——"1回合1次，从以下效果选择1个发动/适用"
    if re.search(r'1回合1次.*从以下效果中?(?:选择|选)\d个(?:发动|适用)', text):
        return FrequencyRestriction.CHOOSE_ONE_PER_TURN
    # SOFT_OPT_VARIANT——"1回合只能使用1次"（不含其他前缀的通用软限制）
    if re.search(r'1回合只能使用1次', text):
        return FrequencyRestriction.SOFT_OPT
    if '1回合1次' in text:
        return FrequencyRestriction.SOFT_OPT
    # P??-FIX: 「结束阶段时只有1次」「主要阶段时只有1次」等无「1回合」前缀的软限制
    if re.search(r'(?:阶段|时|回合)只有1次', text):
        return FrequencyRestriction.SOFT_OPT

    # ONE_TIME_USE 自动判定规则（§2.5）：仅对NORMAL/QUICKPLAY/RITUAL魔法和NORMAL陷阱自动标记
    # 放在RESOURCE_BOUNDED之前，确保一次性魔法·陷阱的cost不误判为资源绑定型频率
    # 永续魔法·场地魔法·装备魔法·永续陷阱发动后留在场上→不在此列
    # 补设计2026-08-15：反击陷阱与通常陷阱一样发动后送墓→也归 ONE_TIME_USE（原误以为留在场上）
    if card.ctype & TYPE_SPELL:
        if not (card.ctype & (TYPE_CONTINUOUS | TYPE_FIELD | TYPE_EQUIP)):
            return FrequencyRestriction.ONE_TIME_USE
    elif card.ctype & TYPE_TRAP:
        if not (card.ctype & TYPE_CONTINUOUS):
            return FrequencyRestriction.ONE_TIME_USE

    # P30-GAP-6: RESOURCE_BOUNDED自检——素材/指示物消耗效果
    # 消耗有限共享资源（超量素材/指示物/祭品等）的效果，频率由资源可用性自然限制
    if re.search(r'取除.{0,10}(?:超量素材|超量|素材|指示物)', text):
        return FrequencyRestriction.RESOURCE_BOUNDED
    if re.search(r'把.{0,10}(?:作为祭品|解放)', text):
        return FrequencyRestriction.RESOURCE_BOUNDED
    if re.search(r'丢弃.{0,10}(?:作为|才能)', text):
        return FrequencyRestriction.RESOURCE_BOUNDED

    return FrequencyRestriction.NO_RESTRICTION
