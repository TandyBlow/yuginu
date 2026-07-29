"""atom_values — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost
from model.card import CardType, MonsterType

ATOM_BASE_VALUES: dict[str, float] = dict(_CATALOG_BASE_VALUES)

# 本地追加项（不在主注册表中的自定义类型）如有需要在此添加:
# ATOM_BASE_VALUES["CUSTOM_TYPE"] = 1.0


# ===== 自肃扣分 =====
