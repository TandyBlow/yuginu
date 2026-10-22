"""_deck_ctx — ACC 卡组级预计算上下文（性能层，行为逐位等价）。

问题：_calculate_searchability / _count_searchable_cards 每评一张卡就全卡组重扫一遍
（N 张卡 = O(N²) 次原子扫描），GA 每代整卡组评分因此要靠 HPC。

方案：把"扫卡组"一次性前置——对卡组内每个检索类原子预解析出
(kind, owner, scopes, 可命中卡名→实例数 Counter)，之后单卡评分只做
O(原子数) 的门控+成员测试，不再触碰效果结构。

数值纪律：
- 原子遍历顺序 = 原卡组顺序（逐卡累加顺序不变 → 浮点逐位一致）
- self-exclusion 语义保持：原子带 owner_cname，同名卡的原子不计入该卡
验证：python score_regression.py dims 必须全部 [一致]。

用法：
    ctx = DeckContext(deck)          # 每卡组构建一次
    calculate_acc(card, deck, ctx)   # 透传到 _calculate_searchability
不传 ctx 的旧签名仍然可用（内部现场构建，单卡路径行为不变）。
"""

from collections import Counter
from typing import List, Tuple

from model.card import Card, ROW_MAIN, iter_effect_groups
from ._search_util import _search_scope_allows_card_type, _search_scope_matches_card


class _SearchAtom:
    """卡组内一个检索类原子的预解析结果。"""

    __slots__ = ("kind", "owner_cname", "scopes_groups", "has_deck_source", "matched_cnames")

    def __init__(self, kind: str, owner_cname: str, scopes_groups, source_locations,
                 deck: List[Card]):
        self.kind = kind                      # "search" / "ss" / "mill"
        self.owner_cname = owner_cname
        self.scopes_groups = scopes_groups
        self.has_deck_source = 'DECK' in (source_locations or set())
        matched: set = set()
        for c in deck:
            if _search_scope_matches_card(c, c.card_type_name, scopes_groups):
                matched.add(c.cname)
        self.matched_cnames = matched


class DeckContext:
    """每卡组构建一次的只读预计算上下文。"""

    def __init__(self, deck: List[Card]):
        self.deck = deck
        self.count_by_name: Counter = Counter(c.cname for c in deck)
        self.search_atoms = []
        for other in deck:
            for m, atoms in iter_effect_groups(other, ROW_MAIN):
                for atom in atoms:
                    if atom.type is None:
                        continue
                    if atom.type.startswith("SEARCH"):
                        kind = "search"
                    elif atom.type in ("SS_FROM_DECK", "SS_SELF_FROM_DECK"):
                        kind = "ss"
                    elif atom.type.startswith("MILL") or atom.type == "SEND_TO_GY":
                        kind = "mill"
                    else:
                        continue
                    self.search_atoms.append(_SearchAtom(
                        kind, other.cname, atom.scopes_groups, atom.source_locations, deck))

    def search_raw(self, card: Card) -> Tuple[float, float, float]:
        """单卡 (检索上手分, 卡组特召分, 堆墓分)。累加顺序 = 原子遍历顺序，逐位一致。"""
        search = ss = mill = 0.0
        cname = card.cname
        for atom in self.search_atoms:
            if atom.owner_cname == cname:
                continue  # 旧实现：与 C 同名的卡不参与
            if not _search_scope_allows_card_type(card.card_type_name, atom.scopes_groups):
                continue
            if cname not in atom.matched_cnames:
                continue
            if atom.kind == "search":
                search += 2.0
            elif atom.kind == "ss":
                ss += 3.0
            elif atom.has_deck_source:
                mill += 0.5
        return search, ss, mill

    def searchable_card_count(self, card: Card) -> int:
        """D 中能检索该卡的卡实例数（排除同名卡）——_count_searchable_cards 等价。"""
        cname = card.cname
        searcher_cnames = set()
        for atom in self.search_atoms:
            if atom.kind == "search" and cname in atom.matched_cnames:
                searcher_cnames.add(atom.owner_cname)
        total = 0
        for name, cnt in self.count_by_name.items():
            if name == cname:
                continue  # 旧实现：与 C 同名的实例全部排除
            if cnt > 0 and name in searcher_cnames:
                total += cnt
        return total
