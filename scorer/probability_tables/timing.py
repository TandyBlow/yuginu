"""timing — 由 probability_tables.py 拆出(逐字)"""

from registry.atom_catalog import ATOM_BASE_VALUES as _CATALOG_BASE_VALUES, ATOM_CATALOG
from utils import clamp, lookup_norm, estimate_variable_cost as _estimate_variable_cost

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


TIMING_WINDOW: dict[str, float] = {
    "IGNITION": 1.0, "IGNITION_FROM_HAND": 1.0,
    "IGNITION_FROM_PENDULUM_ZONE": 1.0, "ON_ACTIVATION": 1.0, "ON_ACTIVATION_CONDITIONAL": 1.0,
    "ON_SUMMON": 1.0, "ON_NORMAL_SUMMON": 0.70, "ON_SPECIAL_SUMMON": 0.45,
    "ON_PENDULUM_SUMMON": 0.16, "ON_SYNCHRO_SUMMON": 0.28,
    "ON_FUSION_SUMMON": 0.26, "ON_XYZ_SUMMON": 0.30,
    "ON_LINK_SUMMON": 0.37, "ON_RITUAL_SUMMON": 0.20,
    "ON_FLIP_SUMMON": 0.30, "ON_FLIP": 0.42,
    "ON_SPECIAL_SUMMON_ATTEMPT": 0.10,
    "ON_SUMMON_ATTEMPT": 0.15,   # 补设计2026-08-15：全三态召唤之际（含通常召唤尝试），窗口宽于纯特殊召唤之际
    "ON_DESTROYED": 0.45, "ON_BATTLE_DESTROYED": 0.30,
    "ON_EFFECT_DESTROYED": 0.35, "ON_SENT_TO_GY": 0.50,
    "ON_DESTROYED_BY_OPPONENT_EFFECT": 0.25,
    "ON_DESTROYED_BY_OPPONENT_BATTLE": 0.35,
    # §2.4.0.3: ON_DESTROYED_BY_OPPONENT 合并窗口（战破/效破 owner 子类型，OR文本另用0.513）
    "ON_DESTROYED_BY_OPPONENT": 0.30,
    "ON_DESTROYED_BY_OWN": 0.40,
    "ON_SENT_TO_GY_BY_OPPONENT": 0.28,
    "ON_SENT_TO_GY_BY_OWN": 0.35,
    "ON_BANISHED_BY_OPPONENT": 0.22,
    "ON_LEFT_FIELD_BY_OPPONENT": 0.30,
    "ON_LEAVE_FIELD": 0.40, "ON_BANISHED": 0.30,
    "ON_BANISHED_FROM_HAND": 0.22, "ON_BANISHED_FROM_GY": 0.28,
    "ON_BANISHED_FROM_HAND_GY": 0.25, "ON_BANISHED_FROM_FIELD": 0.35,
    "ON_BANISHED_FROM_DECK": 0.10, "ON_TRIBUTED": 0.25,
    "ON_RETURNED_TO_HAND": 0.15, "ON_RETURNED_TO_DECK": 0.10,
    "ON_USED_AS_MATERIAL": 0.45, "ON_ATTACK_DECLARED": 0.50,
    "ON_BATTLE_DAMAGE": 0.35, "ON_BATTLE_DESTROYED_OPPONENT_MONSTER": 0.35,
    "ON_DAMAGE_STEP": 0.20, "ON_DAMAGE_STEP_START": 0.25,
    "ON_DAMAGE_STEP_CALC": 0.15, "ON_DAMAGE_STEP_AFTER": 0.20,
    "ON_DAMAGE_STEP_END": 0.22, "ON_OTHER_CARD_ACTIVATE": 0.40,
    "ON_TARGETED": 0.30, "ON_CHAIN": 0.7, "ON_EQUIPPED": 0.28,
    # §2.4.0.2: ON_TARGETED 子类型 timing_window
    "ON_TARGETED_ATTACK_TARGET": 0.75,
    "ON_TARGETED_EFFECT_TARGET": 0.30,
    "ON_TARGETED_BOTH": 0.75,
    "ON_EFFECT_DAMAGE": 0.35, "ON_DETACHED_AS_XYZ_MATERIAL": 0.28,
    "ON_ATTACHED_AS_XYZ_MATERIAL": 0.20,
    "ON_END_PHASE": 0.50, "ON_STANDBY_PHASE": 0.40,
    "ON_MAIN_PHASE": 0.95, "ON_BATTLE_PHASE": 0.40,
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
    # 2026-08-11 Type2 INHERENT_SUMMON: 不入连锁固有自召——随玩家意愿（同IGNITION）触发，
    # 出场条件可行性由 ISD 建模；ICP 的时机窗口=1.0。非连锁溢价（×1.1）见 _effect_icp_mult。
    "INHERENT_SUMMON": 1.0,
}

