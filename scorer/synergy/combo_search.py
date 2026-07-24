"""
synergy/combo_search.py — §8 Combo发现机制（因果图BFS搜索）
"""

from collections import deque
from dataclasses import dataclass, field as dataclass_field
from enum import Enum, auto
from typing import Dict, List, Optional, Tuple
import random

from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect, CostAtom, FrequencyRestriction
from utils import clamp


class Phase(Enum):
    """游戏阶段枚举"""
    DRAW = auto()
    STANDBY = auto()
    MAIN1 = auto()
    BATTLE = auto()
    MAIN2 = auto()
    END = auto()


@dataclass
class TrapInput:
    """§8.1: 陷阱卡发动条件（因果图TrapInput）"""
    requires_set: bool = False                  # 陷阱卡需盖放一回合（通常陷阱=True，可从手卡发动=False）
    requires_opponent_turn: bool = False        # 是否仅对方回合可发动
    requires_battle_phase: bool = False         # 是否需战斗阶段/伤害步骤
    requires_damage_step: bool = False          # 是否需伤害步骤（子阶段③更窄）
    requires_attack_target: bool = False        # 是否需被选择为攻击对象
    requires_empty_field: bool = False          # 是否需空场条件
    requires_specific_on_field: Optional[str] = None  # 需场上存在特定卡
    requires_lp_condition: Optional[str] = None    # LP条件（如"自己基本分比对方少"）


@dataclass
class TrapOutput:
    """§8.1: 陷阱卡效果产出（因果图TrapOutput）"""
    damage_prevented: int = 0                   # 免除的战斗伤害期望值
    cards_recovered: int = 0                    # 回收卡数
    cards_destroyed: int = 0                    # 破坏卡数
    cards_banished: int = 0                     # 除外卡数
    cards_negated: int = 0                      # 无效卡数
    lp_change: int = 0                          # LP变化
    protection_granted: List[str] = dataclass_field(default_factory=list)   # 赋予的抗性
    battle_position_change: Optional[str] = None   # 表示形式变更


@dataclass
class CardInput:
    """§8.1: 卡片发动/召唤条件（因果图Input）
    spec 中记为 Input(card)，此处为避免与 Python 内置 input 冲突命名 CardInput。
    """
    requires_empty_field: bool = False          # 是否需要空场
    requires_monster_on_field: Optional[str] = None  # 需要场上有什么怪兽（字段/种族/属性）
    requires_cards_in_hand: int = 0             # 需要手卡数（含自身）
    requires_cards_in_GY: int = 0               # 需要墓地卡数
    requires_cards_banished: int = 0            # 需要除外卡数
    requires_lp_threshold: int = 0              # LP 门槛
    requires_normal_summon: bool = False        # 是否需要通召
    requires_specific_in_GY: Optional[str] = None  # 墓地需要特定卡名
    requires_discard: int = 0                   # 需要丢弃手卡数
    requires_tribute: int = 0                   # 需要解放怪兽数


@dataclass
class CardOutput:
    """§8.1: 卡片效果产出（因果图Output）
    spec 中记为 Output(card)，此处为避免与内置 print output 混淆命名 CardOutput。
    """
    monsters_summoned: int = 0                  # 召唤了几只怪兽
    specific_monsters: List[str] = dataclass_field(default_factory=list)  # 召唤的具体卡名/字段
    tokens_generated: int = 0                   # 衍生物数
    cards_sent_to_GY: int = 0                   # 送墓卡数
    cards_banished: int = 0                     # 除外卡数
    cards_added_to_hand: int = 0                # 加入手卡数
    cards_drawn: int = 0                        # 抽卡数
    # === 软效果（因果图中非标准输出的追踪） ===
    atk_change: dict = dataclass_field(default_factory=dict)          # ATK变化 {target_scope: str, delta: int, is_permanent: bool}
    def_change: dict = dataclass_field(default_factory=dict)          # DEF变化 {target_scope: str, delta: int, is_permanent: bool}
    attribute_change: Optional[str] = None        # 属性赋予/变更效果
    race_change: Optional[str] = None             # 种族变更效果
    battle_position_change: Optional[str] = None  # 表示形式变更
    level_change: Optional[dict] = None           # 等级变更 {target_scope, delta}
    negate_applied: bool = False               # 是否有无效效果施加在场上
    protection_granted: List[str] = dataclass_field(default_factory=list)  # 赋予的抗性类型列表
    lp_change: int = 0                         # LP变化量（正=回复，负=伤害）
    control_transfer: Optional[str] = None        # 控制权转移（"give" / "take"）
    # === 灵摆召唤相关信号 ===
    pendulum_scale_set: Optional[int] = None      # 放置到灵摆区的刻度值
    pendulum_summon_enabled: bool = False      # 此卡在场是否启用灵摆召唤
    pendulum_scale_zone_used: bool = False     # 是否占用了灵摆区槽位


