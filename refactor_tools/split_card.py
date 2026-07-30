"""split_card.py — 把 model/card.py 切成 card/ 包。

card.py 是纯数据定义文件(67个顶层块: 枚举 + 数据类)，无巨型函数。
手术(阶段1)已把 MaterialRequirement.material_specificity 属性体抽出为
_compute_material_specificity() 独立函数(原238行→81行)。
本脚本做阶段2: write_package 切顶层块到 13 子模块(均<200)。

子模块:
  _enums_base.py       — CardType, MonsterType, SpellType, TrapType,
                          FrequencyRestriction, TimingWord, TargetType,
                          SummonOrigin, TargetOwner
  _enums_trigger.py    — TriggerCondition (114行, 单枚举例外)
  _enums_field.py      — TriggerSubject, ActivationSource, EffectSourceZone,
                          LinkState, GeminiState, SummonOriginScope,
                          DeckbuildingFeasibility, RelationalConstraintType,
                          ReturnPosition, TriggerRelation, RestrictionDuration,
                          BattlePosition, Rider, MaterialConditionType,
                          ThresholdSource, MetaEffectType, LockTiming
  _enums_atom.py       — AtomType (207行, 单枚举例外)
  _enums_cost.py       — CostType
  _enums_scope.py      — ScopeConditionType, AmplificationConditionType,
                          CausalRole, RoleType
  _helpers.py          — MaterialCondition, infer_spirit_from_effect_text,
                          _normalize_scope_key, _compute_material_specificity
  _dataclass_scopes.py — RelationalConstraint, ScopeCondition, ScopeGroup,
                          FieldStatComparison, TriggerConstraint
  _dataclass_triggers.py — TriggerOption, AlternativeTrigger, CompoundTrigger
  _dataclass_atoms.py  — AtomEffect, ParameterizedProtection, CostEvent,
                          ThresholdConvergeInfo
  _dataclass_costs.py  — CostAtom, Lock, StapleCard, LockOpportunityConstraint
  _dataclass_effects.py — ConditionalEffectGrant, OptionalAlternativeActivationCost,
                          ConditionalChoiceUpgrade, AmplificationCondition,
                          ConditionalEffectAmplification, ConditionalAtomGroup,
                          ConditionalSelfDestruct, StatResolution, Effect
  _dataclass_material.py — SummonMaterialCondition, MaterialRequirement
  _dataclass_card.py   — NamedCardDependencyProfile, Card, LoopEdge, ClosedLoop

公开面零变更: from model.card import Card 继续生效。
等价性由 refactor_equiv.py check 兜底。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _slicer import write_package

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'model', 'card.py')
PKG = os.path.join(ROOT, 'scorer', 'model', 'card')

# 所有顶层块的名称(按 parse_blocks 顺序)
ALL_BLOCKS = [
    'CardType', 'MonsterType', 'SpellType', 'TrapType',
    'TriggerCondition', 'FrequencyRestriction', 'TimingWord', 'TargetType',
    'SummonOrigin', 'TargetOwner', 'TriggerSubject', 'ActivationSource',
    'EffectSourceZone', 'LinkState', 'GeminiState', 'SummonOriginScope',
    'DeckbuildingFeasibility', 'RelationalConstraintType', 'RelationalConstraint',
    'ReturnPosition', 'TriggerRelation', 'RestrictionDuration', 'BattlePosition',
    'Rider', 'MaterialConditionType', 'ThresholdSource', 'MetaEffectType',
    'MaterialCondition', 'infer_spirit_from_effect_text', 'AtomType', 'CostType',
    'ScopeConditionType', 'AmplificationConditionType', 'CausalRole', 'RoleType',
    '_normalize_scope_key', 'ScopeGroup', 'ScopeCondition', 'FieldStatComparison',
    'TriggerConstraint', 'AlternativeTrigger', 'TriggerOption', 'CompoundTrigger',
    'ParameterizedProtection', 'AtomEffect', 'CostEvent', 'ThresholdConvergeInfo',
    'CostAtom', 'LockTiming', 'StapleCard', 'Lock',
    'ConditionalEffectGrant', 'OptionalAlternativeActivationCost',
    'ConditionalChoiceUpgrade', 'SummonMaterialCondition',
    '_compute_material_specificity', 'MaterialRequirement',
    'ConditionalSelfDestruct', 'StatResolution', 'AmplificationCondition',
    'ConditionalEffectAmplification', 'ConditionalAtomGroup', 'Effect',
    'NamedCardDependencyProfile', 'Card', 'LoopEdge', 'ClosedLoop',
    'LockOpportunityConstraint',
]

# ---- 子模块成员分配 ----
SUB_ENUMS_BASE = [
    'CardType', 'MonsterType', 'SpellType', 'TrapType',
    'FrequencyRestriction', 'TimingWord', 'TargetType',
    'SummonOrigin', 'TargetOwner',
]
SUB_ENUMS_TRIGGER = ['TriggerCondition']
SUB_ENUMS_FIELD = [
    'TriggerSubject', 'ActivationSource', 'EffectSourceZone', 'LinkState',
    'GeminiState', 'SummonOriginScope', 'DeckbuildingFeasibility',
    'RelationalConstraintType', 'ReturnPosition', 'TriggerRelation',
    'RestrictionDuration', 'BattlePosition', 'Rider', 'MaterialConditionType',
    'ThresholdSource', 'MetaEffectType', 'LockTiming',
]
SUB_ENUMS_ATOM = ['AtomType']
SUB_ENUMS_COST = ['CostType']
SUB_ENUMS_SCOPE = [
    'ScopeConditionType', 'AmplificationConditionType', 'CausalRole', 'RoleType',
]
SUB_HELPERS = [
    'MaterialCondition', 'infer_spirit_from_effect_text',
    '_normalize_scope_key', '_compute_material_specificity',
]
SUB_DC_SCOPES = [
    'RelationalConstraint', 'ScopeCondition', 'ScopeGroup',
    'FieldStatComparison', 'TriggerConstraint',
]
SUB_DC_TRIGGERS = ['TriggerOption', 'AlternativeTrigger', 'CompoundTrigger']
SUB_DC_ATOMS = [
    'AtomEffect', 'ParameterizedProtection', 'CostEvent', 'ThresholdConvergeInfo',
]
SUB_DC_COSTS = ['CostAtom', 'Lock', 'StapleCard', 'LockOpportunityConstraint']
SUB_DC_EFFECTS = [
    'ConditionalEffectGrant', 'OptionalAlternativeActivationCost',
    'ConditionalChoiceUpgrade', 'AmplificationCondition',
    'ConditionalEffectAmplification', 'ConditionalAtomGroup',
    'ConditionalSelfDestruct', 'StatResolution', 'Effect',
]
SUB_DC_MATERIAL = ['SummonMaterialCondition', 'MaterialRequirement']
SUB_DC_CARD = [
    'NamedCardDependencyProfile', 'Card', 'LoopEdge', 'ClosedLoop',
]

# ---- 各子模块 sibling imports ----
# 枚举子模块无需跨模块引用
SIB_ENUMS_BASE = []
SIB_ENUMS_TRIGGER = []
SIB_ENUMS_FIELD = []
SIB_ENUMS_ATOM = []
SIB_ENUMS_COST = []
SIB_ENUMS_SCOPE = []

# _helpers: 引用 RelationalConstraintType(_enums_field), MaterialConditionType(_enums_field),
#           ScopeConditionType(_enums_scope), re
SIB_HELPERS = [
    'import re',
    'from ._enums_field import RelationalConstraintType, MaterialConditionType',
    'from ._enums_scope import ScopeConditionType',
]

# _dataclass_scopes: 引用 RelationalConstraintType(_enums_field)
SIB_DC_SCOPES = [
    'from ._enums_field import RelationalConstraintType',
]

# _dataclass_triggers: 引用 TriggerRelation(_enums_field)
SIB_DC_TRIGGERS = [
    'from ._enums_field import TriggerRelation',
]

# _dataclass_atoms: 引用 Rider,TargetOwner,BattlePosition,ReturnPosition,MetaEffectType(_enums_field)
#                   ScopeCondition(_dataclass_scopes)
SIB_DC_ATOMS = [
    'from ._enums_base import TargetOwner, TargetType',
    'from ._enums_field import Rider, BattlePosition, ReturnPosition, MetaEffectType',
    'from ._dataclass_scopes import ScopeCondition',
]

# _dataclass_costs: 引用 ScopeCondition(_dataclass_scopes), CostEvent,ThresholdConvergeInfo(_dataclass_atoms)
SIB_DC_COSTS = [
    'from ._dataclass_scopes import ScopeCondition',
    'from ._dataclass_atoms import CostEvent, ThresholdConvergeInfo',
]

# _dataclass_effects: 引用多源
SIB_DC_EFFECTS = [
    'from ._enums_base import TimingWord, TargetType, FrequencyRestriction, SummonOrigin',
    'from ._enums_trigger import TriggerCondition',
    'from ._enums_field import TriggerSubject, ActivationSource, EffectSourceZone, ThresholdSource',
    'from ._enums_scope import AmplificationConditionType',
    'from ._helpers import MaterialCondition',
    'from ._dataclass_scopes import TriggerConstraint',
    'from ._dataclass_triggers import CompoundTrigger, AlternativeTrigger',
    'from ._dataclass_atoms import AtomEffect',
    'from ._dataclass_costs import CostAtom, Lock',
    'from ._dataclass_material import SummonMaterialCondition',
]

# _dataclass_material: 引用 MonsterType(_enums_base), RelationalConstraintType(_enums_field),
#                      ScopeCondition,RelationalConstraint(_dataclass_scopes)
SIB_DC_MATERIAL = [
    'from ._enums_base import MonsterType',
    'from ._enums_field import RelationalConstraintType',
    'from ._dataclass_scopes import ScopeCondition, RelationalConstraint',
    'from ._helpers import _compute_material_specificity',
]

# _dataclass_card: 引用多源
SIB_DC_CARD = [
    'from ._enums_base import CardType, MonsterType, SpellType, TrapType, SummonOrigin, FrequencyRestriction',
    'from ._enums_field import GeminiState',
    'from ._enums_scope import RoleType',
    'from ._dataclass_atoms import ParameterizedProtection',
    'from ._dataclass_effects import Effect, ConditionalSelfDestruct, StatResolution',
    'from ._dataclass_material import MaterialRequirement',
]

# ---- 组装 ----
MODULES = {
    '_enums_base': (SUB_ENUMS_BASE, SIB_ENUMS_BASE),
    '_enums_trigger': (SUB_ENUMS_TRIGGER, SIB_ENUMS_TRIGGER),
    '_enums_field': (SUB_ENUMS_FIELD, SIB_ENUMS_FIELD),
    '_enums_atom': (SUB_ENUMS_ATOM, SIB_ENUMS_ATOM),
    '_enums_cost': (SUB_ENUMS_COST, SIB_ENUMS_COST),
    '_enums_scope': (SUB_ENUMS_SCOPE, SIB_ENUMS_SCOPE),
    '_helpers': (SUB_HELPERS, SIB_HELPERS),
    '_dataclass_scopes': (SUB_DC_SCOPES, SIB_DC_SCOPES),
    '_dataclass_triggers': (SUB_DC_TRIGGERS, SIB_DC_TRIGGERS),
    '_dataclass_atoms': (SUB_DC_ATOMS, SIB_DC_ATOMS),
    '_dataclass_costs': (SUB_DC_COSTS, SIB_DC_COSTS),
    '_dataclass_effects': (SUB_DC_EFFECTS, SIB_DC_EFFECTS),
    '_dataclass_material': (SUB_DC_MATERIAL, SIB_DC_MATERIAL),
    '_dataclass_card': (SUB_DC_CARD, SIB_DC_CARD),
}

# 通用的 base imports — 所有子模块都用得上
BASE = """from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto"""

# __init__.py re-export 全部公开名
INIT_REEXPORTS = {
    '_enums_base': SUB_ENUMS_BASE,
    '_enums_trigger': SUB_ENUMS_TRIGGER,
    '_enums_field': SUB_ENUMS_FIELD,
    '_enums_atom': SUB_ENUMS_ATOM,
    '_enums_cost': SUB_ENUMS_COST,
    '_enums_scope': SUB_ENUMS_SCOPE,
    '_helpers': SUB_HELPERS,
    '_dataclass_scopes': SUB_DC_SCOPES,
    '_dataclass_triggers': SUB_DC_TRIGGERS,
    '_dataclass_atoms': SUB_DC_ATOMS,
    '_dataclass_costs': SUB_DC_COSTS,
    '_dataclass_effects': SUB_DC_EFFECTS,
    '_dataclass_material': SUB_DC_MATERIAL,
    '_dataclass_card': SUB_DC_CARD,
}

if __name__ == '__main__':
    write_package(SRC, PKG, MODULES, BASE, INIT_REEXPORTS,
                  header_doc='由 card.py 拆出')
