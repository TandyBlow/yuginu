"""lock_penalties — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost
from model.card import CardType, MonsterType

SELF_LOCK_PENALTIES: dict[str, float] = {
    "LOCK_NO_SS_AT_ALL": -4.0, "LOCK_NO_SS_FROM_DECK": -1.5,
    "LOCK_NO_SS_FROM_EXTRA": -2.0, "LOCK_NO_SS_FROM_GY": -1.0,
    "LOCK_NO_SS_FROM_HAND": -1.2, "LOCK_NO_NORMAL_SUMMON": -1.5,
    "LOCK_NO_MONSTER_EFFECT": -2.5, "LOCK_NO_SPELL_TRAP": -1.5,
    "LOCK_NO_ATTACK": -1.0, "LOCK_ONLY_ARCHETYPE_SS": -0.5,
    "LOCK_SYNCHRO_ONLY": -0.8,
    # 补充6 §4.3 spec: 召唤限制
    "LOCK_NO_SS_SPECIFIC_RACE": -0.8,       # 不能把特定种族怪兽特召
    "LOCK_NO_SS_SPECIFIC_ATTRIBUTE": -0.8,  # 不能把特定属性怪兽特召
    "LOCK_NO_SS_SPECIFIC_CARD_TYPE": -1.0,  # 不能把融合/同调/超量/链接怪兽特召（单一类型）
    # §4.3 spec 锁定类型表
    "LOCK_SS_ONLY_ATTRIBUTE": -1.5,     # "不是[属性]属性怪兽不能特殊召唤"
    "LOCK_SS_ONLY_ARCHETYPE_CARD": -0.4,  # 仅限字段卡特殊召唤
    # §4.3: 额外卡组类型自肃——不是[融合/同调/...]怪兽不能从额外卡组特殊召唤
    "LOCK_SS_FROM_ED_ONLY_TYPE": -1.0,
    # §4.3: 召唤·特殊召唤双重自肃
    "LOCK_NO_NS_SS_THIS_TURN": -3.0,
    # §4.3: 伤害封锁
    "LOCK_NO_BATTLE_DAMAGE": -0.5,
    "LOCK_NO_EFFECT_DAMAGE": -0.5,
    # §2.4.1.4 / §4.3: 灵摆召唤专用自肃（范围仅限灵摆召唤，比全特殊召唤宽松）
    "LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE": -0.8,   # 仅灵摆召唤属性限制
    "LOCK_PENDULUM_SUMMON_ONLY_RACE": -0.8,        # 仅灵摆召唤种族限制
    "LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE": -1.0,   # 仅灵摆召唤字段限制
    "LOCK_NO_PENDULUM_SS_AT_ALL": -1.0,         # 不能灵摆召唤（但仍可其他特殊召唤）
    # §4.3: 自肃类型基准惩罚（spec §4.3 锁定类型表）
    "LOCK_SS_ONLY_ARCHETYPE": -2.0,   # "不是[字段]怪兽不能特殊召唤"
    "LOCK_SS_ONLY_TYPE": -1.5,        # "不是[融合/同调/超量/链接]怪兽不能特殊召唤"
    "LOCK_SS_ONLY_RACE": -1.5,        # "不是[种族]族怪兽不能特殊召唤"
    # §4.3: 使用方式限制（由 _use_restriction_penalty 精细化计算）
    "LOCK_USE_AS_MATERIAL_RESTRICTION": -1.5,
    # §4.3: 1回合效果发动次数限制
    "LOCK_ONLY_ONE_EFFECT_PER_TURN": -0.5,
    # §4.3: 条件性离场方式修改（RIDER_CONDITIONAL_LEAVE_MODIFY）
    "LOCK_LEAVE_FIELD_MODIFY": -1.0,
}


# ===== §4.3.1 FIELD_STATE_CONSTRAINT（场域状态约束）扣分表 =====
# P50-ARCH-1: 场域状态约束，独立于自肃（LOCK_*）
# 扣分反映场域状态层面的设计成本，与玩家行为自肃叠加


FIELD_STATE_CONSTRAINT_PENALTIES: dict[str, float] = {
    "FIELD_ARCHETYPE_LIMIT": -1.5,     # 基础值，最终公式: -1.5 + (limit-1)×0.5
    "NAME_ON_FIELD_LIMIT": -1.0,        # 同名在场限制
    "CARD_TYPE_ON_FIELD_LIMIT": -2.0,   # 卡片类型在场限制
}


DURATION_MODIFIERS: dict[str, float] = {
    "PERMANENT": 1.0, "TURN_END": 0.8, "THIS_TURN": 1.0,
    "WHILE_ON_FIELD": 0.9, "WHILE_ON_FIELD_THIS_TURN": 0.25,
    "DUEL": 1.5,
}

# 补充6 §4.3 spec: 自肃时限修正（spec名 DURATION_PENALTY_MODIFIERS）


DURATION_PENALTY_MODIFIERS: dict[str, float] = {
    "PERMANENT": 1.0,       # 永久自肃（全额扣分）
    "THIS_TURN": 0.35,      # 仅当回合（扣35%）
    "WHILE_ON_FIELD": 0.60, # 在场时（扣60%）
    "POST_ACTIVATION": 0.50,# 效果发动后（扣50%）
}

# §4.3: 自肃时间窗口乘数（timing字段的折扣系数）


TIMING_MODIFIERS: dict[str, float] = {
    "POST_ACTIVATION": 0.7,  # 发动后生效，可先做其他操作
    "TURN_LOCK": 1.0,        # 全局回合锁定，无顺序灵活性
    "IMMEDIATE": 1.2,        # 立即生效，无法先做其他操作
}

# ICP缩放：将raw contribution映射到0~10
