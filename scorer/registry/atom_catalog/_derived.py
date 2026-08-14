"""_derived — 由 atom_catalog.py 拆出"""


from collections import defaultdict
from ._spec import AtomSpec
from ._data_a import _CATALOG_A
from ._data_b import _CATALOG_B
from ._data_c import _CATALOG_C
from ._data_d import _CATALOG_D

ATOM_CATALOG: dict[str, AtomSpec] = {**_CATALOG_A, **_CATALOG_B, **_CATALOG_C, **_CATALOG_D}


# ===== 派生数据 =====


def build_base_values() -> dict[str, float]:
    """从 ATOM_CATALOG 派生 ATOM_BASE_VALUES"""
    return {k: v.base_value for k, v in ATOM_CATALOG.items()}


def build_atom_to_events() -> dict[str, list[str]]:
    """从 ATOM_CATALOG 派生 原子→事件 映射"""
    return {k: v.produces_events for k, v in ATOM_CATALOG.items() if v.produces_events}


def build_event_to_atoms() -> dict[str, list[str]]:
    """从 ATOM_CATALOG 派生 事件→原子 映射（反向索引）"""
    result: dict[str, list[str]] = defaultdict(list)
    for name, spec in ATOM_CATALOG.items():
        for event in spec.produces_events:
            if name not in result[event]:
                result[event].append(name)
    return dict(result)


def build_damage_factors() -> dict[str, float | None]:
    """P52-FIX-2: 从 ATOM_CATALOG 派生 damage_amount_factor 映射表
    ATOM_BASE_VALUES扩展列——LP_DAMAGE类原子按damage_amount分段缩放时使用
    """
    return {k: v.damage_amount_factor for k, v in ATOM_CATALOG.items() if v.damage_amount_factor is not None}


# 预计算（模块加载时执行一次）


ATOM_BASE_VALUES: dict[str, float] = build_base_values()


ATOM_TO_EVENTS: dict[str, list[str]] = build_atom_to_events()


EVENT_TO_ATOMS: dict[str, list[str]] = build_event_to_atoms()


ATOM_DAMAGE_FACTORS: dict[str, float | None] = build_damage_factors()
