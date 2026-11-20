"""eff_costs — EFF 维度(D5)专用常数表

scoring/eff 各模块的全部调参常数集中于此(原内联魔法数,值逐字搬迁)。
调参只改这里;改动任何值都会改变 EFF 分数,改后需跑
`PYTHONHASHSEED=0 python refactor_equiv.py check` 确认漂移是有意的。
"""

# ---- 延迟收益折现(scoring/eff/_delay) ----
DELAY_DISCOUNT_FLAG_THEN_TRIGGER = 0.85   # 应用标记后再触发
DELAY_DISCOUNT_LEGACY_TRIGGER = 0.90      # 遗言类(送墓/破坏/除外/离场/被解放时触发)
DELAY_DISCOUNT_END_PHASE = 0.85           # 结束阶段触发

# ---- 陷阱手卡留存(scoring/eff/_retention) ----
TRAP_RETENTION_BASE = 0.3                 # 基础留存成本
TRAP_RETENTION_DAMAGE_STEP = 0.2          # 伤害步触发→更难找到发动窗
TRAP_RETENTION_BATTLE_PHASE = 0.1         # 战斗阶段触发
TRAP_RETENTION_OPPONENT_TURN = 0.1        # 限对方回合约束
TRAP_RETENTION_COUNTER_MULT = 0.3         # 反击陷阱期待发动率高→留存成本低

# ---- 怪兽手卡留存(scoring/eff/_retention) ----
MONSTER_RETENTION_RITUAL = 0.50
MONSTER_RETENTION_SYNCHRO_FUSION = 0.35
MONSTER_RETENTION_XYZ_PENDULUM = 0.25
MONSTER_RETENTION_LINK = 0.15
MONSTER_RETENTION_SPECIAL_SUMMON = 0.10
MONSTER_RETENTION_WHEN_TIMING = 0.10      # "时"(WHEN)可能卡时点→留存期更长

# ---- 通召祭品成本(scoring/eff/_retention) ----
TRIBUTE_COST_LV10_PLUS = 3.0
TRIBUTE_COST_LV7_9 = 2.0
TRIBUTE_COST_LV5_6 = 1.0
TRIBUTE_SUBSTITUTE_DISCOUNT = 0.5         # 祭品倍化效果→祭品成本减半

# ---- 白板怪兽属性机会成本(scoring/eff/_stat_costs) ----
STAT_OPPORTUNITY_CAP = 0.8
STAT_GAP_ATK_WEIGHT = 0.7
STAT_GAP_DEF_WEIGHT = 0.3
STAT_EXPECT_FALLBACK = (1700, 1400)       # STAT_EXPECT 缺该等级时的期望兜底

# ---- 额外卡组卡位成本(scoring/eff/_stat_costs) ----
# (素材专一度下限, 卡位成本)——按专一度从高到低匹配,低于最低档用 FALLBACK
EXTRA_DECK_SLOT_TIERS = ((0.80, 0.30), (0.60, 0.40), (0.40, 0.50), (0.20, 0.60))
EXTRA_DECK_SLOT_FALLBACK = 0.70
# 额外卡组出场负担 = 素材消耗 + 稀缺位;框架仅给卡位竞争(SLOT_TIERS),此项为代码补齐
EXTRA_DECK_IMPLICIT_COST = 2.5

# ---- calculate_efficiency 分母平加项 ----
BASE_CARD_SLOT_COST = 1.0                 # 基础卡位机会成本
ONE_TIME_USE_COST = 0.5                   # 效果一次性使用
LOCK_PENALTY_CAP = 3.0                    # 自肃锁惩罚封顶
NAMED_SLOT_COST_PER_NAME = 0.5            # 每个被指名的他卡名占位成本
NAMED_SLOT_COST_CAP = 3.0
TOTAL_COST_FLOOR = 0.1                    # 防除零下限

# ---- 固有自召召唤资源成本(scoring/eff/_summon_rule) ----
# 指名代价 0 供给为"付不起"→ 死卡闸门归零收益(EFF 恒 0),不在此计价
SUMMON_RULE_BANISH_NAMED_DECK_1 = 3.5     # 指名卡在 D 中恰 1 张
SUMMON_RULE_BANISH_NAMED_DECK_2PLUS = 2.0
SUMMON_RULE_SEND_GY_FROM_HAND = 2.0
SUMMON_RULE_BANISH_OWN_GY = 1.5
SUMMON_RULE_TRIBUTE = 1.0

# ---- 输出映射 ----
EFF_RATIO_MULTIPLIER = 2.0                # EFF = 净收益/总成本 × 该值,clamp 0~10