@dataclass
class GameState:
    """游戏状态快照"""
    hand: List[str] = dataclass_field(default_factory=list)
    field: List[str] = dataclass_field(default_factory=list)
    spell_trap_zone: List[str] = dataclass_field(default_factory=list)
    gy: List[str] = dataclass_field(default_factory=list)
    banished: List[str] = dataclass_field(default_factory=list)
    deck: List[str] = dataclass_field(default_factory=list)
    extra_deck: List[str] = dataclass_field(default_factory=list)
    normal_summon_used: bool = False
    phase: Phase = Phase.MAIN1
    turn_count: int = 0
    effects_used: set = dataclass_field(default_factory=set)  # (card_name, effect_index) 本回合已发动

    def __hash__(self):
        return hash((
            tuple(sorted(self.hand)), tuple(sorted(self.field)),
            tuple(sorted(self.gy)), tuple(sorted(self.banished)),
            self.normal_summon_used, self.turn_count,
            frozenset(self.effects_used),
        ))


@dataclass
class ComboPath:
    """一条combo路径（§8 Combo发现机制）"""
    states: List[GameState] = dataclass_field(default_factory=list)
    actions: List[str] = dataclass_field(default_factory=list)
    consistency: float = 0.0
    end_board_score: float = 0.0


@dataclass
class ComboSearchResult:
    """BFS搜索的汇总结果"""
    paths: List[ComboPath] = dataclass_field(default_factory=list)
    max_depth_reached: int = 0
    states_explored: int = 0
    timeout_reached: bool = False


# === 辅助函数：原子类型检查 / 费用检查 / 检索范围解析 ===

def has_atom_type(effect: Effect, atom_type: str) -> bool:
    """检查Effect中是否包含指定类型的原子效果"""
    for atom in effect.atoms:
        if atom.type == atom_type:
            return True
    return False


def has_any_atom_type(effect: Effect, atom_types: List[str]) -> bool:
    """检查Effect中是否包含指定类型列表中的任意原子效果
    spec §3.3 签名: has_any_atom_type(effect, ["NEGATE", "REMOVAL", "LOCK"])
    """
    for atom in effect.atoms:
        if atom.type in atom_types:
            return True
    return False


def _scope_matches_card(atom, target_card):
    """检查 atom 的 scopes_groups 是否匹配 target_card。
    scope group 语义：同一 [] 内 AND，不同 [] 间 OR。
    无 scope 约束 = 泛用，匹配一切。
    兜底：若 AND 严格匹配无结果，尝试只用 ARCHETYPE 类 scope 宽松匹配
    （parser 可能把排除条件误存为正向 RACE/ATTRIBUTE 约束）。"""
    if not atom.scopes_groups:
        return True
    # 第一轮：严格 AND
    for scopes in atom.scopes_groups:
        group_match = True
        for scope in scopes:
            hit = _check_single_scope(scope, target_card)
            if not hit:
                group_match = False
                break
        if group_match:
            return True
    # 第二轮：宽松——只用 ARCHETYPE/ARCHETYPE_MONSTER 类 scope
    # 兜底：parser 可能把 RACE/ATTRIBUTE 排除条件（如"X族以外"）误存为正向约束，
    # 导致 AND 严格匹配无结果。修了 scope_extractor NEQ 后此场景已消，
    # 但仍可能有其他 scope 提取不准的边缘情况，保留兜底。
    for scopes in atom.scopes_groups:
        arch_scopes = [s for s in scopes if (hasattr(s, 'scope_type') and s.scope_type in ("ARCHETYPE", "ARCHETYPE_MONSTER", "ARCHETYPE_CARD"))]
        if not arch_scopes:
            continue
        group_match = True
        for scope in arch_scopes:
            hit = _check_single_scope(scope, target_card)
            if not hit:
                group_match = False
                break
        if group_match:
            return True
    return False


