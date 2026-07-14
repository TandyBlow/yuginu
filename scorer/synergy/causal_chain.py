"""
synergy/causal_chain.py — TI/TO 多层因果链搜索
§5.2-5.3: 从单步事件匹配升级为≥2步因果链条发现
"""

from typing import Optional, List
from dataclasses import dataclass, field
from model.card import Card, Effect, AtomEffect, TriggerCondition, ClosedLoop, LoopEdge
from utils import clamp
from registry.atom_catalog import ATOM_TO_EVENTS


# 单事件映射（causal_chain 使用首事件）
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

def detect_closed_loops(card: Card, deck: list[Card]) -> float:
    """
    在SYN因果图中搜索有向闭环。
    A产出事件E₁→触发B→B产出事件E₂→触发C→C产出事件E₃→触发A
    环长≥3张不同卡，环中每步TI匹配概率>0
    
    P56-FIX-3: 跨卡片类型闭环检测增强（怪兽↔魔法/陷阱）
    P57-ARCH-4: 灵摆资源闭环检测增强（EXTRA_DECK节点）
    """
    # 构建因果图
    graph: dict[str, set[str]] = {}  # card_name -> set of triggered card names
    card_types: dict[str, str] = {}  # card_name -> "MONSTER" / "SPELL" / "TRAP" / "PENDULUM"
    # P56-FIX-3: loop_edge types: record which edge types exist
    loop_edges: dict[tuple[str, str], str] = {}  # (from, to) -> edge_type
    
    for c in deck:
        graph.setdefault(c.name, set())
        ct = "MONSTER"
        if c.card_type.name == "SPELL":
            ct = "SPELL"
        elif c.card_type.name == "TRAP":
            ct = "TRAP"
        # P57-ARCH-4: 灵摆标记
        if c.pendulum_scale is not None:
            ct = "PENDULUM"
        card_types[c.name] = ct
        
        for eff in c.effects:
            for atom in eff.atoms:
                events = ATOM_TO_EVENTS.get(atom.type or "", [])
                for event in events:
                    # 查找D中监听此事件的其他卡
                    for other in deck:
                        if other.name == c.name:
                            continue
                        for o_eff in other.effects:
                            tc_name = o_eff.trigger_condition.name if hasattr(o_eff.trigger_condition, 'name') else ""
                            if tc_name == event:
                                graph[c.name].add(other.name)
                                # P56-FIX-3: classify loop edge type
                                from_ct = card_types.get(c.name, "MONSTER")
                                to_ct = card_types.get(other.name, "MONSTER")
                                edge_type = f"TI_{from_ct}->{to_ct}"
                                loop_edges[(c.name, other.name)] = edge_type
        
        # P56-FIX-3(b): 魔陷→怪兽的回收路径检测
        # 若C怪兽的effect含RETURN_TO_DECK（source_location=GY, scope=EXACT_NAME+SPELL）
        # 则C能将指定魔法卡从墓地回收→形成"魔法卡进墓地→C回收魔法卡"跨类型闭环
        for eff in c.effects:
            for atom in eff.atoms:
                if atom.type in ("RECOVER_TO_DECK", "RECOVER_TO_HAND", "RECOVER_TO_FIELD"):
                    for scopes in atom.scopes_groups:
                        for scope in scopes:
                            if scope.scope_type == "EXACT_NAME":
                                # 检查被回收的卡是否为魔陷
                                target_name = scope.value
                                for other in deck:
                                    if other.name == target_name and other.card_type.name in ("SPELL", "TRAP"):
                                        # 怪兽→魔陷的回收路径
                                        graph[c.name].add(other.name)
                                        loop_edges[(c.name, other.name)] = "TI_MONSTER->SPELL"
        
        # P56-FIX-3(a): 魔法/陷阱卡使用后进墓地产生事件
        # SPELL_ACTIVATED_IN_GY / TRAP_ACTIVATED_IN_GY
        if c.card_type.name in ("SPELL", "TRAP"):
            # 魔法/陷阱卡使用后进墓地→可作为D中怪兽的ON_*触发条件目标
            spell_trap_events = []
            if c.card_type.name == "SPELL":
                spell_trap_events.append("SPELL_ACTIVATED_IN_GY")
                # 特定类型魔法的细化
                if c.spell_type and c.spell_type.name in ("NORMAL", "QUICKPLAY", "RITUAL"):
                    spell_trap_events.append("ON_SENT_TO_GY")  # 通常/速攻/仪式魔法使用后进墓
            elif c.card_type.name == "TRAP":
                spell_trap_events.append("TRAP_ACTIVATED_IN_GY")
                if c.trap_type and c.trap_type.name in ("NORMAL", "COUNTER"):
                    spell_trap_events.append("ON_SENT_TO_GY")  # 通常/反击陷阱使用后进墓
            
            for sp_event in spell_trap_events:
                for other in deck:
                    if other.name == c.name:
                        continue
                    for o_eff in other.effects:
                        tc_name = o_eff.trigger_condition.name if hasattr(o_eff.trigger_condition, 'name') else ""
                        if tc_name == sp_event or tc_name == "ON_ANY":
                            graph[c.name].add(other.name)
                            loop_edges[(c.name, other.name)] = f"TI_{ct}->{card_types.get(other.name, 'MONSTER')}"
    
    # P57-ARCH-4: 灵摆怪兽的额外卡组闭环
    # pendulum_loop_stability评估上下文
    pendulum_density = sum(1 for c2 in deck if c2.pendulum_scale is not None) / max(len(deck), 1)
    for c in deck:
        if c.pendulum_scale is not None:
            # 灵摆怪兽从场上破坏→去额外卡组（非墓地）
            # →通过灵摆召唤回场上→形成EXTRA_DECK闭环
            graph.setdefault(c.name + "@EXTRA", set())
            graph[c.name].add(c.name + "@EXTRA")  # TI_MONSTER→EXTRA_DECK
            loop_edges[(c.name, c.name + "@EXTRA")] = "TI_MONSTER->EXTRA_DECK"
            # P57-ARCH-4: PENDULUM_PLACEMENT→PENDULUM_ZONE边
            graph.setdefault(c.name + "@PENDULUM_ZONE", set())
            graph[c.name].add(c.name + "@PENDULUM_ZONE")  # TI_MONSTER→PENDULUM_ZONE
            loop_edges[(c.name, c.name + "@PENDULUM_ZONE")] = "TI_MONSTER->PENDULUM_ZONE"
            # 灵摆区自毁→去额外卡组
            graph[c.name + "@PENDULUM_ZONE"].add(c.name + "@EXTRA")  # TI_PENDULUM_ZONE→EXTRA_DECK
            loop_edges[(c.name + "@PENDULUM_ZONE", c.name + "@EXTRA")] = "TI_PENDULUM_ZONE->EXTRA_DECK"
            if any(other.pendulum_scale is not None for other in deck if other.name != c.name):
                graph[c.name + "@EXTRA"].add(c.name)  # TI_EXTRA_DECK→MONSTER（灵摆召唤）
                loop_edges[(c.name + "@EXTRA", c.name)] = "TI_EXTRA_DECK->MONSTER"
    
    # P57-ARCH-4: pendulum_loop_stability评估
    pendulum_stability = _evaluate_pendulum_loop_stability(deck)
    
    # DFS搜索≥3张卡的有向闭环
    total_loop_bonus = 0.0
    all_cards = list(graph.keys())
    
    for start in all_cards:
        loops = _find_all_cycles(graph, start, set(), [], start, 3)
        for loop in loops:
            if len(loop) >= 3:
                loop_value = 0.0
                # 环中每张卡的位置溢价
                loop_value += 2.0 * 0.3  # 环总价值×0.3/环长
                # 环闭合bonus
                loop_value += 2.0 * 0.15  # 环总价值×0.15
                
                # P56-FIX-3: 跨类型环路额外bonus
                types_in_loop = {card_types.get(n.split("@")[0], "MONSTER") for n in loop}
                if len(types_in_loop) >= 2:
                    loop_value += loop_value * 0.10  # cross_type_loop_bonus
                
                # P56-FIX-3(c): loop_edge types check — 需要含至少1种跨类型边
                edge_types_in_loop: set[str] = set()
                for i in range(len(loop)):
                    from_node = loop[i]
                    to_node = loop[(i + 1) % len(loop)]
                    from_base = from_node.split("@")[0]
                    to_base = to_node.split("@")[0]
                    if (from_base, to_base) in loop_edges:
                        edge_types_in_loop.add(loop_edges[(from_base, to_base)])
                    elif (from_base, to_node) in loop_edges:  # also check with @ suffix
                        edge_types_in_loop.add(loop_edges[(from_base, to_node)])
                    # P57-ARCH-4: also check full node names (for EXTRA/PENDULUM_ZONE edges)
                    if (from_node, to_node) in loop_edges:
                        edge_types_in_loop.add(loop_edges[(from_node, to_node)])
                    elif (from_node, to_base) in loop_edges:
                        edge_types_in_loop.add(loop_edges[(from_node, to_base)])
                # cross_type_loop_bonus requires at least 1 cross-type edge
                has_cross_type_edge = any(
                    "MONSTER->SPELL" in e or "SPELL->MONSTER" in e or 
                    "MONSTER->TRAP" in e or "TRAP->MONSTER" in e or
                    "SPELL->TRAP" in e or "TRAP->SPELL" in e or
                    "PENDULUM->SPELL" in e or "PENDULUM->TRAP" in e or
                    # P57-ARCH-4: EXTRA_DECK / PENDULUM_ZONE跨区域边
                    "EXTRA_DECK" in e or "PENDULUM_ZONE" in e
                    for e in edge_types_in_loop
                )
                if has_cross_type_edge and len(types_in_loop) < 2:
                    # Force cross-type bonus when there are cross-type edges
                    loop_value += loop_value * 0.10
                
                # P57-ARCH-4: 跨区域环路额外bonus
                if any("@EXTRA" in n for n in loop):
                    loop_value += loop_value * 0.20 * pendulum_stability  # cross_zone_loop_bonus × stability
                
                total_loop_bonus += loop_value
    
    return min(total_loop_bonus, 1.5)


