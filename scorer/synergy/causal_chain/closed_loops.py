"""closed_loops — 由 causal_chain.py 拆出"""

from typing import Optional, List
from dataclasses import dataclass, field

from model.card import effect_heads
from model.card import Card, AtomEffect, TriggerCondition, ClosedLoop, LoopEdge, ROW_MAIN, iter_effect_groups
from database.card_db import TYPE_CONTINUOUS, TYPE_EQUIP, TYPE_FIELD, TYPE_PENDULUM
from utils import clamp
from registry.atom_catalog import ATOM_TO_EVENTS

from ._loop_helpers import _find_all_cycles, _evaluate_pendulum_loop_stability


# §5.9.1 资源守恒量化（框架留白·产出-消耗净值判据 v2，2026-07-31 用户批准）
# v1 教训：泛用展开原子（SS_SELF_*/DRAW/SS_FROM_HAND）被误判为"产资源"，
#   导致假环（A特召→B特召→C特召）守恒也高。
# v2 修正：只有"资源回环原子"（把卡从墓/除外/卡组拉回可用态）才算环内正产出：
#   RECOVER_TO_*（回收）、SS_FROM_GY/BANISH（苏生他卡）、SS_SELF_FROM_GY/BANISH（自苏生）
# 泛用展开原子（SS_FROM_HAND/SS_SELF_FROM_HAND/DRAW/SEARCH）不算产出——
#   它们把资源从手卡/卡组拉上场，不构成"离场→回收→再现"的守恒循环。
# 消耗：COST_*/TRIBUTE/DISCARD/DESTROY/SEND_TO_GY（资源移出可用态）
# 环守恒 = 1 - |Σnet| / (|Σnet| + 回环原子数)
#   真实循环（回收→送墓→再现）有回环原子 → 守恒高
#   假环（A特召→B特召→C特召，无回收/苏生）无回环原子 → produced=0 → 守恒=0
_RECYCLE_RESOURCE_ATOMS = {
    # 回收：把卡从墓/除外/卡组/额外拉回可用位置
    "RECOVER_BANISH_TO_GY", "RECOVER_TO_DECK", "RECOVER_TO_EXTRA",
    "RECOVER_TO_FIELD", "RECOVER_TO_HAND",
    # 苏生他卡（从墓/除外/卡组/额外特召）
    "SS_FROM_BANISH", "SS_FROM_GY", "SS_FROM_EXTRA_DECK",
    # 自苏生/自除外再现（资源从离场态回到可用态）
    "SS_SELF_FROM_BANISH", "SS_SELF_FROM_GY",
}
_CONSUME_RESOURCE_ATOMS = {
    "TRIBUTE", "DISCARD", "DESTROY", "DESTROY_MASS", "SEND_TO_GY",
    "BANISH", "BANISH_FACEDOWN", "SELF_RETURN_TO_HAND", "RETURN_TO_DECK",
}


def _card_resource_flow(card: Card) -> tuple[float, int]:
    """计算单卡净资源产出：回环原子 +1、消耗原子 -1（§5.9.1 v2 判据）"""
    net = 0.0
    recycled = 0
    for m, atoms in iter_effect_groups(card, ROW_MAIN):
        for atom in atoms:
            at = atom.type or ""
            if at in _RECYCLE_RESOURCE_ATOMS:
                net += 1.0
                recycled += 1
            elif at in _CONSUME_RESOURCE_ATOMS:
                net -= 1.0
            elif at.startswith("COST_"):
                net -= 1.0
        for cost in m.costs:
            net -= 1.0  # 每个 cost 动作消耗资源
    return net, recycled


def _loop_resource_conservation(loop: list[str], deck: list[Card]) -> float:
    """计算环的资源守恒性 ∈ [0,1]（§5.9.1 产出≥消耗）

    无回环原子的环（纯展开/纯特召互连）→ recycled=0 → 守恒=0 → 判非闭环。
    有回环原子的环（回收/苏生）→ 守恒随净产出/消耗比升高。
    """
    name_to_card = {c.cname: c for c in deck}
    total_net = 0.0
    total_recycled = 0
    for node in loop:
        base = node.split("@")[0]  # 去掉 @EXTRA/@PENDULUM_ZONE 后缀
        card = name_to_card.get(base)
        if card is None:
            continue
        net, recycled = _card_resource_flow(card)
        total_net += net
        total_recycled += recycled
    if total_recycled == 0:
        return 0.0  # 无回环原子 → 不是资源循环
    if total_net == 0.0:
        return 1.0
    return 1.0 - abs(total_net) / (abs(total_net) + total_recycled)


