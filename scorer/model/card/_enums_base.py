"""_enums_base — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
class CardType(Enum):
    MONSTER = auto()
    SPELL = auto()
    TRAP = auto()


class MonsterType(Enum):
    NORMAL = auto()
    EFFECT = auto()
    FUSION = auto()
    SYNCHRO = auto()
    XYZ = auto()
    LINK = auto()
    RITUAL = auto()
    PENDULUM = auto()


class SpellType(Enum):
    NORMAL = auto()
    QUICKPLAY = auto()
    CONTINUOUS = auto()
    EQUIP = auto()
    FIELD = auto()
    RITUAL = auto()


class TrapType(Enum):
    NORMAL = auto()
    CONTINUOUS = auto()
    COUNTER = auto()


class FrequencyRestriction(Enum):
    NO_RESTRICTION = auto()
    ONE_TIME_USE = auto()
    HARD_OPT_CARDNAME = auto()
    HARD_OPT_CARDNAME_VARIANT_LAUNCH = auto()
    HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF = auto()
    HARD_OPT_PER_EFFECT = auto()
    HARD_OPT_PER_EFFECT_SINGLE = auto()
    HARD_OPT_PER_EFFECT_SELECTIVE = auto()  # §2.5: 选择性HARD_OPT（从多个编号中选）
    HARD_OPT_DUEL = auto()                  # §2.5: 决斗中只能使用1次
    CHOOSE_ONE_PER_TURN = auto()
    SOFT_OPT = auto()
    RESOURCE_BOUNDED = auto()
    # P52-FIX-8: 频率乘数显式化
    TWICE_PER_TURN = auto()          # ×1.7
    OPT_OPPONENT_TURN = auto()       # ×1.35
    SOFT_OPT_PER_EFFECT = auto()     # ×1.5
    OR_OUTPUT_ONE_PER_TURN = auto()  # ×1.3
    # P57-FIX-6: 每次进入区域后可N次
    PER_ZONE_ENTRY_ONE_TIME_USE = auto()  # ×1.25
    # P54-FIX-5: 共享OPT（"这个卡名的①②的效果1回合只能有1次使用其中任意1个"）
    SHARED_OPT = auto()              # max聚合模式
    HARD_OPT_PER_EFFECT_VARIANT3 = auto()  # §2.5: 共享OPT变体3（与SHARED_OPT同语义的命名别名）
    # P49-FIX-4: 召唤频率限制（独立于效果频率）
    SUMMON_FREQ_NONE = auto()            # 无召唤频率限制
    SUMMON_FREQ_HARD_OPT_PER_TURN = auto()  # "1回合只能有1次特殊召唤"
    SUMMON_FREQ_HARD_OPT_DUEL = auto()      # "决斗中只能有1次特殊召唤"


class TimingWord(Enum):
    IF = auto()            # 场合
    WHEN = auto()          # 时
    AT_THE_MOMENT_OF = auto()  # 之际
    N_A = auto()


class TargetType(Enum):
    OBJECT = auto()
    NON_OBJECT = auto()
    NOT_APPLICABLE = auto()


class SummonOrigin(Enum):
    RITUAL_SUMMONED = auto()
    FUSION_SUMMONED = auto()
    SYNCHRO_SUMMONED = auto()
    XYZ_SUMMONED = auto()
    LINK_SUMMONED = auto()
    SPECIAL_SUMMONED_FROM_EXTRA = auto()
    NORMAL_SUMMONED = auto()
    SPECIAL_SUMMONED_BY_OWN_RULE = auto()  # P53-ARCH-9: 通过自身SUMMON_RULE特殊召唤
    ANY = auto()


class TargetOwner(Enum):
    """P20修复·DESTROY原子：破坏对象的所有者"""
    OWN = auto()              # 仅破坏自己卡
    OPPONENT = auto()         # 仅破坏对方卡（默认）
    ANY = auto()              # 不区分所有者
    BOTH = auto()             # 双方对称破坏
    SELF = auto()             # 自身（SS_TOKEN等使用）