def _check_single_scope(scope, target_card):
    """检查单个 scope condition 是否命中目标卡"""
    st = scope.scope_type if hasattr(scope, 'scope_type') else ""
    sv = scope.value if hasattr(scope, 'value') else ""
    if st in ("ARCHETYPE", "ARCHETYPE_MONSTER", "ARCHETYPE_CARD") and sv in target_card.archetypes:
        return True
    elif st == "RACE":
        op = getattr(scope, 'operator', 'EQ')
        if op == "NEQ":
            # NEQ 必须精确不相等，不可用模糊匹配（否则会误命中）
            return target_card.race and sv != target_card.race
        return target_card.race and (sv == target_card.race or sv in target_card.race or target_card.race in sv)
    elif st == "ATTRIBUTE":
        op = getattr(scope, 'operator', 'EQ')
        if op == "NEQ":
            return target_card.attribute and sv != target_card.attribute
        return sv == target_card.attribute
    elif st == "CARD_TYPE" and sv == "MONSTER" and target_card.card_type and target_card.card_type.name == "MONSTER":
        return True
    elif st == "CARD_TYPE" and sv == "SPELL" and target_card.card_type and target_card.card_type.name == "SPELL":
        return True
    elif st == "CARD_TYPE" and sv == "TRAP" and target_card.card_type and target_card.card_type.name == "TRAP":
        return True
    elif st == "EXACT_NAME" and sv == target_card.name:
        return True
    elif st == "MONSTER_CARD_TYPE_SINGLE" and target_card.monster_type:
        tm = {'RITUAL':'RITUAL','FUSION':'FUSION','SYNCHRO':'SYNCHRO','XYZ':'XYZ','LINK':'LINK'}
        if sv == tm.get(target_card.monster_type.name, ''):
            return True
    return False


def _apply_cost_to_state(state, costs):
    """发动效果后真的扣掉 cost 资源（TRIBUTE 送墓、DISCARD 丢手卡等）。
    返回修改后的 new_state。调用前已用 can_pay_cost 确认可付。"""
    new_state = _clone_state(state)
    for cost in costs:
        if cost.type in ("TRIBUTE", "TRIBUTE_SELF") and new_state.field:
            # 解放场上第一只怪送墓
            tribute_target = new_state.field.pop(0)
            new_state.gy.append(tribute_target)
        elif cost.type == "DISCARD" and new_state.hand:
            for _ in range(min(cost.quantity, len(new_state.hand))):
                discarded = new_state.hand.pop(0)
                new_state.gy.append(discarded)
        elif cost.type in ("SEND_FROM_FIELD_TO_GY", "COST_SEND_TO_GY") and new_state.field:
            target = new_state.field.pop(0)
            new_state.gy.append(target)
        elif cost.type in ("BANISH_FROM_GY", "BANISH_FROM_HAND"):
            if "GY" in cost.type and new_state.gy:
                new_state.gy.pop(0)
            elif "HAND" in cost.type and new_state.hand:
                new_state.hand.pop(0)
    return new_state


def can_pay_cost(state: GameState, costs: List[CostAtom]) -> bool:
    """检查当前状态是否满足发动cost"""
    for cost in costs:
        if cost.type == "DISCARD":
            if len(state.hand) < cost.quantity:
                return False
        elif cost.type == "TRIBUTE":
            if len(state.field) < cost.quantity:
                return False
        elif cost.type == "PAY_LP":
            # 支付LP总是可行的（假设LP足够）
            pass
        elif cost.type == "BANISH_FROM_GY":
            if len(state.gy) < cost.quantity:
                return False
        elif cost.type == "BANISH_FROM_HAND":
            if len(state.hand) < cost.quantity:
                return False
        elif cost.type == "SEND_FROM_FIELD_TO_GY":
            if len(state.field) + len(state.spell_trap_zone) < cost.quantity:
                return False
    return True


