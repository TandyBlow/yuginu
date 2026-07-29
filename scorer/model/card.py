"""
model/card.py — Card 及相关数据类
"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto


class CardType(Enum):
    MONSTER = auto()
    SPELL = auto()
    TRAP = auto()


class MonsterType(Enum):
    NORMAL = auto()
    EFFECT = auto()
    FUSION = auto()
    SYNCHRO = auto()
    XYZ = auto()
    LINK = auto()
    RITUAL = auto()
    PENDULUM = auto()


class SpellType(Enum):
    NORMAL = auto()
    QUICKPLAY = auto()
    CONTINUOUS = auto()
    EQUIP = auto()
    FIELD = auto()
    RITUAL = auto()


class TrapType(Enum):
    NORMAL = auto()
    CONTINUOUS = auto()
    COUNTER = auto()


class TriggerCondition(Enum):
    IGNITION = auto()
    IGNITION_FROM_HAND = auto()
    IGNITION_FROM_PENDULUM_ZONE = auto()
    ON_ACTIVATION = auto()
    ON_ACTIVATION_CONDITIONAL = auto()
    ON_SUMMON = auto()
    ON_NORMAL_SUMMON = auto()
    ON_SPECIAL_SUMMON = auto()
    ON_PENDULUM_SUMMON = auto()
    ON_SYNCHRO_SUMMON = auto()
    ON_FUSION_SUMMON = auto()
    ON_XYZ_SUMMON = auto()
    ON_LINK_SUMMON = auto()
    ON_RITUAL_SUMMON = auto()
    ON_FLIP_SUMMON = auto()
    ON_FLIP = auto()
    ON_SPECIAL_SUMMON_ATTEMPT = auto()
    ON_DESTROYED = auto()
    ON_BATTLE_DESTROYED = auto()
    ON_EFFECT_DESTROYED = auto()
    ON_DESTROYED_BY_OPPONENT = auto()
    ON_DESTROYED_BY_OPPONENT_EFFECT = auto()
    ON_DESTROYED_BY_OPPONENT_BATTLE = auto()
    ON_DESTROYED_BY_OWN = auto()
    ON_SENT_TO_GY_BY_OPPONENT = auto()
    ON_SENT_TO_GY_BY_OWN = auto()
    ON_BANISHED_BY_OPPONENT = auto()
    ON_LEFT_FIELD_BY_OPPONENT = auto()
    ON_SENT_TO_GY = auto()
    FLOAT_SENT_TO_GY = auto()  # spec §5.5 R12: 遗言型送墓触发（浮游送墓）
    ON_LEAVE_FIELD = auto()
    ON_BANISHED = auto()
    ON_BANISHED_FROM_HAND = auto()
    ON_BANISHED_FROM_GY = auto()
    ON_BANISHED_FROM_HAND_GY = auto()
    ON_BANISHED_FROM_FIELD = auto()
    ON_BANISHED_FROM_DECK = auto()
    ON_TRIBUTED = auto()
    ON_RETURNED_TO_HAND = auto()
    ON_RETURNED_TO_DECK = auto()
    ON_USED_AS_MATERIAL = auto()
    ON_ATTACK_DECLARED = auto()
    ON_BATTLE_DAMAGE = auto()
    ON_BATTLE_DESTROYED_OPPONENT_MONSTER = auto()
    ON_DAMAGE_STEP = auto()
    ON_DAMAGE_STEP_START = auto()
    ON_DAMAGE_STEP_CALC = auto()
    ON_DAMAGE_STEP_AFTER = auto()
    ON_DAMAGE_STEP_END = auto()
    ON_OTHER_CARD_ACTIVATE = auto()
    ON_TARGETED = auto()
    ON_CHAIN = auto()
    ON_EQUIPPED = auto()
    ON_EFFECT_DAMAGE = auto()
    ON_DETACHED_AS_XYZ_MATERIAL = auto()
    ON_ATTACHED_AS_XYZ_MATERIAL = auto()
    ON_END_PHASE = auto()
    ON_STANDBY_PHASE = auto()
    ON_MAIN_PHASE = auto()
    ON_BATTLE_PHASE = auto()
    ON_DRAW = auto()
    ON_DISCARD = auto()
    ON_LP_CHANGE = auto()
    PASSIVE = auto()
    PASSIVE_SUBSTITUTE = auto()
    ON_ANY = auto()
    CONDITIONAL_IGNITION_FROM_HAND = auto()
    CONDITIONAL_IGNITION_FROM_GY = auto()
    CONDITIONAL_IGNITION_FROM_HAND_GY = auto()
    CONDITIONAL_IGNITION_FROM_BANISH = auto()
    CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE = auto()
    AUTO_APPLY_ON_SUMMON = auto()
    AUTO_APPLY_FLAG_THEN_TRIGGER = auto()
    PENDULUM_SCALE_PASSIVE = auto()
    # §2.4.0.0: 仪式召唤条件预处理（「XX」降临）→ 预处理剥离，不生成Effect
    RITUAL_CONDITION = auto()
    # P50-ARCH-1: 字段级场上数量锁（场域状态约束，spell_speed=0）
    FIELD_ARCHETYPE_LIMIT = auto()
    # P50-ARCH-1: 同名在场限制（场域状态约束，spell_speed=0）
    NAME_ON_FIELD_LIMIT = auto()
    # P50-ARCH-1: 卡片类型在场限制（场域状态约束，spell_speed=0）
    CARD_TYPE_ON_FIELD_LIMIT = auto()
    SUMMON_RULE = auto()
    USE_RESTRICTION = auto()
    USE_FACILITATION = auto()
    NAME_TREATED_AS_ARCHETYPE = auto()
    NAME_TREATED_AS_SPECIFIC_CARD = auto()
    SELF_SPECIAL_SUMMONS_EXACT_NAME = auto()
    # P60-TI-ALIGN: 检索/加入手卡触发（§2.4.0 atom→trigger表：SEARCH产出→ON_ADDED_TO_HAND）
    ON_ADDED_TO_HAND = auto()
    # P49-FIX-2: 非自身主语战斗破坏触发
    ON_BATTLE_DESTROYED_MONSTER_ALL = auto()
    ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER = auto()
    # P57-ARCH-2: 观察者型触发条件族
    ON_EFFECT_TARGETING_ARCHETYPE = auto()
    ON_EFFECT_TARGETING_EXACT_NAME = auto()
    ON_EFFECT_TARGETING_CARD_TYPE = auto()
    ON_ANY_EFFECT_TARGETING = auto()
    # P51-ARCH-1: 条件性通常召唤规则变更
    CONDITIONAL_NORMAL_SUMMON_MODIFICATION = auto()
    # P51-ARCH-2: 条件性自身行为限制
    PASSIVE_CONDITIONAL_SELF_RESTRICTION = auto()
    # P50-ARCH-1: 状态条件自毁（环境依赖型持续脆弱性——spell_speed=0）
    PASSIVE_CONDITIONAL_SELF_DESTROY = auto()
    # P54-FIX-7: PASSIVE赋予他者属性
    PASSIVE_META_GRANT = auto()
    # P??-FIX: 控制权转移触发（卡56514812 女忍战士）
    ON_CONTROL_TRANSFERRED = auto()
    # 表示形式变更触发（卡58268433 剑齿兔）
    ON_BATTLE_POSITION_CHANGE = auto()
    UNKNOWN = auto()


class FrequencyRestriction(Enum):
    NO_RESTRICTION = auto()
    ONE_TIME_USE = auto()
    HARD_OPT_CARDNAME = auto()
    HARD_OPT_CARDNAME_VARIANT_LAUNCH = auto()
    HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF = auto()
    HARD_OPT_PER_EFFECT = auto()
    HARD_OPT_PER_EFFECT_SINGLE = auto()
    HARD_OPT_PER_EFFECT_SELECTIVE = auto()  # §2.5: 选择性HARD_OPT（从多个编号中选）
    HARD_OPT_DUEL = auto()                  # §2.5: 决斗中只能使用1次
    CHOOSE_ONE_PER_TURN = auto()
    SOFT_OPT = auto()
    RESOURCE_BOUNDED = auto()
    # P52-FIX-8: 频率乘数显式化
    TWICE_PER_TURN = auto()          # ×1.7
    OPT_OPPONENT_TURN = auto()       # ×1.35
    SOFT_OPT_PER_EFFECT = auto()     # ×1.5
    OR_OUTPUT_ONE_PER_TURN = auto()  # ×1.3
    # P57-FIX-6: 每次进入区域后可N次
    PER_ZONE_ENTRY_ONE_TIME_USE = auto()  # ×1.25
    # P54-FIX-5: 共享OPT（"这个卡名的①②的效果1回合只能有1次使用其中任意1个"）
    SHARED_OPT = auto()              # max聚合模式
    HARD_OPT_PER_EFFECT_VARIANT3 = auto()  # §2.5: 共享OPT变体3（与SHARED_OPT同语义的命名别名）
    # P49-FIX-4: 召唤频率限制（独立于效果频率）
    SUMMON_FREQ_NONE = auto()            # 无召唤频率限制
    SUMMON_FREQ_HARD_OPT_PER_TURN = auto()  # "1回合只能有1次特殊召唤"
    SUMMON_FREQ_HARD_OPT_DUEL = auto()      # "决斗中只能有1次特殊召唤"


class TimingWord(Enum):
    IF = auto()            # 场合
    WHEN = auto()          # 时
    AT_THE_MOMENT_OF = auto()  # 之际
    N_A = auto()


class TargetType(Enum):
    OBJECT = auto()
    NON_OBJECT = auto()
    NOT_APPLICABLE = auto()


class SummonOrigin(Enum):
    RITUAL_SUMMONED = auto()
    FUSION_SUMMONED = auto()
    SYNCHRO_SUMMONED = auto()
    XYZ_SUMMONED = auto()
    LINK_SUMMONED = auto()
    SPECIAL_SUMMONED_FROM_EXTRA = auto()
    NORMAL_SUMMONED = auto()
    SPECIAL_SUMMONED_BY_OWN_RULE = auto()  # P53-ARCH-9: 通过自身SUMMON_RULE特殊召唤
    ANY = auto()


class TargetOwner(Enum):
    """P20修复·DESTROY原子：破坏对象的所有者"""
    OWN = auto()              # 仅破坏自己卡
    OPPONENT = auto()         # 仅破坏对方卡（默认）
    ANY = auto()              # 不区分所有者
    BOTH = auto()             # 双方对称破坏
    SELF = auto()             # 自身（SS_TOKEN等使用）


class TriggerSubject(Enum):
    """P56-ARCH-2: 触发效果主语分类器"""
    OPPONENT = auto()         # "对方"
    SELF_OR_OPPONENT = auto() # "自己·对方"或"双方"
    OTHER = auto()            # "其他卡"、"另外的"
    SELF_ONLY = auto()        # "自己"或无标记者


class ActivationSource(Enum):
    """P57-ARCH-1/P49-FIX-1: 效果发动源位置"""
    FIELD = auto()
    HAND = auto()
    GY = auto()
    BANISH = auto()
    EXTRA_DECK = auto()
    PENDULUM_ZONE = auto()
    MONSTER_TEXT = auto()     # 怪兽效果文本
    PENDULUM_TEXT = auto()    # 灵摆效果文本
    SELF_LOCK_EXTRACTED = auto()


class EffectSourceZone(Enum):
    """分区域频率限制的键类型：灵摆怪兽的灵摆效果 vs 怪兽效果"""
    PENDULUM_ZONE = auto()   # 灵摆效果的频率限制
    MONSTER_ZONE = auto()    # 怪兽效果的频率限制


class LinkState(Enum):
    """P55-ARCH-1: LINK_STATE卡片状态条件"""
    LINKED = auto()           # 连接状态
    MUTUAL_LINKED = auto()    # 互相连接状态
    EXTRA_LINKED = auto()     # 额外连接状态
    NOT_LINKED = auto()       # 非连接状态


class GeminiState(Enum):
    """P45: 二重怪兽当前状态"""
    NORMAL_STATE = auto()    # 视为通常怪兽
    EFFECT_STATE = auto()    # 再度召唤后获得效果


class SummonOriginScope(Enum):
    """P56-ARCH-1: SUMMON_ORIGIN素材约束"""
    FROM_EXTRA_DECK = auto()
    FROM_HAND = auto()
    FROM_GY = auto()
    FROM_BANISH = auto()
    FROM_MAIN_DECK = auto()
    RITUAL_SUMMONED = auto()


class DeckbuildingFeasibility(Enum):
    """P50-ARCH-2: 卡组建设可行性评级"""
    IMPOSSIBLE = auto()              # D中缺关键卡→不可用
    HEAVILY_CONSTRAINED = auto()     # 需大量卡位投入
    MODERATELY_CONSTRAINED = auto()  # 需要适度投入
    UNCONSTRAINED = auto()           # 无额外约束


class RelationalConstraintType(Enum):
    """P56-FIX-6: 素材间关系性约束类型"""
    RELATION_SAME_RACE = auto()           # 种族相同
    RELATION_DIFFERENT_ATTRIBUTE = auto() # 属性不同
    RELATION_SAME_ATTRIBUTE = auto()      # 属性相同
    RELATION_DIFFERENT_RACE = auto()      # 种族不同
    RELATION_DIFFERENT_NAME = auto()     # 卡名不同（link素材"卡名不同"）
    RELATION_SAME_LEVEL = auto()          # 等级相同
    RELATION_LEVEL_SUM_EQ = auto()        # 等级合计 = X
    RELATION_LEVEL_SUM_GE = auto()        # 等级合计 ≥ X
    RELATION_LEVEL_SUM_LE = auto()        # 等级合计 ≤ X
    RELATION_ATK_SUM_GE = auto()          # 攻击力合计 ≥ X


@dataclass
class RelationalConstraint:
    """P56-FIX-6: 素材间关系性约束"""
    constraint_type: RelationalConstraintType = RelationalConstraintType.RELATION_SAME_RACE
    sum_value: int | None = None


class ReturnPosition(Enum):
    """P56-FIX-2: RETURN_TO_DECK位置子类型"""
    TOP = auto()     # 回卡组最上面 → ×0.75
    BOTTOM = auto()  # 回卡组最下面 → ×0.45
    RANDOM = auto()  # 随机洗回 → ×0.60


class TriggerRelation(Enum):
    """P47 §2.4.3: AlternativeTrigger 的关系类型"""
    OR = auto()   # 事件A的场合或者事件B的场合
    AND = auto()  # 事件A的场合并且事件B的场合


class RestrictionDuration(Enum):
    """P28: USE_RESTRICTION 使用限制的时效维度"""
    PERMANENT = auto()                # 永久性使用限制（全额惩罚）
    THIS_TURN = auto()                # 仅当前回合生效（×0.35）
    WHILE_ON_FIELD = auto()           # 只在场上时受限（×0.60）
    WHILE_ON_FIELD_THIS_TURN = auto() # 场上+当回合双重限制（×0.25）


class BattlePosition(Enum):
    """特殊召唤时的初始表示形式"""
    FACEUP_ATTACK = auto()      # 表侧攻击表示
    FACEUP_DEFENSE = auto()     # 表侧守备表示
    FACEDOWN_DEFENSE = auto()   # 里侧守备表示
    ANY_DEFENSE = auto()        # 守备表示（含表侧+里侧），P35新增


class Rider(Enum):
    """原子效果附加修饰器"""
    RIDER_IGNORE_SUMMON_COND = auto()      # 无视召唤条件
    RIDER_BANISH_ON_LEAVE = auto()         # 离场时除外
    RIDER_DESTROY_ON_LEAVE = auto()        # 离场时破坏
    RIDER_CANNOT_DIRECT_ATTACK = auto()    # 不能直接攻击
    RIDER_CANNOT_ATTACK = auto()           # 不能攻击
    RIDER_CONDITIONAL_LEAVE_MODIFY = auto()  # 条件性离场修改：前置条件满足时将"送墓"替换为"除外/回卡组/回手"


class MaterialConditionType(Enum):
    """素材条件类型"""
    HAS_SPECIFIC_MATERIAL = auto()  # 有特定卡作为素材


class ThresholdSource(Enum):
    """P20修复·新增: ●子弹条件分支的阈值来源类型"""
    PRECEDING_DESTROY_COUNT = auto()          # 前段破坏数量
    PRECEDING_SPECIAL_SUMMON_COUNT = auto()   # 前段特殊召唤数量
    PRECEDING_SENT_TO_GY_COUNT = auto()       # 前段送去墓地数量
    PRECEDING_COUNT = auto()                  # 默认通用前段数量


class MetaEffectType(Enum):
    """P54-ARCH-1/P57-FIX-3: 元效果类型"""
    META_SPELL_SPEED_UPGRADE = auto()       # 升级友方效果spell_speed
    META_SPELL_SPEED_DOWNGRADE = auto()     # 将友方效果spell_speed降级（§2.3.2.1）
    META_ACTIVATION_TIMING_EXPAND = auto()  # 扩展时间窗口
    META_PROTECTION_GRANT = auto()          # 赋予抗性/免疫
    META_NEGATION_IMMUNITY_GRANT = auto()   # 赋予效果无效化免疫（§2.3.2.1）
    META_ATK_DEF_AURA = auto()              # 光环ATK/DEF
    META_COUNTER_PROTECTION = auto()        # P57-FIX-3: 通过反制主动保护队友


@dataclass
class MaterialCondition:
    """P35: 素材持续存在条件——用于ConditionalEffectGrant"""
    type: MaterialConditionType = MaterialConditionType.HAS_SPECIFIC_MATERIAL
    card_name: str = ""                       # 指定素材的卡名（如"机装天使 引擎天兵"）
    location: str = "ATTACHED_AS_XYZ_MATERIAL"  # 素材附着的场所
    is_continuous_check: bool = True          # True=持续检查素材是否存在；False=仅召唤时判定一次


# ===== P41-2: 效果文本推断 is_spirit 独立函数 =====
def infer_spirit_from_effect_text(C: 'Card') -> bool:
    """
    当 C.is_spirit == False 但效果文本含Spirit特征模式时，
    将 C.inferred_spirit 设为 True。
    """
    if C.is_spirit is True:
        C.inferred_spirit = False  # 已有标志位，无需推断
        return False

    import re
    spirit_patterns = [
        # 模式1：结束阶段回手 + 自身（经典Spirit模式）
        r'(?:这张卡|此卡).{0,20}(?:召唤|反转|特殊召唤)的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
        # 模式2：特殊召唤的回合结束阶段回手（仪式Spirit怪兽②效果）
        r'(?:这张卡|此卡)特殊召唤的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
        # 模式3：召唤·反转的回合结束阶段回手（下级灵魂怪兽标准模式）
        r'(?:这张卡|此卡)召唤·反转的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
        # 模式4："不能特殊召唤" + 结束阶段回手（早期灵魂怪兽双特征）
        r'这张卡不能特殊召唤.*?(?:这张卡|此卡).{0,10}(?:召唤|反转)的回合的结束阶段发动.*回到持有者手卡',
        # 模式5："自己结束阶段发动"简短句式——早期Spirit效果文本中省去召唤条件提及
        r'自己结束阶段发动[。．.].*(?:这张卡|此卡)回到持有者手卡',
    ]

    C.inferred_spirit = any(re.search(pat, C.effect_text) for pat in spirit_patterns)
    return C.inferred_spirit


# ===== P52-ARCH-5: 文档枚举表对应的代码Enum（供sync_check.py验证） =====

class AtomType(Enum):
    """§3.2.1: 原子效果类型枚举
    值来自 registry/atom_catalog.py 的 ATOM_CATALOG keys
    """
    # ── 抽卡 / 检索 ──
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
    # ── 堆墓 ──
    MILL_DECK_EXACT = auto()
    MILL_DECK_RANGE = auto()
    MILL_DECK_TOP = auto()
    MILL_HAND = auto()
    MILL_OPPONENT_DECK = auto()
    # ── 回收 ──
    RECOVER_TO_HAND = auto()
    RECOVER_TO_FIELD = auto()
    RECOVER_TO_DECK = auto()
    RECOVER_TO_EXTRA = auto()
    RECOVER_BANISH_TO_GY = auto()
    RETURN_TO_EXTRA_DECK = auto()
    # ── 特殊召唤 ──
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
    # ── 去除 ──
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
    # ── 无效 / 阻抗 ──
    NEGATE_EFFECT_AND_DESTROY = auto()
    NEGATE_ACTIVATION = auto()
    NEGATE_ACTIVATION_AND_DESTROY = auto()
    NEGATE_EFFECT_ONLY = auto()
    NEGATE_EFFECT_PERMANENTLY = auto()
    NEGATE_SUMMON = auto()
    NEGATE_ATTACK = auto()
    NEGATE_ALL_ON_FIELD = auto()
    ANTI_CHAIN = auto()
    # ── 封锁 ──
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
    # ── 保护 ──
    TARGET_IMMUNE = auto()
    TARGET_IMMUNE_CANNOT_BE_TARGETED = auto()
    IMMUNE_ACTIVATED_EFFECTS = auto()  # §6.1: 免疫发动效果（对应IMMUNE_ACTIVATED_EFFECTS）
    BANISH_IMMUNE = auto()             # §6.1: 除外免疫
    EFFECT_DESTROY_IMMUNE = auto()
    BATTLE_DESTROY_IMMUNE = auto()
    UNAFFECTED_BY_SPECIFIC_CARD = auto()
    UNAFFECTED_BY_EFFECTS = auto()
    TRIBUTE_IMMUNE = auto()
    CONTROL_IMMUNE = auto()  # §6.1: 控制权变更免疫
    CANNOT_BE_ATTACK_TARGET = auto()
    DESTROY_SUBSTITUTE = auto()
    DESTROY_SUBSTITUTE_SEND_SELF = auto()
    DESTROY_SUBSTITUTE_TRIBUTE_SELF = auto()
    DESTROY_SUBSTITUTE_BANISH_SELF = auto()
    DESTROY_SUBSTITUTE_DETACH = auto()       # 代破：超量素材取除代替
    TRIBUTE_SUBSTITUTE_DOUBLE = auto()
    BATTLE_DESTROY_IMMUNE_AURA = auto()
    EFFECT_DESTROY_IMMUNE_AURA = auto()
    TARGET_IMMUNE_AURA = auto()
    TARGET_REDIRECT = auto()  # P100-FIX: 效果对象转移——把效果的对象转换为这张卡
    ATTACK_REDIRECT = auto()  # 攻击对象转移——转移攻击到其他怪兽
    # ── LP ──
    LP_DAMAGE = auto()
    LP_DAMAGE_EQUAL_TO_ATK = auto()
    LP_DAMAGE_EFFECT = auto()
    LP_RECOVER = auto()
    SELF_LP_DAMAGE = auto()
    SELF_LP_PAYMENT = auto()
    LP_DAMAGE_SCALED = auto()
    BATTLE_DAMAGE_REFLECT = auto()  # 战斗伤害反射——让对方也承受对自己的战斗伤害
    # ── 数值变更 ──
    ATK_GAIN = auto()
    ATK_GAIN_WHILE_ON_FIELD = auto()
    ATK_GAIN_TEMPORARY = auto()
    DEF_GAIN = auto()
    LEVEL_CHANGE = auto()
    LEVEL_CHANGE_SELF = auto()
    LEVEL_CHANGE_OTHER = auto()
    LEVEL_MODULATION = auto()       # 等级变为任意值（1~N任意等级）
    ATTRIBUTE_GRANT = auto()
    ATTRIBUTE_GRANT_ALL = auto()    # 属性赋予全场
    ATTRIBUTE_CHANGE = auto()       # 补充24: 变更怪兽属性（"变成光属性"）
    RACE_GRANT = auto()
    RACE_GRANT_ALL = auto()    # 种族赋予全场
    RACE_CHANGE = auto()            # 补充24: 变更怪兽种族（"变成战士族"）
    COUNTER_PLACE = auto()
    COUNTER_REMOVE = auto()
    # ── 战斗 ──
    # P53-ARCH-8: ATK/DEF变成（绝对数值变更，区别于GAIN的相对增减）
    ATK_BECOME = auto()
    DEF_BECOME = auto()
    # ATK/DEF交换（"攻击力·守备力交换"）
    ATK_DEF_SWAP = auto()
    # P38: 卡片自身基础身板数值（非效果产出的ATK/DEF值，用于GenericMaterialFodder判定）
    BATTLE_STAT_VALUE = auto()
    # ── 战斗 ──
    MULTI_ATTACK = auto()
    EXTRA_ATTACK = auto()
    DIRECT_ATTACK = auto()
    PIERCING_DAMAGE = auto()
    BATTLE_DAMAGE_DOUBLE = auto()  # 战斗伤害变成N倍——伤害倍增
    CHANGE_BATTLE_POSITION = auto()
    BATTLE_POSITION_CHANGE = auto()
    # ── 装备 ──
    EQUIP_OPPONENT = auto()
    EQUIP_FROM_FIELD_TO_SELF = auto()
    EQUIP_TRANSFER = auto()
    EQUIP_SELF = auto()
    SET_IN_SLOT = auto()
    # ── 杂项 ──
    NAME_CHANGE = auto()
    EFFECT_COPY = auto()
    EFFECT_APPLY = auto()
    MATERIAL_ROLE_FLEX = auto()
    MATERIAL_ARCHETYPE_GRANT = auto()
    MATERIAL_FROM_HAND = auto()  # P??-FIX: 手卡的这张卡也能作为连接素材等——素材位置灵活化
    DICE_ROLL = auto()
    COIN_TOSS = auto()
    SHUFFLE_INTO_DECK = auto()
    CONFIRM_DECK_TOP = auto()
    DECK_SHUFFLE = auto()
    COST_TRIBUTE_VARIABLE_EXPECTED = auto()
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
    # ── 怪兽区域位置移动 ──
    ZONE_RELOCATE = auto()
    ZONE_SWAP = auto()


class CostType(Enum):
    """§3.2.2: cost类型枚举"""
    COST_TRIBUTE = auto()
    COST_TRIBUTE_SELF = auto()
    COST_TRIBUTE_OPPONENT = auto()
    COST_TRIBUTE_THRESHOLD = auto()
    COST_DISCARD = auto()
    COST_DISCARD_SPECIFIC = auto()
    COST_DISCARD_WITH_RACE = auto()
    COST_DISCARD_WITH_ATTRIBUTE = auto()
    COST_DISCARD_WITH_ARCHETYPE = auto()
    COST_DISCARD_WITH_TYPE = auto()
    COST_SEND_TO_GY = auto()
    COST_SEND_TO_GY_FROM_DECK = auto()
    COST_SEND_SELF_TO_GY = auto()
    COST_SEND_SELF_TO_GY_FROM_HAND = auto()
    COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY = auto()
    COST_BANISH = auto()
    COST_BANISH_FROM_HAND = auto()
    COST_BANISH_SELF = auto()
    COST_BANISH_SELF_FROM_FIELD = auto()
    COST_BANISH_SELF_FROM_GY = auto()
    COST_BANISH_DECK_TOP = auto()
    COST_BANISH_FROM_DECK_NAMED = auto()
    COST_LP = auto()
    COST_SELF_LP_HALF = auto()
    COST_NO_BATTLE_DAMAGE = auto()
    COST_DETACH_XYZ_MATERIAL = auto()
    COST_DETACH_XYZ_MATERIAL_MULTI = auto()
    COST_DESTROY_SELF = auto()
    COST_DESTROY_OWN = auto()
    COST_RETURN = auto()               # P52-ARCH-3: 回到手卡/卡组旧卡合并变体
    COST_RETURN_TO_DECK = auto()
    COST_RETURN_TO_HAND = auto()
    COST_REMOVE_COUNTERS = auto()
    COST_FUSION_MATERIAL_DECK = auto()
    COST_FUSION_MATERIAL_FIELD = auto()
    COST_FUSION_MATERIAL_HAND = auto()
    COST_SYNCHRO_MATERIAL_FIELD = auto()
    COST_SYNCHRO_MATERIAL_HAND = auto()
    COST_XYZ_MATERIAL_FIELD = auto()
    COST_LINK_MATERIAL_FIELD = auto()
    COST_SKIP_DRAW_PHASE = auto()
    COST_SKIP_MAIN_PHASE = auto()
    COST_SKIP_BATTLE_PHASE = auto()
    COST_END_BATTLE_PHASE = auto()


class ScopeConditionType(Enum):
    """§3.1: scope条件类型枚举"""
    SELF_ONLY = auto()
    EXACT_NAME = auto()
    ARCHETYPE = auto()
    ARCHETYPE_MONSTER = auto()
    ARCHETYPE_CARD = auto()
    RACE = auto()
    ATTRIBUTE = auto()
    LEVEL_EXACT = auto()
    LEVEL = LEVEL_EXACT               # spec别名：LEVEL（文档§3.1 步骤3）
    SUMMON_TYPE = auto()           # §3.1: 召唤类型约束（如通常召唤/特殊召唤/翻转召唤等）
    LEVEL_RANGE = auto()
    ATK_RANGE = auto()
    DEF_RANGE = auto()               # P52: 守备力范围约束（文档§3.1 DEF_RANGE）
    MONSTER_CARD_TYPE_SINGLE = auto()
    MONSTER_CARD_TYPE = MONSTER_CARD_TYPE_SINGLE  # spec别名（文档§3.1 步骤6）
    ABILITY = auto()
    CARD_TYPE = auto()
    ANY_MONSTER = auto()
    ANY_CARD = auto()
    LINK_STATE = auto()
    LINKED_ZONE = auto()
    LINK_ARROW_POINTS_TO = auto()
    SAME_COLUMN = auto()          # P55-ARCH-3: 相同纵列（'和这张卡相同纵列'）
    ADJACENT_ZONE = auto()        # P55-ARCH-3: 相邻区域（'相邻区域'）
    SPATIAL = auto()
    SUMMON_ORIGIN = auto()
    BATTLE_POSITION = auto()
    CONTROL = auto()
    LOCATION = auto()
    ZONE = auto()                    # P52: 区域类型（MAIN_MONSTER_ZONE / EXTRA_MONSTER_ZONE等）
    BATTLE_REFERENCE = auto()
    CHAIN_REFERENCE = auto()         # P52: 连锁上下文指代（TRIGGERING_EFFECT / PREVIOUS_CHAIN_LINK）
    NAME_CONTAINS = auto()


class AmplificationConditionType(Enum):
    """P55-ARCH-4/P52新增: 效果增强条件类型枚举
    用于ConditionalEffectAmplification的条件分类。
    """
    OPPONENT_HAS_LINKED_MONSTER = auto()  # 对方场上有连接状态的怪兽
    SELF_HAS_LINKED_MONSTER = auto()      # 自己场上有连接状态的怪兽
    SELF_GY_HAS_ARCHETYPE = auto()        # 自己墓地有特定种族/属性
    FIELD_HAS_SPECIFIC_CARD = auto()      # 场上有特定卡
    LP_COMPARE = auto()                   # LP比较（自己基本分比对方少）
    OPPONENT_CONDITION = auto()           # 通用对方条件
    SELF_GY_CONDITION = auto()            # 通用自己墓地条件
    LP_CONDITION = auto()                 # 通用LP条件
    MATERIAL_CONDITION = auto()           # 素材条件增强


class CausalRole(Enum):
    """P51-ARCH-5: 因果角色枚举
    卡片在字段体系中的功能角色分类，用于字段协同不对称计算。
    """
    PASSIVE_DEPENDENT = auto()      # 被动依赖型——需要字段队友在场才能工作
    ACTIVE_SUPPORTER = auto()       # 主动贡献型——为字段队友提供支援
    CONDITIONAL_TERMINAL = auto()   # 条件性终端——需要条件满足才能发挥完整功能
    SELF_SUFFICIENT = auto()        # 自足型——有self_enabling_chain_bonus
    NEUTRAL = auto()                # 中性——无显著依赖/贡献


class RoleType(Enum):
    """§5.5: 角色类型枚举
    卡片在卡组体系中的功能角色分类
    """
    R0_GENERIC = auto()             # 通用/无特殊角色
    R1_STARTER = auto()             # 启动点（自身展开起点）
    R2_PROTECTOR = auto()           # 自身保护型
    R3_SEARCHER = auto()            # 检索件
    R4_EXTENDER = auto()            # 展开延伸件
    R5_REMOVAL = auto()             # 去除件
    R6_NEGATE = auto()              # 无效/阻抗件
    R7_LOCK = auto()                # 封锁件
    R8_RECOVERY = auto()            # 回收件
    R9_FLOATER = auto()             # 浮游客（被破坏后触发）
    R10_FINISHER = auto()           # 终结者/OTK件
    R11_HANDTRAP = auto()           # 手坑
    R12_BOARDBREAKER = auto()       # 解场件
    R13_ENGINE_REQUIREMENT = auto() # 引擎必需品（指名卡依赖）
    R14_TOOLBOX = auto()            # 工具箱/万能件
    R15_END_BOARD = auto()          # 终端/压制件
    R16_COMBO_PIECE = auto()        # 组合件
    R17_RESOURCE_GENERATOR = auto() # 资源产生件
    R18_DISRUPTION = auto()         # 干扰件
    R19_SETUP = auto()              # 铺垫/准备件
    R20_GENERIC_MATERIAL_FODDER = auto()  # 被动素材件
    R21_SACRIFICE_OUTLET = auto()   # P52-FIX-6: 永续魔陷牺牲引擎
    R22_SELF_SACRIFICING_PROTECTOR = auto()  # P57-FIX-4: 自毁型保护者


# ===== ScopeCondition输入格式兼容函数 =====
def _normalize_scope_key(v: str) -> str:
    """将字符串scope_type转为ScopeConditionType枚举名（兼容函数）"""
    try:
        return ScopeConditionType[v].name
    except KeyError:
        return v


@dataclass
@dataclass
class ScopeGroup:
    """作用域组（组内AND语义），与 spec §3.1 ScopeGroup 对应"""
    scopes: list['ScopeCondition'] = field(default_factory=list)


@dataclass
class ScopeCondition:
    """作用域条件"""
    scope_type: str  # SELF_ONLY, EXACT_NAME, ARCHETYPE, RACE, ATTRIBUTE, etc.
    value: str = ""
    operator: str = "EQ"          # EQ / NEQ / GT / LT / GTE / LTE（默认 EQ）
    exclude_exact_name: str | None = None  # 排除指定卡名（如「废铁金刚」以外）
    self_excluded: bool = False


@dataclass
class FieldStatComparison:
    """P57-ARCH-3: 场上统计比较条件"""
    comparison_metric: str = ""       # ATK / DEF / LEVEL / RANK / LINK_RATING
    comparison_mode: str = ""         # HIGHEST / LOWEST
    comparison_scope: str = ""        # ALL_MONSTERS / OPPONENT_MONSTERS / SELF_MONSTERS
    target_condition: str = ""        # "在对方场上存在" / "在自己场上存在" / "不存在"
    P_condition_met: float = 0.55     # 默认≈0.55
    data_source_layer: str = "L2_ENV_ESTIMATED"


@dataclass
class TriggerConstraint:
    """触发条件附加约束"""
    constraint_type: str
    scope: Optional[ScopeCondition] = None
    relation: str = "AND"
    trigger_source_self_excluded: bool = False
    min_value: int = 0
    max_value: Optional[int] = None
    # P57-ARCH-3: 场上统计比较条件
    field_stat_comparison: Optional[FieldStatComparison] = None


@dataclass
class AlternativeTrigger:
    """双事件OR触发 (P47 §2.4.3)"""
    triggers: list['TriggerOption'] = field(default_factory=list)
    relation: TriggerRelation = TriggerRelation.OR


@dataclass
class TriggerOption:
    """P47 §2.4.3: AlternativeTrigger 的子选项"""
    trigger_condition: str = ""       # 触发条件枚举名（如 ON_SUMMON）
    timing_window: float = 0.30       # 触发窗口概率
    spell_speed: int = 1              # 法术速度
    has_self_constraint: bool = False # 是否限定自身
    trigger_constraints: list = field(default_factory=list)  # 附加约束


@dataclass
class CompoundTrigger:
    """复合触发"""
    primary_trigger: str = ""
    secondary_constraint: str = ""
    temporal_relation: str = "SAME_TURN"


@dataclass
class ParameterizedProtection:
    """G0/H: 参数化保护模型
    抗性体系从离散枚举升级为参数化模型，精确处理有来源约束、有时限、有排除自身的条件性保护。
    """
    source_filter: str = "ALL"  # 免疫来源过滤: ALL / MONSTER / SPELL / TRAP / EXTRA_DECK_MONSTER / MAIN_DECK_MONSTER / OPPONENT_MONSTER / OPPONENT_EXTRA_DECK_MONSTER / OPPONENT_ALL
    effect_type: str = "ALL_EFFECTS"  # 免疫效果类型: ALL_EFFECTS / ACTIVATED_EFFECTS / CONTINUOUS_EFFECTS / MONSTER_ACTIVATED_EFFECTS / UNAFFECTED_BY_SPECIFIC_CARD
    specific_card_name: str | None = None  # （P29新增）当 effect_type=UNAFFECTED_BY_SPECIFIC_CARD 时，存储豁免的卡名
    scope: str = "SELF_ONLY"  # 保护覆盖对象: SELF_ONLY / SELF_AND_OWN_MONSTERS / FIELD_ALL
    scope_scopes_groups: list | None = None  # 精细保护范围补充，当 scope 不足以表达 AND 组合约束时
    duration: str = "PERMANENT"  # 持续时间: PERMANENT / THIS_TURN / WHILE_ON_FIELD / UNTIL_END_PHASE / UNTIL_LEAVES_FIELD
    excludes_self: bool = False  # 是否排除自身
    extra_immunities: set[str] = field(default_factory=set)  # 额外叠加的免疫类型: BATTLE_DESTROY / EFFECT_DESTROY / TARGET / BANISH / BOUNCE / TRIBUTE / CONTROL


@dataclass
class AtomEffect:
    """原子效果"""
    type: str  # 如 DRAW, SEARCH, DESTROY, SS_FROM_DECK 等
    sub_type: str = ""
    base_value: float = 0.0
    quantity: float = 1.0
    source_locations: set[str] = field(default_factory=set)
    scopes_groups: list[list[ScopeCondition]] = field(default_factory=list)
    rider: Rider | None = None  # 附加修饰器（如 RIDER_IGNORE_SUMMON_COND / RIDER_BANISH_ON_LEAVE / RIDER_DESTROY_ON_LEAVE）
    is_self_search: bool = False
    is_targeting: bool = False     # 是否取对象（由targets_how推断，True=TargetType.OBJECT）
    is_self: bool = False          # 是否作用于自身
    target_owner: TargetOwner = TargetOwner.OPPONENT  # DESTROY/BOUNCE等所有者的枚举
    battle_position: BattlePosition | None = None  # 特殊召唤时的初始表示形式（FACEUP_ATTACK / FACEUP_DEFENSE / FACEDOWN_DEFENSE）
    duration: str = ""
    # P47-SYSFIX-GAP1: 保护目标的区分——SELF(自身保护) vs SCOPE_OTHERS(授予他人) vs SCOPE_ALL(全体含自身)
    protection_target: str = "SELF"  # SELF / SCOPE_OTHERS / SCOPE_ALL
    # P47-SYSFIX-GAP2: 授予型保护上的受益者粒度频率(per-beneficiary per-turn)
    per_beneficiary_frequency: int = -1  # -1=无此约束, 1=每个受益者每回合1次, 2=每回合2次...
    # P47-SYSFIX-GAP8: 响应型去除标记——在对方发动效果时响应性去除
    is_responsive_removal: bool = False
    # P45-GAP-NEGLOC: NEGATE source_location区分
    negate_source: str = ""  # 如 "HAND" / "FIELD" / "GY"
    # G0: 链式隐式无效检测标记
    implicit_negation_detected: bool = False
    # P56-FIX-2: RETURN_TO_DECK位置子类型
    return_position: ReturnPosition | None = None
    # P57-FIX-2: 效果副作用自毁
    self_destruct_consequence: bool = False
    # P54-ARCH-1: 元效果类型标记
    meta_effect_type: MetaEffectType | None = None
    meta_effect_scope: list[ScopeCondition] = field(default_factory=list)
    meta_effect_target_type: str = ""  # "SPELL_SPEED" / "PROTECTION" / "ATK_DEF" / "COUNTER"
    # P57-FIX-3: META_COUNTER_PROTECTION参数
    counter_success_rate: float = 0.85
    # P56-ARCH-4: 数据来源三层透明度标记
    data_source_layer: str = "L0_TEXT_EXTRACTABLE"  # L0_TEXT_EXTRACTABLE / L1_D_COMPUTABLE / L2_ENV_ESTIMATED
    # 原子粒度强制/可选标记
    is_mandatory: bool = True  # P20：原子粒度，默认继承Effect.is_mandatory
    is_token: bool = False     # 是否涉及衍生物
    token_level: int = 0         # P41-10: 衍生物等级（0=未明确指定）
    restriction: str | None = None  # 额外限制描述
    source_locations_and: bool = False  # source_locations间是AND关系
    source_probabilities: dict[str, float] = field(default_factory=dict)  # P60: 非等权来源概率, key=来源名, value=P(source_i), 空=等权
    source_multiplier_bonus: float = 1.0  # P60: 来源位置乘数附加修正（如SS_RITUAL_FROM_HAND_NO_SPELL×1.10）
    quality_multiplier: float = 1.0  # 质量乘数（由target scopes_groups决定）
    # P45-GAP-BULLET: is_targeting在bullet子项上的附着粒度——继承Effect级targets_how
    targets_how: TargetType = TargetType.NOT_APPLICABLE
    # P21/P28: 时序依赖折扣（"那之后"后段原子 ×0.85 / 隐式时序依赖 ×0.85）
    sequential_dependency_discount: float = 1.0
    # §3.1: 目标位置（如DECK/GY/HAND/FIELD/BANISH/EXTRA_DECK等）
    target_location: str = ""
    # P41-7新增·上下界评分：对"最多N"的上下界天花板评分
    quantity_lower_bound: float = 0.0  # 下界估计（保守）floor(N/2)
    quantity_upper_bound: float = 0.0  # 上界估计（天花板）N
    quantity_estimate: float = 0.0     # 中位评分 = 0.7*下界 + 0.3*上界（带边际递减）
    # P41-7新增·SEARCH precision multiplier替代quality_multiplier
    search_precision_multiplier: float = 0.0  # 0.0=未设置, 否则=SEARCH子类型乘数/1.5
    # P59新增·PLACE放置方向乘数（placement_face_down_multiplier）
    placement_face_down: bool | None = None  # True=盖放, False=表侧表示放置, None=未明确默认折中
    # P60-TI-ALIGN: destroyed_card_type过滤维度（spec §2.4.2 atom_matches_trigger：区分破坏怪兽/魔法/陷阱）
    destroyed_card_type: str = ""  # "MONSTER" / "SPELL" / "TRAP" / "ANY" / ""（未指定=ANY）
    # P44-DIV-5: COND→timing_window 条件联动折扣（per-atom timing_window乘数，由acc.py的cond_timing_discount设置）
    timing_window_multiplier: float = 1.0
    # P50-FIX-6: NEGATIVE_AURA的子类型——限制的具体行为（"CANNOT_ATTACK" / "CANNOT_ACTIVATE" / ""）
    aura_type: str = ""


@dataclass
class CostEvent:
    """P52-ARCH-2: 成本事件——cost动作产生的可触发事件"""
    event_type: str  # 如 "SEND_TO_GY" / "DESTROY" / "TRIBUTE" / "BANISH"
    target_scope: list[ScopeCondition] = field(default_factory=list)
    target_card_type: str = ""  # 被cost的卡的类型
    # P60-TI-ALIGN: cost事件参数扩展（cost_event_to_trigger_map spec对齐）
    source_location: str = "FIELD"  # cost事件发生的来源区域，从cost scope推断
    owner: str = "OWN"              # cost操作方的owner标识


@dataclass
class ThresholdConvergeInfo:
    """P53-ARCH-6: 阈值收敛成本信息"""
    threshold_type: str = ""     # ATK_DEF_SUM / LEVEL_SUM / DEF_SUM / ATK_SUM / COUNT_MULTIPLY
    threshold_value: int = 0
    stat_function: str = ""      # ATK+DEF的函数描述
    stat_pool_source: str = ""   # 消耗对象的来源（FIELD / HAND / GY / DECK / HAND_FIELD）
    stat_pool_scope: str = ""    # 消耗对象的可选范围约束（如「自己场上的怪兽」→OWN_FIELD_MONSTER）
    N_expected: int = 1          # 期望解放数量


@dataclass
class CostAtom:
    """费用原子"""
    type: str
    value: float = 0.0            # 原始扣分值（从cost类型权重表查得，保持向后兼容）
    quantity: int = 1
    scope: Optional[ScopeCondition] = None
    # P52-FIX-10/P52-ARCH-1: 成本二维修正模型字段
    scope_constraints: list[ScopeCondition] = field(default_factory=list)
    availability_factor: float = 1.0      # cost载体可得性 ∈[0,1]
    synergy_rebate: float = 0.0           # cost可触发D中其他卡的TI价值 ∈[0,0.40]
    condition_rarity_penalty: float = 0.0  # "需场上特定卡" vs "手卡随时可付"
    cost_as_effect_flag: bool = False     # P52-ARCH-4: 成本即价值标记
    # P52-ARCH-2: cost事件TI桥接
    triggers_ti_events: list[CostEvent] = field(default_factory=list)
    # P52-FIX-3/10: cost事件来源位置（如FIELD/GY/HAND/DECK），从cost scope推断
    source_location: str = "FIELD"
    # P56-FIX-1: availability二维分层
    deckbuilding_availability: float = 0.67  # ∈{0.0, 0.33, 0.67, 1.0}
    gameplay_availability: float = 1.0       # 游戏中动态可得性
    # P53-ARCH-6: 阈值收敛
    threshold_converge: Optional[ThresholdConvergeInfo] = None
    # P52-二维修正后的有效成本值（缓存，由scoring/efficiency层计算后回写）
    cost_effective: Optional[float] = None
    counter_name: str = ""  # 指示物名称（COST_REMOVE_COUNTERS专用）

    @property
    def exact_name_targets(self) -> list[str]:
        """收集cost原子中所有EXACT_NAME类型的scope目标卡名"""
        targets = []
        if self.scope and getattr(self.scope, 'scope_type', None) == 'EXACT_NAME':
            targets.append(self.scope.value)
        for sc in getattr(self, 'scope_constraints', []):
            if getattr(sc, 'scope_type', None) == 'EXACT_NAME':
                targets.append(sc.value)
        return targets


class LockTiming(Enum):
    """§4.3: 自肃时间窗口类型"""
    POST_ACTIVATION = auto()  # "这个效果的发动后"——发动后开始生效
    TURN_LOCK = auto()        # "发动的回合"/"这个回合"——全局回合锁定
    IMMEDIATE = auto()        # 立即生效，无法先做其他操作


@dataclass
class StapleCard:
    """P54-FIX-1: 泛用卡数据类——用于自肃构筑机会成本计算"""
    name: str = ""
    attribute: str = ""
    race: str = ""
    archetype: str = ""
    card_type: str = ""  # MONSTER / SPELL / TRAP
    play_rate: float = 0.0    # 环境出场率
    icp: float = 0.0          # 一般卡组中ICP贡献


@dataclass
class Lock:
    """封锁/自肃"""
    lock_type: str
    lock_value: str = ""      # P54-FIX-1: 自肃的取值（如暗属性自肃→"暗"，自奏字段自肃→"自奏圣乐"）
    duration: str = "THIS_TURN"  # TURN_END, THIS_TURN, WHILE_ON_FIELD, DUEL, PERMANENT, WHILE_ON_FIELD_THIS_TURN
    timing: str = "IMMEDIATE"    # POST_ACTIVATION, TURN_LOCK, IMMEDIATE — 自肃何时开始生效
    scope: str = "SELF"  # SELF（自肃）, OPPONENT_ONLY（正面LOCK原子）, BOTH_PLAYERS（双方封锁）, DECK_WIDE（全局封锁）
    activation_window: str = ""  # 条件性LOCK窗口


@dataclass
class ConditionalEffectGrant:
    """P35: 条件性效果获得——素材条件满足时解锁"""
    material_condition: MaterialCondition = field(default_factory=MaterialCondition)
    granted_effect_ref: int | None = None
    P_material_satisfied: float = 0.30


@dataclass
class OptionalAlternativeActivationCost:
    """P46新增·GAP-6修复: 可选替代激活费用
    该卡存在两种发动模式：(A) 免费发动 (baseline); (B) 支付追加cost发动 (enhanced)
    ICP取max(baseline_icp, enhanced_icp - cost_penalty)
    """
    cost_text: str = ""                           # 追加cost的文本
    cost_atoms: list = field(default_factory=list) # 解析后的费用原子列表
    enhancement_effect_id: int = 0                 # 解锁的增强效果编号
    enhancement_type: str = "EFFECT_BOOST"         # CHOOSE_ONE_UPGRADE / EFFECT_BOOST / UNLOCK_ADDITIONAL_EFFECT
    baseline_icp: float = 0.0                      # 免费路径ICP
    enhanced_icp: float = 0.0                      # 增强路径ICP（含cost_penalty前）
    cost_penalty: float = 0.0                      # 追加cost的penalty值


@dataclass
class ConditionalChoiceUpgrade:
    """P46新增·GAP-3修复: 条件性CHOOSE_ONE升级
    CHOOSE_ONE的选择数可在满足条件时升级（从"选1个"→"选两方"）
    """
    condition: str = ""                            # 升级条件描述
    condition_cost: str = ""                       # 条件对应的cost类型
    upgraded_count: int = 2                         # 升级后的可选数量
    baseline_count: int = 1                         # 基础可选数量


@dataclass
class SummonMaterialCondition:
    """召唤素材条件限制"""
    # ALL_RITUAL_MONSTERS（全部素材必须是仪式怪兽）
    # ALL_NORMAL_MONSTERS（全部素材必须是通常怪兽）
    # ALL_EFFECT_MONSTERS（全部素材必须是效果怪兽）
    # ALL_ARCHETYPE（全部素材必须是某字段怪兽）
    # ALL_ATTRIBUTE（全部素材必须是某属性怪兽）
    # ALL_RACE（全部素材必须是某种族怪兽）
    material_filter_type: str = ""
    filter_value: Optional[str] = None
    applies_to: Optional[List[int]] = None  # 仅适用于哪些 PASSIVE 效果的 id 列表


@dataclass
class MaterialRequirement:
    """P56-FIX-6/28: 素材需求结构
    从素材行（超量/融合/链接/同调）提取结构化召唤起源约束。
    §4.1.2: 供ISD计算使用，不在ICP中生成Effect。
    """
    description: str = ""
    min_count: int = 1
    max_count: int | None = None
    monsters_only: bool = True
    summon_origin_constraints: list[ScopeCondition] = field(default_factory=list)
    # P45新增·spec §4.1.2: composite_specificity（混合素材复合精确度）
    composite_specificity: float | None = None  # 混合素材的复合精确度（瓶颈×compact_penalty），非混合素材为None
    # P45新增·spec §4.1.2: 素材ATK/DEF/等级约束
    atk_min: int | None = None       # 素材ATK下限约束（如"攻击力2500以上"）
    atk_max: int | None = None       # 素材ATK上限约束（如"攻击力1500以下"）
    def_min: int | None = None       # 素材DEF下限约束
    def_max: int | None = None       # 素材DEF上限约束
    # P45新增·spec §4.1.2: 指名素材约束
    named_material: str | None = None              # 指定素材卡名（如"青眼白龙"），复合适配存储第一个精确卡名约束
    named_materials: list[str] = field(default_factory=list)  # 所有指定卡名素材列表
    # P45新增·spec §4.1.2: 场地魔法依赖
    requires_field_spell: bool = False  # 是否需要场地魔法
    extra_constraints: list[str] = field(default_factory=list)  # 字符串型兜底字段（spec §4.1.2: List[str]）
    # P28: 超量素材字段
    rank: int | None = None              # 超量等级（第1捕获组）
    requires_same_level: bool = False    # 超量：要求所有素材同等级（默认True）
    # P28: 通用约束字段（适用于所有素材类型）
    attribute_restriction: str = ""      # 属性约束（如"暗"）
    race_restriction: str = ""           # 种族约束（如"龙族"）
    archetype_restriction: str = ""      # 字段约束（如"六武众"）
    # P28: 等级范围约束（融合/同调素材）
    level_min: int | None = None        # 最小等级（如"5星以上"→5）
    level_max: int | None = None        # 最大等级（如"4星以下"→4）
    # P28: 怪兽卡类型约束（链接/同调）
    required_monster_card_type: MonsterType | None = None
    # P28: 关系约束（链接素材"卡名不同"等）
    relational_constraints: list[RelationalConstraint] = field(default_factory=list)
    # P28: "至少1只必须满足"约束（如"包含「字段」怪兽"）
    at_least_one_must_match: str | None = None  # spec: ScopeCondition | None, 当前parser暂输出str
    # P28: 种族OR种族替代列表（如"昆虫族·植物族怪兽"→[昆虫族, 植物族]）
    race_alternatives: list[str] = field(default_factory=list)
    # P28: 各素材段独立specificity数组（融合素材逐段计算）
    material_specificities: list[float] = field(default_factory=list)
    # P28: 同调素材字段
    requires_tuner: bool = False         # 需要调整怪兽
    requires_non_tuner: bool = False     # 需要调整以外的怪兽
    # P28: 额外卡组素材阶跃惩罚标记
    requires_extra_deck_monster: bool = False
    # P56-FIX-6: 额外卡组素材计数（≥2时 specificity cap 从0.35降至0.20）
    extra_deck_material_count: int = 0  # 额外卡组类型素材的数量（parser暂输出1，待细化）

    # === P45新增·spec §4.1.2 字段名对齐属性 ===
    @property
    def min_monsters(self) -> int:
        """spec §4.1.2: 最少怪兽素材数（min_monsters别名）"""
        return self.min_count

    @min_monsters.setter
    def min_monsters(self, value: int) -> None:
        self.min_count = value

    @property
    def max_monsters(self) -> int | None:
        """spec §4.1.2: 最多怪兽素材数（max_monsters别名）"""
        return self.max_count

    @max_monsters.setter
    def max_monsters(self, value: int | None) -> None:
        self.max_count = value

    @property
    def material_specificity(self) -> float:
        """§4.1.2: 计算素材约束specificity（约束越具体→值越小→ISD越低）。
        用于ISD计算中体现素材约束带来的出场难度。
        specificity ∈ [0.0, 1.0]，值越低表示约束越具体（更难满足）。
        P56-FIX-6: 参考值——精确卡名=0.10，字段=0.30，种族+属性=0.50，仅种族=0.55（P28 GAP-3），
        种族或属性=0.60，等级范围=0.85，ATK范围=0.80~0.90，任意怪兽=1.0。
        P30: 等级密度分化修正。P35: min_monsters数量折扣。
        """
        constraint_specificities = []
        # P56-FIX-6: 精确卡名素材约束（指定卡名→0.1，极难凑）
        if self.named_material is not None or self.named_materials:
            constraint_specificities.append(0.10)
        # 超量素材：等级约束
        if self.rank is not None:
            constraint_specificities.append(0.75)  # 固定等级N→0.75
        # 等级范围约束（融合/同调）
        if self.level_min is not None or self.level_max is not None:
            constraint_specificities.append(0.85)  # 等级范围约束
        # P56-FIX-6: 属性+种族联合约束→0.5（仅当无字段干扰时）
        if self.attribute_restriction and self.race_restriction:
            # 种族+属性联合：比各自独立更严格
            constraint_specificities.append(0.50)
        elif self.attribute_restriction and not self.race_restriction:
            constraint_specificities.append(0.80)  # 仅属性→0.80
        elif self.race_restriction and not self.attribute_restriction and not self.archetype_restriction:
            # P28 GAP-3: 仅种族约束（无属性/字段）→0.55（介于种族+属性0.5和种族或属性0.6之间）
            constraint_specificities.append(0.55)
        elif self.race_restriction and not self.attribute_restriction:
            # 有种族+字段时，依然视为纯种族，使用0.55
            constraint_specificities.append(0.55)
        # 种族替代约束（OR型：任意满足即可，比单种族更宽松）
        if self.race_alternatives:
            n_alt = len(self.race_alternatives)
            alt_spec = 0.60 + (1.0 - 0.60) * (1.0 - 0.5 ** n_alt)  # 2种→0.70, 3+→~0.80；对齐"种族或属性"0.6基准
            constraint_specificities.append(alt_spec)
        # 字段约束
        if self.archetype_restriction:
            constraint_specificities.append(0.30)
        # 怪兽卡类型约束
        if self.required_monster_card_type is not None:
            constraint_specificities.append(0.50)
        # 同调：调整约束
        if self.requires_tuner:
            constraint_specificities.append(0.60)
        # P56-FIX-6: ATK范围约束
        if self.atk_min is not None and self.atk_max is not None:
            # 双端ATK约束（如"攻击力2000~2500"）→介于0.80~0.90之间
            constraint_specificities.append(0.85)
        elif self.atk_min is not None:
            # ATK下限（如"攻击力2500以上"）→0.80（高ATK怪兽数量较少）
            constraint_specificities.append(0.80)
        elif self.atk_max is not None:
            # ATK上限（如"攻击力1500以下"）→0.90（低ATK怪兽更多，范围更宽）
            constraint_specificities.append(0.90)
        # P56-FIX-6: DEF范围约束
        if self.def_min is not None or self.def_max is not None:
            constraint_specificities.append(0.85)  # 守备力范围：类比ATK范围，0.85~0.90
        # 素材数要求——移除此处的固定0.60，由下方的P35 min_monsters折扣统一处理
        # （P35公式 final_specificity = static_specificity × (2 / max(min_monsters, 2)) 覆盖此场景）

        # P56-FIX-6: at_least_one_must_match composite specificity（spec §4.1.2）
        # 公式：composite_specificity = at_least_one_spec × 0.5 + free_slot_spec(1.0) × 0.5
        if self.at_least_one_must_match:
            cond = self.at_least_one_must_match
            # 解析约束字符串确定base specificity
            if cond.startswith('ABILITY('):
                # 调整约束（ABILITY("TUNER")）
                base_spec = 0.60
            else:
                # 字段约束（字段名）
                base_spec = 0.30
            # 混合specificity：至少1只满足约束 + 其余任意（加权平均）
            composite_spec = base_spec * 0.5 + 1.0 * 0.5
            constraint_specificities.append(composite_spec)

        if not constraint_specificities:
            if self.min_count >= 2:
                # P56-FIX-6: N只以上怪兽 → 0.7×(1-0.1×(N-2))
                # 当N不确定时取平均指导值（spec §4.1.2）
                if self.max_count is not None:
                    effective_n = (self.min_count + self.max_count + 1) // 2  # ceil((min+max)/2)
                else:
                    # 典型上限 = min_monsters + 2
                    effective_n = (self.min_count + self.min_count + 2) // 2  # floor((2*min+2)/2)
                base = 0.7 * (1.0 - 0.1 * (effective_n - 2))
                base = max(base, 0.25)  # 下限保护
            else:
                base = 1.0  # 任意怪兽→无约束
        else:
            # 取最严格约束（最低specificity）为基础
            base = min(constraint_specificities)
            # 复合约束取瓶颈×compact_penalty
            n_constraints = len(constraint_specificities)
            if n_constraints >= 2:
                compact_penalty = 0.85 ** (n_constraints - 1)
                base = base * compact_penalty

        # P30: 等级密度分化修正——固定等级N的全局卡池占比修正
        if self.rank is not None:
            # P30: Lv1×0.85, Lv2×0.92, Lv3×0.97, Lv4×1.0, Lv5+×1.02
            level_density_factor = {
                1: 0.85, 2: 0.92, 3: 0.97, 4: 1.0,
            }.get(self.rank, 1.02)
            base *= level_density_factor

        # P35: min_monsters数量折扣——在等级密度分化修正之后叠加
        if self.min_count >= 2:
            # M=2（标准门槛）→不额外折扣；M≥3→×(2/M)，下限×0.25
            quantity_factor = 2.0 / max(self.min_count, 2)
            quantity_factor = max(quantity_factor, 0.25)  # 下限×0.25（对应M=8+）
            base *= quantity_factor

        # P56-FIX-6: 额外卡组素材阶跃惩罚（§2.6 规则4b）
        # 同调怪兽1只以上等单一额外卡组怪兽素材→0.35；多个额外卡组怪兽素材→0.20
        # 通过extra_deck_material_count区分：count≥2→0.20，count=1→0.35
        if self.requires_extra_deck_monster:
            extra_deck_cap = 0.20 if self.extra_deck_material_count >= 2 else 0.35
            base = min(base, extra_deck_cap)

        # P56-FIX-6: SUMMON_ORIGIN quality multiplier
        # 素材specificity受SUMMON_ORIGIN约束的影响（spec: FROM_EXTRA_DECK→×0.65，FROM_GY→×0.25）
        if self.summon_origin_constraints:
            summon_origin_quality = {
                "FROM_EXTRA_DECK": 0.65,
                "FROM_HAND": 0.80,
                "FROM_GY": 0.25,
                "FROM_BANISH": 0.30,
                "FROM_MAIN_DECK": 0.85,
                "RITUAL_SUMMONED": 0.40,
            }
            # AND约束：取最小quality（最严格约束主导）
            min_quality = min(
                summon_origin_quality.get(sc.value, 1.0)
                for sc in self.summon_origin_constraints
            )
            base *= min_quality

        # P56-FIX-6: 关系性约束specificity折扣（spec §4.1.2）
        # 先忽略关系性约束分别计算基础specificity，再应用关系性约束折扣因子
        if self.relational_constraints:
            RELATION_DISCOUNT_MAP = {
                RelationalConstraintType.RELATION_SAME_RACE: 0.70,
                RelationalConstraintType.RELATION_DIFFERENT_ATTRIBUTE: 0.75,
                RelationalConstraintType.RELATION_SAME_ATTRIBUTE: 0.65,
                RelationalConstraintType.RELATION_LEVEL_SUM_EQ: 0.60,
                RelationalConstraintType.RELATION_LEVEL_SUM_GE: 0.75,
                RelationalConstraintType.RELATION_LEVEL_SUM_LE: 0.75,
                RelationalConstraintType.RELATION_DIFFERENT_RACE: 0.70,
                RelationalConstraintType.RELATION_DIFFERENT_NAME: 0.80,
                RelationalConstraintType.RELATION_SAME_LEVEL: 0.65,
                RelationalConstraintType.RELATION_ATK_SUM_GE: 0.60,
            }
            total_relational_discount = 1.0
            for rc in self.relational_constraints:
                discount = RELATION_DISCOUNT_MAP.get(rc.constraint_type, 1.0)
                total_relational_discount *= discount
            base *= total_relational_discount

        return base

    @property
    def specificity(self) -> float:
        """spec §7 P22 alias: material_specificity的简写别名"""
        return self.material_specificity


@dataclass
class ConditionalSelfDestruct:
    """P50-ARCH-1: 状态条件自毁"""
    condition_desc: str = ""
    required_state_type: str = ""  # FIELD_SPELL_ABSENT / FIELD_SPECIFIC_CARD_ABSENT / LP_BELOW
    is_rule_destroy: bool = True
    is_self_triggered: bool = True
    can_be_prevented_by_player: bool = True


@dataclass
class StatResolution:
    """P53-ARCH-7: "?"数值状态解析链路"""
    resolved_atk: Optional[int] = None
    resolved_def: Optional[int] = None
    resolution_effect_id: int = -1
    resolution_condition: str = ""
    resolution_probability: float = 0.4  # 默认P(条件可满足)≈0.3~0.5
    is_stat_replacement: bool = False  # P53-FIX-3: True=身板替代型(ATK_BECOME+DEF_BECOME同时设置)，应替代而非叠加BATTLE_STAT_VALUE


@dataclass
class AmplificationCondition:
    """P55-ARCH-4: 条件性效果增强的条件描述
    对应'对方场上有X存在的场合'/'自己墓地有X存在的场合'/'自己基本分比对方少的场合'等条件子句。
    """
    condition_text: str = ""
    condition_type: AmplificationConditionType = AmplificationConditionType.OPPONENT_CONDITION
    P_condition_met: float = 0.55
    is_per_activation: bool = True  # True=每次发动时重新判定（默认）；False=仅首次判定


@dataclass
class ConditionalEffectAmplification:
    """P55-ARCH-2: 条件性效果增强子结构"""
    base_atoms: list[AtomEffect] = field(default_factory=list)
    amplification_condition: AmplificationCondition = field(default_factory=AmplificationCondition)
    # P55-ARCH-4: 增强条件的原始文本（从amplification_condition.condition_text引用）
    amplification_condition_text: str = ""
    amplified_atoms: list[AtomEffect] = field(default_factory=list)
    P_amplification_condition_met: float = 0.5
    is_pre_condition_not_post: bool = True  # True="的场合"=发动时判定（默认）；False=适用时判定


@dataclass
class ConditionalAtomGroup:
    """P20修复·新增: ●子弹条件分支组
    对应效果中检测到 ●N张以上：效果 模式时的单个分支。
    """
    threshold: int = 0                                  # 条件阈值
    threshold_max: Optional[int] = None                 # P??-FIX: 范围上限（N至M张时的M值，单阈值时=None）
    comparator: str = "gte"                             # P??-FIX: 比较方式 "gte"(≥) / "lte"(≤) / "range"(N至M)
    atoms: list[AtomEffect] = field(default_factory=list)  # 该分支的原子效果列表
    has_optional: bool = False                          # 是否含"可以"
    # P20: 阈值来源推断类型
    threshold_source: ThresholdSource = ThresholdSource.PRECEDING_COUNT


@dataclass
class Effect:
    """解析后的效果对象"""
    id: int = -1
    condition_text: str = ""
    cost_text: str = ""
    effect_text: str = ""
    is_mandatory: bool = False
    is_quick_effect: bool = False
    spell_speed: int = 1
    trigger_condition: TriggerCondition = TriggerCondition.UNKNOWN
    compound_trigger: Optional[CompoundTrigger] = None
    alternative_trigger: Optional[AlternativeTrigger] = None
    trigger_constraint: Optional[TriggerConstraint] = None
    timing_word: TimingWord = TimingWord.IF
    targets_how: TargetType = TargetType.NOT_APPLICABLE
    frequency_restriction: FrequencyRestriction = FrequencyRestriction.NO_RESTRICTION
    is_one_time_use: bool = False
    triggered_passive: bool = False
    self_lock: list[Lock] = field(default_factory=list)
    summon_origin_requirement: SummonOrigin = SummonOrigin.ANY
    # §4.1.2/P53: 召唤素材条件（SummonMaterialCondition），如"只使用仪式怪兽作仪式召唤的这张卡"
    summon_material_condition: Optional['SummonMaterialCondition'] = None
    atoms: list[AtomEffect] = field(default_factory=list)
    costs: list[CostAtom] = field(default_factory=list)
    # P56-ARCH-2/FIX-7: 触发效果主语类型
    trigger_subject: TriggerSubject | None = None
    # P57-ARCH-1/P49-FIX-1: 效果发动源位置
    activation_source: ActivationSource = ActivationSource.MONSTER_TEXT
    # P57-ARCH-1: 效果来源区分
    source: str = ""  # "MONSTER_TEXT" / "PENDULUM_TEXT" / "SELF_LOCK_EXTRACTED"
    # P55-ARCH-2: 条件性效果增强
    conditional_amplification: Optional[ConditionalEffectAmplification] = None
    # §2.6 规则6: ConditionalEnhancement——"再"前缀素材条件增强
    conditional_enhancement: Optional[ConditionalEffectAmplification] = None
    # P55-ARCH-2: 条件性增强的原始condition文本（用于后续原子重新解析）
    amplification_original_text: str = ""
    # P54-FIX-5: 共享OPT标记
    shared_opt_group: Optional[int] = None  # 共享OPT的编号组
    # §2.5 spec对齐: 聚合模式（SUM / MAX_IN_GROUP）
    aggregation_mode: str = ""  # ""=默认求和, "MAX_IN_GROUP"=组内取max
    # P54-FIX-7: PASSIVE_META_GRANT检测
    # §2.4.0.2: ON_TARGETED 子类型（ATTACK_TARGET / EFFECT_TARGET / BOTH）
    on_targeted_sub_type: str = ""
    passive_zone: str = ""  # "FIELD" / "MONSTER_ZONE" / "SPELL_TRAP_ZONE"
    # P57-ARCH-1: 分区域频率限制（灵摆怪兽）：灵摆效果 vs 怪兽效果独立频率
    # PENDULUM_ZONE → 灵摆效果的频率限制，MONSTER_ZONE → 怪兽效果的频率限制
    # 非灵摆怪兽使用单个 frequency_restriction 字段（向后兼容）
    frequency_restrictions: dict[EffectSourceZone, FrequencyRestriction] = field(default_factory=dict)
    # P54-FIX-7: 效果不会被无效化
    is_negation_immune: bool = False
    # P35: 条件性效果获得
    conditional_effect_grant: ConditionalEffectGrant | None = None
    # P22: "再"语义消歧——素材条件/发动时状态条件附加时不触发时序依赖折扣
    no_sequential_discount: bool = False
    # §2.6规则5a: "那之后，可以"——后段可选效果文本
    optional_effect_text: str = ""
    # P28: USE_RESTRICTION 的时效维度
    restriction_duration: str = "PERMANENT"  # PERMANENT / THIS_TURN / WHILE_ON_FIELD / WHILE_ON_FIELD_THIS_TURN
    # §2.4.1.7: 从手卡发动ISD修正标识（IGNITION边界情况）
    isd_modifier: str = ""  # "" / "can_activate_from_hand"
    # P20修复·新增: ●子弹条件分支列表（ConditionalAtomGroup条件分支模式）
    conditional_groups: list[ConditionalAtomGroup] = field(default_factory=list)
    # P22: 发动时状态条件标记（如互相连接状态/额外连接状态/属性条件）
    has_activation_state_condition: bool = False
    # P45新增·GAP-1修复: CHOOSE_ONE多选一子Effect的组ID
    choose_one_group_id: Optional[int] = None
    # P46新增·GAP-6修复: 可选替代激活费用
    optional_alt_cost: Optional[OptionalAlternativeActivationCost] = None
    # P46新增·GAP-3修复: 条件性CHOOSE_ONE升级
    conditional_choice_upgrade: Optional[ConditionalChoiceUpgrade] = None


@dataclass
class NamedCardDependencyProfile:
    """指名卡依赖档案（P56-ARCH-3）"""
    dependent_card: str = ""                # 当前被评估的卡C
    named_card: str = ""                    # 被依赖的指名卡名（如"融合"）
    dependency_severity: float = 0.0         # 依赖严重度 ∈ [0,1]（1=完全依赖，0=无依赖）
    p_in_D: float = 0.0                     # P(提名卡在D中) = min(1.0, count_in_D / 3)
    p_in_location_given_in_D: float = 0.0    # P(提名卡在所需位置 | 在D中)
    standalone_ICP: float = 0.0              # 独立价值（p=0时的极低保底值）
    conditional_ICP: float = 0.0             # 条件价值（给定D中指名卡密度时的期望价值）


@dataclass
class Card:
    """完整的卡片数据结构"""
    id: int
    name: str
    card_type: CardType
    monster_type: Optional[MonsterType] = None
    spell_type: Optional[SpellType] = None
    trap_type: Optional[TrapType] = None
    attribute: str = ""
    race: str = ""
    level: Optional[int] = None
    rank: Optional[int] = None
    link_rating: Optional[int] = None
    link_arrows: set[str] = field(default_factory=set)
    link_arrow_count: int = 0
    pendulum_scale: Optional[int] = None
    atk: Optional[int] = None
    def_: Optional[int] = None
    effect_text: str = ""
    pendulum_effect: str = ""
    effects: list[Effect] = field(default_factory=list)
    # P57-ARCH-1: 灵摆效果独立存储
    pendulum_effects: list[Effect] = field(default_factory=list)
    archetypes: set[str] = field(default_factory=set)
    named_references: set[str] = field(default_factory=set)
    field_references: set[str] = field(default_factory=set)
    is_tuner: bool = False
    is_gemini: bool = False
    is_spirit: bool = False
    inferred_spirit: bool = False
    is_flip: bool = False
    is_toon: bool = False
    is_union: bool = False
    is_trap_monster: bool = False
    ritual_spell_required: str = ""
    treated_as_name: str = ""
    # 被当作特定卡名使用时，该卡名所属的字段（从 strings.conf setcode 映射）
    treated_as_archetypes: set[str] = field(default_factory=set)
    cannot_be_special_summoned: bool = False
    cannot_be_normal_summoned: bool = False
    # P53-ARCH-7: "?" ATK/DEF状态解析
    stat_resolution_path: Optional[StatResolution] = None
    # §2.2: PASSIVE/AUTO_APPLY效果的前置出场方式条件（Card级别，继承给所有无显式声明的Effect）
    summon_origin_requirement: SummonOrigin = SummonOrigin.ANY
    # P49-FIX-4: 召唤频率限制（独立于效果频率）
    summon_frequency_restriction: FrequencyRestriction | None = None
    # §2.6: 卡名级发动次数限制——从「XX」在1回合只能发动1张提取的卡名
    frequency_restriction_source: str = ""
    # P28: 素材需求结构化数据（从超量/融合/链接/同调素材行提取，§4.1.2 供ISD计算）
    material_requirement: MaterialRequirement | None = None
    # P23: 指名关联参考图边列表
    reference_graph_edges: list = field(default_factory=list)
    # P29: 装备上限限制
    equipment_cap: dict[str, int] = field(default_factory=dict)
    # P50-ARCH-1: 字段级场上数量锁
    field_slot_limits: dict[str, int] = field(default_factory=dict)
    # P50-ARCH-1: 状态条件自毁
    conditional_self_destruct: ConditionalSelfDestruct | None = None
    # §2.4.1.7: IGNITION_FROM_HAND 不占通召权
    requires_normal_summon: bool = True
    # §2.5 spec对齐: 是否检测到共享OPT模式
    shared_opt_detected: bool = False
    # §2.5 spec对齐: ICP聚合模式（"" / "SHARED_OPT_MAX"）
    icp_aggregation_mode: str = ""
    # P54-FIX-5: 共享OPT各效果组max聚合ICP值（由_shared_opt_adjustment填充）
    effect_group_icp: dict[int, float] = field(default_factory=dict)
    # §5.9.3: 卡片的ICP值（由scoring pipeline填充，供calculate_loop_bonus使用）
    icp: float = 0.0
    # P45: 二重怪兽状态 / 同盟装备目标 / 陷阱怪兽数值
    gemini_state: GeminiState | None = None
    union_equipped_to: str | None = None
    trap_monster_atk: int | None = None
    trap_monster_def: int | None = None
    trap_monster_level: int | None = None
    # P51-ARCH-5: 跨效果约束列表（如ATTACK_BLOCKED/ACTIVATION_BLOCKED）
    cross_effect_constraints: list = field(default_factory=list)
    # P51-ARCH-5: 自设置链条bonus（由_self_enabling_chain_bonus计算缓存）
    self_enabling_chain_bonus: float = 0.0
    # P52-ARCH-4: 成本即价值标记（Card级别，区别于CostAtom级别的同名字段）
    cost_as_effect_flag: bool = False
    # P52-ARCH-4: TI匹配时cost权重（默认0.30，标记后→0.70）
    cost_ti_weight: float = 0.30
    # P52-ARCH-4: TI匹配时effect权重（默认0.70，标记后→0.30）
    effect_ti_weight: float = 0.70
    # P52-ARCH-4: 角色分类（标记后→R21_SACRIFICE_OUTLET）
    primary_role: Optional[RoleType] = None
    # P52-ARCH-4: EFF条件性cost折扣系数（默认1.0无折扣，标记后→0.50）
    eff_conditional_cost_discount: float = 1.0
    # P23-G6: 间接检索增益（§5.6.2 SEARCH_ACC增强）
    indirect_searchability: float = 0.0
    # P23-G6: COND扣分减轻（§5.6.2 COND修正）
    COND_penalty_relief: float = 0.0
    # §6.1 DB: 参数化保护标记（spec §3.2.1 H ParameterizedProtection）
    has_parameterized_protection: bool = False
    # §6.1 DB: 参数化保护列表（由parser填充，供DB的source_filter检查使用）
    parameterized_protections: list[ParameterizedProtection] = field(default_factory=list)
    # P28-ISSUE-4: 死后拉怪补偿威慑标记（§6.1 DB On-Destruction Compensation）
    # 当 C 有 ON_DESTROYED 触发 + SS_FROM_DECK/GY/BANISH 原子或 SEARCH 原子时标记为 True
    has_on_destruction_compensation: bool = False

    @property
    def def_value(self) -> Optional[int]:
        """返回守备力（链接怪兽无DEF）"""
        if self.monster_type == MonsterType.LINK:
            return None
        return self.def_


@dataclass
class LoopEdge:
    """P56-FIX-3: 闭环边的类型信息"""
    from_card: str
    to_card: str
    edge_type: str  # TI_MONSTER→MONSTER | TI_MONSTER→SPELL | TI_SPELL→MONSTER | TI_SPELL→SPELL
    weight: float = 1.0


@dataclass
class ClosedLoop:
    """
    闭合资源循环的定义（§5.9.1）。
    满足以下条件的3+张卡构成一个闭合环：
    1. 环长≥3张不同的卡
    2. 每步的TI匹配概率>0（A的产出事件可触发B的触发条件）
    3. 环路的"资源守恒性"≥0.5（产出≥消耗，环可持续运转）
    """
    cards: list[Card]
    edges: list[LoopEdge]
    loop_length: int
    total_loop_value: float
    resource_conservation: float
    loop_stability: float
    is_closed: bool


@dataclass
class LockOpportunityConstraint:
    """P54-FIX-1: 自肃导致的构筑机会成本约束"""
    constraint_type: str = 'LOCK_OPPORTUNITY_COST'
    lock_type: str = ''               # LOCK_SS_ONLY_ATTRIBUTE / LOCK_SS_ONLY_ARCHETYPE / ...
    lock_attribute: str = ''          # 被锁定的属性/字段等（如"暗"）
    excluded_staple_count: int = 0    # 被排斥的泛用卡数量
    opportunity_cost: float = 0.0     # 机会成本值（ICP单位）
    archetype_purity_discount: float = 1.0  # 纯字段折扣

    def get_constraint_cost(self) -> float:
        """
        自肃机会成本在deckbuilding_constraints中的代价。
        此代价参与EFF分母计算（§7），反映"带这张卡→限制卡组构筑→性价比降低"
        """
        return self.opportunity_cost * 2.0

    def get_feasibility_penalty(self) -> float:
        """
        若机会成本极高（排斥了大量泛用卡）→deckbuilding_feasibility降低
        """
        if self.opportunity_cost > 2.5:
            return 0.3
        elif self.opportunity_cost > 1.5:
            return 0.5
        elif self.opportunity_cost > 0.5:
            return 0.7
        else:
            return 0.9
