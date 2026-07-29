"""trigger_subject_location — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost
from model.card import CardType, MonsterType

TRIGGER_SUBJECT_TIMING_MODIFIERS: dict[str, float] = {
    "OPPONENT": 1.0,              # 基准（对方回合事件）
    "SELF_OR_OPPONENT": 1.20,     # 明确定义双方→比OTHER宽0.05
    "OTHER": 1.15,                # "其他卡"→包含双方但比显式OR窄
    "SELF_ONLY": 0.80,            # 仅己方→最窄
}

# ===== P56-ARCH-2: TriggerSubject opponent_turn_surprise溢价 =====


TRIGGER_SUBJECT_SURPRISE_PREMIUM: dict[str, float] = {
    "OPPONENT": 1.10,
    "SELF_OR_OPPONENT": 1.05,
    "OTHER": 1.05,               # 不能对自己产生"惊喜阻抗"→折扣
    "SELF_ONLY": 0.0,
}


# ===== P56-ARCH-3: 指名卡位置条件概率 =====


DEFAULT_LOCATION_PROBS: dict[str, float] = {
    'GY': 0.55,       # 通常魔法/速攻魔法使用后自然进墓地
    'FIELD': 0.70,    # 场上怪兽极易存在
    'HAND': 0.45,     # 手卡资源是不确定的
    'BANISH': 0.15,   # 除外区通常为空
    'DECK': 0.90,     # 卡组中最容易存在（检索即可）
}


NAMED_CARD_LOCATION_PROB: dict[str, float] = dict(DEFAULT_LOCATION_PROBS)
NAMED_CARD_LOCATION_PROB["EXTRA_DECK"] = 0.50


# ===== P56-ARCH-1: SUMMON_ORIGIN quality multipliers =====


SUMMON_ORIGIN_FIELD_PRESENCE: dict[str, float] = {
    "FROM_EXTRA_DECK": 0.65,
    "FROM_HAND": 0.80,
    "FROM_GY": 0.25,
    "FROM_BANISH": 0.30,
    "FROM_MAIN_DECK": 0.85,
    "RITUAL_SUMMONED": 0.40,
}


# ===== P55-FIX-3: 对方怪兽期望ATK（环境估算） =====
