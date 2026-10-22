"""_weights — SYN 各组件调参常数集中地（2026-10-02 整理包落地）。

原则：数值一律自原内联字面量逐字搬迁，不得顺手改值；每条注明出处（P-tag/spec 节）
与语义理由。调参改这里，不改组件文件；改值必须留 CHANGELOG 记录。
（R1~R22 角色分表不在本文件——见 _constants.py 的 _CORE_ROLES/_OTHER_ROLE_SCORES。）
"""

# ===== §5.7 聚合公式（_orchestrator.calculate_syn） =====

# 角色分（R9~R22 + 专项加成）进 SYN 主和的权重
ROLE_SCORE_WEIGHT = 0.3
# 字段/卡名协同（trait_synergy）进主和的权重（效果驱动：指名关联+检索+等级变更+稀缺性）
TRAIT_SYNERGY_WEIGHT = 2.0

# P54-FIX: TI/TO 全局 sigmoid 归一化参数（2000卡样本校准；替换组内 min-max——
# min-max 在卡组有 outlier 时压缩其他所有卡的归一化值，能玩 raw TI 1.14 > 垃圾 0.90
# 归一化后反转变 0.58 < 1.21；sigmoid 给绝对值，不受组内分布影响）
# TI_raw 全局分布: p0=0, p25=0, p50=0.57, p75=1.42, p90=2.65, p95=3.18, p99=4.50, max=6.32
TI_NORM_MID = 1.5   # 中点（TI_raw=1.5 → TI_norm=1.5）
TI_NORM_K = 1.5     # 陡峭度（控制过渡带宽）
# TO_raw 全局分布: p0=0, p25=1.44, p50=2.48, p75=2.97, p90=5.54, p95=6.39, p99=7.47, max=15.0
TO_NORM_MID = 3.5
TO_NORM_K = 0.6

# P58重校: 终值 sigmoid（TI/TO ×2.5 移除后 raw SYN 分布下移，mid=1.0 使典型卡
# 映射到 5.0，恢复 §5.7 "基准5"语义）。映射示例: x=-1.83→2.4, 0.97→5.0, 3.4→7.7, 5.5→9.1
SYN_SCALE_MID = 1.0
SYN_SCALE_K = 0.5

# P28-ISSUE-5: 链接怪兽利用自身 LINKED_ZONE 的自协同——每效果上限 0.2（spec §5.7），
# 箭头数达到 3 个时取满（线性 min(arrows/3, 1)）
SELF_LINK_PER_EFFECT_CAP = 0.2
SELF_LINK_ARROW_FULL_AT = 3.0

# ===== TI/TO 共用：人均化（spec §5.2/§5.3 尾部） =====

# 累计分按"卡组内每张其他卡的平均贡献"归一：×8 后封顶 15
PER_CAPITA_SCALE = 8.0
PER_CAPITA_CAP = 15.0

# ===== §5.4 NS 负协同（_ns.py） =====

# C 的自肃 LOCK 封锁 X 的特召/检索类效果（每张冲突卡 +2.0，每卡组对手只计一次）
NS_SELF_LOCK_CONFLICT = 2.0
# C 与 X 的 cost 竞争同一类资源（除外/送墓·丢弃/解放，任一交集 +1.5）
NS_RESOURCE_COMPETITION = 1.5

# ===== §5.3 TO 组件（_to.py） =====

# X 的装备操作触发 C 的 ON_EQUIPPED（每效果组 +0.5）
TO_EQUIP_TRIGGER_BONUS = 0.5
# 自检索闭环：C 检索自身同名卡且 D 中≥2 张——每张额外同名卡价值×15%（上限=原子价值）
TO_SELF_SEARCH_LOOP_RATE = 0.15
# §5.3 P-新: X 特召覆盖 C → 省下出场成本 max(0, 10−C.ISD)；来源位置稀有度系数
TO_SOURCE_RARITY = {"DECK": 1.0, "HAND": 1.0, "EXTRA_DECK": 0.9,
                    "GY": 0.7, "BANISH": 0.7, "FIELD": 0.5}
# （2026-10-02c 用户裁决：间接魔陷白送分 TO_INDIRECT_ST_* 与解场安全
#  TO_MATERIAL_SAFETY_BONUS 已删除，不再保留常数。）
# X 回收调整怪兽：第一层 +0.3；第二层按 D 中同调怪兽价值 min(icp,5)×5% 计调谐价值
TO_RECOVER_TUNER_L1 = 0.3
TO_SYNCHRO_VALUE_RATE = 0.05
TO_SYNCHRO_VALUE_CAP = 5.0
# USE_RESTRICTION 声明限定"仅可作为XX素材"→ TO 贡献 ×0.7（素材中转价值降级）
TO_USE_RESTRICTION_DISCOUNT = 0.7

