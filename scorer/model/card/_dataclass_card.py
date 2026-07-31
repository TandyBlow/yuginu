"""_dataclass_card — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
from ._enums_base import CardType, MonsterType, SpellType, TrapType, SummonOrigin, FrequencyRestriction
from ._enums_field import GeminiState
from ._enums_scope import RoleType
from ._dataclass_atoms import ParameterizedProtection
from ._dataclass_effects import Effect, ConditionalSelfDestruct, StatResolution
from ._dataclass_material import MaterialRequirement

@dataclass
class NamedCardDependencyProfile:
    """指名卡依赖档案（P56-ARCH-3）"""
    dependent_card: str = ""                # 当前被评估的卡C
    named_card: str = ""                    # 被依赖的指名卡名（如"融合"）
    dependency_severity: float = 0.0         # 依赖严重度 ∈ [0,1]（1=完全依赖，0=无依赖）
    p_in_D: float = 0.0                     # P(提名卡在D中) = min(1.0, count_in_D / 3)
    p_in_location_given_in_D: float = 0.0    # P(提名卡在所需位置 | 在D中)
    standalone_ICP: float = 0.0              # 独立价值（p=0时的极低保底值）
    conditional_ICP: float = 0.0             # 条件价值（给定D中指名卡密度时的期望价值）


@dataclass
class Card:
    """完整的卡片数据结构"""
    id: int
    name: str
    card_type: CardType
    monster_type: Optional[MonsterType] = None
    spell_type: Optional[SpellType] = None
    trap_type: Optional[TrapType] = None
    attribute: str = ""
    race: str = ""
    level: Optional[int] = None
    rank: Optional[int] = None
    link_rating: Optional[int] = None
    link_arrows: set[str] = field(default_factory=set)
    link_arrow_count: int = 0
    pendulum_scale: Optional[int] = None
    atk: Optional[int] = None
    def_: Optional[int] = None
    effect_text: str = ""
    pendulum_effect: str = ""
    effects: list[Effect] = field(default_factory=list)
    # P57-ARCH-1: 灵摆效果独立存储
    pendulum_effects: list[Effect] = field(default_factory=list)
    archetypes: set[str] = field(default_factory=set)
    named_references: set[str] = field(default_factory=set)
    field_references: set[str] = field(default_factory=set)
    is_tuner: bool = False
    is_gemini: bool = False
    is_spirit: bool = False
    inferred_spirit: bool = False
    is_flip: bool = False
    is_toon: bool = False
    is_union: bool = False
    is_trap_monster: bool = False
    ritual_spell_required: str = ""
    treated_as_name: str = ""
    # 被当作特定卡名使用时，该卡名所属的字段（从 strings.conf setcode 映射）
    treated_as_archetypes: set[str] = field(default_factory=set)
    cannot_be_special_summoned: bool = False
    cannot_be_normal_summoned: bool = False
    # P53-ARCH-7: "?" ATK/DEF状态解析
    stat_resolution_path: Optional[StatResolution] = None
    # §2.2: PASSIVE/AUTO_APPLY效果的前置出场方式条件（Card级别，继承给所有无显式声明的Effect）
    summon_origin_requirement: SummonOrigin = SummonOrigin.ANY
    # P49-FIX-4: 召唤频率限制（独立于效果频率）
    summon_frequency_restriction: FrequencyRestriction | None = None
    # §2.6: 卡名级发动次数限制——从「XX」在1回合只能发动1张提取的卡名
    frequency_restriction_source: str = ""
    # P28: 素材需求结构化数据（从超量/融合/链接/同调素材行提取，§4.1.2 供ISD计算）
    material_requirement: MaterialRequirement | None = None
    # P23: 指名关联参考图边列表
    reference_graph_edges: list = field(default_factory=list)
    # P29: 装备上限限制
    equipment_cap: dict[str, int] = field(default_factory=dict)
    # P50-ARCH-1: 字段级场上数量锁
    field_slot_limits: dict[str, int] = field(default_factory=dict)
    # P50-ARCH-1: 状态条件自毁
    conditional_self_destruct: ConditionalSelfDestruct | None = None
    # §2.4.1.7: IGNITION_FROM_HAND 不占通召权
    requires_normal_summon: bool = True
    # §2.5 spec对齐: 是否检测到共享OPT模式
    shared_opt_detected: bool = False
    # §2.5 spec对齐: ICP聚合模式（"" / "SHARED_OPT_MAX"）
    icp_aggregation_mode: str = ""
    # P54-FIX-5: 共享OPT各效果组max聚合ICP值（由_shared_opt_adjustment填充）
    effect_group_icp: dict[int, float] = field(default_factory=dict)
    # §5.9.3: 卡片的ICP值（由scoring pipeline填充，供calculate_loop_bonus使用）
    icp: float = 0.0
    # P45: 二重怪兽状态 / 同盟装备目标 / 陷阱怪兽数值
    gemini_state: GeminiState | None = None
    union_equipped_to: str | None = None
    trap_monster_atk: int | None = None
    trap_monster_def: int | None = None
    trap_monster_level: int | None = None
    # P51-ARCH-5: 跨效果约束列表（如ATTACK_BLOCKED/ACTIVATION_BLOCKED）
    cross_effect_constraints: list = field(default_factory=list)
    # P51-ARCH-5: 自设置链条bonus（由_self_enabling_chain_bonus计算缓存）
    self_enabling_chain_bonus: float = 0.0
    # P52-ARCH-4: 成本即价值标记（Card级别，区别于CostAtom级别的同名字段）
    cost_as_effect_flag: bool = False
    # P52-ARCH-4: TI匹配时cost权重（默认0.30，标记后→0.70）
    cost_ti_weight: float = 0.30
    # P52-ARCH-4: TI匹配时effect权重（默认0.70，标记后→0.30）
    effect_ti_weight: float = 0.70
    # P52-ARCH-4: 角色分类（标记后→R21_SACRIFICE_OUTLET）
    primary_role: Optional[RoleType] = None
    # P52-ARCH-4: EFF条件性cost折扣系数（默认1.0无折扣，标记后→0.50）
    eff_conditional_cost_discount: float = 1.0
    # §7 EFF分子复用：ICP中已扣的cost总额（负值，由calculate_icp累计，EFF分子加回避免双重扣分）
    icp_cost_total: float = 0.0
    # P23-G6: 间接检索增益（§5.6.2 SEARCH_ACC增强）
    indirect_searchability: float = 0.0
    # P23-G6: COND扣分减轻（§5.6.2 COND修正）
    COND_penalty_relief: float = 0.0
    # §6.1 DB: 参数化保护标记（spec §3.2.1 H ParameterizedProtection）
    has_parameterized_protection: bool = False
    # §6.1 DB: 参数化保护列表（由parser填充，供DB的source_filter检查使用）
    parameterized_protections: list[ParameterizedProtection] = field(default_factory=list)
    # P28-ISSUE-4: 死后拉怪补偿威慑标记（§6.1 DB On-Destruction Compensation）
    # 当 C 有 ON_DESTROYED 触发 + SS_FROM_DECK/GY/BANISH 原子或 SEARCH 原子时标记为 True
    has_on_destruction_compensation: bool = False

    @property
    def def_value(self) -> Optional[int]:
        """返回守备力（链接怪兽无DEF）"""
        if self.monster_type == MonsterType.LINK:
            return None
        return self.def_


@dataclass
class LoopEdge:
    """P56-FIX-3: 闭环边的类型信息"""
    from_card: str
    to_card: str
    edge_type: str  # TI_MONSTER→MONSTER | TI_MONSTER→SPELL | TI_SPELL→MONSTER | TI_SPELL→SPELL
    weight: float = 1.0


@dataclass
class ClosedLoop:
    """
    闭合资源循环的定义（§5.9.1）。
    满足以下条件的3+张卡构成一个闭合环：
    1. 环长≥3张不同的卡
    2. 每步的TI匹配概率>0（A的产出事件可触发B的触发条件）
    3. 环路的"资源守恒性"≥0.5（产出≥消耗，环可持续运转）
    """
    cards: list[Card]
    edges: list[LoopEdge]
    loop_length: int
    total_loop_value: float
    resource_conservation: float
    loop_stability: float
    is_closed: bool
