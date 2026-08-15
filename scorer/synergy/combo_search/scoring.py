"""synergy/combo_search/scoring.py — 终场质量/阻抗/一致性/combo bonus（§3.3 §8.3）。"""
from database.card_db import TYPE_TRAP
from typing import List
from model.card import ROW_MAIN, iter_effect_groups_full, meta_value


from utils import clamp

from .atoms import _is_disruption_atom
from .state import GameState


def _calc_end_board_quality(state: GameState, card_map, deck) -> float:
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


def _count_disruption(state: GameState, card_map) -> int:
    """计算终场阻抗数（含陷阱自动计数，匹配spec §3.3 is_end_board）。
    §8.2 GoalState：≥2 只带 Quick Effect + 去除/无效/封锁能力的怪兽。
    去除/无效/封锁 = atom_catalog category in (removal,negate,lock)。"""
    count = 0
    for name in state.field + state.spell_trap_zone:
        card = card_map.get(name)
        if not card:
            continue
        counted = False
        for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            if meta_value(full, 'QUICK_EFFECT', False) or meta_value(full, 'SPELL_SPEED', 1) >= 2:
                if any(_is_disruption_atom(a) for a in atoms):
                    count += 1
                    counted = True
                    break
        # spec §3.3: 盖放的陷阱卡天然是阻抗
        if not counted and card.ctype & TYPE_TRAP:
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


def combo_bonus_for_card(card_name: str, combo_results, card_db=None) -> float:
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
    §8.2 GoalState：去除/无效/封锁 = atom_catalog category in (removal,negate,lock)。"""
    disruption_count = 0
    for card_name in state.field + state.spell_trap_zone:
        parsed = None
        if card_db is not None and hasattr(card_db, 'get_parsed_card_by_name'):
            parsed = card_db.get_parsed_card_by_name(card_name)
        if not parsed:
            continue
        counted = False
        for m, full, atoms in iter_effect_groups_full(parsed, ROW_MAIN):
            if meta_value(full, 'QUICK_EFFECT', False) or meta_value(full, 'SPELL_SPEED', 1) >= 2:
                if any(_is_disruption_atom(a) for a in atoms):
                    disruption_count += 1
                    counted = True
                    break
        # 盖放的陷阱卡天然是阻抗
        if not counted and getattr(parsed, 'ctype', '') == "TRAP":
            disruption_count += 1
        elif not counted and isinstance(getattr(parsed, 'ctype', ''), str) and parsed.ctype == "TRAP":
            disruption_count += 1
    return disruption_count >= 2


def calculate_path_consistency(actions: List[str], card_db=None) -> float:
    """
    路径一致性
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