# ===== §3.2.1 I FLOATING 遗言专属触发概率 =====
# 框架概率表（L5217-5233）：离场触发效果按"具体离场方式"细分概率，
# 而非使用通用 ON_* 窗口。格式：FLOAT_* → (怪兽概率, 魔陷概率)
# 魔陷 N/A 表示该条件不适用于魔法/陷阱卡。
FLOAT_TRIGGER_PROB: dict[str, tuple[float, float | None]] = {
    "FLOAT_LEAVE_FIELD_ANY":          (0.90, 0.85),  # 从场上离开时/场合——涵盖几乎所有离场
    "FLOAT_DESTROYED_BY_BATTLE":      (0.30, None),  # 被战斗破坏——魔陷不被战破
    "FLOAT_DESTROYED_BY_EFFECT":      (0.35, 0.55),  # 被效果破坏——魔陷更常被拆
    "FLOAT_DESTROYED_BY_OPPONENT_EFFECT": (0.25, 0.40),  # 被对方效果破坏
    "FLOAT_DESTROYED_ANY":            (0.65, 0.55),  # 被破坏（含战破+效破）
    "FLOAT_SENT_TO_GY":               (0.70, 0.80),  # 被送去墓地
    "FLOAT_SENT_TO_GY_FROM_FIELD":    (0.60, 0.70),  # 从场上送去墓地
    "FLOAT_BANISHED":                 (0.25, 0.20),  # 被除外
    "FLOAT_RETURNED_TO_HAND":         (0.15, 0.25),  # 回到手卡
    "FLOAT_RETURNED_TO_DECK":         (0.10, 0.10),  # 回到卡组
    "FLOAT_TRIBUTED":                 (0.15, None),  # 被解放
    "FLOAT_USED_AS_MATERIAL":         (0.40, None),  # 作为同调/融合/链接素材
    "FLOAT_AFTER_DAMAGE_CALC":        (0.40, None),  # 伤害计算后
    "FLOAT_IF_LEAVES_BY_OPPONENT":    (0.50, 0.45),  # 因对方离开场上
    "FLOAT_SELF_DESTROYED":           (0.50, 0.50),  # 被自身效果破坏
}

# FLOAT 匹配优先级（从最具体到最泛用，命中即停）
# 与 _get_timing_window 中的 FLOAT 细分逻辑共用
FLOAT_TEXT_PATTERNS: list[tuple[str, str]] = [
    # (正则, FLOAT_* 键)
    (r'被(?:自身|自己)的?效果破坏', "FLOAT_SELF_DESTROYED"),
    (r'被对方的效果?破坏', "FLOAT_DESTROYED_BY_OPPONENT_EFFECT"),
    (r'被战斗破坏', "FLOAT_DESTROYED_BY_BATTLE"),
    (r'被效果破坏', "FLOAT_DESTROYED_BY_EFFECT"),
    (r'被破坏', "FLOAT_DESTROYED_ANY"),
    (r'从场上送去墓地', "FLOAT_SENT_TO_GY_FROM_FIELD"),
    (r'送去墓地', "FLOAT_SENT_TO_GY"),
    (r'因对方[^。，\n]{0,15}(?:离开|离场)', "FLOAT_IF_LEAVES_BY_OPPONENT"),
    (r'从场上离开', "FLOAT_LEAVE_FIELD_ANY"),
    (r'被除外', "FLOAT_BANISHED"),
    (r'回到手卡|返回手卡', "FLOAT_RETURNED_TO_HAND"),
    (r'回到卡组|返回卡组', "FLOAT_RETURNED_TO_DECK"),
    (r'被解放', "FLOAT_TRIBUTED"),
    (r'作为(?:同调|融合|链接|连接|超量)素材', "FLOAT_USED_AS_MATERIAL"),
    (r'伤害计算后', "FLOAT_AFTER_DAMAGE_CALC"),
]

# ===== P39-8 通用墓地脆弱性威胁等级 =====
# 对手可通过以下泛用手段干扰墓地中的任何怪兽：
# 1. 墓地除外系（D.D.乌鸦、墓穴的指名者等）→ 将C从墓地除外
# 2. 墓地效果无效系（墓穴的指名者、技能抽取等适用墓地的无效类）→ 无效墓地效果
# 3. 墓地封锁系（王家之谷等）→ 禁止墓地卡的效果发动/特殊召唤


PHASE_SURVIVAL: dict[str, float] = {
    "ON_END_PHASE": 0.70, "ON_STANDBY_PHASE": 0.85,
    "ON_BATTLE_PHASE": 0.90, "ON_MAIN_PHASE": 0.95,
}

# ===== TriggerConstraint 专用乘数 =====
