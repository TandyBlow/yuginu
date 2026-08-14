from model.card import get_trigger_condition

"""chains — 由 causal_chain.py 拆出"""

from typing import Optional, List
from dataclasses import dataclass, field

from model.card import Card, Effect, AtomEffect, TriggerCondition, ClosedLoop, LoopEdge, ROW_MAIN
from utils import clamp
from registry.atom_catalog import ATOM_TO_EVENTS

from .closed_loops import calculate_loop_bonus_per_card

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
    
    visited.add(current.cname)

    for eff in current.ceffects[ROW_MAIN]:
        for atom in eff.atoms:
            at = atom.type or ""
            event = ATOM_TO_EVENT.get(at)
            if not event:
                continue
            
            # 查找：target中是否有监听此事件的effect
            for t_eff in target.ceffects[ROW_MAIN]:
                tc_name = get_trigger_condition(t_eff).name if hasattr(get_trigger_condition(t_eff), 'name') else ""
                if tc_name == event:
                    # 找到一条直达链
                    new_path = path + [(current.cname, at, target.cname)]
                    chains.append(new_path)
                    
                    # 继续深层搜索：target的产出是否能继续触发其他卡？
                    if len(new_path) < max_depth:
                        for t_atom in t_eff.atoms:
                            t_event = ATOM_TO_EVENT.get(t_atom.type or "")
                            if t_event:
                                # target的产出触发更远的目标
                                # (此处简化：仅记录不继续递归)
                                chains.append(new_path + [(target.cname, t_atom.type or "", "(further)")])
    
    visited.discard(current.cname)


_per_card_loop_cache: dict[frozenset, dict[str, float]] = {}


def _get_loop_bonus_map(deck: list[Card]) -> dict[str, float]:
    """按卡组缓存 calculate_loop_bonus_per_card 结果（每卡组只算一次）"""
    key = frozenset(c.cname for c in deck)
    if key not in _per_card_loop_cache:
        _per_card_loop_cache[key] = calculate_loop_bonus_per_card(deck)
    return _per_card_loop_cache[key]


def calculate_chain_bonus(card: Card, deck: list[Card], max_depth: int = 3) -> float:
    """
    计算C在D中的闭环bonus（框架 §5.9 P54-ARCH-2）。

    §5.9.4: loop_bonus 加到每张环中卡的 SYN——反映"这张卡在闭环中占据
    不可替代的位置"。§5.9.5: loop_bonus 是增量（减去已由成对 TI/TO 捕获
    的部分），通过 calculate_loop_bonus_per_card 的 dedup_factor 实现。
    非环中卡返回 0。
    """
    loop_map = _get_loop_bonus_map(deck)
    return loop_map.get(card.cname, 0.0)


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
        return f"{card.cname}_ACTIVATED"
    return f"{card.cname}_IDLE"