# ===== §5.6 trait 字段/卡名协同（_trait_core.py / _trait_bonus.py） =====
# 原 _trait_penalty.py（field_cycle / lone_attacker）已删：两项修正的输入
# archetype_overlap_total / tuner_overlap 在 overlap_core 中从未累加，恒为 no-op。

# C 卡名被当作 treat_name 使用：X 文本/卡名涉及该名 +0.6
TRAIT_NAME_REF_BONUS = 0.6
# X 能精确检索 treat_name（EXACT_NAME scope）→ 间接检索到 C：+1.2
TRAIT_EXACT_NAME_SEARCH_BONUS = 1.2
# X 检索 treat_name 所属字段（treated_as_archetypes 交集）→ 间接字段覆盖：+0.3
TRAIT_TREATED_ARCH_INDIRECT_BONUS = 0.3
# LEVEL_CHANGE_SELF 等级对齐：自然等级凑不出、变更后凑出同调目标等级 +0.6；
# 自然/变更均可凑（冗余灵活性）+0.2；LEVEL_CHANGE_OTHER 每张调整/同调/超量受益者 +0.3
LEVEL_ALIGN_KEY_BONUS = 0.6
LEVEL_ALIGN_REDUNDANT_BONUS = 0.2
LEVEL_CHANGE_OTHER_BONUS = 0.3
# P41-12: Spirit 回手短命惩罚
TRAIT_SPIRIT_PENALTY = -0.35
# P38: 普通怪 scarcity 分档（按 D 中同 race/attr/level 组合计数）
SCARCITY_UNIQUE_BONUS = 1.0    # 组合唯一——无可替代的素材身份
SCARCITY_RARE_BONUS = 0.5      # ≤3 张——替代品极少
SCARCITY_UNCOMMON_BONUS = 0.2  # ≤10 张——较常见但有限制
# （2026-10-02c 用户裁决：archetype 引用加分 ARCH_* 与 field_cycle/lone_attacker
#  分档已随“同系列即加分”信号整体删除，不再保留常数。）

# ===== P51-ARCH-5 不对称修正（_synergy_asymmetry.calculate_synergy_asymmetry） =====

# 被动依赖型折扣（按依赖严重度分档）；字段密度可缓解：+min(0.30, 密度×0.6)，封顶 1.0
DEP_SEVERITY_LIGHT_DISCOUNT = 0.85   # severity ≤1
DEP_SEVERITY_MID_DISCOUNT = 0.70     # severity ≤2
DEP_SEVERITY_HEAVY_DISCOUNT = 0.55   # severity ≥3
RISK_MITIGATION_CAP = 0.30
RISK_MITIGATION_RATE = 0.6
# 主动支援型溢价（按 supporter_scope 分档）
SUPPORTER_WIDE_PREMIUM = 1.30        # scope ≥6
SUPPORTER_MID_PREMIUM = 1.20         # scope ≥3
SUPPORTER_NARROW_PREMIUM = 1.10
# 条件型终端：0.5 + 0.5×P(条件满足)
CONDITIONAL_TERMINAL_FLOOR = 0.5

# ===== 补充7 cost 协同（_cost_synergy.py） =====

# cost→TI 桥接传导率：X 被触发效果原始价值 ×20%
COST_CONDUCTION_RATE = 0.20
# P52-ARCH-4: cost_as_effect 卡的 cost 匹配权重提升（"成本即价值"）
COST_AS_EFFECT_WEIGHT = 1.5
# C 与 X 共享字段时 cost 协同加成
COST_ARCHETYPE_BONUS = 1.5
# spec §补充7: cost 协同总分截断
COST_BONUS_CAP = 3.0
# P52-ARCH-1: CostAtom.synergy_rebate ∈ [0, 0.40]——密度 = min(matched/D, 0.5)，
# ×2 归一后 ×0.40 封顶
REBATE_DENSITY_CAP = 0.5
REBATE_DENSITY_SCALE = 2.0
REBATE_MAX = 0.40

# ===== 灵摆刻度协同（_cost_synergy._calc_pendulum_scale_synergy） =====

# 刻度区间对 D 中灵摆怪等级的覆盖率 ×2.0；13−scale 对轴 +0.3；极低(≤2)/极高(≥11)刻度 +0.2
PEND_COVER_RATE = 2.0
PEND_CROSS_SCALE_BONUS = 0.3
PEND_EXTREME_BONUS = 0.2
PEND_BONUS_CAP = 2.5

# ===== reveal 观看代价依赖（_reveal_dependency.py） =====

# COST_REVEAL_WITH_ATTRIBUTE：D 中无该属性队友 → 效果空转 −1.5；
# 有队友 → 每张 +0.15（计至 4 张封顶）；同属性去重
REVEAL_MISSING_PENALTY = -1.5
REVEAL_PER_ALLY_BONUS = 0.15
REVEAL_ALLY_CAP = 4
