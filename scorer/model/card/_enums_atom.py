"""_enums_atom — 由 card.py 拆出"""

from enum import Enum, auto
class AtomType(Enum):
    """§3.2.1: 原子效果类型枚举 (值来自 registry/atom_catalog.py)"""
    # 抽卡 / 检索
    DRAW_PURE = auto()
    DRAW_AND_REVEAL = auto()
    DRAW_THEN_REVEAL = auto()
    DRAW_THEN_DISCARD = auto()
    DRAW_THEN_RETURN = auto()
    DRAW_THEN_BANISH = auto()
    DRAW_UNTIL = auto()
    PER_TURN_DRAW = auto()
    DRAW_PER_TURN = auto()
    TRIGGER_DRAW = auto()
    OPPONENT_DRAW = auto()
    BOTH_DRAW = auto()
    SEARCH_EXACT_NAME = auto()
    SEARCH_ARCHETYPE = auto()
    SEARCH_RACE = auto()
    SEARCH_ATTRIBUTE = auto()
    SEARCH_LEVEL = auto()
    SEARCH_ATK_DEF = auto()
    SEARCH_ANY_MONSTER = auto()
    SEARCH_BY_MONSTER_CARD_TYPE = auto()
    SEARCH_ANY_CARD = auto()
    SEARCH_MULTI = auto()
    SELECT_ADD_TO_HAND = auto()
    # 堆墓
    MILL_DECK_EXACT = auto()
    MILL_DECK_RANGE = auto()
    MILL_DECK_TOP = auto()
    MILL_HAND = auto()
    MILL_OPPONENT_DECK = auto()
    # 回收
    RECOVER_TO_HAND = auto()
    RECOVER_TO_FIELD = auto()
    RECOVER_TO_DECK = auto()
    RECOVER_TO_EXTRA = auto()
    RECOVER_BANISH_TO_GY = auto()
    RETURN_TO_EXTRA_DECK = auto()
    # 特殊召唤 ──
    SS_FROM_DECK = auto()
    SS_FROM_GY = auto()
    SS_FROM_BANISH = auto()
    SS_FROM_HAND = auto()
    SS_FROM_EXTRA_DECK = auto()
    SS_UNSPECIFIED = auto()
    SS_SELF_FROM_HAND = auto()
    SS_SELF_FROM_GY = auto()
    SS_SELF_FROM_HAND_GY = auto()
    SS_SELF_FROM_BANISH = auto()
    SS_SELF_FROM_PENDULUM_ZONE = auto()
    SS_TOKEN = auto()
    FUSION_SUMMON = auto()
    SYNCHRO_SUMMON = auto()
    XYZ_SUMMON = auto()
    LINK_SUMMON = auto()
    SS_RITUAL_FROM_HAND = auto()
    SS_RITUAL_FROM_HAND_NO_SPELL = auto()
    SS_RITUAL_FROM_DECK = auto()
    PLACE_FROM_DECK = auto()
    PLACE_FROM_GY = auto()
    PLACE_FROM_HAND = auto()
    PLACE_FROM_DECK_GY = auto()
    PLACE_FROM_HAND_DECK_GY = auto()
    # 去除 ──
    DESTROY = auto()
    DESTROY_MASS = auto()
    DESTROY_MULTI = auto()
    RULE_DESTROY = auto()
    BANISH = auto()
    BANISH_FACEDOWN = auto()
    BOUNCE = auto()
    BOUNCE_MASS = auto()
    SPIN = auto()
    SPIN_TO_BOTTOM = auto()
    SEND_TO_GY = auto()
    TRIBUTE = auto()
    TAKE_CONTROL_FROM_OPPONENT = auto()
    SELF_RETURN_TO_HAND = auto()
    GIVE_CONTROL_TO_OPPONENT = auto()
    SET_FACEDOWN = auto()
    # 无效 / 阻抗 ──
    NEGATE_EFFECT_AND_DESTROY = auto()
    NEGATE_ACTIVATION = auto()
    NEGATE_ACTIVATION_AND_DESTROY = auto()
    NEGATE_EFFECT_ONLY = auto()
    NEGATE_EFFECT_PERMANENTLY = auto()
    NEGATE_SUMMON = auto()
    NEGATE_ATTACK = auto()
    NEGATE_ALL_ON_FIELD = auto()
    ANTI_CHAIN = auto()
    # 封锁 ──
    LOCK_SEARCH_DECK = auto()
    LOCK_SS_FROM_DECK = auto()
    LOCK_SS_FROM_EXTRA = auto()
    LOCK_SS_FROM_GY = auto()
    LOCK_DECK_TO_GY = auto()
    LOCK_ACTIVATE_SPELL = auto()
    LOCK_ACTIVATE_TRAP = auto()
    LOCK_ACTIVATE_SPELL_TRAP = auto()
    LOCK_NO_SS_AT_ALL = auto()
    ATTACK_LOCK_TARGET = auto()
    LOCK_BATTLE_POSITION = auto()
    # 保护 ──
    TARGET_IMMUNE = auto()
    TARGET_IMMUNE_CANNOT_BE_TARGETED = auto()
    IMMUNE_ACTIVATED_EFFECTS = auto()
    BANISH_IMMUNE = auto()
    EFFECT_DESTROY_IMMUNE = auto()
    BATTLE_DESTROY_IMMUNE = auto()
    UNAFFECTED_BY_SPECIFIC_CARD = auto()
    UNAFFECTED_BY_EFFECTS = auto()
    TRIBUTE_IMMUNE = auto()
    CONTROL_IMMUNE = auto()
    CANNOT_BE_ATTACK_TARGET = auto()
    DESTROY_SUBSTITUTE = auto()
    DESTROY_SUBSTITUTE_SEND_SELF = auto()
    DESTROY_SUBSTITUTE_TRIBUTE_SELF = auto()
    DESTROY_SUBSTITUTE_BANISH_SELF = auto()
    DESTROY_SUBSTITUTE_DETACH = auto()
    TRIBUTE_SUBSTITUTE_DOUBLE = auto()
    BATTLE_DESTROY_IMMUNE_AURA = auto()
    EFFECT_DESTROY_IMMUNE_AURA = auto()
    TARGET_IMMUNE_AURA = auto()
    TARGET_REDIRECT = auto()
    ATTACK_REDIRECT = auto()
    # LP ──
    LP_DAMAGE = auto()
    LP_DAMAGE_EQUAL_TO_ATK = auto()
    LP_DAMAGE_EFFECT = auto()
    LP_RECOVER = auto()
    SELF_LP_DAMAGE = auto()
    SELF_LP_PAYMENT = auto()
    LP_DAMAGE_SCALED = auto()
    BATTLE_DAMAGE_REFLECT = auto()
    # 数值变更 ──
    ATK_GAIN = auto()
    ATK_GAIN_WHILE_ON_FIELD = auto()
    ATK_GAIN_TEMPORARY = auto()
    DEF_GAIN = auto()
    LEVEL_CHANGE = auto()
    LEVEL_CHANGE_SELF = auto()
    LEVEL_CHANGE_OTHER = auto()
    LEVEL_MODULATION = auto()
    ATTRIBUTE_GRANT = auto()
    ATTRIBUTE_GRANT_ALL = auto()
    ATTRIBUTE_CHANGE = auto()
    RACE_GRANT = auto()
    RACE_GRANT_ALL = auto()
    RACE_CHANGE = auto()
    COUNTER_PLACE = auto()
    COUNTER_REMOVE = auto()
    # 战斗
    ATK_BECOME = auto()
    DEF_BECOME = auto()
    ATK_DEF_SWAP = auto()
    BATTLE_STAT_VALUE = auto()
    MULTI_ATTACK = auto()
    EXTRA_ATTACK = auto()
    DIRECT_ATTACK = auto()
    PIERCING_DAMAGE = auto()
    BATTLE_DAMAGE_DOUBLE = auto()
    CHANGE_BATTLE_POSITION = auto()
    BATTLE_POSITION_CHANGE = auto()
    EQUIP_OPPONENT = auto()
    EQUIP_FROM_FIELD_TO_SELF = auto()
    EQUIP_TRANSFER = auto()
    EQUIP_SELF = auto()
    SET_IN_SLOT = auto()
    NAME_CHANGE = auto()
    EFFECT_COPY = auto()
    EFFECT_APPLY = auto()
    MATERIAL_ROLE_FLEX = auto()
    MATERIAL_ARCHETYPE_GRANT = auto()
    MATERIAL_FROM_HAND = auto()
    DICE_ROLL = auto()
    COIN_TOSS = auto()
    SHUFFLE_INTO_DECK = auto()
    CONFIRM_DECK_TOP = auto()
    DECK_SHUFFLE = auto()
    SELF_DESTRUCT_AS_CONSEQUENCE = auto()
    NORMAL_SUMMON_COST_REDUCTION = auto()
    SELF_BEHAVIOR_RESTRICTION = auto()
    META_SPELL_SPEED_UPGRADE = auto()
    META_ACTIVATION_TIMING_EXPAND = auto()
    META_PROTECTION_GRANT = auto()
    META_ATK_DEF_AURA = auto()
    META_COUNTER_PROTECTION = auto()
    META_EFFECT_GRANT = auto()
    NEGATIVE_AURA = auto()
    PASSIVE_CONDITIONAL_SELF_DESTROY = auto()
    RIDER_CANNOT_DIRECT_ATTACK = auto()
    RIDER_CANNOT_ATTACK = auto()
    # 怪兽区域位置移动 ──
    ZONE_RELOCATE = auto()
    ZONE_SWAP = auto()

    # === 卡级声明原子（declaration_atoms，2026-08-09 由 Card 散字段迁移） ===
    # 不进入 effect 分段、不进入连锁，category="declaration"，供 ISD/SYN/MAT/ACC/COH 各维度显式消费
    NAME_REFERENCE = auto()
    FIELD_REFERENCE = auto()
    RITUAL_SPELL_REQUIRED = auto()
    TREATED_AS_NAME = auto()
    CANNOT_NORMAL_SUMMON = auto()
    CANNOT_SPECIAL_SUMMON = auto()
    FIELD_SLOT_LIMIT = auto()
    CONDITIONAL_SELF_DESTRUCT = auto()
    SUMMON_FREQUENCY_RESTRICTION = auto()
    EQUIPMENT_CAP = auto()
    MATERIAL_REQUIREMENT = auto()  # 素材要求（payload=MaterialRequirement，供 ISD/SYN/ACC 显式消费）

    # === Phase B 枚举对齐（2026-08-01）：代码发出的原子类型未入枚举，逐一补入 ===
    # 封锁/自肃原子（LOCK 提取器 _lock.py 发出的字符串类型）
    LOCK_ACTIVATE_DISCARD = auto()
    LOCK_ACTIVATE_EFFECT = auto()
    LOCK_ACTIVATE_MONSTER_EFFECT = auto()
    LOCK_ACTIVATE_SPELL_TRAP_LIMITED = auto()
    LOCK_ATTRIBUTE_DECLARATION = auto()
    LOCK_BANISH_ACTIVATION = auto()
    LOCK_DECLARATION_CHOICE = auto()
    LOCK_DESTROY_CARD = auto()
    LOCK_DRAW = auto()
    LOCK_FIELD_SIZE = auto()
    LOCK_GRAVEYARD_ACTIVATION = auto()
    LOCK_GY_BANISH = auto()
    LOCK_HAND_LIMIT = auto()
    LOCK_HAND_REVEAL = auto()
    LOCK_NAME_DECLARATION = auto()
    LOCK_NO_FLIP_SUMMON = auto()
    LOCK_NO_NS_SS_THIS_TURN = auto()
    LOCK_NO_PENDULUM_SS_AT_ALL = auto()
    LOCK_ONLY_ARCHETYPE_SS = auto()
    LOCK_OPPONENT_ZONE = auto()
    LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE = auto()
    LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE = auto()
    LOCK_PENDULUM_SUMMON_ONLY_RACE = auto()
    LOCK_REMOVE_HAND_LIMIT = auto()
    LOCK_SKIP_MAIN_PHASE_1 = auto()
    LOCK_SKIP_MAIN_PHASE_2 = auto()
    LOCK_SPECIFIC_ZONE = auto()
    LOCK_SS_FROM_BANISH = auto()
    LOCK_SS_LINK = auto()
    LOCK_SS_ONLY_ARCHETYPE = auto()
    LOCK_SS_ONLY_ATTRIBUTE = auto()
    LOCK_SS_ONLY_RACE = auto()
    LOCK_SUMMON_TYPE = auto()
    LOCK_TRIBUTE_COST = auto()
    LOCK_TRIBUTE_SUMMON = auto()
    # 其他缺失原子（P66 BANISH_SELF、LP 变体、特殊原子）
    BANISH_SELF = auto()
    ALT_WIN_CONDITION = auto()
    ATTACK_WHILE_DEFENSE = auto()
    BATTLE_PHASE_LOCK_OPPONENT = auto()
    BATTLE_PHASE_SKIP_SELF = auto()
    DECK_TOP_SCOUT = auto()
    DEF_AS_ATK = auto()
    DETACH_XYZ_MATERIAL = auto()
    EXTRA_NORMAL_SUMMON = auto()
    FIELD_ARCHETYPE_LIMIT = auto()
    FIELD_SPELL_GRANT = auto()
    FORCE_ATTACK_TO_SELF = auto()
    FUSION_SUBSTITUTE = auto()
    GY_BANISH_MACRO = auto()
    HAND_INSPECT = auto()
    LP_COST_NEGATE = auto()
    LP_DAMAGE_HALVE = auto()
    LP_DAMAGE_NEGATE = auto()
    LP_DAMAGE_NEGATE_ALL = auto()
    LP_DAMAGE_SET = auto()
    LP_HALVE = auto()
    MONSTER_ABILITY_GRANT = auto()
    PASSIVE_CONDITIONAL_SELF_SEND_TO_GY = auto()
    PENDULUM_SUMMON = auto()
    PLACE_IN_PENDULUM_ZONE = auto()
    PLACE_ON_DECK_TOP = auto()
    RITUAL_TRIBUTE_SUBSTITUTE = auto()
    SEARCH_TO_EXTRA_DECK = auto()
    SELF_ATTACK_LOCK = auto()
    SKIP_TO_END_PHASE = auto()
    TRANSFER_MATERIAL = auto()
    TURN_COUNT_ADVANCE = auto()
    TURN_SKIP_OPPONENT = auto()

    # === 效果级语义原子（2026-08-15 完整语义模型：EffectMeta 字段→原子，消费方只从原子读） ===
    # 每效果组一个，is_meta=True；declaration_payload 装结构化语义（枚举/数值/结构体）。
    # 打分禁读原文文本，本批原子是文本启发式的结构化替代。
    MANDATORY = auto()               # 必发/选发
    SPELL_SPEED = auto()             # 魔法速度 1/2/3
    QUICK_EFFECT = auto()            # 是否诱发即时效果
    TIMING_WORD = auto()             # IF/WHEN 时机词
    TARGETS_HOW = auto()             # 取对象方式
    ONE_TIME_USE = auto()            # 一回合一次（区别于频率乘数原子）
    TRIGGERED_PASSIVE = auto()       # 一次性触发→持续生效复合模式
    ACTIVATION_SOURCE = auto()       # 发动来源（手卡/墓地/灵摆区...）
    PASSIVE_ZONE = auto()            # 被动效果生效区域
    NEGATION_IMMUNE = auto()         # 免疫无效
    SELF_LOCK = auto()               # 自肃（每锁一个原子）
    SUMMON_ORIGIN_REQUIREMENT = auto()  # 召唤来源要求
    SUMMON_MATERIAL_CONDITION = auto()  # 素材条件
    CONDITIONAL_AMPLIFICATION = auto()  # 条件放大
    CONDITIONAL_ENHANCEMENT = auto()    # 条件增强
    AGGREGATION_MODE = auto()        # 组内聚合模式（MAX_IN_GROUP）
    CONDITIONAL_EFFECT_GRANT = auto()   # 条件性赋予效果
    NO_SEQUENTIAL_DISCOUNT = auto()     # 免顺序折扣
    ISD_MODIFIER = auto()            # 独立发动判定修饰（can_activate_from_hand）
    CONDITIONAL_GROUPS = auto()      # 条件组
    ACTIVATION_STATE_CONDITION = auto() # 有发动状态条件
    OPTIONAL_ALT_COST = auto()       # 可选替代代价
    CONDITIONAL_CHOICE_UPGRADE = auto() # 条件性选择升级
    CONDITION_CLASS = auto()         # 发动条件分类（FIELD_EMPTY/HAND_EMPTY/LP_LOW/...，COND→timing 折扣）
    # 文本启发式→结构化声明原子（阶段0语义盘点 2026-08-15）
    IMPLICIT_ZONE_OPERATION = auto()     # 隐式区域操作（目标LOCATION+操作类型）
    RITUAL_MATERIAL_SOURCE_RESTRICTION = auto()  # 仪式素材来源限制（仅场上）
    XYZ_CHANGE_PATH = auto()             # 叠放/升阶超量替代出场路径
    ADDITIONAL_NORMAL_SUMMON_GRANT = auto()  # 追加通召供给
    MENTIONS_CARD_NAME = auto()          # 文本提及卡名/字段（供提及兜底）
    SELF_EXILE_END_PHASE = auto()        # 结束阶段自身除外（灵魂型离场）
    SELF_ATTACK_BLOCKED = auto()         # 自身攻击被限制
    ACTIVATION_BLOCKED = auto()          # 自身发动被限制

    # === 效果级元数据原子（2026-08-15：EffectMeta → EFFECT_HEAD payload 原子化） ===
    # 每效果组一个，is_meta=True 不进动作聚合；declaration_payload 装效果级字段结构体
    # （原 EffectMeta 的 id/文本/强制/自肃/costs/条件修饰/触发去归一化 等）。
    # 2026-08-15 完整语义模型：EFFECT_HEAD 将被上述语义原子取代，阶段4删除。
    EFFECT_HEAD = auto()
