# ICP：单卡强度（Individual Card Power）

> **2026-08-11 表示说明**：本文中 `Effect.trigger_condition` / `trigger_constraint` 等字段名均指
> 效果的触发条件，代码中已迁移为 `TRIGGER_<NAME>` 原子（`Effect.atoms`，payload `TriggerDecl`），
> 经 `get_trigger_condition` / `get_trigger_decl` 读取。下游表（`TIMING_WINDOW` / 触发概率）仍按枚举名 key，零改动。

## 0. 总览

### 0.1 一句话

ICP = 效果拆成原子 → 逐原子按"基准值 × 质量 × 时机 × 频率"计价值 → 聚合（加身体数值、协同加成、扣成本/自肃）→ 归一化到 0~10。

### 0.2 阅读地图（本文结构）

| 章 | 内容 | 原编号 |
|---|---|---|
| §1 | 数据模型：效果文本被拆成什么（AtomEffect / ScopeCondition / 条件分支结构） | §3.1 |
| §2 | 原子目录：251 个正收益原子 + cost 目录，及各原子的专项计分规则 | §3.2 |
| §3 | 效果质量乘数（scope 收窄目标池） | §3.3 |
| §4 | 聚合：主公式 + 8 个子模型（负面净收益/资源转换/约束传播/成本/共链接/指名依赖…）+ 频率 | §3.4~§3.5 |
| §5 | 专项：封锁(LOCK)/无效(G0)/保护(H1/H2)/身板 的完整计分规则 | 原 G0/G1/G2/H1/H2 等 |
| 附录A | 真留白 / 已退役 / 未落地 清单 | — |
| 附录B | 变更史（P##/补充##/裁决 归并） | — |

### 0.3 原子目录的「定义状态」三态（§2 表第三列）

每个原子类型标注定义状态：

- **见正文** —— 框架正文（本文件子表或 `acc.md` 补充6）已定义设计值。
- **值=X（来源）** —— 框架正文没写，但代码有确定值（`registry/atom_catalog/`、`probability_tables/lock_penalties.py` 或 parser 提取器）。2026-08-02 已把此前 109 行误标的「留白」按来源回填。
- **留白** —— 框架与代码均无值（真留白，需补设计）。

> **维护规则**：判定"无定义值"必须**跨文档/跨代码查证**（`acc.md` 补充6、`atom_catalog`、`lock_penalties`），不得只看本文件——否则会再误标假留白。

### 0.4 为什么算 ICP

给一副卡组打分，得先回答一个基础问题：**卡组里每张卡本身有多强**。

同样的效果，放在不同卡组里价值完全不同——有的卡单靠自己就能站住（高打点、无条件赚卡、泛用坑），有的卡必须整副卡组围着它转才有用（本家字段、素材指定）。ICP 量的是前者：**这张卡单卡投入卡组，能带来多少强度**。

但"强"不是一件事，是五个独立的问题：

1. 卡本身强不强？——效果在真空里有多大价值（ICP）
2. 打不打得出来？——召唤、发动顺不顺（ACC）
3. 配不配这套卡组？——和别的卡有没有协同（SYN）
4. 克不克对手？——对主流卡组是克制还是被克（MAT）
5. 值不值？——收益和消耗的资源成不成比例（EFF）

ICP 只回答第 1 个问题。为了把它单独拎出来，它做了个故意的假设：**假设这张卡的效果必定成功结算**——不被无效、不被去除、条件一定满足。这不是理想化偷懒，而是划清边界："效果到底能不能打出来"是 ACC 的事，"打出来划不划算"是 EFF 的事，ICP 只负责回答"如果它成了，它究竟能做什么"。

这也是为什么它是五个维度里最先算的：算一张卡的基本强度，不需要先知道卡组里还有谁；反过来，说"这张卡和卡组里的 X 配合好"，前提是你已经知道这张卡本身有什么效果。所以 ICP 是整条评分链的地基——先有单卡强度，才能谈协同、谈性价比。

---

## 3.1 原子效果提取

**核心思想**：每张卡的每个 Effect，其 `effect_text` 和 `cost_text` 被拆解为若干**原子效果（AtomEffect）**；每个原子的目标范围、价值、时机等细节由结构字段描述。本节定义这些结构及其取值规则。

> 编号说明：本节保留官方编号 `3.1`（跨文档引用锚点）。子节为 `3.1.x`。

### 3.1.1 三个核心结构

#### ScopeCondition —— 目标范围条件

````

ScopeCondition {
    type: Enum                  # SELF_ONLY / EXACT_NAME / ARCHETYPE / ARCHETYPE_MONSTER / ARCHETYPE_CARD / RACE / ATTRIBUTE / LEVEL_EXACT / LEVEL / SUMMON_TYPE / LEVEL_RANGE / ATK_RANGE / DEF_RANGE / MONSTER_CARD_TYPE_SINGLE / MONSTER_CARD_TYPE / ABILITY / CARD_TYPE / ANY_MONSTER / ANY_CARD / LINK_STATE / LINKED_ZONE / LINK_ARROW_POINTS_TO / SAME_COLUMN / ADJACENT_ZONE / SPATIAL / SUMMON_ORIGIN / BATTLE_POSITION / CONTROL / LOCATION / ZONE / BATTLE_REFERENCE / CHAIN_REFERENCE / NAME_CONTAINS
    value: str                  # 具体值（如"雷族"、"光"、"4"、"SPELL"、"FUSION"、"SPECIAL_SUMMONED"、"FACEUP_ATTACK"、"OWN"、"TUNER"、"LINKED_ZONE"、"SAME_COLUMN"、"ADJACENT_ZONE"、"TRIGGERING_CARD"、"MAIN_MONSTER_ZONE"、"EXTRA_MONSTER_ZONE"、"LINKED"、"MUTUAL_LINKED"、"EXTRA_LINKED"、"FROM_EXTRA_DECK"、"FROM_HAND"、"FROM_GY"、"FROM_BANISH"、"FROM_MAIN_DECK"、"RITUAL_SUMMONED"）。CHAIN_REFERENCE的value取值："TRIGGERING_EFFECT"（触发源效果，即"那个效果"）/ "PREVIOUS_CHAIN_LINK"（前一链块，即"那个效果连锁的卡的效果"·P27新增·GAP-4）。BATTLE_REFERENCE的value取值："BATTLE_PARTICIPANT"（战斗参战怪兽，即触发此效果的那场战斗中的己方参战怪兽，文本模式："那只自己怪兽" / "那只怪兽" 在战斗触发上下文中）。P30新增·GAP-4。LINK_STATE的value取值："LINKED"（连接状态·存在另一只link怪兽的箭头指向自己的区域或自己的箭头指向另一只link怪兽的区域）/ "MUTUAL_LINKED"（互相连接状态·两只link怪兽互相处于连接状态）/ "EXTRA_LINKED"（额外连接状态·3只以上link怪兽的连续连接链覆盖两个EX区）。P55新增·ARCH-1。SUMMON_ORIGIN的value取值："FROM_EXTRA_DECK"（从额外卡组特殊召唤的怪兽·P56新增·ARCH-1）/ "FROM_HAND"（从手卡特殊召唤的怪兽）/ "FROM_GY"（从墓地特殊召唤的怪兽）/ "FROM_BANISH"（从除外区特殊召唤的怪兽）/ "FROM_MAIN_DECK"（从主卡组特殊召唤的怪兽）/ "RITUAL_SUMMONED"（仪式召唤的怪兽）。SUMMON_ORIGIN描述的是怪兽当前在场上的"来源历史"（如何来到场上），是独立于静态CARD_TYPE的过程/历史属性——同一张融合怪兽既可"从额外卡组融合召唤"（满足FROM_EXTRA_DECK），也可"从墓地苏生"（不满足FROM_EXTRA_DECK但可能是FROM_GY）。当SUMMON_ORIGIN作为素材scope条件时：quality_multiplier取决于该起源的怪兽在场上出现的占比——FROM_EXTRA_DECK≈0.65（大多数额外卡组怪兽确实是正规出场的），FROM_GY≈0.25（苏生怪兽较罕见）；当SUMMON_ORIGIN作为效果生效前提时通过condition_satisfaction_probability判定（P55-FIX-4双路径模型）。P56新增·ARCH-1
    operator: Enum              # EQ / NEQ / GT / LT / GTE / LTE（默认 EQ）
    # P36新增：作用域排除修饰器
    exclude_exact_name: str | None  # 排除指定卡名（如"除了「废铁金刚」以外"→ exclude_exact_name="废铁金刚"）。此修饰器并非独立的ScopeCondition type，而是附着在现有scope上的排除声明——先按正常scope条件筛选，再排除匹配该卡名的实例
    # P42新增：自身排除修饰器
    self_excluded: bool  # 排除自身（C自身）。如"这张卡以外的灵魂怪兽"→ self_excluded=True 附着在 ABILITY:SPIRIT scope上。此修饰器对scope做减法——先按scope条件匹配候选池，然后从候选池中移除C自身。与exclude_exact_name的区别：exclude_exact_name按精确卡名排除指定卡，self_excluded按"自身"排除当前卡（通用语义，不限卡名）。提取正则：`这张卡以外的` / `此卡以外的`（在scope文本中检测"这张卡以外"前缀，检测到则标记 self_excluded=True）。在quality_multiplier中，self_excluded对scope施加微折扣（×0.92，排除1个候选项的影响）。此修饰器是整个游戏王文本中最高频的排除模式之一，缺失会导致TI/TO匹配中C自身被误计入候选触发源/触发目标
    # P43新增·DIV-1修复：触发源层面 vs 原子目标层面的排除澄清
    # self_excluded在此作用于原子目标的scope。当"这张卡以外的"修饰触发源（如"这张卡以外的灵魂怪兽召唤·特殊召唤成功的场合"）时，self_excluded在原子scope层面不适用（DRAW_PURE无scope），而是在触发约束层面通过TriggerConstraint.trigger_source_self_excluded应用。
    # 区分规则：(1) "这张卡以外的" + scope条件 + 触发事件动词（召唤/破坏/送墓等）→ 修饰触发源→trigger_source_self_excluded=True（§2.4.2）；(2) "这张卡以外的" + scope条件 + 原子操作动词（选/破坏/除外/回到手卡等）→ 修饰原子目标→ScopeCondition.self_excluded=True（§3.1）。
    # 数值影响：trigger_source_self_excluded → timing_window ×0.92；ScopeCondition.self_excluded → quality_multiplier ×0.92。语义等价但附着位置不同——代码实现时需根据修饰位置分别设置对应字段
}
````

要点：
- `type` 枚举即 scope 条件类型全集（**sync_check §3.1 同步对象**）。value 的具体取值语义见 §1.4。
- `exclude_exact_name` / `self_excluded` 是**减法修饰器**——先按 scope 匹配候选池，再排除指定卡 / 自身。两者对 quality 施加微折扣（×0.92）。
- **self_excluded 的双位置规则**（P43·DIV-1）："这张卡以外的" + 触发事件动词（召唤/破坏/送墓）→ 修饰**触发源**，置 `trigger_source_self_excluded`（timing ×0.92）；"这张卡以外的" + 原子操作动词（选/破坏/除外）→ 修饰**原子目标**，置 `ScopeCondition.self_excluded`（quality ×0.92）。

#### AtomEffect —— 原子效果

````

AtomEffect {
    type: AtomType              # 原子类型枚举
    value: float                # 数值（如数量、ATK变化量）
    source_locations: Set[Enum] # 来源位置集合（DECK/GY/HAND/BANISH/FIELD/EXTRA_DECK/OPPONENT_FIELD/PENDULUM_ZONE/NONE）
                                # 支持复合来源，如 {HAND, GY} 表示"从手卡或墓地"
                                # PENDULUM_ZONE：从灵摆区（魔陷区中的灵摆区域）发动/特召
    target_location: Enum       # 目标位置
    scopes_groups: List[ScopeGroup] # 目标范围条件组列表，组间为 OR 关系，组内为 AND 关系
                                    # 单条件: [ScopeGroup([ScopeCondition(RACE, "雷族")])]
                                    # AND 复合: [ScopeGroup([ScopeCondition(RACE, "雷族"), ScopeCondition(ATTRIBUTE, "光")])]
                                    # OR 选择: [ScopeGroup([ScopeCondition(EXACT_NAME, "A")]), ScopeGroup([ScopeCondition(EXACT_NAME, "B")])]
    is_targeting: bool          # 是否取对象
    is_self: bool               # 是否作用于自身
    is_mandatory: bool          # 是否强制发动（按原子粒度，默认继承 Effect.is_mandatory）
                                # 用于表达"前半必发 + 后半选发"的混合模式（如"那之后，可以..."）
    is_token: bool              # 是否涉及衍生物
    restriction: str | None     # 额外限制描述
    rider: Enum | None          # 附加修饰器（如 RIDER_BANISH_ON_LEAVE / RIDER_DESTROY_ON_LEAVE / RIDER_IGNORE_SUMMON_COND 等）
    quality_multiplier: float   # 质量乘数（由 target scopes_groups 决定）
    battle_position: Enum | None  # 特殊召唤时的初始表示形式（FACEUP_ATTACK / FACEUP_DEFENSE / FACEDOWN_DEFENSE），None=默认攻击表示。仅 SPECIAL_SUMMON / SS_SELF_* 原子有效
    source_locations_and: bool  # 多个 source_locations 之间是 AND 关系（如"手卡·卡组·墓地各把1只"）还是 OR 关系（默认=False=OR）
                                # AND 模式下不适用概率加权和，改用"最窄来源的乘数 × 复合惩罚0.75"
    sequential_dependency_discount: float  # 时序依赖折扣（默认=1.0）。当原子位于"那之后"连接的后段时，×0.85（前段失败则后段不发）。仅后段原子受此折扣，前段原子维持1.0
}
````

要点：
- `scopes_groups`：目标范围条件组。顶层为 **OR**，组内为 **AND**（取值规则见 §1.5）。
- `source_locations`：来源位置集合。复合来源的价值按概率加权和（规则见 §1.3）。
- `sequential_dependency_discount`：位于"那之后"后段的原子 ×0.85（前段失败则后段不发）。
- 混合"前半必发 + 后半选发"用 `is_mandatory` 按原子粒度表达。

#### Effect 新增字段 —— 条件分支 / 素材条件 / 条件增强

效果可能携带四种"条件性"结构之一（互斥，提取优先级见下）：

| 结构 | 语义 | 判定时机 | 引入 |
|---|---|---|---|
| `ConditionalAtomGroup` | ● 子项按数量阈值分支——哪组原子生效 | 运行时 | P20 |
| `ConditionalEnhancement` | 素材条件满足时"再"追加增强 | 召唤时一次性 | GAP-2 |
| `ConditionalEffectGrant` | 素材持续附着时解锁独立 Effect | 持续存在才有效 | P35 |
| `ConditionalEffectAmplification` | 无条件发动 + 运行时条件增强 | 每次发动动态判定 | P55 |

提取优先级：● 子项 > "再"前缀 > "得到以下效果" > "对方场上/自己墓地有X存在的场合，那些Y"。

````

# === 效果内条件分支结构（P20修复）===
# 部分效果的内部使用 ● 子项目符号表达层级条件分支（如"●1张以上:...●2张以上:...●3张以上:...●4张:..."）
# 这些 ● 子项之间是数量条件分支——根据运行时变量（如破坏数量）决定哪些子组原子生效
ConditionalAtomGroup {
    threshold: int              # 触发此组的数量阈值（如1、2、3、4）
    threshold_source: Enum      # 阈值来源：PRECEDING_DESTROY_COUNT（前段破坏数量）/ SENT_TO_GY_COUNT / SPECIAL_SUMMON_COUNT / 等
    atoms: List[AtomEffect]     # 当阈值满足时生效的原子效果列表
    has_optional: bool          # 此组中是否包含"可以"选发词（如"●3张以上：可以选场上1张卡除外"）
}
````

**ConditionalAtomGroup 阈值概率**：每组价值 × P(达到该阈值)。P(X≥k) 用期望值 X_exp 的几何分布估计：`P(X≥k) = max(0, min(1, (X_exp - k + 1) / X_exp))`。例：X_exp=2（双方灵摆区期望卡数）→ P(≥1)=1.0, P(≥2)=1.0, P(≥3)=0.5, P(≥4)=0.25。

````

ConditionalEffectGrant {
    material_condition: MaterialCondition  # 素材持续存在条件
        # type: HAS_SPECIFIC_MATERIAL（有特定卡作为素材）
        # card_name: str（指定素材的卡名，如"机装天使 引擎天兵"）
        # location: ATTACHED_AS_XYZ_MATERIAL（作为超量素材附着）
        # is_continuous_check: bool（True=持续检查素材是否存在；False=仅召唤时判定一次）
    granted_effect_ref: int | None  # 被grant的Effect的id引用（在Effect分段后关联），若为None则此Effect自身即为被grant的效果
    P_material_satisfied: float     # P(素材条件满足)的默认估计值（≈0.30~0.50，取决于D中是否有手段用指定卡作素材）
}
# ConditionalEffectGrant 的提取时机在§2.6中作为独立的预处理步骤（规则8），先于编号效果分段。
# 提取正则：`这张卡有「([^」]+)」在作为超量素材的场合，得到以下效果[。．.](.*)`
# 日文模式：`このカードが「([^」]+)」をＸ素材としている場合、以下の効果を得る[。](.*)`
# 英文模式：`If this card has "([^"]+)" as (Xyz )?material, it gains the following effect\. (.*)`
# 提取后：(1) 将"得到以下效果"之后的文本（通常为●子项或无编号效果文本）拆分为独立Effect；
# (2) 将该Effect的 conditional_effect_grant 设置为对应的 ConditionalEffectGrant 结构；
# (3) 该Effect的timing_window_multiplier叠加P(material_satisfied)折扣（即最终窗口=input_window × P_material_satisfied）
````

**ConditionalEffectGrant** 提取正则：``这张卡有「([^」]+)」在作为超量素材的场合，得到以下效果``（日/英文变体见代码）。提取后：①"得到以下效果"之后的文本拆为独立 Effect；②置 `conditional_effect_grant`；③该 Effect 的 timing 窗口 × P(material_satisfied)（默认 0.30~0.50）。

````

ConditionalEffectAmplification {
    amplification_condition: AmplificationCondition  # 增强触发条件
        # condition_text: str           # 条件文本（如"对方场上有连接状态的表侧表示怪兽存在的场合"）
        # condition_type: Enum          # OPPONENT_HAS_LINKED_MONSTER / SELF_HAS_LINKED_MONSTER /
        #                               # FIELD_HAS_SPECIFIC_CARD / GY_HAS_ARCHETYPE / 等
        # P_condition_met: float        # 条件满足概率（∈[0,1]，由CoLinkModel或环境矩阵估算·P55-ARCH-3）
        # is_per_activation: bool       # True=每次发动时重新判定（默认）；False=仅首次判定
    base_atoms: List[AtomEffect]       # 总是生效的原子列表（无条件部分）
        # 管弦乐琴效果②：base_atoms=[RETURN_TO_DECK(source=BANISH, target=DECK, scope=RACE+CONTROL)]
    amplified_atoms: List[AtomEffect]  # 条件满足时追加的原子列表
        # 管弦乐琴效果②：amplified_atoms=[ATK_BECOME(0), DEF_BECOME(0), NEGATE_EFFECT]
        # 这些原子的scope通过P54-ARCH-3照应词解析已正确映射（如"那些怪兽"→对方场上连接状态的表侧表示怪兽）
    P_amplification_condition_met: float  # 条件满足概率（直接从amplification_condition.P_condition_met引用）
    is_pre_condition_not_post: bool    # True=条件在发动时判定（"的场合"在发动前）；False=在结算时判定（"的场合"在效果处理中·罕见）
}
# Extraction rule: 在effect_text中检测以下模式→
# 模式1（对方条件）："对方场上有[条件]存在的场合，那些怪兽[增强效果]"
#   例："对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0，效果无效化"
#   → base_atoms: [前段效果（从"才能发动"后到条件子句之前的部分）]
#   → amplified_atoms: [条件子句后的增强效果原子，scope已通过照应词解析替换]
# 模式2（自身条件）："自己墓地有[字段]怪兽存在的场合，这个效果变成[增强后的完整效果描述]"
#   例："自己墓地有「闪刀姬」怪兽存在的场合，这个效果变成..."
#   → base_atoms: [默认版本的效果原子]
#   → amplified_atoms: [增强版本的效果原子（替代base而非追加）]
# 模式3（数值增强）："自己基本分比对方少的场合，[基础效果]。那之后，[追加效果]"
#   → 此时追加效果在"那之后"连接——若仅当条件满足时才执行"那之后"部分，归类为此
# 提取优先级（在§2.6规则11中定义）：
#   (1) 先检测●bullet子项 → 优先ConditionalAtomGroup
#   (2) 再检测"再"前缀 → 优先ConditionalEnhancement
#   (3) 再检测"得到以下效果" → 优先ConditionalEffectGrant
#   (4) 最后检测"对方场上/自己墓地有X存在的场合，那些Y"模式 → ConditionalEffectAmplification
#   此优先级确保条件分支语义正确——同一条效果文本不会同时被多个条件结构解析
# ICP处理（见§3.4.1.1 P55-ARCH-2）：
#   ICP_contribution = Σ(base_atom_i.value) + Σ(amplified_atom_j.value × P_amplification_condition_met)
#   区别于 ConditionalEnhancement（enhanced_atoms也在ICP求和后×P_material_satisfied——一次性判定）
#   ConditionalEffectAmplification的amplified_atoms在每次使用效果时动态判定→
#   在频率乘数（frequency_multiplier）计算时：若amplified_atoms依赖条件且条件不总是满足→
#   effective_frequency = frequency_multiplier × P_amplification_condition_met（保守估计）
````

**ConditionalEffectAmplification 的 ICP 处理**：`ICP = Σ(base_atom_i.value) + Σ(amplified_atom_j.value × P_amplification_condition_met)`。区别于 ConditionalEnhancement（enhanced 也 ×P_material_satisfied）。频率乘数处：`effective_frequency = frequency_multiplier × P_amplification_condition_met`（保守估计）。

### 3.1.2 source_locations 复合来源取值

- **单一位置**："从手卡" → `{HAND}`。
- **多候选位置（OR，默认）**："手卡·墓地存在" → `{HAND, GY}`，价值按**概率加权和**（多位置可用性互补，替代旧 max 取法）：
  `source_location_multiplier = Σ( P(source_i) × value(source_i) )`；P(source_i) 默认 1/n，有 D 数据时动态估算（如 P(GY)=D 中能从墓地触发该卡的密度）。
- **AND（"各"语义）**：文本含"各"（"从手卡·卡组·墓地各把1只"）→ `source_locations_and=True`，全部来源必须都有合法目标：
  `source_location_multiplier = min(各来源乘数) × 0.75`；不适用概率加权；原子强制绑定（要么全生效要么全不发）。
- "各"提取正则：`从.{0,30}各.{0,5}(把|将)` / `各把1只` / `各把(\d+)只`。

### 3.1.3 多区域 OR 选择时的对手优化策略（P44·GAP-3C）

当效果允许**对方**从多区域选择去除对象时（如"对方从手卡·额外卡组·场上·墓地合计除外 8 张"），对方按"损失最小化"优先牺牲低价值区域。区域价值排序（对方视角）：

````
opponent_zone_preference = {
    OPPONENT_EXTRA_DECK: 0.30,  # 最优先牺牲
    OPPONENT_FIELD:     0.50,
    OPPONENT_HAND:      0.70,
    OPPONENT_GY:        0.80,  # 最后牺牲
}
````

有效 `source_location_multiplier` 按此加权（非等权）。例（八云断巳剑 N=8、4 区域各 2 张）：`(2×0.30+2×0.50+2×0.70+2×0.80)/8 = 0.575`。此值与 `opponent_self_select_discount(0.55)` 方向一致但独立建模。

**适用范围**：N≥4 时对手有优化空间；N<4 时实际损失接近 0.40~0.50；某区域无卡时对方被迫挤占高价值区域。实际计算需从 D 估算对方各区域可选卡数。

### 3.1.4 scope 条件类型细分

#### SPATIAL / ZONE（空间/区域）

| SPATIAL value | 中文模式 | quality |
|---|---|---|
| LINKED_ZONE | "所连接区"/"连接端" | 0.65 |
| SAME_COLUMN | "相同纵列" | 0.55 |
| ADJACENT_ZONE | "相邻区域" | 0.70 |

| ZONE value | 中文模式 | quality |
|---|---|---|
| MAIN_MONSTER_ZONE | "主要怪兽区域" | 0.95 |
| EXTRA_MONSTER_ZONE | "额外怪兽区域" | 0.50 |
| PENDULUM_ZONE | "灵摆区域" | 0.60 |

**约束惩罚分化**（P28·ISSUE-2）：
- source 含 **HAND** 的原子（SS_FROM_HAND 等）：SPATIAL 只影响放置位置、不影响"能否找到目标" → quality **×1.25** 宽松修正（如 LINKED_ZONE 0.65 → 0.8125）。
- source 含 **DECK** 的原子（SS_FROM_DECK/SEARCH）：空间约束叠加在目标池约束上 → 保持原值。
- **主动效果**（spell_speed≥1 且非离场触发）：发动前提已被 ISD 惩罚过 → quality **×1.15** 修正，避免重复扣。
- **非连锁固有自召溢价**（2026-08-11 Type2 INHERENT_SUMMON）：不入连锁的固有自召（"把XX除外/解放/送去墓地的场合才能/可以特殊召唤"）只能被"召唤无效"类（神宣/神警）拦截、不能被效果无效（灰流丽/泡影/遮蒙）拦截 → 比入连锁自召更可靠 → 含 SS_* 原子的 INHERENT_SUMMON 效果 timing **×1.1**（"非连锁自招 > 连锁自招"，见 §2.4.1.2）。TIMING_WINDOW 中 INHERENT_SUMMON=1.0（随玩家意愿，同 IGNITION；出场条件可行性由 ISD 建模）。

提取正则：
```
(作为)?这张卡所连接区(的(自己|对方)场上)? → SPATIAL=LINKED_ZONE
这张卡的连接端 → SPATIAL=LINK_ARROW_POINTS_TO
(和|与)这张卡相同纵列 → SPATIAL=SAME_COLUMN
相邻(的)?区域 → SPATIAL=ADJACENT_ZONE
(主要|主)怪兽(卡)?区域 → ZONE=MAIN_MONSTER_ZONE
额外怪兽(卡)?区域 → ZONE=EXTRA_MONSTER_ZONE
灵摆(卡)?区域 → ZONE=PENDULUM_ZONE
```

#### LINK_STATE（连接状态）

"连接状态"（リンク状態）与"链接端"（リンク先）是**两个独立概念**：前者是卡自身状态，后者是区域属性（OCG 规则书权威引证见原始 P55-ARCH-1）。

| LINK_STATE value | 中文模式 | quality |
|---|---|---|
| LINKED | "连接状态" | 0.70 |
| MUTUAL_LINKED | "互相连接状态" | 0.55 |
| EXTRA_LINKED | "额外连接状态" | 0.20 |

**双路径语义**（P55-FIX-4）：
- 路径 A（修饰目标→scope 条件）："互相连接状态的自己怪兽不会被战斗破坏" → quality 折扣（AND 组内 min(scope_multiplier, LINK_STATE_quality) × 0.85^(n-1)）。例：min(1.3, 0.55) × 0.85^(1) = 0.468。
- 路径 B（修饰自身→生效前提）："连接状态的这张卡不会被破坏" → scope=SELF_ONLY 不变，保护价值 × P(linked)（CoLinkModel 取值）。
- 区分规则：LINK_STATE 在"这张卡/此卡"前/紧邻 → 路径 B；修饰其他怪兽集合 → 路径 A；两者同时出现 → 各走各的路径。

提取正则：
```
连接状态 / リンク状態 / linked state → LINKED
互相连接状态 / 相互リンク / co-linked → MUTUAL_LINKED
额外连接状态 → EXTRA_LINKED
```

#### ABILITY（能力标签）

统一 `ABILITY` scope，value 取能力名：

| 能力标签 | 中文 | 英文 | ABILITY value |
|---|---|---|---|
| 调整 | "调整" | Tuner | TUNER |
| 二重 | "二重" | Gemini | GEMINI |
| 灵魂 | "灵魂" | Spirit | SPIRIT |
| 反转 | "反转" | Flip | FLIP |
| 卡通 | "卡通" | Toon | TOON |
| 同盟 | "同盟" | Union | UNION |

提取规则：正则 `(调整|二重|灵魂|反转|卡通|同盟)`，匹配词不在种族名后缀中 → 提取。**quality = 0.70**。

**"灵魂"关键词消歧**（P41-2 补充）：匹配到的"灵魂"若是已知卡名/字段名（"灵魂鸟"、"灵魂的降神"）→ 不提取；后续是"怪兽" → 提取；后续是"鸟" → 不提取。

**P41-2：效果文本推断 is_spirit**：部分现代灵魂系列怪兽 DB type bitmask 无 SPIRIT 标志但文本符合 Spirit 特征（召唤/反转/特召回合结束阶段回手）。新增 `Card.inferred_spirit` 字段（默认 False），匹配 4 个回手模式即置 True；`is_spirit` 与 `inferred_spirit` 在 ABILITY:SPIRIT 匹配和 §5.6 灵魂矛盾检测中同等权重。

### 3.1.5 scopes_groups 复合筛选（质量乘数）

- 顶层 `scopes_groups` 为 **OR**：任一 ScopeGroup 满足即整体满足 → `quality = max(各组质量)`。
- 组内为 **AND**：`quality_of(group) = min(各 scope 类型乘数) × 0.85^(n-1)`（n=组内条件数）。例：RACE(0.8)×ATTRIBUTE(0.8)×LEVEL_RANGE(0.75) → 0.75×0.85²=0.542；又如 RACE(0.8)×ABILITY:TUNER(0.7) → 0.7×0.85¹=0.595。
- 空 scopes_groups → quality = 1.0。
- OR 语义提取："A或者B" 正则 `(.+?)或者(.+?)` 分拆为独立 ScopeGroup。

### 3.1.6 rider 修饰器

附着在父原子上的条件性负面标签（非独立原子）。父原子结算时生效，降低净价值；父原子结算后满足 rider 触发条件时追加负面状态。

### 3.2 原子类型枚举（AtomType）及提取规则

#### 3.2.1 正收益原子

> **code_gen_ident 全量目录（Phase B 对齐代码 `scorer/model/card/_enums_atom.py`，P52-ARCH-5）**：下表为代码枚举全部成员（251），语义取自代码注释。「定义状态」取值：(1) `见正文` = 框架正文（本文件子表或 acc.md 补充6）已定义设计值；(2) `值=X（来源）` = 框架正文未写、但代码有确定值（**2026-08-02 假留白回填**：此前 109 行误标「留白」，实为值存在于 `registry/atom_catalog/`、`probability_tables/lock_penalties.py` 或 parser 提取器，已按来源回填）；(3) `留白` = 框架与代码均无值（真留白，需补设计）。**维护规则：判定"无定义值"必须跨文档/跨代码查证（acc.md 补充6、atom_catalog、lock_penalties），不得只看本文件——否则会再误标假留白。**

| code_gen_ident | 语义（代码注释） | 定义状态 |
|----------------|------------------|----------|
| DRAW_PURE | 抽卡 / 检索 | 见正文 |
| DRAW_AND_REVEAL |  | 值=1.5（atom_catalog 基准） |
| DRAW_THEN_REVEAL |  | 见正文 |
| DRAW_THEN_DISCARD |  | 见正文 |
| DRAW_THEN_RETURN |  | 见正文 |
| DRAW_THEN_BANISH |  | 见正文 |
| DRAW_UNTIL |  | 值=1.2（atom_catalog 基准） |
| PER_TURN_DRAW |  | 值=1.8（atom_catalog 基准） |
| DRAW_PER_TURN |  | 见正文 |
| TRIGGER_DRAW |  | 值=0.8（atom_catalog 基准） |
| OPPONENT_DRAW |  | 值=-0.3（atom_catalog 基准） |
| BOTH_DRAW |  | 值=0.5（atom_catalog 基准） |
| SEARCH_EXACT_NAME |  | 见正文 |
| SEARCH_ARCHETYPE |  | 见正文 |
| SEARCH_RACE |  | 见正文 |
| SEARCH_ATTRIBUTE |  | 见正文 |
| SEARCH_LEVEL |  | 见正文 |
| SEARCH_ATK_DEF |  | 见正文 |
| SEARCH_ANY_MONSTER |  | 见正文 |
| SEARCH_BY_MONSTER_CARD_TYPE |  | 见正文 |
| SEARCH_ANY_CARD |  | 见正文 |
| SEARCH_MULTI |  | 见正文 |
| SELECT_ADD_TO_HAND |  | 值=1.0（atom_catalog 基准） |
| MILL_DECK_EXACT | 堆墓 | 见正文 |
| MILL_DECK_RANGE |  | 见正文 |
| MILL_DECK_TOP |  | 见正文 |
| MILL_HAND |  | 见正文 |
| MILL_OPPONENT_DECK |  | 见正文 |
| RECOVER_TO_HAND | 回收 | 见正文 |
| RECOVER_TO_FIELD |  | 见正文 |
| RECOVER_TO_DECK |  | 见正文 |
| RECOVER_TO_EXTRA |  | 见正文 |
| RECOVER_BANISH_TO_GY |  | 见正文 |
| RETURN_TO_EXTRA_DECK |  | 见正文 |
| SS_FROM_DECK | 特殊召唤 ── | 见正文 |
| SS_FROM_GY |  | 见正文 |
| SS_FROM_BANISH |  | 见正文 |
| SS_FROM_HAND |  | 见正文 |
| SS_FROM_EXTRA_DECK |  | 见正文 |
| SS_UNSPECIFIED |  | 见正文 |
| SS_SELF_FROM_HAND |  | 见正文 |
| SS_SELF_FROM_GY |  | 见正文 |
| SS_SELF_FROM_HAND_GY |  | 见正文 |
| SS_SELF_FROM_BANISH |  | 见正文 |
| SS_SELF_FROM_PENDULUM_ZONE |  | 见正文 |
| SS_TOKEN |  | 见正文 |
| FUSION_SUMMON |  | 见正文 |
| SYNCHRO_SUMMON |  | 见正文 |
| XYZ_SUMMON |  | 见正文 |
| LINK_SUMMON |  | 见正文 |
| SS_RITUAL_FROM_HAND |  | 见正文 |
| SS_RITUAL_FROM_HAND_NO_SPELL |  | 见正文 |
| SS_RITUAL_FROM_DECK |  | 见正文 |
| PLACE_FROM_DECK |  | 见正文 |
| PLACE_FROM_GY |  | 见正文 |
| PLACE_FROM_HAND |  | 见正文 |
| PLACE_FROM_DECK_GY |  | 见正文 |
| PLACE_FROM_HAND_DECK_GY |  | 见正文 |
| DESTROY | 去除 ── | 见正文 |
| DESTROY_MASS |  | 见正文 |
| DESTROY_MULTI |  | 值=2.0（atom_catalog 基准） |
| RULE_DESTROY |  | 见正文 |
| BANISH |  | 见正文 |
| BANISH_FACEDOWN |  | 见正文 |
| BOUNCE |  | 见正文 |
| BOUNCE_MASS |  | 见正文 |
| SPIN |  | 见正文 |
| SPIN_TO_BOTTOM |  | 见正文 |
| SEND_TO_GY |  | 见正文 |
| TRIBUTE |  | 见正文 |
| TAKE_CONTROL_FROM_OPPONENT |  | 见正文 |
| SELF_RETURN_TO_HAND |  | 见正文 |
| GIVE_CONTROL_TO_OPPONENT |  | 见正文 |
| SET_FACEDOWN |  | 见正文 |
| NEGATE_EFFECT_AND_DESTROY | 无效 / 阻抗 ── | 见正文 |
| NEGATE_ACTIVATION |  | 见正文 |
| NEGATE_ACTIVATION_AND_DESTROY |  | 见正文 |
| NEGATE_EFFECT_UNTIL_END | 擦·时限（效果直到回合结束时无效，效果遮蒙者型；base=2.5） | 见正文 |
| NEGATE_EFFECT | 康（单次效果无效，灰流丽型；base=3.0） | 见正文 |
| NEGATE_EFFECT_WHILE_FIELD | 擦·持续（在场期间效果无效化，装备怪兽型；base=3.0） | 见正文 |
| NEGATE_SUMMON |  | 见正文 |
| NEGATE_ATTACK |  | 值=1.5（atom_catalog 基准） |
| NEGATE_ALL_ON_FIELD |  | 见正文 |
| ANTI_CHAIN |  | 见正文 |
| LOCK_SEARCH_DECK | 封锁 ── | 见正文 |
| LOCK_SS_FROM_DECK |  | 见正文 |
| LOCK_SS_FROM_EXTRA |  | 见正文 |
| LOCK_SS_FROM_GY |  | 见正文 |
| LOCK_DECK_TO_GY |  | 见正文 |
| LOCK_ACTIVATE_SPELL |  | 见正文 |
| LOCK_ACTIVATE_TRAP |  | 见正文 |
| LOCK_ACTIVATE_SPELL_TRAP |  | 见正文 |
| LOCK_NO_SS_AT_ALL |  | 见正文 |
| ATTACK_LOCK_TARGET |  | 见正文 |
| LOCK_BATTLE_POSITION |  | 值=1.8（atom_catalog 基准） |
| TARGET_IMMUNE | 保护 ── | 见正文 |
| TARGET_IMMUNE_CANNOT_BE_TARGETED |  | 见正文 |
| IMMUNE_ACTIVATED_EFFECTS |  | 见正文 |
| BANISH_IMMUNE |  | 见正文 |
| EFFECT_DESTROY_IMMUNE |  | 见正文 |
| BATTLE_DESTROY_IMMUNE |  | 见正文 |
| UNAFFECTED_BY_SPECIFIC_CARD |  | 见正文 |
| UNAFFECTED_BY_EFFECTS |  | 值=3.0（atom_catalog 基准） |
| TRIBUTE_IMMUNE |  | 见正文 |
| CONTROL_IMMUNE |  | 见正文 |
| CANNOT_BE_ATTACK_TARGET |  | 值=0.8（atom_catalog 基准） |
| DESTROY_SUBSTITUTE |  | 见正文 |
| DESTROY_SUBSTITUTE_SEND_SELF |  | 见正文 |
| DESTROY_SUBSTITUTE_TRIBUTE_SELF |  | 见正文 |
| DESTROY_SUBSTITUTE_BANISH_SELF |  | 见正文 |
| DESTROY_SUBSTITUTE_DETACH |  | 见正文 |
| TRIBUTE_SUBSTITUTE_DOUBLE |  | 见正文 |
| BATTLE_DESTROY_IMMUNE_AURA |  | 值=2.2（atom_catalog 基准） |
| EFFECT_DESTROY_IMMUNE_AURA |  | 值=3.0（atom_catalog 基准） |
| TARGET_IMMUNE_AURA |  | 值=2.5（atom_catalog 基准） |
| TARGET_REDIRECT |  | 值=1.5（atom_catalog 基准） |
| ATTACK_REDIRECT |  | 值=1.5（atom_catalog 基准） |
| LP_DAMAGE | LP ── | 见正文 |
| LP_DAMAGE_EQUAL_TO_ATK |  | 见正文 |
| LP_DAMAGE_EFFECT |  | 值=0.5（atom_catalog 基准） |
| LP_RECOVER |  | 见正文 |
| SELF_LP_DAMAGE |  | 见正文 |
| SELF_LP_PAYMENT |  | 留白：文档与代码均无值（真留白，待补设计） |
| LP_DAMAGE_SCALED |  | 值=0.5（atom_catalog 基准） |
| BATTLE_DAMAGE_REFLECT |  | 值=2.0（atom_catalog 基准） |
| ATK_GAIN | 数值变更 ── | 见正文 |
| ATK_GAIN_WHILE_ON_FIELD |  | 见正文 |
| ATK_GAIN_TEMPORARY |  | 见正文 |
| DEF_GAIN |  | 见正文 |
| LEVEL_CHANGE |  | 见正文 |
| LEVEL_CHANGE_SELF |  | 见正文 |
| LEVEL_CHANGE_OTHER |  | 见正文 |
| LEVEL_MODULATION |  | 见正文 |
| ATTRIBUTE_GRANT |  | 值=0.4（atom_catalog 基准） |
| ATTRIBUTE_GRANT_ALL |  | 见正文 |
| ATTRIBUTE_CHANGE |  | 见正文 |
| RACE_GRANT |  | 值=0.4（atom_catalog 基准） |
| RACE_GRANT_ALL |  | 见正文 |
| RACE_CHANGE |  | 见正文 |
| COUNTER_PLACE |  | 见正文 |
| COUNTER_REMOVE |  | 见正文 |
| ATK_BECOME | 战斗 | 见正文 |
| DEF_BECOME |  | 见正文 |
| ATK_DEF_SWAP |  | 值=2.0（atom_catalog 基准） |
| BATTLE_STAT_VALUE |  | 见正文 |
| MULTI_ATTACK |  | 值=1.5（atom_catalog 基准） |
| EXTRA_ATTACK |  | 值=1.5（atom_catalog 基准） |
| DIRECT_ATTACK |  | 见正文 |
| PIERCING_DAMAGE |  | 见正文 |
| BATTLE_DAMAGE_DOUBLE |  | 值=1.0（atom_catalog 基准） |
| CHANGE_BATTLE_POSITION |  | 值=0.8（atom_catalog 基准） |
| BATTLE_POSITION_CHANGE |  | 见正文 |
| EQUIP_OPPONENT |  | 见正文 |
| EQUIP_FROM_FIELD_TO_SELF |  | 见正文 |
| EQUIP_TRANSFER |  | 见正文 |
| EQUIP_SELF |  | 值=1.0（atom_catalog 基准） |
| SET_IN_SLOT |  | 见正文 |
| NAME_CHANGE |  | 见正文 |
| EFFECT_COPY |  | 值=2.5（atom_catalog 基准） |
| EFFECT_APPLY |  | 值=1.8（atom_catalog 基准） |
| MATERIAL_ROLE_FLEX |  | 见正文 |
| MATERIAL_ARCHETYPE_GRANT |  | 值=1.0（atom_catalog 基准） |
| MATERIAL_FROM_HAND |  | 实现值 1.5（parser atom_missing，框架正式设计待补） |
| DICE_ROLL |  | 见正文 |
| COIN_TOSS |  | 见正文 |
| SHUFFLE_INTO_DECK |  | 值=0.5（atom_catalog 基准） |
| CONFIRM_DECK_TOP |  | 值=0.2（atom_catalog 基准） |
| DECK_SHUFFLE |  | 值=0.1（atom_catalog 基准） |
| SELF_DESTRUCT_AS_CONSEQUENCE |  | 见正文 |
| NORMAL_SUMMON_COST_REDUCTION |  | 见正文 |
| SELF_BEHAVIOR_RESTRICTION |  | 见正文 |
| META_SPELL_SPEED_UPGRADE |  | 见正文 |
| META_ACTIVATION_TIMING_EXPAND |  | 见正文 |
| META_PROTECTION_GRANT |  | 见正文 |
| META_ATK_DEF_AURA |  | 见正文 |
| META_COUNTER_PROTECTION |  | 见正文 |
| META_EFFECT_GRANT |  | 值=3.0（atom_catalog 基准） |
| NEGATIVE_AURA |  | 见正文 |
| PASSIVE_CONDITIONAL_SELF_DESTROY |  | 见正文 |
| RIDER_CANNOT_DIRECT_ATTACK |  | 见正文 |
| RIDER_CANNOT_ATTACK |  | 见正文 |
| ZONE_RELOCATE | 怪兽区域位置移动 ── | 值=1.0（atom_catalog 基准） |
| ZONE_SWAP |  | 值=1.5（atom_catalog 基准） |
| LOCK_ACTIVATE_DISCARD |  | 实现值 2.0（parser atom_extractor，框架正式设计待补） |
| LOCK_ACTIVATE_EFFECT |  | 值=3.5（atom_catalog 基准） |
| LOCK_ACTIVATE_SPELL_TRAP_LIMITED |  | 实现值 1.8（parser atom_extractor，框架正式设计待补） |
| LOCK_ATTRIBUTE_DECLARATION |  | 实现值 1.8（parser atom_extractor，框架正式设计待补） |
| LOCK_DECLARATION_CHOICE |  | 值=3.0（atom_catalog 基准） |
| LOCK_DESTROY_CARD |  | 值=2.0（atom_catalog 基准） |
| LOCK_DRAW |  | 实现值 2.5（parser atom_extractor，框架正式设计待补） |
| LOCK_FIELD_SIZE |  | 值=2.0（atom_catalog 基准） |
| LOCK_GY_BANISH |  | 实现值 2.0（parser atom_extractor，框架正式设计待补） |
| LOCK_HAND_LIMIT |  | 值=2.5（atom_catalog 基准） |
| LOCK_HAND_REVEAL |  | 值=1.5（atom_catalog 基准） |
| LOCK_NAME_DECLARATION |  | 实现值 3.5（parser atom_extractor，框架正式设计待补） |
| LOCK_NO_FLIP_SUMMON |  | 值=1.8（atom_catalog 基准） |
| LOCK_NO_NS_SS_THIS_TURN |  | 自肃扣分 -3.0（acc 补充6 SELF_LOCK_PENALTIES；parser 实现值 4.0（双值待裁决）） |
| LOCK_NO_PENDULUM_SS_AT_ALL |  | 自肃扣分 -1.0（acc 补充6 SELF_LOCK_PENALTIES；parser 实现值 3.0（双值待裁决）） |
| LOCK_ONLY_ARCHETYPE_SS |  | 自肃扣分 -0.5（acc 补充6 SELF_LOCK_PENALTIES） |
| LOCK_OPPONENT_ZONE |  | 值=1.5（atom_catalog 基准） |
| LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE |  | 自肃扣分 -1.0（acc 补充6 SELF_LOCK_PENALTIES；parser 实现值 2.0（双值待裁决）） |
| LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE |  | 自肃扣分 -0.8（acc 补充6 SELF_LOCK_PENALTIES；parser 实现值 2.0（双值待裁决）） |
| LOCK_PENDULUM_SUMMON_ONLY_RACE |  | 自肃扣分 -0.8（acc 补充6 SELF_LOCK_PENALTIES；parser 实现值 2.0（双值待裁决）） |
| LOCK_REMOVE_HAND_LIMIT |  | 值=1.5（atom_catalog 基准） |
| LOCK_SKIP_MAIN_PHASE_1 |  | 值=2.5（atom_catalog 基准） |
| LOCK_SKIP_MAIN_PHASE_2 |  | 值=2.5（atom_catalog 基准） |
| LOCK_SS_LINK |  | 实现值 2.5（parser atom_extractor，框架正式设计待补） |
| LOCK_SS_ONLY_ARCHETYPE |  | 自肃扣分 -2.0（acc 补充6 SELF_LOCK_PENALTIES） |
| LOCK_SS_ONLY_ATTRIBUTE |  | 自肃扣分 -1.5（acc 补充6 SELF_LOCK_PENALTIES） |
| LOCK_SS_ONLY_RACE |  | 自肃扣分 -1.5（acc 补充6 SELF_LOCK_PENALTIES） |
| LOCK_TRIBUTE_COST |  | 实现值 2.5（parser atom_extractor，框架正式设计待补） |
| LOCK_TRIBUTE_SUMMON |  | 实现值 2.0（parser atom_extractor，框架正式设计待补） |
| BANISH_SELF |  | 值=-2.0（atom_catalog 基准） |
| ALT_WIN_CONDITION |  | 值=5.0（atom_catalog 基准） |
| ATTACK_WHILE_DEFENSE |  | 值=0.8（atom_catalog 基准） |
| BATTLE_PHASE_LOCK_OPPONENT |  | 值=2.5（atom_catalog 基准） |
| BATTLE_PHASE_SKIP_SELF |  | 值=-1.5（atom_catalog 基准） |
| DECK_TOP_SCOUT |  | 值=0.6（atom_catalog 基准） |
| DEF_AS_ATK |  | 值=0.7（atom_catalog 基准） |
| DETACH_XYZ_MATERIAL |  | 值=1.0（atom_catalog 基准；parser 实现值 1.2（双值待裁决）） |
| EXTRA_NORMAL_SUMMON |  | 值=2.5（atom_catalog 基准） |
| FIELD_ARCHETYPE_LIMIT |  | 值见 acc.md §4.3.1 公式 -1.5+(limit-1)×0.5（FIELD_STATE_CONSTRAINT_PENALTIES -1.5 基础） |
| FIELD_SPELL_GRANT |  | 值=1.5（atom_catalog 基准） |
| FORCE_ATTACK_TO_SELF |  | 实现值 2.0（parser atom_missing，框架正式设计待补） |
| FUSION_SUBSTITUTE |  | 值=1.5（atom_catalog 基准） |
| GY_BANISH_MACRO |  | 值=3.0（atom_catalog 基准） |
| HAND_INSPECT |  | 值=0.8（atom_catalog 基准） |
| LP_COST_NEGATE |  | 值=2.0（atom_catalog 基准） |
| LP_DAMAGE_HALVE |  | 实现值 1.2（parser atom_extractor，框架正式设计待补） |
| LP_DAMAGE_SET |  | 实现值 1.2（parser atom_extractor，框架正式设计待补） |
| MONSTER_ABILITY_GRANT |  | 值=0.5（atom_catalog 基准） |
| PASSIVE_CONDITIONAL_SELF_SEND_TO_GY |  | 实现值 -2.0（parser atom_missing，框架正式设计待补） |
| PENDULUM_SUMMON |  | 值=1.5（atom_catalog 基准） |
| PLACE_IN_PENDULUM_ZONE |  | 值=2.0（atom_catalog 基准） |
| PLACE_ON_DECK_TOP |  | 值=1.2（atom_catalog 基准） |
| RITUAL_TRIBUTE_SUBSTITUTE |  | 值=1.5（atom_catalog 基准） |
| SEARCH_TO_EXTRA_DECK |  | 值=1.2（atom_catalog 基准） |
| SELF_ATTACK_LOCK |  | 值=-0.5（atom_catalog 基准） |
| SKIP_TO_END_PHASE |  | 值=2.5（atom_catalog 基准） |
| TRANSFER_MATERIAL |  | 值=1.5（atom_catalog 基准） |
| TURN_COUNT_ADVANCE |  | 值=1.0（atom_catalog 基准） |
| TURN_SKIP_OPPONENT |  | 值=5.0（atom_catalog 基准） |
| LOCK_SPECIFIC_ZONE |  | 见正文 §3.2.1 G1 LOCK表（值2.0） |
| LOCK_BANISH_ACTIVATION |  | 见正文 §3.2.1 G1 LOCK表（值1.5） |
| LP_HALVE |  | 见正文 §3.2.1 J（-1.5自身/3.0对方；atom_catalog 4.0 与正文不一致，待裁决） |
| LP_DAMAGE_NEGATE |  | 见正文 §3.2.1 J（期望战伤/1000×0.3；atom_catalog 1.5 与正文不一致，待裁决） |
| LP_DAMAGE_NEGATE_ALL |  | 见正文 §3.2.1 J（值2.0；atom_catalog 2.25 与正文不一致，待裁决） |
| LOCK_ACTIVATE_MONSTER_EFFECT |  | 见正文 §3.2.1 G1 LOCK表（值3.0） |
| LOCK_GRAVEYARD_ACTIVATION |  | 见正文 §3.2.1 G1 LOCK表（值2.0） |
| LOCK_SS_FROM_BANISH |  | 见正文 §3.2.1 G1 LOCK表（值1.5） |
| LOCK_SUMMON_TYPE |  | 见正文 §3.2.1 G1 LOCK表（值2.0） |
| NAME_REFERENCE | 卡级声明·卡名引用（「」内非字段卡名） | 声明原子（不入 ICP） |
| FIELD_REFERENCE | 卡级声明·字段引用（「」内字段名） | 声明原子（不入 ICP） |
| RITUAL_SPELL_REQUIRED | 卡级声明·仪式魔法卡名 | 声明原子（不入 ICP） |
| TREATED_AS_NAME | 卡级声明·卡名当作「XX」使用 | 声明原子（不入 ICP） |
| CANNOT_NORMAL_SUMMON | 卡级声明·不能通常召唤 | 声明原子（不入 ICP） |
| CANNOT_SPECIAL_SUMMON | 卡级声明·不能特殊召唤 | 声明原子（不入 ICP） |
| FIELD_SLOT_LIMIT | 卡级声明·字段级场上数量锁 | 声明原子（不入 ICP） |
| CONDITIONAL_SELF_DESTRUCT | 卡级声明·状态条件自毁（payload=ConditionalSelfDestruct） | 声明原子（不入 ICP） |
| SUMMON_FREQUENCY_RESTRICTION | 卡级声明·召唤频率限制（payload=FrequencyRestriction） | 声明原子（不入 ICP） |
| EQUIPMENT_CAP | 卡级声明·装备上限 | 声明原子（不入 ICP） |
| MATERIAL_REQUIREMENT | 卡级声明·素材要求（payload=MaterialRequirement，供 ISD/SYN/ACC 显式消费） | 声明原子（不入 ICP） |
| META_ATK_AURA_VALUE | 卡级声明·攻守光环数值（META_ATK_DEF_AURA 读 cdesc 攻击力±N） | 声明原子（不入 ICP） |
| FIELD_PRESENCE_REQUIREMENT | 卡级声明·场上条件要求（acc §4.3/§4.3.1） | 声明原子（不入 ICP） |
| GY_CONTENT_REQUIREMENT | 卡级声明·墓地内容条件（§4.3 ANY/ARCHETYPE） | 声明原子（不入 ICP） |
| BANISH_STATE_REQUIREMENT | 卡级声明·除外状态条件（EXILED_OWN/SELF_EXILED） | 声明原子（不入 ICP） |
| ALL_RESOURCE_ACTIVATION_COST | 卡级声明·全资源代价条件（手卡全弃/场上全解放） | 声明原子（不入 ICP） |
| PHASE_BOUND_ACTIVATION | 卡级声明·阶段绑定发动（准备/结束阶段） | 声明原子（不入 ICP） |
| RITUAL_MATERIAL_TYPE_RESTRICTION | 卡级声明·仪式素材类型限制（仪式/通常） | 声明原子（不入 ICP） |
| CARD_CONDITION_CLASS | 卡级声明·卡级条件分类（HAND_EMPTY/LP_LOW；逐效果 CONDITION_CLASS 已删除 2026-08-16） | 声明原子（不入 ICP） |
| FUSION_SPELL | 卡级声明·融合魔法卡（TYPE_SPELL+融合 in cname/cdesc[:50]） | 声明原子（不入 ICP） |
| RITUAL_BANISH_ALTERNATIVE | 卡级声明·仪式魔法墓地除外替代（isd tribute channel B） | 声明原子（不入 ICP） |
| FUSION_SPELL_PRESENCE | 卡级声明·融合提及（全文 cdesc/cname） | 声明原子（不入 ICP） |
| RITUAL_SEARCH_SUPPORT | 卡级声明·仪式检索支持（宽松正则） | 声明原子（不入 ICP） |
| HAND_DISCARD_EFFECT | 卡级声明·手牌破坏提及（isd event_driven） | 声明原子（不入 ICP） |
| EVENT_KEYWORD_PRODUCER | 卡级声明·事件关键词产生（isd event_stats） | 声明原子（不入 ICP） |
| TUNER_RECRUITER | 卡级声明·调整特召提及（isd summon_method） | 声明原子（不入 ICP） |
| NORMAL_MONSTER_SUPPORT | 卡级声明·通常怪兽支援（syn 5 上下文） | 声明原子（不入 ICP） |
| TRIBUTE_SUBSTITUTE | 卡级声明·解放代用（coherence 三词共现） | 声明原子（不入 ICP） |
| MANDATORY | 必发/选发（选发恒发；消费端缺省 False） | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| CHAIN | 是否入连锁（spell_speed>0=发动入连锁；PASSIVE/固有特召=False，2026-08-16 阶段A） | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| SPELL_SPEED | 魔法速度 1/2/3 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| QUICK_EFFECT | 是否诱发即时效果 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| TIMING_WORD | IF/WHEN 时机词 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| TARGETS_HOW | 取对象方式 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| ONE_TIME_USE | 一回合一次（区别于频率乘数原子） | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| TRIGGERED_PASSIVE | 一次性触发→持续生效复合模式 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| ACTIVATION_SOURCE | 发动来源（手卡/墓地/灵摆区...） | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| PASSIVE_ZONE | 被动效果生效区域 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| NEGATION_IMMUNE | 免疫无效 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| SELF_LOCK | 自肃（每锁一个原子） | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| SUMMON_ORIGIN_REQUIREMENT | 召唤来源要求 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| SUMMON_MATERIAL_CONDITION | 素材条件 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| CONDITIONAL_AMPLIFICATION | 条件放大 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| CONDITIONAL_ENHANCEMENT | 条件增强 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| AGGREGATION_MODE | 组内聚合模式（MAX_IN_GROUP） | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| CONDITIONAL_EFFECT_GRANT | 条件性赋予效果 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| NO_SEQUENTIAL_DISCOUNT | 免顺序折扣 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| ISD_MODIFIER | 独立发动判定修饰（can_activate_from_hand） | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| CONDITIONAL_GROUPS | 条件组 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| ACTIVATION_STATE_CONDITION | 有发动状态条件 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| OPTIONAL_ALT_COST | 可选替代代价 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| CONDITIONAL_CHOICE_UPGRADE | 条件性选择升级 | 效果级元数据原子（is_meta，消费方 meta_value 读） |
| IMPLICIT_ZONE_OPERATION | 隐式区域操作（目标LOCATION+操作类型） | 语义原子（payload 结构化语义） |
| RITUAL_MATERIAL_SOURCE_RESTRICTION | 仪式素材来源限制（仅场上） | 语义原子（payload 结构化语义） |
| XYZ_CHANGE_PATH | 叠放/升阶超量替代出场路径 | 语义原子（payload 结构化语义） |
| ADDITIONAL_NORMAL_SUMMON_GRANT | 追加通召供给 | 语义原子（payload 结构化语义） |
| MENTIONS_CARD_NAME | 文本提及卡名/字段（供提及兜底） | 语义原子（payload 结构化语义） |
| SELF_EXILE_END_PHASE | 结束阶段自身除外（灵魂型离场） | 语义原子（payload 结构化语义） |
| SELF_RETURN_HAND_END_PHASE | 结束阶段自身回手（灵魂怪兽 vul_helpers 模式1） | 语义原子（payload 结构化语义） |
| SYMMETRIC_EFFECT | 双方对称影响（双方抽卡/特召/破坏/除外/送墓 → ICP×0.80） | 语义原子（payload 结构化语义） |
| FIELD_COUNT_CONDITION | 条件含 场上有...张以上（syn causal_role 被动依赖） | 语义原子（payload 结构化语义） |
| GY_BANISH_IMMUNE | 墓地除外免疫关键词（isd grave.py 墓地保护） | 语义原子（payload 结构化语义） |
| SELF_REFERENCE | 自身指代（这张卡）位置标志（payload 5 布尔） | 语义原子（payload 结构化语义） |
| FROM_HAND_ACTIVATION | 手卡发动标志（mat/eff 3 标志忠实原子化；payload 含 can_activate_from_hand） | 语义原子（payload 结构化语义） |
| SELF_ATTACK_BLOCKED | 自身攻击被限制 | 语义原子（payload 结构化语义） |
| ACTIVATION_BLOCKED | 自身发动被限制 | 语义原子（payload 结构化语义） |
| GY_CONTENT_MENTION | 效果条件/cdesc 提及墓地有卡（_cond_table GY 目标守卫） | 语义原子（payload 结构化语义） |
| OPPONENT_TURN_MENTION | 对方回合提及（syn get_trigger_probability OPPONENT_TURN 分支） | 语义原子（payload 结构化语义） |
| SELF_EQUIP_ABILITY | 装备能力提及（isd union 装备态 VUL） | 语义原子（payload 结构化语义） |
| COUNTER_ATK_SCALING | 指示物驱动 ATK（isd counter_atk_estimate） | 语义原子（payload 结构化语义） |
| GY_HATE | 墓地针对（mat vul 对手画像） | 语义原子（payload 结构化语义） |
| DRAW_ON_SS_HANDTRAP | 抽+特召手坑画像（mat vul has_maxx_c_like） | 语义原子（payload 结构化语义） |
| TARGETS_OPPONENT | 目标指向对方（mat/db active_disruption） | 语义原子（payload 结构化语义） |
| GY_INVOLVED | 墓地涉入（mat/vul_phaseD GY-watcher） | 语义原子（payload 结构化语义） |
| LINK_CONDITIONED_PROTECTION | 连接状态条件保护（mat/vul_phaseD P55-FIX-1） | 语义原子（payload 结构化语义） |
| CONDITIONAL_PROTECTION | 条件性保护脆弱性（mat/vul_phaseC P29-GAP-4） | 语义原子（payload 结构化语义） |
| FUSION_ENABLER | 融合提及（acc/_isd_ed fusion_enablers） | 语义原子（payload 结构化语义） |
| CONDITIONAL_NSM | 条件性通召豁免的场上条件分类（conditional_isd P(condition_met)） | 语义原子（payload 结构化语义） |
| OPPONENT_HAND_DISRUPTION | 对手手牌破坏威胁（mat/vul_phaseC2，丢弃/除外/送墓/回手，payload threat 1.0/0.8；仅限"丢弃对方手卡"语义，自弃手卡不计） | 语义原子（payload 结构化语义） |
| INHERENT_SUMMON_COST | 固有自召召唤资源成本（parser 4 正则结构化 payload：banish_deck_named/send_to_gy_from_hand/banish_own_gy/tribute；eff/_summon_rule 读，替代原文扫描） | 语义原子（payload 结构化语义） |
| ADD_GLOBAL_EFFECT | 添加本回合全局效果标记（增殖的G"这个回合中以下效果适用"/小丑与锁鸟"这个回合双方不能X"，payload duration+player_scope，2026-08-16 阶段C） | 语义原子（payload 结构化语义） |
| TRAP_ACTIVATION_ON_SET_TURN | 陷阱盖放当回合发动授予（"可以把陷阱卡在盖放的回合发动"规则修改，白银之城的狂时钟①型，2026-08-16 阶段C收尾） | 语义原子（payload 结构化语义） |

> **声明原子提取范围**（2026-08-13 补设计）：`extract_declaration_atoms(card)` 扫描**主文本（card.cdesc）+ 灵摆文本（card.cpend）**，卡级声明覆盖整张卡。灵摆效果文本里的声明（如"这张卡不能特殊召唤"写在灵摆段）同样被提取为声明原子进 ceffects[0]。此前实现只扫主文本 cdesc，未覆盖灵摆文本。

##### A. DRAW（抽卡）

判定边界：从**卡组**将卡**不经过指定**地加入手卡。区别于"检索"（指定范围）、"翻看后加入"（先翻看再选择）。

提取模式（简体中文）：
```regex
(从卡组|从自己卡组)(抽|抽出|抽取)(\d+)张
```

| 子类型 | 模式 | $V_{draw}$（每张） |
|--------|------|------|
| DRAW_PURE | 纯抽卡，无后续丢弃 | 2.0 |
| DRAW_THEN_DISCARD | 抽卡后丢弃（如暗之诱惑） | 1.2 |
| DRAW_THEN_RETURN | 抽卡后回卡组（如强欲而谦虚之壶） | 0.8 |
| DRAW_THEN_BANISH | 抽卡后除外（如金满之壶） | 0.9 |
| DRAW_THEN_REVEAL | 抽卡后展示并决定 | 1.5 |
| DRAW_PER_TURN | 每回合持续抽卡（如"每次准备阶段抽1张"） | 1.8×持续回合期望 |

"翻看后加入"不计入 DRAW，归入 SEARCH（见 B）。

区分 DRAW 与"翻看后加入"的方法：
- 文本含 "翻看" + "从中选" + "加入手卡" → SEARCH（不是 DRAW）
- 文本含 "抽" + 无 "从中选" → DRAW
- 文本含 "翻开" + "加入手卡" → SEARCH

**抽卡数量提取**：
```regex
(抽|抽出|抽取)(\d+)张  →  数量 = 第2捕获组
最多(\d+)张            →  数量 = floor(第1捕获组 / 2)  # 取中位值
直到手卡变成(\d+)张     →  数量 = max(目标数 - 当前手卡估计, 0)
```

"当前手卡估计"：假设起手5张，每回合抽1张，期望手卡数 ≈ 4（经过消耗）。实际程序中可设 assume_hand_size = 4。

##### B. SEARCH（检索）

判定边界：从**卡组**中**指定范围**（卡名/字段/种族/属性/等级/攻击力等）将卡加入手卡。与 DRAW 的本质区别是**确定性**——DRAW 是随机，SEARCH 是定向。

提取模式：
```regex
(从卡组|从自己卡组).{0,15}(加入手卡|加手|加入手牌|加入手中)
```

若无 "抽" 字出现，或出现 "把.*加入"（非"抽"动作）→ SEARCH。

子类型及价值乘数：

| 子类型 | 范围描述模板 | 确定性乘数 | 说明 |
|--------|-------------|-----------|------|
| SEARCH_EXACT_NAME | "把1只「特定卡名」加入手卡" | 1.5 | 精确指定卡名。范围最窄（仅1张卡）、灵活性最低，但确定性最高（必定拿到目标）。乘数 1.5 低于 SEARCH_ARCHETYPE(1.8) 反映其适用场景更少的现实 |
| SEARCH_ARCHETYPE | "把1张「字段」卡/怪兽加入手卡" | 1.8 | 字段内任选，范围较大且仍在系列内，灵活性高于精确卡名检索 |
| SEARCH_RACE | "把1只[种族]族怪兽加入手卡" | 1.3 | 种族范围 |
| SEARCH_ATTRIBUTE | "把1只[属性]属性怪兽加入手卡" | 1.3 | 属性范围 |
| SEARCH_LEVEL | "把1只等级N的怪兽加入手卡" | 1.2 | 等级范围 |
| SEARCH_ATK_DEF | "把1只攻击力/守备力X的怪兽加入手卡" | 1.0 | 能力值范围 |
| SEARCH_ANY_MONSTER | "把1只怪兽加入手卡" | 1.5 | 任意怪兽 |
| SEARCH_BY_MONSTER_CARD_TYPE | "把1只[灵摆/融合/同调/超量/链接/仪式]怪兽加入手卡" | 1.55 | 按怪兽卡类型检索（灵摆/融合/同调/超量/链接/仪式）。范围比 SEARCH_ANY_MONSTER (1.5) 窄（仅限特定卡类型的怪兽），但比 SEARCH_ARCHETYPE (1.8) 宽（不限定字段）。位于两者之间，确定性乘数 1.55。正确匹配此子类型可避免将"灵摆怪兽"误归为 SEARCH_ANY_MONSTER+scope 约束，消除 quality_multiplier 与 SEARCH 确定性乘数的语义冲突 |
| SEARCH_ANY_CARD | "把1张卡加入手卡" | 1.6 | 任意卡（含魔陷） |
| SEARCH_MULTI | "把最多N张...加入手卡" | 乘数 × min(N, 2) | 多张检索 |

**自我检索/自指循环检测（P20修复）**：
当 SEARCH_EXACT_NAME 原子的检索目标卡名 == C.name（即C检索自身同名卡）时，触发自指检索检测：

1. **循环价值加成**：自指检索形成"手卡→发动→检索同名卡→下一回合再发动"的自我维持链条。
   在 SEARCH 价值基础上额外 ×1.3（自维持溢价），反映"只要卡组中还有剩余 copy，此卡可持续使用"的特性。
2. **闭环检测**：在 TO 体系中（§5.3），自指检索产生的闭环价值单独计分：
   - 若 D 中有 N 张同名 C → 有效循环次数 = N - 1（首张发动后剩余可被检索的张数）
   - 闭环价值 = SEARCH_EXACT_NAME基准价值 × (N - 1) × 0.15（每次循环的累计折扣），上限 ×1.0
   - 例：投入3张 → 可循环2次，闭环价值 = 1.5 × 2 × 0.15 = 0.45
3. **同名卡密度修正**：若 C 在 D 中仅投入1张 → 自指检索无法触发（无剩余 copy 可检索），自指溢价 ×0（不适用）。投入2~3张时完全适用。
4. **提取规则**：在解析 SEARCH_EXACT_NAME 时，比较检索目标卡名 == C.name → 若相等则标记 atom.is_self_search = True

SEARCH 基准价值 = 同数量 DRAW_PURE × 1.5（确定性溢价）。

**SEARCH 子类型与 quality_multiplier 的语义协调规则（P20修复）**：
SEARCH 的 scope quality_multiplier（§3.3）设计为"越窄→乘数越低"（窄范围 = 更少目标，对 SS/REMOVAL 是合理的），但 SEARCH 的确定性乘数是"越精准→乘数越高"（精准检索优于模糊检索）。当 SEARCH 原子的 scope 同时经过 quality_multiplier 和 SEARCH 子类型乘数时，存在方向性矛盾。

修复规则：
1. 当 SEARCH 原子通过 scopes_groups 限定了目标范围时，quality_multiplier **不应用于** SEARCH 原子（SEARCH 的确定性子类型乘数已涵盖范围精准度的价值）
2. 替代方案：SEARCH 原子使用 `search_precision_multiplier` 替代 `quality_multiplier`：
   - search_precision_multiplier = 取 SEARCH 子类型乘数 / 基准(1.5)
   - 例：SEARCH_ARCHETYPE → 1.8/1.5 = 1.2；SEARCH_RACE → 1.3/1.5 = 0.867；SEARCH_ANY_MONSTER → 1.5/1.5 = 1.0
3. 此协调规则确保 SEARCH 的价值随精准度上升而非下降，消除矛盾

检索数量提取：同"抽卡次数"规则，匹配 "1张/N张/最多N张"。

**P41-7新增·"最多N"上下界天花板评分机制**：

框架对"最多N只/张"的默认取值使用 `floor(N/2)` 中位数估计（如"最多3只"→估计弹回1~2只）。但这会低估卡的"天花板价值"。修复引入上下界评分：

```
# === P41-7 上下界评分 ===
# 对"选对方场上最多N只怪兽回到持有者手卡"等可变数量去除：
# (1) 下界估计（保守）：floor(N/2) — 反映"大多数对局中的实际表现"
# (2) 上界估计（天花板）：N — 反映"最佳情况下的最大价值"
# (3) 中位评分 = 0.7 × 下界 + 0.3 × 上界 — 加权反映天花板潜力

# 示例："最多3只" BOUNCE
# 下界(cautious) = floor(3/2) = 1只 → 1 × 1.5 × 1.3(非取对象) = 1.95
# 上界(ceil) = 3只 → 3 × 1.5 × 1.3(非取对象) = 5.85
# 中位评分 = 0.7 × 1.95 + 0.3 × 5.85 = 1.365 + 1.755 = 3.12
# vs 旧版 floor(3/2)=1只 → 1.5×1.3=1.95 → 修复后提升60%

# 对"最多N"的取值策略（替代简单floor(N/2)）：
if "最多" in effect_text:
    N = extract_max_value(effect_text)
    cautious_estimate = max(1, floor(N / 2))
    ceil_estimate = N
    # 上下界加权
    atom_quantity_estimate = 0.7 × cautious_estimate + 0.3 × ceil_estimate
    # 记录上下界供ICP聚合使用
    atom.quantity_lower_bound = cautious_estimate
    atom.quantity_upper_bound = ceil_estimate
    atom.quantity_estimate = atom_quantity_estimate  # 用于默认ICP计算
```

**天花板评分的边际递减**：对于N≥4的"最多N"，上界权重从0.30递减（N越大，同时弹回全部N只的概率越低）：N=4→0.25, N=5→0.20, N≥6→0.15。

**与§3.4.1设计性负面效果模型的联动**：当同一效果中包含"最多N"的正收益原子和SELF_RETURN_TO_HAND负收益原子时，上下界评分分别对应正收益原子的不同取值——下界（cautious）对应存量价值，上界（ceil）对应天花板潜力，负收益原子取固定值不随N变化。

##### C. MILL（堆墓）

判定边界：从**卡组**或**手卡**将卡**送去墓地**，不含"破坏"语义。

**⚠️ 否定词前置检测（P31新增·RISK-1）**：在执行 MILL 正则匹配之前，必须先检查文本是否包含否定词（"不能"/"无法"/"不可"）。若含否定词 → 跳过 MILL 提取（此文本描述的是`封锁`堆墓行为，而非正向堆墓操作）。此检测防止"双方不能从卡组把卡送去墓地"等封锁句式被`(从卡组|从自己卡组).{0,20}(送去墓地|送入墓地|送墓)`误匹配为正向 MILL 原子，造成语义倒置（封锁→被误判为主动堆墓）。否定检测的执行优先级高于所有 MILL 子类型正则匹配。

提取：
```regex
(从卡组|从自己卡组).{0,20}(送去墓地|送入墓地|送墓)
```

不包含 "破坏"。

子类型：

| 子类型 | 源 | 价值（每张） | 说明 |
|--------|-----|------------|------|
| MILL_DECK_EXACT | 卡组，指定卡 | 1.5 | 精确堆墓（如"从卡组把1只「字段」送去墓地"）。若范围为"字段卡"而非"字段怪兽"→ 使用 ARCHETYPE_CARD(1.0) 替代 ARCHETYPE_MONSTER(0.9) |
| MILL_DECK_RANGE | 卡组，范围选择 | 1.2 | 范围堆墓（如"从卡组把1只龙族送去墓地"）。若范围为字段的"卡"（含魔陷，如"1张「影依」卡"）→ 使用 ARCHETYPE_CARD(1.0)，范围更广、可选性更高 |
| MILL_DECK_TOP | 卡组最上方 | 0.6 | 盲堆（如"从卡组上面把3张卡送去墓地"） |
| MILL_HAND | 手卡 | 0.3 | 从手卡堆墓（通常是 cost 或自肃） |
| MILL_OPPONENT_DECK | 对方卡组 | 1.8 | 削卡组战术 |

##### D. RECOVER（回收）

从**墓地**或**除外区**取回资源。

提取：
```regex
(从(自己)?墓地|从除外(状态)?).{0,20}(加入手卡|回到手卡|特殊召唤|回到卡组|返回卡组)
```

目的地价值乘数：

| 目标位置 | 乘数 | 理由 |
|---------|------|------|
| RECOVER_TO_HAND | 1.5 | 回手可直接使用 |
| RECOVER_TO_FIELD | 2.0 | 直接上场，价值最高 |
| RECOVER_TO_DECK | 0.8 | 回卡组需再检索/抽到 |
| RECOVER_TO_EXTRA | 1.0 | 回额外（部分卡组有收益） |
| RECOVER_BANISH_TO_GY | 1.2 | 从除外到墓地（中间态，需配合） |

**RECOVER 多张回收的边际递减模型（新增·P19修复）**：

当 RECOVER 回收多张卡（≥2张）时，适用边际递减模型，防止线性累乘导致价值虚高。回收多张卡的实际价值不是单张价值的简单 ×N，而是受边际效用递减约束。**不同目标位置的边际递减曲线不同**：回手/回场的卡可直接使用（边际效用递减较慢），回卡组的卡需再检索/抽到（边际效用递减更快）。

```
# 多张回收的聚合价值（基准函数）
def marginal_factor(N, target_location):
    if target_location in (RECOVER_TO_HAND, RECOVER_TO_FIELD):
        # 回手/回场：每张都可直接利用，边际递减较慢
        if N <= 3:
            return N
        elif N <= 6:
            return 3 + (N - 3) × 0.7
        else:
            return 3 + 3 × 0.7 + (N - 6) × 0.5
    elif target_location == RECOVER_TO_DECK:
        # 回卡组：需再检索/抽到，边际递减较快
        if N <= 2:
            return N
        elif N <= 5:
            return 2 + (N - 2) × 0.6
        else:
            return 2 + 3 × 0.6 + (N - 5) × 0.35
    elif target_location == RECOVER_TO_EXTRA:
        # 回额外：介于回卡组和回手之间
        if N <= 2:
            return N
        elif N <= 5:
            return 2 + (N - 2) × 0.65
        else:
            return 2 + 3 × 0.65 + (N - 5) × 0.40
    else:  # RECOVER_BANISH_TO_GY 等
        return N  # 中间态回收暂不应用递减

# 对于 RECOVER_TO_DECK × 5:
# aggregated = 0.8 × (2 + 3×0.6) = 0.8 × 3.8 = 3.04（而非 0.8×5=4.0）

# 对于 RECOVER_TO_HAND × 5:
# aggregated = 1.5 × (3 + 2×0.7) = 1.5 × 4.4 = 6.60（而非 1.5×5=7.5）
```

**各目标位置的边际递减因子**：

**RECOVER_TO_DECK（回卡组）**：

| N（回收张数） | marginal_factor | 聚合价值（0.8/张） |
|--------------|-----------------|-------------------|
| 1 | 1.00 | 0.80 |
| 2 | 2.00 | 1.60 |
| 3 | 2.60 | 2.08 |
| 4 | 3.20 | 2.56 |
| 5 | 3.80 | 3.04 |
| 6 | 4.15 | 3.32 |
| 7 | 4.50 | 3.60 |

**RECOVER_TO_HAND / RECOVER_TO_FIELD（回手/回场）**：

| N（回收张数） | marginal_factor | 聚合价值（1.5/张，回手） |
|--------------|-----------------|-------------------------|
| 1 | 1.00 | 1.50 |
| 2 | 2.00 | 3.00 |
| 3 | 3.00 | 4.50 |
| 4 | 3.70 | 5.55 |
| 5 | 4.40 | 6.60 |
| 6 | 5.10 | 7.65 |

此模型与 SEARCH 的 `×min(N,2)` 多张检索限制保持一致的设计哲学（多张操作的额外价值打折），但对回手/回场给予更宽松的递减（因为回手的卡可直接使用，每张都有独立价值）。

##### E. SPECIAL_SUMMON（特殊召唤）

判定：文本含"特殊召唤"。

来源位置（source_locations，支持复合来源）决定价值：

| 来源 | 价值（每只） | 说明 |
|------|------------|------|
| SS_FROM_DECK | 2.5 | 从卡组直接拉怪，压缩卡组+赚场面 |
| SS_FROM_GY | 2.0 | 从墓地苏生 |
| SS_FROM_BANISH | 1.8 | 从除外区回收上场 |
| SS_FROM_HAND | 1.0 | 从手卡特召（消耗手卡资源） |
| SS_FROM_EXTRA_DECK | 2.2 | 从额外卡组拉（绕过正规召唤） |
| SS_SELF_FROM_HAND | 0.8 | 自身从手卡特召（不占通召） |
| SS_SELF_FROM_GY | 1.5 | 自身从墓地特召 |
| SS_SELF_FROM_HAND_GY | 1.5 | 自身从手卡或墓地特召（取最优区域，即 GY 价值 1.5） |
| SS_SELF_FROM_BANISH | 1.8 | 自身从除外区特召。**P25新增·GAP-4修复**：除外区是比墓地更"远"的资源区——卡被除外后通常更难回收，从除外区自行返回场上的能力价值更高。base_value = 1.8（介于 SS_SELF_FROM_GY 1.5 和 SS_FROM_BANISH 通用回收 1.8 之间，但自身回收比他人回收更具自足性，取等同值）。若此特召同时从手卡·墓地除外触发（如"这张卡从手卡·墓地除外的场合才能发动。这张卡守备表示特殊召唤"），则额外判定为 ON_BANISHED_FROM_HAND_GY 触发条件，且 ISD 可使用多步路径（见 §4.1.1 ISD 多步出场路径） |
| SS_SELF_FROM_PENDULUM_ZONE | 1.1 | 自身从灵摆区特召到怪兽区。价值介于 SS_SELF_FROM_HAND(0.8) 和 SS_SELF_FROM_GY(1.5) 之间：前提是此卡已被放置到灵摆区（消耗一次灵摆放置机会），但召唤出的怪兽本身不消耗通召权 |
| SS_TOKEN | 1.3（SELF）/ 0.9（BOTH）/ -0.4（OPPONENT） | 生成衍生物。**P54新增·FIX-3·target_owner字段**：SS_TOKEN原子新增target_owner维度区分token被放置到谁的场上：(a) **target_owner=SELF**→token放置到己方场上，value=1.3（正收益，为己方提供链接/同调/超量素材或祭品）；(b) **target_owner=OPPONENT**→token放置到对方场上，value=-0.5×opponent_util_factor（负收益，为对方提供免费素材）。opponent_util_factor基于对手卡组类型：对手为链接卡组→×2.0（token=免费Link-1，极其危险）；对手为同调/超量卡组→×1.0；对手为融合/仪式卡组→×0.5（利用token能力弱）。默认opponent_util_factor=0.8。value示例：opponent_util_factor=0.8→SS_TOKEN(OPPONENT)=-0.4；(c) **target_owner=BOTH**→token同时在双方场上生成（如吉尔苏效果②）。此时复合value = SS_TOKEN(SELF) + SS_TOKEN(OPPONENT) = 1.3 + (-0.4) = 0.9（净收益≈0.9，反映给对方token的负面抵消了部分价值）。在SYN维度中，给己方token的value纳入正TI（产生token可触发D中的ON_SPECIAL_SUMMON），给对方的token在MAT维度中产生负面OBB修正（为对手提供了额外的链接素材路径）。提取规则：从effect_text中检测token的放置位置——含"在双方场上"→target_owner=BOTH；含"在对方场上"→target_owner=OPPONENT；默认→target_owner=SELF。在scope解析中，SS_TOKEN原子的source_locations从"从手卡/卡组/墓地/除外区"特召到"场上(token zone)"→source_location_discount=1.0（token不以手卡/墓地等常规区域为源）。 |

**特殊召唤时的初始表示形式（battle_position·新增）**：
若效果文本指定了特殊召唤的表示形式（如"守备表示特殊召唤"、"里侧守备表示特殊召唤"），在对应的 SPECIAL_SUMMON 原子中设置 `battle_position` 字段：
- "守备表示特殊召唤" → battle_position = FACEUP_DEFENSE
- "里侧守备表示特殊召唤" → battle_position = FACEDOWN_DEFENSE
- "攻击表示特殊召唤" → battle_position = FACEUP_ATTACK（默认）
- 无指定 → battle_position = None（默认攻击表示）

battle_position 对 ICP 的影响：
- FACEUP_DEFENSE → value ×0.95（守备表示不能直接攻击，战略灵活性略降）
- FACEDOWN_DEFENSE → value ×0.90（里侧表示信息隐藏有战术价值，但不能立即使用效果）
- 在 TI 匹配和 trait_synergy 中，battle_position 可作为匹配条件（如"以守备表示特殊召唤时触发"的效果）

提取正则：`守备表示特殊召唤` / `里侧守备表示特殊召唤` / `攻击表示特殊召唤`

**"无视召唤条件"修饰器**：
若效果文本含"无视召唤条件"（如"从卡组把1只「XX」无视召唤条件特殊召唤"），该 SPECIAL_SUMMON 原子的 value 额外 × 1.5（绕过常规出场手续的价值加成）。
该修饰器对应的 rider 枚举值为 `RIDER_IGNORE_SUMMON_COND`，在 ICP 聚合时作为额外乘数应用，而非负向扣分。
常见场合：从卡组/墓地直接拖出需要仪式召唤、融合召唤、同调召唤等正规手续的怪兽。
提取正则：`无视召唤条件`。

**P41-8新增·RIDER_IGNORE_SUMMON_COND 冗余检测**：

部分场景中，"无视召唤条件"修饰器的 ×1.5 加成可能是虚高的——当目标怪兽本就可以正常特召（无召唤条件限制）时，"无视召唤条件"是冗余的。如灵魂鸟神-彦孔雀的效果①"从手卡把1只4星以下的灵魂怪兽无视召唤条件特殊召唤"——若目标灵魂怪兽本身没有"不能特殊召唤"限制，则×1.5加成无实质意义。

```
# === P41-8 RIDER_IGNORE_SUMMON_COND 冗余检测 ===
def adjust_ignore_summon_cond_bonus(atom, D):
    """检测RIDER_IGNORE_SUMMON_COND的实际必要性。
    若scope内的所有目标怪兽均无召唤条件限制，则将加成降级。"""
    if atom.rider != RIDER_IGNORE_SUMMON_COND:
        return atom.value
    
    target_cards = resolve_scope_to_cards(atom.scopes_groups, D)
    if not target_cards:
        return atom.value
    
    num_with_restriction = 0
    for target in target_cards:
        has_restriction = (
            target.monster_type in ["RITUAL", "FUSION", "SYNCHRO", "XYZ", "LINK"]
            or getattr(target, 'cannot_be_special_summoned', False)  # P42更新：使用Card对象标记位替代字符串匹配
            or getattr(target, 'cannot_be_normal_summoned', False)
            or "才能从额外卡组特殊召唤" in target.effect_text
            or "必须用.{0,10}才能特殊召唤" in target.effect_text
        )
        if has_restriction:
            num_with_restriction += 1
    
    ratio_restricted = num_with_restriction / len(target_cards)
    
    # 根据受限比例调整加成
    if ratio_restricted >= 0.8:
        return atom.value  # 保留×1.5
    elif ratio_restricted >= 0.5:
        atom.value *= (1.35 / 1.5)  # 等效×1.35
    elif ratio_restricted >= 0.2:
        atom.value *= (1.15 / 1.5)  # 等效×1.15
    else:
        atom.value *= (1.05 / 1.5)  # 等效×1.05
    return atom.value
```

**示例（灵魂鸟神-彦孔雀效果①后段）**：scope="4星以下的灵魂怪兽"（ABILITY:SPIRIT）。D中下级灵魂怪兽（巫鹤/忍鸦/传鸠）均有"不能特殊召唤"限制→100%受限→保留×1.5。若scope为泛用"4星以下怪兽"且D中无限制怪兽占多数→加成降级。

**复合来源处理**：若效果从多个位置均可特召（如"从手卡·墓地"），使用概率加权和计算来源价值（而非简单取 max，见 §3.1 复合来源取值规则）。SS_SELF_FROM_HAND_GY 的 value = 0.4×SS_SELF_FROM_HAND + 0.6×SS_SELF_FROM_GY = 0.4×0.8 + 0.6×1.5 = 1.22（以卡在墓地概率 0.6 加权，体现互补性）。注：旧版使用 max 取值 1.5 高估了复合来源的便利性，新版使用概率加权更准确。在无 D 数据时，默认复合来源中各位置等权取平均值。

区分"自身特召"和"他者特召"的方法：
- 效果文本中出现 "这张卡可以...特殊召唤" → SS_SELF
- 效果文本中出现 "特殊召唤1只「非自身」..." → SS_OTHER
- 若"特殊召唤"的主语是自身卡名 → SS_OTHER（召唤别的卡）
- 若主语是"这张卡" + 特殊召唤 = 指向自身 → SS_SELF

数量提取：匹配 "(\d+)只" 或 "最多(\d+)只"。

##### E2. 正规召唤（FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON）

判定边界：效果文本中含"融合召唤"/"同调召唤"/"超量召唤"/"链接召唤"，且该召唤是**正规召唤手续**（与"无视召唤条件从额外卡组特殊召唤"根本不同）。

区别于普通 SPECIAL_SUMMON：
- 普通 SS_FROM_EXTRA_DECK 价值 2.2 的前提假设是"绕过正规召唤手续"
- 正规融合/同调/超量/链接召唤**不绕过任何手续**——召唤的怪兽正规出场，素材从指定来源消耗
- 素材消耗是资源转化而非纯消耗——素材送去墓地/除外后仍可触发墓地/除外效果

| 子类型 | 基准价值 | 说明 |
|--------|---------|------|
| FUSION_SUMMON | 1.8 | 融合召唤：效果文本含"融合召唤"且不含"无视召唤条件"。自身作为"融合魔法"使用，从手卡·场上（或其他指定来源）消耗素材，把1只融合怪兽正规出场。价值低于普通 SS_FROM_EXTRA_DECK(2.2)，因为（1）不绕过正规手续；（2）素材从手卡·场上消耗是实实在在的资源转化 |
| SYNCHRO_SUMMON | 1.8 | 同调召唤：类似融合，素材消耗 + 需要调整怪兽配合 |
| XYZ_SUMMON | 2.0 | 超量召唤：素材不送墓而是叠在下方（可作为弹药再利用），价值略高 |
| LINK_SUMMON | 1.8 | 链接召唤：素材直接送墓，价值同融合/同调 |

**素材消耗建模**（COST_FUSION_MATERIAL / COST_SYNCHRO_MATERIAL 等）：
- 详见 §3.2.2 费用原子新增条目
- 每消耗1只场上怪兽作为融合/同调/链接素材 → -1.5（介于解放 -2.0 和送墓 -1.0 之间）
- 每消耗1只手上怪兽作为融合素材 → -2.0（类似丢弃，但融合作战是资源转化非纯亏）
- 超量素材消耗 → -1.0（素材叠在下方可再利用，代价更小）
- 若素材从卡组取（如"从卡组把融合素材怪兽送去墓地"）→ 素材消耗扣分减半（素材来源成本更低）
- 素材消耗的数量从效果文本提取（如"自己的手卡·场上的怪兽作为融合素材"→ 默认2只，若文本含"1只"则对应修正）

**source_location_multiplier**：
- 正规召唤统一使用 `EXTRA_DECK_FORMAL = 1.2`（SS 专用表中 EXTRA_DECK 1.6 × 0.75，去除绕过手续的溢价）

**提取优先级**：
- 若效果文本含"融合召唤"且不含"无视召唤条件" → FUSION_SUMMON，source_locations = {EXTRA_DECK}（使用 EXTRA_DECK_FORMAL 乘数），同时从文本中提取素材来源范围
- 若含"同调召唤"且不含"无视召唤条件" → SYNCHRO_SUMMON，同理
- 若含"超量召唤"且不含"无视召唤条件" → XYZ_SUMMON，同理
- 若含"链接召唤"且不含"无视召唤条件" → LINK_SUMMON，同理
- 若含"无视召唤条件"且含以上关键词 → 视为普通 SS_FROM_EXTRA_DECK + RIDER_IGNORE_SUMMON_COND
- 判定优先于普通 SPECIAL_SUMMON：先检查是否满足正规召唤条件，再回退到 SS_FROM_* 分类

**FUSION_SUMMON 的 ICP 计分示例（至爱英雄 火焰翼侠 效果②）**：
```
FUSION_SUMMON基准价值 = 1.8
source_location_multiplier = EXTRA_DECK_FORMAL = 1.2
质量乘数 = MONSTER_CARD_TYPE("融合怪兽") = 0.75
素材消耗（默认2只场上怪兽） = (-1.5) × 2 = -3.0
speed_multiplier = spell_speed=2 → 1.3
timing_window = ON_BATTLE_DESTROYED → 0.35 × 1.5(主动触发) = 0.525
timing_word = WHEN(破坏时) → 0.85
frequency = HARD_OPT_PER_EFFECT → 1.0

atom价值 = 1.8 × 1.2 × 0.75 × 1.3 × 0.525 × 0.85 × 1.0 = 约 0.74
加上素材消耗 -3.0 → 净贡献 = 0.74 - 3.0 = -2.26

对比旧版（SS_FROM_EXTRA_DECK=2.2, EXTRA_DECK=1.6, 无素材cost）：
= 2.2 × 1.6 × 0.75 × 1.3 × 0.525 × 0.85 × 1.0 = 约 1.08（高估了约 4.3 倍，且忽略了素材消耗）
```

---

##### E3. PLACE_CARD_TO_FIELD（将卡放置到场上·P23新增·G1）

判定边界：将一张魔法/陷阱卡从手卡/卡组/墓地**直接放置**到魔法与陷阱区域（表侧表示或里侧盖放）。
- 区别于 SEARCH（将卡加入手卡——加入手卡不等同上场）
- 区别于 SPECIAL_SUMMON（将怪兽特殊召唤到怪兽区——怪兽上场）
- 区别于"发动"（ACTIVATE）——"放置"不进入连锁，不视为"发动"，不会被 ON_OTHER_CARD_ACTIVATE 响应
- "表侧表示放置"（face-up place）：卡正面朝上放置在魔陷区，其永续效果立即适用，不进入连锁
- "盖放"（set）：卡里侧放置在魔陷区，效果不适用，直到被翻开/发动

**子类型及基准价值**：

| 子类型 | 价值（每张） | 说明 |
|--------|------------|------|
| PLACE_FROM_DECK | 2.2 | 从卡组直接放置到场上（压缩卡组+直接上场，价值高于 SEARCH_FROM_DECK 的 1.5×1.3≈1.95） |
| PLACE_FROM_GY | 2.0 | 从墓地放置到场上（回收+直接上场，类似 RECOVER_TO_FIELD） |
| PLACE_FROM_HAND | 1.5 | 从手卡放置到场上（消耗手卡资源但直接上场） |
| PLACE_FROM_DECK_GY | 2.0 | 从卡组或墓地放置（复合来源，取概率加权和） |
| PLACE_FROM_HAND_DECK_GY | 1.9 | 从手卡·卡组·墓地三来源放置（取加权和，P(HAND)=0.25/P(DECK)=0.40/P(GY)=0.35，默认 ≈ 2.0×0.4 + 1.5×0.25 + 2.0×0.35 = 1.725） |

**placement_face_down_multiplier（P32新增·G3修复）**：
- PLACE 的最终 base_value 还需乘以放置方向折扣：
  - **"表侧表示放置"（face-up place）→ ×1.0**：永续效果立即适用，可当回合利用，无延迟
  - **"盖放"（set face-down）→ ×0.80**：卡里侧，当回合通常不能发动（除非有「当回合也能发动」类效果突破），需等待至下回合或通过特定效果翻转才可利用。此折扣反映延迟使用的机会成本（约20%折扣）
  - **"放置"（未指定表侧还是里侧）→ 从前后文推断若含"盖放"关键词→×0.80；若含"表侧表示"→×1.0；若无明确关键词→默认×0.90（保守折中）**
- 此折扣在 source_location_multiplier 之后、quality_multiplier 之前应用
- 示例：「星辰龙 天蝎龙」效果②「从卡组把1张「星辰」魔法·陷阱卡在自己场上盖放」→ base_value=2.2 × 0.80 = 1.76（反映盖放的延迟使用成本）

**source_location_multiplier**：
- 使用通用乘数表（同 SEARCH）：DECK=1.6, GY=1.5, HAND=0.8
- 复合来源使用概率加权和

**quality_multiplier**：
- PLACE 的目标是施放者自身的魔陷区（非去除），默认 quality=1.0（无范围不确定性——\"放置1张「XX」\"是确定目标）
- 若 PLACE 具有 scopes 约束（如 "从卡组把1张「字段」永续魔法表侧表示放置"）→ 使用对应 scope 的 quality_multiplier

**与 SEARCH 的语义差异（关键区分）**：
- SEARCH：卡加入手卡 → 需额外消耗通召/发动机会才能上场 → value_base ≈ 1.5
- PLACE：卡直接放置到场上 → 跳过"上手→再上场"的中间步骤 → value_base ≈ SEARCH × 1.3
- "直接上场"的便利性溢价反映在更高的 base_value 中
- SEARCH 的 search_precision_multiplier 不适用于 PLACE（PLACE 使用普通的 quality_multiplier 体系）

**提取正则（简体中文）**：
```regex
(从|在).{0,30}(表侧表示放置|里侧表示盖放|盖放|放置)
(自己的魔法与陷阱区域|自己的魔陷区|魔法与陷阱区域|场上)
```

**"表侧表示放置" vs "发动"的语义区分**：
- 文本含"表侧表示放置" → PLACE（不进入连锁，不视为发动）
- 文本含"发动"（activate）→ 不是 PLACE，而是通常的魔法/陷阱卡发动
- 放置后的卡"已经"在场上（永续效果立即适用），但"发动"是连锁上的一次操作

**示例（白色少女 效果①）**：
- "从自己的手卡·卡组·墓地把1张「真正之光」在自己的魔法与陷阱区域表侧表示放置"
- atom_type = PLACE_FROM_HAND_DECK_GY
- source_locations = {HAND, DECK, GY}
- base_value = 1.9（三来源加权）
- quality_multiplier = EXACT_NAME → (SEARCH语境) 0.90 / (SS语境) 0.85 → PLACE 采用 0.90（PLACE 的语义比 SS 更接近 SEARCH）
- source_location_multiplier = 0.25×0.8 + 0.40×1.6 + 0.35×1.5 = 0.20 + 0.64 + 0.525 = 1.365
- 贡献 ≈ 1.9 × 0.90 × 1.365 × 1.0(spell_speed=1) × 1.0(timing_window=1.0) × 1.0(frequency) = 2.335

---

##### E4. RITUAL_SUMMON（仪式召唤·P45新增·GAP-2/DIV-1修复）

判定边界：效果文本含"仪式召唤"。仪式召唤是一次**正规召唤手续**——怪兽被视为"正规出场"，之后可从墓地/除外区再次特殊召唤。此机制价值显著高于普通 SS_FROM_HAND（非正规出场）。

**基准价值（base_value）**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| SS_RITUAL_FROM_HAND | 1.8 | 从手卡仪式召唤。介于 SS_FROM_HAND(1.0) 和 SS_FROM_DECK(2.5) 之间——正规出场赋予可循环性（离场后可苏生），但不消耗卡组资源。仪式怪兽Lv8的出场通常需消耗场上2只Lv4下级（等价于-2 card advantage），仪式魔法本身提供+1场面（仪式怪兽出场），净CA≈-1 |
| SS_RITUAL_FROM_HAND_NO_SPELL | 2.0 | 从手卡仪式召唤且无需发动仪式魔法卡（如自身效果直接仪式召唤）。如巳剑之勾玉bullet2——自己充当仪式魔法，跳过"需要特定仪式魔法在场/在手"的限制。额外溢价+0.2（绕过仪式魔法的卡位成本和检索约束） |
| SS_RITUAL_FROM_DECK | 2.2 | 从卡组仪式召唤（如"仪式之准备"类效果）。价值接近 SS_FROM_DECK(2.5)——从卡组直接拉怪+正规出场 |

**source_location_multiplier**：
- SS_RITUAL_FROM_HAND → HAND=0.8
- SS_RITUAL_FROM_HAND_NO_SPELL → HAND × 1.10 = 0.88（绕过仪式魔法限制的额外便利性）
- SS_RITUAL_FROM_DECK → DECK=1.6

**仪式素材来源限制修正（P45新增·DIV-4修复）**：
当仪式召唤的素材来源被限定为"仅场上"（而非标准"手卡·场上"）时，ISD额外×0.85（需场上先有怪 vs 手卡+场上双来源的标准仪式路径）。此修正在 ISD 计算中应用（见§4.1.1 ritual_source_restriction），而非在ICP的base_value中——素材来源限制影响的是"出场难度"而非"出场后的价值"。

**质量乘数（quality_multiplier）**：
使用 scope 体系——若仪式召唤限定特定字段/卡片类型（如"「巳剑」仪式怪兽"），则 scope=[ARCHETYPE="巳剑", MONSTER_CARD_TYPE="仪式"]。quality = ARCHETYPE(0.65) × MONSTER_CARD_TYPE(0.75) × AND_compact_penalty(0.95) = 0.463。

**提取优先级**：
- 先检测文本是否含"仪式召唤"且不含"无视召唤条件" → RITUAL_SUMMON
- 若含"仪式召唤"+"从手卡"且该卡自身是速攻魔法/通常魔法（自身充当仪式魔法）→ SS_RITUAL_FROM_HAND_NO_SPELL
- 若含"仪式召唤"+"从卡组" → SS_RITUAL_FROM_DECK
- 判定优先于普通 SPECIAL_SUMMON：先检查是否满足仪式召唤条件，再回退到 SS_FROM_* 分类

**与 SPECIAL_SUMMON 的消歧**：
| 维度 | RITUAL_SUMMON（新增） | SPECIAL_SUMMON sub_type=SS_FROM_HAND（旧） |
|------|---------------------|------------------------------------------|
| base_value | 1.8~2.0 | 1.0 |
| 正规出场 | ✓（可循环苏生） | ✗ |
| 可循环性建模 | 离场后ISD提升（可被苏生） | 无 |
| 估值偏差 | 基准值 | 低估约80% |

---

##### F. 去除（REMOVAL）

判定：将对方场上的卡从场上移除。

子类型及基准价值：

| 子类型 | 价值（每张） | 说明 |
|--------|------------|------|
| DESTROY | 2.0 | 破坏（触发遗言，可被代破） |
| **RULE_DESTROY** | **2.5** | **（P50新增·ARCH-1）规则破坏**：由游戏规则而非效果触发的破坏（如"没有场地魔法→这张卡破坏"）。不进入连锁，不可被代破（DESTROY_SUBSTITUTE），不可被"不会被效果破坏"免疫。base_value=2.5高于普通DESTROY(2.0)因为规则破坏更难防御，但不适用于"被XX破坏时"的遗言触发——产生此破坏的不是任何"效果"或"战斗"。提取条件：文本含PASSIVE_CONDITIONAL_SELF_DESTROY触发条件且is_rule_destroy=True。若C是自身→target_owner=OWN（己方损失），价值应用§3.4.1的设计性负面扣分模型 |
| BANISH | 2.5 | 表侧除外（绕过破坏抗性，不触发破弃遗言，可被除外回收触及） |
| BANISH_FACEDOWN | 3.2 | 里侧表示除外（无法被绝大多数回收卡触及，实质永久移除） |
| BOUNCE | 1.5 | 弹回手卡（不消灭，对方可再出） |
| SELF_RETURN_TO_HAND | -2.5 | **（P41-4新增）**自身因效果回到持有者手卡——非cost/惩罚，而是效果结算导致的自身位置变更。此原子类型建模的语义是：效果中包含"这张卡回到持有者手卡"的负收益组件，与同一效果中的正面产出（如SS_TOKEN）构成净收益计算。base_value=-2.5 的推理：(1) 失去场面存在——场上ATK/DEF战力消失；(2) 对手获得信息——卡回到手卡后对方可见；(3) 再出场成本——需要重新支付召唤条件/费用。此值介于SELF_BOUNCE(-2.0，作为cost)和SELF_BANISH(-3.5)之间——回手比直接被除外温和（可重新出场，且对手无法除外的保护），但比作为cost的暂时回手严重（cost回手有直接回报，而效果回手是"被动损失"）。提取正则：`(?:这张卡|此卡)(?:回到持有者手卡|返回手卡|回到手卡)` 且 不含cost关键词（"发动"+"才能"的cost句式）。与SELF_BOUNCE（P节·自我空场惩罚）的区别：SELF_BOUNCE是支付代价（"把自己场上1张卡回到手卡才能发动"）→ 计入cost扣除；SELF_RETURN_TO_HAND是效果本身导致的自身回手（"这张卡回到持有者手卡，那之后..."）→ 作为负收益原子计入ICP净收益模型。在§3.4.1设计性负面效果净收益建模中，SELF_RETURN_TO_HAND与SS_TOKEN等正收益原子形成"付出→回报"的资源转换链条。在TI匹配中，自身回手触发ON_RETURNED_TO_HAND事件供D中其他卡响应（如"灵魂的圆环"等监听回手事件的卡）。OCG规则确认：卡面文本含"发动"的灵魂怪兽回手效果是**进入连锁的诱发效果**（非规则处理），应正常触发ON_RETURNED_TO_HAND |
| SPIN | 1.8 | 弹回卡组（比回手更狠，需再检索） |
| SPIN_TO_BOTTOM | 1.9 | 弹回卡组最下方（比随机弹回可控性略高） |
| SEND_TO_GY | 2.0 | 送墓（非破坏，不触发"被破坏时"遗言） |
| TRIBUTE | 2.5 | 解放（不受效果影响也挡不住） |
| TAKE_CONTROL_FROM_OPPONENT | 2.5 | 从对方夺取怪兽控制权（去除+自己得一只） |
| GIVE_CONTROL_TO_OPPONENT | -0.5 | 将自己场上怪兽控制权转移给对方（战术性负面/交换效果，可配合回收卡转正） |
| EQUIP_OPPONENT | 1.5 | 当装备卡吸收（软去除） |
| EQUIP_FROM_FIELD_TO_SELF | 1.0 | **（P29新增·缺口2修复）**将场上已存在的特定装备魔法卡装备到自身。非"从手卡/卡组/墓地获取新装备"，而是将已经存在于场上的装备卡转移到自身作为装备卡。本质上是从场上获取一张已发动的装备卡的控制/附着权。战术价值：(1) 将自身指定装备卡从其他怪兽处夺来（集中资源）；(2) 若该装备卡对大多数怪兽是负面的（如"打火石"令装备怪兽不能攻击+ATK-300），则此操作的净价值取决于自身是否能免疫/转化该负面效果 → 参见 §3.2.1 H 中 UNAFFECTED_BY_SPECIFIC_CARD 的联动加分。提取正则：`可以给这张卡装备`（简化模式，指代将已存在于场上的装备卡重新装备到自身）。若文本含"从手卡/卡组/墓地"+"装备"→ 不是此类型（那是 SPECIAL_SUMMON 或 SEARCH 的变体）。区别于 PLACE_CARD_TO_FIELD（将卡从手卡/卡组/墓地首次放置到魔陷区）和 EQUIP_OPPONENT（将对方怪兽作为装备卡软去除） |
| EQUIP_TRANSFER | 1.5 | **（P29新增·缺口2修复）**将本卡已装备的装备卡重新装备/转移到场上另一只怪兽。这是一个**战术性操作**——可主动将装备卡在怪兽间移动。根据目标怪兽的归属不同，价值分化：**给己方怪兽**→ 传递装备增益（如战斗破坏免疫），价值 ≈ 1.2（传递正收益需双方均有利用能力）；**给对方怪兽**→ 施加负面装备（如打火石的不能攻击+ATK-300），等价于 ATTACK_LOCK_TARGET(1.2)+ATK削弱(0.3) = 1.5。框架通过 target_owner 字段区分：target_owner=OWN（给己方）→ value=1.2；target_owner=OPPONENT（给对方）→ value=1.5。默认 target_owner 从文本推断——若文本仅写"给场上存在的1只表侧表示怪兽"（无归属限定）→ target_owner=ANY_MONSTER，value=max(1.2, 1.5)=1.5（取最优方向）。提取正则：`可以把这张卡装备的(\d+)张「([^」]+)」给场上存在的(\d+)只表侧表示怪兽装备`。此操作同时有双重效果：(1) 解除本卡的装备状态（保护可能随之消失，见 §6.3 VUL 条件性保护建模）；(2) 为另一只怪兽施加装备卡的全部效果（正面或负面）。在 TO 匹配（§5.3）中，EQUIP_TRANSFER 触发 ON_EQUIPPED 事件（框架新增的事件类型） |
| SET_IN_SLOT | 1.2 | 里侧表示放置（不是真正去除） |

**P44新增·GAP-3A修复 — opponent_self_select_discount（对方自选减值模型）**：

当去除效果的执行方是对方（如"对方必须从自身的手卡·额外卡组·场上·墓地把合计8张卡除外"），即去除目标由对方选择而非发动方选择时，实际战术价值显著低于"由发动方选择"的等价去除。对方会优先选择对自己最不重要的卡（多余的场地、已用完的永续魔陷、手卡中的废件等），实际造成的战术损害远低于最优选择。

```
# === P44-GAP-3A opponent_self_select_discount ===
# 对"对方选择/对方自身/对方必须从自身"等对方自选语义建模

opponent_self_select_patterns = [
    r'对方(必须)?从(自身|自己)的',   # "对方必须从自身的手卡·额外卡组·场上·墓地"
    r'对方(必须)?选',               # "对方选X张卡除外"
    r'由对方(选择|挑选)',            # "由对方选择X张卡除外"
    r'对方(把|将).{0,10}自身选',     # 变体
]

# 折扣值：根据去除数量、涉及区域数和是否强制分档
# 基础折扣：对方自选 ≈ 由发动方选择的 55%~70% 价值
# - 区域越浅（场上>手卡>额外>墓地），对方越容易弃置不重要的卡 → 折扣更重
# - 涉及区域数越多，对方可选择"最不痛"区域的空间越大 → 折扣更重

def compute_self_select_discount(N_cards, zones, is_mandatory):
    # N_cards: 需去除的卡数量
    # zones: 涉及的区域集合 {HAND, EXTRA_DECK, FIELD, GY}
    # is_mandatory: 是否强制（"必须"=True, "可以"/"才能发动"=False；补设计2026-08-15）
    
    base_discount = 0.65  # 基础：对方自选 ≈ 65% 价值
    
    # 区域数修正：区域越多，对方选择空间越大
    zone_penalty = min(0.15, (len(zones) - 1) * 0.05)
    # 1区域→0, 2区域→-0.05, 3区域→-0.10, 4区域→-0.15
    base_discount -= zone_penalty
    
    # 强制修正："必须"使折扣更轻（对方无法完全规避），"可以"使折扣更重
    if is_mandatory:
        base_discount += 0.05  # 强制→对方必须选够数量，无法完全避免
    else:
        base_discount -= 0.05  # 可选→对方可少选或不选
    
    base_discount = max(0.40, min(0.75, base_discount))
    return base_discount

# 示例（八云断巳剑）：N=8, zones={HAND,EXTRA_DECK,FIELD,GY}=4, is_mandatory=True
# base_discount = 0.65 - 0.15 + 0.05 = 0.55
# opponent_self_select_discount = 0.55
```

**opponent_self_select_discount 的应用时机**：在计算去除原子的ICP贡献时，先计算标准价值（base_value × N × quality × timing × freq × 非取对象加成等全部标准乘数），再额外乘以 opponent_self_select_discount。此折扣在标准质量乘数体系（§3.3）的**外部**——它反映的是"选择权在对方"导致的决策层价值折损，而非目标池收窄。

**与取对象/非取对象的交互**：对方自选的BANISH通常是不取对象的（对方在效果处理时选择），但由于选择权在对方，非取对象的常规优势（×1.3）被大幅削弱——对方本来就不需要保护特定卡。建议对对方自选效果：若判定为非取对象→非取对象加成从×1.3降为×1.05（仅微量加成，反映"对方无法通过改变目标卡的位置规避"这一微弱优势）。

**与大规模去除边际递减的交互**（见下条）：opponent_self_select_discount与removal_diminishing_factor是乘法关系——先计算边际递减后的有效价值，再乘以对方自选折扣。复合总折扣 = removal_diminishing_factor × opponent_self_select_discount。

| 来源 | N | 区域数 | 强制 | self_select_discount |
|------|---|--------|------|---------------------|
| 八云断巳剑 | 8 | 4 | ✓ | 0.55 |
| 对手选择单张 | 1 | 3 | ✓ | 0.65（保守） |
| 对手选择2张 | 2 | 2 | ✗ | 0.55 |

**P44新增·GAP-3B/DIV-3修复 — removal_diminishing_factor（大规模去除边际递减模型）**：

当去除数量N≥4时，线性加和（N × base_value）严重高估实际价值。前几张（1-3张）去除关键卡价值最高，后续卡（4-8张及更多）去除的是废件/已使用资源，边际价值递减。

```
# === P44-GAP-3B removal_diminishing_factor ===
# 适用于所有REMOVAL子类型（DESTROY/BANISH/BOUNCE/SPIN/SEND_TO_GY等）
# 当单次效果去除N张卡时，总价值不是N×base_value，而是：
# effective_value = Σ_{i=1}^{N} base_value × diminishing_factor(i)

def diminishing_factor(i, removal_type='BANISH'):
    """
    第i张卡的边际价值保留率。
    前3张（i≤3）：全价——去除对方核心卡的边际价值最高
    第4-6张：逐渐递减——对方场上剩余的重要性下降
    第7+张：大幅递减——对方只剩废件
    """
    if i <= 3:
        return 1.0  # 全价
    elif i <= 6:
        return max(0.3, 1.0 - 0.15 * (i - 3))
        # i=4: 0.85, i=5: 0.70, i=6: 0.55
    else:
        return max(0.15, 1.0 - 0.15 * 3 - 0.20 * (i - 6))
        # i=7: 0.35, i=8: 0.15（接近废件价值）

# 简化等效乘数（可直接应用而非逐张累加）：
# N=1: 1.0, N=2: 1.0, N=3: 1.0, N=4: 0.962, N=5: 0.91, N=6: 0.85, 
# N=7: 0.78, N=8: 0.70, N=10: 0.60

# 对八云断巳剑（N=8, BANISH）：
# effective_N = 1.0+1.0+1.0+0.85+0.70+0.55+0.35+0.15 = 5.60（等效果8张）
# removal_diminishing_factor = 5.60 / 8 = 0.70
# 即 8×base_value × 0.70 而非 8×base_value
```

**边际递减的去除类型差异化**：不同去除类型的递减曲线略有不同：
- BANISH/DESTROY（不可逆去除）：递减曲线如上——目标卡确实被移除
- BOUNCE（弹回手卡）：递减更慢——对方可重新使用弹回的卡，前张和后张的价值差更小。diminishing_factor(i) 从i=5开始递减（而非i=4），下降斜率减半
- SEND_TO_GY（送墓）：同BANISH（送墓同样不可逆，但墓地可回收→曲线与BANISH近似）

**与opponent_self_select_discount的复合**：
```
# 八云断巳剑的BANISH价值计算：
# 标准：8 × 2.5 = 20.0（线性高估）
# 修正后：8 × 2.5 × removal_diminishing_factor(0.70) × opponent_self_select_discount(0.55)
#        = 20.0 × 0.70 × 0.55 = 7.70
# 再乘以其他标准乘数（quality, timing, freq等）得到最终ICP贡献
```

**与§3.4.1设计性负面效果净收益模型的联动**：当同一效果中大规模去除是"正收益"组件时，设计性负面效果（如八云断巳剑的极端费用）是"付出"组件。两者的净收益比值（EFF维度）因removal_diminishing_factor的修正而更准确地反映"极端高成本-高产出卡"的实际性价比——修正后BANISH价值从20.0降至7.70，EFF比值从20.0/6.0=3.33降至7.70/10.4=0.74，从"高性价比终端"变为"资源严重亏损的赌博性卡"，符合OCG实际对局体验

**DESTROY 的 owner 维度（P20修复）**：
DESTROY 原子新增 `target_owner: Enum` 字段，区分破坏对象的所有者：
- `OPPONENT`：仅破坏对方卡 → 价值 ×1.0（纯正收益，默认）
- `OWN`：仅破坏自己卡 → 价值 ×0.0（己方破坏实为资源消耗，不计为正收益；除非 D 中有可被破坏触发的正面遗言效果，则价值 ×0.3 作为"可控遗言触发"补偿）
- `BOTH`：双方对称破坏（如"双方的灵摆区域的卡全部破坏"）→ 价值 = 对方破坏收益 + 己方破坏代价
  - 对方破坏：同 OPPONENT 的正常 DESTROY 收益
  - 己方破坏：默认 value=0（若无遗言补偿则为净损失），若己方被破坏的卡有正面遗言 → value=0.3×张数
  - 对称惩罚已在 symmetry_multiplier (§3.4, ×0.80) 中应用
  - 提取规则：效果文本含"双方"且 DESTROY 作用的 scope 涵盖双方 → target_owner=BOTH
  - 提取正则：`双方.{0,10}(全部|所有|破坏)` → BOTH；`自己场上.{0,10}破坏` → OWN；默认 → OPPONENT

**P48新增·DESTROY_MASS/BOUNCE_MASS全体去除原子类型（INFRA-5/GAP-4修复）**：当效果文本含"全部"关键词时（如"对方场上的怪兽全部破坏"），去除作用域覆盖对方场上全体怪兽，不再使用quantity=99的legacy回退。分别映射为独立原子类型：
- `DESTROY_MASS`：base_value=3.5（单张去除×1.75，反映全体破坏的战略价值高于单张），使用期望值模型 quantity=3（一般对方面场上2~4只怪兽，取中位3）
- `BOUNCE_MASS`：base_value=3.2（全体弹回），quantity=3，target_owner="OPPONENT"
  - **P51-FIX-1·BOUNCE_MASS按目标卡片类型区分默认quantity**：全体弹回的默认quantity应按目标的卡片类型动态调整，而非固定为3（原值基于"对方场上怪兽期望数"假设）：
    - 目标为**S/T-only**（如"对方场上的魔法·陷阱卡全部回到持有者手卡"）→ quantity=2.5。比怪兽-only更低，因：(1) S/T卡常以里侧形式存在于场上，实际可见/可确认的S/T期望数低于怪兽；(2) 里侧S/T被弹回后对方可立即重新盖放（战略价值折扣×0.7，对方"免费重置使用时机"）
    - 目标为**Monster-only**（如"对方场上的怪兽全部回到持有者手卡"）→ quantity=3.0（默认值，与原值一致）
    - 目标为**S/T+Monster**（如"对方场上的卡全部回到持有者手卡"）→ quantity=5.0（怪兽+S/T期望总数）
    - 目标含**灵摆区**（对方灵摆卡组）→ quantity自动+2（双刻度永远在场，额外增加2张弹回期望）
    - **里侧S/T弹回折扣**：若scope中包含SPELL/TRAP且不含"表侧表示"限定→弹回quantity中含里侧S/T部分→该部分quantity×0.7折扣（对方可重新盖放立即使用，战略价值下降30%）
  - 适用范围：~100+张使用"全部回到手卡"/全体弹回效果的卡片。详见§3.3 removal_diminishing_factor中S/T vs Monster的区分处理 |（合并处理）：当"全部"+"除外"→BANISH原子×quantity=3
与DESTROY/BANISH/BOUNCE的区别：单张去除使用固定quantity=1，全体去除使用期望quantity=3并通过独立base_value反映战略溢价。两个维度共同作用：(1) base_value更高（3.5 vs 2.0，+75%战略溢价）；(2) quantity从1变为3（覆盖更多目标）。净价值 ≈ 3.5×3×quality × timing × freq ≈ 比单张去除高约5倍，合理反映全体去除的场面影响力

**P48新增·响应型去除检测 is_responsive_removal（GAP-8修复·P56扩展）**：当去除效果在对方发动卡/效果时作为响应发动（如"对方把怪兽的效果发动时，以那只怪兽为对象才能发动。那只怪兽破坏"），标记is_responsive_removal=True。此标记触发：(1) base_value×1.25溢价——响应型去除具有打断对方展开的战略价值；(2) timing_window受ON_OTHER_CARD_ACTIVATE约束（0.40×sub_type折扣）。检测正则：`(?:对方|其他卡).{0,15}(?:怪兽|的效果|魔法|陷阱).{0,10}(?:发动|召唤).{0,10}才能发动.{0,10}(?:那只|那些)怪兽破坏`。**P56扩展（ARCH-2）**：正则从仅检测"对方"扩展为同时检测"其他卡"——当去除效果的触发主语为"其他卡"（如马格努姆效果②"其他卡的效果发动时，从自己墓地把1张「融合」魔法卡除外，以场上1张卡为对象才能发动。那张卡破坏"），"其他卡"包含对方但不限于对方，该效果同样可在对方回合作为响应型去除使用→应获得is_responsive_removal溢价。与TriggerSubjectClassifier（P56-ARCH-2）的一致性：OTHER主语→spell_speed=2（可在对方回合发动）→DB维度中is_responsive_removal=True。影响范围：~30+张使用"其他卡"作为触发主语并含去除原子的Quick Effect怪兽 |

**P48-FIX-6·被动被破坏不应提取为主动DESTROY原子**：当效果文本中的"破坏"出现在被动语态"被...破坏"中时（如"这张卡被卡的效果破坏送去墓地时"），此"破坏"描述的是C自身被破坏的事件，而非C对目标的主动去除动作。DESTROY原子提取应跳过纯被动破坏上下文，防止浮游/遗言类卡片被虚假高估。检测规则：(1) 若文本匹配 `被.{0,10}破坏` 模式→识别为被动破坏；(2) 检查是否同时存在主动去除指示词（`(?<!被)(?:选|选择|把|将|那些|那张|对方场上|自己场上).{0,10}破坏`）；(3) 若仅有被动破坏而无主动去除指示词→跳过DESTROY原子提取。若同时既有被动被破坏又有主动去除（如"这张卡被破坏时，选对方场上1张卡破坏"）→保留主动DESTROY原子。此修正确保薰风松鼠等仅含被动措辞的浮游卡不被错误附加base_value=2.0的DESTROY原子 |

**GIVE_CONTROL_TO_OPPONENT 提取规则**：
- 中文模式：`控制权移给对方` / `控制权交给对方` / `得到...的控制权`（主语为自己怪兽转移给对方时）→ GIVE_CONTROL_TO_OPPONENT
- 区分方法：检查主语——若"自己场上"的怪兽控制权"移给对方" → GIVE_CONTROL；若"对方场上"怪兽"得到控制权" → TAKE_CONTROL_FROM_OPPONENT
- 战术价值：配合"洗脑解除"等回收卡、将负面怪兽（如熔岩魔神）送对方、触发离场/转移效果。默认价值 -0.5（纯"送出"无回报时为负），但在特定卡组中可转为正收益

**BANISH_FACEDOWN 提取规则**：
文本含"里侧表示除外" → BANISH_FACEDOWN
文本含"除外"但不含"里侧表示" → BANISH（表侧除外，默认）

**SPIN_TO_BOTTOM 提取规则**：
文本含"回到卡组最下面" / "返回卡组最下方" → SPIN_TO_BOTTOM

**P56新增·FIX-2·RETURN_TO_DECK位置子类型（TOP/BOTTOM/RANDOM）**：
RETURN_TO_DECK原子类型新增`return_position: Enum`字段（TOP/BOTTOM/RANDOM），区分回卡组的不同物理位置。三种位置的战术语义差异：
- `TOP`（回卡组最上方）：卡被放置到卡组物理最顶部，玩家知道其精确位置。资源价值×0.75（下次抽卡时必定抽到→等效于"延迟检索"）。提取正则：`回到卡组最上面`/`返回卡组最上方`/`在卡组最上面放置`。
- `BOTTOM`（回卡组最下面）：卡被移至一个稳定不可立即获取的缓存区，除非卡组被大幅操作（检索/抽牌/送墓等洗牌），否则长期无法再使用。资源价值×0.45（"半永久回收但暂时不可用"）。可被"从卡组最下面抽卡"或"卡组反转"效果利用。提取正则：`回到卡组最下面`/`返回卡组最下方`。
- `RANDOM`（随机洗回/默认值）：卡被洗入卡组后位置随机。资源价值×0.60（回归可获取资源池但时机不确定）。

影响范围：~100+张使用回卡组位置的卡片。马格努姆效果①"回到卡组最下面"→BOTTOM→回收价值=0.80(base)×0.45(BOTTOM折扣)=0.36。注意：SPIN_TO_BOTTOM（§3.2.1 F去除表）是独立的去除原子类型（适用于将对方卡弹回卡组最下方），与RETURN_TO_DECK的BOTTOM位置子类型（适用于己方回收卡片）是两个不同原子——前者是去除行为的精细化，后者是回收行为的精细化。

若去除为**非取对象**（文本中无"以...为对象"），× 1.3。

若去除为**不取对象**但非"选"（如"对方场上的怪兽全部破坏"），× 1.5（整场去除加成）。

"取对象"判断：
- 含 "以...为对象" / "选择...为对象" / "target" → 取对象
- 含 "选" 但不含 "为对象" → 需看 OCG 裁定。简化处理：若"选"出现在效果文本（非费用文本）中且后续是单张/单只 → 取对象。若"选"之后是"全部"→ 不取对象。若"选X张"且无"为对象" → 默认为取对象（保守估计）。
- **（P41-3新增·非取对象"选...回"模式修复）**："选...回到手卡" / "选...回到卡组" / "选...回到持有者手卡" / "选...回到持有者卡组"——这些模式在OCG裁定中通常是**不取对象**效果。玩家在效果处理时才选择目标（不进入取对象声明环节），与"以...为对象"的预处理选择不同。修复规则：当效果文本匹配 `选.{0,20}(回到手卡|回到卡组|回到持有者手卡|回到持有者卡组)` 且不含"以...为对象"关键词时，判定为不取对象 → `is_targeting = False`，应用 ×1.3 非取对象加成。此修复将之前保守估计（误判为取对象）修正为正确的OCG裁定，约提升ICP去除可靠性23%。注意：(1) 此模式**仅适用于**"选...回到"（弹回类去除），不适用于"选...破坏"（破坏通常取对象）；(2) "选...破坏"仍保持保守取对象判定；(3) 若效果文本同时含"以...为对象"和"选"→ "以...为对象"优先（取对象）。具体提取正则：`选.{0,20}(回到手卡|回到卡组|回到持有者手卡|回到持有者卡组)` 且 不含 `以.{0,10}为对象` → is_targeting=False
- **（P45新增·"才能发动。选"非取对象扩展）**：当"选"紧跟在"才能发动。"之后（如"才能发动。选那之内的攻击力2000以上的1只怪兽，那个效果无效并破坏"），此"选"是效果处理的一部分（不取对象），而非发动前的对象声明。扩展P41-3修复的范围：正则 `才能发动[。．.]选.{0,30}(怪兽|卡)` 且不含"以...为对象"→ is_targeting=False。注意区分"才能发动。以...为对象"（取对象，"以"是对象声明标志）和"才能发动。选..."（不取对象，"选"是效果处理中的选择）。约30张卡片受此修复影响
- **战斗对象指代（特殊规则）**：若效果在战斗相关触发（ON_DAMAGE_STEP / ON_BATTLE_DAMAGE / ON_ATTACK_DECLARED）中，文本含"那只怪兽"→ 这是指代已确定的战斗对象，**不取对象**。战斗已经确定了攻击对象和攻击目标，战斗破坏效果不以"选择对象"的方式运作（OCG规则：战斗破坏效果不取对象）。此规则防止误将战斗破坏判定为取对象。
- **（P35新增·ISSUE修复）取对象"可选择性"溢价与scope窄化的交互折扣**：取对象效果的价值部分来自其可选择性（在场上所有可选目标中挑最优），但当scope含BATTLE_POSITION约束（如"场上守备表示存在的1只怪兽"）时，可选目标池显著缩小（守备表示约减半）。此时取对象的非取对象加成（×1.3）应部分折扣：(1) 若scope含BATTLE_POSITION且quality_multiplier ≤ 0.80 → 取对象非取对象加成从×1.3降为×1.15（折扣约12%，对应目标池约减半的可选择性损失）；(2) 若scope含BATTLE_POSITION_FACEDOWN_DEFENSE（最窄，×0.65）→ 加成降为×1.05（极窄目标池，几乎无选择性溢价）。此折扣与BATTLE_POSITION scope自身的quality_multiplier是乘数叠加关系——quality_multiplier反映"能找到目标的概率"，此折扣反映"在有限池中选择最优目标的空间"。判定流程：在atom.is_targeting=True且scope含BATTLE_POSITION时，自动查询scope的quality_multiplier，若≤0.80则应用对应的取对象加成折扣

##### G. 无效（NEGATION）

子类型：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| NEGATE_ACTIVATION | 3.0 | 无效发动（卡被无效后送墓，不计算为场上发动） |
| NEGATE_ACTIVATION_AND_DESTROY | 3.5 | 无效并破坏 |
| NEGATE_SUMMON | 3.5 | 无效特殊召唤（如"那次特殊召唤无效，那只怪兽破坏"）。**区别于 NEGATE_ACTIVATION（无效卡的发动）**：召唤本身不是"发动"行为，而是召唤行为。NEGATE_SUMMON 反制的是"召唤"这一动作，而非"卡的发动"。在 OCG 规则中两者窗口不同（召唤之际 vs 卡发动之际），但战术价值相近。提取：文本含"那次特殊召唤无效"+"破坏"→ NEGATE_SUMMON。NEGATE_SUMMON 的基础价值与 NEGATE_ACTIVATION_AND_DESTROY 相同（3.5），因为无效+破坏的组合价值等价。若仅含"无效"不含"破坏"→ 价值降至 2.5（相当于 NEGATE_EFFECT_UNTIL_END 等级） |
| NEGATE_EFFECT_UNTIL_END | 2.5 | 擦·时限（仅无效效果，卡仍留场，含持续时间关键词如"直到回合结束时"的临时无效；效果遮蒙者型） |
| NEGATE_EFFECT | 3.0 | 康（单次效果无效，无持续时间关键词；灰流丽型"那个效果无效"；由 duration 推断从 UNTIL_END 提升，见下方⚠️规则） |
| NEGATE_EFFECT_WHILE_FIELD | 3.0 | 擦·持续（"装备怪兽的效果无效化"等持续无效，在场期间生效；非一次性结算） |
| NEGATE_ALL_ON_FIELD | 4.0 | 全场无效 |

**P45新增·GAP-17修复 — NEGATE 发动位置差异化（negate_source_location）**：

框架新增 `negate_source_location: Enum` 字段，区分无效效果的发动位置对VUL/DB的影响：

| source_location | 说明 | VUL修正 | DB修正 |
|----------------|------|---------|--------|
| NEGATE_FROM_HAND | 从手卡发动的无效（如"效果遮蒙者"、"灰流丽"） | 极低脆弱性（手卡不可被去除）→ threat_from_opponent ×0.3 | 对手不可预判→surprise_bonus +0.3 |
| NEGATE_FROM_FIELD | 从场上发动的无效（如"神之宣告"、"水晶翼同调龙"） | 标准脆弱性（场上可被去除）→ 无修正 | 可见威胁→无惊喜溢价 |
| NEGATE_FROM_GY | 从墓地发动的无效（如"墓穴的指名者"类卡在墓地除外→无效） | 墓地脆弱性（可被墓穴指名、D.D.乌鸦等反制）→ threat ×0.6 | 对手可能忽略→微量surprise +0.1 |
| NEGATE_FROM_BANISH | 从除外区发动的无效（极罕见） | 极低脆弱性（除外区最难被反制）→ threat ×0.2 | |

提取规则：从 Effect 的 source_locations 或触发位置推断。手坑类（ON_ANY+从手卡丢弃）→ NEGATE_FROM_HAND；场上PASSIVE/触发类→ NEGATE_FROM_FIELD；墓地触发类→ NEGATE_FROM_GY。

提取：
```regex
无效(?!.*已经).{0,20}(发动|效果)
```

区分 NEGATE_ACTIVATION 与 NEGATE_EFFECT：
- 含 "发动无效" → NEGATE_ACTIVATION
- 含 "效果无效" 且不含 "发动无效" → NEGATE_EFFECT

**⚠️ duration 自动推断规则（P33新增·G6修复·OCG规则书 3.2.3/3.2.5 依据）**：

当 NEGATE_EFFECT_UNTIL_END 匹配成功（初步atom_type=NEGATE_EFFECT_UNTIL_END, base=2.5）后，在以下条件**全部满足**时，自动将 atom_type 提升为 NEGATE_EFFECT（base=3.0）：

1. **无持续时间关键词**：文本不含 `直到回合结束时` / `这个回合中` / `直到结束阶段` / `只要.{0,10}(存在|在场)` / `在.{0,10}期间` / `暂时` 等任何临时性/条件性持续时间标记
2. **效果来源是诱发类型**：Effect.trigger_condition ∈ {所有 ON_* 触发条件} ∪ {CONDITIONAL_IGNITION_FROM_*} ——即效果是一次性结算的（非 PASSIVE 永续、非 AUTO_APPLY）
3. **OCG规则依据**：诱发效果（OCG规则书 3.2.3）是"在特定时点发动→结算完成后即结束"的一次性效果。其施加的"无效"在结算后没有天然的解除机制→永久有效。这与永续效果（PASSIVE 类型，"只要XX在场上存在"驱动，见 §2.4）不同——永续效果的效果状态本身随卡片离场而消失；但诱发效果施加的状态是"结算后留下的持续性标记"，不绑定任何持续条件→不会自动解除

**推断逻辑伪代码**：
```python
def infer_negate_duration(atom, effect):
    if atom.type != "NEGATE_EFFECT_UNTIL_END":
        return atom  # 不是有时限擦，不干预
    
    # 检查1：无持续时间关键词
    DURATION_KEYWORDS = [
        "直到回合结束时", "这个回合中", "直到结束阶段", "直到回合结束",
        "只要.{0,10}(存在|在场)", "在.{0,10}期间", "暂时",
        "这个回合", "直到下个回合", "直到战斗阶段结束时"
    ]
    has_duration = any(re.search(kw, effect.effect_text) for kw in DURATION_KEYWORDS)
    if has_duration:
        return atom  # 有显式持续时间 → 保持 NEGATE_EFFECT_UNTIL_END (base=2.5)
    
    # 检查2：是诱发类型（一次性结算）
    tc = effect.trigger_condition
    is_trigger_type = (
        tc is not None 
        and tc.name.startswith("ON_")  # ON_DESTROYED, ON_SENT_TO_GY, ON_USED_AS_MATERIAL, etc.
        or tc in ["CONDITIONAL_IGNITION_FROM_HAND", "CONDITIONAL_IGNITION_FROM_GY",
                  "CONDITIONAL_IGNITION_FROM_HAND_GY", "CONDITIONAL_IGNITION_FROM_BANISH",
                  "CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE"]
    )
    if not is_trigger_type:
        return atom  # PASSIVE/AUTO_APPLY/IGNITION → 不自动推断，保持 NEGATE_EFFECT_UNTIL_END
    
    # 通过 → 提升为康（单次效果无效）
    atom.type = "NEGATE_EFFECT"
    atom.base_value = 3.0
    return atom
```

**适用示例**：
- ✅ 星辰龙天蝎龙效果②「可以把对方场上1只表侧表示怪兽的效果无效」→ 无duration关键词 + 诱发效果(ON_USED_AS_MATERIAL) → 自动提升为 NEGATE_EFFECT (康, 3.0)
- ❌ 效果遮蒙者「直到回合结束时无效」→ 含duration关键词 → 保持 NEGATE_EFFECT_UNTIL_END (擦·时限, 2.5)
- ❌ 血魔D「只要这张卡在场上表侧表示存在，对方场上的怪兽的效果无效化」→ PASSIVE永续，非诱发类型 → 走LOCK路径，不适用此推断
- ✅ 「这张卡被战斗破坏送去墓地时，以场上1只怪兽为对象才能发动。那只怪兽的效果无效。」→ 无duration + ON_BATTLE_DESTROYED诱发 → 自动提升为 NEGATE_EFFECT (康, 3.0)
- ✅ 灰流丽「那个效果无效」→ 无duration + ON_OTHER_CARD_ACTIVATE诱发 → NEGATE_EFFECT（康）
- ✅ 「装备怪兽的效果无效化」（连续无效，非"发动时"响应）→ NEGATE_EFFECT_WHILE_FIELD（擦·持续）

### G0. 链式隐式无效检测（Implicit Chain Negation）

**判定边界**：当 DESTROY 原子的父效果的触发条件是响应对方卡/效果的发动（`ON_OTHER_CARD_ACTIVATE`），且破坏对象是触发该效果的"那张卡"（链式参照，即正在发动的卡）时，该效果在OCG规则下实际等价于"无效发动并破坏"。

**OCG规则依据**：
- 对通常/速攻魔法卡：发动后卡在场上，若被连锁破坏则卡离场，效果处理时卡不在场上 → 效果不适用，**隐式无效**
- 对永续/场地/装备魔法卡：这些卡必须表侧表示在场才能适用效果，被连锁破坏后离场 → 效果不适用，**隐式无效**
- 对通常陷阱卡：同理，被连锁破坏后离场 → 效果不适用
- 对怪兽效果：怪兽被连锁破坏后离场，若效果须"这张卡在场上表侧表示存在"才能处理 → 效果不适用

**检测规则**：
```
for each atom in parsed_C.effects[*].atoms:
    if atom.type == DESTROY:
        parent_effect = get_parent_effect(atom)
        # 条件1：触发条件是响应对方卡/效果发动
        if parent_effect.trigger_condition == ON_OTHER_CARD_ACTIVATE:
            # 条件2：破坏对象是"那张卡"（链式参照，指代触发此效果的卡）
            if atom.scopes_groups 包含 CHAIN_REFERENCE 或 文本含"那张":
                # 条件3：进一步检查被破坏对象是否为发动的卡
                if condition_text 含"对方把[魔法/陷阱/怪兽效果]发动时":
                    # 隐式无效成立
                    if 仅魔法卡 → implicit_negation_value = 3.5 × 0.85
                    elif 仅陷阱卡 → implicit_negation_value = 3.5 × 0.80
                    elif 魔法·陷阱卡 → implicit_negation_value = 3.5 × 0.90
                    elif 卡/效果（全类型）→ implicit_negation_value = 3.5
                atom.value = min(atom.value + implicit_negation_value, 3.5)
                atom.implicit_negation_detected = True
```

**链式参照（CHAIN_REFERENCE）scope 处理（P27扩展·GAP-4修复）**：
- 当效果文本中出现"那张卡"、"那些卡"、"那张魔法卡"等指代触发源的代词时，这些词不是常规范围描述
- 在 scope 提取中，链式参照被识别为特殊 ScopeCondition，value 字段区分参照目标：
  - `ScopeCondition(type=CHAIN_REFERENCE, value="TRIGGERING_EFFECT")`（P27新增细分）：指代触发此效果的那个效果本身（chain link[n]——即刚被激活、正在处理的对方的卡/效果）。文本模式："那个效果"、"那个发动"、"那张卡"（当"那张卡"指代刚发动的卡时）
  - `ScopeCondition(type=CHAIN_REFERENCE, value="PREVIOUS_CHAIN_LINK")`（P27新增·GAP-4修复）：指代触发此效果的效果所**连锁**的那个效果（chain link[n-1]——链上更早的效果，即"那个效果连锁的卡的效果"）。文本模式："那个效果连锁的卡的效果"、"那个效果连锁的那张卡"、"连锁那个发动的效果"
- quality_multiplier 对 CHAIN_REFERENCE 的两种 value：
  - TRIGGERING_EFFECT → 0.95（几乎总是有目标——触发此效果时该效果必然在链上。仅在链块因其他效果而离场的极端情况下不可用）
  - PREVIOUS_CHAIN_LINK → 0.85（需要链长度≥2，且 chain link[n-1] 未被无效/离场。约15%的概率目标不可用）
- 在 TI 匹配中，CHAIN_REFERENCE 作用对象不触发"任意卡被破坏"类效果（因为破坏对象是正在发动的卡，而非场上任意选择的卡）
- 当 CHOOSE_ONE 同时有 TRIGGERING_EFFECT 和 PREVIOUS_CHAIN_LINK 两个选项时（如本卡效果②的两个●），分别计算各自的 P(option_usable) 后取 max（见 ISSUE-4 修复）
- 提取正则：`那个效果` → TRIGGERING_EFFECT；`那个效果连锁的卡的效果` / `那个效果连锁的那张卡` → PREVIOUS_CHAIN_LINK；`那张(魔法卡|陷阱卡|怪兽|卡)` → 根据上下文消歧（若前文有"连锁...发动"则可能为 PREVIOUS_CHAIN_LINK，否则默认 TRIGGERING_EFFECT）

**隐式无效在 MAT 中的影响**：
- DB：若无其他 bypass，此卡的隐式无效可用于贯穿对手的发动 → bypass_value = 1.5（等效无效发动）
- OBB：若对手核心卡的发动可被此卡响应 → OBB 计算中计入 NEGATE_ACTIVATION 价值

**战斗上下文参照（BATTLE_REFERENCE）scope 处理（P30新增·GAP-4）**：
- 当效果的作用目标是触发该效果的那场战斗中的参战怪兽时（如效果③的"那只自己怪兽"），这不是常规的 CARD_TYPE/RACE/ARCHETYPE 范围筛选，而是一种**上下文指代**——被指代的怪兽是触发此效果的战斗事件中的己方参战方
- 在 scope 提取中，战斗上下文参照被识别为特殊 ScopeCondition：
  `ScopeCondition(type=BATTLE_REFERENCE, value="BATTLE_PARTICIPANT")` ——指代"正在战斗的己方怪兽"（即触发条件"这张卡以外的自己怪兽进行战斗"中的那个"自己怪兽"）。文本模式："那只自己怪兽"、"那只怪兽"（当位于战斗触发效果的描述中时）、"进行战斗的那只怪兽"
- quality_multiplier = 0.95（几乎总能找到目标——只要效果触发，参战怪兽必然存在。仅在参战怪兽因其他效果在伤害步骤前离场的极端情况下不可用）
- BATTLE_REFERENCE 与 CHAIN_REFERENCE 的区别：
  - CHAIN_REFERENCE 指代链式处理中的卡/效果（响应式交互）
  - BATTLE_REFERENCE 指代战斗事件中的参战怪兽（战斗式交互）
  - 两者均为"上下文指代"而非"池筛选"，故 quality_multiplier 都接近 1.0（高可达性，但范围严格限定）
- 提取正则：在战斗触发（ON_DAMAGE_STEP / ON_DAMAGE_STEP_START / ON_ATTACK_DECLARED / ON_BATTLE_DESTROYED / ON_BATTLE_DESTROYED_MONSTER_ALL / ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER 等）的效果文本中，检测：`那只(自己)?怪兽` / `进行战斗的(那只|那体|此)怪兽` / `那只(自己|此)怪兽`（指代战斗参战方）。**P49-FIX-9扩展**：`那1只破坏的怪兽` / `那1只被破坏的怪兽`——当效果文本含此模式且trigger_condition为战破类（ON_BATTLE_DESTROYED_*序列），自动识别为BATTLE_REFERENCE，value="BATTLE_DESTROYED_TARGET"。quality_multiplier=0.95（战斗中刚被破坏的怪兽确定存在且可被指代——只要触发条件满足，被破坏的怪兽必然刚发生过破坏事件，成为明确的指代目标）
- 在 scopes_groups 中：BATTLE_REFERENCE 作为独立的 ScopeGroup（`[ScopeGroup([ScopeCondition(BATTLE_REFERENCE, "BATTLE_PARTICIPANT")])]` 或 `[ScopeGroup([ScopeCondition(BATTLE_REFERENCE, "BATTLE_DESTROYED_TARGET")])]`），OR 于其他可能的 scope 约束（如果存在的话）
- **P49-FIX-9·"那1只破坏的怪兽"识别规则**：(1) 先检查targets_how是否为OBJECT（取对象）→若is_targeting=True且对象为"那1只破坏的怪兽"→scope自动设为BATTLE_REFERENCE而非CARD_TYPE/RACE等池筛选；(2) 若is_targeting=False但文本含"选那1只破坏的怪兽"（非取对象选择）→同样使用BATTLE_REFERENCE。此规则防止框架错误地将"那1只破坏的怪兽"匹配为ANY_MONSTER(quality=1.1)而高估可达性——BATTLE_REFERENCE的0.95严格精确：目标确定存在（只要触发条件满足）
- 被隐式无效的卡在规则上"不视为在场上发动"→ 不被计算为"场上的卡被破坏"（对遗言类TI触发无贡献，但卡本身会因被破坏而触发"被破坏时"的遗言）

##### H. 抗性（PROTECTION）

抗性体系从离散枚举升级为**参数化模型**，以精确处理"有来源约束、有时限、有排除自身的条件性保护"。

**参数化保护模型**：
```
ParameterizedProtection {
    source_filter: Enum       # 免疫来源过滤
        # ALL / MONSTER / SPELL / TRAP / EXTRA_DECK_MONSTER / MAIN_DECK_MONSTER /
        # OPPONENT_MONSTER / OPPONENT_EXTRA_DECK_MONSTER / OPPONENT_ALL
    effect_type: Enum         # 免疫效果类型
        # ALL_EFFECTS / ACTIVATED_EFFECTS / CONTINUOUS_EFFECTS / MONSTER_ACTIVATED_EFFECTS /
        # UNAFFECTED_BY_SPECIFIC_CARD（P29新增·缺口3修复）
    specific_card_name: str | None  # （P29新增）当 effect_type=UNAFFECTED_BY_SPECIFIC_CARD 时，存储豁免的卡名（如"打火石"）。用于 VUL 中检测该卡是否在 O 中存在、以及 EQUIP_FROM_FIELD_TO_SELF 联动检测
    scope: Enum               # 保护覆盖对象
        # SELF_ONLY（仅自身）/ SELF_AND_OWN_MONSTERS（自身+自己场上）/ FIELD_ALL（全己方场上）
    scope_scopes_groups: List[ScopeGroup] | None  # （新增）精细保护范围：当 scope 不足以表达"仅科技属同调怪兽"等 AND 组合约束时，通过 scopes_groups 补充。若存在 → scope_multiplier 额外 ×0.7（子集折扣），同时 scope 层面的乘数取 min(scope_multiplier, 1.0)。此字段将保护效果与专门的 scopes_groups 体系联动
    duration: Enum            # 持续时间
        # PERMANENT（永久，只要在场上） / THIS_TURN（仅本回合） / WHILE_ON_FIELD（在场持续）/
        # UNTIL_END_PHASE（直到结束阶段） / UNTIL_LEAVES_FIELD（直到离场）
    excludes_self: bool       # 是否排除自身（如"其他怪兽发动的效果"中"其他"排除自身）
    extra_immunities: Set[Enum]  # 额外叠加的免疫类型（BATTLE_DESTROY / EFFECT_DESTROY / TARGET / BANISH / BOUNCE / TRIBUTE / CONTROL）
}

value = base_value × source_filter_multiplier × duration_multiplier × scope_multiplier

若 scope_scopes_groups 非空 → scope_multiplier 额外 ×0.7（子集折扣），再与 scope_scopes_groups 的质量乘数取 min。即：`effective_scope_mul = min(scope_multiplier × 0.7, scope_scopes_groups_quality)`

此设计使保护效果可精确表达"仅自己场上链接端上的科技属同调怪兽"等复杂空间+属性+类型的 AND 组合约束。
```

**基准价值（base_value）**：

| effect_type | 基准价值 | 说明 |
|------------|---------|------|
| ALL_EFFECTS | 8.0 | "不受效果影响" |
| ACTIVATED_EFFECTS | 6.0 | "不受发动的效果影响" |
| MONSTER_ACTIVATED_EFFECTS | 4.5 | "不受怪兽发动的效果影响" |
| CONTINUOUS_EFFECTS | 2.0 | 仅免疫永续类效果（少见） |
| UNAFFECTED_BY_SPECIFIC_CARD | 1.8 | **（P29新增·缺口3修复）**"不受「XX」的效果影响"——仅免疫特定卡名的卡的效果。这是最窄的免疫维度：仅针对卡池中1张指定卡名的卡的效果，通用性极低（打火石 vs 全场魔法卡放一起比较）。base_value=1.8 反映其"在特定 matchup 中极强、通用场景中近乎无价值"的特性。**与 EQUIP_FROM_FIELD_TO_SELF 的联动加分**：若 C 同时有 EQUIP_FROM_FIELD_TO_SELF 原子 且 UNAFFECTED_BY_SPECIFIC_CARD 的豁免卡名恰好是装备目标的卡名，说明 C 可将一张对大多数怪兽有害的装备卡转化为对自身的纯增益（免疫负面效果+获得正面保护）。此联动产生额外 bonus=+1.0（负面→正面转化价值）。提取正则：`不受「([^」]+)」的效果影响`。提取后：(1) effect_type=UNAFFECTED_BY_SPECIFIC_CARD；(2) source_filter 在 ParameterizedProtection 中新增 `specific_card_name: str` 字段存储豁免的卡名；(3) 此免疫不经过传统的 source_filter（MONSTER/SPELL/TRAP）分类——它的过滤维度是"卡名"而非"卡类型"——因此 source_filter_multiplier 在此 effect_type 下固定为 1.0（卡名过滤已由 base_value 的 1.8 体现其狭窄性）；(4) 在 VUL（§6.3）中，若对手 O 中包含该特定卡，则 C 对此类威胁的防御力大幅提升 |

**来源过滤乘数（source_filter_multiplier）**：

| source_filter | 乘数 | 说明 |
|--------------|------|------|
| ALL | 1.0 | 不受任何来源限制 |
| MONSTER | 0.7 | 仅免疫怪兽效果（排除魔陷） |
| SPELL | 0.6 | 仅免疫魔法效果 |
| TRAP | 0.6 | 仅免疫陷阱效果 |
| EXTRA_DECK_MONSTER | 0.4 | 仅免疫从额外卡组特殊召唤的怪兽效果（范围更窄） |
| MAIN_DECK_MONSTER | 0.5 | 仅免疫主卡组怪兽效果 |
| OPPONENT_MONSTER | 0.65 | 仅免疫对方怪兽效果 |
| OPPONENT_EXTRA_DECK_MONSTER | 0.35 | 仅免疫对方从额外卡组特召的怪兽效果（最窄） |
| OPPONENT_ALL | 0.85 | 仅免疫对方所有效果 |

**持续时间乘数（duration_multiplier）**：

| duration | 乘数 | 说明 |
|---------|------|------|
| PERMANENT | 1.0 | 永久抗性（如"不受其他卡的效果影响"） |
| WHILE_ON_FIELD | 1.0 | 在场持续（等价永久，可被去除解除） |
| THIS_TURN | 0.35 | 仅本回合有效（如融合召唤的回合保护） |
| UNTIL_END_PHASE | 0.4 | 直到结束阶段（略比 THIS_TURN 宽松） |
| UNTIL_LEAVES_FIELD | 0.9 | 离场即失效 |

**覆盖范围乘数（scope_multiplier）**：

| scope | 乘数 |
|-------|------|
| SELF_ONLY | 1.0 |
| SELF_AND_OWN_MONSTERS | 1.3 |
| FIELD_ALL | 1.5 |

**P48新增·protection_target授予型保护vs自身保护区分（INFRA-3/GAP-1修复）**：PASSIVE光环效果的保护目标分为三层语义——(a) SELF：仅保护施放者自身（如"这张卡不会被效果破坏"）；(b) SCOPE_OTHERS：仅保护scope内的其他卡，自身不受保护（如"只要这张卡在场上存在，自己场上的龙族怪兽不会被效果破坏"——其中施放者自身若不是龙族则不受保护）；(c) SCOPE_ALL：保护scope内全体卡含施放者自身（如"只要这张卡在场上存在，自己场上的怪兽不会被战斗破坏"且施放者自身是怪兽）。三层语义对保护价值的折算不同：
- SCOPE_ALL → base_value ×2.0（全体保护含自身，团队价值最高）
- SCOPE_OTHERS → base_value ×1.6（仅保护他人，自身暴露——对手可通过去除施放者来瓦解全队保护）
- SELF → base_value ×1.0（仅自身保护，默认）
- 判定规则：若PASSIVE效果文本含scope描述（"自己场上的XX怪兽"等）且scope不含"这张卡"→protection_target=SCOPE_OTHERS；若scope含"这张卡"→SCOPE_ALL；若仅有"这张卡"而无scope→SELF

**P48新增·授予型保护的per-beneficiary频率（GAP-2修复）**：部分光环保护效果限定每个受益者每回合只能享受固定次数保护，如"自己场上的怪兽各有1次不会被战斗·效果破坏"。per_beneficiary_frequency字段追踪此约束（-1=无约束，1=每受益者1次，2=每受益者2次...）。提取正则：`各有(\\d)次`。在ICP中：(1) per_beneficiary_frequency>0时base_value×0.85——非终身免疫，有单回合使用上限；(2) 在VUL中：per_beneficiary=1的保护在连续战破场景中仅第一次生效，后续战破不受保护→VUL折扣从全额降为×0.7 |

**保护范围的子集过滤（scope_filter）**：
当保护效果的覆盖对象有卡牌子集约束时（如"自己场上的仪式怪兽"而非"自己场上的全部怪兽"），使用 scope_filter 做二级过滤：

```
scope_filter: ScopeCondition | None
```

- 若 scope = SELF_AND_OWN_MONSTERS 且文本含"仪式怪兽"→ scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "仪式")
- 若 scope = SELF_AND_OWN_MONSTERS 且文本含"「字段」怪兽"→ scope_filter = ScopeCondition(ARCHETYPE_MONSTER, "字段")
- scope_filter 不为 None 时，scope_multiplier 额外 ×0.7（子集折扣，保护覆盖范围收窄约30%）
- 示例："自己场上的仪式怪兽不会被效果破坏" → scope=SELF_AND_OWN_MONSTERS(×1.3) × scope_filter折扣(×0.7) = 有效乘数 0.91（而非无过滤的 1.3，后者高估了保护价值42%）

**召唤方式条件折扣（summon_origin_multiplier）**：
当 PASSIVE 或 AUTO_APPLY 效果带有 summon_origin_requirement（非 ANY）时 → 保护/增益价值额外 × 折扣系数：

| summon_origin_requirement | 折扣 | 说明 |
|--------------------------|------|------|
| RITUAL_SUMMONED | ×0.65 | 必须通过仪式召唤出场，非正规出场（苏生等）后该效果不适用 |
| FUSION_SUMMONED | ×0.70 | 必须融合召唤出场 |
| SYNCHRO_SUMMONED | ×0.70 | 必须同调召唤出场 |
| XYZ_SUMMONED | ×0.75 | 必须超量召唤出场（超量素材可再利用，折扣较松） |
| LINK_SUMMONED | ×0.70 | 必须链接召唤出场 |
| SPECIAL_SUMMONED_FROM_EXTRA | ×0.80 | 必须从额外卡组特召出场 |
| NORMAL_SUMMONED | ×0.85 | 必须通常召唤出场 |
| ANY | ×1.00 | 无出场方式限制 |

**额外免疫叠加（extra_immunities）**：
当一张卡同时有参数化保护和传统离散免疫（如"不会被战斗破坏"）时，extra_immunities 中的每项独立加值 ×0.5（避免与参数化的主抗性造成双重高估）：

| 额外免疫 | 叠加价值 | 说明 |
|---------|---------|------|
| BATTLE_DESTROY_IMMUNE | 0.5（叠加模式） / **2.5（独立模式·P22新增）** | 当战斗破坏免疫作为**主抗性的附加**时（如"不受其他卡的效果影响，不会被战斗破坏"），使用叠加价值 0.5。当战斗破坏免疫是**该效果的唯一/主要保护功能**时（如"互相连接状态的自己怪兽不会被战斗破坏"——该 PASSIVE 效果仅提供 BATTLE_DESTROY 保护、无其他抗性维度），使用独立模式 base_value = 2.5，经 scope/duration 乘数缩放后参与保护计分。判定方法：（1）该 PASSIVE 效果中仅含 extra_immunities={BATTLE_DESTROY_IMMUNE}（不含其他免疫类型）；（2）该效果无 parameterized 主抗性（effect_type=None）。若满足 → 独立模式 value = 2.5；否则 → 叠加模式 value = 0.5。独立模式下的 scope 和 duration 规则同参数化保护（scope_multiplier、summon_origin_discount 等照常适用）。此修复解决 Knightmare Phoenix、防火墙龙等"以赋予僚机战斗破坏免疫为核心被动效果"的卡被严重低估的问题 |
| EFFECT_DESTROY_IMMUNE | 1.0 | |
| TARGET_IMMUNE | 1.5 | |
| TARGET_IMMUNE_CANNOT_BE_TARGETED | 1.6 |  **（新增·P18修复）**"对方不能把...作为效果的对象"——比"不会成为对象"更强：对方不能选择被保护怪兽为对象 → 取对象效果完全不能发动（发动前提不满足）。而"不会成为对象"允许发动但处理时不受影响。两者战术差异：前者阻止对方发动取对象效果（扩展型保护），后者仅在处理时无效（防御型保护）。默认 extra_immunities 取值：文本含"不能把...作为对象"→ TARGET_IMMUNE_CANNOT_BE_TARGETED(1.6)；含"不会成为对象"→ TARGET_IMMUNE(1.5)。提取正则：`不能把.{0,20}作为(效果)?的?对象` vs `不会成为(效果)?的?对象` |
| TARGET_IMMUNE | 1.5 | |
| BANISH_IMMUNE | 0.75 | |
| BOUNCE_IMMUNE | 0.5 | |
| TRIBUTE_IMMUNE | 1.5 | **（P45新增·GAP-10修复）**"不能解放"（解放免疫）——怪兽不能被解放（作为上级召唤/仪式/效果cost）。这是对特定去除手段的免疫，不同于战斗破坏免疫或效果破坏免疫。作为独立模式保护（非额外叠加），base_value=1.5，经PROTECTION缩放系数0.1后≈0.15。提取正则：`不能解放` / `不能为(上级召唤|仪式召唤|特殊召唤)而解放` / `不能作为(祭品|解放)`。在VUL中：对手通过"解放"去除此卡的威胁×0.3（大幅降低）。若text仅含"不能为上级召唤而解放"（仅限上级召唤场景，不包括仪式/效果cost解放）→ base=1.2（更窄的免疫）
| CONTROL_IMMUNE | 0.25 | |

##### H4. 同盟怪兽装备态双重身份建模（UNION_EQUIP_STATE·P45新增·GAP-14修复）

同盟怪兽作为装备卡存在时：(1)不再是怪兽（移入魔陷区）；(2)装备破坏时代破（DESTROY_SUBSTITUTE→代破后怪兽回到怪兽区）；(3)装备状态下被破坏→触发"从场上送去墓地"。

**框架处理**：
- 同盟怪兽的ICP计算时，ISD分为两态：
  1. 怪兽态ISD=通常ISD（通召/特召出场到怪兽区）
  2. 装备态ISD=同盟怪兽从怪兽区移到魔陷区的额外步骤（一次操作，不计ISD成本但增加战术灵活性）
- VUL计算：装备态下怪兽效果不适用（除非文本声明"装备状态下也适用"）→保护效果和增益效果在装备态下×0（失效）。但代破能力在装备态下正常适用→DESTROY_SUBSTITUTE的VUL修正保持。
- DB计算：同盟怪兽的"代破→回怪兽区"链条使对手需两次去除才能彻底清掉此卡（先破装备态→代破→回怪兽区→再破怪兽态），bypass_value+1.0。
- 装备态下触发"从场上送去墓地"事件时，来源是"魔陷区"而非"怪兽区"→TI匹配时需检查触发条件对来源区域的约束（如"从怪兽区送去墓地"则装备态送墓不触发）。

**独立模式战斗保护的价值计算**：
```
# 独立模式 BATTLE_DESTROY 保护 的 ICP 贡献
if is_standalone_battle_protection:
    base = 2.5  # 独立模式基准分（替代叠加模式的 0.5）
    # scope/duration/summon_origin 使用参数化保护体系（§3.2.1 H）的乘数
    effective_value = base × scope_multiplier × duration_multiplier × summon_origin_multiplier
    # 然后经 PROTECTION 缩放系数 0.1
    contribution = effective_value × 0.1
    # 示例（Knightmare Phoenix 效果②）：
    #   base=2.5, scope=SELF_AND_OWN_MONSTERS(×1.3), scope_scopes_groups=[SPATIAL:LINKED_ZONE](×0.7)
    #   duration=PERMANENT(×1.0), summon_origin=LINK_SUMMONED(×0.70)
    #   effective = 2.5 × 1.3 × 0.7 × 1.0 × 0.70 = 1.5925
    #   contribution = 1.5925 × 0.1 = 0.159
    # 对比旧版叠加模式：0.5 × 0.91 × 0.1 = 0.046（低估约 3.5 倍）
```

### H1. AUTO_APPLY_ON_SUMMON 保护效果的专用建模

对于 trigger_condition == AUTO_APPLY_ON_SUMMON 的保护效果（如"这张卡融合召唤时适用。这个回合，这张卡不受从额外卡组特殊召唤的其他怪兽发动的效果影响"）：

1. **自动提取参数化保护的各维度**：
   - source_filter：从文本提取。"从额外卡组特殊召唤的怪兽" → EXTRA_DECK_MONSTER
   - duration：从文本提取。"这个回合" → THIS_TURN
   - excludes_self：从文本提取。"其他怪兽" → True
   - effect_type：从文本提取。"发动的效果" → ACTIVATED_EFFECTS

2. **与离散枚举的兼容**：
   - 旧版离散枚举值（如 IMMUNE_MONSTER_EFFECTS = 5.0）保留作为**默认映射值**
   - 当解析器无法提取 parameterized 维度时，回退到离散枚举
   - 优先使用 parameterized 模型 → 若任一维度提取失败则回退离散枚举

3. **提取正则**（简体中文）：
```python
# source_filter 提取
source_filter_patterns = {
    EXTRA_DECK_MONSTER: r'从额外卡组特殊召唤的(其他)?怪兽',
    MAIN_DECK_MONSTER: r'从主卡组特殊召唤的(其他)?怪兽',
    OPPONENT_EXTRA_DECK_MONSTER: r'对方从额外卡组特殊召唤的(其他)?怪兽',
    OPPONENT_MONSTER: r'对方的(其他)?怪兽',
    MONSTER: r'(其他)?怪兽',
    SPELL: r'魔法卡',
    TRAP: r'陷阱卡',
}

# duration 提取
duration_patterns = {
    THIS_TURN: r'这个回合',
    UNTIL_END_PHASE: r'直到结束阶段|直到回合结束',
    PERMANENT: r'(只要|若)这张卡在场上(表侧表示)?存在',
    WHILE_ON_FIELD_PERMANENT: r'永续',  # P26新增·I4修复：「永续」关键词映射为WHILE_ON_FIELD（只要此卡在场就持续）。如"永续不能攻击"→duration=WHILE_ON_FIELD，不取默认THIS_TURN
}
```

**示例计算**：效果②"这张卡融合召唤时适用。这个回合，这张卡不受从额外卡组特殊召唤的其他怪兽发动的效果影响"
- effect_type = ACTIVATED_EFFECTS → base = 6.0
- source_filter = EXTRA_DECK_MONSTER → ×0.4
- duration = THIS_TURN → ×0.35
- scope = SELF_ONLY → ×1.0
- excludes_self = True → 无额外乘数（已体现在 source_filter 的"其他怪兽"中）
- value = 6.0 × 0.4 × 0.35 × 1.0 = **0.84**
- 对比：旧版离散枚举 IMMUNE_MONSTER_EFFECTS = 5.0（严重高估）

### G1. 封锁/封禁（LOCK / Floodgate）

判定边界：永续性地（PASSIVE）或持续性地（在场时）禁止双方或对方进行特定操作。区别于 NEGATION（点对点无效某次发动），LOCK 是持续的、不进入连锁的、自动适用的压制效果。

**子类型及基准价值**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| LOCK_SEARCH_DECK | 3.5 | 不能从卡组把卡加入手卡（检索封禁）。如雷王效果①。若为"双方"对称封禁→价值×0.8（对称惩罚） |
| LOCK_SS_FROM_DECK | 3.0 | 不能从卡组特殊召唤 |
| LOCK_SS_FROM_EXTRA | 2.5 | 不能从额外卡组特殊召唤（如"虚无空间"） |
| LOCK_SS_FROM_GY | 2.5 | 不能从墓地特殊召唤 |
| LOCK_SS_FROM_BANISH | 1.5 | 不能从除外区特殊召唤（较少见） |
| LOCK_SPECIFIC_ZONE | 2.0 | 不能使用特定区域（如"不能使用灵摆区"） |
| LOCK_ACTIVATE_SPELL | 2.0 | （P34新增·GAP-1）不能发动魔法卡。粒度比 LOCK_ACTIVATE_SPELL_TRAP 更细——仅封锁魔法卡的发动（含通常/速攻/永续/装备/场地/仪式魔法的发动），不含陷阱卡。常见于「宣言卡的种类：魔法」等三选一封锁场景。若为"双方"对称封禁→价值×0.8 |
| LOCK_ACTIVATE_TRAP | 1.5 | （P34新增·GAP-1）不能发动陷阱卡。粒度最细——仅封锁陷阱卡的发动（含通常/永续/反击陷阱的发动），不含魔法卡。陷阱发动频率低于魔法，base_value 低于 LOCK_ACTIVATE_SPELL。若为"双方"对称封禁→价值×0.8 |
| LOCK_ACTIVATE_SPELL_TRAP | 2.5 | 不能发动魔法·陷阱卡（合并封锁）。价值 = max(LOCK_ACTIVATE_SPELL, LOCK_ACTIVATE_TRAP) × 1.15（合并溢价——两类型同时封禁的战略协同价值，×1.15 而非求和 2.0+1.5=3.5，避免线性叠加的高估）。若效果文本明确写入"魔法·陷阱卡"（中点分隔）→ 使用此合并类型。若文本是"宣言卡的种类（怪兽·魔法·陷阱）"三选一 → 须通过 DECLARATION_CHOICE 机制建模，分别评估三个 LOCK 选项后取 max |
| LOCK_ACTIVATE_MONSTER_EFFECT | 3.0 | 不能发动怪兽效果（如"技能抽取"） |
| LOCK_SUMMON_TYPE | 2.0 | 不能进行特定类型的召唤（如"不能融合召唤"） |
| LOCK_SPECIFIC_ACTION_SEARCH | 3.5 | 封锁特定动作（如"不能用抽卡以外的方法从卡组把卡加入手卡"）。比 LOCK_SEARCH_DECK 范围略窄（抽卡仍可用），价值同上 |
| LOCK_GRAVEYARD_ACTIVATION | 2.0 | 不能发动墓地卡的效果 |
| LOCK_BANISH_ACTIVATION | 1.5 | 不能发动除外区卡的效果 |
| LOCK_DECK_TO_GY | 3.0 | （P31新增·GAP-1）不能从卡组把卡送去墓地（堆墓封锁 / Mill Lock）。如「次元要塞兵器」。堆墓封锁的博弈价值介于 LOCK_SS_FROM_DECK(3.0) 和 LOCK_SS_FROM_EXTRA(2.5) 之间——几乎所有卡组都有某种堆墓需求。若为"双方"对称封禁→价值×0.8（对称惩罚） |
| **NEGATIVE_AURA** | **-2.0~-4.0** | **（P50新增·FIX-1）光环型负面PASSIVE**：只要C在怪兽区存在，对**己方其他怪兽**施加负面约束。与LOCK（限制玩家操作）不同——NEGATIVE_AURA是"在场时向周围辐射的持续性负面"，仅影响C以外的己方怪兽，C自身不受限。典型文本："只要这张卡在怪兽区域存在，其他的自己怪兽不能攻击宣言"。三维建模：(1) **scope_factor**：SELF_OTHER_MONSTERS（×0.70，仅己方其他怪兽）vs ALL_OTHER_MONSTERS（×0.85，双方其他怪兽）vs SELF_ALL_MONSTERS（×0.55，含自身的全场）；(2) **aura_type**：CANNOT_ATTACK（base=-2.5） / CANNOT_ACTIVATE_EFFECT（base=-3.0） / ATK_DEF_REDUCE（base=-1.5） / CANNOT_BE_USED_AS_MATERIAL（base=-2.0）；(3) **duration_factor**：WHILE_ON_FIELD（×0.9，可被去除解除）vs WHILE_IN_MONSTER_ZONE（×0.85，更窄）vs UNCONDITIONAL_PERMANENT（×1.0）。**strategic_mitigation折扣**：若C自身有其他效果可主动解除NEGATIVE_AURA（如C有PASSIVE_CONDITIONAL_SELF_DESTROY→玩家通过去除场地魔法触发C自毁→解除光环），额外提供conditional_negative_removability折扣（×0.7~×0.85，见§3.4.1 P50-FIX-5）。在ICP中作为负值原子参与计分。提取正则：`只要这张卡在(?:怪兽[卡]?区域|场上)(?:表侧表示)?存在.{0,5}其他的自己怪兽不能(.{0,20})` / `只要这张卡在怪兽区域存在.{0,5}其他的自己怪兽不能攻击宣言` |
| **SELF_BEHAVIOR_RESTRICTION** | **-0.5~-2.5** | **（P51新增·ARCH-2·AA）条件性自身行为限制**：当条件不满足时，C自身的行为能力被限制。与NEGATIVE_AURA（影响其他怪兽的光环负面）的关键区别：(1) 此限制作用于**C自身**而非他者；(2) 此限制是**条件性**的——条件满足时自动解除。子类型：(a) **SELF_CANNOT_ATTACK**（base=-1.8）：条件不满足时此卡不能攻击宣言。核心惩罚：失去攻击能力的怪兽从"可攻可守"降级为"只能防守"——但2600ATK作为墙壁仍有价值。(b) **SELF_CANNOT_DIRECT_ATTACK**（base=-0.6）：仅不能直接攻击，仍可攻击怪兽。(c) **SELF_CANNOT_ACTIVATE**（base=-2.5）：不能发动效果——对效果怪兽而言这是最严厉的惩罚。(d) **SELF_CANNOT_BE_USED_AS_MATERIAL**（base=-1.2）：不能作为融合/同调/链接/超量素材。**condition_satisfaction_adjustment**：condition_satisfaction_probability（见§3.4.1 P51扩展）决定"实际有多少时间限制生效"。净扣分=base_value×(1-P(condition_met))。**VUL修正**：当C因不能攻击而成为被动防御墙时：(1) 对手可安全忽视→降低去除优先级→VUL反向修正+0.3（"不易被针对"）；(2) 但若DEF偏低（<2000）→仍易被战破→VUL-0.5（"被忽视≠安全"）。两者取加权。提取正则见PASSIVE_CONDITIONAL_SELF_RESTRICTION触发条件（§2.4 P51-ARCH-2）。在ICP中作为负值原子参与计分（通过§3.4.1设计性负面扩展路径）。影响范围：~120+卡 |

**LOCK 效果的范围修饰符**：

| 范围 | 乘数 | 说明 |
|------|------|------|
| 双方（BOTH） | ×0.80 | 对称封锁，自己也被限制（如雷王"双方不能用..."）→ 对称惩罚 0.80 |
| 仅对方（OPPONENT_ONLY） | ×1.0 | 单向封锁，不受惩罚 |
| 全场（FIELD_WIDE） | ×1.1 | 全场覆盖，无死角 |

**LOCK 效果的持续方式**：

| 持续方式 | 乘数 | 说明 |
|---------|------|------|
| PASSIVE（永续·只要在场） | ×1.0 | 只要卡在场上就持续封锁。可被去除解除 |
| ACTIVE（主动发动后持续） | ×0.85 | 发动后效果持续一段时间（如"直到回合结束"） |

**LOCK 的激活窗口（activation_window·P34新增·GAP-2）**：

部分 LOCK 效果并非"无条件持续封锁"，而是仅在特定时间窗口内生效。框架新增 `activation_window` 字段以区分不同窗口模式，防止将"仅在自己怪兽攻击时封锁"高估为"全回合封锁"：

| activation_window | 乘数 | 说明 |
|-------------------|------|------|
| UNCONDITIONAL | ×1.0 | 无条件全时段封锁（默认）。如"只要这张卡在场上存在，对方不能发动魔法卡"——封锁在回合内任何时点均生效 |
| ATTACK_WINDOW | ×0.35 | （P34新增）仅在自己怪兽攻击时→伤害步骤结束的窗口内封锁。如"自己怪兽攻击的场合，对方直到伤害步骤结束时不能发动XX"——封锁仅在攻击宣言→伤害步骤结束这段时间内有效，对方在主要阶段仍可正常发动。乘数 0.35 = THIS_TURN duration 折扣(0.35)，因为攻击窗口约占回合时长的 35% |
| OPPONENT_TURN_ONLY | ×0.70 | 仅在对方回合生效（如陷阱卡在对方回合发动的LOCK） |
| OWN_TURN_ONLY | ×0.70 | 仅在自己回合生效 |
| BATTLE_PHASE_ONLY | ×0.30 | 仅在战斗阶段生效（窄于 ATTACK_WINDOW，后者含攻击宣言前的准备） |
| MAIN_PHASE_ONLY | ×0.50 | 仅在主要阶段生效 |
| CHAIN_WINDOW | ×0.55 | 仅在连锁处理中生效（如"这个效果的发动时，对方不能发动XX"——仅覆盖当前连锁的处理窗口） |

**activation_window 提取规则**：
- 检测 LOCK 效果文本中是否含时间窗口限定词：
  - "自己怪兽攻击的场合" / "自己怪兽进行战斗的场合" + "直到伤害步骤结束时" → ATTACK_WINDOW
  - "对方回合中" / "只在对方回合" → OPPONENT_TURN_ONLY
  - "自己回合中" / "主要阶段内" → OWN_TURN_ONLY（若含"主要阶段"→ MAIN_PHASE_ONLY）
  - "战斗阶段中" → BATTLE_PHASE_ONLY
  - 无窗口限定词 → UNCONDITIONAL（默认）
- activation_window 与 duration 是两个独立维度：duration 控制封锁的总持续时长（THIS_TURN / WHILE_ON_FIELD / PERMANENT），activation_window 控制在该持续时长内封锁实际生效的时间窗口。两者相乘得到净封锁时长比例
- 例：LOCK_ACTIVATE_MONSTER_EFFECT × duration(THIS_TURN=0.35) × activation_window(ATTACK_WINDOW=0.35) = 3.0 × 0.35 × 0.35 = 0.3675（而非未经窗口修正的 3.0 × 0.35 = 1.05，后者高估约 2.9 倍）

**LOCK 的宣言选择机制（DECLARATION_CHOICE·P34新增·GAP-3）**：

部分 LOCK 效果的封锁对象不是固定的，而是由玩家在发动时"宣言卡的种类"从多个选项中选一个。这种运行时选择机制不能简单地将所有选项的 LOCK 价值求和（会导致严重高估），而应建模为 `max(各选项价值)`：

```
# 宣言选择建模
DECLARATION_CHOICE {
    options: List[(card_type, lock_atom)]  # 每个选项 = (宣言种类, 对应的LOCK原子)
    # 例：宣言"怪兽" → LOCK_ACTIVATE_MONSTER_EFFECT(3.0)
    #     宣言"魔法" → LOCK_ACTIVATE_SPELL(2.0)
    #     宣言"陷阱" → LOCK_ACTIVATE_TRAP(1.5)
    
    selected_value = max(options中每个lock_atom.value, key=lambda x: x)
    # 取最优选项，而非求和
    
    flexibility_bonus = 1.0 + 0.05 × (len(options) - 1)
    # 选项越多越灵活（玩家可根据对方卡组类型选择最优封锁），但加成有上限
    # 3选项 → ×1.10; 2选项 → ×1.05; 1选项 → ×1.0
}

# 本卡（古代的齿车机械）示例：
# 宣言"怪兽" → LOCK_ACTIVATE_MONSTER_EFFECT = 3.0 × activation_window(0.35) × duration(0.35) = 0.3675
# 宣言"魔法" → LOCK_ACTIVATE_SPELL = 2.0 × 0.35 × 0.35 = 0.245
# 宣言"陷阱" → LOCK_ACTIVATE_TRAP = 1.5 × 0.35 × 0.35 = 0.18375
# DECLARATION_CHOICE 最终值 = max(0.3675, 0.245, 0.18375) × flexibility_bonus(1.10) = 0.404
# 对比错误做法（求和）：(0.3675 + 0.245 + 0.18375) = 0.796 — 高估约 2 倍！
```

**宣言选择的正则提取**：
```regex
# 宣言卡的种类（怪兽·魔法·陷阱）
宣言(卡|牌)的种类\(怪兽[·\.]魔法[·\.]陷阱\)
宣言(卡|牌)的种类（怪兽·魔法·陷阱）

# 宣言属性（暗·光·地·水·炎·风）
宣言属性\([^\)]+\)
宣言属性（[^）]+）

# 宣言卡名
宣言1个(卡名|卡片名称)
```

**DECLARATION_CHOICE 与 CHOOSE_ONE_PER_TURN 的区别**：
- CHOOSE_ONE_PER_TURN：频率限制层面的多选一（"1回合1次，从以下效果选择1个发动"）——限制的是效果的发动次数
- DECLARATION_CHOICE：效果内容层面的运行时分支（"宣言卡的种类...宣言的种类的卡不能发动"）——不限制发动次数，但限制每次发动时封锁的实际范围
- 两者可同时存在：若效果同时含"宣言选择"和"1回合1次"频率限制，两者各自独立应用

**LOCK 的触发概率**：
- PASSIVE 类型：触发概率=1.0（只要在场就适用），timing_window_multiplier=1.0，timing_word=N/A
- 不进入连锁（spell_speed=0）→ speed_multiplier 不适用（LOCK 使用独立的持续方式乘数替代）

**LOCK 的费用扣分（对称性惩罚）**：
若 LOCK 为"双方"范围：
- 对 LOCK_SEARCH_DECK → 基础价值 3.5 × 0.80（对称惩罚）= 2.8
- 对 LOCK_SS_FROM_DECK → 基础价值 3.0 × 0.80 = 2.4
- 即对称性惩罚在 ICP 计分中通过范围修饰符的 ×0.80 体现

**LOCK 与 PASSIVE 的关联**：
- trigger_condition == PASSIVE 的效果若包含 LOCK 原子 → 正常计分（LOCK 原子参与 ICP 求和）
- spell_speed = 0（不进入连锁）→ LOCK 不适用 speed_multiplier
- timing_window = 1.0（持续适用，无窗口限制）
- frequency_multiplier 由频率限制决定（通常 NO_RESTRICTION ×2.0，因永续封锁只要卡在场就持续适用）

**LOCK 在 EndBoard 角色中的判定**：
- 若 C 有 LOCK 原子且 trigger_condition == PASSIVE → 自动匹配 R4 (EndBoard)
- LOCK 原子在 role_score 中贡献 +0.5 / 个（作为持续阻抗的量化价值）

**提取规则**（简体中文）：
```regex
# LOCK_SEARCH_DECK
中文: (不能|无法)(用|以).{0,5}(抽卡|抽牌)以外.{0,10}(从卡组|从自己卡组).{0,10}(加入手卡|加手|检索)
      → LOCK_SEARCH_DECK (封锁检索，但不封锁抽卡)
中文: 双方不能从卡组把卡加入手卡
      → LOCK_SEARCH_DECK（范围=双方）
中文: 不能从卡组把卡加入手卡
      → LOCK_SEARCH_DECK（需结合上下文判断"双方"或"仅对方"）

# LOCK_ACTIVATE_SPELL（P34新增·GAP-1：仅魔法封锁）
中文: 宣言魔法.*不能发动      → 先检测"宣言卡的种类"模式→若匹配→DECLARATION_CHOICE，其中魔法选项→LOCK_ACTIVATE_SPELL
中文: 不能发动魔法卡            → LOCK_ACTIVATE_SPELL（范围=OPPONENT_ONLY，若含"双方"→BOTH）
中文: 不能把魔法卡发动          → LOCK_ACTIVATE_SPELL（语义等价）
中文: 魔法卡不能发动            → LOCK_ACTIVATE_SPELL（被动语序变体）

# LOCK_ACTIVATE_TRAP（P34新增·GAP-1：仅陷阱封锁）
中文: 宣言陷阱.*不能发动      → 先检测"宣言卡的种类"模式→DECLARATION_CHOICE，其中陷阱选项→LOCK_ACTIVATE_TRAP
中文: 不能发动陷阱卡            → LOCK_ACTIVATE_TRAP（范围=OPPONENT_ONLY，若含"双方"→BOTH）
中文: 不能把陷阱卡发动          → LOCK_ACTIVATE_TRAP
中文: 陷阱卡不能发动            → LOCK_ACTIVATE_TRAP

# LOCK_ACTIVATE_SPELL_TRAP（魔法·陷阱合并封锁）
中文: 不能发动魔法·陷阱卡        → LOCK_ACTIVATE_SPELL_TRAP（中点分隔，确认为合并封锁）
中文: 不能发动魔法/陷阱卡        → LOCK_ACTIVATE_SPELL_TRAP
中文: 魔法陷阱卡不能发动          → LOCK_ACTIVATE_SPELL_TRAP
# ⚠️ 注意：若文本是"宣言卡的种类（怪兽·魔法·陷阱）"→非合并封锁！→通过DECLARATION_CHOICE机制处理

# LOCK_ACTIVATE_MONSTER_EFFECT（怪兽效果封锁）
中文: 宣言怪兽.*不能发动      → DECLARATION_CHOICE，其中怪兽选项→LOCK_ACTIVATE_MONSTER_EFFECT
中文: 不能发动怪兽效果          → LOCK_ACTIVATE_MONSTER_EFFECT
中文: 不能把怪兽的效果发动      → LOCK_ACTIVATE_MONSTER_EFFECT
中文: 怪兽不能发动              → LOCK_ACTIVATE_MONSTER_EFFECT（需区分"怪兽不能发动效果"vs"怪兽不能召唤"）

# LOCK_DECK_TO_GY（P31新增·GAP-1·GAP-2：卡组送墓封锁）
中文: (不能|无法).{0,30}(从卡组|从自己卡组).{0,20}(送去墓地|送入墓地|送墓|丢到墓地|堆到墓地)
      → LOCK_DECK_TO_GY
# 范围检测（优先于通用 LOCK 提取——先判定是否含"送去墓地/送墓"关键词，避免与 LOCK_SEARCH_DECK 混淆）
中文: 双方不能从卡组把卡送去墓地
      → LOCK_DECK_TO_GY（范围=双方，对称惩罚×0.80）
中文: 不能从卡组把卡送去墓地
      → LOCK_DECK_TO_GY（范围=双方，对称惩罚×0.80，默认 PASSIVE 封锁通常双方均受限）

# 范围检测
中文: 双方不能用      → scope = BOTH_PLAYERS，对称惩罚 ×0.80
中文: 对方不能用      → scope = OPPONENT_ONLY，无惩罚
中文: 不能用（无主语）→ 默认判断：若效果文本含"只要这张卡在"且为 PASSIVE → 通常是 BOTH_PLAYERS（对称封锁）；若为主动触发 → 可能是 OPPONENT_ONLY
```

**LOCK 在 ICP 聚合中的贡献（P34更新·含 activation_window 与 DECLARATION_CHOICE）**：
```
# 若 LOCK 效果含宣言选择（DECLARATION_CHOICE）：
lock_score = max(各选项的 lock_atom.value × scope_modifier × duration_modifier
                 × activation_window_modifier × frequency_multiplier
                 × timing_window_multiplier* × 0.6)
             × flexibility_bonus
# 若 LOCK 效果不含宣言选择（直接封锁）：
lock_score = Σ(lock_atom.value × scope_modifier × duration_modifier
                × activation_window_modifier × frequency_multiplier
                × timing_window_multiplier* × 0.6)
# 其中 lock_atom 涵盖 LOCK_*（全局封锁）和 ATTACK_LOCK_TARGET（单点攻击封锁·P26新增）两种子类型
# *timing_window_multiplier 默认=1.0（PASSIVE 模式持续适用无窗口限制）
#  若 triggered_passive=True（P26新增·I1修复）→ timing_window_multiplier 取触发源的窗口乘数（如 ON_FLIP=0.42）
#  此修正仅对 ATTACK_LOCK_TARGET 等"触发→持续"复合模式锁生效
# activation_window_modifier（P34新增·GAP-2）：UNCONDITIONAL=1.0; ATTACK_WINDOW=0.35; OPPONENT_TURN_ONLY=0.70; 等
# flexibility_bonus（P34新增·GAP-3）：1.0 + 0.05×(n_options - 1)，n_options 为宣言选择中的选项数
```
其中 0.6 为 LOCK 专用缩放系数（高于 PROTECTION 的 0.1 和 FLOATING 的 0.1，因为封锁/压制往往是卡片的核心功能而非辅助属性）。ATTACK_LOCK_TARGET 的贡献由此公式统一计算：单点锁 ×0.6 缩放后 ≈ 0.3~0.5 范围的自然贡献。

---

### G2. 单点攻击封锁（ATTACK_LOCK_TARGET·P26新增·G1修复）

判定边界：对对方场上的**单体怪兽**施加"不能攻击"的持续状态。区别于全局封锁（LOCK_NO_ATTACK，自肃层面限制双方全场攻击）、区别于 RIDER_CANNOT_ATTACK（附着在 SPECIAL_SUMMON 上的负面标记，限制自身召唤的怪兽）、区别于 NEGATE_EFFECT（无效怪兽效果但不封锁攻击）。ATTACK_LOCK_TARGET 是**对外单点压制**——指定对方1只怪兽使其不能攻击，但该怪兽仍可使用效果、可用作素材、可改变表示形式。

**子类型及基准价值**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| ATTACK_LOCK_TARGET | 1.2 | 对场上任意1只对方怪兽施加不能攻击的持续封锁。价值介于软去除 EQUIP_OPPONENT(1.5) 和全局锁 LOCK 之间。比完全去除(DESTROY=2.0)弱——封锁不消灭怪兽，对方仍可将其用作素材、发动效果、改变表示形式。比无效效果(NEGATE_EFFECT=2.5)弱——不封锁怪兽效果发动。比 EQUIP_OPPONENT(1.5)相当——都是"软压制"，压制维度不同（攻击 vs 全场功能） |
| ATTACK_LOCK_TARGET_CONDITIONAL | 0.85 | 攻击封锁附带额外条件（如"只要此卡在场上表侧表示存在"），一旦此卡离场封锁解除。此条件使对手可通过去除此卡来解除封锁，价值 ×0.85 |

**关键属性**：
- `is_targeting: bool`：是否取对象（文本含"指定的"/"作为对象"/"选择"→True）。取对象意味着可被对象抗性规避
- `duration: Enum`：持续时间。WHILE_ON_FIELD（此卡在场期间）→ duration_multiplier=1.0；THIS_TURN → 0.35；PERMANENT → 1.0
- `conditional_on_self_survival: bool`：封锁是否依赖自身在场。若 True → value ×0.85（对手可通过去除此卡解除封锁）
- `scope`：通常为 ANY_MONSTER（场上任意1只怪兽），quality_multiplier = 0.85 × MONSTER_SUB_CONSTRAINT(0.9) = 0.765
- `spell_speed`：取决于触发方式。FLIP触发→spell_speed=1；PASSIVE→spell_speed=0；IGNITION→spell_speed=1
- `source_locations`：{NONE}（无来源概念，效果源自自身在场状态）

**提取规则（简体中文）**：
```regex
# 持续型单体攻击封锁（PASSIVE触发）
中文: (只要|若)这张卡在场上(表侧表示)?存在.{0,20}指定的.{0,10}怪兽(永续)?不能攻击
      → ATTACK_LOCK_TARGET, duration=WHILE_ON_FIELD, conditional_on_self_survival=True
中文: (只要|若)这张卡在场上(表侧表示)?存在.{0,20}(选择|指定|选).{0,10}怪兽.{0,10}不能攻击
      → ATTACK_LOCK_TARGET, duration=WHILE_ON_FIELD, conditional_on_self_survival=True
中文: 这张卡场上存在的时候.{0,20}(指定|选择)的?\d只怪兽(永续)?不能攻击
      → ATTACK_LOCK_TARGET, duration=WHILE_ON_FIELD, conditional_on_self_survival=True  # P26扩展：匹配"这张卡场上存在的时候"语序变体（如暗眼幻想师）

# 反转触发→持续单体攻击封锁（FLIP触发）
中文: 反转[：:].{0,20}(指定|选择)的?\d只怪兽(永续)?不能攻击
      → ATTACK_LOCK_TARGET, trigger_condition=ON_FLIP, duration=WHILE_ON_FIELD, conditional_on_self_survival=True

# 开场即持续（PASSIVE）
中文: 这张卡在怪兽区域存在.{0,20}(对方|对手)场上.{0,20}怪兽不能攻击
      → ATTACK_LOCK_TARGET, trigger_condition=PASSIVE, duration=WHILE_ON_FIELD

# 装备/附着型（装备卡给装备怪兽附加不能攻击）
中文: (装备怪兽|那只怪兽)不能攻击
      → 检查是否为装备/吸收效果上下文 → 若是 → ATTACK_LOCK_TARGET
```

**与 RIDER_CANNOT_ATTACK 的区分（关键）**：

| 维度 | RIDER_CANNOT_ATTACK | ATTACK_LOCK_TARGET（新增） |
|------|---------------------|------------------------------|
| 附着对象 | SPECIAL_SUMMON 原子 | 独立原子 |
| 语义方向 | 对内（限制召唤出的自身） | 对外（对对方怪兽施压） |
| 作用范围 | 特定的 SS 产物 | 场上任意怪兽 |
| 取对象 | 不涉及 | 是（文本含"指定的"→True） |
| 持续性 | 取决于 SS 原子上下文 | WHILE_ON_FIELD（随此卡在场持续） |
| 解除条件 | 离场等 Rider 触发条件 | 此卡离场或变为里侧 |
| value | -0.5（负面骑手） | +1.2（正面对外压制） |

**ATTACK_LOCK_TARGET 在 ICP 聚合中的贡献**：
```
attk_lock_score = lock_atom.value(1.2 or 0.85)
    × quality_multiplier (典型: ANY_MONSTER→0.85 × MONSTER_SUB_CONSTRAINT→0.9 = 0.765)
    × source_location_multiplier (NONE→1.0)
    × speed_multiplier (取决于触发模式)
    × timing_window_multiplier (ON_FLIP→0.42, PASSIVE→1.0, IGNITION→1.0)
    × timing_word_multiplier (FLIP硬编码IF→1.0)
    × frequency_multiplier (FLIP怪兽自动修正→×1.5)
    × symmetry_multiplier (单向效果→1.0)
    × duration_multiplier (WHILE_ON_FIELD→1.0)
```

**在 MAT OBB 中的处理**：
- 若对手卡组核心怪兽需要攻击才能发挥价值（如高ATK打手）→ ATTACK_LOCK_TARGET 计入 OBB
- 若对手怪兽有对象抗性 → ATTACK_LOCK_TARGET 的 is_targeting=True 导致效果被无效
- 若对手可通过去除自身解除封锁 → conditional_on_self_survival=True → OBB 折扣

**示例（暗眼幻想师）**：
- 触发：ON_FLIP → timing_window=0.42
- 效果：ATTACK_LOCK_TARGET(1.2) × quality(0.765) × speed(1.0) × timing_window(0.42) × timing_word(1.0) × frequency(1.5) × symmetry(1.0) = 0.578
- 贡献到 ICP 中（经 0.6×LOCK缩放）：0.578 × 0.6 = 0.347

---

##### S. 代破（DESTROY_SUBSTITUTE）

判定边界：效果文本含"可以作为代替"+"取除"/"送去墓地"/"除外"/"解放"等消费性动作，换取一次不被破坏。**不是"免疫破坏"（PROTECTION），也不是"ON_DESTROYED 触发效果"**——代破是资源消耗型的条件性保护，不进入连锁（spell_speed=0），自动适用。

> **P47-FIX-3·"解放"关键词补充**：代破正则新增"解放"动作覆盖——使用"解放"（Tribute/Release）作为代破手段的卡片不罕见（如巳剑之尊系列三张下级怪兽均使用"把场上的这张卡解放"作为代破手段）。"解放"与"送去墓地"在此场景下结果等价（卡离场进入墓地），但规则处理上有细微差异——"解放"不能被"不能送去墓地"的效果阻止，但能被"不能解放"的效果阻止。框架将"解放"归入DESTROY_SUBSTITUTE_TRIBUTE_SELF子类型（base_value=1.0，等同SEND_SELF），并在规则层面的免疫差异建模中独立处理（见VUL修正）。

子类型及基准价值：

| 子类型 | 价值（每1次） | 说明 |
|--------|-------------|------|
| DESTROY_SUBSTITUTE_DETACH | 1.5 | 取除1个超量素材代替破坏 |
| DESTROY_SUBSTITUTE_SEND_SELF | 1.0 | 自身送墓代替破坏 |
| DESTROY_SUBSTITUTE_TRIBUTE_SELF | 1.0 | **P47新增·FIX-3**：自身解放代替破坏。使用"解放"（Tribute）而非"送去墓地"作为代破的执行动作。虽然结果等价（卡进入墓地），但解放是特定游戏术语，有独立的免疫/反制交互（不能被"不能送去墓地"阻止，但能被"不能解放"阻止）。base_value=1.0（等同SEND_SELF）。提取正则见下方 |
| DESTROY_SUBSTITUTE_BANISH_SELF | 1.2 | 自身除外代替破坏 |
| DESTROY_SUBSTITUTE_DESTROY_OTHER | 1.3 | 破坏自己场上其他卡代替 |
| DESTROY_SUBSTITUTE_DISCARD | 1.4 | 丢弃手卡代替破坏 |

提取规则（简体中文）：
```regex
(可以|能)(把|将)这张卡(\d+)个超量素材取除(作为代替|代替)  → DESTROY_SUBSTITUTE_DETACH
(可以|能)作为代替(把|将)这张卡(\d+)个超量素材取除         → DESTROY_SUBSTITUTE_DETACH
(可以|能)(作为代替|代替)(把|将)这张卡送去墓地              → DESTROY_SUBSTITUTE_SEND_SELF
(可以|能)(作为代替|代替)(把|将)(场上|自己场上)的这张卡解放  → DESTROY_SUBSTITUTE_TRIBUTE_SELF  # P47新增·FIX-3：解放型代破。source_locations={FIELD}。提取后(1) trigger_condition=PASSIVE_SUBSTITUTE；(2) spell_speed强制=0；(3) scope解析联动（见下方四层scope模型）
(可以|能)(作为代替|代替)(把|将)这张卡解放                  → DESTROY_SUBSTITUTE_TRIBUTE_SELF  # 无位置描述的兼容格式，source_locations默认={FIELD}
(可以|能)(作为代替|代替)(把|将)(手卡·墓地|手卡|墓地|场上|自己场上)的这张卡除外 → DESTROY_SUBSTITUTE_BANISH_SELF（**P25修复·GAP-1**：扩展正则以容纳来源位置描述。提取 source_locations 从匹配组："手卡·墓地"→{HAND, GY}；"手卡"→{HAND}；"墓地"→{GY}；"场上"/"自己场上"→{FIELD}；无位置描述→{FIELD}（默认场上的卡被破坏时代破））
(可以|能)(作为代替|代替)(把|将)这张卡除外                  → DESTROY_SUBSTITUTE_BANISH_SELF（无位置描述的兼容旧格式，source_locations 默认={FIELD}）
(可以|能)(作为代替|代替)(把|将)(自己场上)的?.*破坏          → DESTROY_SUBSTITUTE_DESTROY_OTHER
```

**代破的 source_locations 建模（P25新增·GAP-2修复）**：
代破原子新增 `source_locations: Set[Enum]` 字段，记录代破动作的发生来源（而非代破的保护范围——保护范围由 scope 控制）：
- `source_locations = {FIELD}`：代破从场上执行（如自身送墓、取除素材、破坏场上其他卡）。默认值
- `source_locations = {HAND}`：代破从手卡执行（如"把手卡的这张卡除外作为代替"）。手卡代破具有信息不对称优势——对手不知道此卡在手中有代破能力
- `source_locations = {GY}`：代破从墓地执行（如"把墓地的这张卡除外作为代替"）
- `source_locations = {HAND, GY}`：复合来源（如"把手卡·墓地的这张卡除外作为代替"）

代破的 source_locations 对价值的影响（**P25新增·ISSUE-1/ISSUE-5修复**）：
```
source_location_multiplier_destroy_sub = 1.0  # 默认基准（场上代破）
if source_locations == {HAND}: multiplier = 1.30  # 手牌代破惊喜溢价（对手不可见，信息不对称）
if source_locations == {GY}: multiplier = 0.90     # 墓地代破略微打折（对手看不到但无需保持存活）
if source_locations == {HAND, GY}: multiplier = 0.4×1.30 + 0.6×0.90 = 1.06  # 复合来源概率加权
if source_locations == {FIELD}: multiplier = 1.0   # 场上代破（默认，最标准）
```
理由：手卡代破在对手不知情时突然发动，具有"惊喜性"——对手计算斩杀线时无法预判此代破，这在实际对战中是实质优势。手卡代破比场上/墓地代破更难被对手提前规划应对。

**代破的 scope 提取联动（P25新增·GAP-3/ISSUE-2修复·P47增强·FIX-4）**：
代破正则匹配后，需进一步解析保护范围的限定条件并映射为 scopes_groups：
1. 默认 scope = SELF_ONLY（保护自身）
2. 若文本含"自己场上的怪兽"且无其他限定 → scope = SELF_AND_OWN_MONSTERS（保护自己场上全部怪兽）
3. 若文本含"自己场上的[种族/属性/卡种]怪兽"（如"自己场上的不死族怪兽"）→ scope 映射为 `ScopeGroup([ScopeCondition(RACE, "不死族"), ScopeCondition(CONTROL, "OWN")])`
4. 若文本含"[字段X]怪兽" → scope 映射为 `ScopeGroup([ScopeCondition(ARCHETYPE, "字段X"), ScopeCondition(CONTROL, "OWN")])`
5. 复合条件（如种族+控制权）→ 使用 ScopeGroup 的 AND 语义（所有条件必须同时满足）
6. **P47新增·FIX-4·四层复合scope模型**：当文本含"自己场上的其他的[种族]族怪兽"（如巳剑之尊麁正效果②："自己场上的其他的爬虫类族怪兽"）→ scope包含以下四层约束：
   - RACE:"爬虫类族" → quality ×0.80（单种族约束，约15~20%怪兽池）
   - CONTROL:"OWN" → quality ×0.90（控制权约束，己方场上，约50%怪兽）
   - self_excluded:True → quality ×0.92（"其他的"排除C自身，减少1个候选项）
   - CARD_TYPE:"MONSTER" → quality ×0.90（"怪兽"隐式约束——保护仅限于怪兽而非魔陷。场上被破坏的也可能是魔陷，代破不保护它们）
   - AND 复合惩罚 → ×0.90（四层AND复合的额外门槛）
   - **合成 quality_multiplier ≈ 0.80 × 0.90 × 0.92 × 0.90 × 0.90 = 0.537 → 保守取 0.50~0.55**
   - 旧版仅建模两层（RACE+OWN）→ quality = 0.80×0.90×0.85² = 0.578 → 高估约7~15%
7. 提取规则扩展：检测"自己场上的其他的"前缀 → (a) 标记 CONTROL:OWN；(b) 标记 self_excluded=True；(c) 检测"怪兽" → 标记 CARD_TYPE:MONSTER（区分于魔陷保护）。"其他的"后的种族/属性限定按原有规则处理

代破效果的关键属性：
- `spell_speed = 0`（不进入连锁）——**强制覆盖** ON_DESTROYED 的白名单推演
- `trigger_condition = PASSIVE_SUBSTITUTE`（**P47新增·FIX-2**：代破效果专用枚举，区别于ON_DESTROYED触发式枚举和PASSIVE传统永续枚举）
- `frequency_restriction = RESOURCE_BOUNDED`：可用次数 = floor(素材数/每次消耗)。默认 max_uses = 2
- `frequency_multiplier = 1.0 + 0.3 × (max_uses - 1)`（2次→×1.3，上限×2.0）。**P47新增·FIX-6**：若卡的频率声明为HARD_OPT_PER_EFFECT（如"这个卡名的①②的效果1回合各能使用1次"），代破的frequency_multiplier受HARD_OPT_PER_EFFECT约束，取min(RESOURCE_BOUNDED, HARD_OPT_PER_EFFECT对应乘数)。即HARD_OPT_PER_EFFECT → min(1.3, 1.0) = 1.0（每回合最多1次，无论RESOURCE_BOUNDED理论上有多少次可用）。详见§2.5频率限制min聚合规则
- `timing_window = 1.0`（自动适用，无需触发窗口）
- `scope` 默认 = SELF_ONLY。**P25增强·GAP-3修复·P47增强**：代破提取后联动 scopes 解析——若文本含"自己场上的[种族]怪兽"（如"自己场上的不死族怪兽被战斗·效果破坏的场合"），则 scope 映射按四层复合模型计算；若含"自己场上的[字段]怪兽"则同理；若仅含"自己场上的怪兽"（无种族/字段限定）则 scope=SELF_AND_OWN_MONSTERS。保护范围的窄化使代破的实际贡献应做折扣：种族限定 + self_excluded + MONSTER四层 → quality≈0.50~0.55；字段限定四层 → quality≈0.42~0.48；SELF_ONLY → ×1.0；SELF_AND_OWN_MONSTERS → ×0.7（宽但需场上还有己方怪兽）
- `source_locations: Set[Enum]`（**P25新增**）：记录代破动作的来源位置，影响代破价值乘数（见下方 `source_location_multiplier_destroy_sub`）

代破的适用场景：默认覆盖战斗破坏+效果破坏（除非文本明确指定仅某一类）。

**代破效果的 ICP 聚合（P25增强·ISSUE-1/ISSUE-5修复）**：
```
destroy_substitute_score = Σ(dest_sub_atom.value × source_location_multiplier_destroy_sub × max_uses_ratio × frequency_multiplier × 0.15)
```
- `source_location_multiplier_destroy_sub`：代破来源位置乘数（见上方 source_locations 建模）。手卡代破 ×1.30（惊喜溢价），墓地代破 ×0.90，场上代破 ×1.0，复合来源取概率加权
- `max_uses_ratio = min(max_uses, 3) / 3`
- `0.15` 为代破专用缩放系数（介于 PROTECTION 0.1 和 LOCK 0.6 之间）
- PASSIVE 类型的代破效果使用此独立路径，不适用 speed_multiplier 和 timing_window_multiplier

**代破在 EndBoard 角色中的判定**（§5.5）：若 C 有 DESTROY_SUBSTITUTE 原子 → 视为"软阻抗"，role_score 附加 +0.5。

**代破在 DB（§6.1）中的贡献**：代破对破坏类去除提供 bypass_value = 1.0。非破坏类去除不受影响。

**代破在 VUL（§6.3）中的修正**：代破对破坏类去除使 threat ×0.5，对非破坏类不变。

---

##### U. 祭品数量增益（TRIBUTE_SUBSTITUTE_DOUBLE·P24新增·G11）

判定边界：该卡自身带有"用于上级召唤时作为2只（或N只）解放"的被动增益能力。这不是主动发动的效果，而是该卡固有的召唤便利性属性——类似于 is_tuner 之于同调召唤，此属性使该卡在上级召唤场景中具有"倍化祭品"的价值。

| 子类型 | 价值 | 说明 |
|--------|------|------|
| TRIBUTE_SUBSTITUTE_DOUBLE | 1.2 | 自身可作为2只的数量解放（默认值，适用于"可以作为2只的数量解放"模式） |
| TRIBUTE_SUBSTITUTE_TRIPLE | 1.8 | 自身可作为3只的数量解放（如"这张卡可以作为3只的数量解放"——极为罕见） |
| TRIBUTE_SUBSTITUTE_DYNAMIC | 0.7×N | 自身可作为N只解放（N从文本提取）。默认 N=2 |

**特性**：
- `spell_speed = 0`（不进入连锁，自动适用的规则属性）
- `trigger_condition = USE_FACILITATION`（不触发，不发动，是卡牌自身的被动增益规则）
- `frequency_multiplier = 1.0`（无"次数"概念——只要此卡在场且被用于上级召唤，该增益始终适用）
- `timing_window = 1.0`（持续适用，无需触发窗口）
- `timing_word = N/A`
- `quality_multiplier = 1.0`（无范围约束，仅作用于自身）

**TRIBUTE_SUBSTITUTE_DOUBLE 的 ICP 聚合**：
```
tribute_multiplier_score = base_value × 0.15 × discount_factor
```
- `0.15` 为被动增益专用缩放系数
- `discount_factor`：若 D 中存在 ≥3 张需要祭品的上级怪兽（Lv5+）→ 1.0；若 D 中仅 1~2 张 → 0.6；若 D 中无上级怪兽 → 0.2（"双祭品"无人利用，基本是闲置属性）
- **条件激活 discount**：若该卡有效果可将自身特召上场（如 SS_SELF_FROM_HAND），则 discount_factor ×1.5（自跳上场后被用作祭品的实际可行性显著提高）

**在 tribute_ease 中的贡献**（§4.1.1·G14扩展）：
- 此卡的 TRIBUTE_SUBSTITUTE_DOUBLE 属性在 `tribute_ease` 公式中被扫描，为 D 中上级怪兽提供"等价祭品供给"修正
- 若此卡有效果可特召自身 → 有效等价祭品 = N（自身可作为N只解放）
- 若此卡无自身特召手段需占用通召 → 有效等价祭品 = N × 0.5

**与 COST_TRIBUTE 的关系澄清**：
- COST_TRIBUTE（-2.0）是费用的扣除——"解放自己场上1只怪兽作为费用"
- TRIBUTE_SUBSTITUTE_DOUBLE（+1.2）是正收益——"自身被用作素材时等效于提供更多祭品价值"
- 两者是互补关系：COST_TRIBUTE 是这卡的某个效果发动时支付"解放"的费用（扣分），TRIBUTE_SUBSTITUTE_DOUBLE 是这卡自身出场后被别人用于上级召唤时的增益（加分）

##### V. 素材角色灵活性（MATERIAL_ROLE_FLEX·P27新增·GAP-2修复）

判定边界：该卡在同调召唤（或其他召唤方式）时，可以临时改变其素材角色属性（如从 Tuner 变为 non-Tuner、从龙族变为任意种族等）。这不是主动发动的效果，而是该卡固有的召唤便利性属性——使一个 Tuner 怪兽获得"可充当非调整素材"的第二身份，大幅提升同调展开灵活度。

| 子类型 | 价值 | 说明 |
|--------|------|------|
| MATERIAL_ROLE_FLEX_TUNER_SWITCH | 1.3 | 自身作为同调素材时可当作非调整怪兽使用（从Tuner→non-Tuner切换）。默认值，适用于"可以把这张卡当作调整以外的怪兽使用"模式 |
| MATERIAL_ROLE_FLEX_TUNER_TO_TUNER | 1.0 | 非调整怪兽可当作调整使用（反向切换，极罕见但仍存在）。价值低于正向切换，因为非调整怪兽数量远多于调整，"再多一只调整"的价值通常低于"多一只非调整" |
| MATERIAL_ROLE_FLEX_ATTRIBUTE_SWITCH | 0.8 | 当作任意属性素材使用（如"可以当作任意属性怪兽使用"） |
| MATERIAL_ROLE_FLEX_RACE_SWITCH | 0.7 | 当作任意种族素材使用 |

**特性**：
- `spell_speed = 0`（不进入连锁，自动适用的规则属性）
- `trigger_condition = USE_FACILITATION`（子类型B：素材角色翻转）
- `frequency_multiplier = 1.0`（无"次数"概念——只要此卡在场且被用于同调召唤，该增益始终适用）
- `timing_window = 1.0`（持续适用，无需触发窗口。玩家主动控制同调召唤的时机，近似可主动触发修正 ×1.5，但因该增益是"被动适用"（不是玩家主动选发），实际不适用主动触发修正）
- `timing_word = N/A`
- `quality_multiplier = 1.0`（无范围约束，仅作用于自身）
- `is_self = True`（仅作用于自身，不改变其他怪兽的素材角色）

**MATERIAL_ROLE_FLEX 的 ICP 聚合**：
```
role_flex_icp = base_value × 1.0（频率） × 1.0（timing_window） × 1.0（quality） = base_value
```

**在 ISD 中的影响**：
- 此卡作为 Tuner 被 ISD 计入时，同时也可计入非调整素材池——等效于"1张卡提供2种素材角色"
- 在 find_synchro_combinations(target_level, D) 中（§9.5）：
  - Tuner 池中的此卡同时出现在 non_tuner_pool 中（作为等效非调整）
  - 当同调目标所需非调整素材不足时，此卡的"双身份"可缓解缺非调整的瓶颈
  - 例：目标 L7 同调需要 Tuner(1) + non-Tuner(6)，但 D 中仅有 Tuner(C) 和若干 L4 non-Tuner → 无 L6 non-Tuner 时，此卡作为 non-Tuner + L4 仍无法出 L7。但当 Tuner(C)=L3, non-Tuner(D)=L4 时，此卡可充当 L3 non-Tuner 或 L3 Tuner，提供额外的组合路径
- 在 SYN 维度的 trait_synergy 中：
  - 此属性为 D 中所有同调怪兽提供 +0.2 协同分（"Tuner可当非调整"=素材灵活性加成）
  - 对于依赖精确等级 matching 的同调卡组（如"等级8 同调"需要 Tuner(3)+non-Tuner(5)），此属性可显著降低卡手率

**与其他原子类型的关系**：
- 与 TRIBUTE_SUBSTITUTE_DOUBLE 并列：两者都是 USE_FACILITATION 的映射原子，但作用于不同召唤方式（上级 vs 同调）
- 与 USE_RESTRICTION 互为镜像：USE_RESTRICTION 是"不能作为XX素材"（负），MATERIAL_ROLE_FLEX 是"可当作YY素材使用"（正）
- 与 COST_TRIBUTE / COST_SYNCHRO_MATERIAL 无关：MATERIAL_ROLE_FLEX 不是费用扣除，而是被动增益

**提取正则（简体中文）**：
```regex
(可以)?(把自己场上的)?(这张卡|此卡)(作为同调素材|在同调召唤)(的场合)?，(可以)?(把这张卡|此卡)?当作调整(以外)?的怪兽使用
(可以)?当作(调整|非调整)怪兽(使用|作为素材)
```

**示例（娱乐伙伴 时事秀舞者 效果②）**：
- base_value = 1.2（可作为2只解放）
- D 中假设有 2 张 Lv5+ 上级怪兽 → discount_factor = 0.6
- 该卡有效果①（SS_SELF_FROM_HAND 自身特召）→ discount_factor ×1.5 = 0.9
- tribute_multiplier_score = 1.2 × 0.15 × 0.9 = 0.162

---

##### W. 卡名变更（NAME_CHANGE·P34新增·GAP-4·CRITICAL）

判定边界：效果主动改变自身（或场上其他卡）的卡名，使其在效果持续期间被视为另一张卡名。区别于 NAME_TREATED_AS_SPECIFIC_CARD（非效果性规则声明，spell_speed=0，永久生效），NAME_CHANGE 是**主动发动的效果**（spell_speed≥1，有时限，可被无效）。区别于 NAME_TREATED_AS_ARCHETYPE（字段级别的规则声明）。

卡名变更的战略价值维度：

| 价值维度 | 说明 | 量化方式 |
|---------|------|---------|
| 自我协同 | 变成另一张「字段内」卡后，可触发依赖该卡名的效果（如检索、苏生） | SYN 维度中为该卡增加依赖目标卡名的协同路径 |
| 字段内灵活性 | 在字段内可充当任意成员的名字，增加 COMBO 弹性 | base_value × 1.2（字段内灵活溢价） |
| HARD_OPT 绕过 | 若有效果限定"「XX」的效果1回合只能使用1次"，变名后可绕过（因变为不同的卡名） | +0.8 战略溢价 |
| 同名卡规避 | 规避"同名卡只能有1张在场"等限制 | +0.5 |
| 素材适配 | 作为需要特定卡名的召唤素材（如同调/超量/融合/链接） | ISD 中提供等效素材供给 |

**子类型及基准价值**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| NAME_CHANGE_ARCHETYPE | 1.0 | 变更为同字段内任意卡名（如本卡「古代的齿车机械」→宣言1个「零件」怪兽卡名）。范围限定于自身所属字段内，灵活性中等。base_value=1.0 反映"字段内变形"的基础战略价值 |
| NAME_CHANGE_ANY | 1.5 | 变更为任意卡名（不限字段，全卡池可选）。极度灵活——可变成任何需要的卡名用于检索/素材/协同。如"No.26 次元孔路 章鱼航路"等可宣言任意卡名的效果 |
| NAME_CHANGE_EXACT | 0.8 | 变更为指定卡名（如"这张卡当作「青眼白龙」使用"——只能变为固定卡名，无选择余地）。最窄范围，战略灵活性最低 |
| NAME_CHANGE_COPY | 1.3 | 复制场上/墓地某卡的卡名（来源可控性更高——玩家选择复制哪张卡的名字）。如"这张卡的卡名当作和场上的1只怪兽相同卡名使用" |
| NAME_CHANGE_UNTIL_END_PHASE | 见duration | 临时变名（直到结束阶段/回合结束）。value = 对应子类型的 base_value × duration_multiplier(0.4) |
| NAME_CHANGE_THIS_TURN | 见duration | 本回合内变名。value = 对应子类型的 base_value × duration_multiplier(0.35) |
| NAME_CHANGE_PERMANENT | 2.0 | 永久变名（极罕见——效果结算后永续维持新卡名）。因为永久变更的战略影响最大（可被持续检索、作为永久素材替代）。若含"这张卡的卡名当作「XX」使用"且无时间限制关键词 → 可能是 NAME_TREATED_AS_SPECIFIC_CARD（规则声明）而非 NAME_CHANGE（主动效果），需消歧判断 |

**关键属性**：
- `spell_speed`：取决于触发方式。IGNITION 触发 → spell_speed=1；ON_SUMMON 触发 → spell_speed=1；若文本含"对方回合也能发动" → spell_speed=2
- `duration`：UNTIL_END_PHASE（直到结束阶段）→ duration_modifier=0.4；THIS_TURN → 0.35；PERMANENT → 1.0
- `scope`：限定可变名的范围。ARCHETYPE("零件") → quality_multiplier=0.30（仅限字段内卡名，极窄）；EXACT_NAME("青眼白龙") → 0.60（仅1个卡名）；ANY → 1.0（全卡池）
- `is_self`：True（默认，自身变名）或 False（改变其他卡的卡名——极为罕见）
- `declaration_choice`：若变名需要"宣言1个卡名"→ 标记 declaration_choice=True，灵活性加分（见下文宣言选择联动）

**NAME_CHANGE 与宣言选择（DECLARATION_CHOICE）联动**：
当 NAME_CHANGE 效果含"宣言1个「字段」怪兽的卡名"时：
- 在 ScopeCondition 中设置 scope=ARCHETYPE("零件")，quality_multiplier=0.30（字段内选择空间）
- 宣言选择灵活性加分：若字段内有 N 个不同卡名的怪兽 → flexibility_bonus = 1.0 + 0.03 × min(N-1, 5)（每个额外选项提供 3% 灵活度加成，上限 5 个额外选项 = +15%）
- 例：零件字段有 6 个不同卡名怪兽 → flexibility_bonus = 1.0 + 0.03 × min(5, 5) = 1.15

**NAME_CHANGE 与 HARD_OPT 绕过的战略价值（P34新增·GAP-5）**：
若变为不同的卡名，该回合内原卡名的 HARD_OPT 限制对变名后的此卡不再适用（因为卡名已经变了）。此绕过的战略价值取决于该卡是否有其他效果受 HARD_OPT 限制：
- 若此卡仅有 NAME_CHANGE 一个效果 → 绕过价值 = 0（变名本身不受 HARD_OPT 限制，无利益）
- 若此卡有其他效果（如效果①封锁）且全卡有 HARD_OPT_CARDNAME 限制 → 变名后可用另一张同名 copy 再次发动效果①（因为卡名变了，同名限制不再触发）→ 绕过价值 = 0.8
- 注入 SYN 维度：若 D 中有其他卡名可配合变名后的新卡名（如零件字段的检索卡可检索变名后的此卡），则 NAME_CHANGE 的 SYN 价值额外 +0.3

**提取规则（简体中文）**：
```regex
# NAME_CHANGE_ARCHETYPE（字段内变名）
中文: 宣言1个「([^」]+)」怪兽的卡名才能发动。直到结束阶段，这张卡当作和宣言的卡同名卡使用
      → NAME_CHANGE_ARCHETYPE, scope=ARCHETYPE("字段名"), duration=UNTIL_END_PHASE, declaration_choice=True

# NAME_CHANGE_ANY（任意卡名）
中文: 宣言1个卡名才能发动。这张卡当作和宣言的卡同名卡使用
      → NAME_CHANGE_ANY, scope=ANY, declaration_choice=True

# NAME_CHANGE_COPY（复制卡名）
中文: (这张卡的)?卡名(直到|在).{0,10}当作和(场上|墓地)的1只怪兽相同卡名使用
      → NAME_CHANGE_COPY, scope=ANY（实际受来源约束，但可选择性复制不同卡）

# NAME_CHANGE_EXACT（指定卡名）
中文: (这张卡的)?卡名当作「([^」]+)」使用（且效果文本含"发动"关键词或有时限）
      → NAME_CHANGE_EXACT（需区分 NAME_TREATED_AS_SPECIFIC_CARD——后者无"发动"关键词、无时间限制、非效果性规则声明）

# 持续时间提取
中文: 直到结束阶段      → duration=UNTIL_END_PHASE, duration_modifier=0.4
中文: 直到回合结束      → duration=UNTIL_END_PHASE, duration_modifier=0.4
中文: 这个回合          → duration=THIS_TURN, duration_modifier=0.35
中文: （无时间关键词）   → 检查是否为规则声明——若是→NAME_TREATED_AS_SPECIFIC_CARD；若是效果→默认UNTIL_END_PHASE
```

**NAME_CHANGE 在 ICP 聚合中的贡献**：
```
name_change_score = name_change_atom.value
    × quality_multiplier（scope 范围乘数——字段限定→0.30; 精确卡名→0.60; 任意→1.0）
    × duration_modifier（UNTIL_END_PHASE→0.4; THIS_TURN→0.35; PERMANENT→1.0）
    × speed_multiplier（spell_speed=1→1.0; spell_speed=2→1.3）
    × timing_window_multiplier（IGNITION→1.0; ON_SUMMON→1.0×可主动触发修正1.5=1.5）
    × timing_word_multiplier
    × frequency_multiplier
    × flexibility_bonus（若有宣言选择→1.0+0.03×min(N-1,5); 否则1.0）
    × 0.25（NAME_CHANGE 专用缩放系数——卡名变更是辅助性效果，通常不是卡片的核心功能，缩放系数介于 PROTECTION(0.1) 和 LOCK(0.6) 之间）
```

**示例（古代的齿车机械 效果②）**：
```
NAME_CHANGE_ARCHETYPE base_value = 1.0
quality_multiplier = ARCHETYPE("零件") = 0.30
duration_modifier = UNTIL_END_PHASE = 0.4
speed_multiplier = spell_speed=1 → 1.0
timing_window_multiplier = IGNITION → 1.0 × 可主动触发修正 1.5 = 1.5
timing_word_multiplier = 1.0（起动效果无"时/场合"）
frequency_multiplier = SOFT_OPT → ×1.5
flexibility_bonus = 假定零件字段有6个怪兽 → 1.0 + 0.03×5 = 1.15
name_change_score = 1.0 × 0.30 × 0.4 × 1.0 × 1.5 × 1.0 × 1.5 × 1.15 × 0.25 = 0.078

# 低估了吗？NAME_CHANGE 的主要价值不在 ICP 自身，而在 SYN 协同路径中：
# 变名后此卡可被零件字段的检索卡（如"零件补充"等）检索，也可作为需要特定零件卡名的素材
# SYN 中的隐式协同贡献 ≈ 0.15~0.25（取决于 D 中零件字段协同卡的密度）
# 总贡献（ICP + SYN）≈ 0.078 + 0.20 = 0.278 ——这才是 NAME_CHANGE 的真实价值区间
```

**NAME_CHANGE 在 SYN 维度中的隐式协同**：
- 变名后，此卡可触发 D 中依赖特定零件卡名效果（如"自己场上有「绿色零件」存在的场合"的条件满足）
- 变名后，此卡可作为需要该卡名作为素材的同调/超量/融合/链接召唤的条件满足者
- 在 trait_synergy 中：此卡为 D 中所有"提及零件字段卡名"的效果提供 +0.1×(字段内卡名数) 的协同分

**NAME_CHANGE 与 NAME_TREATED_AS_SPECIFIC_CARD 的消歧判断**：
| 维度 | NAME_CHANGE（主动效果） | NAME_TREATED_AS_SPECIFIC_CARD（规则声明） |
|------|------------------------|----------------------------------------|
| spell_speed | ≥1（进入连锁） | 0（不进入连锁） |
| 可否被无效 | 可（能被效果无效化） | 不可（规则，不能被无效化） |
| 时限 | 通常有（"直到结束阶段"） | 永久（"只要在场上存在"） |
| 文本特征 | 含"发动"关键词 | 无"发动"关键词，含"规则上"或"当作" |
| 提取优先级 | 先检查是否含"发动"→若是→NAME_CHANGE；否则→NAME_TREATED_AS_SPECIFIC_CARD | |
| 对 SEARCH_ACC 影响 | 临时（仅在变名期间可被检索） | 永久（始终可被检索） |

---

##### Y. 反制免疫（ANTI_CHAIN·P45新增·GAP-8修复）

判定边界：效果文本声明"不能对应（这张卡/这个效果/自己魔法·陷阱卡）的发动把（魔法·陷阱·怪兽的）效果发动"——即对手不能连锁。这不是传统LOCK（不能用卡），也不是传统PROTECTION（不受效果影响），而是**反制免疫**——对手无法在连锁上响应。

**子类型及基准价值**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| ANTI_CHAIN_SELF_EFFECT | 2.5 | 仅该效果自身的发动不能被连锁（如"不能对应这个效果的发动把魔法·陷阱·怪兽的效果发动"）。单效果级别免疫，base=2.5（反射手坑/反制手段的价值） |
| ANTI_CHAIN_SELF_CARD | 3.0 | 这张卡的全部效果发动不能被连锁（如反击陷阱"不能对应这张卡的发动..."）。卡级别免疫，base=3.0 |
| ANTI_CHAIN_GLOBAL_ST | 3.5 | 自己全部的魔法·陷阱卡效果的发动不能被连锁（如"这个回合，对方不能对应自己的魔法·陷阱卡的效果的发动把魔法·陷阱·怪兽的效果发动"）。全局魔陷免疫，base=3.5 |
| ANTI_CHAIN_GLOBAL_ALL | 4.0 | 自己全部卡/效果的发动不能被连锁（最广域反制免疫）。base=4.0 |

**关键属性**：
- `spell_speed`：取决于父Effect的spell_speed（若为PASSIVE→spell_speed=0，不进入连锁；若为触发效果→继承父Effect的spell_speed）
- `duration`：从文本提取。THIS_TURN→duration_modifier=0.35；WHILE_ON_FIELD→1.0；PERMANENT→1.0
- `scope`：SELF_ONLY（自身效果/卡的发动不能被连锁——总是自身）
- `frequency_multiplier`：继承父Effect的频率限制
- `timing_window`：继承父Effect的timing_window

**提取正则（简体中文）**：
```regex
# ANTI_CHAIN_SELF_EFFECT（单效果级）
不能对应这个效果的发动把(魔法·陷阱·怪兽的|怪兽的|魔法·陷阱的)?效果发动
不能对应这张卡的发动把(魔法·陷阱·怪兽的|怪兽的|魔法·陷阱的)?效果发动

# ANTI_CHAIN_GLOBAL_ST（全局魔陷级）
对方不能对应自己的魔法·陷阱卡的效果的发动把(魔法·陷阱·怪兽的|怪兽的|魔法·陷阱的)?效果发动
这个回合，对方不能对应自己的(魔法·陷阱)?卡的效果的发动把(魔法·陷阱·怪兽的|怪兽的|魔法·陷阱的)?效果发动

# ANTI_CHAIN_GLOBAL_ALL（全局全部卡级）
对方不能对应自己的(卡|效果)的发动把(魔法·陷阱·怪兽的|怪兽的|魔法·陷阱的)?效果发动
```

**在 MAT/DB 中的处理**：
- DB：ANTI_CHAIN 防止对手在连锁上响应 → bypass_value = 1.5（等效无效发动——对手的反制手段被完全封锁）
- OBB：若对手卡组依赖手坑/反制陷阱进行阻抗 → ANTI_CHAIN 使这些阻抗全部失效
- 在 VUL 中：ANTI_CHAIN 使对手的无效/去除效果无法连锁此卡 → 提升此卡效果的结算可靠性

**ANTI_CHAIN 的 ICP 聚合**：
```
anti_chain_score = base_value × duration_modifier × 0.25（ANTI_CHAIN专用缩放系数）
# ANTI_CHAIN是辅助性免疫效果，通常不是卡片的核心功能
```

---

##### Z. 自身通常召唤成本减免（NORMAL_SUMMON_COST_REDUCTION·P51新增·ARCH-1）

判定边界：卡片自身的效果文本声明在特定条件下可以减免自身的通常召唤手续（祭品数量减少）。与TRIBUTE_SUBSTITUTE_DOUBLE（U·§3.2.1·"此卡可作为2只祭品"，方向相反——是为他者提供支援）和tribute_ease（§4.1.1·D中他者提供的支援）的关键区别：此原子是**卡片自身减免自己的出场成本**。

**子类型及基准价值**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| NORMAL_SUMMON_COST_REDUCTION_CONDITIONAL | 2.0 | 条件性减免：需要满足场上条件才能免祭品（如"自己场上有XX卡2张以上存在的场合，这张卡可以不用解放作召唤"）。base=2.0反映"条件满足→Lv5-6从7.0ISD提升至10.0ISD"的价值增量 |
| NORMAL_SUMMON_COST_REDUCTION_UNCONDITIONAL | 2.5 | 无条件减免（如"这张卡可以不用祭品作通常召唤。那个场合，这张卡的原本攻击力变成1400"）。base=2.5，但因为通常伴有面板惩罚（ATK降低），实际净收益需扣除面板惩罚 |
| NORMAL_SUMMON_COST_DOUBLE_REDUCTION | 3.5 | 双祭品减免：Lv7+怪兽条件性免2只祭品（如"神兽王 巴巴罗斯"—3只祭品版免2只）。base=3.5，反映"Lv7+从ISD=4.0提升至7.0~10.0"的更大价值增量 |

**关键属性**：
- `trigger_condition`：CONDITIONAL_NORMAL_SUMMON_MODIFICATION（触发时已正确判定）
- `spell_speed`：0（不进入连锁——这是通常召唤手续的规则变更，非发动类效果）
- `condition_threshold`：从条件文本提取的阈值（如"2张以上"）。在ISD conditional_cost_factor中使用
- `condition_text`：条件文本（如"自己场上有「娱乐伙伴」卡2张以上存在"）。提取条件涉及的字段名用于ISD中P(condition_met|D)的估算

**提取正则（简体中文）**：
```regex
# CONDITIONAL_REDUCTION（条件性减免）
(.+?)的场合[，,]这张卡可以不用解放作召唤
(.+?)存在的场合[，,]这张卡可以不用解放作召唤

# UNCONDITIONAL_REDUCTION（无条件减免）
这张卡可以不用(?:解放|祭品)作(?:通常)?召唤

# DOUBLE_REDUCTION（双祭品减免·Lv7+）
这张卡可以不用(?:解放|祭品)作(?:上级)?召唤  # 对Lv7+卡匹配
```

**ISD中的处理（见§4.1.1 ISD conditional_cost_factor）**：
此原子不在ICP中直接贡献价值（它不是"发动→产生收益"），而是在ISD中作为修正因子：
```
ISD_effective = max(base_ISD(Lv), reduced_ISD × P(condition_met | D))
# 例：槌子巨象Lv6 → base_ISD=7.0（需1祭品）
# 效果①条件下reduced_ISD=10.0（免祭品）
# P(condition_met | D) = D中EM卡密度估算
# → ISD_effective = max(7.0, 10.0 × 0.65) = 6.5~10.0
```

**与VUL的关系**：
此原子本身不改变VUL（不改变卡在场上的存活性），但间接影响——更高的ISD意味着卡更容易出场→VUL中"出场后存活"的窗口概率略微提升（更快出场=更早开始发挥作用）。

**影响范围**：~50+卡（「可变机兽 炮手龙」「神兽王 巴巴罗斯」「雾之王」「神禽王 亚力克特尔」「娱乐伙伴 槌子巨象」等）

---

##### X. 纯战力/身板价值（BATTLE_STAT_VALUE·P37新增·通常怪兽覆盖修复）

判定边界：怪兽自身的 ATK/DEF/等级赋予其基本的"场上存在价值"——这是一张卡即使没有任何效果文本也能在游戏中发挥的核心功能。此原子不是从效果文本提取，而是从卡片数据库字段（ATK/DEF/Level）通过统计基线模型机械计算。

**设计原理**：通常怪兽（monster_type==NORMAL）的 desc 字段是纯风味文本，不含任何游戏机制信息。但它们在游戏中仍有固有的战斗价值——1800 ATK 意味着可以直接攻击对方、可以战破 ATK ≤ 1800 的怪兽、可以在对方攻击时作为防御屏障。框架必须为这种情况提供替代 ICP 路径。

**触发条件**：
- 此原子在以下两种情况启用：
  1. `monster_type == NORMAL`（通常怪兽）→ 自动启用，作为 ICP 的主要（可能是唯一）贡献来源
  2. `monster_type != NORMAL`（效果怪兽）→ 也启用，作为补充性 ICP 贡献（效果怪兽的身板价值叠加在其效果价值之上）
- 此原子默认 frequency_multiplier = 1.0（每回合可进行一次战斗交互，但受限于场上存活时间）
- 此原子不需要 spell_speed / timing_window / trigger_condition（战斗是规则动作，非效果）

**基准价值（base_value）**：
```
BATTLE_STAT_VALUE_base = ATK_normalized_value + DEF_normalized_value + LEVEL_normalized_value
```

**ATK 归一化价值**（基于 cards.cdb 全局统计基线·P39细粒度拆分·P53非线性扩展）：

| ATK 范围 | 等级基准 | 归一化价值 | 说明 |
|----------|---------|-----------|------|
| ATK ≥ 8000 | 超上级·致命级 | 6.0 | **P53新增·ARCH-8**：OTK级致命打点，单次直接攻击可结束游戏（8000=满LP）。战斗中绝对无敌（除非对手有ATK≥8000或战破免疫）。非线性溢价×2.0相对3000基准 |
| 5000 ≤ ATK < 8000 | 超上级·碾压级 | 4.5 | **P53新增·ARCH-8**：一次攻击过半LP（5000/8000=62.5%），战斗中几乎无人能挡。对手只能通过效果去除处理，不能依赖战斗破坏 |
| 4000 ≤ ATK < 5000 | 超上级·准碾压级 | 3.8 | **P53新增·ARCH-8**：可战破几乎所有下级+中上级+大部分上级（除少数4000+ATK终端）。战斗中天敌极少 |
| ATK ≥ 3000 | 远高于同等级期望 | 3.0 | 终端级打点，战斗中几乎无天敌 |
| 2500 ≤ ATK < 3000 | 高于同等级期望 | 2.2 | 上级怪兽标准打点，可战破绝大多数下级 |
| 2000 ≤ ATK < 2500 | 同等级中上 | 1.5 | 超过多数下级怪兽（常见下级 ATK 1800~2000） |
| 1600 ≤ ATK < 2000 | 同等级中等 | 0.7 | 可战破低 ATK 怪兽，处于常见下级基准线附近。**P39修复·P39-3**：旧表1500~2000统一为0.8，但1600 ATK（能战破1500线）与1800 ATK（能战破1700线）有实战差异，现拆分为独立档 |
| 1400 ≤ ATK < 1600 | 同等级中下·上段 | 0.50 | 可战破 ATK 1300~1500 区间的部分下级/TOKEN，高于"完全无力"标准线。**P40-1修复**：旧表1300~1600统一为0.45，现拆分为1400~1600（0.50）和1300~1400（0.40），与下一档(1000~1300→1100~1300=0.30)的差异因子从1.8×平滑为1.33× |
| 1300 ≤ ATK < 1400 | 同等级中下·下段 | 0.40 | 刚过"被几乎所有下级战破"的最低安全线。**P40-1新增**：拆分自旧1300~1600档，使其与同层各档跳跃趋于平滑 |
| 1100 ≤ ATK < 1300 | 同等级较低·上段 | 0.30 | 战斗中明显脆弱，但优于更低 ATK 的完全无力档。**P40-1修复**：旧表1000~1300统一为0.25，现拆分为1100~1300（0.30）和1000~1100（0.22），使1000~1400全段的阶梯跃迁均控制在1.4×以内 |
| 1000 ≤ ATK < 1100 | 同等级较低·下段 | 0.22 | 极低 ATK，可战破少数 TOKEN，但被绝大多数下级碾压。**P40-1新增**：拆分自旧1000~1300档，作为"仍有一点战斗力"的最低档位 |
| 500 ≤ ATK < 1000 | 同等级极低-可微量战斗 | 0.12 | 可战破ATK 0~400的TOKEN/极弱效果怪兽，但被几乎所有正常下级碾压。**P38修复·G1**：旧表将ATK<1000全归为0.0，使得0 ATK与900 ATK无区分度。拆分后500 ATK（如"火山鼠"）与0 ATK的差异可被量化 |
| ATK < 500 | 同等级极低-完全无力 | 0.0 | 战斗中完全无力（如"？"ATK=0 等）。注：0~499 ATK连大多数TOKEN都无法战破 |

**「钢铁巨神像」P40示例**：ATK 1400 → "1400~1600"档 → 归一化价值 = 0.50（旧P39表0.45）。P40-1修复后ATK 1400与ATK 1500(0.50)无差异（同档），1400~1600档与1300~1400档(0.40)的差异因子为1.25，更合理反映两者实战差异——ATK 1400和ATK 1500都不能战破1600+下级，只是1500刚好能战破1500自身。

**「杀人蜂」P40示例**：ATK 1200 → "1100~1300"档 → 归一化价值 = 0.30（旧P39表0.25）。P40-1修复后ATK 1200与ATK 1350(0.40)的差异因子为1.33（旧表1.8×），与ATK 1050(0.22)的差异因子为1.36（旧表无区分），全段跳跃更平滑。

**「逆转之女神」示例**：ATK 1800 → "1600~2000"档 → 归一化价值 = 0.7

**DEF 归一化价值**（守备表示的防御能力·P53非线性扩展）：

| DEF 范围 | 归一化价值 | 说明 |
|----------|-----------|------|
| DEF ≥ 5000 | 4.0 | **P53新增·ARCH-8**：不可逾越之壁——守备表示时对手无法通过战斗突破，只能依赖效果去除或贯通伤害 |
| 4000 ≤ DEF < 5000 | 3.2 | **P53新增·ARCH-8**：准不可逾越之壁——极少数怪兽能战破此DEF（需ATK≥4000） |
| 3000 ≤ DEF < 4000 | 2.5 | **P53新增·ARCH-8**：强化铁壁——只有上级/终端级怪兽能战破 |
| DEF ≥ 2500 | 2.0 | 铁壁级防御，可阻挡几乎所有下级攻击 |
| 2000 ≤ DEF < 2500 | 1.2 | 坚壁级防御（2000 DEF 是常见"高 DEF 守备怪兽"基准线） |
| 1500 ≤ DEF < 2000 | 0.6 | 中等防御，可阻挡部分下级 |
| 1000 ≤ DEF < 1500 | 0.2 | 低防御，易被贯通 |
| 500 ≤ DEF < 1000 | 0.05 | 极低防御-微有屏障，守备表示可阻挡ATK≤400的极低攻怪兽。**P38修复·G1**：旧表将DEF<1000全归为0.0导致0 DEF与900 DEF无区分。拆分后500 DEF可微幅阻挡TOKEN/低攻怪兽 |
| DEF < 500 | 0.0 | 完全无防御价值（守备表示与攻击表示在实战中无差异，被任何怪兽战破） |

**「逆转之女神」示例**：DEF 2000 → "2000~2500"档 → 归一化价值 = 1.2

**LEVEL 归一化价值**（等级赋予的祭品/素材兼容性）：

| 等级 | 归一化价值 | 说明 |
|------|-----------|------|
| Level 1 | 0.5 | 最低等级，独享专属优势：可作为LINK-1限定Lv1的素材（如「连接栗子球」）、可被「一对一」检索特召、「汪分之一机会」检索——Lv1的专属支援路径显著多于Lv2。**P38修复·G2**：旧表将Lv1~2合并为0.3，忽略了Lv1独有的多条件支援路径 |
| Level 2 | 0.3 | 低等级，适合作为低阶超量素材（但LINK-1不支持Lv2），祭品价值低。专属支援路径少于Lv1 |
| Level 3~4 | 0.8 | 中等等级，最常见的素材等级（R3/R4 超量、链接素材） |
| Level 5~6 | 0.5 | 需要 1 只祭品，但可作为 R5/R6 超量素材或同调素材 |
| Level 7~8 | 0.4 | 需要 2 只祭品，出场成本高，作为素材的频率较低 |
| Level 9+ | 0.2 | 极高等級，出场成本极高，素材兼容性差 |

**「逆转之女神」示例**：Level 6 → "5~6"档 → 归一化价值 = 0.5

**总基准价值**：
```
# P39更新：ATK 1800→0.7 (1600~2000档)
BATTLE_STAT_VALUE_base = 0.7 (ATK) + 1.2 (DEF) + 0.5 (LEVEL) = 2.4
```

**quality_multiplier**（同等级期望基线修正）：

框架需要知道"等级 6 怪兽的 ATK 期望值是多少"，以便将 1800 ATK 评级为"低于期望"（扣分）或"高于期望"（加分）。此期望值从 cards.cdb 中统计同等级通常怪兽的 ATK 分布得出。

```
# 从 cards.cdb 统计同等级通常怪兽的 ATK 分布
# 若无法访问数据库，使用以下默认期望值表（基于全局统计）：

| 等级 | ATK 期望中位数 | DEF 期望中位数 |
|------|--------------|--------------|
| 1 | 300 | 300 |
| 2 | 800 | 700 |
| 3 | 1200 | 1100 |
| 4 | 1700 | 1400 |
| 5 | 2000 | 1700 |
| 6 | 2200 | 1900 |
| 7 | 2500 | 2100 |
| 8 | 2800 | 2500 |

# ATK偏离度（相对于同等级期望中位数）
atk_deviation = (ATK - expected_ATK_for_level) / expected_ATK_for_level
# DEF偏离度（I5修复·P38：旧公式仅基于ATK偏离，完全忽略DEF偏离——
# 但"大盾守卫"DEF 2600显著高于Lv4期望DEF 1400，此偏离也是正面价值）
def_deviation = (DEF - expected_DEF_for_level) / expected_DEF_for_level
# 综合偏离度：取ATK和DEF偏离度的加权平均
# ATK权重0.65（战斗中攻击表示更频繁），DEF权重0.35（守备表示使用频率较低，但高DEF屏障有价值）
composite_deviation = 0.65 × atk_deviation + 0.35 × def_deviation
quality_multiplier = 1.0 + composite_deviation × 0.5  # 高于期望→加分，低于期望→扣分
# clamp to [0.6, 1.4]
```

**「逆转之女神」示例**：Level 6 期望 ATK = 2200，期望 DEF = 1900，实际 ATK = 1800，DEF = 2000
→ atk_deviation = (1800 - 2200) / 2200 = -0.182
→ def_deviation = (2000 - 1900) / 1900 = +0.053
→ composite_deviation = 0.65×(-0.182) + 0.35×(+0.053) = -0.118 + 0.019 = -0.099
→ quality_multiplier = 1.0 + (-0.099) × 0.5 = 0.950

**source_location_multiplier**：
- 此原子不依赖外部来源 → 固定为 1.0（身板价值是卡自身的属性，不受来源位置影响）

**speed_multiplier**：
- 战斗是规则动作，不进入连锁 → 等价于 spell_speed=0
- 但战斗交互每回合都有机会发生（只要怪兽在场上且玩家选择进行战斗）
- 使用固定乘数 1.0（战斗的"发动速度"介于 spell_speed 1 和 2 之间——在自己回合主动攻击类似 SS1，响应对方攻击类似 SS2，折中处理）

**timing_window_multiplier**：
- 战斗窗口：在己方回合主要阶段结束后（Battle Phase）或对方回合被攻击时
- 默认 0.90（战斗阶段几乎每回合都存在）
- 可主动触发修正 ×1.5（玩家主动选择是否进入战斗阶段、攻击哪个目标）
- 最终 = 0.90 × 1.5 = 1.35

**与其他原子的叠加规则**：
- 对于效果怪兽：BATTLE_STAT_VALUE 与其他原子效果的价值**并行加和**（效果怪兽的 ATK 2500 身板 + 无效效果 3.0 = 总价值 5.5，但 timing_window 不同——效果有窗口折扣，身板无——需分开计算后加和）
- 对于通常怪兽：BATTLE_STAT_VALUE 是唯一的 ICP 贡献来源（effects=[] → ICP_raw = BATTLE_STAT_VALUE 的价值）

**ICP 贡献估算（「逆转之女神」·P39更新）**：
```
BATTLE_STAT_VALUE_icp = base_value × quality_multiplier × source_location_multiplier
                       × speed_multiplier × timing_window_multiplier
                     = 2.4 × 0.950 × 1.0 × 1.0 × 1.35
                     ≈ 3.08
```
此值 3.08 是通常怪兽在 ICP 维度上的合理估计——反映其 1800 ATK / 2000 DEF / Lv6 的纯身板价值（P39 ATK细粒度分档后从 3.21→3.08，因1600~2000档从0.8降至0.7，更准确反映"可战破低ATK但被多数下级压制"的定位）。

**"?" ATK/DEF 处理（2026-08-11 移除状态解析链路）**：

数据库 raw=`-2` 表示 "?" ATK/DEF。旧版 P53-ARCH-7 通过扫描效果文本（`stat_resolution_path`）推导实际数值；此机制从未在代码中生效（守卫 `card.catk is None` 不匹配 raw=-2，且假设的 `_normalize_atk` 不存在），已整体移除。现行规则：`"?"` 攻守不计入 ICP 身板（`lookup_norm` 对负值返回 0.0）。若单效果同时含 ATK_BECOME+DEF_BECOME 原子 → 走 P53-FIX-3 身板替代范式。

**P53-FIX-3·身板替代范式（Stat Replacement Paradigm）**：

当同一Effect同时含ATK_BECOME和DEF_BECOME（如万物创世龙效果①"攻击力·守备力变成10000"），此Effect被视为"身板替代型效果"——其本质是改写C的身板数据，而非在原有身板上叠加ATK/DEF增益。处理规则（实现见 `scoring/icp/_shared_opt.py::_detect_stat_replacement`）：

```
# === P53-FIX-3：身板替代范式的检测与处理 ===
def detect_stat_replacement(card) -> bool:
    """检测是否存在身板替代型Effect（同一Effect同时含ATK_BECOME和DEF_BECOME）"""
    for effect in card.ceffects:
        has_atk_become = any(a.type == ATK_BECOME for a in effect.atoms)
        has_def_become = any(a.type == DEF_BECOME for a in effect.atoms)
        if has_atk_become and has_def_become:
            return True
    return False
```

**身板替代的价值处理**：
- 命中身板替代时，`_calculate_battle_stat_icp` 对原始身板返回 0.0——身板价值完全由 ATK_BECOME/DEF_BECOME 效果原子的 ICP 贡献承担，避免"原始身板+ATK_BECOME增益+DEF_BECOME增益"的多重计数。
- 万物创世龙效果①"攻击力·守备力变成10000"：同时设 ATK+DEF → 原始身板不计，其条件性大身板由效果原子量化。
- 对比：若无此范式，会 BATTLE_STAT_VALUE(原始身板)+ATK_BECOME+DEF_BECOME 三重计数——严重溢出。

---

##### X2. 二重怪兽双态建模（GEMINI_DUAL_STATE·P45新增·GAP-13修复）

二重怪兽（Gemini）的核心机制：在场上/墓地视为通常怪兽，可通过"再度召唤"变成效果怪兽（获得效果文本中的编号效果）。框架需为这种双态切换建模。

**ISD双路径**：
1. **通常召唤路径（常态）**：二重怪兽作为通常怪兽通常召唤→ISD=通常怪兽ISD（不耗祭品，低ISD≈7.0~9.0，取决于等级）
2. **再度召唤路径**：已有二重怪兽在场上→消耗一次通召权进行"再度召唤"→变为效果怪兽并获得效果
   - 再度召唤cost = 一次通召权（机会成本≈2.0 ISD折扣）
   - ISD_gemini_effect = ISD_normal - 2.0（额外通召权消耗）
   - 总ISD = max(ISD_normal, ISD_gemini_effect)（玩家可选择不进行再度召唤）

**ICP双态**：
- **常态ICP**：仅BATTLE_STAT_VALUE（ATK/DEF/Level的通常怪兽身板价值）
- **效果态ICP**：BATTLE_STAT_VALUE + 完整效果链ICP
- 切换成本：一次通召权（在ICP中不直接扣分，但ISD的再度召唤路径成本已通过ACC维度影响总评分）

**VUL双态**：
- 常态下：视为通常怪兽，免疫"选场上1只效果怪兽"类去除（效果怪兽专用去除无法选择通常状态的二重怪兽）
  - VUL_bonus += 0.3（"效果怪兽专用去除免疫"的微量加分）
- 效果态下：正常效果怪兽脆弱性
- VUL取max(常态VUL, 效果态VUL)（玩家可选择保持在常态以规避特定威胁）

**二重怪兽效果文本的特征检测**：
二重怪兽的效果文本通常以"①：这张卡只要在场上·墓地存在，当作通常怪兽使用。②：场上的当作通常怪兽使用的这张卡可以作为通常召唤再1次召唤。那个场合这张卡也当作效果怪兽使用并得到以下效果。●..."开头。框架在解析时：(1)剥离①②为USE_FACILITATION子类型GEMINI（spell_speed=0）；(2)剥离●子项为条件性获得的效果（需再度召唤后才能生效）→使用ConditionalEffectGrant结构（见§2.6规则8），material_condition=GEMINI_RE_SUMMONED。

**对受影响卡数的估算**：~60张二重怪兽 + ~20张二重支援卡 = ~80张卡受益于双态建模。

---

##### I. 遗言（FLOATING）

"离场"触发效果的价值计算：

触发条件枚举（穷举所有可能）：

| 触发条件 | 中文模式 | 触发概率乘数（怪兽） | 触发概率乘数（魔陷） | 说明 |
|---------|---------|---------------------|---------------------|------|
| FLOAT_LEAVE_FIELD_ANY | "从场上离开时/场合" | 0.90 | 0.85 | 涵盖几乎所有离场方式 |
| FLOAT_DESTROYED_BY_BATTLE | "被战斗破坏时/场合" | 0.30 | N/A | 仅战破，魔陷不会被战斗破坏 |
| FLOAT_DESTROYED_BY_EFFECT | "被效果破坏时/场合" | 0.35 | 0.55 | 魔陷更常被效果破坏（旋风等） |
| FLOAT_DESTROYED_BY_OPPONENT_EFFECT | "被对方的效果破坏时/场合" | 0.25 | 0.40 | 仅对方效果破坏，触发范围更窄 |
| FLOAT_DESTROYED_ANY | "被破坏时/场合" | 0.65 | 0.55 | 含战破+效破（魔陷无战破，但对方通常会拆后场） |
| FLOAT_SENT_TO_GY | "被送去墓地时/场合" | 0.70 | 0.80 | 魔陷发动后自动送墓，触发率更高 |
| FLOAT_SENT_TO_GY_FROM_FIELD | "从场上送去墓地时/场合" | 0.60 | 0.70 | 必须从场上 |
| FLOAT_BANISHED | "被除外时/场合" | 0.25 | 0.20 | |
| FLOAT_RETURNED_TO_HAND | "回到手卡时/场合" | 0.15 | 0.25 | 魔陷回手概率（弹回风）较高 |
| FLOAT_RETURNED_TO_DECK | "回到卡组时/场合" | 0.10 | 0.10 | |
| FLOAT_TRIBUTED | "被解放时/场合" | 0.15 | N/A | 魔陷不会被解放 |
| FLOAT_USED_AS_MATERIAL | "作为同调/融合/链接素材" | 0.40 | N/A | 仅怪兽 |
| FLOAT_AFTER_DAMAGE_CALC | "进行战斗的伤害计算后" | 0.40 | N/A | 仅怪兽 |
| FLOAT_IF_LEAVES_BY_OPPONENT | "因对方离开场上时" | 0.50 | 0.45 | 对方回合触发概率更高 |
| FLOAT_SELF_DESTROYED | "被自身效果破坏" | 0.50 | 0.50 | 可控性高 |

触发概率乘数的来源（见 9.2 详细推导）。

**概率乘数选用规则**：
- 若遗言效果来自怪兽卡 → 使用怪兽列的概率乘数
- 若遗言效果来自魔法/陷阱卡 → 使用魔陷列的概率乘数（N/A 表示不适用该条件）
- 魔陷的遗言触发通常高于怪兽（对方常备旋风等拆后场手段），但"被战斗破坏""被解放"等仅怪兽场景对魔陷无意义

"如果"vs"时"处理：
- "场合"（if）→ 不卡时点，乘数 × 1.0
- "时"（when）→ 可能卡时点，乘数 × 0.6（基于统计：约40%的离场情境会卡时点）

### H1.1. PENDULUM_SCALE_PASSIVE 自肃评估

对于 trigger_condition == PENDULUM_SCALE_PASSIVE 且内容为灵摆召唤限制的效果：
- 提取限制范围（"不是X属性怪兽不能灵摆召唤" → 仅限灵摆召唤，非全部特召）
- 基准惩罚：LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE ~ 0.8（远低于 LOCK_SS_ONLY_ATTRIBUTE 的 1.5，因灵摆召唤仅占特召子集）
- 若含 is_negation_immune → 惩罚 × 1.3（不可规避，绝对规则）

### H2. 效果自身的抗性（元效果属性）

部分效果声明"这个效果不会被无效化"——这是**元效果属性**，非卡片/怪兽的抗性。在 Effect 对象上通过 is_negation_immune: bool 标记。
- 提取：效果文本含"这个效果不会被无效化" → is_negation_immune = True
- ICP 加分：+0.4（效果可靠性溢价）
- 若该效果为自肃类（PENDULUM_SCALE_PASSIVE / self_lock）→ 自肃惩罚 × 1.3（不可被无效规避）
- 在 MAT 中，is_negation_immune 的效果不计入对手可无效的范畴（bypass_value 永久有效）

**"时"（when）卡时点风险对普通触发效果的通用惩罚**：
上述"时"→×0.6 的处理不仅适用于遗言（FLOATING），也适用于所有以"时"结尾的触发条件（ON_* 类效果）。
- 在 Effect 对象的 timing_word 字段中：若值为 WHEN（"时"），则该 Effect 的所有原子效果的总价值 × 0.85（比遗言的 0.6 宽松，因普通触发效果通常比离场遗言不易卡时点）
- 在 ICP 聚合时，timing_word == WHEN 的 Effect 的所有原子价值 × 0.85
- 对 CONDITIONAL_IGNITION_FROM_* 类型的"时"判定：由于这类效果从手卡/墓地发动，通常不受 chain link 排布影响，不适用此惩罚

**P51-FIX-2·攻击宣言时"时"（WHEN）语境豁免**：

当 trigger_condition == ON_ATTACK_DECLARED 且 timing_word == WHEN 时，timing_word_multiplier 从 ×0.85 修正为 ×1.0。理由：

1. **攻击宣言是单一事件时点**：在OCG规则下，攻击宣言是一个不可分割的单一事件。与"怪兽被破坏时"等可被其他效果插入连锁的复合事件不同，攻击宣言事件本身不会因为其他效果的连锁而"错过"——攻击宣言声明→攻击宣言时点→效果发动→连锁处理，整个流程中攻击宣言事件是确定的
2. **"攻击宣言时"在此上下文中语义等同于"场合"**：从OCG裁定实践来看，使用"时"字样的攻击宣言触发效果同样不会错过时点（反例：如果此卡因效果不能攻击，则根本不会有攻击宣言——这是物理约束，不是timing问题）
3. **此前×0.85惩罚是过度保守的**：此惩罚源于对"时"在连锁响应中可能卡时点的假设，但攻击宣言场景不满足此假设的前提

**适用范围**：
- ON_ATTACK_DECLARED + timing_word == WHEN → ×1.0（豁免）
- ON_ATTACK_DECLARED + timing_word == IF → ×1.0（本来就无惩罚，不变）
- 其他 ON_* + timing_word == WHEN → 维持 ×0.85（如 ON_DESTROYED+WHEN 仍有卡时点风险）

**提取逻辑**：
```python
if effect.trigger_condition == ON_ATTACK_DECLARED and effect.timing_word == WHEN:
    timing_word_multiplier = 1.0  # P51-FIX-2豁免
elif effect.timing_word == WHEN:
    timing_word_multiplier = 0.85  # 通用WHEN惩罚
```

影响范围：~80+张使用"攻击宣言时"触发措辞的卡片（如槌子巨象效果③、各种攻击宣言时发动的效果等）。此前×0.85导致这些效果的ICP被系统性低估15%——修复后恢复至正确估值 |

遗言效果的价值 = 遗言产出物的价值 × 触发概率乘数 × 时机乘数。

遗言产出物的价值通过同样的原子效果体系计算（遗言特召用 SS 的计分，遗言检索用 SEARCH 的计分，等）。

**被动触发折扣（Passive Trigger Discount）**：
遗言产出的价值应低于同类型的主动发动效果，因为：
- 时机不可控（你无法精确选择何时触发遗言）
- 可能在不需要时被迫触发（如被迫回收时手卡已满）
- 对手可绕过遗言（用非破坏去除、除外、弹回等避免触发）

折扣规则：遗言产出物的原子价值 × 0.75（被动折扣系数），再参与 floating_score 计算。
例外：若遗言为"场合"（IF）且触发后无自肃/频率限制 → 折扣系数调整为 0.85（时机宽松、灵活使用）。

**资源循环引擎检测（FLOATING Chain Benefit）**：
若遗言产出（如回收魔陷）能再次触发或帮助本卡的出场/效果，形成循环，则额外加分：

1. **循环检测**：
   - 检查遗言产出的卡（如回收的"影依融合"）是否能用于再次召唤/生效 C 自身
   - 若能 → 标记为"自我循环"，floating_score 额外 × 1.5（资源引擎溢价）
2. **二次收益追踪**：
   - 向前看一步：遗言回收的卡 Y 发动后，Y 的效果能产生多少价值（取 Y 的 ICP 中相关原子价值 × 0.3 作为二次收益折扣）
   - 二次收益 = Σ(Y 的主要原子价值) × 0.3 × 触发概率
   - floating_score += 二次收益 × 0.1（缩放到 ICP 量纲）
3. **循环检测判定**：
   - 若 C 的出场需要特定魔陷/怪兽（如融合魔法），且遗言产出包含该类型的卡
   - 且 D 中存在 ≥ 1 张能被遗言回收并再次支持 C 的卡 → 循环成立

**灵摆怪兽遗言特殊处理（Pendulum Floating Extra Deck Bonus）**：
灵摆怪兽在场上被破坏时不会送墓，而是**表侧表示加入额外卡组**。这改变了"遗言→送墓→苏生"的常规循环模型：
- 灵摆怪兽被破坏 → 加入额外卡组（非墓地）→ 下次可用灵摆召唤再次召唤上场
- 此"灵摆复用"路径的循环价值与墓地苏生路径等价但机制不同
- 灵摆怪兽的 floating_score 额外 × 1.15（灵摆复用溢价，因加入额外后可通过灵摆召唤再次上场，比送墓→需要苏生卡更容易复用）
- 适用条件：C.monster_type == PENDULUM 且该遗言触发条件为 FLOAT_DESTROYED_* / FLOAT_SENT_TO_GY / FLOAT_LEAVE_FIELD_ANY 等涉及"从场上离开"的条件
- 若该灵摆怪兽 additionally 有怪兽效果可从墓地特召自身 → 两条循环路径并存，循环引擎溢价 × 1.3（双路径复用，弹性和续航更强）

##### J. 伤害/回复（LP）

| 子类型 | 价值（每 1000 LP） |
|--------|---------------------|
| LP_DAMAGE | **P52-FIX-2·按damage_amount分段** | 对**对方**造成LP伤害的正收益原子。**P52修正**：base_value从固定0.5改为按damage_amount分段的动态函数（Phase B 定案，与代码 `LP_DAMAGE_THRESHOLDS`（`probability_tables/threshold_estimates.py`）一致）：damage 0~499→0.18（微小影响），damage 500~999→0.30，damage 1000~1999→0.50，damage 2000~3999→0.80，damage 4000~4999→1.0，damage≥5000→1.2（致命级）。旧固定值0.5对≤499档（如300伤害）存在约177%系统性高估（0.5 vs 0.18）。**基础值0.3的角色保留**：§3.2.1 J表头的0.3保留为1000 LP伤害档位的base_value（向后兼容），0.18/0.30/0.50/0.80/1.0/1.2分别为各档位的替代值。**frequency联动**：若频率限制允许每回合使用多次（如TWICE_PER_TURN×1.7），则总伤害=单次伤害×频率乘数，使用总伤害的对应档位base_value。板块轰击者：500×2次(TWICE_PER_TURN)=1000→取1000档位0.30。提取正则：`(给予|给与)对方(基本分)?(\\d+)伤害` / `对方受到(\\d+)伤害`。若文本为"自己受到X伤害"→使用 SELF_LP_DAMAGE 而非此原子 |
| **SELF_LP_DAMAGE** | **-0.4 / 1000 LP**（P46新增·GAP-4修复） | **P46新增**：对**自己**造成LP伤害的负收益原子。语义上接近"支付LP作伪费用"（COST_LP = -0.5/1000LP），但以效果形式出现而非费用形式。与LP_DAMAGE（+0.3，对对方）的关键区别：(1) LP_DAMAGE对对方造成伤害→正贡献；(2) SELF_LP_DAMAGE对己方造成伤害→负贡献(-0.4/1000LP)；(3) COST_LP是显式费用(-0.5/1000LP)。SELF_LP_DAMAGE的扣分介于COST_LP和DAMAGE_TO_SELF(-0.3/1000LP)之间——作为"那之后"链条中的前段，自我伤害通常是为解锁后段正收益的必要代价。提取正则：`自己受到(\d+)伤害` / `自己受到(\d+)点伤害`。提取优先级：先检测"自己受到"→SELF_LP_DAMAGE；再检测"对方受到"→LP_DAMAGE。若D中有ON_EFFECT_DAMAGE/ON_LP_CHANGE监听卡，SELF_LP_DAMAGE可通过cost_synergy转化为SYN加分(+0.15~0.25/trigger target) |
| LP_RECOVER | 0.2 |
| LP_DAMAGE_EQUAL_TO_ATK | 按 ATK/1000 × 0.3 |
| LP_DAMAGE_DYNAMIC | 按动态值估算（见下文） |
| LP_HALVE | -1.5（对自身半减）或 3.0（让对方半减） |
| LP_DAMAGE_NEGATE | 期望战斗伤害 / 1000 × 0.3（× 触发概率乘数）|
| LP_DAMAGE_NEGATE_ALL | 2.0（全场战斗伤害变0，如"和睦的使者"级别效果）|

**LP_DAMAGE 动态值估算（ISSUE-5修复·新增）**：

当 LP_DAMAGE 的值依赖运行时变量（如"场上的卡数量×200"、"自己墓地的怪兽数量×300"等），需要估算该变量的期望值来量化 LP_DAMAGE。参照 §3.2.1 K 中 ATK 动态值估算的方法论：

```
# 通用动态值估算公式
expected_variable_value = 中位估计（基于典型游戏状态）
dynamic_lp_damage = expected_variable_value × per_unit_damage
LP_DAMAGE_value = dynamic_lp_damage / 1000 × 0.3
```

**常见动态变量的期望值估算**：

| 动态变量 | 期望值 | 估算依据 |
|---------|--------|---------|
| 场上的卡数量（融合召唤刚完成时） | 4 张 | 融合召唤通常消耗 2 只场上怪兽（素材送墓），剩下的卡包括：融合怪兽自身(1) + 对方场上期望怪兽(1~2) + 可能存在的魔陷(0~2)。取中位 4 |
| 场上的卡数量（通常召唤/一般时点） | 3 张 | 通常召唤的怪兽+对方场上期望1~2只+魔陷0~2张 |
| 场上的卡数量（灵摆召唤后） | 5~6 张 | 灵摆召唤一次通常召出 2~3 只怪兽，加上已有的刻度(2)+其他卡 |
| 自己墓地的怪兽数量 | 3~5 只 | 取决于对局进程，中期卡组通常有 3~5 只怪兽在墓地 |
| 对方墓地的怪兽数量 | 3~5 只 | 对称估计 |
| 除外状态的卡数量 | 1~2 张 | 除特定除外资策略卡组外通常较少 |
| 手卡数量（自身） | 3 张 | 起手5张，每回合消耗+补充，期望约3张 |
| 对方手卡数量 | 3 张 | 对称估计 |

**示例计算**：
- "给与对方为场上的卡数量×200伤害"（融合召唤成功时）
  - expected = 4 张 → dynamic_damage = 4 × 200 = 800
  - LP_DAMAGE_value = 800/1000 × 0.3 = 0.24
- "给与对方为自己墓地的怪兽数量×100伤害"
  - expected = 4 只 → dynamic_damage = 4 × 100 = 400
  - LP_DAMAGE_value = 400/1000 × 0.3 = 0.12

**动态变量提取正则**：
- 场上的卡数量：`场上(的卡|的怪兽)数量×?(\d+)` → per_unit = 第2捕获组
- 墓地的怪兽数量：`(自己)?墓地(的怪兽|的卡)数量×?(\d+)` → per_unit = 第3捕获组
- 手卡数量：`手卡(的)?(数量|张数)×?(\d+)` → per_unit = 第3捕获组
- 除外状态的卡数量：`除外(状态)?(的)?(卡|怪兽)数量×?(\d+)` → per_unit = 第4捕获组

**与 LP_DAMAGE_EQUAL_TO_ATK 的区别**：
- LP_DAMAGE_EQUAL_TO_ATK：伤害 = 某只怪兽的 ATK（固定值，由被参照怪兽决定）
- LP_DAMAGE_DYNAMIC：伤害 = 运行时变量 × 每单位倍率（需要估算运行时期望值）
- 若效果同时含两者（如"破坏+ATK伤害"中的 ATK 部分），ATK 部分使用 LP_DAMAGE_EQUAL_TO_ATK 计算

**LP_DAMAGE_NEGATE 提取规则**（LP免伤/战斗伤害变0）：

与 LP_RECOVER 不同，LP_DAMAGE_NEGATE 是"免除即将发生的伤害"而非"回复已损失的LP"。其价值取决于可免除的伤害的期望值：

1. **提取模式**（简体中文）：
   - `(战斗伤害|那次战斗发生的对自己的战斗伤害|对自己的战斗伤害)变成0` → LP_DAMAGE_NEGATE
   - `自己受到的全部战斗伤害变成0` → LP_DAMAGE_NEGATE_ALL（全场保护）
   - `对方怪兽的战斗发生的对自己的战斗伤害变成0` → LP_DAMAGE_NEGATE（有条件，仅对方怪兽）
   - `这个回合，自己受到的全部伤害变成0` → LP_DAMAGE_NEGATE_ALL（含效果伤害保护，价值 ×1.5）

2. **期望战斗伤害估算**：
   - 默认假设一次战斗伤害期望值 = 2000 LP（中位ATK差约2000）
   - 若在伤害步骤触发（ON_DAMAGE_STEP）→ 仅保护当次战斗 → 价值 = 2000/1000 × 0.3 = 0.6
   - 若在战斗阶段触发且覆盖全阶段 → 可保护多次战斗 → 价值 = 0.6 × 1.5 = 0.9
   - 若为 LP_DAMAGE_NEGATE_ALL（全场伤害变0持续整回合）→ 固定价值 2.0（类比 LP_RECOVER 5000 LP ≈ 1.0，但免伤价值高于回复）

3. **触发概率乘数**（仅对单次战斗保护适用）：
   - 若效果在 ON_DAMAGE_STEP 触发且时机极窄（如"战斗伤害计算时"）→ × 0.5（对方可能不使用最大攻击力怪兽攻击，或被攻击怪兽可能被战斗破坏前效果已去除）
   - 若效果可主动选择发动（如"自己场上的怪兽被选择为攻击对象时"）→ × 0.85
   - 若对手必须进攻才能触发 → × 0.6（对手可能不攻击而先去除你的怪兽）

4. **与 LP_RECOVER 的区分**：
   - LP_RECOVER（"自己回复X LP"）→ 主动回复，确定值
   - LP_DAMAGE_NEGATE（"战斗伤害变成0"）→ 被动免伤，依赖对手攻击行为
   - LP_HALVE 对手（"对方基本分变成一半"）→ 对对方状态的操作，非免伤

5. **复合效果处理**：
   - 若同一效果同时包含 LP_DAMAGE_NEGATE + RECOVER（如"气魄之力"的"伤害变0 + 回收"）→ 分别计分后求和

##### K. 攻击力/守备力变化

| 子类型 | 价值（每 500 点） |
|--------|---------------------|
| ATK_GAIN | 0.4 | 默认ATK上升（无持续时间限定时视为在场持续） |
| ATK_GAIN_PERMANENT | 0.4 | 真正永久ATK上升（文本含"只要这张卡在场上存在"+"这张卡的攻击力上升"等持续标记，或卡自身被动效果等非触发类永久buff）。在实际OCG规则下极为罕见（绝大多数"无时限"的ATK上升实质为 WHILE_ON_FIELD） |
| ATK_GAIN_WHILE_ON_FIELD | 0.38 | 在场持续ATK上升（无时间限制关键词，且无"只要这张卡在场上存在"等显式永久标记 → 默认归为此类）。离场/里侧化/暂时除外再返回后 ATK 上升消失。价值 ×0.95（介于 PERMANENT 和 TEMPORARY 之间） |
| ATK_GAIN_TEMPORARY | 0.28 | 临时ATK上升（含"直到回合结束"/"直到结束阶段"等时限文本，价值×0.7） |
| ATK_LOSE_OPPONENT | 0.5 | 降低对方ATK |
| ATK_LOSE_OPPONENT_PERMANENT | 0.5 | 永久降低对方ATK |
| ATK_LOSE_OPPONENT_TEMPORARY | 0.35 | 临时降低对方ATK（价值×0.7） |
| DEF_GAIN | 0.2 |
| DEF_GAIN_PERMANENT | 0.2 | 永久DEF上升 |
| DEF_GAIN_TEMPORARY | 0.14 | 临时DEF上升（价值×0.7） |
| DEF_LOSE_OPPONENT | 0.3 |
| ATK_BECOME | 依最终值计算。**默认公式**：(最终值 − 原ATK) / 500 × 0.4。正值为加分，负值为扣分。**P53-ARCH-7·"?" ATK处理**：当原ATK=None（数据库raw=−2，"?"）时→使用目标值直接计算：base_value = 目标值 / 500 × 0.4（无需减法，因"?"视为无确定基线）。若目标值≥5000→切换到非线性映射（见§3.2.1 X ATK非线性扩展·P53-ARCH-8）。**P53-ARCH-8·非线性映射**：当最终值≥5000时不再使用线性公式，改为查ATK归一化表：ATK_BECOME_value = ATK_normalized(target) − ATK_normalized(original)，其中ATK_normalized()使用P53扩展的非线性表。此变更反映"变成10000"比"变成3100"有本质不同的战斗溢价。**变形包例外**：若 ATK_BECOME 与 LEVEL_CHANGE（或 LEVEL_CHANGE_SELF）同时出现在同一 Effect 中，且该 Effect 包含 SS_SELF_FROM_HAND 或 SS_SELF_FROM_GY → 视为"战略性变形"，ATK_BECOME 的扣分取消（设为 0，不扣也不加）。判断条件：同一 Effect 内同时存在 (ATK_BECOME → 降低) + (SS_SELF_*) + (LEVEL_CHANGE_*)，则 ATK_BECOME 值 = 0。**P53-FIX-3·身板替代范式**：若同一Effect同时含ATK_BECOME和DEF_BECOME且两者可提取→不独立计分，而是标记为stat_replacement（见§3.2.1 X stat_replacement_paradigm），BATTLE_STAT_VALUE使用resolved值替代原身板，ATK_BECOME和DEF_BECOME原子的ICP贡献设为0（避免重复计算） |
| ATK_DOUBLE | (原ATK)/500 × 0.4 |

**P55-FIX-3·对方怪兽ATK_BECOME/DEF_BECOME未知变量估算（opponent_ATK_estimation）**：

> **设计目的**：当ATK_BECOME/DEF_BECOME原子作用于对方怪兽时（scope含CONTROL:OPPONENT），对方怪兽的原始ATK/DEF在解析时不可知，无法直接使用差值公式(最终值−原值)/500×0.4。此触及设计原则1的适用范围边界——对方场上怪兽的ATK/DEF既不在C的效果文本中，也不在D中（对方怪兽不属于己方卡组），框架必须接受"基于环境元知识的估算"。

**opponent_ATK_estimation 规则**：

| 怪兽类型 | 期望ATK | 期望DEF | 使用场景 |
|---------|--------|--------|---------|
| 下级怪兽（Lv1-4） | 1800 | 1500 | 通用默认值 |
| 上级怪兽（Lv5-6） | 2500 | 2000 | 祭品召唤的上级 |
| 最上级怪兽（Lv7+） | 2800 | 2500 | 大型终端 |
| 链接怪兽（LINK-1~4） | 2200 | N/A | 链接怪兽无DEF |
| 超量怪兽（RANK 4） | 2500 | 2000 | 标准R4超量 |
| 超量怪兽（RANK 7+） | 3000 | 2500 | 上位超量终端 |
| 融合怪兽 | 2800 | 2500 | 融合终端平均 |
| 同调怪兽（Lv8） | 3000 | 2500 | 标准Lv8同调 |

**计算公式**：
```
# ATK_BECOME targeting opponent monsters
if scope contains CONTROL:OPPONENT:
    # Step 1: Determine estimated_ATK based on scope qualifiers
    if scope contains MONSTER_CARD_TYPE:LINK:
        estimated_ATK = 2200  # Linked monster average
    elif scope contains MONSTER_CARD_TYPE:XYZ:
        estimated_ATK = 2500  # Xyz monster average (default R4)
    elif scope contains MONSTER_CARD_TYPE:SYNCHRO:
        estimated_ATK = 2800  # Synchro monster average
    elif scope contains MONSTER_CARD_TYPE:FUSION:
        estimated_ATK = 2800  # Fusion monster average
    elif scope contains LEVEL >= 7:
        estimated_ATK = 2800  # High-level monster
    elif scope contains LEVEL >= 5:
        estimated_ATK = 2500  # Mid-level monster
    else:
        estimated_ATK = 1800  # Default lower monster
    
    # Step 2: Calculate value with opponent discount
    if target_value == 0:
        # Value = negative of estimated ATK, discounted by opponent_factor
        ATK_BECOME_value = -(estimated_ATK / 500 * 0.4) * 0.6
        # 0.6 discount reflects: "effect value depends on opponent's ATK;
        # if opponent's monster already had low ATK, gain is minimal"
    else:
        ATK_BECOME_value = (target_value - estimated_ATK) / 500 * 0.4
    
    # Step 3: Mark estimation source for transparency
    ATK_BECOME_value.estimation_source = ENV_METAKNOWLEDGE
    # Distinguishes from TEXT_EXTRACTABLE values (which come from mechanical extraction)
```

**管弦乐琴示例**：
```
# ATK_BECOME(0) targeting "对方场上连接状态的表侧表示怪兽"
scope = [CONTROL:OPPONENT, LINK_STATE:LINKED, BATTLE_POSITION:FACEUP, MONSTER_CARD_TYPE:LINK]
→ MONSTER_CARD_TYPE:LINK detected → estimated_ATK = 2200
→ ATK_BECOME_value = -(2200 / 500 * 0.4) * 0.6 = -1.056
→ Normalized: -1.056 * 0.1 (PROTECTION scaling) ≈ -0.11
# Context: Orcustrion's own ATK is 3000 (BATTLE_STAT_VALUE ≈ 3.0)
# The -0.11 opponent ATK reduction is marginal relative to the card's total ICP
```

**DEF_BECOME 对称逻辑**：
```
# Same logic applied with opponent DEF estimation
if scope contains CONTROL:OPPONENT:
    estimated_DEF = ... (same table as above, DEF column)
    DEF_BECOME_value = -(estimated_DEF / 500 * 0.35) * 0.6
```

**设计原则1透明度标记**：
- `opponent_atk_estimation_source` 字段标记估算来源：
  - `ENV_METAKNOWLEDGE`：基于环境元知识的估算（如"链接怪兽平均ATK≈2200"）——此为默认值
  - `TEXT_EXTRACTABLE`：从效果文本中可直接提取原ATK（如"以对方场上1只攻击力3000的怪兽为对象"——原ATK=3000是文本显式声明的，非估算）
- 在最终评分报告中，所有`ENV_METAKNOWLEDGE`标记的值以注释形式标注"[估算]"，维护框架透明度
- 此边界不是框架设计缺陷——任何纯文本解析系统都会遇到"对方场上未知变量"的问题。框架的处理策略（使用保守默认值+透明标记）是合理的

**ATK_GAIN 永久/临时区分规则**：
- 检测效果文本中是否包含时间限制关键词：`直到回合结束`、`直到结束阶段`、`直到这个回合的结束`、`这个回合内`、`这回合`、`本次战斗中`、`直到结束流程`
- 若含上述任一关键词 → 自动归类为 TEMPORARY 子类型（价值 ×0.7）
- 若无时间限制关键词 → 归类为 PERMANENT 子类型（完整价值）
- 同理适用于 DEF_GAIN、ATK_LOSE_OPPONENT 子类型
- 注：部分卡的效果文本使用 "XXX怪兽的攻击力直到回合结束时上升XXX" 等变体，需一并匹配

**动态 ATK 上升量的通用估算方法论**（针对上升量依赖外部变量而非固定数值的效果）：

当 ATK_GAIN 的上升量无法从文本中直接提取为固定数字时（如"上升作为融合素材的怪兽的原本等级合计×100"），使用以下通用推导流程：

1. **识别依赖变量**：从效果文本中提取 ATK 变化所依赖的变量类型
   - 依赖素材等级/攻击力/守备力 → 需估算素材的典型值
   - 依赖场上/墓地/除外/手卡中的卡数量 → 使用阶段期望值
   - 依赖自身其他属性（如"等级×200"）→ 直接使用卡片已知等级
   - 依赖 LP 差值 → 使用 LP 期望差值（约 3000）

2. **素材典型值估算表**（当依赖素材时）：

| 素材约束 | 推定Level | 推定ATK | 说明 |
|---------|----------|---------|------|
| 精确卡名（如"阿不思的落胤"） | 查该卡实际等级，若数据库中可查则使用 | 查该卡实际ATK | 固定值，精确 |
| 字段约束（如"「教导」怪兽"） | 该字段怪兽等级中位数（通常4~6） | 该字段怪兽ATK中位数 | 需扫描D或外部数据库 |
| 等级约束（如"等级4以下"） | 约束范围中位数（如2.5星 → 取3） | 该范围内怪兽ATK中位数 | |
| ATK约束（如"攻击力2500以上"） | 4~8（高ATK怪兽典型等级范围），取6 | 3000（高ATK怪兽典型值中位） | 高ATK怪兽通常等级也高 |
| 种族约束（如"龙族怪兽"） | 该种族等级中位数 | 该种族ATK中位数 | |
| 无约束（"任意怪兽"） | 4（全怪兽等级中位数） | 1500（全怪兽ATK中位数） | 使用游戏全局默认值 |

3. **数量估计**（当依赖计数时）：
   - "自己墓地的怪兽数量×X" → 假设回合3~4，墓地怪兽 3~5 只 → 取中位 4
   - "除外的自己的卡的数量×X" → 假设 2~4 张 → 取 3
   - "对方场上的怪兽数量×X" → 假设 1~2 只 → 取 1.5
   - **"超量素材数量×X"**（新增） → 假设素材数 = 1.5（超量召唤刚完成时素材数为 2，之后可被取除。期望素材数取 2 和 1 的中间值 1.5）。若卡自身有效果可主动取除素材，则期望素材数下调至 1.0

4. **最终估算**：
   - ATK 上升量 = Σ(每个依赖变量的典型值) × 系数
   - 若变量有上限（如"最多上升3000"），取 min(估算值, 上限)
   - 若变量有下限（如"上升"无上限），直接使用估算值

5. **示例："灰烬龙 落胤龙" 效果①**：
   - 依赖：素材怪兽的原本等级合计 × 100
   - 素材1：「阿不思的落胤」Level 4（精确卡名）
   - 素材2：攻击力2500以上的怪兽 → Level 推定 6
   - 合计等级 = 4 + 6 = 10 → ATK 上升 1000
   - ATK_GAIN 价值 = 1000/500 × 0.4 = **0.8**

6. **置信度标记**：
   - 动态估算的价值标记 `estimated=true`
   - 在 ICP 聚合时可选择对 estimated 原子应用 ×0.9 的不确定性折扣
   - 若依赖变量涉及对手状态 → ×0.85（对手可反制）

##### K1. 等级/阶级变化（LEVEL_CHANGE）

判定边界：怪兽的等级（或阶级）被效果主动改变。区别于"等级作为素材条件"的静态匹配——这是动态的等级操作效果。

提取模式（简体中文）：
```regex
(等级|星级)(变成|变为|上升|下降)(\d+)
(这张卡的)?(等级|星级)(变成|变为)(\d+)星
```

子类型及价值：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| LEVEL_CHANGE_SELF | 0.3 × \|目标等级 - 原等级\| | 自身等级变化（双向），绝对值越大越有价值。如Lv6→Lv4 → 0.3×2=0.6 |
| LEVEL_CHANGE_OTHER | 0.5 × \|目标等级 - 原等级\| | 改变其他怪兽等级（战略价值更高：可调整同调等级、适配超量召唤等） |
| LEVEL_MODULATION | 0.8 | 等级变为任意值（如"这张卡的等级变成1~8的任意等级"），灵活性更高 |
| LEVEL_INCREASE_SELF | 0.2 × 上升量 | 自身等级上升（如"等级上升1星"），正向变化 |
| LEVEL_DECREASE_SELF | 0.25 × 下降量 | 自身等级下降（如"等级下降1星"），通常用于适配超量召唤 |
| LEVEL_CHANGE_SELF_UNTIL_END | 0.2 × \|目标-原等级\| | 临时等级变更（含"直到回合结束"等时限文本），价值×0.7 |

**来源位置乘数**：
- 自身等级变更：source_location_multiplier = 1.0（无外部来源概念）
- 改变其他怪兽等级：source_location_multiplier = 1.0（影响场上对象）

**等级变更的战略价值**：
- 超量召唤等级对齐：Lv6→Lv4 使此卡可直接参与R4超量召唤 → 额外 +0.3 synergy bonus
- 同调召唤等级调整：调整自身/他者等级以凑出目标等级 → 在SYN中额外触发trait_synergy
- 仪式召唤凑星：变更等级以满足仪式魔法要求的合计等级
- 规避等级限制效果：如规避"等级4以下的怪兽不受影响"类效果

---

##### K2. 表示形式变更（BATTLE_POSITION_CHANGE）

判定边界：将场上怪兽的表示形式从攻击表示变为守备表示（或反之），或将怪兽变为里侧守备表示。
区别于"控制权转移"（TAKE_CONTROL/GIVE_CONTROL）和"去除"（REMOVAL）——表示形式变更不改变怪兽的控制者，也不将怪兽从场上移除。

提取模式（简体中文）：
```regex
(变成|变为|变更)(守备表示|攻击表示|里侧守备表示|表侧攻击表示|表侧守备表示)
```

子类型及基准价值：

| 子类型 | 价值（每只） | 说明 |
|--------|------------|------|
| TO_DEFENSE | 0.9 | 将1只怪兽变为守备表示。防御用途：将对方高ATK怪兽转守使其无法攻击且暴露低DEF；保护用途：将自己怪兽转守避免战斗破坏 |
| TO_ATTACK | 0.7 | 将1只怪兽变为攻击表示。进攻用途：将对方守备怪兽转攻使其暴露于战斗破坏 |
| TO_FACEDOWN | 1.2 | 将1只怪兽变为里侧守备表示。重置用途：改变表示形式可重置某些状态（如"1回合1次不会被战斗破坏"——转里侧后再反转回来可重新获得效果）；干扰用途：对方怪兽变为里侧后无法发动效果或作为素材 |
| TO_FACEUP | 0.8 | 将1只里侧怪兽变为表侧（攻击或守备，视文本而定） |
| TO_DEFENSE_OPPONENT_ALL | 2.5 | 将对方场上全部攻击表示怪兽变为守备表示（群体干扰） |

**取对象修正**：
- 若文本含"以...为对象"（取对象）→ 价值 × 0.85（可被对象抗性规避）
- 若文本不含取对象（如"对方场上的怪兽全部变成守备表示"）→ 价值 × 1.2（非取对象群体效果）

**可主动触发修正**：
- 若效果可在任意主要阶段主动发动（如起動效果或通常魔法）→ 价值 × 1.1（灵活性高）
- 若效果限定为攻击宣言时触发 → 价值 × 0.9（时机受限于战斗阶段）

**战术价值说明**：
- 配合贯通伤害：将对方转守后利用有贯通效果的怪兽打出伤害 → 在SYN的TI/TO中额外触发联动
- 重置效果状态：将怪兽转里侧再反转可重置"1回合1次"等效果限制
- 规避战斗破坏：将攻击怪兽转守以保护LP或关键怪兽
- 暴露低DEF：利用守备力通常低于攻击力的特点，转守后战斗破坏对方怪兽

**来源位置乘数**：
- 表示形式变更通常作用于场上怪兽 → source_location_multiplier = 1.0（FIELD）
- 若效果从灵摆区发动（如灵摆效果中的表示形式变更）→ source_location_multiplier 使用 PENDULUM_ZONE(1.2)

---

##### K3. 指示物驱动动态ATK/DEF增益估算（COUNTER_ATK/DEF·P45新增·GAP-19修复）

当ATK/DEF增益依赖指示物数量时（如"攻击力上升这张卡的魔力指示物数量×1000"），需要估算期望指示物数量：

```
# 指示物期望值估算
expected_counters = initial_place + per_turn_accumulation × expected_turns_on_field
# initial_place：效果文本中"放置X个XX指示物"的初始量
# per_turn_accumulation："每次XX，放置1个"的每回合期望累积（默认1.0/回合）
# expected_turns_on_field：怪兽期望存活回合数（默认2.5回合）

# 若无法从文本提取初始量 → default_expected = 2.0（保守估计）
# 若指示物可作为cost被取除 → expected_counters × 0.7（部分指示物被消费）

# 最终ATK增益 = expected_counters × per_counter_value
# 例：魔力指示物数量×1000，期望3个→ ATK=3000
# ATK_GAIN_value = 3000/500 × 0.4 = 2.4（期望值，标记 estimated=true, ×0.9不确定性折扣≈2.16）
```

**提取正则**：`(?:攻击力|守备力)上升(?:这张卡的)?(.+?)指示物数量×?(\d+)`

**对受影响卡数的估算**：~150张（含指示物联动ATK/DEF的卡）。

---

##### K4. 属性赋予/变更（ATTRIBUTE_CHANGE）

判定边界：将场上（或墓地/手卡中）怪兽的属性变更为指定属性。区别于"属性作为素材条件"的静态匹配——这是动态的属性操作效果。

提取模式（简体中文）：
```regex
(属性|也?可以?)(变成|变为|当作|也当作|视为)(光|暗|地|水|炎|风|神)属性
```

子类型及基准价值：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| ATTRIBUTE_CHANGE_SELF | 0.4 | 改变自身属性（如"这张卡的属性也当作「暗」使用"）。价值低因为通常用于配合其他卡的属性要求 |
| ATTRIBUTE_CHANGE_OTHER | 0.6 | 改变其他怪兽属性（战略价值更高：可适配属性限制的素材条件、触发属性相关效果） |
| ATTRIBUTE_GRANT_ALL | 1.2 | 赋予全场/自己场上全部怪兽某属性（群体属性赋予，配合属性联动卡组） |
| ATTRIBUTE_CHANGE_GY | 0.5 | 改变墓地中怪兽的属性（如"墓地的这张卡的属性也当作「暗」使用"） |

**战术价值说明**：
- 适配素材条件：改变属性以满足特定融合/同调/超量怪兽的属性要求 → 在SYN中触发trait_synergy
- 触发属性联动：使怪兽满足属性相关的效果条件（如"暗属性怪兽才能发动的效果"）
- 规避属性限制：使对方怪兽变为某属性以适用我方的属性克制效果

---

##### K5. 种族赋予/变更（RACE_CHANGE）

判定边界：将场上（或墓地中）怪兽的种族变更为指定种族。

提取模式（简体中文）：
```regex
(种族|也?可以?)(变成|变为|当作|也当作|视为)([\u4e00-\u9fff]+)族
```

子类型及基准价值：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| RACE_CHANGE_SELF | 0.4 | 改变自身种族 |
| RACE_CHANGE_OTHER | 0.6 | 改变其他怪兽种族 |
| RACE_GRANT_ALL | 1.2 | 赋予全场/自己场上全部怪兽某种族 |
| RACE_CHANGE_GY | 0.5 | 改变墓地中怪兽的种族 |

**战术价值说明**：
- 适配种族限制素材条件 → 在SYN中触发trait_synergy
- 触发种族联动效果（如"兽族怪兽才能装备"等）
- 自身种族变更可改变此卡受种族限制的效果范围

---

##### L. 追加攻击

| 效果 | 价值 |
|------|------|
| EXTRA_ATTACK_MONSTER | 1.5（每多1次怪兽攻击） |
| ATTACK_ALL_MONSTERS | 3.0（可攻击全部对手怪兽） |
| ATTACK_DIRECTLY | 1.5 |
| PIERCING | 1.0（贯通伤害） |
| DOUBLE_BATTLE_DAMAGE | 1.0 |

##### M. 衍生物（TOKEN）

| 效果 | 价值（每只） |
|------|------------|
| GENERATE_TOKEN_SELF_FIELD | 1.3 |
| GENERATE_TOKEN_OPPONENT_FIELD | -0.5（给对方送场值） |

##### N. 放置指示物（COUNTER）

| 效果 | 价值（每个） |
|------|------------|
| PLACE_COUNTER | 0.3 |

##### O. 叠放为超量素材（ATTACH_AS_XYZ_MATERIAL）

判定边界：将满足条件的卡从手卡、场上（表侧表示）、墓地等区域移动到超量怪兽下方作为超量素材。这不是"送去墓地"、不是"除外"、不是"回手/回卡组"，而是一种特殊的跨区域移动。超量素材被取除时不算"从场上离开"，叠放时也不算"离场"（对素材卡而言）。

提取模式（简体中文）：
```regex
(把|将).{0,30}作为.{0,10}超量素材
(在.{0,10}下面重叠|重叠在.{0,10}下面)
(叠放|作为素材取除的代替)(?!.*取除)
```

子类型及价值：

| 子类型 | 来源 | 价值（每只） | 说明 |
|--------|------|------------|------|
| ATTACH_FROM_HAND | 手卡 | 0.8 | 将手卡中的怪兽叠放，节省通召但消耗手卡资源 |
| ATTACH_FROM_FIELD | 场上（表侧表示） | 1.0 | 自身已在场上，叠放后可被取除利用 |
| ATTACH_FROM_GY | 墓地 | 1.2 | 从墓地回收并转化为素材，相当于 RECOVER_TO_XYZ_MATERIAL |
| ATTACH_FROM_DECK | 卡组 | 2.0 | 从卡组直接叠放（极为稀有，压缩卡组+直接获取素材） |
| ATTACH_FROM_BANISH | 除外区 | 1.5 | 从除外区叠放，回收除外资源 |
| ATTACH_MULTI_SOURCE | 复合来源（如手卡+场上+墓地） | 按各来源加权平均 | 如"雷电邻居"的②效果 |

**复合来源价值计算**：
- 若效果同时从多个区域取素材（如"包含场上的这张卡的自己的手卡·场上·墓地2只"）
- value = Σ(各来源价值 × 各来源分别取的数量 / 总数量)
- 例：从场上取1只(1.0) + 从墓地取1只(1.2) → (1.0×1 + 1.2×1) / 2 = 1.1（每只）

**数量提取**：匹配 "(\d+)只" 或 "最多(\d+)只"。

**适用范围匹配**（scopes AND 条件）：
```regex
# 种族、属性、等级的复合条件
# 如"雷族·光属性·4星怪兽" → scopes = [RACE:"雷族", ATTRIBUTE:"光", LEVEL:"4"]
```

ATTACH_AS_XYZ_MATERIAL 的价值本质是**资源形态转换**：
- 将"可使用但未上场"的资源（手卡/墓地）转为"可用作弹药"的超量素材
- 素材可以被后续取除发动强力效果（相当于延迟收益）
- 价值不应等同于 REMOVAL（不是去除），也不等同于 SPECIAL_SUMMON（不是特召）
- 基准乘数 0.7：叠放的单卡价值低于直接上场/检索，但高于纯堆墓

##### EE. 元效果赋予（MetaEffectGrant·P54新增·ARCH-1）

| 子类型 | base_value | 说明 |
|--------|-----------|------|
| META_SPELL_SPEED_UPGRADE | 3.0~5.0 | 将其他卡效果从SS1升级为SS2（"变成对方回合也能发动"） |
| META_SPELL_SPEED_DOWNGRADE | 2.0~3.0 | 将其他卡效果从SS2降级为SS1 |
| META_ACTIVATION_TIMING_EXPAND | 2.0~4.0 | 扩展其他效果的可用时间窗口 |
| META_PROTECTION_GRANT | 1.5~3.5 | 赋予其他卡免疫/抗性（区别于H2自免疫） |
| META_ATK_DEF_AURA | 0.5~2.0 | 光环型ATK/DEF修改 |
| META_NEGATION_IMMUNITY_GRANT | 2.0~3.0 | 赋予其他卡"效果不会被无效化"的属性 |

元效果的价值公式：`value = Σ(被影响卡i的受影响维度价值增量 × reachability_i) / len(D)`。
具体计算流程见§2.3.2（Meta-Effect Subsystem）。

提取正则：从PASSIVE_META_GRANT触发条件（§2.3.3）的效果文本中自动检测"赋予他者属性"模式。

---

#### 3.2.2 负收益原子（费用与自我惩罚）

> **code_gen_ident 全量目录（Phase B 对齐代码 `scorer/model/card/_enums_cost.py`，P52-ARCH-5）**：下表为代码枚举全部成员（45），语义取自代码注释；「留白」= 框架正文尚无该成员设计定义值，属 Phase B 待补。

| code_gen_ident | 语义（代码注释） | 定义状态 |
|----------------|------------------|----------|
| COST_TRIBUTE |  | 见正文 |
| COST_TRIBUTE_SELF |  | 见正文 |
| COST_TRIBUTE_OPPONENT |  | 见正文 |
| COST_TRIBUTE_THRESHOLD |  | 见正文 |
| COST_DISCARD |  | 见正文 |
| COST_DISCARD_SPECIFIC |  | 见正文 |
| COST_DISCARD_WITH_RACE |  | 见正文 |
| COST_DISCARD_WITH_ATTRIBUTE |  | 见正文 |
| COST_DISCARD_WITH_ARCHETYPE |  | 见正文 |
| COST_DISCARD_WITH_TYPE |  | 见正文 |
| COST_SEND_TO_GY |  | 见正文 |
| COST_SEND_TO_GY_FROM_DECK |  | 见正文 |
| COST_SEND_SELF_TO_GY |  | 见正文 |
| COST_SEND_SELF_TO_GY_FROM_HAND |  | 见正文 |
| COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY |  | 见正文 |
| COST_BANISH |  | 见正文 |
| COST_BANISH_FROM_HAND |  | 实现值 0.8（cost_extractor，框架正式设计待补） |
| COST_BANISH_SELF |  | 见正文 |
| COST_BANISH_SELF_FROM_FIELD |  | 见正文 |
| COST_BANISH_SELF_FROM_GY |  | 见正文 |
| COST_BANISH_DECK_TOP |  | 见正文 |
| COST_BANISH_FROM_DECK_NAMED |  | 见正文 |
| COST_LP |  | 见正文 |
| COST_SELF_LP_HALF |  | 见正文 |
| COST_NO_BATTLE_DAMAGE |  | 见正文 |
| COST_DETACH_XYZ_MATERIAL |  | 见正文 |
| COST_DETACH_XYZ_MATERIAL_MULTI |  | 见正文 |
| COST_DESTROY_SELF |  | 见正文 |
| COST_DESTROY_OWN |  | 见正文 |
| COST_RETURN | P52-ARCH-3: 回到手卡/卡组旧卡合并变体 | 见正文 |
| COST_RETURN_TO_DECK |  | 见正文 |
| COST_RETURN_TO_HAND |  | 见正文 |
| COST_REMOVE_COUNTERS |  | 见正文 |
| COST_FUSION_MATERIAL_DECK |  | 见正文 |
| COST_FUSION_MATERIAL_FIELD |  | 见正文 |
| COST_FUSION_MATERIAL_HAND |  | 见正文 |
| COST_SYNCHRO_MATERIAL_FIELD |  | 见正文 |
| COST_SYNCHRO_MATERIAL_HAND |  | 见正文 |
| COST_XYZ_MATERIAL_FIELD |  | 见正文 |
| COST_LINK_MATERIAL_FIELD |  | 见正文 |
| COST_SKIP_DRAW_PHASE |  | 见正文 |
| COST_SKIP_MAIN_PHASE |  | 见正文 |
| COST_SKIP_BATTLE_PHASE |  | 见正文 |
| COST_END_BATTLE_PHASE |  | 见正文 |
| COST_REVEAL_WITH_ATTRIBUTE | 把手的X属性怪兽给对方观看（如征服斗魂 蛟龙②） | 见正文（eaec103 提取，ICP 侧代价因子恒 1.0，见 _effect_icp_chain.COST_MULT） |

##### O. 费用（COST）

费用是效果发动的代价，在语法上位于"才能发动"之前。所有费用原子默认价值为负。

**"软费用"（Soft Cost）概念**：部分费用操作虽然在语法上是cost，但其**副作用可能是正面的**（或至少不是纯负面的）。对cost原子做二次评估：

1. **堆墓型费用**（COST_SEND_TO_GY_FROM_DECK）：若被送墓的卡属于 D 中存在 ≥1 张可被此操作触发正面墓地效果的卡 → cost扣分减半（如 -1.0 → -0.5）
2. **丢弃型费用**（COST_DISCARD）：若 D 中存在 ≥1 张被丢弃时触发正面效果（ON_DISCARD）的卡 → cost扣分减半（如 -2.5 → -1.25）
3. **解放型费用**（COST_TRIBUTE）：若被解放的怪兽在 D 中存在 ≥1 张被解放时触发正面效果（ON_TRIBUTED）的卡 → cost扣分减半（如 -2.0 → -1.0）
4. **除外型费用**（COST_BANISH_SELF_FROM_FIELD / COST_BANISH_SELF_FROM_GY）：若 D 中存在 ≥1 张被除外时触发正面效果的卡 → cost扣分减半。**P49-FIX-6细化**：软费用半减规则分别应用于两个子类型——COST_BANISH_SELF_FROM_FIELD半减后=-1.5，COST_BANISH_SELF_FROM_GY半减后=-0.75。若C的activation_source=GY且自身是"从墓地除外以触发效果"的模式（如科尔奇卡），则COST_BANISH_SELF_FROM_GY的软费用判定还应检查：C除外后自身是否进入可触发其他效果的位置（如C有除外区联动效果）→若有，扣分进一步减至1/3（-0.5）
5. **自身送墓型费用**（COST_SEND_SELF_TO_GY）：若该卡在墓地有正面效果（如可从墓地 SS_SELF_FROM_GY、RECOVER 等）→ cost扣分减半（如 -2.5 → -1.25）。判定：检查 parsed_C.effects 中是否有 source_locations 含 GY 的正收益原子 → 若有，此费用具有"转化价值"（送墓不是纯亏，而是将卡移动到可利用的位置）

软费用的"半减"仅应用于 ICP 中的 cost_atom 价值，不改变 cost 的语法标签。
若 D 中触发正面效果的卡 ≥3 张 → 扣分进一步减至 1/3。

**P45新增·DIV-2修复 — 软费用机制→SYN迁移（cost_synergy_migration）**：

软费用半减在原理上导致**双重计数**——被解放怪兽的正面效果已在其自身ICP中计分，若再在发动卡的cost中减半，相当于同一正面效果被计入两次。修复规则：
1. **ICP中保留原始cost值**（不减半），确保单卡ICP反映的是"此卡自身"的价值，不掺杂其他卡的贡献
2. **SYN维度新增 cost_synergy_bonus**（§5.2 TI-TO匹配）：当C的cost类型与D中某卡的触发条件匹配时（如C有COST_TRIBUTE且D中有ON_TRIBUTED正面效果），产生cost_synergy_bonus = Σ(被触发卡的正面效果价值 × 0.2)
3. 示例（巳剑之勾玉 + 天丛云之巳剑）：巳剑之勾玉bullet1 COST_TRIBUTE(-2.0)→天丛云之巳剑ON_TRIBUTED正面效果(ATK增益等，价值约1.5)→cost_synergy_bonus = 1.5×0.2 = 0.3（在SYN中加分，而非在ICP中减cost）
4. 此迁移消除约500张卡的ICP虚高问题（所有含COST_TRIBUTE且D中有被解放触发正面效果怪兽的卡）

**费用筛选修正（Filtered Cost Adjustment）**：
当费用操作带有属性/种族/字段/卡片类型等筛选条件时，可选卡池缩小，费用负担更重。修正规则：
- 属性筛选（如"丢弃1只风属性怪兽"）→ 基准值 × 1.12（可选池缩小约30%）
- 种族筛选 → × 1.12
- 字段筛选 → × 1.16
- 卡片类型筛选（如"丢弃1只怪兽"）→ × 1.08
- **精确卡名筛选（P44新增·GAP-2/DIV-2修复）**：当费用文本要求"原本卡名是「XX」"或"「XX」的自己场上的怪兽"时——可选池收窄至全卡池中仅1张（或少数同名卡）。这是费用筛选中最极端的形式，修正值 × 2.0（可选池从全卡池缩至1~3张）。提取正则：`原本卡名是「([^」]+)」的` / `「([^」]+)」的(自己|对方)场上的怪兽`。提取后，cost_atom的value × EXACT_NAME筛选修正 = ×2.0。此修正与字段筛选（×1.16）不是替代关系——若cost同时含EXACT_NAME和ARCHETYPE（即卡名中已含字段信息），仅取EXACT_NAME修正（更严厉的惩罚覆盖较宽松的字段惩罚，不叠加）
- 复合筛选（如"丢弃1只风属性·机械族怪兽"）→ 取最严约束 × 1.2
- 但若 D 中符合筛选条件的卡 ≥ 5 张 → 修正取消（可选池足够大，约束影响可忽略）
- 在软费用机制中，筛选型费用的软费用半减门槛从 1 张提高到 2 张（可选池更窄，更难触发正面效果）

**多目标AND费用建模（P44新增·GAP-2修复）**：

当费用文本含"各"语义（如"把...的自己场上的怪兽各1只解放"），这意味着费用需要同时满足多个精确目标（AND关系），而非任选其一（OR关系）。此AND费用语义比普通OR费用严苛得多：

```
# === P44-GAP-2 多目标AND费用建模 ===
def model_and_cost_targets(cost_text, C):
    """
    当费用文本含"各N只"模式时，所有目标都必须同时存在并被支付。
    此模型覆盖：(1) "各1只解放"——如八云断巳剑；(2) "各1只除外"——如某些多目标除外费用；
    (3) 多个EXACT_NAME目标的AND语义。
    """
    # 检测"各"语义：从.{0,30}各.{0,5}(把|将) / 各把1只 / 各把(\d+)只
    and_pattern = r'(?:从.{0,30})?各.{0,5}(?:把|将)(\d+)只'
    match = re.search(and_pattern, cost_text)
    if not match:
        return None  # 无AND语义，走标准OR费用建模
    
    per_target_count = int(match.group(1))  # 每个目标的数量（如"各1只"→1）
    
    # 提取所有AND目标
    # 模式1：精确卡名列表 "原本卡名是「A」「B」「C」的自己场上的怪兽各1只解放"
    exact_names = re.findall(r'「([^」]+)」', cost_text)
    # 模式2：数量描述 "自己场上的怪兽各1只解放"（泛用AND，非精确卡名）
    
    if exact_names:
        # AND精确卡名费用
        target_count = len(exact_names)
        total_cost_value = target_count * per_target_count * base_cost_value  # e.g. 3 × 1 × (-2.0) = -6.0
        # AND价格溢价：同时需要三张特定卡同时在场的概率远低于简单×数量暗示的成本
        # P(三张特定卡同时在场) = P(单张在场)^3 × 场上同时存在惩罚
        # 保守：取 cost_value × (target_count^(1.5)) 而非 (target_count^1.0)
        and_premium = target_count ** 0.5  # 3张→×1.732倍
        adjusted_cost = total_cost_value * and_premium
        # 八云断巳剑：3 × (-2.0) = -6.0 × 1.732 = -10.4
        
        # EXACT_NAME筛选修正：每个目标可选池收窄至1张
        exact_name_multiplier = 2.0 ** target_count  # 每增加一个EXACT_NAME目标，可行性指数级降低
        # 1张→×2.0, 2张→×4.0, 3张→×8.0
        adjusted_cost *= 2.0  # 取单张EXACT_NAME修正(×2.0)——多个EXACT_NAME的复合修正已在and_premium中反映
        
        return adjusted_cost
    else:
        # 泛用AND费用（非精确卡名，如"自己场上的怪兽各1只解放"）
        target_count = 2  # 默认2（最小AND语义——"各"至少暗示2个目标）
        # 若能从上下文中推断目标数，使用推断值
        total_cost_value = target_count * per_target_count * base_cost_value
        and_premium = target_count ** 0.4  # 泛用AND的溢价低于EXACT_NAME AND
        adjusted_cost = total_cost_value * and_premium
        return adjusted_cost

# === AND费用对cost_atom.value的影响 ===
# 标准COST_TRIBUTE = -2.0/只 → 3只 = -6.0
# 但AND语义+EXACT_NAME费用 → adjusted = -6.0 × 1.732 × 2.0 = -20.8
# 此值远高于简单加和，反映"同时需要三张指定卡在场的极端苛刻性"
# 注意：实际计算中可通过D中同名卡投入量缓和——若D中投入3张同名卡，
# 则P(同时在场)略高，and_premium可下调至 target_count^0.3
```

**AND语义对named_references的影响**：即使费用中的卡名引用（如"天丛云之巳剑"）已通过P44-GAP-4确认纳入named_references提取范围，AND费用语义还意味着：(1) 在§5.8指名关联参考图中，C到每个费用目标的边均为有向边；(2) 这些边在SYN协同度计算中不仅表示关联，还隐含了"C需要目标卡同时在场"的条件——若D中目标卡投入量少，C的实际可出性急剧下降，SYN角色贡献中的"对目标卡的依赖"修正为负数

| 费用类型 | 扣分（每单位） | 说明 |
|---------|--------------|------|
| COST_DISCARD | -2.5 | 丢弃1张手卡 |
| COST_DISCARD_SPECIFIC | -3.0 | 丢弃特定手卡 |
| COST_DISCARD_WITH_ATTRIBUTE | -2.8 | 丢弃1张特定属性的手卡（可选池缩小约30%）|
| COST_DISCARD_WITH_RACE | -2.8 | 丢弃1张特定种族的手卡（可选池缩小约30%）|
| COST_DISCARD_WITH_ARCHETYPE | -2.9 | 丢弃1张特定字段的手卡（可选池缩小约50%）|
| COST_DISCARD_WITH_TYPE | -2.7 | 丢弃1张特定卡片类型的手卡（怪兽/魔法/陷阱）|
| COST_TRIBUTE | -2.0 | 解放自己场上1只怪兽 |
| COST_TRIBUTE_OPPONENT | +2.0 | 解放对方怪兽（这是正收益） |
| **COST_TRIBUTE_VARIABLE** | **-2.0×N_expected** | **（P45新增·GAP-4修复）**可变数量的解放费用——当文本含"等级合计直到变成...为止，把自己场上的怪兽解放"时，解放数量取决于目标怪兽的等级和场上现有怪兽的等级。N_expected = max(1, ceil(target_ritual_level / expected_field_monster_level))。对巳剑之勾玉bullet2：目标Lv8，场上巳剑下级Lv4→N_expected=ceil(8/4)=2→cost=-4.0。期望值估算模型：expected_field_monster_level默认取D中怪兽等级中位数（若无D→默认4） |
| **COST_TRIBUTE_THRESHOLD** | **-2.0×N_expected×converge_factor** | **（P53新增·ARCH-6）阈值收敛型解放费用**——当解放数量不是固定值，而是"直到满足条件X为止"时（如万物创世龙"把攻击力合计和守备力合计的总计直到10000以上的自己场上的怪兽解放"）。cost=base(-2.0)×N_expected×converge_factor，其中：(1) N_expected = ceil(threshold / avg_stat_in_pool)——threshold为阈值（如10000），avg_stat_in_pool为D中怪兽的stat期望值（默认ATK+DEF≈3000→N_expected=4）；(2) converge_factor = 1.0 + 0.1×floor(threshold/2500)——阈值越高，收敛越难（10000→converge_factor=1.4，5000→1.2）。threshold_type枚举：ATK_DEF_SUM（ATK+DEF合计≥X）/ ATK_SUM（ATK合计≥X）/ DEF_SUM（DEF合计≥X）/ LEVEL_SUM（等级合计≥X）。stat_function从cost_text自动提取。与COST_TRIBUTE_VARIABLE（P45）的区别：后者解放数量由目标仪式怪兽等级决定（确定性公式），前者由解放对象的属性值累计决定（需要统计估算）。提取正则：`(?:把|将)(?:攻击力合计|守备力合计|攻击力合计和守备力合计).*?直到(\d+)以上` / `(?:合计|总计)(?:直到|达到|变成)(\d+)以上`。存入threshold_converge_info结构。成本参与ICP cost_atom计分和EFF分母计算（见§3.4.5 threshold_converge_cost·P53-ARCH-6）。**万物创世龙示例**：threshold=10000, threshold_type=ATK_DEF_SUM, N_expected=ceil(10000/3000)=4, converge_factor=1.0+0.1×4=1.4, cost=-2.0×4×1.4=-11.2（基准），乘以availability_factor(0.75)→≈-8.4。此成本反映了"需要凑齐10000 ATK+DEF总和的场上怪兽"的巨大门槛 |
| COST_DESTROY_SELF | -3.0 | 破坏自己场上1张卡 |
| **COST_BANISH_SELF_FROM_FIELD** | **-3.0** | **P49-FIX-6·从场上除外自身**：将自身从场上除外作为费用。卡在场上属于"活跃资源"（已消耗通召权/出场成本），除外意味着完全损失此资源（不能送墓触发遗言、不能回额外卡组再利用）。基准值-3.0（等同COST_DESTROY_SELF，因除外比破坏更不可逆——除外后无法被墓地苏生/回收）。适用条件：cost_text含"把这张卡除外"且activation_source∈{FIELD}（或未声明activation_source且cost_text中无"从墓地"限定） |
| **COST_BANISH_SELF_FROM_GY** | **-1.5** | **P49-FIX-6·从墓地除外自身**：将自身从墓地除外作为费用。卡在墓地属于"死资源"（已离场、不再占用场上卡位），从墓地除外的机会成本远低于从场上除外——不需要通召权、不需要出场保护、不存在"出场后立即牺牲"的隐性亏损。基准值-1.5（约为FIELD版本的一半）。适用条件：cost_text含"把这张卡除外"且(activation_source=GY 或 condition_text含"这张卡在墓地存在的状态" 或 trigger_condition∈{CONDITIONAL_IGNITION_FROM_GY})。
> **P49-FIX-6·位置转移价值建模**：若C从GY除外后进入除外区，且：(a) D中存在可从除外区回收/利用"淘气仙星"字段卡的卡→cost扣分额外+0.3修正（除外不是终点，而是中转站）；(b) C自身有ON_BANISHED触发效果→cost扣分额外+0.5修正（除外自身同时触发自身正面效果，形成自洽闭环）。若(a)(b)同时满足→取max修正值（不叠加，因为两者代表同一逻辑的不同侧面） |
| COST_BANISH_DECK_TOP | -1.5 | 里侧除外卡组上方X张 |
| **COST_BANISH_FROM_DECK_NAMED** | **-3.5** | **（P50新增·FIX-8）从卡组将指定卡名的卡表侧除外**：与COST_BANISH_DECK_TOP（-1.5，里侧随机除外未知卡）本质不同：(1) 表侧除外（卡仍是"可见"的，可被检索/追踪）；(2) 指定卡名（确定性地失去一张特定卡，损失是确定的而非期望的）；(3) 若D中仅投入1张该卡名→永久损失此资源。base_cost=-3.5（比COST_BANISH_DECK_TOP的-1.5更重，比COST_SEND_SELF_TO_GY的-2.5更重，因为除外比送墓更不可逆，且从卡组直接除外比从场上送墓更隐蔽地消耗资源）。若D中投入≥3张该卡名→cost折扣至-2.0（仍有备份可检索）。此成本适用于 INHERENT_SUMMON（Type 2 固有自召）中的资源消耗（如"从手卡·卡组把1只「究极宝玉神 虹龙」除外"，2026-08-13 迁移：原写 SUMMON_RULE，Type 1 纯限制无 cost），通过named_card_summon_cost参与ICP和EFF计算（见§3.4、§7 P50-FIX-4）。提取正则：`从(?:手卡·卡组|卡组)把(\d+)只「([^」]+)」除外`——数量默认为1，卡名从「」提取。在§4.6 deckbuilding_constraints中与此成本联动评估卡组建设约束 |
| COST_RETURN_TO_DECK | -1.5 | 回卡组1张 |
| COST_LP | -0.5 / 1000 LP | 支付基本分 |
| COST_SELF_LP_HALF | -4.0 | LP 减半 |
| COST_SEND_TO_GY_FROM_DECK | -1.0 | 从卡组送墓 |
| COST_SKIP_BATTLE_PHASE | -2.0 | 跳过战阶 |
| COST_SKIP_DRAW_PHASE | -2.5 | 跳过抽卡阶段 |
| COST_SKIP_MAIN_PHASE | -3.0 | 跳过主要阶段 |
| COST_NO_BATTLE_DAMAGE | -1.0 | 此回合战斗伤害变成0 |
| COST_END_BATTLE_PHASE | -1.0 | 结束战斗阶段 |
| COST_DETACH_XYZ_MATERIAL | -0.8 | 取除1个超量素材（每取除1个） |
| COST_DETACH_XYZ_MATERIAL_MULTI | -0.8×N | 取除N个超量素材。**P30新增·GAP-3**：当 N 为「任意数量」（文本含"任意数量取除"而非固定数字）时，使用期望策略模型估算 N：`N_estimated = max(1, floor(剩余素材期望数 × 0.7))`。剩余素材期望数 = total_materials − 已消耗素材估计。出场时 total_materials = 2（默认，若素材要求为"2只以上"→取2；若为"3只以上"→取3）。已消耗素材估计 = Σ(同一卡的其他效果的每次 COST_DETACH 消耗期望)。若 C 有其他取除固定数量素材的效果（如"取除1个素材"），已消耗=1×该效果的期望使用次数。若 C 本身无其他取除效果 → 已消耗=0。边际收益-成本均衡点：若 ATK_GAIN_TEMPORARY 的收益也依赖同一 N（如"上升取除数量×X"），N_estimated = max(1, floor(total_materials × 0.5))（玩家通常不会取尽所有素材，保留至少1个维持 ATK 增益）。最终 N 的值同时用于 cost（-0.8×N）和 ATK/DEF/LP 增益计算 |
| COST_FUSION_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为融合素材（资源转化，介于解放-2.0和送墓-1.0之间。素材送墓后可触发墓地效果，具有转化价值） |
| COST_FUSION_MATERIAL_HAND | -2.0 | 将手卡1只怪兽作为融合素材（类似丢弃，但融合结果是资源转化非纯亏） |
| COST_FUSION_MATERIAL_DECK | -1.0 | 从卡组将融合素材送去墓地（如"从卡组把融合素材怪兽送去墓地"。来源成本更低，扣分更少。素材送墓后可用于其他墓地效果） |
| COST_SYNCHRO_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为同调素材 |
| COST_SYNCHRO_MATERIAL_HAND | -2.0 | 将手卡1只怪兽作为同调素材 |
| COST_XYZ_MATERIAL_FIELD | -1.0 | 将场上1只怪兽作为超量素材（素材叠在下方可再利用作弹药） |
| COST_LINK_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为链接素材 |
| COST_SEND_SELF_TO_GY | -2.5 | 将自身从场上送去墓地（如"把场上的这张卡送去墓地才能发动"）。区别于 COST_TRIBUTE（-2.0，解放有特定规则语义）和 COST_DESTROY_SELF（-3.0，破坏触发遗言/可被代破规避）。送墓自身是确定性的、不可规避的资源消耗，介于解放和破坏自身之间。若此卡在墓地有正面效果（如 SS_SELF_FROM_GY、RECOVER 等），软费用机制可使扣分减半（-1.25）。提取规则：文本含"把场上的这张卡送去墓地"+"才能发动"→ COST_SEND_SELF_TO_GY |
| **COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY** | **-2.0** | **P52新增·FIX-1·送永续魔陷去墓地**：将自己场上表侧表示的永续魔法/永续陷阱卡送去墓地作为费用。**经济模型**：牺牲永续卡的完整成本 = card_acquisition_cost（抽到/检索到该永续魔陷的-1.0手卡优势）+ activation_cost（占据一个魔陷区位置，-0.3机会成本）+ foregone_future_value（该永续卡后续每回合将产出的持续价值流，保守估计等于1.0×期望在场回合数1.5=-1.5）。base_cost取-2.0（保守，介于COST_DESTROY_OWN(-1.2，破坏自己怪兽)和COST_SEND_SELF_TO_GY(-2.5，牺牲自身)之间）。**与COST_DESTROY_OWN的区别**："送去墓地"不等于"破坏"——破坏可被代破/不会被破坏免疫阻挡，"送去墓地"不可阻挡。两者的游戏机制不同，不可混用。"送去墓地"是确定性的资源牺牲（无免疫/代破可规避），比"破坏"更重。**scope限制修正**（P52-FIX-3联动）：(1) 若cost_text含"表侧表示"限定→可选池排除里侧永续卡，可选池缩小约30%→cost乘以×1.15；(2) 若含"永续魔法或者永续陷阱"限定→排除通常魔法/装备/场地/反击陷阱等，可选池缩小约50%→cost乘以×1.12（较小修正因永续卡本身在场上占比较高）；(3) 若含"自己场上"限定→仅己方资源，但不影响可选池大小（对方永续卡本就不能被自己作为cost）。复合scope：1.15×1.12≈×1.29→effective_cost≈-2.0×1.29=-2.58。**availability_factor**：cost_target_availability = D中永续魔陷密度 × 平均在场概率。若D中永续魔陷≤2张→availability_factor≈0.3（难以支付）；3~6张→≈0.55；≥7张→≈0.80（几乎总是可支付）。**cost条件稀缺性惩罚**：conditional_cost_penalty = base_cost × (1 - availability_factor)参与EFF分母计算（§7 P52-FIX-5）。提取正则（主解析器）：`把自己场上(?:存在)?的(\\d)张表侧表示的永续魔法或者永续陷阱卡送去墓地`；提取正则（LegacyFallbackParser §2.7）：`把自己场上存在的(\\d)张表侧表示的永续魔法或者永续陷阱卡送去墓地`。覆盖范围：~80+张使用永续魔陷作为cost的卡片（板块轰击者、真龙拳士 雾动轰等） |
| **CostScopeConstraint** | **（P52新增·FIX-3/10）** | **CostAtom新增字段scope_constraints: List[ScopeCondition]**——存储cost动作的目标筛选条件。与Effect的atom scope（效果目标范围）平行但语义不同：(1) atom scope影响"效果能给谁用"→影响quality_multiplier；(2) cost scope影响"费用能否支付"→影响availability_factor和cost_condition_rarity_penalty。提取流程复用§3.1的scope解析器，但额外标记source_location（cost目标必须在场上/手卡/墓地等）和target_quantity（需要多少张符合条件的目标）。示例：板块轰击者→scope_constraints=[{CARD_TYPE:{CONTINUOUS_SPELL, CONTINUOUS_TRAP}, BATTLE_POSITION:FACEUP, CONTROL:OWN}]。**cost_condition_rarity_penalty公式**：penalty = product(每个scope条件独立缩小因子) - 1.0，其中各scope条件的缩小因子 = 1 / P(该条件在随机场面上满足)。表侧表示→1/0.6≈1.67，永续魔陷→1/0.4≈2.5，自己场上→1/0.9≈1.11，复合≈1.67×2.5×1.11≈4.63→条件极其苛刻。由于"自己场上"和"表侧表示"高度相关（里侧永续卡极少），实际取1.67×1.5≈2.5→cost_condition_rarity_penalty≈1.5（比无条件cost贵1.5倍）。**cost_effective公式**（P52-ARCH-1）：cost_effective = base_penalty × (1 + condition_rarity_penalty) × (1 - synergy_rebate) × availability_factor，其中condition_rarity_penalty从scope_constraints计算，synergy_rebate从cost→TI桥接（§5.2 P52-ARCH-2）计算，availability_factor = deckbuilding_availability × gameplay_availability（P56-FIX-1 分层，直接乘入） |
| **NamedCardCostDependency** | **（P56新增·FIX-5）** | **当cost的scope约束为EXACT_NAME类型时，cost的availability因子必须同时反映deckbuilding层和gameplay层的联合概率**。新增named_card_cost_dependency(C, cost_atom, D)函数：(a) 从cost_atom.scope_constraints中提取EXACT_NAME scope→识别指名卡名；(b) 计算P(card_in_D) = min(1.0, count_in_D/3)（deckbuilding层）；(c) 计算P(card_in_location | card_in_D) = 基于cost的source_location的条件概率（GY≈0.55, FIELD≈0.70, HAND≈0.45, BANISH≈0.15）（gameplay层）；(d) 计算P(card_not_yet_consumed | card_in_D) = 若D中仅1张该卡名→被消耗后二次可用概率≈0.5（需回收手段）；若≥2张→≈0.85；(e) 综合：P(cost_available) = P(in_D) × P(in_location | in_D) × P(not_consumed | in_D)。马格努姆效果②cost例：P(available) ≈ 1.0 × 0.55 × 0.80 ≈ 0.44（远低于"丢弃1张手卡"的≈0.90）。此值替代CostAtom.availability_factor的通用计算，成为EFF的conditional_cost_penalty（P52-FIX-5）和ACC的cost_precondition_detection（P52-FIX-7）的输入。与P56-FIX-1的deckbuilding_availability/gameplay_availability分层联动。覆盖范围：~200+张使用指名卡作为cost的卡片 |
| COST_SEND_SELF_TO_GY_FROM_HAND | -2.0 | **P23新增**：将自身从手卡送去墓地作为费用（如"把手卡·这张卡送去墓地才能发动"）。比从场上送墓（-2.5）扣分略低，因为手卡中的卡尚未上场（未消耗通召权/出场成本），送墓的"机会成本"更低。若此卡在墓地有正面效果→软费用半减至 -1.0。提取规则：文本含"把手卡·这张卡送去墓地"或"把这张卡从手卡送去墓地"+"才能发动"→ COST_SEND_SELF_TO_GY_FROM_HAND |
| **COST_SEND_SELF_TO_GY_COMPOUND** | **P23新增·P1**：费用来源为复合位置（如"把手卡·场上的这张卡送去墓地"）时，取 min(abs(cost_hand), abs(cost_field)) = min(2.0, 2.5) = 2.0。玩家会优先从手卡送（代价更低），因此实际cost取两种来源中代价更小的那个。**此 OR 复合取 min 规则适用于所有复合位置的费用原子**（而非取均值或加权和，因为费用是玩家选择的，玩家会选最优方案）。若"手卡"和"场上的"之间有"各"→ 则是 AND 关系（两手卡各送1张到墓地），改用 AND 规则 |

**召唤素材消耗的提取规则**：
- 从 FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON 效果文本中自动提取素材来源和数量
- 来源判定：
  - 含"手卡" → 生成对应 COST_*_MATERIAL_HAND
  - 含"场上" → 生成对应 COST_*_MATERIAL_FIELD
  - 含"卡组" → 生成对应 COST_*_MATERIAL_DECK（仅融合/仪式常见）
  - 含"墓地" → 生成 COST_FUSION_MATERIAL_GY / COST_SYNCHRO_MATERIAL_GY（扣分更少，约-0.8/只）
- 数量默认值：若文本含"怪兽×2"则2只，含"1只"则1只，含"2只以上"则取2（保守估计），若仅为"自己的手卡·场上的怪兽作为融合素材"且未指定数量 → 默认2只（以最低典型融合素材数量保守估计）
- 若 D 中存在该效果可被充分利用的证据（如融合召唤目标为高价值怪兽），可对素材消耗扣分适用软费用半减

**COST_DETACH_XYZ_MATERIAL 提取规则**：
- 中文模式：`把这张卡(\d+)个超量素材取除` 或 `把这张卡的?(\d+)个超量素材取除`
- 价值 -0.8/个的推理：取除素材比丢弃手卡（-2.5）代价低，因为素材在召唤时已投入，取除是消耗"弹药"而非额外资源
- 精细分析：素材多 → 取除成本低（≈ -0.5），素材少 → 取除成本高（≈ -1.0）。默认取中位值 -0.8

##### P. 自我空场/空手惩罚

| 惩罚 | 扣分 |
|------|------|
| SELF_DESTROY | -3.0（每1张自己场上卡被破坏） |
| SELF_BANISH | -3.5（每1张自己场上卡被除外） |
| SELF_BOUNCE | -2.0（每1张自己场上卡回手） |
| SELF_SPIN | -2.5（每1张自己卡回卡组） |
| DAMAGE_TO_SELF | -0.3 / 1000 LP |

##### Q. 效果修饰器 / Rider（附着在其他原子效果上的条件性负面标记）

Rider 不是独立的原子效果，而是附着在某个正收益原子（通常是 SPECIAL_SUMMON）上的条件性惩罚。它在父原子结算后，当某个后续条件满足时才生效。

| Rider 类型 | 扣分（每张受影响卡） | 附着对象 | 中文模式 | 说明 |
|-----------|---------------------|---------|---------|------|
| RIDER_BANISH_ON_LEAVE | -1.5 | SPECIAL_SUMMON（自身特召） | "这个效果特殊召唤的这张卡从场上离开的场合除外" | 特召后给自身打上"离场=除外"烙印 |
| RIDER_DESTROY_ON_LEAVE | -1.0 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽从场上离开的场合破坏" | 类似但送墓而非除外 |
| RIDER_RETURN_TO_HAND_ON_LEAVE | -0.8 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽...回到手卡" | 临时使用，离场回手 |
| RIDER_SHUFFLE_TO_DECK_ON_LEAVE | -0.8 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽...回到卡组" | |
| RIDER_NEGATE_EFFECTS_AFTER | -1.5 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽的效果无效化" | 召唤后效果被无效 |
| **RIDER_CANNOT_DIRECT_ATTACK** | **-0.2**（P46新增·GAP-5修复） | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽不能直接攻击" | **P46新增**：仅限制直接攻击玩家，不限制攻击怪兽。与RIDER_CANNOT_ATTACK(-0.5，全面禁止)的语义区分：(1) "不能直接攻击"=可以攻击怪兽但不能直接攻击→可用性损失约20%；(2) "不能攻击"=完全不能攻击宣言→可用性损失约50%。提取正则：`(?:这个|此)效果特殊召唤的怪兽不能直接攻击`。判定优先级：先检测"不能直接攻击"→此rider(-0.2)；再回退检测"不能攻击"→RIDER_CANNOT_ATTACK(-0.5)。P46修复前贪婪匹配导致过度扣分约2.5倍。覆盖~20+张卡 |
| RIDER_CANNOT_ATTACK | -0.5 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽不能攻击"（**不含"直接"**）| 限制攻击（P46修复·ISSUE-1）：正则使用否定预查 `不能攻击(?!直接)` 排除"不能直接攻击"变体，防止贪婪匹配导致语义错误泛化 |
| RIDER_DESTROY_END_PHASE | -1.0 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽在结束阶段破坏" | 一次性使用 |
| RIDER_NO_TRIBUTE | -0.3 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽不能为上级召唤而解放" | |
| RIDER_NO_MATERIAL | -0.5 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽不能作为同调/链接/超量素材" | |
| RIDER_CONDITIONAL_LEAVE_MODIFY | -1.2 | SPECIAL_SUMMON / USE_RESTRICTION | "从额外卡组特殊召唤的这张卡被同调召唤使用的场合除外" | **【2026-08-02 标注·死原子】** 条件性离场修改。**代码仅枚举**（`_enums_field.py:115`），parser 不提取、scoring 不计分——无实际参与评分。触发概率 = source_constraint_prob × event_prob 两概率无数值（留白）。建议废弃或补 parser+计分后再启用 |

**Rider 价值计算**：
- Rider 的扣分附加到父原子的价值上：`adjusted_parent_value = parent_value + rider_penalty`
- 若父原子已经很低价值（如 SS_SELF_FROM_HAND = 0.8），加 rider 后可能变为负数（表示该效果净收益为负）
- RIDER_BANISH_ON_LEAVE 的实际含义是"即插即用但无法循环"——降低了 Recursion 潜力
- 触发概率：RIDER_BANISH_ON_LEAVE 的"离场"覆盖所有离场方式（除超量素材取除外），触发概率 = 1.0（几乎必然触发）

**Rider 提取规则**：
```python
# 在解析 SPECIAL_SUMMON 原子时，检查 effect_text 中是否包含 rider 文本
rider_patterns = {
    "RIDER_BANISH_ON_LEAVE": r"(这个|此)效果特殊召唤的这张卡从场上离开的场合除外",
    "RIDER_DESTROY_ON_LEAVE": r"(这个|此)效果特殊召唤的(这张卡|怪兽)从场上离开的场合破坏",
    "RIDER_RETURN_TO_HAND_ON_LEAVE": r"(这个|此)效果特殊召唤的怪兽.*(回到手卡|返回手牌)",
    "RIDER_SHUFFLE_TO_DECK_ON_LEAVE": r"(这个|此)效果特殊召唤的怪兽.*(回到卡组|返回卡组)",
    "RIDER_NEGATE_EFFECTS_AFTER": r"(这个|此)效果特殊召唤的怪兽的效果无效",
    "RIDER_CANNOT_DIRECT_ATTACK": r"(?:这个|此)效果特殊召唤的怪兽不能直接攻击",  # P46新增·GAP-5修复：先匹配"不能直接攻击"
    "RIDER_CANNOT_ATTACK": r"(?:这个|此)效果特殊召唤的怪兽(?:.(?!直接))*不能攻击",  # P46修复·ISSUE-1：排除"不能直接攻击"后匹配
    "RIDER_DESTROY_END_PHASE": r"(这个|此)效果特殊召唤的怪兽.*(结束阶段|结束流程)破坏",
    "RIDER_NO_TRIBUTE": r"(这个|此)效果特殊召唤的怪兽不能(为|作为).*解放",
    "RIDER_NO_MATERIAL": r"(这个|此)效果特殊召唤的怪兽不能作为.*素材",
    "RIDER_IGNORE_SUMMON_COND": r"无视召唤条件",  # 正向加成 ×1.5，非负向扣分
    # === 条件性离场修改（P7修复）===
    "RIDER_CONDITIONAL_LEAVE_MODIFY": r"从额外卡组特殊召唤的这张卡被(同调|融合|链接|超量)召唤使用的场合除外",  # 被动规则：条件满足时替换离场结果
}
```

### 3.3 效果质量乘数

每个原子效果的基础价值乘以以下质量乘数：

**目标范围乘数**：

| 范围类型 | 乘数 | 判定 |
|---------|------|------|
| EXACT_NAME | 0.90 | 效果指定了精确的卡名。**P36新增**：若 scope 同时带有 `exclude_exact_name` 修饰器（如"除了「XX」以外"），quality_multiplier 额外 ×0.92（排除自身卡名后目标池约少1张，对大多数字段范围影响极小，约8%折扣；但对仅指定EXACT_NAME的场景，排除自身后目标池为空 → quality=0，效果无合法目标）。提取正则：`「([^」]+)」以外` / `除了「([^」]+)」`。提取后：(1) 从 scope 组中提取排除的卡名；(2) 设置该 ScopeGroup 的 exclude_exact_name 字段；(3) 判定排除后的目标池大小：若原来的 scope 仅含 EXACT_NAME 且排除的卡名恰好等于该 EXACT_NAME → 目标池为空，quality_multiplier=0（无法满足）；若原 scope 含 ARCHETYPE → target_pool_size = 字段怪兽数，排除1张影响微小 → ×0.92 |
| EXACT_NAME_SS | 0.85 | **P23新增·G5**：EXACT_NAME scope 在 SPECIAL_SUMMON 中的专用质量乘数。精确卡名在特召中的语义与 SEARCH 不同——你知道会出什么（确定性溢价），但只能出那张卡（范围收窄）。取 0.85 介于 ARCHETYPE(0.9) 和 RACE(0.8) 之间，反映"精确但灵活度受限"的特召语义。若同时匹配 SEARCH（如从卡组特召精确卡名），SEARCH 使用自身的 search_precision_multiplier 而非此乘数 |
| ARCHETYPE | 0.65 | 效果指定了字段 |
| ARCHETYPE_CARD | 0.60 | 效果指定了字段的"卡"（含怪兽+魔法+陷阱，范围比仅字段怪兽广） |
| ARCHETYPE_MONSTER | 0.55 | 效果指定了字段的"怪兽"（仅字段怪兽） |
| RACE | 0.8 | 效果指定了种族 |
| ATTRIBUTE | 0.8 | 效果指定了属性 |
| LEVEL_RANGE | 0.75 | 效果指定了等级范围 |
| LEVEL_EXACT | 0.70 | **P28新增·ISSUE-3修复**：效果指定了精确等级（如"4星"而非"4星以下"）。精确等级的目标池比等级范围窄（无"以下"/"以上"修饰时，只能选取恰好该等级的怪兽），quality 应更低。比 LEVEL_RANGE(0.75) 窄约7%。判定：文本含等级数字但无"以上"/"以下"/"为止"等范围修饰词 → 使用 LEVEL_EXACT。若含范围词 → 回退 LEVEL_RANGE(0.75) |
| **P48-FIX-2·LEVEL "X星"格式** | （同上乘数） | **P48新增**：部分卡片使用数字前置的"X星"格式（如"5星以上"、"4星以下"）而非"等级X"或"星级X"。此格式中"星"是口语化简写，与"等级"/"星级"语义完全等价。提取正则扩展：`(\\d+)星(以上|以下|的)?`。数字部分为等级值，后缀"以上"→LEVEL_RANGE(min=N,max=None)，"以下"→LEVEL_RANGE(min=None,max=N)，无后缀→LEVEL_EXACT。影响~50+张使用"X星"简短措辞的卡片（以早期OCG第9期前卡片为主）。 |
| ATK_DEF_RANGE | 0.72 | 效果指定了攻守范围 |
| CARD_TYPE | 见子类型表 | 效果指定了卡片类型（怪兽/魔法/陷阱）。**P22修复**：细化为子类型乘数，不再统一 0.85。子类型："魔法·陷阱卡"（复合）=1.0，"怪兽卡"/"怪兽"=0.85，"魔法卡"=0.75，"陷阱卡"=0.65。"魔法·陷阱卡"覆盖场上约50%的卡（排除怪兽），比仅"魔法卡"（约30%）或仅"陷阱卡"（约15%）广，故乘数更高。见下表 |
| MONSTER_CARD_TYPE | 0.75 | 效果指定了怪兽卡类型（通常/效果/融合/同调/超量/链接），如"融合怪兽" |
| SUMMON_TYPE | 0.8 | 效果指定了召唤方式类型（特殊召唤的/通常召唤的），如"和特殊召唤的怪兽进行战斗" |
| BATTLE_POSITION | 见子类型表 | 效果指定了表示形式（攻击表示/守备表示）。**P35新增·GAP-LOW修复**：BATTLE_POSITION的子类型分化——不同表示形式的场上怪兽占比差异显著，统一0.9高估了窄表示形式（如里侧守备）的目标可达性。见下表 |
| BATTLE_POSITION_FACEUP_ATTACK | 1.0 | **P35新增·Phase B 对齐代码**：限定为表侧攻击表示的怪兽。表侧攻击表示是场上怪兽的默认/多数状态（召唤默认攻击表示、多数卡留在攻击态），目标池接近全池 → 无折扣（×1.0，代码 QUALITY 定值）。原 P35 的 0.75 高估了收窄。用于scope中"攻击表示的怪兽"约束 |
| BATTLE_POSITION_FACEUP_DEFENSE | 0.75 | **P35新增**：限定为表侧守备表示的怪兽。约20~30%的场上怪兽是守备表示（含表侧），目标池较窄。用于scope中"守备表示的怪兽"约束 |
| BATTLE_POSITION_FACEDOWN_DEFENSE | 0.65 | **P35新增**：限定为里侧守备表示的怪兽。约15~20%的场上怪兽是里侧，目标池最窄。用于scope中"里侧守备表示的怪兽"约束 |
| BATTLE_POSITION_ANY_DEFENSE | 0.70 | **P35新增·Phase B 对齐代码**：限定为守备表示的怪兽（含表侧+里侧）。守备表示在场上占比有限（多数卡留攻击表示）→ ×0.70（代码 QUALITY 定值）。用于scope中"守备表示存在的怪兽"约束（如"场上守备表示存在的1只怪兽"） |
| CONTROL | 0.85 | 效果指定了控制者。质量乘数0.85反映 OWN（限定自己）缩小了约15%的目标范围（排除对方的同名卡/同范围卡）；OPPONENT（限定对方场上的卡）也缩小了目标范围。适用区域：自己场上/对方场上、自己墓地/对方墓地、自己除外区/对方除外区。对于墓地/除外区的CONTROL=OWN，因"自己墓地"天然包含此卡的合法目标集合（对方墓地中的卡通常不能被自己取对象），quality_multiplier 维持0.85 |
| **MONSTER_SUB_CONSTRAINT（ISSUE-2修复）** | ×0.9 | 当效果目标限定为"怪兽"（而非"卡"）时，在已匹配的 scope 基础上额外应用此约束因子。"怪兽"将目标排除魔陷区域，进一步缩小约60%目标。当 scope 同时含 CONTROL 和"怪兽"描述时：最终 quality = CONTROL乘数 × MONSTER_SUB_CONSTRAINT = 0.85 × 0.9 = 0.765。此因子作为复合乘数的额外层，与 scope 的 AND 组合并列应用。提取规则：检查效果文本中的目标描述是否含"怪兽"（排除"卡"），若含"怪兽"且作用区域在场上 → 应用 MONSTER_SUB_CONSTRAINT。若作用区域在墓地/除外区/手卡/卡组 → 不应用（那些区域天然只含怪兽目标时无需额外折扣） |
| ABILITY | 0.70 | 效果指定了怪兽能力标签（调整/二重/灵魂/反转/卡通/同盟），如"战士族调整"。缩小了约30%的候选池（调整怪兽约占怪兽总量的10%~15%，二重/灵魂/卡通更稀少）|
| ANY | 1.1 | 效果无限制范围（但可能质量更差） |
| ANY_CARD_ON_FIELD | 1.25 | 场上任意1张卡（怪兽+魔陷+场地，最广单点范围） |
| SELF_ALL_MONSTERS | 1.25 | 自己场上全部怪兽（含多个怪兽区，不含对方） |
| OPPONENT_ALL_MONSTERS | 1.2 | 对方场上全部怪兽 |
| WHOLE_FIELD | 1.3 | 整场效果（含双方全部卡） |
| SELF_ALL_CARDS | 1.35 | 自己场上全部卡（怪兽+魔陷+场地） |
| SELF_ONLY | 1.0 | 效果仅作用于自身（如"这张卡的攻击力上升X"）。等效于无范围约束的基础情况，不施加任何范围加成或惩罚。**P48-FIX-7·触发主语抑制**：当"这张卡"作为触发条件的主语而非效果目标时（如"这张卡被破坏时，从卡组特召1只XX怪兽"），"这张卡"是触发事件的承受者，不是效果的作用目标——SELF_ONLY scope不应附着于此类效果。检测规则：若文本匹配触发主语模式 `(?:这张卡|此卡).{0,15}(?:被|送去|除外|解放|作为|回到|成为|召唤|特殊召唤|反转)`，则"这张卡"判定为触发主语，SELF_ONLY scope被抑制。此修正确保浮游/遗言类效果的scope不被自身污染，quality_multiplier从错误的×1.0（SELF_ONLY）恢复为正确的基于实际scope（ARCHETYPE/LEVEL_RANGE等）的计算值 |
| **P48-FIX-8·字段引用scope去重** | — | **P48新增**：当文本中同时出现字段引用关键词（"名字带有"/"字段"/"卡名带有"）和「」括号时，「」中的名称应仅标记为ARCHETYPE scope，不应重复添加EXACT_NAME scope。理由："名字带有「薰风」的怪兽"中"薰风"是字段名，不是精确卡名——EXACT_NAME scope（×0.90）错误高估了目标池的收窄程度，正确应仅用ARCHETYPE（×0.65）。检测规则：先扫描全文中ARCHETYPE关键词（"名字带有"/"字段"/"卡名带有"），提取其后的「」名称为字段引用名集合；再扫描全文中「」名称，若某名称已在字段引用名集合中→跳过EXACT_NAME标记，仅保留ARCHETYPE标记。此修正常见scope质量高估约20%（0.90×0.65复合→0.65单独），影响所有使用"名字带有「XX」"措辞的卡片 |
| **OPPONENT_SELF_SELECT_QUALITY** | 0.55~0.70（独立修正因子，非独立scope类型） | **P44新增·DIV-4修复 — 对方自选对quality_multiplier的影响**：当去除效果的选择权在对方（见§3.2.1 F opponent_self_select_discount）时，不仅效果的整体价值需乘以self_select折扣，目标的quality_multiplier也需独立调整。常规quality_multiplier（如ANY=1.1）假设发动方选择最优目标——即发动方会在所有可选目标中挑选价值最高的。但当对方选择时，对方会挑选**价值最低**的目标。quality_multiplier应反向调整：不是缩小目标池（对方选择时全池仍是可选的），而是降低"有效目标质量"——被选中的卡的平均价值是全池最低端的。修正规则：(1) 对opponent_self_select效果，其原子的quality_multiplier乘以 opponent_self_select_quality_discount ≈ 0.55~0.70（与self_select_discount相同量级，但独立应用——两者作用于不同计分维度）；(2) 若scope为ANY(1.1)→实际effect_quality=1.1×0.65≈0.715（略低于RACE等级的quality）；(3) 若scope为OPPONENT_ALL_MONSTERS(1.2)→effect_quality=1.2×0.65≈0.78。此修正确保"对方从自身全部卡中选择8张除外"的"任意卡"范围虽然广（quality本该高），但因选择权在对方而实际被选中的是最低价值卡。见§3.2.1 F opponent_self_select_discount与本节quality_multiplier的联动关系——两者均为乘法关系，最终效果价值 = base_value × N × (quality × opponent_self_select_quality_discount) × timing × (非取对象加成 × 对方自选修正降为1.05) × frequency × opponent_self_select_discount（重复应用但作用于不同层面：quality层面反映目标池质量，效果层面反映整体决策权折损） |

**P45新增·CHOOSE_ONE子项的P(option_usable)可用概率建模（GAP-3修复）**：

> **【2026-08-02 标注·未落地】【2026-08-12 已废弃·统一互斥组】** 以下 P(option_usable) = P(cost可支付) × P(scope内有合法目标) × P(隐式条件满足) 三因子模型**从未落地**。2026-08-12 起 CHOOSE_ONE 与 SHARED_OPT 统一为**互斥组**聚合（`FREQUENCY_RESTRICTION.shared_effect_ids` 分组，组内 `sum×1/√n`，n=1 不打折），P(option_usable) 概率模型与 max+flexibility_bonus 一并被此简单公式取代，不再按选项概率修正。此节为设计描述/历史设想，保留供参考，非当前实现。

当Effect含CHOOSE_ONE子项（●bullet或"从以下效果选择1个"）时，各选项的ICP不应仅取max——还应将各选项的**可用概率**纳入计算。未使用的选项价值为0。

```
# P(option_usable) = P(cost可支付) × P(scope内有合法目标) × P(隐式条件满足)
# 对巳剑之勾玉bullet1（破坏）：
#   P(cost可支付) = P(自己场上有爬虫类族怪兽) ≈ 0.85（巳剑卡组中下级全是爬虫类族）
#   P(目标存在) = P(对方场上有表侧表示卡) ≈ 0.95（对方几乎总有表侧卡）
#   P(option_usable) = 0.85 × 0.95 ≈ 0.81
# 对巳剑之勾玉bullet2（仪式召唤）：
#   P(手卡有巳剑仪式怪兽) ≈ 0.65（D中2~3张，起手/抽到概率）
#   P(场上有足够等级怪兽) ≈ 0.70
#   P(option_usable) = 0.65 × 0.70 ≈ 0.455
# 最终Effect ICP = max(bullet1_ICP × 0.81, bullet2_ICP × 0.455) + flexibility_bonus
```

**P45新增·CHOOSE_ONE模态灵活性溢价（flexibility_bonus·GAP-4修复）**：

> **【2026-08-12 已废弃】** 被统一互斥组公式 `sum×1/√n` 取代（见下）。原公式保留供历史参考。

"一卡多模"的灵活性本身有战略价值——同一张卡可应对多种局面。在取max的基础上，额外给予flexibility_bonus：
```
flexibility_bonus = 0.3 × (num_options - 1)  # 每多一个选项+0.3，2选项→+0.3, 3选项→+0.6
# 此bonus在ICP聚合时加到CHOOSE_ONE的max值之上
# 巳剑之勾玉（2选项）→ flexibility_bonus = 0.3
```

**2026-08-12 统一互斥组公式（当前实现）**：

CHOOSE_ONE（"从以下效果选择1个发动"）与 SHARED_OPT（"①②效果1回合只能有1次使用其中任意1个"）语义同为**一组效果里每次只能用一个（互斥）**，合并为同一机制：
```
组标记：FREQUENCY_RESTRICTION 原子的 shared_effect_ids（两种检测模式统一写入）
组聚合：group_icp = Σ(组内各effect ICP) × 1/√n   （n = 组内effect数）
n=1 → 1/√1=1，不打折（单选项即普通效果）
# 巳剑之勾玉（2选项）→ (bullet1_ICP + bullet2_ICP) × 1/√2
# 女主角之光（①②共享1次，①的2 bullet + ②共3成员）→ Σ× 1/√3
```
要点：
- 消除旧设计两套公式（CHOOSE_ONE max+0.3 与 SHARED_OPT max+0.5）叠加在同一张卡上的不自洽。
- SHARED_OPT 声明"①②"现按编号展开为 ① 的全部bullet + ② 自身，修复②被排除在共享组外的漏计。
- 实现：解析端 `_segment_text` 返回 numbered_effect_ids，`_apply_selective_hard_opt` 按编号展开；打分端 `scoring/icp/_core.py::_mutual_exclusive_gid` 统一分组聚合。

**P45新增·对方回合惊喜/干扰溢价（opponent_turn_surprise·GAP-5修复）**：

对于可在对方回合发动的效果（spell_speed≥2且可在对方回合使用），在对方回合发动时产生"惊喜/干扰"价值——对方未预料到而被打断或震慑。
```
opponent_turn_surprise = 1.0 + 0.10（基础惊喜溢价）× filter_factor
# filter_factor：若效果含REMOVAL/NEGATE → 1.0（打断价值最高）；
# 若含SPECIAL_SUMMON → 0.8（突然跳怪有威慑但非直接打断）；
# 若含SEARCH/RECOVER → 0.5（资源调度惊喜价值较低）
# 在ICP中：speed_multiplier额外×opponent_turn_surprise
# 在DB中：opponent_turn_usable的REMOVAL/NEGATE卡→bypass_value+0.3（对手需额外防备）
```

**P45新增·is_targeting在bullet子项上的附着粒度（DIV-3修复）**：

当Effect含多个●bullet子项时，is_targeting必须附着在**子项层面**而非Effect层面。解析规则：(1) 对每个bullet子项独立判定 is_targeting；(2) bullet 1"以...为对象"→ is_targeting=True（受取对象免疫影响）；bullet 2"从手卡把1只...仪式召唤"→ is_targeting=False（不取对象）；(3) 在VUL建模中，取对象的bullet和不取对象的bullet分别应用不同的反制修正。

**CARD_TYPE 子类型质量乘数表（P22新增）**：

| CARD_TYPE 子类型 | 乘数 | 说明 |
|-----------------|------|------|
| "魔法·陷阱卡"（复合·排除怪兽） | 1.0 | 覆盖场上约50%的卡（所有后场：魔陷区+场地区），最广的后场范围。如 Knightmare Phoenix 效果①"以对方场上1张魔法·陷阱卡为对象" |
| "怪兽卡" / "怪兽" | 0.85 | 仅怪兽卡，排除魔陷。覆盖场上约50%的卡（全部怪兽区） |
| "魔法卡" | 0.75 | 仅魔法卡（约30%的后场卡规模），范围窄于"魔法·陷阱卡" |
| "陷阱卡" | 0.65 | 仅陷阱卡（约15%的后场卡规模），最窄的单卡类型 |

**提取规则**：
- 文本含"魔法·陷阱卡"（带中点·）→ quality=CARD_TYPE_MAGIC_TRAP = 1.0
- 文本含"魔法卡"且不含"陷阱" → quality=CARD_TYPE_SPELL = 0.75
- 文本含"陷阱卡"且不含"魔法" → quality=CARD_TYPE_TRAP = 0.65
- 文本含"怪兽卡"或"怪兽"（作为目标描述）→ quality=CARD_TYPE_MONSTER = 0.85
- 优先级："魔法·陷阱卡"（中点复合）优先于单独的"魔法卡"/"陷阱卡"，因为中点明确表示复合类型

**P54新增·FIX-9·timing_word对POST_ACTIVATION自肃的豁免规则**：

当LOCK的timing=POST_ACTIVATION（"这个效果的发动后"）时，自肃的时间窗约束不受Effect.timing_word（"时"/"场合"/"之际"）影响。理由：
- timing_word仅影响效果自身的发动时机（能否连锁/错过时点）
- 后置自肃是对玩家后续行为的时间窗约束——效果已经发动完毕，timing_word已不再相关
- 若Effect.timing_word="之际"（AT_THE_MOMENT_OF），不应将×1.0的timing_word_multiplier错误应用于自肃惩罚

```python
def apply_timing_word_to_lock(lock, effect):
    """
    自肃惩罚中timing_word的处理规则。
    返回: 调整后的lock_penalty（不受timing_word影响）
    """
    if lock.timing == 'POST_ACTIVATION':
        # 后置自肃：timing_word无影响
        # "这个效果的发动后，直到回合结束时不能特殊召唤"
        # → "发动后"是确定性的——效果已发动，自肃一定生效
        return lock.base_penalty  # 不乘timing_word_multiplier

    elif lock.timing == 'PERMANENT':
        # 永久自肃（如PASSIVE的自肃）：timing_word无影响
        return lock.base_penalty

    else:
        # 其他情况（如条件性自肃）→正常应用timing_word_multiplier
        return lock.base_penalty * effect.timing_word_multiplier
```

---

#### 3.3.1 统一"·"（中点）消歧函数 resolve_mid_dot()（P23新增·P2·P47增强·FIX-7）

游戏王中文文本中"·"承载至少5种语义角色（OR枚举/AND交集/卡片类型/效果目标/回合归属），此前各处独立处理导致反复出现消歧缺口。统一入口函数在所有需要解析"·"的地方调用：

> **P47-FIX-7·触发条件上下文保护**："召唤·特殊召唤"中的"·"不应被拆分为两个独立trigger——这是OCG的强调性并列（"召唤"已含特召，额外并列"特殊召唤"是标准格式确认两种出场路径均接受）。resolve_mid_dot在context=TRIGGER_EVENT时，若检测到left为"召唤"且right为"特殊召唤"→不拆分，返回SINGLE_UNIT（视为一个整体，语义=ON_SUMMON，即包含所有召唤方式的广义"召唤"）。此保护防止"召唤·特殊召唤的场合"被误拆为两个独立condition_text，进而打断"或者"的AlternateTrigger后续解析。

```python
def resolve_mid_dot(left: str, right: str, context: DotContext) -> LogicRelation:
    """
    LogicRelation 取值：OR / AND / SINGLE_UNIT（P47新增·不可拆分整体）
    context 告知调用方预期的语义域：
    - SOURCE_LOCATION  → 默认 OR（区域枚举，如"手卡·墓地"）
    - CARD_TYPE        → 默认 OR（卡片大类枚举，如"魔法·陷阱卡"）
    - MONSTER_SCOPE    → 默认 AND（种族+属性+等级的筛选条件叠加，如"雷族·光属性·4星"）
    - TRIGGER_EVENT    → 默认 OR（触发事件枚举，如"攻击·效果"）
    - TURN_OWNERSHIP   → 默认 OR（自己·对方）
    - GENERIC          → 依据两侧词项类型推断
    """
    # 推断规则：若两侧映射到同一 ScopeCondition.type → OR；否则 → AND
    left_type = classify_term(left)   # 返回 ScopeCondition 类型或 None
    right_type = classify_term(right)
    
    # 特殊硬编码（优先级最高）
    if (left, right) in [("魔法", "陷阱卡"), ("魔法卡", "陷阱卡")]:
        return OR  # "魔法·陷阱卡" = 魔法或陷阱
    if (left, right) in [("攻击", "效果")]:
        return OR  # "攻击·效果的对象" = 攻击或效果
    if (left, right) in [("自己", "对方")]:
        return OR  # "自己·对方回合" = 自己或对方回合
    # P47新增·FIX-7·触发条件上下文保护
    if context == DotContext.TRIGGER_EVENT and (left, right) in [("召唤", "特殊召唤")]:
        return SINGLE_UNIT  # "召唤·特殊召唤"不再拆分——OCG强调性并列，"召唤"已含特召语义
    if context == DotContext.TRIGGER_EVENT and (left, right) in [("战斗", "效果")]:
        return OR  # "被战斗·效果破坏" = 被战斗破坏或效果破坏（双路径OR覆盖）
    
    if left_type is not None and left_type == right_type:
        return OR   # 同维度枚举（如"手卡·墓地"都是区域名）
    elif left_type is not None and right_type is not None and left_type != right_type:
        return AND  # 跨维度筛选（如"雷族·光属性"一个是种族一个是属性）
    else:
        return context.default_relation  # 无法判定时信任上下文默认值

def classify_term(term: str) -> str | None:
    """将词项分类到 ScopeCondition 类型或返回 None"""
    LOCATIONS = {"手卡", "场上", "墓地", "卡组", "除外", "额外卡组", "灵摆区"}
    CARD_TYPES = {"魔法卡", "陷阱卡", "怪兽卡", "怪兽", "魔法", "陷阱"}
    ATTRIBUTES = {"光", "暗", "地", "水", "炎", "风", "神"}
    ABILITIES = {"调整", "二重", "灵魂", "反转", "卡通", "同盟"}
    
    if term in LOCATIONS: return "LOCATION"
    if term in CARD_TYPES: return "CARD_TYPE"
    if term in ATTRIBUTES: return "ATTRIBUTE"
    if term in ABILITIES: return "ABILITY"
    if term.endswith("族"): return "RACE"
    if re.match(r'^(\d+)星$', term): return "LEVEL"
    return None
```

**应用位置**：
- §3.1 source_locations 解析 → context=SOURCE_LOCATION
- §3.3 quality_multiplier 的 CARD_TYPE 判定 → context=CARD_TYPE
- §3.1 scopes_groups 的 AND 复合解析 → context=MONSTER_SCOPE
- §2.4 spell_speed 的回合归属识别 → context=TURN_OWNERSHIP
- §2.4.0.2 ON_TARGETED 的子类型拆分 → context=TRIGGER_EVENT
- 其他未明确上下文的"·"出现时 → context=GENERIC

**复合范围乘数**（scopes_groups 的处理）：

当效果的目标用 scopes_groups（OR+AND 组合）表示时：
- 对每个 ScopeGroup 分别计算组内质量乘数（AND 逻辑）
- 最终 quality_multiplier = max(各组质量乘数)（OR 逻辑取最优）

每个 ScopeGroup 内 AND 条件的复合乘数：
```
group_quality = min(各scope类型乘数) × 复合惩罚因子
复合惩罚因子 = 0.85^(n-1)（n 为 group 内 scope 条件数，每个额外条件缩小15%的可选范围）
```

若 scopes_groups 为空（无范围限制）→ quality_multiplier = 1.0（默认）

**ANY vs ANY_CARD_ON_FIELD 的区分**：
- ANY（1.1）：效果范围无限制，但典型场景下无法覆盖全部卡类型（如"选1只怪兽"对魔陷无效）
- ANY_CARD_ON_FIELD（1.25）：明确表述"场上1张卡"，涵盖怪兽区+魔陷区+场地区全部表侧/里侧卡，单点去除中最广谱
- 判定规则：若去除效果文本含"场上1张卡"（非"场上1只怪兽"）→ 使用 ANY_CARD_ON_FIELD

**比较运算支持**：
| Scope 修饰 | 说明 | 对乘数的影响 |
|-----------|------|------------|
| "以下" / "最多" | ATK ≤ X / DEF ≤ X / 等级 ≤ X | × 1.05（范围更宽） |
| "以上" / "最少" | ATK ≥ X / DEF ≥ X / 等级 ≥ X | × 1.0 |
| "合计等级X以下" | 多只怪兽等级之和约束 | × 0.85（额外约束） |
| "同名卡最多1张" | 选卡时有去重约束 | × 0.95 |

**发动速度乘数**（Spell Speed）：

| Spell Speed | 乘数 | 说明 |
|-------------|------|------|
| 1（通常/永续/装备/场地魔法，起动效果） | 1.0 | 基准 |
| 2（速攻魔法，通常陷阱，诱发即时效果） | 1.3 | 可在对方回合发动 |
| 3（反击陷阱） | 1.5 | 难以被连锁 |
| 手坑（Spell Speed 2 + 从手卡发动） | 1.4 | 隐蔽性高 |
| **0（不进入连锁 / PASSIVE / AUTO_APPLY / DESTROY_SUBSTITUTE）** | **1.0** | **被动适用效果。speed_multiplier = 1.0——无速度概念，但价值不因"不能主动发动"而被惩罚** |

**PASSIVE 非 LOCK 原子的 timing_window 规则**（新增·P26增强）：PASSIVE 类型的增益（ATK_GAIN、DEF_GAIN）、代破（DESTROY_SUBSTITUTE）、保护（PROTECTION）等非 LOCK/非 FLOATING 的原子效果**不适用 timing_window_multiplier**（等效=1.0），因为它们是持续适用的而非窗口触发的。若 trigger_condition == PASSIVE 且 triggered_passive == False，则 speed_multiplier 锁定为 1.0，timing_window_multiplier 锁定为 1.0，timing_word_multiplier 锁定为 1.0。**P26新增·I1修复**：若 triggered_passive == True（如 FLIP→PASSIVE 复合模式），则 timing_window_multiplier 按触发源（如 ON_FLIP=0.42）计算，duration_multiplier 按持续类型计算——两者均适用而非互斥。此例外仅在 Effect.triggered_passive==True 时生效。

**发动时机窗口乘数**：

| 时机约束 | 乘数 | 说明 |
|---------|------|------|
| 任意主要阶段 | 1.0 | 无窗口限制 |
| 仅自己主要阶段 | 0.9 | |
| 仅战斗阶段 | 0.4 | |
| 仅伤害步骤 | 0.2 | 伤害步骤5个子阶段中最窄的为"伤害计算时"（子阶段③）|
| 伤害步骤开始时 | 0.25 | 伤害步骤子阶段①，窗口比"伤害计算时"略宽 |
| 伤害计算时 | 0.15 | 伤害步骤子阶段③，极窄窗口，仅在伤害计算那一瞬间可发动 |
| 召唤之际（特殊召唤无效窗口） | 0.10 | 仅比伤害计算时略宽，但极窄：仅在召唤行为正在发生但尚未成功时。须在该窗口发动才能无效召唤。用于 ON_SPECIAL_SUMMON_ATTEMPT 触发条件 |
| 召唤之际（全三态召唤无效窗口） | 0.15 | 补设计2026-08-15：覆盖通常/反转/特殊召唤三种召唤尝试，含通常召唤（己方回合也可反制通召）故宽于纯特殊召唤之际 0.10。用于 ON_SUMMON_ATTEMPT 触发条件 |
| 同调召唤成功时 | 0.28 | ON_SPECIAL_SUMMON(0.45) × 同调比率(0.40) × 己方主要阶段主动加成(1.5) = 0.27 → 取0.28。己方主要阶段可主动执行同调召唤，有主动性加成 |
| 融合召唤成功时 | 0.26 | ON_SPECIAL_SUMMON(0.45) × 融合比率(0.38) × 主动加成(1.5) = 0.2565 → 取0.26 |
| 超量召唤成功时 | 0.30 | ON_SPECIAL_SUMMON(0.45) × 超量比率(0.45) × 主动加成(1.5) = 0.30375 → 取0.30 |
| 链接召唤成功时 | 0.37 | ON_SPECIAL_SUMMON(0.45) × 链接比率(0.55) × 主动加成(1.5) = 0.37125 → 取0.37 |
| 仪式召唤成功时 | 0.20 | ON_SPECIAL_SUMMON(0.45) × 仪式比率(0.30) × 主动加成(1.5) = 0.2025 → 取0.20 |
| 灵摆召唤成功时 | 0.16 | ON_SPECIAL_SUMMON(0.45) × 灵摆比率(0.35) × 无主动加成(1.0，灵摆召唤需两刻度+对应等级，主动性有限) = 0.1575 → 取0.16。仅己方主要阶段可执行 |
| 反转召唤成功时（ON_FLIP_SUMMON） | 0.30 | 反转召唤是主动操作（需先盖放一回合→下回合主动反转），触发概率 = 盖放下回合存活概率(0.75) × 反转操作概率(0.30) × 主动加成(1.5) = 0.3375 → 取0.30。仅在己方主要阶段可执行（反转召唤是主要阶段的主动操作） |
| FLIP反转时（ON_FLIP） | 0.42 | **P26新增·G3修复**：经典FLIP格式的触发窗口综合概率。触发路径含反转召唤(0.20)、被战斗翻开(0.30)、被效果翻开(0.15)，综合 OR 概率 0.524 × 可主动修正(×1.2) = 0.629 → 保守取0.42（考虑盖放回合被直接去除、对方跳过战斗阶段等负面影响）。详见§2.4 ON_FLIP 条目 |
| 伤害计算后 | 0.20 | 伤害步骤子阶段④ |
| 伤害步骤结束时 | 0.22 | 伤害步骤子阶段⑤，窗口较窄但比伤害计算时宽 |
| 仅结束阶段 | 0.5 | |
| 仅准备阶段 | 0.4 | |
| 仅抽卡阶段 | 0.3 | |
| 仅对方回合 | 0.7 | |
| 仅自己回合 | 0.8 | |
| 对方回合也可 | 1.1 | 灵活 |
| 受到攻击时 | 0.3 | |
| 攻击宣言时 | 0.5 | |
| 对手发动卡/效果时（ON_OTHER_CARD_ACTIVATE，默认全类型） | 0.40 | 对方回合中对方主动发动卡/效果的时机。若 sub_type 更窄则进一步打折：仅魔法→×0.75（仅对方发动魔法时，约全类型的25%）；仅陷阱→×0.70（仅对方发动陷阱时，更罕见）；仅怪兽效果→×0.85（怪兽效果发动最常见） |
| 对手发动魔法卡时（ON_OTHER_CARD_ACTIVATE + SPELL_ONLY） | 0.30 | 对方回合中仅魔法卡发动。= 0.40 × 0.75 |
| 对手发动陷阱卡时（ON_OTHER_CARD_ACTIVATE + TRAP_ONLY） | 0.28 | 对方回合中仅陷阱卡发动。= 0.40 × 0.70 |
| 对手发动怪兽效果时（ON_OTHER_CARD_ACTIVATE + MONSTER_EFFECT_ONLY） | 0.34 | 对方回合中仅怪兽效果发动。= 0.40 × 0.85 |
| 连锁X以上 | 0.7 - 0.1 × (X-2) | 数值型连锁约束。"连锁2以上"=0.7，"连锁3以上"=0.6，"连锁4以上"=0.5，"连锁5以上"=0.4 | **P58-3（定案）**：本行为权威公式（相对 §2.4 枚举表的 1/(X+2) 冲突已裁决：§3.3 专表优先）。实现 clamp ≥0.05（X=9 时公式归 0）。 |
| 连锁触发的效果响应（WHEN_CHAINING_TO_CARD_EFFECT·P27新增·GAP-3） | 0.39 | 描述型连锁触发：在对方发动卡/效果时连锁发动，chain link≥2（不能在CL1发动），总是响应对方。= ON_OTHER_CARD_ACTIVATE窗口(0.40) × 必须在连锁上的概率(0.65) × 响应对方的折扣(0.90) × 触发描述型频率折扣(0.85) ≈ 0.199，再×可主动触发修正(×1.5→上限1.0) = 0.298 → 保守取0.39（修正：在对手回合对方发动卡/效果时，CL≥2的概率高于50%） |
| 除外触发（ON_BANISHED，泛用无来源限定） | 0.30 | **P25新增·GAP-5**：任意区域被除外时的泛用窗口。被动的离场类事件，由对手的除外系去除或自身的除外代价触发 |
| 从手卡除外（ON_BANISHED_FROM_HAND） | 0.22 | 手卡除外事件较场上除外更罕见（常见场景："墓穴的指名者"、自身代破从手卡除外） |
| 从墓地除外（ON_BANISHED_FROM_GY） | 0.28 | 墓地除外比手卡除外略常见（常见场景：D.D.乌鸦、"屋敷童"等手坑） |
| 从手卡·墓地除外（ON_BANISHED_FROM_HAND_GY） | 0.25 | 复合来源，取两者概率加权（0.4×0.22 + 0.6×0.28 = 0.256 → 取0.25） |
| 从场上除外（ON_BANISHED_FROM_FIELD） | 0.35 | 场上除外最常见（常见场景：除外系去除如"大逮捕"、"无限泡影"等） |
| 从卡组除外（ON_BANISHED_FROM_DECK） | 0.10 | 极窄窗口（常见场景："强欲而贪欲之壶"里侧除外，但里侧除外通常不触发效果） |
| 被破坏时（ON_DESTROYED） | 0.45 | **P28新增·GAP-2修复**：被破坏（战斗+效果双路径）触发。比 ON_BANISHED(0.30) 更常见（战斗破坏 + 效果破坏双路径使触发概率显著更高），但仍然是离场被动触发（不可主动触发 → 不适用 ×1.5 修正）。双路径 OR 概率 ≈ 0.25（战斗破坏）+ 0.35（效果破坏）- 0.10（重叠）= 0.50 → 取0.45（保守）。若文本含"被战斗·效果破坏"（双路径OR）→ 在 ON_DESTROYED(0.45) 基础上额外 +0.05 bonus（OR 范围更广）= 0.50 |
| 被送去墓地时（ON_SENT_TO_GY） | 0.50 | **P28新增**：被送去墓地（不含限定"从场上"，含手卡/卡组/场上等多来源）。比 ON_DESTROYED(0.45) 触发范围更广（含效果送墓、cost送墓、规则送墓等路径）。不可主动触发 |
| 被解放时（ON_TRIBUTED） | 0.25 | **P47补充·FIX补充**：被解放触发（被动离场事件，通常由上级召唤/仪式/效果的解放cost触发）。自身被解放（如"这张卡被解放的场合"）→ 可主动触发修正×1.5→ 修正后=0.375。泛用被解放（不限自身，如"怪兽被解放的场合"）→ 0.20，不可主动触发。区别于ON_LEAVE_FIELD(0.40)：解放是离场的特定子集，窗口更窄。若文本明确写"被解放的场合"而非"从场上离开的场合"→使用此值 |
| 作为素材送去墓地时（ON_USED_AS_MATERIAL） | 0.45 | **P32新增·G2/P2修复**：作为召唤素材（融合/同调/链接等）送去墓地的主动诱发效果触发窗口。介于 ON_SENT_TO_GY(0.50，任意送墓→不可主动触发) 和 FLOAT_USED_AS_MATERIAL(0.40，被动遗言→见§3.2.1 I) 之间。**可主动触发修正 ×1.5**（玩家可通过选择是否用此卡作素材来主动控发，上限1.0）→ 修正后有效窗口=min(1.0, 0.45×1.5)=0.675。若同时有 SUMMON_TYPE_FILTER TriggerConstraint（如「作为融合召唤的素材」→FUSION比率0.38折扣）→ 复合窗口=0.45×0.38×1.5=0.257。若仅用于被动遗言（floating效果、无主动选择权）→不适用可主动触发修正，使用FLOAT_USED_AS_MATERIAL=0.40。区分规则：效果含"才能发动"关键词（主动诱发）→适用可主动触发修正；效果不含（被动遗言）→不适用 |
| 从场上离开时（ON_LEAVE_FIELD） | 0.40 | **P28新增**：离场触发（含破坏/除外/弹回/解放等所有离场方式）。触发范围最广（覆盖所有离场原因），但触发密度受对手去除意愿控制。不可主动触发。若用于特定离场方式（如"被解放的场合"）→ 回退为 ON_TRIBUTED(0.25，见上)，不适用此通用值 |

**可主动触发修正（Proactive Trigger Bonus）**：
若效果虽处于窄窗口（如 ON_DAMAGE_STEP 仅 0.2），但触发条件可由玩家主动操作触发（如"进行战斗时"= 玩家可选择攻击哪个怪兽；"特殊召唤成功时"= 玩家可主动特召），则 timing_window_multiplier 额外 × 1.5（上限不超过 1.0）。判定规则：
- 攻击/战斗相关触发（ON_ATTACK_DECLARED, ON_BATTLE_DAMAGE, ON_DAMAGE_STEP, ON_DAMAGE_STEP_START, ON_DAMAGE_STEP_CALC, ON_DAMAGE_STEP_AFTER, ON_DAMAGE_STEP_END, ON_BATTLE_DESTROYED_OPPONENT_MONSTER）→ 若攻击方为玩家 → 可主动触发，×1.5
- 召唤相关触发（ON_SPECIAL_SUMMON, ON_SUMMON, ON_NORMAL_SUMMON）→ 若玩家可主动特召/召唤 → ×1.5
- 离场触发（ON_SENT_TO_GY, ON_DESTROYED, ON_BANISHED 等）→ 不可主动触发（需对手配合或自己主动送墓但非直接操作），不适用
- 复合延迟触发（AUTO_APPLY_FLAG_THEN_TRIGGER）→ 不适用（延迟触发不可主动控制时机）

示例：ON_DAMAGE_STEP 的 timing_window = 0.2，但效果为"和特殊召唤的怪兽进行战斗的伤害步骤开始时"（玩家可主动选择攻击哪个怪兽）→ adjusted = 0.2 × 1.5 = 0.3（仍低但不再被过度压低）。

### 3.4 ICP 聚合公式

```
ICP = clamp(5
    + Σ(atom.value × atom.quality_multiplier × atom.source_location_multiplier
          × speed_multiplier × timing_window_multiplier
          × frequency_multiplier × timing_word_multiplier
          × symmetry_multiplier    # symmetry_multiplier: 双方对称效果 → ×0.80，单向效果 → ×1.0
          × sequential_dependency_discount)  # sequential_dependency_discount: "那之后"后段原子 → ×0.85，否则 ×1.0（新增·P19修复）
          × conditional_enhancement_factor)  # conditional_enhancement_factor: 素材条件增强原子的额外乘数 = P(素材条件满足)（GAP-2修复·新增）。
                                             #   对 base_atoms → 1.0（总是生效），对 enhanced_atoms → P(素材条件满足)（默认=0.30）。
                                             #   无 conditional_enhancement 时 → 1.0
          × conditional_effect_grant_factor)  # conditional_effect_grant_factor: 条件性效果获得的解锁概率 = P(素材条件满足)（P35新增·GAP-CRITICAL修复）。
                                             #   对 conditional_effect_grant != None 的Effect → P(material_satisfied)（默认=0.30，见§2.6规则8）。
                                             #   无 conditional_effect_grant 时 → 1.0
    + Σ(atom.rider_penalty if atom.rider else 0)
    + Σ(cost_atom.value)
    + protection_score
    + floating_score
    + lock_score           # LOCK 原子分，永续封锁类效果独立计分
    + destroy_substitute_score  # 代破原子分，资源消耗型保护效果独立计分（新增）
    + atk_def_score
    + level_change_score
    + battle_position_score
    + attribute_change_score
    + race_change_score
    + pendulum_scale_score
    + tuner_score
    + battle_stat_score    # P37新增：BATTLE_STAT_VALUE 原子分，所有怪兽的纯身板价值（ATK/DEF/Level）
    # === P23新增：自设置链条 bonus（P5）与 cost 复用 bonus（G7）===
    + self_enabling_chain_bonus   # 隐式自设置链条：若 atom_i 的 cost 将卡送入位置 X，且 atom_j 的 trigger 需要卡在位置 X → bonus
    + cost_reuse_bonus            # cost 复用效率：同一笔 cost 服务于多个效果时每额外服务一个 +0.3
    # === P29新增：装备协同联动 bonus（缺口3补充）===
    + equipment_synergy_bonus     # 装备-免疫协同：若 C 同时有 EQUIP_FROM_FIELD_TO_SELF（将某装备卡装备到自身）和 UNAFFECTED_BY_SPECIFIC_CARD（免疫该装备卡的效果）→ 负面装备转化为纯增益的联动价值。每检测到一对匹配的(装备目标卡名, 免疫卡名) → +1.0 bonus
    # === P30新增：共享资源池竞争惩罚（ISSUE-1）===
    - shared_resource_conflict_penalty  # 共享资源池竞争折扣：当多个效果消耗同一有限资源池时，effect间互斥导致独立加和高估真实价值
    # === P36新增：设计性负面效果的净收益建模 ===
    - self_destruct_design_cost       # 设计性自毁的净成本扣分（见 §3.4.1 负面效果评分体系）
    + resource_conversion_bonus       # 资源转换效率 bonus：付出→收益的转换链价值（见 §3.4.2 资源转换模型）
    # === P38修复·I2/I4：zero_self_restriction_bonus 从 ICP 移至 MAT 维度 ===
    # 理由：(1) "没有效果可被无效"≠"获得了免疫效果无效的能力"——前者是非适用性（中性描述），后者是主动抗性（正面加分）；
    #       (2) 通常怪兽在"技能抽取"环境下的相对优势属于对局相性（MAT），非单卡自身强度（ICP）；
    #       (3) 在 §6.1 DB 中已为此场景建模（not_applicable标记代替bypass加分），在 §6.4 MAT 环境修正因子中建模（zero_self_restriction_env_factor）
    , 0, 10
)
```

**self_enabling_chain_bonus（隐式自设置链条·P23新增·P5·P25增强·ISSUE-4修复）**：

当卡的一个效果的 cost 隐式地为另一个效果的触发创造了前提条件时，该卡具有"自足性"——不依赖外部卡即可完成整个流程。这在 ICP 中应获得正向奖励。

**P25增强**：新增代破→除外触发路径检测。若 C 有 DESTROY_SUBSTITUTE_BANISH_SELF 原子（代破将自身除外），且另有效果以 ON_BANISHED（或 ON_BANISHED_FROM_*）为触发条件，则代破的代价（除外自身）恰好成为另一效果的触发前提——形成自设置链条：

```
self_enabling_chain_bonus = 0
for each pair (eff_i, eff_j) in parsed_C.effects where i != j:
    # 检测：eff_i 的 cost 将卡送入位置 X，eff_j 的 trigger 需要卡在位置 X
    for each cost_atom in eff_i.costs:
        if cost_atom 将自身送入墓地 (COST_SEND_SELF_TO_GY / COST_SEND_SELF_TO_GY_FROM_HAND):
            if eff_j.trigger_constraint == SELF_IN_GY:
                # cost 创造了墓地存在的前提 → 自设置链条
                self_enabling_chain_bonus += 0.3
            if eff_j 有 SS_SELF_FROM_GY 原子:
                # cost 送墓自身后，eff_j 可从墓地自跳
                self_enabling_chain_bonus += 0.3
        if cost_atom 将自身除外:
            if eff_j.trigger_constraint == SELF_IN_BANISH:
                self_enabling_chain_bonus += 0.25

    # === P25新增·ISSUE-4：代破→除外触发路径 ===
    # 若 eff_i 包含 DESTROY_SUBSTITUTE_BANISH_SELF 原子（代破将自身除外作为保护代价）
    # 且 eff_j 的 trigger_condition ∈ {ON_BANISHED, ON_BANISHED_FROM_HAND, ON_BANISHED_FROM_GY, ON_BANISHED_FROM_HAND_GY}
    # 则代破的"代价"恰好激活了另一效果的"触发条件"——形成隐式自设置链条
    if eff_i 包含 DESTROY_SUBSTITUTE_BANISH_SELF 原子:
        if eff_j.trigger_condition in {ON_BANISHED, ON_BANISHED_FROM_HAND, ON_BANISHED_FROM_GY, ON_BANISHED_FROM_HAND_GY}:
            self_enabling_chain_bonus += 0.25
        # 若 eff_j 本身还有后续的 SS_SELF_FROM_BANISH（除外后自身特召），额外 +0.15
        if eff_j 有 SS_SELF_FROM_BANISH 原子:
            self_enabling_chain_bonus += 0.15

    # === P47新增·FIX-5补充：代破(解放/送墓/除外)→触发补偿因果链 ===
    # 若 eff_i 包含 DESTROY_SUBSTITUTE_TRIBUTE_SELF/DESTROY_SUBSTITUTE_SEND_SELF/DESTROY_SUBSTITUTE_BANISH_SELF 原子
    # 且 eff_j 的 trigger_condition 恰好匹配代破的离场动作（ON_TRIBUTED/ON_SENT_TO_GY/ON_BANISHED）
    # 则代破不仅是保护手段，更是主动触发另一效果的"起爆器"——正反馈循环
    if eff_i 包含 DESTROY_SUBSTITUTE_TRIBUTE_SELF 原子:
        if eff_j.trigger_condition == ON_TRIBUTED or eff_j.alternative_trigger中任一子选项为ON_TRIBUTED:
            # 代破解放自身 → 触发"被解放的场合"效果 → 获得补偿（如巳剑之尊麁正检索）
            self_enabling_chain_bonus += 0.40  # 精密因果链：牺牲→补偿（含替代触发window+0.15）
            # 额外交互检测：若 eff_j 的产出是SEARCH且能检索字段内同名卡→额外循环价值
            if eff_j 有 SEARCH_ARCHETYPE 原子:
                self_enabling_chain_bonus += 0.10  # 牺牲→检索→下一个同名卡上场→继续牺牲的循环潜力
    if eff_i 包含 DESTROY_SUBSTITUTE_SEND_SELF 原子:
        if eff_j.trigger_condition in {ON_SENT_TO_GY, ON_DESTROYED} or eff_j.alternative_trigger中任一子选项匹配:
            self_enabling_chain_bonus += 0.35  # 代破送墓→送墓触发补偿
    if eff_i 包含 DESTROY_SUBSTITUTE_BANISH_SELF 原子:
        if eff_j 有 SS_SELF_FROM_BANISH 原子:
            self_enabling_chain_bonus += 0.40  # 代破除外→自跳回场（完整循环）

    # === P36新增·GAP修复：自毁→墓地触发因果链 ===
    # 若 eff_i 的效果产生"自身破坏"（DESTROY+OWN），且 eff_j 的 trigger_condition ∈ {ON_DESTROYED, ON_EFFECT_DESTROYED, ON_SENT_TO_GY}
    # 则 eff_i 的执行直接为 eff_j 创造了触发前提——这是"自毁→墓地触发"型设计的核心逻辑链
    if eff_i 包含 DESTROY 原子 and eff_i 的 target_owner == OWN and eff_i.is_self == True:
        if eff_j.trigger_condition in {ON_DESTROYED, ON_EFFECT_DESTROYED, ON_SENT_TO_GY}:
            # 自毁为墓地效果创造触发前提 → 因果链 bonus
            self_enabling_chain_bonus += 0.35
            # 若 eff_j 有 DESTROYED_BY_ARCHETYPE_EFFECT TriggerConstraint → 额外 bonus
            # （需要本家配合的自毁→墓地触发链条，设计精密性更高）
            if eff_j.trigger_constraint == DESTROYED_BY_ARCHETYPE_EFFECT:
                self_enabling_chain_bonus += 0.15  # 精密因果链溢价
        # 自毁导致离场 + 墓地回收效果（RECOVER/SEARCH 从墓地回手）
        if eff_j 包含 {RECOVER_TO_HAND, RECOVER_TO_FIELD, SEARCH_FROM_DECK_TO_HAND} 原子
           and eff_j 的 source_locations 包含 GY:
            self_enabling_chain_bonus += 0.25  # 自毁→回收因果链
    # 注：此检测不要求 eff_i 和 eff_j 是同一 trigger（ON_SUMMON vs ON_DESTROYED 也检测）
    # 因为物理上 eff_i 的执行必然导致 eff_j 的前提条件被创造（卡进入墓地）

# 多级链条溢价：若形成 3+ 效果的自设置链条，额外加成
if count_self_enabling_edges >= 2:
    self_enabling_chain_bonus += 0.2  # 三级链条溢价
```

**示例（白色少女）**：效果① cost（送墓自身→GY）→ 效果② trigger（"在墓地存在的状态"=SELF_IN_GY + 自己特召青眼白龙时触发）→ self_enabling_chain_bonus = +0.3

**示例（巨食尸鬼 魔杰拉·P25新增）**：效果①（DESTROY_SUBSTITUTE_BANISH_SELF，代破时从手卡·墓地除外自身）→ 效果②（ON_BANISHED_FROM_HAND_GY，从手卡·墓地除外的场合特召自身）→ self_enabling_chain_bonus = +0.25（代破→除外触发）+ 0.15（SS_SELF_FROM_BANISH）= +0.40

**示例（废铁金刚·P36新增）**：效果①（ON_SUMMON + DESTROY+OWN，召唤时自身破坏）→ 效果②（ON_DESTROYED + DESTROYED_BY_ARCHETYPE_EFFECT，被废铁卡的效果破坏时回收）→ self_enabling_chain_bonus = +0.35（自毁→墓地触发基础因果链）+ 0.15（精密字段约束溢价）= +0.50。此 bonus 反映废铁金刚"设计性自毁"的价值——自毁不是纯粹的负面效果，而是为效果②服务的必要前置步骤。

**cost_reuse_bonus（费用复用效率·P23新增·G7）**：

同一笔 cost 如果为多个效果创造了前提条件或价值，该 cost 的"效率"高于独立 cost：

```
cost_reuse_bonus = 0
for each cost_atom in parsed_C.effects[*].costs:
    effects_served = count how many effects benefit from this cost
    # 受益判据：
    # 1. directly triggered: eff_j 的触发需要 cost 的结果状态
    # 2. indirectly enabled: eff_j 的资源来自 cost 转移的目标
    if effects_served >= 2:
        cost_reuse_bonus += 0.3 × (effects_served - 1)  # 每额外服务一个效果 +0.3
```

**示例（白色少女）**：效果①的 cost（送墓自身）→ (1) 效果①自身产出 PLACE; (2) 为效果②创造触发前提（SELF_IN_GY）; (3) 让自身进入墓地使效果③可以从墓地拉回。effects_served=3 → cost_reuse_bonus = 0.3 × 2 = +0.6

**排除规则**：
- FLOATING 效果（FLOAT_*）的原子不参与 Σ(atom.value × ...) 求和，仅通过 `floating_score` 路径贡献
- **SUMMON_RULE（Type 1）不进 ICP**：2026-08-13 迁移后，SUMMON_RULE 是 ceffects[0] 声明原子（`CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD`），parser 不再生成 row1 效果，故 ICP 效果循环天然不含它，无需排除规则；其"禁止替代出场路径"约束由 ISD 读声明原子消费

**equipment_synergy_bonus（装备-免疫负向转化联动·P29新增·缺口3补充）**：
当 C 同时满足以下两个条件时，说明 C 可将一张对大多数怪兽有害的装备卡转化为对自身的纯增益：
(1) C 有 EQUIP_FROM_FIELD_TO_SELF 原子，其装备目标为卡名「X」
(2) C 有 ParameterizedProtection（effect_type=UNAFFECTED_BY_SPECIFIC_CARD）且 specific_card_name == 「X」
若检测到配对 → equipment_synergy_bonus = +1.0（负面→正面转化价值）。此 bonus 反映"装备卡对我是纯增益而对其他怪兽是净负面的不对称优势"。
检测逻辑：
```
equipment_synergy_bonus = 0.0
for each equip_atom in C.atoms where equip_atom.type == EQUIP_FROM_FIELD_TO_SELF:
    for each prot in C.parameterized_protections:
        if prot.effect_type == UNAFFECTED_BY_SPECIFIC_CARD and prot.specific_card_name == equip_atom.target_card_name:
            equipment_synergy_bonus += 1.0
            break  # 每对匹配的(装备目标, 免疫卡名)仅计算一次
```
若 C 的 EQUIP_FROM_FIELD_TO_SELF 未指定特定卡名（如"给这张卡装备"的上下文暗示而非显式卡名引用）→ 需通过 named_references 回溯匹配（检查 effect_text 中「」引用的卡名与设备目标的语义关联）。对不明确的 case（无显式卡名），默认不给 bonus（缺失具体证据）。

**费用筛选修正**：若费用原子带属性/种族/字段/类型筛选，且 D 中符合条件卡 < 5 张 → cost_atom.value × 1.12（可选池缩小）。D 中符合条件卡 < 2 张时，软费用半减门槛从 1 提高到 2。

**共享资源池竞争 ICP 聚合折扣（P30新增·ISSUE-1）**：
当一张卡的多个效果消耗**同一有限资源池**时（如同一个超量怪兽的所有素材、同一组指示物、同一个有限 ATK 基础值），这些效果不能简单地"独立加和"——玩家在使用一个效果后会减少可用于其他效果的资源，形成**效果间互斥**。框架应引入共享资源约束折扣：

```
shared_resource_conflict_penalty = 0.0
shared_resources_detected = detect_shared_resource_pools(parsed_C)

for each resource_pool in shared_resources_detected:
    effects_consuming = [eff for eff in parsed_C.effects if eff.consumes_from(resource_pool)]
    
    if len(effects_consuming) >= 2:
        # 按"资源分配最优"而非"独立加和"建模
        # 简化方案：对共享同一资源池的 N 个效果，取 max(effect_value_i) + Σ(0.35 × effect_value_j for j≠best)
        # 即：最优效果全额贡献，其余效果仅保留 35% 的"备选价值"
        sorted_values = sort_by_value(effects_consuming, descending=True)
        adjusted_value = sorted_values[0] + 0.35 × sum(sorted_values[1:])
        naive_value = sum(sorted_values)
        
        penalty = naive_value - adjusted_value
        shared_resource_conflict_penalty += penalty

# 最终 ICP 减去共享资源竞争惩罚
ICP = clamp(ICP_raw - shared_resource_conflict_penalty, 0, 10)
```

**共享资源池检测规则**：
1. **超量素材池**：若 C.monster_type == XYZ 且有 ≥2 个 effects 的 cost_atoms 包含 COST_DETACH_XYZ_MATERIAL / COST_DETACH_XYZ_MATERIAL_MULTI → 所有取除素材的效果共享同一素材池。附加检测：若某效果是 PASSIVE ATK_GAIN_WHILE_ON_FIELD 且 ATK 依赖素材数量（如"攻击力上升素材数量×X"）→ 此效果也间接消耗素材池（素材被取除后 ATK 下降），应纳入竞争者集合
2. **指示物池**：若 ≥2 个 effects 消耗同一类名称的指示物（如"魔力指示物"）→ 共享同一指示物池。检测方式：提取 effect_text 中"把X个[指示物名]取除"模式，按指示物名称分组
3. **ATK 基础值池**：若某效果的产出与 ATK 值正相关（如 LP_DAMAGE_EQUAL_TO_ATK），而另一效果的 cost 降低 ATK（如 COST_REDUCE_ATK），则两者共享 ATK 值池
4. **装备卡池**：若 C 的 EQUIP_FROM_FIELD_TO_SELF 将场上某装备卡装备到自身，且 ATK_GAIN 依赖"装备卡数量"→ 装备卡数量是共享池（装备卡可能被其他效果解除/转移）

**对 EFFECT③ 的应用示例（本卡）**：
- 效果①：PASSIVE ATK_GAIN_WHILE_ON_FIELD（素材数×500）→ 消耗素材池（间接）
- 效果②：COST_DETACH_XYZ_MATERIAL（取除1个）→ 消耗素材池（直接）
- 效果③：COST_DETACH_XYZ_MATERIAL_MULTI（任意数量取除）→ 消耗素材池（直接）
- shared_resources_detected = ["超量素材池"]
- effects_consuming = [eff①, eff②, eff③]
- 按价值排序（假设 eff③ > eff② > eff①）→ adjusted = eff③ + 0.35 × eff② + 0.35 × eff①
- 而 naive = eff③ + eff② + eff①（原框架行为）
- penalty = naive - adjusted → 扣除约 65% × eff② + 65% × eff①
- 此惩罚反映"使用效果③的任意数量取除后，效果①的 ATK 下降，效果②可能无素材可用的互斥现实"

**与 cost_reuse_bonus 的关系**：cost_reuse_bonus（同一笔 cost 服务多效果→正向奖励）和 shared_resource_conflict_penalty（资源竞争→负向惩罚）是**正交的**两个维度。cost_reuse 奖励"一次 cost 做多件事"的效率，shared_resource 惩罚"资源有限导致的互斥"。两者同时应用，结果可能相互抵消（如某卡 cost 效率高但资源总量有限）——这正是真实卡片的精确反映。

**与 RESOURCE_BOUNDED 频率限制的关系**：RESOURCE_BOUNDED 建模"单个效果能使用多少次"（频率维度），shared_resource_conflict 建模"多个效果能否同时发挥作用"（互斥维度）。两者层叠：RESOURCE_BOUNDED 先收缩每个效果的 frequency_multiplier，shared_resource 再对各效果间做互斥折扣。对 detach-type 超量怪兽而言，两个维度都适用：素材总量有限（RESOURCE_BOUNDED），多个取除效果竞争同一素材（shared_resource）。

#### 3.4.1 设计性负面效果的净收益建模（P36新增·GAP修复）

部分怪兽拥有**故意设计的负面效果**（如废铁金刚的"召唤时自身破坏"、某些卡"这张卡不能攻击"等）。这些负面影响在原子层面被正确捕捉为负价值或零价值（如 DESTROY+OWN → value=0.0），但框架缺少一个**统一体系**来量化"为正面效果付出的设计成本"。

**核心概念**：在游戏王卡牌设计中，负面效果不是孤立的弱点，而是**支付的成本**——它摊薄了正面效果的得分，但也使K社允许该卡拥有更强的正面效果（因为整体设计有自平衡性）。框架应通过"设计性负面扣除"反映这一成本，同时通过"因果链 bonus"（已在 §3.4 中扩展）反映负面→正面的转化价值。

**检测条件**：满足以下条件的 DESTROY+OWN 原子被视为"设计性自毁"：
```
1. atom.type == DESTROY
2. atom.target_owner == OWN（破坏己方卡）
3. atom.is_self == True（破坏自身）
4. trigger_condition ∈ {ON_SUMMON, ON_NORMAL_SUMMON}（召唤时立即触发）
5. is_mandatory == True（必发，不可绕过）
```

**设计性自毁的成本计算**：
```
self_destruct_design_cost = 0.0
if C 有满足上述条件的自毁效果:
    # 基础成本：消耗1次通召权 + 1张手卡，获得的价值为 0（卡立即离场）
    base_cost = 2.5  # 1次通召权价值 ≈ 1.5 + 1张手卡 ≈ 1.0 = 2.5
    
    # 折扣：若自毁的产物（卡在墓地）能被其他效果利用 → 成本降低
    if C 有墓地触发效果（trigger_condition ∈ {ON_DESTROYED, ON_SENT_TO_GY, ON_EFFECT_DESTROYED}）:
        # 墓地效果将"自毁"转化为"有用资源" → 成本打折
        grave_effect_value = 该墓地效果的 ICP 贡献（独立计算的 raw_value）
        cost_discount = min(0.80, grave_effect_value / 5.0)  # 最多减免 80%
        self_destruct_design_cost = base_cost × (1.0 - cost_discount)
    else:
        # 无墓地利用效果 → 自毁是纯粹损失
        self_destruct_design_cost = base_cost  # 全额扣除
```

**示例（废铁金刚）**：
- 效果①：ON_SUMMON + DESTROY+OWN → 设计性自毁，base_cost = 2.5
- 效果②：ON_DESTROYED + 被废铁卡破坏时回收墓地废铁怪兽 → 墓地利用效果
- grave_effect_value = RECOVER_TO_HAND(2.2) × quality(0.9, 废铁怪兽) × timing_window(0.18, ON_DESTROYED×0.45 × DESTROYED_BY_ARCHETYPE_EFFECT×0.40) × frequency(1.5, P36修正) × timing_word(1.0, 场合) ≈ 0.535
- cost_discount = min(0.80, 0.535/5.0) = min(0.80, 0.107) = 0.107
- self_destruct_design_cost = 2.5 × (1.0 - 0.107) = 2.5 × 0.893 = 2.233
- 最终 ICP 贡献 = 效果②的 raw_value − 2.233（设计成本）+ 0.50（因果链 bonus）
- 净效果：自毁成本被墓地回收价值部分抵消（约11%减免），因果链 bonus 进一步奖励设计精密性

**注意**：此设计成本在 ICP 中扣分，但在 D₃ SYN（本家协同）中不重复扣分——SYN 有自己的成本收益模型。

**P42新增·DIV-2·Spirit机制性回手语境豁免**：

Spirit怪兽的SELF_RETURN_TO_HAND不应被简单视为"纯负收益"——它是Spirit生态的核心组件。Spirit卡的设计本意是"短暂存在后回手，配合Spirit支援卡形成循环玩法"。当C满足以下条件时，SELF_RETURN_TO_HAND的负收益得分应获得语境折扣：

```
# === P42-6 Spirit回手语境豁免 ===
def spirit_return_contextual_exemption(C, effect):
    """
    若C是Spirit怪兽且其回手效果是Spirit机制行为（非设计性负面），
    则给予负收益原子语境折扣，避免将Spirit机制性回手误判为纯负面。
    """
    if not (C.is_spirit or C.inferred_spirit):
        return 0.0  # 非Spirit，不适用此豁免
    
    # 检测条件：该Effect含SELF_RETURN_TO_HAND且无正收益原子补偿
    has_return = any(atom.type == SELF_RETURN_TO_HAND for atom in effect.atoms)
    has_positive_in_same_effect = any(atom.value > 0 for atom in effect.atoms)
    
    if not has_return:
        return 0.0
    
    # 检查D中是否有Spirit支援卡（使"回手→再出场"形成良性循环）
    spirit_support_in_D = any(
        other.is_spirit or other.inferred_spirit 
        or any(scope.type == ABILITY and scope.value == "SPIRIT" 
               for atom in other_effect.atoms 
               for group in atom.scopes_groups 
               for scope in group)
        for other in D.cards if other != C
        for other_effect in other.effects
    )
    
    # 豁免折扣计算
    if has_positive_in_same_effect:
        # Effect内有正收益原子（如SS_TOKEN）→ 回手是"为正面产出付出的代价"
        # 已在净收益计算中自然抵消，不需要额外豁免
        exemption_rate = 0.0
    elif spirit_support_in_D:
        # 纯回手效果 + D中有Spirit支援 → 回手是循环引擎的一部分
        # "回手→下回合再通召→再触发Spirit支援效果→再回手"形成每回合价值循环
        # 豁免50%的负收益（-2.5 → -1.25），因为回手创造了下回合再出场的"机会"
        exemption_rate = 0.50
    else:
        # 纯回手效果 + D中无Spirit支援 → 回手确实是纯损失（少有循环价值）
        # 豁免30%（保守）——即使无同系支援，回手至少避免了被战斗/效果去除
        exemption_rate = 0.30
    
    # 最终豁免值
    raw_negative = sum(atom.value for atom in effect.atoms if atom.value < 0)
    exemption_value = abs(raw_negative) * exemption_rate
    return exemption_value  # 正数，加回ICP
```

**示例（灵魂鸟-巫鹤）**：
- Effect②：仅有SELF_RETURN_TO_HAND(-2.5)，无正收益原子
- D中含其他Spirit怪兽（灵魂鸟-忍鸦、灵魂鸟-传鸠等）→ spirit_support_in_D = True
- exemption_rate = 0.50 → exemption_value = 2.5 × 0.50 = 1.25
- Effect② 净ICP贡献 = -2.5 + 1.25 = -1.25（而非原始-2.5）
- 整体ICP = Effect①(+0.95) + Effect②(-1.25) = -0.3（小幅负值，更合理反映"Spirit下级抽卡引擎但需通召权"的价值）

**与设计性自毁模型的区别**：
- 自毁模型（§3.4.1）：DESTROY+OWN在出场时触发→ 卡立即离场 → 全额扣除(2.5)，由墓地利用效果部分弥补
- Spirit回手豁免（P42-6）：SELF_RETURN_TO_HAND在结束阶段触发 → 卡已用了一回合 → 负收益打折（0.50），因为回手创造了循环机会
- 两者都是"设计性负面"，但时间维度不同（立即 vs 延迟）导致折扣率差异

**P50-FIX-9·PASSIVE负面效果的条件满足概率**：

"没有场地魔法→破坏"这类PASSIVE_CONDITIONAL_SELF_DESTROY不是无条件全场适用——其实际惩罚取决于条件不满足的概率。若玩家能主动维持条件（如D中有场地魔法），则负面效果很少触发→ICP扣分应乘以(1-condition_satisfaction_probability)：
```
# 条件满足概率 = P(条件被满足|玩家可主动维持)
if C.conditional_self_destruct and C.conditional_self_destruct.can_be_prevented_by_player:
    condition_satisfaction_probability = 0.85  # 玩家可主动维持→85%时间条件满足
else:
    condition_satisfaction_probability = 0.55  # 玩家被动受制→55%时间条件满足
# 负面的净扣分 = design_cost × (1 - condition_satisfaction_probability)
# 反映"大多数时候负面不触发"的现实——不再当作无条件全场适用
```

**P50-FIX-5·conditional_negative_removability（可主动解除的负面效果弹性）**：

当C同时拥有负面PASSIVE（如效果②"其他怪兽不能攻击"）和可触发C自毁的机制（如效果③"没有场地魔法→破坏"），负面PASSIVE不是无条件永久的——玩家可通过主动操作（去除己方场地魔法→C自毁→解除攻击限制）来终止负面效果。这种"嵌套设计"应获得战术弹性折扣：

```
# === P50-FIX-5 conditional_negative_removability ===
conditional_negative_removability_bonus = 0.0

# 检测条件：C有NEGATIVE_AURA原子 且 C有PASSIVE_CONDITIONAL_SELF_DESTROY
if C has NEGATIVE_AURA atom AND C.conditional_self_destruct is not None:
    # 玩家可通过让条件不满足（如去除场地魔法→C自毁→解除光环）来主动解除负面
    
    # 解除可行性 = P(玩家能主动让条件不满足)
    removability_feasibility = 0.0
    csd = C.conditional_self_destruct
    if csd.required_state_type == FIELD_SPELL_ABSENT:
        # 玩家可通过发动另一张场地魔法（覆盖旧场地）、用效果破坏己方场地等方式主动解除
        removability_feasibility = 0.75  # 高可行——玩家控制场地魔法的放置
    elif csd.required_state_type == FIELD_SPECIFIC_CARD_ABSENT:
        removability_feasibility = 0.50  # 取决于D中是否有手段去除该特定卡
    elif csd.required_state_type == LP_BELOW:
        removability_feasibility = 0.30  # LP只能减不能加（主动降LP风险大）
    
    # 通过自毁解除光环的代价：C死亡（失去4000ATK等）——这不是无代价的
    # 代价抵消部分弹性收益
    sacrifice_penalty = 0.65  # C的ICP价值越高，牺牲代价越大
    if C.icp_raw and C.icp_raw > 5.0:
        sacrifice_penalty = 0.45  # 高价值卡牺牲更不划算
    
    # 净弹性bonus
    removability_net = removability_feasibility × sacrifice_penalty
    # 映射到ICP加分（反映"可选择何时解除"的战略灵活性）
    conditional_negative_removability_bonus = removability_net × 0.8
    # 范围: 0.75×0.65×0.8=0.39（低价值卡）到 0.75×0.45×0.8=0.27（高价值卡）

def detect_negative_aura_removable_by_self(C):
    """
    扩展检测：负面PASSIVE是否可通过C自身的其他效果主动解除。
    不限于NEGATIVE_AURA——任何负面PASSIVE（如限制自身、限制友军）
    若可通过C自身机制解除，都适用此折扣模型。
    """
    has_negative_passive = False
    has_self_removal_mechanism = False
    
    for effect in C.effects:
        if effect.trigger_condition == PASSIVE and not effect.triggered_passive:
            if any(atom.value < 0 for atom in effect.atoms):
                has_negative_passive = True
    
    # 自毁型：通过状态条件让C自动离场
    if C.conditional_self_destruct is not None:
        has_self_removal_mechanism = True
    
    # 主动牺牲型：C有效果可以主动送墓/解放/除外自身
    for effect in C.effects:
        if effect.costs:
            for cost in effect.costs:
                if cost in {COST_SEND_SELF_TO_GY, COST_TRIBUTE_SELF, COST_BANISH_SELF_FROM_FIELD,
                            COST_DESTROY_SELF}:
                    has_self_removal_mechanism = True
                    break
    
    return has_negative_passive and has_self_removal_mechanism

# 通用应用：任何满足"负面PASSIVE + 自身可主动解除"的卡都获得此bonus
if detect_negative_aura_removable_by_self(C):
    conditional_negative_removability_bonus = max(
        conditional_negative_removability_bonus, 
        0.25  # 最低弹性bonus（即使低可行性也有基本"可解除"的战略选项价值）
    )
```

**P50-FIX-11·设计性负面区分"纯负面"和"可被自身体系利用的负面"**：
```
# 若负面效果与C自身其他效果形成因果链（如自毁→触发墓地效果），
# design_cost打折扣——因为负面不是孤立的弱点，而是效果链的必要前置
if C有design_cost（§3.4.1）:
    for each negative_effect in C.effects where negative_effect has design_cost:
        # 检查负面影响是否为另一正面效果的触发前提
        if 存在其他effect满足：
            other_effect.trigger_condition == 与negative_effect的产出相关（如ON_DESTROYED与自毁相关）
            AND other_effect有正面产出（特召/检索/回收等）:
            # 因果链检测通过→负面是"设计性前置"，cost打折扣
            design_cost *= 0.6  # P50-FIX-11折扣——"这负面不是bug，是feature"
            # 备注：self_enabling_chain_bonus（§3.4）已经为有因果链的卡加分，
            # 此折扣在design_cost层面减少扣分——两者方向一致、维度不同
```

**P51扩展·条件性自身行为限制的设计成本建模（ARCH-2补充）**：

P50的设计性负面建模仅覆盖"自毁型负面"（DESTROY+OWN，召唤时触发），未覆盖"条件性自身行为限制"（PASSIVE_CONDITIONAL_SELF_RESTRICTION）这一大类设计成本。P51扩展新增以下检测和评分路径：

```python
def conditional_self_restriction_design_cost(C):
    """
    对PASSIVE_CONDITIONAL_SELF_RESTRICTION类型的负面效果计算设计成本。
    核心原理："在条件不满足时限制自身行为"是设计者为平衡卡的强度
    而有意植入的约束——它不是偶然的弱点，而是蓄意的设计成本。
    """
    total_cost = 0.0
    
    for effect in C.effects:
        if effect.trigger_condition != PASSIVE_CONDITIONAL_SELF_RESTRICTION:
            continue
        
        # 提取限制类型
        restriction_type = extract_self_restriction_type(effect)
        # 可能的子类型：SELF_CANNOT_ATTACK, SELF_CANNOT_ACTIVATE, 
        #              SELF_CANNOT_BE_USED_AS_MATERIAL, SELF_CANNOT_DIRECT_ATTACK
        
        # 提取条件
        condition_desc = extract_condition_from_effect(effect)
        # 如："自己场上没有其他的「娱乐伙伴」卡存在"
        
        # === 条件满足概率估算 ===
        # P(条件满足 | D中有足够字段卡密度)
        archetype_in_condition = extract_archetype_from_condition(condition_desc)
        if archetype_in_condition:
            # D中该字段卡密度
            field_density = count_cards_with_archetype(D, archetype_in_condition) / len(D)
            # 场上期望已有数 = f(D中检索能力, 展开速度)
            # 简化：P(条件满足) = min(1.0, field_density × 3.0)
            # 3.0系数反映"卡组中每1/3比例字段卡≈能铺开1张字段卡在场"
            p_condition_met = min(1.0, field_density * 3.0)
        else:
            # 非字段条件（如"自己场上有怪兽存在"）
            p_condition_met = 0.80  # 较容易满足
        
        # === 基础设计成本 ===
        # 不同限制类型的成本权重
        restriction_cost_weights = {
            SELF_CANNOT_ATTACK: 1.8,          # 攻击是怪兽的基础功能，失去攻击≈半残
            SELF_CANNOT_DIRECT_ATTACK: 0.6,    # 仅不能直接攻击，仍可攻击怪兽
            SELF_CANNOT_ACTIVATE: 2.5,         # 不能发动效果≈完全无用
            SELF_CANNOT_BE_USED_AS_MATERIAL: 1.2,  # 不能作为素材≈功能性受限
        }
        base_restriction_cost = restriction_cost_weights.get(restriction_type, 1.5)
        
        # === 条件性折扣 ===
        # 高P(条件满足)→限制很少触发→设计成本低
        # 低P(条件满足)→限制经常触发→设计成本高
        condition_discount = 1.0 - p_condition_met  # P(条件不满足)=P(限制生效)
        
        # === 可解除性修正 ===
        # 玩家能否通过主动操作解除限制？
        # 条件为"有其他XX卡在场"→可通过召唤解除→可解除性高
        removability = 0.0
        if "没有其他的" in condition_desc or "不存在" in condition_desc:
            # 需要满足正向条件→可通过召唤/检索来解除
            removability = 0.25  # 25%的价值恢复（"虽然有限制但我可以主动解除"）
        elif "没有" in condition_desc:
            # 需要消除某个状态→更难主动解除
            removability = 0.10
        
        # === 净设计成本 ===
        restriction_cost = base_restriction_cost * condition_discount * (1.0 - removability)
        total_cost += restriction_cost
        
        # === P50-FIX-11兼容：因果链折扣 ===
        # 若此负面与C的其他效果形成因果链（如限制→触发另一效果）
        # → 负面是"设计性前置"，cost进一步打折扣
        if has_causal_chain_from_restriction(C, effect):
            total_cost *= 0.6  # 复用P50-FIX-11的折扣逻辑
    
    return total_cost


def extract_self_restriction_type(effect):
    """从效果文本提取自身行为限制的原子子类型"""
    text = effect.effect_text
    if "不能攻击" in text:
        if "直接攻击" in text:
            return SELF_CANNOT_DIRECT_ATTACK
        return SELF_CANNOT_ATTACK
    if "不能发动" in text:
        return SELF_CANNOT_ACTIVATE
    if "不能作为" in text and ("素材" in text or "同调" in text or "融合" in text or "链接" in text or "超量" in text):
        return SELF_CANNOT_BE_USED_AS_MATERIAL
    return SELF_CANNOT_ATTACK  # 默认fallback
```

**槌子巨象示例应用**：
```
效果②: PASSIVE_CONDITIONAL_SELF_RESTRICTION
  - restriction_type = SELF_CANNOT_ATTACK
  - condition_desc = "自己场上没有其他的「娱乐伙伴」卡存在"
  - archetype_in_condition = "娱乐伙伴"
  - field_density = 假设D中15/40=0.375（典型EM卡组）
  - p_condition_met = min(1.0, 0.375 × 3.0) = 1.0（EM卡组中极易满足）
  - condition_discount = 1.0 - 1.0 = 0.0
  - 解读：在纯EM卡组中，效果②的限制几乎不触发→设计成本接近0
  
  但若在非EM卡组（仅投入此卡，0张其他EM卡）：
  - field_density = 0.0 → p_condition_met = 0.0
  - condition_discount = 1.0 → 限制总是生效
  - restriction_cost = 1.8 × 1.0 × 0.75 = 1.35
  - 解读：此卡在非EM卡组中是"不能攻击的2600ATK墙壁"→设计成本显著
  
  → 框架通过条件概率自然地给出"此卡在EM卡组中价值高于非EM卡组"的评分差异
```

**与P50-FIX-5 conditional_negative_removability的关系**：
- P50-FIX-5建模"通过自毁来解除光环负面"的嵌套设计弹性（正面bonus）
- 本P51扩展建模"通过满足正向条件来解除自身限制"的条件性设计成本（负面cost）
- 两者方向不同：(1) P50-FIX-5奖励"有自毁出口"的设计灵活性；(2) P51扩展核算"限制在条件不满足时确实存在"的现实成本
- 两者可同时作用于同一张卡（如C同时有PASSIVE_CONDITIONAL_SELF_RESTRICTION和PASSIVE_CONDITIONAL_SELF_DESTROY）

##### 3.4.1.1 ConditionalEffectAmplification 的 ICP 聚合处理（P55新增·ARCH-2）

> **设计目的**：当Effect包含ConditionalEffectAmplification结构时（效果总是可发动，但满足条件时效果增强），ICP聚合需要区分base_atoms（无条件部分·全额计分）和amplified_atoms（条件满足时追加·乘以P(amplification_condition_met)折扣）。

**ICP聚合公式**：

```python
# 对于包含ConditionalEffectAmplification的效果
if effect.conditional_amplification is not None:
    amp = effect.conditional_amplification
    
    # === base_atoms：总是全额计分 ===
    icp_base = sum(atom.value for atom in amp.base_atoms)
    
    # === amplified_atoms：乘以条件概率折扣 ===
    P_amp = amp.P_amplification_condition_met  # 从CoLinkModel或环境矩阵取值
    icp_amplified = sum(atom.value for atom in amp.amplified_atoms) * P_amp
    
    # === 总ICP ===
    icp_effect = icp_base + icp_amplified
    
    # === 频率修正 ===
    # amplified_atoms在每次效果发动时动态判定→
    # effective_frequency = frequency_multiplier × P_amp（仅对amplified部分）
    icp_effect_total = icp_base * frequency_multiplier + icp_amplified * frequency_multiplier * P_amp
```

**与 ConditionalEnhancement 的关键区别**：

| 维度 | ConditionalEnhancement（GAP-2） | ConditionalEffectAmplification（P55-ARCH-2） |
|------|-------------------------------|---------------------------------------------|
| 条件判定时机 | 召唤时一次性判定 | 每次效果发动/结算时动态判定 |
| 条件未满足时 | enhanced_atoms永久无效 | amplified_atoms本次不生效，下次可再判定 |
| P(条件满足)的影响 | 仅增强部分×P(material_satisfied) | 增强部分×P(amplification_condition_met) |
| 频率修正 | enhanced部分不额外打折 | amplified部分×P_amp作为effective_frequency |
| base_atoms | 始终全额计分 | 始终全额计分 |
| enhanced/amplified | 召唤时满足→后续一直有效 | 每次使用效果时重新判定 |

**管弦乐琴示例**：
```python
# Orcustrion Effect ② with ConditionalEffectAmplification
# base_atoms: [RETURN_TO_DECK(3 cards, scope=MACHINE+OWN from BANISH)]
#   value = 3 * RETURN_TO_DECK_from_BANISH_base(1.2) = 3.6
#
# amplified_atoms: [ATK_BECOME(0, opponent_linked), DEF_BECOME(0), NEGATE_EFFECT(opponent_linked)]
#   ATK_BECOME: -(2200/500*0.4)*0.6 = -1.056 (P55-FIX-3 opponent estimation)
#   DEF_BECOME: -(1500/500*0.35)*0.6 = -0.63
#   NEGATE_EFFECT: base=3.0 * 1.0(permanent) = 3.0
#   amplified_total = (-1.056) + (-0.63) + 3.0 = 1.314
#
# P_amp = P(opponent_has_linked_monster) ≈ 0.65 (环境常数)
#   Note: 这里不是P(linked)，而是P(对方有连接状态的怪兽)≈
#   对方卡组中有链接怪兽且处于连接状态的概率
#
# icp_effect_② = 3.6 + 1.314 * 0.65 = 3.6 + 0.854 = 4.454
# icp_effect_②_total = 3.6 * 1.0(HARD_OPT) + 0.854 * 1.0 * 0.65 = 3.6 + 0.555 = 4.155
```

**P(amplification_condition_met) 估算方法（按条件类型）**：

| 条件类型 | 估算方法 | 默认P值 |
|---------|---------|--------|
| OPPONENT_HAS_LINKED_MONSTER | 环境元知识：现代游戏王中链接怪兽极普遍 | 0.65 |
| OPPONENT_HAS_ANY_MONSTER | 环境元知识 | 0.80 |
| SELF_GY_HAS_ARCHETYPE | D中字段卡密度 × 送墓概率 | 0.55~0.75 |
| LP_COMPARE | 50%概率己方LP低于对方（对称假设） | 0.50 |
| FIELD_HAS_SPECIFIC_CARD | D中该卡的密度 × 出场概率 | 0.30~0.60 |

**与CoLinkModel（§3.4.7·P55-ARCH-3）的联动**：
- OPPONENT_HAS_LINKED_MONSTER条件：对方有链接状态的怪兽概率=对方卡组中链接怪兽密度×P(对方链接怪兽处于连接状态)
- 默认使用环境常数0.65（现代环境中约65%的对局对方场上有连接状态的链接怪兽）
- 若环境数据可用→使用真实统计数据替代默认值

### 3.4.2 资源转换效率模型（P36新增·GAP修复）

对于"付出 X → 获得 Y"型的效果链（如废铁金刚：通召权 + 手卡 + 本家破坏效果 → 回收墓地1只废铁怪兽），框架应补充一个**资源转换效率**的度量，量化"投入产出比"。

**检测条件**：
```
1. C 有设计性自毁（满足 §3.4.1 条件）
2. C 有墓地触发效果（通过因果链与自毁关联）
3. 墓地触发效果的触发需要外部资源的额外投入（如废铁金刚效果②需要另一张废铁卡发动破坏效果）
```

**资源转换效率计算**：
```
resource_conversion_bonus = 0.0
if 满足上述检测条件:
    # 投入端 (input)
    input_cost = 0
    input_cost += 1.0  # 1张手卡（废铁金刚）
    input_cost += 1.5  # 1次通常召唤权
    # 额外投入：需要另一张废铁卡的效果破坏
    external_requirement = 检测效果②是否有关联 TriggerConstraint（如 DESTROYED_BY_ARCHETYPE_EFFECT）
    if external_requirement:
        input_cost += 0.8  # 需要额外1张本家卡作为"破坏的施动者"
    
    # 产出端 (output)
    output_value = 墓地触发效果中各原子的 raw_value 之和
    # 例：废铁金刚效果②：RECOVER_TO_HAND(2.2) × quality(0.9) ≈ 1.98
    
    # 净转换效率
    net_efficiency = output_value / max(input_cost, 0.5)  # 防止除以零
    # 净效率 > 1.0 → 资源转换是正收益的（"赚资源"）
    # 净效率 < 1.0 → 资源转换是亏本的（但可能作为 extend 工具仍然有用）
    
    # 转换 bonus
    if net_efficiency >= 2.0:
        resource_conversion_bonus = 1.5  # 高效转换 → 显著加分
    elif net_efficiency >= 1.2:
        resource_conversion_bonus = 0.8  # 正收益转换
    elif net_efficiency >= 0.8:
        resource_conversion_bonus = 0.3  # 持平转换
    else:
        resource_conversion_bonus = 0.0  # 亏本转换，不加分（由设计成本扣除体现）
```

**与因果链 bonus 的区别**：
- `self_enabling_chain_bonus`：奖励"效果间的逻辑链条设计精密性"（设计维度）
- `resource_conversion_bonus`：奖励"投入产出是正收益的"（效率维度）
- 两者独立计算，可叠加：废铁金刚可同时获得因果链 bonus（+0.50）和转换 bonus（net_efficiency ≈ 1.98/3.3≈0.6 → +0.0，亏本转换无 bonus）

**注意**：资源转换模型默认假设 D 中有足够的本家卡来满足外部要求（如 DESTROYED_BY_ARCHETYPE_EFFECT 需要的本家破坏源）。若 D 中无此类卡，external_requirement 的 cost 调整为 +3.0（完全不可用，转换效率 = 0），转换 bonus = 0。

#### 3.4.2.1 变量说明

| 变量 | 含义 | 详见 |
|------|------|------|
| `atom.value` | 原子效果基准分 | §3.2 |
| `quality_multiplier` | 目标范围乘数（OR取max, AND取 min×0.85ⁿ⁻¹） | §3.3 |
| `source_location_multiplier` | 来源位置乘数（复合来源取概率加权和） | 下方乘数表 |
| `speed_multiplier` | Spell Speed 乘数（1→1.0, 2→1.3, 3→1.5, 手坑→1.4） | §3.3 |
| `timing_window_multiplier` | 时机窗口乘数（主要阶段→1.0, 战阶→0.4, 伤害步骤→0.2） | §3.3 |
| `timing_word_multiplier` | WHEN→0.85, IF→1.0, AT_THE_MOMENT_OF→1.0（"之际"效果不会错过时点，在事件发生时必然可发动，窗口窄度已由 timing_window_multiplier 单独建模，不重复惩罚）（不适用于遗言和CONDITIONAL/PASSIVE类型） | §3.3 |
| `frequency_multiplier` | NO_RESTRICTION→2.0, HARD_OPT→1.0, ONE_TIME_USE→1.0 | §3.5 |
| `protection_score` | 参数化抗性分 ×0.1（base × source_filter × duration × scope） | §3.2.1 H |
| `floating_score` | 遗言分 ×0.1（产出价值 × 被动折扣0.75~0.85 × 触发概率 × 时机 × 循环溢价） | §3.2.1 I |
| `atk_def_score` | (ATK-1500)/3000×2.0 + (DEF-1000)/3000×0.5，上限3.0。注：现代游戏环境中主流下级怪兽的ATK分布中位数接近1800~2000，但公式以1500为基准维持保守估计以兼容所有环境。DEF贡献权重0.5在链接怪兽（无DEF）占比高的现环境中偏高，但为保留守备力维度的判断价值故维持不变 | - |
| `pendulum_scale_score` | (scale/13)×2.0 + 一致性bonus + 极端性bonus，上限3.0 | §3.4 |
| `tuner_score` | 0.8 + 0.2×(D中配合非调整数/max(怪兽总数,1))×5，上限2.0 | - |
| `symmetry_multiplier` | 效果同时影响双方（"双方..."）→ ×0.80，仅影响对方/自己 → ×1.0（默认）。对称性惩罚反映封锁/负面效果对自己也产生限制的额外成本 | §3.2.1 G1 |
| `lock_score` | LOCK 原子分：Σ(lock_atom.value × scope_modifier × duration_modifier × frequency_multiplier × timing_window_multiplier* × 0.6)。*timing_window_multiplier 默认=1.0，若 triggered_passive=True 则取触发源窗口乘数（P26新增·I1修复）。涵盖 LOCK_*（全局封锁）和 ATTACK_LOCK_TARGET（单点攻击封锁·P26新增）。PASSIVE 类型的封锁效果使用 lock_score 而非主求和路径 | §3.2.1 G1·G2 |
| `destroy_substitute_score` | 代破原子分：Σ(dest_sub_atom.value × source_location_multiplier_destroy_sub × max_uses_ratio × frequency_multiplier × 0.15)。**P25增强**：新增 source_location_multiplier_destroy_sub（手卡×1.30，墓地×0.90，场上×1.0，复合来源概率加权）。PASSIVE 类型的代破效果不适用 speed/timing | §3.2.1 S |
| `level_change_score` | 等级变化效果分 ×0.1 | §3.2.1 K1 |
| `battle_position_score` | 表示形式变更效果分 ×0.1 | §3.2.1 K2 |
| `attribute_change_score` | 属性赋予/变更效果分 ×0.1 | §3.2.1 K3 |
| `race_change_score` | 种族赋予/变更效果分 ×0.1 | §3.2.1 K4 |
| `sequential_dependency_discount` | "那之后"后段原子 ×0.85（前段失败后段不发），默认1.0 | §2.6 5c |
| `self_enabling_chain_bonus` | 隐式自设置链条 bonus：cost 创造另一效果的触发前提时 +0.3/edge（P23·P5） | §3.4 ICP 聚合 |
| `cost_reuse_bonus` | 费用复用效率 bonus：同一 cost 服务于多个效果时每额外服务一个 +0.3（P23·G7） | §3.4 ICP 聚合 |
| `shared_resource_conflict_penalty` | 共享资源池竞争折扣（P30·ISSUE-1）：多效果消耗同一有限资源池时，互斥导致独立加和高估，扣除 max(最优效果) 之外其余效果的 65% | §3.4 ICP 聚合 |
| `equipment_synergy_bonus` | 装备-免疫负向转化联动 bonus（P29·缺口3补充）：负面装备转为纯增益的不对称价值 | §3.4 ICP 聚合 |

> **SS_SELF_* 系列例外**：SS_SELF_FROM_HAND / SS_SELF_FROM_GY / SS_SELF_FROM_HAND_GY / SS_SELF_FROM_BANISH / SS_SELF_FROM_PENDULUM_ZONE 的基准 value 已内嵌来源信息，source_location_multiplier 强制为 1.0。
>
> **临时保护说明**：duration=THIS_TURN 的保护 ×0.35 后 contribution 自然远低于 PERMANENT 保护，不会出现"临时保护比永久保护分高"的倒挂。

**来源位置乘数表**（source_location_multiplier）：

通用乘数（默认，适用于 SEARCH / RECOVER / REMOVAL / NEGATION / FLOATING 输出 / PROTECTION 等大多数原子类型）：

| 来源位置 | 乘数 | 说明 |
|---------|------|------|
| HAND | 0.8 | 从手卡消耗资源 |
| GY | 1.5 | 从墓地利用已消耗资源 |
| BANISH | 1.8 | 从除外区回收。**P25增强**：从除外区获取资源比从墓地回收价值更高（1.8 > 1.5），因为除外区是比墓地更"远"的资源区，卡被除外后通常更难回收。参见 §3.2.1 S 中代破的 source_location 乘数表 |
| DECK | 1.6 | 从卡组直接获取，压缩卡组 |
| FIELD | 1.0 | 从场上转移 |
| EXTRA_DECK | 1.4 | 从额外卡组获取 |
| OPPONENT_FIELD | 1.8 | 从对方场上掠夺 |
| PENDULUM_ZONE | 1.2 | 从灵摆区发动/特召。前提是此卡已被放置到灵摆区（消耗一次灵摆放置机会），但出场后的怪兽不占通召权。价值介于 FIELD(1.0) 和 HAND(0.8) 之间 |
| NONE | 1.0 | 无来源概念（如生成衍生物） |

**MILL 专用乘数表**（堆墓的价值模型不同于检索，从卡组堆墓的价值应低于从卡组检索）：

| 来源位置 | 乘数 | 说明 |
|---------|------|------|
| HAND | 0.6 | 从手卡堆墓（通常是cost） |
| DECK | 1.2 | 从卡组堆墓：压缩卡组但不如检索直接可用，乘数低于通用 DECK(1.6) |
| FIELD | 1.0 | 从场上送墓 |
| OPPONENT_FIELD | 1.5 | 从对方场上堆墓 |
| GY | 1.0 | 从墓地到墓地即为NOP |
| BANISH | 1.3 | 从除外区堆墓 |

**SPECIAL_SUMMON 专用乘数表**（SS_SELF_* 系列基准 value 已内嵌来源信息，source_location_multiplier 强制为 1.0，以下仅适用于 SS_OTHER）：

| 来源位置 | 乘数 | 说明 |
|---------|------|------|
| DECK | 1.8 | 从卡组直接拉怪（最高价值）|
| GY | 1.6 | 从墓地苏生 |
| BANISH | 1.5 | 从除外区回收上场 |
| HAND | 1.0 | 从手卡特召（消耗手卡资源）|
| EXTRA_DECK | 1.6 | 从额外卡组拉（绕过正规召唤）|
| EXTRA_DECK_FORMAL | 1.2 | 从额外卡组正规召唤（融合/同调/超量/链接召唤），不绕过手续 → 1.6 × 0.75。仅适用于 FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON 原子类型 |
| OPPONENT_FIELD | 1.8 | 从对方场上拉 |
| PENDULUM_ZONE | 1.2 | 从灵摆区特召（已在灵摆区，主动跳到怪兽区） |
| NONE | 1.0 | 生成衍生物 |

**原子类型判定 source_location_multiplier 选用表**：
| 原子类型 | 使用乘数表 | 说明 |
|---------|-----------|------|
| DRAW | 通用 | |
| SEARCH | 通用 | |
| MILL | MILL专用 | 堆墓价值模型独立 |
| RECOVER | 通用 | |
| SPECIAL_SUMMON (SS_SELF_*) | N/A（强制1.0） | value已内嵌来源 |
| SPECIAL_SUMMON (SS_OTHER) | SS专用 | |
| FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON | SS专用（使用 EXTRA_DECK_FORMAL 乘数） | 正规召唤不绕过手续 |
| REMOVAL | 通用 | |
| NEGATION | 通用 | |
| PROTECTION | NONE(1.0) | 抗性无来源概念 |
| 费用（COST_*） | N/A | 费用直接使用 §3.2.2 的固定扣分值，不使用 source_location_multiplier |

复合来源计算示例（使用概率加权和，替代旧版 max 取法）：
- source_locations = {HAND, GY}（通用表）→ 加权和 = P(来源=HAND)×0.8 + P(来源=GY)×1.5。无 D 数据时默认等权：0.5×0.8 + 0.5×1.5 = 1.15（旧版 max=1.5 高估了复合来源的便利性）
- source_locations = {DECK, GY}（通用表）→ 加权和 = P(DECK)×1.6 + P(GY)×1.5。无 D 数据默认等权：0.5×1.6 + 0.5×1.5 = 1.55
- 若 D 可用，则使用实际概率：P(来源=GY) = D 中能从墓地利用该卡的卡数 / D 总数，P(来源=DECK) = 1 - P(GY)（简化模型）
- 复合来源的加权和公式：`Σ( P(source_i) × value(source_i) )`，其中 P(source_i) 默认为 1/n（等权），有 D 数据时动态计算
- **SEARCH 复合来源特殊处理**：若 SEARCH 的 source_locations 含 {DECK, GY}，两个位置的语义不同——DECK 检索是新资源获取，GY 检索本质是 RECOVER（资源回收）。加权和后额外 × 0.85（折中系数，反映"能检索但非纯粹的检索"语义）
- 此加权规则替代旧版 §3.1 中的 `source_location_multiplier = max(map(...))` 规则

魔法/陷阱卡：ATK/DEF 视为 0，不贡献 ATK_DEF 分。

### 3.4.3 跨效果约束传播层（Cross-Effect Constraint Propagation·P51新增·ARCH-3）

**设计背景**：框架的ICP聚合（§3.4）按Effect独立计算——每个Effect有独立的timing_window、frequency、quality乘数，不与其他Effect交互。但现实中的卡牌设计经常让效果间产生条件耦合：一个Effect的限制性产出（如"不能攻击"）直接封锁另一个Effect的触发前提（如"攻击宣言时"）。这种"负面约束传播"在独立计分中被完全忽视，导致整体卡片价值被错误地按各效果独立求和评估。

**核心机制**：cross_effect_constraint_propagation在ICP聚合之后、clamp之前，扫描Card的所有Effect，检测是否存在"Effect[i]的原子产出→限制Effect[j]的触发条件"的因果链。若存在，Effect[j]的timing_window_multiplier乘以约束满足折扣（constraint_satisfaction_discount），反映"必须先解除约束才能触发"的现实。

**三类约束传播模式检测**：

```python
def detect_cross_effect_constraints(C):
    """
    扫描Card的所有Effect，建立约束传播有向图(G=(V,E))。
    节点V = {Effect[i] for i in range(len(C.effects))}
    有向边E = {(i,j) | Effect[i]的产出约束Effect[j]的触发条件}
    """
    constraints = []
    
    for i, eff_i in enumerate(C.effects):
        for j, eff_j in enumerate(C.effects):
            if i == j:
                continue
            
            # === 模式1：攻击限制→攻击宣言触发失效 ===
            # Effect[i]含"不能攻击"限制（SELF_BEHAVIOR_RESTRICTION/SELF_CANNOT_ATTACK
            # 或RIDER_CANNOT_ATTACK或NEGATIVE_AURA限制自身攻击）
            # → Effect[j]的trigger_condition=ON_ATTACK_DECLARED
            if has_attack_restriction(eff_i) and eff_j.trigger_condition == ON_ATTACK_DECLARED:
                # 检测：限制是否仅针对C自身
                restriction_scope = get_restriction_scope(eff_i)
                if restriction_scope == SELF_ONLY or restriction_scope == SELF_CONDITIONAL:
                    # C自身被限制攻击→无法触发ON_ATTACK_DECLARED
                    constraints.append(CrossEffectConstraint(
                        source=i, target=j,
                        constraint_type=ATTACK_BLOCKED,
                        satisfaction_discount=calc_attack_constraint_discount(eff_i, C)
                    ))
            
            # === 模式2：条件性自身行为限制→效果发动失效 ===
            # Effect[i]含SELF_BEHAVIOR_RESTRICTION（如"不能发动效果"子类型）
            # → Effect[j]的trigger_condition∈{IGNITION, CONDITIONAL_IGNITION_*, ON_*}
            if has_activation_restriction(eff_i):
                restricted_triggers = [ON_SUMMON, ON_SPECIAL_SUMMON, IGNITION, 
                    CONDITIONAL_IGNITION_FROM_HAND, CONDITIONAL_IGNITION_FROM_GY]
                if eff_j.trigger_condition in restricted_triggers:
                    constraints.append(CrossEffectConstraint(
                        source=i, target=j,
                        constraint_type=ACTIVATION_BLOCKED,
                        satisfaction_discount=0.0 if is_self_activation(eff_j) else 0.3
                    ))
            
            # === 模式3：召唤限制→召唤触发失效 ===
            # Effect[i]含"不能特殊召唤"限制（SS_RESTRICTION前导、LOCK_SELF_SS等）
            # → Effect[j]的trigger_condition∈{ON_SUMMON, ON_SPECIAL_SUMMON, ON_NORMAL_SUMMON}
            if has_summon_restriction(eff_i):
                restricted_triggers = [ON_SUMMON, ON_SPECIAL_SUMMON, ON_NORMAL_SUMMON, ON_FLIP_SUMMON]
                if eff_j.trigger_condition in restricted_triggers:
                    constraints.append(CrossEffectConstraint(
                        source=i, target=j,
                        constraint_type=SUMMON_BLOCKED,
                        satisfaction_discount=0.0  # 被限制的召唤方式完全无法执行
                    ))
    
    return constraints


def calc_attack_constraint_discount(eff_i, C):
    """
    计算"不能攻击"约束对攻击宣言触发的折扣。
    折扣反映"需要有其他方式解除此限制或满足条件"的概率。
    """
    # 检测限制的类型
    if eff_i.trigger_condition == PASSIVE_CONDITIONAL_SELF_RESTRICTION:
        # 条件性限制：条件满足时解除
        # 折扣 = P(条件满足|玩家可主动满足)
        condition_text = eff_i.condition_text
        
        # 提取条件："自己场上没有其他的「XX」卡存在的场合"
        # → 玩家可通过召唤其他XX卡来满足条件
        archetype_needed = extract_archetype_from_condition(condition_text)
        if archetype_needed:
            # 条件为"有其他XX卡在场"→ D中XX卡的密度影响满足概率
            p_condition_met = estimate_field_archetype_density(D, archetype_needed)
            return p_condition_met  # 范围: 0.4~0.85
        else:
            # 通用条件（如"自己场上有其他怪兽存在"→较容易满足）
            return 0.75
    
    elif has_negative_aura(eff_i):
        # NEGATIVE_AURA限制自身攻击→可通过让C离场解除
        # 折扣 = P(C可被主动离场 | 有自毁/代破/解放机制)
        if C.conditional_self_destruct is not None:
            return 0.80  # 可通过让条件不满足来让C自毁→解除限制
        else:
            return 0.35  # 需外部手段让C离场→较难主动解除
    
    else:
        # RIDER_CANNOT_ATTACK等骑手限制
        return 0.50  # 中等折扣


def apply_cross_effect_constraints(C, effect_icp_contributions):
    """
    将跨效果约束传播应用到各Effect的ICP贡献中。
    effect_icp_contributions: dict[effect_id -> raw_icp_value]
    返回调整后的dict。
    """
    constraints = detect_cross_effect_constraints(C)
    adjusted = effect_icp_contributions.copy()
    
    for constraint in constraints:
        target_id = constraint.target
        discount = constraint.satisfaction_discount
        
        # 被约束的Effect的timing_window乘以折扣
        # （本质是该Effect要触发必须先让条件满足）
        adjusted[target_id] *= discount
        
        # 记录约束传播edge用于SYN分析（§5.6）
        C.cross_effect_constraints.append(constraint)
    
    return adjusted
```

**槌子巨象示例应用**：
```
效果②: PASSIVE_CONDITIONAL_SELF_RESTRICTION（没有其他EM卡→不能攻击）
效果③: ON_ATTACK_DECLARED（攻击宣言→全体魔陷弹回）

→ cross_effect_constraint检测到模式1：效果②的"不能攻击"→封锁效果③的ON_ATTACK_DECLARED触发
→ constraint_satisfaction_discount = P(D中有其他EM卡同时在场) = ~0.65（娱乐伙伴字段密度中高）
→ 效果③的ICP贡献 × 0.65（而非原始1.0）

→ 这精确反映了"必须先铺开其他娱乐伙伴卡才能让此卡攻击并触发效果③"的设计要求
```

**跨效果约束传播与现有机制的关系**：
- 与self_enabling_chain_bonus（§3.4·P23）互补——前者建模"正面因果链"（A助力B），本层建模"负面约束链"（A封锁B）
- 与conditional_negative_removability（§3.4.1·P50-FIX-5）正交——前者奖励"可通过自毁解除光环"的设计弹性，本层惩罚"约束无条件封锁其他效果"的刚性
- 与shared_resource_conflict_penalty（§3.4·P30）类比——两者都是"效果间互斥"的建模，但前者是资源竞争维度，本层是触发条件维度

**约束传播的SYN维度影响（见§5.6 synergy_asymmetry）**：
- 当C有跨效果约束时，C在SYN中标记为"被动依赖型"（passive_dependent）——它需要字段队友在场才能发挥完整功能
- 约束传播检测到的archetype_needed（如"娱乐伙伴"）在trait_synergy中转化为字段依赖性标记

**P54新增·FIX-5·shared_opt_aggregation（共享OPT的ICP聚合模式）**：

在跨效果约束传播层中，HARD_OPT_PER_EFFECT_VARIANT3（共享OPT）是另一种"效果间互斥"约束——多个效果竞争同一个每回合使用限额。

```python
def detect_shared_opt_in_cross_effect_layer(C):
    """
    在跨效果约束传播层中检测共享OPT，并设置ICP聚合模式。

    共享OPT（HARD_OPT_PER_EFFECT_VARIANT3）的特征：
    - 多个编号效果（①②等）共享同一个"每回合1次"的配额
    - 文本模板："这个卡名的①②的效果1回合只能有1次使用其中任意1个"
    - 与CHOOSE_ONE（同一效果内的●子项选择）不同——
      共享OPT的各效果有独立的trigger_condition/scope/原子
    """
    for card in D:
        if card.frequency_restriction == 'HARD_OPT_PER_EFFECT_VARIANT3':
            # 标记为shared_opt模式
            card.shared_opt_detected = True

            # 提取受影响的效果编号
            affected_numbers = extract_affected_numbers_from_freq_text(card)
            # 如"①②" → [1, 2]

            # 设置聚合模式：max而非sum
            card.icp_aggregation_mode = 'SHARED_OPT_MAX'
            card.shared_opt_group = affected_numbers

            # 标记：这些效果在ICP聚合中不能求和
            for eff_num in affected_numbers:
                if eff_num <= len(card.effects):
                    card.effects[eff_num-1].aggregation_mode = 'MAX_IN_GROUP'
```

**在ICP聚合公式中的处理**（§3.4）：

> **【2026-08-12 已废弃·统一互斥组】** 共享OPT的聚合已与 CHOOSE_ONE 统一为互斥组（`sum×1/√n`，见 §3.3 统一互斥组公式），不再单独用 max+flexibility_bonus。原公式保留供历史参考。

```
# 正常模式（默认）：
ICP = Σ(effect_i.ICP) for all effect_i in C.effects

# 共享OPT模式（历史实现，2026-08-12 起被统一互斥组公式取代）：
shared_group_icp = max(effect_i.ICP for effect_i in shared_opt_group) + flexibility_bonus(+0.5)
other_effects_icp = Σ(effect_j.ICP for effect_j not in shared_opt_group)
ICP = shared_group_icp + other_effects_icp

# 2026-08-12 统一互斥组：
# 共享组（shared_effect_ids 标记，含①全部bullet + ②自身）→ sum×1/√n
shared_group_icp = Σ(effect_i.ICP for effect_i in shared_opt_group) / √(len(shared_opt_group))
```

---

### 3.4.4 身板价值——动态身板基线 + BATTLE_STAT_VALUE（所有怪兽统一分量）

> **设计变更（2026-08-11）**：移除原"通常怪兽替代ICP计算路径"（P37·通常怪兽覆盖修复）。过去白板通常怪兽（`effects` 的 atoms 全空）在 `calculate_icp` 入口提前 return `clamp(dynamic_body_baseline + BATTLE_STAT_VALUE, 0, 10)`，与正常效果路径（`clamp(total × ICP_SCALE_FACTOR, 0, 10)`）形成两条互不一致的打分路径；且 `TYPE_NORMAL` 但带效果文本的卡在边界上既不取 baseline 又被 ×0.6 压缩。现删除该早退分支，**所有怪兽统一走正常效果ICP路径**，`dynamic_body_baseline` 成为每个怪兽（`TYPE_MONSTER`）的固定身板分量。白板通常怪兽仅因"无效果文本"自然落到纯身板评估，不再有独立代码路径。

**统一 ICP 公式（所有怪兽）**：
```
ICP = clamp(
    dynamic_body_baseline(C)          # 身体存在基线（等级分档，见下表）
    + BATTLE_STAT_VALUE_contribution  # 战斗数值价值（见 §3.2.1 X）
    + Σ effect_icp                    # 效果价值（白板怪为 0）
    + 各类惩罚/加成（自肃、自毁、场域约束等）
    , 0, 10
) × ICP_SCALE_FACTOR
```

白板通常怪兽无效果文本，效果项为 0，故：
```
白板怪 ICP = clamp((dynamic_body_baseline(C) + BATTLE_STAT_VALUE_contribution) × ICP_SCALE_FACTOR, 0, 10)
```

> **数值影响（2026-08-11）**：白板怪分值回落——青眼白龙 8.5 → 5.1、白骨 3.1 → 1.9。原 P37"覆盖修复"使顶级白板怪（青眼白龙 8.5）虚高超过多数效果怪，与现代环境真实可玩性不符；统一路径后白板怪按"身板 + 无效果"评估。

> **P39-5重构说明**：`level_tribute_penalty` 从ICP公式中移除。原因是祭品成本在ICP中形成"出场代价压低自身价值"的语义，同时在EFF（§7）的 `tribute_cost_for_normal_summon` 中又作为分母加重"你花了很多资源才出场"的代价——同一个"需要祭品"的事实被双重计数。P39-5修复后：
> - **ICP 仅衡量"卡本身的价值"**：一张ATK 3000 / Lv8的通常怪兽在场上就是个强力打手，无论出场花了多少资源。祭品成本不应压低"在场价值"评估。
> - **EFF 集中衡量"使用成本"**：`tribute_cost_for_normal_summon` 已在EFF分母中体现"花资源出场值不值"，无需在ICP中重复扣分。
> - 此修复也消除了高ATK通常怪兽被系统性低估的问题——如4000/4000 Lv8通常怪兽旧ICP≈8.48（被level_tribute_penalty -2.0压低），新ICP≈10.0（clamped），真正反映其作为顶级打手的战场价值。

> **P38重构说明**：
> - **I1修复**：基线从硬编码 `5` 改为 `dynamic_body_baseline(C)`——旧基线使任何通常怪兽（含0/0/Lv1）至少得5.3分，在0~5分段完全失去区分度。新基线按等级分档，低等级通常怪兽的"身体存在价值"由BATTLE_STAT_VALUE差异化捕获，而非统一常量
> - **I3/G6修复**：`archetype_belonging_bonus` 和 `trait_icp_bonus` 从ICP移至 SYN 维度的 `trait_synergy` 中（§5.6）——"字段归属可被检索"属于可出性/协同范畴，非单卡自身强度。"种族/属性/等级稀有性"的价值体现在"作为不可替代素材"的协同场景中，同样属于 SYN 而非 ICP
> - **I2/I4修复**：`zero_self_restriction_bonus` 从ICP中移除——"无效果不会被无效"在DB中建模为 `not_applicable` 标记（不扣分但也不额外加分），在对局相性中建模为 MAT 环境修正因子（§6.4新增 `zero_self_restriction_env_factor`）

**各分量说明**：

**dynamic_body_baseline(C)（动态身板基线·P38新增·I1修复）**：
反映"卡在场上作为一个怪兽身体"的基础存在价值。此价值随等级变化——低等级怪兽出场容易但身体价值低（由BATTLE_STAT_VALUE捕获），高等级怪兽出场成本高但身体价值也高。动态基线避免旧硬编码5对所有等级一视同仁的问题：
```
# 可根据 cards.cdb 统计同等级通常怪兽的 ATK 中位数做更精细校准
| 等级 | body_baseline | 说明 |
|------|--------------|------|
| Level 1~4 | 2.5 | 无祭品出场，身体价值完全由BATTLE_STAT_VALUE差异化（ATK 300白骨 vs ATK 2000基因狼人差异由BATTLE_STAT_VALUE捕获） |
| Level 5~6 | 1.5 | 需1祭品，身体存在本身的价值折扣（出场成本使"作为身体"的净价值下降） |
| Level 7~8 | 1.0 | 需2祭品，出场成本极高，身体价值进一步压缩 |
| Level 9+ | 0.5 | 极高等级，出场成本使其身体基线价值极低 |
```
此基线是"身体在场"的规则性价值（可攻击/守备/作为素材/被效果指定为对象等），区别于BATTLE_STAT_VALUE中量化的"身体在战斗中的数值价值"。

**BATTLE_STAT_VALUE_contribution**：
从 §3.2.1 X 中定义的 BATTLE_STAT_VALUE 原子计算纯身板价值（见上方 ICP 公式中的 `battle_stat_score`）：
```
BATTLE_STAT_VALUE_contribution = BATTLE_STAT_VALUE_base × quality_multiplier × 1.0 × 1.0 × 1.35
                                 ≈ (ATK_norm + DEF_norm + LEVEL_norm) × quality × 1.35
```

**level_tribute_penalty（已迁移至EFF·P39-5）**：
> **P39-5**：`level_tribute_penalty` 已从ICP公式中移除，统一归入EFF的 `tribute_cost_for_normal_summon`（§7）。ICP不应扣减"使用成本"——卡本身的价值与其出场代价是两个正交维度。保留此段作为历史参考：
```
# 以下公式已不再用于ICP计算，仅供参考：
if C.level >= 7: level_tribute_penalty = 2.0
elif C.level >= 5: level_tribute_penalty = 1.0
else: level_tribute_penalty = 0.0
```

---

**P40 新·完整示例（「逆转之女神」·ATK 1800 / DEF 2000 / Lv6 / 光·战士族 / 无字段）**：

```
# Step 1: BATTLE_STAT_VALUE（P40 ATK细粒度表）
ATK_norm = 0.7    (1600 ≤ ATK=1800 < 2000 · P39-3新档)
DEF_norm = 1.2    (2000 ≤ DEF=2000 < 2500)
LEVEL_norm = 0.5  (Lv6 → Lv5~6档)
BATTLE_STAT_VALUE_base = 0.7 + 1.2 + 0.5 = 2.4

# Step 2: quality_multiplier（含DEF偏离·I5修复）
atk_dev = (1800-2200)/2200 = -0.182
def_dev = (2000-1900)/1900 = +0.053
composite = 0.65×(-0.182) + 0.35×(+0.053) = -0.099
quality = 1.0 + (-0.099)×0.5 = 0.950

# Step 3: contribution
BATTLE_STAT_VALUE_contribution = 2.4 × 0.950 × 1.35 = 3.08

# Step 4: NORMAL_MONSTER_ICP（P39-5：无level_tribute_penalty）
NORMAL_MONSTER_ICP = clamp(1.5 + 3.08, 0, 10)
                   = clamp(4.58, 0, 10) = 4.58
# 对比P38公式: clamp(1.5 + 3.21 - 1.0) = 3.71
# P39-5修复消除双重扣分：ICP从3.71→4.58，+0.87的提升来自"祭品成本不再压低自身价值"
# EPS补偿：EFF中tribute_cost_for_normal_summon仍=1.0，性价比维度独立反映使用成本
```

**P39 新·完整示例（「火山鼠」·ATK 500 / DEF 500 / Lv1 / FIRE·Pyro / 火山字段）**：

```
# Step 1: BATTLE_STAT_VALUE（P38细粒度表）
ATK_norm = 0.12   (500 ≤ ATK=500 < 1000 · P38 G1新档)
DEF_norm = 0.05   (500 ≤ DEF=500 < 1000 · P38 G1新档)
LEVEL_norm = 0.5  (Lv1 · P38 G2拆分)
BATTLE_STAT_VALUE_base = 0.12 + 0.05 + 0.5 = 0.67

# Step 2: quality_multiplier（含DEF偏离·I5修复）
atk_dev = (500-300)/300 = +0.667  (Lv1期望ATK=300)
def_dev = (500-300)/300 = +0.667  (Lv1期望DEF=300)
composite = 0.65×0.667 + 0.35×0.667 = 0.667
quality = 1.0 + 0.667×0.5 = 1.333

# Step 3: contribution
BATTLE_STAT_VALUE_contribution = 0.67 × 1.333 × 1.35 = 1.205

# Step 4: NORMAL_MONSTER_ICP（P39-5：无level_tribute_penalty·Lv1本身=0）
NORMAL_MONSTER_ICP = clamp(2.5 + 1.205, 0, 10)
                   = clamp(3.71, 0, 10) = 3.71
# 对比P38公式: clamp(2.5 + 1.205 - 0.0) = 3.71（Lv1无祭品成本，P39-5对此卡无影响）
```

**与效果怪兽 ICP 的关系**：
- 对于效果怪兽：ICP 同时包含 BATTLE_STAT_VALUE（身板）和正常原子效果分
- BATTLE_STAT_VALUE 在所有怪兽（含效果怪兽）中均计算，是 ICP 的一个常驻子项
- 效果怪兽的 ICP 通常高于通常怪兽（因为有效果加分），但高 ATK 通常怪兽也可在特定场景下与部分低价值效果怪兽竞争

### 3.4.5 成本模型（Cost Models）

#### 3.4.5.1 成本二维修正模型（Cost 2D Model·P52新增·ARCH-1）

> **⚠️ 2026-08-12 归属迁移（见 decisions.md「cost 归属重迁移」）**：cost 的 base 扣减已**从 ICP 移出**，成为 EFF 分子的"cost 卡差"（有符号）；availability_factor（deckbuilding × gameplay）**移入 ACC**（§4 `detect_cost_precondition` 统一分支）。本节保留 P52 二维成本模型的历史设计说明，但 **availability_factor 不再在 ICP 中乘入**——ICP 只算动作价值，cost 的卡差由 EFF 计，供不供得起由 ACC 计。

> **设计目的（历史）**：旧版成本模型仅使用一维标量`cost_atom.value = base_penalty × quantity`，不考虑成本的两个关键维度——(1) **可实现性**(availability_factor)：该成本载体在场上的可得概率；(2) **协同潜力**(synergy_rebate)：该成本动作可触发D中其他卡的正面效果（通过cost TI桥接§5.2）。二维模型将成本从纯"减法"扩展为"条件性减法+潜在协同回补"。

**cost_effective公式（历史 ICP 版，已迁出）**：

```python
def calculate_cost_effective(cost_atom, C, D):
    """
    二维成本计算——替代旧版 cost_atom.value = base_penalty × quantity。
    cost_effective = base_penalty × (1 + condition_rarity_penalty) × (1 - synergy_rebate) × availability_factor
    
    四个因子：
    1. base_penalty：§3.2.2成本表中的基准扣分（如COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY=-2.0）
    2. condition_rarity_penalty：成本目标的scope约束产生的可选池缩小惩罚
    3. synergy_rebate：成本→TI协同的"回血"比例（∈[0, 0.40]）
    4. availability_factor：成本载体可得性 = deckbuilding_availability × gameplay_availability
       （P56-FIX-1 分层——2026-08-12 起该因子不再在 ICP 乘入，归 ACC §4）
    """
    base = abs(cost_atom.base_value)  # 取绝对值
    
    # === 因子1：condition_rarity_penalty ===
    # 从scope_constraints计算可选池缩小比例
    rarity_penalty = 0.0
    if cost_atom.scope_constraints and len(cost_atom.scope_constraints) > 0:
        # 每个scope条件独立缩小可选池
        # 计算乘积：(1/P(条件1满足)-1) + (1/P(条件2满足)-1) + ...
        total_narrowing = 1.0
        for scope in cost_atom.scope_constraints:
            scope_prob = estimate_scope_field_probability(scope)  # 该条件在随机场面上满足的概率
            total_narrowing *= (1.0 / max(0.05, scope_prob))
        rarity_penalty = total_narrowing - 1.0
        # 例：表侧(1/0.6≈1.67) × 永续魔陷(1/0.4≈2.5) × 自己场上(1/0.9≈1.11)=4.63→rarity_penalty=3.63
        # 由于"自己场上"和"表侧"高度相关→实际取1.67×1.5≈2.5→rarity_penalty=1.5→effective×2.5
    
    # === 因子2：synergy_rebate ===
    # 从cost TI桥接（§5.2）计算该成本触发D中其他卡的协同价值
    synergy_rebate = 0.0
    if D is not None:
        cost_ti_score = calculate_cost_ti_score_for_single_cost(cost_atom, C, D)
        # 将cost TI价值转换为回补比例（上限0.40）
        synergy_rebate = min(0.40, cost_ti_score / max(1.0, base))
        # 板块轰击者：若D中有2张真龙遗言卡（总触发价值约1.5），
        # synergy_rebate = min(0.40, 1.5/2.0) = 0.40（上限）
    
    # === 最终有效成本 ===
    cost_effective = base * (1.0 + rarity_penalty) * (1.0 - synergy_rebate)
    
    # 板块轰击者：base=2.0, rarity_penalty≈1.5, synergy_rebate≈0.40
    # cost_effective = 2.0 × 2.5 × 0.60 = 3.0（比简单的-2.0重50%）
    # 但若无协同（synergy_rebate=0）→ cost_effective=2.0×2.5=5.0（重150%——没有协同回补的scope窄成本极重）
    
    return -cost_effective  # 返回负值（扣分）
```

**与旧版一维成本的对比**：

| 维度 | 旧版一维模型 | 新版二维模型（P52） |
|------|-----------|-----------------|
| cost价值 | `base_penalty × quantity` | `base × (1+rarity_penalty) × (1-synergy_rebate)` |
| scope约束影响 | 仅通过field_filter_multiplier简单修正（×1.08~×1.16） | 通过scope概率乘积精确建模condition_rarity_penalty |
| cost→TI协同 | 通过cost_synergy_bonus在SYN中独立加分（双重计数风险） | synergy_rebate直接在cost中回补，SYN中不再重复计数 |
| 旧卡text兼容 | cost未被提取→整个cost维度缺失 | LegacyFallbackParser确保cost被提取→进入二维模型 |
| availability_factor | 无 | cost_effective 直接乘 availability_factor（P56-FIX-1 分层：= deckbuilding_availability × gameplay_availability，场上/解放类 db=0.67）；另在 EFF 的 conditional_cost_penalty 按 (1 − availability_factor) 计入分母（P52-FIX-5），两条路径独立存活 |

**CostAtom数据结构扩展（P52-FIX-10联动）**：
```python
CostAtom {
    type: CostType              # 成本类型枚举（已有）
    value: float                # 原始扣分值（已有，保持向后兼容）
    quantity: int               # 数量（已有）
    # === P52新增字段 ===
    scope_constraints: List[ScopeCondition] | None  # P52-FIX-3/10：成本目标scope
    availability_factor: float | None               # 成本可得性因子（∈[0,1]，从scope_constraints计算）
    # === P56新增字段（FIX-1） ===
    deckbuilding_availability: float                 # P56-FIX-1：DECKBUILDING阶段的可得性（∈{0.0, 0.33, 0.67, 1.0}，取决于D中是否投入指名卡及数量）
    gameplay_availability: float                     # P56-FIX-1：GAMEPLAY阶段的可得性（∈[0,1]，位置/状态条件）
    # availability_factor = deckbuilding_availability × gameplay_availability（两者乘法关系）
    # deckbuilding_availability的取值：(a) 0.0=D中无cost所需的指名卡→cost永远不可用→两个效果完全不可发动（如马格努姆D中无"融合"）；(b) 0.33=D中1张→低密度高波动；(c) 0.67=D中2张→中等密度；(d) 1.0=D中3张→满投入保证可用。若cost scope不是EXACT_NAME类型（泛指型cost如"丢弃1张手卡"）→deckbuilding_availability=1.0（不依赖指名卡）
    # 分层解决I3（成本可用性的deckbuilding vs gameplay维度混淆）——在deckbuilding数据不可得时使用保守默认值0.67（假设"通常会投入指名卡"），在deckbuilding数据可得时使用精确值
    synergy_rebate: float                           # 成本→TI协同回补比例（∈[0,0.40]，从cost TI桥接计算）
    triggers_ti_events: List[CostEvent] | None      # P52-ARCH-2：成本事件列表
    cost_effective: float | None                    # 二维修正后的有效成本值（缓存）
}

default_availability_factors = {
    # 无条件成本→总是可支付
    COST_DISCARD: 1.0,           # 手上有卡就可行
    COST_LP: 1.0,                # LP总是可支付（除非LP<成本）
    COST_DETACH_XYZ_MATERIAL: 0.90,  # 超量素材通常在出场时即存在
    # 有条件成本→取决于场上/手卡状态
    COST_TRIBUTE: 'from_scope',  # 取决于scope（场上需有符合条件的怪兽）
    COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY: 'from_scope',  # P52-FIX-1
    COST_DESTROY_OWN: 'from_scope',
    COST_BANISH_SELF_FROM_FIELD: 1.0,  # 自身总是在场上（出场后）
    COST_SEND_SELF_TO_GY: 1.0,        # 自身总是在场上
}
```

#### 3.4.5.2 阈值收敛成本模型（Threshold-Convergent Cost Model·P53新增·ARCH-6）

> **设计目的**：万物创世龙暴露了成本体系的根本结构性缺口——现有所有COST类型使用`base_value × quantity`的一维乘法模型，quantity要么从文本提取固定数字（如"把1只怪兽解放"），要么通过简单公式推算（如COST_TRIBUTE_VARIABLE的等级合计）。但"解放怪兽直到ATK+DEF合计≥10000为止"这类阈值型成本不能用"多少只"建模——解放数量是解放对象属性值的函数，而非固定值。此模型将成本体系从"离散算术"扩展为"阈值收敛"。

**threshold_converge_info 结构**：

```
ThresholdConvergeInfo {
    threshold_type: Enum       # ATK_DEF_SUM / ATK_SUM / DEF_SUM / LEVEL_SUM / COUNT_MULTIPLY
    threshold_value: int       # 目标阈值（如10000）
    stat_function: str         # 从消耗对象提取统计值的函数表达式（如"atk + def"）
    stat_pool_source: Enum     # 消耗对象的来源（FIELD / HAND / GY / DECK / HAND_FIELD）
    stat_pool_scope: str       # 消耗对象的可选范围约束（如"自己场上的怪兽"→OWN_FIELD_MONSTER）
}
```

**threshold_type 枚举**：

| 枚举值 | 说明 | 典型卡片 | 提取正则 |
|--------|------|---------|---------|
| ATK_DEF_SUM | ATK+DEF合计≥X | 万物创世龙(10000) | `攻击力合计和守备力合计.*?直到(\d+)以上` |
| ATK_SUM | ATK合计≥X | "攻击力合计直到X以上"类卡 | `攻击力合计.*?直到(\d+)以上` |
| DEF_SUM | DEF合计≥X | "守备力合计直到X以上"类卡 | `守备力合计.*?直到(\d+)以上` |
| LEVEL_SUM | 等级合计≥X | 仪式魔法"直到合计等级X以上" | `直到合计(?:等级|星级)(\d+)以上` |
| COUNT_MULTIPLY | 数量×系数≥X | "墓地的爬虫类族怪兽数量×500" | `(\S+?)数量×?(\d+)` |

**N_expected 估算函数**：

```
# === P53-ARCH-6：阈值收敛的N_expected估算 ===
def estimate_tributes_for_threshold(threshold_info, D):
    """
    估算达到阈值需要消耗多少只怪兽。
    
    核心思想：扫描D中可作为消耗对象的怪兽，计算其stat_function的分布，
    然后按从大到小贪心凑阈值。
    """
    threshold = threshold_info.threshold_value
    stat_func = threshold_info.stat_function  # 如 "atk + def"
    
    # 从D中收集可消耗对象的stat值
    candidates = []
    for card in D:
        if matches_pool_scope(card, threshold_info.stat_pool_scope):
            stat_val = evaluate_stat_function(card, stat_func)
            if stat_val is not None:
                candidates.append(stat_val)
    
    # 若无D信息→使用默认统计值
    if not candidates:
        if stat_func == "atk + def":
            avg_stat = 3000  # 默认下级怪兽ATK+DEF≈3000
        elif stat_func == "atk":
            avg_stat = 1500
        elif stat_func == "def":
            avg_stat = 1200
        elif stat_func == "level":
            avg_stat = 4
        else:
            avg_stat = threshold / 4  # 保守：假设4只能凑满
        return ceil(threshold / max(1, avg_stat))
    
    # 贪心：从大到小凑阈值
    candidates.sort(reverse=True)
    accumulated = 0
    count = 0
    for val in candidates:
        accumulated += val
        count += 1
        if accumulated >= threshold:
            break
    
    # 若所有候选都不够
    if accumulated < threshold:
        count = ceil(threshold / (accumulated / max(1, count)))
    
    return max(1, count)

# 万物创世龙示例：threshold=10000, stat_func="atk+def"
# D中怪兽ATK+DEF：假设[3500, 2800, 2400, 1800, 1600, 1400, ...]
# 贪心：3500+2800+2400+1800=10500≥10000→N_expected=4
# 若无D→默认avg_stat=3000→N_expected=ceil(10000/3000)=4
```

**converge_factor（收敛难度修正）**：

```
# 阈值越高，不仅需要更多怪兽，且每只怪兽的边际贡献越难以"刚好达标"
converge_factor = 1.0 + 0.1 × floor(threshold / 2500)
# threshold=5000 → converge_factor=1.2
# threshold=10000 → converge_factor=1.4
# threshold=15000 → converge_factor=1.6
```

**cost_effective 公式**：

```
# COST_TRIBUTE_THRESHOLD的effective cost计算
N = estimate_tributes_for_threshold(threshold_info, D)
base_cost = -2.0 × N × converge_factor

# availability_factor：消耗对象在场上且满足scope约束的概率
# 对"自己场上怪兽"：availability = 场上怪兽存在概率≈0.85（通常自己回合总有怪兽）
# 对"ATK+DEF合计≥10000"：需场上怪兽满足高数值条件→额外折扣
availability_factor = 0.85 × (min(1.0, N / max(1, D中平均场上怪兽数)))

# ⚠️ 2026-08-12 起为历史公式：availability_factor 不再在 ICP 乘入（已归 ACC §4），
# cost_effective 的该值成为 EFF 分子 cost 卡差（去 availability 因子，见 decisions.md）。
cost_effective = base_cost × (1 + condition_rarity_penalty) × (1 - synergy_rebate) × availability_factor
# condition_rarity_penalty 反映"需要特定数值条件"的额外难度
# 默认 condition_rarity_penalty = 0.15 + 0.05 × floor(N/2)
# N=4 → penalty=0.25
# availability_factor 直接乘入（Phase B 定案：代码 _calculate_cost_penalty L82）；
# 提取时原始估计为 0.85×min(1.0, N/5)，随后被 P56-FIX-1 分层重写为
# deckbuilding_availability × gameplay_availability（阈值解放类 db=0.67）
```

**万物创世龙成本计算**：
```
threshold=10000, N_expected=4, converge_factor=1.4
base_cost = -2.0 × 4 × 1.4 = -11.2
availability_factor = 0.85 × (4/5) = 0.68  # D中平均场上怪兽假设5只
condition_rarity_penalty = 0.15 + 0.05×2 = 0.25
cost_effective = -11.2 × 1.25 × 1.0 × 0.68 = -9.52（availability_factor 直接乘入，P56-FIX-1 分层后取值 0.68）
此值 -9.52 反映了"需要凑齐10000 ATK+DEF总和的场上怪兽"的巨大门槛——
远重于通常的COST_TRIBUTE(-2.0×1=-2.0)甚至COST_TRIBUTE_VARIABLE(-4.0)
```

**与COST_TRIBUTE_VARIABLE的区别**：

| 维度 | COST_TRIBUTE_VARIABLE（P45） | COST_TRIBUTE_THRESHOLD（P53） |
|------|---------------------------|----------------------------|
| 解放数量 | 由目标等级决定（确定性公式） | 由解放对象属性值累计决定（统计估算） |
| N_expected | ceil(target_level / expected_level) | ceil(threshold / avg_stat) |
| 不确定性 | 低（等级公式固定） | 高（取决于场上怪兽分布） |
| 典型场景 | 仪式召唤素材凑星 | "直到满足条件X为止"型出场条件 |
| 典型卡片 | 仪式怪兽、巳剑之勾玉 | 万物创世龙、究极封印神 艾克佐迪奥斯 |

**在INHERENT_SUMMON中的应用**（2026-08-13 迁移：原写 SUMMON_RULE，但含资源成本/cost 的召唤句属 Type 2 INHERENT_SUMMON，Type 1 SUMMON_RULE 纯限制声明无 cost）：

当INHERENT_SUMMON的cost部分匹配COST_TRIBUTE_THRESHOLD模式时：
1. cost被提取为CostAtom(type=COST_TRIBUTE_THRESHOLD, threshold_converge_info=...)
2. ICP中：cost_effective参与cost_atom扣分（负贡献）
3. EFF中：cost_actual参与raw_cost总和（分母增大，EFF降低）
4. ISD中：N_expected和availability_factor用于计算summon_rule_cost_feasibility（见§4.1.1 P53-ARCH-9）

### 3.4.6 "成本即价值"型卡片正交建模（Cost-as-Effect Paradigm·P52新增·ARCH-4）

> **设计目的**：板块轰击者代表了框架设计哲学中的根本冲突——原子化分解的"加法假设"（价值=Σeffect产出 - Σcost扣分）在遇到"cost=主要战略产出渠道"的卡片时失效。此类卡的effect产出几乎无价值（LP_DAMAGE 500≈0.18），真正价值通过cost动作触发D中其他卡的连锁反应实现。需要引入正交标记而非重写整个原子分解体系。

**判定条件（三项全部满足→标记cost_as_effect_type）**：

1. **effect产出过低**：C的所有effect原子的ICP贡献总和 < 0.5（effect不是主要价值来源）
2. **cost动作存在**：C至少有一个cost原子（cost_text非空，已通过主解析器或LegacyFallbackParser提取）
3. **cost→TI链条存在**：C的cost动作通过cost TI桥接（§5.2）至少能触发D中≥1个卡的正面效果（即cost产生真实协同产出）

**标记后的行为变更**：

```python
def apply_cost_as_effect_modifications(C, D):
    """
    当C被标记为cost_as_effect_type时，对评分管线的多处修改。
    """
    if not C.cost_as_effect_flag:
        return
    
    # === 变更1：cost synergy_rebate提升至0.8~1.0 ===
    # 理由：cost=主要价值产出→"成本"的经济意义反转，
    # cost实际是"投资"而非"损失"
    for each cost_atom in C.effects[*].costs:
        if cost_atom.synergy_rebate:
            cost_atom.synergy_rebate = max(0.80, cost_atom.synergy_rebate)
    
    # === 变更2：TI匹配时cost权重 ≥ effect权重 ===
    # TI_score = effect_TI × 0.3 + cost_TI × 0.7（反转权重）
    # 普通卡：TI_score = effect_TI × 0.7 + cost_TI × 0.3
    C.cost_ti_weight = 0.70  # 默认0.30
    C.effect_ti_weight = 0.30  # 默认0.70
    
    # === 变更3：角色分类优先→R21 SacrificeOutlet ===
    # 自动跳过R1~R20角色匹配，直接分配到R21
    C.primary_role = R21_SacrificeOutlet
    
    # === 变更4：EFF中的conditional_cost_penalty降低 ===
    # 理由：cost即是目的→条件性惩罚中的"无法支付=价值损失"逻辑
    # 变为"支付成本=兑现价值"→条件可实现性已反映在cost_TI中
    C.eff_conditional_cost_discount = 0.50  # EFF中条件惩罚减半
```

**检测示例（板块轰击者）**：
```
# Step 1：effect产出过低？
# LP_DAMAGE(500) base=0.18 × TWICE_PER_TURN(1.7) ≈ 0.306 < 0.5 ✓

# Step 2：cost动作存在？
# COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY提取成功（经过LegacyFallbackParser）✓

# Step 3：cost→TI链条存在？
# 假设D中有真龙拳士(ON_SENT_TO_GY→检索)和真龙导士(ON_SENT_TO_GY→破坏)
# cost_TI_score = 1.5+1.8 × 0.30 = 0.99 > 0 → ✓

# → cost_as_effect_flag = True
# 角色→R21 SacrificeOutlet
# cost synergy_rebate → max(0.80, 0.40) = 0.80
# ICP中的cost_effective = 2.0 × 2.5 × (1-0.80) = 1.0（cost大幅减轻）
# TI_score = effect_TI(0) × 0.3 + cost_TI(0.99) × 0.7 = 0.693
```

**影响范围**：~100+张"价值主要通过cost动作触发体系内连锁而非effect产出"的卡片（真龙拳士类的cost→遗言引擎、部分"把自己场上的X送去墓地→触发D中其他卡"模式的卡）。

### 3.4.7 统一共链接概率模型（Unified CoLinkModel·P55新增·ARCH-3）

> **设计目的**："连接状态"（LINK_STATE）作为链接怪兽独有的运行时动态属性，横跨ICP、VUL、SYN、OBB四个维度。此前各维度独立估算P(linked)，导致概念混淆和概率不一致（ICP可能算0.6，VUL可能算0.8）。CoLinkModel为所有维度提供统一的P(linked | C在场)估算，确保框架内概率一致性。

**CoLinkModel 核心公式**：

```python
def estimate_P_linked(C, D):
    """
    估算链接怪兽C处于"连接状态"（LINK_STATE=LINKED）的概率。
    底层假设：多箭头、高链接怪兽密度、对角箭头布局都增加P(linked)。
    """
    if C.monster_type != LINK or C.link_arrow_count is None:
        return 0.0  # 非链接怪兽，无连接状态概念
    
    # === 因素1：链接箭头数量贡献 ===
    # 箭头越多→越容易指向或被指向→P(linked)越高
    arrow_factor = min(1.0, C.link_arrow_count * 0.25)
    # LINK-1: 0.25, LINK-2: 0.50, LINK-3: 0.75, LINK-4: 1.00
    
    # === 因素2：D中链接怪兽密度 ===
    # D中链接怪兽越多→C在场时越可能有其他链接怪兽与之共链接
    link_monsters_in_D = count_link_monsters_in_D(D)
    link_density = link_monsters_in_D / max(len(D), 1)
    # 密度翻倍："只要至少1只共链接怪兽"的宽松条件
    density_factor = min(1.0, link_density * 2.0)
    
    # === 因素3：对角箭头溢价 ===
    # 对角箭头（↙↗↖↘）比正交箭头（←→↑↓）更易形成共链接
    diagonal_arrows = {'↙', '↗', '↖', '↘'}
    has_diagonal = any(a in C.link_arrows for a in diagonal_arrows)
    diagonal_bonus = 0.10 if has_diagonal else 0.0
    
    # === 因素4：对方回合链接召唤能力 ===
    # 若D中含"I:P伪装舞会莱娜"等可在对方回合链接召唤的卡→
    # C在对方回合保持连接状态的概率增加
    has_opponent_turn_link = any(
        card.has_quick_link_summon_ability for card in D
    )
    quick_link_bonus = 0.10 if has_opponent_turn_link else 0.0
    
    # === 因素5：EX区域占用率期望 ===
    # 若D倾向于占据两个EX区域→连接状态更稳定
    ex_zone_occupancy = estimate_ex_zone_occupancy(D)
    ex_factor = ex_zone_occupancy * 0.15
    
    # === 综合计算 ===
    P_linked = 0.15 + arrow_factor * 0.30 + density_factor * 0.30 + diagonal_bonus + quick_link_bonus + ex_factor
    P_linked = min(0.95, max(0.05, P_linked))  # 夹紧到[0.05, 0.95]
    
    return P_linked

def estimate_P_mutual_linked(C, D):
    """
    估算链接怪兽C处于"互相连接状态"（LINK_STATE=MUTUAL_LINKED）的概率。
    互相连接需双向箭头指向→比普通连接状态更严格。
    """
    P_linked = estimate_P_linked(C, D)
    # 互相连接是连接状态的子集：需双向箭头满足
    # 对于有对角箭头的怪兽（↙↗等），形成互相连接的概率更高
    has_diagonal = any(a in {'↙', '↗', '↖', '↘'} for a in (C.link_arrows or set()))
    mutual_factor = 0.70 if has_diagonal else 0.50
    P_mutual_linked = P_linked * mutual_factor
    return min(0.90, P_mutual_linked)

def estimate_P_extra_linked(C, D):
    """
    估算额外连接状态概率（极罕见）。
    """
    # 额外连接需3只以上链接怪兽的特殊排列，默认极低
    link_count = count_link_monsters_in_D(D)
    if link_count >= 5:
        return 0.08  # 有足够链接怪兽才可能
    return 0.02
```

**各维度统一取值**：

| 维度 | 使用方式 | CoLinkModel取值 |
|------|---------|---------------|
| ICP（保护条件） | condition_satisfaction_probability = P(linked) | 保护效果价值 × P(linked) |
| ICP（效果增强） | P_amplification_condition_met = P(opponent_has_linked) | 对方有链接怪兽≈0.65（现代游戏王环境） |
| VUL（脆弱性） | P(not_linked) = 1 - P(linked) | 无保护时C的脆弱暴露概率 |
| VUL（共链接破坏） | co_link_disruption_threat × P(linked) | P(linked)高→共链接破坏的威胁也高（见P55-FIX-1） |
| OBB（对方压制） | P(opponent_has_linked_monster) | 效果②压制触发概率≈0.65~0.80 |
| SYN（共链接协同） | P(mutual_linked) | 互相链接提供的额外箭头→link_zone_enabling |

**管弦乐琴示例**：
```python
# Orcustrion: LINK-4, arrows={↙, ↓, ↑, ↗}
# D中链接怪兽密度：自奏圣乐卡组~6/20=0.30
arrow_factor = min(1.0, 4*0.25) = 1.0
density_factor = min(1.0, 0.30*2.0) = 0.60
has_diagonal = True (↙, ↗) → bonus = 0.10
has_opponent_turn_link = False (自奏圣乐无对方回合链接)
ex_factor = 0.5 * 0.15 = 0.075

P_linked = 0.15 + 1.0*0.30 + 0.60*0.30 + 0.10 + 0 + 0.075
         = 0.15 + 0.30 + 0.18 + 0.10 + 0.075 = 0.805
P_mutual_linked = 0.805 * 0.70 = 0.564

# 效果①保护：condition_satisfaction_probability = 0.805
# 保护价值 = BATTLE_DESTROY_IMMUNE(3.0独立模式) + EFFECT_DESTROY_IMMUNE(1.0)
#           = 4.0 * 0.805 = 3.22（实际生效的保护价值）
# 效果②压制：P(opponent_has_linked) = 0.65（对手有链接怪兽≈环境常数）
# VUL: P(not_linked) = 1 - 0.805 = 0.195（约20%时间C无保护）
```

**与 §3.1 LINK_STATE scope（P55-ARCH-1）的联动**：
- LINK_STATE scope条件在AND组内使用quality_multiplier（缩小目标候选池）
- CoLinkModel输出的P(linked)用于condition_satisfaction_probability（决定保护/增强是否生效）
- 两者是正交维度——scope quality控制"目标池大小"，P(linked)控制"效果生效概率"
- 对于路径B（自身条件·P55-FIX-4），仅使用P(linked)而不使用quality_multiplier

### 3.4.8 指名卡依赖度评估模型（Named-Card Dependency Model·P56新增·ARCH-3）

> **设计目的**：效果文本中用「卡名」精确指代了一张或多张其他卡片（如马格努姆依赖"融合"魔法卡）时，卡片的ICP不是单一固定值，而是对D中指名卡存在性的条件概率分布——有指名卡时的满分价值 vs 无指名卡时几乎归零的白板价值可能差5倍以上。此模型统一评估"指名卡依赖型引擎"（Named-Card-Dependent Engine）的依赖度，输出独立价值和条件价值两种指标。

**评估函数**：

```python
@dataclass
class NamedCardDependencyProfile:
    """指名卡依赖档案"""
    dependent_card: str                # 当前被评估的卡C
    named_card: str                    # 被依赖的指名卡名（如"融合"）
    dependency_severity: float         # 依赖严重度 ∈ [0,1]（1=完全依赖，0=无依赖）
    # dependency_severity = Σ(依赖此卡名的效果原子价值) / 总ICP
    p_in_D: float                      # P(提名卡在D中) = min(1.0, count_in_D / 3)
    p_in_location_given_in_D: float    # P(提名卡在所需位置 | 在D中)
    # 位置条件概率：墓地≈0.55，场上≈0.70，手卡≈0.45，除外区≈0.15
    standalone_ICP: float              # 独立价值（p=0时的极低保底值→仅BATTLE_STAT_VALUE+ISD贡献）
    conditional_ICP: float             # 条件价值（给定D中指名卡密度时的期望价值）

def named_card_dependency_score(C, D):
    """
    评估C对每张指名卡的依赖程度。
    扫描C的全部效果文本，提取所有EXACT_NAME scope（含cost scope和effect scope）。
    对每个指名卡名，计算依赖度和条件价值。
    """
    profiles = []
    base_ICP = compute_base_ICP(C)  # C在不考虑任何指名卡依赖时的完整ICP
    
    # 1. 扫描所有指名卡引用
    all_named_refs = set()
    for effect in C.effects:
        mentions = meta_value(effect.atoms, 'MENTIONS_CARD_NAME', {})
        for name in mentions.get('cost_exact', []):
            all_named_refs.add(name)
        for atom in effect.atoms:
            for scope_group in atom.scopes_groups:
                for scope in scope_group.scopes:
                    if scope.type == 'EXACT_NAME':
                        all_named_refs.add(scope.value)
    
    # 2. 对每个指名卡评估
    for card_name in all_named_refs:
        if card_name == C.name:
            continue  # 跳过自身引用
        
        # 计算依赖严重度（effect+cost 提及并集；MENTIONS_CARD_NAME 原子 payload）
        dependent_value = sum(effect_icp for effect in C.effects
                             if card_name in (meta_value(effect.atoms, 'MENTIONS_CARD_NAME', {})
                                              .get('cond_or_effect', [])
                                              + meta_value(effect.atoms, 'MENTIONS_CARD_NAME', {})
                                              .get('cost_exact', [])))
        severity = dependent_value / max(base_ICP, 0.1)
        
        # D中的可得性
        count_in_D = sum(1 for c in D if c.name == card_name)
        p_in_D = min(1.0, count_in_D / 3)
        
        # 所需位置的概率（从cost/effect的source_location推断）
        required_loc = infer_required_location(C, card_name)
        p_location = DEFAULT_LOCATION_PROBS.get(required_loc, 0.5)
        
        # 计算条件价值
        # conditional_ICP = standalone_ICP + dependent_value × P(in_location)
        # 其中 P(in_location) = p_in_D × p_in_location_given_in_D
        standalone = base_ICP - dependent_value  # 移除依赖部分后的价值
        p_available = p_in_D * p_location
        conditional = standalone + dependent_value * p_available
        
        profiles.append(NamedCardDependencyProfile(
            dependent_card=C.name,
            named_card=card_name,
            dependency_severity=severity,
            p_in_D=p_in_D,
            p_in_location_given_in_D=p_location,
            standalone_ICP=standalone,
            conditional_ICP=conditional
        ))
    
    return profiles

# 位置条件概率默认值
DEFAULT_LOCATION_PROBS = {
    'GY': 0.55,       # 通常魔法/速攻魔法使用后自然进墓地
    'FIELD': 0.70,    # 场上怪兽极易存在
    'HAND': 0.45,     # 手卡资源是不确定的
    'BANISH': 0.15,   # 除外区通常为空
    'DECK': 0.90,     # 卡组中最容易存在（检索即可）
}
```

**马格努姆示例**：
- 依赖卡名："融合"（P(融合)魔法卡）
- dependency_severity：0.72（两个效果均依赖"融合"→约72%的ICP来自"融合"依赖部分）
- p_in_D（D含3张"融合"）：1.0
- p_location（GY）：0.55
- p_available：1.0×0.55=0.55
- standalone_ICP：约2.8（仅BATTLE_STAT_VALUE+融合素材ISD贡献）
- conditional_ICP：2.8+5.0×0.55=5.55（D含3张"融合"时的条件价值）
- 若D含0张"融合"→p_available=0→conditional_ICP回到standalone_ICP=2.8

此模型使框架能输出两种评分：独立价值（standalone→不加任何外部假设时该卡的最小价值）和条件价值（conditional→给定D中指名卡密度时的最优估计）。让玩家根据自身卡组做出选择。与P56-FIX-1的deckbuilding_availability/gameplay_availability分层协同——**2026-08-12 起该 availability 归 ACC §4**（`detect_cost_precondition` 统一分支），不再在 ICP cost 内乘入。

### 3.5 频率限制对 ICP 的处理

- **HARD_OPT_CARDNAME**：多效果卡 → 全部效果价值求和（因为各效果各1次，不冲突）
- **HARD_OPT_CARDNAME_VARIANT_LAUNCH**：同 HARD_OPT_CARDNAME，frequency_multiplier = 1.0。此变体是卡名级发动次数限制（"「XX」在1回合只能发动1张"），语义与 HARD_OPT_CARDNAME 完全相同（均限制整张卡1回合1次），仅表达方式不同（"发动" vs "使用"）
- **HARD_OPT_PER_EFFECT**：同上，全部求和不打折扣
- **HARD_OPT_PER_EFFECT_SELECTIVE**（P27新增·ISSUE-3修复）：仅对声明中提及的效果编号应用 HARD OPT（frequency_multiplier=1.0），其余编号效果按 NO_RESTRICTION 处理（frequency_multiplier=2.0）。若声明提及多个编号（如"这个卡名的①②的效果1回合只能使用1次"→效果①②均×1.0），其余编号效果×2.0。此修复防止"被动增益+主动效果"混合卡（如本卡）中被动增益被错误赋予 HARD OPT 折扣
- **CHOOSE_ONE_PER_TURN**：**2026-08-12 起按统一互斥组公式聚合：组内 `sum×1/√n`（n=选项数，n=1 不打折），不再取 max 或按 P(option_usable) 修正**（见 §3.3 统一互斥组公式；SHARED_OPT 同一公式）。历史实现（P27·ISSUE-4修复）为从多个选项中取价值最高的，并按 `option_value × P(option_usable)` 修正，保留供参考：
  - 选项1（TRIGGERING_EFFECT）：P(usable) ≈ 1.0（只要触发条件满足，总有触发源效果可响应）
  - 选项2（PREVIOUS_CHAIN_LINK）：P(usable) ≈ 0.70（需要链长度≥2，且链上前一个效果未被无效/离场）
  - 示例（本卡效果②）：选项1 value = 3.5 × 1.0 = 3.5；选项2 value = 3.5 × 0.70 = 2.45 → 取 max = 3.5（选项1）。若选项2有更优的匹配场景（如对手核心卡在 chain link 1，选项2无法触及→P(usable)=0），则差异更大
  - 此修复防止两个表面等值但实际可用性迥异的选项被同等对待
- **OR_OUTPUT_ONE_PER_TURN**（新增）：同一 Effect 内有"A或B" / "A，或B"等OR产出表述时
  - 在 Effect 内部对该 Effect 的 atoms 列表进行检查：
    1. 检测 effect_text 中是否包含"加入手卡或特殊召唤" / "A或B"模式（不含"从以下效果选择"这种经典CHOOSE_ONE模式）
    2. 若匹配，将该 Effect 内的 atoms 按产出类型分组（SEARCH / SS / RECOVER 等），每组取 max value
    3. 最终效果价值 = Σ(各组max值)（对不同类别OR取sum，同类别OR取max）
  - 示例："从卡组选1只「教导」怪兽或「阿不思的落胤」加入手卡或特殊召唤"
    - 范围OR：[ScopeGroup([「教导」]), ScopeGroup([「阿不思的落胤」])] → 取 max quality
    - 产出OR：SEARCH value + SS value → 取 max(SEARCH, SS)
  - 提取正则：匹配 `A或B` 在效果文本的产出部分（条件子句之后），且不属于经典CHOOSE_ONE模式
- **SOFT_OPT**：效果价值 × min(投入张数在卡组中, 1.5)（考虑到可能复数使用）
- **NO_RESTRICTION**：效果价值 × 2.0（无限制，可反复使用），但需检查是否有自肃或 combo 中能反复使用
  - **P26新增·I2修复**：对 is_flip=True 且 frequency_restriction==NO_RESTRICTION 的怪兽效果，frequency_multiplier 自动降级为 ×1.5（SOFT_OPT等效）。理由：FLIP怪兽一旦表侧表示在场，无法再次反转（除非通过卡的效果再次变为里侧再翻开）——这是物理限制而非文本限制。"完全无限制反复触发反转效果"在物理上不可行，×2.0 高估了约33%的实际复用性。此修正仅适用于 is_flip=True 的怪兽；若 OCG 裁定确认该 FLIP 怪兽可通过自身效果再次盖放（极罕见），可手动覆盖为 ×2.0
- **ONE_TIME_USE**：效果价值 × 1.0（天然一次性，魔法/陷阱卡发动后送墓不可复用）
  - 自动判定：若 card_type == SPELL 且 spell_type ∈ {NORMAL, QUICKPLAY, RITUAL} → 所有效果自动标记 ONE_TIME_USE
  - 自动判定：若 card_type == TRAP 且 trap_type == NORMAL → 所有效果自动标记 ONE_TIME_USE
  - 自动判定：若 card_type == TRAP 且 trap_type == COUNTER → 所有效果自动标记 ONE_TIME_USE（补设计2026-08-15：反击陷阱与通常陷阱一样发动后送墓，原误以为留在场上）
  - 即使效果文本中无频率限制文本（匹配为 NO_RESTRICTION），也按 ONE_TIME_USE ×1.0 处理
- **PASSIVE 永续效果（P30新增·GAP-1）**：若 trigger_condition == PASSIVE 且 triggered_passive == False 且 效果不包含 LOCK 原子 且 效果不包含 FLOATING 原子 且 效果不包含 DESTROY_SUBSTITUTE 原子 → frequency_multiplier 强制 ×1.0（永续效果是"持续适用"而非"每次发动"，×2.0 或 ×1.5 均无语义对应）。**触发条件判别**：PASSIVE 类型的增益（ATK_GAIN_WHILE_ON_FIELD、DEF_GAIN 等）、保护（PROTECTION）、代破（DESTROY_SUBSTITUTE）、永续减益等天然无"使用次数"概念，其价值体现为"持续在场时的收益"而非"每回合可执行N次操作的产出"。例外：(1) triggered_passive == True（如 FLIP→PASSIVE 复合模式）→ 按触发源的频率规则处理（不应用此拦截），因为复合模式中"触发"环节具有一次性/频率约束；(2) LOCK 原子 → 通过 lock_score 独立路径计分（§3.2.1 G1-G2），不经过主求和路径，故不适用此拦截；(3) FLOATING 原子 → 通过 floating_score 独立路径计分（§3.2.1 I），不适用此拦截；(4) DESTROY_SUBSTITUTE 原子 → 通过 destroy_substitute_score 独立路径计分（§3.2.1 S），使用 RESOURCE_BOUNDED 频率模型，不适用此拦截。此规则修复了 PASSIVE ATK_GAIN_WHILE_ON_FIELD（如本卡效果①）被错误赋予 NO_RESTRICTION ×2.0 的高估问题。**与 RESOURCE_BOUNDED 的关系**：PASSIVE 效果不是 RESOURCE_BOUNDED（后者有"每次消耗"语义），PASSIVE 的 frequency 是完全独立的概念——"持续适用"→ ×1.0
- **timing_word IGNITION 语义显式澄清（P30新增·ISSUE-4）**：IGNITION（起动效果）无触发时机词（文本不含"时"/"场合"）。timing_word_multiplier 强制 ×1.0——起动效果无"miss timing"风险，也无 IF/WHEN 的语义二元性。此规则在 §3.3 timing_word 体系中已隐含正确（未匹配到 IF/WHEN → 默认 ×1.0），此处做显式声明以消除歧义
  - 永续魔法/永续陷阱/场地魔法/装备魔法不在此列（可留在场上或持续影响）；反击陷阱除外（补设计2026-08-15：发动后送墓，归 ONE_TIME_USE）
- **HARD_OPT_DUEL**：效果价值 × 1.0（只有1次，但价值不变）
- **RESOURCE_BOUNDED**（新增）：效果价值 × (1.0 + 0.3 × (max_uses - 1))，上限 ×2.0。代破 max_uses=2→×1.3，3→×1.6，4+→×2.0

---


## 补充 11：共享资源池竞争检测完整实现 (P30·ISSUE-1)

```python
@dataclass
class SharedResourcePool:
    pool_type: str          # "xyz_material" / "counter" / "atk_base" / "equip_slots"
    pool_identifier: str    # 素材类型/指示物名称/装备卡名
    max_capacity: int       # 初始池容量
    consuming_effects: list[int]  # 消耗此池的效果ID列表

def detect_shared_resource_pools(card: Card) -> list[SharedResourcePool]:
    """检测一张卡上的所有共享资源池"""
    pools = []
    
    # 1. 超量素材池
    if card.monster_type == "XYZ":
        detach_effects = []
        for effect in card.effects:
            for cost in effect.costs:
                if cost.type in ("COST_DETACH_XYZ_MATERIAL", "COST_DETACH_XYZ_MATERIAL_MULTI"):
                    detach_effects.append(effect.id)
                    break
        if len(detach_effects) >= 2:
            pools.append(SharedResourcePool(
                pool_type="xyz_material",
                pool_identifier="超量素材",
                max_capacity=2,  # 默认2素材（被消耗后可减少）
                consuming_effects=detach_effects
            ))
    
    # 2. 指示物池
    counter_effects_by_name = {}
    for effect in card.effects:
        for cost in effect.costs:
            if cost.type == "COST_REMOVE_COUNTERS":
                counter_name = cost.counter_name
                if counter_name not in counter_effects_by_name:
                    counter_effects_by_name[counter_name] = []
                counter_effects_by_name[counter_name].append(effect.id)
    
    for cname, eff_ids in counter_effects_by_name.items():
        if len(eff_ids) >= 2:
            pools.append(SharedResourcePool(
                pool_type="counter",
                pool_identifier=cname,
                max_capacity=3,  # 默认指示物上限（效果可能改变）
                consuming_effects=eff_ids
            ))
    
    return pools

def apply_shared_resource_penalty(icp_raw: float, card: Card, pools: list[SharedResourcePool]) -> float:
    """应用共享资源池竞争惩罚"""
    penalty = 0.0
    
    for pool in pools:
        consuming_effects = [e for e in card.effects if e.id in pool.consuming_effects]
        if len(consuming_effects) < 2:
            continue
        
        # 按价值排序，最优效果全额，其余35%
        sorted_effects = sorted(consuming_effects, 
                                key=lambda e: get_effect_icp_raw(e, card), 
                                reverse=True)
        
        naive_sum = sum(get_effect_icp_raw(e, card) for e in sorted_effects)
        adjusted = get_effect_icp_raw(sorted_effects[0], card)
        for e in sorted_effects[1:]:
            adjusted += get_effect_icp_raw(e, card) * 0.35
        
        penalty += naive_sum - adjusted
    
    return clamp(icp_raw - penalty, 0.0, 10.0)
```

---


## 补充 24：缺失原子类型定义 (GAP)

### 24.1 问题

框架 §3.2.1 定义了 ~30 种原子类型，但全卡池审计发现以下常见效果类型完全没有对应原子。这些效果虽不直接改变场面优劣，但对单卡强度评估至关重要（ATK临时变化影响战斗价值、指示物影响后续展开、里侧化是软去除等）。

### 24.2 新增原子类型

| 原子类型 | base_value | 说明 | 典型文本 | 影响卡数 |
|---------|-----------|------|---------|---------|
| `LEVEL_CHANGE` | 0.5 | 变更怪兽等级/阶级 | "变成等级4"、"等级上升1" | ~50 |
| `ATTRIBUTE_CHANGE` | 0.3 | 变更怪兽属性 | "变成光属性" | ~5 |
| `RACE_CHANGE` | 0.3 | 变更怪兽种族 | "变成战士族" | ~5 |
| `SET_FACEDOWN` | 1.2 | 将卡变为里侧守备表示（软去除） | "变成里侧守备表示" | ~6 |
| `RETURN_TO_EXTRA_DECK` | 1.5 | 回到额外卡组 | "回到额外卡组" | ~7 |
| `DICE_ROLL` | 0.4 | 掷骰子效果 | "掷1次骰子" | ~3 |
| `COIN_TOSS` | 0.4 | 投硬币效果 | "投1次硬币" | ~3 |
| `BATTLE_POSITION_CHANGE` | 0.6 | 变更表示形式 | "变成表侧攻击表示"、"变成守备表示" | ~30 |

### 24.3 base_value 的取值逻辑

- `LEVEL_CHANGE` 0.5：等级变更的战术价值中等——可用于同调/超量素材调整，但单独使用价值有限
- `SET_FACEDOWN` 1.2：里侧化是有效的软去除（翻转效果被封印、不能作为链接素材），但不如破坏/除外彻底
- `RETURN_TO_EXTRA_DECK` 1.5：对额外卡组怪兽的去除，但不触发墓地效果，约等于SPIN的弱化版
- `DICE_ROLL`/`COIN_TOSS` 0.4：随机效果的本质期望值，单独价值很低（除非配合特定卡组）
- `BATTLE_POSITION_CHANGE` 0.6：可攻守转换或在对手回合将对手怪兽扭防（战斗封锁），战术灵活性中等

### 24.4 提取正则

```python
# LEVEL_CHANGE
if re.search(r'(?:等级|星级).{0,5}(?:变成|上升|下降|变化|变更)', text) or \
   re.search(r'(?:变成|变为).{0,5}(?:等级|星级)', text):
    atoms.append(AtomEffect(type='LEVEL_CHANGE', base_value=0.5))

# SET_FACEDOWN
if re.search(r'变成里侧', text):
    atoms.append(AtomEffect(type='SET_FACEDOWN', base_value=1.2))

# RETURN_TO_EXTRA_DECK
if re.search(r'回到(?:持有者)?(?:的)?额外卡组', text):
    atoms.append(AtomEffect(type='RETURN_TO_EXTRA_DECK', base_value=1.5))

# DICE_ROLL
if re.search(r'掷.*?骰子', text):
    atoms.append(AtomEffect(type='DICE_ROLL', base_value=0.4))

# COIN_TOSS
if re.search(r'投.*?硬币', text):
    atoms.append(AtomEffect(type='COIN_TOSS', base_value=0.4))

# BATTLE_POSITION_CHANGE
if re.search(r'变成(?:表侧攻击|表侧守备|里侧守备|攻击表示|守备表示)', text):
    atoms.append(AtomEffect(type='BATTLE_POSITION_CHANGE', base_value=0.6))

# COUNTER_PLACE (已有原子类型，补充提取正则)
if re.search(r'放置.*?指示物', text):
    qty = int(m.group(1)) if (m := re.search(r'(\d+)个', text)) else 1
    atoms.append(AtomEffect(type='COUNTER_PLACE', base_value=0.3, quantity=qty))

# COUNTER_REMOVE
if re.search(r'取除.*?指示物', text):
    qty = int(m.group(1)) if (m := re.search(r'(\d+)个', text)) else 1
    atoms.append(AtomEffect(type='COUNTER_REMOVE', base_value=-0.3, quantity=qty))
```

---



---

## 附录A 真留白 / 已退役 / 未落地 清单

> 这些标注分散在正文各原子行/章节中，这里集中成表便于一眼看到"哪些还没定"。
> 判定规则：必须跨文档/跨代码查证（acc.md 补充6、atom_catalog、lock_penalties）后才标留白。

| 原子 / 机制 | 状态 | 说明 |
|---|---|---|
| `SELF_LP_PAYMENT` | 真留白 | 文档与代码均无值，待补设计 |
| `LOCK_NO_NS_SS_THIS_TURN` 等 LOCK 自肃 | 双值待裁决 | acc 补充6 SELF_LOCK_PENALTIES（-3.0）与 parser 实现值（4.0）并存 |
| `LOCK_NO_PENDULUM_SS_AT_ALL` / `LOCK_PENDULUM_SUMMON_ONLY_*` | 双值待裁决 | 同上 |
| `LP_HALVE` / `LP_DAMAGE_NEGATE` / `LP_DAMAGE_NEGATE_ALL` | 与正文不一致待裁决 | atom_catalog 与正文 §3.2.1 J 数值不同 |
| `DETACH_XYZ_MATERIAL` | 双值待裁决 | atom_catalog 1.0 vs parser 1.2 |
| `RIDER_CONDITIONAL_LEAVE_MODIFY` | 死原子 | 仅枚举定义，parser 不提取、scoring 不计分（触发概率两概率无数值） |
| `CHOOSE_ONE` P(option_usable) 三因子 | 已废弃（2026-08-12） | 从未落地；现被统一互斥组公式 `sum×1/√n` 取代（见 §3.3），不再按选项概率修正 |
| `equipment_synergy_bonus` | 未实现 | §3.4 聚合公式列出，代码 0 命中 |

**正文中的"定义状态"三态**（见 §0.3）：`见正文` / `值=X（来源）` / `留白`。本表是"留白/双值/未落地"类的集中视图。


---

## 附录B 变更史

本文是**迭代产物**。所有历史补丁（P## / 补充## / 裁决）的逐条记录见：
- `framework/CHANGELOG.md` —— 逐 commit 变更记录
- `framework/decisions.md` —— 矛盾裁决记录（以代码为事实源）

本文件的重写记录（2026-08-05 可读性重构）：
- 新增 §0 总览（它算什么 / 阅读地图 / 定义状态三态）。
- §3.1 数据模型重排为 3.1.1~3.1.6 子节。
- §3.2 起原子族标记由 `**X.**` 粗体改为 `##### X.` 标题。
- 修正 `**K4. 属性**` / `**K4. 种族**` 重复编号（第二个 K4 → K5）。
- 原子目录 / cost 目录表格**字节级原样保留**（sync_check 同步对象）。
- 补丁号从标题移除，统一归入本附录。
- 2026-08-07 新增 §0.4「为什么算 ICP」——读者向的维度定位说明（纯解说层，未动数值/表格/枚举）。

> 未改动任何数值、公式、留白/退役/未落地标注。重写前请与 git 中 `framework/icp.md` 前一版本 diff 核对。
