"""frequency_quality — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost
from model.card import CardType, MonsterType

SPELL_SPEED: dict[int, float] = {0: 1.0, 1: 1.0, 2: 1.3, 3: 1.5}

# ===== 来源位置乘数 =====
# P44-GAP-3C: 多区域OR选择时的对手优化策略模型
# 对方按区域'损失价值'从低到高排序选择，优先级从高到低：
# 1. 额外卡组（最不痛）→ 2. 场上（较不痛）→ 3. 手卡（较痛）→ 4. 墓地（最痛）


QUALITY: dict[str, float] = {
    "SELF_ONLY": 1.0, "EXACT_NAME": 0.90, "ARCHETYPE": 0.65,
    "ARCHETYPE_MONSTER": 0.55, "ARCHETYPE_CARD": 0.60,
    "RACE": 0.80, "ATTRIBUTE": 0.80, "LEVEL_EXACT": 0.70,   # P28: 精确等级目标池更窄→更低
    "LEVEL_RANGE": 0.75, "ATK_RANGE": 0.72,                # P28: 等级范围更宽→更高
    "MONSTER_CARD_TYPE_SINGLE": 0.75, "ABILITY": 0.70, "CARD_TYPE": 0.85,
    "ANY_MONSTER": 1.0, "ANY_CARD": 1.0,
    # P55-ARCH-1: LINK_STATE scope quality
    "LINK_STATE_LINKED": 0.70,           # 仅连接状态的候选≈70%
    "LINK_STATE_MUTUAL_LINKED": 0.55,   # 互相连接状态≈55%
    "LINK_STATE_EXTRA_LINKED": 0.20,    # 额外连接状态≈20%
    # P56-ARCH-1: SUMMON_ORIGIN scope quality
    "SUMMON_ORIGIN_FROM_EXTRA_DECK": 0.65,
    "SUMMON_ORIGIN_FROM_HAND": 0.80,
    "SUMMON_ORIGIN_FROM_GY": 0.25,
    "SUMMON_ORIGIN_FROM_BANISH": 0.30,
    "SUMMON_ORIGIN_RITUAL_SUMMONED": 0.40,
    # P30-GAP-4/P49-FIX-9: BATTLE_REFERENCE scope quality
    # 战斗中刚被破坏的怪兽精确可指代，quality=0.95
    "BATTLE_REFERENCE": 0.95,
    "BATTLE_REFERENCE_BATTLE_PARTICIPANT": 0.95,
    "BATTLE_REFERENCE_BATTLE_DESTROYED_TARGET": 0.95,
    # P28-ISSUE-2: SPATIAL scope quality——空间位置约束
    "SPATIAL_LINKED_ZONE": 0.65,
    "SPATIAL_LINK_ARROW_POINTS_TO": 0.65,
    "SPATIAL_SAME_COLUMN": 0.55,
    "SPATIAL_ADJACENT_ZONE": 0.70,
    # P28-ISSUE-2: ZONE scope quality——区域类型约束
    "ZONE_MAIN_MONSTER_ZONE": 0.95,
    "ZONE_EXTRA_MONSTER_ZONE": 0.50,
    "ZONE_PENDULUM_ZONE": 0.60,
    # BATTLE_POSITION scope quality (spec §3.1)
    "BATTLE_POSITION_FACEUP_DEFENSE": 0.75,
    "BATTLE_POSITION_FACEDOWN_DEFENSE": 0.65,
    "BATTLE_POSITION_ANY_DEFENSE": 0.70,
    "BATTLE_POSITION_FACEUP_ATTACK": 1.0,
    # backward compatibility (direct scope_type keys)
    "LINKED_ZONE": 0.65,
    "LINK_ARROW_POINTS_TO": 0.65,
    "SAME_COLUMN": 0.55,
    "ADJACENT_ZONE": 0.70,
    "MAIN_MONSTER_ZONE": 0.95,
    "EXTRA_MONSTER_ZONE": 0.50,
    "PENDULUM_ZONE": 0.60,
}


AND_COMPACT_PENALTY = 0.95

# ===== 频率限制乘数 =====


FREQUENCY: dict[str, float] = {
    "HARD_OPT_CARDNAME": 1.0, "HARD_OPT_CARDNAME_VARIANT_LAUNCH": 1.0,
    "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF": 1.0,
    "HARD_OPT_PER_EFFECT": 1.0, "HARD_OPT_PER_EFFECT_SINGLE": 1.0,
    "HARD_OPT_PER_EFFECT_SELECTIVE": 1.0,  # §2.5: 选择性HARD_OPT
    "HARD_OPT_DUEL": 1.0,  # §2.5: HARD_OPT_DUEL
    "CHOOSE_ONE_PER_TURN": 1.0,
    "SUMMON_FREQ_NONE": 1.0,
    "SUMMON_FREQ_HARD_OPT_PER_TURN": 1.0,
    "SUMMON_FREQ_HARD_OPT_DUEL": 1.0,
    "ONE_TIME_USE": 1.0, "SOFT_OPT": 1.5, "NO_RESTRICTION": 2.0,
    "RESOURCE_BOUNDED": 1.3,  # §2.5: 1.0 + 0.3×(max_uses-1), 默认max_uses=2→×1.3, 动态计算见 _aggregate_frequency
    # P52-FIX-8: 频率乘数显式化
    "TWICE_PER_TURN": 1.7,            # 介于ONE_TIME_USE(×1.0)和NO_RESTRICTION(×2.0)之间
    "OPT_OPPONENT_TURN": 1.35,        # 对方回合也可使用
    "SOFT_OPT_PER_EFFECT": 1.5,       # 每回合1次(软限制)
    "OR_OUTPUT_ONE_PER_TURN": 1.3,    # 二选一每回合1次
    "PER_ZONE_ENTRY_ONE_TIME_USE": 1.25,  # P57-FIX-6: 每次进入区域后可N次
    "SHARED_OPT": 1.0,                # P54-FIX-5: 共享OPT(使用max聚合而非独立乘数)
}

# ===== timing_window 完整表 =====


SOURCE_LOCATION: dict[str, float] = {
    "HAND": 0.8, "DECK": 1.6, "GY": 1.5, "BANISH": 1.4,
    "EXTRA_DECK": 1.6, "EXTRA_DECK_FORMAL": 1.2, "FIELD": 0.9,
    "PENDULUM_ZONE": 1.2,  # P57-FIX-1: 灵摆区来源
    "EXTRA_DECK_FACEDOWN": 0.8,
}

# ===== Scope Quality 乘数 =====


OPPONENT_ZONE_PREFERENCE: dict[str, float] = {
    "OPPONENT_EXTRA_DECK": 0.30,
    "OPPONENT_FIELD": 0.50,
    "OPPONENT_HAND": 0.70,
    "OPPONENT_GY": 0.80,
}
