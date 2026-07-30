"""_enums_field — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
class TriggerSubject(Enum):
    """P56-ARCH-2: 触发效果主语分类器"""
    OPPONENT = auto()         # "对方"
    SELF_OR_OPPONENT = auto() # "自己·对方"或"双方"
    OTHER = auto()            # "其他卡"、"另外的"
    SELF_ONLY = auto()        # "自己"或无标记者


class ActivationSource(Enum):
    """P57-ARCH-1/P49-FIX-1: 效果发动源位置"""
    FIELD = auto()
    HAND = auto()
    GY = auto()
    BANISH = auto()
    EXTRA_DECK = auto()
    PENDULUM_ZONE = auto()
    MONSTER_TEXT = auto()     # 怪兽效果文本
    PENDULUM_TEXT = auto()    # 灵摆效果文本
    SELF_LOCK_EXTRACTED = auto()


class EffectSourceZone(Enum):
    """分区域频率限制的键类型：灵摆怪兽的灵摆效果 vs 怪兽效果"""
    PENDULUM_ZONE = auto()   # 灵摆效果的频率限制
    MONSTER_ZONE = auto()    # 怪兽效果的频率限制


class LinkState(Enum):
    """P55-ARCH-1: LINK_STATE卡片状态条件"""
    LINKED = auto()           # 连接状态
    MUTUAL_LINKED = auto()    # 互相连接状态
    EXTRA_LINKED = auto()     # 额外连接状态
    NOT_LINKED = auto()       # 非连接状态


class GeminiState(Enum):
    """P45: 二重怪兽当前状态"""
    NORMAL_STATE = auto()    # 视为通常怪兽
    EFFECT_STATE = auto()    # 再度召唤后获得效果


class SummonOriginScope(Enum):
    """P56-ARCH-1: SUMMON_ORIGIN素材约束"""
    FROM_EXTRA_DECK = auto()
    FROM_HAND = auto()
    FROM_GY = auto()
    FROM_BANISH = auto()
    FROM_MAIN_DECK = auto()
    RITUAL_SUMMONED = auto()


class DeckbuildingFeasibility(Enum):
    """P50-ARCH-2: 卡组建设可行性评级"""
    IMPOSSIBLE = auto()              # D中缺关键卡→不可用
    HEAVILY_CONSTRAINED = auto()     # 需大量卡位投入
    MODERATELY_CONSTRAINED = auto()  # 需要适度投入
    UNCONSTRAINED = auto()           # 无额外约束


class RelationalConstraintType(Enum):
    """P56-FIX-6: 素材间关系性约束类型"""
    RELATION_SAME_RACE = auto()           # 种族相同
    RELATION_DIFFERENT_ATTRIBUTE = auto() # 属性不同
    RELATION_SAME_ATTRIBUTE = auto()      # 属性相同
    RELATION_DIFFERENT_RACE = auto()      # 种族不同
    RELATION_DIFFERENT_NAME = auto()     # 卡名不同（link素材"卡名不同"）
    RELATION_SAME_LEVEL = auto()          # 等级相同
    RELATION_LEVEL_SUM_EQ = auto()        # 等级合计 = X
    RELATION_LEVEL_SUM_GE = auto()        # 等级合计 ≥ X
    RELATION_LEVEL_SUM_LE = auto()        # 等级合计 ≤ X
    RELATION_ATK_SUM_GE = auto()          # 攻击力合计 ≥ X


class ReturnPosition(Enum):
    """P56-FIX-2: RETURN_TO_DECK位置子类型"""
    TOP = auto()     # 回卡组最上面 → ×0.75
    BOTTOM = auto()  # 回卡组最下面 → ×0.45
    RANDOM = auto()  # 随机洗回 → ×0.60


class TriggerRelation(Enum):
    """P47 §2.4.3: AlternativeTrigger 的关系类型"""
    OR = auto()   # 事件A的场合或者事件B的场合
    AND = auto()  # 事件A的场合并且事件B的场合


class RestrictionDuration(Enum):
    """P28: USE_RESTRICTION 使用限制的时效维度"""
    PERMANENT = auto()                # 永久性使用限制（全额惩罚）
    THIS_TURN = auto()                # 仅当前回合生效（×0.35）
    WHILE_ON_FIELD = auto()           # 只在场上时受限（×0.60）
    WHILE_ON_FIELD_THIS_TURN = auto() # 场上+当回合双重限制（×0.25）


class BattlePosition(Enum):
    """特殊召唤时的初始表示形式"""
    FACEUP_ATTACK = auto()      # 表侧攻击表示
    FACEUP_DEFENSE = auto()     # 表侧守备表示
    FACEDOWN_DEFENSE = auto()   # 里侧守备表示
    ANY_DEFENSE = auto()        # 守备表示（含表侧+里侧），P35新增


class Rider(Enum):
    """原子效果附加修饰器"""
    RIDER_IGNORE_SUMMON_COND = auto()      # 无视召唤条件
    RIDER_BANISH_ON_LEAVE = auto()         # 离场时除外
    RIDER_DESTROY_ON_LEAVE = auto()        # 离场时破坏
    RIDER_CANNOT_DIRECT_ATTACK = auto()    # 不能直接攻击
    RIDER_CANNOT_ATTACK = auto()           # 不能攻击
    RIDER_CONDITIONAL_LEAVE_MODIFY = auto()  # 条件性离场修改：前置条件满足时将"送墓"替换为"除外/回卡组/回手"


class MaterialConditionType(Enum):
    """素材条件类型"""
    HAS_SPECIFIC_MATERIAL = auto()  # 有特定卡作为素材


class ThresholdSource(Enum):
    """P20修复·新增: ●子弹条件分支的阈值来源类型"""
    PRECEDING_DESTROY_COUNT = auto()          # 前段破坏数量
    PRECEDING_SPECIAL_SUMMON_COUNT = auto()   # 前段特殊召唤数量
    PRECEDING_SENT_TO_GY_COUNT = auto()       # 前段送去墓地数量
    PRECEDING_COUNT = auto()                  # 默认通用前段数量


class MetaEffectType(Enum):
    """P54-ARCH-1/P57-FIX-3: 元效果类型"""
    META_SPELL_SPEED_UPGRADE = auto()       # 升级友方效果spell_speed
    META_SPELL_SPEED_DOWNGRADE = auto()     # 将友方效果spell_speed降级（§2.3.2.1）
    META_ACTIVATION_TIMING_EXPAND = auto()  # 扩展时间窗口
    META_PROTECTION_GRANT = auto()          # 赋予抗性/免疫
    META_NEGATION_IMMUNITY_GRANT = auto()   # 赋予效果无效化免疫（§2.3.2.1）
    META_ATK_DEF_AURA = auto()              # 光环ATK/DEF
    META_COUNTER_PROTECTION = auto()        # P57-FIX-3: 通过反制主动保护队友


class LockTiming(Enum):
    """§4.3: 自肃时间窗口类型"""
    POST_ACTIVATION = auto()  # "这个效果的发动后"——发动后开始生效
    TURN_LOCK = auto()        # "发动的回合"/"这个回合"——全局回合锁定
    IMMEDIATE = auto()        # 立即生效，无法先做其他操作