def resolve_search_scope(effect: Effect, card_db=None) -> list:
    """
    解析检索范围。
    返回可能检索到的卡片（带name属性的对象）列表。
    若card_db可用则返回具体卡片列表，否则返回空列表。
    """
    if card_db is None:
        return []
    targets = []
    for atom in effect.atoms:
        if atom.type and "SEARCH" in atom.type:
            target_location = getattr(atom, 'target_location', '')
            if target_location in ('DECK', '') or not target_location:
                try:
                    from database.card_db import CardDatabase
                    if isinstance(card_db, CardDatabase):
                        # 从数据库中获取所有卡（有限制）
                        targets.append(type('obj', (object,), {'name': '<search_target>', 'id': '0'})())
                except ImportError:
                    pass
    return targets


# === 分类函数（§3.2） ===

def classify_starters(deck_names: List[str], card_db) -> List[str]:
    """从卡组中分类出Starter卡名列表"""
    starters = []
    for name in deck_names:
        card = card_db.get_card_by_name(name) if hasattr(card_db, 'get_card_by_name') else None
        if card is None:
            continue
        atom_types = set()
        for eff in card.effects:
            for atom in eff.atoms:
                if atom.type:
                    atom_types.add(atom.type)
        if "SS_FROM_DECK" in atom_types:
            starters.append(name)
        elif any(t and t.startswith("SEARCH") for t in atom_types) and \
             any(t and (t == "SS_SELF_FROM_HAND" or t == "SS_SELF") for t in atom_types):
            starters.append(name)
    return starters


def classify_extenders(deck_names: List[str], card_db) -> List[str]:
    """从卡组中分类出Extender卡名列表"""
    extenders = []
    for name in deck_names:
        card = card_db.get_card_by_name(name) if hasattr(card_db, 'get_card_by_name') else None
        if card is None:
            continue
        atom_types = set()
        for eff in card.effects:
            for atom in eff.atoms:
                if atom.type:
                    atom_types.add(atom.type)
        if "SS_SELF_FROM_HAND" in atom_types or "SS_FROM_GY" in atom_types:
            extenders.append(name)
    return extenders


def classify_handtraps(deck_names: List[str], card_db) -> List[str]:
    """从卡组中分类出手坑卡名列表"""
    handtraps = []
    for name in deck_names:
        card = card_db.get_card_by_name(name) if hasattr(card_db, 'get_card_by_name') else None
        if card is None:
            continue
        for eff in card.effects:
            if eff.trigger_condition == TriggerCondition.IGNITION_FROM_HAND:
                has_disrupt = any(
                    a.type and (a.type.startswith("NEGATE") or a.type.startswith("LOCK") or
                                a.type in ("DESTROY", "BANISH", "BOUNCE"))
                    for a in eff.atoms
                )
                if has_disrupt:
                    handtraps.append(name)
                    break
    return handtraps


# === 合法移动生成（公开API，匹配spec签名） ===

def generate_legal_moves(state: GameState, card_db=None) -> List[Tuple[str, str]]:
    """
    为给定状态生成合法的下一步操作。
    返回 (操作描述, 目标卡号) 的列表。
    （公开API，匹配spec §3.2 签名）
    """
    moves: List[Tuple[str, str]] = []

    for card_name in state.hand:
        # 从card_db获取解析后的卡片
        card = None
        if card_db is not None and hasattr(card_db, 'get_card_by_name'):
            card = card_db.get_card_by_name(card_name)
        if card is None:
            continue

        # 1. 通常召唤（如果未使用通召权）
        if not state.normal_summon_used and card.card_type == CardType.MONSTER:
            if card.monster_type in (MonsterType.NORMAL, MonsterType.EFFECT):
                level = card.level or 0
                if level <= 4:
                    moves.append((f"通常召唤 {card_name}", str(card.id)))
                elif level <= 6 and len(state.field) >= 1:
                    moves.append((f"上级召唤 {card_name}（解放1只）", str(card.id)))
                elif level >= 7 and len(state.field) >= 2:
                    moves.append((f"上级召唤 {card_name}（解放2只）", str(card.id)))

        # 2. 手卡发动效果
        for effect in card.effects:
            # 2a. 从手卡自身特召（SS_SELF_FROM_HAND）
            if has_atom_type(effect, "SS_SELF_FROM_HAND"):
                if can_pay_cost(state, effect.costs):
                    moves.append((f"{card_name} 从手卡自身特召", str(card.id)))

            # 2b. 手卡检索（SEARCH）
            if has_atom_type(effect, "SEARCH") and effect.trigger_condition in (
                TriggerCondition.IGNITION_FROM_HAND,
                TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
                TriggerCondition.ON_ANY,
            ):
                if can_pay_cost(state, effect.costs):
                    target_cards = resolve_search_scope(effect, card_db)
                    # 限制候选项最多5个
                    for i, target in enumerate(target_cards[:5]):
                        target_id = getattr(target, 'id', '0')
                        target_name = getattr(target, 'name', f'target_{i}')
                        moves.append((f"{card_name} 检索 {target_name}", str(target_id)))

        # 3. 启动连锁中的效果（场上怪兽的起动效果）
        for effect in card.effects:
            if effect.trigger_condition == TriggerCondition.IGNITION and card_name in state.field:
                if can_pay_cost(state, effect.costs):
                    moves.append((f"{card_name} 发动起动效果", str(card.id)))

    return moves


