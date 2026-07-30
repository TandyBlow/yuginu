"""_dataclass_scopes — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
from ._enums_field import RelationalConstraintType

@dataclass
class RelationalConstraint:
    """P56-FIX-6: 素材间关系性约束"""
    constraint_type: RelationalConstraintType = RelationalConstraintType.RELATION_SAME_RACE
    sum_value: int | None = None


@dataclass
class ScopeCondition:
    """作用域条件"""
    scope_type: str  # SELF_ONLY, EXACT_NAME, ARCHETYPE, RACE, ATTRIBUTE, etc.
    value: str = ""
    operator: str = "EQ"          # EQ / NEQ / GT / LT / GTE / LTE（默认 EQ）
    exclude_exact_name: str | None = None  # 排除指定卡名（如「废铁金刚」以外）
    self_excluded: bool = False


@dataclass
@dataclass
class ScopeGroup:
    """作用域组（组内AND语义），与 spec §3.1 ScopeGroup 对应"""
    scopes: list['ScopeCondition'] = field(default_factory=list)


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
