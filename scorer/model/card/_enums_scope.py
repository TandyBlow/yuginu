"""_enums_scope — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
class ScopeConditionType(Enum):
    """§3.1: scope条件类型枚举"""
    SELF_ONLY = auto()
    EXACT_NAME = auto()
    ARCHETYPE = auto()
    ARCHETYPE_MONSTER = auto()
    ARCHETYPE_CARD = auto()
    RACE = auto()
    ATTRIBUTE = auto()
    LEVEL_EXACT = auto()
    LEVEL = LEVEL_EXACT               # spec别名：LEVEL（文档§3.1 步骤3）
    SUMMON_TYPE = auto()           # §3.1: 召唤类型约束（如通常召唤/特殊召唤/翻转召唤等）
    LEVEL_RANGE = auto()
    ATK_RANGE = auto()
    DEF_RANGE = auto()               # P52: 守备力范围约束（文档§3.1 DEF_RANGE）
    MONSTER_CARD_TYPE_SINGLE = auto()
    MONSTER_CARD_TYPE = MONSTER_CARD_TYPE_SINGLE  # spec别名（文档§3.1 步骤6）
    ABILITY = auto()
    CARD_TYPE = auto()
    ANY_MONSTER = auto()
    ANY_CARD = auto()
    LINK_STATE = auto()
    LINKED_ZONE = auto()
    LINK_ARROW_POINTS_TO = auto()
    SAME_COLUMN = auto()          # P55-ARCH-3: 相同纵列（'和这张卡相同纵列'）
    ADJACENT_ZONE = auto()        # P55-ARCH-3: 相邻区域（'相邻区域'）
    SPATIAL = auto()
    SUMMON_ORIGIN = auto()
    BATTLE_POSITION = auto()
    CONTROL = auto()
    LOCATION = auto()
    ZONE = auto()                    # P52: 区域类型（MAIN_MONSTER_ZONE / EXTRA_MONSTER_ZONE等）
    BATTLE_REFERENCE = auto()
    CHAIN_REFERENCE = auto()         # P52: 连锁上下文指代（TRIGGERING_EFFECT / PREVIOUS_CHAIN_LINK）
    NAME_CONTAINS = auto()


class AmplificationConditionType(Enum):
    """P55-ARCH-4/P52新增: 效果增强条件类型枚举
    用于ConditionalEffectAmplification的条件分类。
    """
    OPPONENT_HAS_LINKED_MONSTER = auto()  # 对方场上有连接状态的怪兽
    SELF_HAS_LINKED_MONSTER = auto()      # 自己场上有连接状态的怪兽
    SELF_GY_HAS_ARCHETYPE = auto()        # 自己墓地有特定种族/属性
    FIELD_HAS_SPECIFIC_CARD = auto()      # 场上有特定卡
    LP_COMPARE = auto()                   # LP比较（自己基本分比对方少）
    OPPONENT_CONDITION = auto()           # 通用对方条件
    SELF_GY_CONDITION = auto()            # 通用自己墓地条件
    LP_CONDITION = auto()                 # 通用LP条件
    MATERIAL_CONDITION = auto()           # 素材条件增强


class CausalRole(Enum):
    """P51-ARCH-5: 因果角色枚举
    卡片在字段体系中的功能角色分类，用于字段协同不对称计算。
    """
    PASSIVE_DEPENDENT = auto()      # 被动依赖型——需要字段队友在场才能工作
    ACTIVE_SUPPORTER = auto()       # 主动贡献型——为字段队友提供支援
    CONDITIONAL_TERMINAL = auto()   # 条件性终端——需要条件满足才能发挥完整功能
    SELF_SUFFICIENT = auto()        # 自足型——有self_enabling_chain_bonus
    NEUTRAL = auto()                # 中性——无显著依赖/贡献


class RoleType(Enum):
    """§5.5: 角色类型枚举
    卡片在卡组体系中的功能角色分类
    """
    R0_GENERIC = auto()             # 通用/无特殊角色
    R1_STARTER = auto()             # 启动点（自身展开起点）
    R2_PROTECTOR = auto()           # 自身保护型
    R3_SEARCHER = auto()            # 检索件
    R4_EXTENDER = auto()            # 展开延伸件
    R5_REMOVAL = auto()             # 去除件
    R6_NEGATE = auto()              # 无效/阻抗件
    R7_LOCK = auto()                # 封锁件
    R8_RECOVERY = auto()            # 回收件
    R9_FLOATER = auto()             # 浮游客（被破坏后触发）
    R10_FINISHER = auto()           # 终结者/OTK件
    R11_HANDTRAP = auto()           # 手坑
    R12_BOARDBREAKER = auto()       # 解场件
    R13_ENGINE_REQUIREMENT = auto() # 引擎必需品（指名卡依赖）
    R14_TOOLBOX = auto()            # 工具箱/万能件
    R15_END_BOARD = auto()          # 终端/压制件
    R16_COMBO_PIECE = auto()        # 组合件
    R17_RESOURCE_GENERATOR = auto() # 资源产生件
    R18_DISRUPTION = auto()         # 干扰件
    R19_SETUP = auto()              # 铺垫/准备件
    R20_GENERIC_MATERIAL_FODDER = auto()  # 被动素材件
    R21_SACRIFICE_OUTLET = auto()   # P52-FIX-6: 永续魔陷牺牲引擎
    R22_SELF_SACRIFICING_PROTECTOR = auto()  # P57-FIX-4: 自毁型保护者


# ===== ScopeCondition输入格式兼容函数 =====
