"""_api — 由 mat.py 拆出(surgery 后切片)"""

from math import comb
import re
from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups_full, all_atoms, meta_value
from database.card_db import TYPE_NORMAL
from utils import clamp

from .db import _calc_db
from .obb import _calc_obb
from .vul import _calc_vul
from .vul_helpers import _calc_pendulum_matchup_factor

def calculate_mat(card: Card, opponent_deck: list[Card] | None) -> float | None:
    if opponent_deck is None:
        return None
    db = _calc_db(card, opponent_deck)
    obb = _calc_obb(card, opponent_deck)
    vul = _calc_vul(card, opponent_deck)
    mat = 0.35 * db + 0.35 * obb + 0.30 * vul

    # §6.4 P38新增·I4修复/P39-6增强: 通常怪兽环境修正因子（零自肃环境溢价）
    # 在 pendulum_factor 乘法之前加入（贴近框架 §6.4 聚合公式）
    mat += _zero_self_restriction_env_factor(card, opponent_deck)

    # P57-FIX-5: 灵摆对局特性独立修正因子
    pendulum_factor = _calc_pendulum_matchup_factor(card, opponent_deck)
    if pendulum_factor is not None:
        mat *= pendulum_factor

    return round(clamp(mat, 0, 10), 1)


def _count_negate_cards(opponent_deck: list[Card]) -> int:
    """§6.4: count_cards_with_negate_effect(O) — 按卡计（任一 effect 含 NEGATE* 原子即计 1 张）"""
    count = 0
    for c in opponent_deck:
        if any(a.type and a.type.startswith("NEGATE")
               for a in all_atoms(c, ROW_MAIN)):
            count += 1
    return count


def _zero_self_restriction_env_factor(card: Card, opponent_deck: list[Card]) -> float:
    """§6.4 L13141-13159: 通常怪兽环境溢价

    对手卡组有无效卡时，通常怪兽自身通常效果无效 → 对手无效卡对通常怪兽是"废牌"，
    而通常怪兽依靠身板作战，此废牌环境赋予其生存溢价。
    公式：min(0.6, expected_in_hand × negate_cards_in_O × 0.15)
    expected_in_hand = min(1.0, negate_cards_in_O × 5 / len(O))  # 起手5张期望遇到
    """
    if not (card.ctype & TYPE_NORMAL):
        return 0.0
    negate_cards_in_O = _count_negate_cards(opponent_deck)
    if negate_cards_in_O < 1:
        return 0.0
    expected_in_hand = min(1.0, negate_cards_in_O * 5 / max(len(opponent_deck), 1))
    env_factor = expected_in_hand * negate_cards_in_O * 0.15
    return min(0.6, env_factor)


# ===== 对手卡组画像 =====


def get_disruption_power(card: Card) -> float:
    """get_disruption_power(O_j) — 计算对手卡O_j的干扰价值

    取O_j的ICP原子中与干扰相关的原子价值之和：
    - NEGATE* 原子: 2.0
    - DESTROY/SPIN/BANISH/BOUNCE/SEND_TO_GY 原子: 1.5
    - LOCK* 原子: 1.5
    - spell_speed ≥ 2 的Quick Effect: +0.5
    - 手坑（从手卡发动）: +1.0
    """
    disrupt_value = 0.0
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for a in atoms:
            at = a.type or ""
            if at.startswith("NEGATE"):
                disrupt_value += 2.0
            elif at in ("DESTROY", "DESTROY_MASS", "DESTROY_MULTI",
                        "SPIN", "SPIN_TO_BOTTOM",
                        "BANISH", "BANISH_FACEDOWN",
                        "BOUNCE", "BOUNCE_MASS",
                        "SEND_TO_GY", "TRIBUTE"):
                disrupt_value += 1.5
            if at.startswith("LOCK"):
                disrupt_value += 1.5
        if meta_value(full, 'SPELL_SPEED', 1) >= 2:
            disrupt_value += 0.5
        full_text = m.condition_text + m.cost_text + m.effect_text
        if "从手卡" in full_text or "手卡" in full_text[:50]:
            disrupt_value += 1.0
            break
    return disrupt_value
