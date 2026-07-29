"""constraint_misc — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost
from model.card import CardType, MonsterType

TRIGGER_CONSTRAINT: dict[str, float] = {
    # §2.4.2 exact values
    "OPPONENT_SPELL_ACTIVATION": 0.75,
    "OPPONENT_TRAP_ACTIVATION": 0.65,
    "OPPONENT_MONSTER_EFFECT_ACTIVATION": 0.85,
    "OPPONENT_MONSTER_IS_SPECIAL_SUMMONED": 0.70,
    "OPPONENT_SS_EXACTLY_ONE": 0.75,
    "SUMMON_TYPE_FILTER": 0.38,  # default FUSION ratio
    "SELF_LP_LOWER": 0.80,
    "FIELD_HAS_SPECIFIC_CARD": 0.60,
    "FIELD_CONDITION": 0.85,
    "GY_HAS_ARCHETYPE_CARDTYPE": 0.70,
    "DESTROYED_BY_ARCHETYPE_EFFECT": 0.40,
    # P47-SYSFIX-GAP7: 复合场上条件——要求特定卡片类型+数量
    "FIELD_CONDITION_CARDTYPE_COUNT": 0.55,
    "NOT_SELF_ACTIVATED": 0.85,
    "SELF_IN_GY": 0.85,
    "SELF_IN_BANISH": 0.80,
    "SELF_IN_MONSTER_ZONE": 0.92,
    # P57-FIX-1: 灵摆区位置约束
    "SELF_IN_PENDULUM_ZONE": 0.68,  # 卡在灵摆区的时长占比，默认0.60~0.75
    "SELF_MONSTER_IN_BATTLE": 0.90,
    "EXCLUDES_SELF_AS_PARTICIPANT": 0.92,
    # composite: 0.90 * 0.92 * 0.90 = 0.745
    "SELF_MONSTER_AND_EXCLUDES_SELF": 0.745,
    "OPPONENT_TURN": 0.70,
    "OWN_TURN": 0.80,
    "BATTLE_OPPONENT_ATK_RANGE": 0.85,
    "AFTER_CHAIN_LINK": 0.70,
    "GENERIC_TRIGGER_CONSTRAINT": 0.85,
    # P57-ARCH-3: 场上统计比较条件
    "FIELD_STAT_COMPARISON": 0.55,  # 默认P(条件满足)
    # P58: 手卡/除外/卡组数量条件
    "HAND_EMPTY": 0.75,
    "BANISH_COUNT": 0.70,
    "DECK_COUNT": 0.85,
    # P23: SELF_SPECIAL_SUMMONS_EXACT_NAME_CONSTRAINT — 自己特召特定卡名的过滤约束（见§2.4.2）
    "SELF_SPECIAL_SUMMONS_EXACT_NAME_CONSTRAINT": 0.60,
}

# ===== ATK/DEF归一化（P53-ARCH-8: 超量级非线性扩展） =====


ZERO_SELF_RESTRICTION_THRESHOLD = 0.70


DEFAULT_HANDTRAP_RATE = 0.30


DEFAULT_BOARD_BREAKER_RATE = 0.25


MONSTER_AVERAGE_FIELD_TURNS = 2


AVERAGE_DUEL_TURNS = 6


# ===== P60-TI-ALIGN: TI触发概率表（Trigger Probability Table） =====
# spec §2.4.2 "触发概率" 6行表格
# 用于TI匹配中计算C产出→D触发条件的匹配概率
