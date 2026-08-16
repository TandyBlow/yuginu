"""ti_trigger — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost

TI_TRIGGER_PROBABILITY = {
    "ACTIVE_CERTAIN": 1.0,      # C的效果是主动发动且激活后必然产生该产出
    "MANDATORY": 1.0,           # C的效果是必发效果（mandatory）
    "OPTIONAL_CONDITIONAL": 0.8,  # C的效果是选发但有明确条件（如"1回合1次"）
    "OPPONENT_COOPERATION": 0.3,  # C的效果触发需要对手配合（如"对方把怪兽召唤时"）
    "OPPONENT_TURN": 0.6,        # C的效果触发在对手回合（如"对方回合也能发动"）
    "RESPONSIVE_CONTENT": 0.65,  # 2026-08-16 阶段B: 响应型触发+内容约束（灰流丽型，响应任意玩家但限定检索/特召/送墓scope）
    "COMPOUND_TRIGGER": None,    # C的效果为复合延迟触发 → compound_trigger_prob（动态计算）
}


# ===== P60-TI-ALIGN: 匹配精度折扣（Matching Precision Discounts） =====
# spec §2.4.2 "匹配精度折扣"
# 当TI匹配时无法确认附加条件是否满足，应用折扣因子


TI_PRECISION_DISCOUNT = {
    "UNCERTAIN_ADDITIONAL_CONDITION": 0.7,  # 附加条件明显但数据不足
    "PURE_TYPE_MATCH": 1.0,                  # 无附加条件（纯类型匹配）
    "TRIGGER_CONSTRAINT_FILTERED": 0.85,     # 有TriggerConstraint过滤后仍然匹配
    "SUMMON_TYPE_MISMATCH": 0.5,             # 具体召唤方式→泛用特召触发（spec：同调召唤产出→ON_SPECIAL_SUMMON×0.5）
    "BANISH_GENERIC_DISCOUNT": 0.7,          # 泛用除外触发（ON_BANISHED无来源限定×0.7）
}


# ===== P60-TI-ALIGN: TI timing_modifier（场合 vs 时 折扣） =====
# spec TI_score伪码：timing_modifier = 1.0 if X.effects[matched].timing_word == "场合" else 0.6


TI_TIMING_MODIFIER = {
    "IF": 1.0,      # 场合 → 无miss timing风险
    "WHEN": 0.6,     # 时 → 存在miss timing风险
    "AT_THE_MOMENT_OF": 1.0,  # 之际 → 同场合
}


PROACTIVE_TRIGGERS = {
    "IGNITION": 1.5, "IGNITION_FROM_HAND": 1.5, "IGNITION_FROM_PENDULUM_ZONE": 1.5,
    "ON_ACTIVATION": 1.5, "ON_ACTIVATION_CONDITIONAL": 1.5, "ON_ATTACK_DECLARED": 1.5,
    "ON_DESTROYED_BY_OPPONENT": 1.0,  # 被动触发（对方破坏）→无主动修正
    "ON_BATTLE_DESTROYED_OPPONENT_MONSTER": 1.5, "ON_DAMAGE_STEP_START": 1.5,
    "ON_DAMAGE_STEP_CALC": 1.5, "ON_DAMAGE_STEP_AFTER": 1.5, "ON_DAMAGE_STEP_END": 1.5,
    # P48-FIX-5: 被效果破坏可通过己方主动效果触发（自毁→浮游链）
    "ON_EFFECT_DESTROYED": 1.5, "ON_DESTROYED": 1.35,
    # Framework-specified exceptions:
    "ON_FLIP": 1.2,  # 不完全可控（需等待翻开）
    "ON_TRIBUTED": 1.5,  # 自身约束时才1.5，泛用0.20无修正
    # P49-FIX-2: 非自身主语战斗破坏——可通过己方怪兽主动攻击触发
    "ON_BATTLE_DESTROYED_MONSTER_ALL": 1.35,
    "ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER": 1.35,
    # CONDITIONAL_IGNITION: 条件满足时可主动发动
    "CONDITIONAL_IGNITION_FROM_HAND": 1.3,
    "CONDITIONAL_IGNITION_FROM_GY": 1.3,
    "CONDITIONAL_IGNITION_FROM_HAND_GY": 1.3,
    "CONDITIONAL_IGNITION_FROM_BANISH": 1.3,
    "CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE": 1.3,
    # P60-TI-ALIGN: ON_ADDED_TO_HAND——检索可主动触发
    "ON_ADDED_TO_HAND": 1.5,
}


DEFAULT_PROACTIVE_CORRECTION = 1.5

# ===== PENDULUM_PLACEMENT ISD 路径常量 =====
# §4.1.1: 灵摆怪兽的第二种出场路径，不受通召权限制，类似于魔法卡直接发动


GENERIC_GY_THREAT_LEVELS: dict[str, float] = {
    "D.D.乌鸦类手坑除外": 0.25,      # 泛用side卡，环境出现率约25%
    "墓穴的指名者": 0.40,            # 主流泛用卡，出现率约40%
    "王家之谷等墓地封锁": 0.15,      # 特定卡组side，出现率约15%
    "屋敷童等墓地效果无效": 0.20,    # 泛用手坑，出现率约20%
}

# 可主动触发的修正