def _evaluate_pendulum_loop_stability(deck: list[Card]) -> float:
    """P57-ARCH-4: 评估灵摆资源闭环的稳定性
    
    三个子因素：
    (a) 另一刻度的可用性——D中灵摆卡密度
    (b) 对手去除灵摆刻度的威胁——基于环境S/T去除密度
    (c) EX区的可用性——取决于是否有链接怪兽解锁额外怪兽区
    
    返回: stability ∈ [0.3, 1.0]
    """
    pendulum_cards = [c for c in deck if c.pendulum_scale is not None]
    n_pend = len(pendulum_cards)
    n_total = max(len(deck), 1)
    
    # (a) 另一刻度的可用性：D中灵摆卡密度
    # 至少2张灵摆卡才能形成完整刻度→需要密度≥10%才有合理可用性
    density = n_pend / n_total
    if n_pend < 2:
        scale_availability = 0.0  # 无法形成双刻度
    else:
        scale_availability = min(density * 10.0, 1.0)  # 10%密度=1.0，线性缩放
    
    # (b) 对手去除灵摆刻度的威胁
    # 基于D中对手的S/T去除密度估算（典型环境S/T去除密度≈0.3）
    # 此处在离线评估中使用保守默认值，在线评估可从环境数据获取
    opponent_st_removal_threat = 0.30  # 默认对手S/T去除密度
    # 灵摆刻度存活概率：越低threat→越低稳定性
    scale_survival = 1.0 - opponent_st_removal_threat * 0.8  # S/T去除主要威胁
    scale_survival = max(scale_survival, 0.40)
    
    # (c) EX区可用性
    # 默认仅有1个EX怪兽区；若D中有链接怪兽（link_rating≥2）→可解锁额外区
    has_link_unlocker = any(
        c.card_type and c.card_type.name == "LINK" and (c.link_rating or 0) >= 2
        for c in deck
    )
    ex_zone_availability = 0.65 if has_link_unlocker else 0.50  # 单EX区=0.50，链接解锁=0.65
    
    # 综合稳定性 = 加权调和平均
    weights = (0.50, 0.25, 0.25)  # 刻度可用性权重最高
    components = (scale_availability, scale_survival, ex_zone_availability)
    if sum(components) == 0:
        return 0.3  # 最低稳定性底线
    weighted_harmonic = sum(weights) / sum(w / max(c, 0.05) for w, c in zip(weights, components))
    
    return clamp(weighted_harmonic, 0.3, 1.0)


