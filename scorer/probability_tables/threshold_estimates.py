"""threshold_estimates — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost

_STAT_FUNC_TO_TYPE = {
    "atk + def": "ATK_DEF_SUM",
    "atk":       "ATK_SUM",
    "def":       "DEF_SUM",
    "level":     "LEVEL_SUM",
}


def estimate_tributes_for_threshold(threshold: int, threshold_type: str = "ATK_DEF_SUM") -> int:
    """P53-ARCH-6: 估算阈值型解放cost所需的期望解放数量（简化版）
    N_expected = ceil(threshold / avg_stat_in_pool)

    threshold_type 同时接受 spec §3.4.5 的 stat_func 命名
    （"atk + def" / "atk" / "def" / "level"）和代码内部命名
    （"ATK_DEF_SUM" / "ATK_SUM" / "DEF_SUM" / "LEVEL_SUM"）。
    """
    import math
    normalized = _STAT_FUNC_TO_TYPE.get(threshold_type, threshold_type)
    if normalized == "ATK_DEF_SUM":
        avg_stat = 3000
    elif normalized == "LEVEL_SUM":
        avg_stat = 4
    elif normalized == "DEF_SUM":
        avg_stat = 1200
    elif normalized == "ATK_SUM":
        avg_stat = 1500
    else:
        avg_stat = threshold / 4
    return max(1, math.ceil(threshold / max(avg_stat, 500)))


# ===== P56-ARCH-2: TriggerSubject timing_window修正 =====


LP_DAMAGE_THRESHOLDS: list[tuple[int, int | None, float]] = [
    (5000, None, 1.2),   # ≥5000→致命级
    (4000, 4999, 1.0),   # ≥4000→强力烧血
    (2000, 3999, 0.80),  # 2000~4000→中量
    (1000, 1999, 0.50),  # 1000~2000→标准
    (500, 999, 0.30),    # 500~1000→轻量
    (0, 499, 0.18),      # ≤500→微小影响
]


def lookup_lp_damage_base(damage: float) -> float:
    """P52-FIX-2: 按伤害量查 LP_DAMAGE 分段 base_value（icp.md §3.2.2 L5911）。

    档位值即 base（替代旧的固定 0.5）；未落入任何档位（如负值）按最低档 0.18。
    """
    for hi, lo, val in LP_DAMAGE_THRESHOLDS:
        if damage >= hi and (lo is None or damage <= lo):
            return val
    return 0.18


# ===== P55-ARCH-3: CoLinkModel 统一共链接概率 =====


RETURN_TO_DECK_POSITION_MODIFIERS: dict[str, float] = {
    "TOP": 0.75,     # 回卡组最上方→下次必定抽到，等效延迟检索
    "BOTTOM": 0.45,  # 回卡组最下面→长期不可用
    "RANDOM": 0.60,  # 随机洗回→时机不确定
}


# ===== P52-FIX-2: LP_DAMAGE 按伤害量分段基准值 =====
