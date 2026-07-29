"""pendulum — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost
from model.card import CardType, MonsterType

PENDULUM_PLACEMENT_ISD = 9.5


# ===== CompoundTrigger 阶段存活概率 =====


PENDULUM_MATCHUP_FACTOR_BASE = 1.0  # pendulum_matchup_factor ∈[0.8~1.2]


PENDULUM_S_T_REMOVAL_FACTOR = 0.7   # S/T去除对灵摆区的影响


PENDULUM_GENERIC_REMOVAL_FACTOR = 0.3  # 通用去除对灵摆区的影响


PENDULUM_MAX_G_DRAW_PENALTY = 2.0   # 对"增殖的G"最大额外惩罚


# ===== P53-ARCH-6: 阈值收敛成本估算辅助 =====
# spec §3.4.5 stat_func 命名→代码 internal threshold_type 命名映射