def _find_all_cycles(graph: dict[str, set[str]], current: str,
                      visited: set[str], path: list[str],
                      start: str, max_depth: int) -> list[list[str]]:
    """DFS查找所有从start出发经过current回到start的环"""
    cycles = []
    if len(path) >= max_depth:
        return cycles
    
    new_visited = visited | {current}
    new_path = path + [current]
    
    for neighbor in graph.get(current, set()):
        if neighbor == start and len(new_path) >= 2:
            # 找到闭合环
            cycles.append(new_path)
        elif neighbor not in new_visited and len(new_path) < max_depth:
            sub_cycles = _find_all_cycles(graph, neighbor, new_visited, new_path, start, max_depth)
            cycles.extend(sub_cycles)
    
    return cycles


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

            for effect in card.effects:
                for atom in effect.atoms:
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
        states = [f"{card_a.name}_IN_GY", f"{card_a.name}_IN_HAND", f"{card_a.name}_IN_BANISH"]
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
                        if from_c.name not in seen_names:
                            seen_names.add(from_c.name)
                            loop_cards.append(from_c)

                    loop_key = frozenset(seen_names)
                    if loop_key in seen_loops:
                        continue
                    seen_loops.add(loop_key)

                    # 构建闭环边
                    loop_edges = []
                    for from_c, to_c, ti in path:
                        from_ct = from_c.card_type.name if from_c.card_type else "UNKNOWN"
                        to_ct = to_c.card_type.name if to_c.card_type else "UNKNOWN"
                        edge_type = f"TI_{from_ct}->{to_ct}"
                        loop_edges.append(LoopEdge(
                            from_card=from_c.name,
                            to_card=to_c.name,
                            edge_type=edge_type,
                            weight=ti.probability,
                        ))

                    total_value = sum(
                        sum(a.base_value or 0.0 for eff in c.effects for a in eff.atoms)
                        for c in loop_cards if hasattr(c, 'effects')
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


@dataclass
class TiMatchResult:
    """§5.9.2: check_ti_match 的返回类型

    封装TI匹配结果，含匹配标记与触发概率。
    """
    is_match: bool = False
    probability: float = 0.0
    discount: float = 1.0

    def __bool__(self):
        return self.is_match


def check_ti_match(atom: AtomEffect, other_card: Card) -> TiMatchResult:
    """
    检查atom的产出事件是否可触发other_card的任一效果。

    使用TI匹配表（§5.2 atom_matches_trigger）判断卡间因果。
    遍历atom产出的事件，在other_card的effects中查找匹配的trigger_condition。

    Args:
        atom: C的产出原子
        other_card: 目标卡X

    Returns:
        TiMatchResult: 含 is_match (是否匹配) 和 probability (触发概率)
    """
    events = ATOM_TO_EVENTS.get(atom.type or "", [])
    if not events:
        return TiMatchResult(is_match=False, probability=0.0)

    for event in events:
        for effect in other_card.effects:
            tc_name = effect.trigger_condition.name if hasattr(effect.trigger_condition, 'name') else ""
            if tc_name == event:
                # 估算触发概率
                if effect.is_mandatory:
                    prob = 1.0
                elif effect.trigger_condition in (
                    TriggerCondition.IGNITION,
                    TriggerCondition.IGNITION_FROM_HAND,
                    TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
                    TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
                    TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
                    TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
                    TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
                ):
                    prob = 0.8
                elif effect.spell_speed >= 2:
                    eff_text = (effect.effect_text or '') + (effect.condition_text or '')
                    if '对方' in eff_text:
                        prob = 0.6 if '回合' in eff_text else 0.7
                    else:
                        prob = 0.7
                else:
                    prob = 0.5
                return TiMatchResult(is_match=True, probability=prob)

    return TiMatchResult(is_match=False, probability=0.0)


def calculate_pairwise_ti(card1: Card, card2: Card) -> float:
    """
    计算card1的产出事件对card2的触发价值（TI值）。

    遍历card1的所有effect/atom，对每个能成功匹配card2触发条件的atom，
    累计其base_value × 触发概率。
    """
    total_ti = 0.0
    for eff in card1.effects:
        for atom in eff.atoms:
            match = check_ti_match(atom, card2)
            if match and match.probability > 0:
                atom_value = abs(atom.base_value) if atom.base_value != 0.0 else 0.5
                total_ti += atom_value * match.probability
    return total_ti


def calculate_card_ti_in_loop(card: Card, loop: ClosedLoop) -> float:
    """
    计算某张卡在闭环中的TI贡献份额。

    card的产出事件对loop中下一步的触发价值，归一化后返回。

    Args:
        card: 环中的卡C
        loop: 包含C的闭环

    Returns:
        float: C的TI贡献份额 ∈ [0, 1]
    """
    if card not in loop.cards:
        return 0.0
    next_card = loop.cards[(loop.cards.index(card) + 1) % loop.loop_length]
    ti_value = calculate_pairwise_ti(card, next_card)
    # 归一化：card的TI贡献 / 环中所有TI的总和
    total_ti = sum(
        calculate_pairwise_ti(c1, c2)
        for c1, c2 in zip(loop.cards, loop.cards[1:] + loop.cards[:1])
    )
    return ti_value / max(total_ti, 0.01)


def calculate_loop_bonus(loop: ClosedLoop, deck: List[Card]) -> float:
    """
    计算检测到的闭合循环的额外协同价值。

    环的涌现价值来自三个方面：
    (1) 位置溢价（position premium）：每张卡在闭环中的"不可替代性"
    (2) 闭合溢价（closure premium）：闭环带来的"无限资源"特性
    (3) 稳定性溢价（stability premium）：环对中断的鲁棒性

    Args:
        loop: 已检测到的闭环对象
        deck: 卡组D（用于归一化）

    Returns:
        float: 闭环的额外协同价值
    """
    # 1. 环的基础价值 = 环中所有卡的ICP加权和 / 环长（§5.9.3）
    loop_base_value = sum(card.icp for card in loop.cards) / max(loop.loop_length, 1)

    # 2. 位置溢价：每张卡在环中的贡献 = 该卡产生的TI价值 / 环总TI价值
    position_bonus = 0.0
    for card in loop.cards:
        card_ti_contribution = calculate_card_ti_in_loop(card, loop)
        position_bonus += card_ti_contribution * 0.3  # 位置溢价系数

    # 3. 闭合溢价：环闭合带来的"无限资源"涌现
    if loop.resource_conservation >= 0.7:  # 高度资源守恒
        closure_premium = loop_base_value * 0.15
    elif loop.resource_conservation >= 0.5:
        closure_premium = loop_base_value * 0.08
    else:
        closure_premium = 0.0

    # 4. 稳定性溢价：环的鲁棒性
    #    loop_stability = 1 - 对手能打断环的概率
    #    对手能打断环 = 在对手回合有一个可被去除的薄弱节点
    stability_premium = loop.loop_stability * loop_base_value * 0.05

    # 5. 总loop bonus
    loop_bonus = position_bonus + closure_premium + stability_premium

    # 6. 归一化到大卡组
    loop_bonus /= max(len(deck), 1)

    return loop_bonus
