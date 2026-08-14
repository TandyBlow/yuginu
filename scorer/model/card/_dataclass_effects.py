"""_dataclass_effects — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
from ._enums_base import TimingWord, TargetType, FrequencyRestriction, SummonOrigin
from ._enums_trigger import TriggerCondition
from ._enums_field import TriggerSubject, ActivationSource, EffectSourceZone, ThresholdSource
from ._enums_scope import AmplificationConditionType
from ._helpers import MaterialCondition
from ._dataclass_scopes import TriggerConstraint
from ._dataclass_triggers import CompoundTrigger, AlternativeTrigger
from ._dataclass_atoms import AtomEffect
from ._dataclass_costs import CostAtom, Lock
from ._dataclass_material import SummonMaterialCondition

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
class ConditionalSelfDestruct:
    """P50-ARCH-1: 状态条件自毁"""
    condition_desc: str = ""
    required_state_type: str = ""  # FIELD_SPELL_ABSENT / FIELD_SPECIFIC_CARD_ABSENT / LP_BELOW
    is_rule_destroy: bool = True
    is_self_triggered: bool = True
    can_be_prevented_by_player: bool = True


@dataclass
class UseRestriction:
    """P28/P54: USE_RESTRICTION 使用方式限制声明（卡级声明原子 payload）。

    2026-08-13 迁移：USE_RESTRICTION 从 row1 Effect 迁为 ceffects[0] 声明原子，
    payload 携带限制原文（供 acc/_use_restriction.py 禁止型/条件约束型分类 +
    forbidden_methods 关键词计数、syn/_to.py 素材路径判定）与时效维度。
    """
    text: str = ""                    # 限制原文（完整声明句）
    duration: str = "PERMANENT"       # RestrictionDuration 名（PERMANENT/THIS_TURN/WHILE_ON_FIELD/WHILE_ON_FIELD_THIS_TURN）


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
    # 触发家族解析期私有槽（2026-08-11：公共字段迁移为 TRIGGER_<NAME> 原子，消费方经
    # model/card/_trigger_access.py 读原子；这些槽只供 parser 解析期使用，末端同步进原子 payload）
    _trigger_condition: Optional[TriggerCondition] = field(default=TriggerCondition.UNKNOWN, init=False, repr=False)
    _compound_trigger: Optional[CompoundTrigger] = field(default=None, init=False, repr=False)
    _alternative_trigger: Optional[AlternativeTrigger] = field(default=None, init=False, repr=False)
    # §2.3 行755: 当alternative_trigger非空，此槽取总窗口最大的子选项的枚举（向后兼容fallback）
    # _trigger_condition本身保持 ON_ANY（alt-trigger sentinel，多个消费方依赖）
    _alt_largest_window_enum: Optional[TriggerCondition] = field(default=None, init=False, repr=False)
    _trigger_constraint: Optional[TriggerConstraint] = field(default=None, init=False, repr=False)
    timing_word: TimingWord = TimingWord.IF
    targets_how: TargetType = TargetType.NOT_APPLICABLE
    # 频率声明临时槽（解析期中间量，末端同步为 FREQUENCY_RESTRICTION 原子；None=NO_RESTRICTION）
    _freq_decl: Optional[FrequencyRestriction] = field(default=None, init=False, repr=False)
    is_one_time_use: bool = False
    triggered_passive: bool = False
    self_lock: list[Lock] = field(default_factory=list)
    summon_origin_requirement: SummonOrigin = SummonOrigin.ANY
    # §4.1.2/P53: 召唤素材条件（SummonMaterialCondition），如"只使用仪式怪兽作仪式召唤的这张卡"
    summon_material_condition: Optional['SummonMaterialCondition'] = None
    atoms: list[AtomEffect] = field(default_factory=list)
    costs: list[CostAtom] = field(default_factory=list)
    # P56-ARCH-2/FIX-7: 触发效果主语类型（解析期私有槽）
    _trigger_subject: Optional[TriggerSubject] = field(default=None, init=False, repr=False)
    # P57-ARCH-1/P49-FIX-1: 效果发动源位置（真实区域；未提取时 None，如声明类 Effect）
    activation_source: ActivationSource | None = None
    # P55-ARCH-2: 条件性效果增强
    conditional_amplification: Optional[ConditionalEffectAmplification] = None
    # §2.6 规则6: ConditionalEnhancement——"再"前缀素材条件增强
    conditional_enhancement: Optional[ConditionalEffectAmplification] = None
    # P55-ARCH-2: 条件性增强的原始condition文本（用于后续原子重新解析）
    amplification_original_text: str = ""
    # 互斥组id临时槽（解析期中间量，同步为原子 shared_effect_ids）
    # 统一承载两种检测模式：CHOOSE_ONE(负key，_choose_one) 与 SHARED_OPT(正key，_apply_selective_hard_opt)
    _shared_opt_group_id: Optional[int] = field(default=None, init=False, repr=False)
    # §2.5 spec对齐: 聚合模式（SUM / MAX_IN_GROUP）
    aggregation_mode: str = ""  # ""=默认求和, "MAX_IN_GROUP"=组内取max
    # P54-FIX-7: PASSIVE_META_GRANT检测
    # §2.4.0.2: ON_TARGETED 子类型（ATTACK_TARGET / EFFECT_TARGET / BOTH；解析期私有槽）
    _on_targeted_sub_type: str = field(default="", init=False, repr=False)
    passive_zone: str = ""  # "FIELD" / "MONSTER_ZONE" / "SPELL_TRAP_ZONE"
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
    # P46新增·GAP-6修复: 可选替代激活费用
    optional_alt_cost: Optional[OptionalAlternativeActivationCost] = None
    # P46新增·GAP-3修复: 条件性CHOOSE_ONE升级
    conditional_choice_upgrade: Optional[ConditionalChoiceUpgrade] = None
