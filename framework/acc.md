# acc.md（由 split_framework.py 从 ygo_card_scoring_framework.md 拆出）

> 来源：原文档对应章节。编号修复见各 Task。

## 目录

- [四、D₂：可出性（Accessibility, ACC）](#四d₂可出性accessibility-acc)
  - [4.1 召唤/发动固有难度（ISD）](#41-召唤发动固有难度isd)
    - [4.1.1 主卡组怪兽](#411-主卡组怪兽)
    - [4.1.2 额外卡组怪兽](#412-额外卡组怪兽)
      - [4.1.2.1 混合精确度素材的复合 specificity 计算](#4121-混合精确度素材的复合-specificity-计算)
      - [4.1.2.2 素材可达性（Material Reachability）](#4122-素材可达性material-reachability)
    - [4.1.3 魔法卡](#413-魔法卡)
    - [4.1.4 陷阱卡](#414-陷阱卡)
  - [4.2 检索可达性（SEARCH_ACC）](#42-检索可达性search_acc)
  - [4.3 发动条件限制（COND）](#43-发动条件限制cond)
    - [4.3.0 附加子结构（P54/P50 新增）](#430-附加子结构p54p50-新增)
      - [4.3.0.1 自肃构筑机会成本（Self-Lock Deckbuilding Opportunity Cost·P54新增·FIX-1）](#4301-自肃构筑机会成本self-lock-deckbuilding-opportunity-costp54新增fix-1)
      - [4.3.0.2 "这个效果的发动后"后置自肃提取鲁棒性强化（P54新增·FIX-6）](#4302-这个效果的发动后后置自肃提取鲁棒性强化p54新增fix-6)
      - [4.3.0.3 LOCK主语检测——"对方"自肃豁免（P54新增·FIX-8）](#4303-lock主语检测对方自肃豁免p54新增fix-8)
  - [4.3.1 FIELD_STATE_CONSTRAINT（场域状态约束·P50新增·ARCH-1）](#431-field_state_constraint场域状态约束p50新增arch-1)
  - [4.4 ACC 聚合公式（P39-7更新·新增DDA维度）](#44-acc-聚合公式p39-7更新新增dda维度)
  - [4.5 D₆：卡组连贯性（Deck Coherence）](#45-d₆卡组连贯性deck-coherence)
    - [4.5.0 设计动机](#450-设计动机)
    - [4.5.1 检查项](#451-检查项)
      - [(a) 通召权竞争（Normal Summon Competition）](#a-通召权竞争normal-summon-competition)
      - [(b) 额外卡组可达性（Extra Deck Accessibility）](#b-额外卡组可达性extra-deck-accessibility)
      - [(c) 祭品充足度（Tribute Accessibility）](#c-祭品充足度tribute-accessibility)
      - [(d) 角色平衡（Role Balance）](#d-角色平衡role-balance)
    - [4.5.2 聚合与乘数](#452-聚合与乘数)
  - [4.6 卡组建设层（Deckbuilding Constraint Layer·P50新增·ARCH-2）](#46-卡组建设层deckbuilding-constraint-layerp50新增arch-2)
- [补充 6：自肃体系完整扣分表 (§4.3) (SCATTER)](#补充-6自肃体系完整扣分表-43-scatter)
- [补充 16：ISD计算子函数 (GAP)](#补充-16isd计算子函数-gap)

## 四、D₂：可出性（Accessibility, ACC）

**P52新增·FIX-7·cost隐式前置条件检测**：

ACC 聚合权重见 §4.4（P39-7 定案：`0.30×ISD + 0.30×Searchability + 0.20×Conditions + 0.20×DDA`；本补丁引用的旧公式 `0.35×ISD + 0.35×Searchability + 0.30×Conditions` 已被 P39-7 取代，见 §4.4 权重调整说明）。`_calculate_conditions`原本仅处理显式发动条件（CONDITIONAL_IGNITION的场上条件、仪式召唤的仪式魔法需求等）。P52修复增加了对cost动作中**隐式前置条件**的检测——当cost要求场上存在特定类型的卡才能支付时，即使没有显式条件声明，也构成事实上的发动前提。

```python
def detect_cost_precondition(C, D):
    """
    从C的cost原子中提取隐式前置条件（需场上存在特定卡才能支付cost），
    将cost的可实现性转化为ACC conditions折扣。
    """
    precondition_penalty = 0.0
    
    for each effect in C.effects:
        for each cost_atom in effect.costs:
            if cost_atom.scope_constraints is None:
                continue
            
            # 仅处理"需要场上存在目标"的cost类型
            if cost_atom.source_location not in [FIELD, None]:
                continue  # 从手卡/墓地等支付的cost不需要场上条件
            
            # 计算cost目标在D中的可得性
            scope = cost_atom.scope_constraints
            
            # 模式1：COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY
            #   需要场上存在表侧永续魔陷
            if cost_atom.type == COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY:
                continuous_count_in_D = count_cards_by_type(D, [CONTINUOUS_SPELL, CONTINUOUS_TRAP])
                if continuous_count_in_D < 2:
                    precondition_penalty += 0.30  # 条件极难满足
                elif continuous_count_in_D <= 5:
                    precondition_penalty += 0.15  # 条件中等
                else:
                    precondition_penalty += 0.05  # 条件几乎总是满足
            
            # 模式2：COST_TRIBUTE + scope（需要场上存在特定怪兽）
            elif cost_atom.type == COST_TRIBUTE:
                # 使用scope_constraints中的条件计算候选池密度
                target_density = estimate_scope_density_in_D(scope, D)
                if target_density < 0.05:  # 极窄scope
                    precondition_penalty += 0.25
                elif target_density < 0.15:
                    precondition_penalty += 0.10
            
            # 模式3：COST_DESTROY_OWN + scope
            elif cost_atom.type == COST_DESTROY_OWN:
                target_density = estimate_scope_density_in_D(scope, D)
                if target_density < 0.05:
                    precondition_penalty += 0.20
    
    # 应用折扣到ACC conditions子维度
    condition_discount = max(0.50, 1.0 - precondition_penalty)
    return condition_discount
```

**板块轰击者的应用**：cost要求场上存在"表侧表示的永续魔法或者永续陷阱卡"。若D中永续魔陷≤2张→conditions折扣=1.0-0.30=0.70（条件难以满足，ACC高估修正）。若D中永续魔陷≥7张→折扣=1.0-0.05=0.95（几乎总是满足，ACC准确）。

### 4.1 召唤/发动固有难度（ISD）

#### 4.1.1 主卡组怪兽

**基础难度**（由等级决定，从 10 分开始扣）：

| 等级 | 基础 ISD | 说明 |
|------|---------|------|
| 1~4 | 10.0 | 无需祭品，直接通常召唤 |
| 5~6 | 7.0 | 需要 1 只祭品，但若有 IGNITION_FROM_HAND 或 SS_SELF_FROM_HAND → ISD = 10.0（从手卡自跳，不占通召） |
| 7+ | 4.0 | 需要 2 只祭品，但若有 IGNITION_FROM_HAND 或 SS_SELF_FROM_HAND → ISD = min(10.0, 4.0 + 6.0 × (D中能检索此卡的卡数/max(D中怪兽总数,1)) × 3) |
| 10+（神） | 3.0 | 需要 3 只祭品 |

**多步出场路径 ISD 模型（P25新增·ISSUE-3修复）**：

部分怪兽不通过直接祭品召唤出场，而是依赖"触发事件→自身特召"的多步路径。例如：卡从手卡·墓地除外时（代破代价或被对手除外）→ 触发 ON_BANISHED_FROM_HAND_GY → SS_SELF_FROM_BANISH 自身特召。此多步路径的 ISD 应独立计算，与祭品路径取 max：

```
isd_multi_step = 0
for each effect in parsed_C.effects:
    # 检测：效果包含 ON_BANISHED（或 ON_BANISHED_FROM_*）触发 + SS_SELF_FROM_BANISH 原子
    if effect.trigger_condition in {ON_BANISHED, ON_BANISHED_FROM_HAND, ON_BANISHED_FROM_GY, 
                                     ON_BANISHED_FROM_HAND_GY, ON_BANISHED_FROM_FIELD}:\n        for each atom in effect.atoms:
            if atom.type == SS_SELF_FROM_BANISH:
                # 计算被除外事件的触发概率
                P_banish = trigger_probability(effect.trigger_condition)  # 见 §2.4 触发概率表
                # 多步路径 ISD = 基础分 7.0（条件触发，不需通召/祭品） + 触发概率加权
                # 高触发概率 → ISD 更高（更可靠出场）；低触发概率 → ISD 降低
                banished_isd = 7.0 × P_banish
                # 若 C 自身有效果可将自身除外（如代破代价），P_banish 额外提升
                if C 有 DESTROY_SUBSTITUTE_BANISH_SELF 原子:
                    # 自身代破代价可主动创造除外事件 → 可靠性提升
                    banished_isd = min(10.0, banished_isd × 1.5)
                isd_multi_step = max(isd_multi_step, banished_isd)

# 最终 ISD = max(祭品路径 ISD, 多步路径 ISD)
ISD = max(isd_tribute_path, isd_multi_step)
```

**示例（巨食尸鬼 魔杰拉）**：
- 祭品路径 ISD = 4.0（Lv8，需 2 只祭品）
- 除外触发路径：ON_BANISHED_FROM_HAND_GY（P=0.25 timing_window） + SS_SELF_FROM_BANISH
  - 自身有 DESTROY_SUBSTITUTE_BANISH_SELF（可主动创造除外事件）→ banished_isd = 7.0 × 0.25 × 1.5 = 2.625
  - 最终 ISD = max(4.0, 2.625) = 4.0（祭品路径仍然是更可靠的出场手段）
- 备注：若 D 中有其他卡能将此卡除外（如"封印的黄金柜"类），则 banished_isd 会因 P_banish 提升而显著增加

**P51新增·ARCH-4·ISD条件性出场成本因子（ISD Conditional Cost Factor）**：

当卡片自身的效果文本声明"在条件X下可以不用解放作召唤"时（即包含CONDITIONAL_NORMAL_SUMMON_MODIFICATION触发条件+NORMAL_SUMMON_COST_REDUCTION原子），ISD不再使用纯静态的等级→基础分计算。而是引入condition_dependent_ISD路径：

```python
def calculate_conditional_ISD(C, D):
    """
    计算包含自身祭品减免效果的怪兽的ISD。
    与tribute_ease（D中他者提供的支援）正交。
    """
    # 标准ISD（纯静态等级→基础分）
    base_isd = get_base_isd_by_level(C.level)  # Lv5-6→7.0, Lv7+→4.0
    
    # 检测是否有条件性祭品减免
    has_conditional_bypass = False
    conditional_isd_value = base_isd
    p_condition_met = 0.0
    
    for effect in C.effects:
        if effect.trigger_condition == CONDITIONAL_NORMAL_SUMMON_MODIFICATION:
            has_conditional_bypass = True
            
            # 提取减免后的等效ISD（免祭品→等同Lv4的10.0）
            # 对于双祭品减免（Lv7+）→等效ISD=7.0（仅需1祭品，而非2只）
            if C.level >= 7:
                # 原需2祭品→减免后仅需1祭品（或免祭品，看文本）
                if "不用解放" in effect.effect_text and "解放" not in effect.effect_text[effect.effect_text.index("不用解放")+4:]:
                    conditional_isd_value = 10.0  # 完全免祭品
                else:
                    conditional_isd_value = 7.0   # 减免1只，仍需1只
            elif 5 <= C.level <= 6:
                conditional_isd_value = 10.0  # 原本1祭品→免祭品
            else:
                conditional_isd_value = base_isd  # Lv1-4无需祭品，不受影响
            
            # === 条件满足概率 P(condition_met | D) ===
            condition_text = effect.condition_text
            
            # 模式1：场上有N张以上字段卡（如"自己场上有「娱乐伙伴」卡2张以上存在"）
            if "场上有" in condition_text and "以上" in condition_text:
                # 提取字段名
                archetype = extract_archetype_from_condition(condition_text)
                threshold = extract_threshold(condition_text)  # 如2
                
                # P(条件满足) = P(D中该字段卡铺开≥threshold张)
                field_card_count = count_cards_with_archetype(D, archetype)
                # 简化估算：假设D中每3张该字段卡≈能铺开1张在场
                expected_on_field = field_card_count / 3.0
                # 用泊松分布近似估算
                p_condition_met = 1.0 - poisson_cdf(threshold - 1, expected_on_field)
                # 范围限制
                p_condition_met = max(0.05, min(0.95, p_condition_met))
            
            # 模式2：通用条件（如"对方场上有怪兽存在"）
            elif "对方场上有" in condition_text:
                p_condition_met = 0.85  # 对方场上通常有怪兽
            elif "自己场上没有怪兽" in condition_text:
                p_condition_met = 0.60  # 清场后较容易满足
            else:
                # 通用估计
                p_condition_met = 0.50
            
            break  # 只处理第一个CONDITIONAL_NORMAL_SUMMON_MODIFICATION效果
    
    if has_conditional_bypass:
        # === 条件性ISD公式 ===
        # ISD = max(标准路径, 减免路径 × 条件满足概率)
        isd_conditional = conditional_isd_value * p_condition_met
        isd_effective = max(base_isd, isd_conditional)
        
        # tribute_ease仍然适用（D中他者的支援不受影响）
        isd_effective += tribute_ease_modifier(C, D)  # 他者支援修正
        
        return clamp(isd_effective, 1.0, 10.0)
    else:
        # 无条件减免路径→直接返回标准ISD+tribute_ease
        return base_isd + tribute_ease_modifier(C, D)

def poisson_cdf(k, lambda_):
    """泊松分布CDF：P(X ≤ k)"""
    import math
    cdf = 0.0
    for i in range(k + 1):
        cdf += (lambda_ ** i) * math.exp(-lambda_) / math.factorial(i)
    return cdf
```

**槌子巨象示例**：
```
C.level = 6 → base_isd = 7.0（需1祭品）
条件："自己场上有「娱乐伙伴」卡2张以上存在"
  archetype = "娱乐伙伴"
  field_card_count = 假设D中15张EM卡 → expected_on_field = 5.0
  threshold = 2 → P(condition_met) = 1 - P(X≤1 | λ=5) ≈ 0.96
  conditional_isd_value = 10.0（免祭品，等同Lv4）
  isd_conditional = 10.0 × 0.96 = 9.6
  isd_effective = max(7.0, 9.6) = 9.6
  
→ 解读：在纯EM卡组中，槌子巨象几乎总是可以免祭品出场，ISD≈9.6（接近Lv4的10.0）
→ 此ISD精确反映了"条件极易满足"的现实

但若在非EM卡组（仅投入此卡，0张其他EM卡）：
  field_card_count = 0 → expected_on_field = 0
  p_condition_met = max(0.05, 1 - P(X≤1|λ=0)) = 0.05
  isd_conditional = 10.0 × 0.05 = 0.5
  isd_effective = max(7.0, 0.5) = 7.0
  
→ 解读：在非EM卡组中条件几乎不可能满足，ISD=7.0（纯静态值）
→ 框架自然地将"此卡在EM卡组中更好出"编码进了ISD
```

**与tribute_ease的关系**：
- tribute_ease：D中**他者**提供的支援（如TRIBUTE_SUBSTITUTE_DOUBLE卡充当2祭品、Token生成卡提供祭品源）
- conditional_cost_factor：C**自身**的祭品减免能力
- 两者正交不重复——各自由不同来源驱动，在ISD中逐一叠加

**与IGNITION_FROM_HAND/SS_SELF_FROM_HAND的区分**：
- IGNITION_FROM_HAND/SS_SELF_FROM_HAND：从手卡特召→不占通召权，ISD直接=10.0（无条件）
- CONDITIONAL_NORMAL_SUMMON_MODIFICATION：修改通常召唤手续→仍占通召权，但减免祭品
- 框架对此两条路径分别建模，最终取max（并行可选）

**P51-ARCH-4设计原则**：
- ISD从纯静态扩展到"静态基础分+条件性动态调整"
- 条件概率估算来自D的字段卡密度和检索能力——不依赖combo先验知识
- 使"为何此卡在特定卡组中更好出"的评分差异从隐性变为显性

**仪式怪兽 ISD 模型**（Ritual Monster ISD）：

对于 `monster_type == RITUAL` 的怪兽，**不适用**上述通常召唤祭品模型（仪式怪兽无法通常召唤）。使用独立的仪式 ISD 公式：

```
ISD_ritual = clamp(
    3.0  # 基础分：仪式召唤需要特定仪式魔法 + 凑齐素材
    + ritual_spell_accessibility × 4.0  # 仪式魔法可达性
    + tribute_accessibility × 3.0       # 解放素材可达性
    , 1.0, 10.0
)
```

**仪式魔法可达性**（ritual_spell_accessibility）：
- 若 `ritual_spell_required` 为具体卡名（如"世界不灭"）：
  - 扫描 D 中是否有该卡名的仪式魔法 → 有则 = 1.0
  - 扫描 D 中是否有能检索该仪式魔法的卡（SEARCH 涵盖该卡名或字段）→ 有则 +0.5（上限 1.0）
  - 若 D 中无该仪式魔法且无检索手段 → = 0.0（该卡在此卡组中不可用）
- 若 `ritual_spell_required` 为 `ARCHETYPE:字段名`（如"影灵衣"）：
  - 扫描 D 中是否有该字段的任意仪式魔法 → 比例 = 有该字段仪式魔法数 / 1（至少1张即满足）→ = min(1.0, 比例)
  - 字段内仪式魔法通常有多张，可达性通常较高
- 若 `ritual_spell_required` 未提取到（如仪式怪兽无「XX」降临文本或解析失败）：
  - 回退策略：扫描 D 中是否有任意仪式魔法卡 → 有则 = 0.3（不确定适配性，保守估计）

**解放素材可达性**（tribute_accessibility）：
- 从 `desc` 文本中提取等级要求（如"直到合计等级10以上"，若仪式魔法文本不可得则使用仪式怪兽的等级作为所需合计等级）
- 所需合计等级 = C.level（默认，因仪式魔法通常要求合计等级≥仪式怪兽等级）
- 扫描 D 中能提供祭品的怪兽：
  ```
  qualifying_monsters = [m for m in D if m.level is not None and m.level >= 1]
  # 简化：需要多少只怪兽凑齐合计等级≥C.level（取最少的组合）
  sorted_by_level = sorted(qualifying_monsters, key=lambda m: m.level, reverse=True)
  accumulated = 0; count = 0
  for m in sorted_by_level:
      accumulated += m.level
      count += 1
      if accumulated >= C.level:  break
  tribute_feasibility = 1.0 if count <= 3 else 0.6  # 3只以下解放=容易，否则=困难
  ```
- tribute_accessibility = tribute_feasibility × min(1.0, len(qualifying_monsters) / 10)

**P41-5新增·仪式ISD双通道解放资源路径（墓地除外替代）**：

部分仪式魔法（如"灵魂的降神"）提供两种解放方式：(A) 手卡·场上怪兽解放；(B) 墓地灵魂怪兽除外替代。传统tribute_accessibility仅核算通道A（场上怪兽的等级凑合计），完全未考虑通道B（墓地除外替代路径），导致仪式怪兽的ISD被系统性低估。

```
# === P41-5 双通道解放资源 ===
def tribute_accessibility_dual_channel(C, D, ritual_spell):
    """
    对于仪式魔法提供两条解放路径的情况，
    取两条通道的最优可达性作为tribute_accessibility。
    """
    # === 通道A：手卡·场上怪兽解放（原逻辑） ===
    channel_A = calculate_tribute_feasibility(C.level, D)  # 原tribute_accessibility
    
    # === 通道B：墓地除外替代（从仪式魔法文本检测） ===
    channel_B = 0.0
    
    # 检测仪式魔法文本中是否含"作为解放的代替而把...除外"模式
    ritual_text = ritual_spell.desc if ritual_spell else ""
    has_banish_alternative = re.search(
        r'(?:作为解放|作为祭品)的代替而?把.{0,20}(?:墓地|除外).{0,10}除外',
        ritual_text
    ) is not None
    
    if has_banish_alternative:
        # 提取替代路径的约束条件
        # 模式1："把自己墓地的[条件]怪兽除外"（如"灵魂怪兽"）
        # 模式2："把自己墓地的[数量]只[条件]怪兽除外"
        banish_scope = extract_banish_alternative_condition(ritual_text)
        
        # 扫描D中墓地符合条件的怪兽密度
        # 需要已堆入墓地的条件怪兽（ABILITY:SPIRIT等约束）
        qualifying_in_gy = count_qualifying_monsters_in_GY(D, banish_scope)
        
        # 墓地除外替代的可行性
        if qualifying_in_gy >= 1 and len(D) > 0:
            # 灵魂鸟系列：下级灵魂怪兽（Lv4）自然在结束阶段回手前会经过场上→墓地
            # 且有灵魂鸟影在除外后可回收的循环路径
            banish_feasibility = min(1.0, qualifying_in_gy / max(1, len(D) * 0.25))
            channel_B = banish_feasibility * 0.85  # 墓地除外略低于场上解放的价值
            # ×0.85反映：(1)需要怪兽先进入墓地；(2)除外后该怪兽进入除外区而非遗留在墓地
    
    # 双通道取max（两条路径中较容易的那条主导可达性）
    tribute_accessibility = max(channel_A, channel_B)
    
    # 双通道共存时的额外加成（灵活性溢价）
    if channel_A > 0 and channel_B > 0:
        tribute_accessibility = min(1.0, tribute_accessibility + 0.05)
        # 两条路径都可用意味着解放素材来源更灵活，小幅加分
    
    return tribute_accessibility
```

**双通道对tribute_ease机会成本的影响（联动P39-4）**：

通道B（墓地除外替代）的机会成本通常**低于**通道A（场上解放），因为墓地资源不占用通召权且已在墓地中"闲置"。当通道B可用时，tribute_ease的opportunity_cost_factor可部分减免——仪式怪兽不再需要牺牲场上战力来凑素材，而是用已消耗的墓地资源作为替代。减免规则：若channel_B > channel_A → opportunity_discount = max(0.75, original_discount)，即机会成本惩罚最多减25%。

**示例（灵魂鸟神-彦孔雀，Lv8）**：
- 通道A（场上解放）：需凑齐合计Lv8（如2只Lv4），channel_A ≈ 0.7（D中Lv4怪兽充足）
- 通道B（墓地除外灵魂怪兽）：D中有2~4只下级灵魂怪兽会在结束阶段自然回手前经过墓地，channel_B ≈ 0.75 × 0.85 = 0.64
- 最终 tribute_accessibility = max(0.7, 0.64) + 0.05 = 0.75
- ISD = 3.0 + 1.0 × 4.0 + 0.75 × 3.0 = 9.25（修正前=9.1，改善+0.15）

**仪式魔法文本中"代替解放"的提取正则**：
```
作为(?:解放|祭品)的代替而?把(?:自己墓地|自己·对方墓地).{0,20}除外
# 提取约束条件（如"灵魂怪兽"、"1只怪兽"等）
```

**仪式魔法丢失时的兜底处理**：
若 D 中无所需仪式魔法，且 ritual_spell_required 非空 → 该卡在 D 中不可用，ISD = 1.0（最低）。
但若该卡有自身特召手段（如 IGNITION_FROM_HAND 或 SS_SELF_FROM_*），仍可通过 ISD = max(1.0, 自身特召ISD) 获得一定分数。

**仪式怪兽的 SUMMON_RULE 等价处理**：
仪式怪兽在主卡组中不能通常召唤，类似于 SUMMON_RULE 约束（"必须用仪式召唤才能特殊召唤"）。
但此约束不是显式文本，而是由 `monster_type == RITUAL` 隐含。框架在 ISD 中自动应用此约束。
在 SEARCH_ACC 中，仪式怪兽按主卡组怪兽处理（可从卡组被检索），但 EDA 不适用（仪式怪兽不在额外卡组中）。

**IGNITION_FROM_HAND / 手发特召自跳修正**（含仪式怪兽自身特召）：
若 parsed_C.effects 中存在 trigger_condition == IGNITION_FROM_HAND 的效果，或任何效果包含 SS_SELF_FROM_HAND 原子且 source_locations 含 HAND：
- 该卡不需要通召即可从手卡发动效果并特殊召唤自身上场
- ISD 自动修正为 `max(base_ISD, 10.0)`（最高可出性）
- 在 EFF 的 requires_normal_summon 判定中，此卡不计通召权占用（requires_normal_summon = False）
- 对仪式怪兽：若其有 IGNITION_FROM_HAND（自身特召效果），则可绕过仪式魔法要求，ISD 取两者最高值

**TUNER 标签 ISD 加成（P23新增·G8）**：
若 C.is_tuner == True 且 D 中存在 ≥3 张同调怪兽 → ISD 额外 +0.5（调整在同调卡组中是必需品，被主动检索和调度的目标，天然更易出场）。此加成的推理：同调卡组中的调整怪兽不仅可通过通常召唤出场，还可被"从卡组特殊召唤调整"类效果直接拉上场——而这些效果通常仅检索/特召调整怪兽（如"紧急瞬间移动"只召Lv3以下调整"，"调律"检索调整"）。调整怪兽的"可出性"天然高于同级别的非调整怪兽。加成仅在 D 中有足够同调密度时生效（否则调整标签无实质战略价值）。若 D 中同调怪兽 < 3 → 不加成。

**FLIP 怪兽 ISD 修正（P26新增·I3修复）**：
若 C.is_flip == True → ISD = ISD × 0.75（盖放+等待翻开的时间成本和战术脆弱性）。FLIP 怪兽的实际可出性比同级普通怪兽更低，因为：(1) 必须里侧守备表示通常召唤/盖放（消耗通召权），不能表侧攻击表示出场利用效果；(2) 盖放的当前回合不能发动效果，必须等到下回合（或被对方攻击翻开）；(3) 盖放期间可能被对方直接攻击翻开并战斗破坏（DEF 在现环境偏低增加了此风险）；(4) 被效果翻开需要依赖对方或己方的特殊卡片手段。此修正对 is_flip=True 的所有怪兽自动应用（含主卡组和额外卡组中的 FLIP 怪兽）。若 C 另有 IGNITION_FROM_HAND 或 SS_SELF 等可绕过盖放的出场方式 → 仅对通常召唤路径的 ISD 应用修正（自身特召路径的 ISD=max(10.0,...) 不受影响），最终 ISD = max(tribute_isd × 0.75, ss_self_isd)。

**Spirit 怪兽 ISD 修正（P43新增·GAP-2修复）**：
若 C.is_spirit == True 或 C.inferred_spirit == True → ISD = ISD × 0.80（Spirit怪兽循环出场成本折扣）。Spirit怪兽的实际可出性比同级普通怪兽更低，因为：(1) Spirit怪兽在结束阶段必然回手，每次出场仅持续1回合；(2) 下回合需重新消耗通召权才能再次出场——3回合内占用3次通召权；(3) 若通召权被其他怪兽占用，Spirit怪兽只能留手等待下一回合；(4) 对手可在Spirit怪兽回手前将其破坏/除外，使其连1回合的价值都无法兑现（虽然这不影响"能不能出场"，但影响"出场后能否有效"——ISD衡量的是出场难度与有效出场预期的复合）。此修正比FLIP（×0.75）略宽松，因为：(a) Spirit怪兽可表侧攻击表示出场立即利用效果，无需等待（不像FLIP需盖放1回合）；(b) 回手后Spirit在手卡中是安全的（不消耗资源，不像FLIP盖放后被破坏是永久损失）；(c) Spirit的"循环使用"在长远来看是一种资源复用能力（每回合可重新出场利用效果），而FLIP一旦翻开就失去反转能力（除非被重新盖放）。但Spirit的通召权持续消耗使"长期可出性"仍低于普通怪兽。此修正对is_spirit=True或inferred_spirit=True的所有怪兽自动应用（含仪式灵魂怪兽如"灵魂鸟神-彦孔雀"——仪式怪兽ISD中此折扣应用在仪式ISD路径上）。若C另有IGNITION_FROM_HAND或SS_SELF等可绕过通召的出场方式 → 仅对通常召唤路径的ISD应用修正（自身特召路径的ISD不受影响），最终ISD = max(tribute_isd × 0.80, ss_self_isd)。注：此折扣与FLIP折扣互斥——同时满足FLIP和Spirit的卡极为罕见（目前无此类卡），若存在则取更严厉的折扣（min(0.75, 0.80)=0.75）

**P53-ARCH-9·SUMMON_RULE自身规则特召的ISD路径（主卡组特殊召唤怪兽·无分类特殊召唤）**：

对于满足以下条件的怪兽，使用独立的SUMMON_RULE_SELF ISD公式：
- `cannot_be_normal_summoned == True`（"这张卡不能通常召唤"）
- `monster_type` 非额外卡组类型（非FUSION/SYNCHRO/XYZ/LINK）
- 效果文本含SUMMON_RULE（"才能特殊召唤"）

此类怪兽的出场方式是OCG规则书中的"无分类特殊召唤"（分類のない特殊召喚）——既不是融合/同调/超量/链接/仪式召唤，也不是通常召唤，而是通过自身规则文本定义的特殊召唤手续。代表卡片：万物创世龙、究极封印神 艾克佐迪奥斯、毒蛇神 维诺米纳迦等。

```
ISD_summon_rule_self = clamp(
    3.0  # 基础分：特殊召唤怪兽的共同基准（不能通召）
    + summon_rule_cost_feasibility × 4.0  # 出场条件的可达性
    + tribute_accessibility × 3.0         # 解放素材可达性（若cost为解放型）
    , 1.0, 10.0
)
```

**summon_rule_cost_feasibility**：
- 从SUMMON_RULE的cost部分提取资源条件类型：
  - 若cost为COST_TRIBUTE_THRESHOLD（阈值型解放）→ feasibility基于N_expected估算：
    - N_expected ≤ 2 → feasibility=0.90（2只解放容易达成）
    - N_expected ≤ 4 → feasibility=0.55（4只解放难度中高）
    - N_expected > 4 → feasibility=0.25（5只以上极难）
    - 万物创世龙：N_expected=4→feasibility=0.55
  - 若cost为COST_BANISH_FROM_DECK_NAMED等→ feasibility基于D中目标卡密度（见P50-FIX-10）
  - 若cost为文本型（无具体数值）→ feasibility=0.50（默认，保守估计）
- tribute_accessibility 复用仪式ISD的素材可达性公式，但针对SUMMON_RULE场景：
  - 扫描D中怪兽的ATK+DEF分布以估算N_expected
  - 若D中有高ATK/DEF怪兽（≥2500）→N_expected可能降低→tribute_accessibility提高

**万物创世龙ISD示例**：
- summon_rule_cost_feasibility = 0.55（需约4只怪兽解放以达到ATK+DEF≥10000）
- tribute_accessibility = min(1.0, D中可解放怪兽数/10) × avg_stat_feasibility ≈ 0.6
- ISD = 3.0 + 0.55×4.0 + 0.6×3.0 = 3.0 + 2.2 + 1.8 = 7.0
- 此ISD=7.0反映"出场极其困难但仍理论可行"的定位（对比：通常召唤Lv4怪兽ISD≈9.0~10.0，仪式怪兽ISD≈8.0~9.5）

**与仪式怪兽ISD的区分**：
- 仪式怪兽：依赖特定仪式魔法卡（外部卡）→ ritual_spell_accessibility主导ISD
- SUMMON_RULE_SELF：依赖自身规则文本定义的cost条件→ summon_rule_cost_feasibility主导ISD
- 两者都"不能通常召唤"，但出场路径不同→ISD模型需各自独立公式

**P53-FIX-4·summon_rule_cost_ease（SUMMON_RULE成本的支援修正）**：

对于SUMMON_RULE涉及场上怪兽解放的场景，D中提供祭品支援的卡同样可以降低实际出场难度：

```
# === P53-FIX-4：SUMMON_RULE的tribute_ease修正 ===
summon_rule_cost_ease = min(1.0,
    0.15  # 基础值（比通常召唤tribute_ease的0.20更低，
          #   因SUMMON_RULE的解放通常无"代替祭品"类支援卡的通用设计）
    + 0.25 × (D中增加通召权的卡数 / 40)
    + 0.45 × (D中"可以作为N只解放"的卡数 / 40)
    + 0.55 × (D中能产生衍生物的卡的平均每回合衍生物产量 / 2)
    + 0.20 × (D中ATK≥2500怪兽数 / max(5, D中怪兽总数))
)
# effective_feasibility = summon_rule_cost_feasibility × (1 + summon_rule_cost_ease × 0.3)
```

**与通常召唤tribute_ease的正交性**：
- 通常召唤tribute_ease：降低上级召唤的祭品负担
- SUMMON_RULE cost_ease：降低SUMMON_RULE出场条件的解放负担
- 两者共享部分支援卡池，但SUMMON_RULE的基础值更低（0.15 vs 0.20），因为其解放设计上比上级召唤更严格

**P36新增·GAP修复：出场即自毁型怪兽 ISD 折扣**：
若 C 有 ON_SUMMON / ON_NORMAL_SUMMON 触发效果且效果原子含 DESTROY+OWN（即通常召唤成功时自身破坏），则 C 出场后立即离场，其在场的"可用性"为 0。ISD 计算的"卡出场后留在场上产生价值"的前提已不成立——此卡真正的"有效出场"需要通过效果②（在墓地触发的回收效果）来兑现。对满足此条件的怪兽：
```
self_destruct_on_summon_isd_penalty = 0.65  # ISD折扣系数
# 理由：出场→立即自毁的怪兽，其"在场价值"完全依赖另一个墓地触发效果来转化。
# 仅当墓地效果存在且可有效触发时，出场成本才"有价值"；否则出场是一次性的资源损失。
# 此折扣比 FLIP (×0.75) 更严厉，因为 FLIP 怪兽至少还留在场上（有防御功能），
# 而自毁怪兽上场后立即消失（连防御功能也没有）。

if C 有 self_destruct_on_summon 属性:
    if C 另有墓地触发效果（如 ON_DESTROYED 或 ON_SENT_TO_GY）:
        # 有墓地效果作为"出场价值的转化出口"→ 折扣部分减轻
        ISD = ISD × 0.80  # ×0.65 → 修正为 ×0.80（墓地效果部分弥补了出场后即离场的损失）
    else:
        # 无墓地效果 → 出场完全是一次性损失，ISD 严重折扣
        ISD = ISD × 0.65
```
此折扣在 ISD 计算的最末端应用（在 FLIP 修正之后），且与自身特召路径的 ISD 分开计算：
- 通常召唤路径 ISD（受折扣影响）= base_ISD × (0.80 或 0.65)
- 自身特召路径（SS_SELF等，不受此折扣影响，因为自跳出场不触发 ON_SUMMON 自身破坏）
- 最终 ISD = max(tribute_isd × self_destruct_discount, ss_self_isd)

**灵摆区放置修正**（P10/P15修复）：
若 C.monster_type == PENDULUM：
- 灵摆怪兽可从手卡直接放置到灵摆区（不占通召权、不进入连锁）
- PENDULUM_PLACEMENT_ISD = 9.5（类似魔法卡发动，但略低因对方灵摆刻度可挤压）
- ISD = max(base_ISD, PENDULUM_PLACEMENT_ISD)
- requires_normal_summon = False（灵摆区放置不占通召权）

**卡组修正因子**（通过扫描己方卡组 D 计算）：

**P39修复·P39-4：tribute_ease机会成本因子**

旧版 `tribute_ease` 下限为 0.5，意味着任何Lv5+怪兽的ISD最低为 7.0 + (10-7.0)×0.5 = 8.5——这暗示"出场相当容易"。但对于钢铁巨神像（ATK 1400 / Lv5）这样的卡：在完全没有祭品支援的卡组中，玩家必须牺牲一只场上怪兽（可能价值更高）来召唤它。这个"隐性机会成本"在 ISD=8.5 中被严重低估。

P39-4修复：(1) 下限从 0.5 降至 0.2；(2) 新增 `opportunity_cost_factor`——若D中怪兽的ICP中位数显著高于C.ICP，则tribute_ease额外折扣。

```
tribute_ease = min(1.0, 
    0.2  # P39-4：下限从0.5降至0.2，无支援时ISD最低=7.0+(10-7.0)×0.2=7.6
    + 0.3 × (D中能增加通召权的卡数 / 40)
    + 0.5 × (D中能代替1只祭品的卡数 / 40)  # "可以当作2只解放"
    + 0.7 × (D中能产生衍生物的卡的平均每回合衍生物产量 / 2)
)

# P39-4新增·隐性机会成本因子（仅适用于通常怪兽或低价值怪兽）
if C.monster_type == NORMAL and C.level >= 5:
    # 计算D中怪兽的ICP中位数（近似"牺牲一只场上怪兽"的机会成本）
    median_icp_in_D = median([card.icp_raw for card in D if card.card_type == MONSTER])
    if C.icp_raw < median_icp_in_D:
        # 自身价值低于D中怪兽中位数 → 祭品召唤"不值得"
        icp_deficit_ratio = (median_icp_in_D - C.icp_raw) / max(median_icp_in_D, 0.1)
        opportunity_discount = max(0.5, 1.0 - icp_deficit_ratio × 0.5)
        tribute_ease *= opportunity_discount
        # 示例：钢铁巨神像 ICP≈4.58, D中怪兽中位数若为6.0 → deficit=0.237 → discount=0.88
        # ISD = 7.0 + (10-7.0) × (0.2 × 0.88) = 7.0 + 3.0 × 0.176 = 7.53（旧版=8.5）
```

"增加通召权"文本模式：
```regex
(通常召唤外加上|在通常召唤之外|可以进行\d+次通常召唤|召唤(手续|条件)不需要)
```

"代替祭品"文本模式：
```regex
(可以作为\d只解放的代替|当作\d只(的)?解放|可以(把|将).*作为解放的代替|不需要解放|可以作为\d只的数量解放|可以作为\d只的(数量)?(解放|祭品))
```
**P24扩展·G14**：新增 `可以作为\d只的数量解放` 和 `可以作为\d只的(数量)?(解放|祭品)` 模式，捕获"娱乐伙伴 时事秀舞者"效果②中"这张卡可以作为2只的数量解放"等被动增益表述。匹配后：(1) 在 `tribute_ease` 中为该卡计入"可替代祭品"修正；(2) 若该卡自身有效果可将其特召上场（如 SS_SELF_FROM_HAND），则 D 中上级怪兽的 ISD 计算中可假设该卡在场时提供 2x 祭品供给

"衍生物产量"计算：
对 D 中每张卡，提取其 TOKEN 生成效果（见 3.2.1 E）的 token_count。使用中位数作为 representative。

```
ISD = base_score + (10 - base_score) × tribute_ease
```

最终 ISD clamp 到 [1, 10]。

**P37新增·出场后最小预期收益修正（通常怪兽覆盖修复）**：
当 ISD 计算的卡 ICP≈0（或极低）时，即使卡"能出场"，其实际"值得出场"的价值也极低。此修正将 EFF/ICP 的反馈引入 ISD：
```
# 若 C 的 ICP_raw（剔除费用后）< 1.0（即出场后几乎不产生价值）
if C.icp_raw_ex_cost < 1.0:
    # 出场后价值过低 → 降低"可出性"评估（不值得出）
    low_value_discount = 0.5 + 0.5 × (C.icp_raw_ex_cost / 1.0)  # 范围 [0.5, 1.0]
    ISD = ISD × low_value_discount
```
对「逆转之女神」(ICP≈3 不含祭品成本，icp_raw_ex_cost≈1 含祭品成本) → low_value_discount≈0.5+0.5×1.0=1.0（修正不生效）。
对更差的通常怪兽（如"白骨"：ATK 300/DEF 200/Lv1 → ICP极低）→ 修正生效，ISD 折扣明确。

**P38·G5再分析：Lv1专属路径已由SEARCH_ACC的通用范围匹配自然覆盖**

Lv1怪兽的「一对一」「汪分之一机会」等专属检索/特召卡，其效果在框架中被解析为带有 scope=LEVEL_EXACT(1) 的SEARCH/SS原子。SEARCH_ACC（§4.2）在扫描D中每张卡X时，通过 `范围匹配(C)` 通用机制检查X的效果scope是否覆盖C——若C.level==1且X的效果scope含LEVEL_EXACT(1)，则自动命中，searchability+=2.0~3.0。

同理，任何Lv2、Lv3...的专属支撑卡也会被同一条通用逻辑自动捕获。在ISD中单独加Lv1分支会破坏框架的通用性，且引入"高估特定等级"的偏好偏差。

> **原G5结论修正**：原分析认为"Lv1专属路径未建模"——但实际上SEARCH_ACC的范围匹配机制已泛型覆盖此场景，只是当时未在SEARCH_ACC文档中显式举例LEVEL_EXACT的scope匹配过程。Lv1不需要特殊处理。

**特殊召唤怪兽**（文本含"不能通常召唤"/"必须用...才能特殊召唤"）：
基础 ISD = 3.0，然后根据 D 中是否有满足召唤条件的卡来加分。

**P50-FIX-10·named_card_requirement_ISD_penalty（SUMMON_RULE中指定卡名费用对ISD的影响）**：
当SUMMON_RULE的出场条件涉及将特定卡名的卡除外/送墓/解放时（如"从手卡·卡组把1只「究极宝玉神 虹龙」除外"），ISD受限于D中是否存在目标卡。此约束是**卡组建设层面的硬约束**——若D中不投入目标卡，C完全无法出场：
```
# === P50-FIX-10 named_card_requirement_ISD_penalty ===
if C有SUMMON_RULE且SUMMON_RULE涉及指定卡名费用:
    target_card_name = extract_named_card_from_summon_rule(C)
    target_cards_in_D = [card for card in D if card.name == target_card_name]
    target_count = len(target_cards_in_D)
    
    if target_count == 0:
        # D中无目标卡→C完全无法出场
        named_card_ISD_penalty = -10.0  # ISD归零
    elif target_count == 1:
        # 仅1张→出场即永久损失该资源（该卡从D中被除外后无法再被检索/抽到）
        named_card_ISD_penalty = -2.0  # ISD大幅折扣
        # 额外：若目标卡被除外后自身有效果可回收→折扣减轻
        target_card = target_cards_in_D[0]
        if target_card有除外区回收/利用效果:
            named_card_ISD_penalty += 1.0  # 部分减免
    elif target_count >= 2:
        # ≥2张→出场后有备份，损失可控
        named_card_ISD_penalty = -0.5  # 轻微折扣
        if target_count >= 3:
            named_card_ISD_penalty = 0.0  # 3张几乎无损失风险
    
    ISD += named_card_ISD_penalty
```

**P50-FIX-7·same_archetype_field_conflict（字段互斥对ISD的影响）**：
当Card.field_slot_limits非空（字段存在数量锁，如"「罪」怪兽在场上只能有1只"），若场上已有同字段怪兽，第二只同字段怪兽的出场受冲突约束：
```
# === P50-FIX-7 same_archetype_field_conflict ===
if C.field_slot_limits is not empty:
    for each (arch, limit) in C.field_slot_limits.items():
        # 检查D中是否投入了其他同字段怪兽（可能同时在场产生冲突）
        same_arch_in_D = [X for X in D if arch in X.archetypes and X != C]
        if len(same_arch_in_D) > 0:
            # 存在冲突可能：若玩家先出了另一只同字段怪兽，C就无法出场
            # （或出场导致旧卡被规则送墓）
            conflict_probability = min(0.6, len(same_arch_in_D) / max(len(D), 1) * 3)
            # 冲突折扣：ISD乘以(1 - conflict_probability × 0.6)
            # 例：D中有2只其他「罪」怪兽，冲突概率≈0.15→ISD×0.91
            # 若D中全是同字段怪兽（字段纯卡组），冲突概率≈0.6→ISD×0.64
            same_archetype_field_conflict_penalty = 1.0 - conflict_probability * 0.6
            ISD *= same_archetype_field_conflict_penalty
            # 上限：不使ISD归零（至少可通过牺牲旧卡出场）
            ISD = max(ISD, 1.5)  # 保底ISD
```

**事件触发型特殊召唤 ISD 模型（Event-Driven ISD，P17修复）**：
对于出场方式依赖游戏事件（而非玩家主动发动或静态场上条件）的怪兽，使用独立的 event_driven_ISD 公式：

```
ISD_event = base_availability × P(event_occurs) × P(card_survives_until_event) × 10
```

**各因子定义**：

| 因子 | 默认值 | 说明 |
|------|-------|------|
| base_availability | 1.0 | 该卡在手卡的天然可用性（起手5张中至少有1张此卡的概率 ≈ 5/40 = 0.125，但可通过检索提升）。若有检索手段 → +0.3；若有字段检索 → +0.2 |
| P(event_occurs) | 见下文 | 触发事件在一局游戏中发生的概率 |
| P(card_survives_until_event) | 0.85 | 卡在手卡存活到事件发生的概率（可能被丢弃/除外/返回卡组等干扰）。若对手有手牌破坏手段 → ×0.7 |

**P(event_occurs) 量化表**（触发事件概率）：

| 触发事件 | P(event_occurs) | 说明 |
|---------|----------------|------|
| 同调召唤成功 | 0.40 | D 中有同调能力的卡越多越高。若 D 中同调相关卡 ≥ 5 张 → 0.60 |
| 融合召唤成功 | 0.35 | 依赖融合魔法/效果在 D 中的密度 |
| 超量召唤成功 | 0.45 | D 中同等级怪兽密度越高越高 |
| 链接召唤成功 | 0.55 | 门槛最低，最常见 |
| 仪式召唤成功 | 0.25 | 门槛最高 |
| 灵摆召唤成功 | 0.30 | 需两个刻度+手卡有对应等级怪兽 |
| 通常召唤成功 | 0.90 | 几乎每回合都会发生 |
| 特殊召唤成功（泛用） | 0.85 | 现代游戏王中极高概率 |
| 怪兽被破坏 | 0.70 | 一局中通常发生多次 |
| 卡被送去墓地 | 0.80 | 极高概率 |

**动态 P(event_occurs) 修正**（基于 D 扫描）：
- 扫描 D 中能制造该事件的卡数量 n_event_producers
- 若 n_event_producers ≥ 3 → P(event_occurs) = min(1.0, 基础概率 + 0.15)
- 若 n_event_producers == 0 → P(event_occurs) = 基础概率 × 0.3（该事件在此卡组中极不可能发生，ISD 大幅降低）
- 若 C 自身能制造该事件（如自身有效果可进行同调召唤）→ P(event_occurs) += 0.1

**示例：同调磁铁头 (ID:50702124)**：
- 触发事件：自己对同调怪兽的同调召唤成功
- base_availability = 1.0（起手概率，字段"同调"可被检索 → +0.2 = 1.2）
- P(event_occurs) = 0.40（同调召唤，若 D 中有 ≥5 张同调相关卡 → 0.60）
- P(card_survives) = 0.85
- ISD_event = 1.0 × 0.40 × 0.85 × 10 = 3.4（默认）
- 若 D 中同调密度高：1.0 × 0.60 × 0.85 × 10 = 5.1

对比：旧版若误判为 IGNITION_FROM_HAND → ISD = 10.0（严重高估）；正确的 ISD ≈ 3.4~5.1

**事件触发型 ISD 与 COND 的交互**：
- 事件触发型出场的"条件"不在 §4.3 COND 表中重复扣分（避免双重惩罚）
- 若同一张卡同时有事件触发路径和静态条件路径（如场上条件），取 max(ISD_event, ISD_cond)

**手卡诱发效果（手坑）**：
不需要上场即可使用 → ISD = 10.0（随时可用）。

#### 4.1.2 额外卡组怪兽

**P49-FIX-3·两段式出场路径（GY/BANISH激活卡专用）**：

当C的任一效果满足`activation_source ∈ {GY, BANISH}`时，C的"可出性"不是"上场即达成"，而是"上场→进目标区域→满足触发条件"的三阶段链条。框架引入两段式ACC建模：

```
# === P49-FIX-3 两段式ACC ===
if any(effect.activation_source in {GY, BANISH} for effect in C.effects):
    # 第一段：ISD_stage1 = 标准ISD（到场上），使用原有ISD_ED公式
    ISD_stage1 = material_availability × 10  # 标准出场难度
    
    # 第二段：gy_path_reachability = 从场上到目标区域的路径可达性
    # 评分体系（累加后归一化到0.30~1.00）
    gy_path_raw = 5.0  # 基础分：卡在场上"终有一天会进墓"的保底概率
    # 加分项
    if C自身有送墓/解放/破坏自身的效果: gy_path_raw += 6.0
    if C可作为链接素材: gy_path_raw += 5.0  # 玩家主动选择→近乎确定
    if C是调整怪兽: gy_path_raw += 4.0
    if C.atk is not None and C.atk < 1500: gy_path_raw += 2.5
    elif C.atk is not None and C.atk < 2000: gy_path_raw += 1.5
    elif C.atk is not None and C.atk < 2500: gy_path_raw += 0.5
    gy_path_raw += min(3.0, count_cards_in_D_that_can_send_to_gy(C) * 1.0)
    # 扣分项
    if C.monster_type in {FUSION, SYNCHRO, XYZ, LINK} and C.atk is not None and C.atk >= 2500:
        gy_path_raw -= 1.5  # 高ATK额外怪兽对手可能绕开送墓
    if C有"不会被战斗破坏"保护: gy_path_raw -= 4.0
    if C有"不会被效果破坏"保护: gy_path_raw -= 3.0
    # 归一化：raw∈[-∞,12] → [0.30, 1.00]
    gy_path_reachability = 0.30 + 0.70 * min(1.0, max(0.0, gy_path_raw / 12.0))
    gy_path_reachability = min(1.0, max(0.30, gy_path_reachability))
    
    # 两段合成：ISD = ISD_stage1 * gy_path_reachability
    ISD_ED = ISD_stage1 * gy_path_reachability
    # 示例（科尔奇卡）：raw=5.0(base)+5.0(Link)+2.5(ATK=200<1500)=12.5→reachability=1.0→ISD=9.5×1.0=9.5 ✅
    # 示例（仅保底的卡）：raw=5.0→reachability=0.30+0.70×0.417=0.592→ISD折损约40%
else:
    # 传统ACC模型：上场即达成
    ISD_ED = material_availability × 10
```

**gy_path_reachability 评分体系**（累加后归一化到0.30~1.00）：

| 因素 | 分值 | 说明 |
|------|------|------|
| 基础保底分 | +5.0 | 场上怪兽终将被去除/作为素材（战斗/效果/规则） |
| 自身有送墓/解放/破坏自身的效果 | +6.0 | 100%主动可控送墓 |
| 可作为链接素材 | +5.0 | Link召唤是游戏中最频繁的送墓路径 |
| 可作为同调素材（含调整） | +4.0 | 同调送墓可控 |
| ATK < 1500（极低→高概率被战破） | +2.5 | 对方回合几乎必定发生 |
| ATK 1500~2000 | +1.5 | |
| ATK 2000~2500 | +0.5 | |
| D中可送墓/破坏己方卡（每张+1.0，上限+3.0） | +0~3.0 | 己方主动控制 |
| 额外怪兽ATK ≥ 2500 | -1.5 | 对手可能用非破坏去除绕开送墓 |
| 有"不会被战斗破坏"保护 | -4.0 | 战破路径完全关闭 |
| 有"不会被效果破坏"保护 | -3.0 | 效果破坏路径关闭 |

**归一化公式**：`gy_path_reachability = 0.30 + 0.70 × min(1.0, max(0.0, raw / 12.0))`
- 满分12（自送墓+可Link+低ATK）→ 1.00
- 仅保底5.0 → 0.30 + 0.70×0.417 = 0.592
- 负分（极难送墓）→ floor 0.30

**对于activation_source=GY的卡（如科尔奇卡）**，gy_path_reachability通常接近1.0（因为Link怪兽天然可通过做更高Link值怪兽送墓，路径丰富且可控）。此模型主要惩罚的是"需要被对方特定方式送墓/除外"且无自送墓能力的卡。

```
ISD_ED = material_availability × 10

**P45新增·超量叠放召唤替代ISD路径（XYZ_CHANGE_PATH·GAP-12修复）**：

当卡片文本含"这张卡也能把自己场上的[N]阶「[字段]」超量怪兽叠放来超量召唤"或类似的"叠放召唤"替代出场方式时，ISD计算中需要新增替代路径：

```
# XYZ_CHANGE_PATH ISD计算
if card 有叠放召唤替代路径:
    ISD_XYZ_CHANGE = 9.5  # 极高出性——不需要凑素材等级，仅需场上已有符合条件的超量怪兽
    ISD_ED = max(material_availability × 10, ISD_XYZ_CHANGE)
    # 叠放召唤无需素材凑齐，出场门槛极低（≈ISD魔法卡级别）
```

此路径也适用于Rank-Up Magic类效果（升阶魔法），以及"以这张卡为超量素材来超量召唤"等指定素材形式。提取正则：`(叠放|重叠).{0,10}(超量召唤|XYZ召唤)` 或 `以.{0,10}作为超量素材(来|进行)超量召唤`。

**P54新增·FIX-4·USE_RESTRICTION与XYZ_CHANGE_PATH交互澄清**：

当C同时有USE_RESTRICTION（"不能作为超量素材"）和XYZ_CHANGE_PATH（"在上面重叠来超量召唤"）时，需澄清两者的交互关系。根据OCG规则：
- **"在上面重叠来超量召唤"（stack summon）不经过标准超量召唤流程**——宣言XYZ召唤→选择素材→送墓素材→叠放XYZ怪兽——因此"不能作为超量召唤的素材"的USE_RESTRICTION不适用
- XYZ_CHANGE_PATH的出场方式**绕过**了素材选择步骤：被叠放的怪兽保留在场上（作为"基座"），不被送墓，不被计入"素材"
- 因此：伽拉忒亚i的"不能作为超量召唤的素材"不阻止丁吉尔苏在伽拉忒亚i上stack summon

```python
def apply_use_restriction_with_xyz_change_exemption(C):
    """
    在ISD计算前检查USE_RESTRICTION是否影响XYZ_CHANGE_PATH。
    若受影响→从XYZ_CHANGE_PATH中豁免该限制。
    """
    for restriction in C.use_restrictions:
        if restriction.type == 'CANNOT_BE_XYZ_MATERIAL' and C.has_xyz_change_path():
            # XYZ_CHANGE_PATH（叠放召唤）绕过素材限制
            restriction.add_exemption('XYZ_CHANGE_PATH')
            # ISD_XYZ_CHANGE保持9.5高分不受影响
            # 仅标准XYZ素材路径（ISD_material）受限制影响
            
    # 同时检查反向：如果C是"被叠放"的目标（底下的怪兽）
    # 伽拉忒亚i作为被叠放基座时，其USE_RESTRICTION同样豁免
    for card_in_D in D:
        if card_in_D.has_xyz_change_path_targeting(C):
            for restriction in C.use_restrictions:
                if restriction.type == 'CANNOT_BE_XYZ_MATERIAL':
                    restriction.add_exemption('BEING_STACKED_BY_XYZ_CHANGE')
                    # 被叠放作为基座 ≠ 作为素材送墓

# 规则依据：OCG公式数据库裁定——
# "在上面重叠来超量召唤"的怪兽不是作为"超量素材"被使用，
# 而是作为"叠放目标"。两者在规则上不同。
```

**P45新增·仪式素材来源受限ISD修正（ritual_source_restriction·DIV-4修复）**：

当仪式召唤的素材来源被限定为"仅场上"时，ISD额外折扣：
```
if ritual_source == "ONLY_FIELD":  # 如"把自己场上的怪兽解放"（非"手卡·场上"）
    ISD_ritual *= 0.85  # 需场上先有怪，出场门槛更高
elif ritual_source == "HAND_AND_FIELD":  # 标准"手卡·场上"双来源
    ISD_ritual *= 1.0
```

**P45新增·Toon怪兽ISD/OBB机制（GAP-15修复）**：

Toon怪兽的特征：存在卡通世界时可直接攻击对方玩家（除非对方也控制卡通怪兽）；卡通世界被破坏时自身破坏。在ISD中：toon_dependency_discount = 0.85（需卡通世界在场才安全）；在OBB中：toon_direct_attack_bonus = 当对方无卡通怪兽时+0.5（直接攻击能力）。
```

`material_availability` ∈ [0, 1]，由以下因素决定：

**素材要求分析**：
从效果文本/召唤条件提取素材要求：

```
MaterialRequirement {
    min_monsters: int          # 最少怪兽素材数
    max_monsters: int | None   # 最多（如"1只以上"）
    specificity: float         # 素材精确度（0~1），对混合素材使用复合specificity（见§4.1.2.1）
    composite_specificity: float | None  # 混合素材的复合精确度（取瓶颈 × compact_penalty），若非混合素材则为None
    material_specificities: List[float]  # 每只素材的独立精确度列表（用于复合计算）
    requires_tuner: bool       # 是否需要调整（同调）
    requires_non_tuner: bool   # 是否需要非调整（同调·P27新增·GAP-1）
    requires_same_level: bool  # 是否需要同等级（超量）
    requires_extra_deck_monster: bool  # 素材必须是额外卡组怪兽（P27新增·ISSUE-5修复）
    required_monster_card_type: Enum | None  # 素材必须的具体怪兽卡类型（P27新增·ISSUE-5）：SYNCHRO/FUSION/XYZ/LINK/PENDULUM/RITUAL。当 requires_extra_deck_monster=True 且指定了类型时填充
    requires_field_spell: bool # 是否需要场地魔法
    archetype_restriction: str | None
    named_material: str | None # 指定素材卡名（如"青眼白龙"），复合适配存储第一个精确卡名约束
    named_materials: List[str] # 所有指定卡名素材列表（支持多个命名素材）
    at_least_one_must_match: ScopeCondition | None  # （新增）素材中至少有1只必须满足的约束（如"包含「科技属」调整的效果怪兽2只以上"中的至少1只必须是科技属调整怪兽）。与 archetype_restriction 不同：at_least_one 仅约束部分素材，其余可为任意
    atk_min: int | None        # 素材ATK下限约束（如"攻击力2500以上"）
    atk_max: int | None        # 素材ATK上限约束（如"攻击力1500以下"）
    def_min: int | None        # 素材DEF下限约束
    def_max: int | None        # 素材DEF上限约束
    level_min: int | None      # 素材等级下限约束
    level_max: int | None      # 素材等级上限约束
    extra_constraints: List[str] # 其他文本约束（无法结构化的条件，如"从额外卡组特殊召唤的怪兽"等）
    # === P56新增（FIX-6） ===
    summon_origin_constraints: List[ScopeCondition]  # P56-FIX-6：召唤起源约束（如"从额外卡组特殊召唤的怪兽"→SUMMON_ORIGIN:FROM_EXTRA_DECK）。与extra_constraints（字符串型兜底字段）的区别：summon_origin_constraints是结构化的ScopeCondition列表，可参与specificity计算和material_availability的定量估算。提取正则：`从额外卡组特殊召唤的怪兽`→SUMMON_ORIGIN:FROM_EXTRA_DECK；`从手卡特殊召唤的怪兽`→SUMMON_ORIGIN:FROM_HAND；`仪式召唤的怪兽`→SUMMON_ORIGIN:RITUAL_SUMMONED。素材specificity受SUMMON_ORIGIN约束的影响：FROM_EXTRA_DECK→quality×0.65（约65%的场上额外卡组怪兽是正规出场的），FROM_GY→quality×0.25。P56新增·ARCH-1/FIX-6
    relational_constraints: List[RelationalConstraint]  # 素材间关系性约束（如"相同种族""属性不同""等级合计为X"等）
}
```

`specificity` 计算（静态默认值，若 D 可用则替换为动态值）：
- 素材要求精确卡名 → 0.1（极难凑）
- 素材要求字段 → 0.3
- 素材要求种族+属性 → 0.5
- 素材要求种族（仅种族约束，无属性/字段限定）→ 0.55 | **P28新增·GAP-3修复**：纯种族约束介于"种族+属性"(0.5)和"种族或属性"(0.6)之间。仅按种族筛选（如"机械族怪兽2只"），不含属性的二级过滤。类似单维度约束的宽松版本 |
- 素材要求种族或属性 → 0.6
- 素材要求"N星怪兽×M"且等级N为固定值 → 0.75（比"任意怪兽"窄，比"字段"通常宽）
  **P35新增·ISSUE修复**：min_monsters数量折扣——对超量素材行，min_monsters（素材数量M）直接影响出场难度。M=2是超量怪兽的标准门槛（大多数Rank 3-4 XYZ怪兽需要2只素材），M≥3则显著提高了场面资源要求（需凑齐3只同等级怪兽）。修正规则：
  - M=2（标准门槛）→ 不额外折扣（specificity维持原值）
  - M=3 → specificity × (2/3) ≈ ×0.667（需要多1只同等级怪兽，资源门槛约+50%）
  - M=4 → specificity × (2/4) = ×0.50（极少见的4素材超量，资源门槛极高）
  - M≥5 → specificity × (2/M)，下限×0.25（理论极值，如5素材超量）
  - 此折扣在等级密度分化修正**之后**叠加：`final_specificity = static_specificity × level_density_factor × (2 / max(min_monsters, 2))`
  - 对融合/链接/同调怪兽的素材数量折扣同理适用（min_monsters > 2 时统一应用），因为这些召唤方式同样需要更多场面资源
  **P30新增·ISSUE-3 等级密度分化修正**：固定等级约束对所有等级默认统一为 specificity=0.75，但不同等级的怪兽在全卡池中的密度差异显著。低等级（Lv1-2）怪兽在全卡池中占比约8~10%，远低于中等级（Lv3-4，约 40~50%）和高等级（Lv5+，约 35~40%）。因此"1星怪兽×2只以上"比"4星怪兽×2"的实际出场难度更高——卡池中可用的 Lv1 怪兽更少、更难凑齐2只。修正规则：
  - Lv1：specificity ×0.85（0.75→0.6375）。等级1怪兽极少（约5~8%），凑齐2只同名星级的难度显著高于Lv4
  - Lv2：specificity ×0.92（0.75→0.69）。等级2怪兽略多于Lv1（约8~12%）
  - Lv3：specificity ×0.97（0.75→0.7275）。等级3怪兽密度接近中位值
  - Lv4：specificity ×1.0（0.75→0.75，不变）。等级4是"最拥挤"的等级带，怪兽数量最多
  - Lv5+：specificity ×1.02（0.75→0.765）。高等级怪兽虽数量少，但上级怪兽常带有自身特召能力（降低了凑素材难度）
  - 此修正在动态 density 计算（基于 D 中符合等级约束的怪兽密度）之后叠加——即：`final_specificity = static_specificity × level_density_factor × (1 + 0.5 × min(density_in_D, 1.0))`
  - level_density_factor 基于固定等级 N 的全局卡池占比估计（非依赖 D 数据，因 D 的等级分布可能歪曲真实密度）
- 素材要求"N星以上/以下怪兽"（等级范围约束） → 0.85（范围更宽）
- 素材要求"任意怪兽" → 1.0
- 要求"N只以上怪兽" → 0.7 × (1 - 0.1×(N-2))。**当 N 不确定时（如"2只以上"）**：取 N = floor((min_monsters + 典型上限) / 2) 作为平均指导值。若 max_monsters=None → 取典型上限 = min_monsters + 2（如"2只以上"→N=3, specificity=0.7×(1-0.1)=0.63）。若 max_monsters 已指定 → N = ceil((min+max)/2)
- 素材要求"同调怪兽+同调怪兽"等额外怪兽作为素材 → 0.2（极难凑，需先出其他额外怪兽）
- 素材要求"同调怪兽1只以上"等单一额外卡组怪兽作为素材（P27新增·ISSUE-5修复）→ 0.35（阶跃式素材要求——玩家必须先同调/融合/超量/链接召唤出1只符合类型的额外卡组怪兽，才能将其作为素材出此卡。strictly 低于纯字段(0.3)但高于"任意怪兽"(1.0)。`requires_extra_deck_monster=True` 触发此特异性。若同时有字段约束（如"「字段」同调怪兽1只以上"）→ 复合 specificity = 0.30（字段）×0.85（同调怪兽约束）=0.255，再取 min(0.255, 0.35) = 0.255）
- 素材要求"包含字段X的怪兽"（素材中至少1只属于字段X） → 0.5（比纯字段宽，比任意窄）
- 素材要求"包含X的调整的效果怪兽"（素材中至少1只满足X+调整+效果怪兽，其余可任选） → 0.35（至少1只有三重约束，但其余自由，综合难度介于字段(0.3)和任意怪兽(1.0)之间）
  - **at_least_one_must_match 的特殊特异性计算**：
    - at_least_one_spec = 该约束自身的 specificity（如"字段+调整+效果怪兽"= 多重 AND 复合取 min×0.85²）
    - free_slot_spec = 1.0（自由素材为任意怪兽）
    - composite_specificity = at_least_one_spec × 0.5 + free_slot_spec × 0.5（至少要1只满足约束 + 其余任意，取加权平均）
    - 例如「科技属」调整(0.3) + 效果怪兽(0.75) → AND复合 ≈ 0.3 × 0.85¹ = 0.255，混合 specificity = 0.255 × 0.5 + 1.0 × 0.5 = 0.628
    - 提取正则：`包含「([^」]+)」调整的效果怪兽` / `包含.{0,10}调整.{0,10}效果怪兽`

**P48新增·融合ISD素材约束细化与融合魔法可达性（GAP-11/GAP-12修复）**：融合怪兽的ISD不仅取决于素材specificity，还需考虑：(1) 精确卡名素材惩罚——每张指定卡名素材ISD-1.0（从effect_text前段素材行提取「」括号数）；(2) 字段约束素材惩罚——每张字段约束素材ISD-0.5；(3) 素材总数惩罚——素材≥3时每多1张-0.8。同时检测D中是否有融合手段：(a) 有FUSION_SUMMON原子的效果卡→+0.3/张；(b) 有含"融合"关键词的卡→+0.5。融合魔法可达性bonus上限1.5。详见代码acc.py中`_calculate_isd`的FUSION分支 |

**P48新增·额外卡组出场成本计入EFF（GAP-18/INFRA-6修复）**：额外卡组怪兽（融合/同调/超量/链接）的EFF分母中计入隐性成本：(1) 素材消耗基础成本2.5（至少2张素材≈2.5手卡资源）；(2) 卡位机会成本0.3（1/15额外卡组位占用）。合计额外成本+2.8计入EFF分母，降低额外卡组怪兽的"性价比"评分——反映"需要投入主卡组资源+额外卡组卡位"的隐性门槛 |
- 素材要求"攻击力2500以上"（ATK范围约束）→ 0.80（比等级范围略窄，高ATK怪兽数量少于低ATK）
- 素材要求"攻击力X以下"（ATK范围约束）→ 0.90（低ATK怪兽更多，范围更宽）
- 素材要求"守备力X以上/以下" → 类比 ATK 范围，0.85~0.90

**动态 specificity 修正**（基于 D 中符合条件的怪兽密度）：
当 D 可用时，对非精确卡名的素材约束做密度修正，使 specificity 更符合实际卡组环境：

```
# 对于 种族/属性/等级/ATK 范围等全局约束：
qualifying_count = 统计 D 中满足该约束的怪兽数量
total_monsters_in_D = D 中怪兽卡总数
# 密度越高的约束越宽（specificity 上调）
density = qualifying_count / max(total_monsters_in_D, 1)
# 密度调整：若 D 中 80% 怪兽都满足约束 → 约束极宽松
dynamic_specificity = static_specificity × (1 + 0.5 × min(density, 1.0))
# 上限：static_specificity × 1.5（即最高放松 50%）
# 下限：static_specificity（不会因密度低而更严，保留静态值作为最差情况）

# 对于字段约束：
arch_count = 统计 D 中属于该字段的怪兽数量
# 字段怪兽密度越高 → 更容易满足
arch_density = arch_count / max(total_monsters_in_D, 1)
dynamic_specificity = static_specificity × (1 + 0.4 × min(arch_density, 1.0))
# 上限：static_specificity × 1.4

# 示例：影依卡组中"光属性怪兽"仅占 5/30 ≈ 0.17 → density=0.17
# dynamic_specificity = 0.80 × (1 + 0.5 × 0.17) = 0.80 × 1.085 = 0.868
# 相比静态值 0.80，略微收紧（因为 D 中光属性怪兽密度低，光属性素材实际上更稀有）
# 注意：此例中 density 低导致 specificity 仍接近原值，体现"非字段相关属性在 D 中掺杂"的额外稀缺性
```

**素材筛选特定来源的额外加成**：
- 若素材可以从卡组直接送墓（如"从卡组把融合素材送去墓地"）→ material_reachability 额外 +0.5（不需抽到素材手）
- 此加成已在 §4.1.2.2 素材可达性中通过 召唤方式可用性 +0.5（接触融合类）体现

**素材间关系性约束（RelationalConstraint）**：

当素材要求不是独立约束而是素材之间的关系时（如"相同种族而属性不同的怪兽×2"），使用 RelationalConstraint 结构建模：

```
RelationalConstraint {
    constraint_type: Enum
    # RELATION_SAME_RACE（种族相同）
    # RELATION_DIFFERENT_ATTRIBUTE（属性不同）
    # RELATION_SAME_ATTRIBUTE（属性相同）
    # RELATION_DIFFERENT_RACE（种族不同）
    # RELATION_SAME_LEVEL（等级相同）
    # RELATION_LEVEL_SUM_EQ（等级合计 = X）
    # RELATION_LEVEL_SUM_GE（等级合计 ≥ X）
    # RELATION_LEVEL_SUM_LE（等级合计 ≤ X）
    # RELATION_ATK_SUM_GE（攻击力合计 ≥ X）
    sum_value: int | None     # 合计值（用于 LEVEL_SUM_* / ATK_SUM_* 等含数值的约束）
}
```

**关系性约束对 specificity 的影响**：
- 关系性约束（如"相同种族"）不能简单等同于独立约束（如"必须是战士族"）
- "相同种族"：两只怪兽可以是任意种族（只要相同），候选空间远大于"必须是战士族"
- "属性不同"：两只怪兽属性不能相同，缩小了候选组合（若第一只是光属性，第二只不能是光）
- 计算方式：先忽略关系性约束，分别计算每只素材的 specificity（对"任意怪兽"即 1.0），再应用关系性约束折扣：
  - RELATION_SAME_RACE → 总 specificity × 0.70（"只要同种族"比"指定种族"宽松约30%）
  - RELATION_DIFFERENT_ATTRIBUTE → 总 specificity × 0.75（"属性不同"缩小组合空间约25%）
  - RELATION_SAME_ATTRIBUTE → 总 specificity × 0.65
  - RELATION_LEVEL_SUM_EQ → 总 specificity × 0.60（等级合计精确约束，更窄）
  - RELATION_LEVEL_SUM_GE / LE → 总 specificity × 0.75
  - 多个关系性约束同时存在 → 乘数累乘（如"相同种族"+"属性不同" → ×0.70×0.75 = ×0.525）

**示例（至爱英雄 火焰翼侠）**：
- 素材：相同种族而属性不同的怪兽×2
- 每只素材单独 specificity = 1.0（任意怪兽）
- 关系性约束折扣 = 0.70（同种族）× 0.75（属性不同）= 0.525
- 最终 static_specificity = 1.0 × 0.525 × 0.95(compact_penalty, n=2) = **0.499**
- 对比：若错误地当作"指定种族×2"计算 → specificity = 0.80 × 0.95 = 0.76（低估了素材凑齐难度约35%）

##### 4.1.2.1 混合精确度素材的复合 specificity 计算

当素材要求包含多个独立约束（如"「阿不思的落胤」＋攻击力2500以上的怪兽"），即多个素材各自有不同的精确度时，使用以下复合计算方法：

```
# 1. 对每只素材分别计算其单独的 specificity_i
素材1: 「阿不思的落胤」（精确卡名） → spec₁ = 0.1
素材2: 攻击力2500以上的怪兽（ATK范围） → spec₂ = 0.80

# 2. 复合 specificity 取瓶颈（最窄的素材是瓶颈）
composite_specificity = min(spec₁, spec₂, ..., specₙ) × compact_penalty

# 3. 紧凑惩罚（素材越多越难凑齐所有素材同时可用）
compact_penalty = 0.95^(n-1)  # n = 素材组合数
# 例：n=2 → 0.95^(1) = 0.95
#     n=3 → 0.95^(2) = 0.9025

# 4. 对于混合类型约束（如既有精确卡名又有ATK范围），
#    每种约束类型需对应 MaterialRequirement 中的独立字段：
#    - named_material 存储精确卡名
#    - atk_min / atk_max 存储 ATK 范围
#    - level_min / level_max 存储等级范围
```

**示例计算（灰烬龙 落胤龙）**：
- 素材1 specificity = 0.1（精确卡名）
- 素材2 specificity = 0.80（ATK ≥ 2500）
- composite = min(0.1, 0.80) × 0.95 = **0.095**

**MaterialRequirement 结构扩展**（支持非名称约束的素材条件）：
- 从素材文本中提取等级/阶级数字：`(\d+)星怪兽` → 该数字 N 为指定等级
- 若素材同时包含等级范围（如"等级4以下的怪兽×2"）→ 使用"等级范围约束"规则 specificity = 0.85
- 若素材为固定等级（如"3星怪兽×2"）→ 使用"固定等级约束"规则 specificity = 0.75
- 若素材无等级约束（如"怪兽×2"）→ 按"任意怪兽"规则 specificity = 1.0

**单素材多约束的复合 specificity 计算（P21修复·新增）**：

当单个素材包含多个约束维度（如"5星以上的暗属性怪兽"同时有等级范围+属性约束），使用以下法则：

```
# 单素材内的 AND 约束复合规则（与 scopes_groups 的 AND 规则对齐）
single_material_specificity = min(各约束维度的 specificity) × 0.85^(k-1)
# 其中 k = 该素材的约束维度数
#
# 示例："5星以上的暗属性怪兽"
#   LEVEL_GTE specificity = 0.85
#   ATTRIBUTE specificity = 0.80
#   k = 2（两个约束维度）
#   single_material_specificity = min(0.85, 0.80) × 0.85^(2-1) = 0.80 × 0.85 = 0.68
#
# 区别于多素材的 compact_penalty（0.95^(n-1)）：
#   单素材内的 AND 约束更窄（multiple AND conditions narrowing the same card pool），
#   因此使用更激进的折扣 0.85^(k-1)
#   而多素材组合中不同素材池互不重叠，瓶颈效应被 0.95^(n-1) 温和建模
```

**完整 composite_specificity 计算流程**：
```
# 步骤1：对每只素材，计算其单素材 specificity（处理单素材内多约束）
spec1 = single_material_specificity(素材1)
spec2 = single_material_specificity(素材2)
# ...

# 步骤2：多素材复合（取瓶颈 × 紧凑惩罚）
composite_specificity = min(spec1, spec2, ..., specN) × 0.95^(N-1)
```

**完整示例（娱乐伙伴 机炮食尸鬼）**：
- 素材1：「娱乐伙伴」怪兽（字段约束，k=1）→ spec1 = 0.30
- 素材2：5星以上的暗属性怪兽（等级+属性，k=2）→ spec2 = min(0.85, 0.80) × 0.85^(1) = 0.68
- N = 2（两个素材）
- composite = min(0.30, 0.68) × 0.95^(1) = 0.30 × 0.95 = **0.285**

**召唤方式可用性分析**：
扫描 D 中所有卡，判断：

1. **融合怪兽**：D 中是否有融合魔法/效果？
   - 有"融合"字段魔法 → +0.4
   - 有能检索融合魔法的卡 → +0.2
   - 有"接触融合"能力的卡 → +0.5（不依赖融合魔法）
   - 自身有"把自己场上...送入墓地...从额外卡组特殊召唤（视为融合召唤）"→ availability = 1.0

2. **同调怪兽**：D 中是否有调整怪兽？
   - 有调整怪兽 且 其等级+非调整等级 能凑出目标等级 → 每种组合 +0.05（上限+0.5）
   - 有能从卡组/手卡拉出调整的卡 → +0.1 each

3. **超量怪兽**：D 中同等级怪兽的密度？
   - 对每个等级 L，计算 D 中级 L 的怪兽数量。若目标 Rank = L 且 count(L) ≥ 3 → +0.3
   - 有"叠光"类效果的卡（如"在自己场上1只超量怪兽上重叠进行超量召唤"）→ +0.4

4. **链接怪兽**：D 中能轻易产场值的卡？
   - 计算 D 中所有卡的"单卡产场值"（SS + TOKEN），取中位数。若中位数 ≥ 2 → +0.3；≥ 3 → +0.5

##### 4.1.2.2 素材可达性（Material Reachability）

对于额外卡组怪兽，除了检查 D 中是否有融合魔法/调整怪兽/同等级怪兽（召唤方式可用性）之外，还需分析素材本身的检索/出场难度：

```
material_reachability = 0

# 1. 命名素材可达性
for each named_material in requirements.named_materials:
    for each X in D:
        if X.name == named_material:
            # 该素材在卡组中，进一步检查其 ISD（是否容易出场/上手）
            material_reachability += 1.0
        if X 能检索 named_material:
            material_reachability += 1.5  # 可检索比直接投入更好
    # 若该命名素材自身可从卡组被检索
    if named_material 在 D 中被 ≥1 张卡检索:
        material_reachability += 2.0

# 2. ATK范围素材可达性
if requirements.atk_min is not None or requirements.atk_max is not None:
    qualifying_count = 0
    for each X in D where X.card_type == MONSTER:
        atk = X.atk if X.atk != "?" else 1500
        if (atk_min is None or atk >= atk_min) and (atk_max is None or atk <= atk_max):
            qualifying_count += 1
    # 归一化：有 ≥3 张合格的ATK范围怪兽 → 等于"容易凑足"
    ratio = qualifying_count / max(len([c for c in D if c.card_type == MONSTER]), 1)
    material_reachability += min(3.0, qualifying_count) * 0.5  # 最多+1.5

# 3. 字段素材可达性
if requirements.archetype_restriction is not None:
    arch_count = count_cards_with_archetype(D, requirements.archetype_restriction)
    material_reachability += min(2.0, arch_count * 0.4)

# 4. 种族/属性约束素材可达性
# （类似逻辑，扫描D中符合条件的怪兽密度）

# 标准化到 [0, 1] 贡献
material_reachability_normalized = clamp(material_reachability / 5.0, 0, 1)
```

**素材可达性对 ISD_ED 的贡献**：
```
# 扩展的 material_availability 公式
material_availability = 
    (specificity × 0.3 + summon_method_availability × 0.4 + material_reachability_normalized × 0.3)
    × (1 if 该卡有自己的特殊召唤手段 else 0.5)  # 收紧：从 0.8 改为 0.5
    × (1 if 该卡无SUMMON_RULE约束 else 1.0)  # SUMMON_RULE已在specificity和material_reachability中体现

# 若该卡有 SUMMON_RULE 效果（如"这张卡用融合召唤才能从额外卡组特殊召唤"），
# 则所有替代出场路径（如"从额外卡组特殊召唤1只怪兽"的泛用卡）均被禁用。
# 该约束已在上述公式中通过以下方式体现：
#   1. SPECIFICITY 中已考虑召唤方式限制（如融合怪兽默认低specificity）
#   2. 替代出场路径的 material_availability 公式中 ×0.5 比常规 0.8 更严格
```

素材可达性的引入意味着：即使 D 中有融合魔法（召唤方式可用性高），但若素材本身极难上手/出场（如需要精确卡名的怪兽而 D 中无检索手段），ISD_ED 也会相应降低。

若扫描后 D 中完全无法满足召唤条件 → material_availability = 0 → ISD = 0（该卡在此卡组中无法使用）。

**灵摆怪兽**：
需同时考虑：
- 作为怪兽的 ISD（同主卡组怪兽或灵摆召唤的可出性）
- 作为灵摆卡（放置在灵摆区）的 ISD：PENDULUM_PLACEMENT_ISD = 9.5（从手卡直接放置到灵摆区，不占通召权，类似于魔法卡发动。略低于10.0因为会被对方灵摆刻度挤压）
- 取两者较高值作为 ISD：`ISD = max(base_ISD, PENDULUM_PLACEMENT_ISD)`
- 在 EFF 的 requires_normal_summon 判定中，若能通过 PENDULUM_PLACEMENT 路径出场 → requires_normal_summon = False

灵摆召唤的可出性 = 0.7（基础）+ 0.3 × (D中有灵摆刻度能凑出目标等级的灵摆卡数 / D中灵摆卡总数)。

#### 4.1.3 魔法卡

多数魔法卡 ISD = 10.0（直接发动，无特殊要求）。

**仪式魔法**除外：
- ISD = 6.0（需要仪式怪兽在手/场 + 凑齐解放素材）
- 若 D 中有能检索仪式魔法/仪式怪兽的卡 → +1.0 each（上限+3.0）

**场地魔法**：ISD = 9.5（可直接发动，但会被对方场地顶掉）。

**速攻魔法**：ISD = 9.0（通常只能在自己回合发动，但盖放后可在对方回合发动）。

**隐式发动条件修正（P20修复·新增·§4.1.3）**：
部分魔法/陷阱卡的效果文本中未显式写"自己场上有...的场合才能发动"（ON_ACTIVATION_CONDITIONAL），但其效果的作用对象隐含着"需要特定区域有卡"的前提。例如"双方的灵摆区域的卡全部破坏"——若双方灵摆区均无卡，发动此卡将破坏0张，等于空发亏1张卡而无收益。

检测规则：
1. 检查效果的前段操作是否指定了特定目标区域（如"灵摆区域"、"主要怪兽区域"等）
2. 若指定了区域且操作是破坏/去除/弹回，推断隐式条件："该区域至少需要1张卡"
3. 隐式条件扣分 = -2.0 + P(该区域有卡) × 1.5
   - P(灵摆区域有卡) = 0.35（仅灵摆卡组使用灵摆区，且不是每局都有卡在灵摆区）
   - P(场上有怪兽) = 0.90（几乎每局都有）
   - P(双方场上有怪兽) = 0.80
4. ISD_adjusted = base_ISD × (1 - 0.2 × (1 - P(区域有卡)))
   - 例：P=0.35（灵摆区）→ ISD × 0.87（折扣约13%）
   - 此折扣在 COND 中也有对应扣分：隐式条件扣分 = -1.5 + P(区域有卡) × 1.5

**"对手卡组类型依赖"的专项评分（P20修复·§4.1.3）**：
部分卡片本质是"针对性科技卡"（如"摇晃的目光"是灵摆内战神器、对非灵摆卡组废纸），但框架除 MAT 外的所有维度都假定 D 中生效。针对此类卡，在 ISD 中引入适用范围折扣：

```
relevance_scope_discount = 1.0

# 检测效果是否仅对特定卡组类型有效
if C 的效果仅在特定zone（如灵摆区）操作:
    # 灵摆区操作 = 仅在灵摆卡组对局中有价值
    pendulum_relevance = D中灵摆怪兽占比 × 0.6 + (1 - 对手非灵摆时此卡无用概率)
    relevance_scope_discount = min(1.0, 0.5 + pendulum_relevance)
    # 默认：0.5（50%对局有用，50%对局无用）
    # 若 D 是灵摆卡组：pendulum_relevance ≈ 1.0 → discount ≈ 1.0（不折扣）
    # 若 D 是非灵摆卡组：pendulum_relevance ≈ 0.0 → discount ≈ 0.5（大幅折扣）

ISD = base_ISD × relevance_scope_discount
```

此折扣不仅影响 ISD，也在 ICP 中通过 symmetry_multiplier 和隐式条件折扣得到部分反映（双方对称破坏的己方代价已在 owner 维度中扣减）。

#### 4.1.4 陷阱卡

基础 ISD = 7.0（需要盖放一回合才能发动）。

**情境触发式陷阱的 ISD 微分调整**：

并非所有通常陷阱的 ISD 都固定为 7.0。根据触发条件的苛刻程度，在基础值上做以下修正：

| 触发条件类型 | ISD 调整 | 说明 |
|-------------|---------|------|
| 泛用反击/无效类（可在对方大部分操作时发动）| +1.5 | 如"神之宣告"类：几乎总能找到发动时机，实际 ISD 接近 8.5 |
| 通常陷阱触发条件为 ON_ANY（可从手卡/场上任意发动）| +1.0 | 灵活性强 |
| 战斗阶段触发（ON_ATTACK_DECLARED, ON_BATTLE_DAMAGE 等）| -0.5 | 需要对方进行战斗操作 |
| 伤害步骤触发（ON_DAMAGE_STEP 及其子阶段）| -1.0 | 极窄窗口，对方可能不进入伤害步骤或不攻击 |
| 仅对方回合触发（trigger_constraint == OPPONENT_TURN）| -0.5 | 窗口缩小到对手回合 |
| 仅自己回合触发（trigger_constraint == OWN_TURN）| -0.3 | 窗口缩小到自己回合 |
| 复合触发（AUTO_APPLY_FLAG_THEN_TRIGGER）| -1.5 | 需要两个事件连续满足，实际可达性更低 |
| 含额外场上条件（CONDITIONAL_IGNITION / ON_ACTIVATION_CONDITIONAL）| -1.0 | 需要额外满足场上条件 |
| 含 TriggerConstraint 的任何约束 | -0.3 / 约束 | 每个 TriggerConstraint 使窗口收窄 |

修正后 ISD = clamp(base + adjustments, 3.0, 10.0)。

（续下）

**原有修正**（叠加在上述情境修正之上）：

| 修正 | ISD 调整 |
|------|---------|
| 有"可以从手卡发动" | ISD = 10.0（同手坑） |
| 有"这张卡发动的回合自己不能..." | ISD -= 1.0（自肃惩罚） |
| 是"反击陷阱" | ISD += 1.0（Spell Speed 3） |
| 永续陷阱 | ISD += 0.5（留在场上持续影响） |

### 4.2 检索可达性（SEARCH_ACC）

扫描己方卡组 D 中除 C 外的每张卡 X，判断 X 是否能从卡组调出 C：

**P45新增·SEARCH_ACC卡片类型scope精确匹配（GAP-5修复）**：
当某卡的检索scope限定为特定卡片类型时（如"把1只「巳剑」怪兽加入手卡"中的"怪兽"限定），SEARCH_ACC在匹配时需检查目标卡片C的card_type是否在scope允许的范围内。若scope含 CARD_TYPE:"怪兽" 或 MONSTER_CARD_TYPE 约束 → 仅怪兽卡可被匹配；若scope含 "卡"（无"怪兽"限定）→ 魔法·陷阱·怪兽卡均可被匹配。示例：巳剑之勾玉（SPELL）不能被"巳剑怪兽"scope的检索卡检索（如麁正效果①），但可被"巳剑卡"scope的回收卡回收（如草那艺效果①）。在SEARCH_ACC计算中，只有scope允许的card_type的卡才计入searchability得分。

```

**额外卡组怪兽的独立检索/召唤可达性**（Extra Deck Accessibility, EDA）：

对于 card_type == MONSTER 且 monster_type ∈ {FUSION, SYNCHRO, XYZ, LINK} 的额外卡组怪兽，其可达性路径与主卡组怪兽完全不同。以下独立计算：

```
EDA = 0

for each X in D (X ≠ C):
    for each effect in X.effects:
        # 直接从额外卡组特殊召唤（无视正规手续）
        if effect 能从额外卡组特殊召唤怪兽（source_locations 含 EXTRA_DECK）:
            if 范围匹配(C):  EDA += 3.5  # 最高价值：绕过正规出场
        
        # 从额外卡组加入手卡（如字段检索含额外怪兽）
        if effect 能将卡从额外卡组加入手卡:
            if 范围匹配(C):  EDA += 2.5
        
        # 字段检索（同一字段的检索卡通常能检索额外卡组怪兽）
        if effect 为 SEARCH_ARCHETYPE:
            if C 属于该字段:  EDA += 1.5
        # （ISSUE-6澄清）对额外卡组怪兽：SEARCH_ARCHETYPE的+1.5贡献语义是"间接帮助凑齐融合/同调/超量/链接素材"，
        # 而非"直接检索C自身到手上"。在DATA可用时，此贡献应校准为 TO 中的"素材供给协同"而非 SEARCH_ACC 的直接检索。
        # 若D不可用 → 保留+1.5作为保守乐观估计（默认假设字段检索卡能间接帮助C出场）
        
        # 素材凑齐便利度（仅对 C 所需素材类型）
        # 如 C 需要 2 只 Lv.3 怪兽，D 中能产出/检索 Lv.3 怪兽的卡 → 间接提升可达性
        if C.monster_type == XYZ and C.rank is not None:
            if X.level == C.rank and X 能被通常召唤/特召上场:
                EDA += 0.3  # 每张可用的同等级怪兽提升可达性
        if C.monster_type == SYNCHRO:
            if X.is_tuner and X 的等级能与 D 中某卡凑出 C 的等级:
                EDA += 0.3
```

**EDA 标准化**：EDA = min(10, EDA / (deck_size / 40) × 5)

在 SEARCH_ACC 中整合 EDA：
- 若 C 是主卡组怪兽 → SEARCH_ACC 使用主卡组检索逻辑（原逻辑）
- 若 C 是额外卡组怪兽 → SEARCH_ACC = max(主卡组逻辑结果, EDA)（取两条路径的最优可达性）
- 例外：若 C 的 monster_type == PENDULUM 且可同时作为怪兽和灵摆刻度 → 取两者较高值

**主卡组怪兽检索逻辑**（保持原样）：

```
searchability = 0

for each X in D (X ≠ C):
    for each effect in X.effects:
        if effect 能将卡从卡组加入手卡:
            if 范围匹配(C):  searchability += 2.0  # 精确检索上手
        if effect 能将卡从卡组特殊召唤:
            if 范围匹配(C):  searchability += 3.0  # 直接从卡组拉到场上
        if effect 能将卡从卡组送去墓地:
            if 范围匹配(C):  searchability += 0.5  # 堆墓（需后续苏生，价值打折）
```

**范围匹配算法**（支持复合 scopes 的 AND 匹配）：

> **P38·G5澄清**：SEARCH_ACC的范围匹配是泛型机制——当D中有「一对一」（scope: LEVEL_EXACT(1) + source: DECK + output: SS），任何Lv1的怪兽C匹配 `LEVEL_EXACT(1)` → searchability+=3.0。同理，「汪分之一机会」（scope: LEVEL_EXACT(1) + search to hand）→ searchability+=2.0。Lv2~Lv12的专属支撑卡也走同一条匹配路径，无需逐等级硬编码分支。原分析G5误认为"Lv1专属路径未建模"，实际是当时未在文档中显式展示LEVEL_EXACT scope在SEARCH_ACC中的匹配过程。

```
def matches(card_in_deck, scopes_groups: List[ScopeGroup]) -> bool:
    """ScopeGroup 之间为 OR 关系，任一 ScopeGroup 全部满足 → 整体满足"""
    if not scopes_groups:  # 空 scopes_groups = 无限制
        return True
    for group in scopes_groups:
        if matches_group(card_in_deck, group):  # 任一 group 全部满足
            return True
    return False

def matches_group(card_in_deck, group: ScopeGroup) -> bool:
    """ScopeGroup 内所有 scope 条件必须同时满足（AND 语义）"""
    if not group.scopes:
        return True
    for scope in group.scopes:
        if not match_single_scope(card_in_deck, scope):
            return False
    return True

def match_single_scope(card_in_deck, scope: ScopeCondition) -> bool:
    if scope.type == EXACT_NAME:
        return card_in_deck.name == scope.value
    if scope.type == ARCHETYPE or scope.type == ARCHETYPE_MONSTER or scope.type == ARCHETYPE_CARD:
        # ARCHETYPE_CARD / ARCHETYPE_MONSTER 均基于 archetypes 匹配，
        # CARD_TYPE/MONSTER 的区分在 quality_multiplier 中体现
        return scope.value in card_in_deck.archetypes
    if scope.type == RACE:
        return card_in_deck.race == scope.value
    if scope.type == ATTRIBUTE:
        return card_in_deck.attribute == scope.value
    if scope.type == LEVEL:
        if scope.operator == LTE:
            return card_in_deck.level <= int(scope.value)
        elif scope.operator == GTE:
            return card_in_deck.level >= int(scope.value)
        else:
            return card_in_deck.level == int(scope.value)
    if scope.type == ATK_RANGE:
        return scope.min <= card_in_deck.atk <= scope.max
    if scope.type == CARD_TYPE:
        # 匹配卡片类型：MONSTER / SPELL / TRAP
        ct = card_in_deck.card_type.name  # "MONSTER" / "SPELL" / "TRAP"
        if scope.value in ("魔法·陷阱卡", "魔法卡或陷阱卡"):
            return ct in ("SPELL", "TRAP")
        elif scope.value in ("魔法卡",):
            return ct == "SPELL"
        elif scope.value in ("陷阱卡",):
            return ct == "TRAP"
        elif scope.value in ("怪兽卡", "怪兽"):
            return ct == "MONSTER"
        return False
    if scope.type == MONSTER_CARD_TYPE:
        if card_in_deck.card_type.name != "MONSTER":
            return False
        # P39-2修复·MONSTER_CARD_TYPE中文→枚举映射
        # scope.value 是从正则提取的中文文本（如"通常怪兽"、"融合怪兽"等）
        # 需映射到 Card.monster_type.name 的枚举值（如 "NORMAL"、"FUSION" 等）
        MONSTER_TYPE_CN_TO_ENUM = {
            "通常怪兽": "NORMAL",
            "效果怪兽": "EFFECT",
            "融合怪兽": "FUSION",
            "同调怪兽": "SYNCHRO",
            "超量怪兽": "XYZ",
            "链接怪兽": "LINK",
            "连接怪兽": "LINK",  # 链接/连接同义
            "仪式怪兽": "RITUAL",
            "灵摆怪兽": "PENDULUM",
        }
        enum_value = MONSTER_TYPE_CN_TO_ENUM.get(scope.value, scope.value.upper())
        return card_in_deck.monster_type.name == enum_value
    if scope.type == SUMMON_TYPE:
        # 此类型用于 trigger_constraint，不在 isd 匹配中使用
        return True  # 默认通过，在TI匹配时由TriggerConstraint处理
    if scope.type == BATTLE_POSITION:
        # 表示形式匹配（动态属性，不在静态card匹配中使用）
        return True  # 默认通过
    if scope.type == CONTROL:
        # 控制者匹配："自己场上" / "对方场上"
        # 静态匹配中无法判断 → 默认通过（由 TO/TI 动态检查）
        return True
    if scope.type == ABILITY:
        if scope.value == "TUNER":
            return card_in_deck.is_tuner == True
        elif scope.value == "GEMINI":
            return card_in_deck.is_gemini == True
        elif scope.value == "SPIRIT":
            # **P41-2修复**：同时检查数据库标志位和效果文本推断
            return card_in_deck.is_spirit == True or card_in_deck.inferred_spirit == True
        elif scope.value == "FLIP":
            return card_in_deck.is_flip == True
        elif scope.value == "TOON":
            return card_in_deck.is_toon == True
        elif scope.value == "UNION":
            return card_in_deck.is_union == True
        return False
    if scope.type == SPATIAL:
        # 空间关系匹配（P18修复）：在静态 card 匹配中无法评估——SPATIAL 依赖场上布置
        # 默认返回 True（在动态 TI/TO 匹配中由实际场面状态判定）
        return True
    if scope.type == ZONE:
        # 区域约束匹配（P18修复）：静态 card 匹配中无法判定区域占用
        # 默认返回 True（在动态 ISD/出场路径判定中处理）
        return True
    if scope.type == CHAIN_REFERENCE:
        # 链式参照（"那张卡"）：仅指代触发事件的源卡
        # 静态匹配无法判定，默认返回 True
        return True
    if scope.type == ANY_MONSTER:
        return card_in_deck.card_type == MONSTER
    if scope.type == ANY_CARD:
        return True
    return False
```

**范围提取**：从原子效果的 effect_text 中提取 scope 条件。
- 单条件 → 单个 ScopeCondition 包在单个 ScopeGroup 中
- 多 AND 条件（如"雷族·光属性·4星怪兽"）→ 多个 ScopeCondition 放在同一 ScopeGroup 中
- OR 选择条件（如"A或者B"）→ 两个 ScopeGroup，各含一个 ScopeCondition
- 识别 "或者" 关键词来分割 OR 候选

**Scope 提取正则库**（简体中文 + 英文 + 日文）：

```python
# === 种族提取 ===
RACE_PATTERNS = [
    r'([\u4e00-\u9fff]+)族',                              # 中文：雷族/龙族/战士族
    r'([A-Z][a-z]+(?:-Type)?)',                             # 英文：Dragon/Thunder/Warrior
    r'([\u30a0-\u30ff]+)族',                               # 日文：ドラゴン族
]

# === 属性提取 ===
ATTRIBUTE_PATTERNS = [
    r'([光暗地水炎风神])属性',                              # 中文：光属性
    r'(LIGHT|DARK|EARTH|WATER|FIRE|WIND|DIVINE)',          # 英文
    r'(光|闇|地|水|炎|風|神)属性',                          # 日文
]

# === 等级/阶级提取 ===
LEVEL_PATTERNS = [
    r'等级(\d+)',                                          # 中文
    r'[Ll]evel\s*(\d+)',                                   # 英文
    r'レベル(\d+)',                                        # 日文
]

# === 字段提取 ===
ARCHETYPE_PATTERNS = [
    r'「([^」]+)」',                                        # 中文：字段名在「」中
    r'"([^"]+)"',                                         # 英文
    r'「([^」]+)」',                                        # 日文
]

# === archetypes 提取 ===
# 一律从 strings.conf !setname 映射表查询，不通过卡名正则推断

# === 复合 scope 提取（AND 条件） ===
# 模式：A·B·C怪兽  → 如"雷族·光属性·4星怪兽"
COMPOSITE_SCOPE_PATTERN = r'([·\u30fb].+?)怪兽'
# 拆分为独立条件后分别匹配到 ScopeCondition 列表

def extract_scopes(effect_text: str) -> List[ScopeGroup]:
    """返回 scopes_groups（组间OR，组内AND）。
    若包含"或者"，则分割为多个 ScopeGroup（OR 语义）。
    """
    # 先检查是否有 OR 语义
    or_parts = re.split(r'或者', effect_text)
    if len(or_parts) > 1:
        groups = []
        for part in or_parts:
            scopes = extract_scopes_from_part(part)
            if scopes:
                groups.append(ScopeGroup(scopes=scopes))
        return groups if groups else [ScopeGroup(scopes=[])]
    
    # 无 OR → 单 ScopeGroup（AND 语义）
    scopes = extract_scopes_from_part(effect_text)
    return [ScopeGroup(scopes=scopes)] if scopes else [ScopeGroup(scopes=[])]

def extract_scopes_from_part(text: str) -> List[ScopeCondition]:
    scopes = []
    # 1. 提取种族
    for pattern in RACE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=RACE, value=match.group(1)))
            break
    # 1.5 提取能力标签（调整/二重/灵魂/反转/卡通/同盟）
    for pattern in ABILITY_PATTERNS:
        match = re.search(pattern, text)
        if match:
            # 排除假阳性："调整"出现在种族名中（如"战士族"后面跟"调整"不是种族名的一部分）
            # 简单策略：检查匹配位置是否紧接在"族"字后面（即"XX族调整"→ABILITIY="TUNER"）
            # 或独立出现（如"调整怪兽"）
            ab_value = match.group(1)
            scopes.append(ScopeCondition(type=ABILITY, value=ab_value))
            break
    # 2. 提取属性
    for pattern in ATTRIBUTE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=ATTRIBUTE, value=match.group(1)))
            break
    # 3. 提取等级
    for pattern in LEVEL_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=LEVEL, value=match.group(1)))
            break
    # 4. 提取字段
    for pattern in ARCHETYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            # 区分"字段卡" vs "字段怪兽"
            if re.search(r'卡(?!组|片)', text[match.end():]):  # 匹配"字段+卡"
                # 但需排除"字段卡组"等假阳性
                if not re.search(r'卡组|卡片|卡片效果', text[match.end():]):
                    scopes.append(ScopeCondition(type=ARCHETYPE_CARD, value=match.group(1)))
                else:
                    scopes.append(ScopeCondition(type=ARCHETYPE_MONSTER, value=match.group(1)))
            else:
                scopes.append(ScopeCondition(type=ARCHETYPE_MONSTER, value=match.group(1)))
            break
    # 5. 提取卡片类型（魔法/陷阱/怪兽）
    for pattern in CARD_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=CARD_TYPE, value=match.group(1)))
            break
    # 6. 提取怪兽卡类型（融合/同调/超量/链接）
    for pattern in MONSTER_CARD_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=MONSTER_CARD_TYPE, value=match.group(1)))
            break
    # 7. 提取召唤方式类型（特殊召唤的/通常召唤的）
    for pattern in SUMMON_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=SUMMON_TYPE, value=match.group(1)))
            break
    # 8. 提取表示形式（攻击表示/守备表示）
    for pattern in BATTLE_POSITION_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=BATTLE_POSITION, value=match.group(1)))
            break
    # 9. 提取控制者（自己/对方）
    for pattern in CONTROL_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=CONTROL, value=match.group(1)))
            break
    return scopes

# 新增 Scope 提取正则
CARD_TYPE_PATTERNS = [
    r'(魔法·陷阱卡|魔法卡|陷阱卡|怪兽卡|怪兽)',
]
MONSTER_CARD_TYPE_PATTERNS = [
    r'(融合怪兽|同调怪兽|超量怪兽|链接怪兽|仪式怪兽|通常怪兽|效果怪兽)',
]
SUMMON_TYPE_PATTERNS = [
    r'(特殊召唤的怪兽|通常召唤的怪兽)',
]
BATTLE_POSITION_PATTERNS = [
    r'(攻击表示|守备表示|里侧守备表示|表侧攻击表示|表侧守备表示)',
]
# P35新增·BATTLE_POSITION子类型映射：
# "攻击表示" / "表侧攻击表示" → value=FACEUP_ATTACK, quality_multiplier=0.75
# "守备表示" → value=ANY_DEFENSE, quality_multiplier=0.80（含表侧+里侧守备）
# "表侧守备表示" → value=FACEUP_DEFENSE, quality_multiplier=0.75
# "里侧守备表示" → value=FACEDOWN_DEFENSE, quality_multiplier=0.65
# 判定逻辑：先检测"里侧守备表示"（最窄）→"表侧守备表示"→"表侧攻击表示"→回退"守备表示"→"攻击表示"（最宽）
# 优先级从窄到宽，防止"表侧守备表示"被"守备表示"的宽泛匹配覆盖
CONTROL_PATTERNS = [
    r'(自己场上|对方场上|自己场上的|对方场上的)',
]
ABILITY_PATTERNS = [
    r'(?<=族)(调整|二重|灵魂|反转|卡通|同盟)',   # 紧接"族"后的能力标签（如"战士族调整"）
    r'(调整|二重|灵魂|反转|卡通|同盟)(?:怪兽|调整)', # 独立出现（如"调整怪兽"）
    r'^调整$|^二重$|^灵魂$|^反转$|^卡通$|^同盟$',    # 独立词（边界情况）
]
```

例如：
- "把1只雷族·光属性·4星怪兽加入手卡" → scopes_groups = [ScopeGroup([RACE:"雷族", ATTRIBUTE:"光", LEVEL:"4"])]
- "把1张「青眼」卡加入手卡" → scopes_groups = [ScopeGroup([ARCHETYPE_CARD:"青眼"])]
- "把1只「青眼」怪兽加入手卡" → scopes_groups = [ScopeGroup([ARCHETYPE_MONSTER:"青眼"])]
- "把1只龙族怪兽加入手卡" → scopes_groups = [ScopeGroup([RACE:"龙族"])]
- "把1只「A」或者「B」加入手卡" → scopes_groups = [ScopeGroup([EXACT_NAME:"A"]), ScopeGroup([EXACT_NAME:"B"])]
- "把1只等级4以下的怪兽加入手卡" → scopes_groups = [ScopeGroup([LEVEL:"4", operator: LTE])]
- "以自己墓地1张「影依」魔法·陷阱卡为对象" → scopes_groups = [ScopeGroup([ARCHETYPE_CARD:"影依", CARD_TYPE:"SPELL/TRAP"])]

**SEARCH_ACC 标准化**：

```
SEARCH_ACC = min(10, searchability / (deck_size / 40) × 5)
```

其中 deck_size 是 D 中卡的总数（通常 40~60）。除以 deck_size/40 做归一化，×5 映射到 0~10 的量纲。

**SEARCH 边际价值递减**（若 D 中已有 3 张 C）：
```
if C 在 D 中出现次数 >= 3:
    SEARCH_ACC *= 0.7  # 已经下满，检索的边际价值降低
```



**检索链路可行性拓扑排序（Search Chain Dependency Check，P17修复）**：

SEARCH_ACC 仅检查"D 中是否有能检索 C 的卡"，但不检查检索卡本身的出场条件是否与 C 冲突。当检索链中存在循环依赖时（如检索卡也需要同调召唤成功才能发动检索效果 → C 需要同调召唤成功才能出场 → 两者互相等待），实际检索可达性为 0。

```
# 检索链路可行性检查
def check_search_chain_feasibility(C, D):
    search_chain_valid = True
    for each searcher in D that can search C:
        # 检查 searcher 的出场/发动条件是否与 C 冲突
        if searcher的trigger_condition 需要同调召唤成功 and C的出场条件也需要同调召唤成功:
            # 循环依赖：两者都需要同调召唤成功，但谁是第一次同调？
            # 若 D 中无独立于此循环之外的启动件 → 链路失效
            standalone_starters = [x for x in D if x 能独立进行同调召唤 and x != searcher and x != C]
            if not standalone_starters:
                search_chain_valid = False
                # searcher 对 C 的 SEARCH_ACC 贡献 → 0（循环死锁）
        
        # 更通用的检查：searcher 的 ISD 是否依赖于 C 的出场
        if searcher.ISD < 5.0:  # searcher 本身出场困难
            # searcher 对 C 的检索价值打折
            searcher_contribution *= 0.5  # 检索器自身难出 → 检索价值减半
    
    return search_chain_valid
```

**循环依赖的惩罚规则**：
- 若 D 中存在独立启动件（无需同调召唤即可进行同调召唤的卡）→ SEARCH_ACC 正常（不惩罚）
- 若 D 中无独立启动件 → 受影响的 SEARCH_ACC 路径的贡献 ×0.0（死锁）
- 此检查在 D 数据可用时执行；若 D 未知 → 默认无惩罚（保守乐观）

### 4.3 发动条件限制（COND）

```
COND = 10 - Σ(条件扣分)
```

条件扣分表：

| 条件 | 扣分 |
|------|------|
| "自己场上没有怪兽存在的场合才能发动" | -1.0 |
| "自己场上有[N字段]怪兽存在的场合才能发动" | -2.0 + D中N字段怪兽占比×2.0 |
| "自己场上有[N]星以上的[种族]族怪兽存在的场合才能发动" | -1.5（种族限制）+ (-0.5 if N≥7 else 0)（等级门槛） + D中该种族N星+怪兽占比×2.0 |
| "自己场上有[种族]族怪兽存在的场合才能发动" | -1.5 + D中该种族怪兽占比×2.0 |
| "自己场上有[属性]属性怪兽存在的场合才能发动" | -1.5 + D中该属性怪兽占比×2.0 |
| "自己场上有[卡片类型]存在的场合才能发动" | -1.0（宽松条件） |
| "自己手卡是0张的场合才能发动" | -3.0 |
| "自己基本分比对方少的场合才能发动" | -1.5 |
| "自己基本分是1000以下的场合才能发动" | -3.0 |
| "自己墓地有[N]张以上卡的场合才能发动" | -1.0 # 通常容易满足 |
| **"自己墓地有「字段」仪式魔法卡存在的场合"**（P44新增·DIV-1修复） | **-2.5 + D中该字段仪式魔法卡占比×2.0** # 字段+卡片类型+区域的三维复合条件。比泛用"墓地有N张以上"(-1.0) 严厉得多：(1) 字段约束——必须是特定字段的卡（可选池从全卡池缩至字段内）；(2) 卡片类型约束——必须是仪式魔法卡（可选池进一步缩至魔法卡的子类型）；(3) 区域约束——必须在墓地中（该卡需已被发动并送墓）。P(条件满足) = P(D中存在该字段的仪式魔法卡) × P(该卡已被发动并送墓)。若D中无该字段的仪式魔法卡→扣分达-4.5（条件完全不可满足，该卡在D中无用）。若D中存在且仪式系统运转良好→扣分接近-2.0。此条目匹配正则：`自己墓地有「([^」]+)」([^卡的]+)(?:存在)?的场合` / `自己墓地有「([^」]+)」(.{0,15})卡存在的场合`。提取后：(1) 字段名从「」中提取；(2) 卡片类型从后续描述提取（"仪式魔法卡"→RITUAL_SPELL）；(3) 形成GY_HAS_ARCHETYPE_CARDTYPE TriggerConstraint（见§2.4.2 P44-GAP-1）。COND扣分与TriggerConstraint的timing_window折扣（×0.70）是独立的双维度惩罚：(a) COND扣分影响ISD/ACC可出性；(b) timing_window折扣影响ICP单卡强度。两者不重叠不矛盾——COND反映"条件满足的难度"，timing_window反映"条件满足后的实际发动窗口"。示例（八云断巳剑）：D中巳剑仪式魔法卡（巳剑降临）占比≈5%（1/20张卡组），已被发动并送墓的概率≈中等（需先完成仪式召唤）→COND扣分 ≈ -2.5 + 0.05×2.0 = -2.4 |
| "取对象要求墓地≥N张卡"（隐式条件·新增） | -1.0 # 效果文本中未显式写"自己墓地有N张以上的场合才能发动"，但通过取对象数量隐式表达（如"以自己墓地5张卡为对象"→需要墓地至少5张可取对象的卡）。从 scopes 和 targets_how=OBJECT 的组合推断。此扣分与显式墓地条件扣分（-1.0）等价 |
| "效果依赖特定区域有卡"（隐式区域条件·P20修复·新增） | -1.5 + P(该区域有卡) × 1.5 # 效果的作用区域需至少有1张卡才有最低收益（如"双方灵摆区域的卡全部破坏"→若双方灵摆区无卡则空发无收益）。P(区域有卡)的默认值：灵摆区=0.35，怪兽区=0.90，魔陷区=0.60。扣分示例：灵摆区 → -1.5+0.35×1.5=-0.975 |
| "从游戏中除外的自己的卡是[N]张以上的场合" | -2.0 |
| "对方场上有怪兽存在，自己场上没有怪兽存在的场合" | -1.5 |
| "将手卡全部丢弃才能发动" | -4.0 |
| "将自己场上怪兽全部解放才能发动" | -3.5 |
| "这张卡不能通常召唤。从自己墓地把[X]除外可以特殊召唤" | -1.0（有替代出场方式） |
| "我方的准备阶段/结束阶段" | -2.0（窗口窄） |
| "这张卡在手卡存在，自己场上有[种族/字段]怪兽[N]只以上的场合才能发动" | -1.5 + D中该种族占比×1.5 |
| "这张卡在墓地存在，自己场上有[种族/字段]怪兽[N]只以上的场合才能发动" | -1.0 + D中该种族占比×1.5 |
| "这张卡在手卡·墓地存在，自己场上有[种族/字段]怪兽[N]只以上的场合才能发动" | -1.0 + D中该种族占比×1.5 # 双区域更灵活 |
| "这张卡在除外状态，[条件]的场合才能发动" | -1.5 |
| "仪式召唤的这张卡在怪兽区域存在"（PASSIVE 效果前置出场方式条件） | -1.0（非 ANY 的 sumon_origin_requirement 折扣，已在 ICP 保护价值中 ×0.65~0.85。此处 COND 额外扣分反映实际出场方式未满足时该效果完全不可用的风险） |
| "只使用仪式怪兽作仪式召唤的这张卡"（summon_material_condition 素材条件） | -2.0（额外素材约束使条件更苛刻。在 ICP 中相应 PASSIVE 效果价值 ×0.6，此处 COND 扣分反映凑齐特定素材组合的难度）|
| "只使用通常怪兽作仪式召唤的这张卡" | -1.5（通常怪兽素材比仪式怪兽素材略容易凑，但仍比无条件窄）|
| "这张卡用X为素材作融合召唤的场合（素材条件增强）"（ISSUE-7修复·新增） | -1.0 + (1 - P(素材满足)) × 3.0 | **素材条件限制**：效果的一部分仅在素材包含特定类型怪兽时才生效。此扣分反映"满足该素材条件"的难度。P(素材满足) = D 中满足素材条件的怪兽密度（默认 0.30）。若 D 中该类型怪兽密度为 0 → 扣分 = -1.0 + (1-0)×3.0 = -4.0（增强效果完全不可用）。若密度为 1.0 → 扣分 = -1.0 + 0 = -1.0（几乎总能满足）|
| "这张卡在灵摆区存在，[条件]的场合才能发动" | -1.0 + D中N字段怪兽占比×1.5 | 从灵摆区发动的条件式效果：前提是该卡已被放置到灵摆区（消耗一次灵摆放置机会，但本身不占通召权）。扣分低于 FROM_HAND(-1.5) 因为灵摆区放置比手卡存在更容易实现（可从手卡直接放置） |
| "自己场上有[字段]怪兽存在的场合，这张卡从灵摆区特殊召唤" | -2.0 + D中N字段怪兽占比×2.0 | 灵摆区自跳需场上条件，同 FROM_HAND 的条件规则但来源位置为 PENDULUM_ZONE |
| "自己对同调怪兽的同调召唤成功时"（事件触发条件，P17修复） | -1.5（基础） + D同调密度修正 | **事件触发型出场条件**：该卡的出场依赖于一次游戏事件的发生（同调召唤成功），而非静态场上条件。扣分 = -1.5 + (1 - P(event_occurs)) × 3.0。P(event_occurs) 由 Event-Driven ISD 模型（§4.1.1）给出。若 D 中同调能力密度高 → 扣分接近 -1.5；若 D 中无同调手段 → 扣分达 -4.5 |
| "自己对融合/超量/链接/仪式/灵摆召唤成功时"（事件触发条件，P17修复） | -1.5（基础） + D对应召唤方式密度修正 | **通用事件触发型出场条件**：同上述规则，根据具体召唤方式的 P(event_occurs) 做线性修正。融合/同调/超量/链接/仪式/灵摆各召唤方式均有独立的 P(event_occurs) 值（见 Event-Driven ISD 模型概率表） |
| "对方把怪兽特殊召唤成功时"（对手事件触发，P17修复） | -2.0 + P(对手特召) | **对手事件触发型出场条件**：触发权在对手手中，不确定性更高。扣分更重。P(对手特召) 默认 = 0.7（现代环境中对手高概率会特召） |

**隐式发动条件的推断处理**（新增·P19修复）：

部分效果的发动条件并未在 text 中显式写成"自己墓地有N张以上的场合才能发动"，而是通过取对象的要求隐式表达。框架需在 COND 计算时自动检测此类隐式条件：

```
# 隐式墓地数量条件检测
for each effect in parsed_C.effects:
    if effect.targets_how == OBJECT:
        # 检查 scopes 中是否有 source_locations = {GY} 且指定了数量
        for atom in effect.atoms:
            if GY in atom.source_locations and atom.scopes_groups 指定了数量 >= N:
                if N >= 3:  # 需要墓地≥3张时才产生实质条件
                    cond_penalty += -1.0  # 与显式"墓地N张以上"同级别的扣分
                    # 扣分 = -1.0 × (N/5)^0.5（平方根缩放，N越大实质条件越苛刻但非线性增长）
                    # 对 N=5: -1.0 × √(5/5) = -1.0
                    # 对 N=10: -1.0 × √(10/5) = -1.41
                    actual_penalty = -1.0 × sqrt(N / 5)
```

**检测规则**：
1. 效果的 target_locations/source_locations 包含 GY
2. targets_how == OBJECT（取对象）
3. scopes 中此原子的数量限制 ≥ 3（N < 3 时条件过松，不产生有意义的门槛）
4. 条件文本中不含显式的"自己墓地有N张以上的场合才能发动"→ 避免双重扣分

**隐式条件 vs 显式条件的扣分对比**：
| 条件形式 | 示例 | 扣分 |
|---------|------|------|
| 显式："自己墓地有5张以上的场合才能发动" | COND表直接匹配 | -1.0 |
| 隐式："以自己墓地5张卡为对象" | 取对象推断 | -1.0（同显式） |
| 显式："自己墓地有10张以上的场合才能发动" | COND表直接匹配 | -1.0（不因10而×2） |
| 隐式："以自己墓地10张卡为对象" | 取对象推断 | -1.0 × √(10/5) = -1.41 |

---

---

**P44新增·GAP-5修复 — 跨卡前提依赖检测（cross_card_prerequisite_check）**：

部分卡的效果发动条件隐含了对D中其他卡的存在依赖——不仅需要条件自身被满足，还需要D中实际存在满足该条件的卡（且该卡已被使用/触发）。这是跨卡的前提依赖（而非单卡自身的条件），直接影响ACC维度的可出性评估。

```
# === P44-GAP-5 cross_card_prerequisite_check ===
# 检测C的发动条件是否依赖D中存在特定类型的卡
def detect_cross_card_prerequisites(C, D):
    """
    检测三类跨卡前提依赖：
    (1) 需要D中存在特定字段+类型的卡且该卡已被送入特定区域
        例：八云断巳剑需要"己方墓地有巳剑仪式魔法卡"→D中需有巳剑仪式魔法
    (2) 需要D中存在精确卡名怪兽且已在场上
        例：八云断巳剑需要"场上同时有三张精确卡名的巳剑怪兽"
    (3) 需要D中存在某类触发源（如"同调召唤成功时"→D中需有同调能力）
    """
    prerequisites = []
    
    for effect in C.effects:
        # 类型1：检测GY_HAS_ARCHETYPE_CARDTYPE约束
        if effect.trigger_constraint:
            tc = effect.trigger_constraint
            if tc.constraint_type == 'GY_HAS_ARCHETYPE_CARDTYPE':
                archetype = tc.scope[0].value  # 字段名
                card_type = tc.scope[1].value  # 卡片类型
                # 检查D中是否存在满足条件的卡
                matching_cards = [c for c in D if 
                    archetype in c.archetypes and 
                    matches_card_type(c, card_type)]
                if not matching_cards:
                    # D中无符合条件的卡→此约束永远无法满足→此卡在D中不可用
                    prerequisites.append({
                        'type': 'MISSING_PREREQUISITE_CARD',
                        'archetype': archetype,
                        'card_type': card_type,
                        'is_satisfiable': False,
                        'acc_penalty': -5.0  # 完全不可用
                    })
                else:
                    # D中有符合条件的卡→需评估该卡已被送入对应区域的概率
                    # P(已送墓)取决于该卡的使用频率和ISD
                    min_card_isd = min(c.ISD for c in matching_cards)
                    p_sent_to_gy = estimate_prob_card_in_gy(matching_cards, D)
                    prerequisites.append({
                        'type': 'PREREQUISITE_CARD_IN_ZONE',
                        'archetype': archetype,
                        'card_type': card_type,
                        'matching_count': len(matching_cards),
                        'p_in_zone': p_sent_to_gy,
                        'is_satisfiable': p_sent_to_gy > 0.1,
                        'acc_penalty': -(1.5 + (1-p_sent_to_gy) * 2.5)
                    })
        
        # 类型2：检测cost中的EXACT_NAME要求（对方需要特定卡在场）
        for cost_atom in effect.costs:
            if hasattr(cost_atom, 'exact_name_targets'):
                for target_name in cost_atom.exact_name_targets:
                    # 检查D中是否有此精确卡名的卡
                    matching = [c for c in D if c.name == target_name]
                    if not matching:
                        prerequisites.append({
                            'type': 'MISSING_COST_TARGET',
                            'card_name': target_name,
                            'is_satisfiable': False,
                            'acc_penalty': -5.0
                        })
    
    # 跨卡依赖对ACC的修正
    total_prereq_penalty = sum(p['acc_penalty'] for p in prerequisites)
    # 此惩罚直接作用于COND扣分（与单卡自身的发动条件扣分叠加）
    return total_prereq_penalty, prerequisites
```

**跨卡依赖对ACC维度的影响**：
- 若所有跨卡前提均可满足 → 额外扣分为0（依赖已在单卡COND扣分中体现）
- 若存在"缺失"型前提（D中无对应卡）→ ACC严重扣分（该卡在此D中几乎不可用）
- 若存在"概率"型前提（D中有对应卡但需要先将其送入指定区域）→ 额外扣分反映前置操作的难度

**与GY_HAS_ARCHETYPE_CARDTYPE COND扣分的关系**：
- COND扣分（§4.3表，-2.5+D占比×2.0）反映单卡条件的苛刻性
- 跨卡前提检测反映此条件在**当前D**中是否实际可满足
- 两者叠加：COND扣分是"条件本身的难度"，跨卡检测是"条件在D中的可实现性"
- 示例（八云断巳剑+D中无巳剑仪式魔法）：COND扣分=-2.5，跨卡前提penalty=-5.0→总ACC扣分=-7.5→卡在此D中几乎无用

**状态触发式发动条件的特殊处理**（§4.3.1 FIELD_STATE_CONSTRAINT）：

当 trigger_condition 属于 `CONDITIONAL_IGNITION_FROM_*` 系列时，需对 COND 做额外分析：

1. **自身存在区域判定**：
   - 手卡存在 → 基础分无扣减（手卡是天然资源池）
   - 墓地存在 → 基础扣分 -0.5（需要先有办法把该卡送去墓地）
   - 手卡·墓地均可 → 基础扣分 0（取最优区域）
   - 灵摆区存在 → 基础扣分 -0.2（前提是此卡已被放置到灵摆区，这消耗了一次灵摆放置机会但该机会本身资源成本较低）
   - 除外状态 → 基础扣分 -0.8（需要先被除外，比墓地更难达成）

2. **场上条件量化**：
   - 提取场上的具体要求（如"自己场上有雷族怪兽2只以上"）
   - 计算 D 中满足该条件的怪兽比例 p = count_matching_in_D / total_monsters_in_D
   - penalty = base_penalty - p × relief_factor（relief_factor 见表）

3. **场上条件扣分规则**：

| 场上条件类型 | base_penalty | relief_factor | 说明 |
|-------------|-------------|--------------|------|
| 需要特定种族N只以上 | -3.0 + N×0.5 | D中该种族占比×2.0 | 种族越冷门扣分越重 |
| 需要特定属性N只以上 | -3.0 + N×0.5 | D中该属性占比×2.0 | |
| 需要特定字段N只以上 | -2.5 + N×0.3 | D中该字段占比×2.5 | 字段内凝聚力通常较高 |
| 需要超量/同调/融合怪兽 | -1.0 | D中该召唤类型怪兽占比×1.5 | |
| 需要特定等级怪兽 | -1.5 | D中该等级怪兽占比×2.0 | |

**COND→timing_window 条件联动折扣（P24新增·G15·M5·P44扩展·DIV-5）**：

当 COND 扣分反映了发动条件的存在性约束（如"对方场上有怪兽存在，自己场上没有怪兽存在的场合"）时，该条件不仅降低 ISD（可出性），也同步收窄 ICP（单卡强度）中的 timing_window——因为条件不满足时效果完全无法发动。为防止"ISD 降低但 ICP 不变"的不一致，引入联动折扣：

```
# P44扩展·DIV-5修复：适用范围从仅怪兽 CONDITIONAL_IGNITION_FROM_* 扩展至魔陷 ON_ACTIVATION_CONDITIONAL
# 对于 trigger_condition ∈ {CONDITIONAL_IGNITION_FROM_HAND, CONDITIONAL_IGNITION_FROM_GY,
#   CONDITIONAL_IGNITION_FROM_HAND_GY, CONDITIONAL_IGNITION_FROM_BANISH,
#   CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE, IGNITION_FROM_HAND（扩展版·含场上条件）,
#   ON_ACTIVATION_CONDITIONAL（P44新增·DIV-5修复——魔陷带条件发动也适用此联动）}

cond_penalty = Σ(该效果的 COND 扣分)
if cond_penalty < 0:  # 存在发动条件
    # 条件满足概率 P(cond_met) 的保守估计：
    # cond_penalty 从基准 0 到最低约 -4.5（GY_HAS_ARCHETYPE_CARDTYPE的最严情况）
    # P(cond_met) ≈ 1.0 - abs(cond_penalty) / 5.0（线性映射，上限 1.0，下限 ≈ 0.1）
    P_cond_met = max(0.1, 1.0 - abs(cond_penalty) / 5.0)
    
    # timing_window 联动折扣
    cond_timing_discount = 0.50 + 0.50 × P_cond_met
    # 范围：0.55（极严苛条件）到 1.0（无条件）
    
    # 将该折扣应用于该 Effect 中所有原子的 timing_window_multiplier
    for atom in effect.atoms:
        atom.timing_window_multiplier *= cond_timing_discount
```

**P44-DIV-5设计说明**：此前此折扣仅适用于CONDITIONAL_IGNITION_FROM_*系列（怪兽效果从手卡/墓地/除外区主动发动），ON_ACTIVATION_CONDITIONAL（魔陷带条件发动）被排除在外。这导致魔陷的条件折扣仅体现在ACC维度的COND扣分中，ICP中的timing_window不变——条件苛刻但ICP不减，造成维度间不一致。修复后魔陷同样适用cond_timing_discount，确保"条件苛刻→同时降低ISD和ICP"的对称性。

**折扣示例**：
| COND 扣分 | P(cond_met) | cond_timing_discount | 实际效果 |
|----------|------------|---------------------|--------|
| 0（无条件） | 1.0 | 1.0 | 无折扣，timing_window 不变 |
| -1.0 | 0.80 | 0.90 | 轻微折扣（"自己场上没有怪兽"等易满足条件） |
| -1.5 | 0.70 | 0.85 | 中等折扣（"对方有怪+自己空场"） |
| -2.5 | 0.50 | 0.75 | 明显折扣（"自己场上有特定字段怪兽2只以上"、"墓地有字段仪式魔法"） |
| -4.0 | 0.20 | 0.60 | 大幅折扣（"手卡为0张"等苛刻条件） |
| -4.5 | 0.10 | 0.55 | 极端折扣（"墓地有字段仪式魔法"但D中无相关卡——条件几乎不可能满足） |

**八云断巳剑的应用（P44-DIV-5验证）**：
- 效果① COND 扣分 = -2.4（"自己墓地有「巳剑」仪式魔法卡存在的场合"）
- P(cond_met) = max(0.1, 1.0 - 2.4/5.0) = 0.52
- cond_timing_discount = 0.50 + 0.50 × 0.52 = 0.76
- BANISH的 timing_window（非场上条件→IGNITION，原=1.0）→ 1.0 × 0.76 × GY_HAS_ARCHETYPE_CARDTYPE(×0.70) = 0.532
- 修复前：timing_window = 1.0（完全忽略条件对ICP的影响）→ 高估约88%
- 修复后：timing_window = 0.532 → 合理反映"条件不满足则完全无法发动"的现实

**本卡（娱乐伙伴 时事秀舞者）的应用**：
- 效果① COND 扣分 = -1.5（"对方场上有怪兽存在，自己场上没有怪兽存在的场合"）
- P(cond_met) = 1.0 - 1.5/5.0 = 0.70
- cond_timing_discount = 0.50 + 0.50 × 0.70 = 0.85
- SS_SELF_FROM_HAND 的 timing_window（原=1.0，IGNITION 级别）→ 1.0 × 0.85 = 0.85
- 联合修复前 P4 的问题（回退为 IGNITION → timing_window=1.0 高估约 18%）

**自肃惩罚计算**：

若 C 包含自肃（self_lock）：
```
lock_penalty = 0
for each lock in C.self_locks:
    base = 锁定类型的基准惩罚（见下表）
    
    # === 时间窗口乘数（新增） ===
    # 自肃的持续时间影响其实际惩罚：
    # - "直到回合结束时"（TURN_END）：仅覆盖当前回合剩余时间
    # - "这个回合"（THIS_TURN）：覆盖当前完整回合（含对方回合可覆盖的后半+对方回合）
    # - "只要这张卡在场上存在"（WHILE_ON_FIELD）：持续型，可被去除解除
    # - "决斗中"（DUEL）：整场决斗
    if lock.duration == TURN_END:
        base *= 0.8  # 仅当前回合剩余时间，影响较小
    elif lock.duration == THIS_TURN:
        base *= 1.0  # 完整回合
    elif lock.duration == WHILE_ON_FIELD:
        base *= 0.9  # 理论上永久但可被去除解除
    elif lock.duration == DUEL:
        base *= 1.5  # 整场决斗
    
    # === 操作顺序灵活性修正（新增） ===
    # 若自肃文本为"这个效果的发动后"（POST_ACTIVATION），则玩家可以先做其他操作再发动此效果，
    # 自肃只影响发动之后的操作。此灵活性使自肃的实际惩罚低于全局锁定。
    if lock.timing == POST_ACTIVATION:
        base *= 0.7  # 可在发动前完成受自肃限制的操作
    elif lock.timing == TURN_LOCK:
        base *= 1.0  # 全局回合锁定，无顺序灵活性
    elif lock.timing == IMMEDIATE:
        base *= 1.2  # 立即生效，无法先做其他操作
    
    if lock.scope != DECK_WIDE:
        base *= 0.5  # 仅限制该卡自身的自肃影响小
    
    # 计算与 D 的实际冲突程度
    conflict_ratio = percentage_of_cards_in_D_affected_by_lock(lock)
    lock_penalty += base × conflict_ratio
```

**自肃时间窗口提取规则**：
```python
# 提取 duration
if "直到回合结束时" in lock_text or "直到结束阶段" in lock_text:
    duration = TURN_END
elif "这个回合" in lock_text:
    duration = THIS_TURN
elif "只要这张卡在场上存在" in lock_text or "表侧表示存在期间" in lock_text:
    duration = WHILE_ON_FIELD
elif "决斗中" in lock_text:
    duration = DUEL
else:
    duration = THIS_TURN  # 默认

# 提取 timing
if "这个效果的发动后" in lock_text:
    timing = POST_ACTIVATION
elif "发动的回合" in lock_text or "这个回合" in lock_text:
    timing = TURN_LOCK
else:
    timing = IMMEDIATE
```

**POST_ACTIVATION + THIS_TURN 持续时间歧义消解（P18修复）**：
当自肃文本同时包含"这个效果的发动后"和"直到回合结束时"（如"这个效果的发动后，直到回合结束时自己不是「科技属」怪兽不能特殊召唤"），存在两种标记：
- `这个效果的发动后` → timing=POST_ACTIVATION
- `直到回合结束时` → duration=TURN_END

两者不冲突：POST_ACTIVATION 描述**自肃何时开始**（发动后），TURN_END 描述**自肃何时结束**（回合结束时）。框架取两者的 AND 语义：
- timing=POST_ACTIVATION（发动后开始生效，可在发动前先做其他操作）→ base ×0.7（灵活性折扣）
- duration=TURN_END（回合结束时解除）→ base ×0.8（时间窗口折扣）
- 最终 base × 0.7 × 0.8 = ×0.56
- 以此处理比纯 THIS_TURN（全局锁定×1.0）更精细，比仅 POST_ACTIVATION 更精确

**提取规则补充**：
- 若 lock_text 同时含"这个效果的发动后"和"直到回合结束时"→ timing=POST_ACTIVATION, duration=TURN_END
- 若仅含"这个效果的发动后"且无"直到"→ timing=POST_ACTIVATION, duration=THIS_TURN（默认）
- 若仅含"直到回合结束时"且无"发动后"→ timing=TURN_LOCK, duration=TURN_END

自肃类型基准惩罚：

| 自肃类型 | 基准惩罚 | 中文模式 |
|---------|---------|---------|
| LOCK_SS_ONLY_ARCHETYPE | 2.0 | "不是[字段]怪兽不能特殊召唤" |
| LOCK_SS_ONLY_TYPE | 1.5 | "不是[融合/同调/超量/链接]怪兽不能特殊召唤" |
| LOCK_SS_ONLY_RACE | 1.5 | "不是[种族]族怪兽不能特殊召唤" |
| LOCK_SS_ONLY_ATTRIBUTE | 1.5 | "不是[属性]属性怪兽不能特殊召唤" |
| LOCK_SS_FROM_ED_ONLY_TYPE | 1.0 | "不是[融合/同调/...]怪兽不能从额外卡组特殊召唤" |
| LOCK_NO_SS_AT_ALL | 4.0 | "不能把怪兽特殊召唤" |
| LOCK_NO_NS_SS_THIS_TURN | 3.0 | "这个回合不能把怪兽召唤·特殊召唤" |
| LOCK_NO_ATTACK | 1.0 | "这个回合怪兽不能攻击" |
| LOCK_NO_BATTLE_DAMAGE | 0.5 | "这个回合造成的战斗伤害变成0" |
| LOCK_NO_EFFECT_DAMAGE | 0.5 | "这个回合对方受到的效果伤害变成0" |
| LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE | 0.8 | "不是[属性]属性怪兽不能灵摆召唤" |
| LOCK_PENDULUM_SUMMON_ONLY_RACE | 0.8 | "不是[种族]族怪兽不能灵摆召唤" |
| LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE | 1.0 | "不是[字段]怪兽不能灵摆召唤" |
| LOCK_USE_AS_MATERIAL_RESTRICTION | 0.5~1.5 | "把这张卡作为同调素材的场合，不是[约束]的同调召唤不能使用" / "这张卡不能作为[XX]素材"。惩罚 = 0.5（不能作为特定召唤方式素材）+ 0.3×(约束中种族条件数) + 0.3×(约束中属性条件数) + 0.3×(约束中字段条件数) |
| LOCK_LEAVE_FIELD_MODIFY | 条件性的离场方式修改（见 RIDER_CONDITIONAL_LEAVE_MODIFY） | "从额外卡组特殊召唤的这张卡被同调召唤使用的场合除外"：前置条件(从额外特召 + 作为同调素材)满足时将"送墓"替换为"除外"。不是独立 Rider 而是怪兽自身的被动规则。在 §3.2.2 Q 中以 RIDER_CONDITIONAL_LEAVE_MODIFY 处理 |

| LOCK_ONLY_ONE_EFFECT_PER_TURN | 0.5 | "这个回合只能有1次把效果发动" |

**use_restriction_penalty 计算**（USE_RESTRICTION 独立于 self_lock 的评估）：
```
use_restriction_penalty = 0
for each effect in parsed_C.effects where trigger_condition == USE_RESTRICTION:
    # 提取产物约束条件
    if "不是[种族]·[种族]的[属性]属性的同调召唤不能使用":
        # 约束 = (种族1 OR 种族2) AND 属性
        penalty += 0.5  # 基础限制分
        penalty += 0.3  # 种族约束
        penalty += 0.3  # 属性约束
    elif "不能作为[召唤方式]素材":
        penalty += 0.5 + 0.2×(禁止的召唤方式数)
    
    # 与 D 中同调/融合/链接/超量怪兽的冲突程度
    conflict = count_cards_that_cannot_use_C_as_material(D, parsed_C) / max(len(D), 1)
    use_restriction_penalty += penalty × conflict
```

**conflict_ratio 计算**：
```
def percentage_of_cards_in_D_affected_by_lock(lock):
    affected = 0
    for card in D:
        if lock.type == LOCK_SS_ONLY_ARCHETYPE:
            if lock.value not in card.archetypes:
                affected += 1
        elif lock.type == LOCK_SS_ONLY_TYPE:
            if card.monster_type != lock.value:
                # 只统计怪兽，且只统计需要特殊召唤的怪兽
                if card.requires_special_summon:
                    affected += 1
        # ... 依此类推
    return affected / len(D)
```

**自肃"不可无效"属性修正**（P14修复）：
若包含自肃的效果声明 is_negation_immune = True（如"这个效果不会被无效化"），则该自肃不可被对方效果规避。
- lock_penalty × 1.3（不可规避的绝对自肃惩罚更重）
- 在 MAT 的 VUL 中，对手无法通过无效该效果来解除自肃 → threat_value 不变

> DDA 定义见下（原 P39-7 段），聚合见 §4.4

**P39-7新增·需求驱动可达性（demand_driven_accessibility）**：

传统 SEARCH_ACC 建模的是"其他卡能否找到你"（供给侧——检索卡主动查找目标卡）。但存在另一种可达性路径："其他卡需要你"（需求侧——另一张卡将你作为 cost/条件/目标，从而激励玩家投入你）。这在通常怪兽中尤为显著——"凡人的施舍"（丢弃1只通常怪兽→抽2张）让玩家**主动希望**手中有通常怪兽。

需求驱动可达性（DDA）独立于 SEARCH_ACC，作为 ACC 的第四子维度：

```
DDA = 0
for each X in D (X ≠ C):
    # 检测 X 是否将 C 的特征作为 cost / condition / target
    demand_score = 0
    
    # 模式1：cost 需要此卡类型
    # 如"从手卡丢弃1只通常怪兽"、"把自己场上1只通常怪兽解放"
    if X 的 cost 描述含 "通常怪兽" 且 MONSTER_CARD_TYPE 匹配 C:
        # 高需求：玩家主动需要手里有此卡作为cost
        demand_score += 0.8  # 如"凡人的施舍"
    
    # 模式2：条件需要此卡类型在场/在手/在墓地
    # 如"自己场上有通常怪兽存在的场合"、"以自己墓地1只通常怪兽为对象"
    if X 的 condition 描述含 "通常怪兽" 且 匹配 C.monster_type:
        demand_score += 0.5  # 中等需求：作为条件触发
    
    # 模式3：效果目标仅限此卡类型
    # 如"从卡组把1只通常怪兽特殊召唤"、"选择自己墓地1只通常怪兽加入手卡"
    if X 的 effect scope 含 MONSTER_CARD_TYPE(NORMAL) 且 匹配 C:
        # 此模式传统上归入 SEARCH_ACC，但从DDA角度——
        # 这类效果同时表达了"需要通常怪兽作为目标"的需求
        demand_score += 0.3
    
    # 模式4：种族/属性/等级素材需求（通用需求）
    if X 的素材要求匹配 C 的 race/attribute/level:
        demand_score += 0.2  # 低需求：作为可选素材之一
    
    DDA += demand_score

DDA = min(10, DDA / (deck_size / 40) × 3)
```

**DDA vs SEARCH_ACC 的区别**：
- SEARCH_ACC：卡X能"找到"C（从卡组检索、从墓地回收等）→ 供给侧可达性
- DDA：卡X"需要"C（作为cost/条件/目标）→ 需求侧可达性
- 两者可同时生效：若D中有"通常怪兽+检索通常怪兽"的卡（如"苦涩的默札"），则 C 同时获得 SEARCH_ACC 和 DDA 贡献

**通常怪兽示例（钢铁巨神像）**：
- 若D中有"凡人的施舍"→ DDA += 0.8（高需求cost卡）
- 若D中有"苦涩的默札"→ SEARCH_ACC += 1.5（检索型）+ DDA += 0.3（需求型）
- 若D中有需要机械族素材的怪兽→ DDA += 0.2（通用素材需求）
- DDA总贡献 ≈ 1.3/40×3 = 0.10（对ACC仅微幅提升——但诚实反映了"被需求"的价值）

#### 4.3.0 附加子结构（P54/P50 新增）

##### 4.3.0.1 自肃构筑机会成本（Self-Lock Deckbuilding Opportunity Cost·P54新增·FIX-1）

> **设计目的**：框架的自肃建模（§4.3）通过conflict_ratio计算自肃与D中其他卡的冲突程度。当D中所有卡都满足自肃时（如纯暗属性卡组中的暗属性自肃→conflict_ratio=0），lock_penalty≈0。但这忽略了自肃的"构筑机会成本"——自肃即使在D内无冲突，仍排斥了D外的高价值泛用卡。

**机会成本模型**：

```python
def calculate_self_lock_opportunity_cost(C, D, lock_type, lock_attribute):
    """
    计算自肃在构筑层面的机会成本。
    
    对于LOCK_SS_ONLY_ATTRIBUTE(暗)类型的自肃：
    - D内冲突: conflict_ratio = D中非暗属性怪兽占比
    - D外机会成本: 被排斥的强力泛用卡的环境出场率 × 其ICP中位数
    """
    # 1. D内冲突（现有模型）
    conflict_ratio = calculate_conflict_ratio(C, D, lock_type, lock_attribute)
    
    # 2. D外机会成本（P54新增）
    # 定义"被自肃排斥的泛用卡池"
    excluded_pool = get_excluded_staples(lock_type, lock_attribute)
    # 对于LOCK_SS_ONLY_ATTRIBUTE(暗)：
    # excluded_pool = [灰流丽(炎), 增殖的G(地), 原始生命态尼比鲁(光),
    #                  无限泡影(陷阱/非怪兽), 墓穴的指名者(速攻魔法/非怪兽), ...]
    
    opportunity_cost = 0.0
    for staple in excluded_pool:
        # 该泛用卡在环境中的出场率（默认从环境数据获取，无数据时用默认值）
        play_rate = staple.default_play_rate  # 灰流丽≈0.95, 增殖的G≈0.90, 尼比鲁≈0.55
        # 该泛用卡在一般卡组中的ICP贡献
        staple_icp = staple.default_icp  # 灰流丽≈7.5, 增殖的G≈8.0, 尼比鲁≈6.0
        # 贡献 = 出场率 × ICP × 该卡被自肃排斥的程度
        # 被排斥程度：若泛用卡与自肃完全冲突→1.0；若可部分使用→0.5
        exclusion_degree = get_exclusion_degree(staple, lock_type, lock_attribute)
        opportunity_cost += play_rate × staple_icp × exclusion_degree
    
    # 3. archetype_purity_discount：纯字段卡组本来就不投入很多泛用卡
    archetype_purity = calculate_archetype_purity(D)  # D中同字段卡占比
    if archetype_purity >= 0.8:  # 几乎纯字段
        purity_discount = 0.3  # 大幅度折扣（纯字段卡组本就不带多少泛用）
    elif archetype_purity >= 0.5:
        purity_discount = 0.6
    else:
        purity_discount = 0.9  # 混字段/均卡，泛用卡很重要
    
    opportunity_cost *= purity_discount
    
    # 4. 归一化（机会成本以ICP单位表达）
    opportunity_cost_normalized = opportunity_cost / 10.0  # 映射到0~1范围
    
    return opportunity_cost_normalized

def get_excluded_staples(lock_type, lock_attribute):
    """
    根据自肃类型返回被排斥的泛用卡列表。
    此数据来源：(1) 环境统计数据库；(2) 默认硬编码列表（无环境数据时）。
    """
    if lock_type == 'LOCK_SS_ONLY_ATTRIBUTE':
        excluded_attr = lock_attribute  # 如"暗"
        # 所有属性≠excluded_attr的常用手坑/泛用怪兽
        return [
            StapleCard('灰流丽', attribute='炎', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', attribute='地', play_rate=0.90, icp=8.0),
            StapleCard('原始生命态尼比鲁', attribute='光', play_rate=0.55, icp=6.0),
            StapleCard('效果遮蒙者', attribute='光', play_rate=0.45, icp=6.5),
            StapleCard('屋敷童', attribute='地', play_rate=0.30, icp=5.5),
            StapleCard('幽鬼兔', attribute='光', play_rate=0.25, icp=5.0),
            # ... 更多泛用卡
        ]
    elif lock_type == 'LOCK_SS_ONLY_ARCHETYPE':
        # 字段自肃→所有非该字段的怪兽被排斥
        return [所有非archetype的常用泛用怪兽]
    # ... 其他自肃类型
    return []
```

**自奏圣乐暗属性自肃示例**：

```
lock_type = LOCK_SS_ONLY_ATTRIBUTE
lock_attribute = 暗
timing = POST_ACTIVATION, TURN_END

# 1. D内冲突：纯暗属性卡组 → conflict_ratio ≈ 0
#    lock_penalty(D内) ≈ 0（现有模型结果）

# 2. D外机会成本：
#    被排斥泛用卡：灰流丽(炎, 0.95×7.5=7.13),
#                   增殖的G(地, 0.90×8.0=7.20),
#                   尼比鲁(光, 0.55×6.0=3.30),
#                   效果遮蒙者(光, 0.45×6.5=2.93),
#                   ...
#    ∑(play_rate × ICP × exclusion_degree) ≈ 7.13+7.20+3.30+2.93+... ≈ 25.0
#    archetype_purity ≈ 0.7（自奏圣乐卡组虽以本家为主但仍有空间）
#    purity_discount ≈ 0.6
#    opportunity_cost = 25.0 × 0.6 / 10.0 = 1.5

# 3. 总lock_penalty = D内冲突 + 机会成本 = 0 + 1.5 = 1.5
#    此1.5在ICP聚合中作为self_lock扣除——正确反映"暗属性自肃即使不冲突D中卡，
#    仍付出了排斥强力手坑的代价"
```

**与§4.6 deckbuilding_constraints的联动**：自肃机会成本维度从属于deckbuilding_constraints体系——它建模的不是"单卡自身的限制"，而是"这张卡对构筑的约束"。在EFF维度（§7）中，self_lock_opportunity_cost作为隐式成本纳入分母（反映"带这张卡→不能带某些强力泛用卡→EFF降低"）。

##### 4.3.0.2 "这个效果的发动后"后置自肃提取鲁棒性强化（P54新增·FIX-6）

> **问题**：自奏圣乐下级怪兽的自肃位于效果文本末尾，格式为"这个效果的发动后，直到回合结束时自己不是暗属性怪兽不能特殊召唤"。若效果分段（§2.6）或scope提取不精确，自肃可能被漏提取或关联到错误的Effect。

**增强正则**：

```python
# P54增强·后置自肃精确提取
POST_ACTIVATION_LOCK_PATTERNS = [
    # 模式1："这个效果的发动后，直到回合结束时[自肃内容]"（自奏标准模板）
    (r'这个效果的发动后[,，]直到回合结束时(.+?)(?:。|$)',
     'POST_ACTIVATION', 'TURN_END'),
    
    # 模式2："这个效果的发动后，[自肃内容]"（不含时间窗声明）
    (r'这个效果的发动后[,，](.+?)(?:。|$)',
     'POST_ACTIVATION', 'IMPLICIT_PERMANENT'),
    
    # 模式3："发动后，这个回合[自肃内容]"（旧式措辞）
    (r'(?:效果)?发动后[,，](?:这个回合|直到回合结束时)(.+?)(?:。|$)',
     'POST_ACTIVATION', 'TURN_END'),
]

def extract_post_activation_lock(effect_text):
    """
    从效果文本末尾提取后置自肃。

    关键规则：
    1. 后置自肃始终位于effect_text的**末尾**（在效果产出描述之后）
    2. 以"这个效果的发动后"或"发动后"开头
    3. 与效果本体的正收益产出独立——不在同一句号内
    """
    for pattern, timing, duration in POST_ACTIVATION_LOCK_PATTERNS:
        match = re.search(pattern, effect_text)
        if match:
            lock_raw_text = match.group(1)

            # 从lock_raw_text中提取自肃类型
            lock_type = classify_lock_from_text(lock_raw_text)
            # "不是暗属性怪兽不能特殊召唤" → LOCK_SS_ONLY_ATTRIBUTE(暗)

            return {
                'lock_type': lock_type,
                'timing': timing,      # POST_ACTIVATION
                'duration': duration,  # TURN_END
                'raw_text': lock_raw_text,
                'position_in_effect': 'TAIL',  # 位于效果末尾
            }
    return None  # 无后置自肃

def classify_lock_from_text(lock_text):
    """
    从自肃文本中分类自肃类型。
    例：
    - "不是暗属性怪兽不能特殊召唤" → LOCK_SS_ONLY_ATTRIBUTE(暗)
    - "不是「自奏圣乐」怪兽不能特殊召唤" → LOCK_SS_ONLY_ARCHETYPE(自奏圣乐)
    - "不能特殊召唤" → LOCK_SS_ALL
    """
    # 属性自肃："不是[属性]怪兽不能特殊召唤"
    attr_match = re.search(r'不是(.+?)怪兽不能特殊召唤', lock_text)
    if attr_match:
        attr_name = attr_match.group(1).strip()
        if attr_name in {'光', '暗', '地', '水', '炎', '风', '神'}:
            return ('LOCK_SS_ONLY_ATTRIBUTE', attr_name)

    # 字段自肃："不是「[字段]」怪兽不能特殊召唤"
    arch_match = re.search(r'不是「([^」]+)」怪兽不能特殊召唤', lock_text)
    if arch_match:
        return ('LOCK_SS_ONLY_ARCHETYPE', arch_match.group(1))

    # 纯文本自肃："不能特殊召唤"（无修饰）
    if '不能特殊召唤' in lock_text:
        return ('LOCK_SS_ALL', None)

    # ... 更多自肃类型
    return ('UNKNOWN_LOCK', lock_text)
```

**提取流程中的地位**：后置自肃提取在§2.6效果分段之后、§4.3自肃扣分之前执行。提取成功后：(1) 自肃文本从effect_text中剥离（不影响正收益原子的提取）；(2) 自肃关联到正确的Effect编号；(3) timing=POST_ACTIVATION自动设置对应的灵活性折扣（×0.7）。

##### 4.3.0.3 LOCK主语检测——"对方"自肃豁免（P54新增·FIX-8）

> **问题**：部分LOCK文本使用"对方不能特殊召唤"主语（限制对方行为→这是封锁/压制，非自肃）。若自肃提取正则将"对方不能特殊召唤"错误匹配为self_lock（自肃），会造成正面封锁被当作负面自肃扣分。

**修复规则**：在自肃提取前增加主语方向检测：

```python
def detect_lock_subject(lock_text):
    """
    检测LOCK文本的主语方向。
    返回: 'SELF'（自肃）、'OPPONENT'（封锁对方）、'BOTH'（双方）
    """
    # 若LOCK文本含"对方"且非"自己不是...对方..."等复合主语
    if '对方' in lock_text:
        if '自己' not in lock_text:
            return 'OPPONENT'  # 纯对方封锁 → 正面LOCK原子
        elif lock_text.index('对方') < lock_text.index('自己'):
            return 'OPPONENT'  # 主语是对方 → 正面LOCK原子

    # 若LOCK文本含"自己"或"这张卡"
    if '自己' in lock_text or '这张卡' in lock_text:
        return 'SELF'  # 自肃

    # 默认（无主语）→ 自肃
    return 'SELF'

# 使用规则：
subject = detect_lock_subject(lock_text)
if subject == 'OPPONENT':
    # 这不是自肃！是正面LOCK原子（LOCK_SCOPE: OPPONENT）
    # → 归类为§3.2.1的LOCK正面原子（非self_lock扣除）
    return ('LOCK_POSITIVE', classifiy_opponent_lock(lock_text))
elif subject == 'SELF':
    # 自肃 → 按§4.3常规流程处理
    return ('SELF_LOCK', classify_self_lock(lock_text))
```

---

### 4.3.1 FIELD_STATE_CONSTRAINT（场域状态约束·P50新增·ARCH-1）

> **P50-ARCH-1·设计目的**：区分场域状态约束与玩家行为自肃。框架的LOCK体系（§4.3）覆盖了"玩家不能做什么"（如LOCK_SS_ONLY_ARCHETYPE、LOCK_NO_ATTACK），但"场域上能同时存在什么"（如FIELD_ARCHETYPE_LIMIT）是状态层面的约束，非行为层面的自肃。

**FIELD_STATE_CONSTRAINT扣分表**：

| 约束类型 | 扣分 | 说明 |
|---------|------|------|
| FIELD_ARCHETYPE_LIMIT（字段数量锁·P50新增） | -1.5 + (limit-1)×0.5 | "「XX」怪兽在场上只能有N只表侧表示存在"。扣分反映字段内怪兽出场互斥的ISD折扣。limit=1时扣分=-1.5（最严——一次只能有1只），limit=2时扣分=-2.0（宽松些），limit≥3时扣分上限-2.5。此扣分独立于自肃惩罚（LOCK_*系列）——两维度叠加 |
| NAME_ON_FIELD_LIMIT（同名在场限制·P50新增） | -1.0 | "「XX」在场上只能有1张表侧表示存在"。扣分低于字段级限制因为范围更窄（仅同名卡） |
| CARD_TYPE_ON_FIELD_LIMIT（卡片类型在场限制·P50新增） | -2.0 | "特定类型卡在场上只能有N张"。范围介于字段级和全局级之间 |

**FIELD_STATE_CONSTRAINT与LOCK的区别**：
| 维度 | LOCK（玩家行为自肃） | FIELD_STATE_CONSTRAINT（场域状态约束） |
|------|----------------------|---------------------------------------|
| 约束对象 | 玩家能执行的操作 | 游戏状态的合法性 |
| 违反后果 | 操作不能执行 | 已有卡被规则送墓 |
| 可规避性 | 可以通过调整操作顺序 | 无法规避——状态是不可逆的 |
| ISD影响 | 间接（限制出场后的操作空间） | 直接（限制场上共存可能性） |
| SYN影响 | 间接（限制协同操作） | 直接（共字段卡互相竞争槽位→负协同） |

**联动说明**：当Card.field_slot_limits非空时：(1) §4.1.1的same_archetype_field_conflict自动应用ISD折扣；(2) §5.6的field_slot_conflict_discount自动调整trait_synergy中的同字段overlap值。FIELD_STATE_CONSTRAINT的扣分反映的是"约束本身"的设计成本，与ISD折扣和SYN折扣是三个独立维度。

### 4.4 ACC 聚合公式（P39-7更新·新增DDA维度）

```
ACC = clamp(
    0.30 × ISD
    + 0.30 × SEARCH_ACC
    + 0.20 × COND
    + 0.20 × DDA  # P39-7新增：需求驱动可达性
    , 0, 10
)
```

P39-7 权重调整说明：旧版权重 ISD 0.35/SEARCH_ACC 0.35/COND 0.30 → 新版 0.30/0.30/0.20/DDA 0.20。DDA 的权重与 COND 等同（均衡量"外在条件"），ISD 和 SEARCH_ACC 各削减 0.05 以腾出空间给新维度。总权重仍为 1.0。

### 4.5 D₆：卡组连贯性（Deck Coherence）

#### 4.5.0 设计动机

前五维（ICP/ACC/SYN/MAT/EFF）均为逐卡独立评分后取平均，无法检测"40张高分单卡拼在一起不能玩"的问题。典型症状：
- 35张Lv4怪兽抢每回合唯一的通召权
- 额外卡组有融合怪兽但主卡组无融合魔法
- Lv7+上级怪兽无祭品来源
- Starter/Extender/EndBoard比例严重失衡

D₆ 是**卡组级别**的评分维度，不参与逐卡评分，而是作为 deck_total 的**修正乘数**：

```
deck_total_final = deck_total_raw × coherence_multiplier
coherence_multiplier ∈ [0.70, 1.00]
```

#### 4.5.1 检查项

##### (a) 通召权竞争（Normal Summon Competition）

统计D中需要通常召唤才能出场的怪兽数量。每回合仅1次通召权，超过合理数量的怪兽会导致"手牌拥堵"——多张可通召怪在手上却只能拍1张。

| 通召怪数量 | 评分 | 说明 |
|---|---|---|
| ≤8 | 8.0~10.0 | 偏少，可能缺乏下级站场 |
| 8~12 | 9.0~10.0 | 可接受范围 |
| 12~18 | 10.0 | 理想范围 |
| 18~25 | 10.0→7.9 | 偏多，需3+回合铺开 |
| >25 | 7.9→3.0 | 严重拥堵 |

不占通召权的卡：魔法·陷阱、额外卡组怪兽、有SS_SELF自跳能力的怪兽、SUMMON_RULE特殊召唤怪兽。

##### (b) 额外卡组可达性（Extra Deck Accessibility）

对D中每张额外卡组怪兽，验证主卡组是否具备将其召唤出场的条件：

| 召唤方式 | 验证条件 |
|---|---|
| 融合 | D中存在融合魔法或融合召唤效果 |
| 同调 | D中存在调整怪兽 + 非调整怪兽能凑出目标等级 |
| 超量 | D中同等级怪兽≥2只 |
| 链接 | 主卡组怪兽数量≥link_rating |

评分 = summonable / total_extra × 10，线性映射。

##### (c) 祭品充足度（Tribute Accessibility）

对D中每张Lv5+可通常召唤怪兽，统计所需祭品数量，与D中祭品支援（token生成、自跳下级、追加通召、代替解放）对比：

| 支援/需求比 | 评分 |
|---|---|
| ≥1.5 | 10.0 |
| 1.0~1.5 | 8.0~10.0 |
| 0.5~1.0 | 5.0~8.0 |
| 0.25~0.5 | 2.0~5.0 |
| <0.25 | 1.0~2.0 |

##### (d) 角色平衡（Role Balance）

统计D中各角色（Starter/Extender/Handtrap/EndBoard/BoardBreaker/Searcher/Recovery）的数量，与理想区间对比。每角色偏离理想区间扣分，最终取各角色得分的均值。

| 角色 | 理想区间 (40卡卡组) |
|---|---|
| Starter | 6~12 |
| Extender | 5~10 |
| Handtrap | 4~9 |
| EndBoard | 3~8 |
| BoardBreaker | 2~6 |
| Searcher | 3~8 |
| Recovery | 2~5 |

#### 4.5.2 聚合与乘数

```
coherence = mean(通召竞争, 额外可达, 祭品充足, 角色平衡)
coherence_multiplier = 0.70 + 0.30 × (coherence / 10.0)
```

乘数下限0.70确保即使卡组连贯性极差，也不会完全否定单卡质量（保留70%的原始分）。上限1.00在连贯性满分时不扣分。

---


### 4.6 卡组建设层（Deckbuilding Constraint Layer·P50新增·ARCH-2）

> **P50-ARCH-2·设计目的**：游戏王卡牌中存在大量"游戏前"约束——在游戏开始前就必须满足的卡组建设要求。这些约束不在"游戏内"的资源流动模型中被捕获（场上→墓地→除外，通召权→手卡→检索），但对卡片的实际可用性有决定性影响。

**卡组建设约束类型**：

| 约束类型 | 建模 | 影响维度 |
|---------|------|---------|
| **named_card_must_include**（必须投入特定卡名） | 如"罪 虹龙"需要D中投入"究极宝玉神 虹龙"才能出场。若D中不投入→ACC=0（完全不可用）。若仅投入1张→永久损失风险。见§4.1.1 named_card_requirement_ISD_penalty | ACC/ISD |
| **slot_opportunity_cost**（卡位机会成本） | 在40~60张的卡组中为特定卡保留1~3个卡位本身就是机会成本。每个必投卡名占1~3个卡位，这些卡位本可用于更强力或更通用的卡。成本=必投卡数量/卡组容量×机会价值因子 | EFF |
| **same_name_limit**（同名卡投入上限） | 最多3张。影响SEARCH_ACC（自检索最多可循环2次）、ISD（被除外后剩余张数）。若已投入3张且1张被除外→ISD_discount（失去1个出场选择） | ACC/EFF |
| **extra_deck_slot_competition**（额外卡组卡位竞争） | 15张上限。已有建模在§7的calculate_extra_deck_slot_cost中。P50扩展：需考虑"此卡和另一张卡竞争同一额外卡位时两者的边际价值对比" | EFF |
| **named_card_synergy_density**（指定卡名关联密度） | C需要特定卡名作为素材/条件时，D中该卡名的投入密度直接影响C的可出性。密度 = 目标卡投入数 / 卡组总卡数。密度越高→间接ISD越高 | ACC/SYN |
| **scope_driven_named_card_requirement**（效果scope驱动的隐式指名卡投入要求·P56新增·FIX-4） | 区别于SUMMON_RULE中的显式named_card_must_include（"必须用[方式]才能特殊召唤"），此类型覆盖因效果文本中用「卡名」指代了特定卡而在客观上向卡组施加的隐含投入要求。特征：(a) 效果本身是optional/可发动的（非硬出场条件）；(b) 效果文本中用「卡名」精确指代了一张或多张其他卡片；(c) 若这些指名卡不在D中或不在所需位置，该卡的价值急剧下降（如马格努姆依赖"融合"→若无"融合"→两个效果不可用→ICP暴跌至仅身板价值）。量化模型：(1) 提取C的所有EXACT_NAME scope中涉及的卡名；(2) 对每个卡名，检查D中是否有投入→若count=0→named_card_absence_penalty=ICP×(1-deckbuilding_availability)≈ICP完全折扣；(3) 若count≥1但<3→penalty递减。在EFF分母中增加named_card_slot_cost=Σ(投入的指名卡数量×0.5)。与named_card_must_include的区别：后者是硬约束（不投入→ACC=0），前者是软约束（不投入→ICP大幅折扣但卡仍可出场） | ICP/EFF |

**named_card_must_include的量化模型**：
```
# === P50-ARCH-2 deckbuilding_constraint_cost ===
def evaluate_deckbuilding_constraint(C, D):
    """
    评估C的所有卡组建设层面约束，返回综合成本（用于EFF分母和ACC修正）。
    """
    constraint_cost = 0.0
    
    # 1. 提取SUMMON_RULE中需要的指定卡名
    required_cards = []
    if C有SUMMON_RULE:
        sr_text = extract_summon_rule_text(C)
        for each quoted_name in re.findall(r'「([^」]+)」', sr_text):
            if quoted_name != C.name:  # 排除自身引用
                required_cards.append(quoted_name)
    
    # 2. 提取效果cost/condition中需要的指定卡名（已在named_references中）
    for each name in C.named_references:
        if name not in required_cards:
            required_cards.append(name)
    
    # 3. 对每个必须投入的卡名评估
    for each card_name in required_cards:
        in_D = [c for c in D if c.name == card_name]
        count_in_D = len(in_D)
        
        if count_in_D == 0:
            # 致命：D中无此卡→C完全不可用
            constraint_cost += 8.0  # ACC严重扣分
            continue
        
        # 卡位机会成本：投入count_in_D张此卡占用了count_in_D个卡位
        # 这些卡位本可用于投入其他卡
        slot_cost = count_in_D * 0.5  # 每卡位0.5机会成本
        
        # 出场后永久损失风险（仅针对SUMMON_RULE中的除外/送墓成本）
        if C的SUMMON_RULE涉及"除外"该卡名:
            if count_in_D == 1:
                slot_cost += 1.5  # 仅1张→出场即永久损失→高风险溢价
            elif count_in_D == 2:
                slot_cost += 0.5  # 2张→有备份但仍有风险
            # 3张→基本无风险
        
        constraint_cost += slot_cost
    
    # 4. 评级转换
    if constraint_cost >= 8.0:
        deckbuilding_feasibility = "IMPOSSIBLE"  # D中缺关键卡→不可用
    elif constraint_cost >= 3.0:
        deckbuilding_feasibility = "HEAVILY_CONSTRAINED"  # 需大量卡位投入
    elif constraint_cost >= 1.0:
        deckbuilding_feasibility = "MODERATELY_CONSTRAINED"  # 需要适度投入
    else:
        deckbuilding_feasibility = "UNCONSTRAINED"  # 无额外约束
    
    return constraint_cost, deckbuilding_feasibility
```

**deckbuilding constraints对ACC的修正**：
```
# 卡组建设约束影响ACC的所有子维度
# ISD_slot_penalty = constraint_cost × 0.3（最高扣2.4分）
# 若deckbuilding_feasibility == "IMPOSSIBLE" → ACC = 0（完全不可用，覆盖所有子维度）
# 在EFF分母中：raw_cost += constraint_cost × 0.5（卡组建设的隐性成本）
```

**与§5.6字段协同的联动**：当C需要的指定卡名属于特定字段时（如"究极宝玉神 虹龙"属于"宝玉兽"系列），C间接与该字段产生正向需求协同——因为玩家本来就可能在D中投入该字段的卡。此协同通过§5.6的trait_synergy（字段匹配）和§5.6.1的reference_graph（指名关联）双重捕获。

**P54新增·FIX-1·自肃构筑机会成本在deckbuilding_constraints中的显式化**：

自肃的构筑机会成本（§4.3.0.1）属于deckbuilding_constraints维度——它建模的不是"C自身的效果限制"，而是"C对卡组构筑空间的压缩"。在deckbuilding_constraints体系中新增`lock_opportunity_cost`约束类型：

```python
@dataclass
class LockOpportunityConstraint:
    """自肃导致的构筑机会成本约束"""
    constraint_type: str = 'LOCK_OPPORTUNITY_COST'
    lock_type: str               # LOCK_SS_ONLY_ATTRIBUTE / LOCK_SS_ONLY_ARCHETYPE / ...
    lock_attribute: str          # 被锁定的属性/字段等（如"暗"）
    excluded_staple_count: int   # 被排斥的泛用卡数量
    opportunity_cost: float      # 机会成本值（ICP单位）
    archetype_purity_discount: float  # 纯字段折扣

    def get_constraint_cost(self):
        """
        自肃机会成本在deckbuilding_constraints中的代价。
        此代价参与EFF分母计算（§7），反映"带这张卡→限制卡组构筑→性价比降低"
        """
        # 机会成本越高→约束越昂贵
        return self.opportunity_cost * 2.0  # 乘以2映射到constraint_cost体系

    def get_feasibility_penalty(self):
        """
        若机会成本极高（排斥了大量泛用卡）→deckbuilding_feasibility降低
        """
        if self.opportunity_cost > 2.5:
            return 0.3  # 极昂贵——几乎强迫纯字段构筑
        elif self.opportunity_cost > 1.5:
            return 0.5
        elif self.opportunity_cost > 0.5:
            return 0.7
        else:
            return 0.9  # 几乎无影响
```

**自奏圣乐暗属性自肃的deckbuilding_constraints评估**：

```
constraint_type = LOCK_OPPORTUNITY_COST
lock_type = LOCK_SS_ONLY_ATTRIBUTE
lock_attribute = 暗
excluded_staple_count ≈ 6（灰流丽、增殖的G、尼比鲁、效果遮蒙者、屋敷童、幽鬼兔）
opportunity_cost = 1.5（来自§4.3.0.1计算）
archetype_purity_discount = 0.6

→ constraint_cost = 1.5 × 2.0 = 3.0
→ deckbuilding_feasibility_penalty = 0.7（中等约束）

在EFF分母中：raw_cost += 3.0 × 0.5 = 1.5
反映：带自奏下级怪兽→放弃强力手坑→"带这张卡的代价"增加了1.5单位
```

---


## 补充 6：自肃体系完整扣分表 (§4.3) (SCATTER)

```python
# === 自肃类型枚举与扣分值（2026-08-02 同步代码 `probability_tables/lock_penalties.py` 全量）===

SELF_LOCK_PENALTIES = {
    # 召唤限制
    "LOCK_NO_SS_AT_ALL":                -4.0,   # "不能把怪兽特殊召唤" → 最严厉自肃
    "LOCK_NO_SS_FROM_DECK":             -1.5,   # 不能从卡组特召
    "LOCK_NO_SS_FROM_EXTRA":            -2.0,   # 不能从额外特召
    "LOCK_NO_SS_FROM_GY":               -1.0,   # 不能从墓地特召
    "LOCK_NO_SS_FROM_HAND":             -1.2,   # 不能从手卡特召
    "LOCK_NO_NORMAL_SUMMON":            -1.5,   # 不能通常召唤
    "LOCK_NO_SS_SPECIFIC_RACE":         -0.8,   # 不能把特定种族怪兽特召
    "LOCK_NO_SS_SPECIFIC_ATTRIBUTE":    -0.8,   # 不能把特定属性怪兽特召
    "LOCK_NO_SS_SPECIFIC_CARD_TYPE":    -1.0,   # 不能把融合/同调/超量/链接怪兽特召（单一类型）
    "LOCK_NO_NS_SS_THIS_TURN":          -3.0,   # 召唤·特殊召唤双重自肃（P86-FIX）
    "LOCK_NO_BATTLE_DAMAGE":            -0.5,   # 战斗伤害封锁
    "LOCK_NO_EFFECT_DAMAGE":            -0.5,   # 效果伤害封锁

    # 效果发动限制
    "LOCK_NO_MONSTER_EFFECT":           -2.5,   # 不能发动怪兽效果
    "LOCK_NO_SPELL_TRAP":               -1.5,   # 不能发动魔法·陷阱卡
    "LOCK_NO_ATTACK":                    -1.0,   # 不能攻击

    # 字段/类型限制
    "LOCK_ONLY_ARCHETYPE_SS":           -0.5,   # 只能把指定字段怪兽特召
    "LOCK_SYNCHRO_ONLY":                -0.8,   # 只能用指定方式召唤
    "LOCK_SS_ONLY_ARCHETYPE":           -2.0,   # "不是[字段]怪兽不能特殊召唤"
    "LOCK_SS_ONLY_ARCHETYPE_CARD":      -0.4,   # 仅限字段卡特殊召唤
    "LOCK_SS_ONLY_TYPE":                -1.5,   # "不是[融合/同调/超量/链接]怪兽不能特殊召唤"
    "LOCK_SS_ONLY_RACE":                -1.5,   # "不是[种族]族怪兽不能特殊召唤"
    "LOCK_SS_ONLY_ATTRIBUTE":           -1.5,   # "不是[属性]属性怪兽不能特殊召唤"
    "LOCK_SS_FROM_ED_ONLY_TYPE":        -1.0,   # 额外卡组类型自肃

    # 灵摆召唤专用自肃（范围仅限灵摆召唤，比全特殊召唤宽松）
    "LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE": -0.8,  # 仅灵摆召唤属性限制
    "LOCK_PENDULUM_SUMMON_ONLY_RACE":      -0.8,  # 仅灵摆召唤种族限制
    "LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE": -1.0,  # 仅灵摆召唤字段限制
    "LOCK_NO_PENDULUM_SS_AT_ALL":          -1.0,  # 不能灵摆召唤（但仍可其他特殊召唤）

    # 使用方式限制
    "LOCK_USE_AS_MATERIAL_RESTRICTION": -1.5,   # 不能作为素材
    "LOCK_ONLY_ONE_EFFECT_PER_TURN":    -0.5,   # 1回合效果发动次数限制
    "LOCK_LEAVE_FIELD_MODIFY":          -1.0,   # 条件性离场方式修改
}

# === 自肃时限修正 ===

# **2026-08-02 裁决：以下 DURATION_PENALTY_MODIFIERS 表与 calculate_self_lock_penalty 已退役**
# （仅被死代码引用；生产函数 `scorer/scoring/icp/_self_lock.py::_apply_self_lock_penalty`
# 使用下方 DURATION_MODIFIERS + TIMING_MODIFIERS + scope_mod + ×1.3免疫 的复合公式）。

DURATION_PENALTY_MODIFIERS = {
    "PERMANENT":      1.0,    # 永久自肃（全额扣分）
    "THIS_TURN":      0.35,   # 仅当回合（扣35%）
    "WHILE_ON_FIELD": 0.60,   # 在场时（扣60%）
    "POST_ACTIVATION": 0.50,  # 效果发动后（扣50%）
}

# === 生产时限修正（`scorer/probability_tables/lock_penalties.py`）===

DURATION_MODIFIERS = {
    "PERMANENT": 1.0, "TURN_END": 0.8, "THIS_TURN": 1.0,
    "WHILE_ON_FIELD": 0.9, "WHILE_ON_FIELD_THIS_TURN": 0.25, "DUEL": 1.5,
}

TIMING_MODIFIERS = {
    "POST_ACTIVATION": 0.7,  # 发动后生效，可先做其他操作
    "TURN_LOCK": 1.0,        # 全局回合锁定，无顺序灵活性
    "IMMEDIATE": 1.2,        # 立即生效，无法先做其他操作
}

# 生产自肃扣分公式（_apply_self_lock_penalty）：
#   Σ_self_lock(base × DURATION_MODIFIERS[duration] × TIMING_MODIFIERS[timing]
#                × scope_mod × conflict_ratio) ，
#   其中 scope_mod：DECK_WIDE=1.0 / BOTH_PLAYERS=0.65（双方封锁的对称成本，G1 表另有 ×0.8 正原子建模，不双计）/ SELF=0.5；
#   is_negation_immune → ×1.3；conflict_ratio 由 acc.py 精细化。
# OPPONENT_ONLY / BOTH_PLAYERS scope 不再按自肃扣分（正面封锁或 G1 对称折扣建模）。

---


## 补充 16：ISD计算子函数 (GAP)

框架 §4.1.1 描述了ISD的概念但缺少具体计算函数：

```python
def calculate_isd(C: Card, deck_D: list[Card]) -> float:
    """
    计算一张卡的出场难度（Inherent Summoning Difficulty）。
    返回值 0~10。得分越高 = 越容易出场。
    
    基础分数 = 10（满分）
    每有一个困难 → 扣分
    """
    base = 10.0
    
    # === 主卡组怪兽 ISD ===
    if C.card_type == "MONSTER" and C.monster_type not in (
        "FUSION", "SYNCHRO", "XYZ", "LINK"
    ):
        # 通常怪兽 / 效果怪兽（主卡组）
        level = C.level or 4
        
        if C.cannot_be_normal_summoned and C.cannot_be_special_summoned:
            return 0.0  # 完全不能出场
        
        if C.cannot_be_normal_summoned:
            # 只能特召出场
            if has_self_ss(C):
                base = 8.0  # 可通过自身效果特召
            else:
                base = 5.0  # 需要其他卡特召
        else:
            # 可通常召唤
            if level <= 4:
                base = 9.5  # 不耗祭品，随时可通召
            elif level <= 6:
                base = 7.0  # 需要1只祭品
                base += tribute_ease(C, deck_D)  # 祭品供给修正
            else:
                base = 5.0  # 需要2只祭品
                base += tribute_ease(C, deck_D)
            
            # 自跳手段（不占通召权）
            if has_self_ss(C):
                base = max(base, 9.0)  # 自跳后ISD至少9.0
        
        # Spirit怪兽ISD折扣（P43-GAP-2）
        if C.is_spirit or C.inferred_spirit:
            base -= 0.5  # Spirit回手需要再出场
        
        # 二重怪兽修正
        if C.is_gemini:
            base -= 0.3  # 再度召唤需要额外通召权
    
    # === 额外卡组怪兽 ISD ===
    elif C.monster_type in ("FUSION", "SYNCHRO", "XYZ", "LINK"):
        base = calculate_extra_deck_isd(C, deck_D)
    
    # === 魔法卡 / 陷阱卡 ISD ===
    elif C.card_type in ("SPELL", "TRAP"):
        base = 9.5  # 魔法卡从手卡直接发动，陷阱卡需盖放一回合
        if C.card_type == "TRAP" and C.trap_type != "COUNTER":
            base -= 1.5  # 陷阱卡延迟发动
    
    return clamp(base, 0, 10)

def tribute_ease(C: Card, deck_D: list[Card]) -> float:
    """
    祭品供给便利性修正。
    检查D中是否有能提供额外祭品/代用祭品的卡。
    """
    bonus = 0.0
    for other in deck_D:
        if other.name == C.name:
            continue
        for effect in other.effects:
            # Token生成（提供祭品）
            if has_atom_with_scope(effect, "SS_TOKEN", SELF_ONLY):
                bonus += 0.5
            # 双重祭品（USE_FACILITATION TRIBUTE_SUBSTITUTE）
            if effect.trigger_condition == "USE_FACILITATION":
                if any(cost.type == "TRIBUTE_SUBSTITUTE_DOUBLE" for cost in effect.costs):
                    bonus += 0.8
    return clamp(bonus, -1.0, 2.0)
```

---

