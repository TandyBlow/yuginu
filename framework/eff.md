# eff.md（由 split_framework.py 从 ygo_card_scoring_framework.md 拆出）

> 来源：原文档对应章节。编号修复见各 Task。

## 目录

- [七、D₅：性价比（Efficiency, EFF）](#七d₅性价比efficiency-eff)

## 七、D₅：性价比（Efficiency, EFF）

```
# ⚠️ 2026-08-14 归属修订（decisions.md「cost 归属重迁移·修订」）：cost 已从 ICP 移出——
# ICP_raw 是纯动作价值（不扣 cost）；cost 卡差在此进分子；availability 归 EFF 分子闸门（_has_unpayable_cost）。
# 因此不再需要「剔除 ICP 中已扣的 cost」这一步。

# cost 卡差 = Σ _calculate_cost_penalty(cost)（去 availability 因子，有符号，多为负）
cost_advantage = Σ(cost 卡差)   # 见 scoring/icp/_cost.py:_sum_cost_card_advantage

# === 2026-08-17 修订（用户模型·赚卡差）：从卡组送墓/除外类cost 不走本表 ===
# 适用：COST_SEND_TO_GY / COST_BANISH / COST_BANISH_FROM_DECK_NAMED 且 source_location=DECK
#   （parser cost_extractor 对"从卡组…送去墓地/除外"填 source_location=DECK；_deck_named.py 管指名除外）。
# cost 卡差 = +1.0（卡组候选卡中有带"在墓地/除外发动"效果者）或 -1.0（皆无）——见 _deck_cost_earn.py。
#   候选 = 卡组中匹配 cost scope 的卡（identity 约束 AND 语义，排除自身同名）；
#   墓地/除外效果判据 = 触发条件族 CONDITIONAL_IGNITION_FROM_{GY,HAND_GY,BANISH} / ON_SENT_TO_GY /
#   ON_BANISHED / ON_DESTROYED 等遗言浮游。
# 无候选卡 → availability 0 → 死卡（_has_unpayable_cost 归零，非 -1）。
# 手卡/场上来源的 cost 不套此规则，仍走下方本表负值。

raw_benefit = ICP_raw + cost_advantage   # 净卡差（动作价值 + cost 卡差）

# === 2026-08-14：cost 供不起 → 效果归零（_has_unpayable_cost 收益闸门）===
# 供不起 ≠ 成本更大，供不起 = 效果发不出来 = 价值归零。
# 若 C 存在 deckbuilding_availability == 0 的 cost（指名/带 scope cost 在 D 中缺席），
# raw_benefit_base = 0 → EFF = 0（死卡）。其余 cost（解析期 ≥0.33）不受影响。
# === 2026-10-02：固有自召指名代价入同一闸门 ===
# INHERENT_SUMMON_COST payload 的 banish_deck_named 指名卡在 D 中 0 张
# （_inherent_summon_unpayable）→ 同样 raw_benefit_base = 0。
# 原 0 张档分母 +5 罚款废止（死卡分母无意义）；send_to_gy_from_hand 未存卡名、查不了
# D 供给，仍按档计价（已知局限，见 _summon_rule._inherent_summon_unpayable docstring）。
if _has_unpayable_cost(C) or _inherent_summon_unpayable(C, D):
    raw_benefit_base = 0.0

# 以下成本在分母中体现（ICP 未覆盖的）：
#   - 自肃惩罚（lock_penalty_normalized）
#   - 基础卡位机会成本（1 张卡位）
#   - summon_rule_cost / 留存成本 / 祭品成本 / stat/额外卡组卡位 等（见下方）

# === 延迟收益折现（P13修复）===
# 当卡片的主要正收益来自延迟效果（如遗言/复合延迟触发/结束阶段触发），
# 其收益的实际价值低于立即生效的效果。引入延迟折现因子：
delay_discount = 1.0
for each effect in parsed_C.effects:
    if effect.trigger_condition == AUTO_APPLY_FLAG_THEN_TRIGGER:
        delay_discount = min(delay_discount, 0.85)  # 延迟1回合触发
    if effect.trigger_condition in {ON_SENT_TO_GY, ON_DESTROYED, ON_BANISHED, ON_LEAVE_FIELD, ON_TRIBUTED}:
        # 遗言类触发：需要等待离场事件发生
        delay_discount = min(delay_discount, 0.90)  # 轻微折扣
    if effect.trigger_condition == ON_END_PHASE and effect 的触发需要前置事件（如送墓标记）:
        delay_discount = min(delay_discount, 0.85)

raw_benefit *= delay_discount  # 对包含延迟收益的卡的整体收益打折

raw_cost = 1  # 基础机会成本（1 张卡位）
    # === 2026-08-14：conditional_cost_penalty（P52-FIX-5）已移除 ===
    # availability 归 EFF 分子闸门（_has_unpayable_cost），cost 卡差已进分子，
    # EFF 分母不再重复计。旧式 conditional_cost_penalty = Σ(base × (1 - availability_factor)) 废止。
    # === P50-FIX-4·summon_rule_cost（INHERENT_SUMMON的成本参与EFF计算）===
    # 2026-08-13 迁移：原写 SUMMON_RULE，但含资源消耗的召唤句（如"从手卡·卡组把1只
    # 「究极宝玉神 虹龙」除外"）属 Type 2 INHERENT_SUMMON（Type 1 SUMMON_RULE 纯限制
    # 无 cost）。其cost纳入EFF分母，反映"出场代价"
    + (calculate_summon_rule_cost(C, D) if C有INHERENT_SUMMON且含资源成本 else 0)
    + lock_penalty_normalized  # 来自 4.3 的自肃惩罚，归一化到 0~3
    + (0.5 if C.is_one_time_use else 0)  # 一次性使用机会成本
    + trap_retention_cost  # 陷阱卡手卡留存成本（见下）
    + monster_hand_retention_cost  # 怪兽手卡留存成本（P17修复，见下）
    # === P37新增·显式祭品成本 ===
    + tribute_cost_for_normal_summon  # 通常召唤所需的祭品成本（见下）
    # === P40新增·通常怪兽stat_opportunity_cost（P40-2修复·EFF区分度）===
    # Lv1~4通常怪兽的raw_cost恒为2.0（1卡位+1通召权），导致EFF与ICP值完全共线。
    # 此修复引入"stat机会成本"——用同一张卡位和通召权召唤500 ATK的怪兽，
    # 机会成本远高于召唤2000 ATK的怪兽（这笔通召权"本可以"用于更强者）。
    # 仅对通常怪兽生效（效果怪兽有效果加分，不适用此惩罚）。
    + (calculate_stat_opportunity_cost(C) if C.monster_type == NORMAL and C.level <= 4 else 0)
    # === 额外卡组卡位成本（P22修复·泛用性分化）===
    # 额外卡组上限 15 张，每个卡位竞争激烈。主卡组上限 40~60 张（1额外卡位≈2.5主卡位）
    # P22修复：根据素材泛用性区分卡位成本——泛用额外怪兽（多卡组可用）的机会成本低于专用件
    + (calculate_extra_deck_slot_cost(C) if C.card_type == MONSTER and C.monster_type in {FUSION, SYNCHRO, XYZ, LINK} and C 作为额外卡组怪兽投入 else 0)

```

**conditional_cost_penalty计算函数（P52新增·FIX-5）**：
```python
def calculate_conditional_cost_penalty(C, D):
    """
    计算cost动作的"条件可实现性惩罚"——反映成本不是随时可支付的额外经济代价。
    对cost_effective乘以(1 - availability_factor)后求和，加入EFF分母。
    
    板块轰击者示例：cost是送永续魔陷，availability_factor取决于D中永续魔陷密度。
    若D中仅2张永续魔陷→availability≈0.35→conditional_cost_penalty≈2.0×(1-0.35)=1.3。
    EFF分母增加1.3，正确反映"需前置条件的成本比无条件成本更贵"的经济事实。
    """
    total_penalty = 0.0
    for each effect in C.effects:
        for each cost_atom in effect.costs:
            base_cost = abs(cost_atom.value)  # 取绝对值（cost_atom.value为负数）
            
            # 获取availability_factor
            availability = cost_atom.availability_factor
            if availability is None:
                # 从scope_constraints估算
                availability = estimate_cost_availability(cost_atom, D)
            
            # 条件性惩罚：成本×(不出现在场的概率)
            conditional_penalty = base_cost * (1.0 - availability)
            
            # synergy_rebate折扣：若成本可触发TI价值（§5.2 cost TI bridge）
            synergy_rebate = cost_atom.synergy_rebate if cost_atom.synergy_rebate else 0.0
            conditional_penalty *= (1.0 - synergy_rebate * 0.5)  # synergy减轻50%的条件惩罚
            
            total_penalty += conditional_penalty
    
    return total_penalty

def estimate_cost_availability(cost_atom, D):
    """从scope_constraints估算成本目标的可得性"""
    if cost_atom.scope_constraints is None or len(cost_atom.scope_constraints) == 0:
        # 无scope约束→总是可支付（如COST_DISCARD：只要手上有卡→availability=1.0）
        return 1.0
    
    # 对每个scope条件估算场上存在概率
    availability = 1.0
    for scope in cost_atom.scope_constraints:
        scope_availability = estimate_scope_field_availability(scope, D)
        availability *= scope_availability
    
    # 示例：表侧永续魔陷+自己场上→0.6×0.9=0.54
    # 若D中永续魔陷密度高→上调至0.80
    if cost_atom.type == COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY:
        continuous_count = count_cards_by_type(D, [CONTINUOUS_SPELL, CONTINUOUS_TRAP])
        if continuous_count >= 7:
            availability = min(0.95, availability * 1.5)
        elif continuous_count >= 4:
            availability = min(0.90, availability * 1.3)
    
    return min(0.95, max(0.10, availability))
```

**额外卡组卡位成本计算函数（P22新增）**：
```
def calculate_extra_deck_slot_cost(C):
    """根据素材泛用性区分额外卡组卡位成本"""
    spec = C.material_requirement.specificity if C.material_requirement else 0.5
    
    # 泛用性等级判定
    if spec >= 0.80:
        # 极高泛用（任意怪兽×N，如"怪兽2只"的 Link-2）→ 多卡组可带，卡位竞争压力小
        slot_cost = 0.30
    elif spec >= 0.60:
        # 高泛用（轻度约束，如"卡名不同的怪兽2只"、"效果怪兽2只"）→ 多数卡组可带
        slot_cost = 0.40
    elif spec >= 0.40:
        # 中等泛用（种族/属性约束，如"龙族怪兽2只"）→ 同类卡组可带
        slot_cost = 0.50
    elif spec >= 0.20:
        # 低泛用（字段约束，如"「梦幻崩影」怪兽2只"）→ 仅特定字段卡组可带
        slot_cost = 0.60
    else:
        # 极低泛用（精确卡名+其他苛刻约束）→ 几乎仅此卡组能用
        slot_cost = 0.70
    
    return slot_cost

**stat_opportunity_cost（P40-2新增·EFF区分度修复）**：

Lv1~4通常怪兽在EFF维度中的统一raw_cost=2.0导致性价比评分与ICP完全共线——
"基因狼人"(ATK 2000)和"白骨"(ATK 300)在EFF上获得相同的2.0分母，
但实际上前者"更值"：用同样的通召权+卡位换来更高战力。

此因子通过量化"ATK低于同等级期望的程度"来差异化机会成本：

```
def calculate_stat_opportunity_cost(C):
    """计算通常怪兽的stat机会成本——用低ATK怪兽占通召权的机会损失"""
    if C.monster_type != NORMAL:
        return 0.0
    
    # 从 §3.2.1 X 的统计基线获取同等级期望ATK
    expected_atk = expected_ATK_for_level.get(C.level, 1700)
    expected_def = expected_DEF_for_level.get(C.level, 1400)
    
    # ATK偏离度（负值=低于期望，代表机会成本）
    atk_gap = max(0, expected_atk - C.atk) / max(expected_atk, 1)
    # DEF偏离度（负值=低于期望）
    def_gap = max(0, expected_def - C.def) / max(expected_def, 1)
    
    # 加权综合机会成本（ATK权重0.7·DEF权重0.3，因攻击表示更常见）
    composite_gap = 0.7 * atk_gap + 0.3 * def_gap
    
    # 映射到0~0.8的额外cost（上限防止极端惩罚）
    stat_opportunity_cost = min(0.8, composite_gap * 1.0)
    
    return stat_opportunity_cost
```

**「杀人蜂」P40示例**：ATK 1200 / DEF 1000 / Lv4，期望ATK=1700/DEF=1400：
- atk_gap = (1700-1200)/1700 = 0.294
- def_gap = (1400-1000)/1400 = 0.286
- composite_gap = 0.7×0.294 + 0.3×0.286 = 0.291
- stat_opportunity_cost = 0.291
- raw_cost = 2.0 + 0.291 = 2.291（旧版=2.0）
- EFF = clamp(3.942 / 2.291 × 2, 0, 10) = 3.44（旧版=3.942）
- → EFF与ICP产生区分度（3.44 vs 3.94），反映"用通召权召1200不如召1700"的机会成本

**「基因狼人」示例**：ATK 2000 / DEF 100 / Lv4，期望ATK=1700/DEF=1400：
- atk_gap = max(0, 1700-2000)/1700 = 0（高于期望，无机会成本）
- def_gap = (1400-100)/1400 = 0.929
- composite_gap = 0.7×0 + 0.3×0.929 = 0.279
- stat_opportunity_cost = 0.279
- raw_cost = 2.0 + 0.279 = 2.279
- 尽管DEF极低，但ATK超期望→机会成本主要由DEF拖累，EFF仍略低于ICP

**设计说明**：(1) 仅对通常怪兽生效——效果怪兽有效果加分，其"值不值得带"由效果价值主导；(2) 上限0.8防止Lv1/0 ATK怪兽被极端惩罚（如"白骨"ATK 300→gap=0.824→clamp→0.8，EFF仍能保持非零）；(3) 与ISD的low_value_discount（§4.1.1）互补——ISD回答"能不能出"，EFF回答"值不值得出"。

**tribute_cost_for_normal_summon（P37新增·通常怪兽覆盖修复）**：

祭品成本是显式的资源消耗——用于通常召唤的祭品怪兽是 D 中的另一张卡，消耗它是实实在在的资源损失。此成本独立于 ISD（ISD 衡量"能否出场"，EFF 衡量"出场代价与收益比"）：

```
tribute_cost_for_normal_summon = 0
# 判据（现场推导，不依赖Card字段）：怪兽 且 非仪式/融合/同调/超量/链接 且 Lv5+ 且 无自跳效果
#   （IGNITION_FROM_HAND 触发 / SS_SELF_* 原子 → 可自身特召出场，不依赖祭品通召）
if C.card_type == MONSTER and C.monster_type not in {RITUAL, FUSION, SYNCHRO, XYZ, LINK}:
    if C 含 IGNITION_FROM_HAND 触发 或 C 含 SS_SELF_* 原子:
        tribute_cost_for_normal_summon = 0    # 可自跳出场，无祭品负担
    elif C.level >= 10:
        tribute_cost_for_normal_summon = 3.0  # 需要 3 只祭品（神属性）
    elif C.level >= 7:
        tribute_cost_for_normal_summon = 2.0  # 需要 2 只祭品
    elif C.level >= 5:
        tribute_cost_for_normal_summon = 1.0  # 需要 1 只祭品
    else:
        tribute_cost_for_normal_summon = 0    # Lv1~4，无需祭品

    # 若有祭品倍化效果（USE_FACILITATION / TRIBUTE_SUBSTITUTE_DOUBLE）→ 成本减半
    if C 有 TRIBUTE_SUBSTITUTE_DOUBLE 原子:
        tribute_cost_for_normal_summon *= 0.5
```

对「逆转之女神」(Lv6)：tribute_cost_for_normal_summon = 1.0
raw_cost = 1(卡位) + 1(通召权) + 1.0(祭品成本) = 3.0
EFF = clamp(raw_benefit / 3.0 × 2, 0, 10)

EFF = clamp(raw_benefit / max(raw_cost, 0.1) × 2, 0, 10)
```

分母 + 0.1 防除零。

**P50-FIX-4·calculate_summon_rule_cost（SUMMON_RULE成本函数）**：
```
def calculate_summon_rule_cost(C, D):
    """计算SUMMON_RULE中资源消耗的EFF成本。与cost_atom体系并轨。"""
    cost = 0.0
    sr_text = extract_summon_rule_text(C)
    # 模式1："从手卡·卡组把1只「XX」除外"→COST_BANISH_FROM_DECK_NAMED
    # 2026-10-02 跟代码：0 张档 +5.0 废止——0 张为付不起，走 _inherent_summon_unpayable
    # 死卡闸门（收益归零，EFF 恒 0），分母不再计价；payload 已由 parser 语义化为
    # INHERENT_SUMMON_COST 原子，不再原文扫描。
    if re.search(r'从(?:手卡·卡组|卡组)把(\d+)只「([^」]+)」除外', sr_text):
        card_name = re.search(r'「([^」]+)」', sr_text).group(1)
        target_count = sum(1 for card in D if card.name == card_name)
        if target_count == 1: cost += 3.5  # 永久损失唯一一张
        elif target_count >= 2: cost += 2.0  # 有备份——成本降低
    # 模式2："从手卡把1只「XX」送去墓地"
    if re.search(r'从手卡把(\d+)只「([^」]+)」送去墓地', sr_text):
        cost += 2.0
    # 模式3："把自己墓地X只「XX」除外"
    if re.search(r'把自己墓地的.{0,10}「([^」]+)」除外', sr_text):
        cost += 1.5
    return cost
```

**trap_retention_cost（陷阱卡手卡留存成本）定义**：

```
trap_retention_cost = 0
if C.card_type == TRAP:
    # 基础留存成本：陷阱卡不能立即生效，需盖放一回合（占用1手卡+1魔陷区）
    trap_retention_cost = 0.3
    
    # 若陷阱卡发动窗口极窄（如 ON_DAMAGE_STEP），留存期更长，不确定性更大
    if C.trigger_condition == ON_DAMAGE_STEP:
        trap_retention_cost += 0.2
    if C.trigger_condition == ON_BATTLE_PHASE:
        trap_retention_cost += 0.1
    
    # 若陷阱卡有 OPPONENT_TURN 约束，留存窗口跨越我方回合结束+对方回合前半部分
    if C 有 trigger_constraint == OPPONENT_TURN:
        trap_retention_cost += 0.1
    
    # 若陷阱卡为反击陷阱（spell_speed=3），可连锁对方旋风等去除卡发动，留存成本低
    if C.trap_type == COUNTER:
        trap_retention_cost *= 0.3
    
    # 若陷阱卡有"可以从手卡发动"，不留存期，成本归零
    if C 有"可以从手卡发动":
        trap_retention_cost = 0
```

**monster_hand_retention_cost（怪兽手卡留存成本，P17修复）定义**：

事件触发型怪兽卡在手卡等待触发窗口期间有隐性留存成本——占用一张手卡位置、面临被丢弃/除外/返回卡组的风险、收益延迟。这些成本在旧版中仅对陷阱卡有 trap_retention_cost 概念，但触发型怪兽面临同样的等待风险：

```
monster_hand_retention_cost = 0
if C.card_type == MONSTER:
    # 仅对事件触发型怪兽计入手卡留存成本（起动型怪兽可主动发动，不等事件）
    for each effect in C.effects:
        if effect.trigger_condition in {ON_SYNCHRO_SUMMON, ON_FUSION_SUMMON, ON_XYZ_SUMMON,
                                         ON_LINK_SUMMON, ON_RITUAL_SUMMON, ON_PENDULUM_SUMMON,
                                         ON_SPECIAL_SUMMON, ON_SUMMON}:
            # 触发窗口窄的 → 留存期长 → 成本高
            if effect.trigger_condition in {ON_RITUAL_SUMMON}:
                monster_hand_retention_cost += 0.50  # 仪式召唤窗口最窄，等待最长
            elif effect.trigger_condition in {ON_SYNCHRO_SUMMON, ON_FUSION_SUMMON}:
                monster_hand_retention_cost += 0.35  # 同调/融合窗口较窄
            elif effect.trigger_condition in {ON_XYZ_SUMMON, ON_PENDULUM_SUMMON}:
                monster_hand_retention_cost += 0.25  # 超量/灵摆窗口中等
            elif effect.trigger_condition in {ON_LINK_SUMMON}:
                monster_hand_retention_cost += 0.15  # 链接召唤窗口较宽
            elif effect.trigger_condition == ON_SPECIAL_SUMMON:
                monster_hand_retention_cost += 0.10  # 泛用特召，最容易触发
            
            # "时"（WHEN）触发词 → 可能卡时点 → 留存期更长
            if effect.timing_word == WHEN:
                monster_hand_retention_cost += 0.10
    
    # 若怪兽同时有 IGNITION_FROM_HAND → 可主动出场，留存成本归零
    if C 有 IGNITION_FROM_HAND or C 有 SS_SELF_FROM_HAND 且该效果非事件触发:
        monster_hand_retention_cost = 0
```

---

