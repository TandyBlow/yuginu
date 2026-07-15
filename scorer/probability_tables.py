"""
probability_tables.py — 全局概率常量与查找表
所有评分中使用的魔数集中于此，单点修改即可全局生效。

注：ATOM_BASE_VALUES 从 registry/atom_catalog.py 派生
    正则库已迁至 parser/regex_library.py
    工具函数已迁至 utils.py
"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost
from model.card import CardType, MonsterType

# 后向兼容：从 utils.py 重导出
estimate_variable_cost = _estimate_variable_cost

# ===== 维度权重 =====
WEIGHTS_WITH_OPPONENT = [0.20, 0.25, 0.30, 0.15, 0.10]   # D₁~D₅
WEIGHTS_WITHOUT_OPPONENT = [0.235, 0.294, 0.353, 0, 0.118]

# ===== timing_word 乘数 =====
TIMING_WORD: dict[str, float] = {
    "IF": 1.0, "WHEN": 0.85, "AT_THE_MOMENT_OF": 1.0,
}


def get_timing_word_multiplier(timing_word: str) -> float:
    """
    P42-CR-2修正：
    - IF（场合）：×1.0（不卡时点）
    - WHEN（时）：×0.85（可能miss timing）
    - AT_THE_MOMENT_OF（之际）：×1.0（不会miss timing，"之际"窗口窄度已由timing_window单独建模）
    """
    return TIMING_WORD.get(timing_word, 1.0)


# ===== Spell Speed 乘数 =====
SPELL_SPEED: dict[int, float] = {0: 1.0, 1: 1.0, 2: 1.3, 3: 1.5}

# ===== 来源位置乘数 =====
# P44-GAP-3C: 多区域OR选择时的对手优化策略模型
# 对方按区域'损失价值'从低到高排序选择，优先级从高到低：
# 1. 额外卡组（最不痛）→ 2. 场上（较不痛）→ 3. 手卡（较痛）→ 4. 墓地（最痛）
OPPONENT_ZONE_PREFERENCE: dict[str, float] = {
    "OPPONENT_EXTRA_DECK": 0.30,
    "OPPONENT_FIELD": 0.50,
    "OPPONENT_HAND": 0.70,
    "OPPONENT_GY": 0.80,
}

SOURCE_LOCATION: dict[str, float] = {
    "HAND": 0.8, "DECK": 1.6, "GY": 1.5, "BANISH": 1.4,
    "EXTRA_DECK": 1.6, "EXTRA_DECK_FORMAL": 1.2, "FIELD": 0.9,
    "PENDULUM_ZONE": 1.2,  # P57-FIX-1: 灵摆区来源
    "EXTRA_DECK_FACEDOWN": 0.8,
}

# ===== Scope Quality 乘数 =====
QUALITY: dict[str, float] = {
    "SELF_ONLY": 1.0, "EXACT_NAME": 0.90, "ARCHETYPE": 0.65,
    "ARCHETYPE_MONSTER": 0.55, "ARCHETYPE_CARD": 0.60,
    "RACE": 0.80, "ATTRIBUTE": 0.80, "LEVEL_EXACT": 0.75,
    "LEVEL_RANGE": 0.70, "ATK_RANGE": 0.72,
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
TIMING_WINDOW: dict[str, float] = {
    "IGNITION": 1.0, "IGNITION_FROM_HAND": 1.0,
    "IGNITION_FROM_PENDULUM_ZONE": 1.0, "ON_ACTIVATION": 1.0, "ON_ACTIVATION_CONDITIONAL": 1.0,
    "ON_SUMMON": 1.0, "ON_NORMAL_SUMMON": 0.70, "ON_SPECIAL_SUMMON": 0.45,
    "ON_PENDULUM_SUMMON": 0.35, "ON_SYNCHRO_SUMMON": 0.40,
    "ON_FUSION_SUMMON": 0.38, "ON_XYZ_SUMMON": 0.45,
    "ON_LINK_SUMMON": 0.55, "ON_RITUAL_SUMMON": 0.30,
    "ON_FLIP_SUMMON": 0.20, "ON_FLIP": 0.42,
    "ON_SPECIAL_SUMMON_ATTEMPT": 0.10,
    "ON_DESTROYED": 0.45, "ON_BATTLE_DESTROYED": 0.30,
    "ON_EFFECT_DESTROYED": 0.35, "ON_SENT_TO_GY": 0.55,
    "ON_DESTROYED_BY_OPPONENT_EFFECT": 0.25,
    "ON_DESTROYED_BY_OPPONENT_BATTLE": 0.35,
    "ON_DESTROYED_BY_OWN": 0.40,
    "ON_SENT_TO_GY_BY_OPPONENT": 0.28,
    "ON_SENT_TO_GY_BY_OWN": 0.35,
    "ON_BANISHED_BY_OPPONENT": 0.22,
    "ON_LEFT_FIELD_BY_OPPONENT": 0.30,
    "ON_LEAVE_FIELD": 0.70, "ON_BANISHED": 0.30,
    "ON_BANISHED_FROM_HAND": 0.22, "ON_BANISHED_FROM_GY": 0.28,
    "ON_BANISHED_FROM_HAND_GY": 0.25, "ON_BANISHED_FROM_FIELD": 0.35,
    "ON_BANISHED_FROM_DECK": 0.10, "ON_TRIBUTED": 0.25,
    "ON_RETURNED_TO_HAND": 0.15, "ON_RETURNED_TO_DECK": 0.10,
    "ON_USED_AS_MATERIAL": 0.45, "ON_ATTACK_DECLARED": 0.50,
    "ON_BATTLE_DAMAGE": 0.35, "ON_BATTLE_DESTROYED_OPPONENT_MONSTER": 0.35,
    "ON_DAMAGE_STEP": 0.20, "ON_DAMAGE_STEP_START": 0.25,
    "ON_DAMAGE_STEP_CALC": 0.10, "ON_DAMAGE_STEP_AFTER": 0.30,
    "ON_DAMAGE_STEP_END": 0.25, "ON_OTHER_CARD_ACTIVATE": 0.40,
    "ON_TARGETED": 0.30, "ON_CHAIN": 0.25, "ON_EQUIPPED": 0.28,
    # §2.4.0.2: ON_TARGETED 子类型 timing_window
    "ON_TARGETED_ATTACK_TARGET": 0.75,
    "ON_TARGETED_EFFECT_TARGET": 0.30,
    "ON_TARGETED_BOTH": 0.75,
    "ON_EFFECT_DAMAGE": 0.35, "ON_DETACHED_AS_XYZ_MATERIAL": 0.28,
    "ON_ATTACHED_AS_XYZ_MATERIAL": 0.20,
    "ON_END_PHASE": 0.75, "ON_STANDBY_PHASE": 0.85,
    "ON_MAIN_PHASE": 0.95, "ON_BATTLE_PHASE": 0.90,
    "ON_DRAW": 0.30, "ON_DISCARD": 0.25, "ON_LP_CHANGE": 0.40,
    # P60-TI-ALIGN: ON_ADDED_TO_HAND——检索/加入手卡触发
    "ON_ADDED_TO_HAND": 0.35,
    "PASSIVE": 1.0, "PASSIVE_SUBSTITUTE": 1.0, "PENDULUM_SCALE_PASSIVE": 1.0, "ON_ANY": 1.0,
    # P49-FIX-2: 非自身主语战斗破坏触发
    "ON_BATTLE_DESTROYED_MONSTER_ALL": 0.30,
    "ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER": 0.17,
    # P57-ARCH-2: 观察者型触发条件族
    "ON_EFFECT_TARGETING_ARCHETYPE": 0.35,
    "ON_EFFECT_TARGETING_EXACT_NAME": 0.28,
    "ON_EFFECT_TARGETING_CARD_TYPE": 0.32,
    "ON_ANY_EFFECT_TARGETING": 0.40,
    # P51-ARCH-1/2: 条件性PASSIVE变体
    "CONDITIONAL_NORMAL_SUMMON_MODIFICATION": 0.60,
    "PASSIVE_CONDITIONAL_SELF_RESTRICTION": 0.55,
    "PASSIVE_CONDITIONAL_SELF_DESTROY": 1.0,
    "PASSIVE_META_GRANT": 1.0,
    # P50-ARCH-1: 字段级场上数量锁（永续场域约束，spell_speed=0）
    "FIELD_ARCHETYPE_LIMIT": 1.0,
    # P24/P27: 使用方式增益（祭品倍化/素材角色翻转）——spell_speed=0不进入连锁，自动适用
    "USE_FACILITATION": 1.0,
    # CONDITIONAL_IGNITION 变体：基础窗口1.0 × 条件满足概率
    "CONDITIONAL_IGNITION_FROM_HAND": 0.75,
    "CONDITIONAL_IGNITION_FROM_GY": 0.65,
    "CONDITIONAL_IGNITION_FROM_HAND_GY": 0.70,
    "CONDITIONAL_IGNITION_FROM_BANISH": 0.60,
    "CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE": 0.70,
    "UNKNOWN": 0.50,

    # P23/SELF_SPECIAL_SUMMONS_EXACT_NAME: 派生自ON_SPECIAL_SUMMON
    # 公式: 0.45 (特召触发) × 0.60 (精确卡名) × 0.80 (自身特召) = 0.216
    "SELF_SPECIAL_SUMMONS_EXACT_NAME": 0.216,

    # AUTO_APPLY_ON_SUMMON: 召唤时自动适用的永续/临时效果
    # 召唤瞬间自动适用，不依赖触发窗口，值为1.0
    "AUTO_APPLY_ON_SUMMON": 1.0,

    # AUTO_APPLY_FLAG_THEN_TRIGGER: 复合触发（一级事件标记+二级阶段触发）
    # 基础值1.0，实际窗口由CompoundTrigger复合概率在ICP中计算
    "AUTO_APPLY_FLAG_THEN_TRIGGER": 1.0,
}

# ===== P39-8 通用墓地脆弱性威胁等级 =====
# 对手可通过以下泛用手段干扰墓地中的任何怪兽：
# 1. 墓地除外系（D.D.乌鸦、墓穴的指名者等）→ 将C从墓地除外
# 2. 墓地效果无效系（墓穴的指名者、技能抽取等适用墓地的无效类）→ 无效墓地效果
# 3. 墓地封锁系（王家之谷等）→ 禁止墓地卡的效果发动/特殊召唤
GENERIC_GY_THREAT_LEVELS: dict[str, float] = {
    "D.D.乌鸦类手坑除外": 0.25,      # 泛用side卡，环境出现率约25%
    "墓穴的指名者": 0.40,            # 主流泛用卡，出现率约40%
    "王家之谷等墓地封锁": 0.15,      # 特定卡组side，出现率约15%
    "屋敷童等墓地效果无效": 0.20,    # 泛用手坑，出现率约20%
}

# 可主动触发的修正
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
PENDULUM_PLACEMENT_ISD = 9.5


# ===== CompoundTrigger 阶段存活概率 =====
PHASE_SURVIVAL: dict[str, float] = {
    "ON_END_PHASE": 0.70, "ON_STANDBY_PHASE": 0.85,
    "ON_BATTLE_PHASE": 0.90, "ON_MAIN_PHASE": 0.95,
}

# ===== TriggerConstraint 专用乘数 =====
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
ATK_NORM = [
    (8000, None, 6.0),   # 致命一击·单次攻击可结束游戏
    (5000, 7999, 4.5),   # OTK门槛·一次攻击过半LP
    (4000, 4999, 3.8),   # 可战破几乎所有下级+中上级
    (3000, 3999, 3.0),   # 基准上级
    (2500, 2999, 2.2),
    (2000, 2499, 1.5),
    (1600, 1999, 0.7),
    (1400, 1599, 0.50),
    (1300, 1399, 0.40),
    (1100, 1299, 0.30),
    (1000, 1099, 0.22),
    (500, 999, 0.12),
    (0, 499, 0.0),
]

DEF_NORM = [
    (5000, None, 4.0),   # 不可逾越之壁
    (4000, 4999, 3.2),
    (3000, 3999, 2.5),
    (2500, 2999, 2.0),
    (2000, 2499, 1.2),
    (1500, 1999, 0.6),
    (1000, 1499, 0.2),
    (500, 999, 0.05),
    (0, 499, 0.0),
]
LEVEL_NORMALIZATION: dict[int, float] = {1: 0.5, 2: 0.3, 3: 0.8, 4: 0.8, 5: 0.5, 6: 0.5, 7: 0.4, 8: 0.4}
LEVEL_NORM = LEVEL_NORMALIZATION  # backward compat alias

# 同等级ATK/DEF期望中位数
STAT_EXPECT: dict[int, tuple[int, int]] = {
    1: (300, 300), 2: (800, 700), 3: (1200, 1100), 4: (1700, 1400),
    5: (2000, 1700), 6: (2200, 1900), 7: (2500, 2100), 8: (2800, 2500),
    9: (2900, 2600), 10: (3200, 2800), 11: (3500, 3000), 12: (4000, 3500),
}
EXPECTED_STATS_BY_LEVEL = STAT_EXPECT  # spec §5.4 alias

# ===== 原子效果基准价值 =====
# 从 registry/atom_catalog.py 派生，后向兼容别名
ATOM_BASE_VALUES: dict[str, float] = dict(_CATALOG_BASE_VALUES)

# 本地追加项（不在主注册表中的自定义类型）如有需要在此添加:
# ATOM_BASE_VALUES["CUSTOM_TYPE"] = 1.0


# ===== 自肃扣分 =====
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
ICP_SCALE_FACTOR = 0.6

# §9.6: 同名卡1回合1次 expected uses — 已迁至 utils.py
from utils import expected_uses_per_turn, resolve_unknown_atk  # noqa: F401 — 后向兼容

# §9.7: ATK/DEF='?' 处理 — 已迁至 utils.py (见上方 import)

# ===== 附录A: 三语正则库 ====
# 已迁移至 parser/regex_library.py
from parser.regex_library import REGEX_ZH, REGEX_EN, REGEX_JP, get_regex  # noqa: F401 — 后向兼容

# §6.4: 概率期望阈值
ZERO_SELF_RESTRICTION_THRESHOLD = 0.70
DEFAULT_HANDTRAP_RATE = 0.30
DEFAULT_BOARD_BREAKER_RATE = 0.25
MONSTER_AVERAGE_FIELD_TURNS = 2
AVERAGE_DUEL_TURNS = 6


# ===== P60-TI-ALIGN: TI触发概率表（Trigger Probability Table） =====
# spec §2.4.2 "触发概率" 6行表格
# 用于TI匹配中计算C产出→D触发条件的匹配概率
TI_TRIGGER_PROBABILITY = {
    "ACTIVE_CERTAIN": 1.0,      # C的效果是主动发动且激活后必然产生该产出
    "MANDATORY": 1.0,           # C的效果是必发效果（mandatory）
    "OPTIONAL_CONDITIONAL": 0.8,  # C的效果是选发但有明确条件（如"1回合1次"）
    "OPPONENT_COOPERATION": 0.3,  # C的效果触发需要对手配合（如"对方把怪兽召唤时"）
    "OPPONENT_TURN": 0.6,        # C的效果触发在对手回合（如"对方回合也能发动"）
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
OPPONENT_REMOVAL_EXPECTED_TURN = 2
MONSTER_NATURAL_SURVIVAL = 0.3

# §9.2: 各离场方式概率估算
LEAVE_FIELD_PROB = {
    'EFFECT_DESTROY_SEND_BANISH': 0.65,
    'BATTLE_DESTROY_LOW_ATK': 0.5,
    'BATTLE_DESTROY_HIGH_ATK': 0.1,
    'USED_AS_MATERIAL_COMBO': 0.5,
    'USED_AS_MATERIAL_CONTROL': 0.1,
    'WHEN_MISS_TIMING_RATE': 0.4,
}

# lookup_norm() 已迁移至 utils.py (见顶部 import)


# ===== P56-FIX-2: RETURN_TO_DECK 位置子类型折扣 =====
RETURN_TO_DECK_POSITION_MODIFIERS: dict[str, float] = {
    "TOP": 0.75,     # 回卡组最上方→下次必定抽到，等效延迟检索
    "BOTTOM": 0.45,  # 回卡组最下面→长期不可用
    "RANDOM": 0.60,  # 随机洗回→时机不确定
}


# ===== P52-FIX-2: LP_DAMAGE 按伤害量分段基准值 =====
LP_DAMAGE_THRESHOLDS: list[tuple[int, int | None, float]] = [
    (5000, None, 1.2),   # ≥5000→致命级
    (4000, 4999, 1.0),   # ≥4000→强力烧血
    (2000, 3999, 0.80),  # 2000~4000→中量
    (1000, 1999, 0.50),  # 1000~2000→标准
    (500, 999, 0.30),    # 500~1000→轻量
    (0, 499, 0.18),      # ≤500→微小影响
]


# ===== P55-ARCH-3: CoLinkModel 统一共链接概率 =====
def _count_link_monsters_in_D(deck: list) -> int:
    """计算D中链接怪兽数量"""
    return sum(1 for c in deck if hasattr(c, 'link_arrow_count') and c.link_arrow_count is not None and c.link_arrow_count > 0)


def _estimate_ex_zone_occupancy(deck: list) -> float:
    """估算额外怪兽区域占用率期望（0~1）
    基于D中链接怪兽密度 + 是否有双方向链接展开能力
    """
    link_ratio = _count_link_monsters_in_D(deck) / max(len(deck), 1)
    # 链接怪兽密度越高→EX区占用率越高
    # 简单模型：link_ratio * 2.0 → 达50%链接密度时接近1.0
    return min(1.0, link_ratio * 2.0)


DIAGONAL_ARROWS = {'↙', '↗', '↖', '↘'}


def estimate_linked_probability(link_arrow_count: int, deck_link_density: float,
                                  has_diagonal_arrows: bool = False,
                                  has_opponent_turn_link_enabler: bool = False,
                                  ex_zone_occupancy: float = 1.0) -> float:
    """统一共链接概率模型（标量参数版，供内部调用）
    公式：P_linked = 0.15 + min(1.0, count×0.25)×0.30 + min(1.0, density×2)×0.30
                  + diagonal_bonus + quick_link_bonus + ex_zone_occupancy×0.15
    结果夹紧到[0.05, 0.95]
    """
    arrow_factor = min(1.0, link_arrow_count * 0.25) if link_arrow_count > 0 else 0.0
    density_factor = min(1.0, deck_link_density * 2.0)
    diag_bonus = 0.10 if has_diagonal_arrows else 0.0
    quick_bonus = 0.10 if has_opponent_turn_link_enabler else 0.0
    ex_factor = ex_zone_occupancy * 0.15

    P = 0.15 + arrow_factor * 0.30 + density_factor * 0.30 + diag_bonus + quick_bonus + ex_factor
    return min(0.95, max(0.05, P))  # 夹紧到[0.05, 0.95]


def estimate_mutual_linked_probability(P_linked: float) -> float:
    """互相链接概率 = P_linked × 0.60"""
    return P_linked * 0.60


def estimate_P_linked(C, D):
    """P55-ARCH-3: 估算链接怪兽C处于'连接状态'（LINK_STATE=LINKED）的概率（§3.4.7）

    底层假设：多箭头、高链接怪兽密度、对角箭头布局都增加P(linked)。
    """
    mt = getattr(C, 'monster_type', None)
    if mt is None or mt.name != 'LINK' or getattr(C, 'link_arrow_count', None) is None:
        return 0.0

    # 因素1：链接箭头数量贡献
    arrow_factor = min(1.0, C.link_arrow_count * 0.25)

    # 因素2：D中链接怪兽密度
    link_monsters_in_D = _count_link_monsters_in_D(D)
    link_density = link_monsters_in_D / max(len(D), 1)
    density_factor = min(1.0, link_density * 2.0)

    # 因素3：对角箭头溢价
    c_arrows = getattr(C, 'link_arrows', set()) or set()
    has_diagonal = any(a in DIAGONAL_ARROWS for a in c_arrows)
    diagonal_bonus = 0.10 if has_diagonal else 0.0

    # 因素4：对方回合链接召唤能力
    has_opponent_turn_link = any(
        getattr(card, 'has_quick_link_summon_ability', False) for card in D
    )
    quick_link_bonus = 0.10 if has_opponent_turn_link else 0.0

    # 因素5：EX区域占用率期望
    ex_zone_occupancy = _estimate_ex_zone_occupancy(D)
    ex_factor = ex_zone_occupancy * 0.15

    # 综合计算
    P_linked = (0.15 + arrow_factor * 0.30 + density_factor * 0.30
                + diagonal_bonus + quick_link_bonus + ex_factor)
    P_linked = min(0.95, max(0.05, P_linked))  # 夹紧到[0.05, 0.95]

    return P_linked


def estimate_P_mutual_linked(C, D):
    """估算链接怪兽C处于'互相连接状态'（LINK_STATE=MUTUAL_LINKED）的概率。
    互相连接需双向箭头指向→比普通连接状态更严格。
    """
    P_linked = estimate_P_linked(C, D)
    # 互相连接是连接状态的子集：需双向箭头满足
    # 对于有对角箭头的怪兽（↙↗等），形成互相连接的概率更高
    c_arrows = getattr(C, 'link_arrows', set()) or set()
    has_diagonal = any(a in DIAGONAL_ARROWS for a in c_arrows)
    mutual_factor = 0.70 if has_diagonal else 0.50
    P_mutual_linked = P_linked * mutual_factor
    return min(0.90, P_mutual_linked)


def estimate_P_extra_linked(C, D):
    """估算额外连接状态概率（极罕见）。
    额外连接需3只以上链接怪兽的特殊排列，默认极低。
    """
    link_count = _count_link_monsters_in_D(D)
    if link_count >= 5:
        return 0.08  # 有足够链接怪兽才可能
    return 0.02


# ===== P57-FIX-5: 灵摆对局特性因子 =====
PENDULUM_MATCHUP_FACTOR_BASE = 1.0  # pendulum_matchup_factor ∈[0.8~1.2]
PENDULUM_S_T_REMOVAL_FACTOR = 0.7   # S/T去除对灵摆区的影响
PENDULUM_GENERIC_REMOVAL_FACTOR = 0.3  # 通用去除对灵摆区的影响
PENDULUM_MAX_G_DRAW_PENALTY = 2.0   # 对"增殖的G"最大额外惩罚


# ===== P53-ARCH-6: 阈值收敛成本估算辅助 =====
# spec §3.4.5 stat_func 命名→代码 internal threshold_type 命名映射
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

def estimate_P_state(condition_text: str, deck: list | None = None) -> float:
    """根据发动时状态条件文本估算 P_state（发动时刻该状态成立的概率）
    
    公式见 spec §发动时状态条件概率 P(co-linked) 的默认估算模型（P22新增）
    """
    if '互相连接状态' in condition_text:
        # 互相连接状态 = 该链接怪兽与另一只链接怪兽的箭头互相指向
        # 需要场上至少有2只链接怪兽且它们的箭头双向对齐
        if deck:
            link_count = sum(1 for c in deck if c.card_type.name == 'MONSTER' and getattr(c, 'link_arrow_count', 0) > 0)
        else:
            link_count = 3  # 无deck时用保守默认值
        if link_count >= 5:
            return 0.55  # 链接密度高，互相连接概率提高
        elif link_count >= 3:
            return 0.40  # 中等链接密度
        elif link_count >= 1:
            return 0.25  # 低链接密度
        else:
            return 0.15  # D中无其他链接怪兽，几乎不可能互相连接
    elif '额外连接状态' in condition_text:
        return 0.10  # 额外连接状态极罕见（需3只以上链接怪兽的特定排列）
    elif '属性怪兽存在的场合' in condition_text and deck:
        # 属性条件：估算 D 中该属性怪兽的密度
        attrs = ['光', '暗', '地', '水', '炎', '风', '神']
        attr_found = ''
        for a in attrs:
            if a in condition_text:
                attr_found = a
                break
        if attr_found and deck:
            count = sum(1 for c in deck if getattr(c, 'attribute', '') == attr_found)
            arch_density = count / max(len(deck), 1)
            return min(1.0, 0.30 + 0.40 * min(arch_density, 1.0))
        return 0.35
    else:
        return 0.35  # 通用默认值


# ===== P22: 素材条件概率 P_material 默认估算模型 =====

def estimate_P_material(material_condition: str, deck: list | None = None) -> float:
    """根据素材条件文本和卡组估算 P_material（素材条件满足的概率）
    
    P_material = D 中满足 material_condition 的怪兽密度
    无 D 信息时返回 0.30（默认保守估计）
    支持指定卡名条件（「XX」），返回 0.50（D中有该卡）/ 0.65（有自身特召能力）/ 0.05（无该卡）
    """
    if not material_condition or not deck:
        return 0.30

    # 指定卡名条件（「XX」）——来自ConditionalEffectGrant
    import re as _re
    card_name_match = _re.search(r'「([^」]+)」', material_condition)
    if card_name_match:
        target_name = card_name_match.group(1)
        # 查找D中是否存在该卡名的卡
        matching_cards = [c for c in deck if getattr(c, 'name', '') == target_name]
        if not matching_cards:
            return 0.05  # 极低概率（D中没有该指定素材卡）
        # 检查该卡是否有自身特召能力
        has_self_summon = False
        for c in matching_cards:
            for e in getattr(c, 'effects', []):
                tc = getattr(e, 'trigger_condition', None)
                if tc is not None:
                    tc_name = tc.name if hasattr(tc, 'name') else str(tc)
                    self_summon_types = {
                        'IGNITION', 'IGNITION_FROM_HAND',
                        'CONDITIONAL_IGNITION_FROM_HAND',
                        'CONDITIONAL_IGNITION_FROM_GY',
                        'CONDITIONAL_IGNITION_FROM_HAND_GY',
                        'CONDITIONAL_IGNITION_FROM_BANISH',
                        'CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE',
                        'SELF_SPECIAL_SUMMONS_EXACT_NAME',
                    }
                    if tc_name in self_summon_types:
                        has_self_summon = True
                        break
            if has_self_summon:
                break
        return 0.65 if has_self_summon else 0.50  # 自身特召能力降低了凑素材的门槛

    # 从 material_condition 提取约束，过滤 D 计算密度
    # 支持常见模式：属性条件/卡类型条件/种族条件，复杂约束返回默认值
    filtered = list(deck)

    # 属性过滤（如"水属性"）
    attrs = ['光', '暗', '地', '水', '炎', '风', '神']
    for a in attrs:
        if a in material_condition and '属性' in material_condition:
            filtered = [c for c in filtered if getattr(c, 'attribute', '') == a]
            break

    # 卡类型过滤
    if '效果怪兽' in material_condition:
        filtered = [c for c in filtered if c.card_type == CardType.MONSTER and c.monster_type == MonsterType.EFFECT]
    elif '通常怪兽' in material_condition:
        filtered = [c for c in filtered if c.card_type == CardType.MONSTER and c.monster_type == MonsterType.NORMAL]
    elif '怪兽' in material_condition:
        filtered = [c for c in filtered if c.card_type == CardType.MONSTER]

    if not filtered:
        return 0.05  # 极低概率

    density = len(filtered) / max(len(deck), 1)
    return max(0.05, min(0.95, density))


# ===== §4.1.3.1: 区域占用概率（隐式条件扣分用·spec line 9004-9006） =====
ZONE_OCCUPANCY_PROBS: dict[str, float] = {
    "PENDULUM_ZONE": 0.35,       # 仅灵摆卡组使用灵摆区，且不是每局都有卡在灵摆区
    "FIELD_MONSTER": 0.90,       # 几乎每局都有怪兽在场
    "BOTH_FIELD_MONSTER": 0.80,  # 双方场上都有怪兽
    "FIELD": 0.90,               # 己方场上有卡（通用）
    "SPELL_TRAP_ZONE": 0.60,     # 魔法陷阱区通常有卡（spec: 魔陷区=0.60）
}
