"""_dataclass_costs — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
from ._dataclass_scopes import ScopeCondition
from ._dataclass_atoms import CostEvent, ThresholdConvergeInfo

@dataclass
class CostAtom:
    """费用原子"""
    type: str
    value: float = 0.0            # 原始扣分值（从cost类型权重表查得，保持向后兼容）
    quantity: int = 1
    scope: Optional[ScopeCondition] = None
    # P52-FIX-10/P52-ARCH-1: 成本二维修正模型字段
    scope_constraints: list[ScopeCondition] = field(default_factory=list)
    availability_factor: float = 1.0      # cost载体可得性 ∈[0,1]
    synergy_rebate: float = 0.0           # cost可触发D中其他卡的TI价值 ∈[0,0.40]
    condition_rarity_penalty: float = 0.0  # "需场上特定卡" vs "手卡随时可付"
    cost_as_effect_flag: bool = False     # P52-ARCH-4: 成本即价值标记
    # P52-ARCH-2: cost事件TI桥接
    triggers_ti_events: list[CostEvent] = field(default_factory=list)
    # P52-FIX-3/10: cost事件来源位置（如FIELD/GY/HAND/DECK），从cost scope推断
    source_location: str = "FIELD"
    # P56-FIX-1: availability二维分层
    deckbuilding_availability: float = 0.67  # ∈{0.0, 0.33, 0.67, 1.0}
    gameplay_availability: float = 1.0       # 游戏中动态可得性
    # P53-ARCH-6: 阈值收敛
    threshold_converge: Optional[ThresholdConvergeInfo] = None
    # P52-二维修正后的有效成本值（缓存，由scoring/efficiency层计算后回写）
    cost_effective: Optional[float] = None
    counter_name: str = ""  # 指示物名称（COST_REMOVE_COUNTERS专用）

    @property
    def exact_name_targets(self) -> list[str]:
        """收集cost原子中所有EXACT_NAME类型的scope目标卡名"""
        targets = []
        if self.scope and getattr(self.scope, 'scope_type', None) == 'EXACT_NAME':
            targets.append(self.scope.value)
        for sc in getattr(self, 'scope_constraints', []):
            if getattr(sc, 'scope_type', None) == 'EXACT_NAME':
                targets.append(sc.value)
        return targets


@dataclass
class Lock:
    """封锁/自肃"""
    lock_type: str
    lock_value: str = ""      # P54-FIX-1: 自肃的取值（如暗属性自肃→"暗"，自奏字段自肃→"自奏圣乐"）
    duration: str = "THIS_TURN"  # TURN_END, THIS_TURN, WHILE_ON_FIELD, DUEL, PERMANENT, WHILE_ON_FIELD_THIS_TURN
    timing: str = "IMMEDIATE"    # POST_ACTIVATION, TURN_LOCK, IMMEDIATE — 自肃何时开始生效
    scope: str = "SELF"  # SELF（自肃）, OPPONENT_ONLY（正面LOCK原子）, BOTH_PLAYERS（双方封锁）, DECK_WIDE（全局封锁）
    activation_window: str = ""  # 条件性LOCK窗口


@dataclass
class StapleCard:
    """P54-FIX-1: 泛用卡数据类——用于自肃构筑机会成本计算"""
    name: str = ""
    attribute: str = ""
    race: str = ""
    archetype: str = ""
    card_type: str = ""  # MONSTER / SPELL / TRAP
    play_rate: float = 0.0    # 环境出场率
    icp: float = 0.0          # 一般卡组中ICP贡献


@dataclass
class LockOpportunityConstraint:
    """P54-FIX-1: 自肃导致的构筑机会成本约束"""
    constraint_type: str = 'LOCK_OPPORTUNITY_COST'
    lock_type: str = ''               # LOCK_SS_ONLY_ATTRIBUTE / LOCK_SS_ONLY_ARCHETYPE / ...
    lock_attribute: str = ''          # 被锁定的属性/字段等（如"暗"）
    excluded_staple_count: int = 0    # 被排斥的泛用卡数量
    opportunity_cost: float = 0.0     # 机会成本值（ICP单位）
    archetype_purity_discount: float = 1.0  # 纯字段折扣

    def get_constraint_cost(self) -> float:
        """
        自肃机会成本在deckbuilding_constraints中的代价。
        此代价参与EFF分母计算（§7），反映"带这张卡→限制卡组构筑→性价比降低"
        """
        return self.opportunity_cost * 2.0

    def get_feasibility_penalty(self) -> float:
        """
        若机会成本极高（排斥了大量泛用卡）→deckbuilding_feasibility降低
        """
        if self.opportunity_cost > 2.5:
            return 0.3
        elif self.opportunity_cost > 1.5:
            return 0.5
        elif self.opportunity_cost > 0.5:
            return 0.7
        else:
            return 0.9
