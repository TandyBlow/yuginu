# constants.md（由 split_framework.py 从 ygo_card_scoring_framework.md 拆出）

> 来源：原文档对应章节。编号修复见各 Task。

> 本文件为权威常量/schema 集中区（由补充N合并，Phase B 将与主干表裁决去重）。

## 目录

- [补充 2：§3.3 时机窗口乘数完整汇总表 (SCATTER)](#补充-233-时机窗口乘数完整汇总表-scatter)
- [补充 5：ATK/DEF/LEVEL归一化完整代码 (SCATTER)](#补充-5atkdeflevel归一化完整代码-scatter)
- [补充 12：复合coverage折扣系数的统一规则 (AMBIG)](#补充-12复合coverage折扣系数的统一规则-ambig)
- [补充 13：self_excluded 乘数常量集中管理 (AMBIG)](#补充-13self_excluded-乘数常量集中管理-ambig)
- [补充 14：probability_tables.py 完整概率常量 (SCATTER)](#补充-14probability_tablespy-完整概率常量-scatter)

## 补充 2：§3.3 时机窗口乘数完整汇总表 (SCATTER)

框架在 §2.4、§2.4.1、§2.4.0.2、§2.4.0.3、§3.3 等多处零散描述 timing_window_multiplier。以下为完整汇总，可直接作为代码中的查找表：

```python
TIMING_WINDOW_MULTIPLIER: dict[str, float] = {
    # === 主动回合窗口（己方可控制） ===
    "IGNITION": 1.0,                                          # 主要阶段主动发动，完全可控
    "IGNITION_FROM_HAND": 1.0,                                # 手发起动（从手卡特召），不占通召权
    "IGNITION_FROM_PENDULUM_ZONE": 1.0,                       # 从灵摆区自跳
    "ON_ACTIVATION_CONDITIONAL": 1.0,                         # 魔陷主动发动（发动时间可控）

    # === 召唤事件窗口 ===
    "ON_SUMMON": 1.0,                                         # 自己召唤时触发（确定性事件，卡出场即触发）
    "ON_NORMAL_SUMMON": 0.70,                                 # 仅通常召唤时触发（SET除外）
    "ON_SPECIAL_SUMMON": 0.45,                                # 任意特殊召唤触发
    "ON_PENDULUM_SUMMON": 0.35,                               # 灵摆召唤（需凑齐两个刻度）
    "ON_SYNCHRO_SUMMON": 0.40,                                # 同调召唤（需调整+非调整+等级匹配）
    "ON_FUSION_SUMMON": 0.38,                                 # 融合召唤（需融合魔法/效果+素材）
    "ON_XYZ_SUMMON": 0.45,                                    # 超量召唤（需同等级2只以上）
    "ON_LINK_SUMMON": 0.55,                                   # 链接召唤（门槛最低，任意怪兽凑LINK值）
    "ON_RITUAL_SUMMON": 0.30,                                 # 仪式召唤（需特定仪式魔法+素材等级）
    "ON_FLIP_SUMMON": 0.20,                                   # 反转召唤（仅主动反转召唤）
    "ON_FLIP": 0.42,                                          # 经典FLIP触发（反转召唤OR被战斗翻开OR被效果翻开）
    "ON_SPECIAL_SUMMON_ATTEMPT": 0.10,                        # 召唤之际（极窄窗口，召唤成功前）

    # === 离场事件窗口 ===
    "ON_DESTROYED": 0.45,                                     # 被破坏（含战破+效破）
    "ON_BATTLE_DESTROYED": 0.30,                              # 被战斗破坏
    "ON_EFFECT_DESTROYED": 0.35,                              # 被效果破坏
    "ON_SENT_TO_GY": 0.55,                                    # 被送去墓地（非破坏也触发）
    "ON_LEAVE_FIELD": 0.70,                                   # 从场上离开（含全部离场方式）
    "ON_BANISHED": 0.30,                                      # 被除外（泛用）
    "ON_BANISHED_FROM_HAND": 0.22,                            # 从手卡被除外
    "ON_BANISHED_FROM_GY": 0.28,                              # 从墓地被除外
    "ON_BANISHED_FROM_HAND_GY": 0.25,                         # 从手卡·墓地复合除外
    "ON_BANISHED_FROM_FIELD": 0.35,                           # 从场上除外
    "ON_BANISHED_FROM_DECK": 0.10,                            # 从卡组除外（极罕见）
    "ON_TRIBUTED": 0.25,                                      # 被解放
    "ON_RETURNED_TO_HAND": 0.15,                              # 回到手卡
    "ON_RETURNED_TO_DECK": 0.10,                              # 回到卡组
    "ON_USED_AS_MATERIAL": 0.45,                              # 作为素材时触发

    # === 战斗窗口 ===
    "ON_ATTACK_DECLARED": 0.50,                               # 攻击宣言
    "ON_BATTLE_DAMAGE": 0.35,                                 # 给予战斗伤害
    "ON_BATTLE_DESTROYED_OPPONENT_MONSTER": 0.35,            # 战斗破坏对方怪兽（主动触发）
    "ON_DAMAGE_STEP": 0.20,                                   # 伤害步骤（泛用）
    "ON_DAMAGE_STEP_START": 0.25,                             # 伤害步骤开始时
    "ON_DAMAGE_STEP_CALC": 0.10,                              # 伤害计算时（极窄窗口）
    "ON_DAMAGE_STEP_AFTER": 0.30,                             # 伤害计算后
    "ON_DAMAGE_STEP_END": 0.25,                               # 伤害步骤结束时

    # === 对手回合事件窗口（被动） ===
    "ON_OTHER_CARD_ACTIVATE": 0.40,                           # 对方发动卡/效果时
    "ON_TARGETED": 0.30,                                      # 被取对象时（效果对象）
    "ON_CHAIN": 0.25,                                         # 连锁触发（默认CHAIN_LINK_2）
    "ON_EQUIPPED": 0.28,                                      # 被装备时
    "ON_EFFECT_DAMAGE": 0.35,                                 # 受到效果伤害时
    "ON_DETACHED_AS_XYZ_MATERIAL": 0.28,                      # 作为超量素材被取除
    "ON_ATTACHED_AS_XYZ_MATERIAL": 0.20,                      # 成为超量素材

    # === 阶段触发窗口 ===
    "ON_END_PHASE": 0.75,                                     # 结束阶段
    "ON_STANDBY_PHASE": 0.85,                                 # 准备阶段
    "ON_MAIN_PHASE": 0.95,                                    # 主要阶段
    "ON_BATTLE_PHASE": 0.90,                                  # 战斗阶段

    # === 其他 ===
    "ON_DRAW": 0.30,                                          # 抽卡时触发
    "ON_DISCARD": 0.25,                                       # 被丢弃时触发
    "ON_LP_CHANGE": 0.40,                                     # LP变化时触发

    # === 永续/代破（无窗口概念） ===
    "PASSIVE": 1.0,                                           # 永续效果，始终适用
    "PASSIVE_SUBSTITUTE": 1.0,                                # 代破效果，始终适用
    "ON_ANY": 1.0,                                            # 无条件，随时可发动

    # === 回退值 ===
    "UNKNOWN": 0.50,                                          # 未知触发条件，保守估计
}

# 可主动触发修正的触发条件（玩家可选择是否进入该情境）
PROACTIVE_TRIGGER_CONDITIONS = {
    "IGNITION", "IGNITION_FROM_HAND", "IGNITION_FROM_PENDULUM_ZONE",
    "ON_ACTIVATION_CONDITIONAL", "ON_ATTACK_DECLARED",
    "ON_BATTLE_DESTROYED_OPPONENT_MONSTER", "ON_DAMAGE_STEP_START",
    "ON_DAMAGE_STEP_CALC", "ON_DAMAGE_STEP_AFTER", "ON_DAMAGE_STEP_END",
}
PROACTIVE_CORRECTION = 1.5  # 可主动触发修正

def get_effective_timing_window(trigger_condition: str) -> float:
    """计算考虑可主动触发修正后的有效timing_window"""
    base = TIMING_WINDOW_MULTIPLIER.get(trigger_condition, 0.50)
    if trigger_condition in PROACTIVE_TRIGGER_CONDITIONS:
        base *= PROACTIVE_CORRECTION
    return min(base, 1.0)  # 窗口上限为1.0
```

---


## 补充 5：ATK/DEF/LEVEL归一化完整代码 (SCATTER)

```python
# === 5.1 ATK归一化查表 ===

ATK_NORMALIZATION = [
    # (min_atk, max_atk, normalized_value, 说明)
    (3000, None,  3.0,  "终端级打点"),
    (2500, 2999,  2.2,  "上级怪兽标准打点"),
    (2000, 2499,  1.5,  "同等级中上"),
    (1600, 1999,  0.7,  "同等级中等，常见下级基准线"),
    (1400, 1599,  0.50, "同等级中下·上段，可战破1300~1500区间"),
    (1300, 1399,  0.40, "同等级中下·下段，最低安全线"),
    (1100, 1299,  0.30, "同等级较低·上段，战斗中明显脆弱"),
    (1000, 1099,  0.22, "同等级较低·下段，极低ATK"),
    (500,   999,  0.12, "同等级极低，可微量战斗"),
    (0,     499,  0.0,  "完全无力"),
]

def get_atk_normalized(atk: int | None) -> float:
    """根据ATK值返回归一化价值"""
    if atk is None:
        return 0.0  # ATK为"?"
    for min_atk, max_atk, val, _ in ATK_NORMALIZATION:
        if atk >= min_atk and (max_atk is None or atk <= max_atk):
            return val
    return 0.0

# === 5.2 DEF归一化查表 ===

DEF_NORMALIZATION = [
    (2500, None,  2.0,  "铁壁级"),
    (2000, 2499,  1.2,  "坚壁级"),
    (1500, 1999,  0.6,  "中等防御"),
    (1000, 1499,  0.2,  "低防御"),
    (500,   999,  0.05, "极低防御"),
    (0,     499,  0.0,  "完全无防御"),
]

def get_def_normalized(def_val: int | None) -> float:
    if def_val is None:
        return 0.0
    for min_def, max_def, val, _ in DEF_NORMALIZATION:
        if def_val >= min_def and (max_def is None or def_val <= max_def):
            return val
    return 0.0

# === 5.3 LEVEL归一化查表 ===

LEVEL_NORMALIZATION = {
    1:  0.5,   # 独享Lv1专属支援路径
    2:  0.3,   # 低等级，支援少于Lv1
    3:  0.8,
    4:  0.8,   # 最常见素材等级
    5:  0.5,
    6:  0.5,   # 需要1只祭品
    7:  0.4,
    8:  0.4,   # 需要2只祭品
}

def get_level_normalized(level: int | None) -> float:
    if level is None:
        return 0.0
    if level >= 9:
        return 0.2
    return LEVEL_NORMALIZATION.get(level, 0.0)

# === 5.4 同等级ATK/DEF期望中位数 ===

EXPECTED_STATS_BY_LEVEL = {
    1:  (300,  300),
    2:  (800,  700),
    3:  (1200, 1100),
    4:  (1700, 1400),
    5:  (2000, 1700),
    6:  (2200, 1900),
    7:  (2500, 2100),
    8:  (2800, 2500),
    9:  (2900, 2600),
    10: (3200, 2800),
    11: (3500, 3000),
    12: (4000, 3500),
}

def calculate_quality_multiplier(atk: int | None, def_val: int | None, level: int | None) -> float:
    """基于同等级期望偏差的quality修正"""
    if level is None or level not in EXPECTED_STATS_BY_LEVEL:
        return 1.0
    exp_atk, exp_def = EXPECTED_STATS_BY_LEVEL[level]
    
    atk_dev = ((atk or 1500) - exp_atk) / max(exp_atk, 1)
    def_dev = ((def_val or 1500) - exp_def) / max(exp_def, 1)
    
    # ATK权重0.65（攻击表示更频繁），DEF权重0.35
    composite_dev = 0.65 * atk_dev + 0.35 * def_dev
    quality = 1.0 + composite_dev * 0.5
    
    return clamp(quality, 0.6, 1.4)
```

---


## 补充 12：复合coverage折扣系数的统一规则 (AMBIG)

框架多处出现类似 `0.90 × 0.92 × 0.90 = 0.745` 的复合折扣，其中第三个 0.90 被描述为"组合折中系数"。以下统一规则：

```python
def composite_discount(*discounts: float) -> float:
    """
    统一复合折扣计算规则。
    
    规则：
    1. N=1：直接返回该折扣
    2. N=2：两值之积
    3. N≥3：两值之积 × 0.90^(N-2)（每多一个约束，额外折中系数×0.90）
    
    理由："第三个0.90"反映多个条件同时满足的额外门槛——
    当场上同时需要"己方怪兽参战"+"排除自身"+"在伤害步骤"三个条件时，
    其组合概率低于两两独立概率的简单乘积。每个额外约束增加约10%的组合门槛。
    """
    if len(discounts) == 0:
        return 1.0
    if len(discounts) == 1:
        return discounts[0]
    
    result = 1.0
    for d in discounts:
        result *= d
    
    # N-2个额外的折中系数
    for _ in range(len(discounts) - 2):
        result *= 0.90
    
    return result

# 示例：
# composite_discount(0.90, 0.92) → 0.828（2个约束，无额外折中）
# composite_discount(0.90, 0.92, 0.25) → 0.90×0.92×0.25×0.90 = 0.186（3个约束，1个折中）
```

---


## 补充 13：self_excluded 乘数常量集中管理 (AMBIG)

```python
# 触发源层面self_excluded（影响timing_window_multiplier）
TRIGGER_SOURCE_SELF_EXCLUDED_MULTIPLIER = 0.92

# 原子目标层面self_excluded（影响quality_multiplier）  
TARGET_SCOPE_SELF_EXCLUDED_MULTIPLIER = 0.92

# 说明：两值恰好相等的理由：两种排除的语义高度相似——
# "排除自身"意味着在满足条件的候选池中自身不参与，
# 无论此排除作用于触发源还是原子目标，收窄比例相近。
# 若未来需要独立调整（例如触发源排除比目标排除对窗口影响更大），
# 在此处分离常量即可。
```

---


## 补充 14：probability_tables.py 完整概率常量 (SCATTER)

```python
"""
probability_tables.py
所有概率常量和查找表的集中管理。
修改任何概率值时只需改此文件。
"""

# === timing_word 乘数 ===
TIMING_WORD_MULTIPLIER = {
    "IF": 1.0,
    "WHEN": 0.85,
    "AT_THE_MOMENT_OF": 1.0,  # P42-CR-2修正
}

# === Spell Speed 乘数 ===
SPELL_SPEED_MULTIPLIER = {
    0: 1.0,   # 不进入连锁（PASSIVE等）
    1: 1.0,   # SS1通常效果
    2: 1.3,   # SS2速攻/陷阱/Quick Effect
    3: 1.5,   # SS3反击陷阱（更高速，可反制SS2）
}

# === 来源位置乘数（source_location_multiplier） ===
SOURCE_LOCATION_MULTIPLIER = {
    "HAND": 0.8,
    "DECK": 1.6,
    "GY": 1.5,
    "BANISH": 1.4,
    "EXTRA_DECK": 1.6,          # 从额外卡组绕过正规出场
    "EXTRA_DECK_FORMAL": 1.2,   # 正规召唤从额外出场
    "FIELD": 0.9,
}

# === Quality Multiplier（scope收窄 → 质量乘数） ===
QUALITY_MULTIPLIER = {
    "SELF_ONLY": 1.0,           # 仅自身（无范围不确定性）
    "EXACT_NAME": 0.90,         # 精确卡名
    "ARCHETYPE": 0.65,          # 单字段
    "ARCHETYPE_MONSTER": 0.55,  # 字段怪兽（比字段卡更窄）
    "ARCHETYPE_CARD": 0.60,     # 字段卡（含魔陷）
    "RACE": 0.80,               # 单种族
    "ATTRIBUTE": 0.80,          # 单属性
    "LEVEL_EXACT": 0.75,        # 精确等级
    "LEVEL_RANGE": 0.70,        # 等级范围
    "ATK_RANGE": 0.72,          # ATK范围
    "MONSTER_CARD_TYPE_SINGLE": 0.75,  # 单一怪兽卡类型（如仅"融合怪兽"）
    "ABILITY": 0.70,            # 能力标签（如"灵魂" / "调整"）
    "CARD_TYPE": 0.85,          # 卡片类型（怪兽/魔法/陷阱）
    "AND_COMPACT_PENALTY": 0.95, # 双scope AND的折中系数
    "ANY_MONSTER": 1.0,         # 任意怪兽
    "ANY_CARD": 1.0,            # 任意卡
}

# === CompoundTrigger 阶段存活概率 ===
PHASE_SURVIVAL_PROB = {
    "ON_END_PHASE": 0.70,
    "ON_STANDBY_PHASE": 0.85,
    "ON_BATTLE_PHASE": 0.90,
    "ON_MAIN_PHASE": 0.95,
}

# === TriggerConstraint 专用乘数 ===
TRIGGER_CONSTRAINT_MULTIPLIER = {
    "DESTROYED_BY_ARCHETYPE_EFFECT": 0.40,   # 被本家效果破坏
    "FIELD_HAS_SPECIFIC_CARD": 0.60,         # 场上存在特定卡名
    "FIELD_CONDITION": 0.85,                 # 通用场上条件
    "SELF_IN_GY": 0.85,                      # 自身在墓地
    "SELF_IN_BANISH": 0.80,                  # 自身在除外区
    "SELF_IN_MONSTER_ZONE": 0.92,            # 自身在怪兽区
    "SELF_MONSTER_IN_BATTLE": 0.90,          # 己方怪兽参战
    "EXCLUDES_SELF_AS_PARTICIPANT": 0.92,    # 排除自身参战
    "GY_HAS_ARCHETYPE_CARDTYPE": 0.70,       # 墓地有特定字段+卡片类型
    "GENERIC_TRIGGER_CONSTRAINT": 0.85,      # 其他未分类TriggerConstraint的默认折扣
}

# === ATK等级期望中位数（用于quality_multiplier计算） ===
# 已在补充5中定义，此处不再重复

# === MAT/DB概率期望默认值 ===
DEFAULT_HANDTRAP_RATE = 0.30      # 对方起手有手坑的概率（对局内部用）
DEFAULT_BOARD_BREAKER_RATE = 0.25 # 对方有解场卡的概率
ZERO_SELF_RESTRICTION_THRESHOLD = 0.70  # DB零自肃概率期望阈值（P39-6）
```

---

