"""
synergy/causal_chain.py — TI/TO 多层因果链搜索
§5.2-5.3: 从单步事件匹配升级为≥2步因果链条发现
"""

from typing import Optional
from model.card import Card, Effect, AtomEffect, TriggerCondition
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
    for c in deck:
        if c.pendulum_scale is not None:
            # 灵摆怪兽从场上破坏→去额外卡组（非墓地）
            # →通过灵摆召唤回场上→形成EXTRA_DECK闭环
            graph.setdefault(c.name + "@EXTRA", set())
            graph[c.name].add(c.name + "@EXTRA")  # 场上→额外
            if any(other.pendulum_scale is not None for other in deck if other.name != c.name):
                graph[c.name + "@EXTRA"].add(c.name)  # 额外→场上（灵摆召唤）
    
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
                # cross_type_loop_bonus requires at least 1 cross-type edge
                has_cross_type_edge = any(
                    "MONSTER->SPELL" in e or "SPELL->MONSTER" in e or 
                    "MONSTER->TRAP" in e or "TRAP->MONSTER" in e or
                    "SPELL->TRAP" in e or "TRAP->SPELL" in e or
                    "PENDULUM->SPELL" in e or "PENDULUM->TRAP" in e
                    for e in edge_types_in_loop
                )
                if has_cross_type_edge and len(types_in_loop) < 2:
                    # Force cross-type bonus when there are cross-type edges
                    loop_value += loop_value * 0.10
                
                # P57-ARCH-4: 跨区域环路额外bonus
                if any("@EXTRA" in n for n in loop):
                    loop_value += loop_value * 0.20  # cross_zone_loop_bonus
                
                total_loop_bonus += loop_value
    
    return min(total_loop_bonus, 1.5)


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
