# syn.md（由 split_framework.py 从 ygo_card_scoring_framework.md 拆出）

> 来源：原文档对应章节。编号修复见各 Task。

## 目录

- [五、D₃：本家协同（Synergy, SYN）](#五d₃本家协同synergy-syn)
  - [5.1 卡组策略类型判定](#51-卡组策略类型判定)
  - [5.2 触发入（Trigger-In, TI）](#52-触发入trigger-in-ti)
  - [5.3 触发出（Trigger-Out, TO）](#53-触发出trigger-out-to)
  - [5.4 负协同（Negative Synergy, NS）](#54-负协同negative-synergy-ns)
  - [5.5 战术角色匹配（Role Match）](#55-战术角色匹配role-match)
  - [5.6 效果驱动的卡名/等级/指名关联协同](#56-效果驱动的卡名等级指名关联协同)
    - [5.6.1 指名关联参考图（Named Reference Graph·P23新增·G6）](#561-指名关联参考图named-reference-graphp23新增g6)
  - [5.7 SYN 聚合公式](#57-syn-聚合公式)
  - [5.8（本编号预留，无内容）](#58本编号预留无内容)
  - [5.9 资源循环闭合环检测（Closed-Loop Engine Detection·P54新增·P56增强·ARCH-2/FIX-3）](#59-资源循环闭合环检测closed-loop-engine-detectionp54新增p56增强arch-2fix-3)
    - [5.9.1 闭环定义](#591-闭环定义)
    - [5.9.2 闭环检测算法](#592-闭环检测算法)
    - [5.9.3 闭环价值计算](#593-闭环价值计算)
    - [5.9.4 自奏圣乐闭环示例](#594-自奏圣乐闭环示例)
    - [5.9.5 闭环与现有SYN维度的关系](#595-闭环与现有syn维度的关系)
  - [5.10 元效果协同（Meta-Effect Synergy·P54新增·ARCH-1）](#510-元效果协同meta-effect-synergyp54新增arch-1)
- [补充 7：cost_synergy_bonus 从ICP→SYN的完整迁移实现 (IMPL)](#补充-7cost_synergy_bonus-从icpsyn的完整迁移实现-impl)

## 五、D₃：本家协同（Synergy, SYN）

### 5.1 卡组策略类型判定

扫描 D 中所有卡，按以下指标聚类：

| 指标 | 提取方式 |
|------|---------|
| SS 密度 | D 中每张卡的平均 SS 原子数 |
| 检索密度 | D 中每张卡的平均 SEARCH 原子数 |
| 阻抗密度 | D 中每张卡的平均 NEGATE + REMOVAL（Spell Speed ≥2）原子数 |
| 堆墓密度 | D 中每张卡的平均 MILL 原子数 |
| 抗性密度 | D 中每张卡的平均 PROTECTION 原子数 |
| 烧血密度 | D 中每张卡的平均 LP_DAMAGE 原子数 |
| 平均 ATK | D 中怪兽卡的 ATK 中位数 |

策略类型判定规则：

| 策略类型 | 判定条件 |
|---------|---------|
| COMBO（展开型） | SS 密度 > 1.0 且 检索密度 > 0.3 且 阻抗密度 > 0.2 |
| CONTROL（控制型） | 阻抗密度 > 0.8 且 抗性密度 > 0.3 |
| AGGRO（强攻型） | 平均 ATK > 2000 且 SS 密度 < 1.0 |
| BURN（烧血型） | 烧血密度 > 0.5 |
| MILL_STRATEGY（削卡型） | MILL 密度（对方卡组）> 0.3 |
| MIDRANGE（中速型） | 不符合上述任一，默认归类 |

若符合多条 → 选择指标最极端的那条。

### 5.2 触发入（Trigger-In, TI）

> **2026-08-11 表示说明**：本文中 `trigger_condition` / `trigger_constraint` 等字段名均指
> 效果的触发条件，代码中已迁移为 `Effect.atoms` 里的 `TRIGGER_<NAME>` 原子（payload `TriggerDecl` 装家族结构），
> 经 `model/card/_trigger_access.py`（`get_trigger_condition` / `get_trigger_decl`）读取。下文伪代码沿用旧字段名，
> 语义不变（触发条件枚举、约束、主语等），`atom_matches_trigger(atom, trigger_condition, X)` 的
> `trigger_condition` 实参为 `get_trigger_condition(X_effect).name`。

C 的效果是否触发 D 中其他卡的效果？

**TI 的 owner 方向性（ISSUE-3澄清）**：TI 仅扫描己方卡组 D，C 的产出若作用于对手场上（如"破坏对方场上1只怪兽"），该产出对己方 D 中"自己怪兽被破坏时"的触发条件不匹配（因为破坏的是对方怪兽）。对方怪兽被破坏应触发对手卡组 O 中的相关效果，这已在 MAT 的 OBB（§6.2）中体现（C 的去除能力对对手终端的压制），而非在己方 TI 中。框架此设计正确，无需修改。

```
TI_score = 0
for each X in D (X ≠ C):
    for each trigger_condition in X.effects[*].trigger_condition:
        for each atom in C.effects[*].atoms:
            if atom_matches_trigger(atom, trigger_condition, X):
                trigger_value = get_effect_value(X, matched_effect)  # 该触发效果的 ICP 价值
                trigger_prob = get_trigger_probability(atom, trigger_condition)
                timing_modifier = 1.0 if X.effects[matched].timing_word == "场合" else 0.6
                listener_specificity_discount = _get_listener_specificity_discount(trigger_condition, X.trigger_constraint)
                TI_score += trigger_value × trigger_prob × timing_modifier × match_discount × listener_specificity_discount
```

**atom_matches_trigger 判定**（核心：效果产出与触发条件的匹配）：

| 产出类型（atom） | 匹配触发条件 |
|-----------------|-------------|
| SS 召唤了怪兽 | ON_SPECIAL_SUMMON, ON_SUMMON。**召唤方式子类型匹配（P17修复）**：若 SS 的召唤方式可确定（如卡的效果执行的是"同调召唤"而非泛用"特殊召唤"），则额外匹配对应的 ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON / ON_XYZ_SUMMON / ON_LINK_SUMMON / ON_RITUAL_SUMMON / ON_PENDULUM_SUMMON 枚举。若 C 的产出是"同调召唤"而 X 的触发条件是 ON_SPECIAL_SUMMON（泛用），匹配成功但应用折扣 ×0.5（因为 X 的实际触发条件可能比泛用特召更窄）；若 X 的触发条件是 ON_SYNCHRO_SUMMON（精确），匹配成功且无折扣 |
| 将卡送去墓地 | ON_SENT_TO_GY |
| 破坏了卡 | ON_DESTROYED（被破坏触发）；ON_BATTLE_DESTROYED_OPPONENT_MONSTER（自身战斗破坏对方）。**卡片类型匹配修正（P0修复）**：破坏的是魔法卡/陷阱卡 vs 破坏的是怪兽，需分别匹配：(1) 若 C 破坏的是对方**魔法卡**（如链式参照中的魔法卡），仅在 X 的触发条件覆盖"卡被破坏"（非"怪兽被破坏"）时匹配；(2) 若 X 的触发条件为"自己场上的怪兽被破坏时" → 破坏魔法卡不触发；(3) 若 X 的触发条件为"自己场上的卡被破坏时"→ 破坏魔法卡可触发。为此在 atom_matches_trigger 中增加 `destroyed_card_type` 过滤维度 |
| 除外了卡 | ON_BANISHED（以及 ON_BANISHED_FROM_HAND / ON_BANISHED_FROM_GY / ON_BANISHED_FROM_HAND_GY / ON_BANISHED_FROM_FIELD）。**P25增强·GAP-5**：同 DESTROY 的卡片类型匹配修正——区分"怪兽被除外"vs"卡被除外"。同时检查 sub_type 来源约束：若 C 产出的除外事件是"从手卡除外"而 X 的触发条件是 ON_BANISHED_FROM_GY → 不匹配；若 X 使用泛用 ON_BANISHED（无来源限定）→ 匹配但应用折扣 ×0.7（泛用触发条件的窗口比来源限定宽，匹配到的概率自然更低） |
| 抽了卡 | ON_DRAW |
| 丢弃了卡 | ON_DISCARD |
| 解放了怪兽 | ON_TRIBUTED |
| 发动了效果/卡 | ON_ACTIVATION, ON_OTHER_CARD_ACTIVATE | **P58-4（留白标注）**：此行为孤儿行——框架原子目录无任何「发动效果」产出型原子（NEGATE_* 是响应而非产出，不映射），事件全集亦无 ON_ACTIVATION/ON_OTHER_CARD_ACTIVATE 两事件。代码维持现状（NEGATE_* 映射 [] 的注释正确）。若补实现需先新增窄化激活原子（如 ACTIVATE_SPELL/TRAP）并配 sub_type 过滤防稠密假环。 |
| 检索了卡（卡加入手卡） | ON_ADDED_TO_HAND（需额外添加此触发类别） |
| 特殊召唤自身 | ON_SPECIAL_SUMMON（且目标范围包含 C） |
| 生成了衍生物 | ON_SPECIAL_SUMMON |
| ATTACH_AS_XYZ_MATERIAL（将卡叠放为素材） | ON_ATTACHED_AS_XYZ_MATERIAL |
| COST_DETACH_XYZ_MATERIAL（取除超量素材） | ON_DETACHED_AS_XYZ_MATERIAL（取除后触发素材自身效果） |
| 等级变更（LEVEL_CHANGE_*） | 无直接触发条件（但可间接触发等级相关的条件效果） |
| 给予效果伤害（LP_DAMAGE / LP_DAMAGE_EQUAL_TO_ATK） | **ON_EFFECT_DAMAGE（P49-FIX-8）**。当C的产出为效果伤害时（LP_DAMAGE原子或LP_DAMAGE_EQUAL_TO_ATK原子），可触发D中监听"受到效果伤害时/场合"的卡。例：淘气仙星·科尔奇卡的效果伤害可触发淘气仙星·坎蒂娜等监听效果伤害的淘气仙星下级怪兽（对方受到效果伤害→坎蒂娜从手卡特召）。此映射此前缺失，导致~60+张烧血→触发链条断开。LP_DAMAGE与LP_DAMAGE_EQUAL_TO_ATK在TI映射中等价——两者均产生"对方受到效果伤害"这一事件，均匹配ON_EFFECT_DAMAGE触发条件 |
| 给予战斗伤害（LP_BATTLE_DAMAGE） | ON_BATTLE_DAMAGE。战斗伤害触发（区别于效果伤害），仅匹配监听"给予战斗伤害时"的卡 |
| 表示形式变更（BATTLE_POSITION_CHANGE） | 无直接触发条件（但可间接触发表示形式相关的效果，如"这张卡变成守备表示时"等） |
| 属性赋予/变更（ATTRIBUTE_CHANGE） | 无直接触发条件（但可间接触发属性相关效果） |
| 种族赋予/变更（RACE_CHANGE） | 无直接触发条件（但可间接触发种族相关效果） |

更精确的匹配需要检查产出目标是否在条件范围内（如"自己场上有[字段X]怪兽特殊召唤的场合"→ 检查产出的怪兽是否属于该字段）。

**附加条件匹配（Condition Filtering）**：
部分触发效果在基础触发条件上还有附加约束（如"被效果送去墓地的场合" vs "被送去墓地的场合"）。TI 匹配时需做二级检查：

1. **"被效果送去墓地" vs "被送去墓地"**：
   - 若 X 的触发条件文本含"被效果送去" → X 只在 C 的堆墓是"效果"（非cost/非规则送墓）时才触发
   - 若 C 的 MILL 是效果导致（trigger_condition 非 COST 非 SUMMON_RULE）→ 匹配成功
   - 若 C 的堆墓是 cost（如"丢弃1张手卡"）→ 对"被效果送去墓地"的 X 不匹配
2. **"被对方的效果送去墓地"**：
   - 仅在 C 的卡在对手卡组 O 中时考虑（即 MAT 视角）
3. **范围约束（如"自己场上的[字段]怪兽被送去墓地"）**：
   - 检查 C 的 MILL/破坏目标是否包含"自己场上"和该字段 ∈ {X 的 archetypes}
4. **TriggerConstraint 检查**：
   - 若 X.effect.trigger_constraint 存在（如 OPPONENT_MONSTER_IS_SPECIAL_SUMMONED），
     还需检查 C 的触发事件是否满足该约束 → 不满足则不匹配

**匹配精度折扣**：
若 TI 匹配时无法确认附加条件是否满足（数据不足无法精确判定），应用折扣因子：
- 附加条件明显的 → TI_score × 0.7（保守估计匹配可能虚高）
- 无附加条件（纯类型匹配）→ ×1.0
- 有 TriggerConstraint 过滤后仍然匹配 → ×0.85（约束收窄后触发概率自然降低）

**监听者泛用性折扣（listener_specificity_discount·P60-FIX-TI）**：

核心洞察：X 的触发条件固有特异性不同——ON_SUMMON/ON_SPECIAL_SUMMON 监听"任何召唤/特召"，泛用性最广；ON_FUSION_SUMMON/ON_SYNCHRO_SUMMON 等监听特定召唤方式，固有特异。若无此折扣，泛用监听者（手坑、泛用终端）因触发面宽→匹配到的 C 更多→TI 系统性虚高，导致打分系统反转"能玩"与"垃圾"的排序。

**discount = 0.35 + specificity × 0.65**，其中 specificity = min(inherent + scope_bonus, 1.0)

**inherent（触发条件固有特异性）**：

| 特异性等级 | 值 | 触发条件 |
|-----------|-----|---------|
| 极度泛用 | 0.00 | ON_SUMMON, ON_SPECIAL_SUMMON |
| 极度泛用 | 0.05 | ON_ANY |
| 高度泛用 | 0.10 | ON_DESTROYED, ON_SENT_TO_GY, ON_BANISHED, ON_RETURNED_TO_HAND, ON_RETURNED_TO_DECK, ON_LP_CHANGE |
| 高度泛用 | 0.15 | ON_DRAW, ON_ADDED_TO_HAND, ON_DISCARD, ON_BATTLE_DAMAGE |
| 高度泛用 | 0.20 | ON_TRIBUTED |
| 中度特异 | 0.30 | ON_NORMAL_SUMMON, ON_BATTLE_DESTROYED |
| 中度特异 | 0.40 | ON_EFFECT_DESTROYED, ON_EFFECT_DAMAGE |
| 中度特异 | 0.45 | ON_BANISHED_FROM_HAND/GY/FIELD/DECK, ON_BATTLE_DESTROYED_OPPONENT_MONSTER |
| 中度特异 | 0.50 | ON_BANISHED_FROM_HAND_GY, ON_SENT_TO_GY_BY_OWN, ON_DESTROYED_BY_OWN |
| 高度特异 | 0.60 | ON_DETACHED_AS_XYZ_MATERIAL, ON_OTHER_CARD_ACTIVATE |
| 高度特异 | 0.70 | ON_EQUIPPED, ON_ATTACHED_AS_XYZ_MATERIAL, ON_SPECIAL_SUMMON_ATTEMPT |
| 高度特异 | 0.80 | ON_FUSION_SUMMON, ON_SYNCHRO_SUMMON, ON_XYZ_SUMMON, ON_LINK_SUMMON, ON_RITUAL_SUMMON |

**scope_bonus（TRIGGER_SOURCE_SCOPE 约束附加特异性）**：
当 X 的 trigger_constraint 为 TRIGGER_SOURCE_SCOPE 且 scope 有意义时：
- EXACT_NAME → +0.40
- ARCHETYPE/ARCHETYPE_MONSTER/ARCHETYPE_CARD → +0.35
- MONSTER_CARD_TYPE_SINGLE → +0.30
- RACE/ATTRIBUTE/ABILITY → +0.25
- SELF_ONLY → +0.20
- 其他 → +0.15

**效果**：
- 纯 ON_SUMMON/ON_SPECIAL_SUMMON 无 scope → discount=0.35（最重折扣）
- ON_SPECIAL_SUMMON + ARCHETYPE scope → discount≈0.58（有字段约束，折扣减半）
- ON_FUSION_SUMMON 无 scope → discount≈0.87（固有特异，几乎无折扣）
- ON_SYNCHRO_SUMMON + ARCHETYPE scope → discount≈1.0（固有特异+字段约束→无折扣）

**TI 最终公式修订**：
```
TI_score += trigger_value × trigger_prob × timing_modifier × match_discount × listener_specificity_discount
```

**触发概率**：

| 情形 | 概率 |
|------|------|
| C 的效果是主动发动且激活后必然产生该产出 | 1.0 |
| C 的效果是必发效果（mandatory）| 1.0 |
| C 的效果是选发但有明确条件（如"1回合1次"） | 0.8 |
| C 的效果触发需要对手配合（如"对方把怪兽召唤时"） | 0.3 |
| C 的效果触发在对手回合（如"对方回合也能发动"） | 0.6 |
| C 的效果为复合延迟触发（CompoundTrigger） | compound_trigger_prob（见 §2.4.1） |

**P52新增·ARCH-2·成本事件→TI匹配桥接层（Cost-to-TI Bridge）**：

核心洞察：cost动作在游戏中不仅消耗资源——它还**产生事件**。"把自己场上1张永续魔法送去墓地"这个cost动作同时产生一个SEND_TO_GY事件。此事件可被D中其他卡的ON_SENT_TO_GY触发条件捕获，形成"C支付cost→触发X的遗言效果→C的价值=触发的连锁反应"的协同链条。

**cost_event_to_trigger_map（cost事件→触发条件映射表）**：

| cost类型 | 产生的TI事件类型 | 匹配的触发条件 | 事件参数 |
|---------|---------------|-------------|---------|
| COST_SEND_TO_GY | EVENT_SEND_TO_GY | ON_SENT_TO_GY, ON_SENT_TO_GY_BY_OWN | target_card_type(从scope提取), source_location=FIELD |
| COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY | EVENT_SEND_TO_GY | ON_SENT_TO_GY, ON_SENT_TO_GY_BY_OWN, 以及需检查target的card_type是否为SPELL/TRAP | target_card_type∈{CONTINUOUS_SPELL, CONTINUOUS_TRAP}, source_location=FIELD, owner=OWN |
| COST_TRIBUTE | EVENT_TRIBUTED | ON_TRIBUTED | target_card_type=MONSTER, source_location=FIELD |
| COST_DISCARD | EVENT_DISCARD | ON_DISCARD | target_card_type=ANY, source_location=HAND |
| COST_BANISH_SELF_FROM_FIELD | EVENT_BANISH | ON_BANISHED, ON_BANISHED_FROM_FIELD | target=C自身, source_location=FIELD |
| COST_BANISH_SELF_FROM_GY | EVENT_BANISH | ON_BANISHED, ON_BANISHED_FROM_GY | target=C自身, source_location=GY |
| COST_DESTROY_OWN | EVENT_DESTROY | ON_DESTROYED, ON_DESTROYED_BY_OWN | target_card_type(从scope提取), source_location=FIELD, owner=OWN |
| COST_SEND_SELF_TO_GY | EVENT_SEND_TO_GY | ON_SENT_TO_GY | target=C自身, source_location=FIELD |
| COST_DETACH_XYZ_MATERIAL | EVENT_DETACH_XYZ_MATERIAL | ON_DETACHED_AS_XYZ_MATERIAL | target=被取除的素材卡, source_location=ATTACHED |
| COST_RETURN_TO_HAND | EVENT_RETURN_TO_HAND | ON_RETURNED_TO_HAND | target(从scope提取), source_location=FIELD |

**cost TI匹配流程**：
```python
def calculate_cost_ti_score(C, D):
    """计算C的cost动作触发的TI价值"""
    cost_ti_score = 0.0
    for each effect in C.effects:
        for each cost_atom in effect.costs:
            # 1. 确定cost产生的TI事件类型
            cost_event_type = cost_event_to_trigger_map.get(cost_atom.type)
            if not cost_event_type:
                continue
            
            # 2. 提取cost事件的scope参数
            event_params = {
                'target_scope': cost_atom.scope_constraints,  # P52-FIX-3/10
                'source_location': cost_atom.source_location,
                'owner': 'OWN',  # cost总是对自己场上/手卡的卡操作
            }
            
            # 3. 在D中扫描匹配的触发条件
            for each X in D (X ≠ C):
                for each X_effect in X.effects:
                    # 检查X的trigger_condition是否匹配cost_event_type
                    if trigger_matches_cost_event(X_effect.trigger_condition, cost_event_type, event_params):
                        # 检查X的触发约束是否满足
                        if not violates_cost_event_constraint(X_effect.trigger_constraint, cost_atom):
                            triggered_value = get_effect_value(X, X_effect)
                            timing_modifier = 1.0 if X_effect.timing_word == IF else 0.6
                            # cost→TI加权：cost触发X的概率=1.0(C支付cost必然发生)，
                            # 但X效果本身的可选性折损
                            trigger_prob = 0.9 if not X_effect.is_mandatory else 1.0
                            cost_ti_score += triggered_value × trigger_prob × timing_modifier × 0.30
                            # 0.30折扣因子：cost→TI是间接价值（cost的主要目的是支付费用，
                            # 触发他者是"副作用"——但对此类卡这恰是主要价值）
    return min(3.0, cost_ti_score)
```

**与现有TI匹配的关系**：cost TI桥接是**附加**在现有TI匹配（effect产出→触发）之上的独立维度。两者并行计算：(1) effect TI = effect产出触发D中卡；(2) cost TI = cost动作触发D中卡。最终TI_score = effect_TI + cost_TI（两者无重复计数风险——effect产出和cost动作是不同的事件源）。

**cost_as_effect_flag联动（P52-ARCH-4）**：当C被标记为cost_as_effect_type时，cost TI的加权从×0.30提升至×0.70（cost=主要战略产出，触发他者的"副作用"实为主要目的）。板块轰击者：cost_TI = Σ(被触发的真龙遗言价值) × 0.70（而非普通卡的0.30）。

**P54新增·FIX-2·Cost TI主动利用桥接（Active Utilization Bridge）**：

原cost TI桥接（P52-ARCH-2）仅覆盖"被动触发"路径——cost事件→D中ON_*触发条件匹配。但还有一条重要路径：cost动作将卡移动到某个位置→为D中其他卡**创造可利用目标**（主动利用，非被动触发）。

```python
def calculate_active_utilization_synergy(C, D):
    """
    计算C的cost动作使目标卡移动到特定位置后，
    D中其他卡可利用该位置目标的额外价值。

    典型场景：
    - 自奏下级怪兽COST_BANISH_SELF_FROM_GY → 将自己从墓地移至除外区
      → 为伽拉忒亚的"以除外区机械族为对象回卡组"效果增加了一个可利用目标
    - COST_SEND_TO_GY（从场上）→ 为D中墓地苏生效果增加了一个苏生目标
    - COST_DISCARD → 为D中墓地回收效果增加了一个目标
    """
    active_util_score = 0.0

    for cost in C.costs:
        # 确定cost产生的"可利用目标"的位置和属性
        target_location = get_cost_target_location(cost)  # GY/BANISH/HAND等
        target_card_info = extract_target_card_info_from_cost(cost, C)
        # target_card_info包含：card_name, race, attribute, level, archetype等

        # 搜索D中所有可利用该位置目标的IGNITION/CONDITIONAL_IGNITION_FROM_*效果
        for X in D:
            if X == C:
                continue
            for effect in X.effects:
                # 检测X是否有以该位置为source_location的效果
                if effect_uses_location_as_source(effect, target_location):
                    # 检查X的效果scope是否匹配C被移动的卡
                    if scope_matches_target_card(effect.scope, target_card_info):
                        # C的cost为X的效果贡献了1个额外目标
                        # X效果的潜在目标总数N_expected = 估计D中满足scope的卡在该位置的期望数量
                        N_expected = estimate_expected_targets(effect, target_location, D)
                        if N_expected > 0:
                            # C的贡献 = X效果价值的1/N（每增加一个目标，边际价值递减）
                            contribution = effect.ICP / N_expected
                            contribution *= calculate_reachability_for_target(
                                C, target_location, effect
                            )
                            active_util_score += contribution * 0.25  # 主动利用折扣（不如被动触发直接）

    return min(2.0, active_util_score)

def effect_uses_location_as_source(effect, location):
    """
    判断效果是否以指定位置为操作源。
    例：伽拉忒亚效果②"以自己除外状态的1只机械族怪兽为对象"
    → source_location=BANISH, target_scope=RACE:机械族
    """
    for atom in effect.atoms:
        if hasattr(atom, 'source_locations') and location in atom.source_locations:
            return True
        # 检测取对象路径："以[N区域]的[scope]为对象"
        if atom.targets_how == OBJECT and location in get_scope_locations(atom.scopes_groups):
            return True
    return False

def estimate_expected_targets(effect, location, D):
    """
    估算D中满足effect的scope且在指定位置存在的卡的期望数量。
    对于自奏圣乐：伽拉忒亚回收除外区机械族→D中机械族怪兽约15张，
    期望在除外区的约2~3张（考虑自奏下级自除外行为），N_expected≈3
    """
    matching_cards = [c for c in D if scope_matches_target_card(effect.scope, c)]
    # 默认期望：D中满足scope的卡 × (1/3)（约1/3的此类卡可能在该位置）
    return max(1, len(matching_cards) / 3.0)
```

**自奏圣乐实例**：

```
C = 嬉游曲恶魔（墓地除外自身发动效果）
cost: COST_BANISH_SELF_FROM_GY → target_location=BANISH, target_card=嬉游曲恶魔(机械族,暗,自奏)

D中主动利用者：
1. 伽拉忒亚 效果②：以除外区机械族为对象回卡组
   → effect.ICP≈2.5（回收价值）, N_expected≈3（D中期望有3个除外区机械族）
   → contribution = 2.5 / 3 ≈ 0.83 × 0.25折扣 ≈ 0.21
2. 朗吉尔苏 效果①：以除外区自奏怪兽为对象回卡组
   → effect.ICP≈3.0, N_expected≈2, contribution = 3.0/2 × 0.25 = 0.375

active_util_score ≈ 0.21 + 0.375 = 0.585
```

此active_util_score在SYN维度中作为cost_TI的附加项加入：`total_cost_TI = passive_trigger_TI + active_util_score`。

---

### 5.3 触发出（Trigger-Out, TO）

D 中其他卡的效果是否触发/支援 C？

```
TO_score = 0
for each X in D (X ≠ C):
    # X 能否检索 C？（已在 SEARCH_ACC 中计分，此处只计算额外加成）
    
    # X 能否从卡组/墓地/除外特殊召唤 C？
    # 本条是本家检索/苏生引擎卡拿到高 TO 的命脉：X 把 C 召出来替 C 省下了 C 自己的出场成本。
    # quant代理：C 的出场难度 = (10.0 − C.ISD)。ISD 是"出场易度"语义（越高越易出场，通常怪兽≈10），
    # 取反义得到"被特召省下的成本"（通常怪兽≈0、难出终端≈6+），承载"同来源不同目标价值不同"的差异。
    # source 位置仅作二级修正（来源可达性），主值交给 C 的出场难度。
    SOURCE_RARITY = {DECK:1.0, HAND:1.0, EXTRA_DECK:0.9, GY:0.7, BANISH:0.7, FIELD:0.5, default:0.5}
    for each atom in X.effects[*].atoms:
        # atom.type 是"召唤别卡"的 SS（排除 SS_SELF_* / SS_TOKEN，它们不是把 C 召出来）
        if atom.type in {SS_FROM_DECK, SS_FROM_GY, SS_FROM_BANISH, SS_FROM_HAND, SS_FROM_EXTRA_DECK} \
           and scope_matches_any(atom.scopes_groups, C):
            difficulty = max(0.0, 10.0 − C.ISD)            # C 被特召省下的出场成本
            loc_rarity = max(SOURCE_RARITY[loc] for loc in atom.source_locations)  # 来源可达性二级修正
            TO_score += difficulty × loc_rarity × 1.0      # 归一化到 TO 量纲
    
    # X 的效果是否因 C 在场而增强？
    # 【2026-08-02 真留白标注】has_conditional_boost_for_card 为设计谓词：grep 全 scorer 无此函数，
    # "C 在场时 X 效果增强"的精确检测未落地。§5.3 TO 的实际语义由 `scorer/scoring/syn/_to.py`
    # 组件近似承载：装备触发(ON_EQUIPPED +0.5)、自我检索闭环、SS 覆盖(C 出场成本节省)、
    # 去除安全(+0.5)、间接资源(0.3-0.1)。若需精确"条件性增强"需补检测谓词（见 docs/tasks/framework-fuzz-audit.md 条目）。
    if has_conditional_boost_for_card(X, C):
        TO_score += 1.0  # C 在场时 X 效果增强
    
    # X 是否为 C 提供费用素材？
    # 例：X 能从卡组堆墓 → C 需要墓地有卡
    # 【2026-08-02 真留白标注】provides_cost_resource 为设计谓词：代码无同名实现。
    # "为 C 提供费用/资源"语义由 _to.py "间接资源路径(二层递推)" 组件近似承载(0.3-0.1)。
    # 精确"费用素材供给"检测未落地，待补（见 fuzz-audit 条目）。
    if provides_cost_resource(X, C):
        TO_score += 1.5
    
    # === 间接提供链接素材以帮助 C 出场（P22新增）===
    # 当 C 是链接怪兽时，D 中能产场值（生成Token、特召怪兽、从墓地苏生等）的卡
    # 都间接降低了 C 的链接召唤难度——更容易凑齐素材数量和满足关系性约束
    if C.monster_type == LINK:
        for each atom in X.effects[*].atoms:
            # X 产 Token → 每个Token可作1个链接素材
            if atom.type == SPECIAL_SUMMON and atom.subtype == SS_TOKEN:
                token_value = atom.value × 0.3  # Token作为链接素材的协同价值
                TO_score += token_value
            # X 从卡组/墓地特召怪兽 → 增加场上怪兽数，帮助凑齐链接素材
            if atom.type == SPECIAL_SUMMON and atom.subtype in {SS_FROM_DECK, SS_FROM_GY, SS_FROM_BANISH}:
                TO_score += 0.4  # 每次可产生的新怪兽都能用于链接召唤
            # X 有苏生/回收 → 复活墓地怪兽，间接提供链接素材
            if atom.type == RECOVER and atom.target_location in {RECOVER_TO_FIELD, RECOVER_TO_HAND}:
                TO_score += 0.3
            # X 能从手卡特召自身（Extender）→ 增加场值
            if atom.type in {SS_SELF_FROM_HAND, SS_SELF_FROM_GY, SS_SELF_FROM_HAND_GY}:
                TO_score += 0.25
        # 若 X 是链接怪兽且其 link_arrows 可指向 C 的素材区域 → 额外协同
        if X.monster_type == LINK and X.link_arrows and C.requires_co_linked:
            TO_score += 0.3  # X 的箭头可为 C 提供互相连接的可能
    
    # === P45新增·cost_synergy_bonus（DIV-2修复·软费用→SYN迁移）===
    # 当C的费用操作能触发X的正面效果时，成本折扣转移到SYN维度
    for each cost_atom in C.effects[*].costs:
        for each eff in X.effects:
            if cost_matches_trigger(cost_atom, eff.trigger_condition, X):
                # 如 C有COST_TRIBUTE 且 X有ON_TRIBUTED正面效果
                benefit_value = get_effect_value(X, eff)  # X被触发效果的价值
                cost_synergy_bonus = benefit_value × 0.2  # 20%传导率
                TO_score += cost_synergy_bonus
    
    # X 能否回收 C？
    for each atom in X.effects[*].atoms:
        if atom.type == RECOVER and matches(C, atom.scopes_groups):
            TO_score += 1.0
    
    # === 装备事件触发检测（P29新增·缺口2补充）===
    # 若 C 的原子效果类型会产生产出"卡被装备"的事件（EQUIP_FROM_FIELD_TO_SELF 或 EQUIP_TRANSFER），
    # 检查 D 中 X 是否有 ON_EQUIPPED 触发条件的效果可被此事件触发
    for each atom in C.effects[*].atoms:
        if atom.type in {EQUIP_FROM_FIELD_TO_SELF, EQUIP_TRANSFER}:
            for each eff in X.effects:
                if eff.trigger_condition == ON_EQUIPPED:
                    # X 可在卡被装备时触发 → C 的装备操作触发了 X
                    # 若 X 的触发条件还限定装备卡名（sub_type=EXACT_CARD_EQUIP），
                    # 需要装备卡名匹配
                    if eff.trigger_condition 存在 sub_type==EXACT_CARD_EQUIP:
                        # X 仅在特定卡名装备时触发
                        if eff 的 exact_card_constraint == atom 的目标卡名:
                            TO_score += 0.8  # 精确卡名匹配的触发
                    else:
                        TO_score += 0.5  # 泛用装备触发
    # 双向检测：X 的装备操作能否触发 C 的 ON_EQUIPPED
    for each atom in X.effects[*].atoms:
        if atom.type in {EQUIP_FROM_FIELD_TO_SELF, EQUIP_TRANSFER}:
            for each eff in C.effects:
                if eff.trigger_condition == ON_EQUIPPED:
                    TO_score += 0.5  # 反向触发也计入 TO

    # === 自我检索闭环检测（P20修复） ===
    # 若 C 有效果检索自身同名卡（SEARCH_EXACT_NAME 且 is_self_search=True），
    # 则形成自维持闭环：C①→发动→检索C②→下回合C②→发动→检索下一张
    # 此闭环不依赖 D 中其他卡，是 C 自身独立的循环能力
    for each effect in C.effects:
        for each atom in effect.atoms:
            if atom.type == SEARCH and atom.is_self_search:
                copies_in_D = count_copies_of(C.name, D)
                if copies_in_D >= 2:
                    # 有效循环次数 = copies - 1（首张发动后剩余可检索的张数）
                    loop_value = atom.value * (copies_in_D - 1) * 0.15
                    TO_score += min(loop_value, atom.value)  # 上限不超过单次检索价值
                    # 例：投入3张摇晃的目光 → loop=2×0.15×1.55(SEARCH_BY_MONSTER_CARD_TYPE) ≈ 0.465
    
    # X 能否通过清除对手场面为 C 创造安全的出场/站场环境？
    # （间接协同："战术空隙创造"型协同）
    if X 包含 REMOVAL 原子 and C 是额外卡组怪兽 and C.ISD < 6:
        # X 清除对手场面后，C 的素材更安全出场
        # 【2026-10-02c 用户裁决·已删除】"每张解场卡 +0.3 无封顶"被裁决为白送分
        # （十张解场卡白送 3 分，与 C 无真实关系），整路移除，不保留常数。
        TO_score += 0.3
    
    # X 提供的资源能否间接帮助 C？
    # （如 X 回收魔陷 → 魔陷帮助其他怪兽 → 其他怪兽帮助 C）
    # 【2026-10-02c 用户裁决·已删除】"回收魔陷→D 中任何有内容的 Y +0.3/二层 +0.1"
    # 被裁决为白送分（Y 与 C 无任何关系检查），整路移除；
    # 同块中"回收调整怪兽→调谐价值"路径有真实关系检查，保留。
    for each atom in X.effects[*].atoms:
        if atom.type == RECOVER and atom.scopes_groups 匹配"魔法·陷阱卡":
            # 第一层：检查 D 中是否有卡 Y 能利用回收的魔陷来帮助 C
            for each Y in D (Y ≠ X, Y ≠ C):
                if Y 能从回收的魔陷中获益 and Y 的效果能支援 C:
                    TO_score += 0.3  # 一层间接路径
                    
                    # 第二层：Y 的支援再间接影响 Z，Z 再影响 C
                    for each Z in D (Z ≠ X, Z ≠ Y, Z ≠ C):
                        if Z 能从 Y 的支援中获益 and Z 的效果能支援 C:
                            TO_score += 0.1  # 二层间接路径，折扣更深但非零
        
        # X 回收调整怪兽 → 调整可进行同调召唤 → 同调怪兽有强力效果（二层递推）
        if atom.type == RECOVER and atom.scopes_groups 匹配 ABILITY:TUNER:
            # 第一层：被回收的调整能帮助同调召唤
            TO_score += 0.3
            # 第二层：同调召唤出的终端怪兽的效果价值间接贡献
            # 统计 D 中能被此调整参与召唤的同调怪兽的 ICP 价值
            for each Synchro in D where Synchro.monster_type == SYNCHRO:
                if 被回收的调整等级 + D中某非调整等级 == Synchro.level:
                    TO_score += min(Synchro.ICP_atom_sum, 5.0) × 0.05  # 5% 折扣率
```

**P48新增·Protection-TO协同路径（GAP-15修复）**：C通过PASSIVE效果为scope内的其他卡提供保护时，产生非事件链的"生存增强"型TO协同——C的保护使队友更难被去除，间接提升队友的ICP和VUL。TO加分规则：(1) 检测C是否有PASSIVE效果且protection_target∈{SCOPE_OTHERS, SCOPE_ALL}；(2) 对D中每个被保护覆盖的队友：免疫类保护(IMMUNE)→+0.35/队友，代破类(DESTROY_SUBSTITUTE)→+0.25/队友；(3) 同字段额外溢价：+0.15/同字段受益队友；(4) 受益队友计数上限2.0，字段溢价上限0.6。此路径独立于传统的事件链TO（传统TO基于"C的原子产出→触发X的监听事件"），保护性TO基于"C的存在→降低X的VUL→X活得更久→产生更多ICP"的间接因果链 |

### 5.4 负协同（Negative Synergy, NS）

```
NS_score = 0
for each X in D (X ≠ C):
    # 自肃冲突
    for each lock in C.self_locks:
        if card_affected_by_lock(X, lock):
            NS_score += 2.0  # C 的自肃封锁了 X
    
    # 资源冲突
    # 【2026-10-02c 用户裁决·收紧】"同类型代价（都除外/都送墓/都解放）即冲突"废止——
    # 除外怪兽与除外陷阱互不抢池，误伤过多。现行规则：仅当双方 cost 指名同一张具体卡
    # （EXACT_NAME 交集，如都要求除外『青眼白龙』）才 +1.5（_ns._cost_named_targets）。
    if consumes_shared_resource(C, X):
        # 例：C 需要除外墓地，X 需要墓地资源
        NS_score += 1.5
```

### 5.5 战术角色匹配（Role Match）

> **2026-08-14（D1=C）**：role 补位（`_score_core_roles` 的 count-based 补位打分——`D 里 0 个 Starter → C 补位 +3.0`）是卡组级评价，已退出逐卡 SYN（不再乘入 `role_score × 0.3`）。保留 `_score_core_roles` 计算供诊断（deck 级 `role_distribution`）。卡质量子分（EndBoard 覆盖面、检索件/解场件质量、素材/祭品角色等）仍在 SYN。

> **code_gen_ident 全量目录（Phase B 对齐代码 `scorer/model/card/_enums_scope.py`，P52-ARCH-5）**：下表为代码枚举全部成员（23），语义取自代码注释；「留白」= 框架正文尚无该成员设计定义值，属 Phase B 待补。

| code_gen_ident | 语义（代码注释） | 定义状态 |
|----------------|------------------|----------|
| R0_GENERIC | 通用/无特殊角色 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R1_STARTER | 启动点（自身展开起点） | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R2_PROTECTOR | 自身保护型 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R3_SEARCHER | 检索件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R4_EXTENDER | 展开延伸件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R5_REMOVAL | 去除件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R6_NEGATE | 无效/阻抗件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R7_LOCK | 封锁件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R8_RECOVERY | 回收件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R9_FLOATER | 浮游客（被破坏后触发） | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R10_FINISHER | 终结者/OTK件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R11_HANDTRAP | 手坑 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R12_BOARDBREAKER | 解场件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R13_ENGINE_REQUIREMENT | 引擎必需品（指名卡依赖） | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R14_TOOLBOX | 工具箱/万能件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R15_END_BOARD | 终端/压制件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R16_COMBO_PIECE | 组合件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R17_RESOURCE_GENERATOR | 资源产生件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R18_DISRUPTION | 干扰件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R19_SETUP | 铺垫/准备件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R20_GENERIC_MATERIAL_FODDER | 被动素材件 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R21_SACRIFICE_OUTLET | P52-FIX-6: 永续魔陷牺牲引擎 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |
| R22_SELF_SACRIFICING_PROTECTOR | P57-FIX-4: 自毁型保护者 | §5.5 正文（角色散文，命名 R{n} 与代码不同） |

每张卡自动分类为若干战术角色（布尔判定）：

**R1: 启动件（Starter）**
- 在手卡且空场时，仅凭自身（+ 1 张卡通召/手卡特召）就能从卡组特召至少 1 只怪兽，或检索 1 张卡 + 自身特召
- 判定：C 的效果原子中包含 SS_FROM_DECK ≥ 1，或 (SEARCH ≥ 1 且 SS_SELF ≥ 1)

**R2: 展开件（Extender）**
- 自身可从手卡特召（不占通召），或可从墓地/除外自我苏生，或可从灵摆区自跳
- 判定：C 有 SS_SELF_FROM_HAND 或 SS_SELF_FROM_GY 或 SS_SELF_FROM_BANISH 或 SS_SELF_FROM_PENDULUM_ZONE 或 SS_SELF_FROM_HAND_GY

**R3: 检索件（Searcher）**
- 判定：SEARCH_DECK ≥ 1（任何类型）

**R4: 终端（End-board）**
- 留在场上时能在对方回合提供阻抗或持续场面压制
- 判定：(有 Quick Effect 或 spell_speed ≥ 2 或 陷阱卡) 且 (NEGATE ≥ 1 或 REMOVAL ≥ 1 或 持续锁定效果 或 LOCK ≥ 1)
- **PASSIVE 保护效果的 EndBoard 判定（新增·P18修复）**：若 C 有 trigger_condition == PASSIVE 且包含 PROTECTION 原子（参数化保护）或 extra_immunities（TARGET_IMMUNE / EFFECT_DESTROY_IMMUNE 等），且保护覆盖至少1只己方"其他怪兽"（非仅 SELF_ONLY），则视为"软终端"——
  - role_score 附加 +0.5（每个保护性 PASSIVE 效果），上限 +1.5
  - 软终端角色仅在真正的 EndBoard 角色（有 NEGATE/REMOVAL/LOCK）不匹配时生效
  - "其他怪兽"判定：scope != SELF_ONLY 或 scope_scopes_groups 中包含 ARCHETYPE/RACE/MONSTER_CARD_TYPE 等对己方卡池的约束
  - 示例："科技属 三叉戟投掷手"效果②（对方不能把链接端上的科技属同调怪兽作为效果的对象）→ 软终端 ×1
- **PASSIVE 型封锁（Floodgate）的 EndBoard 判定**：若 C 有 trigger_condition == PASSIVE 且包含 LOCK 原子，则自动匹配为 EndBoard 角色。role_score 贡献 +0.5 / 每个 LOCK 原子
- **代破效果（DESTROY_SUBSTITUTE）的 EndBoard 判定**（新增）：若 C 有 DESTROY_SUBSTITUTE 原子 → 视为"软阻抗"（对手需额外消耗1次去除才能清掉此卡）。role_score 附加 +0.5 / 每个 DESTROY_SUBSTITUTE 原子
- **事件触发型出场卡的 EndBoard 隐性贡献（P17修复）**：若 C 的出场是事件触发型（ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON / ON_XYZ_SUMMON / ON_LINK_SUMMON 等），其出场本身不产生阻抗，但出场后的存在可成为对手需要处理的"场面威胁"。在 D 中存在同调/融合/超量/链接等展开手段时，C 作为后续展开的组件具有隐性威胁值 → role_score 附加 +0.3（弱贡献，因需要先有其他展开动作）
- **覆盖面评估（Coverage Spectrum，P0修复）**：EndBoard 角色的阻抗覆盖面决定了其作为终端的实际价值。覆盖面过窄（如仅防魔法卡）的终端不应获得与广谱终端同等的 role_score：
  - **覆盖操作类型计数**（counter_coverage）：统计 C 的阻抗能响应哪些对方操作类型
    - 能响应怪兽效果发动 → +1.0（最常见的对方回合交互类型）
    - 能响应魔法卡发动 → +0.8（魔法卡在对方回合的发动频率低于怪兽效果）
    - 能响应陷阱卡发动 → +0.6（陷阱卡在对方回合发动较少）
    - 能响应怪兽召唤/特殊召唤 → +1.0（召唤响应是重要阻抗面）
    - 能响应攻击宣言 → +0.5（战斗阶段阻抗，次要交互面）
    - 持续型封锁（LOCK 原子）→ +1.5（永续类全场封锁，覆盖面最广）
  - counter_coverage 最大值为 5.4（全部覆盖+封锁）
  - **覆盖面乘数** = counter_coverage / 5.4（0~1之间）
  - 若仅能覆盖单一类型（如仅魔法卡，counter_coverage=0.8）→ 覆盖面乘数 = 0.8/5.4 ≈ 0.15
  - 若全覆盖（如"对方把卡/效果发动时无效并破坏"）→ 覆盖面乘数 = 1.0
  - 修正后的 role_score = 原 role_score × (0.25 + 0.75 × 覆盖面乘数)
  - 下限 0.25 确保即使覆盖面极窄的终端仍有最低限度的角色得分
  - 此修正确保窄覆盖面终端（如仅防魔法的"魔法反应机·袭式"）获得合理低得分，而广覆盖面终端（如"神之宣告"）获得高得分
- 陷阱卡特例：盖放的通常陷阱卡（spell_speed=2）天然满足"在对方回合发动"要求。若其效果含 NEGATE/REMOVAL → 直接判定为 End-board 角色。若效果为 LP 保护/回收等非阻抗效果 → 不判定为 End-board，归入其他匹配角色

**R5: 阻抗件（Handtrap / Disruption）**
- 能从手卡在对方回合发动，提供无效/去除
- 判定：spell_speed ≥ 2 且 **从手卡发动**（`ACTIVATION_SOURCE==HAND`——自弃手卡为代价发动，灰流丽型；或 `FROM_HAND_ACTIVATION.can_activate_from_hand`——"可以从手卡发动"）且 (NEGATE ≥ 1 或 REMOVAL ≥ 1)
- 2026-08-16：旧判定"condition_text 含'从手卡'"只判提及，场上卡带手卡丢弃代价（新炎狱女郎）被误判手坑。废弃 `FROM_HAND_MENTION` 原子（仅 R5 一个消费端）。

**R6: 续航件（Recovery）**
- 判定：RECOVER ≥ 1 或 SS_SELF_FROM_GY/BANISH ≥ 1

**R7: 解场件（Board Breaker）**
- 判定：REMOVAL ≥ 2（一次去除 2 张以上），或 (REMOVAL ≥ 1 且 非取对象 且 范围含"全部")，或 (REMOVAL ≥ 1 且 scope 为 ANY_CARD_ON_FIELD / WHOLE_FIELD / ANY_CARD（场上任意1张，泛用单点去除）)
- 说明：高质量单点去除（如"选场上1张卡里侧表示除外"）即使只有1张，因其泛用性（不限怪兽/魔陷/表侧/里侧），也应被识别为解场能力

**R8: 废件（Garnet）**
- 被 D 中 ≥ 2 张其他卡通过精确卡名检索/特召
- 且其自身 ICP < 2.0
- 且无自身特召手段

**R9: 战力增幅件（Buffer）**
- 为场上怪兽提供 ATK/DEF 增益效果，且增益效果 ≥ 1 个原子
- 判定：C 的效果原子中包含 ATK_GAIN ≥ 1 或 DEF_GAIN ≥ 1（任意子类型）
- 注意：若 C 已被归类为其他角色（如 R4 终端 + Buffer）→ 优先保留已有角色，Buffer 仅用于未被 R1~R8 覆盖的卡
- 说明：覆盖"No.20 蚁岩土 辉蚁"等纯 ATK 提升类辅助卡，使其在角色匹配中获得基本得分

**R10: 功能性件（Utility）**
- 有可量化的正面效果但无法归入 R1~R9 的任何角色
- 包括但不限于：属性赋予、种族变更、表示形式变更、等级变更、LP回复（作为主要效果）、指示物放置（作为主要效果）等
- 判定：C 的总效果原子数（仅正收益原子）> 0 且所有 R1~R9 角色判定均为 False
- Utility 的 role_score 基础加成 = 1.0（不填空白也有效果），填补0角色得分缺口

**R11: 打手型终端（Beatstick）**
- 高ATK且无典型终端阻抗（无NEGATE/REMOVAL Quick Effect），但作为高战力怪兽留在场上施加场面压力
- 判定：C.card_type == MONSTER 且 C.atk ≥ 2500 且 无 NEGATE 原子 且 无 spell_speed≥2 的 REMOVAL 原子 且 R1~R8 均为False 且 R9 (Buffer) 非唯一匹配
- 典型例子："灰烬龙 落胤龙"（ATK 2500+自身增益 → 约3500，无阻抗但有遗言检索）
- Beatstick 的 role_score 基础加成 = 2.0（高ATK的场面价值）
- 若同时匹配 R9 (Buffer) 且 ATK ≥ 3000 → role_score 额外 +0.5（打手+Buffer双重价值）

**R12: 遗言型资源补充（GrudgeFloater）**
- 离场/送墓后触发正面收益（检索/特召/回收等），但不是传统的FLOATING遗言（特召怪兽），而是提供资源续航
- 判定：Effect.trigger_condition ∈ {ON_SENT_TO_GY, FLOAT_SENT_TO_GY, AUTO_APPLY_FLAG_THEN_TRIGGER} 且该 Effect 含有 SEARCH / SPECIAL_SUMMON / RECOVER 原子（非自身特召），且不是R5(Handtrap)或R4(EndBoard)
- 典型例子："灰烬龙 落胤龙"效果③（送墓后结束阶段检索/特召「教导」或「阿不思的落胤」）
- GrudgeFloater 的 role_score 基础加成 = 2.5（送墓后补偿资源，降低对手去除你怪兽的意愿）
- 若该遗言效果触发条件为 AUTO_APPLY_FLAG_THEN_TRIGGER（复合延迟触发）→ role_score ×0.8（延迟触发不如即时触发有价值）

**R13: 刻度提供者（Scale Provider）**
- 灵摆怪兽，为灵摆卡组提供合适的灵摆刻度
- 判定：C.card_type == MONSTER 且 C.monster_type == PENDULUM 且 (C.pendulum_scale ≤ 2 或 C.pendulum_scale ≥ 7)
- Scale Provider 的 role_score 基础加成 = 2.5（极端刻度在灵摆卡组中是稀缺资源）；若 ≤1 或 ≥8 → +3.0（最极端刻度，价值最高）
- 若 D 中已有 ≥3 张同侧刻度（低或高）的灵摆卡 → role_score ×0.5（刻度供给已充足）

**R14: 调整提供者（Tuner Provider）**
- 调整怪兽，在同调卡组中作为同调召唤的必要组件
- 判定：C.is_tuner == True 且 C.level 与 D 中非调整怪兽的等级能凑出至少1个合法同调等级
- Tuner Provider 的 role_score 基础加成 = 2.0（同调召唤不可或缺）；若 D 中同调怪兽 ≥ 5 → +0.5（同调密度高时更稀缺）
- 若 D 中调整怪兽 ≥ 5 → role_score ×0.5（调整已充足）

**R15: 堆墓触发件（Mill Trigger）**
- 核心价值在于将卡从卡组送去墓地以触发其他卡的送墓效果，自身即是展开引擎
- 判定：C 的任何 Effect 包含 MILL 原子（source_locations 含 DECK）且该 MILL 可触发 D 中 ≥ 1 张卡的 ON_SENT_TO_GY 或 ON_DESTROYED 效果
- Mill Trigger 的 role_score 基础加成 = 2.5（堆墓是展开的核心引擎，单次堆墓可间接创造多头价值）
- 若该 MILL 效果没有频率限制或为 SOFT_OPT → role_score 额外 +1.0（可反复堆墓）
- 若 D 中 ≥ 3 张卡的送墓触发效果可被此 MILL 触发 → role_score 额外 +1.0（多线触发，引擎价值更高）

**R16: 表示形式干扰件（BattlePositionChanger）**
- 核心价值在于改变场上怪兽的表示形式（攻↔守、以里代攻），干扰对手攻击节奏或暴露对方低DEF怪兽
- 判定：C 的任何 Effect 包含 BATTLE_POSITION_CHANGE 原子（任何子类型）且价值 ≥ 0.8
- BattlePositionChanger 的 role_score 基础加成 = 1.5（辅助性干扰）；若含 TO_DEFENSE_OPPONENT_ALL 全体防御变更 → 2.5
- 若该效果可同时用于攻守双向（既有 TO_DEFENSE 又有 TO_ATTACK）→ role_score 额外 +0.5（战术灵活性）
- 若该效果为 spell_speed ≥ 2（可在对方回合发动）→ role_score 额外 +1.0（即时干扰价值接近手坑）

**R17: 融合召唤即时收益终端（FusionPayout，ISSUE-8修复·新增）**
- 核心价值在于融合召唤成功时一次性赚取大量场面优势（烧血、破坏、检索等），而非作为持续阻抗留在场上
- 判定：C.card_type == MONSTER 且 C.monster_type == FUSION 且 trigger_condition == ON_FUSION_SUMMON 且 该 Effect 同时包含以下至少两类原子：
  - LP_DAMAGE / LP_DAMAGE_EQUAL_TO_ATK（烧血）
  - DESTROY / BANISH / BOUNCE / SEND_TO_GY（去除）
  - SEARCH / DRAW（检索/抽卡）
  - SPECIAL_SUMMON（特召其他怪兽）
  - RECOVER（回收）
  （即：融合召唤时一次性产生多类型价值）
- FusionPayout 的 role_score 基础加成 = 2.0（中盘融合终端的即时价值）。具体值由产出原子总数决定：
  - 2 类产出 → +2.0
  - 3 类产出 → +2.5
  - 4 类以上 → +3.0
- 若融合召唤的触发是"自身约束"（文本含"这张卡融合召唤成功时"，而非任意融合）→ role_score ×0.85（仅自身融合召唤才能触发，不是泛用的融合召唤增益件）
- 区别于 R4 (EndBoard)：FusionPayout 是出场时的一次性即时价值，R4 是留场后持续提供的阻抗。两者可并存（如融合怪兽既有出场效果又有留场效果）
- 区别于 R11 (Beatstick)：FusionPayout 侧重融合召唤时的效果爆发，Beatstick 侧重高ATK站场。若同时满足 → 取两者最高 role_score（非叠加，避免重复计分）
- 典型例子："娱乐伙伴 机炮食尸鬼"（融合召唤时→烧血+破坏+ATK烧血，3类产出→+2.5）
- 典型例子："至爱英雄 火焰翼侠"（融合召唤时→ATK增益+破坏，2类产出→+2.0）

**R18: 链接攀爬中转件（LinkClimber，P22新增）**
- 核心价值在于作为链接召唤的中间跳板——低LINK值的链接怪兽出场后产生去除/检索/回收等即时价值，自身可继续作为高LINK值链接怪兽的素材攀爬
- 判定：C.card_type == MONSTER 且 C.monster_type == LINK 且 C.link_rating ≤ 3 且 满足以下条件之一：
  a. **素材转化+去除**：trigger_condition == ON_LINK_SUMMON 且有 REMOVAL ≥ 1（出场时去除对方场上卡），且素材要求不苛刻（specificity ≥ 0.4）
  b. **素材转化+资源**：trigger_condition == ON_LINK_SUMMON 且有 DRAW / SEARCH / RECOVER ≥ 1（出场时赚资源）
- LinkClimber 的 role_score 基础加成 = 2.0（链接攀爬中转的战术价值）。具体值由素材阀值决定：
  - C.link_rating == 1 → +2.5（最灵活的中转件，仅需1素材即可出场并产生价值，性价比极高）
  - C.link_rating == 2 → +2.0（常见中型中转件，需要2素材，如 Knightmare Phoenix）
  - C.link_rating == 3 → +1.5（较高LINK的中转件，需要3素材，攀爬灵活性下降）
- 若触发条件为"自身约束"（文本含"这张卡连接召唤成功时"）→ role_score ×0.85（仅自身链接召唤触发）
- 若素材要求宽松（任意怪兽×N，specificity ≥ 0.7）→ role_score ×1.1（泛用中转件溢价）
- 区别于 R7 (BoardBreaker)：LinkClimber 侧重"出场后继续作为素材攀爬"的战术角色，而非仅一次去除。若同时满足 R7 → 取两者最高 role_score
- 区别于 R10 (Utility)：LinkClimber 是主动战术节点，Utility 是被动功能件。两者可并存（如 Knightmare Phoenix = R18 + R10）
- 典型例子：
  - Knightmare Phoenix（Link-2，出场破坏1张魔陷+条件抽卡，素材"卡名不同的怪兽2只"）→ R18 + R10
  - 解码语者 扩展（Link-3，可解放自己区域怪兽获效果，素材2+）→ R18
  - 圣光的护封剑灵（Link-1，出场检索，素材"怪兽1只"）→ R18 + R3

**策略权重修饰（R18 LinkClimber，P22新增）**：

| 策略类型 | LinkClimber 权重 |
|---------|-----------------|
| COMBO | ×1.5 |
| CONTROL | ×0.8 |
| AGGRO | ×1.0 |
| BURN | ×0.7 |
| MIDRANGE | ×1.2 |

角色匹配得分：

```
role_score = 0

# === 角色质量评估函数（P20修复） ===
# 当角色计数溢出时，仍保留最低质量保底，防止独特能力被完全忽略
# 每个角色的"溢出"分支不再返回 0，而是返回 quality_bonus（最低 0.15 × base_bonus）

def assess_searcher_quality(C):
    """评估检索件的质量（精确度+自指溢价+范围广度）"""
    quality = 0
    for effect in C.effects:
        for atom in effect.atoms:
            if atom.type in SEARCH subtypes:
                # 精确度贡献：SEARCH_ARCHETYPE=1.8, SEARCH_EXACT_NAME=1.5, SEARCH_BY_MONSTER_CARD_TYPE=1.55, SEARCH_ANY_MONSTER=1.5, SEARCH_RACE=1.3
                precision_score = SEARCH_SUBTYPE_VALUES.get(atom.subtype, 1.0)
                # 自指检索溢价
                self_search_bonus = 0.3 if (atom.subtype == SEARCH_EXACT_NAME and atom.is_self_search) else 0
                # OR产出（可检索A或B）灵活性加成
                or_bonus = 0.2 if len(atom.scopes_groups) > 1 else 0
                quality += precision_score + self_search_bonus + or_bonus
    return quality / max(1, count_searcher_atoms(C))

def assess_endboard_quality(C):
    """评估终端的质量（阻抗覆盖面+原子价值总和）"""
    # counter_coverage 见 §5.5 R4 覆盖面评估
    coverage = calculate_counter_coverage(C)  # 0~5.4
    negation_value = sum(atom.value for atom in C if atom.type in NEGATION subtypes)
    removal_value = sum(atom.value for atom in C if atom.type in REMOVAL subtypes)
    lock_value = sum(atom.value for atom in C if atom.type in LOCK subtypes)
    return (coverage / 5.4) * 3.0 + (negation_value + removal_value + lock_value) * 0.5

def assess_breaker_quality(C):
    """评估解场件的质量（去除原子价值+非取对象+scope广度）"""
    quality = 0
    for atom in C.effects[*].atoms where atom.type in REMOVAL subtypes:
        quality += atom.value
        if not atom.is_targeting: quality += 1.0  # 非取对象加成
        if atom.scopes_groups covers "全部": quality += 0.5  # 全场去除加成
    return quality

# R1~R8 角色匹配（P20修复：溢出分支加入质量保底）
for each role in [Starter, Extender, Searcher, EndBoard, Handtrap, Recovery, BoardBreaker]:
    if C matches role:
        role_count_in_D = count_cards_with_role(D, role)  # 不含 C
        if role_count_in_D == 0:
            role_score += 3.0   # 填补空白
        elif role_count_in_D <= 2:
            role_score += 1.5   # 增强薄弱环节
        elif role_count_in_D <= 5:
            role_score += 0.5   # 常规补充
        else:
            # P20修复：溢出时不再返回0，而是质量保底 + 质量加成
            # 统计 D 中同角色卡的质量中位数
            quality_scores_D = [assess_generic_role_quality(X, role) for X in D if X matches role]
            median_quality = median(quality_scores_D) if quality_scores_D else 0
            C_quality = assess_generic_role_quality(C, role)
            quality_bonus = max(0, C_quality - median_quality) * 0.5
            role_score += max(0.15, quality_bonus)  # 最少15%保底

# R9 Buffer（战力增幅件）角色匹配
if C matches Buffer:
    role_count_in_D = count_cards_with_role(D, Buffer)
    if role_count_in_D == 0:
        role_score += 2.0   # 填补ATK提升空白
    elif role_count_in_D <= 2:
        role_score += 1.0
    elif role_count_in_D <= 5:
        role_score += 0.3
    else:
        role_score += 0.10 * 2.0  # P20修复：溢出时最低10%保底，兼顾同角色质量差异

# R10 Utility（功能性件）角色匹配
if C matches Utility:
    role_count_in_D = count_cards_with_role(D, Utility)
    if role_count_in_D == 0:
        role_score += 1.5   # 提供独特功能性
    elif role_count_in_D <= 3:
        role_score += 0.8
    elif role_count_in_D <= 6:
        role_score += 0.3
    else:
        role_score += 0.10 * 1.5  # P20修复：溢出时最低10%保底

# R11 Beatstick（打手型终端）角色匹配
if C matches Beatstick:
    role_count_in_D = count_cards_with_role(D, Beatstick)
    if role_count_in_D == 0:
        role_score += 2.0   # 场面打手
    elif role_count_in_D <= 2:
        role_score += 1.0
    elif role_count_in_D <= 4:
        role_score += 0.5
    else:
        role_score += 0.10 * 2.0  # P20修复：溢出时最低10%保底
    # 额外：若同时匹配 R9 Buffer → 额外加成
    if C matches Buffer and C.atk >= 3000:
        role_score += 0.5

# R12 GrudgeFloater（遗言型资源补充）角色匹配
if C matches GrudgeFloater:
    role_count_in_D = count_cards_with_role(D, GrudgeFloater)
    if role_count_in_D == 0:
        role_score += 2.5   # 遗言续航填补卡组韧性
    elif role_count_in_D <= 1:
        role_score += 1.5   # 遗言角色通常每卡组1~2个足够
    elif role_count_in_D <= 3:
        role_score += 0.5
    else:
        role_score += 0.10 * 2.5  # P20修复：溢出时最低10%保底

# R13 Scale Provider（刻度提供者）角色匹配
if C matches ScaleProvider:
    role_count_in_D = count_cards_with_role(D, ScaleProvider)
    base_bonus = 3.0 if C.pendulum_scale <= 1 or C.pendulum_scale >= 8 else 2.5
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 2:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# R14 Tuner Provider（调整提供者）角色匹配
if C matches TunerProvider:
    role_count_in_D = count_cards_with_role(D, TunerProvider)
    synchro_count = count_synchro_in_D(D)
    base_bonus = 2.0 + (0.5 if synchro_count >= 5 else 0)
    if role_count_in_D <= 2:
        role_score += base_bonus
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.5
    elif role_count_in_D <= 6:
        role_score += base_bonus * 0.2
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# R15 Mill Trigger（堆墓触发件）角色匹配
if C matches MillTrigger:
    role_count_in_D = count_cards_with_role(D, MillTrigger)
    triggered_cards_in_D = count_cards_triggered_by_mill(D, C)
    base_bonus = 2.5 + (1.0 if triggered_cards_in_D >= 3 else 0)  # 多线触发额外加分
    if role_count_in_D == 0:
        role_score += base_bonus  # 核心引擎，价值最高
    elif role_count_in_D <= 1:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 3:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

if C matches Garnet:
    role_score -= 3.0  # 废件是负资产

# R16 BattlePositionChanger（表示形式干扰件）角色匹配
if C matches BattlePositionChanger:
    role_count_in_D = count_cards_with_role(D, BattlePositionChanger)
    base_bonus = 1.5  # 表示形式变更是辅助性干扰，不如直接去除
    if C 有 TO_DEFENSE_OPPONENT_ALL 原子:
        base_bonus = 2.5  # 群体表示形式变更有战术价值（全体封锁攻击）
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 2:
        role_score += base_bonus * 0.5
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.2
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# R17 FusionPayout（融合召唤即时收益终端）角色匹配（ISSUE-8修复·新增）
if C matches FusionPayout:
    role_count_in_D = count_cards_with_role(D, FusionPayout)
    # 计算产出类别数
    output_categories = count_unique_atom_categories_in_fusion_trigger_effect(C)
    if output_categories >= 4:
        base_bonus = 3.0
    elif output_categories >= 3:
        base_bonus = 2.5
    else:
        base_bonus = 2.0
    # 自身约束折扣
    if C的融合触发效果为"自身约束"（文本含"这张卡融合召唤成功时"）:
        base_bonus *= 0.85
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 2:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# 若 C 同时匹配 R17 FusionPayout 和 R11 Beatstick → 取最大值（非叠加，避免重复计分）
if C matches FusionPayout and C matches Beatstick:
    role_score = max(base_bonus_fusion_payout, base_bonus_beatstick)

# R18 LinkClimber（链接攀爬中转件）角色匹配（P22新增）
if C matches LinkClimber:
    role_count_in_D = count_cards_with_role(D, LinkClimber)
    # 计算基础加成（由link_rating决定）
    if C.link_rating == 1:
        base_bonus = 2.5
    elif C.link_rating == 2:
        base_bonus = 2.0
    else:  # link_rating == 3
        base_bonus = 1.5
    # 自身约束折扣
    if C的链接触发效果为"自身约束"（文本含"这张卡连接召唤成功时"）:
        base_bonus *= 0.85
    # 泛用性溢价
    if C的素材 specificity >= 0.7:  # 任意怪兽素材，泛用中转件
        base_bonus *= 1.1
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 2:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# 若 C 同时匹配 R18 LinkClimber 和 R7 BoardBreaker → 取最大值
if C matches LinkClimber and C matches BoardBreaker:
    role_score = max(base_bonus_linkclimber, base_bonus_breaker)

# R19 TributeFodder（祭品提供件）角色匹配（P24新增·G16）
if C matches TributeFodder:
    role_count_in_D = count_cards_with_role(D, TributeFodder)
    # 计算基础加成（由"可作为N只解放"决定）
    tribute_count = 提取C的TRIBUTE_SUBSTITUTE_DOUBLE原子的倍率（默认2）
    if tribute_count >= 3:
        base_bonus = 2.0
    else:  # 2只
        base_bonus = 1.5
    # 自身特召可用性：若该卡可从手卡自跳（SS_SELF_FROM_HAND）→ 无需消耗通召即可成为祭品
    if C 有效果含 SS_SELF_FROM_HAND 或 SS_SELF_FROM_GY 或 IGNITION_FROM_HAND:
        base_bonus *= 1.5  # 自跳后立即充当祭品，战略价值倍增
    # D中上级怪兽密度：无"被服务对象"则此角色价值缩水
    lv5plus_count = count_monsters_in_D_with_level_ge(D, 5)
    if lv5plus_count < 2:
        base_bonus *= 0.3  # 几乎无人利用此属性
    elif lv5plus_count < 4:
        base_bonus *= 0.7
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 2:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# R20 GenericMaterialFodder（泛用素材件·P37新增·通常怪兽覆盖修复）
# 核心价值在于无特殊效果但等级/种族/属性适合作为 D 中其他怪兽的素材
# 通常怪兽作为专用素材的特殊价值（历史分析注）
if C matches GenericMaterialFodder:
    # 判定条件：
    # 1. C 无任何正面效果原子（或仅 BATTLE_STAT_VALUE）
    # 2. C.card_type == MONSTER
    # 3. C 的等级/种族/属性组合在 D 中有至少 1 张卡可将 C 用作素材
    #    素材类型：同调(非调整)、超量(同等级)、链接(任意)、融合(种族/属性匹配)、仪式(等级合计)
    role_count_in_D = count_cards_with_role(D, GenericMaterialFodder)
    
    # 计算素材适配度
    material_adaptability = 0.0
    for each M in D where M.requires_material(C):
        # M 可以使用 C 作为素材
        if M.material_requirement 含 RACE 约束且 C.race 匹配:
            material_adaptability += 0.3
        elif M.material_requirement 含 ATTRIBUTE 约束且 C.attribute 匹配:
            material_adaptability += 0.3
        elif M.material_requirement 含 LEVEL 约束且 C.level 匹配:
            material_adaptability += 0.3
        elif M.material_requirement 含 ARCHETYPE 约束且 C 的 archetypes 匹配:
            material_adaptability += 0.5
        elif M.material_requirement specificity >= 0.5:  # 宽松素材要求（如"怪兽2只"）
            material_adaptability += 0.2
    
    # 素材适配度转换为角色得分
    base_bonus = min(2.0, material_adaptability * 1.5)
    
    # === P38增强·G3/G4：通常怪兽专用支援卡的分层协同价值 ===
    # 旧版（P37）将所有通常怪兽支援卡压缩为统一0.3溢价（normal_fodder_bonus），
    # 未区分"丢弃通常怪兽抽2"（凡人的施舍）、"通常怪兽加攻"（魔之试炼室）、
    # "只能选通常怪兽为对象"（苦涩的默札）等不同效用级。
    # P38修复：按D中通常怪兽专用支援卡的效用级分层计分。
    if C.monster_type == NORMAL:
        normal_fodder_bonus = 0.0
        for each X in D where X 有"通常怪兽"关键词:
            # 检查 X 的效果文本中"通常怪兽"的出现上下文
            if X 提供"丢弃通常怪兽→抽N张"或"破坏通常怪兽→抽N张":
                normal_fodder_bonus += 0.8  # 高价值：抽滤引擎
            elif X 提供"通常怪兽加攻/效果免疫"或"仅以通常怪兽为对象"（如"魔之试炼室"、"苦涩的默札"）:
                normal_fodder_bonus += 0.5  # 中等价值：战斗/效果增益
            elif X 提供"通常怪兽检索/特召":
                normal_fodder_bonus += 0.6  # 中高价值：专属检索
            elif X 提供"通常怪兽作为素材/祭品时额外收益":
                normal_fodder_bonus += 0.4  # 中等价值：素材收益
            else:
                normal_fodder_bonus += 0.2  # 低价值：泛用"提及通常怪兽"效果
        normal_fodder_bonus = min(2.0, normal_fodder_bonus)  # 上限防止极端卡组中过度加分
        
        # === P38新增·G4：通常怪兽作为"不可替代专用目标"的额外溢价 ===
        # 当 D 中有效果明确要求目标为"通常怪兽"（非泛用素材）时，通常怪兽获得
        # 效果怪兽无法替代的独特目标性——此价值高于泛用素材适配度。
        dedicated_target_bonus = 0.0
        for each X in D where X 有效果含"以通常怪兽为对象"或"选通常怪兽"模式:
            # X 的效果明确锁定通常怪兽为唯一目标——效果怪兽无法满足此条件
            dedicated_target_bonus += 0.7  # 不可替代性溢价
        dedicated_target_bonus = min(1.5, dedicated_target_bonus)
        base_bonus += normal_fodder_bonus + dedicated_target_bonus
    
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 3:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 6:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # 溢出时最低10%保底
    
    # 「逆转之女神」示例：Lv6/战士族/光属性
    # 若 D 中有需要战士族素材的融合怪兽 + 需要光属性素材的仪式怪兽
    # → material_adaptability ≈ 0.6 → base_bonus ≈ 0.9 + normal_fodder(若D有凡人施舍→+0.8) = 1.7
    # "火山鼠"示例：Lv1/FIRE/Pyro/火山字段，若D含「火山」支援卡+"一对一"(Lv1专属)
    # → material_adaptability(FIRE+Pyro+Lv1+火山字段) ≈ 1.4 → base_bonus ≈ 2.1 + normal_fodder + dedicated_target

# === P41-10新增·Token→仪式解放闭环SYN/TO建模 ===
# 灵魂鸟神系列的特有协同：效果生成的衍生物（Lv4×2）恰好满足仪式召唤的等级要求（Lv8）。
# 形成"仪式出场→弹怪→结束阶段回手+生token→下回合用token再次仪式召唤"的封闭循环。
# 此闭环的精确协同价值独立于一般TO的"降低ISD"建模。

if C 有 SS_TOKEN 原子且生成的token有明确level:
    token_level = extract_token_level(C.effect_text)
    token_count = extract_token_count(C.effect_text)
    
    for each ritual in D where ritual.monster_type == RITUAL and ritual.ritual_spell_required:
        required_level_sum = ritual.level
        if token_level * token_count >= required_level_sum:
            closed_loop_bonus = min(1.5, (token_level * token_count) / required_level_sum * 0.8)
            if ritual.name == C.name:
                closed_loop_bonus += 0.5  # 自我闭环额外溢价
            TO_score += closed_loop_bonus * 0.8
            break
    
    for each tribute_monster in D where tribute_monster.level >= 5:
        if token_level * token_count >= tribute_monster.level:
            TO_score += 0.3  # token作为祭品的通用价值
            break
```

**闭环检测的范围**：此检测不仅限于C自身→自身的循环：若C生成的token恰好满足**任何**D中仪式怪兽的解放需求，均产生TO协同分。自我闭环（C→token→C再次出场）的溢价最高（+0.5）。

# === P40-3新增·通常怪兽TI/TO因果匹配补充建模 ===
# R20的分层bonus（G3/G4）已捕获大部分通常怪兽的协同价值，但在特定场景下，
# TI/TO因果图匹配能更精确地反映"支援卡需要通常怪兽"+"通常怪兽需要支援卡"的双向协同：
#
# 场景A：D中有"凡人的施舍"（丢弃通常怪兽→抽2）
#   - Bonus方式：normal_fodder_bonus += 0.8（统一加分）
#   - TI/TO方式：凡人的施舍的cost解析为COST_DISCARD + scope=NORMAL_MONSTER，
#     C（通常怪兽）匹配此scope → TO-score += 凡人的施舍的ICP × cost_linkage_factor(0.4)
#   - TI/TO的优势：能更精确反映"凡人的施舍需要手中有通常怪兽"的概率约束
#
# 场景B：D中有"魔之试炼室"（通常怪兽ATK+700）
#   - Bonus方式：normal_fodder_bonus += 0.5
#   - TI/TO方式：魔之试炼室的产出为ATK_MODIFY + scope=NORMAL_MONSTER，
#     C匹配此scope → TO-score += ATK_MODIFY的ICP × 0.35（增益折扣）
#   - TI/TO的优势：能区分"+700 ATK给2000 ATK怪兽"vs"+700 ATK给500 ATK怪兽"——
#     前者的增益价值更高（从2000→2700跨越多个战破阈值），后者仍低于1200
#
# 场景C：D中有"苦涩的默札"（通常怪兽被破坏→检索同名卡）
#   - Bonus方式：normal_fodder_bonus += 0.6
#   - TI/TO方式：C被破坏→触发苦涩的默札→检索同名C→形成"牺牲→回收→再出场"闭环
#   - 此链条需要C先被破坏（TI维度捕获），闭环价值由因果图搜索（§8）发现
#
# **推荐策略**：框架默认使用R20分层bonus（计算效率高、覆盖广），
# 在以下条件同时满足时可选启用TI/TO补充：(1) D中通常怪兽≤3张（高依赖度），
# (2) D中通常怪兽专用支援卡≥2张（有实质协同网），(3) 启用时会额外触发§8因果图搜索。
# TI/TO补充值与bonus值的最终贡献取max（而非求和），避免重复计数。

# --- 策略权重修饰 ---

| 策略类型 | Starter 权重 | Extender 权重 | EndBoard 权重 | Searcher 权重 | Handtrap 权重 | BoardBreaker 权重 | Beatstick 权重 | GrudgeFloater 权重 | MillTrigger 权重 | FusionPayout 权重 | LinkClimber 权重 | TributeFodder 权重 | GenericMaterialFodder 权重 | **SacrificeOutlet 权重(P52)** |
|---------|-------------|--------------|--------------|-------------|--------------|-----------------|---------------|-------------------|--------------------|--------------------|-------------------|-----------------------------|--------------------------|
| COMBO | ×1.5 | ×1.5 | ×1.2 | ×1.3 | ×0.8 | ×0.7 | ×0.6 | ×0.8 | ×2.0 | ×1.0 | ×1.5 | ×1.8 | ×1.2 | **×1.8** |
| CONTROL | ×1.0 | ×0.8 | ×1.5 | ×1.2 | ×1.5 | ×1.0 | ×1.0 | ×1.2 | ×0.8 | ×0.8 | ×0.8 | ×0.9 | ×0.8 | **×1.5** |
| AGGRO | ×1.2 | ×1.0 | ×1.0 | ×1.0 | ×0.7 | ×1.3 | ×1.8 | ×0.9 | ×0.6 | ×0.9 | ×1.0 | ×1.5 | ×1.3 | **×0.8** |
| BURN | ×0.8 | ×0.5 | ×0.5 | ×1.0 | ×0.5 | ×0.5 | ×0.8 | ×1.0 | ×0.5 | ×2.0 | ×0.7 | ×0.5 | ×0.6 | **×2.0** |
| MIDRANGE | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.5 | ×1.2 | ×1.3 | ×1.1 | **×1.4** |

**策略权重修饰（ScaleProvider、TunerProvider 列）**：

| 策略类型 | ScaleProvider 权重 | TunerProvider 权重 |
|---------|-------------------|-------------------|
| COMBO | ×1.3 | ×1.5 |
| CONTROL | ×0.8 | ×0.8 |
| AGGRO | ×0.6 | ×0.7 |
| BURN | ×0.5 | ×0.5 |
| MIDRANGE | ×1.0 | ×1.0 |

**策略权重修饰（Buffer、Utility、Beatstick、GrudgeFloater 列）**：

| 策略类型 | Buffer 权重 | Utility 权重 | Beatstick 权重 | GrudgeFloater 权重 |
|---------|------------|-------------|---------------|-------------------|
| COMBO | ×0.8 | ×0.6 | ×0.5 | ×0.7 |
| CONTROL | ×1.0 | ×1.0 | ×0.9 | ×1.2 |
| AGGRO | ×1.5 | ×0.8 | ×1.5 | ×0.8 |
| BURN | ×1.2 | ×1.0 | ×0.7 | ×0.8 |
| MIDRANGE | ×1.0 | ×1.0 | ×1.0 | ×1.0 |

**策略权重修饰（MillTrigger、BattlePositionChanger 列）**：

| 策略类型 | MillTrigger 权重 | BattlePositionChanger 权重 |
|---------|-----------------|--------------------------|
| COMBO | ×2.0 | ×0.5 |
| CONTROL | ×0.8 | ×1.3 |
| AGGRO | ×0.6 | ×1.0 |
| BURN | ×0.5 | ×1.0 |
| MIDRANGE | ×1.0 | ×1.0 |

# R21 SacrificeOutlet（永续魔陷牺牲引擎·P52新增·FIX-6）
# 核心价值：以牺牲己方特定卡片类型/位置的卡为cost，通过cost事件触发D中其他卡的正面效果
# 板块轰击者是典型R21卡——effect(LP_DAMAGE 500≈0.18)几乎无价值，真正价值=cost送永续魔陷→触发真龙遗言
if C matches SacrificeOutlet:
    # 判定条件（全部满足）：
    # 1. C有至少1个cost原子（cost_type in CostAtom枚举，已通过主解析器或LegacyFallbackParser识别）
    # 2. 该cost动作产生可触发TI事件（SEND_TO_GY / DESTROY / TRIBUTE / BANISH SELF等）——见§5.2 cost_event_TI_bridge
    # 3. C自身effect产出价值的ICP < 1.0（effect不是主要战略产出来源）
    # 4. D中存在≥2张卡可被cost事件触发（cost→TI链条至少2跳）
    #    检测：遍历D中所有卡的trigger_condition，检查是否有≥2个ON_SENT_TO_GY/ON_DESTROYED等匹配cost事件的正面效果
    
    # 角色价值 = 传导效率
    chain_efficiency = 0.0
    cost_ti_events = get_cost_ti_events(C)  # C的cost动作产生的TI事件列表
    
    for each cost_event in cost_ti_events:
        for each X in D (X ≠ C):
            for each trigger_condition in X.effects[*].trigger_condition:
                if atom_matches_trigger(cost_event, trigger_condition, X):
                    triggered_value = get_effect_value(X, matched_effect)
                    trigger_prob = get_trigger_probability(cost_event, trigger_condition)
                    # 传导效率：cost事件触发X→X产出价值→链式反应
                    chain_efficiency += triggered_value × trigger_prob × 0.35
    
    chain_efficiency = min(3.0, chain_efficiency)  # 上限
    role_count_in_D = count_cards_with_role(D, SacrificeOutlet)
    
    if role_count_in_D == 0:
        role_score += chain_efficiency * 1.0  # 唯一引擎件
    elif role_count_in_D <= 3:
        role_score += chain_efficiency * 0.6
    else:
        role_score += chain_efficiency * 0.3  # 引擎件过多→边际价值递减
    
    # 板块轰击者示例：假设D中有真龙拳士(ON_SENT_TO_GY触发检索，价值≈1.5)和真龙导士(ON_SENT_TO_GY触发破坏，价值≈1.8)
    # → chain_efficiency = (1.5 + 1.8) × 0.35 = 1.155
    # → role_score += 1.155（作为唯一引擎件）

### 5.6 效果驱动的卡名/等级/指名关联协同

**设计原则（P52-TRAIT-FIX）**：trait_synergy 仅从**效果文本**中提取协同信号。字段/种族/属性/等级的标签匹配不蕴含机械交互——共享字段名不保证能配合，共享种族不保证有协同。所有 label-based 项已移除。

```
trait_synergy = 0

# ==================== 逐对 (C, X) 效果驱动 overlap ====================
for each X in D (X ≠ C):
    overlap = 0

    # === 1. 卡名级别协同（NAME_TREATED_AS_SPECIFIC_CARD） ===
    if C.treated_as_name is not None:
        # C 的卡名被当作 treated_as_name → 检查 X 的效果是否涉及此卡名
        if C.treated_as_name in X.desc or X.name == C.treated_as_name:
            overlap += 0.6
        # X 有精确卡名检索 → 能检索 C
        for each effect in X.effects:
            if effect has EXACT_NAME scope and scope.value == C.treated_as_name:
                overlap += 1.2

    # === 2. 等级变更协同（LEVEL_CHANGE_SELF） ===
    if C 有 LEVEL_CHANGE_SELF 原子:
        delta_level = 提取等级变化量
        for each SynchroCard in D where SynchroCard.monster_type == SYNCHRO:
            for each TunerCard in D where TunerCard.is_tuner:
                base_sum = C.level + TunerCard.level
                adjusted_sum = (C.level + delta_level) + TunerCard.level
                if base_sum != target_level and adjusted_sum == target_level:
                    overlap += 0.6  # 关键等级对齐
                elif base_sum == target_level and adjusted_sum == target_level:
                    overlap += 0.2  # 冗余但保留灵活性

    # === 3. 等级变更协同（LEVEL_CHANGE_OTHER） ===
    if C 有 LEVEL_CHANGE_OTHER 原子:
        for each X2 in D (X2 ≠ C):
            if X2.is_tuner or X2.monster_type in {SYNCHRO, XYZ}:
                overlap += 0.3

    trait_synergy += overlap  # 不归一化——效果信号天然稀疏

# ==================== 效果驱动的 bonus ====================

# 1. archetype_synergy_bonus（字段检索/引用检测）
# 【2026-10-02c 用户裁决·已删除】"同系列就加分"被裁决为无效信号——
# 无论 D 中是否有检索/引用该字段的卡，字段归属本身不再产生任何加分；
# 连带 field_cycle_penalty（其作用对象即本 bonus）与 lone_attacker_discount、
# ability_tag_penalty（经核 tuner_overlap/archetype_overlap_total 从未累加，恒为 no-op）
# 一并移除。逻辑本体存于 git 历史。
archetype_synergy_bonus = 0  # 已删除

# 2. trait_scarcity_bonus（素材需求驱动）
# C 的种族/属性/等级组合在 D 中有素材需求 → 独特协同价值
if C.monster_type == NORMAL:
    rarity_count = count_cards_in_cdb(race=C.race, attribute=C.attribute,
                                       level=C.level, card_type=NORMAL)
    trait_scarcity_bonus = {1:1.0, 2-3:0.5, 4-10:0.2}.get(rarity_count, 0.0)
    demand_factor = count_cards_in_D_needing_combo(D, C.race, C.attribute, C.level) / max(len(D), 1)
    trait_synergy += trait_scarcity_bonus × demand_factor

# 3. named_reference_synergy（指名关联图 §5.6.1）
# C 的效果通过 EXACT_NAME scope 或卡名引用指向 D 中其他卡 → 直接指名关联
trait_synergy += named_reference_synergy(C, D)  # 不归一化

# 4. Spirit 矛盾惩罚（出场成本+回手矛盾）
trait_synergy += spirit_penalty  # -0.35 if is_spirit/inferred_spirit
```

**已移除的 label-based 项（P52-TRAIT-FIX）**：
- ~~字段重叠 ×1.0~~——字段标签不保证机械交互
- ~~种族重叠 ×0.5~~——共种族不保证协同
- ~~属性重叠 ×0.5~~——共属性不保证协同
- ~~等级/阶级重叠 ×0.6-0.8~~——共等级不保证协同
- ~~调整兼容性 ×0.5~~——任意调整+非调整都能同调，不代表该特定配对有价值
- ~~指名关联的间接字段扩散 ×0.3~~——字段标签放大无机械依据
- ~~/(D_size-1) 归一化~~——效果信号稀疏，不应被牌组大小稀释

**P51新增·ARCH-5·字段协同不对称性（Synergy Asymmetry）**：

框架原有的trait_synergy对字段内协同采用**对称计算**："C和X属于同一字段→互相加分"，两者的overlap权重相同。但现实中，字段内各卡的功能角色是不对称的——有些卡是"引擎"（支援其他字段卡），有些卡是"终端"（依赖字段引擎才能发挥价值），有些卡（如槌子巨象）是"条件性终端"（需要字段队友在场才能工作）。P51引入**被动依赖因子（passive_dependency_factor）**来区分这两类协同：

```python
def calculate_synergy_asymmetry(C, D):
    """
    对C的trait_synergy应用不对称修正。
    C的角色通过causal_role_detection自动判定。
    """
    causal_role = detect_causal_role(C)
    # 可能的值：PASSIVE_DEPENDENT（被动依赖型）、ACTIVE_SUPPORTER（主动贡献型）、
    #           CONDITIONAL_TERMINAL（条件性终端）、SELF_SUFFICIENT（自足型）、NEUTRAL（中性）
    
    # === 被动依赖型折扣 ===
    if causal_role == PASSIVE_DEPENDENT:
        # C需要字段队友在场才能工作
        # → 高分synergy反而暴露C的高风险依赖性
        # → 折扣trait_synergy（依赖≠优势，是副作用）
        dependency_severity = estimate_dependency_severity(C)
        # dependency_severity：1=轻微（如"有其他怪兽在场+300ATK"），
        #                     2=中度（如"有其他字段卡在场才能攻击"），
        #                     3=重度（如"没有字段队友→完全不能使用"）
        if dependency_severity == 1:
            dependency_discount = 0.85  # 轻微依赖，扣15%
        elif dependency_severity == 2:
            dependency_discount = 0.70  # 中度依赖，扣30%
        else:
            dependency_discount = 0.55  # 重度依赖，扣45%
        
        # 但若D中字段密度高→依赖风险低→折扣减少
        field_density = count_cards_with_archetype(D, C.archetypes[0]) / len(D)
        risk_mitigation = min(0.30, field_density * 0.6)
        dependency_discount += risk_mitigation
        dependency_discount = min(1.0, dependency_discount)
        
        trait_synergy *= dependency_discount
    
    # === 主动贡献型溢价 ===
    elif causal_role == ACTIVE_SUPPORTER:
        # C为字段队友提供出场/检索/保护支援
        # → trait_synergy是"引擎价值"——C让队友更好用
        # → 应获得溢价
        supporter_scope = estimate_supporter_scope(C, D)
        # supporter_scope：C支援了多少张同字段卡
        # 支援1-2张→溢价×1.10（小众支援）
        # 支援3-5张→溢价×1.20（中等引擎）
        # 支援6+张→溢价×1.30（泛用引擎）
        if supporter_scope >= 6:
            trait_synergy *= 1.30
        elif supporter_scope >= 3:
            trait_synergy *= 1.20
        else:
            trait_synergy *= 1.10
    
    # === 条件性终端折扣 ===
    elif causal_role == CONDITIONAL_TERMINAL:
        # C需要条件满足才能发挥完整功能（如槌子巨象）
        # SYN得分需乘以此条件概率
        p_condition_met = estimate_condition_satisfaction(C, D)
        trait_synergy *= (0.5 + 0.5 * p_condition_met)  # 范围0.5~1.0
    
    return trait_synergy


def detect_causal_role(C):
    """
    从C的效果文本和跨效果约束自动判定C在字段体系中的功能角色。
    判定优先级：PASSIVE_DEPENDENT > ACTIVE_SUPPORTER > CONDITIONAL_TERMINAL > SELF_SUFFICIENT > NEUTRAL
    """
    # 检测1：被动依赖型——需要通过条件性自身限制/需要其他怪兽在场
    has_conditional_self_restriction = any(
        eff.trigger_condition == PASSIVE_CONDITIONAL_SELF_RESTRICTION 
        for eff in C.effects
    )
    has_cross_effect_constraints = len(C.cross_effect_constraints) > 0
    has_field_dependency_condition = any(
        "场上有" in eff.condition_text and "张以上" in eff.condition_text
        for eff in C.effects if eff.condition_text
    )
    
    if has_conditional_self_restriction or has_field_dependency_condition:
        return PASSIVE_DEPENDENT
    
    # 检测2：主动贡献型——有支援其他字段卡的效果
    has_search_for_archetype = any(
        atom.type == SEARCH and 
        any(scope.type == ARCHETYPE for group in atom.scopes_groups for scope in group)
        for eff in C.effects for atom in eff.atoms
    )
    has_ss_for_archetype = any(
        atom.type in {SPECIAL_SUMMON, SS_FROM_GY, SS_FROM_DECK} and
        any(scope.type == ARCHETYPE for group in atom.scopes_groups for scope in group)
        for eff in C.effects for atom in eff.atoms
    )
    has_protection_for_archetype = any(
        atom.type == PROTECTION and
        any(scope.type == ARCHETYPE for group in atom.scopes_groups for scope in group)
        for eff in C.effects for atom in eff.atoms
    )
    
    if has_search_for_archetype or has_ss_for_archetype or has_protection_for_archetype:
        return ACTIVE_SUPPORTER
    
    # 检测3：条件性终端——有CONDITIONAL_NORMAL_SUMMON_MODIFICATION
    has_conditional_summon = any(
        eff.trigger_condition == CONDITIONAL_NORMAL_SUMMON_MODIFICATION
        for eff in C.effects
    )
    if has_conditional_summon:
        return CONDITIONAL_TERMINAL
    
    # 检测4：自足型——有self_enabling_chain_bonus
    if hasattr(C, 'self_enabling_chain_bonus') and C.self_enabling_chain_bonus > 0:
        return SELF_SUFFICIENT
    
    return NEUTRAL


def estimate_dependency_severity(C):
    """
    估算C对字段队友的依赖程度。
    """
    severity = 0
    
    for eff in C.effects:
        if eff.trigger_condition == PASSIVE_CONDITIONAL_SELF_RESTRICTION:
            if "不能攻击" in eff.effect_text:
                severity += 1.5  # 核心功能（攻击）受限制
            if "不能发动" in eff.effect_text:
                severity += 2.0  # 极度严重——效果怪兽不能发动效果
        if eff.trigger_condition == CONDITIONAL_NORMAL_SUMMON_MODIFICATION:
            severity += 0.5  # 出场条件依赖，中低严重度（至少还能通常召唤）
    
    # 检查跨效果约束
    for constraint in getattr(C, 'cross_effect_constraints', []):
        if constraint.constraint_type == ATTACK_BLOCKED:
            severity += 1.0  # 攻击触发效果也被封锁
        if constraint.constraint_type == ACTIVATION_BLOCKED:
            severity += 1.5
    
    return min(3.0, severity)
```

**槌子巨象示例应用**：
```
causal_role = CONDITIONAL_TERMINAL（有条件性通常召唤减免+条件性自身攻击限制）
→ 同时满足了PASSIVE_DEPENDENT的条件（有条件性自身限制）→ 先判定为PASSIVE_DEPENDENT
→ dependency_severity = 1.5（不能攻击）+ 0.5（条件性出场）= 2.0 → 中度依赖
→ dependency_discount = 0.70（扣30%）
→ 但在纯EM卡组中field_density=0.375 → risk_mitigation=min(0.30, 0.375×0.6)=0.225
→ dependency_discount = 0.70 + 0.225 = 0.925
→ trait_synergy最终×0.925（而非×1.0的对称计算）

→ 解读：在纯EM卡组中，槌子巨象的字段协同仍有约92.5%的价值
→ 但在非EM卡组中field_density=0.0 → dependency_discount=0.70→trait_synergy×0.70
→ 自然反映"此卡在EM卡组中比在非EM卡组中更有价值"的差异
```

**设计原则（P51-ARCH-5）**：
- 对称协同假设"A与B同字段→互相利好"在现实卡牌设计中并不总是成立
- 引擎卡（如字段检索卡）的价值应**溢于**终端卡（如需要队友才能出场的大怪）
- 被动依赖不是优势——它暴露了卡的结构性弱点，应在SYN中打折而非加分
- 条件概率作为SYN的调节器——条件越易满足，依赖风险越低，折扣越轻

**能力标签有效性检测（Ability Tag Contradiction Detection，P17修复）**：

当一张卡的能力标签（is_tuner / is_gemini / is_spirit / is_flip / is_toon / is_union）的正常使用前提与该卡的出场条件存在逻辑矛盾时，该能力标签的协同贡献应打折：

```
ability_tag_contradiction_penalty = 1.0  # 默认无惩罚
for each ability_tag in [is_tuner, is_gemini, is_spirit, is_flip, ...]:
    if ability_tag == True:
        # 检查该能力标签的核心功能是否与出场条件矛盾
        contradiction_detected = False
        
        # 矛盾类型1：Tuner 但无法参与第一次同调
        if is_tuner and C的出场条件依赖"同调召唤成功":
            # 该Tuner需要先有一次同调成功才能出场 → 无法担任第一个同调素材
            # 在依赖同调启动的卡组中，此Tuner的实际协同价值减半
            contradiction_detected = True
            penalty_factor = 0.5
        
        # 矛盾类型2：Spirit（回合结束回手）但自身出场依赖场上条件
        if (is_spirit or inferred_spirit) and C的出场依赖场上条件:
            # Spirit 的回合结束回手意味着它在场上只停留1回合，出场成本高的Spirit价值很低
            contradiction_detected = True
            penalty_factor = 0.6
        
        # P41-12新增·矛盾类型2b：Spirit-like仪式怪兽的特殊矛盾
        # 仪式Spirit怪兽（如灵魂鸟神系列）有双重矛盾：
        # (a) 出场成本高（需要仪式魔法+解放素材，ISD≈5~7）
        # (b) 结束阶段回手（在场时间≤1回合）
        # 两者叠加使性价比极低，矛盾比纯Spirit更严重
        if inferred_spirit and C.monster_type == RITUAL:
            if not contradiction_detected:
                contradiction_detected = True
            penalty_factor = min(penalty_factor, 0.45)  # 比纯Spirit的0.6更严厉
            # 但若C有死后遗产（如token/墓地效果）来弥补短命损失→部分豁免
            has_post_departure_compensation = any(
                effect.atoms 含 SS_TOKEN 
                or effect.trigger_condition in [ON_DESTROYED, ON_SENT_TO_GY, ON_BANISHED]
                for effect in C.effects
            )
            if has_post_departure_compensation:
                penalty_factor = 0.55  # 有死后遗产→惩罚部分缓解
        
        # 矛盾类型3：二重怪兽但出场条件苛刻
        if is_gemini and C.ISD < 4.0:
            # 二重怪兽需要再次通常召唤才能获得效果，出场困难+二次投资=性价比极低
            contradiction_detected = True
            penalty_factor = 0.7
        
        # 矛盾类型4：同盟怪兽但自身不能通常召唤
        if is_union and C有"不能通常召唤"约束:
            # 同盟怪兽核心功能是装备给其他怪兽，但若自身无法通常召唤出场，装备路径受阻
            contradiction_detected = True
            penalty_factor = 0.6
        
        if contradiction_detected:
            ability_tag_contradiction_penalty = min(ability_tag_contradiction_penalty, penalty_factor)
            # 在 trait_synergy 中，将因此能力标签产生的 overlap 贡献打折
            # 打折前先记录：is_tuner 对 overlap 的贡献（同调兼容 +0.5）→ 打折后 +0.25

# 应用矛盾惩罚
if ability_tag_contradiction_penalty < 1.0:
    # 仅对受矛盾影响的能力标签相关协同分打折
    # 字段/种族/属性/等级协同分不受影响
    trait_synergy_ability_part = 计算C的能力标签对trait_synergy的贡献部分
    trait_synergy = trait_synergy_ability_part × ability_tag_contradiction_penalty + (trait_synergy原值 - trait_synergy_ability_part)
```

**矛盾检测实现细节**：
- "出场条件依赖同调召唤成功"的判断：检查 C 的效果文本是否同时含"不能通常召唤"和"同调召唤成功时"。若 is_tuner=True 且出场条件为 ON_SYNCHRO_SUMMON 触发 → 矛盾成立
- "出场依赖场上条件"的判断：C 的 ISD < 5.0（出场困难）→ Spirit 的短续航加剧此问题
- 此检测不依赖 D 数据（纯卡片自身矛盾），在单卡分析阶段即可完成

**字段内循环依赖检测（Field Cycle Dependency Detection，P17修复）**：

当 C 的出场依赖事件触发（如 ON_SYNCHRO_SUMMON），且 D 中同字段的其他卡（检索卡、支援卡）的发动条件也需要同一事件先发生，则形成循环依赖死锁。此检测扩展现有的 SEARCH_ACC 链路可行性检查到 SYN 维度：

```python
# 字段内循环依赖惩罚
field_cycle_penalty = 1.0  # 默认无惩罚

for each arch in C.archetypes:
    # 扫描 D 中同字段的其他卡
    same_arch_cards = [X for X in D if arch in X.archetypes and X != C]
    
    # 检查这些卡的发动/出场是否也依赖同一事件
    dependent_cards = []
    for X in same_arch_cards:
        for each effect in X.effects:
            if effect.trigger_condition == C的触发条件类型（如 ON_SYNCHRO_SUMMON）:
                # X 也依赖同调召唤成功才能使用
                dependent_cards.append(X)
            elif effect.trigger_condition 需要 C 先出场（如 ON_SPECIAL_SUMMON 且 scope 匹配 C）:
                # X 的发动需要 C 先出场 → 但 C 也需要同调召唤先成功 → 两级依赖
                dependent_cards.append(X)
    
    if len(dependent_cards) > 0:
        # 检查 D 中是否有独立于此循环之外的启动件
        # 独立启动件 = 能独立进行同调召唤的卡（非此字段、不依赖同调召唤成功事件）
        independent_starters = [X for X in D if 
            X != C and X not in same_arch_cards and
            (X 能进行同调召唤 or X 有 SS_FROM_DECK or X 有 SEARCH_DECK) and
            # X 的发动不依赖同调召唤成功
            not any(e.trigger_condition == ON_SYNCHRO_SUMMON for e in X.effects)
        ]
        
        if len(independent_starters) == 0:
            # 死锁：无独立启动件 → 整个字段依赖链不可用
            field_cycle_penalty = min(field_cycle_penalty, 0.3)
            # 受影响的 trait_synergy 部分打折至 30%
        elif len(independent_starters) < 3:
            # 半死锁：只有少量启动件 → 链路易断
            field_cycle_penalty = min(field_cycle_penalty, 0.7)

# 应用循环依赖惩罚到 trait_synergy 中同字段相关部分
trait_synergy_arch_part = 计算 C.archetypes 对应的 overlap 贡献
trait_synergy = trait_synergy_arch_part * field_cycle_penalty + (trait_synergy原值 - trait_synergy_arch_part)
```

**示例：同调磁铁头 + 同调字段检索卡**：
- C = 同调磁铁头（需要同调召唤成功才能出场）
- X = 同调字段检索卡（假设也有 ON_SYNCHRO_SUMMON 触发检索）
- 两者都需要同调召唤成功 → 但谁是第一次同调？
- 若 D 中没有能独立进行同调召唤的启动件（如不需要同调召唤就能进行同调的卡）→ 循环死锁
- field_cycle_penalty = 0.3 → 同调字段内 trait_synergy 打折至 30%

---

**P50-FIX-3·field_slot_conflict_discount（字段互斥对trait_synergy的负向修正）**：

当Card.field_slot_limits非空时（字段存在数量锁），同字段卡之间的trait_synergy不能线性加和——因为共字段怪兽彼此竞争同一出场槽位，投入越多冲突越严重，边际协同递减：

```
# === P50-FIX-3 field_slot_conflict_discount ===
if C.field_slot_limits is not empty:
    for each (arch, limit) in C.field_slot_limits.items():
        # 对D中每张同字段卡X，其overlap贡献乘以冲突折扣
        # limit=1（只能有1只在场）→冲突最严重→折扣最大
        # limit=2 →中等冲突→折扣中等
        # limit≥3 →轻微冲突→折扣最小
        if limit == 1:
            conflict_discount = 0.40  # 最严重：同字段卡几乎互斥
        elif limit == 2:
            conflict_discount = 0.60
        elif limit == 3:
            conflict_discount = 0.75
        else:
            conflict_discount = 0.85
        
        # 在trait_synergy循环中对同字段overlap应用折扣
        # for each X in D where arch in X.archetypes and X != C:
        #    原overlap += 1.0（旧版行为—线性加和）
        #    → overlap += 1.0 × conflict_discount（新版—冲突折扣）
```

**P50-FIX-6·lone_attacker_discount（ATK价值的上下文折扣）**：
当C有NEGATIVE_AURA限制其他怪兽攻击时（如"其他的自己怪兽不能攻击宣言"），C的ATK从"额外打点"变为"唯一打点"——你在场时牺牲了其他怪兽的战斗输出。在OBB和SYN中，ATK的"多怪兽压制"价值需要折扣：
```
# === P50-FIX-6 lone_attacker_discount ===
has_attack_restriction_aura = any(
    effect.trigger_condition == PASSIVE and 
    any(atom.type == NEGATIVE_AURA and atom.aura_type == CANNOT_ATTACK for atom in effect.atoms)
    for effect in C.effects
)
if has_attack_restriction_aura:
    # C在场时其他己方怪兽不能攻击→C的4000ATK从"额外打点"变为"唯一打点"
    # 此转变削弱了ATK在OBB中的"多怪兽协同压制"价值
    # 但C自身4000ATK作为"独打手"仍有效——折扣仅针对"多怪兽"维度
    lone_attacker_discount = 0.75  # ATK的OBB贡献打75折
    # 若C的ATK≥3000（本身即可独立作为终端），折扣减轻
    if C.atk and C.atk >= 3000:
        lone_attacker_discount = 0.85  # 高ATK独打手仍有足够压制力
    elif C.atk and C.atk >= 2500:
        lone_attacker_discount = 0.80
    # 此折扣应用于OBB（§6.2）中ATK战斗去除贡献和SYN（§5.6）中ATK协同贡献
```

#### 5.6.1 指名关联参考图（Named Reference Graph·P23新增·G6）

框架的字段体系仅依赖 setcode 映射，但大量卡通过效果文本中的精确卡名（而非字段）与其他卡建立关联（如"白色少女"↔"青眼白龙"↔"真正之光"）。这些"软字段"关联在 setcode=0 时完全不可见，导致 SYN 维度系统性低估。

**构建方法**：

```python
# 在解析完 D 中所有卡的 Effect 后，建立 reference_graph
reference_graph = DirectedGraph()

for each card A in D:
    for each effect in A.effects:
        for each atom in effect.atoms:
            # 1. TO 方向：A 的效果中出现的精确卡名
            if atom.type in {SEARCH, SPECIAL_SUMMON, RECOVER, PLACE, MILL}:
                for each scope_group in atom.scopes_groups:
                    for each scope in scope_group.scopes:
                        if scope.type == EXACT_NAME:
                            target_name = scope.value
                            if target_name != A.name:  # 排除自指
                                reference_graph.add_edge(A, target_name, edge_type="TO", weight=1.0)
            
            # 2. TI 方向：A 的触发条件中出现的精确卡名
            if A.effect.trigger_constraint == SELF_SPECIAL_SUMMONS_EXACT_NAME_CONSTRAINT:
                target_name = extract_exact_name_from_constraint(A)
                reference_graph.add_edge(A, target_name, edge_type="TI", weight=0.8)

# 3. 补充：扫描 full_text 中所有「」包围的卡名（含条件子句和费用子句中的引用）
for each card A in D:
    for each quoted_name in re.findall(r'「([^」]+)」', A.desc):
        if quoted_name != A.name and quoted_name not in A.ritual_spell_required:
            # 确认不是仪式魔法名（仪式魔法是资源手段，非协同关联）
            if not (A.monster_type == RITUAL and quoted_name 出现在"降临"之前):
                reference_graph.add_edge(A, quoted_name, edge_type="NAMED_REF", weight=0.6)
```

**参考图在 SYN 中的应用**：

```python
# 1. trait_synergy 增强：若 A→B 有边，且 B 属于某字段 arch_B，则 A 获得间接字段协同
named_reference_synergy = 0
for each edge (A → target_name) in reference_graph:
    target_card = find_card_by_name(D, target_name)
    if target_card is not None:
        # A 与 target_card 有指名关联 → 两者产生协同
        named_reference_synergy += edge.weight × 0.5
        
        # A 间接获得 target_card 所属字段的协同通路
        for each arch in target_card.archetypes:
            for each X in D where arch in X.archetypes and X != A:
                named_reference_synergy += edge.weight × 0.3  # 间接字段协同

# 2. SEARCH_ACC 增强：若卡 C 能检索卡 A，且 A→B 有边，则 B 间接获得检索可达性
#    **2026-10-02 退役**：该伪代码对"后评分的卡"写入状态，语义天然依赖评分顺序，
#    无法确定性实现。代码中该块在单次评分路径下从未生效（ACC 先于 SYN，引用图
#    尚未填充），仅在 GA 复用卡对象时以逐代累积的形式"生效"——即适应度漂移 bug。
#    已从 scoring/acc/_search_main.py 移除，indirect_searchability 字段随之休眠。
#    SEARCH_ACC 的间接检索如需重启，应改为每轮评分前的只读预计算（预计算 map），
#    并先过 score_regression.py diff 验证。
for each searcher in D:
    if searcher 能检索 C:
        for each edge (C → target_name) in reference_graph:
            target_card = find_card_by_name(D, target_name)
            if target_card is not None:
                target_card.indirect_searchability += 0.5  # 间接检索增益【已退役】

# 3. COND 修正：若 C 的出场/发动依赖卡 B，且 B 可出性高 → C 的 COND 扣分减轻
#    2026-10-02 注：代码实现为 base = min(10.0, base + 0.5)（scoring/acc/_cond_main.py），
#    COND_penalty_relief 字段写入已删除（全库无读取方，死写入）。
for each edge (C → target_name) in reference_graph where edge.edge_type == "TI":
    target_card = find_card_by_name(D, target_name)
    if target_card is not None and target_card.ISD >= 7.0:
        # B 容易出场 → C 的触发条件更易满足
        C.COND_penalty_relief += 0.5  # 减轻 COND 扣分

trait_synergy += named_reference_synergy / max(len(D) - 1, 1)
```

**与 setcode 体系的关系**：
- setcode 映射（strings.conf）仍然是字段协同的**权威来源**
- reference_graph 是**补充机制**，仅覆盖 setcode=0 或跨字段的精确卡名关联
- 两者不冲突：同字段的卡同时有 setcode 和 reference_graph 边时，不重复计分
- reference_graph 的权重（0.5~0.8）低于 setcode 字段协同（1.0），反映"指名关联"不如"字段归属"稳定

**典型示例**：
- 白色少女 → "青眼白龙"（TO:SS_FROM_GY, NAMED_REF） → 青眼白龙有字段"青眼"（查 setcode）→ 白色少女间接获得"青眼"字段协同
- 白色少女 → "真正之光"（TO:PLACE, NAMED_REF） → 真正之光可能无字段归属（setcode=0），但指名关联使白色少女与真正之光之间产生双向协同
- 黑魔术师体系：多张卡指名"黑魔术师"，reference_graph 自动发现所有指向该卡名的卡并建立协同网络

---

### 5.7 SYN 聚合公式

> **【2026-10-02 整理包标注】**SYN 全部调参常数（聚合权重、sigmoid 归一化参数、人均化
> ×8/封顶15、各组件内权重与分档）已集中至 `scorer/scoring/syn/_weights.py`，每条附出处
> 与理由；调参改那里，不改组件文件。"卡组内排除 C"的遍历惯用法收拢为 `_iter.py` 的
> `iter_others / iter_other_groups / iter_other_groups_full`。数值与本节描述一一对应，零行为变更。

```
# P54-FIX: TI 改用全局 sigmoid 归一化（替换组内 min-max）
# 理由：组内 min-max 在卡组有 TI outlier 时系统性压缩其他所有卡的 TI_norm。
# 实测：能玩 raw TI avg=1.14 > 垃圾 0.90，但归一化后 0.58 < 1.21（反转）。
# sigmoid 使用全卡池校准的固定参数，使 TI_norm 成为绝对值，不受组内 outlier 影响。
# 参数校准：2000 卡样本，TI_raw 全局分布 p50=0.57, p75=1.42, p90=2.65, p95=3.18, p99=4.50。
TI_norm = sigmoid_normalize_ti(TI_score)   # = 3 / (1 + exp(-1.5 * (TI_raw - 1.5)))
                                            # 典型映射: 0→0.29, 1.0→0.97, 2.0→2.03, 3.0→2.71, 5.0→2.98
TO_norm = sigmoid_normalize_to(TO_score)   # = 3 / (1 + exp(-0.6 * (TO_raw - 3.5)))
                                            # 典型映射: 0→0.33, 2.0→0.87, 3.5→1.50, 5.0→2.13, 7.0→2.67
# NS 保留 min-max（分布双峰不适用 sigmoid）。
# 2026-10-02 方案A修正（_normalize_ns）：原 normalize_to_range(ns, 他人NS列表) 有三处退化——
#   ① 参照系排除 C 自身：C 为唯一最大者时归一化无界超出 3（扣分超 −3，实测禁忌的一滴
#      被多扣 0.8 SYN），C 低于他人最小值时结果为负（减负数＝倒加分）；
#   ② 结果无 clamp；
#   ③ 他人 NS 全相等时 C 统一吃中值 1.5（全卡组零冲突也被罚）。
# 修正后：参照系含 C 自身（all_NS_scores_in_D 含 NS_score(C)），结果 clamp [0,3]，
#   全零冲突→0 惩罚（同质非零冲突维持中值 1.5）。
NS_norm = _normalize_ns(NS_score, all_NS_scores_in_D_含自身)  # = clamp(minmax, 0, 3)，全零→0

# P28新增·ISSUE-5修复：链接箭头自我利用自协同 bonus
# 若 C 是链接怪兽且有 link_arrows，且 C 的某个 Effect 使用了 SPATIAL=LINKED_ZONE
# → 该效果利用了 C 自己创造的链接区域，形成"自协同"（self synergy）
self_link_zone_synergy = 0
if C.monster_type == LINK and C.link_arrows:
    for each effect in C.effects:
        for each atom in effect.atoms:
            if atom.scope_conditions 含 SPATIAL=LINKED_ZONE:
                # C 的链接箭头创造的空间被 C 自身的效果利用
                # 自协同值 = 链接箭头数量归一化（箭头越多，创造的空间越多，自利用价值越高）
                arrow_count = popcount(C.link_arrows)
                self_link_zone_synergy += 0.2 × min(arrow_count / 3.0, 1.0)
                # 上限 0.2（每效果最多 +0.2，避免多效果重复叠加过高）

SYN = clamp(
    5
    + TI_norm + TO_norm - NS_norm
    + role_score × 0.3
    + trait_synergy × 2
    + self_link_zone_synergy
    , 0, 10
)

# ===== P58-1（定案）：聚合层最终 sigmoid 重标定 =====
# 代码实现另附加变更日志已文档化的扩展项：cost_bonus（P45-DIV-2/P52-ARCH-2）、
# pendulum_scale_bonus（P57-FIX-6）、meta_synergy_bonus（§5.10，集成权重 ×1.0，P58-1 定案见 §5.10）。
# 2026-08-14 移除：chain_bonus（=loop_bonus，§5.9）与 combo_bonus（补充3.4）不再进 SYN——
# combo 路径搜索是 TI/TO/trait 成对协同的传递闭包重导出（冗余），链闭环检测一并退出（见 decisions.md）。
# 聚合末尾套用最终 sigmoid：syn = 10 / (1 + exp(-0.5 × (raw_syn - 1.0)))，作为 0~10 分尺度的
# 非线性重标定（防止 raw 常超 10 被 clamp 饱和、丧失区分度）。注意 raw_syn 为**未加 +5 基线**
# 的聚合和（TI_norm+TO_norm-NS_norm+role_score×0.3+trait_synergy×2+self_link_zone_synergy，
# 代码实测分布 p50≈0.97）；sigmoid 中点 mid=1.0 使典型卡（raw≈1.0）映射到 5.0，复现上文 §5.7
# 正文公式「5 +」的设计基线（正文的 +5 是理论基线，非代码实际加数）。代码 `_orchestrator.py`
# `_sigmoid_scale` 即此实现。此为框架正文原先无定义的代码先行项，P58-1 定案为文档化重标定（保留）。
# TI/TO 系数必须为 1.0（无 ×2.5 依据）。
```

---

### 5.8（本编号预留，无内容）

### 5.9 资源循环闭合环检测（Closed-Loop Engine Detection·P54新增·P56增强·ARCH-2/FIX-3）

> **设计目的**：框架的SYN维度（§5.1~§5.6）将协同价值建模为成对（pairwise）关系——TI（C的产出触发X）和TO（C被D中其他卡支援）。这种方法对于线性展开型卡组（A检索B、B检索C的简单链）足够，但对于存在"A→B→C→A"闭合循环的资源引擎卡组会系统性低估总协同价值。闭合循环产生"涌现价值"（emergent value）——3张卡协同产生的价值 > A-B协同 + B-C协同 + A-C协同。本节新增闭环检测机制，对检测到的闭合环赋予额外的loop_bonus。

> **P56新增·FIX-3·跨卡片类型闭环检测增强**：P54-ARCH-2的闭环检测器在因果图构建时主要搜索怪兽→怪兽间的TI/TO因果链，对"怪兽→魔法卡→怪兽"这种跨卡片类型的资源闭环检测灵敏度不足。增强：(a) 在构建因果图时，将魔法卡（使用后进墓地的通常/速攻/仪式/永续/装备/场地魔法）和陷阱卡（使用后进墓地的通常/永续/反击陷阱）也纳入TI/TO节点——魔法/陷阱卡的使用与消耗同样产生事件（SPELL_ACTIVATED_IN_GY, TRAP_ACTIVATED_IN_GY），可作为D中怪兽的ON_*触发条件的目标；(b) 新增魔陷→怪兽的回收路径检测——若C的effect含RETURN_TO_DECK（source_location=GY, scope=EXACT_NAME+SPELL），则C能将指定魔法卡从墓地回收→形成"魔法卡进墓地→C回收魔法卡→再次使用魔法卡→魔法卡再进墓地"的跨类型闭环；(c) loop_edge类型从仅TI_MONSTER→MONSTER扩展为4种类型：TI_MONSTER→MONSTER | TI_MONSTER→SPELL | TI_SPELL→MONSTER | TI_SPELL→SPELL。检测到跨类型闭环时→若环含≥1条跨类型边→赋予cross_type_loop_bonus=loop_base_value×0.10（跨类型环路的涌现价值略低但不可忽略，因为魔法卡通常是"消耗品"而非"可循环资源"）。马格努姆示例："融合"（魔法卡）→融合召唤→"融合"进墓地→马格努姆效果①回收→"融合"再次可用→形成怪兽↔魔法卡闭环。

#### 5.9.1 闭环定义

```python
@dataclass
class ClosedLoop:
    """
    闭合资源循环的定义。
    满足以下条件的3+张卡构成一个闭合环：
    1. 环长≥3张不同的卡
    2. 每步的TI匹配概率>0（A的产出事件可触发B的触发条件）
    3. 环路的"资源守恒性"≥0.5（产出≥消耗，环可持续运转）
    """
    cards: List[Card]           # 环中卡片列表（有序，A→B→C→...→A）
    edges: List[LoopEdge]       # 环中每条边的TI/TO匹配信息
    loop_length: int             # 环长
    total_loop_value: float      # 环中所有卡效果价值的加权和
    resource_conservation: float  # 资源守恒性 ∈ [0,1]
    loop_stability: float        # 环的鲁棒性（对手可干扰哪些节点？）
    is_closed: bool              # True=环完全闭合（最后一步回到第一步的资源状态）
```

#### 5.9.2 闭环检测算法

```python
def detect_closed_loops(D):
    """
    在D的因果图（§8.1）中检测所有闭合环。

    方法：对每张卡A，从A出发在TI因果图中做BFS，检查是否存在
    路径A → B₁ → B₂ → ... → Bₙ → A（回到A，且A的资源状态可恢复）。

    环的"可恢复性"要求：
    - 若A从墓地除外→链接回收→回卡组→再送墓→再除外，则A的初始状态（墓地）
      可通过环恢复→环闭合
    - 若A被cost除外且无回收路径回到可用状态，则环不闭合
    """
    loops = []

    for each card A in D:
        # 从A出发，搜索所有以A为起点的因果路径
        for each resource_state of A (e.g., A_IN_GY, A_IN_BANISH, A_IN_HAND):
            paths = bfs_causal_paths(A, resource_state, D, max_depth=6)
            for path in paths:
                if path.last_card == A and len(path) >= 3:
                    # 检查环的闭合性：最后一步是否让A回到初始资源状态
                    if restores_resource_state(path, initial_state):
                        loop = build_closed_loop(path)
                        loops.append(loop)

    return deduplicate_loops(loops)  # 去除循环排列的重复项

def bfs_causal_paths(start_card, start_state, D, max_depth):
    """
    从start_card在start_state下出发，使用BFS搜索所有因果路径。
    每一步：card_i的effect产出事件 → 触发card_j的trigger_condition →
    card_j的effect产出下一个事件 → ...
    """
    # 使用TI匹配表（§5.2 atom_matches_trigger）判断卡间因果
    queue = [(start_card, start_state, [])]
    all_paths = []

    while queue:
        card, state, path = queue.pop(0)
        if len(path) >= max_depth:
            continue

        # 搜索D中所有可被card的事件触发的卡
        for other_card in D:
            if other_card == card and len(path) > 0:
                continue  # 不回访（除了检测环闭合时）

            for effect in card.effects:
                # 检查effect的产出事件是否可触发other_card
                for atom in effect.atoms:
                    ti_match = check_ti_match(atom, other_card)
                    if ti_match and ti_match.probability > 0:
                        new_path = path + [(card, other_card, ti_match)]
                        if other_card == start_card:
                            all_paths.append(new_path)  # 找到环
                        else:
                            queue.append((other_card, get_new_state(other_card, ti_match), new_path))

    return all_paths
```

#### 5.9.3 闭环价值计算

```python
def calculate_loop_bonus(loop, D):
    """
    计算检测到的闭合循环的额外协同价值。

    环的涌现价值来自三个方面：
    (1) 位置溢价（position premium）：每张卡在闭环中的"不可替代性"
    (2) 闭合溢价（closure premium）：闭环带来的"无限资源"特性
    (3) 稳定性溢价（stability premium）：环对中断的鲁棒性
    """
    # 1. 环的基础价值 = 环中所有卡的ICP加权和
    loop_base_value = sum(card.ICP for card in loop.cards) / loop.loop_length

    # 2. 位置溢价：每张卡在环中的贡献 = 该卡产生的TI价值/环总TI价值
    position_bonus = 0.0
    for card in loop.cards:
        card_ti_contribution = calculate_card_ti_in_loop(card, loop)
        position_bonus += card_ti_contribution * 0.3  # 位置溢价系数

    # 3. 闭合溢价：环闭合带来的"无限资源"涌现
    #    （如自奏圣乐的墓地除外→回收→再送墓→再除外，形成永不枯竭的资源循环）
    if loop.resource_conservation >= 0.7:  # 高度资源守恒
        closure_premium = loop_base_value * 0.15  # 闭合溢价
    elif loop.resource_conservation >= 0.5:
        closure_premium = loop_base_value * 0.08
    else:
        closure_premium = 0.0

    # 4. 稳定性溢价：环的鲁棒性
    #    loop_stability = 1 - 对手能打断环的概率
    #    对手能打断环 = 在对手回合有一个可被去除的薄弱节点
    stability_premium = loop.loop_stability * loop_base_value * 0.05

    # 5. 总loop bonus
    loop_bonus = position_bonus + closure_premium + stability_premium

    # 6. 归一化到大卡组
    loop_bonus /= max(len(D), 1)

    return loop_bonus

def calculate_card_ti_in_loop(card, loop):
    """计算某张卡在闭环中的TI贡献份额"""
    # card的产出事件对loop中下一步的触发价值
    next_card = loop.cards[(loop.cards.index(card) + 1) % loop.loop_length]
    ti_value = calculate_pairwise_ti(card, next_card)
    # 归一化：card的TI贡献/环中所有TI的总和
    total_ti = sum(calculate_pairwise_ti(c1, c2) for c1, c2 in zip(loop.cards, loop.cards[1:] + loop.cards[:1]))
    return ti_value / max(total_ti, 0.01)
```

#### 5.9.4 自奏圣乐闭环示例

以自奏圣乐系列典型闭环为示例：

```
闭环：嬉游曲恶魔(A) → 伽拉忒亚(B) → 朗吉尔苏(C) → 嬉游曲恶魔(A)

步骤详解：
A(嬉游曲恶魔·墓地): COST_BANISH_SELF_FROM_GY → 从卡组特召卡农曲大炮
    → 产生TI事件：自身除外(EVENT_BANISH) + 特召(EVENT_SS)
    → 触发B(伽拉忒亚)的什么？
    → 实际上A的特召为B提供了链接素材（A+特召的卡农曲大炮→链接召唤B）
    → 这是"素材供给"路径（TO匹配，非TI触发）

B(伽拉忒亚·场上): 效果②以除外区机械族为对象回卡组
    → 选择目标：被除外的A（嬉游曲恶魔）
    → 产生TI事件：卡回卡组(EVENT_RETURN_TO_DECK) + 触发A回到可再次利用状态
    → A已回到主卡组，可通过其他手段（吉尔苏/主音/合奏起音等）再次送墓

(辅助步) C(吉尔苏/主音): 将A从卡组送去墓地
    → 产生TI事件：送墓(EVENT_SEND_TO_GY)

A(嬉游曲恶魔·回到墓地): COST_BANISH_SELF_FROM_GY → ... 循环继续

环评估：
- loop_length=4（含辅助送墓步）
- resource_conservation=0.85（墓地→除外→回卡组→送墓→回墓地，资源几乎完全守恒）
- loop_stability=0.6（对手可打断点：①去除伽拉忒亚防止回收；②对墓地使用DD乌鸦在A除外前抢先除外）
- loop_base_value=(A.ICP + B.ICP + C.ICP + A'.ICP) / 4 ≈ (8.0+7.5+6.5+8.0)/4 = 7.5
- position_bonus = Σ(card_ti_contribution × 0.3) ≈ 7.5 × 0.3 × 4/4 = 2.25
- closure_premium = 7.5 × 0.15 = 1.125
- stability_premium = 7.5 × 0.6 × 0.05 = 0.225
- total_loop_bonus ≈ 2.25 + 1.125 + 0.225 = 3.6 / len(D)=20 → 0.18 per card

此loop_bonus在实际SYN聚合中加到每张环中卡的SYN得分中——
反映"这张卡不仅是好卡，它在闭环中占据不可替代的位置"。

> **2026-08-14 移除**：`calculate_chain_bonus`（=loop_bonus）已从 `_orchestrator.py` 的 SYN 聚合中移除（§5.7），本节 loop_bonus 不再进 SYN。理由：闭环是 TI/TO 成对协同的传递闭包，若 TI/TO 已捕获则 loop_bonus≈0（本节 5.9.5 自己承认），显式闭环检测收益低、脆弱性高。
```

#### 5.9.5 闭环与现有SYN维度的关系

- **TI/TO**：闭环检测**构建在**现有TI/TO匹配之上——每步"A的产出触发B"本身就是一个TI匹配
- **trait_synergy（§5.6）**：闭环中的卡通常属于同一字段（自奏圣乐），trait_synergy的字段协同分照常计算，不重复
- **loop_bonus是增量**：loop_bonus = 环的涌现价值 - 已由成对TI/TO捕获的部分。若TI/TO已完全捕获（如简单A→B链），loop_bonus≈0；若TI/TO只能捕获30%（如复杂闭环），loop_bonus补充剩余的70%
- **避免重复**：loop_bonus在加入SYN得分前减去已在TI_score中计分的那部分（通过环中每对卡的双向TI/TO去重）

---

### 5.10 元效果协同（Meta-Effect Synergy·P54新增·ARCH-1）

> 元效果（§2.3.2）的SYN影响：C的元效果赋予X属性→X的价值提升反映为C→X的特殊TO（赋能型TO）。

```python
def calculate_meta_effect_synergy(C, D):
    """
    计算C的元效果对D中其他卡的协同贡献。

    元效果是"赋能型"TO——C不是直接触发X的效果，
    而是让X的效果变得更有价值。这不同于传统TO的"C对X提供支援/检索/苏生"。
    """
    meta_synergy = 0.0

    for effect in C.effects:
        if effect.trigger_condition == PASSIVE_META_GRANT:
            # 提取元效果的affected_scope
            meta = parse_meta_effect_grant(effect)

            for X in D:
                if X == C:
                    continue

                if scope_matches(X, meta.affected_scope):
                    # X受C的元效果赋能
                    if meta.meta_type == META_SPELL_SPEED_UPGRADE:
                        # X的效果从SS1→SS2，在DB维度上产生增量
                        db_delta = estimate_db_delta_from_ss_upgrade(X)
                        meta_synergy += db_delta * calculate_reachability(C, X, meta.affected_scope)

                    elif meta.meta_type == META_PROTECTION_GRANT:
                        # X获得保护→VUL降低→价值提升
                        vul_improvement = estimate_vul_improvement(X, meta)
                        meta_synergy += vul_improvement * 0.5

                    elif meta.meta_type == META_ATK_DEF_AURA:
                        # X的ATK/DEF提升→OBB战斗价值提升
                        combat_gain = estimate_combat_value_gain(X, meta)
                        meta_synergy += combat_gain * 0.3

    # 归一化
    meta_synergy /= max(len(D), 1)
    return meta_synergy
```

> **P58-1 定案（2026-08-02）— 集成权重 ×1.0**：`meta_synergy_bonus` 以 ×1.0 权重直接加入 raw_syn 聚合（`scorer/scoring/syn/_orchestrator.py` `calculate_syn`，与 cost_bonus/pendulum_scale_bonus 同为裸加，chain_bonus/combo_bonus 已于 08-14 移除），再套最终 sigmoid。因返回值已 `÷max(len(D),1)` 归一化，量级与其他 bonus 相当，×1.0 无需额外折扣。此前目录标注「集成权重为框架留白」作废。

---

## 补充 7：cost_synergy_bonus 从ICP→SYN的完整迁移实现 (IMPL)

框架 P45 决定将"费用操作触发其他卡正面效果"的 bonus 从ICP维度迁移到SYN维度。以下为完整实现：

```python
def calculate_cost_synergy_bonus(C: Card, D: list[Card]) -> float:
    """
    SYN维度：C的费用操作触发D中其他卡(X)的正面效果时，产生协同加分。
    
    原理：C支付cost（如解放、送墓、取除素材），X恰好有"被解放/送墓时触发"的效果。
    此bonus从ICP维度迁移到SYN维度，避免双重计数。
    """
    bonus = 0.0
    
    for effect in C.effects:
        for cost_atom in effect.costs:
            for X in D:
                if X.name == C.name:
                    continue
                for x_effect in X.effects:
                    # 检查cost是否匹配X的触发条件
                    if cost_matches_trigger(cost_atom, x_effect, X):
                        # X被触发效果的价值 * 20%传导率
                        triggered_value = get_effect_raw_value(X, x_effect)
                        bonus += triggered_value * 0.20
    
    return clamp(bonus, 0.0, 3.0)

def cost_matches_trigger(cost_atom: CostAtom, effect: Effect, card: Card) -> bool:
    """
    判断cost原子是否能触发指定效果。
    例：C的COST_TRIBUTE + X的ON_TRIBUTED且scope匹配card自身
    """
    cost_to_trigger_map = {
        "COST_TRIBUTE":           "ON_TRIBUTED",
        "COST_SEND_TO_GY":        "ON_SENT_TO_GY",
        "COST_DESTROY":           "ON_DESTROYED",
        "COST_BANISH":            "ON_BANISHED",
        "COST_DISCARD":           "ON_DISCARD",
        "COST_DETACH_XYZ_MATERIAL": "ON_DETACHED_AS_XYZ_MATERIAL",
        "COST_RETURN_TO_HAND":    "ON_RETURNED_TO_HAND",
        "COST_RETURN_TO_DECK":    "ON_RETURNED_TO_DECK",
    }
    
    expected_trigger = cost_to_trigger_map.get(cost_atom.type)
    if expected_trigger is None:
        return False
    
    # 检查触发条件匹配
    if effect.trigger_condition != expected_trigger:
        # 如果是AlternativeTrigger，检查任一子选项
        if effect.alternative_trigger:
            if not any(opt.trigger_condition == expected_trigger 
                       for opt in effect.alternative_trigger.triggers):
                return False
        else:
            return False
    
    # 检查scope匹配（cost操作的对象是否在effect的scope内）
    if effect.atoms:
        for atom in effect.atoms:
            if atom.scopes_groups:
                for scopes in atom.scopes_groups:
                    for scope in scopes:
                        if scope_matches_card(scope, card):
                            return True
        return False  # 有scope但不匹配
    return True  # 无scope约束 → 泛用触发 → 匹配
```

---