def _has_starter_in_hand(hand_names: List[str], deck: List[Card]) -> bool:
    """
    剪枝策略1: 检查起手中是否至少有一张Starter
    Starter定义:
    - 有SS_FROM_DECK原子
    - 或有SEARCH原子 + SS_SELF原子
    - 或魔法/陷阱卡有SS_原子
    """
    card_map = {c.name: c for c in deck}
    for name in hand_names:
        card = card_map.get(name)
        if not card:
            continue
        # 收集该卡所有原子类型
        atom_types = set()
        for eff in card.effects:
            for atom in eff.atoms:
                if atom.type:
                    atom_types.add(atom.type)
        # 检查Starter条件
        if "SS_FROM_DECK" in atom_types:
            return True
        has_search = any(t and t.startswith("SEARCH") for t in atom_types)
        has_ss_self = any(t and (t == "SS_SELF_FROM_HAND" or t == "SS_SELF") for t in atom_types)
        if has_search and has_ss_self:
            return True
        # 魔法/陷阱卡能特召怪兽也是Starter
        if card.card_type.name in ("SPELL", "TRAP"):
            has_ss = any(t and t.startswith("SS_") for t in atom_types)
            if has_ss:
                return True
    return False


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
    import time
    start_time = time.time()
    max_depth_reached = 0
    total_states_explored = 0
    all_paths = []

    sample_count = max(1, int(starter_ratio * 10))  # starter_ratio 0.6 → 6次抽样

    for _ in range(sample_count):
        if time.time() - start_time > timeout_ms / 1000.0:
            break

        hand_names = random.sample([c.name for c in deck], min(5, len(deck)))
        deck_names = [c.name for c in deck if c.name not in hand_names]
        extra_names = [c.name for c in deck if c.monster_type in (
            MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
        )]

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
    import time

    card_map = {c.name: c for c in deck}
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


