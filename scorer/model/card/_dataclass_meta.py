"""_dataclass_meta — EffectMeta：parser 内部效果组中间态。

2026-08-15 完整语义模型：EffectMeta 仅作 parser 解析中间态（_segment_group/finalize 阶段），
打分端经 build_metadata_atoms 折叠为语义原子（is_meta=True），不再经 EFFECT_HEAD 原子承载。
trigger_condition/trigger_decl 由 TRIGGER_* 原子承载（_trigger_access 读法一致）。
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
    """效果组元数据：parser 内部中间态（打分端不直接消费）。

    由 parser 分段/折叠点构造，经 build_metadata_atoms 折叠为语义原子后不再保留。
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
    # 解析期原子列表（parser 内部中间态用；打分端原子是行内平铺兄弟）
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
    isd_modifier: str = ""      # "" / "can_activate_from_hand"
    conditional_groups: list[ConditionalAtomGroup] = field(default_factory=list)
    # 阶段0语义盘点: 发动状态条件类别（MUTUAL_LINKED/EXTRA_LINKED/ATTRIBUTE_ON_FIELD[:属性]/UNCLASSIFIED），
    # 打分端 estimate_P_state 按类别查表（替代旧 bool+原文文本读）；空=无条件。
    activation_state_class: str = ""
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
    # 2026-08-16 阶段B: 触发三元组私有槽（_effect_enhance 填，finalize 折叠进 TriggerDecl payload）
    _response_target_types: list[str] = field(default_factory=list, init=False, repr=False)
    _content_filters: list[dict] = field(default_factory=list, init=False, repr=False)
    _player_side: str = field(default="ANY", init=False, repr=False)
    _condition_exclusions: list[str] = field(default_factory=list, init=False, repr=False)
    # 2026-08-16 阶段B+: 条件轴值（_effect_enhance 填，fold 进 TriggerDecl；打分链读原子）
    _event_value: float = field(default=1.0, init=False, repr=False)
    _constraint_value: float = field(default=1.0, init=False, repr=False)
    _player_value: float = field(default=1.0, init=False, repr=False)
    # 2026-08-15 Step A: 文本启发式 TriggerDecl 字段的解析期私有槽（finalize 折叠进 payload）
    _on_destroyed_combine_effect_battle: bool = field(default=False, init=False, repr=False)
    _float_leave_key: str = field(default="", init=False, repr=False)
    _main_phase_scope: str = field(default="", init=False, repr=False)
    _chain_link_above: int = field(default=0, init=False, repr=False)
    _freq_decl: Optional[FrequencyRestriction] = field(default=None, init=False, repr=False)
    _shared_opt_group_id: Optional[int] = field(default=None, init=False, repr=False)
