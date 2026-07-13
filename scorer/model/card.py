"""
model/card.py — Card 及相关数据类
"""

from dataclasses import dataclass, field
from typing import Optional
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
    ON_DESTROYED_BY_OPPONENT_EFFECT = auto()
    ON_DESTROYED_BY_OPPONENT_BATTLE = auto()
    ON_DESTROYED_BY_OWN = auto()
    ON_SENT_TO_GY_BY_OPPONENT = auto()
    ON_SENT_TO_GY_BY_OWN = auto()
    ON_BANISHED_BY_OPPONENT = auto()
    ON_LEFT_FIELD_BY_OPPONENT = auto()
    ON_SENT_TO_GY = auto()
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
    SUMMON_RULE = auto()
    USE_RESTRICTION = auto()
    USE_FACILITATION = auto()
    NAME_TREATED_AS_ARCHETYPE = auto()
    NAME_TREATED_AS_SPECIFIC_CARD = auto()
    SELF_SPECIAL_SUMMONS_EXACT_NAME = auto()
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
    # P54-FIX-7: PASSIVE赋予他者属性
    PASSIVE_META_GRANT = auto()
    UNKNOWN = auto()


class FrequencyRestriction(Enum):
    NO_RESTRICTION = auto()
    ONE_TIME_USE = auto()
    HARD_OPT_CARDNAME = auto()
    HARD_OPT_CARDNAME_VARIANT_LAUNCH = auto()
    HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF = auto()
    HARD_OPT_PER_EFFECT = auto()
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


class LinkState(Enum):
    """P55-ARCH-1: LINK_STATE卡片状态条件"""
    LINKED = auto()           # 连接状态
    MUTUAL_LINKED = auto()    # 互相连接状态
    EXTRA_LINKED = auto()     # 额外连接状态
    NOT_LINKED = auto()       # 非连接状态


class SummonOriginScope(Enum):
    """P56-ARCH-1: SUMMON_ORIGIN素材约束"""
    FROM_EXTRA_DECK = auto()
    FROM_HAND = auto()
    FROM_GY = auto()
    FROM_BANISH = auto()
    FROM_MAIN_DECK = auto()
    RITUAL_SUMMONED = auto()


class ReturnPosition(Enum):
    """P56-FIX-2: RETURN_TO_DECK位置子类型"""
    TOP = auto()     # 回卡组最上面 → ×0.75
    BOTTOM = auto()  # 回卡组最下面 → ×0.45
    RANDOM = auto()  # 随机洗回 → ×0.60


class MetaEffectType(Enum):
    """P54-ARCH-1/P57-FIX-3: 元效果类型"""
    META_SPELL_SPEED_UPGRADE = auto()    # 升级友方效果spell_speed
    META_ACTIVATION_TIMING_EXPAND = auto()  # 扩展时间窗口
    META_PROTECTION_GRANT = auto()       # 赋予抗性/免疫
    META_ATK_DEF_AURA = auto()           # 光环ATK/DEF
    META_COUNTER_PROTECTION = auto()     # P57-FIX-3: 通过反制主动保护队友


@dataclass
class ScopeCondition:
    """作用域条件"""
    scope_type: str  # SELF_ONLY, EXACT_NAME, ARCHETYPE, RACE, ATTRIBUTE, etc.
    value: str = ""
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
    """双事件OR触发 (P47)"""
    triggers: list[dict] = field(default_factory=list)
    relation: str = "OR"


@dataclass
class CompoundTrigger:
    """复合触发"""
    primary_trigger: str = ""
    secondary_constraint: str = ""
    temporal_relation: str = "SAME_TURN"


@dataclass
class AtomEffect:
    """原子效果"""
    type: str  # 如 DRAW, SEARCH, DESTROY, SS_FROM_DECK 等
    sub_type: str = ""
    base_value: float = 0.0
    quantity: int = 1
    source_locations: set[str] = field(default_factory=set)
    scopes_groups: list[list[ScopeCondition]] = field(default_factory=list)
    rider: str = ""  # 如 IGNORE_SUMMON_COND
    is_self_search: bool = False
    target_owner: str = ""  # OWN / OPPONENT / ANY / BOTH
    battle_position: str = ""
    duration: str = ""
    # P47-SYSFIX-GAP1: 保护目标的区分——SELF(自身保护) vs SCOPE_OTHERS(授予他人) vs SCOPE_ALL(全体含自身)
    protection_target: str = "SELF"  # SELF / SCOPE_OTHERS / SCOPE_ALL
    # P47-SYSFIX-GAP2: 授予型保护上的受益者粒度频率(per-beneficiary per-turn)
    per_beneficiary_frequency: int = -1  # -1=无此约束, 1=每个受益者每回合1次, 2=每回合2次...
    # P47-SYSFIX-GAP8: 响应型去除标记——在对方发动效果时响应性去除
    is_responsive_removal: bool = False
    # P45-GAP-NEGLOC: NEGATE source_location区分
    negate_source: str = ""  # 如 "HAND" / "FIELD" / "GY"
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
    restriction: str | None = None  # 额外限制描述
    source_locations_and: bool = False  # source_locations间是AND关系


