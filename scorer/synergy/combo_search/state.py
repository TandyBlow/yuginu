"""synergy/combo_search/state.py — §8 Combo 搜索的游戏状态与数据类。"""
from dataclasses import dataclass, field as dataclass_field
from enum import Enum, auto
from typing import List, Optional


class Phase(Enum):
    """游戏阶段枚举"""
    DRAW = auto()
    STANDBY = auto()
    MAIN1 = auto()
    BATTLE = auto()
    MAIN2 = auto()
    END = auto()


@dataclass
class TrapInput:
    """§8.1: 陷阱卡发动条件（因果图TrapInput）"""
    requires_set: bool = False                  # 陷阱卡需盖放一回合（通常陷阱=True，可从手卡发动=False）
    requires_opponent_turn: bool = False        # 是否仅对方回合可发动
    requires_battle_phase: bool = False         # 是否需战斗阶段/伤害步骤
    requires_damage_step: bool = False          # 是否需伤害步骤（子阶段③更窄）
    requires_attack_target: bool = False        # 是否需被选择为攻击对象
    requires_empty_field: bool = False          # 是否需空场条件
    requires_specific_on_field: Optional[str] = None  # 需场上存在特定卡
    requires_lp_condition: Optional[str] = None    # LP条件（如"自己基本分比对方少"）


@dataclass
class TrapOutput:
    """§8.1: 陷阱卡效果产出（因果图TrapOutput）"""
    damage_prevented: int = 0                   # 免除的战斗伤害期望值
    cards_recovered: int = 0                    # 回收卡数
    cards_destroyed: int = 0                    # 破坏卡数
    cards_banished: int = 0                     # 除外卡数
    cards_negated: int = 0                      # 无效卡数
    lp_change: int = 0                          # LP变化
    protection_granted: List[str] = dataclass_field(default_factory=list)   # 赋予的抗性
    battle_position_change: Optional[str] = None   # 表示形式变更


@dataclass
class CardInput:
    """§8.1: 卡片发动/召唤条件（因果图Input）
    spec 中记为 Input(card)，此处为避免与 Python 内置 input 冲突命名 CardInput。
    """
    requires_empty_field: bool = False          # 是否需要空场
    requires_monster_on_field: Optional[str] = None  # 需要场上有什么怪兽（字段/种族/属性）
    requires_cards_in_hand: int = 0             # 需要手卡数（含自身）
    requires_cards_in_GY: int = 0               # 需要墓地卡数
    requires_cards_banished: int = 0            # 需要除外卡数
    requires_lp_threshold: int = 0              # LP 门槛
    requires_normal_summon: bool = False        # 是否需要通召
    requires_specific_in_GY: Optional[str] = None  # 墓地需要特定卡名
    requires_discard: int = 0                   # 需要丢弃手卡数
    requires_tribute: int = 0                   # 需要解放怪兽数


@dataclass
class CardOutput:
    """§8.1: 卡片效果产出（因果图Output）
    spec 中记为 Output(card)，此处为避免与内置 print output 混淆命名 CardOutput。
    """
    monsters_summoned: int = 0                  # 召唤了几只怪兽
    specific_monsters: List[str] = dataclass_field(default_factory=list)  # 召唤的具体卡名/字段
    tokens_generated: int = 0                   # 衍生物数
    cards_sent_to_GY: int = 0                   # 送墓卡数
    cards_banished: int = 0                     # 除外卡数
    cards_added_to_hand: int = 0                # 加入手卡数
    cards_drawn: int = 0                        # 抽卡数
    # === 软效果（因果图中非标准输出的追踪） ===
    atk_change: dict = dataclass_field(default_factory=dict)          # ATK变化 {target_scope: str, delta: int, is_permanent: bool}
    def_change: dict = dataclass_field(default_factory=dict)          # DEF变化 {target_scope: str, delta: int, is_permanent: bool}
    attribute_change: Optional[str] = None        # 属性赋予/变更效果
    race_change: Optional[str] = None             # 种族变更效果
    battle_position_change: Optional[str] = None  # 表示形式变更
    level_change: Optional[dict] = None           # 等级变更 {target_scope, delta}
    negate_applied: bool = False               # 是否有无效效果施加在场上
    protection_granted: List[str] = dataclass_field(default_factory=list)  # 赋予的抗性类型列表
    lp_change: int = 0                         # LP变化量（正=回复，负=伤害）
    control_transfer: Optional[str] = None        # 控制权转移（"give" / "take"）
    # === 灵摆召唤相关信号 ===
    pendulum_scale_set: Optional[int] = None      # 放置到灵摆区的刻度值
    pendulum_summon_enabled: bool = False      # 此卡在场是否启用灵摆召唤
    pendulum_scale_zone_used: bool = False     # 是否占用了灵摆区槽位


@dataclass
class GameState:
    """游戏状态快照"""
    hand: List[str] = dataclass_field(default_factory=list)
    field: List[str] = dataclass_field(default_factory=list)
    spell_trap_zone: List[str] = dataclass_field(default_factory=list)
    gy: List[str] = dataclass_field(default_factory=list)
    banished: List[str] = dataclass_field(default_factory=list)
    deck: List[str] = dataclass_field(default_factory=list)
    extra_deck: List[str] = dataclass_field(default_factory=list)
    normal_summon_used: bool = False
    phase: Phase = Phase.MAIN1
    turn_count: int = 0
    effects_used: set = dataclass_field(default_factory=set)  # (card_name, effect_index) 本回合已发动

    def __hash__(self):
        return hash((
            tuple(sorted(self.hand)), tuple(sorted(self.field)),
            tuple(sorted(self.gy)), tuple(sorted(self.banished)),
            self.normal_summon_used, self.turn_count,
            frozenset(self.effects_used),
        ))


@dataclass
class ComboPath:
    """一条combo路径（§8 Combo发现机制）"""
    states: List[GameState] = dataclass_field(default_factory=list)
    actions: List[str] = dataclass_field(default_factory=list)
    consistency: float = 0.0
    end_board_score: float = 0.0


@dataclass
class ComboSearchResult:
    """BFS搜索的汇总结果"""
    paths: List[ComboPath] = dataclass_field(default_factory=list)
    max_depth_reached: int = 0
    states_explored: int = 0
    timeout_reached: bool = False


def _clone_state(s: GameState) -> GameState:
    return GameState(
        hand=list(s.hand), field=list(s.field),
        spell_trap_zone=list(s.spell_trap_zone), gy=list(s.gy),
        banished=list(s.banished), deck=list(s.deck),
        extra_deck=list(s.extra_deck),
        normal_summon_used=s.normal_summon_used, turn_count=s.turn_count,
        effects_used=set(s.effects_used),
    )
