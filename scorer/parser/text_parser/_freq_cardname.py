"""_freq_cardname — 由 _freq.py 拆出: 卡名级发动次数限制前导句剥离"""

import re

def _extract_cardname_frequency(text: str) -> str:
    """剥离卡名级发动次数限制前导句。返回剥离后的 text。

    格式A（标牌）：「XX」在1回合只能发动1张；格式B（自指）：这个卡名的卡在1回合只能发动1张；
    格式C-F：卡名级效果 OPT/DUEL 限定句。
    纯剥离：原提取的 frequency_restriction_source 无打分消费方（死字段），2026-08-14 移除提取。
    """
    m = re.search(r'「([^」]+)」在1回合只能发动1张[。．.]?', text)
    if m:
        return text.replace(m.group(0), '').strip()
    if re.search(r'(?:这个卡名的卡在|这张卡名的卡)1回合只能发动1张[。．.，]?', text):
        return re.sub(r'(?:这个卡名的卡在|这张卡名的卡)1回合只能发动1张[。．.，]?', '', text).strip()
    m = re.search(r'「([^」]+)」的[①-⑳]+的?效果1回合只能使用1次[。]?', text)
    if m:
        return text.replace(m.group(0), '').strip()
    m = re.search(r'「([^」]+)」的[①-⑳]+的?效果1回合只能有1次使用其中任意1个[。]?', text)
    if m:
        return text.replace(m.group(0), '').strip()
    m = re.search(r'「([^」]+)」的[①-⑳]+的?效果在决斗中(?:只能使用1次|各能使用1次)[。]?', text)
    if m:
        return text.replace(m.group(0), '').strip()
    m = re.search(r'「([^」]+)」的效果1回合只能使用1次[，。]?', text)
    if m:
        return text.replace(m.group(0), '').strip()
    return text
