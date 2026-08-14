"""_freq_cardname — 由 _freq.py 拆出: 卡名级发动次数限制提取"""

import re
from model.card import Card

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
    if re.search(r'(?:这个卡名的卡在|这张卡名的卡)1回合只能发动1张[。．.，]?', text):
        card.frequency_restriction_source = card.cname
        text = re.sub(r'(?:这个卡名的卡在|这张卡名的卡)1回合只能发动1张[。．.，]?', '', text).strip()
        return text
    # 格式C：卡名级效果OPT·「卡名」的①②...的效果1回合只能使用1次
    m = re.search(r'「([^」]+)」的[①-⑳]+的?效果1回合只能使用1次[。]?', text)
    if m:
        card.frequency_restriction_source = m.group(1)
        text = text.replace(m.group(0), '').strip()
        return text
    # 格式D：卡名级效果OPT·「卡名」的①②...的效果1回合只能有1次使用其中任意1个（SHARED_OPT变体）
    m = re.search(r'「([^」]+)」的[①-⑳]+的?效果1回合只能有1次使用其中任意1个[。]?', text)
    if m:
        card.frequency_restriction_source = m.group(1)
        text = text.replace(m.group(0), '').strip()
        return text
    # 格式E：卡名级效果DUEL OPT·「卡名」的①②...的效果在决斗中只能使用1次
    m = re.search(r'「([^」]+)」的[①-⑳]+的?效果在决斗中(?:只能使用1次|各能使用1次)[。]?', text)
    if m:
        card.frequency_restriction_source = m.group(1)
        text = text.replace(m.group(0), '').strip()
        return text
    # 格式F：卡名级效果OPT·「卡名」的效果1回合只能使用1次（无编号圆圈版本）
    m = re.search(r'「([^」]+)」的效果1回合只能使用1次[，。]?', text)
    if m:
        card.frequency_restriction_source = m.group(1)
        text = text.replace(m.group(0), '').strip()
        return text
    return text
