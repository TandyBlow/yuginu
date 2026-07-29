"""_search — 由 card_db.py 拆出"""


from typing import Optional
from model.card import Card
from ..card_search import CardSearchCriteria, search_cards, _python_filter

def _impl_search(self, criteria: CardSearchCriteria):
    """多维度搜索卡片。

    支持从属性、种族、星级、字段、效果文本、罕贵度、卡包等任意维度组合搜索。

    Args:
        criteria: CardSearchCriteria 搜索条件对象

    Returns:
        匹配的 Card 对象列表（最多 criteria.limit 个）

    示例:
        db.search(CardSearchCriteria(attribute="炎", race="龙族", level=4))
        db.search(CardSearchCriteria(effect_keywords=["破坏", "抽卡"], card_type="monster"))
        db.search(CardSearchCriteria(rarity="UR", archetype="青眼"))
    """
    # 0. 预处理：将 archetype 转换为 setcodes（用于 SQL 精确过滤）
    #    同时将英文别名转为中文名（用于 Python 层过滤）
    if criteria.archetype and not criteria.setcodes:
        upper = criteria.archetype.upper()
        if upper in self._ARCHETYPE_ALIASES:
            criteria.archetype = self._ARCHETYPE_ALIASES[upper]
        codes = self._find_setcodes(criteria.archetype)
        if codes:
            criteria.setcodes = codes

    # 1. SQL 层高效筛选 card_id 列表
    card_ids = search_cards(self.conn, criteria)

    # 2. Python 层精细过滤（正则、字段名等 SQL 不便处理的条件）
    cards: list[Card] = []
    for cid in card_ids:
        card = self.get_card(cid)
        if card is None:
            continue
        if _python_filter(card, criteria, self.string_table):
            cards.append(card)
        # 达到 limit 后停止（limit=0 表示无限制）
        if criteria.limit > 0 and len(cards) >= criteria.limit:
            break

    return cards


def _impl__find_setcodes(self, archetype_name: str):
    """在 strings.conf 中查找字段名对应的所有 setcode 值（含子字段）。

    支持精确匹配、子串匹配和常见别名。
    返回所有匹配的 setcode（16位），用于 SQL 层精确过滤。
    同时包含子字段：搜索"英雄"会匹配"元素英雄"、"命运英雄"等。
    """
    codes: list[int] = []
    lookup = archetype_name
    # 0. 别名映射
    upper = archetype_name.upper()
    if upper in self._ARCHETYPE_ALIASES:
        lookup = self._ARCHETYPE_ALIASES[upper]
    # 1. 查找所有匹配的 setcode（精确 + 子串）
    for code, name in self.string_table.setnames.items():
        if name == lookup or lookup in name or name in lookup:
            codes.append(code)
    # 2. 返回结果（可能为空）
    return codes


def _impl_search_ids(self, criteria: CardSearchCriteria):
    """多维度搜索，只返回 card_id 列表（不构建 Card 对象，更快）。

    适合只需要卡号、不需要完整 Card 数据的场景（如统计、去重）。
    """
    return search_cards(self.conn, criteria)


def _impl_search_quick(self,
                     name: Optional[str] = None,
                     card_type: Optional[str] = None,
                     attribute: Optional[str] = None,
                     race: Optional[str] = None,
                     level: Optional[int] = None,
                     atk_min: Optional[int] = None,
                     atk_max: Optional[int] = None,
                     archetype: Optional[str] = None,
                     effect_keyword: Optional[str] = None,
                     rarity: Optional[str] = None,
                     pack_name: Optional[str] = None,
                     limit: int = 100,
                     ):
    """快捷搜索：无需构建 CardSearchCriteria 对象，直接传参。

    适合交互式/命令行快速查询。参数与 CardSearchCriteria 一致。

    示例:
        db.search_quick(attribute="光", race="龙族", level=8)
        db.search_quick(effect_keyword="不能成为效果的对象", rarity="UR")
    """
    # 处理 effect_keyword → effect_keywords
    effect_kws = [effect_keyword] if effect_keyword else None

    return self.search(CardSearchCriteria(
        name=name,
        card_type=card_type,
        attribute=attribute,
        race=race,
        level=level,
        atk_min=atk_min,
        atk_max=atk_max,
        archetype=archetype,
        effect_keywords=effect_kws,
        rarity=rarity,
        pack_name=pack_name,
        limit=limit,
    ))


_ARCHETYPE_ALIASES: dict[str, str] = {
    'HERO': '英雄',
    'E-HERO': '元素英雄',
    'D-HERO': '命运英雄',
    'EVIl HERO': '邪心英雄',
    'M-HERO': '假面英雄',
    'V-HERO': '幻影英雄',
    'X-HERO': '特异英雄',
    'BLUE-EYES': '青眼',
    'RED-EYES': '真红眼',
    'DARK MAGICIAN': '黑魔术',
    'CYBERSE': '电子界',
    'CODE TALKER': '码语者',
    'SKY STRIKER': '闪刀',
    'SHADDOLL': '影依',
    'DRAGONMAID': '龙女仆',
    'SALAMANGREAT': '转生炎兽',
    'ORCUST': '自奏圣乐',
    'THUNDER DRAGON': '雷龙',
    'ALTERGEIST': '幻变骚灵',
    'TRICKSTAR': '淘气仙星',
    'PRANK-KIDS': '调皮宝贝',
    'TRI-BRIGADE': '铁兽战线',
    'DRYTRON': '龙辉巧',
    'SWORDSOUL': '相剑',
    'FLOOWANDEREEZE': '随风旅鸟',
    'EXOSISTER': '救祓少女',
    'LABRYNTH': '白银城',
    'PUNK': '朋.克.',
    'THERION': '兽带斗神',
    'SPRIGHT': '卫星闪灵',
    'TEARLAMENT': '珠泪哀歌族',
    'KASHTIRA': '俱舍怒威族',
    'PURELY': '纯爱妖精',
    'RESCUE-ACE': '救援王牌',
    'VANQUISH SOUL': '对击斗魂',
    'SNAKE-EYE': '蛇眼',
    'YUBEL': '尤贝尔',
    'CENTUR-ION': '百夫长',
    'TENPAI': '天杯龙',
    'MEMENTO': '莫忘',
    'MELODIOUS': '幻奏',
    'SPEEDROID': '疾行机人',
    'PREDAPLANT': '捕食植物',
    'PHANTOM KNIGHTS': '幻影骑士团',
    'RAIDRAPTOR': '急袭猛禽',
    'PERFORMAPAL': '娱乐伙伴',
    'MAGICIAN': '魔术师',
    'ODD-EYES': '异色眼',
    'SUPERHEAVY SAMURAI': '超重武者',
    'LYRILUSC': '抒情歌鸲',
    'LUNALIGHT': '月光',
    'WINDWITCH': '风魔女',
    'MAYAKASHI': '魔妖',
    'SHIRANUI': '不知火',
    'VENDREAD': '复仇死者',
    'SUBTERROR': '地中族',
    'KRAWLER': '机界虫',
    'MEKK-KNIGHT': '机界骑士',
    'KNIGHTMARE': '梦幻崩界',
    'WORLD LEGACY': '星遗物',
    'ZOMBIE': '不死',
}
