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
    # 2026-08-15 阶段0盘点：发动状态条件类型（LINKED/MUTUAL_LINKED/属性在场类），estimate_P_state 改按此枚举分发
    state_condition: str = ""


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
