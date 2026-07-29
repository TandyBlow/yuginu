"""_api — 由 mat.py 拆出(surgery 后切片)"""

from math import comb
import re
from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, TrapType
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

    # P57-FIX-5: 灵摆对局特性独立修正因子
    pendulum_factor = _calc_pendulum_matchup_factor(card, opponent_deck)
    if pendulum_factor is not None:
        mat *= pendulum_factor

    return round(clamp(mat, 0, 10), 1)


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
    for eff in card.effects:
        for a in eff.atoms:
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
        if eff.spell_speed >= 2:
            disrupt_value += 0.5
        full_text = eff.condition_text + eff.cost_text + eff.effect_text
        if "从手卡" in full_text or "手卡" in full_text[:50]:
            disrupt_value += 1.0
            break
    return disrupt_value
