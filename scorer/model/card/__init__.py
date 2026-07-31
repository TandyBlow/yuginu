"""card — 拆分包, 公开面保持不变。"""


from ._enums_base import CardType, MonsterType, SpellType, TrapType, FrequencyRestriction, TimingWord, TargetType, SummonOrigin, TargetOwner

from ._enums_trigger import TriggerCondition

from ._enums_field import TriggerSubject, ActivationSource, EffectSourceZone, LinkState, GeminiState, SummonOriginScope, DeckbuildingFeasibility, RelationalConstraintType, ReturnPosition, TriggerRelation, RestrictionDuration, BattlePosition, Rider, MaterialConditionType, ThresholdSource, MetaEffectType, LockTiming

from ._enums_atom import AtomType

from ._enums_cost import CostType, DISCARD_SUBTYPE_COST_TYPES

from ._enums_scope import ScopeConditionType, AmplificationConditionType, CausalRole, RoleType

from ._helpers import MaterialCondition, infer_spirit_from_effect_text, _normalize_scope_key, _compute_material_specificity

from ._dataclass_scopes import RelationalConstraint, ScopeCondition, ScopeGroup, FieldStatComparison, TriggerConstraint

from ._dataclass_triggers import TriggerOption, AlternativeTrigger, CompoundTrigger

from ._dataclass_atoms import AtomEffect, ParameterizedProtection, CostEvent, ThresholdConvergeInfo

from ._dataclass_costs import CostAtom, Lock, StapleCard, LockOpportunityConstraint

from ._dataclass_effects import ConditionalEffectGrant, OptionalAlternativeActivationCost, ConditionalChoiceUpgrade, AmplificationCondition, ConditionalEffectAmplification, ConditionalAtomGroup, ConditionalSelfDestruct, StatResolution, Effect

from ._dataclass_material import SummonMaterialCondition, MaterialRequirement

from ._dataclass_card import NamedCardDependencyProfile, Card, LoopEdge, ClosedLoop

