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
    ON_SENT_TO_GY = auto()
    ON_LEAVE_FIELD = auto()
    ON_BANISHED = auto()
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
    ANY = auto()


@dataclass
class ScopeCondition:
    """作用域条件"""
    scope_type: str  # SELF_ONLY, EXACT_NAME, ARCHETYPE, RACE, ATTRIBUTE, etc.
    value: str = ""
    self_excluded: bool = False


@dataclass
class TriggerConstraint:
    """触发条件附加约束"""
    constraint_type: str
    scope: Optional[ScopeCondition] = None
    relation: str = "AND"
    trigger_source_self_excluded: bool = False
    min_value: int = 0
    max_value: Optional[int] = None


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
    target_owner: str = ""  # OWN / OPPONENT / ANY
    battle_position: str = ""
    duration: str = ""
    # P47-SYSFIX-GAP1: 保护目标的区分——SELF(自身保护) vs SCOPE_OTHERS(授予他人) vs SCOPE_ALL(全体含自身)
    protection_target: str = "SELF"  # SELF / SCOPE_OTHERS / SCOPE_ALL
    # P47-SYSFIX-GAP2: 授予型保护上的受益者粒度频率(per-beneficiary per-turn)
    per_beneficiary_frequency: int = -1  # -1=无此约束, 1=每个受益者每回合1次, 2=每回合2次...
    # P47-SYSFIX-GAP8: 响应型去除标记——在对方发动效果时响应性去除
    is_responsive_removal: bool = False


@dataclass
class CostAtom:
    """费用原子"""
    type: str
    quantity: int = 1
    scope: Optional[ScopeCondition] = None


@dataclass
class Lock:
    """封锁/自肃"""
    lock_type: str
    duration: str = "THIS_TURN"  # PERMANENT, THIS_TURN, WHILE_ON_FIELD
    scope: str = "OPPONENT_ONLY"  # BOTH_PLAYERS, OPPONENT_ONLY
    activation_window: str = ""  # 条件性LOCK窗口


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
    
    @property
    def def_value(self) -> Optional[int]:
        """返回守备力（链接怪兽无DEF）"""
        if self.monster_type == MonsterType.LINK:
            return None
        return self.def_
