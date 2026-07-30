"""_freq — 由 text_parser.py 拆出"""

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

def _extract_cardname_frequency(text: str, card: Card) -> str:

    """提取卡名级发动次数限制前导句，存入card.frequency_restriction_source。

    格式A（标牌）：「XX」在1回合只能发动1张 → 提取卡名

    格式B（自指）：这个卡名的卡在1回合只能发动1张 → 不提取（自指）

    返回剥离该声明后的文本。

    """

    # 格式A：标牌格式——「卡名」在1回合只能发动1张

    m = re.search(r'「([^」]+)」在1回合只能发动1张[。．.]?', text)

    if m:

        card.frequency_restriction_source = m.group(1)

        text = text.replace(m.group(0), '').strip()

        return text

    # 格式B：自指格式——这个卡名的卡在1回合只能发动1张 / 这张卡名的卡1回合只能发动1张

    # 注意：「在」位置差异：这个卡名的卡在1回合 vs 这张卡名的卡1回合

    if re.search(r'(?:这个卡名的卡在|这张卡名的卡)1回合只能发动1张[。．.，]?', text):

        card.frequency_restriction_source = card.name

        text = re.sub(r'(?:这个卡名的卡在|这张卡名的卡)1回合只能发动1张[。．.，]?', '', text).strip()

        return text

    # 格式C：卡名级效果OPT·「卡名」的①②...的效果1回合只能使用1次
    # 例：「彼岸的恶鬼 鲁比坎泰」的①的效果1回合只能使用1次。
    m = re.search(r'「([^」]+)」的[\u2460-\u2473]+的?效果1回合只能使用1次[。]?', text)

    if m:

        card.frequency_restriction_source = m.group(1)

        text = text.replace(m.group(0), '').strip()

        return text

    # 格式D：卡名级效果OPT·「卡名」的①②...的效果1回合只能有1次使用其中任意1个（SHARED_OPT变体）
    # 例：「灰篮撞击」的①②的效果1回合只能有1次使用其中任意1个。
    m = re.search(r'「([^」]+)」的[\u2460-\u2473]+的?效果1回合只能有1次使用其中任意1个[。]?', text)
    if m:
        card.frequency_restriction_source = m.group(1)
        text = text.replace(m.group(0), '').strip()
        return text

    # 格式E：卡名级效果DUEL OPT·「卡名」的①②...的效果在决斗中只能使用1次
    # 例：「星圣暴风」的①的效果在决斗中只能使用1次。
    m = re.search(r'「([^」]+)」的[\u2460-\u2473]+的?效果在决斗中(?:只能使用1次|各能使用1次)[。]?', text)
    if m:
        card.frequency_restriction_source = m.group(1)
        text = text.replace(m.group(0), '').strip()
        return text

    # 格式F：卡名级效果OPT·「卡名」的效果1回合只能使用1次（无编号圆圈版本）
    # 例：「劫火之舟守 幽鬼冥船夫」的效果1回合只能使用1次
    # 此类格式后常跟逗号+自肃文本，一并剥离
    m = re.search(r'「([^」]+)」的效果1回合只能使用1次[，。]?', text)
    if m:
        card.frequency_restriction_source = m.group(1)
        text = text.replace(m.group(0), '').strip()
        return text

    return text

# ===== 选择性HARD_OPT处理 =====