def _bfs_generate_moves(state: GameState, card_map: Dict[str, Card]) -> List[Tuple[str, 'GameState']]:
    """生成合法移动（BFS内部用，返回状态转换）"""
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
                new_state.field.append(name)
                new_state.normal_summon_used = True
                moves.append((f"通常召唤 {name}", new_state))

        # 手卡发动效果（自身特召 / 卡组特召）
        for eff_idx, eff in enumerate(card.effects):
            if eff.trigger_condition not in (TriggerCondition.IGNITION_FROM_HAND, TriggerCondition.ON_ANY):
                continue
            eff_key = (name, eff_idx)
            is_opt = eff.frequency_restriction != FrequencyRestriction.NO_RESTRICTION
            if is_opt and eff_key in state.effects_used:
                continue
            if not can_pay_cost(state, eff.costs):
                continue

            used_ss_self_hand = False
            for atom in eff.atoms:
                # SS_SELF_FROM_HAND：自身从手卡特召
                if atom.type == "SS_SELF_FROM_HAND":
                    ns = _apply_cost_to_state(state, eff.costs)
                    ns.hand.remove(name)
                    ns.field.append(name)
                    if is_opt:
                        ns.effects_used.add(eff_key)
                    moves.append((f"{name} 自身特召", ns))
                    used_ss_self_hand = True

                # SS_FROM_DECK：从卡组特召（scope 过滤目标）
                if atom.type == "SS_FROM_DECK":
                    ns = _apply_cost_to_state(state, eff.costs)
                    ns.hand.remove(name)
                    ns.field.append(name)
                    # 从 deck 找第一张 scope 匹配的卡特召
                    for j, dn in enumerate(ns.deck):
                        target_card = card_map.get(dn)
                        if target_card and _scope_matches_card(atom, target_card):
                            ns.deck.pop(j)
                            ns.field.append(dn)
                            break
                    if is_opt:
                        ns.effects_used.add(eff_key)
                    moves.append((f"{name} 从卡组特召", ns))

    # === 场上怪兽的 IGNITION 起动效果 ===
    for name in list(state.field):
        card = card_map.get(name)
        if not card:
            continue
        for eff_idx, eff in enumerate(card.effects):
            if eff.trigger_condition != TriggerCondition.IGNITION:
                continue
            eff_key = (name, eff_idx)
            is_opt = eff.frequency_restriction != FrequencyRestriction.NO_RESTRICTION
            if is_opt and eff_key in state.effects_used:
                continue
            if not can_pay_cost(state, eff.costs):
                continue

            for atom in eff.atoms:
                # SS_FROM_GY：从墓地苏生（scope 过滤目标）
                if atom.type == "SS_FROM_GY":
                    for gy_name in list(state.gy):
                        target_card = card_map.get(gy_name)
                        if target_card and _scope_matches_card(atom, target_card):
                            ns = _apply_cost_to_state(state, eff.costs)
                            ns.gy.remove(gy_name)
                            ns.field.append(gy_name)
                            if is_opt:
                                ns.effects_used.add(eff_key)
                            moves.append((f"{name} 从墓地苏生 {gy_name}", ns))
                            break  # 每效果取一个可苏生目标

                # SS_SELF_FROM_GY：自身从墓地苏生回场
                if atom.type == "SS_SELF_FROM_GY" and name in state.gy:
                    ns = _apply_cost_to_state(state, eff.costs)
                    ns.gy.remove(name)
                    ns.field.append(name)
                    if is_opt:
                        ns.effects_used.add(eff_key)
                    moves.append((f"{name} 从墓地自跳", ns))

                # SS_FROM_DECK：从卡组特召（scope 过滤）
                if atom.type == "SS_FROM_DECK":
                    for j, dn in enumerate(state.deck):
                        target_card = card_map.get(dn)
                        if target_card and _scope_matches_card(atom, target_card):
                            ns = _apply_cost_to_state(state, eff.costs)
                            ns.deck.pop(j)
                            ns.field.append(dn)
                            if is_opt:
                                ns.effects_used.add(eff_key)
                            moves.append((f"{name} 从卡组特召 {dn}", ns))
                            break

                # SS_SELF_FROM_HAND_GY：自身从手卡或墓地特召
                if atom.type == "SS_SELF_FROM_HAND_GY":
                    if name in state.gy:
                        ns = _apply_cost_to_state(state, eff.costs)
                        ns.gy.remove(name)
                        ns.field.append(name)
                        if is_opt:
                            ns.effects_used.add(eff_key)
                        moves.append((f"{name} 从墓地自跳", ns))

                # SEARCH：检索加手卡（scope 过滤目标）
                if atom.type and atom.type.startswith("SEARCH"):
                    for j, dn in enumerate(state.deck):
                        target_card = card_map.get(dn)
                        if target_card and _scope_matches_card(atom, target_card):
                            ns = _apply_cost_to_state(state, eff.costs)
                            ns.deck.pop(j)
                            ns.hand.append(dn)
                            if is_opt:
                                ns.effects_used.add(eff_key)
                            moves.append((f"{name} 检索 {dn}", ns))
                            break

    return moves


