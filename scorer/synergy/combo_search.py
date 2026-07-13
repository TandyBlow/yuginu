"""
synergy/combo_search.py — §8 Combo发现机制（因果图BFS搜索）
"""

from collections import deque
from dataclasses import dataclass, field
from typing import Optional
import random

from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect
from probability_tables import clamp


@dataclass
class GameState:
    """游戏状态快照"""
    hand: list[str] = field(default_factory=list)
    field_monsters: list[str] = field(default_factory=list)
    spell_trap_zone: list[str] = field(default_factory=list)
    gy: list[str] = field(default_factory=list)
    banished: list[str] = field(default_factory=list)
    deck: list[str] = field(default_factory=list)
    extra_deck: list[str] = field(default_factory=list)
    normal_summon_used: bool = False
    turn_count: int = 0

    def __hash__(self):
        return hash((
            tuple(sorted(self.hand)), tuple(sorted(self.field_monsters)),
            tuple(sorted(self.gy)), tuple(sorted(self.banished)),
            self.normal_summon_used, self.turn_count,
        ))


@dataclass
class ComboPath:
    """一条combo路径"""
    actions: list[str]
    consistency: float
    end_board_score: float


def search_combos(
    deck: list[Card],
    card_db=None,
    max_depth: int = 6,
    max_states: int = 20000,
    timeout_ms: float = 1000.0,
    sample_count: int = 5,
) -> list[ComboPath]:
    """
    BFS搜索combo路径。
    多次抽样起手，汇总所有有效路径。
    """
    import time
    start_time = time.time()
    all_paths = []

    for _ in range(sample_count):
        if time.time() - start_time > timeout_ms / 1000.0:
            break

        hand_names = random.sample([c.name for c in deck], min(5, len(deck)))
        deck_names = [c.name for c in deck if c.name not in hand_names]
        extra_names = [c.name for c in deck if c.monster_type in (
            MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
        )]

        initial = GameState(
            hand=hand_names,
            deck=deck_names,
            extra_deck=extra_names,
        )

        paths = _bfs_search(initial, deck, max_depth, max_states, start_time, timeout_ms)
        all_paths.extend(paths)

    return all_paths


def _bfs_search(
    initial: GameState, deck: list[Card],
    max_depth: int, max_states: int, start_time: float, timeout_ms: float,
) -> list[ComboPath]:
    """BFS单次搜索"""
    import time
    
    card_map = {c.name: c for c in deck}
    visited = set()
    queue = deque()
    queue.append((initial, [], 0))
    visited.add(hash(initial))
    paths = []
    states_explored = 0

    while queue and states_explored < max_states:
        state, actions, depth = queue.popleft()
        states_explored += 1

        if time.time() - start_time > timeout_ms / 1000.0:
            break

        # 终场判定: ≥2 阻抗
        disruption = _count_disruption(state, card_map)
        if disruption >= 2:
            paths.append(ComboPath(
                actions=list(actions),
                consistency=_calc_consistency(actions),
                end_board_score=min(disruption * 2.0, 10.0),
            ))
            continue

        if depth >= max_depth:
            continue

        for action, new_state in _generate_moves(state, card_map):
            h = hash(new_state)
            if h in visited:
                continue
            visited.add(h)
            queue.append((new_state, actions + [action], depth + 1))

    return paths


def _generate_moves(state: GameState, card_map: dict[str, Card]) -> list[tuple[str, 'GameState']]:
    """生成合法移动"""
    moves = []
    
    for name in state.hand:
        card = card_map.get(name)
        if not card:
            continue

        # 通常召唤
        if not state.normal_summon_used and card.card_type == CardType.MONSTER:
            level = card.level or 0
            if level <= 4:
                new_state = _clone_state(state)
                new_state.hand.remove(name)
                new_state.field_monsters.append(name)
                new_state.normal_summon_used = True
                moves.append((f"通常召唤 {name}", new_state))

        # 手卡发动效果（自身特召）
        for eff in card.effects:
            if eff.trigger_condition in (TriggerCondition.IGNITION_FROM_HAND, TriggerCondition.ON_ANY):
                ss_from_hand = any(a.type == "SS_SELF_FROM_HAND" for a in eff.atoms)
                if ss_from_hand:
                    new_state = _clone_state(state)
                    new_state.hand.remove(name)
                    new_state.field_monsters.append(name)
                    moves.append((f"{name} 自身特召", new_state))
                
                ss_from_deck = any(a.type == "SS_FROM_DECK" for a in eff.atoms)
                if ss_from_deck:
                    new_state = _clone_state(state)
                    new_state.hand.remove(name)
                    new_state.field_monsters.append(name)
                    # 模拟从卡组拖怪
                    if new_state.deck:
                        summoned = new_state.deck.pop(0)
                        new_state.field_monsters.append(summoned)
                    moves.append((f"{name} 从卡组特召", new_state))

    return moves


def _clone_state(s: GameState) -> GameState:
    return GameState(
        hand=list(s.hand), field_monsters=list(s.field_monsters),
        spell_trap_zone=list(s.spell_trap_zone), gy=list(s.gy),
        banished=list(s.banished), deck=list(s.deck),
        extra_deck=list(s.extra_deck),
        normal_summon_used=s.normal_summon_used, turn_count=s.turn_count,
    )


def _count_disruption(state: GameState, card_map: dict[str, Card]) -> int:
    """计算终场阻抗数"""
    count = 0
    for name in state.field_monsters + state.spell_trap_zone:
        card = card_map.get(name)
        if not card:
            continue
        for eff in card.effects:
            if eff.is_quick_effect or eff.spell_speed >= 2:
                has_disrupt = any(
                    a.type and (a.type.startswith("NEGATE") or a.type.startswith("LOCK") or
                                a.type in ("DESTROY", "BANISH"))
                    for a in eff.atoms
                )
                if has_disrupt:
                    count += 1
                    break
    return count


def _calc_consistency(actions: list[str]) -> float:
    """路径一致性 = Π(每步存活概率)"""
    c = 1.0
    interrupt_rate = 0.25  # 每步被手坑干扰概率
    unique_cards = len(set(a.split()[0] for a in actions[:3]))
    if unique_cards >= 3:
        c *= 0.35
    elif unique_cards >= 2:
        c *= 0.60
    for i in range(len(actions)):
        c *= (1.0 - interrupt_rate) ** min(i, 3)
    return clamp(c, 0.05, 1.0)


def combo_bonus_for_card(card_name: str, combo_paths: list[ComboPath]) -> float:
    """卡片在发现的combo路径中作为关键节点 → SYN bonus"""
    bonus = 0.0
    for path in combo_paths:
        if any(card_name in action for action in path.actions):
            bonus += path.consistency * path.end_board_score * 0.12
    return clamp(bonus, 0.0, 2.0)