@dataclass
class CostEvent:
    """P52-ARCH-2: 成本事件——cost动作产生的可触发事件"""
    event_type: str  # 如 "SEND_TO_GY" / "DESTROY" / "TRIBUTE" / "BANISH"
    target_scope: list[ScopeCondition] = field(default_factory=list)
    target_card_type: str = ""  # 被cost的卡的类型


@dataclass
class ThresholdConvergeInfo:
    """P53-ARCH-6: 阈值收敛成本信息"""
    threshold_type: str = ""     # ATK_DEF_SUM / LEVEL_SUM / DEF_SUM / ATK_SUM
    threshold_value: int = 0
    stat_function: str = ""      # ATK+DEF的函数描述
    stat_pool_info: str = ""     # 统计池描述
    N_expected: int = 1          # 期望解放数量


@dataclass
class CostAtom:
    """费用原子"""
    type: str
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
    # P56-FIX-1: availability二维分层
    deckbuilding_availability: float = 0.67  # ∈{0.0, 0.33, 0.67, 1.0}
    gameplay_availability: float = 1.0       # 游戏中动态可得性
    # P53-ARCH-6: 阈值收敛
    threshold_converge: Optional[ThresholdConvergeInfo] = None


@dataclass
class Lock:
    """封锁/自肃"""
    lock_type: str
    duration: str = "THIS_TURN"  # PERMANENT, THIS_TURN, WHILE_ON_FIELD
    scope: str = "OPPONENT_ONLY"  # BOTH_PLAYERS, OPPONENT_ONLY
    activation_window: str = ""  # 条件性LOCK窗口


@dataclass
class ConditionalEffectGrant:
    """P35: 条件性效果获得——素材条件满足时解锁"""
    material_condition: str = ""
    granted_effects: list = field(default_factory=list)
    P_material_satisfied: float = 0.30


@dataclass
class SummonMaterialCondition:
    """召唤素材条件限制"""
    material_filter_type: str = ""  # ALL_RITUAL_MONSTERS / ALL_ARCHETYPE etc.
    filter_value: str = ""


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
class ConditionalEffectAmplification:
    """P55-ARCH-2: 条件性效果增强子结构"""
    base_atoms: list[AtomEffect] = field(default_factory=list)
    amplification_condition: str = ""
    amplification_condition_type: str = ""
    amplified_atoms: list[AtomEffect] = field(default_factory=list)
    P_amplification_condition_met: float = 0.5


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
    # P55-ARCH-2: 条件性增强的原始condition文本（用于后续原子重新解析）
    amplification_original_text: str = ""
    # P54-FIX-5: 共享OPT标记
    shared_opt_group: Optional[int] = None  # 共享OPT的编号组
    # P54-FIX-7: PASSIVE_META_GRANT检测
    passive_zone: str = ""  # "FIELD" / "MONSTER_ZONE" / "SPELL_TRAP_ZONE"
    # P57-ARCH-1: 灵摆频率独立（仅灵摆效果使用）
    pendulum_frequency: FrequencyRestriction | None = None
    # P54-FIX-7: 效果不会被无效化
    is_negation_immune: bool = False
    # P35: 条件性效果获得
    conditional_effect_grant: ConditionalEffectGrant | None = None
    # P22: "再"语义消歧——素材条件/发动时状态条件附加时不触发时序依赖折扣
    no_sequential_discount: bool = False
    # §2.6规则5a: "那之后，可以"——后段可选效果文本
    optional_effect_text: str = ""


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
    cannot_be_special_summoned: bool = False
    cannot_be_normal_summoned: bool = False
    # P53-ARCH-7: "?" ATK/DEF状态解析
    stat_resolution_path: Optional[StatResolution] = None
    # §2.2: PASSIVE/AUTO_APPLY效果的前置出场方式条件（Card级别，继承给所有无显式声明的Effect）
    summon_origin_requirement: SummonOrigin = SummonOrigin.ANY
    # P49-FIX-4: 召唤频率限制（独立于效果频率）
    summon_frequency_restriction: FrequencyRestriction | None = None
    # P23: 指名关联参考图边列表
    reference_graph_edges: list = field(default_factory=list)
    # P29: 装备上限限制
    equipment_cap: dict[str, int] = field(default_factory=dict)
    # P50-ARCH-1: 字段级场上数量锁
    field_slot_limits: dict[str, int] = field(default_factory=dict)
    # P50-ARCH-1: 状态条件自毁
    conditional_self_destruct: ConditionalSelfDestruct | None = None
    # P45: 二重怪兽状态 / 同盟装备目标 / 陷阱怪兽数值
    gemini_state: str | None = None  # "NORMAL_STATE" / "EFFECT_STATE"
    union_equipped_to: str | None = None
    trap_monster_atk: int | None = None
    trap_monster_def: int | None = None
    trap_monster_level: int | None = None
    
    @property
    def def_value(self) -> Optional[int]:
        """返回守备力（链接怪兽无DEF）"""
        if self.monster_type == MonsterType.LINK:
            return None
        return self.def_