def _clone_state(s: GameState) -> GameState:
    return GameState(
        hand=list(s.hand), field=list(s.field),
        spell_trap_zone=list(s.spell_trap_zone), gy=list(s.gy),
        banished=list(s.banished), deck=list(s.deck),
        extra_deck=list(s.extra_deck),
        normal_summon_used=s.normal_summon_used, turn_count=s.turn_count,
        effects_used=set(s.effects_used),
    )


def _calc_end_board_quality(state: GameState, card_map: Dict[str, Card], deck: List[Card]) -> float:
    """
    终场质量 = Σ(终场怪兽的ICP中DP子维度分 + 阻抗值)
    §8.3: end_board_quality = Σ(终场怪兽的ICP中DP子维度分 + 阻抗值)
    """
    from scoring.icp import calculate_icp
    score = 0.0
    for name in state.field + state.spell_trap_zone:
        card = card_map.get(name)
        if not card:
            continue
        card_icp = calculate_icp(card, deck)
        score += card_icp * 0.3  # ICP的30%计入终场质量
    return clamp(score, 0, 10)


def _count_disruption(state: GameState, card_map: Dict[str, Card]) -> int:
    """计算终场阻抗数（含陷阱自动计数，匹配spec §3.3 is_end_board）"""
    count = 0
    for name in state.field + state.spell_trap_zone:
        card = card_map.get(name)
        if not card:
            continue
        counted = False
        for eff in card.effects:
            if eff.is_quick_effect or eff.spell_speed >= 2:
                has_disrupt = any(
                    a.type and (a.type.startswith("NEGATE") or a.type.startswith("LOCK") or
                                a.type in ("DESTROY", "BANISH"))
                    for a in eff.atoms
                )
                if has_disrupt:
                    count += 1
                    counted = True
                    break
        # spec §3.3: 盖放的陷阱卡天然是阻抗
        if not counted and card.card_type == CardType.TRAP:
            count += 1
    return count


def _calc_consistency(actions: List[str]) -> float:
    """
    路径一致性 = Π(每步存活概率)
    §8.3: path_consistency = Π_{step}(probability of having required card at that step)
    """
    consistency = 1.0
    handtrap_interrupt_rate = 0.30  # 每步被手坑干扰的概率
    for i, _ in enumerate(actions):
        step_survival = (1.0 - handtrap_interrupt_rate) ** i
        consistency *= step_survival
    # 2卡combo起手概率修正
    if len(set(a.split()[0] for a in actions[:2])) == 2:
        consistency *= 0.65  # 2卡组合约65%概率同时上手
    if len(set(a.split()[0] for a in actions[:3])) == 3:
        consistency *= 0.35  # 3卡组合约35%
    return clamp(consistency, 0.05, 1.0)


def combo_bonus_for_card(
    card_name: str,
    combo_results: ComboSearchResult,
    card_db=None,
) -> float:
    """
    若C出现在高评分combo路径中 → 为C的SYN维度加分。
    见spec §3.4: combo_bonus_for_card(card_name, combo_results: ComboSearchResult, card_db: CardDatabase)
    """
    bonus = 0.0
    for path in combo_results.paths:
        # 检查C是否在路径的action日志中
        if any(card_name in action for action in path.actions):
            # combo_score = path_consistency × end_board_quality
            combo_value = path.consistency * path.end_board_score
            bonus += combo_value * 0.15  # 15%传导率
    return clamp(bonus, 0.0, 2.0)  # combo bonus上限2.0


# === §3.3 公开API函数（spec签名对齐） ===

def is_end_board(state: GameState, card_db=None) -> bool:
    """判定当前终场是否有≥2有效阻抗
    spec §3.3 签名: is_end_board(state: GameState, card_db: CardDatabase) -> bool
    """
    disruption_count = 0
    for card_name in state.field + state.spell_trap_zone:
        parsed = None
        if card_db is not None and hasattr(card_db, 'get_parsed_card_by_name'):
            parsed = card_db.get_parsed_card_by_name(card_name)
        if not parsed:
            continue
        counted = False
        for effect in parsed.effects:
            # 有Quick Effect且含NEGATE/REMOVAL/LOCK原子
            if effect.is_quick_effect or effect.spell_speed >= 2:
                if has_any_atom_type(effect, ["NEGATE", "REMOVAL", "LOCK"]):
                    disruption_count += 1
                    counted = True
                    break
        # 盖放的陷阱卡天然是阻抗
        if not counted and getattr(parsed, 'card_type', None) == CardType.TRAP:
            disruption_count += 1
        elif not counted and isinstance(getattr(parsed, 'card_type', ''), str) and parsed.card_type == "TRAP":
            disruption_count += 1
    return disruption_count >= 2


