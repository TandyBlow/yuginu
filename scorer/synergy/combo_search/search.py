"""synergy/combo_search/search.py — BFS combo 搜索入口（§8.2）。"""
import random
import time
from collections import deque
from typing import List, Tuple

from model.card import Card
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK

from .classify import _has_starter_in_hand
from .moves import _bfs_generate_moves
from .scoring import _calc_consistency, _calc_end_board_quality, _count_disruption
from .state import ComboPath, ComboSearchResult, GameState


def search_combos(
    deck: List[Card],
    card_db=None,
    max_depth: int = 8,
    max_states: int = 50000,
    timeout_ms: float = 1000.0,
    starter_ratio: float = 0.6,
) -> ComboSearchResult:
    """
    BFS搜索combo路径。
    多次抽样起手，汇总所有有效路径。

    spec §3.2 签名:
        search_combos(card_db, deck_D, max_depth=8, max_states=50000,
                      timeout_ms=1000.0, starter_ratio=0.6) -> ComboSearchResult
    为兼容现有调用，deck接受list[Card]对象而非list[str]。
    """
    start_time = time.time()
    max_depth_reached = 0
    total_states_explored = 0
    all_paths = []

    sample_count = max(1, int(starter_ratio * 10))  # starter_ratio 0.6 → 6次抽样

    for _ in range(sample_count):
        if time.time() - start_time > timeout_ms / 1000.0:
            break

        hand_names = random.sample([c.cname for c in deck], min(5, len(deck)))
        deck_names = [c.cname for c in deck if c.cname not in hand_names]
        extra_names = [c.cname for c in deck if c.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)]

        # 剪枝策略1：只考虑可检索的起手（至少含1张Starter）
        if not _has_starter_in_hand(hand_names, deck):
            continue

        initial = GameState(
            hand=hand_names,
            deck=deck_names,
            extra_deck=extra_names,
        )

        paths, explored, max_d = _bfs_search(
            initial, deck, max_depth, max_states, start_time, timeout_ms
        )
        total_states_explored += explored
        if max_d > max_depth_reached:
            max_depth_reached = max_d
        all_paths.extend(paths)

    timeout_reached = (time.time() - start_time > timeout_ms / 1000.0)

    return ComboSearchResult(
        paths=all_paths,
        max_depth_reached=max_depth_reached,
        states_explored=total_states_explored,
        timeout_reached=timeout_reached,
    )


def _bfs_search(
    initial: GameState, deck: List[Card],
    max_depth: int, max_states: int, start_time: float, timeout_ms: float,
) -> Tuple[List[ComboPath], int, int]:
    """BFS单次搜索，返回 (paths, states_explored, max_depth_reached)"""
    card_map = {c.cname: c for c in deck}
    visited = set()
    queue = deque()
    queue.append((initial, [], [initial], 0))
    visited.add(hash(initial))
    paths = []
    states_explored = 0
    max_depth_reached = 0

    while queue and states_explored < max_states:
        state, actions, states_history, depth = queue.popleft()
        states_explored += 1
        if depth > max_depth_reached:
            max_depth_reached = depth

        if time.time() - start_time > timeout_ms / 1000.0:
            break

        # 剪枝策略3：超过6张不同卡 → 剪枝（实战 combo 通常 ≤6 张卡参与）
        if len(set(a.split()[0] for a in actions)) > 6:
            continue

        # 终场判定: ≥2 有效阻抗
        disruption = _count_disruption(state, card_map)
        if disruption >= 2:
            paths.append(ComboPath(
                states=list(states_history),
                actions=list(actions),
                consistency=_calc_consistency(actions),
                end_board_score=_calc_end_board_quality(state, card_map, deck),
            ))
            continue

        if depth >= max_depth:
            continue

        for action, new_state in _bfs_generate_moves(state, card_map):
            h = hash(new_state)
            if h in visited:
                continue
            visited.add(h)
            queue.append((new_state, actions + [action], states_history + [new_state], depth + 1))

    return paths, states_explored, max_depth_reached
