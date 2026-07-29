"""_quality — 由 scoring/eff.py 拆出"""

import re
from typing import Optional

from model.card import Card, CardType, MonsterType, TrapType, TriggerCondition
from utils import clamp, converge_factor_for_threshold
from probability_tables import STAT_EXPECT

def calculate_quality_multiplier(atk: int | None, def_val: int | None, level: int | None) -> float:
    """补充5: 基于同等级期望偏差的quality修正"""
    from probability_tables import EXPECTED_STATS_BY_LEVEL
    if level is None or level not in EXPECTED_STATS_BY_LEVEL:
        return 1.0
    exp_atk, exp_def = EXPECTED_STATS_BY_LEVEL[level]

    atk_dev = ((atk or 1500) - exp_atk) / max(exp_atk, 1)
    def_dev = ((def_val or 1500) - exp_def) / max(exp_def, 1)

    # ATK权重0.65（攻击表示更频繁），DEF权重0.35
    composite_dev = 0.65 * atk_dev + 0.35 * def_dev
    quality = 1.0 + composite_dev * 0.5

    return clamp(quality, 0.6, 1.4)
