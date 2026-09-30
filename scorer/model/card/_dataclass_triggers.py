"""_dataclass_triggers — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
from ._enums_field import TriggerRelation, TriggerSubject
from ._enums_trigger import TriggerCondition
from ._dataclass_scopes import TriggerConstraint

@dataclass
class TriggerOption:
    """P47 §2.4.3: AlternativeTrigger 的子选项"""
    trigger_condition: str = ""       # 触发条件枚举名（如 ON_SUMMON）
    timing_window: float = 0.30       # 触发窗口概率
    spell_speed: int = 1              # 法术速度
    has_self_constraint: bool = False # 是否限定自身
    trigger_constraints: list = field(default_factory=list)  # 附加约束


@dataclass
class AlternativeTrigger:
    """双事件OR触发 (P47 §2.4.3)"""
    triggers: list['TriggerOption'] = field(default_factory=list)
    relation: TriggerRelation = TriggerRelation.OR


@dataclass
class CompoundTrigger:
    """复合触发"""
    primary_trigger: str = ""
    secondary_constraint: str = ""
    temporal_relation: str = "SAME_TURN"


@dataclass
class TriggerDecl:
    """P??-TRIGGER-ATOMS: TRIGGER_<NAME> 原子的 payload（折叠整个触发家族）。

    主枚举不在此（编码在原子类型名 TRIGGER_<NAME> 中，单真源）；
    这里只装公共字段未覆盖的复杂触发结构。
    """
    compound_trigger: Optional['CompoundTrigger'] = None
    alternative_trigger: Optional['AlternativeTrigger'] = None
    alt_largest_window_enum: Optional['TriggerCondition'] = None
    trigger_constraint: Optional['TriggerConstraint'] = None
    trigger_subject: Optional['TriggerSubject'] = None
    on_targeted_sub_type: str = ""
    # 2026-08-15 文本启发式→结构化字段（阶段0盘点）
    on_destroyed_combine_effect_battle: bool = False  # ON_DESTROYED_BY_OPPONENT "攻击或者效果"OR文本
    float_leave_key: str = ""                          # FLOATING离场方式 SENT_TO_GY/BANISHED/DESTROYED
    main_phase_scope: str = ""                         # ON_MAIN_PHASE BOTH/OPPONENT/OWN
    chain_link_above: int = 0                          # ON_CHAIN "连锁X以上"阈值
    # 2026-08-16 阶段B: 触发三元组（用户设计）——响应对象卡类型 × 内容scope × 玩家侧
    response_target_types: list[str] = field(default_factory=list)  # ['SPELL','TRAP','MONSTER'] 响应对象卡类型
    content_filters: list[dict] = field(default_factory=list)       # [{'action':'SEARCH','source':'DECK','dest':'HAND'},...] 被响应效果的内容约束
    player_side: str = "ANY"                          # ANY/OPPONENT/SELF 响应哪方玩家（灰流丽=ANY 可无效自己·对方）
    condition_exclusions: list[str] = field(default_factory=list)   # ['DRAW_PHASE'] 条件排除（如"抽卡阶段以外"）
    # 2026-08-16 阶段B+: 条件轴值（parser 附；打分链条件因子=事件×约束×玩家×Σ卡型×Σ内容）
    event_value: float = 1.0      # 触发事件轴值
    constraint_value: float = 1.0 # 触发约束轴值（无约束=1.0）
    player_value: float = 1.0     # 玩家侧轴值
