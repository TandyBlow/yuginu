"""_dataclass_atoms — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
from ._enums_base import TargetOwner, TargetType
from ._enums_field import Rider, BattlePosition, ReturnPosition, MetaEffectType
from ._dataclass_scopes import ScopeCondition

@dataclass
class AtomEffect:
    """原子效果"""
    type: str  # 如 DRAW, SEARCH, DESTROY, SS_FROM_DECK 等
    sub_type: str = ""
    base_value: float = 0.0
    quantity: float = 1.0
    source_locations: set[str] = field(default_factory=set)
    scopes_groups: list[list[ScopeCondition]] = field(default_factory=list)
    rider: Rider | None = None  # 附加修饰器（如 RIDER_IGNORE_SUMMON_COND / RIDER_BANISH_ON_LEAVE / RIDER_DESTROY_ON_LEAVE）
    is_self_search: bool = False
    is_targeting: bool = False     # 是否取对象（由targets_how推断，True=TargetType.OBJECT）
    is_self: bool = False          # 是否作用于自身
    target_owner: TargetOwner = TargetOwner.OPPONENT  # DESTROY/BOUNCE等所有者的枚举
    battle_position: BattlePosition | None = None  # 特殊召唤时的初始表示形式（FACEUP_ATTACK / FACEUP_DEFENSE / FACEDOWN_DEFENSE）
    duration: str = ""
    # P47-SYSFIX-GAP1: 保护目标的区分——SELF(自身保护) vs SCOPE_OTHERS(授予他人) vs SCOPE_ALL(全体含自身)
    protection_target: str = "SELF"  # SELF / SCOPE_OTHERS / SCOPE_ALL
    # P47-SYSFIX-GAP2: 授予型保护上的受益者粒度频率(per-beneficiary per-turn)
    per_beneficiary_frequency: int = -1  # -1=无此约束, 1=每个受益者每回合1次, 2=每回合2次...
    # P47-SYSFIX-GAP8: 响应型去除标记——在对方发动效果时响应性去除
    is_responsive_removal: bool = False
    # P45-GAP-NEGLOC: NEGATE source_location区分
    negate_source: str = ""  # 如 "HAND" / "FIELD" / "GY"
    # G0: 链式隐式无效检测标记
    implicit_negation_detected: bool = False
    # P56-FIX-2: RETURN_TO_DECK位置子类型
    return_position: ReturnPosition | None = None
    # P57-FIX-2: 效果副作用自毁
    self_destruct_consequence: bool = False
    # P54-ARCH-1: 元效果类型标记
    meta_effect_type: MetaEffectType | None = None
    meta_effect_scope: list[ScopeCondition] = field(default_factory=list)
    meta_effect_target_type: str = ""  # "SPELL_SPEED" / "PROTECTION" / "ATK_DEF" / "COUNTER"
    # P57-FIX-3: META_COUNTER_PROTECTION参数
    counter_success_rate: float = 0.85
    # P56-ARCH-4: 数据来源三层透明度标记
    data_source_layer: str = "L0_TEXT_EXTRACTABLE"  # L0_TEXT_EXTRACTABLE / L1_D_COMPUTABLE / L2_ENV_ESTIMATED
    # 原子粒度强制/可选标记
    is_mandatory: bool = True  # P20：原子粒度，默认继承Effect.is_mandatory
    is_token: bool = False     # 是否涉及衍生物
    token_level: int = 0         # P41-10: 衍生物等级（0=未明确指定）
    restriction: str | None = None  # 额外限制描述
    source_locations_and: bool = False  # source_locations间是AND关系
    source_probabilities: dict[str, float] = field(default_factory=dict)  # P60: 非等权来源概率, key=来源名, value=P(source_i), 空=等权
    source_multiplier_bonus: float = 1.0  # P60: 来源位置乘数附加修正（如SS_RITUAL_FROM_HAND_NO_SPELL×1.10）
    quality_multiplier: float = 1.0  # 质量乘数（由target scopes_groups决定）
    # P45-GAP-BULLET: is_targeting在bullet子项上的附着粒度——继承Effect级targets_how
    targets_how: TargetType = TargetType.NOT_APPLICABLE
    # P21/P28: 时序依赖折扣（"那之后"后段原子 ×0.85 / 隐式时序依赖 ×0.85）
    sequential_dependency_discount: float = 1.0
    # §3.1: 目标位置（如DECK/GY/HAND/FIELD/BANISH/EXTRA_DECK等）
    target_location: str = ""
    # P41-7新增·上下界评分：对"最多N"的上下界天花板评分
    quantity_lower_bound: float = 0.0  # 下界估计（保守）floor(N/2)
    quantity_upper_bound: float = 0.0  # 上界估计（天花板）N
    quantity_estimate: float = 0.0     # 中位评分 = 0.7*下界 + 0.3*上界（带边际递减）
    # P41-7新增·SEARCH precision multiplier替代quality_multiplier
    search_precision_multiplier: float = 0.0  # 0.0=未设置, 否则=SEARCH子类型乘数/1.5
    # P59新增·PLACE放置方向乘数（placement_face_down_multiplier）
    placement_face_down: bool | None = None  # True=盖放, False=表侧表示放置, None=未明确默认折中
    # P60-TI-ALIGN: destroyed_card_type过滤维度（spec §2.4.2 atom_matches_trigger：区分破坏怪兽/魔法/陷阱）
    destroyed_card_type: str = ""  # "MONSTER" / "SPELL" / "TRAP" / "ANY" / ""（未指定=ANY）
    # P44-DIV-5: COND→timing_window 条件联动折扣（per-atom timing_window乘数，由acc.py的cond_timing_discount设置）
    timing_window_multiplier: float = 1.0
    # P50-FIX-6: NEGATIVE_AURA的子类型——限制的具体行为（"CANNOT_ATTACK" / "CANNOT_ACTIVATE" / ""）
    aura_type: str = ""
    # 卡级声明原子的 rich 数据槽（ConditionalSelfDestruct / FrequencyRestriction 枚举等）
    declaration_payload: object | None = None
    # 乘数原子语义：base_value 作为整体乘数而非加法项（频率限制等）
    is_multiplier: bool = False
    # 分类标签：trigger/frequency/declaration/动作类别（draw/search/removal/...）
    category: str = ""
    # 元数据原子标记（TRIGGER 等）：不进 base_value 动作价值聚合
    is_meta: bool = False
    # SHARED_OPT：共享使用次数的效果 index 列表（如 [1,2] 表示效果①②共享一次使用）
    shared_effect_ids: list[int] = field(default_factory=list)
    # 2026-08-14: 所属效果标签 + 效果内序号——原子自带归属与前后顺序，便于理解与归类。
    # 由 atomize_effect 末尾统一标注：effect_id=所属 Effect.id（声明原子=0），seq=效果内 0 起。
    # 增量元信息，不改打分语义；-1=未标注（非 parser 产出路径）。
    effect_id: int = -1
    seq: int = -1
    # 2026-08-15 文本启发式→结构化字段（阶段0语义盘点；打分禁读原文，由 parser 填充）
    max_uses: int = 0                       # RESOURCE_BOUNDED "最多N次"上限（FREQUENCY/DESTROY_SUBSTITUTE）
    counter_effect_target: str = ""         # COUNTER_PLACE 指示物作用目标（ATK/DEF/...）
    aura_atk_bonus: int = 0                 # META_ATK_DEF_AURA 攻击力上升值
    target_selection: str = ""              # TARGET_SELECTION: OPPONENT_CHOOSES（对方自选目标）
    protection_condition_type: str = ""     # 条件性保护依赖外部状态 EQUIP/COUNTER/OTHER_CARD_FIELD/CARD_TYPE_COUNT
    tribute_bypass_degree: str = ""         # CONDITIONAL_NORMAL_SUMMON 免祭品程度 full/partial/0
    condition_kind: str = ""                # CONDITIONAL_NORMAL_SUMMON 条件模式


@dataclass
class ParameterizedProtection:
    """G0/H: 参数化保护模型
    抗性体系从离散枚举升级为参数化模型，精确处理有来源约束、有时限、有排除自身的条件性保护。
    """
    source_filter: str = "ALL"  # 免疫来源过滤: ALL / MONSTER / SPELL / TRAP / EXTRA_DECK_MONSTER / MAIN_DECK_MONSTER / OPPONENT_MONSTER / OPPONENT_EXTRA_DECK_MONSTER / OPPONENT_ALL
    effect_type: str = "ALL_EFFECTS"  # 免疫效果类型: ALL_EFFECTS / ACTIVATED_EFFECTS / CONTINUOUS_EFFECTS / MONSTER_ACTIVATED_EFFECTS / UNAFFECTED_BY_SPECIFIC_CARD
    specific_card_name: str | None = None  # （P29新增）当 effect_type=UNAFFECTED_BY_SPECIFIC_CARD 时，存储豁免的卡名
    scope: str = "SELF_ONLY"  # 保护覆盖对象: SELF_ONLY / SELF_AND_OWN_MONSTERS / FIELD_ALL
    scope_scopes_groups: list | None = None  # 精细保护范围补充，当 scope 不足以表达 AND 组合约束时
    duration: str = "PERMANENT"  # 持续时间: PERMANENT / THIS_TURN / WHILE_ON_FIELD / UNTIL_END_PHASE / UNTIL_LEAVES_FIELD
    excludes_self: bool = False  # 是否排除自身
    extra_immunities: set[str] = field(default_factory=set)  # 额外叠加的免疫类型: BATTLE_DESTROY / EFFECT_DESTROY / TARGET / BANISH / BOUNCE / TRIBUTE / CONTROL


@dataclass
class CostEvent:
    """P52-ARCH-2: 成本事件——cost动作产生的可触发事件"""
    event_type: str  # 如 "SEND_TO_GY" / "DESTROY" / "TRIBUTE" / "BANISH"
    target_scope: list[ScopeCondition] = field(default_factory=list)
    target_card_type: str = ""  # 被cost的卡的类型
    # P60-TI-ALIGN: cost事件参数扩展（cost_event_to_trigger_map spec对齐）
    source_location: str = "FIELD"  # cost事件发生的来源区域，从cost scope推断
    owner: str = "OWN"              # cost操作方的owner标识


@dataclass
class ThresholdConvergeInfo:
    """P53-ARCH-6: 阈值收敛成本信息"""
    threshold_type: str = ""     # ATK_DEF_SUM / LEVEL_SUM / DEF_SUM / ATK_SUM / COUNT_MULTIPLY
    threshold_value: int = 0
    stat_function: str = ""      # ATK+DEF的函数描述
    stat_pool_source: str = ""   # 消耗对象的来源（FIELD / HAND / GY / DECK / HAND_FIELD）
    stat_pool_scope: str = ""    # 消耗对象的可选范围约束（如「自己场上的怪兽」→OWN_FIELD_MONSTER）
    N_expected: int = 1          # 期望解放数量
