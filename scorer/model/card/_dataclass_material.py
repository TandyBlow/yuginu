"""_dataclass_material — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
from ._enums_base import MonsterType
from ._enums_field import RelationalConstraintType
from ._dataclass_scopes import ScopeCondition, RelationalConstraint
from ._helpers import _compute_material_specificity

@dataclass
class SummonMaterialCondition:
    """召唤素材条件限制"""
    # ALL_RITUAL_MONSTERS（全部素材必须是仪式怪兽）
    # ALL_NORMAL_MONSTERS（全部素材必须是通常怪兽）
    # ALL_EFFECT_MONSTERS（全部素材必须是效果怪兽）
    # ALL_ARCHETYPE（全部素材必须是某字段怪兽）
    # ALL_ATTRIBUTE（全部素材必须是某属性怪兽）
    # ALL_RACE（全部素材必须是某种族怪兽）
    material_filter_type: str = ""
    filter_value: Optional[str] = None
    applies_to: Optional[List[int]] = None  # 仅适用于哪些 PASSIVE 效果的 id 列表


@dataclass
class MaterialRequirement:
    """P56-FIX-6/28: 素材需求结构
    从素材行（超量/融合/链接/同调）提取结构化召唤起源约束。
    §4.1.2: 供ISD计算使用，不在ICP中生成Effect。
    """
    description: str = ""
    min_count: int = 1
    max_count: int | None = None
    monsters_only: bool = True
    summon_origin_constraints: list[ScopeCondition] = field(default_factory=list)
    # P45新增·spec §4.1.2: composite_specificity（混合素材复合精确度）
    composite_specificity: float | None = None  # 混合素材的复合精确度（瓶颈×compact_penalty），非混合素材为None
    # P45新增·spec §4.1.2: 素材ATK/DEF/等级约束
    atk_min: int | None = None       # 素材ATK下限约束（如"攻击力2500以上"）
    atk_max: int | None = None       # 素材ATK上限约束（如"攻击力1500以下"）
    def_min: int | None = None       # 素材DEF下限约束
    def_max: int | None = None       # 素材DEF上限约束
    # P45新增·spec §4.1.2: 指名素材约束
    named_material: str | None = None              # 指定素材卡名（如"青眼白龙"），复合适配存储第一个精确卡名约束
    named_materials: list[str] = field(default_factory=list)  # 所有指定卡名素材列表
    # P45新增·spec §4.1.2: 场地魔法依赖
    requires_field_spell: bool = False  # 是否需要场地魔法
    extra_constraints: list[str] = field(default_factory=list)  # 字符串型兜底字段（spec §4.1.2: List[str]）
    # P28: 超量素材字段
    rank: int | None = None              # 超量等级（第1捕获组）
    requires_same_level: bool = False    # 超量：要求所有素材同等级（默认True）
    # P28: 通用约束字段（适用于所有素材类型）
    attribute_restriction: str = ""      # 属性约束（如"暗"）
    race_restriction: str = ""           # 种族约束（如"龙族"）
    archetype_restriction: str = ""      # 字段约束（如"六武众"）
    # P28: 等级范围约束（融合/同调素材）
    level_min: int | None = None        # 最小等级（如"5星以上"→5）
    level_max: int | None = None        # 最大等级（如"4星以下"→4）
    # P28: 怪兽卡类型约束（链接/同调）
    required_monster_card_type: MonsterType | None = None
    # P28: 关系约束（链接素材"卡名不同"等）
    relational_constraints: list[RelationalConstraint] = field(default_factory=list)
    # P28: "至少1只必须满足"约束（如"包含「字段」怪兽"）
    at_least_one_must_match: str | None = None  # spec: ScopeCondition | None, 当前parser暂输出str
    # P28: 种族OR种族替代列表（如"昆虫族·植物族怪兽"→[昆虫族, 植物族]）
    race_alternatives: list[str] = field(default_factory=list)
    # P28: 各素材段独立specificity数组（融合素材逐段计算）
    material_specificities: list[float] = field(default_factory=list)
    # P28: 同调素材字段
    requires_tuner: bool = False         # 需要调整怪兽
    requires_non_tuner: bool = False     # 需要调整以外的怪兽
    # P28: 额外卡组素材阶跃惩罚标记
    requires_extra_deck_monster: bool = False
    # P56-FIX-6: 额外卡组素材计数（≥2时 specificity cap 从0.35降至0.20）
    extra_deck_material_count: int = 0  # 额外卡组类型素材的数量（parser暂输出1，待细化）

    # === P45新增·spec §4.1.2 字段名对齐属性 ===
    @property
    def min_monsters(self) -> int:
        """spec §4.1.2: 最少怪兽素材数（min_monsters别名）"""
        return self.min_count

    @min_monsters.setter
    def min_monsters(self, value: int) -> None:
        self.min_count = value

    @property
    def max_monsters(self) -> int | None:
        """spec §4.1.2: 最多怪兽素材数（max_monsters别名）"""
        return self.max_count

    @max_monsters.setter
    def max_monsters(self, value: int | None) -> None:
        self.max_count = value

    @property
    def material_specificity(self) -> float:
        return _compute_material_specificity(self)

    @property
    def specificity(self) -> float:
        """spec §7 P22 alias: material_specificity的简写别名"""
        return self.material_specificity
