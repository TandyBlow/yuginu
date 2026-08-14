"""_dataclass_meta — EffectMeta：原子平铺后承载原 Effect 级字段（去 atoms 与解析期私有槽）。

2026-08-14 去 Effect 包装：效果组元数据与原子行对齐（card.effect_meta[row] 每项对应一组原子），
trigger_condition/trigger_decl 从 TRIGGER_* 原子去归一化（与 _trigger_access 读法一致）。
"""

from dataclasses import dataclass, field
from typing import Optional

from ._enums_base import TimingWord, TargetType, SummonOrigin, FrequencyRestriction
from ._enums_trigger import TriggerCondition
from ._enums_field import ActivationSource, TriggerSubject
from ._dataclass_effects import (
    ConditionalEffectGrant, OptionalAlternativeActivationCost, ConditionalChoiceUpgrade,
    ConditionalEffectAmplification, ConditionalAtomGroup,
)
from ._dataclass_costs import CostAtom, Lock
from ._dataclass_atoms import AtomEffect
from ._dataclass_material import SummonMaterialCondition
from ._dataclass_triggers import TriggerDecl, TriggerConstraint, CompoundTrigger, AlternativeTrigger


@dataclass
class EffectMeta:
    """效果组元数据：原子平铺后承载原 Effect 级字段（打分端消费）。

    由 parser 在 fold 点从 Effect 提取（_effect_to_meta），与 ceffects 行对齐：
    card.effect_meta[ROW_MAIN][k] 对应第 k 个效果组（effect_id=k+1）的原 Effect 级信息。
    """
    id: int = -1
    condition_text: str = ""
    cost_text: str = ""
    effect_text: str = ""
    optional_effect_text: str = ""
    is_mandatory: bool = False
    is_quick_effect: bool = False
    spell_speed: int = 1
    timing_word: TimingWord = TimingWord.IF
    targets_how: TargetType = TargetType.NOT_APPLICABLE
    is_one_time_use: bool = False
    triggered_passive: bool = False
    self_lock: list[Lock] = field(default_factory=list)
    summon_origin_requirement: SummonOrigin = SummonOrigin.ANY
    summon_material_condition: Optional['SummonMaterialCondition'] = None
    costs: list[CostAtom] = field(default_factory=list)
    # 解析期原子列表（parser 用 EffectMeta 作中间态时填充；fold 平铺到 ceffects 行并从 meta 清空）
    atoms: list[AtomEffect] = field(default_factory=list)
    activation_source: ActivationSource | None = None
    conditional_amplification: Optional[ConditionalEffectAmplification] = None
    conditional_enhancement: Optional[ConditionalEffectAmplification] = None
    amplification_original_text: str = ""
    aggregation_mode: str = ""  # ""=默认求和, "MAX_IN_GROUP"=组内取max（打分期可变）
    passive_zone: str = ""      # "FIELD" / "MONSTER_ZONE" / "SPELL_TRAP_ZONE"
    is_negation_immune: bool = False
    conditional_effect_grant: Optional[ConditionalEffectGrant] = None
    no_sequential_discount: bool = False
    restriction_duration: str = "PERMANENT"
    isd_modifier: str = ""      # "" / "can_activate_from_hand"
    conditional_groups: list[ConditionalAtomGroup] = field(default_factory=list)
    has_activation_state_condition: bool = False
    optional_alt_cost: Optional[OptionalAlternativeActivationCost] = None
    conditional_choice_upgrade: Optional[ConditionalChoiceUpgrade] = None
    # 触发家族（从 TRIGGER_* 原子去归一化；消费方经 _trigger_access 读 meta）
    trigger_condition: Optional[TriggerCondition] = None
    trigger_decl: Optional[TriggerDecl] = None
    # ── 解析期临时槽（仅 parser 用，fold 后同步为 TRIGGER/FREQUENCY_RESTRICTION 原子并清空）──
    _trigger_condition: Optional[TriggerCondition] = field(default=None, init=False, repr=False)
    _compound_trigger: Optional[CompoundTrigger] = field(default=None, init=False, repr=False)
    _alternative_trigger: Optional[AlternativeTrigger] = field(default=None, init=False, repr=False)
    _alt_largest_window_enum: Optional[TriggerCondition] = field(default=None, init=False, repr=False)
    _trigger_constraint: Optional[TriggerConstraint] = field(default=None, init=False, repr=False)
    _trigger_subject: Optional[TriggerSubject] = field(default=None, init=False, repr=False)
    _on_targeted_sub_type: str = field(default="", init=False, repr=False)
    _freq_decl: Optional[FrequencyRestriction] = field(default=None, init=False, repr=False)
    _shared_opt_group_id: Optional[int] = field(default=None, init=False, repr=False)
