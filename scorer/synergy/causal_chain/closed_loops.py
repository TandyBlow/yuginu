"""closed_loops — 由 causal_chain.py 拆出"""

from typing import Optional, List
from dataclasses import dataclass, field
from model.card import Card, Effect, AtomEffect, TriggerCondition, ClosedLoop, LoopEdge
from utils import clamp
from registry.atom_catalog import ATOM_TO_EVENTS

from ._loop_helpers import _find_all_cycles, _evaluate_pendulum_loop_stability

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
    _edge_weights: dict[tuple[str, str], float] = {}  # (from, to) -> listener_specificity discount
    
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
                for other in deck:
                    if other.name == c.name:
                        continue
                    from .ti_match import check_ti_match
                    match = check_ti_match(atom, other)
                    if not match or match.discount < 0.44:
                        continue
                    # 额外守卫：只匹配监听型触发条件(ON_*)，排除 IGNITION/PASSIVE 等非监听型
                    # IGNITION/PASSIVE get inherent=0.5 default→pass filter but aren't listeners
                    for o_eff in other.effects:
                        tc_name = o_eff.trigger_condition.name if hasattr(o_eff.trigger_condition, 'name') else ""
                        if tc_name.startswith("ON_"):
                            break
                    else:
                        continue  # no ON_* listener → skip this other card
                    graph[c.name].add(other.name)
                    from_ct = card_types.get(c.name, "MONSTER")
                    to_ct = card_types.get(other.name, "MONSTER")
                    edge_type = f"TI_{from_ct}->{to_ct}"
                    loop_edges[(c.name, other.name)] = edge_type
                    _edge_weights[(c.name, other.name)] = match.discount
        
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
                            # 跟主怪兽段一样的 listener_specificity 过滤
                            from scoring.syn._ti_matching import _get_listener_specificity_discount
                            tc = getattr(o_eff, 'trigger_constraint', None)
                            discount = _get_listener_specificity_discount(tc_name, tc)
                            if discount >= 0.44:
                                graph[c.name].add(other.name)
                                loop_edges[(c.name, other.name)] = f"TI_{ct}->{card_types.get(other.name, 'MONSTER')}"
                                _edge_weights[(c.name, other.name)] = discount
    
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
                # ── 环边权重折扣：取环中所有边的最小 discount ──
                # 泛用监听者参与环→拉低环的"特异性"，折扣环价值
                min_edge_discount = 1.0
                for i in range(len(loop)):
                    from_node = loop[i]
                    to_node = loop[(i + 1) % len(loop)]
                    from_base = from_node.split("@")[0]
                    to_base = to_node.split("@")[0]
                    w = _edge_weights.get((from_base, to_base),
                         _edge_weights.get((from_node, to_node),
                         _edge_weights.get((from_base, to_node),
                         _edge_weights.get((from_node, to_base), 0.35))))
                    if w < min_edge_discount:
                        min_edge_discount = w

                loop_value = 0.0
                # 环中每张卡的位置溢价（由环特异性折扣）
                loop_value += 2.0 * 0.3 * min_edge_discount
                # 环闭合bonus（由环特异性折扣）
                loop_value += 2.0 * 0.15 * min_edge_discount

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
    
    return min(total_loop_bonus, 3.0)