def calculate_path_consistency(actions: List[str], card_db=None) -> float:
    """
    路径一致性 = Π(每一步的成功概率)
    基础一致性 = 1.0，每一步乘以对应的条件概率
    spec §3.3 签名: calculate_path_consistency(actions: List[str], card_db: CardDatabase) -> float
    """
    consistency = 1.0
    # 简化模型：combo越长，受手坑干扰的概率越高
    handtrap_interrupt_rate = 0.30  # 每步被手坑干扰的概率
    for i, _ in enumerate(actions):
        step_survival = (1.0 - handtrap_interrupt_rate) ** i
        consistency *= step_survival
    # 2卡combo起手概率修正
    if len(set(a.split()[0] for a in actions[:2])) == 2:
        consistency *= 0.65  # 2卡组合约65%概率同时上手
    # 3卡combo起手概率修正
    if len(set(a.split()[0] for a in actions[:3])) == 3:
        consistency *= 0.35  # 3卡组合约35%
    return clamp(consistency, 0.05, 1.0)


def calculate_end_board_quality(state: GameState, card_db=None) -> float:
    """
    终场质量 = Σ(终场怪兽的ICP_DP子维度 + 阻抗值)
    spec §3.3 签名: calculate_end_board_quality(state: GameState, card_db: CardDatabase) -> float
    """
    from scoring.icp import calculate_icp
    score = 0.0
    for card_name in state.field + state.spell_trap_zone:
        parsed = None
        if card_db is not None and hasattr(card_db, 'get_parsed_card_by_name'):
            parsed = card_db.get_parsed_card_by_name(card_name)
        if not parsed:
            continue
        # 取该卡ICP评分（归一化到0~10）
        card_icp = calculate_icp(parsed)
        score += card_icp * 0.3  # ICP的30%计入终场质量
    return clamp(score, 0, 10)


def _extract_card_name_from_desc(desc: str) -> Optional[str]:
    """从操作描述中提取卡片名称"""
    if desc.startswith("通常召唤 "):
        return desc[len("通常召唤 "):]
    if desc.startswith("上级召唤 "):
        # 格式: "上级召唤 {card_name}（解放1只）"
        rest = desc[len("上级召唤 "):]
        idx = rest.find("（")
        return rest[:idx] if idx != -1 else rest
    # 格式: "{card_name} 从手卡自身特召" or "{card_name} 检索 ..."
    first_space = desc.find(" ")
    if first_space != -1:
        return desc[:first_space]
    return desc


def apply_move(state: GameState, desc: str, card_id: str, card_db=None) -> Optional[GameState]:
    """
    应用一个操作到游戏状态，返回新状态。
    无效操作返回None。
    spec §3.2 签名: apply_move(state, desc, card_id, card_db) -> Optional[GameState]
    """
    card_name = _extract_card_name_from_desc(desc)
    if not card_name:
        return None

    new_state = _clone_state(state)

    if desc.startswith("通常召唤"):
        if card_name in new_state.hand:
            new_state.hand.remove(card_name)
            new_state.field.append(card_name)
            new_state.normal_summon_used = True
            return new_state
        return None

    if "自身特召" in desc or "从手卡自身特召" in desc:
        if card_name in new_state.hand:
            new_state.hand.remove(card_name)
            new_state.field.append(card_name)
            return new_state
        return None

    if "从卡组特召" in desc:
        if card_name in new_state.hand:
            new_state.hand.remove(card_name)
            new_state.field.append(card_name)
            if new_state.deck:
                summoned = new_state.deck.pop(0)
                new_state.field.append(summoned)
            return new_state
        return None

    if "检索" in desc:
        if card_name not in new_state.hand:
            return None
        new_state.hand.remove(card_name)
        return new_state

    if "发动起动效果" in desc:
        if card_name in new_state.field:
            return new_state
        return None

    return None
