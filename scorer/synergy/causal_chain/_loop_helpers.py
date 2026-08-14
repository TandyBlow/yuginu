"""_loop_helpers — 由 causal_chain.py 拆出"""

from typing import Optional, List
from dataclasses import dataclass, field
from model.card import Card, Effect, AtomEffect, TriggerCondition, ClosedLoop, LoopEdge
from utils import clamp
from registry.atom_catalog import ATOM_TO_EVENTS
from database.card_db import TYPE_PENDULUM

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


def _evaluate_pendulum_loop_stability(deck: list[Card]) -> float:
    """P57-ARCH-4: 评估灵摆资源闭环的稳定性
    
    三个子因素：
    (a) 另一刻度的可用性——D中灵摆卡密度
    (b) 对手去除灵摆刻度的威胁——基于环境S/T去除密度
    (c) EX区的可用性——取决于是否有链接怪兽解锁额外怪兽区
    
    返回: stability ∈ [0.3, 1.0]
    """
    pendulum_cards = [c for c in deck if c.ctype & TYPE_PENDULUM]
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
        c.ctype and c.card_type_name == "LINK" and (c.clink or 0) >= 2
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