def calculate_loop_bonus_per_card(deck: list[Card]) -> dict[str, float]:
    """计算每张卡的闭环去重后 bonus（框架 §5.9.3/5.9.4/5.9.5）

    复用 detect_closed_loops 的图构建 + 守恒过滤，但返回 per-card 映射：
      card_name -> loop_bonus
    仅环中卡获得 bonus，非环卡为 0。

    去重（框架 L12024-12025）：loop_bonus 是"增量"——环涌现价值减去已由
    成对 TI/TO 捕获的部分。位置溢价 ×(1 - min_edge_discount)：
      - 环边特异（discount 高，如精确卡名/字段触发）→ TI/TO 已捕获多 → 补得少
      - 环边泛用（discount 低，如泛用特召监听）→ TI/TO 捕获少 → 补得多
    实现上复用 detect_closed_loops 内部逻辑，抽出 per-card 累计。
    """
    from .ti_match import check_ti_match

    # 构建因果图（与 detect_closed_loops 一致）
    graph: dict[str, set[str]] = {}
    card_types: dict[str, str] = {}
    loop_edges: dict[tuple[str, str], str] = {}
    _edge_weights: dict[tuple[str, str], float] = {}
    pendulum_stability = _evaluate_pendulum_loop_stability(deck)

    for c in deck:
        graph.setdefault(c.cname, set())
        ct = "MONSTER"
        if c.card_type_name == "SPELL":
            ct = "SPELL"
        elif c.card_type_name == "TRAP":
            ct = "TRAP"
        if c.ctype & TYPE_PENDULUM:
            ct = "PENDULUM"
        card_types[c.cname] = ct
        for _, atoms in iter_effect_groups(c, ROW_MAIN):
            for atom in atoms:
                for other in deck:
                    if other.cname == c.cname:
                        continue
                    match = check_ti_match(atom, other, source_card=c)
                    if not match or match.discount < 0.44:
                        continue
                    for o_m in effect_heads(other, ROW_MAIN):
                        tc_name = o_m.trigger_condition.name if hasattr(o_m.trigger_condition, 'name') else ""
                        if tc_name.startswith("ON_"):
                            break
                    else:
                        continue
                    graph[c.cname].add(other.cname)
                    loop_edges[(c.cname, other.cname)] = f"TI_{ct}->{card_types.get(other.cname, 'MONSTER')}"
                    _edge_weights[(c.cname, other.cname)] = match.discount
        # 魔陷→怪兽回收路径（与 detect_closed_loops 一致）
        for _, atoms in iter_effect_groups(c, ROW_MAIN):
            for atom in atoms:
                if atom.type in ("RECOVER_TO_DECK", "RECOVER_TO_HAND", "RECOVER_TO_FIELD"):
                    for scopes in atom.scopes_groups:
                        for scope in scopes:
                            if scope.scope_type == "EXACT_NAME":
                                target_name = scope.value
                                for other in deck:
                                    if other.cname == target_name and other.card_type_name in ("SPELL", "TRAP"):
                                        graph[c.cname].add(other.cname)
                                        loop_edges[(c.cname, other.cname)] = "TI_MONSTER->SPELL"
        # 魔陷进墓事件（与 detect_closed_loops 一致）
        if c.card_type_name in ("SPELL", "TRAP"):
            st_events = []
            if c.card_type_name == "SPELL":
                st_events.append("SPELL_ACTIVATED_IN_GY")
                if not (c.ctype & (TYPE_CONTINUOUS | TYPE_EQUIP | TYPE_FIELD)):
                    st_events.append("ON_SENT_TO_GY")
            else:
                st_events.append("TRAP_ACTIVATED_IN_GY")
                if not (c.ctype & TYPE_CONTINUOUS):
                    st_events.append("ON_SENT_TO_GY")
            for sp_event in st_events:
                for other in deck:
                    if other.cname == c.cname:
                        continue
                    for o_m in effect_heads(other, ROW_MAIN):
                        tc_name = o_m.trigger_condition.name if hasattr(o_m.trigger_condition, 'name') else ""
                        if tc_name == sp_event or tc_name == "ON_ANY":
                            from scoring.syn._ti_matching import _get_listener_specificity_discount
                            tc = getattr(o_m, 'trigger_constraint', None)
                            disc = _get_listener_specificity_discount(tc_name, tc)
                            if disc >= 0.44:
                                graph[c.cname].add(other.cname)
                                loop_edges[(c.cname, other.cname)] = f"TI_{ct}->{card_types.get(other.cname, 'MONSTER')}"
                                _edge_weights[(c.cname, other.cname)] = disc
        # 灵摆闭环节点
        if c.ctype & TYPE_PENDULUM:
            graph.setdefault(c.cname + "@EXTRA", set())
            graph[c.cname].add(c.cname + "@EXTRA")
            loop_edges[(c.cname, c.cname + "@EXTRA")] = "TI_MONSTER->EXTRA_DECK"
            graph.setdefault(c.cname + "@PENDULUM_ZONE", set())
            graph[c.cname].add(c.cname + "@PENDULUM_ZONE")
            loop_edges[(c.cname, c.cname + "@PENDULUM_ZONE")] = "TI_MONSTER->PENDULUM_ZONE"
            graph[c.cname + "@PENDULUM_ZONE"].add(c.cname + "@EXTRA")
            loop_edges[(c.cname + "@PENDULUM_ZONE", c.cname + "@EXTRA")] = "TI_PENDULUM_ZONE->EXTRA_DECK"
            if any(other.ctype & TYPE_PENDULUM for other in deck if other.cname != c.cname):
                graph[c.cname + "@EXTRA"].add(c.cname)
                loop_edges[(c.cname + "@EXTRA", c.cname)] = "TI_EXTRA_DECK->MONSTER"

    # DFS 找环，per-card 累计去重后 bonus
    per_card: dict[str, float] = {c.cname: 0.0 for c in deck}
    all_cards = list(graph.keys())
    for start in all_cards:
        loops = _find_all_cycles(graph, start, set(), [], start, 3)
        for loop in loops:
            if len(loop) < 3:
                continue
            conservation = _loop_resource_conservation(loop, deck)
            if conservation < 0.5:
                continue
            # 环最小边折扣（复用 detect_closed_loops 逻辑）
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
            loop_value += 2.0 * 0.3 * min_edge_discount  # 位置溢价
            loop_value += 2.0 * 0.15 * min_edge_discount  # 闭合溢价
            types_in_loop = {card_types.get(n.split("@")[0], "MONSTER") for n in loop}
            if len(types_in_loop) >= 2:
                loop_value *= 1.10
            if any("@EXTRA" in n for n in loop):
                loop_value *= 1.0 + 0.20 * pendulum_stability
            # 去重（框架 L12024）：位置溢价 ×(1 - min_edge_discount) 表示增量
            dedup_factor = (1.0 - min_edge_discount)
            per_card_value = loop_value * dedup_factor / max(len(loop), 1)
            # 只加给环中卡（去掉 @ 后缀）
            for node in loop:
                base = node.split("@")[0]
                if base in per_card:
                    per_card[base] += per_card_value
    return per_card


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
        graph.setdefault(c.cname, set())
        ct = "MONSTER"
        if c.card_type_name == "SPELL":
            ct = "SPELL"
        elif c.card_type_name == "TRAP":
            ct = "TRAP"
        # P57-ARCH-4: 灵摆标记
        if c.ctype & TYPE_PENDULUM:
            ct = "PENDULUM"
        card_types[c.cname] = ct
        
        for _, atoms in iter_effect_groups(c, ROW_MAIN):
            for atom in atoms:
                for other in deck:
                    if other.cname == c.cname:
                        continue
                    from .ti_match import check_ti_match
                    match = check_ti_match(atom, other, source_card=c)
                    if not match or match.discount < 0.44:
                        continue
                    # 额外守卫：只匹配监听型触发条件(ON_*)，排除 IGNITION/PASSIVE 等非监听型
                    # IGNITION/PASSIVE get inherent=0.5 default→pass filter but aren't listeners
                    for o_m in effect_heads(other, ROW_MAIN):
                        tc_name = o_m.trigger_condition.name if hasattr(o_m.trigger_condition, 'name') else ""
                        if tc_name.startswith("ON_"):
                            break
                    else:
                        continue  # no ON_* listener → skip this other card
                    graph[c.cname].add(other.cname)
                    from_ct = card_types.get(c.cname, "MONSTER")
                    to_ct = card_types.get(other.cname, "MONSTER")
                    edge_type = f"TI_{from_ct}->{to_ct}"
                    loop_edges[(c.cname, other.cname)] = edge_type
                    _edge_weights[(c.cname, other.cname)] = match.discount
        
        # P56-FIX-3(b): 魔陷→怪兽的回收路径检测
        # 若C怪兽的effect含RETURN_TO_DECK（source_location=GY, scope=EXACT_NAME+SPELL）
        # 则C能将指定魔法卡从墓地回收→形成"魔法卡进墓地→C回收魔法卡"跨类型闭环
        for _, atoms in iter_effect_groups(c, ROW_MAIN):
            for atom in atoms:
                if atom.type in ("RECOVER_TO_DECK", "RECOVER_TO_HAND", "RECOVER_TO_FIELD"):
                    for scopes in atom.scopes_groups:
                        for scope in scopes:
                            if scope.scope_type == "EXACT_NAME":
                                # 检查被回收的卡是否为魔陷
                                target_name = scope.value
                                for other in deck:
                                    if other.cname == target_name and other.card_type_name in ("SPELL", "TRAP"):
                                        # 怪兽→魔陷的回收路径
                                        graph[c.cname].add(other.cname)
                                        loop_edges[(c.cname, other.cname)] = "TI_MONSTER->SPELL"
        
        # P56-FIX-3(a): 魔法/陷阱卡使用后进墓地产生事件
        # SPELL_ACTIVATED_IN_GY / TRAP_ACTIVATED_IN_GY
        if c.card_type_name in ("SPELL", "TRAP"):
            # 魔法/陷阱卡使用后进墓地→可作为D中怪兽的ON_*触发条件目标
            spell_trap_events = []
            if c.card_type_name == "SPELL":
                spell_trap_events.append("SPELL_ACTIVATED_IN_GY")
                # 特定类型魔法的细化
                if not (c.ctype & (TYPE_CONTINUOUS | TYPE_EQUIP | TYPE_FIELD)):
                    spell_trap_events.append("ON_SENT_TO_GY")  # 通常/速攻/仪式魔法使用后进墓
            elif c.card_type_name == "TRAP":
                spell_trap_events.append("TRAP_ACTIVATED_IN_GY")
                if not (c.ctype & TYPE_CONTINUOUS):
                    spell_trap_events.append("ON_SENT_TO_GY")  # 通常/反击陷阱使用后进墓
            
            for sp_event in spell_trap_events:
                for other in deck:
                    if other.cname == c.cname:
                        continue
                    for o_m in effect_heads(other, ROW_MAIN):
                        tc_name = o_m.trigger_condition.name if hasattr(o_m.trigger_condition, 'name') else ""
                        if tc_name == sp_event or tc_name == "ON_ANY":
                            # 跟主怪兽段一样的 listener_specificity 过滤
                            from scoring.syn._ti_matching import _get_listener_specificity_discount
                            tc = getattr(o_m, 'trigger_constraint', None)
                            discount = _get_listener_specificity_discount(tc_name, tc)
                            if discount >= 0.44:
                                graph[c.cname].add(other.cname)
                                loop_edges[(c.cname, other.cname)] = f"TI_{ct}->{card_types.get(other.cname, 'MONSTER')}"
                                _edge_weights[(c.cname, other.cname)] = discount
    
    # P57-ARCH-4: 灵摆怪兽的额外卡组闭环
    # pendulum_loop_stability评估上下文
    pendulum_density = sum(1 for c2 in deck if c2.ctype & TYPE_PENDULUM) / max(len(deck), 1)
    for c in deck:
        if c.ctype & TYPE_PENDULUM:
            # 灵摆怪兽从场上破坏→去额外卡组（非墓地）
            # →通过灵摆召唤回场上→形成EXTRA_DECK闭环
            graph.setdefault(c.cname + "@EXTRA", set())
            graph[c.cname].add(c.cname + "@EXTRA")  # TI_MONSTER→EXTRA_DECK
            loop_edges[(c.cname, c.cname + "@EXTRA")] = "TI_MONSTER->EXTRA_DECK"
            # P57-ARCH-4: PENDULUM_PLACEMENT→PENDULUM_ZONE边
            graph.setdefault(c.cname + "@PENDULUM_ZONE", set())
            graph[c.cname].add(c.cname + "@PENDULUM_ZONE")  # TI_MONSTER→PENDULUM_ZONE
            loop_edges[(c.cname, c.cname + "@PENDULUM_ZONE")] = "TI_MONSTER->PENDULUM_ZONE"
            # 灵摆区自毁→去额外卡组
            graph[c.cname + "@PENDULUM_ZONE"].add(c.cname + "@EXTRA")  # TI_PENDULUM_ZONE→EXTRA_DECK
            loop_edges[(c.cname + "@PENDULUM_ZONE", c.cname + "@EXTRA")] = "TI_PENDULUM_ZONE->EXTRA_DECK"
            if any(other.ctype & TYPE_PENDULUM for other in deck if other.cname != c.cname):
                graph[c.cname + "@EXTRA"].add(c.cname)  # TI_EXTRA_DECK→MONSTER（灵摆召唤）
                loop_edges[(c.cname + "@EXTRA", c.cname)] = "TI_EXTRA_DECK->MONSTER"
    
    # P57-ARCH-4: pendulum_loop_stability评估
    pendulum_stability = _evaluate_pendulum_loop_stability(deck)
    
    # DFS搜索≥3张卡的有向闭环
    total_loop_bonus = 0.0
    all_cards = list(graph.keys())
    
    for start in all_cards:
        loops = _find_all_cycles(graph, start, set(), [], start, 3)
        for loop in loops:
            if len(loop) >= 3:
                # §5.9.1 资源守恒判据：产出≥消耗（用户批准的产出-消耗净值判据）
                # 假环（泛用特召监听互相连接，无回收/苏生）守恒低→排除
                conservation = _loop_resource_conservation(loop, deck)
                if conservation < 0.5:
                    continue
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
