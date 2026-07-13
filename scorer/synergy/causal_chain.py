"""
synergy/causal_chain.py — TI/TO 多层因果链搜索
§5.2-5.3: 从单步事件匹配升级为≥2步因果链条发现
"""

from typing import Optional
from model.card import Card, Effect, AtomEffect, TriggerCondition
from probability_tables import clamp


# 原子→事件的映射表
ATOM_TO_EVENT = {
    "SS_FROM_DECK": "ON_SPECIAL_SUMMON",
    "SS_FROM_GY": "ON_SPECIAL_SUMMON",
    "SS_FROM_HAND": "ON_SPECIAL_SUMMON",
    "SS_FROM_EXTRA_DECK": "ON_SPECIAL_SUMMON",
    "SS_SELF_FROM_HAND": "ON_SPECIAL_SUMMON",
    "SS_SELF_FROM_GY": "ON_SPECIAL_SUMMON",
    "SS_TOKEN": "ON_SPECIAL_SUMMON",
    "FUSION_SUMMON": "ON_FUSION_SUMMON",
    "SYNCHRO_SUMMON": "ON_SYNCHRO_SUMMON",
    "XYZ_SUMMON": "ON_XYZ_SUMMON",
    "LINK_SUMMON": "ON_LINK_SUMMON",
    "SS_RITUAL_FROM_HAND": "ON_RITUAL_SUMMON",
    "DESTROY": "ON_DESTROYED",
    "BANISH": "ON_BANISHED",
    "BANISH_FACEDOWN": "ON_BANISHED",
    "TRIBUTE": "ON_TRIBUTED",
    "SEND_TO_GY": "ON_SENT_TO_GY",
    "SPIN": "ON_RETURNED_TO_DECK",
    "SPIN_TO_BOTTOM": "ON_RETURNED_TO_DECK",
    "BOUNCE": "ON_RETURNED_TO_HAND",
    "SELF_RETURN_TO_HAND": "ON_RETURNED_TO_HAND",
    "LP_DAMAGE": "ON_EFFECT_DAMAGE",
    "LP_DAMAGE_EQUAL_TO_ATK": "ON_EFFECT_DAMAGE",
    "LP_RECOVER": "ON_LP_CHANGE",
    "DRAW_PURE": "ON_DRAW",
    "NEGATE_EFFECT_AND_DESTROY": "ON_OTHER_CARD_ACTIVATE",
    "NEGATE_EFFECT_ONLY": "ON_OTHER_CARD_ACTIVATE",
    "NEGATE_SUMMON": "ON_SPECIAL_SUMMON_ATTEMPT",
    "EQUIP_FROM_FIELD_TO_SELF": "ON_EQUIPPED",
    "EQUIP_TRANSFER": "ON_EQUIPPED",
    "ATTACK_LOCK_TARGET": "ON_ATTACK_DECLARED",
}

EVENT_TO_ATOMS = {}
for atom, event in ATOM_TO_EVENT.items():
    EVENT_TO_ATOMS.setdefault(event, []).append(atom)


def find_causal_chains(source_card: Card, target_card: Card,
                       max_depth: int = 3) -> list[list[tuple[str, str, str]]]:
    """
    搜索 source_card → ... → target_card 的因果链。
    
    返回: 链条列表，每条链条为 [(from_card, atom_type, to_card), ...]
    
    例: 太古的白石 →(SS_FROM_DECK)→ 青眼白龙 →(ON_SUMMON触发?)→ ...
    """
    chains = []
    _dfs_chain(source_card, target_card, [], set(), chains, max_depth)
    return chains


def _dfs_chain(current: Card, target: Card,
               path: list[tuple[str, str, str]],
               visited: set[str],
               chains: list,
               max_depth: int):
    """DFS搜索因果链"""
    if len(path) >= max_depth:
        return
    
    visited.add(current.name)
    
    for eff in current.effects:
        for atom in eff.atoms:
            at = atom.type or ""
            event = ATOM_TO_EVENT.get(at)
            if not event:
                continue
            
            # 查找：target中是否有监听此事件的effect
            for t_eff in target.effects:
                tc_name = t_eff.trigger_condition.name if hasattr(t_eff.trigger_condition, 'name') else ""
                if tc_name == event:
                    # 找到一条直达链
                    new_path = path + [(current.name, at, target.name)]
                    chains.append(new_path)
                    
                    # 继续深层搜索：target的产出是否能继续触发其他卡？
                    if len(new_path) < max_depth:
                        for t_atom in t_eff.atoms:
                            t_event = ATOM_TO_EVENT.get(t_atom.type or "")
                            if t_event:
                                # target的产出触发更远的目标
                                # (此处简化：仅记录不继续递归)
                                chains.append(new_path + [(target.name, t_atom.type or "", "(further)")])
    
    visited.discard(current.name)


def calculate_chain_bonus(card: Card, deck: list[Card], max_depth: int = 3) -> float:
    """
    计算C在D中的多层因果链bonus。
    直达链(1-hop): +0.3/条
    二步链(2-hop): +0.5/条
    三步链(3-hop): +0.7/条
    """
    bonus = 0.0
    chain_count = 0
    
    for other in deck:
        if other.name == card.name:
            continue
        
        # C → other (TO方向)
        chains_out = find_causal_chains(card, other, max_depth)
        for ch in chains_out:
            depth = len(ch)
            if depth == 1: bonus += 0.3
            elif depth == 2: bonus += 0.5
            elif depth >= 3: bonus += 0.7
            chain_count += 1
        
        # other → C (TI方向)
        chains_in = find_causal_chains(other, card, max_depth)
        for ch in chains_in:
            depth = len(ch)
            if depth == 1: bonus += 0.3
            elif depth == 2: bonus += 0.5
            elif depth >= 3: bonus += 0.7
            chain_count += 1
    
    # 同字段链条额外溢价
    for other in deck:
        if other.name == card.name: continue
        shared = card.archetypes & other.archetypes
        if shared:
            chains_out = find_causal_chains(card, other, 2)
            chains_in = find_causal_chains(other, card, 2)
            arch_chains = len(chains_out) + len(chains_in)
            bonus += arch_chains * 0.2  # 同字段链条额外价值
    
    return clamp(bonus, 0.0, 3.0)
