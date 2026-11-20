"""_trait_bonus — trait 协同的稀缺性加成。

（2026-10-02c 用户裁决：同系列即加分的 archetype_synergy_bonus 删除；
连带的 ability_tag_penalty 包装因 tuner_overlap 从未累加恒为 no-op，一并移除。
ability 标签矛盾判定逻辑本体 calc_ability_tag_contradiction_penalty 仍在
_synergy_asymmetry.py，随“自己场上限定”实现时再评估接线。）
"""

from database.card_db import TYPE_NORMAL

from ._synergy_asymmetry import count_cards_in_D_needing_combo
from ._weights import SCARCITY_UNIQUE_BONUS, SCARCITY_RARE_BONUS, SCARCITY_UNCOMMON_BONUS
from ._iter import iter_others


def _trait_apply_scarcity_bonus(card, deck, card_db, trait_synergy, D_size):
    # ==================== P38新增·trait_scarcity_bonus ====================
    if card.ctype & TYPE_NORMAL:
        trait_scarcity_bonus = 0.0
        rarity_count = 999  # fallback: 不稀缺

        # 尝试从 card_db 查询稀有度（若可用）
        if card_db is not None:
            try:
                from database.card_search import CardSearchCriteria
                criteria = CardSearchCriteria(
                    race=next(iter(card.crace), ""),
                    attribute=next(iter(card.cattr), ""),
                    level=card.clevel,
                    monster_type="NORMAL",
                )
                results = card_db.search_ids(criteria)
                rarity_count = len(results)
            except Exception:
                rarity_count = 999
        else:
            # 无可用的 card_db，根据deck估计
            rarity_count = sum(
                1 for c in iter_others(card, deck)
                if c.ctype & TYPE_NORMAL
                and c.crace == card.crace
                and c.cattr == card.cattr
                and c.clevel == card.clevel
            )
            rarity_count = max(rarity_count, 1)

        if rarity_count == 1:
            trait_scarcity_bonus = SCARCITY_UNIQUE_BONUS  # 唯一组合——无可替代的素材身份
        elif rarity_count <= 3:
            trait_scarcity_bonus = SCARCITY_RARE_BONUS  # 稀缺组合——替代品极少
        elif rarity_count <= 10:
            trait_scarcity_bonus = SCARCITY_UNCOMMON_BONUS  # 较常见但仍有局限性
        else:
            trait_scarcity_bonus = 0.0

        # 此bonus还需乘以D中对该组合的需求度
        demand_factor = count_cards_in_D_needing_combo(
            deck,
            race=card.crace,
            attribute=card.cattr,
            level=card.clevel,
            archetypes=card.carchetypes,
            card_name=card.cname
        ) / max(len(deck), 1)
        trait_synergy += trait_scarcity_bonus * demand_factor
    return trait_synergy
