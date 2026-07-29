"""_spec — 由 atom_catalog.py 拆出"""


from dataclasses import dataclass, field

@dataclass
class AtomSpec:
    """原子效果规格定义"""
    type: str                             # 原子类型名
    base_value: float                     # 基准价值
    category: str = ""                    # 分类: removal/summon/draw/search/protection/lock/lp/stat/misc
    produces_events: list[str] = field(default_factory=list)  # 产生的事件（用于SYN TI/TO链）
    # P52-FIX-2: LP_DAMAGE按伤害量分段因子（用于ATOM_BASE_VALUES扩展列）
    damage_amount_factor: float | None = None  # 非LP_DAMAGE类型为None，LP_DAMAGE类型为分段缩放因子


# ===== 主注册表 =====
# 在此添加新效果类型：一行定义，三处（base_value / event mapping）自动生效
