"""chains — 由 causal_chain.py 拆出"""

from typing import Optional, List
from dataclasses import dataclass, field
from model.card import Card, Effect, AtomEffect, TriggerCondition, ClosedLoop, LoopEdge
from utils import clamp
from registry.atom_catalog import ATOM_TO_EVENTS

from .closed_loops import detect_closed_loops

ATOM_TO_EVENT: dict[str, str] = {
    k: v[0] for k, v in ATOM_TO_EVENTS.items() if v
}


EVENT_TO_ATOMS: dict[str, list[str]] = {}
for atom, events in ATOM_TO_EVENTS.items():
    for event in events:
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
    P54-ARCH-2: 闭合环检测loop_bonus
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
            bonus += arch_chains * 0.2
    
    # P54-ARCH-2: 闭合环检测
    loop_bonus = detect_closed_loops(card, deck)
    bonus += loop_bonus
    
    return clamp(bonus, 0.0, 3.0)


# ===== P54-ARCH-2: 资源循环闭合环检测 =====


def _get_new_state(card: Card, ti_match: 'TiMatchResult') -> str:
    """根据TI匹配结果推断目标卡的新资源状态（§5.9.2 bfs_causal_paths使用）

    Args:
        card: 被触发的卡片
        ti_match: TI匹配结果（含概率信息）

    Returns:
        资源状态字符串（如 CARD_IN_GY, CARD_ACTIVATED 等）
    """
    if ti_match and ti_match.is_match:
        return f"{card.name}_ACTIVATED"
    return f"{card.name}_IDLE"
