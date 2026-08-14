"""bfs — 由 causal_chain.py 拆出"""

from typing import Optional, List
from dataclasses import dataclass, field
from model.card import Card, AtomEffect, TriggerCondition, ClosedLoop, LoopEdge, ROW_MAIN, iter_effect_groups
from utils import clamp
from registry.atom_catalog import ATOM_TO_EVENTS

from .chains import _get_new_state
from .ti_match import check_ti_match, TiMatchResult

def bfs_causal_paths(start_card: Card, start_state: str, deck: list[Card],
                     max_depth: int = 6) -> list[list[tuple[Card, Card, 'TiMatchResult']]]:
    """
    P54-ARCH-2: 从 start_card 在 start_state 下出发，BFS搜索所有因果路径。
    每一步：card_i的effect产出事件 → 触发card_j的trigger_condition →
    card_j的effect产出下一个事件 → ...

    使用TI匹配表（§5.2 atom_matches_trigger → check_ti_match）判断卡间因果。

    Args:
        start_card: 起点卡片
        start_state: 起点资源状态（如 A_IN_GY, A_IN_BANISH, A_IN_HAND）
        deck: 卡组D
        max_depth: 最大搜索深度（默认6，含起点）

    Returns:
        路径列表，每条路径为 [(from_card, to_card, ti_match), ...]
        包含：普通路径 + 闭合环路径（回到 start_card）
    """
    all_paths: list[list[tuple[Card, Card, 'TiMatchResult']]] = []
    queue: list[tuple[Card, str, list[tuple[Card, Card, 'TiMatchResult']]]] = [
        (start_card, start_state, [])
    ]

    while queue and len(queue) < 10000:
        card, state, path = queue.pop(0)
        if len(path) >= max_depth:
            continue

        # 搜索D中所有可被card的事件触发的卡
        for other_card in deck:
            if other_card == card and len(path) > 0:
                continue  # 不回访（除了检测环闭合时）

            for _, atoms in iter_effect_groups(card, ROW_MAIN):
                for atom in atoms:
                    ti_match = check_ti_match(atom, other_card)
                    if ti_match and ti_match.probability > 0:
                        new_path = path + [(card, other_card, ti_match)]
                        if other_card == start_card:
                            all_paths.append(new_path)  # 找到环
                        else:
                            queue.append((
                                other_card,
                                _get_new_state(other_card, ti_match),
                                new_path,
                            ))

    return all_paths


def detect_closed_loops_in_deck(deck: list[Card]) -> list[ClosedLoop]:
    """
    P54-ARCH-2: 在D的因果图（§8.1）中检测所有闭合环。

    方法：对每张卡A，从A出发在TI因果图中做BFS，检查是否存在
    路径A → B₁ → B₂ → ... → Bₙ → A（回到A，且A的资源状态可恢复）。

    环的"可恢复性"要求：
    - 若A从墓地除外→链接回收→回卡组→再送墓→再除外，则A的初始状态（墓地）
      可通过环恢复→环闭合
    - 若A被cost除外且无回收路径回到可用状态，则环不闭合

    Returns:
        去重后的 ClosedLoop 列表
    """
    loops = []
    seen_loops: set[frozenset[str]] = set()

    for card_a in deck:
        # 尝试 A 的不同资源状态
        states = [f"{card_a.cname}_IN_GY", f"{card_a.cname}_IN_HAND", f"{card_a.cname}_IN_BANISH"]
        for state in states:
            all_paths = bfs_causal_paths(card_a, state, deck, max_depth=6)
            for path in all_paths:
                # path: [(from_card, to_card, ti_match), ...]
                # 闭环的最后一步 to_card == start_card
                if len(path) < 3:
                    continue
                last_from, last_to, last_ti = path[-1]
                if last_to == card_a:
                    # 收集环中所有卡片（去重保留顺序）
                    loop_cards = []
                    seen_names = set()
                    for from_c, to_c, _ in path:
                        if from_c.cname not in seen_names:
                            seen_names.add(from_c.cname)
                            loop_cards.append(from_c)

                    loop_key = frozenset(seen_names)
                    if loop_key in seen_loops:
                        continue
                    seen_loops.add(loop_key)

                    # 构建闭环边
                    loop_edges = []
                    for from_c, to_c, ti in path:
                        from_ct = from_c.card_type_name if from_c.ctype else "UNKNOWN"
                        to_ct = to_c.card_type_name if to_c.ctype else "UNKNOWN"
                        edge_type = f"TI_{from_ct}->{to_ct}"
                        loop_edges.append(LoopEdge(
                            from_card=from_c.cname,
                            to_card=to_c.cname,
                            edge_type=edge_type,
                            weight=ti.probability,
                        ))

                    total_value = sum(
                        sum(a.base_value or 0.0 for _, atoms in iter_effect_groups(c, ROW_MAIN) for a in atoms if not a.is_multiplier)
                        for c in loop_cards if hasattr(c, 'ceffects')
                    )

                    loop = ClosedLoop(
                        cards=loop_cards,
                        edges=loop_edges,
                        loop_length=len(path),
                        total_loop_value=total_value,
                        resource_conservation=0.6,
                        loop_stability=0.5,
                        is_closed=True
                    )
                    loops.append(loop)

    return loops


# ===== §5.9.2-5.9.3: check_ti_match / pairwise_ti / loop_bonus =====
