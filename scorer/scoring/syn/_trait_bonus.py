"""_trait_bonus — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)


from ._synergy_asymmetry import count_cards_in_D_needing_combo, calc_ability_tag_contradiction_penalty

def _trait_archetype_synergy_bonus(card, deck, D_size):
    # ==================== P38新增·archetype_synergy_bonus ====================
    # 字段归属赋予该卡可被字段检索卡触及、可作为字段限定素材使用的潜在价值
    archetype_synergy_bonus = 0.0
    if len(card.archetypes) > 0:
        for arch in card.archetypes:
            # 检查D中是否有卡能从卡组检索该字段的卡
            searcher_count = 0
            user_count = 0
            for X in deck:
                if X.name == card.name:
                    continue
                for eff in X.effects:
                    for atom in eff.atoms:
                        if atom.type and atom.type.startswith("SEARCH"):
                            for sg in (atom.scopes_groups or []):
                                for sc in sg:
                                    if getattr(sc, 'scope_type', None) == "ARCHETYPE" \
                                            and getattr(sc, 'value', None) == arch:
                                        searcher_count += 1
                                        break
                                else:
                                    continue
                                break
                        # 检查D中是否有卡的效果以该字段怪兽为对象/素材
                        if atom.type and atom.type in ("SS_FROM_DECK", "SS_FROM_GY", "RECOVER_TO_FIELD",
                                                       "RECOVER_TO_HAND", "DESTROY", "BOUNCE", "BANISH"):
                            for sg in (atom.scopes_groups or []):
                                for sc in sg:
                                    if getattr(sc, 'scope_type', None) == "ARCHETYPE" \
                                            and getattr(sc, 'value', None) == arch:
                                        user_count += 1
                                        break
                                else:
                                    continue
                                break
            if searcher_count + user_count > 0:
                archetype_synergy_bonus += 0.5  # 字段在D中确实有协同价值
            else:
                archetype_synergy_bonus += 0.15  # 字段存在于D外也有潜在价值（备牌/跨系列）
        archetype_synergy_bonus = min(1.5, archetype_synergy_bonus)
    return archetype_synergy_bonus


def _trait_apply_scarcity_bonus(card, deck, card_db, trait_synergy, D_size):
    # ==================== P38新增·trait_scarcity_bonus ====================
    if hasattr(card, 'monster_type') and card.monster_type is not None \
            and card.monster_type.name == "NORMAL":
        trait_scarcity_bonus = 0.0
        rarity_count = 999  # fallback: 不稀缺

        # 尝试从 card_db 查询稀有度（若可用）
        if card_db is not None:
            try:
                from database.card_search import CardSearchCriteria
                criteria = CardSearchCriteria(
                    race=card.race,
                    attribute=card.attribute,
                    level=card.level,
                    monster_type="NORMAL",
                )
                results = card_db.search_ids(criteria)
                rarity_count = len(results)
            except Exception:
                rarity_count = 999
        else:
            # 无可用的 card_db，根据deck估计
            rarity_count = sum(
                1 for c in deck
                if c.name != card.name
                and c.monster_type is not None
                and c.monster_type.name == "NORMAL"
                and c.race == card.race
                and c.attribute == card.attribute
                and c.level == card.level
            )
            rarity_count = max(rarity_count, 1)

        if rarity_count == 1:
            trait_scarcity_bonus = 1.0  # 唯一组合——无可替代的素材身份
        elif rarity_count <= 3:
            trait_scarcity_bonus = 0.5  # 稀缺组合——替代品极少
        elif rarity_count <= 10:
            trait_scarcity_bonus = 0.2  # 较常见但仍有局限性
        else:
            trait_scarcity_bonus = 0.0

        # 此bonus还需乘以D中对该组合的需求度
        demand_factor = count_cards_in_D_needing_combo(
            deck,
            race=card.race,
            attribute=card.attribute,
            level=card.level,
            archetypes=card.archetypes,
            card_name=card.name
        ) / max(len(deck), 1)
        trait_synergy += trait_scarcity_bonus * demand_factor
    return trait_synergy


def _trait_apply_ability_tag_penalty(card, deck, trait_synergy, tuner_overlap, D_size):
    # ==================== 能力标签矛盾惩罚（P17修复） ====================
    ability_tag_penalty = calc_ability_tag_contradiction_penalty(card, deck)
    if ability_tag_penalty < 1.0:
        tuner_part = tuner_overlap / max(D_size - 1, 1)
        ability_contribution = tuner_part
        trait_synergy = ability_contribution * ability_tag_penalty + (trait_synergy - ability_contribution)
    return trait_synergy
