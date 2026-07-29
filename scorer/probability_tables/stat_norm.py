"""stat_norm — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost
from model.card import CardType, MonsterType

ATK_NORM = [
    (8000, None, 6.0),   # 致命一击·单次攻击可结束游戏
    (5000, 7999, 4.5),   # OTK门槛·一次攻击过半LP
    (4000, 4999, 3.8),   # 可战破几乎所有下级+中上级
    (3000, 3999, 3.0),   # 基准上级
    (2500, 2999, 2.2),
    (2000, 2499, 1.5),
    (1600, 1999, 0.7),
    (1400, 1599, 0.50),
    (1300, 1399, 0.40),
    (1100, 1299, 0.30),
    (1000, 1099, 0.22),
    (500, 999, 0.12),
    (0, 499, 0.0),
]


DEF_NORM = [
    (5000, None, 4.0),   # 不可逾越之壁
    (4000, 4999, 3.2),
    (3000, 3999, 2.5),
    (2500, 2999, 2.0),
    (2000, 2499, 1.2),
    (1500, 1999, 0.6),
    (1000, 1499, 0.2),
    (500, 999, 0.05),
    (0, 499, 0.0),
]


LEVEL_NORMALIZATION: dict[int, float] = {1: 0.5, 2: 0.3, 3: 0.8, 4: 0.8, 5: 0.5, 6: 0.5, 7: 0.4, 8: 0.4}


LEVEL_NORM = LEVEL_NORMALIZATION  # backward compat alias

# 同等级ATK/DEF期望中位数


STAT_EXPECT: dict[int, tuple[int, int]] = {
    1: (300, 300), 2: (800, 700), 3: (1200, 1100), 4: (1700, 1400),
    5: (2000, 1700), 6: (2200, 1900), 7: (2500, 2100), 8: (2800, 2500),
    9: (2900, 2600), 10: (3200, 2800), 11: (3500, 3000), 12: (4000, 3500),
}


EXPECTED_STATS_BY_LEVEL = STAT_EXPECT  # spec §5.4 alias

# ===== 原子效果基准价值 =====
# 从 registry/atom_catalog.py 派生，后向兼容别名
