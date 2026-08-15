"""card — 拆分包, 公开面保持不变。"""


from ._enums_base import  FrequencyRestriction, TimingWord, TargetType, SummonOrigin, TargetOwner

from ._enums_trigger import TriggerCondition

from ._enums_field import TriggerSubject, ActivationSource, EffectSourceZone, LinkState, GeminiState, SummonOriginScope, DeckbuildingFeasibility, RelationalConstraintType, ReturnPosition, TriggerRelation, RestrictionDuration, BattlePosition, Rider, MaterialConditionType, ThresholdSource, MetaEffectType, LockTiming

from ._enums_atom import AtomType

from ._enums_cost import CostType, DISCARD_SUBTYPE_COST_TYPES

from ._enums_scope import ScopeConditionType, AmplificationConditionType, CausalRole, RoleType

from ._helpers import MaterialCondition, _normalize_scope_key, _compute_material_specificity

from ._dataclass_scopes import RelationalConstraint, ScopeCondition, ScopeGroup, FieldStatComparison, TriggerConstraint

from ._dataclass_triggers import TriggerOption, AlternativeTrigger, CompoundTrigger, TriggerDecl

from ._dataclass_atoms import AtomEffect, ParameterizedProtection, CostEvent, ThresholdConvergeInfo

from ._dataclass_costs import CostAtom, Lock, StapleCard, LockOpportunityConstraint

from ._dataclass_effects import ConditionalEffectGrant, OptionalAlternativeActivationCost, ConditionalChoiceUpgrade, AmplificationCondition, ConditionalEffectAmplification, ConditionalAtomGroup, ConditionalSelfDestruct, UseRestriction

from ._dataclass_material import SummonMaterialCondition, MaterialRequirement

from ._dataclass_meta import EffectMeta

from ._dataclass_card import NamedCardDependencyProfile, Card, LoopEdge, ClosedLoop, ROW_DECLARATION, ROW_MAIN, ROW_PENDULUM

from ._declaration_access import declaration_atoms_by_type, has_declaration, declaration_names, declaration_first_name, declaration_pairs, declaration_payload, material_requirement

from ._trigger_access import get_trigger_atom, get_trigger_condition, get_trigger_decl, has_trigger

from ._effect_access import iter_effect_groups, iter_effect_groups_full, find_atom, meta_value, effect_heads, all_atoms, meta_rows

