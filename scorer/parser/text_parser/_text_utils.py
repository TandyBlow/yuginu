"""_text_utils — 由 text_parser.py 拆出"""

import re
from typing import Dict, List, Optional
from model.card import (
    Card, CardType, MonsterType, SpellType, Effect, TriggerCondition,
    FrequencyRestriction, ActivationSource, AtomEffect, MetaEffectType,
    OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectGrant, CostAtom, MaterialCondition, MaterialConditionType,
    ScopeCondition,
    SummonMaterialCondition,
    RelationalConstraint, RelationalConstraintType,
    MaterialRequirement,
)
T = TriggerCondition  # shorthand

def _normalize_newlines(text: str) -> str:

    return text.replace('\r\n', '\n').replace('\r', '\n')


def _filter_psct_notes(text: str) -> str:

    """过滤PSCT附注行、频率声明行、连锁限制行"""

    psct = re.compile(

        r'^●?(?:从卡组|从墓地|从手卡|从额外卡组|把场上|把墓地|把额外卡组)'

        r'.{0,30}的效果[。]?\s*$', re.MULTILINE)

    # 匹配无效果编号标记的纯前导句（如"这个卡名的效果1回合只能使用1次"）
    # P59-FIX-1: 第一个[^...]中加入「。」防止跨句吞噬整段效果文本
    #   bug示例：「水精鳞-深渊象鼻鱼兵」整段效果以频率句结尾，原正则将该卡全部文本
    #   吞掉导致segment_effects返回0个Effect。加入「。」后，只有从句首到首个「。」
    #   之间含频率关键词的纯声明行才会被剥离。

    freq = re.compile(

        r'^(?![●\*])(?!.*[「])(?!.*才能)(?!.*的(?:场合|时))(?!.*把)(?!.*只要)(?!.*可以)[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?(?:1回合|只能|最多|各能)'

        r'[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?(?:使用|发动|特殊召唤|有)'

        r'[^。①②③④⑤⑥⑦⑧⑨⑩\n]*?[。]?\s*$', re.MULTILINE)

    # P27/P28: 匹配含效果编号的频率前导句（如"这个卡名的①②③的效果1回合各能使用1次"）
    # P66-FIX: 扩展匹配"在决斗中"变体——如"这个卡名的①②的效果在决斗中各能适用1次"（卡5611760 拯救的桥梁）

    freq_effect = re.compile(

        r'^这个卡名的[\u2460-\u2473]+的?效果(?:1回合(?:各能使用1次|只能使用1次)|在[^。，\n]*?决斗中(?:各能(?:适用|使用)1次|只能使用1次|才能使用1次|才能适用1次)|在同一连锁上(?:只能发动1次|不能发动))[。，]?[^①②③④⑤⑥⑦⑧⑨⑩\n]*\s*$', re.MULTILINE)

    # P??-FIX: 匹配「卡名」的①.../灵摆/怪兽...效果的频率前导句（freq_effect的「卡名」前缀变体）
    # 如「急袭猛禽-模糊伯劳」的①②的效果1回合各能使用1次，后续自肃文本一并剥离
    # 如「娱乐伙伴 妙想魔女」的灵摆效果1回合只能使用1次
    freq_named = re.compile(
        r'^「[^」]+」的[^。，\n]*?效果(?:1回合(?:各能使用1次|只能使用1次)|在[^。，\n]*?决斗中(?:各能(?:适用|使用)1次|只能使用1次|才能使用1次|才能适用1次))[。，]?[^①②③④⑤⑥⑦⑧⑨⑩\n]*\s*$', re.MULTILINE)

    # 更激进的备用匹配：含"1回合只能"的无效果关键词行（兜底）
    # P59-FIX-1: 同步在第一个[^...\n]中加入「。」防止跨句吞噬

    freq2 = re.compile(

        r'^(?![①-⑳])(?![●\*])(?!.*[「])(?!.*把)(?!.*只要)[^。\n]*?1回合[^。\n]*?(?:只能|最多|各能|只有)[^。\n]*?(?:使用|发动|次|张)[^。\n]*?[。]?\s*$', re.MULTILINE)

    # 卡名参照型召唤频率限制（含「」卡名引用，如「自己对「XX」1回合只能有1次特殊召唤」）
    # 先前的 freq/freq2 因 (?!.*[「]) 负向前瞻而跳过含「的行，此模式专门处理这类行
    named_summon_freq = re.compile(
        r'^(?![①-⑳][：:])(?=[^。\n]*「[^」]+」)(?=[^。\n]*\d回合只能有\d次)[^。\n]*?(?:特殊召唤|召唤).*$', re.MULTILINE)

    # 编辑注：括注在「（）」内的非效果说明文本（如「（注：暂时无法正常使用）」）
    editorial_note = re.compile(r'^（注：[^）]*）\s*$', re.MULTILINE)

    chain_lock = re.compile(r'^同一连锁上不能发动[。]?\s*$', re.MULTILINE)
    # P??-FIX: 带卡名前缀的连锁限制——"这张卡的XX的效果在同一连锁上不能发动"
    card_chain_lock = re.compile(r'这张卡的[①-⑳]+的?効果在同一连锁上不能发动[。，]?\s*')

    text = freq.sub('', text)

    text = freq_effect.sub('', text)

    text = freq_named.sub('', text)

    text = freq2.sub('', text)

    text = editorial_note.sub('', text)

    text = named_summon_freq.sub('', text)

    text = psct.sub('', text)

    text = chain_lock.sub('', text)
    text = card_chain_lock.sub('', text)

    return text.strip()
