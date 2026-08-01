"""opponent_estimates — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost
from model.card import CardType, MonsterType

OPPONENT_REMOVAL_EXPECTED_TURN = 2


MONSTER_NATURAL_SURVIVAL = 0.3

# §9.2: 各离场方式概率估算


LEAVE_FIELD_PROB = {
    'EFFECT_DESTROY_SEND_BANISH': 0.65,
    'BATTLE_DESTROY_LOW_ATK': 0.5,      # ATK < 2000
    'BATTLE_DESTROY_MID_ATK': 0.3,      # 2000 ≤ ATK < 3000（2026-08-02 补档，线性插值中点）
    'BATTLE_DESTROY_HIGH_ATK': 0.1,     # ATK ≥ 3000
    'USED_AS_MATERIAL_COMBO': 0.5,
    'USED_AS_MATERIAL_CONTROL': 0.1,
    'WHEN_MISS_TIMING_RATE': 0.4,
}

# lookup_norm() 已迁移至 utils.py (见顶部 import)


# ===== P56-FIX-2: RETURN_TO_DECK 位置子类型折扣 =====


OPPONENT_ATK_ESTIMATES: dict[str, float] = {
    "GENERIC_LOW_LEVEL": 1800,
    "GENERIC_HIGH_LEVEL": 2800,
    "LINK_MONSTER": 2200,
    "XYZ_MONSTER": 2500,
    "FUSION_MONSTER": 2800,
    "SYNCHRO_MONSTER": 2600,
}


OPPONENT_DEF_ESTIMATE = 1500  # 下级期望守备力


# ===== P22: 发动时状态条件概率 P_state 默认估算模型 =====


ZONE_OCCUPANCY_PROBS: dict[str, float] = {
    "PENDULUM_ZONE": 0.35,       # 仅灵摆卡组使用灵摆区，且不是每局都有卡在灵摆区
    "FIELD_MONSTER": 0.90,       # 几乎每局都有怪兽在场
    "BOTH_FIELD_MONSTER": 0.80,  # 双方场上都有怪兽
    "FIELD": 0.90,               # 己方场上有卡（通用）
    "SPELL_TRAP_ZONE": 0.60,     # 魔法陷阱区通常有卡（spec: 魔陷区=0.60）
}