def _extract_selective_hard_opt(text: str) -> Dict[int, FrequencyRestriction]:

    """从卡片文本中提取编号选择性频率声明

    P54-FIX-5: 同时提取SHARED_OPT共享OPT声明

    """

    result = {}

    # P27: HARD_OPT_PER_EFFECT_SELECTIVE——单个/多个编号单向频率限制（如"②的效果1回合只能使用1次"或"①②的效果1回合只能使用1次"）

    # 若声明提及多个编号，所有提及编号均受HARD_OPT_PER_EFFECT_SELECTIVE限制

    m = re.search(r'这个卡名的([\u2460-\u2473]+)的效果1回合只能使用1次', text)

    if m:

        for ch in m.group(1):

            num = ord(ch) - ord('\u2460') + 1

            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE

    # P27: HARD_OPT_PER_EFFECT——支持带「的」和不带「的」两种变体

    m = re.search(r'这个卡名的([\u2460-\u2473]+)的?效果1回合各能使用1次', text)

    if m:

        for ch in m.group(1):

            num = ord(ch) - ord('\u2460') + 1

            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT

    # P??-FIX: 「卡名」的①②...的效果1回合各能使用1次（HARD_OPT_PER_EFFECT的「卡名」前缀变体）
    m = re.search(r'「([^」]+)」的([\u2460-\u2473]+)的?效果1回合各能使用1次', text)
    if m:
        for ch in m.group(2):
            num = ord(ch) - ord('\u2460') + 1
            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT

    # P??-FIX: 「卡名」的①②...的效果1回合只能使用1次（HARD_OPT_PER_EFFECT_SELECTIVE的「卡名」前缀变体）
    m = re.search(r'「([^」]+)」的([\u2460-\u2473]+)的效果1回合只能使用1次', text)
    if m:
        for ch in m.group(2):
            num = ord(ch) - ord('\u2460') + 1
            result[num] = FrequencyRestriction.HARD_OPT_PER_EFFECT_SELECTIVE

    # P54-FIX-5: SHARED_OPT——"这个卡名的①②的效果1回合只能有1次使用其中任意1个"

    # 使用负数标记来区分SHARED_OPT，group_id由编号中的第一个字符确定

    m = re.search(r'这个卡名的([\u2460-\u2473]+)的效果1回合只能有1次使用其中任意1个', text)

    if m:

        # 所有编号效果共享同一OPT组，用-group_id表示SHARED_OPT

        shared_group = sum(ord(ch) for ch in m.group(0)[:10]) % 100 + 1  # 唯一group_id

        for ch in m.group(1):

            num = ord(ch) - ord('\u2460') + 1

            result[num] = FrequencyRestriction.SHARED_OPT

            result[-num] = shared_group  # 使用负数索引存储group_id

    # P??-FIX: SHARED_OPT的「卡名」的①②...变体
    m = re.search(r'「([^」]+)」的([\u2460-\u2473]+)的效果1回合只能有1次使用其中任意1个', text)
    if m:
        shared_group = sum(ord(ch) for ch in m.group(0)[:10]) % 100 + 1  # 唯一group_id
        for ch in m.group(2):
            num = ord(ch) - ord('\u2460') + 1
            result[num] = FrequencyRestriction.SHARED_OPT
            result[-num] = shared_group

    # P??-FIX: 决斗条件限制——"这个卡名的①的效果在...决斗中才能使用1次"
    # 例：真红莲新星龙-燃烧之魂 65541655
    m = re.search(r'这个卡名的([\u2460-\u2473]+)的效果在[^。，\n]*?决斗中才能使用1次', text)
    if m:
        for ch in m.group(1):
            num = ord(ch) - ord('\u2460') + 1
            result[num] = FrequencyRestriction.HARD_OPT_DUEL

    # P??-FIX: 「卡名」的①②...在...决斗中才能使用1次变体
    m = re.search(r'「([^」]+)」的([\u2460-\u2473]+)的效果在[^。，\n]*?决斗中才能使用1次', text)
    if m:
        for ch in m.group(2):
            num = ord(ch) - ord('\u2460') + 1
            result[num] = FrequencyRestriction.HARD_OPT_DUEL

    return result


def _apply_selective_hard_opt(effects: List[Effect], selective_map: Dict[int, FrequencyRestriction]):

    """将选择性HARD_OPT应用到对应编号的效果

    P54-FIX-5: 同时设置shared_opt_group

    """

    if not selective_map:

        return

    # 提取SHARED_OPT分组（若存在）

    shared_group_id = None

    for k, v in selective_map.items():

        if k < 0:  # 负数键存储的是group_id

            shared_group_id = v

            break

    for eff in effects:

        if eff.id in selective_map:

            freq = selective_map[eff.id]

            if freq == FrequencyRestriction.SHARED_OPT:

                eff.frequency_restriction = FrequencyRestriction.SHARED_OPT

                if shared_group_id is not None:

                    eff.shared_opt_group = shared_group_id

            else:

                eff.frequency_restriction = freq

# ===== P55-ARCH-4 规则11: ConditionalEffectAmplification提取 =====
