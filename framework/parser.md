# parser.md（由 split_framework.py 从 ygo_card_scoring_framework.md 拆出）

> 来源：原文档对应章节。编号修复见各 Task。

## 目录

- [二、效果文本解析系统](#二效果文本解析系统)
  - [2.0 OCG标准措辞模板表（P46新增·ARCH-1修复）](#20-ocg标准措辞模板表p46新增arch-1修复)
  - [2.1 多语言支持与术语映射](#21-多语言支持与术语映射)
  - [2.2 卡片数据结构](#22-卡片数据结构)
  - [2.3 效果文本结构化：Effect 对象](#23-效果文本结构化effect-对象)
    - [2.3.1 spell_speed 自动推演规则](#231-spell_speed-自动推演规则)
    - [2.3.2 元效果子系统（Meta-Effect Subsystem·P54新增·ARCH-1）](#232-元效果子系统meta-effect-subsystemp54新增arch-1)
      - [2.3.2.1 元效果类型枚举](#2321-元效果类型枚举)
      - [2.3.2.2 元效果价值计算](#2322-元效果价值计算)
      - [2.3.2.3 通天塔（Babel）实例计算](#2323-通天塔babel实例计算)
      - [2.3.2.4 MetaEffectGrant 原子类型](#2324-metaeffectgrant-原子类型)
      - [2.3.2.5 元效果与SYN/DB维度的联动](#2325-元效果与syndb维度的联动)
    - [2.3.3 PASSIVE_META_GRANT 触发条件（P54新增·FIX-7）](#233-passive_meta_grant-触发条件p54新增fix-7)
  - [2.4 触发条件（Trigger Condition）](#24-触发条件trigger-condition)
    - [2.4.0.3 ON_DESTROYED / ON_SENT_TO_GY / ON_BANISHED owner 细分（P45新增·GAP-7修复）](#2403-on_destroyed--on_sent_to_gy--on_banished-owner-细分p45新增gap-7修复)
  - [2.4.1 复合触发条件（CompoundTrigger）](#241-复合触发条件compoundtrigger)
    - [2.4.0.0 仪式召唤条件预处理（RITUAL_CONDITION）](#2400-仪式召唤条件预处理ritual_condition)
    - [2.4.0.1 NAME_TREATED_AS_SPECIFIC_CARD 预处理](#2401-name_treated_as_specific_card-预处理)
    - [2.4.1.1 AUTO_APPLY_FLAG_THEN_TRIGGER（复合延迟触发）](#2411-auto_apply_flag_then_trigger复合延迟触发)
    - [2.4.1.2 SUMMON_RULE（召唤规则）](#2412-summon_rule召唤规则)
    - [2.4.1.3 AUTO_APPLY_ON_SUMMON（自动适用效果）](#2413-auto_apply_on_summon自动适用效果)
    - [2.4.1.4 PENDULUM_SCALE_PASSIVE（灵摆区持续规则效果）](#2414-pendulum_scale_passive灵摆区持续规则效果)
    - [2.4.1.5 USE_RESTRICTION（使用方式限制）](#2415-use_restriction使用方式限制)
    - [2.4.1.5b USE_FACILITATION（使用方式增益·P24新增·G11·P27扩展·GAP-2）](#2415b-use_facilitation使用方式增益p24新增g11p27扩展gap-2)
    - [2.4.1.6 CONDITIONAL_IGNITION 系列（条件式起动效果）](#2416-conditional_ignition-系列条件式起动效果)
    - [2.4.1.7 IGNITION_FROM_HAND / IGNITION_FROM_PENDULUM_ZONE（手发/灵摆区起动）](#2417-ignition_from_hand--ignition_from_pendulum_zone手发灵摆区起动)
    - [2.4.1.8 ON_ACTIVATION_CONDITIONAL（魔陷带条件发动）](#2418-on_activation_conditional魔陷带条件发动)
    - [2.4.1.9 NAME_TREATED_AS_ARCHETYPE（规则上也当作「XX」卡使用）](#2419-name_treated_as_archetype规则上也当作xx卡使用)
  - [2.4.3 双事件OR触发（AlternativeTrigger·P47新增·GAP-1修复）](#243-双事件or触发alternativetriggerp47新增gap-1修复)
  - [2.4.2 触发条件的附加约束（TriggerConstraint）](#242-触发条件的附加约束triggerconstraint)
    - [2.4.0.2 ON_TARGETED 子类型拆分与 timing_window 细分（P23新增）](#2402-on_targeted-子类型拆分与-timing_window-细分p23新增)
  - [2.5 频率限制类型枚举](#25-频率限制类型枚举)
  - [2.6 效果文本分段](#26-效果文本分段)
    - [2.6.1 效果文本照应词指代链解析（Anaphoric Reference Resolution·P54新增·ARCH-3）](#261-效果文本照应词指代链解析anaphoric-reference-resolutionp54新增arch-3)
    - [2.6.2 条件性效果增强提取规则（ConditionalEffectAmplification Extraction·P55新增·ARCH-4·规则11）](#262-条件性效果增强提取规则conditionaleffectamplification-extractionp55新增arch-4规则11)
  - [2.7 旧卡文本回退解析器（Legacy Fallback Parser·P52新增·ARCH-3）](#27-旧卡文本回退解析器legacy-fallback-parserp52新增arch-3)
- [附录A：完整文本模式匹配正则库（简体中文 + 英文 + 日文）](#附录a完整文本模式匹配正则库简体中文--英文--日文)
  - [抽卡](#抽卡)
  - [检索](#检索)
  - [特殊召唤](#特殊召唤)
  - [破坏](#破坏)
  - [除外](#除外)
  - [触发条件（新增）](#触发条件新增)
  - [无视召唤条件](#无视召唤条件)
  - [回到卡组最下方](#回到卡组最下方)
  - [召唤无效（NEGATE_SUMMON）](#召唤无效negate_summon)
  - [封锁/封禁（LOCK / Floodgate）](#封锁封禁lock--floodgate)
  - [无效](#无效)
  - [LP免伤（LP_DAMAGE_NEGATE）](#lp免伤lp_damage_negate)
  - [伤害步骤子阶段](#伤害步骤子阶段)
  - [发动次数限制](#发动次数限制)
  - [抗性](#抗性)
  - [自肃](#自肃)
  - [灵摆召唤专属自肃（P4修复）](#灵摆召唤专属自肃p4修复)
  - [使用方式限制（P3修复）](#使用方式限制p3修复)
  - [触发条件附加约束（TriggerConstraint）](#触发条件附加约束triggerconstraint)
  - [效果自身抗性（P5修复）](#效果自身抗性p5修复)
  - [种族提取](#种族提取)
  - [属性提取](#属性提取)
  - [复合scope条件（种族·属性·等级 AND 组合 + OR 分割）](#复合scope条件种族属性等级-and-组合--or-分割)
  - [超量素材叠放](#超量素材叠放)
  - [表示形式变更](#表示形式变更)
  - [超量素材取除（COST_DETACH_XYZ_MATERIAL）](#超量素材取除cost_detach_xyz_material)
  - [自身送墓作为费用（COST_SEND_SELF_TO_GY）](#自身送墓作为费用cost_send_self_to_gy)
  - [攻击力变化时间性区分（ATK_GAIN 永久/临时/在场持续）](#攻击力变化时间性区分atk_gain-永久临时在场持续)
  - [等级变化提取](#等级变化提取)
  - [属性赋予/变更提取](#属性赋予变更提取)
  - [种族赋予/变更提取](#种族赋予变更提取)
  - [控制权转移方向性区分（TAKE_CONTROL vs GIVE_CONTROL）](#控制权转移方向性区分take_control-vs-give_control)
  - [目标范围：自己/对方场上全部怪兽（SELF_ALL_MONSTERS / OPPONENT_ALL_MONSTERS）](#目标范围自己对方场上全部怪兽self_all_monsters--opponent_all_monsters)
  - [条件式起动效果（CONDITIONAL_IGNITION）](#条件式起动效果conditional_ignition)
  - [召唤规则（SUMMON_RULE）](#召唤规则summon_rule)
  - [魔法/陷阱带条件发动（ON_ACTIVATION_CONDITIONAL）](#魔法陷阱带条件发动on_activation_conditional)
  - [正规召唤（FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON）（P9修复）](#正规召唤fusion_summon--synchro_summon--xyz_summon--link_summonp9修复)
  - [关系性素材约束（RelationalConstraint）（P9修复）](#关系性素材约束relationalconstraintp9修复)
  - [字段提取说明](#字段提取说明)
  - [链接区域/空间关系提取（P18修复·P22扩展）](#链接区域空间关系提取p18修复p22扩展)
  - ["各"（EACH）AND 来源约束提取（P18修复）](#各eachand-来源约束提取p18修复)
  - [守备表示特召提取（P18修复）](#守备表示特召提取p18修复)
  - [取对象免疫精细化区分（P18修复）](#取对象免疫精细化区分p18修复)
- [补充 8：P42 OCG规则书合规修正的完整代码 (AMBIG)](#补充-8p42-ocg规则书合规修正的完整代码-ambig)
- [补充 9：频率限制聚合实现 (AMBIG·澄清)](#补充-9频率限制聚合实现-ambig澄清)
- [补充 10：template_regex_generator.py —— 模板表驱动的正则生成器 (P46-ARCH-1)](#补充-10template_regex_generatorpy--模板表驱动的正则生成器-p46-arch-1)
- [补充 17：魔法·陷阱卡的触发条件分类体系 (GAP)](#补充-17魔法陷阱卡的触发条件分类体系-gap)
  - [17.1 问题](#171-问题)
  - [17.2 按卡片类型的触发条件继承规则](#172-按卡片类型的触发条件继承规则)
  - [17.3 判定流程](#173-判定流程)
  - [17.4 对ICP计分的影响](#174-对icp计分的影响)
- [补充 18：原子提取简化措辞模式 (GAP)](#补充-18原子提取简化措辞模式-gap)
  - [18.1 问题](#181-问题)
  - [18.2 补充的原子提取模式](#182-补充的原子提取模式)
  - [18.3 简化措辞原子的base_value调整](#183-简化措辞原子的base_value调整)
- [补充 19：PASSIVE上下文下的NEGATE原子提取排除规则 (GAP)](#补充-19passive上下文下的negate原子提取排除规则-gap)
  - [19.1 问题](#191-问题)
  - [19.2 判定规则](#192-判定规则)
  - [19.3 例外](#193-例外)
  - [19.4 代码实现](#194-代码实现)
- [补充 20：ON_ACTIVATION_CONDITIONAL 扩展——非场上条件的魔陷发动 (GAP)](#补充-20on_activation_conditional-扩展非场上条件的魔陷发动-gap)
  - [20.1 问题](#201-问题)
  - [20.2 扩展定义](#202-扩展定义)
  - [20.3 判定流程](#203-判定流程)
  - [20.4 timing_window 影响](#204-timing_window-影响)
- [补充 21：`is_negate` 判定规则细化——独立去除句不应被误判 (GAP)](#补充-21is_negate-判定规则细化独立去除句不应被误判-gap)
  - [21.1 问题](#211-问题)
  - [21.2 修正规则](#212-修正规则)
  - [21.3 修正后的判定正则](#213-修正后的判定正则)
  - [21.4 对评分的影响](#214-对评分的影响)
- [补充 22：旧卡非PSCT文本的触发条件回退规则 (GAP)](#补充-22旧卡非psct文本的触发条件回退规则-gap)
  - [22.1 问题](#221-问题)
  - [22.2 回退规则](#222-回退规则)
  - [22.3 判定流程修正](#223-判定流程修正)
  - [22.4 边界保护](#224-边界保护)
- [补充 23：SUMMON_RULE 召唤规则变体覆盖 (GAP)](#补充-23summon_rule-召唤规则变体覆盖-gap)
  - [23.1 问题](#231-问题)
  - [23.2 补充的正则模式](#232-补充的正则模式)
  - [23.3 SUMMON_RULE 的处理](#233-summon_rule-的处理)
- [补充 25：已有原子类型的提取正则扩展 (GAP)](#补充-25已有原子类型的提取正则扩展-gap)
  - [25.1 问题](#251-问题)
  - [25.2 扩展的正则](#252-扩展的正则)
  - [25.3 临时效果 vs 永久效果的 base_value 区分](#253-临时效果-vs-永久效果的-base_value-区分)

## 二、效果文本解析系统

### 2.0 OCG标准措辞模板表（P46新增·ARCH-1修复）

> **设计目的**：将框架中零散分布于各处的文本模式正则集中到一张统一的模板表中。所有效果文本解析的关键正则从此模板表**生成**（而非手写），新增文本变体只需在表中加一行。此改造解决"30个版本累计344次修补、每次修的都是同类问题"的根本架构缺陷。

**模板表结构**：

| 语义类别 | 模板ID | 标准措辞模板 | 已知变体 | 解析目标 | 优先级 |
|---------|--------|------------|---------|---------|--------|
| 频率-魔陷发动 | FREQ_LAUNCH_001 | `「{NAME}」在1回合只能发动1张` | — | → `HARD_OPT_CARDNAME_VARIANT_LAUNCH` | 高 |
| 频率-魔陷自指 | FREQ_LAUNCH_002 | `这个卡名的卡在1回合只能发动1张` | `这张卡名的卡1回合只能发动1张` | → `HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF` | 高 |
| 频率-怪兽效果 | FREQ_CARDNAME_001 | `这个卡名的效果1回合只能使用1次` | — | → `HARD_OPT_CARDNAME` | 高 |
| 频率-各效果独立 | FREQ_PER_EFFECT_001 | `这个卡名的{①②③}效果1回合各能使用1次` | `1回合可以各使用1次` | → `HARD_OPT_PER_EFFECT` | 高 |
| **频率-"那个效果"** | **FREQ_PER_EFFECT_THAT_001** | **`那个效果1回合只能使用1次`** | **`那些效果各自1回合1次`** | **→ `HARD_OPT_PER_EFFECT_SINGLE`·P49-FIX-5** | **高** |
| 频率-多选一 | FREQ_CHOOSE_001 | `1回合1次，从以下效果{选择|选}{N}个{发动|适用}` | 无"1回合1次"时文本兜底 | → `CHOOSE_ONE_PER_TURN` | 高 |
| 频率-召唤限制 | **FREQ_SUMMON_001** | **`「{NAME}」1回合只能有1次特殊召唤`** | **`自己对「{NAME}」1回合只能有1次特殊召唤`** | **→ `SUMMON_FREQ_HARD_OPT_PER_TURN`·P49-FIX-4** | **高** |
| 触发-非自身战破 | **TRIG_BATTLE_DESTROYED_OTHER_001** | **`{scope}怪兽的战斗让怪兽被破坏时/场合`** | **`{scope}怪兽战斗破坏怪兽时/场合`** | **→ `ON_BATTLE_DESTROYED_MONSTER_ALL`·P49-FIX-2** | **高** |
| 触发-字段战破 | **TRIG_BATTLE_DESTROYED_ARCH_001** | **`自己的「{ARCHETYPE}」怪兽的战斗让怪兽被破坏时/场合`** | **`自己的「{ARCHETYPE}」怪兽战斗破坏怪兽时/场合`** | **→ `ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER`·P49-FIX-2** | **高** |
| CHOOSE_ONE声明 | CHOOSE_001 | `从以下效果{选择|选}{N}个{发动|适用}` | — | → CHOOSE_ONE关系标记 | 高 |
| CHOOSE_ONE升级 | CHOOSE_UPGRADE_001 | `{cost描述}来发动的场合，可以选{两方|N方}适用` | — | → `ConditionalChoiceUpgrade` | 中 |
| 可选替代费用 | OPT_COST_001 | `这张卡也能{把自己...}{解放|送去墓地|除外}来发动` | `也能通过...来发动` | → `OptionalAlternativeActivationCost` | 中 |
| 自我伤害 | SELF_DAMAGE_001 | `自己受到{N}伤害` | `自己受到{N}点伤害` | → `SELF_LP_DAMAGE` 原子 | 中 |
| 不能直接攻击 | RIDER_DIRECT_001 | `{这个|此}效果特殊召唤的怪兽不能直接攻击` | — | → `RIDER_CANNOT_DIRECT_ATTACK` | 中 |
| 不能攻击 | RIDER_ATTACK_001 | `{这个|此}效果特殊召唤的怪兽不能攻击` | 不含"直接" | → `RIDER_CANNOT_ATTACK` | 中 |
| ●bullet CHOOSE_ONE | BULLET_CHOOSE_001 | `●{子项1}\n●{子项2}` + CHOOSE_ONE | `*` / `·` 等变体 | → 子Effect解析 | 高 |
| ●bullet 条件分支 | BULLET_COND_001 | `●{N}张以上：{效果}` | — | → ConditionalAtomGroup | 高 |

**模板表使用规则**：

1. **正则生成优先顺序**：先查模板表 → 生成正则 → 若模板表中无匹配 → 回退到手工正则
2. **变体添加流程**：发现新文本变体 → 在模板表中添加一行 → 正则自动生成
3. **单卡例外**：极少数不遵循任何模板的卡使用手工覆写文件
4. **模板生成函数**：`generate_regex(template_id)` 从模板ID自动生成正则，替换 {NAME}/{N}/{选择|选} 等占位符
5. **P49-FIX-5·FREQ_PER_EFFECT_THAT**："那个效果"指向单效果频率限制——当文本如"那个效果1回合只能使用1次"时（常见于单编号效果卡），此模板匹配后→HARD_OPT_PER_EFFECT_SINGLE（仅约束当前编号效果）。与FREQ_PER_EFFECT_001（各效果独立1次）的区别：前者仅单个效果受限制，后者所有编号效果均受限制；与HARD_OPT_CARDNAME（全卡hard OPT）的区别：前者按效果编号约束，后者按卡名约束
6. **P49-FIX-4·FREQ_SUMMON_001**：召唤频率限制独立于效果频率——"1回合只能有1次特殊召唤"是卡片的出场层面约束（影响ISD中第二张同名卡能否出场），而非效果发动层面约束（不影响已出场卡的效果使用次数）。两套频率体系分离存储

**P52新增·旧卡cost/effect边界模板（P52-ARCH-3）**：
以下模板覆盖PSCT标准化前旧卡文本中不使用"才能发动"关键字分隔cost和effect的模式：

| 语义类别 | 模板ID | 标准措辞模板 | 已知变体 | 解析目标 | 优先级 |
|---------|--------|------------|---------|---------|--------|
| cost句号分隔 | LEGACY_COST_001 | `{cost动作}。{effect结果}。{频率声明}` | `{cost动作}，{effect结果}` | → cost_text="{cost动作}"，effect_text="{effect结果}" | 高 |
| cost动词识别 | LEGACY_COST_VERB_001 | `把自己场上存在的{数量}张{scope}送去墓地` | `把自己{scope}解放`、`丢弃{数量}张手卡`、`把自己{scope}除外` | → cost_type从CostVerbPattern表映射 | 高 |
| 句号+频率 | LEGACY_FREQ_END_001 | `这个效果1回合可以使用最多{N}次` | `这个效果1回合只能使用1次`、`这个效果1回合1次` | → frequency_restriction提取，从effect_text末尾剥离 | 中 |

**CostVerbPattern表（P52新增·ARCH-3补充）**：

| 动词模式 | 匹配正则 | cost_type | base_cost | scope提取 |
|---------|---------|----------|-----------|----------|
| 送去墓地 | `把自己场上存在的.{0,20}送去墓地` | COST_SEND_TO_GY或COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY | -1.0/-2.0 | 从"表侧表示的永续魔法或者永续陷阱卡"等scope段提取 |
| 解放 | `把自己场上.{0,10}解放` | COST_TRIBUTE | -2.0 | 从"怪兽"等scope段提取 |
| 丢弃 | `丢弃.{0,10}手卡` | COST_DISCARD | -2.5 | 从"1张手卡"等数量段提取 |
| 除外（自己）| `把自己.{0,10}除外` | COST_BANISH_SELF_FROM_FIELD或COST_BANISH_SELF_FROM_GY | -3.0/-1.5 | 从"场上的这张卡"或"墓地的这张卡"判定来源位置 |
| 破坏（自己）| `把自己场上.{0,10}破坏` | COST_DESTROY_SELF | -3.0 | 从"1张卡"等scope提取 |
| 回手（自己）| `让自己场上.{0,10}回到手卡` | COST_RETURN_TO_HAND | -1.2 | 从"1只怪兽"等scope提取 |
| 取除素材 | `把这张卡.{0,5}超量素材取除` | COST_DETACH_XYZ_MATERIAL | -0.8 | 从"1个"等数量段提取 |
| 送墓（手卡）| `把手卡的这张卡送去墓地` | COST_SEND_SELF_TO_GY_FROM_HAND | -2.0 | compact模式 |
| 送墓（场上）| `把场上的这张卡送去墓地` | COST_SEND_SELF_TO_GY | -2.5 | compact模式 |
| 支付LP | `支付.{0,10}基本分` | COST_LP | -0.5/1000 | 从数值提取 |
| LP减半 | `基本分变成一半` | COST_SELF_LP_HALF | -4.0 | compact模式 |
| 回到卡组 | `让自己.{0,10}回到卡组` | COST_RETURN_TO_DECK | -1.5 | 从scope提取 |

**P52新增·文档代码同步管线（§2.0·P52-ARCH-5）**：

框架文档中的以下枚举表为**Single Source of Truth**（唯一真源）：
- §2.4 触发条件枚举表 → 代码枚举 `TriggerCondition`
- §2.5 频率限制枚举表 → 代码枚举 `FrequencyRestriction`
- §3.2.1 原子类型枚举表 → 代码枚举 `AtomType`
- §3.2.2 费用类型枚举表 → 代码枚举 `CostType`
- §3.1 scope条件类型 → 代码枚举 `ScopeConditionType`
- §5.5 角色类型枚举表 → 代码枚举 `RoleType`

**sync_check.py 工作原理**：
1. 解析`ygo_card_scoring_framework.md`中每个枚举表，提取`枚举值`列和`code_gen_ident`列
2. 提取每个枚举值的`base_value`/`frequency_multiplier`/`quality_multiplier`等数值列
3. 与代码中对应Python Enum类比对，输出：
   - `MISSING_IN_CODE`：文档有但代码Enum无的条目
   - `MISSING_IN_DOC`：代码Enum有但文档无的条目
   - `VALUE_MISMATCH`：文档数值与代码常量表不一致的条目
4. 生成`sync_report.json`供人工审查，CI中可配置为阻断合并

**枚举表扩展列规范**（P52新增）：每个被sync_check监控的枚举表必须包含以下扩展列：
- `code_gen_ident`：代码中Enum成员的标识符字符串
- `base_value`（如适用）：原子/cost类型的基准分值
- `frequency_multiplier`（如适用）：频率限制类型的乘数值
- `quality_multiplier`（如适用）：scope条件的质量乘数值
- `timing_window_multiplier`（如适用）：触发条件的时机窗口乘数

---

### 2.1 多语言支持与术语映射

本框架以**简体中文**为主要解析语言（因使用者在中文环境）。英文（TCG PSCT）和日文（OCG）作为备选。所有模式匹配规则同时提供三种语言的对应正则。

**P39新增·术语映射表（P39-9修复）**：

OCG在2020年大师规则修订中将部分术语标准化。框架为兼容新旧两套卡池文本，同时使用两套术语，但统一以现行OCG术语为规范名称，旧术语保留为别名。以下为关键的术语映射：

| 现行OCG术语 | 旧术语（大师规则3前） | 框架变量命名 | 说明 |
|------------|-------------------|-------------|------|
| 解放（Release） | 祭品（Tribute） | `tribute_*` 系列（保留旧名以兼容老卡文本） | 将场上怪兽送去墓地作为召唤手续。两术语在游戏机制上完全等价，框架同时捕获两者文本 |
| 特殊召唤 | 特殊召唤（未变） | `SS_*` | |
| 除外 | 除外（旧称"ゲームから除外する"已统一） | `BANISH_*` | |
| 连结召唤 | 链接召唤 | `LINK_*` | 简中官方定名"链接召唤"，部分日文→中文翻译用"连结"，框架统一使用"链接" |

> **P39-9设计说明**：框架变量名称使用 `tribute_*` 而非 `release_*` 的主要原因：(1) 老卡池中有大量使用"祭品"的文本需要匹配；(2) `tribute_ease` 等公式名称已是P24~P38多版本累积的稳定标识符。现行OCG术语"解放"在正则中同步捕获（如 `可以作为(\d)只的(数量解放|解放|祭品)`）。在代码注释和文档中统一标注两套术语的映射关系，确保可维护性。

### 2.2 卡片数据结构

每张卡片解析为以下结构化数据：

```
Card {
    name: str                    # 卡名
    card_type: Enum              # MONSTER / SPELL / TRAP
    monster_type: Enum | None    # NORMAL / EFFECT / FUSION / SYNCHRO / XYZ / LINK / RITUAL / PENDULUM
    attribute: Enum | None       # 光/暗/地/水/炎/风/神
    race: str                    # 种族
    level: int | None            # 等级（超量卡为阶级，链接卡为 None）
    rank: int | None             # 阶级（仅超量卡有值）
    link_rating: int | None      # 链接值（仅链接卡有值）
    link_arrows: Set[Enum] | None
    link_arrow_count: int        # 链接箭头数量（仅链接怪兽，从 def 位掩码 popcount 计算）
    pendulum_scale: int | None   # 灵摆刻度（仅灵摆卡有值）
    atk: int | None              # 攻击力（"?" 记为 -1）
    def: int | None              # 守备力（"?" 记为 -1）；链接怪兽此字段为链接箭头位掩码（非守备力），VUL 计算时跳过
    spell_type: Enum | None      # NORMAL / QUICKPLAY / CONTINUOUS / EQUIP / FIELD / RITUAL
    trap_type: Enum | None       # NORMAL / CONTINUOUS / COUNTER
    effect_text: str             # 完整效果文本（含多个编号效果）
    pendulum_effect: str | None  # 灵摆效果文本（仅灵摆卡）；本项目恒空——texts.str1 为标签列不可信，真源在 cdesc 内嵌段（见 §灵摆怪兽解析）
    effects: List[Effect]        # 解析后的结构化效果列表
    archetypes: Set[str]         # 所属字段集合（仅从 strings.conf !setname 映射 + NAME_TREATED_AS_ARCHETYPE 规则声明获取）
    named_references: Set[str]    # 效果文本中出现的所有精确卡名（EXACT_NAME），用于构建指名关联参考图（见 §5.6.1）
    # P23新增：指名关联参考图的节点数据，由 §5.6.1 reference_graph 构建后填充
    reference_graph_edges: List[ReferenceEdge]  # 该卡通过效果文本引用其他卡名的边列表
    is_tuner: bool               # 是否调整怪兽
    is_gemini: bool              # 是否二重怪兽
    is_spirit: bool              # 是否灵魂怪兽（来源：type bitmask中的0x100 SPIRIT标志位）
    inferred_spirit: bool        # **P41-2新增**：从效果文本推断的灵魂怪兽行为（当type bitmask中无SPIRIT标志但效果文本含Spirit特征时）
    is_flip: bool                # 是否反转怪兽
    is_toon: bool                # 是否卡通怪兽
    is_union: bool               # 是否同盟怪兽
    ritual_spell_required: str | None  # 所需仪式魔法卡名（如"世界不灭"），从"「XX」降临"模式提取
    treated_as_name: str | None   # 卡名替代目标（如"破灭之女神 露茵"），从"卡名当作「XX」使用"提取
    equipment_cap: Dict[str, int]  # （P29新增·缺口5补充）装备上限限制，如 {"打火石": 1} 表示最多装备1张打火石。从规则性装备上限声明中提取。空字典表示无限制
    summon_origin_requirement: Enum | None  # PASSIVE/AUTO_APPLY效果的前置出场方式条件
        # RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED / LINK_SUMMONED /
        # SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY_SUMMONED / SPECIAL_SUMMONED_BY_OWN_RULE
        # P53-ARCH-9新增：SPECIAL_SUMMONED_BY_OWN_RULE——通过自身的SUMMON_RULE文本特殊召唤（"这个方法特殊召唤的这张卡"）
    cannot_be_special_summoned: bool  # P42新增：是否含有"这张卡不能特殊召唤"限制声明（从效果文本前导剥离提取，见§2.6规则2扩展）
    cannot_be_normal_summoned: bool   # 是否含有"这张卡不能通常召唤"限制声明（从效果文本前导剥离提取）
    # === P50-ARCH-1·状态约束层字段 ===
    field_slot_limits: Dict[str, int]  # P50新增：字段级场上数量锁。如{"罪": 1}表示"「罪」怪兽在场上只能有1只表侧表示存在"。从FIELD_ARCHETYPE_LIMIT文本提取，空字典表示无限制
    conditional_self_destruct: ConditionalSelfDestruct | None  # P50新增：状态条件自毁。如"没有场地魔法卡表侧表示存在的场合这张卡破坏"。None=无自毁条件
    # --- ConditionalSelfDestruct 结构 ---
    # ConditionalSelfDestruct {
    #     condition_desc: str           # 条件文本（如"没有场地魔法卡表侧表示存在"）
    #     required_state_type: Enum     # FIELD_SPELL_ABSENT / FIELD_SPECIFIC_CARD_ABSENT / LP_BELOW / ...
    #     is_rule_destroy: bool         # True=规则破坏（不进入连锁，不可代破），False=效果破坏
    #     is_self_triggered: bool       # True="这张卡破坏"（自身），False=可能指他者
    #     can_be_prevented_by_player: bool  # True=玩家可主动维持条件（如放置场地魔法等），False=被动受制
    # }
    # === P49-FIX-4·召唤频率限制与效果频率限制分离 ===
    summon_frequency_restriction: Enum | None  # 召唤层面的频率限制（独立于Effect.frequency_restriction）
        # 枚举值：
        #   SUMMON_FREQ_NONE（默认，无召唤频率限制）
        #   SUMMON_FREQ_HARD_OPT_PER_TURN（"1回合只能有1次特殊召唤"→同名卡每回合最多出场1次）
        #   SUMMON_FREQ_HARD_OPT_DUEL（"决斗中只能有1次特殊召唤"→同名卡整场决斗最多出场1次）
        # 提取正则：
        #   自己对「XX」1回合只能有1次特殊召唤 → SUMMON_FREQ_HARD_OPT_PER_TURN
        #   「XX」1回合只能有1次特殊召唤 → SUMMON_FREQ_HARD_OPT_PER_TURN
        # 影响维度：ISD（§4.1）——第二张同名卡出场概率受此约束（ISD_two_stage若已有同名在场上→第二张出场ISD×0）
        # 与Effect.frequency_restriction的区别：
        #   - summon_frequency_restriction限制的是"这张卡作为实体被召唤到场上"的频次
        #   - frequency_restriction限制的是"这张卡的效果被发动/适用"的频次
        #   - 两者独立存储，不互相替代。科尔奇卡同时有两者：召唤限制（SUMMON_FREQ_HARD_OPT_PER_TURN）+效果频率（HARD_OPT_PER_EFFECT_SINGLE）
    # === P45新增·特殊怪兽类型状态追踪 ===
    is_gemini: bool                   # 是否二重怪兽（type bitmask 0x80）
    gemini_state: Enum | None         # 二重怪兽当前状态：NORMAL_STATE（视为通常怪兽）/ EFFECT_STATE（再度召唤后获得效果）
                                      # 框架默认所有二重怪兽为 NORMAL_STATE，再度召唤是额外出场路径（见§4.1.1 ISD Gemini双路径）
    is_union: bool                    # 是否同盟怪兽（type bitmask 0x10）
    union_equipped_to: str | None     # 同盟怪兽当前装备目标卡名（None=未装备/在怪兽区）
    is_toon: bool                     # 是否卡通怪兽（type bitmask 0x2000）
    is_trap_monster: bool             # P45新增：是否为陷阱怪兽（既是陷阱卡也是怪兽卡）。从效果文本检测"发动后变成怪兽卡"模式自动推断
    trap_monster_atk: int | None      # 陷阱怪兽形态的ATK（从文本提取）
    trap_monster_def: int | None      # 陷阱怪兽形态的DEF
    trap_monster_level: int | None    # 陷阱怪兽形态的等级
}
```

**archetypes 提取规则**：

字段归属**一律从 `strings.conf` 的 `!setname` 映射表查询**，不通过卡名推断、正则匹配等任何启发式方法猜测。

| 来源 | 方法 | 置信度 | 说明 |
|------|------|--------|------|
| setcode 映射 | 从 `datas.setcode` 取值，查 `strings.conf` 中 `!setname 0xXX` 行获取字段名 | 1.0 | 唯一权威来源。查不到即视为无字段 |
| 规则声明 | 从效果文本中提取"规则上也当作「XX」卡使用"（NAME_TREATED_AS_ARCHETYPE），追加到 archetypes 集合 | 1.0 | 非效果性规则覆盖，与 setcode 映射结果并列 |

> **禁止**：不再从卡名正则、效果文本推断、编号前缀、后缀模式等任何启发式方法提取字段。字段只从 setcode 查，查不到就没有。

**named_references 提取规则（P23新增·P24强化·G12·P44-GAP-4确认）**：
- 扫描该卡完整效果文本（含**条件文本(condition_text)、费用文本(cost_text)、效果本体(effect_text)**）中出现的所有 `「([^」]+)」` 包围的名称
- **P44-GAP-4确认**：提取范围**必须包含 cost_text 中的卡名引用**——如"把原本卡名是「天丛云之巳剑」「布都御魂之巳剑」「天羽羽斩之巳剑」的自己场上的怪兽各1只解放"中的三个卡名。费用中的卡名引用与效果本体中的卡名引用同等重要——它们同样指示了该卡与特定卡名的关联，在§5.6.1指名关联参考图中构成有向边。实现中若仅扫描 effect_text 而遗漏 cost_text 中的「」名称 → 会导致指名关联图中缺少关键边（如"八云断巳剑 → 天丛云之巳剑"等），TYPE_MATCH匹配概率降低
- 排除自身卡名（`C.name`）→ 仅保留对其他卡名/字段名的引用
- 排除仪式召唤条件中的仪式魔法卡名（如"「XX」降临"中的 XX，已存入 ritual_spell_required）
- **P24强化·字段名/卡名消歧（G12·M3）**：对每个提取的 `「名称」` 做消歧判断：
  1. 查询 `strings.conf` 中 `!setname` 映射表——若该名称对应一个已知字段（setcode 非 0）→ 标记为 `archetype_reference`（字段引用），**不存入** `named_references`，而是存入新增的 `field_references: Set[str]` 集合
  2. 若对应一个已知的精确卡名（cards.cdb 中存在）→ 标记为 `card_reference`（卡名引用），存入 `named_references`
  3. 若既非已知字段也非已知卡名（罕见情况）→ 默认存入 `named_references`（保守处理为卡名引用），同时记录 warning
- 此消歧防止 `「娱乐伙伴」` 等字段名被误当作精确卡名存入 named_references，从而避免在 §5.6.1 指名关联参考图中产生一条从不存在的"卡名（实为字段名）"出发的无效有向边
- `named_references` 仅含确切的卡名引用，用于 §5.6.1 指名关联参考图构建
- `field_references` 含字段名引用，用于 SYN 维度中字段协同的额外路径发现
```

### 2.3 效果文本结构化：Effect 对象

```
Effect {
    id: int                      # 效果编号（①②③... 无编号则为 -1）
    condition_text: str          # 条件子句
    cost_text: str               # 费用子句
    effect_text: str             # 效果本体
    is_mandatory: bool           # 是否强制发动
    is_quick_effect: bool        # 是否诱发即时效果
    spell_speed: int             # 1=通常, 2=速攻/陷阱/诱发即时, 3=反击, 0=不进入连锁
    # 触发家族（trigger_condition / alt_largest_window_enum / compound_trigger /
    # alternative_trigger / trigger_constraint / trigger_subject / on_targeted_sub_type）：
    # 2026-08-11 迁移为 Effect.atoms 里的一个 TRIGGER_<NAME> 原子（category="trigger", is_meta=True）。
    # 主枚举编码在原子类型名（单真源）；家族结构进 payload TriggerDecl。
    # 消费方统一经 model/card/_trigger_access.py 读（get_trigger_condition / get_trigger_decl）。
    # 解析期私有槽 _trigger_condition 等（init=False）仅供 parser 使用，末端同步进原子。
    # 以下为迁移前的字段语义（仍适用，经原子读取）：
    #   trigger_condition: Enum      # 触发条件类型（见 §2.4）。若alternative_trigger非空，此字段取alternative_trigger中总窗口最大的子选项的枚举（用于向后兼容的fallback）
    #   alt_largest_window_enum: Enum | None  # P58-2：alt-trigger 非空时，alternative_trigger 中总窗口最大的子选项的枚举（框架 fallback 语义）
    #   compound_trigger: CompoundTrigger | None      # 复合触发（见 §2.4.1）
    #   alternative_trigger: AlternativeTrigger | None  # P47·双事件OR触发（见 §2.4.3）。非空→包含≥2个独立触发选项的OR组合
    #   trigger_constraint: TriggerConstraint | None  # 触发附加约束（见 §2.4.2）
    #   trigger_subject: Enum | None   # P56-ARCH-2：触发效果主语类型（OPPONENT/SELF_OR_OPPONENT/OTHER/SELF_ONLY）。影响 spell_speed/timing_window/DB溢价/is_responsive_removal
    is_negation_immune: bool     # "不会被无效化"元属性（见 §3.2.1 H2）
    timing_word: Enum            # IF（"场合"）/ WHEN（"时"）/ AT_THE_MOMENT_OF（"之际"）
    targets_how: Enum            # OBJECT / NON_OBJECT / NOT_APPLICABLE
    frequency_restriction: Enum  # 频率限制（见 §2.5）
    is_one_time_use: bool        # 天然一次性（魔陷自动判定）
    # === P49-FIX-1·activation_source：效果发动源位置 ===
    activation_source: Enum | None  # 效果从哪个区域发动/触发（HAND / FIELD / GY / BANISH / EXTRA_DECK / PENDULUM_ZONE）
        # 提取规则（按优先级）：
        # 1. 条件子句含"这张卡在墓地存在的状态" → activation_source=GY
        # 2. 条件子句含"这张卡在除外状态" → activation_source=BANISH
        # 3. 条件子句含"这张卡在手卡存在" → activation_source=HAND
        # 4. 条件子句含"这张卡在怪兽区域存在" → activation_source=FIELD
        # 5. trigger_condition ∈ {CONDITIONAL_IGNITION_FROM_GY} → activation_source=GY
        # 6. trigger_condition ∈ {CONDITIONAL_IGNITION_FROM_BANISH} → activation_source=BANISH
        # 7. trigger_condition ∈ {CONDITIONAL_IGNITION_FROM_HAND, IGNITION_FROM_HAND} → activation_source=HAND
        # 8. trigger_condition ∈ {IGNITION_FROM_PENDULUM_ZONE, CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE} → activation_source=PENDULUM_ZONE
        # 9. trigger_condition ∈ {ON_SYNCHRO_SUMMON, ON_FUSION_SUMMON, ON_XYZ_SUMMON, ON_LINK_SUMMON}且effect含自身约束 → activation_source=EXTRA_DECK（从额外卡组出场后立即在场上触发，但源出自额外卡组）
        # 10. 默认回退 → activation_source=FIELD（大多数怪兽效果在场上发动）
        # 影响维度：
        #   - VUL（§6.3）：GY/BANISH→VUL移至墓地/除外区脆弱性子系统，场上脆弱性不适用
        #   - ISD（§4.1）：GY/BANISH→需两段式出场路径（上场→送墓/除外），见P49-FIX-3
        #   - DB（§6.1）：GY/BANISH→对手干扰窗口从"召唤时反制"变为"墓地/除外区反制"
        #   - COST价值（§3.2.2）：COST_BANISH_SELF从GY发动→使用GY折扣(-1.5)非FIELD折扣(-3.0)，见P49-FIX-6
    triggered_passive: bool      # P26新增·I1修复：标记"由一次性触发开启的持续效果"模式（如FLIP→WHILE_ON_FIELD持续）。当True时：(1) timing_window_multiplier按触发源（如ON_FLIP）计算；(2) duration_multiplier按持续类型（如WHILE_ON_FIELD）计算；(3) 两者均适用而非互斥。默认False（传统模式：触发和持续二选一）
    self_lock: List[Lock]        # 自肃列表（见 §4.3）
    summon_origin_requirement: Enum | None  # PASSIVE/AUTO_APPLY 效果的前置出场方式条件
        # RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED /
        # LINK_SUMMONED / SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY / SPECIAL_SUMMONED_BY_OWN_RULE
        # P53-ARCH-9新增：SPECIAL_SUMMONED_BY_OWN_RULE——通过自身的SUMMON_RULE文本特殊召唤
        # 若非 ANY → 该效果仅在卡以指定方式出场后适用，保护/增益价值 × sumon_origin_discount
        # P53-FIX-2："这个方法特殊召唤的这张卡"→自动检测为SPECIAL_SUMMONED_BY_OWN_RULE
    summon_material_condition: SummonMaterialCondition | None  
        # 召唤时的素材条件限制（如"只使用仪式怪兽作仪式召唤的这张卡"）
        # 此条件比 summon_origin_requirement 更苛刻——不仅要求"仪式召唤"，还要求
        # "全部素材都是仪式怪兽"。若存在 → 该 PASSIVE 效果的价值额外 ×0.6（极苛刻条件折扣）
    atoms: List[AtomEffect]      # 原子效果列表（见 §3.1）
    costs: List[CostAtom]        # 费用原子列表（见 §3.5）
    conditional_effect_grant: ConditionalEffectGrant | None  # P35新增·GAP-CRITICAL修复：条件性效果获得（见 §2.6 规则8）
        # 若为 None → 无素材条件解锁效果
        # 若非空 → 该效果实际仅在素材条件满足时才可获得（如"这张卡有「XX」在作为超量素材的场合，得到以下效果"）
    conditional_amplification: ConditionalEffectAmplification | None  # P55新增·ARCH-2：条件性效果增强（见 §2.6 规则11·§3.4.1.1）
        # 若为 None → 无条件性增强
        # 若非空 → 效果总是可发动，但若满足场上条件时效果增强/追加额外效果
}

> **分区域频率限制**（灵摆怪兽）：灵摆卡有两套独立频率限制（灵摆效果 vs 怪兽效果），
> 以 `frequency_restrictions: Dict[EffectSourceZone, FrequencyRestriction]` 分区存储：
> `PENDULUM_ZONE → 灵摆效果的频率限制`，`MONSTER_ZONE → 怪兽效果的频率限制`。
> 非灵摆怪兽使用单个 `frequency_restriction` 字段（向后兼容）。

#### 2.3.1 spell_speed 自动推演规则

部分触发效果未显式声明"对方回合也能发动"，但触发条件可在任意玩家回合满足，应自动推演为 spell_speed=2。

**排除项**（以下不适用自动推演，spell_speed 自定义处理）：
- `AUTO_APPLY_ON_SUMMON` → spell_speed=0（不进入连锁）
- `AUTO_APPLY_FLAG_THEN_TRIGGER` → 待 primary_trigger 判定（见 §2.4.1）
- `SUMMON_RULE` → spell_speed=0（不进入连锁）
- `NAME_TREATED_AS_ARCHETYPE` → spell_speed=0（不进入连锁，非效果性规则声明）
- `NAME_TREATED_AS_SPECIFIC_CARD` → spell_speed=0（不进入连锁，非效果性卡名规则声明）

**推演步骤**：

1. **文本关键词优先**：若文本含以下任一模式 → spell_speed ≥ 2：
   - "对方回合也能发动"（最标准格式）
   - "自己·对方回合才能发动"（中点分隔缩写格式）
   - "双方回合也能发动" / "双方回合才能发动"
   - "任一方的回合也能发动"
   - "在自己或对方回合才能发动"
   - **（P32新增·G1/P1修复）回合/阶段/步骤通配扩展**：`自己·对方的(?:回合|主要阶段|战斗阶段|伤害步骤|结束阶段|准备阶段|抽卡阶段)(?:也)?(?:才)?能发动`
     - 覆盖「自己·对方的主要阶段才能发动」（如星辰龙 天蝎龙效果①的 Quick Effect 语义）
     - 覆盖「自己·对方的战斗阶段才能发动」（如手坑类在双方战阶均可发动）
     - 判定逻辑：中点分隔"自己·对方"明确表达OR语义（任意玩家均可），后接任意游戏时间窗口（回合/阶段/步骤）→ 该效果天然可在对方回合发动 → spell_speed ≥ 2
     - 此前仅匹配"回合"关键词导致对"主要阶段"/"战斗阶段"等变体漏判，造成 speed_multiplier 从1.3（SS2）错降为1.0（SS1），ICP低估约23%

2. **卡片类型自动推演**（P42修正·CR-1）：
   根据OCG规则书，怪兽的诱发效果（トリガー効果）**始终是 spell_speed=1**，无论触发事件发生在谁的回合。Spell Speed 2 仅由以下来源赋予：
   - **卡片类型天然SS2**：速攻魔法（QUICKPLAY）、通常陷阱（NORMAL TRAP）、永续陷阱（CONTINUOUS TRAP）→ 自动 spell_speed=2
   - **卡片类型天然SS3**：反击陷阱（COUNTER TRAP）→ 自动 spell_speed=3
   - **文本关键词SS2**：怪兽效果文本含"对方回合也能发动"、"自己·对方回合"、"双方回合"等明确声明→ spell_speed=2（Quick Effect）
   - **"对方"关键词检测**（§2.3.1 规则P16）：触发条件含"对方"且事件天然发生在对方回合→ spell_speed=2
   - **ON_SPECIAL_SUMMON_ATTEMPT**：召唤无效窗口效果 → 始终 spell_speed≥2（OCG规则要求）
   - **ON_OTHER_CARD_ACTIVATE**：对方发动卡/效果时响应（如手坑）→ 需检测文本含"对方"且无"自己回合"限定 → spell_speed=2
   - **（P56新增·ARCH-2）"其他卡"主语等价检测**：当触发条件文本以"其他卡"（other card）为主语时（如"其他卡的效果发动时才能发动"、"其他卡的效果发动时，...才能发动"），此表述在OCG中与"对方把卡的效果发动时"和"自己把卡的效果发动时"的OR是等价的——事件天然可在双方回合发生，效果实质上是Quick Effect。新增检测规则：(a) 在trigger_condition判定为ON_OTHER_CARD_ACTIVATE后，提取condition_text中的触发主语；(b) 若主语为"其他卡"（而非仅"对方"）→ 自动推演spell_speed=2，不要求"自己回合"豁免检查（因为"其他卡"自身不排除对方，天然包含对方回合事件）；(c) 触发主语分类使用TriggerSubjectClassifier（P56-ARCH-2）：OPPONENT（"对方"）→ spell_speed=2（对方回合事件天然存在于对方的回合操作中）；OTHER（"其他卡"）→ spell_speed=2（事件在双方回合均可发生）；SELF_OR_OPPONENT（"自己·对方"）→ spell_speed=2；SELF_ONLY→ spell_speed=1。区分规则：扫描condition_text中"其他卡"+"发动"+"时/场合"→若"其他卡"出现在触发事件主语位置→TriggerSubject=OTHER；(d) 此规则同时影响DB维度的响应型去除检测正则（见§6.1/§3.2.1 F is_responsive_removal的正则扩展）——从仅检测"对方"扩展为同时检测"其他卡"。影响范围：~100+张使用"其他卡"作为触发主语的Quick Effect怪兽（如马格努姆效果②、DDD怒涛大王凯撒等）。timing_window修正：OTHER主语比OPPONENT更宽（可连锁自己效果→+0.15 timing_window溢价），但比SELF_OR_OPPONENT窄（明确双主语的OR逻辑正式声明了双方均可→OTHER的隐含等价性比显式声明略保守，-0.05）

   > **P42修正说明**：旧版白名单（§2.3.1 规则2）将大量触发条件（ON_DESTROYED, ON_SENT_TO_GY, ON_BANISHED, ON_DAMAGE_STEP等）自动推演为spell_speed=2，理由是"触发事件在双方回合均可发生"。这与OCG规则书**直接矛盾**——怪兽的诱发效果始终是SS1，"触发事件可发生在对方回合"≠"该效果是Quick Effect"。此修正确保怪兽诱发效果不再被系统性高估30%（speed_multiplier从1.3恢复为1.0）。

   **⚠️ 代破效果（DESTROY_SUBSTITUTE）的 spell_speed 覆盖规则**：若效果文本匹配代破模式（含"作为代替"+"取除"/"送去墓地"等），**必须强制改写为 spell_speed=0**（不进入连锁）。代破是自动适用的永续类效果。

   **⚠️ ON_DAMAGE_STEP 子类型继承链澄清（P42修正）**：伤害步骤中触发的怪兽诱发效果（如"被战斗破坏时发动"）是 spell_speed=1（怪兽诱发效果默认）。伤害步骤可以在双方回合发生，但这只影响 timing_window_multiplier 的取值（取双方回合的OR概率），不影响 spell_speed。若文本明确声明"对方回合也能发动"等Quick Effect关键词→spell_speed=2。若怪兽效果在伤害步骤的触发窗口要求己方怪兽必须为参战方（如"这张卡以外的自己怪兽进行战斗"），则即使对方攻击己方怪兽时也会进入伤害步骤，spell_speed 仍为SS1但可触发——这是事件自身属性，非Quick Effect标识。

3. **排除名单**（以下触发条件天然 spell_speed=1，不适用任何SS2推演）：
   `ON_MAIN_PHASE`, `ON_BATTLE_PHASE`, `ON_END_PHASE`, `ON_STANDBY_PHASE`,
   `IGNITION`, `PASSIVE`, `ON_SUMMON`, `ON_PENDULUM_SUMMON`,
   `ON_SYNCHRO_SUMMON`, `ON_FUSION_SUMMON`, `ON_XYZ_SUMMON`, `ON_LINK_SUMMON`, `ON_RITUAL_SUMMON`,
   `ON_FLIP_SUMMON`, `ON_FLIP`,
   `CONDITIONAL_IGNITION_FROM_*`, `IGNITION_FROM_HAND`, `IGNITION_FROM_PENDULUM_ZONE`
   > 怪兽效果默认 spell_speed=1。仅当文本含Quick Effect关键词（"对方回合也能发动"等）或卡片为陷阱/速攻魔法时才为SS2/SS3。

3.1 **ON_BATTLE_DESTROYED_OPPONENT_MONSTER**：
   此触发条件表示"自己战斗破坏对方怪兽"——主动触发，仅在己方回合攻击时发生。默认 spell_speed=1。若效果文本含"对方回合也能发动" → spell_speed=2。

4. **ON_SPECIAL_SUMMON / ON_SPECIAL_SUMMON_ATTEMPT**：
   - ON_SPECIAL_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合特召的卡 → spell_speed=2
   - ON_SPECIAL_SUMMON_ATTEMPT: **始终 spell_speed=2**（召唤之际的窗口仅在召唤行为进行中可用，且触发条件含"对方"→天然指定对方回合事件）

4.1 **ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON / ON_XYZ_SUMMON / ON_LINK_SUMMON / ON_RITUAL_SUMMON / ON_PENDULUM_SUMMON（P17修复）**：
   - 默认 spell_speed=1（怪兽诱发效果），若文本含Quick Effect关键词 → spell_speed=2
   - ON_RITUAL_SUMMON: 默认 spell_speed=1（仪式召唤始终在己方回合）
   - ON_PENDULUM_SUMMON: 默认 spell_speed=1（灵摆召唤仅在己方主要阶段）
   - **"对方"关键词检测规则**（P16修复·P48增强·EMP-3）**：若触发条件文本中含有"对方"（如"对方特殊召唤之际"、"对方怪兽召唤时"等），且该事件天然发生在对方回合（如召唤、攻击宣言、效果发动等对方主动操作），则**直接推演 spell_speed≥2**。判定方式：(1) 提取 condition_text 中是否含"对方"；(2) 判断该触发事件是否由对方主动行为引发；(3) 若是 → spell_speed = 2（或3，若文本含"才能发动"且卡为反击陷阱）。**P48增强（EMP-3）**：正则从 `对方(?:特殊召唤|召唤|把怪兽|把卡|发动|进行)` 放宽为 `对方.{0,15}(?:特殊召唤|召唤|把怪兽|把卡|发动|进行)`——允许"对方"与动作词之间最多15个字符的中间修饰文本，覆盖"对方场上的怪兽的效果发动时"等语序（"场上"位于"对方"和"发动"之间）。影响~50+张使用复杂状语修饰的Quick Effect卡片 |

| 枚举值 | 中文文本模式 | 说明 |
|--------|-------------|------|
| ON_SUMMON | "召唤成功时/场合" | 含通常召唤、反转召唤、特殊召唤 |
| ON_NORMAL_SUMMON | "通常召唤成功时/场合" | 仅通常召唤（表格中未列全，完整匹配见附录A） |
| ON_SPECIAL_SUMMON | "特殊召唤成功时/场合" | |
| ON_PENDULUM_SUMMON | "灵摆召唤成功时/场合" | 灵摆召唤是特殊召唤的子集，但触发概率显著低于普通特召（需凑齐两个刻度+手中有对应等级怪兽）。在 §2.4 触发概率推演中，ON_PENDULUM_SUMMON 的触发概率 = ON_SPECIAL_SUMMON 概率 × 0.35（灵摆召唤的额外门槛）。spell_speed=1（灵摆召唤仅在己方主要阶段可执行） |
| ON_FLIP_SUMMON | "反转召唤成功时/场合" | 仅主动反转召唤操作时触发（玩家主动操作）。区别于 ON_FLIP（经典反转触发，覆盖反转召唤+被战斗翻开+被效果翻开）。spell_speed=1（反转召唤仅在己方主要阶段可主动执行） |
| ON_FLIP | "反转[：:]"（文本以"反转："开头） | **经典FLIP触发（P26新增·G2修复）**：卡从里侧变为表侧的任何情形——含反转召唤、被战斗翻开、被效果翻开。这是FLIP效果怪兽的标准格式，比 ON_FLIP_SUMMON（仅反转召唤）的触发范围更广。触发概率 = 反转召唤概率(0.20) OR 被战斗翻开概率(0.30) OR 被效果翻开概率(0.15) = 1-(1-0.20)×(1-0.30)×(1-0.15) ≈ 0.524，保守取 0.42。spell_speed=1（FLIP效果是诱发效果，非诱发即时效果，仅在满足时机时可发动）。**可主动触发修正**：盖放是主动的（玩家选择里侧守备表示通常召唤/盖放），但"翻开"需要等待下回合或对方攻击——不完全可控。可主动触发修正 = ×1.2。**timing_word处理**：FLIP效果的"反转："无"时"或"场合"关键字，应硬编码为 IF 语义（OCG规则中FLIP效果在反转后必然发动，不miss timing），timing_word_multiplier=1.0。**frequency物理限制**：FLIP怪兽一旦表侧表示在场，无法再次反转（除非通过卡的效果再次变为里侧再翻开），这是物理限制而非文本限制。对 is_flip=True 且 frequency_restriction==NO_RESTRICTION 的怪兽，frequency_multiplier 自动修正为 ×1.5（见§3.5） |
| ON_SYNCHRO_SUMMON | "同调召唤成功时/场合" | **同调召唤作为触发条件**（P17修复）：同调召唤是特殊召唤的子集，但触发窗口比泛用特召窄。同调召唤仅在己方主要阶段可执行（除非有"对方回合同调召唤"类效果），需要场上存在调整怪兽+非调整怪兽（等级合计=目标等级），且不消耗通召权。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.40（同调召唤的额外门槛：需调整+非调整同时在场+等级匹配）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合同调召唤的卡（如"紧急同调"）→ spell_speed=2。详见 §3.3 时机窗口乘数表。**自身上场触发 vs 任意触发区分（P18修复）**：若文本明确为"这张卡同调召唤成功时"（自身）而非"怪兽同调召唤成功时"（任意），则 timing_window_multiplier 额外 ×0.65（自身约束使窗口更窄——必须此卡自身被同调召唤，而非任意同调召唤）。区分正则：含"这张卡"+"同调召唤成功"= 自身约束；不含"这张卡"= 泛用触发 |
| ON_FUSION_SUMMON | "融合召唤成功时/场合" | **融合召唤作为触发条件**（P17修复）：融合召唤需要融合魔法/效果+素材，触发概率 = ON_SPECIAL_SUMMON 概率 × 0.38（融合的额外门槛：需特定魔法/效果+素材在手/场上）。spell_speed=1（默认仅在己方回合触发）。**自身约束区分（P18修复）**：同 ON_SYNCHRO_SUMMON 规则 |
| ON_XYZ_SUMMON | "超量召唤成功时/场合" | **超量召唤作为触发条件**（P17修复）：超量召唤需要同等级怪兽2只以上在场，触发概率 = ON_SPECIAL_SUMMON 概率 × 0.45（超量门槛略低于同调/融合，因不需调整/魔法卡）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合超量召唤的卡（如"超量叠光延迟"类效果）→ spell_speed=2。**自身约束区分（P18修复）**：同 ON_SYNCHRO_SUMMON 规则 |
| ON_LINK_SUMMON | "链接召唤成功时/场合" | **链接召唤作为触发条件**（P17修复）：链接召唤需要任意怪兽凑齐LINK值，门槛最低。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.55（链接召唤门槛最低：不需调整/魔法/同等级）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合链接召唤的卡（如"I:P伪装舞会莱娜"类效果）→ spell_speed=2。**自身约束区分（P18修复）**：若文本为"这张卡连接召唤的场合"（自身召唤触发），timing_window_multiplier 额外 ×0.65（必须此卡自身被链接召唤，而非场上任意链接召唤）。泛用链接触发（如"怪兽链接召唤成功时"）不适用此折扣。区分正则：含"这张卡"+"链接/连接召唤"= 自身约束；不含= 泛用触发 |
| ON_RITUAL_SUMMON | "仪式召唤成功时/场合" | **仪式召唤作为触发条件**（P17修复）：仪式召唤需要仪式魔法+素材。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.30（仪式召唤额外门槛最高：需特定仪式魔法+凑齐素材等级）。spell_speed=1（默认仅在己方回合触发）。**自身约束区分（P18修复）**：同 ON_SYNCHRO_SUMMON 规则 |
| ON_SPECIAL_SUMMON_ATTEMPT | "对方只把怪兽1只特殊召唤之际" / "对方特殊召唤之际" / "怪兽特殊召唤之际" | **召唤之际（召唤无效窗口）**：比 ON_SPECIAL_SUMMON（召唤成功时）更窄的窗口，在召唤行为正在发生但尚未成功时发动。类似于反击陷阱的"发动之际"窗口。timing_window_multiplier = 0.10（极窄窗口，仅次于伤害计算时的 0.15）。默认 spell_speed=2（只能在召唤发生过程中响应，通常发生在对方回合）。详见 §3.3 时机窗口乘数表 |
| ON_SUMMON_ATTEMPT | "召唤·反转召唤·特殊召唤之际" / "召唤之际" / "灵摆召唤之际" | **泛用召唤之际（全三态召唤无效窗口，补设计2026-08-15）**：覆盖通常/反转/特殊召唤三种召唤尝试窗口，比 ON_SPECIAL_SUMMON_ATTEMPT（仅特殊召唤）宽——含通常召唤尝试（己方回合也可反制通召）。timing_window_multiplier = 0.15。默认 spell_speed=2。判定：纯"特殊召唤之际"（非"召唤·…·"复合）→ ON_SPECIAL_SUMMON_ATTEMPT；含通常/反转召唤的复合"之际"→ ON_SUMMON_ATTEMPT |
| ON_SENT_TO_GY | "被送去墓地时/场合" | 从场上 |
| ON_DESTROYED | "被破坏时/场合" | 区分战斗破坏和效果破坏 |
| ON_BATTLE_DESTROYED | "被战斗破坏时/场合" | |
| ON_EFFECT_DESTROYED | "被效果破坏时/场合" | **P48-FIX-1·正则句法泛化**："被效果破坏"的文本模式包含多种施动者名词变体，框架使用泛化正则 `被.{0,8}的?效果破坏` 覆盖全部变体：(a) `被效果破坏`（无施动者）；(b) `被对方的效果破坏`（对方施动）；(c) `被卡的效果破坏`（泛指名词"卡"施动，如薰风松鼠全系列）；(d) `被怪兽的效果破坏`（泛指"怪兽"施动）；(e) `被魔法卡的效果破坏`； (f) `被陷阱卡的效果破坏`。泛化后.{0,8}接受任意0~8字符的施动者名词嵌入，确保早期OCG非PSCT格式卡片不被错误回退为IGNITION。影响范围：~100+张。**P48-FIX-5·主动触发修正**：ON_EFFECT_DESTROYED添加可主动触发修正×1.5——玩家可通过使用己方卡的效果主动破坏C来触发（自毁→浮游链），不依赖对手的去除行为。此修正与timing_window基础值（0.35）相乘→0.525。若同时考虑对手效果破坏的被动路径（对方去除C），综合触发概率=1-(1-0.525)×(1-0.35)=0.691。详见§3.3时机窗口的PROACTIVE_TRIGGERS表 |
| ON_BATTLE_DESTROYED_OPPONENT_MONSTER | "这张卡战斗破坏对方怪兽时/场合" / "战斗破坏对方怪兽时" | **主动触发**：自己战斗破坏对方怪兽（非被动被战破）。玩家可选择攻击目标，故有主动性。spell_speed=1（默认在己方回合攻击时触发，若文本含"对方回合也能发动"则为2）。timing_window_multiplier=0.35（战斗破坏窗口）。可主动触发修正 ×1.5。区别于 ON_BATTLE_DESTROYED（被动被战斗破坏）和 ON_DAMAGE_STEP_AFTER（伤害计算后，窗口类似但触发条件完全不同）。正则：`这张卡战斗破坏(对方)?怪兽时/场合` / `(自己的)?怪兽战斗破坏对方怪兽时/场合` |
| **ON_BATTLE_DESTROYED_MONSTER_ALL** | **"怪兽的战斗让怪兽被破坏时/场合" / "怪兽战斗破坏怪兽时/场合"** | **P49-FIX-2·非自身主语战破触发——泛用版**：触发事件的主体不是"这张卡"，而是"任意（或满足scope的）怪兽"。覆盖第12期OCG使役式措辞"X的战斗让Y被破坏"和直陈式"X战斗破坏Y"两种句式。此枚举的核心区别：(1) 触发主语非C自身——C仅为监视者；(2) 被破坏对象不限owner——可以是对方怪兽也可以是己方怪兽；(3) 须配合TriggerConstraint/scope进一步限缩触发源（如字段、种族等）。timing_window_multiplier=0.30（任意怪兽战破的窗口，比自身作为参战方的ON_BATTLE_DESTROYED_OPPONENT_MONSTER的0.35略低，因为触发更被动——依赖他人行动）。可主动触发修正×1.35（玩家可通过己方怪兽选择攻击目标来创造此事件）。提取正则：
> - 使役式（第12期）：`(\S+?)的战斗让怪兽被破坏(?:送去墓地)?的?时/?(?:场合)` / `(\S+?)怪兽的战斗让(?:对方)?怪兽被破坏(?:的)?场合`
> - 直陈式（通用）：`(\S+?)怪兽战斗破坏(?:对方)?怪兽时/场合`
> - 提取scope规则：若触发源主语前有字段「XX」→ 结合ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER；若触发源主语前有种族名→结合TRIGGER_SOURCE_SCOPE(RACE)；若有"自己的"→附加OWN_MONSTER TriggerConstraint（timing_window额外×0.85，仅己方怪兽战破才触发）。详见P49-FIX-11 |
| **ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER** | **"自己的「XX」怪兽的战斗让怪兽被破坏时/场合" / "自己的「XX」怪兽战斗破坏怪兽时/场合"** | **P49-FIX-2·字段约束版**：ON_BATTLE_DESTROYED_MONSTER_ALL的子类型——触发源被限定为特定字段的己方怪兽。timing_window = 0.30 × ARCHETYPE scope quality(×0.65) × OWN_MONSTER(×0.85) ≈ 0.166。可主动触发修正×1.35→约0.224。此枚举用于精确匹配"自己的「淘气仙星」怪兽的战斗让怪兽被破坏时"等字段约束战破触发。提取正则：`自己的「([^」]+)」怪兽的战斗让怪兽被破坏(?:的)?时/?(?:场合)` / `自己的「([^」]+)」怪兽战斗破坏(?:对方)?怪兽时/场合`。scope部分存入trigger_source_scope（ARCHETYPE,"淘气仙星"），quality_multiplier=×0.65（见P49-FIX-10） |
| ON_DESTROYED_BY_OPPONENT_EFFECT | "被对方的效果破坏时/场合" | 仅对方效果破坏 |
| ON_DESTROYED_BY_OPPONENT_BATTLE | "被对方战斗破坏时/场合" | 仅对方战斗破坏 |
| ON_LEFT_FIELD_BY_OPPONENT | "因对方从场上离开时/场合" | 因对方行为离场 |
| ON_BANISHED | "被除外时/场合" | **P25修复·GAP-5·P42修正**：新增 sub_type 拆分以区分"从何处除外"的触发约束。默认 spell_speed=1（怪兽诱发效果）。sub_type 枚举： |
| ON_BANISHED_FROM_HAND | "从手卡被除外时/场合" | 仅当卡从手卡被除外时触发（如对方发动"墓穴的指名者"、自身作为代破代价从手卡除外等）。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.22（手卡除外事件较场上除外更罕见）。提取正则：`从手卡除外的场合` / `从手卡被除外的场合` |
| ON_BANISHED_FROM_GY | "从墓地除外的场合" | 仅当卡从墓地除外的场合触发。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.28（墓地除外比手卡除外略常见，因 D.D.乌鸦类手坑在环境中的使用频率）。提取正则：`从墓地除外的场合` / `从墓地·手卡除外的场合`（复合来源详见下一行） |
| ON_BANISHED_FROM_HAND_GY | "从手卡·墓地除外的场合" | 复合来源除外触发。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.25（手卡+墓地复合来源，取两者概率加权：0.4×0.22 + 0.6×0.28 = 0.256）。提取正则：`从手卡·墓地除外的场合` / `从手卡·墓地(被)?除外的场合` |
| ON_BANISHED_FROM_FIELD | "从场上除外的场合" | 仅当卡从场上除外的场合触发。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.35（场上除外最常见，因"大逮捕"类、墓穴类、除外系去除等）。提取正则：`从场上除外的场合` / `从自己场上除外的场合` |
| ON_BANISHED_FROM_DECK | "从卡组除外的场合" | 极罕见触发条件（如被"强欲而贪欲之壶"里侧除外）。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.10（极窄窗口）。提取正则：`从卡组除外的场合` / `从卡组(被)?里侧除外的场合` |
| ON_BANISHED | "被除外时/场合"（无来源限定） | 默认泛用匹配，覆盖所有除外事件。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.30（泛用除外触发）。若文本含"从手卡·墓地除外的场合"等来源限定 → 自动匹配更具体的 sub_type；若无来源限定 → 使用泛用 ON_BANISHED。判定优先级：来源限定模式 > 泛用 ON_BANISHED 模式 |

#### 2.3.2 元效果子系统（Meta-Effect Subsystem·P54新增·ARCH-1）

> **设计目的**：框架的spell_speed推演规则（§2.3.1）将spell_speed建模为每张卡独立、解析时静态确定的属性。但部分效果（如自奏圣乐·通天塔的"自己场上的连接怪兽以及自己墓地的怪兽发动的效果变成对方回合也能发动"）在运行时修改其他卡效果的属性。此类"元效果"（Meta-Effect）——即"效果的效果"——需要对框架的spell_speed模型进行根本性扩展，使其从静态属性变为可被运行时修改的属性。

##### 2.3.2.1 元效果类型枚举

| 元效果类型 | 枚举值 | 说明 | base_value |
|-----------|--------|------|-----------|
| **spell_speed升级** | `META_SPELL_SPEED_UPGRADE` | 将其他卡效果从SS1升级为SS2（"变成对方回合也能发动"）。这是自奏圣乐通天塔的典范元效果。 | 3.0~5.0（取决于被升级卡的数量与价值） |
| **spell_speed降级** | `META_SPELL_SPEED_DOWNGRADE` | 将其他卡效果从SS2降为SS1（"不能对应这张卡的效果发动把效果发动"等反制类）。 | 2.0~3.0 |
| **激活时机扩展** | `META_ACTIVATION_TIMING_EXPAND` | 扩展其他效果的可用时间窗口（如在对方回合、战斗阶段等也可发动）。与spell_speed升级有重叠但更广义——可影响"仅在自己主要阶段"→"双方主要阶段"等。 | 2.0~4.0 |
| **保护/免疫赋予** | `META_PROTECTION_GRANT` | 赋予其他卡免疫/抗性/不可被取对象等保护属性（区别于H2自免疫——此维度建模"赋予他者抗性"而非"自身抗性"）。如"只要这张卡在场上存在，自己场上的XX怪兽不会成为对方效果的对象"。 | 1.5~3.5 |
| **ATK/DEF光环** | `META_ATK_DEF_AURA` | 光环型ATK/DEF修改——影响场上满足scope的其他怪兽的ATK/DEF。原PASSIVE ATK_GAIN的通用化升级。如"自己场上的暗属性怪兽攻击力上升500"。 | 0.5~2.0 |
| **效果无效化免疫赋予** | `META_NEGATION_IMMUNITY_GRANT` | 赋予其他卡"效果不会被无效化"的属性。与META_PROTECTION_GRANT的子类型。 | 2.0~3.0 |

##### 2.3.2.2 元效果价值计算

元效果的价值**不由自身文本决定**，而由**被影响的卡片集合的价值增量**决定。计算流程：

```python
def calculate_meta_effect_value(C, D, meta_type, affected_scope):
    """
    计算C的元效果对D中其他卡产生的总价值。

    参数:
        C: 持有元效果的卡片
        D: 己方卡组
        meta_type: 元效果类型（如META_SPELL_SPEED_UPGRADE）
        affected_scope: 被影响卡的范围描述（如"自己场上的连接怪兽"+"自己墓地的自奏怪兽"）

    返回: 元效果的总ICP贡献
    """
    total_value = 0.0
    affected_cards = []

    # 1. 确定受影响卡集合
    for each card X in D (X != C):
        if scope_matches(X, affected_scope):
            affected_cards.append(X)

    # 2. 计算每张受影响卡的价值增量
    for each X in affected_cards:
        if meta_type == META_SPELL_SPEED_UPGRADE:
            # spell_speed升级：X的每个SS1效果→临时变为SS2
            for each effect in X.effects:
                if effect.spell_speed == 1:
                    # SS1→SS2：speed_multiplier从1.0→1.3，增量=0.3
                    # 但实际中并非所有效果都受益——仅对方回合有意义的受惠
                    if effect_can_be_useful_in_opponent_turn(effect):
                        value_delta = effect.ICP_before_speed_mult * 0.3
                        # 乘以可达性：X被C的元效果覆盖到的概率
                        reachability = calculate_reachability(C, X, affected_scope)
                        total_value += value_delta * reachability

        elif meta_type == META_PROTECTION_GRANT:
            # 保护赋予：X获得额外保护→X的VUL降低
            vul_delta = calculate_vul_improvement(X, meta_type)
            # VUL提升→ICP间接提升（VUL每降低1点≈ICP提升0.3）
            total_value += vul_delta * 0.3 * reachability

        elif meta_type == META_ATK_DEF_AURA:
            # ATK/DEF光环：直接影响OBB和MAT维度
            combat_value_added = calculate_aura_combat_value(X, C)
            total_value += combat_value_added * reachability

    # 3. 衰减因子：元效果依赖C在场上存活
    persistence_factor = calculate_persistence_factor(C)  # 基于C的VUL
    total_value *= persistence_factor

    # 4. 归一化到大卡组
    total_value /= max(len(D), 1)

    return total_value

def calculate_reachability(C, X, affected_scope):
    """
    计算卡X被C的元效果覆盖到的概率：
    - 若affected_scope=FIELD_LINKED_MONSTER→需要X在场上且是链接怪兽
    - 若affected_scope=GY_MONSTER→需要X在墓地
    - 考虑X的ISD（能否实际出场/进墓）
    """
    if affected_scope.location == FIELD:
        return X.ISD / 10.0  # ISD越高，X越容易在场上
    elif affected_scope.location == GY:
        return X.gy_path_reachability  # 进入墓地的概率
    else:
        return 0.5  # 默认

def effect_can_be_useful_in_opponent_turn(effect):
    """
    判断效果在对方回合是否有用：
    - 触发效果(ON_*)→在对方回合触发时天然有用（阻抗/干扰）
    - IGNITION效果→对方回合无用（只能在己方主要阶段发动）
    - CONDITIONAL_IGNITION_FROM_GY→升级SS2后在对方回合极其有用（墓地阻抗）
    """
    if effect.trigger_condition in [
        'CONDITIONAL_IGNITION_FROM_GY', 'CONDITIONAL_IGNITION_FROM_BANISH',
        'CONDITIONAL_IGNITION_FROM_HAND', 'IGNITION_FROM_HAND'
    ]:
        return True  # 起动效果→SS2后成为Quick Effect阻抗
    elif effect.trigger_condition and effect.trigger_condition.startswith('ON_'):
        return True  # 触发效果在对方回合发动也是阻抗
    else:
        return False
```

##### 2.3.2.3 通天塔（Babel）实例计算

以自奏圣乐·通天塔为典范示例：

```
C = 通天塔（场地魔法）
affected_scope = {
    scope_1: FIELD_LINKED_MONSTER（自己场上的连接怪兽）,
    scope_2: GY_MONSTER_WITH_ARCHETYPE（自己墓地的自奏圣乐怪兽）
}
meta_type = META_SPELL_SPEED_UPGRADE

# 假设D中有以下被影响卡：
# - 伽拉忒亚(Link-2, 场上) → 效果①:SS2已有(I:P在场时)→不受益
#                                      效果②:SS1→升级到SS2→DB增量=
# - 嬉游曲恶魔(墓地) → CONDITIONAL_IGNITION_FROM_GY→SS1→升级到SS2
#   → speed_multiplier: 1.0→1.3, DB维度从≈0（仅己方回合可用）→≈3.0（对方回合阻抗）
# - 卡农曲大炮(墓地) → 同上
# - 谐谑曲骷髅(墓地) → 同上

# 总价值计算：
total_value = sum([
    X.delta_DB × reachability for X in affected_cards
]) × persistence_factor
# ≈ (3.0×0.7 + 3.0×0.65 + 3.0×0.65 + 3.0×0.65) × 0.85 / len(D)
# ≈ 7.95 × 0.85 / 20 ≈ 0.338

# 此价值纳入通天塔的ICP：通天塔自身effect原子≈0（PASSIVE无正收益原子），
# 但MetaEffectGrant贡献≈3.5（归一化后），使其ICP从"近乎0"变为"合理高分"
```

##### 2.3.2.4 MetaEffectGrant 原子类型

在§3.2.1原子类型枚举中新增EE类型——MetaEffectGrant：

```
MetaEffectGrant {
    atom_type: EE
    meta_type: Enum  # META_SPELL_SPEED_UPGRADE / META_ACTIVATION_TIMING_EXPAND / META_PROTECTION_GRANT / META_ATK_DEF_AURA / META_NEGATION_IMMUNITY_GRANT
    affected_scope: List[ScopeCondition]  # 被影响卡的范围条件
    grant_value: float  # 赋予的每张受影响卡的平均价值增量（从计算流程得出）
    persistence_factor: float  # 元效果持续期间C的存活概率（基于C的VUL）
    is_passive: bool  # True=永续型(PASSIVE_META_GRANT)，False=一次性赋予
    spell_speed: int  # 0（不进入连锁，永续适用）
}

base_value = grant_value × num_affected_cards_expected × persistence_factor
# 归一化：除以D大小以反映"在大卡组中的相对价值"
# META_SPELL_SPEED_UPGRADE的典型base_value: 3.0~5.0
# META_PROTECTION_GRANT的典型base_value: 1.5~3.5
# META_ATK_DEF_AURA的典型base_value: 0.5~2.0
```

##### 2.3.2.5 元效果与SYN/DB维度的联动

元效果的价值在ICP中直接体现（作为MetaEffectGrant原子的ICP贡献），同时联动以下维度：

- **SYN维度（§5.10）**：新增meta_effect_synergy——C的元效果赋予X属性→X的价值提升反映为C→X的TO（触发出）贡献。元效果是"赋能型"TO——C不是直接触发X的效果，而是让X的效果变得更有价值。
- **DB维度（§6.1）**：META_SPELL_SPEED_UPGRADE直接影响被升级卡的DB值——SS1→SS2使原本"仅己方回合可用"的效果变为"对方回合阻抗"，DB值从几乎0跃升到可观的干扰值。这是通天塔在DB维度上最重要的贡献。
- **MAT维度（§6.4）**：元效果在对手卡组已知时，评估对手是否有应对C的手段（如去除场地魔法→通天塔失效→所有升级全部回退）。

#### 2.3.3 PASSIVE_META_GRANT 触发条件（P54新增·FIX-7）

> PASSIVE_META_GRANT是PASSIVE的子类型——元效果以永续方式持续赋予其他卡属性，不进入连锁。

**检测规则**：

```python
def detect_passive_meta_grant(effect_text):
    """
    检测效果文本中的"赋予他者属性"模式（区别于"自身属性修改"的PASSIVE）
    """
    patterns = [
        # 模式1：自己场上/墓地的[scope]怪兽发动的效果变成[属性]
        (r'自己场上的(.+?)怪兽发动的效果变[成为](.+?)[。．.]', 'FIELD'),
        (r'自己墓地的(.+?)怪兽发动的效果变[成为](.+?)[。．.]', 'GY'),
        # 模式2：只要这张卡在[区域]存在，自己场上的[scope]怪兽[获得属性]
        (r'自己场上的(.+?)怪兽(?:不?会?)(?:成为|被)(.+?)[。．.]', 'FIELD'),
        # 模式3：自己场上的[scope]怪兽的攻击力·守备力上升[数值]
        (r'自己场上的(.+?)怪兽的攻击力(?:·守备力)?上升(\d+)', 'FIELD_ATK_AURA'),
    ]

    for pattern, location_hint in patterns:
        match = re.search(pattern, effect_text)
        if match:
            scope_desc = match.group(1)
            property_desc = match.group(2) if len(match.groups()) >= 2 else match.group(0)
            # 解析property_desc确定meta_type
            if '对方回合也能发动' in property_desc or '变成.*回合.*发动' in property_desc:
                meta_type = META_SPELL_SPEED_UPGRADE
            elif '不会成为' in property_desc or '不能成为' in property_desc:
                meta_type = META_PROTECTION_GRANT
            elif '不会被无效' in property_desc:
                meta_type = META_NEGATION_IMMUNITY_GRANT
            elif '上升' in property_desc or '下降' in property_desc:
                meta_type = META_ATK_DEF_AURA
            else:
                meta_type = META_ACTIVATION_TIMING_EXPAND  # 默认

            return PASSIVE_META_GRANT(meta_type, scope_desc, location_hint)

    return None  # 非元效果
```

PASSIVE_META_GRANT的spell_speed=0（不进入连锁），timing_window=1.0（持续适用，但受C自身VUL折扣）。

---

### 2.4 触发条件（Trigger Condition）

> **2026-08-11 表示迁移**：触发条件不再是 `Effect.trigger_condition` 字段，而是 `Effect.atoms` 里的
> **`TRIGGER_<NAME>` 原子**（每枚举一个原子类型，`AtomSpec(base=0, category="trigger", produces_events=[])`，
> 全量目录见 `registry/atom_catalog/_data_d.py`）。主枚举编码在原子类型名（单真源）；
> 家族结构（compound/alt/constraint/subject/on_targeted_sub_type）进原子 payload `TriggerDecl`。
> **UNKNOWN 不建原子**（无触发机制的效果无 TRIGGER 原子，`get_trigger_condition` 返回 UNKNOWN 兜底）。
> 消费方经 `model/card/_trigger_access.py` 读；下游表（`TIMING_WINDOW_MULTIPLIER` / `TI_TRIGGER_PROBABILITY` /
> `_ATOM_TO_TRIGGER_MAP` / `event_dependency_map`）仍按枚举名 key，零改动。下表枚举语义仍适用。

> **code_gen_ident 全量目录（Phase B 对齐代码 `scorer/model/card/_enums_trigger.py`，P52-ARCH-5）**：下表为代码枚举全部成员（98），语义取自代码注释；「留白」= 框架正文尚无该成员设计定义值，属 Phase B 待补。

| code_gen_ident | 语义（代码注释） | 定义状态 |
|----------------|------------------|----------|
| IGNITION |  | 见正文 |
| IGNITION_FROM_HAND |  | 见正文 |
| IGNITION_FROM_PENDULUM_ZONE |  | 见正文 |
| ON_ACTIVATION |  | 见正文 |
| ON_ACTIVATION_CONDITIONAL |  | 见正文 |
| ON_SUMMON |  | 见正文 |
| ON_NORMAL_SUMMON |  | 见正文 |
| ON_SPECIAL_SUMMON |  | 见正文 |
| ON_PENDULUM_SUMMON |  | 见正文 |
| ON_SYNCHRO_SUMMON |  | 见正文 |
| ON_FUSION_SUMMON |  | 见正文 |
| ON_XYZ_SUMMON |  | 见正文 |
| ON_LINK_SUMMON |  | 见正文 |
| ON_RITUAL_SUMMON |  | 见正文 |
| ON_FLIP_SUMMON |  | 见正文 |
| ON_FLIP |  | 见正文 |
| ON_SPECIAL_SUMMON_ATTEMPT |  | 见正文 |
| ON_SUMMON_ATTEMPT |  | 见正文 |
| ON_DESTROYED |  | 见正文 |
| ON_BATTLE_DESTROYED |  | 见正文 |
| ON_EFFECT_DESTROYED |  | 见正文 |
| ON_DESTROYED_BY_OPPONENT |  | 见正文 |
| ON_DESTROYED_BY_OPPONENT_EFFECT |  | 见正文 |
| ON_DESTROYED_BY_OPPONENT_BATTLE |  | 见正文 |
| ON_DESTROYED_BY_OWN |  | 见正文 |
| ON_SENT_TO_GY_BY_OPPONENT |  | 见正文 |
| ON_SENT_TO_GY_BY_OWN |  | 见正文 |
| ON_BANISHED_BY_OPPONENT |  | 见正文 |
| ON_LEFT_FIELD_BY_OPPONENT |  | 见正文 |
| ON_SENT_TO_GY |  | 见正文 |
| FLOAT_SENT_TO_GY | spec §5.5 R12: 遗言型送墓触发（浮游送墓） | 见正文 |
| ON_LEAVE_FIELD |  | 见正文 |
| ON_BANISHED |  | 见正文 |
| ON_BANISHED_FROM_HAND |  | 见正文 |
| ON_BANISHED_FROM_GY |  | 见正文 |
| ON_BANISHED_FROM_HAND_GY |  | 见正文 |
| ON_BANISHED_FROM_FIELD |  | 见正文 |
| ON_BANISHED_FROM_DECK |  | 见正文 |
| ON_TRIBUTED |  | 见正文 |
| ON_RETURNED_TO_HAND |  | 见正文 |
| ON_RETURNED_TO_DECK |  | 见正文 |
| ON_USED_AS_MATERIAL |  | 见正文 |
| ON_ATTACK_DECLARED |  | 见正文 |
| ON_BATTLE_DAMAGE |  | 见正文 |
| ON_BATTLE_DESTROYED_OPPONENT_MONSTER |  | 见正文 |
| ON_DAMAGE_STEP |  | 见正文 |
| ON_DAMAGE_STEP_START |  | 见正文 |
| ON_DAMAGE_STEP_CALC |  | 见正文 |
| ON_DAMAGE_STEP_AFTER |  | 见正文 |
| ON_DAMAGE_STEP_END |  | 见正文 |
| ON_OTHER_CARD_ACTIVATE |  | 见正文 |
| ON_TARGETED |  | 见正文 |
| ON_CHAIN |  | 见正文 |
| ON_EQUIPPED |  | 见正文 |
| ON_EFFECT_DAMAGE |  | 见正文 |
| ON_DETACHED_AS_XYZ_MATERIAL |  | 见正文 |
| ON_ATTACHED_AS_XYZ_MATERIAL |  | 见正文 |
| ON_END_PHASE |  | 见正文 |
| ON_STANDBY_PHASE |  | 见正文 |
| ON_MAIN_PHASE |  | 见正文 |
| ON_BATTLE_PHASE |  | 见正文 |
| ON_DRAW |  | 见正文 |
| ON_DISCARD |  | 见正文 |
| ON_LP_CHANGE |  | 见正文 |
| PASSIVE |  | 见正文 |
| PASSIVE_SUBSTITUTE |  | 见正文 |
| ON_ANY |  | 见正文 |
| CONDITIONAL_IGNITION_FROM_HAND |  | 见正文 |
| CONDITIONAL_IGNITION_FROM_GY |  | 见正文 |
| CONDITIONAL_IGNITION_FROM_HAND_GY |  | 见正文 |
| CONDITIONAL_IGNITION_FROM_BANISH |  | 见正文 |
| CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE |  | 见正文 |
| AUTO_APPLY_ON_SUMMON |  | 见正文 |
| AUTO_APPLY_FLAG_THEN_TRIGGER |  | 见正文 |
| PENDULUM_SCALE_PASSIVE |  | 见正文 |
| RITUAL_CONDITION |  | 见正文 |
| FIELD_ARCHETYPE_LIMIT | P50-ARCH-1: 字段级场上数量锁（场域状态约束，spell_speed=0） | 见正文 |
| NAME_ON_FIELD_LIMIT | P50-ARCH-1: 同名在场限制（场域状态约束，spell_speed=0） | 见正文 |
| CARD_TYPE_ON_FIELD_LIMIT | P50-ARCH-1: 卡片类型在场限制（场域状态约束，spell_speed=0） | 见正文 |
| INHERENT_SUMMON |  | 见正文 |
| SUMMON_RULE |  | 见正文 |
| USE_RESTRICTION |  | 见正文 |
| USE_FACILITATION |  | 见正文 |
| NAME_TREATED_AS_ARCHETYPE |  | 见正文 |
| NAME_TREATED_AS_SPECIFIC_CARD |  | 见正文 |
| SELF_SPECIAL_SUMMONS_EXACT_NAME |  | 见正文 |
| ON_ADDED_TO_HAND | P60-TI-ALIGN: 检索/加入手卡触发（§2.4 atom→trigger 表：SEARCH产出→ON_ADDED_TO_HAND） | 见正文 |
| ON_BATTLE_DESTROYED_MONSTER_ALL | P49-FIX-2: 非自身主语战斗破坏触发 | 见正文 |
| ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER |  | 见正文 |
| ON_EFFECT_TARGETING_ARCHETYPE | P57-ARCH-2: 观察者型触发条件族 | 见正文 |
| ON_EFFECT_TARGETING_EXACT_NAME |  | 见正文 |
| ON_EFFECT_TARGETING_CARD_TYPE |  | 见正文 |
| ON_ANY_EFFECT_TARGETING |  | 见正文 |
| CONDITIONAL_NORMAL_SUMMON_MODIFICATION | P51-ARCH-1: 条件性通常召唤规则变更 | 见正文 |
| PASSIVE_CONDITIONAL_SELF_RESTRICTION | P51-ARCH-2: 条件性自身行为限制 | 见正文 |
| PASSIVE_CONDITIONAL_SELF_DESTROY | P50-ARCH-1: 状态条件自毁（环境依赖型持续脆弱性——spell_speed=0） | 见正文 |
| PASSIVE_META_GRANT | P54-FIX-7: PASSIVE赋予他者属性 | 见正文 |
| ON_CONTROL_TRANSFERRED | P??-FIX: 控制权转移触发（卡56514812 女忍战士） | 留白：框架正文无定义值 |
| ON_BATTLE_POSITION_CHANGE | 表示形式变更触发（卡58268433 剑齿兔） | 留白：框架正文无定义值 |
| UNKNOWN |  | 见正文 |

#### 2.4.0.3 ON_DESTROYED / ON_SENT_TO_GY / ON_BANISHED owner 细分（P45新增·GAP-7修复）

**盲区描述**：当前 ON_DESTROYED / ON_SENT_TO_GY / ON_BANISHED 不考虑破坏/送墓/除外的来源所有者（对方vs己方）。大量卡片需要区分"被对方破坏"（提供补偿）和"被己方破坏"（通常无补偿或触发自毁链）。

**owner 子类型枚举**：

| 枚举值 | 中文文本模式 | timing_window_multiplier | 说明 |
|--------|-------------|------------------------|------|
| ON_DESTROYED_BY_OPPONENT | "被对方破坏时/场合" / "被对方的效果破坏时/场合" | 0.30 | 仅被对方破坏时触发（对方需主动使用去除/战破）。spell_speed=1（怪兽诱发效果），若文本含Quick Effect关键词→spell_speed=2 |
| ON_DESTROYED_BY_OWN | "被自己的效果破坏时/场合" | 0.40 | 仅被己方效果破坏时触发（自毁链/代破触发）。可主动触发修正×1.5（玩家主动选择破坏） |
| ON_DESTROYED_BY_OPPONENT_BATTLE | "被对方战斗破坏时/场合" | 0.35 | 仅被对方怪兽战破时触发。区别于 ON_BATTLE_DESTROYED（不限对方/己方） |
| ON_DESTROYED_BY_OPPONENT_EFFECT | "被对方的效果破坏时/场合" | 0.25 | 仅被对方效果破坏时触发 |
| ON_SENT_TO_GY_BY_OPPONENT | "被对方送去墓地时/场合" / "因对方的效果送去墓地时/场合" | 0.28 | 仅被对方送墓时触发 |
| ON_SENT_TO_GY_BY_OWN | "被自己的效果送去墓地时/场合" | 0.35 | 仅被己方效果送墓时触发 |
| ON_BANISHED_BY_OPPONENT | "被对方除外时/场合" | 0.22 | 仅被对方除外时触发 |
| ON_LEFT_FIELD_BY_OPPONENT | "因对方从场上离开时/场合" | 0.30 | 含破坏/除外/弹回/解放等所有因对方导致的离场方式 |

**OR复合触发检测**：当文本为"被对方怪兽的攻击或者对方的效果破坏送去墓地的场合"时，检测到OR模态：
1. 触发条件为 ON_DESTROYED_BY_OPPONENT（合并ON_DESTROYED_BY_OPPONENT_BATTLE + ON_DESTROYED_BY_OPPONENT_EFFECT）
2. timing_window = 1-(1-0.35)×(1-0.25) = 0.513（两个owner子类型取OR概率）
3. 送墓是破坏后的必然结果（AND关系），不额外乘窗口折扣

**提取正则**：
```python
# ON_DESTROYED owner检测
(?:被|因)对方(?:怪兽的攻击|的效果)(?:破坏) → ON_DESTROYED_BY_OPPONENT
(?:被|因)对方(?:的效果)(?:破坏) → ON_DESTROYED_BY_OPPONENT_EFFECT
(?:被|因)对方(?:怪兽)(?:战斗破坏) → ON_DESTROYED_BY_OPPONENT_BATTLE
(?:被|因)(?:自己|己方)(?:的效果)(?:破坏) → ON_DESTROYED_BY_OWN
# ON_SENT_TO_GY owner检测
(?:被|因)对方.{0,10}(?:送去墓地|送入墓地) → ON_SENT_TO_GY_BY_OPPONENT
(?:被|因)(?:自己|己方).{0,10}(?:送去墓地|送入墓地) → ON_SENT_TO_GY_BY_OWN
# ON_BANISHED owner检测
(?:被|因)对方.{0,10}(?:除外) → ON_BANISHED_BY_OPPONENT
# ON_LEFT_FIELD_BY_OPPONENT检测
因对方从场上离开 → ON_LEFT_FIELD_BY_OPPONENT
```

**判定优先级**：owner细分模式 > 泛用模式。先检测owner限定词，若匹配→使用细分枚举；若无owner限定→回退到泛用ON_DESTROYED/ON_SENT_TO_GY/ON_BANISHED。
| ON_RETURNED_TO_HAND | "回到手卡时/场合" | |
| ON_RETURNED_TO_DECK | "回到卡组时/场合" | |
| ON_TRIBUTED | "被解放时/场合" | **P47补充·timing_window**：被解放触发（被动离场事件）。通常发生在：(a) 上级召唤时被作为素材解放（对手不可选，己方主动操作—可触发修正×1.5）；(b) 被效果解放cost（对方控制，不可主动触发）；(c) 代破解放自身（己方主动选择，可触发修正×1.5）。综合概率：0.25（基础窗口）× 自身约束修正(1.5，若限定自身) → 0.375（自身被解放）。若为泛用"被解放的场合"（不限自身）→ 0.20。spell_speed=1（怪兽诱发效果） |
| ON_USED_AS_MATERIAL | "作为素材送去墓地时/场合" | 同调/融合/Link 召唤用 |
| ON_EQUIPPED | "卡被装备时/场合" / "怪兽被装备卡装备的场合"（P29新增·缺口2补充·P42修正） | **装备事件触发**：场上怪兽被装备卡装备时触发。可在任意玩家的回合发生（对方发动的装备卡、我方在对方回合装备等）。spell_speed=1（怪兽诱发效果）。若文本含"对方回合也能发动"等Quick Effect关键词→ spell_speed=2。timing_window_multiplier = 0.28（装备事件比破坏/送墓更罕见）。此触发条件用于 TO 匹配——当 D 中有卡能在卡被装备时响应（如被 EQUIP_FROM_FIELD_TO_SELF 或 EQUIP_TRANSFER 装备时触发），产生协同。提取正则：`怪兽被装备卡装备的场合` / `卡被装备的场合` / `这张卡被装备卡装备时/场合` / `这张卡被「XX」装备时/场合`（若含指定卡名→ sub_type=EXACT_CARD_EQUIP，额外 ×0.60 卡名约束折扣） |
| ON_LEAVE_FIELD | "从场上离开时/场合" | 穷举见 9.1 |
| ON_ACTIVATION | "发动时/场合" | 该效果本身的发动 |
| ON_OTHER_CARD_ACTIVATE | "对方/自己把卡/效果发动时/场合" | 默认覆盖全部卡/效果类型。若触发文本含"魔法卡"→ 自动设置 sub_type=SPELL_ONLY；含"陷阱卡"→ sub_type=TRAP_ONLY；含"怪兽效果"→ sub_type=MONSTER_EFFECT_ONLY；含"怪兽的效果"→ sub_type=MONSTER_EFFECT_ONLY（日式语序变体）；含"魔法·陷阱卡"→ sub_type=SPELL_TRAP_ONLY；不含上述限定 → sub_type=ALL_CARD_TYPES。sub_type 用于：(1) 窄化 timing_window（见§3.3）：SPELL_ONLY ×0.55，TRAP_ONLY ×0.40，MONSTER_EFFECT_ONLY ×0.85，SPELL_TRAP_ONLY ×0.65，ALL_CARD_TYPES ×1.0；(2) 过滤 TI/TO 匹配（仅匹配对应卡片类型的事件） |
| ON_ATTACK_DECLARED | "攻击宣言时/场合" | |
| ON_BATTLE_DAMAGE | "给予战斗伤害时/场合" | |
| ON_DRAW | "抽卡时/场合" | |
| ON_DISCARD | "被丢弃时/场合" | |
| ON_ADDED_TO_HAND | "加入手卡时/场合" | 0.35 | **P60-TI-ALIGN 回填**：检索/加入手卡触发（SEARCH 产出 → 加入手卡事件）。timing_window=0.35（加入手卡是常见事件，见 `timing.py`）。用于 TI 匹配：当 D 中有卡能响应"加入手卡"事件时匹配。对应 §2.4 atom→trigger 表（SEARCH 产出 → ON_ADDED_TO_HAND） |
| ON_END_PHASE | "结束阶段" | |
| ON_STANDBY_PHASE | "准备阶段" | |
| ON_MAIN_PHASE | "主要阶段" | |
| ON_BATTLE_PHASE | "战斗阶段" | |
| ON_DAMAGE_STEP | "伤害步骤" | 含子步骤 |
| ON_DAMAGE_STEP_START | "伤害步骤开始时" | 子阶段① |
| ON_DAMAGE_STEP_CALC | "伤害计算时" | 子阶段③，极窄窗口 |
| ON_DAMAGE_STEP_AFTER | "伤害计算后" | 子阶段④ |
| ON_DAMAGE_STEP_END | "伤害步骤结束时" | 子阶段⑤ |
| ON_TARGETED | "被选择为对象时/场合" | **P23修复·子类型拆分**：ON_TARGETED 按取对象来源细分为 ATTACK_TARGET（攻击对象）和 EFFECT_TARGET（效果对象）。文本含"成为攻击·效果的对象时"→ sub_type=BOTH，分别计算 timing_window 后取 max。详见下文 §2.4.0.2 |
| ON_DAMAGE_STEP_START | "伤害步骤开始时" | **P30澄清·GAP-2补充·P42修正**：此触发窗口在双方回合均存在（己方攻击→己方回合伤害步骤；对方攻击→对方回合伤害步骤）。怪兽诱发效果默认 spell_speed=1。若文本含Quick Effect关键词（"对方回合也能发动"等）→ spell_speed=2。timing_window_multiplier = 0.25。若触发文本含"这张卡以外的自己怪兽进行战斗"的前导约束 → 此约束仅限参战方必须是己方怪兽，但不限定回合——对方攻击己方其他怪兽时对方回合也进入伤害步骤。可主动触发修正 ×1.5——玩家通过选择攻击/用其他怪兽主动进入战斗来触发。参见 TriggerConstraint §2.4.2 中的 SELF_MONSTER_IN_BATTLE / EXCLUDES_SELF_AS_PARTICIPANT 建模 |
| ON_LP_CHANGE | "基本分变化时/场合" | |
| ON_EFFECT_DAMAGE | "受到效果伤害时/场合" / "对方受到效果伤害时/场合" | **效果伤害触发（GAP-3修复·新增）**：区别于 ON_BATTLE_DAMAGE（仅战斗伤害）和 ON_LP_CHANGE（任意LP变化）。当卡的产出是 LP_DAMAGE 类型（效果伤害）时，可触发 D 中监听"效果伤害"的卡。timing_window_multiplier = 0.35（效果伤害的窗口）。spell_speed：默认 spell_speed=1，若文本含"对方回合也能发动"→ spell_speed=2。正则：`受到(对方)?效果伤害时/场合` / `对方受到(自己的)?效果伤害时/场合` |
| ON_CHAIN | "连锁X以上" / "连锁卡的效果的发动让...发动时"（P27扩展·GAP-3·P42修正） | **连锁触发条件**（P27重构·GAP-3修复）：ON_CHAIN 拆分为两个子类型以覆盖丰富的链式触发语义。sub_type 枚举：(1) **CHAIN_LINK_N_PLUS**（数值型，如"连锁3以上"）→ timing_window_multiplier = 1/(X+2)（连锁越长越罕见，"连锁2以上"≈0.35，"连锁3以上"≈0.20，"连锁4以上"≈0.10）；(2) **WHEN_CHAINING_TO_CARD_EFFECT**（描述型·P27新增，如"连锁卡的效果的发动让魔法·陷阱·怪兽的效果发动时"）→ 触发窗口：在对方发动卡/效果时连锁发动，chain link ≥ 2（不能在 chain link 1 发动），总是响应对方（而非己方）。基础窗口 = ON_OTHER_CARD_ACTIVATE 窗口(0.40) × 必须在连锁上的概率(0.65，因为 chain link 1 不能发动) × 响应"对方"的折扣(0.90) ≈ 0.234。提取正则：(1) `连锁(\d+)以上`；(2) `连锁.{0,10}(发动|让.{0,10}发动)` / `连锁.{0,15}(才能发动|的场合)`。spell_speed 自动推演 ≥ 2（响应对方发动，且文本含"对方"或"连锁"关键词确认对方回合触发） |
| PASSIVE | "只要这张卡在场上/墓地存在" / "只要这张卡在怪兽区域存在" / "这个方法特殊召唤的这张卡的[属性]变成[值]"（P53-FIX-2新增） | 永续类效果，不触发。若限定为"怪兽区域"（而非泛指"场上"），则效果在卡被移动到魔陷区（如被当作装备卡）后失效。框架默认 PASSIVE 效果域为"场上"，若文本明确写"怪兽区域"→ 在Effect对象中添加 `passive_zone: Enum = MONSTER_ZONE`（枚举: FIELD / MONSTER_ZONE / SPELL_TRAP_ZONE），在 timing 和 vulnerability 中分别评分。"场上"包含怪兽区+魔陷区+场地区；"怪兽区域"仅怪兽区。对大多数卡而言影响微小（仅在被移动到非怪兽区时产生差异），但在精确计分中需保留此区分。<br>**P53-FIX-2·PASSIVE效果隐式出场条件自动检测**（"这个方法特殊召唤的这张卡"模式）：当effect_text匹配"这个方法特殊召唤的这张卡的[属性]变成[值]"且不含"发动""时/场合""只要...存在"等关键词→自动检测为PASSIVE效果：(1) trigger_condition=PASSIVE；(2) spell_speed=0（不进入连锁，持续适用）；(3) summon_origin_requirement=SPECIAL_SUMMONED_BY_OWN_RULE（出场方式条件折扣×0.7）；(4) timing_window=1.0（持续适用，但受出场条件约束）；(5) is_mandatory=True（自动适用，非玩家选择）。检测正则：`这个方法特殊召唤的这张卡的(攻击力|守备力|攻击力·守备力)变[成位]\d+`。此检测补齐了无传统PASSIVE关键词但实际是永续效果的效果文本模式的判定空白。<br>**PASSIVE 效果的前置出场方式条件**（summon_origin_requirement）：部分 PASSIVE 效果带有隐含前提——该怪兽必须通过特定方式出场才适用。如"仪式召唤的这张卡在怪兽区域存在"中"仪式召唤的"条件。框架在 Effect 对象中添加 `summon_origin_requirement` 字段（取值: RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED / LINK_SUMMONED / SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY / SPECIAL_SUMMONED_BY_OWN_RULE），默认 ANY 表示无视出场方式。若为非 ANY 值 → 该 PASSIVE 效果的保护/增益价值 ×0.7（出场方式条件折扣），且在 ISD 中该条件增加了实际上场难度。详见 §3.2.1 H3<br>**triggered_passive 复合模式（P26新增·I1修复）**：当效果结构为"一次性触发 → 持续生效"（如暗眼幻想师的"反转→永续不能攻击"、某些卡"被破坏送入墓地后→只要此卡在墓地存在就适用XX效果"），标记 `triggered_passive = True`：(1) `timing_window_multiplier` 按触发源（如 ON_FLIP×0.42）计算而非 PASSIVE 默认的 ×1.0；(2) `duration_multiplier` 按持续类型（如 WHILE_ON_FIELD×1.0）计算；(3) 两者同时适用。此字段防止将 FLIP→PASSIVE 复合效果误当作纯 PASSIVE（不计触发概率）或纯 ON_FLIP（计触发但不计持续性），漏掉一端的价值。详见 §3.2.1 G1 LOCK 的持续时间 → triggered_passive 联动 |

**P45新增·PASSIVE区域失效场景补充（DIV-5修复）**：
永续效果在"卡存在于指定区域时持续适用"。当怪兽被移动到非怪兽区（如被当作装备卡移到魔陷区、控制权变更等）时，永续效果失效。框架新增以下场景建模：
1. 怪兽被"当作装备卡"装备时→ passive_zone从MONSTER_ZONE变为SPELL_TRAP_ZONE→PASSIVE效果×0（失效）。除非效果文本声明"装备状态下也适用"（如某些同盟怪兽的装备态效果）。
2. 控制权转移后→ 若PASSIVE文本含"自己场上"→对方获得控制权后C在对方场上，"自己"的参照从原持有者变为新控制者→需重新判定PASSIVE作用域。
3. 灵摆怪兽在灵摆区（魔陷区）→被动passive_zone=SPELL_TRAP_ZONE，PENDULUM_SCALE_PASSIVE在此区域生效但怪兽态PASSIVE不生效。
| PASSIVE_SUBSTITUTE | 文本含"可以作为代替"但无"发动"关键词（如"「...的场合，可以作为代替...」"） | **P47新增·FIX-2**：代破效果专用触发条件枚举。代破效果在规则上是永续效果（spell_speed=0，不进入连锁），但其文本常使用触发效果语言（"的场合"）。PASSIVE_SUBSTITUTE 明确区分代破的"伪触发式文本 + 永续本质"——与 ON_DESTROYED（真正的触发式枚举）和 PASSIVE（传统永续枚举）相区别。判定流程：在触发条件判定中，代破检测（含"作为代替"关键词）必须在 ON_* 匹配之前执行；匹配到代破模式后，trigger_condition 设为 PASSIVE_SUBSTITUTE，而非 ON_DESTROYED。此枚举具有以下规则：(1) spell_speed强制=0；(2) timing_window=1.0（持续适用）；(3) frequency_restriction使用RESOURCE_BOUNDED或卡的频率声明（取min）；(4) timing_word=N/A；(5) 不参与§3.3的时机窗口乘数计算。提取正则：同代破原子提取正则（见 §3.2.1 S）。详见下文 §2.3 代破效果触发判定的优先级规则（P47补充） |
| **CONDITIONAL_NORMAL_SUMMON_MODIFICATION** | **"自己场上有「XX」卡N张以上存在的场合，这张卡可以不用解放作召唤" / "[条件]的场合，这张卡可以不用解放作召唤"** | **P51新增·ARCH-1**：条件性通常召唤规则变更。语义本质：在特定场上条件下，此卡的通常召唤手续被临时修改（祭品数减少）。此效果既不是效果发动（不进入连锁，spell_speed=0），也不是永续效果（仅在进行通常召唤时适用），更不是SUMMON_RULE（非硬约束）。判定优先级：在触发条件判定中，此枚举在PASSIVE/SUMMON_RULE检测之后、IGNITION/ON_*之前执行。提取正则：`(.+?)的场合[,，]这张卡可以不用解放作召唤` / `(.+?)存在的场合[,，]这张卡可以不用解放作召唤`。条件字段指定数量（如"2张以上"）→提取条件阈值存入condition_threshold字段。spell_speed=0（不进入连锁），timing_window=N/A（非触发式），frequency=N/A。对应原子类型：NORMAL_SUMMON_COST_REDUCTION（§3.2.1 Z）。ISD中的处理见§4.1.1 ISD conditional_cost_factor（P51-ARCH-4）。影响范围：~50+卡（「可变机兽 炮手龙」「神兽王 巴巴罗斯」「雾之王」「神禽王 亚力克特尔」等） |
| **PASSIVE_CONDITIONAL_SELF_RESTRICTION** | **"自己场上没有其他的「XX」卡存在的场合，这张卡不能攻击" / 「[否定条件]的场合，这张卡不能[行为]」** | **P51新增·ARCH-2**：条件性自身行为限制（PASSIVE子类型）。语义：当条件不满足时，C自身的行为能力被限制（不能攻击/不能发动效果/不能作为素材）。与PASSIVE_CONDITIONAL_SELF_DESTROY（P50-ARCH-1·条件不满足→自毁）的关键区别：此类型是"条件不满足→限制行为"，而非"条件不满足→消灭自身"。与NEGATIVE_AURA（P50-FIX-1·影响其他怪兽的光环型负面）的区别：此类型是对C自身施加的限制。判定流程：在触发条件判定中，先检测"没有...的场合，这张卡不能[攻击/发动/...]"模式→若匹配→trigger_condition=PASSIVE_CONDITIONAL_SELF_RESTRICTION。spell_speed=0（PASSIVE类，不进入连锁），timing_window=1.0（持续适用）。条件满足概率（P(condition_met)）通过condition_satisfaction_probability建模（见§3.4.1 P51扩展）。对应原子类型：SELF_BEHAVIOR_RESTRICTION（§3.2.1 AA）。提取正则：`(?:自己|己方)场上没有其他的?「([^」]+)」卡存在的场合[,，]这张卡不能(攻击|发动|作为.{0,10}素材)` / `没有(.+?)的场合[,，]这张卡不能(.+?)[。．.]`。影响范围：~120+卡（「护封剑之剑士」"不能直接攻击"、「机动要犀 铁犀三角龙」「光道猎犬 雷光」条件性不能攻击等）。详见VUL影响建模（§6.3 P51扩展：条件性行为限制的对手应对策略改变） |
| IGNITION | 无触发条件，主要阶段主动发动 | 起动效果 |
| ON_ANY | 无条件，随时可发动（如手坑的"丢弃发动"） | |
| ON_ACTIVATION_CONDITIONAL | "自己/对方场上有[条件]的场合才能发动" | 魔法/陷阱卡带场上条件才能发动（非怪兽自身存在区域的条件） |
| CONDITIONAL_IGNITION_FROM_HAND | "这张卡在手卡存在，[条件]的场合才能发动" / "[场上条件]，这张卡可以从手卡特殊召唤"（P24扩展·G10） | 需要满足场上条件的手卡起动效果。**P24扩展**：新增对「[条件]的场合，这张卡可以从手卡特殊召唤」模式的匹配。此模式的特征是：(1) 文本含条件子句（如"对方场上有怪兽存在，自己场上没有怪兽存在的场合"）；(2) 效果结果是从手卡自身特召；(3) 但不含显式的"这张卡在手卡存在"声明。提取正则：`(.+?)的场合.{0,5}这张卡可以从手卡特殊召唤`——优先检测条件+手卡特召模式，匹配后 trigger_condition 设为 CONDITIONAL_IGNITION_FROM_HAND（扩展版），且 timing_window_multiplier 额外 ×0.70（条件概率折扣，见 G15·M5）。与 IGNITION_FROM_HAND 的区别：后者无条件子句（无条件从手卡自跳），前者有场上条件约束 |
| CONDITIONAL_IGNITION_FROM_GY | "这张卡在墓地存在，[条件]的场合才能发动" | 需要满足场上条件的墓地起动效果 |
| CONDITIONAL_IGNITION_FROM_HAND_GY | "这张卡在手卡·墓地存在，[条件]的场合才能发动" | 需要满足场上条件的手卡/墓地双位置起动效果 |
| CONDITIONAL_IGNITION_FROM_BANISH | "这张卡在除外状态，[条件]的场合才能发动" | 需要满足场上条件的除外区起动效果 |
| CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE | "这张卡在灵摆区存在，[条件]的场合才能发动" | 从灵摆区发动的条件式起动效果（如灵摆区的自跳、检索、破坏等）。区别于 CONDITIONAL_IGNITION_FROM_HAND：灵摆区是场上区域（魔陷区），卡已在场上可见。触发概率：需先有刻度配合将此卡放置到灵摆区 → ISD_PATH = PENDULUM_PLACEMENT，在 §4.3 中为其分配独立的条件扣分规则 |
| IGNITION_FROM_HAND | 效果文本含"从手卡特殊召唤"，且 cost/condition 中无"把自己解放/把自己场上...送去墓地"，且无"时/场合"触发词 | 手发起动效果：不依赖场上存在，从手卡可直接发动自身特召（非手坑，spell_speed=1）。区别于手坑类（ON_ANY + spell_speed≥2）和 CONDITIONAL_IGNITION_FROM_HAND（文本含"这张卡在手卡存在"） |
| SELF_SPECIAL_SUMMONS_EXACT_NAME | "自己把「XX」特殊召唤的场合才能发动"（P23新增） | **自己特殊召唤特定卡名怪兽时触发**：与 ON_SPECIAL_SUMMON（泛用特召触发）不同——此触发条件限定为"玩家自己"主动特召了一只**特定卡名**的怪兽。窗口极窄：需要玩家先有手段特召指定卡名的怪兽（通常通过其他卡的效果或正规出场），且该卡名的匹配是精确的。timing_window_multiplier = ON_SPECIAL_SUMMON(0.45) × 精确卡名约束(0.60) × 自身特召约束(0.80) = 0.216（即仅在自己的特定卡名怪兽出场时才能触发）。spell_speed 默认=1（在自己回合特召青眼白龙等），若 D 中存在可在对方回合特召该卡名怪兽的卡 → spell_speed=2。提取正则：`自己把「([^」]+)」特殊召唤的场合` / `自己对「([^」]+)」的特殊召唤成功时`。区别于 ON_SPECIAL_SUMMON（不限定"自己"特召且不限定卡名） |
| IGNITION_FROM_PENDULUM_ZONE | 灵摆效果文本中含"这张卡特殊召唤"（自身从灵摆区特召），且无"时/场合"触发词和场上条件 | 从灵摆区发动的起动效果：该卡已在灵摆区（作为刻度卡），主动发动效果将自身从灵摆区特殊召唤到怪兽区。spell_speed=1。在 ISD 中不占用通召权。区别于 CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE（需额外场上条件） |
| PENDULUM_PLACEMENT | 灵摆怪兽可从手卡直接放置到灵摆区（不占通召权，不进入连锁） | **灵摆区放置**：灵摆怪兽的第二出场路径。ISD 计算中作为独立路径处理（9.5 → 类似魔法卡直接发动）。spell_speed = 0（不进入连锁）。不是效果触发的，而是规则动作。在 §4.1.1 ISD 中：灵摆怪兽 ISD = max(通常召唤 ISD, PENDULUM_PLACEMENT ISD=9.5) |
| ON_DETACHED_AS_XYZ_MATERIAL | "作为超量素材被取除的场合" / "超量素材的这张卡为让超量怪兽的效果发动而被取除的场合" | 超量素材取除触发（可发生在任意玩家的回合） |
| ON_ATTACHED_AS_XYZ_MATERIAL | "成为超量素材的场合" | 被叠放为素材时触发 |
| AUTO_APPLY_ON_SUMMON | "召唤时适用" / "特殊召唤时适用" / "召唤的回合适用" / "特殊召唤的回合适用" | 召唤瞬间自动生效、无需发动的半永久/临时效果。区别于 ON_SUMMON（需要发动），AUTO_APPLY 是"适用"而非"发动"。spell_speed 不适用（不进入连锁），但有时限（如"这个回合"）。详见 §3.2.1 H1 对自动适用保护效果的专用建模 |
| AUTO_APPLY_FLAG_THEN_TRIGGER | "被送去墓地的回合的结束阶段才能发动" / "被[事件X]的回合的[阶段Y]才能发动" | **复合/延迟触发**：一级事件（送墓）标记卡片状态，在当回合特定阶段延迟触发二级效果。需要两个条件同时满足：（1）一级事件已发生；（2）特定阶段已到达。实现为 CompoundTrigger（见下文） |
| PENDULUM_SCALE_PASSIVE | 灵摆效果文本中无"发动"关键词、无触发条件、且在灵摆区持续适用的效果（如"自己不是X属性怪兽不能灵摆召唤"） | **灵摆区持续规则效果**：只要该卡在灵摆区存在就持续适用的规则/自肃效果，不进入连锁、无需发动声明。区别于 PASSIVE（怪兽区），此效果的作用域是灵摆区。spell_speed = 0（不适用spell_speed体系），timing_word = N/A。在 §3.2.1 H1.1 中，此类型的自肃效果使用 pendulum_scale_lock 模型单独计分 |
| UNKNOWN | 文本不含任何已知触发条件模式、无 PASSIVE、无 IGNITION、无 ON_* 模式匹配，且非 USE_RESTRICTION / SUMMON_RULE / NAME_TREATED_AS_* 等非效果性声明（P37新增） | **无法解析的回退类型**：此枚举作为 trigger_condition 的最保守回退。触发条件判定流程中，若所有已知模式均未命中，则 fallback 到此类型。触发场景包括：(1) 通常怪兽的风味文本（如"用神圣之力守护弱者..."不含任何触发词）→ 不创建无效 Effect；(2) 极罕见的OCG文本格式变体未被现有正则覆盖 → 标记为 UNKNOWN 保留人工审查；(3) 结构化解析失败的非效果性文本。在 ICP 计分中：若 monster_type==NORMAL → 跳过此 Effect（风味文本是正常现象，不需要纠正）；若 monster_type!=NORMAL → 该 Effect 的 ICP 贡献为 0（保守处理，避免虚构效果价值）。此枚举的引入修复了"风味文本被错误当作空 Effect 处理"的缺口——此前无回退枚举，trigger_condition 判定无明确输出，可能导致空 Effect 的 frequency_restriction 被错误传入其他子系统 |
| USE_RESTRICTION | "把这张卡作为同调素材的场合，不是[约束]的同调召唤不能使用" / "这张卡不能作为[同调/链接/超量/融合]素材" | **使用方式限制（卡级声明原子，2026-08-13 迁移）**：怪兽自身的素材使用约束，限制该卡能/不能参与哪种召唤、被用于什么用途。非触发条件、非自肃（不限制玩家整回合行为），而是该卡自身的使用规则。**仅作为声明原子（ceffects[0]，`USE_RESTRICTION`）存在**，不生成 row1 效果；payload=`UseRestriction{text, duration}`，text 剥离前导条件从句。在 §4.3 自肃体系中使用专门的 use_restriction_penalty 建模（读声明原子） |
| USE_FACILITATION | "这张卡可以作为[数字]只的数量解放" / "这张卡可以当作[数字]只的祭品"（P24新增·G11） / "可以把这张卡当作调整以外的怪兽使用"（P27新增·GAP-2） | **使用方式增益**（P24新增·M2·P27扩展·GAP-2）：怪兽自身带有的被动召唤便利性。两种子类型：(1) **祭品倍化**：该卡被用作上级召唤/仪式召唤/融合召唤素材时，可以作为**多隻**的等效素材对待——映射为 TRIBUTE_SUBSTITUTE_DOUBLE 原子（base_value=1.2，见 §3.2.1 U）；(2) **素材角色翻转**（P27新增）：在同调召唤时，该卡可以临时放弃其 Tuner 身份，充当非调整素材使用——映射为 MATERIAL_ROLE_FLEX 原子（base_value=1.3，见 §3.2.1 V）。这是 USE_RESTRICTION 的镜像概念（正面增益 vs 负面限制）。spell_speed = 0（不进入连锁，自动适用），timing_word = N/A。提取正则：(1) `这张卡可以作为(\d+)只的(数量解放|解放|祭品)` / `这张卡可以当作(\d+)只(的)?(祭品|解放)`；(2) P27新增：`(可以)?把这张卡当作调整(以外)?的怪兽使用` / `(可以)?当作(调整|非调整)怪兽使用`。在 ICP 中分别映射为对应原子，在 ISD 中为 D 中其他同调/上级怪兽提供等效素材供给修正 |
| INHERENT_SUMMON | "[动作]的场合才能/可以特殊召唤"（"把对方场上1张陷阱卡送去墓地的场合才能特殊召唤"）/ "把自己墓地1只光属性怪兽除外的场合可以特殊召唤" / "也能在自己场上...重叠来超量召唤" / "也能把N只怪兽解放作召唤" / "做祭品特殊召唤" | **不入连锁的固有召唤效果（Type 2）**：卡片自身的特殊召唤手续，含玩家动作/cost，不进入连锁、不需要发动声明（spell_speed=0）。区别于 SUMMON_RULE（Type 1 纯限制声明，见下）：本触发描述的是"以XX动作/代价为前提的自召"，本身是有效果价值的行为（SS_SELF/SS_FROM 原子正常提取、正常计分 ICP）。因不入连锁，只能被"召唤无效"类卡（神宣/神警）拦截，不能被灰流丽/效果遮蒙者/无限泡影等效果无效拦截 → 比入连锁自召更可靠 → ICP 中 SS 原子 quality 额外 ×1.1 非连锁溢价（见 icp.md）。**P53-FIX-1 语境校正**：原 SUMMON_RULE 判据中"[动作]的场合才能特殊召唤"（万物创世龙"把...解放的场合才能特殊召唤"）归入 INHERENT_SUMMON——"场合"不代表触发式效果（整句语义是"只有通过XX途径才能特殊召唤"），而是固有自召声明。判定分界：召唤句含玩家动作动词（送去墓地|除外|解放|祭品|丢弃|回到手卡|重叠来超量召唤）→ INHERENT_SUMMON；无动作的纯方法限制（"用[方式]才能特殊召唤"/"只能通过[方式]"）→ SUMMON_RULE（Type 1 声明）。ISD 约束见 §4.1.2 / P53-ARCH-9 |
| SUMMON_RULE | "这张卡用[方式]才能从额外卡组特殊召唤" / "这张卡不能通常召唤。必须用[方式]才能特殊召唤" / "不用[方式]召唤不能特殊召唤" / "只能通过[方式]的特殊召唤" / "用卡的效果才能特殊召唤" / "不能从[区域]特殊召唤" / "使用「卡名」特殊召唤" | **召唤限制/正规出场手续声明（Type 1）**：纯限制声明，无玩家动作、**无资源 cost**——不是效果、不进入连锁、不需要发动声明。**仅作为声明原子（ceffects[0]）存在**（`CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD`，payload=出场方式/指定卡名），不生成 row1 效果；ISD（§4.1.2）读该声明作"禁止替代出场路径"约束。**2026-08-13 迁移**：parser 不再生成 row1 SUMMON_RULE 效果，声明原子由 `_declaration.py` 从 cdesc 提取（覆盖 用X召唤才能从额外卡组 / 不用X召唤不能 / 只能通过 / 必须用X才能 / 这张卡用X才能 / 用卡的效果 / 不是从X不能 / 不能从X特殊召唤 / 使用「卡名」 / 召唤不在X不能进行 等全部 Type 1 变体）。含资源成本的召唤句（"从手卡·卡组把1只「究极宝玉神 虹龙」除外"）属 Type 2 **INHERENT_SUMMON**，其 cost 经其自带 cost 原子承担（见 §3.2.2 COST_BANISH_FROM_DECK_NAMED / §7 summon_rule_cost），不再归 SUMMON_RULE。spell_speed = 0（不进入连锁）。判定分界：无玩家动作的纯方法限制 → SUMMON_RULE；含动作 → INHERENT_SUMMON |
| FIELD_ARCHETYPE_LIMIT | "「XX」怪兽在场上只能有N只表侧表示存在" / "「XX」怪兽在场上只能有1只表侧表示存在"（P50新增·ARCH-1） | **P50新增·字段级场上数量锁**：场域状态约束——限制"什么能同时在场"，非玩家行为自肃。与LOCK（限制玩家操作）本质不同。spell_speed=0（永续适用的场域规则，不进入连锁）。提取正则：`「([^」]+)」怪兽在场上只能有(\d+)只表侧表示存在`。存入Card.field_slot_limits。在§4.3 FIELD_STATE_CONSTRAINT、§5.6 field_slot_conflict_discount、§4.1.1 same_archetype_field_conflict中联动使用 |
| PASSIVE_CONDITIONAL_SELF_DESTROY | "没有[条件]的场合这张卡破坏" / "[条件]不存在的场合这张卡破坏"（P50新增·ARCH-1） | **P50新增·状态条件自毁**：环境依赖型持续脆弱性——只要特定游戏状态不满足，C就被规则破坏。区别于ON_DESTROYED（事件触发）：它是在"条件不满足"的持续状态下自动触发的规则破坏（不进入连锁，不可被代破，不可被"不会被效果破坏"免疫）。spell_speed=0（规则破坏，不进入连锁）。存入Card.conditional_self_destruct结构。提取正则：`没有(.+?)表侧表示存在的场合这张卡破坏`。在§6.3 conditional_self_destruct_vul、§3.4.1 conditional_negative_removability中联动使用 |
| NAME_TREATED_AS_ARCHETYPE | "在规则上也当作「XX」卡使用" | **非效果性规则声明**：该卡在规则上被视为另一个字段的成员。这不是效果，不能被无效化。实际影响：（1）在规则上属于目标字段 → 可被该字段的检索/支援卡触及；（2）可作为仅限该字段召唤的素材。在 ICP 计分中**不参与**原子效果计分；仅在 SYN 的 trait_synergy 中产生字段协同分，以及 SEARCH_ACC 中提升检索可达性。提取后将目标字段追加到 Card.archetypes。spell_speed = 0（不进入连锁）。提取正则：`规则上也当作「([^」]+)」卡使用` |
| NAME_TREATED_AS_SPECIFIC_CARD | "这张卡的卡名当作「XX」使用" / "这张卡的卡名只要在[区域]存在当作「XX」使用" | **非效果性卡名替代规则声明**：该卡在规则上被视为另一张**具体卡名**的卡。区别于 NAME_TREATED_AS_ARCHETYPE（字段级别），此声明是**卡名级别**的。不是效果、不进入连锁、不能被无效化。实际影响：（1）可被任何检索目标卡名的卡找到 → 提升 SEARCH_ACC；（2）可作为需要目标卡名作为指定素材的召唤素材；（3）可触发/被触发任何涉及目标卡名的效果。提取正则：`(这张卡的)?卡名(只要在[^存]*存在)?当作「([^」]+)」使用`。处理方式：提取目标卡名存入 `Card.treated_as_name`，在 SEARCH_ACC 中为该卡增加等效检索路径，在 trait_synergy 中向目标卡名的字段追加协同分。spell_speed = 0（不进入连锁）。详见 §2.4.1.9 NAME_TREATED_AS_ARCHETYPE |

### 2.4.1 复合触发条件（CompoundTrigger）

部分效果文本包含事件标记 + 阶段耦合的复合触发，框架使用 CompoundTrigger 结构建模：

```
CompoundTrigger {
    primary_trigger: Enum        # 一级触发事件（如 ON_SENT_TO_GY, ON_DESTROYED, ON_BANISHED, ON_SPECIAL_SUMMON ...）
    secondary_constraint: Enum   # 二级阶段约束（如 ON_END_PHASE, ON_STANDBY_PHASE, ON_BATTLE_PHASE, ON_MAIN_PHASE）
    temporal_relation: Enum      # SAME_TURN（当回合）/ SAME_PHASE（同一阶段）/ NEXT_TURN（下回合）/ SAME_PHASE_NEXT_TURN（下回合同一阶段）
}
```

常见复合触发模式及映射：

| 文本模式 | primary_trigger | secondary_constraint | temporal_relation |
|---------|----------------|---------------------|-------------------|
| "被送去墓地的回合的结束阶段才能发动" | ON_SENT_TO_GY | ON_END_PHASE | SAME_TURN |
| "被破坏的回合的结束阶段才能发动" | ON_DESTROYED | ON_END_PHASE | SAME_TURN |
| "被除外的回合的结束阶段才能发动" | ON_BANISHED | ON_END_PHASE | SAME_TURN |
| "特殊召唤的回合的结束阶段" | ON_SPECIAL_SUMMON | ON_END_PHASE | SAME_TURN |
| "同调召唤的回合的结束阶段"（P17修复） | ON_SYNCHRO_SUMMON | ON_END_PHASE | SAME_TURN |
| "融合召唤的回合的结束阶段"（P17修复） | ON_FUSION_SUMMON | ON_END_PHASE | SAME_TURN |
| "超量召唤的回合的结束阶段"（P17修复） | ON_XYZ_SUMMON | ON_END_PHASE | SAME_TURN |
| "链接召唤的回合的结束阶段"（P17修复） | ON_LINK_SUMMON | ON_END_PHASE | SAME_TURN |
| "被送去墓地的下个准备阶段" | ON_SENT_TO_GY | ON_STANDBY_PHASE | NEXT_TURN |
| **"这张卡召唤·反转的回合的结束阶段发动"**（P42新增·GAP-1） | ON_SELF_SUMMONED_OR_FLIPPED | ON_END_PHASE | SAME_TURN |
| **"这张卡召唤·特殊召唤的回合的结束阶段发动"**（P42新增·GAP-1） | ON_SELF_SUMMONED_OR_SS | ON_END_PHASE | SAME_TURN |
| **"这张卡召唤·反转召唤·特殊召唤的回合的结束阶段发动"**（P42新增·GAP-1） | ON_SELF_SUMMONED_OR_FLIP_SUMMONED_OR_SS | ON_END_PHASE | SAME_TURN |
| **"这张卡召唤的回合的结束阶段发动"**（P42新增·GAP-1） | ON_SELF_SUMMONED | ON_END_PHASE | SAME_TURN |

**P42-1新增·自身事件→阶段复合触发模式**：

以上四行新映射填补了CompoundTrigger对"自身事件（而非被动事件）+阶段"复合触发模式的覆盖盲区。此前CompoundTrigger仅通过正则 `(被[^的]+)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)才能发动` 匹配被动事件（"被送去墓地"、"被破坏"、"被除外"等），无法匹配主动事件（"这张卡召唤·反转"——自身出场行为）。新增的 primary_trigger 枚举如下：

| 枚举值 | 说明 | timing_window（自身事件必然发生） |
|--------|------|----------------------------------|
| ON_SELF_SUMMONED | 该卡自身被通常召唤（通召必然发生，窗口≈1.0，但需存活到结束阶段） | 1.0 |
| ON_SELF_SUMMONED_OR_FLIPPED | 该卡自身被通常召唤或反转（涵盖通召+反转召唤，Spirit标准模式） | 1.0 |
| ON_SELF_SUMMONED_OR_SS | 该卡自身被通常召唤或特殊召唤 | 1.0 |
| ON_SELF_SUMMONED_OR_FLIP_SUMMONED_OR_SS | 该卡自身被通常召唤·反转召唤·特殊召唤（三态全覆盖） | 1.0 |

这些枚举**仅用于 CompoundTrigger 的 primary_trigger**，不参与独立的 trigger_condition 判定（自身召唤事件不是被动监听，而是卡自身出场行为）。timing_window = 1.0（自身召唤是确定性事件，一旦卡出场即已发生），但需叠加 secondary 的存活概率（见下文 survival_VUL 联动）。

**CompoundTrigger 正则匹配扩展（P42-1）**：

原有正则仅匹配被动事件模式 `(被[^的]+)的回合的...`，新增以下主动事件匹配模式：

```python
# P42-1新增·主动自身事件→阶段复合触发
self_event_compound_patterns = [
    r'(?:这张卡|此卡)(?:召唤·反转)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)',  # 通召or反转
    r'(?:这张卡|此卡)(?:召唤·特殊召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)',  # 通召or特召
    r'(?:这张卡|此卡)(?:召唤·反转召唤·特殊召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)',  # 三态
    r'(?:这张卡|此卡)(?:召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)',  # 仅通召
]
# 匹配后解析中点分隔：
# "召唤·反转" → 取ON_SELF_SUMMONED_OR_FLIPPED（通召 OR 反转=两者任一发生）
# "召唤·特殊召唤" → 取ON_SELF_SUMMONED_OR_SS
# "召唤·反转召唤·特殊召唤" → 取ON_SELF_SUMMONED_OR_FLIP_SUMMONED_OR_SS
# "召唤" → 取ON_SELF_SUMMONED
```

对于 effect_text 中不含"才能发动"但含"发动"（必发性）的模式（如Spirit回手的"这张卡召唤·反转的回合的结束阶段发动"），此正则同样适用——只需检查 secondary 的存活概率（不与"才能发动"绑定）。

**CompoundTrigger 的触发概率** = primary 的触发概率 × secondary 的窗口存活概率：
- primary 触发概率沿用 §3.2.1 I 中的触发概率乘数表
- secondary 阶段到达存活概率（默认值）：
  - ON_END_PHASE: 0.70（结束阶段通常能到达，但可能被 OTK 跳过）
  - ON_STANDBY_PHASE: 0.85（准备阶段几乎总能到达）
  - ON_BATTLE_PHASE: 0.90（战斗阶段很少被跳过）
  - ON_MAIN_PHASE: 0.95
- 复合触发概率 = min(primary_prob, secondary_survival_prob)（取瓶颈）

**P43新增·ISSUE-1澄清：CompoundTrigger复合概率在ICP中与timing_window_multiplier的交互规则**：
CompoundTrigger的复合概率**直接作为**timing_window_multiplier的值代入ICP公式，而非作为独立因子与timing_window_multiplier再相乘。具体规则：
```
# CompoundTrigger的timing_window = primary_prob × secondary_survival_prob
# 此值直接填入Effect的timing_window_multiplier字段，替代该Effect在§3.3中的标准窗口值
compound_timing_window = min(primary_trigger_prob, secondary_survival_prob)
# 注意：使用min而非乘积，因为两个条件中较难满足的那个是瓶颈
# primary=1.0（自身召唤必然发生），secondary=0.553（存活到结束阶段概率）→ compound=0.553

# 此compound_timing_window在ICP公式中替代标准timing_window_multiplier：
ICP_contribution = base_value × quality × source_location × speed × compound_timing_window × timing_word × frequency × is_mandatory
# 不再额外乘以timing_window_multiplier（compound值已是最终窗口值）
```
此澄清防止将CompoundTrigger的复合概率与§3.3的时机窗口乘数重复相乘导致双重折扣。示例（灵魂鸟-巫鹤效果②，Spirit回手）：
- primary=ON_SELF_SUMMONED_OR_FLIPPED, timing=1.0（自身召唤事件确定发生）
- secondary=ON_END_PHASE, survival=0.70（默认）× (VUL/10.0) ≈ 0.70 × 0.79 = 0.553
- compound_timing_window = min(1.0, 0.553) = 0.553
- 此0.553直接作为Effect②的timing_window_multiplier代入ICP
- Effect②净ICP = -2.5(base) × 0.553(timing) × 1.0(freq) × 1.0(mandatory) = -1.383 + Spirit豁免(+1.25) = -0.133
- 若错误地再×§3.3的ON_END_PHASE窗口(0.75)→会变成-2.5×0.553×0.75= -1.037，造成重复折扣

**P41-9新增·secondary_survival_prob 与 VUL 联动**：

旧版 secondary_survival_prob 使用固定值（如ON_END_PHASE固定0.70），未考虑C的自身脆弱性差异。修复规则：secondary_survival_prob 与C的VUL维度联动——C越脆弱（VUL越低），存活到secondary阶段的概率越低：

```
# === P41-9 survival_VUL 联动 ===
# 调整后的阶段存活概率
adjusted_survival = secondary_survival_prob × (VUL / 10.0)
# VUL=10 → 完全存活（无脆弱性）→ adjusted = secondary_survival_prob × 1.0
# VUL=8 → adjusted = 0.70 × 0.8 = 0.56
# VUL=5 → adjusted = 0.70 × 0.5 = 0.35（极脆弱，容易被去除后无法到达阶段）

# 高ATK怪兽的例外修正
if C.atk and C.atk >= 2500 and C.monster_type != "LINK":
    # 高ATK使战斗破坏概率降低 → survival修正向上调整
    atk_survival_bonus = min(0.15, (C.atk - 2500) / 3000 × 0.15)
    adjusted_survival = min(1.0, adjusted_survival + atk_survival_bonus)
```

**示例（灵魂鸟神-彦孔雀，ATK=3000，VUL≈9.35）**：adjusted_survival = 0.70 × 0.935 + 0.025 ≈ 0.68（接近默认0.70，高VUL+高ATK使存活概率稳定）

**CompoundTrigger 的 spell_speed 推演**：
- 怪兽效果默认 spell_speed=1。仅当 text 含Quick Effect关键词（"对方回合也能发动"等）或卡片为陷阱/速攻魔法时→ spell_speed≥2
- 对 ON_SENT_TO_GY 等被动事件作为 primary_trigger → 怪兽诱发效果 spell_speed=1，若文本含对方关键词→ spell_speed=2
- 对 ON_SPECIAL_SUMMON（需结合上下文）→ 默认 spell_speed = 1，但若 D 中存在可在对方回合特召的卡 → spell_speed = 2

**时机窗口乘数**：CompoundTrigger 的 timing_window_multiplier（§3.3）取 primary 和 secondary 中更窄的窗口值，再额外 ×0.85（复合约束惩罚）。

**判定优先级**（从高到低，匹配后立即返回）：
0. RITUAL_CONDITION（仪式召唤条件「XX」降临）→ 预处理剥离，不生成Effect
1. AUTO_APPLY_FLAG_THEN_TRIGGER（复合延迟触发）
2. INHERENT_SUMMON（Type 2 固有自召，含玩家动作/cost）
3. AUTO_APPLY_ON_SUMMON（自动适用效果）
4. PENDULUM_SCALE_PASSIVE（灵摆区持续效果）
5. USE_FACILITATION（使用方式增益·P24新增）
6. PASSIVE_SUBSTITUTE（代破效果·P47新增）→ 优先级高于所有CONDITIONAL_IGNITION/IGNITION/ON_*，先检测"可以作为代替"关键词（含"解放"变体），若匹配→直接设置为PASSIVE_SUBSTITUTE，spell_speed强制=0。详见§2.3 PASSIVE_SUBSTITUTE条目
7. CONDITIONAL_IGNITION_FROM_*（条件式起动效果）
8. IGNITION_FROM_HAND / IGNITION_FROM_PENDULUM_ZONE（手发/灵摆区起动）
9. ON_ACTIVATION_CONDITIONAL（魔陷带条件发动）
10. **AlternativeTrigger检测（双事件OR触发·P47新增）**→ 优先级高于ON_FLIP和ON_*，先检测文本是否含"或者"连接两个触发事件（如"召唤·特殊召唤的场合或者被解放的场合"），若匹配→创建AlternativeTrigger结构（见§2.4.3），不继续向下搜索。详见§2.4.3 AlternativeTrigger
11. ON_FLIP（经典FLIP触发·P26新增）→ 优先级高于 ON_FLIP_SUMMON，先检测 `^反转[：:]` 格式再回退至 ON_FLIP_SUMMON
12. ON_* 标准触发条件枚举匹配

> **2026-08-13 迁移**：原优先级链中的 SUMMON_RULE（Type 1）与 USE_RESTRICTION 已移出触发条件判定——
> 二者与 RITUAL_CONDITION / NAME_TREATED_AS_* 同属"非效果性声明/规则/限制"，由
> `_declaration.py` 从 cdesc 提取为 ceffects[0] 声明原子（`CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD`
> / `USE_RESTRICTION`），不再经 detect_trigger 生成 row1 效果。保留 INHERENT_SUMMON（Type 2）
> 在触发链中的位置。

> 各类型的详细判定逻辑见下方子章节。

#### 2.4.0.0 仪式召唤条件预处理（RITUAL_CONDITION）

在效果分段之前，从完整效果文本中识别并剥离仪式怪兽的前缀文本 `「仪式魔法卡名」降临`：
- 正则匹配：`「([^」]+)」降临`
- 提取结果存入 `Card.ritual_spell_required`（仪式魔法卡名）
- 此文本不是效果（不进入连锁、不需要发动声明），不生成 Effect 对象
- 仅在 ISD（§4.1.1 仪式怪兽 ISD）中使用，用于确定该卡需要哪张仪式魔法才能出场
- 若「」中包含的是字段名而非具体仪式魔法卡名（如「影灵衣」仪式魔法系列）→ ritual_spell_required 标记为 `ARCHETYPE:字段名`，表示需要该字段的任意仪式魔法
- 仪式怪兽在主卡组中，其召唤条件隐含在「XX」降临文本中，格式与 SUMMON_RULE（额外卡组怪兽）完全不同

#### 2.4.0.1 NAME_TREATED_AS_SPECIFIC_CARD 预处理

在效果分段之前，剥离卡名替代规则声明：
- 正则匹配：`(这张卡的)?卡名(只要在[^存]*存在)?当作「([^」]+)」使用`
- 提取目标卡名存入 `Card.treated_as_name`
- 不生成 Effect 对象（非效果性规则声明，spell_speed=0，不进入连锁）
- 在 SEARCH_ACC 中：若 D 中有卡能检索目标卡名，则该卡也能间接检索 C → searchability 额外 +1.5
- 在 SYN trait_synergy 中：若目标卡名有明确字段归属（查 strings.conf 中 setcode 对应字段），将目标卡名的字段追加到 C.archetypes
- 若目标卡名自身有 archetypes（如"破灭之女神 露茵"可能有"破灭"字段），则 C 间接获得该字段的检索和协同路径
- 提取的正则也匹配限定区域变体（如"只要在手卡·场上存在当作「XX」使用"），区域限定不影响处理（该卡在对应区域时卡名替代生效）

#### 2.4.1.1 AUTO_APPLY_FLAG_THEN_TRIGGER（复合延迟触发）

正则匹配 `(被[^的]+)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)才能发动`，提取 primary_trigger → ON_* 枚举、secondary_constraint → 阶段枚举、temporal_relation → SAME_TURN（默认）。将 Effect.trigger_condition 设为 AUTO_APPLY_FLAG_THEN_TRIGGER，附加 compound_trigger 结构体。

#### 2.4.1.2 SUMMON_RULE（召唤限制 Type 1）与 INHERENT_SUMMON（固有召唤效果 Type 2）

**2026-08-11 Type1/Type2 拆分**：原 SUMMON_RULE 将"召唤方式限制"与"固有自召动作"混为一桶，并按"atoms 强制为空"丢弃全部信息（真效果被吞、召唤 cost 信息丢失）。现按**召唤句是否含玩家动作**分界为两类：

- **Type 1 召唤限制（SUMMON_RULE）**：纯方法限制，无玩家动作——"用[方式]才能从额外卡组特殊召唤"、"不能通常召唤。必须用[方式]才能特殊召唤"、"不用X召唤不能特殊召唤"、"只能通过xx的特殊召唤"、"用卡的效果才能特殊召唤"。非效果、不进连锁、spell_speed=0。仅作为声明原子 `CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD`（ceffects[0]，见 `_declaration.py`）存在，不生成 row1 效果；ISD（§4.1.2）读作"禁止替代出场路径"约束。
- **Type 2 固有召唤效果（INHERENT_SUMMON）**：召唤句含玩家动作/cost——"把[条件]的场合才能/可以特殊召唤"（万物创世龙、陷阱吞噬者）、"做/作祭品特殊召唤"（不死王 巫妖）、"也能..重叠来超量召唤"、"也能把N只怪兽解放作召唤"。不入连锁（spell_speed=0）但本身是有效果价值的行为：走分段成为 row1 效果，`SS_*`/`SS_FROM_*` 等原子正常提取、正常计分 ICP。因不入连锁只能被"召唤无效"类（神宣/神警）拦截、不能被效果无效（灰流丽/泡影/遮蒙）拦截 → ICP 中 SS 原子 timing ×1.1 非连锁溢价（"非连锁自招 > 连锁自招"）。出场条件可行性由 ISD（§4.1.1 P53-ARCH-9）建模。

**判定分界（`trigger_detector/rules_cardtype.py:_rule_summon_rule`，Type 2 检测必须在 SUMMON_RULE 返回之前执行）**：
- 含动作动词（送去墓地|除外|解放|祭品|丢弃|回到手卡|回到卡组|重叠来超量召唤）且语义为自召 → INHERENT_SUMMON
- 无动作的纯方法限制 → SUMMON_RULE（Type 1 声明）

**混合文本拆分（`text_parser/_segment_group/_core.py`）**：无编号文本"[召唤句。][后续真效果]"（如秘仪之力EX"…才能特殊召唤。这张卡特殊召唤成功时…●表：…●里：…"、不死王 巫妖）在分段时把前导固有自召句独立拆成 INHERENT_SUMMON 效果，后续真效果回到各自正确触发，避免后续效果继承 INHERENT_SUMMON 触发导致 timing 膨胀。

**P53-FIX-1 语境校正**："把[条件]的场合才能特殊召唤"（万物创世龙"把攻击力合计和守备力合计的总计直到10000以上的自己场上的怪兽解放的场合才能特殊召唤"）归 INHERENT_SUMMON——"场合"不代表触发式效果（整句语义是"只有通过解放满足条件这一途径才能特殊召唤"），是固有自召声明，非效果触发声明。cost 部分（解放/除外/送墓）作为 INHERENT_SUMMON 效果的原子参与计分。

#### 2.4.1.3 AUTO_APPLY_ON_SUMMON（自动适用效果）

文本含"召唤时适用"/"特殊召唤时适用"。不需要"发动"声明，自动生效。spell_speed=0，timing_word_multiplier=1.0。保护/增益效果使用 parameterized 抗性模型（含 source_filter、duration 等维度），详见 §3.2.1 H1。

#### 2.4.1.4 PENDULUM_SCALE_PASSIVE（灵摆区持续规则效果）

条件：card_type==MONSTER 且 monster_type==PENDULUM 且效果位于 pendulum_effect，无"发动"关键词。spell_speed=0。自肃效果使用 pendulum_scale_lock 模型（§4.3），范围仅限灵摆召唤。含 is_negation_immune 时在 §3.2.1 H2 中加分。

#### 2.4.1.5 USE_RESTRICTION（使用方式限制）

文本含"把这张卡作为[同调/融合/链接/超量]素材的场合...不能使用"或"这张卡不能作为[XX]素材"。**卡级声明原子（ceffects[0]）**，不生成 row1 效果（2026-08-13 迁移：与 SUMMON_RULE Type 1 同型，属"非效果性声明/规则/限制"）。spell_speed=N/A。在 §4.3 中以 use_restriction_penalty 处理。区别于自肃：只限制该卡自身的素材路径，不限制玩家全局行为。

**声明原子（2026-08-13 迁移）**：`extract_declaration_atoms` 逐句扫描 desc（复用 trigger_detector 的 USE_RESTRICTION 判定），产出 `USE_RESTRICTION` 原子，`declaration_payload` = `UseRestriction{text, duration}`：
- `text`：限制主体原文——**剥离前导条件从句**（如"把这张卡作为同调素材的场合，"），与 parser `parse_effect_parts` 对 effect_text 的剥离对齐，避免条件从句中的素材关键词被二次计数（如 彼岸的恶鬼：同调素材+同调召唤=2 而非 1）
- `duration`：时效维度（见下 P28 字段）

消费方（acc §4.3 use_restriction_penalty、syn TO×0.7）经 `declaration_atoms_by_type(card, "USE_RESTRICTION")` 读取。

**P28新增·时效维度 duration**：USE_RESTRICTION 可能有时效性——限制仅在特定时间段生效（如"在连接召唤的回合不能作为连接素材"只限制出场当回合）。`restriction_duration()` 从原文提取，存入声明原子 payload：
- `PERMANENT`：永久性使用限制（如"这张卡不能作为同调素材"）→ use_restriction_penalty = 全额。判定：文本不含时间限定词（回合/阶段/直到...时），或含"只要...存在"等持续性条件
- `THIS_TURN`：仅当前回合生效（如"在[XX召唤]的回合不能作为[XX]素材"）→ use_restriction_penalty × 0.35（同 THIS_TURN duration 的折扣系数，临时限制仅持续1回合）。判定：文本含"在...的回合"、"这个回合"等时间限定
- `WHILE_ON_FIELD`：只在场上时受限（离场后可正常作为素材）→ use_restriction_penalty × 0.60（比永久性宽松）。判定：文本含"只要这张卡在场上存在"配合素材限制
- `WHILE_ON_FIELD_THIS_TURN`：场上+当回合双重限制 → ×0.25（最宽松，限制仅1回合且仅在场时）

**提取正则（P28新增）**：
- 时效检测：`在(.+?)的回合` / `这个回合` → duration=THIS_TURN
- 场上条件：`只要这张卡在场上存在` 且 文本含素材限制 → duration=WHILE_ON_FIELD

**对 TO 角色评分的间接修正（P28新增·ISSUE-1）**：若 C 有 USE_RESTRICTION 且限制类型恰好是链接/同调/超量/融合素材，在 TO 角色评分中该卡作为"素材供给中转件"的价值因限制而降低：TO 贡献 × 0.7（限制此卡即时作为后续展开跳板的价值）。消费方（syn/_to.py）从声明原子 payload.text 判素材关键词。

#### 2.4.1.5b USE_FACILITATION（使用方式增益·P24新增·G11·P27扩展·GAP-2）

USE_FACILITATION 涵盖两类被动召唤增益（均不进入连锁、自动适用、spell_speed=0）：

**子类型A：祭品倍化（TRIBUTE_SUBSTITUTE）**：
文本含"这张卡可以作为[N]只的数量解放"或"这张卡可以当作[N]只的祭品"。该卡被用作上级召唤/仪式召唤素材时等效于提供 N 只祭品的价值。在 ICP 中通过 TRIBUTE_SUBSTITUTE_DOUBLE 原子贡献（见 §3.2.1 U），在 tribute_ease 中为 D 中上级怪兽提供等效祭品供给修正。提取正则：`这张卡可以作为(\d+)只的(数量解放|解放|祭品)` / `这张卡可以当作(\d+)只(的)?(祭品|解放)`。

**子类型B：素材角色翻转（MATERIAL_ROLE_FLEX·P27新增·GAP-2）**：
文本含"把自己场上的这张卡作为同调素材的场合，可以把这张卡当作调整以外的怪兽使用"或类似模式。该卡在同调召唤时可临时放弃 Tuner 身份，作为非调整素材使用。本质是**素材角色灵活性**增益——一个 Tuner 怪兽获得了"可当作非调整"的第二身份，大幅提升同调展开的连贯性（不因"缺非调整"而卡手）。在 ICP 中通过 MATERIAL_ROLE_FLEX 原子贡献（见 §3.2.1 V），在 ISD 的 find_synchro_combinations 中为 D 的同调怪兽提供"等效非调整素材供给"修正。提取正则：`(可以)?(把自己场上的)?(这张卡|此卡)(作为同调素材|在同调召唤)(的场合)?，(可以)?(把这张卡|此卡)?当作调整(以外)?的怪兽使用` / `(可以)?当作(调整|非调整)怪兽(使用|作为素材)`。

**触发条件歧义消解（ISSUE-1修复）**：
子类型B的文本常含"的场合"关键词，可能被误判为 ON_USED_AS_MATERIAL 或 PASSIVE 触发效果。判定流程：
1. 检查文本是否匹配素材角色翻转正则 → 若是，判定为 USE_FACILITATION（子类型B），spell_speed=0
2. 不进行 ON_USED_AS_MATERIAL 或 PASSIVE 的触发条件匹配（优先级覆盖）
3. 此判定防止素材角色翻转被错误地应用 timing_window_multiplier（ON_USED_AS_MATERIAL 的窗口=0.45，见 §3.3），或错误地当作纯 PASSIVE（不计触发概率但忽略了其仅在"作为同调素材时"适用的瞬时性）
4. MATERIAL_ROLE_FLEX 的 timing_window = 1.0（持续适用，但物理约束使其仅在同调召唤时生效——这不应用 timing_window_multiplier 折扣，因为玩家主动控制同调召唤的时机，近似可主动触发修正 ×1.5）

#### 2.4.1.6 CONDITIONAL_IGNITION 系列（条件式起动效果）

文本含"这张卡在（手卡/墓地/除外/灵摆区）存在"+"才能发动"。自身不处于常规可发动区域但仍可通过自身效果跳出来。在 §4.3 COND 中对场上条件单独扣分。

#### 2.4.1.7 IGNITION_FROM_HAND / IGNITION_FROM_PENDULUM_ZONE（手发/灵摆区起动）

IGNITION_FROM_HAND：文本含"从手卡特殊召唤"且无"时/场合"触发词和解放/送墓费用。ISD 基值 = 10.0（不占通召权）。

**IGNITION vs CONDITIONAL_IGNITION_FROM_HAND 边界澄清（P23新增·P4）**：

当效果文本为"把手卡·场上的这张卡送去墓地才能发动。从...把...放置/特殊召唤/..."时：
- 文本含"才能发动"且前段为 cost（送墓自身）+ 不含"这张卡在手卡存在/墓地存在"等显式位置声明
- 此类 effects 的 trigger_condition 判定为 IGNITION（主动发动）
- 但由于 cost 包含"手卡"来源（可从手卡直接发动），在 ISD 计算中应给予"可从手卡发动"的便利性修正：
  - ISD ≥ 9.5（若 base ISD < 9.5 则修正为 9.5）
- 与 CONDITIONAL_IGNITION_FROM_HAND 的关键区别：后者有显式的场上条件要求（"自己场上有...的场合才能发动"），而前者无场上条件——其 cost 的复合来源只是为玩家提供灵活的位置选择
- 判定流程：
  1. 检查 effect_text 中是否有"这张卡在手卡存在"或"这张卡在墓地存在"等位置条件声明
  2. 若无（位置仅作为 cost 的一部分出现）→ 回退为 IGNITION，但标记 isd_modifier = "can_activate_from_hand"
  3. 若有 → 使用对应的 CONDITIONAL_IGNITION_FROM_* 类型
- 此规则防止"把手卡·场上的这张卡送去墓地才能发动"的卡被误判为 CONDITIONAL_IGNITION_FROM_HAND（后者需要场上条件，而此卡仅要求自身在手中或场上即可发动 cost，无额外场上约束）
触发词"时/场合"的匹配必须排除以下假阳性上下文，防止将事件触发型效果误判为起动效果：
- "[事件]成功时" → 这是事件触发（如"同调召唤成功时"），不是 IGNITION_FROM_HAND
- "[事件]时" / "[事件]的场合" → 事件触发词
- 判定流程：(1) 先检查文本是否含"从手卡特殊召唤"；(2) 检查文本中"特殊召唤"前是否有"可以"（可选）或直接陈述（必发）；(3) 若文本含"可以"且"特殊召唤"前有触发条件模式"[主语]的[事件]成功/召唤/发动时"→ 排除 IGNITION_FROM_HAND，回退到 ON_* 触发条件枚举匹配；(4) 若"从手卡特殊召唤"在文本末尾且不含"时/场合"（但需排除"成功时"）→ IGNITION_FROM_HAND
- 假阳性示例："自己对同调怪兽的同调召唤成功时，这张卡可以从手卡特殊召唤" → 含"时"触发词 → 判定为 ON_SYNCHRO_SUMMON（非 IGNITION_FROM_HAND）

IGNITION_FROM_PENDULUM_ZONE：灵摆效果文本中含自身特召且无触发词和场上条件，从灵摆区跳到怪兽区。

#### 2.4.1.8 ON_ACTIVATION_CONDITIONAL（魔陷带条件发动）

卡类型为 SPELL/TRAP，文本含"场上有[条件]的场合才能发动"（非"这张卡在[区域]存在"）。在 §4.3 COND 中对场上条件单独扣分。

#### 2.4.1.9 NAME_TREATED_AS_ARCHETYPE（规则上也当作「XX」卡使用）

正则匹配 `(在)?规则上也当作「([^」]+)」卡使用`。不是效果、不进入连锁、不能被无效化。spell_speed=0（不适用）。处理方式：
1. 提取「」中的字段名（如"元素英雄"），追加到 Card.archetypes，标注来源为 "RULE_OVERRIDE"
2. 在 Effect 列表中**不生成**对应 Effect 对象（非效果，不属于效果文本分段）
3. 在 SYN 维度 `trait_synergy` 中，此字段与卡的原生字段（如有）同等对待（均可产生协同分）
4. 在 SEARCH_ACC 中，该卡可通过此字段被检索
5. 此规则声明的语义是"被视为「XX」卡"，区别于"天生属于「XX」字段"——但在计分层面不做区分（两者对检索和协同的影响相同）

### 2.4.3 双事件OR触发（AlternativeTrigger·P47新增·GAP-1修复）

> **P47-GAP-1**：框架原先的`trigger_condition`使用单枚举，无法表达"事件A的场合或者事件B的场合"的双事件OR连接模式。此修复引入`AlternativeTrigger`结构，统一处理OR连接的多种触发事件。

**问题描述**：游戏王中大量卡片使用"【事件A】的场合或者【事件B】的场合"的复合触发格式（保守估计~200+卡片）。示例：
- 巳剑之尊系列：`召唤·特殊召唤的场合或者这张卡被解放的场合`
- 多种下级检索怪兽：`召唤成功时或者被效果送去墓地时`
- 多种场地魔法：`发动时或者被破坏时`

**AlternativeTrigger 结构**：

```
AlternativeTrigger {
    triggers: List[TriggerOption]  # 每个触发选项含自己的trigger_condition和timing_window
    relation: Enum  # OR（默认）/ AND
}

TriggerOption {
    trigger_condition: Enum       # 该子选项的触发条件枚举（如ON_SUMMON, ON_TRIBUTED）
    timing_window: float          # 该子选项各自的触发窗口概率
    spell_speed: int              # 该子选项的spell_speed（通常各子选项相同）
    has_self_constraint: bool     # 该子选项是否限定自身（如"这张卡被解放"仅C自身）
    trigger_constraints: List[TriggerConstraint] | None  # 该子选项的附加约束
}
```

**OR语义的总timing_window计算**：

```
# OR关系：总窗口 = 1 - Π(1 - p_i)（两路径互补，取并集概率）
total_timing_window = 1 - product(1 - option.timing_window for option in triggers)
# 不等式约束：max(p_i) ≤ total_timing_window ≤ min(1.0, sum(p_i))
# 当各option窗口均≤1.0时，total_timing_window自然≤1.0

# 示例（巳剑之尊麁正效果①）：
# Option A: ON_SUMMON (含自身约束) → timing_window = 1.0 × 自身召唤概率(1.0) × 可主动修正(1.5) → 上限1.0
# Option B: ON_TRIBUTED (自身被解放) → timing_window = 0.25 × 自身被解放概率修正(1.5) = 0.375
# 总窗口 = 1 - (1-1.0) × (1-0.375) = 1 - 0 = 1.0（OR中至少1个窗口必然发生）
```

**AlternativeTrigger 的 frequency_multiplier 处理**：
```
# 各子选项使用统一的 frequency_restriction（继承自Effect层）
# 不因OR多路径而产生额外的frequency bonus
# HARD_OPT_PER_EFFECT → 每回合只能从所有OR路径中选择1条触发1次
frequency_multiplier = Effect.frequency_restriction对应的乘数
```

**AlternativeTrigger 的 spell_speed 处理**：
```
# 各子选项独立判定 spell_speed，最终取 max(spell_speed_i)
# 场景：若Option A = SS1（怪兽诱发），Option B = SS2（含Quick Effect关键词）
# → 总spell_speed = max(1, 2) = 2 （可在对方回合通过B路径发动）
```

**AlternativeTrigger 的 ICP 聚合**：
```
# 各子选项的ICP贡献按触发概率加权求和
# 但若trigger_condition相同、仅触发路径不同（如ON_SUMMON + ON_TRIBUTED产出相同SEARCH），
# 原子的base_value不重复计算——仅timing_window取OR并集
AlternativeTrigger_ICP_contribution = atom_value × total_timing_window × speed × frequency × ...
# 而非 Σ(atom_value × option_i.timing_window × ...) / n_options（这会重复计算原子价值）
```

**AlternativeTrigger 的 TI/TO 匹配**：
在§5.2 TI-TO匹配中，各子选项的trigger_condition分别作为独立的事件入口——只要任一子选项的trigger_condition与D中其他卡的可触发事件匹配，该选项的timing_window就参与TI/TO的复合概率计算。

**提取正则（简体中文）**：

```python
# AlternativeTrigger 检测：在condition_text中寻找"或者"连接的触发模式
alternative_trigger_pattern = re.compile(
    r'(.+?)(的场合|成功时|时)(或者)(.+?)(的场合|成功时|时)'
)
# 匹配步骤：
# 1. 在effect_text中检测"的场合或者" / "时或者" / "成功时或者"关键词
# 2. 按"或者"分割为左右两个condition_text子段
# 3. 对每个子段分别调用trigger_condition判定（§2.3的ON_*枚举匹配）
# 4. 若两个子段均成功匹配到不同的trigger_condition枚举→创建AlternativeTrigger
# 5. 若仅一个子段匹配（另一子段因正则遗漏未命中）→回退为传统单枚举，记录warning
# 6. 若两个子段匹配到同一枚举（如"被战斗或者效果破坏"→同属ON_DESTROYED细分）→不创建AlternativeTrigger，使用trigger_constraint而非此结构

# 特殊处理："召唤·特殊召唤"中的"·"（见P47-FIX-7）
# 在检测"或者"之前，先保护"召唤·特殊召唤"不被resolve_mid_dot拆分——
# 此模式中"·"表示两种召唤类型的并列强调，非OR/AND逻辑运算符
```

**AlternativeTrigger 与 CompoundTrigger 的区分**：
- CompoundTrigger：事件→阶段的纵向耦合（"被送去墓地的回合的结束阶段"）
- AlternativeTrigger：事件A OR 事件B的横向选择（"召唤的场合或者被解放的场合"）
- 两者可共存：AlternativeTrigger的某子选项自身可以是CompoundTrigger（如"召唤的回合的结束阶段" OR "被解放的场合"）

**覆盖范围**：此结构一次性覆盖所有"或者"连接的触发事件模式，替代此前40+版本中对此类卡片的逐一补丁式修复。

**回退兼容**：若Effect无"或者"关键词或仅匹配到1个trigger_condition→AlternativeTrigger=None，使用传统单枚举trigger_condition（向后兼容）。

---

### 2.4.2 触发条件的附加约束（TriggerConstraint）

部分触发效果在基础触发条件之上还带有附加过滤条件（如"和特殊召唤的怪兽进行战斗时"= 战斗触发 + 对手怪兽是特殊召唤的）。使用 TriggerConstraint 结构建模：

```
TriggerConstraint {
    constraint_type: Enum       # 约束类型
    scope: ScopeCondition       # 约束的筛选条件（如 SUMMON_TYPE:"SPECIAL_SUMMONED"）
    relation: Enum              # 约束与触发条件的关系：AND（同时满足）/ IF（条件满足时才检查触发）
    # P43新增·DIV-1修复：触发源层面的自身排除标记
    trigger_source_self_excluded: bool  # 触发源中是否排除了C自身。如"这张卡以外的灵魂怪兽召唤·特殊召唤成功的场合"中的"这张卡以外的"修饰的是触发源（被召唤的怪兽），而非原子目标。与§3.1 ScopeCondition.self_excluded的区别：(1) ScopeCondition.self_excluded附着在原子目标的scope上，影响原子效果的quality_multiplier(×0.92)；(2) trigger_source_self_excluded附着在触发约束上，影响timing_window_multiplier(×0.92)。两者语义相同（排除自身）但作用于不同的计分维度。当条件子句中"这张卡以外的"出现在触发源主语之前（如"这张卡以外的灵魂怪兽"+"召唤"）→设置trigger_source_self_excluded=True；当出现在原子目标scope之前（如"选这张卡以外的1只怪兽"）→设置ScopeCondition.self_excluded=True。两者可同时存在但作用于不同层面。默认False
}

SummonMaterialCondition {
    material_filter_type: Enum  # 素材过滤类型
        # ALL_RITUAL_MONSTERS（全部素材必须是仪式怪兽）
        # ALL_NORMAL_MONSTERS（全部素材必须是通常怪兽）
        # ALL_EFFECT_MONSTERS（全部素材必须是效果怪兽）
        # ALL_ARCHETYPE（全部素材必须是某字段怪兽）
        # ALL_ATTRIBUTE（全部素材必须是某属性怪兽）
        # ALL_RACE（全部素材必须是某种族怪兽）
    filter_value: str | None    # 过滤值（如"仪式"/字段名/属性名等）
    applies_to: List[int] | None  # 仅适用于哪些 PASSIVE 效果的 id 列表（如效果②③适用但④不适用）
}
```

约束类型枚举：

| 约束类型 | 中文模式 | 说明 |
|---------|---------|------|
| OPPONENT_SPELL_ACTIVATION | "对方把魔法卡发动时/场合" | 仅对方发动**魔法卡**时触发（不含陷阱卡和怪兽效果）。触发范围约为 ON_OTHER_CARD_ACTIVATE 的 25~30%，timing_window_multiplier 额外 ×0.75 |
| OPPONENT_TRAP_ACTIVATION | "对方把陷阱卡发动时/场合" | 仅对方发动**陷阱卡**时触发。触发范围约为 ON_OTHER_CARD_ACTIVATE 的 15~20%，timing_window_multiplier 额外 ×0.65 |
| OPPONENT_MONSTER_EFFECT_ACTIVATION | "对方把怪兽效果发动时/场合" | 仅对方发动**怪兽效果**时触发。触发范围约为 ON_OTHER_CARD_ACTIVATE 的 50~55%，timing_window_multiplier 额外 ×0.85 |
| OPPONENT_MONSTER_IS_SPECIAL_SUMMONED | "和特殊召唤的怪兽进行战斗" | 战斗触发 + 对手是特召怪兽 |
| OPPONENT_SS_EXACTLY_ONE | "对方只把怪兽1只" / "只把怪兽1只特殊召唤" | 对手恰好特召1只怪兽时才能触发。当对方用灵摆召唤（一次特召多只）或连串SS时无法响应，极大收窄触发面。timing_window_multiplier 额外 ×0.75（约25%的特殊召唤是复数召唤） |
| SUMMON_TYPE_FILTER | "同调召唤成功时" / "融合召唤成功时" / "超量召唤成功时" / "链接召唤成功时" / "仪式召唤成功时" | **召唤方式过滤约束**（P17修复·P32扩展）：基础的 ON_SPECIAL_SUMMON 或 ON_USED_AS_MATERIAL 触发被进一步限制为仅特定召唤方式才能触发。此约束将触发窗口从"任意特殊召唤/任意素材消耗"收窄到"仅指定召唤方式的特殊召唤/素材消耗"，显著降低触发概率。value 取值: SYNCHRO / FUSION / XYZ / LINK / RITUAL / PENDULUM。timing_window_multiplier 额外 × 触发概率比率（见对应 ON_* 枚举的触发概率说明）。**P32扩展**：此约束同样适用于 ON_USED_AS_MATERIAL——当文本为「作为融合召唤的素材送去墓地的场合」时，(1) trigger_condition=ON_USED_AS_MATERIAL（timing_window=0.45）；(2) TriggerConstraint SUMMON_TYPE_FILTER(FUSION) → timing_window额外×0.38（融合比率折扣）；(3) 复合timing_window=0.45×0.38=0.171，再×可主动触发修正1.5→0.257（上限1.0）。若卡片的 trigger_condition 可直接匹配更精确的枚举（如 ON_FUSION_SUMMON），则不需要此约束；此约束用于回退情况 |
| SELF_LP_LOWER | "自己基本分比对方少的场合" | 需LP条件满足才触发 |
| FIELD_CONDITION | "自己场上有[X]只以上[Y]族怪兽的场合" | 场上条件约束。**P48增强（EMP-4/GAP-7）**：正则接受逗号/句号/分号结尾（不强制要求"的场合"或"时"），覆盖"自己场上有...存在，"等自然语序结尾。同时新增子类型 `FIELD_CONDITION_CARDTYPE_COUNT`——当场上条件同时包含卡片类型+数量约束时（如"融合怪兽2只以上"），使用更严厉的折扣×0.55（比通用FIELD_CONDITION×0.85更窄）。提取正则：`(?:自己|对方)场上有.{0,20}(?:存在的场合|时|存在[，,。；;]|存在$)` → 检测到类型+数量模式后→constraint_type=FIELD_CONDITION_CARDTYPE_COUNT，scope=MONSTER_CARD_TYPE_SINGLE(对应类型)，min_value=数量 |
| FIELD_HAS_SPECIFIC_CARD | "场上有表侧表示的「XX」存在的场合"（P29新增·缺口6修复） | **场上存在特定卡名约束**：该效果的发动/适用以场上存在一张特定卡名的卡为前提。比通用 FIELD_CONDITION（数量+种族/属性筛选）更窄——制约条件限定为仅1张指定卡名。specificity 极高（卡池中仅1张），timing_window_multiplier 额外 ×0.60（比 FIELD_CONDITION 的 ×0.85 更严厉的折扣）。此约束与 FIELD_CONDITION 的区别：(1) FIELD_CONDITION 是数量+类型过滤（"有X只Y族怪兽"），范围宽泛 → ×0.85；(2) FIELD_HAS_SPECIFIC_CARD 是存在性检查（"有「打火石」存在"），仅1张指定卡名 → ×0.60；(3) 若场上需要同时满足两个条件（例如"有「A」存在 且 有2只以上X族怪兽"），则生成两个 TriggerConstraint（FIELD_HAS_SPECIFIC_CARD + FIELD_CONDITION），复合折扣取两者乘积 → ×0.60×0.85=×0.51。提取正则：`场上.{0,5}有表侧表示的「([^」]+)」存在的场合` / `(自己|对方)场上有「([^」]+)」存在的场合`。提取后：(1) constraint_type=FIELD_HAS_SPECIFIC_CARD；(2) scope=ScopeCondition(EXACT_NAME, 提取的卡名)；(3) relation=AND（默认）。此约束在 TI 匹配（§5.2）中也作为 AND 条件检查——需要 D 中有手段将该特定卡名放置在场上方可满足 |
| **GY_HAS_ARCHETYPE_CARDTYPE** | "自己墓地有「字段」仪式魔法卡存在的场合" / "自己墓地有「字段」[卡片类型]卡存在的场合"（P44新增·GAP-1修复） | **P44新增·墓地特定字段+卡片类型的条件约束**：该效果的发动前提是墓地中存在特定字段且特定卡片类型的卡。此约束是FIELD_CONDITION（场上条件）和SELF_IN_GY（自身位置）之外的第三种条件位置约束——不是"自身"在墓地，而是"另一张特定卡"在墓地。timing_window_multiplier 额外 ×0.65～0.75（字段+类型的双层过滤）。scope部分支持：(1) ARCHETYPE——字段约束（「巳剑」→ARCHETYPE:"巳剑"）；(2) CARD_TYPE或CARD_TYPE子类型——卡片类型约束（"仪式魔法卡"→子类型RITUAL_SPELL）。两项为AND复合——两者必须同时满足。复合折扣 = ARCHETYPE quality(×0.65) × CARD_TYPE 因子(×0.85) × AND_compact_penalty(0.95) ≈ 0.525。但实际中字段内相关卡的数量占比通常高于跨字段随机概率（字段卡组中字段卡密度高），故取保守值 ×0.70（介于纯字段折扣和全卡池概率之间）。提取正则：`自己墓地有「([^」]+)」([^卡的]+)(?:存在)?的场合` / `自己墓地有「([^」]+)」(.{0,15})卡存在的场合`。提取步骤：(a) 从condition_text中检测"自己墓地有"；(b) 提取「」中的字段名→ScopeCondition(ARCHETYPE,字段)；(c) 提取后续的卡片类型描述→ScopeCondition(CARD_TYPE或子类型,对应枚举)；(d) 设置constraint_type=GY_HAS_ARCHETYPE_CARDTYPE；(e) relation=AND。此约束在TI匹配（§5.2）中也作为AND条件检查——需要D中存在至少1张同时满足字段和卡片类型的卡，且该卡已被发动/送墓。若D中无满足条件的卡→timing_window=0（该效果在此卡组中永远无法发动）。示例（八云断巳剑）：条件"自己墓地有「巳剑」仪式魔法卡存在的场合"→ GY_HAS_ARCHETYPE_CARDTYPE(ARCHETYPE="巳剑", CARD_TYPE_SUB=RITUAL_SPELL)→timing_window ×0.70。详解见§4.3 COND扣分表中的对应条目 |
| NOT_SELF_ACTIVATED | "自己不是因自身效果特殊召唤的场合" | 排除自身触发 |
| AFTER_CHAIN_LINK | "连锁X以上" | 需要在指定连锁位置 |
| OPPONENT_TURN | "对方回合" | 仅在对方回合可发动（如陷阱卡或手坑的回合限制）|
| OWN_TURN | "自己回合" / "自己主要阶段" | 仅在自己回合可发动 |
| SELF_IN_GY | "这张卡在墓地存在的状态"（P23新增） | **自身在墓地作为触发前提状态**：该效果触发时此卡必须已在墓地。这不是"从墓地发动"（CONDITIONAL_IGNITION_FROM_GY），而是"事件发生时卡在墓地"的状态检查。常见于墓地诱发效果："这张卡在墓地存在的状态，当[事件X]发生的场合才能发动"。timing_window_multiplier 额外 ×0.85（附加状态约束）。此约束与触发条件搭配使用，不可单独存在。**P49-FIX-2扩展兼容触发条件列表**：SELF_IN_GY可与以下触发条件组合——(a) ON_BATTLE_DESTROYED_MONSTER_ALL / ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER（"墓地监视战破"模式，如科尔奇卡）；(b) ON_DESTROYED / ON_EFFECT_DESTROYED（自身已在墓地，监视其他卡被破坏）；(c) ON_SENT_TO_GY（自身已在墓地，监视其他卡送墓）；(d) ON_EFFECT_DAMAGE（自身已在墓地，监视效果伤害事件）；(e) ON_SPECIAL_SUMMON（监视场上特召事件）。当SELF_IN_GY与"非自身主语触发"组合时（如科尔奇卡），timing_window复合公式 = 基础窗口 × SELF_IN_GY(×0.85) × 触发源scope quality（如有）。见P49-FIX-7 GY-watcher模式 |
| SELF_IN_BANISH | "这张卡在除外状态"（P23新增） | **自身在除外区作为触发前提状态**：同 SELF_IN_GY 但位置为除外区。timing_window_multiplier 额外 ×0.80（除外区触发比墓地更罕见） |
| SELF_SPECIAL_SUMMONS_EXACT_NAME_CONSTRAINT | "自己把「XX」特殊召唤"（P23新增） | **自己特召特定卡名怪兽的过滤约束**：当 trigger_condition 回退为 ON_SPECIAL_SUMMON 但 condition_text 实际描述的是"自己把「XX」特殊召唤的场合"时，通过此 TriggerConstraint 收窄触发窗口。timing_window_multiplier 额外 ×0.60（精确卡名+自身操作双重约束） |
| BATTLE_OPPONENT_ATK_RANGE | "和攻击力X以上的怪兽进行战斗" | 战斗触发 + 对手攻击怪兽的ATK在指定范围内。提取 min_atk（如"攻击力2200以上"→ min=2200）和 max_atk（如"攻击力X以下"→ max=X，无上限则为None）。此约束直接影响：（1）timing_window_multiplier 额外 ×0.85；（2）在 TI 匹配时作为 AND 条件检查，D 中若对方无 ATK≥X 的怪兽则该效果的 MAT/DB=0；（3）在 MAT DB 计算中，若对手卡组 ATK 中位数 < min_atk，则该效果触发概率急剧下降 |
| SELF_MONSTER_IN_BATTLE | "自己怪兽进行战斗"（P30新增·GAP-5） | **己方怪兽参战约束**：战斗触发的前导条件——参战方必须是己方怪兽（而非对方怪兽）。此约束限定战斗方向：(1) 己方怪兽主动攻击（己方回合）→ 可触发；(2) 对方攻击己方怪兽（对方回合）→ 同样可触发（参战方仍为己方怪兽）。此约束不限定回合，仅限定"战场上谁的怪兽进入了战斗"。timing_window_multiplier 额外 ×0.90（相比"任意怪兽进行战斗"，约一半的战斗中己方怪兽是参战方）。提取正则：`自己怪兽进行战斗` / `自己的怪兽进行战斗` / `己方怪兽进行战斗`。此约束检测后自动与 trigger_condition（如 ON_DAMAGE_STEP_START）搭配，计算复合 timing_window |
| EXCLUDES_SELF_AS_PARTICIPANT | "这张卡以外的自己怪兽"（P30新增·GAP-5） | **排除自身参战约束**：战斗触发或效果适用的前导条件——自身（C）不能是战斗的参战方，必须由其他怪兽进入战斗。此约束在卡自身 ATK 极低（如本卡 ATK=0）时几乎总是满足（玩家不会让 ATK=0 的卡主动攻击），但在特定情况下有意义：(1) 若 C 有 PASSIVE ATK 增益（出场后 ATK ≠ 0 → C 变成潜在参战方），则此约束排除了 C 攻击或被攻击触发效果的路径；(2) 若 C 被对手效果强制攻击，此约束使效果不触发。timing_window_multiplier 额外 ×0.92（自身偶尔会参战，约8%概率）。提取正则：`这张卡以外的(自己)?怪兽` / `这张卡以外的己方怪兽`。此约束常与 SELF_MONSTER_IN_BATTLE 同时出现（如"这张卡以外的自己怪兽进行战斗的伤害步骤开始时"→ SELF_MONSTER_IN_BATTLE + EXCLUDES_SELF_AS_PARTICIPANT），复合折扣 = 0.90 × 0.92 × 0.90（组合折中）= 0.745。提取规则：在条件子句解析（§2.4.2 提取规则）中，检测"这张卡以外"→ EXCLUDES_SELF；检测"自己怪兽"+"战斗"→ SELF_MONSTER_IN_BATTLE。两者均为战斗相关 TriggerConstraint，relation=AND（必须同时满足） |
| **SELF_IN_MONSTER_ZONE** | "这张卡在怪兽区域存在"（P42新增·GAP-3） | **自身在怪兽区域作为发动条件**：该效果发动的前提是此卡自身已在怪兽区域存在（而非魔陷区、手卡、墓地等）。这是对效果发动时自身位置的约束——与此前 SELF_IN_GY（自身在墓地）和 SELF_IN_BANISH（自身在除外区）对称，但位置为怪兽区域。此约束对大多数主卡组怪兽而言"总是满足"（ISD路径已将卡放置到怪兽区，且效果①通常在该卡出场后使用），但仍需显式建模的原因：(1) 若此卡被卡的效果临时移动到魔陷区（如被当作装备卡或永续效果移动到后方），该效果不可发动；(2) 对灵摆怪兽，此约束区分"在怪兽区"和"在灵摆区"的不同发动条件；(3) 此约束意味着该效果不能在手卡/墓地从其他位置"遥控"发动。timing_window_multiplier 额外 ×0.92（绝大多数情况下满足，少量场景下例外）。提取正则：`这张卡在怪兽区域存在` / `此卡在怪兽区域存在` / `这张卡在怪兽卡区域存在`。判定规则：此约束需与 SELF_IN_GY、SELF_IN_BANISH 区分——检测文本含"怪兽区域"或"怪兽卡区域"（而非"墓地"或"除外状态"）→ SELF_IN_MONSTER_ZONE。若同时出现"这张卡在怪兽区域存在"和触发事件文本，则此约束为 relation=AND 的前置条件（必须先位置满足才能响应触发事件） |
| **DESTROYED_BY_ARCHETYPE_EFFECT** | "被名字带有「XX」的卡的效果破坏"（P36新增·GAP修复） | **P36新增**：被特定字段卡的效果破坏的约束。trigger_condition 基础为 ON_DESTROYED / ON_EFFECT_DESTROYED，但破坏来源被进一步限定为"卡名含有指定字段的卡的效果"。此约束将触发窗口从"任意效果破坏"收窄到"仅指定字段的卡的效果破坏"，显著降低触发概率：(1) 需在己方卡组D中存在该字段且能主动破坏己方卡的效果（通常只有本家卡才具备此能力）；(2) 对方极少使用该字段的卡且恰好破坏此卡。timing_window_multiplier 额外 ×0.40（保守估计触发概率约为泛用被破坏的40%，因依赖己方有+场上同时有可被破坏的此卡+有本家破坏效果可用）。提取正则：`被名字带有「([^」]+)」的卡的效果破坏` / `被「([^」]+)」卡的效果破坏`。提取后：(1) constraint_type=DESTROYED_BY_ARCHETYPE_EFFECT；(2) scope=ScopeCondition(ARCHETYPE, 提取的字段名)；(3) relation=AND。此约束在 TI 匹配（§5.2）中作为 AND 条件检查——需要 D 中存在可主动破坏己方卡且属于指定字段的卡。若 D 中无符合条件的破坏源 → timing_window = 0（此效果在己方卡组中无法触发）。同时触发条件可能从 ON_DESTROYED 细分：若文本仅写"被效果破坏"（不含战斗）→ trigger_condition 先细分为 ON_EFFECT_DESTROYED(0.35)，再叠加此约束(×0.40)=0.14。若文本写"被战斗·效果破坏"（含双路径）→ ON_DESTROYED(0.45)×0.40=0.18。注：若 D 中存在可以主动用自身效果破坏此卡的本家卡，则 `可主动触发修正 ×1.5` 也适用 → 最终窗口=0.14×1.5=0.21 或 0.18×1.5=0.27 |
| **TRIGGER_SOURCE_SCOPE** | "灵魂怪兽召唤·特殊召唤成功的场合" / "战士族怪兽被战斗破坏时" / "光属性怪兽特殊召唤成功时"等（P43新增·GAP-1修复） | **P43新增·触发源约束**：对触发事件源（被召唤/破坏/送墓/除外的怪兽本身）的属性进行过滤——只有当触发源怪兽满足scope条件时，触发条件才满足。此约束用于建模"当满足scope X的怪兽被召唤/破坏/送墓时触发"的语义，区别于：(1) SUMMON_TYPE_FILTER——按召唤方式过滤（同调/融合/超量等），而此约束按触发源怪兽的自有属性过滤；(2) scope体系（§3.1）——scope为原子效果的**目标**设计，而此约束过滤的是**触发事件源**。(3) OPPONENT_MONSTER_IS_SPECIAL_SUMMONED——仅按"是否特召"二元过滤，而此约束按scope条件（ABILITY/RACE/ATTRIBUTE/ARCHETYPE等）全维度过滤。scope部分支持：ABILITY（如"灵魂怪兽"→ABILITY:SPIRIT）、RACE（如"战士族怪兽"→RACE:"战士族"）、ATTRIBUTE（如"光属性怪兽"→ATTRIBUTE:"光"）、ARCHETYPE（如"字段名"怪兽→ARCHETYPE:"字段名"）、MONSTER_CARD_TYPE（如"仪式怪兽"→MONSTER_CARD_TYPE:"仪式"）以及它们的AND组合。timing_window_multiplier 额外 × scope对应的quality_multiplier（见§3.1质量乘数表——如ABILITY:SPIRIT=×0.70、单种族=×0.80、单属性=×0.80、单字段=×0.65），反映候选触发源池的收窄比例。提取正则：在触发条件子句中检测：`(\S+?)怪兽(召唤|特殊召唤|被战斗破坏|被效果破坏|被破坏|被送去墓地|被除外|回到手卡|反转){0,5}(成功)?的场合`。提取scope规则：(a) 若触发源修饰词为"灵魂"→映射为ScopeCondition(ABILITY,"SPIRIT")，quality_multiplier=×0.70；(b) 若为种族名（查种族映射表）→ScopeCondition(RACE,种族)，quality=×0.80；(c) 若为属性名→ScopeCondition(ATTRIBUTE,属性)，quality=×0.80；(d) 若为"XX族"→RACE映射；(e) 若为字段名「XX」→ScopeCondition(ARCHETYPE,字段)，quality=×0.65；(f) 若为"仪式/融合/同调/超量/链接/灵摆"等怪兽卡类型→ScopeCondition(MONSTER_CARD_TYPE,类型)，quality=对应值。若触发源修饰词中存在"这张卡以外的"（如效果①"这张卡以外的灵魂怪兽召唤·特殊召唤成功的场合"），则同时标记 self_excluded_at_trigger_source=True（另见DIV-1修复），timing_window额外×0.92。此约束在TI匹配（§5.2）中也作为AND条件——只有D中满足scope条件的怪兽产生对应事件时才算匹配。示例（灵魂鸟-巫鹤效果①）：ON_SUMMON(w=1.0) × ABILITY:SPIRIT(×0.70) × self_excluded(×0.92) × SELF_IN_MONSTER_ZONE(×0.92) = 0.59，正确反映仅灵魂怪兽召唤时的窄触发窗口 |
> **补丁注**：**P48新增·PASSIVE zone限定提取（INFRA-2）**：PASSIVE效果若限定为"在怪兽区域存在"（而非泛指"场上"），则触发约束标记为SELF_IN_MONSTER_ZONE——当卡被移动到魔陷区/灵摆区时PASSIVE失效。提取正则：`在怪兽(?:卡)?区域存在`→在`_parse_single_effect`中设置TriggerConstraint(constraint_type="SELF_IN_MONSTER_ZONE")
> **补丁注**：**P48新增·ON_OTHER_CARD_ACTIVATE sub_type推断（INFRA-4）**：当trigger_condition=ON_OTHER_CARD_ACTIVATE时，从文本自动推断响应对象子类型——"怪兽的效果"→OPPONENT_MONSTER_EFFECT_ACTIVATION，"魔法卡"→OPPONENT_SPELL_ACTIVATION，"陷阱卡"→OPPONENT_TRAP_ACTIVATION。子类型存储在TriggerConstraint中（若已有FIELD_CONDITION等约束则作为复合约束的scope）。此信息用于：(1)窄化timing_window折扣（MONSTER_EFFECT×0.85, SPELL×0.75, TRAP×0.65）；(2) TI/TO匹配中精确过滤事件类型

**BATTLE_OPPONENT_ATK_RANGE 对 timing_window 的双重惩罚**：
- 基础 timing_window（如 ON_ATTACK_DECLARED）= 0.5
- 自身必须是参战怪兽（非"任意攻击宣言"）→ 附加 0.9 折扣（仅战斗相关触发中，若 effect 自身为参战怪兽）
- trigger_constraint 惩罚 → ×0.85
- 即：0.5 × 0.9 × 0.85 × 主动触发加成1.5 = **0.574**（而非之前的 0.75）

**TriggerConstraint 对 ICP 的影响**：
- 有 trigger_constraint 的效果，其 timing_window_multiplier 额外 × 0.85（附加约束使触发时机更窄）
- **P36新增**：若约束为 DESTROYED_BY_ARCHETYPE_EFFECT → 使用专用乘数 ×0.40（不使用通用 0.85）。理由：此约束不仅要求"被破坏"（基础窗口已含），还要求破坏来源的卡属于特定字段——这显著收窄触发窗口（需要本家有破坏己方卡的效果+手中有该卡+场上同时有可被破坏目标，复合概率远低于 85%）。具体折扣逻辑：(1) 基础 ON_DESTROYED 窗口=0.45；(2) 本家卡破坏己方的概率（对手极少配合）→ 需D中有字段内主动破坏效果，查D中本字段卡的数量destruct_source_count；(3) 若destruct_source_count≥1且至少1张可主动发动破坏→×0.40（本家可主动破坏的复合概率）；若destruct_source_count=0（D中无本家破坏源）→×0.0（效果无法在己方卡组中触发，完全依赖对方，MAT/DB维度处理）；(4) 可主动触发修正仍适用×1.5（玩家可通过选择发动本家卡的效果破坏此卡来主动触发）；(5) 最终窗口=0.45×0.40×1.5=0.27（若D中有本家破坏源）。若D中无本家破坏源→该效果的ICP贡献≈0（仅在对方恰好使用该字段且有破坏效果时有极小概率触发，忽略不计）
- 若约束为 OPPONENT_TURN 或 OWN_TURN → 不适用上述 0.85 惩罚，而是直接应用对应的回合约束乘数（见 §3.3 时机窗口乘数表），并与基础 timing_window 乘数相乘
  - 如 ON_DAMAGE_STEP(0.2) + OPPONENT_TURN → adjusted = 0.2 × 0.7 = 0.14
  - 如 ON_ATTACK_DECLARED(0.5) + OWN_TURN → adjusted = 0.5 × 0.8 = 0.40
- **P30新增·GAP-5**：SELF_MONSTER_IN_BATTLE 和 EXCLUDES_SELF_AS_PARTICIPANT 使用专用乘数（分别为 ×0.90 和 ×0.92），不使用通用 0.85 惩罚。两者同时存在时复合折扣 = 0.90 × 0.92 × 0.90 = 0.745（第三个 0.90 为组合折中系数，反映两约束同时满足的额外门槛）
  - 如 ON_DAMAGE_STEP_START(0.25) + SELF_MONSTER_IN_BATTLE + EXCLUDES_SELF_AS_PARTICIPANT → adjusted = 0.25 × 0.745 × 可主动触发加成 1.5 = 0.279
- **P42新增·GAP-3**：SELF_IN_MONSTER_ZONE 使用专用乘数 ×0.92（绝大多数情况下满足）。此约束与 SELF_IN_GY(×0.85) 和 SELF_IN_BANISH(×0.80) 的位置约束体系对称——SELF_IN_MONSTER_ZONE 最易满足（卡已出场），故折扣最小（×0.92 vs ×0.85 vs ×0.80）。若同时存在 SELF_IN_MONSTER_ZONE 和 FIELD_CONDITION（场上条件），复合折扣 = 0.92 × 0.85 × 0.90 = 0.704（第三个 0.90 为组合折中系数）
- **P43新增·GAP-1**：TRIGGER_SOURCE_SCOPE 使用scope对应的quality_multiplier作为专用乘数（不使用通用×0.85惩罚）。不同scope类型的折扣不同：(1) ABILITY:SPIRIT→×0.70（灵魂怪兽约占总怪兽池的8~10%）；(2) 单种族RACE→×0.80（单一洲际如"战士族"约占怪兽池的15~20%）；(3) 单属性ATTRIBUTE→×0.80（单属性约占怪兽池的15~18%）；(4) 单字段ARCHETYPE→×0.65（单字段约占怪兽池的5~10%）；(5) MONSTER_CARD_TYPE（仪式/融合/同调/超量/链接/灵摆）分别对应各自比例的折扣。此约束的scope折扣已在各自的quality_multiplier中预定义（见§3.1），直接复用而非额外创建新折扣体系。若同时存在TRIGGER_SOURCE_SCOPE和SUMMON_TYPE_FILTER，复合折扣取两者乘积（如"灵魂怪兽融合召唤成功的场合"=ABILITY:SPIRIT×0.70 × FUSION比率×0.38 = 0.266）。若同时存在TRIGGER_SOURCE_SCOPE和trigger_source_self_excluded（见DIV-1修复），额外×0.92。最终复合公式：timing_window = 基础窗口 × scope_quality_multiplier × (0.92 若self_excluded) × (乘法码×若含其他约束)
- **P44新增·GAP-1**：GY_HAS_ARCHETYPE_CARDTYPE 使用专用乘数 ×0.70（不使用通用×0.85惩罚）。此值基于字段+卡片类型的AND复合折扣取保守值：(1) 字段约束 ARCHETYPE quality=×0.65（单字段约占怪兽池的5~10%）；(2) 卡片类型子类型约束 CARD_TYPE_SUB≈×0.85（"仪式魔法卡"在魔法卡中约占30~40%，在全部卡池中约占8~10%）；(3) AND复合 → 理论值 0.65×0.85×0.95(compact)=0.525。但实际中，字段内相关卡密度远高于全卡池随机概率——在己方巳剑卡组中，"巳剑"字段的仪式魔法卡（如巳剑降临）几乎必然存在且大概率已被送入墓地，因此实际条件满足概率远高于0.525。保守上调至0.70（反映字段内密度优势）。此约束的timing_window折扣直接作用于Effect的timing_window_multiplier（与TriggerConstraint的通用规则一致）。若同时存在GY_HAS_ARCHETYPE_CARDTYPE和FIELD_CONDITION（既有墓地条件又有场上条件），复合折扣取两者乘积。示例（八云断巳剑）：ON_ACTIVATION_CONDITIONAL timing_window=1.0（魔陷主动发出）→×GY_HAS_ARCHETYPE_CARDTYPE(×0.70)→最终窗口=0.70
- 若约束表达了过滤条件（如 OPPONENT_MONSTER_IS_SPECIAL_SUMMONED），该过滤在 §5.2 TI 匹配时也作为 AND 条件检查，降低误匹配概率
- 若 trigger_condition 本身未被细分（如 ON_DAMAGE_STEP），trigger_constraint 的存在能让评分更准确地反映触发频率

#### 2.4.0.2 ON_TARGETED 子类型拆分与 timing_window 细分（P23新增）

当 ON_TARGETED 的触发文本同时覆盖攻击对象和效果对象（如"成为攻击·效果的对象时"）：

```
ON_TARGETED_sub_type 枚举：
- ATTACK_TARGET: 仅攻击对象。timing_window = ON_ATTACK_DECLARED(0.50) × 主动触发加成(1.5) = 0.75
- EFFECT_TARGET: 仅效果取对象。timing_window = 0.30（对方不总使用取对象效果）
- BOTH: 两者均覆盖。synthetic_window = max(0.75, 0.30) = 0.75

# WHEN 惩罚按 sub_type 拆分（P23修复·P3）：
- ATTACK_TARGET 的 WHEN 乘数 = 0.95（攻击步骤不可跳过，miss timing 概率极低）
- EFFECT_TARGET 的 WHEN 乘数 = 0.85（效果对象可能因连锁处理而 miss timing）
- BOTH 的 WHEN 乘数 = max(0.95, 0.85) = 0.95（取最优触发窗口的 WHEN 惩罚）

# 提取正则：
ATTACK_TARGET: "成为攻击的对象时" / "被选择为攻击对象时"
EFFECT_TARGET: "成为效果的对象时" / "被选择为效果的对象时"
BOTH: "成为攻击·效果的对象时" / "成为攻击或效果的对象时"
```

**与 trigger_constraint 的关系**：若 ON_TARGETED 存在 sub_type，则 trigger_constraint 中 ATK_RANGE 约束（如"和攻击力X以上的怪兽进行战斗"）仅适用于 ATTACK_TARGET 子类型。

**提取规则**：
1. 在解析 Effect 的 trigger_condition 后，检查 condition_text 中是否有附加过滤
2. 匹配常见模式："[触发条件]时/场合，[附加条件]"
3. 若条件子句中出现"对方"+"特殊召唤"+"怪兽"+无"时/场合" → OPPONENT_MONSTER_IS_SPECIAL_SUMMONED
4. 若条件子句中出现"自己基本分比对方"+"少/多" → SELF_LP_LOWER
5. 若触发条件文本以"对方回合"开头（如"对方回合的战斗伤害计算时才能发动"）→ OPPONENT_TURN，提取后从 condition_text 中移除该前缀再匹配 trigger_condition
6. 若条件子句中出现"自己回合" / "自己主要阶段"（非"在主要阶段才能发动"这种已归入 trigger_condition 的）→ OWN_TURN
7. 若条件子句中出现"这张卡在墓地存在的状态" + 事件触发词（"场合/时"）→ SELF_IN_GY（P23新增）。此约束告知触发时自身位置必须在墓地。同时检查 condition_text 中是否还有"自己把「XX」特殊召唤的场合"等事件约束 → SELF_SPECIAL_SUMMONS_EXACT_NAME_CONSTRAINT（P23新增）
7b. （P42新增·GAP-3）若条件子句中出现"这张卡在怪兽区域存在" / "此卡在怪兽区域存在"（不含"墓地"或"除外"）→ SELF_IN_MONSTER_ZONE。此约束是效果发动的前置位置条件（自身必须在怪兽区域才能发动），timing_window_multiplier 额外 ×0.92。与 SELF_IN_GY（位置=墓地）和 SELF_IN_BANISH（位置=除外区）组成完整的位置约束三元组
8. 若条件子句中出现"攻击力"+"以上"+"怪兽"+"战斗"且 trigger_condition 为 ON_ATTACK_DECLARED 或 ON_DAMAGE_STEP_* → BATTLE_OPPONENT_ATK_RANGE。提取 min_atk = 紧跟"攻击力"后的数字（如"2200以上"→ 2200），max_atk = 若含"以下"则提取否则 None
9. （P29新增·缺口6修复）若条件子句中出现"场上有表侧表示的「XX」存在的场合" / "自己场上有「XX」存在的场合"等存在性卡名检查模式 → FIELD_HAS_SPECIFIC_CARD。提取「」中的卡名存入 scope=ScopeCondition(EXACT_NAME, 卡名)。判定优先于 FIELD_CONDITION——先检查是否为精确卡名存在性检查，若是则使用 FIELD_HAS_SPECIFIC_CARD（更窄的折扣 ×0.60），否则回退到 FIELD_CONDITION（数量+类型过滤，×0.85）。若同时存在 FIELD_CONDITION 和 FIELD_HAS_SPECIFIC_CARD（如"自己场上有「打火石」存在，且有2只以上机械族怪兽存在的场合"），两者均提取为独立的 TriggerConstraint，复合折扣取乘积
10. （P30新增·GAP-5）若条件子句中出现"这张卡以外的自己怪兽进行战斗" → 提取为两个 TriggerConstraint：(a) SELF_MONSTER_IN_BATTLE（"自己怪兽进行战斗"约束）；(b) EXCLUDES_SELF_AS_PARTICIPANT（"这张卡以外的"约束）。两个约束均为 relation=AND，复合折扣 = 0.90 × 0.92 × 0.90 = 0.745。检测先于通用"战斗"触发词匹配——若条件子句同时含"自己怪兽"和"战斗"且含"这张卡以外"→ 两约束同时提取
11. （P30新增·GAP-5）若条件子句中出现"自己怪兽进行战斗"但**不含**"这张卡以外" → 仅提取 SELF_MONSTER_IN_BATTLE（己方参战约束），不提取 EXCLUDES_SELF_AS_PARTICIPANT。此时 C 自身参战也可触发效果（如效果文本为"这张卡进行战斗的伤害步骤开始时"，但此情况下 trigger_condition 已通过 ON_ATTACK_DECLARED / ON_DAMAGE_STEP 等直接覆盖，SELF_MONSTER_IN_BATTLE 仅作为额外确认）
12. 提取的 constraint 存入 Effect.trigger_constraint
13. （P36新增·GAP修复）若条件子句中出现"被名字带有「XX」的卡的效果破坏" / "被「XX」卡的效果破坏" → DESTROYED_BY_ARCHETYPE_EFFECT。提取「」中的字段名存入 scope=ScopeCondition(ARCHETYPE, 字段名)。此约束的 timing_window 折扣(×0.40)不影响基础触发条件判定——先确定 trigger_condition（ON_DESTROYED/ON_EFFECT_DESTROYED），再叠加此约束的折扣。检测规则：(a) 条件子句含"被"+"破坏"；(b) 含"名字带有「XX」的卡的效果"模式；(c) 「」中的名称需在 strings.conf !setname 中存在（确认是字段而非精确卡名）→ 使用 DESTROYED_BY_ARCHETYPE_EFFECT。若「」中的名称对应精确卡名（cards.cdb中存在且setcode无对应字段）→ 则这是一个更窄的"被特定卡名的卡的效果破坏"约束，应使用 FIELD_HAS_SPECIFIC_CARD 或建立新的 DESTROYED_BY_EXACT_CARD_NAME EffectConstraint（更严厉的折扣 ×0.25）。判定优先级：此规则在通用"被破坏"触发匹配之后、FIELD_HAS_SPECIFIC_CARD 之前执行
14. （P43新增·GAP-1）若条件子句中出现触发源修饰词——触发事件的主语含有"灵魂怪兽"、"XX族怪兽"、"X属性怪兽"等对触发源怪兽属性的限定词 → TRIGGER_SOURCE_SCOPE。检测规则：(a) 条件子句含触发事件关键词（"召唤·特殊召唤成功" / "召唤成功" / "被战斗破坏" / "被效果破坏" / "被送去墓地" / "被除外" / "回到手卡"等）；(b) 事件主语（触发源怪兽）带有限定性修饰词（"灵魂"、种族名、属性名、字段名、怪兽卡类型等）；(c) 修饰词不在自身位置声明中（区分于"这张卡在怪兽区域存在"→SELF_IN_MONSTER_ZONE，"这张卡在墓地存在的状态"→SELF_IN_GY）。提取步骤：(i) 从condition_text中定位触发事件的主语部分；(ii) 检查主语中是否含ABILITY标签词（"灵魂"、"调整"、"二重"、"反转"、"卡通"、"同盟"）→ 映射为ScopeCondition(ABILITY,标签)，quality=对应值；(iii) 检查是否含种族名（查种族映射表）→ ScopeCondition(RACE,种族)，quality=×0.80；(iv) 检查是否含属性名→ ScopeCondition(ATTRIBUTE,属性)，quality=×0.80；(v) 检查是否含字段名「XX」→ ScopeCondition(ARCHETYPE,字段)，quality=×0.65；(vi) 检查是否含怪兽卡类型关键词（"仪式怪兽"等）→ ScopeCondition(MONSTER_CARD_TYPE,类型)，quality=对应值；(vii) 若主语前有"这张卡以外的"（如"这张卡以外的灵魂怪兽召唤·特殊召唤成功的场合"）→ 同时设置 trigger_source_self_excluded=True，timing_window额外×0.92（见DIV-1修复）；(viii) scope折扣取修饰词对应quality_multiplier（不使用通用×0.85惩罚）。此约束用于收窄触发事件的源候选池——如"灵魂怪兽召唤·特殊召唤成功的场合"的触发窗口 = 基础ON_SUMMON窗口(1.0) × ABILITY:SPIRIT(0.70) = 0.70（仅灵魂怪兽召唤时触发）。示例（灵魂鸟-巫鹤效果①）：ON_SUMMON(1.0) × ABILITY:SPIRIT(0.70) × self_excluded(0.92) × SELF_IN_MONSTER_ZONE(0.92) = 0.59。注意：此约束需与SUMMON_TYPE_FILTER区分——SUMMON_TYPE_FILTER过滤的是召唤方式（融合/同调等），TRIGGER_SOURCE_SCOPE过滤的是触发源怪兽的自身属性。两者可同时存在（如"灵魂怪兽融合召唤成功的场合"→SUMMON_TYPE_FILTER(FUSION) + TRIGGER_SOURCE_SCOPE(ABILITY:SPIRIT)），复合折扣取两者乘积
15. （P44新增·GAP-1）若条件子句中出现"自己墓地有「XX」[卡片类型]卡存在的场合"等墓地字段+卡片类型条件 → GY_HAS_ARCHETYPE_CARDTYPE。检测规则：(a) 条件子句含"自己墓地有"；(b) 含「」包围的字段名；(c) 含卡片类型描述（"仪式魔法卡"、"怪兽卡"、"魔法卡"、"陷阱卡"等）；(d) 不含"这张卡"自身位置声明。提取步骤：(i) 从condition_text提取「」中的字段名→scope1=ScopeCondition(ARCHETYPE,字段)；(ii) 提取后续卡片类型→scope2=ScopeCondition(CARD_TYPE_SUB,映射枚举)。卡片类型映射："仪式魔法卡"→RITUAL_SPELL（"仪式"+ "魔法卡"=魔法卡的仪式子类型）；"仪式怪兽"→MONSTER_CARD_TYPE="仪式"（见§3.1 MONSTER_CARD_TYPE表）；"魔法卡"→CARD_TYPE="魔法"; "陷阱卡"→CARD_TYPE="陷阱"; "怪兽卡"→CARD_TYPE="怪兽"；(iii) 设置constraint_type=GY_HAS_ARCHETYPE_CARDTYPE，scopes=[scope1, scope2]（AND关系），relation=AND；(iv) timing_window折扣=ARCHETYPE质量乘数(×0.65)×CARD_TYPE因子(×0.85)×AND_compact_penalty(0.95)≈0.525→取保守值×0.70（字段内同字段卡密度更高）。注意：此约束与FIELD_CONDITION（需场上条件）和SELF_IN_GY（自身在墓地）不同——GY_HAS_ARCHETYPE_CARDTYPE检测的是"墓地中有另一张特定卡"的状态。此约束在此后的TRIGGER_SOURCE_SCOPE检测之前执行（优先级更高——墓地条件先于触发源范围约束检查）。示例（八云断巳剑）：条件"自己墓地有「巳剑」仪式魔法卡存在的场合"→constraint_type=GY_HAS_ARCHETYPE_CARDTYPE，scope=(ARCHETYPE="巳剑", CARD_TYPE_SUB=RITUAL_SPELL)，timing_window ×0.70

### 2.5 频率限制类型枚举

> **code_gen_ident 全量目录（Phase B 对齐代码 `scorer/model/card/_enums_base.py`，P52-ARCH-5）**：下表为代码枚举全部成员（22），语义取自代码注释；「留白」= 框架正文尚无该成员设计定义值，属 Phase B 待补。

| code_gen_ident | 语义（代码注释） | 定义状态 |
|----------------|------------------|----------|
| NO_RESTRICTION |  | 见正文 |
| ONE_TIME_USE |  | 见正文 |
| HARD_OPT_CARDNAME |  | 见正文 |
| HARD_OPT_CARDNAME_VARIANT_LAUNCH |  | 见正文 |
| HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF |  | 见正文 |
| HARD_OPT_PER_EFFECT |  | 见正文 |
| HARD_OPT_PER_EFFECT_SINGLE |  | 见正文 |
| HARD_OPT_PER_EFFECT_SELECTIVE | §2.5: 选择性HARD_OPT（从多个编号中选） | 见正文 |
| HARD_OPT_DUEL | §2.5: 决斗中只能使用1次 | 见正文 |
| CHOOSE_ONE_PER_TURN |  | 见正文 |
| SOFT_OPT |  | 见正文 |
| RESOURCE_BOUNDED |  | 见正文 |
| TWICE_PER_TURN | ×1.7 | 见正文 |
| OPT_OPPONENT_TURN | ×1.35 | 见正文 |
| SOFT_OPT_PER_EFFECT | ×1.5 | 见正文 |
| OR_OUTPUT_ONE_PER_TURN | ×1.3 | 见正文 |
| PER_ZONE_ENTRY_ONE_TIME_USE | ×1.25 | 见正文 |
| SHARED_OPT | 互斥组聚合模式 | ×1.0（P54-FIX-5：互斥组聚合而非独立乘数；2026-08-12 与 CHOOSE_ONE 合并为统一互斥组，按 `shared_effect_ids` 分组 `sum×1/√n`；代码 `probability_tables/frequency_quality.py:84`） |
| HARD_OPT_PER_EFFECT_VARIANT3 | §2.5: 共享OPT变体3（与SHARED_OPT同语义的命名别名） | 见正文 |
| SUMMON_FREQ_NONE | 无召唤频率限制 | 见正文 |
| SUMMON_FREQ_HARD_OPT_PER_TURN | "1回合只能有1次特殊召唤" | 见正文 |
| SUMMON_FREQ_HARD_OPT_DUEL | "决斗中只能有1次特殊召唤" | 见正文 |

| 枚举值 | 中文文本模式 | 说明 |
|--------|-------------|------|
| NO_RESTRICTION | 无限制文本 | 可无限次使用（受其他约束）。**P24修复·G13**：对包含 SS_SELF_FROM_HAND / SS_SELF_FROM_GY / SS_SELF_FROM_HAND_GY / SS_SELF_FROM_BANISH 原子的怪兽效果，若文本中无任何频率限制声明（即匹配到 NO_RESTRICTION），则这些 SS_SELF 原子的 frequency_multiplier 自动降级为 1.5（SOFT_OPT 等效），而非默认的 2.0。理由：现代游戏王中几乎所有"从手卡自身特召"的效果都有 Hard OPT 或 Soft OPT，"完全无限制从手卡特召"在现代卡中极为罕见（仅存在于极少数早期旧卡）。此默认折扣仅适用于怪兽卡的 SS_SELF 类原子（魔陷天然 ONE_TIME_USE 不受影响）。若 OCG 裁定确认该卡确实无频率限制（需外部数据，非文本推断），可手动覆盖为 2.0。<br>**P35新增·GAP-MEDIUM修复**：物理一次性触发自动修正——对满足以下全部条件的NO_RESTRICTION效果，frequency_multiplier 自动修正为 1.0（等效ONE_TIME_USE，因为该效果物理上每copy只能触发一次，不因文本未声明频率限制而可复用）：(1) trigger_condition ∈ {ON_XYZ_SUMMON, ON_SYNCHRO_SUMMON, ON_FUSION_SUMMON, ON_LINK_SUMMON, ON_RITUAL_SUMMON}；(2) 文本含"这张卡"（自身约束——效果仅在自身被该方式召唤时触发，而非任意同调/超量等召唤事件）；(3) frequency_restriction == NO_RESTRICTION（文本无频率声明）。理由：一只怪兽在一次决斗中通常只能被特定方式召唤一次（除非被弹回额外卡组后重新召唤，但这需要额外手段+额外资源，正常对局中几乎不会发生），其ON_*_SUMMON触发效果物理上等价于ONE_TIME_USE。若OCG裁定确认该卡可被弹回后重新触发（需外部数据），可手动覆盖为 SOFT_OPT ×1.5。此修正与P24的G13修正不冲突——G13针对SS_SELF类主动效果，此修正针对ON_*_SUMMON被动触发效果——两者作用于不同的效果类型。
| ONE_TIME_USE | 天然一次性（魔法/陷阱卡发动后送墓） | 仅一次性使用，不可循环 |
| HARD_OPT_CARDNAME | "这个卡名的效果1回合只能使用1次" | 全卡 Hard OPT |
| HARD_OPT_CARDNAME_VARIANT_LAUNCH | "「XX」在1回合只能发动1张" | 卡名级发动次数限制（与HARD_OPT_CARDNAME同效，frequency_multiplier=1.0） |
| **HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF** | "这个卡名的卡在1回合只能发动1张"（P46新增·GAP-1修复） | **P46新增**：自指格式的卡名级发动次数限制——使用"这个卡名的卡"代替「XX」括号格式。语义与标牌格式完全相同（frequency_multiplier=1.0）。提取正则：`这个卡名的卡在1回合只能发动1张` / `这张卡名的卡1回合只能发动1张`。覆盖~50+张使用自指格式的魔法·陷阱卡。处理方式：(1) 频率限制标记为此枚举；(2) 在§2.6规则4中剥离；(3) 与ONE_TIME_USE聚合时取min |
| HARD_OPT_PER_EFFECT | "这个卡名的①②效果1回合各能使用1次" | 每个编号效果独立 Hard OPT |
| HARD_OPT_PER_EFFECT_SELECTIVE | "这个卡名的②的效果1回合只能使用1次"（P27新增·ISSUE-3修复） | **特定编号单向频率限制**：仅指定编号效果受 Hard OPT 限制，其余效果无限制。与 HARD_OPT_PER_EFFECT（全部编号效果均受限制）的关键区别：未提及的编号效果 frequency_multiplier = NO_RESTRICTION ×2.0。此模式常见于"被动增益+主动效果"混合卡（如本卡：效果①为被动增益无限制，效果②有 HARD OPT）。提取正则：`这个卡名的([①②③④⑤])的效果1回合只能使用1次`。frequency_multiplier：受限制编号效果 ×1.0，未提及编号效果 ×2.0（NO_RESTRICTION）。详见 §2.6 剥离规则 |
| **HARD_OPT_PER_EFFECT_SINGLE** | **"那个效果1回合只能使用1次"（P49-FIX-5）** | **P49新增·"那个效果"措辞变体**：使用"那个效果"（而非"这个卡名的X效果"）指代当前编号效果的频率限制。语法上"那个效果"=指定效果（仅指代当前效果），语义等价于 HARD_OPT_PER_EFFECT_SELECTIVE（单效果hard OPT）。但措辞形式不同——"那个效果"不必显式声明编号，因为文本中该声明紧挨着或被引用的就是当前效果。frequency_multiplier=×1.0。提取正则：`那个效果1回合只能使用1次` / `那个效果1回合只能有1次使用`。与HARD_OPT_CARDNAME（全卡hard OPT）的关键区别：此限制仅约束单个效果，卡的其他效果（如PASSIVE、无频率声明的其他编号效果）不受影响。常见于单效果怪兽（仅①效果且文本中只有这一个效果）——"那个效果"自然指代唯一的①效果。覆盖~25+张使用此措辞的卡（如淘气仙星·科尔奇卡） |
| **SUMMON_FREQ_HARD_OPT_PER_TURN** | **"自己对「XX」1回合只能有1次特殊召唤" / "「XX」1回合只能有1次特殊召唤"（P49-FIX-4）** | **P49新增·召唤频率限制（独立于效果频率）**：这是卡片的**出场层面**频率约束——限制该卡名每回合能被特殊召唤的次数（通常1次）。与Effect.frequency_restriction的区别：(1) 召唤限制→影响ISD（第二张同名卡出场概率）；(2) 效果限制→影响ICP（已出场情况下效果可发动次数）。一张卡可同时拥有两者（如科尔奇卡：召唤限制+效果频率限制）。提取正则：`自己对「([^」]+)」1回合只能有1次特殊召唤` / `「([^」]+)」1回合只能有1次特殊召唤`。存储为Card.summon_frequency_restriction。frequency_multiplier影响ISD而非ICP：第二张同名卡在已有第一张在场时的ISD出场概率×0（直接禁止），第一张卡本身的ISD不受影响。若"1回合只能有1次特殊召唤"声明后还紧跟效果频率声明（如"，那个效果1回合只能使用1次"）→两者独立提取，分别存储 |
| HARD_OPT_DUEL | "决斗中只能使用1次" | 一场决斗一次 |
| SOFT_OPT | "1回合1次"（不含"这个卡名"） | 每张同名 copy 均可使用 1 次 |
| SOFT_OPT_PER_EFFECT | "1回合1次，[效果描述]" | 每个此效果每 copy 各 1 次 |
| CHOOSE_ONE_PER_TURN | "1回合1次，从以下效果选择1个发动" | 多选一 |
| OR_OUTPUT_ONE_PER_TURN | "加入手卡或特殊召唤" / "A或B" / "A，或B" | 产出侧二选一（非标准"从以下效果选择"格式）。同一Effect内的多个产出是OR关系，玩家只能选择其一。详见§3.5 ICP聚合中的OR产出处理 |
| TWICE_PER_TURN | "1回合最多2次" | **P52-FIX-8**：frequency_multiplier=×1.7。介于ONE_TIME_USE(×1.0)和NO_RESTRICTION(×2.0)之间。推理：每copy每回合可最多使用2次=比SOFT_OPT(×1.5，每copy仅1次)多一次使用机会→+0.2溢价。公式=1.0+0.5(SOFT_OPT基础溢价)+0.2(第二次使用溢价)=1.7。若卡的频率声明为TWICE_PER_TURN且实际仅有1个cost可支付（availability_factor<0.5）→有效乘数=1.7×availability_factor |
| OPT_OPPONENT_TURN | "对方回合1次" | **P52-FIX-8**：frequency_multiplier=×1.35。仅在对方回合可用1次——窗口比SOFT_OPT(任何时机1次)窄但仍有复用价值。公式=1.0+0.35(对方回合专用溢价)=1.35。若卡同时可在己方回合使用（文本为"1回合1次，对方回合也能发动"）→使用SOFT_OPT的×1.5 |
| **RESOURCE_BOUNDED** | 无频率文本，但效果受隐式资源约束。可用次数 = floor(可用资源量/每次消耗量)。默认 max_uses = 2（超量怪兽代破/取除素材的典型值）。频率乘数 = 1.0 + 0.3×(max_uses - 1)，上限 ×2.0。**P30扩展·GAP-6**：自检范围从"仅代破效果"扩展至**任意消耗有限资源池的效果**——凡 effect 的 cost 或 atoms 中包含：(1) COST_DETACH_XYZ_MATERIAL / COST_DETACH_XYZ_MATERIAL_MULTI（取除超量素材）；(2) 消耗指示物类（"把X个指示物取除"）；(3) 消耗自身 ATK/素材值（"这张卡的攻击力每下降X", 且ATK为有限初始值），且 effect_text 中无任何频率限制声明，则自动标记为 RESOURCE_BOUNDED。max_uses = floor(资源池初始量 / 每次消耗量)。对超量素材：初始量 = Card 出场素材期望数（默认2），每次消耗=1（或 N_estimated），max_uses = 初始量 / 每次消耗。对指示物：需从 effect_text 提取指示物名称和初始放置量，若无法提取初始量 → 默认 max_uses = 2。提取优先级：代破 > 超量素材取除 > 指示物消耗。此扩展修复了效果③（"任意数量取除"无频率文本但受素材约束）被错误归入 NO_RESTRICTION(×2.0) 的高估问题 | 资源约束下的有限复用
> **补丁注**：**P36扩展·GAP-MEDIUM扩展**：物理一次性触发修正白名单扩展——新增 trigger_condition ∈ {ON_SUMMON, ON_NORMAL_SUMMON} 进入白名单（原白名单仅含额外卡组特殊召唤触发）。扩展条件：除满足原规则(2)(3)外，额外要求效果文本含"这张卡破坏"（即效果本身导致自身离场，而非仅触发后留在场上）。理由：废铁金刚等怪兽在通常召唤成功时触发自身破坏——该怪兽召唤后立即离场，同一copy不可能再次触发召唤时效果（除非被回收后重新召唤，但这需要额外资源循环）。若效果文本含"那张卡破坏"或"那些怪兽破坏"但不含"这张卡"×"破坏"的组合（即破坏的是其他卡而非自身）→ 不适用此修正（破坏其他卡不导致自身离场，理论上可多次使用该copy召唤其他同名卡）。
> **补丁注**：**P36新增·GAP修复**：墓地触发回收效果的物理频率约束——对满足以下全部条件的NO_RESTRICTION RECOVER_* / SEARCH_* 原子，frequency_multiplier 自动降级为 ×1.5（SOFT_OPT等效）：(1) trigger_condition ∈ {ON_DESTROYED, ON_EFFECT_DESTROYED, ON_SENT_TO_GY, ON_BANISHED}（墓地/除外区触发的被动效果）；(2) 效果产出"加入手卡" / "在自己场上特殊召唤"（即回收/再生类原子，卡从墓地/除外区转移到手卡/场上后离开原触发位置）；(3) frequency_restriction == NO_RESTRICTION。理由：墓地触发→回收→卡离开墓地的效果，每次触发后卡已不在原位，要再次触发需要：(i) 卡再次从手卡/场上进入墓地；(ii) 再次满足触发条件。这个"在墓地→触发→离开墓地→再次回墓地→再次触发"的循环需要一个完整回合的周转，物理上无法连续触发。NO_RESTRICTION ×2.0 无视了这种隐式物理约束。此修正与上述物理一次性修正的区别：前者针对"出场即触发→效果后离场"模式（×1.0），此修正针对"在墓地触发→回收后离开墓地→可循环但需周转"模式（×1.5）。若OCG裁定确认该卡可在同一回合内完成循环（需外部数据），可手动覆盖回 ×2.0
> **补丁注**：**P48-FIX-3·不可逆离场触发物理一次性约束**：对满足以下全部条件的NO_RESTRICTION效果，frequency_multiplier 自动修正为 ×1.0（等效ONE_TIME_USE）：(1) trigger_condition ∈ {ON_DESTROYED, ON_EFFECT_DESTROYED, ON_BATTLE_DESTROYED, ON_SENT_TO_GY, ON_BANISHED, ON_TRIBUTED, ON_USED_AS_MATERIAL}（不可逆离场事件——卡从场上永久移走，同一copy不可能再次经历同类事件）；(2) 效果原子中不存在自我回收类型（SS_SELF_FROM_GY, SS_SELF_FROM_BANISH, SS_SELF_FROM_HAND_GY, RECOVER_TO_HAND, RECOVER_TO_FIELD, RECOVER_TO_DECK, SELF_RETURN_TO_HAND）——即触发后卡留在墓地/除外区，不会回到可再次被破坏的位置；(3) frequency_restriction == NO_RESTRICTION。理由：以薰风松鼠为例——"被卡的效果破坏送去墓地时，从卡组特召1只薰风怪兽"。触发后卡留在墓地，（a）不会自动返回场上；（b）没有"从墓地特召自身"的自我再生能力；（c）要再次触发需要完整的"苏生→再出场→再次被破坏→再次送墓"循环，这需要至少两张外部卡（苏生卡+破坏卡）配合。物理上每copy只能触发一次，不能复用。此修正区别于P36的墓地回收约束（×1.5）——P36针对"触发后卡离开墓地"的回收型效果（卡离开墓地后可能通过其他手段重新回墓地→再触发→有一定循环性），而此修正针对"触发后卡留在墓地"的非回收型效果（卡静止在墓地中，不可能再次经历被破坏事件）。影响范围：~300+张使用"被破坏时从卡组特召其他怪兽"、"被送去墓地时发动"等非自我回收的浮游/遗言效果卡片
> **补丁注**：**P42新增·GAP-5·Spirit专属**：Spirit怪兽回手效果的物理频率约束——对满足以下全部条件的NO_RESTRICTION SELF_RETURN_TO_HAND 原子，frequency_multiplier 自动修正为 ×1.0（等效ONE_TIME_USE）：(1) C.is_spirit == True 或 C.inferred_spirit == True（该卡为灵魂怪兽）；(2) 效果含 SELF_RETURN_TO_HAND 原子；(3) frequency_restriction == NO_RESTRICTION（文本无频率声明，如灵魂鸟-巫鹤的效果②）。理由：一只Spirit怪兽在一次出场期间只能经历一次"自身召唤的回合的结束阶段"——回合结束回手后卡已不在场上，同一copy不可能再次触发回手效果（除非被重新召唤→再存活一回合→再次到结束阶段，这需要额外通召权+额外回合，是完整循环而非重复触发）。此约束的物理本质是：Spirit回手是"一次出场→一次回手"的一对一关系，每copy每出场一次只发生一次回手，不存在同一copy反复触发的可能。若考虑"回手→下回合再通召→再回手"的循环，此循环速率远低于SOFT_OPT（每回合只能通召一次，Spirit的通召权是竞争性资源），故 ×1.0 是最保守的估计。若OCG裁定确认该Spirit怪兽可通过其他手段（如"二重召唤"）在同一回合重新出场并再次回手（需外部数据），可手动覆盖为 ×1.5。此修正与P35的物理一次性修正（触发条件白名单）和P36的墓地回收物理约束（墓地触发→回收→离开墓地）均不同——GAP-5是Spirit专属的机制性约束，作用于"自身召唤事件→结束阶段回手"的复合触发路径
> **补丁注**：**P51新增·FIX-3·攻击宣言触发的物理频率上限**：对满足以下全部条件的NO_RESTRICTION效果，frequency_multiplier 自动修正为 ×1.2（而非NO_RESTRICTION默认的×2.0）：(1) trigger_condition == ON_ATTACK_DECLARED（效果在攻击宣言时触发）；(2) 该卡不具备多次攻击能力（effect_text中不含"这张卡在同1次战斗阶段中可以作2次攻击"、"可以向对方怪兽全部各作1次攻击"等多攻声明）；(3) frequency_restriction == NO_RESTRICTION。理由：一只怪兽在没有多攻能力的情况下，每回合默认只能攻击1次→攻击宣言触发效果的最大物理上限=1次/回合。NO_RESTRICTION的×2.0假设了约2次/回合的可复用性，显著高于物理上限。×1.2修正反映"即使无频率声明，每回合最多使用1次"的现实——比ONE_TIME_USE(×1.0)略高（考虑到卡片可连续多回合使用），但远低于自由复用的×2.0。若C具备多攻能力（如装备了"恶魔之斧"类可多攻的卡）→ 保留NO_RESTRICTION×2.0（多攻使每回合可触发多次）。若文本含HARD_OPT声明→ 按min规则取更严格者（×1.0 < ×1.2 → 最终×1.0）。影响范围：~150+张使用ON_ATTACK_DECLARED触发且无频率声明/多攻能力的卡片（如槌子巨象效果③等）

**P45新增·频率限制聚合规则（DIV-2修复）**：

当一张卡同时满足多个频率限制条件时（如速攻魔法同时有 HARD_OPT_CARDNAME_VARIANT_LAUNCH 和 ONE_TIME_USE），取所有限制的**最小值**（最严格者），而非相乘：
```
frequency_multiplier = min(f1, f2, ..., fn)
# 例：HARD_OPT=1.0 且 ONE_TIME_USE=1.0 → min(1.0, 1.0) = 1.0（无冲突）
# 例：NO_RESTRICTION=2.0 且 ONE_TIME_USE=1.0 → min(2.0, 1.0) = 1.0（天然一次性覆盖）
# 例：HARD_OPT=1.0 且 RESOURCE_BOUNDED=1.3 → min(1.0, 1.3) = 1.0（HARD_OPT更严格）
```
此规则防止频率限制的乘法累积导致错误折扣（如未来若ONE_TIME_USE改为×0.9，min规则可保证正确行为）。

**P47新增·FIX-6·代破RESOURCE_BOUNDED与HARD_OPT_PER_EFFECT的min一致性**：

当卡片同时拥有频率声明（如HARD_OPT_PER_EFFECT）和代破效果时，代破独立计分路径（`destroy_substitute_score`, §3.2.1 S）中的`frequency_multiplier`必须受卡片频率声明约束，取min：
```
# === P47-FIX-6 代破频率一致性 ===
# 代破独立路径默认使用 RESOURCE_BOUNDED 频率模型（max_uses=2 → ×1.3）
# 但若卡的频率声明为 HARD_OPT_PER_EFFECT，效果②（代破）的实际可用次数为1次/回合
# frequency_multiplier = min(RESOURCE_BOUNDED默认乘数, HARD_OPT_PER_EFFECT乘数)
# 例：巳剑之尊麁正 → min(1.3, 1.0) = 1.0（正确：每回合最多用代破1次，而非2次）

if card.frequency_restriction in {HARD_OPT_PER_EFFECT, HARD_OPT_CARDNAME}:
    # 全卡/全效果的频率限制要求每个效果每回合最多1次
    # 代破也在限制范围内——OCG规则明确"这个卡名的①②的效果1回合各能使用1次"适用于所有编号效果
    effect_frequency_multiplier = min(
        resource_bounded_multiplier,  # RESOURCE_BOUNDED的乘数（默认1.3）
        1.0  # HARD_OPT_PER_EFFECT的乘数
    )
elif card.frequency_restriction == NO_RESTRICTION:
    # 无频率声明→代破独立路径使用RESOURCE_BOUNDED默认值
    effect_frequency_multiplier = resource_bounded_multiplier
```
此修复消除代破路径中 HARD_OPT_PER_EFFECT 和 RESOURCE_BOUNDED 的23%高估（1.3 → 1.0）。详见§3.2.1 S代破效果关键属性中的frequency_multiplier字段。

**ONE_TIME_USE 自动判定规则**：
以下卡片类型天然为一次性使用（发动后送入墓地，不经回收无法再次使用）：
- 魔法卡：spell_type ∈ {NORMAL, QUICKPLAY, RITUAL} → 自动标记为 ONE_TIME_USE
- 陷阱卡：trap_type == NORMAL → 自动标记为 ONE_TIME_USE
- 永续魔法（CONTINUOUS）、永续陷阱（CONTINUOUS）、场地魔法（FIELD）、装备魔法（EQUIP）、反击陷阱（COUNTER）发动后可留在场上或影响持续，不在此列
- 灵摆卡作为魔法卡在灵摆区发动后留在场上 → 不属于 ONE_TIME_USE（可同时作为灵摆刻度持续存在）

ONE_TIME_USE 的频率乘数固定为 ×1.0（与可复用效果的 NO_RESTRICTION ×2.0 区分）。

**提取规则（正则）**：
```python
# 简体中文优先匹配
patterns = {
    "HARD_OPT_CARDNAME": r"这个卡名的效果1回合只能使用1次",
    "HARD_OPT_CARDNAME_VARIANT": r"这个卡名的效果在决斗中只能使用1次",
    "HARD_OPT_PER_EFFECT": r"这个卡名的[①②③④⑤](\s*[②③④⑤])*效果1回合各能使用1次",
    "HARD_OPT_PER_EFFECT_VARIANT": r"这个卡名的[①②③④⑤](\s*[②③④⑤])*效果1回合可以各使用1次",
    "HARD_OPT_PER_EFFECT_VARIANT2": r"这个卡名的[①②③④⑤]的效果1回合各能使用1次",     # 如"这个卡名的①②的效果1回合各能使用1次"
    "HARD_OPT_PER_EFFECT_VARIANT3": r"这个卡名的[①②③④⑤]的效果1回合只能有1次使用其中任意1个",  # 选发HARD OPT
    "HARD_OPT_PER_EFFECT_SELECTIVE": r"这个卡名的([①②③④⑤])的效果1回合只能使用1次",  # P27新增·ISSUE-3修复：特定编号单向频率限制（如"这个卡名的②的效果1回合只能使用1次"）
    "HARD_OPT_PER_EFFECT_SINGLE": r"那个效果1回合只能使用1次",  # P49新增·FIX-5："那个效果"措辞变体——指代当前编号效果的单效果HARD OPT
    "SUMMON_FREQ_HARD_OPT_PER_TURN": r"(?:自己对)?「([^」]+)」1回合只能有1次特殊召唤",  # P49新增·FIX-4：召唤频率限制（独立于效果频率），提取卡名确认与自身卡名匹配
    "HARD_OPT_CARDNAME_VARIANT2": r"这个卡名的效果1回合只能有1次使用其中任意1个",          # 全卡选发HARD OPT
    "HARD_OPT_DUEL": r"(决斗中|在决斗中)只能使用1次",
    "SOFT_OPT_PER_EFFECT_VARIANT": r"这个效果1回合只能使用1次",
    "SOFT_OPT_PER_EFFECT_VARIANT_N": r"这个效果1回合只能使用(\d+)次",
    "SOFT_OPT_VARIANT": r"1回合只能使用1次",
    "SOFT_OPT": r"(?<!"这个卡名的效果")(?<!"这个卡名的)(?<!"这个效果的)(?<!"这个效果)1回合1次",
    "CHOOSE_ONE_PER_TURN": r"1回合1次.*从以下效果(?:选择|选)\d个(?:发动|适用)",  # P46扩展·GAP-2修复：新增"选"和"适用"关键词
    "HARD_OPT_CARDNAME_VARIANT_LAUNCH": r"「([^」]+)」在1回合只能发动1张",  # 卡名级发动次数限制：同义于HARD_OPT_CARDNAME但表述为"发动"而非"使用"（如贪欲之瓶）
    "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF": r"这个卡名的卡在1回合只能发动1张",  # P46新增·GAP-1修复：自指格式的卡名级发动次数限制（如巳剑劝请）
    "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF_V2": r"这张卡名的卡1回合只能发动1张",  # P46新增·旧式翻译变体
    "OR_OUTPUT_ONE_PER_TURN": r"(加入手卡或特殊召唤|[^从以].*?或.*?(特殊召唤|加入手卡|送去墓地|除外|回到))",  # 产出侧二选一：A或B模式（非经典CHOOSE_ONE格式），需二次确认不是scopes的"A或者B"
    "TWICE_PER_TURN": r"1回合最多2次",
    "OPT_OPPONENT_TURN": r"对方回合1次",
    # RESOURCE_BOUNDED 不由正则提取——由代破效果识别后自动设定
}
```

**P54新增·FIX-5·共享OPT（HARD_OPT_PER_EFFECT_VARIANT3）的ICP聚合max规则**：

> **问题**：HARD_OPT_PER_EFFECT_VARIANT3（"这个卡名的①②的效果1回合只能有1次使用其中任意1个"）是两个独立编号效果之间的**共享频率限制**——每回合只能选①或②之一发动，不能两者都发动。若框架的默认ICP聚合对两个效果求和→造成约2倍系统性高估。

**修复规则**：

```python
def apply_shared_opt_aggregation(C):
    """
    对共享OPT的效果组使用互斥组聚合（2026-08-12 统一为 sum×1/√n）。

    共享OPT的特征：
    - 多个编号效果（如①和②）
    - 频率声明为HARD_OPT_PER_EFFECT_VARIANT3：
      "这个卡名的①②的效果1回合只能有1次使用其中任意1个"
    - 每回合玩家只能从{①,②}中选择1个发动

    2026-08-12 统一互斥组：与 CHOOSE_ONE 合并为同一原子的两种检测模式，
    检测结果统一写入 FREQUENCY_RESTRICTION 原子的 shared_effect_ids，
    打分端按 shared_effect_ids 分组，组内 sum×1/√n（n=组内effect数，n=1不打折）。
    ② 也归入共享组（修复 bullet 拆分后编号错位导致②被排除的问题）。
    """
    for card in D:
        # 检测共享OPT模式
        shared_opt_groups = detect_shared_opt_effects(card)
        # 返回如 [(eff_1, eff_2, eff_3)] 列表（含①的全部bullet + ②自身）

        for group in shared_opt_groups:
            # 计算各效果ICP
            individual_icps = [calculate_effect_icp(eff) for eff in group]

            # 互斥组聚合 = sum(各效果ICP) × 1/√n
            group_aggregated_icp = sum(individual_icps) / (len(individual_icps) ** 0.5)

            # 用此聚合值替代原位各效果的ICP之和
            card.effect_group_icp[group_id] = group_aggregated_icp

def detect_shared_opt_effects(card):
    """
    检测卡片的共享OPT效果组。
    例：自奏之阶（Crescendo）→ ①和②共享OPT
    """
    if card.frequency_restriction == 'HARD_OPT_PER_EFFECT_VARIANT3':
        # 从频率声明文本中提取受影响的编号
        # "这个卡名的①②的效果1回合只能有1次使用其中任意1个"
        # → affected_numbers = [1, 2]（2026-08-12：展开为①的全部bullet + ②自身）
        affected_numbers = extract_affected_effect_numbers(card)
        affected_effects = [card.effects[n-1] for n in affected_numbers]
        return [(affected_effects)]  # 一组共享OPT
    return []
```

**与CHOOSE_ONE_PER_TURN的区别**（2026-08-12 起已统一）：

| 维度 | CHOOSE_ONE_PER_TURN | shared_opt (HARD_OPT_PER_EFFECT_VARIANT3) |
|------|--------------------|------------------------------------------|
| 作用层级 | 同一Effect内的多个●子项 | 多个独立Effect（不同编号）之间 |
| 聚合方式 | 统一互斥组：sum×1/√n | 统一互斥组：sum×1/√n（与CHOOSE_ONE同一公式） |
| 检测模式 | 文本"从以下效果选择1个发动"+●bullet | 文本"①②的效果1回合只能有1次使用其中任意1个" |
| 组标记 | FREQUENCY_RESTRICTION.shared_effect_ids | 同一字段 |

（历史：P54曾用 max+flexibility_bonus(+0.5)，CHOOSE_ONE用max+0.3；2026-08-12 统一为 sum×1/√n，消除两套公式叠加不自洽问题。）

**自奏之阶（Crescendo）实例**：
```
效果①: 对方效果发动时,除外墓地的此卡→无效并破坏（NEGATE+DESTROY）
       ICP≈2.8
效果②: 自己主要阶段,除外墓地的此卡→从手卡特召自奏怪兽（SS_FROM_HAND）
       ICP≈1.5

共享OPT聚合:
  max(2.8, 1.5) + 0.5 = 3.3
  而非错误求和: 2.8 + 1.5 = 4.3（≈23%高估）
```

---

### 2.6 效果文本分段

**原子平铺顺序（2026-08-16 阶段A·文本序语义角色）**：每个效果组的平铺原子按**阅读顺序**稳定重排
（`text_parser/_role_order.py`）：`0频率(FREQUENCY_RESTRICTION) → 1条件(TRIGGER_*) → 2时机(TIMING_WORD)
→ 3代价(COSTS) → 4选发/必发(MANDATORY) → 5入连锁(CHAIN) → 6动作(其余原子) → 7派生属性(is_meta 非角色，
如 SPELL_SPEED/TARGETS_HOW/ACTIVATION_SOURCE/语义原子)`. seq 重标为效果内全局文本序位置（原元数据/动作
两段各自 0 起，无全局意义）。打分零影响（消费端全部按类型读，不依赖位置）；refactor_equiv 隔离实验验证。

**代码结构（2026-08-16 四段拆分）**：`segment_card` 按 主/灵摆 × 声明/效果 四次调用解析。
`extract_region_declarations(card, text)`（`text_parser/_region_decl.py`，由原 `atomize_effect`
声明识别段提出）承担声明识别：素材行 → `MATERIAL_REQUIREMENT` 声明原子；选择性/区域级频率 →
`selective_hard_opts`（跨段传给效果段打频率原子）；剥离卡名频率句/前导句/仪式前导/PSCT 附注。
返回 `(声明原子, selective_hard_opts, 剥离后效果文本)`。`atomize_effect(card, 剥离后文本,
selective_hard_opts=...)` 只做效果分段 + 频率/触发原子同步。声明进 ceffects[0]，主效果进 [1]，
灵摆效果进 [2]。剥离行为与拆分前逐字一致（全池声明段逐区域等价 + 抽样端到端逐原子等价验证）。

**P48新增·前导剥离规则精化（EMP-2/INFRA-1修复）**：`_strip_preamble`仅剥离**卡片级别**的规则声明与召唤条件，不处理编号效果内部文本。关键修正：(1) 移除对`1回合1次...发动`模式的剥离——此模式常出现在编号效果内部（如"②：1回合1次，自己主要阶段才能发动"），剥离会导致IGNITION触发词丢失，频率限制由`_frequency()`独立处理。影响~500+卡。(2) 新增融合素材行剥离正则——4种模式覆盖「指定卡名」＋怪兽×N、种族/属性怪兽×N、怪兽×N只等格式，剥离后素材行不参与效果段落解析。(3) 新增`●.{0,10}(?:再度召唤|二重召唤)`二重怪兽前导剥离。详见代码中`_strip_preamble`函数注释 |

将 effect_text 按以下规则拆分为多个 Effect：

1. **有编号的效果**：匹配 `①|②|③|④|⑤|⑥|⑦|⑧|⑨|⑩` 以及 `1.|2.|3.` 等编号。每个编号段 = 一个 Effect。
2. **无编号效果**：若无任何编号标记，整段文本为单个 Effect（id = -1）。
   **"不能通常召唤"前导声明的智能分段（P17修复）**：当无编号文本以"这张卡不能通常召唤。"开头时，此句是限制性声明（非效果），应剥离为独立的 SUMMON_RULE 或特殊标记。此句后的效果文本（如"自己对同调怪兽的同调召唤成功时..."）作为独立 Effect 解析。剥离正则：`^这张卡不能通常召唤。` → 提取为 cannot_normal_summon 标记，从 effect_text 中移除该前缀后再进行效果解析。此剥离防止限制性声明被误当作 cost_text / condition_text 的一部分。
   **"不能特殊召唤"前导声明的智能分段（P42新增·GAP-2）**：当无编号文本以"这张卡不能特殊召唤。"开头时（常见于Spirit怪兽、某些早期旧卡、特定系列下级怪兽），此句是特召限制声明（非效果），应剥离为独立的 SS_RESTRICTION 标记。剥离正则：`^这张卡不能特殊召唤。` → 提取为 `Card.cannot_be_special_summoned = True`，从 effect_text 中移除该前缀后再进行效果解析。此剥离与"不能通常召唤"剥离对等——两者都是对卡片出场方式的规则性限制，不属于任何编号效果。剥离后：(1) Card.cannot_be_special_summoned = True 标记在 ACC（§9.4）中影响特殊召唤路径 ISD=0；(2) 在 ISD 中该卡的特召路径全部关闭（仅保留通召路径）；(3) 在 DB 中此标记使对手无法从墓地/除外区特召此卡（免疫"死者苏生"类掠夺），产生微量被动保护加分（见 §9.4）。此剥离规则也适用于有编号效果文本中该句作为编号效果前的独立前导句（如灵魂鸟-巫鹤："这张卡不能特殊召唤。\r\n①：..."），前导句剥离后再按编号①/②进行标准分段
   **"此外"连接词语义分段（P29新增·缺口1修复）**：当无编号文本中含有"此外。"（简体中文）或"また、"（日文）或"Also，" / "also，"（英文）等语义并列连接词时，以该连接词为界将文本拆分为多个独立的 Effect（id 依次为 -1, -2, -3...）。每个拆分后的 Effect 段独立进行触发条件判定、原子效果提取和频率限制分配。"此外"在游戏王文本中的语义是**功能块并列**——前后文之间无时序依赖（非"那之后"或"再"）、无条件分支（非"的场合"），是多个独立功能的简单罗列。此拆分规则的应用条件：(1) 文本中无编号（①②③...），若有编号则以编号为准而非"此外"；(2) "此外"前后的段落都是完整的语义单元（含主语+谓语+宾语）；(3) 拆分后各 Effect 的频率限制从各段自身的文本中独立提取（段1含"这个效果1回合只能使用1次"仅约束段1，段2若无频率声明则按 NO_RESTRICTION 处理）。此修复解决了火石战机等"此外"连接的复合效果被错误合并为单个 Effect 导致频率限制错配、trigger_condition 错配的问题。
   **"通常怪兽风味文本跳过规则"（P37新增·通常怪兽覆盖修复）**：当 `monster_type == NORMAL` 时，`segment_card` 类型分派将主效果文本置空，风味文本不进分段管线，`atomize_effect` 直接跳过 Effect 对象的创建（`effects = []`，不生成 id=-1 的空 Effect）。此规则防止风味文本（如"用神圣之力守护弱者，给予逆转之力的女神。"）被当作"含有 0 个原子的合法 Effect"进入后续解析管线。判断逻辑：`segment_card` 对 TYPE_NORMAL 置空主文本（灵摆通常怪兽仅解析灵摆段），`atomize_effect` 不再含类型守卫（原 `source == MAIN_TEXT` 守卫已随 `src` 参数一并删除），不做任何关键词预扫描。游戏规则上类型 NORMAL 即无效果，风味文本不含任何机制信息，不应产生任何效果对象，也不应参与任何效果维度的计分（ICP/TI/TO 均为 0 或跳过）。**P37 原案（关键词预扫描 + 命中时强制 UNKNOWN 保留审查机会）已废弃**：预扫描命中的 UNKNOWN Effect 无任何消费端——ICP 对 NORMAL 直接跳过、审计脚本 `scan_anomalies.py` 对 NORMAL 卡 `continue`、其他打分维度一律将其排除（`!=`/`not in`），"审查机会"从未有机制接住；且风味文本被忽略在规则上本就正确，无需为"罕见命中"保留解析路径。灵摆通常怪兽的主效果侧同属 TYPE_NORMAL，被 return [] 覆盖；但**灵摆效果侧仍需识别【怪兽描述】分隔符以正确拆分 desc**（见下条"灵摆怪兽解析"）——P37 的 return [] 只拦截主效果文本，不拦截灵摆效果文本。
3. **灵摆怪兽**：灵摆效果文本独立解析，怪兽效果文本独立解析，两部分 Effect 列表合并但来源区域不同（PENDULUM_ZONE vs MONSTER_ZONE）。
   - **灵摆文本真源在 desc 内嵌段**（P?补设计·灵摆文本来源修复）：灵摆卡 `desc` 为合并格式 `←N 【灵摆】 N→\r?\n{灵摆效果}\r?\n{分隔符}\r?\n{怪兽侧}`，由 `_extract_pendulum_text` 一次拆分为 (主效果文本, 灵摆效果文本)。
   - **分隔符两种**：效果灵摆用 `【怪兽效果】`（其后为怪兽效果）；通常灵摆（TYPE_PENDULUM|TYPE_NORMAL）用 `【怪兽描述】`（其后为风味文本，非效果）。全库 370 张灵摆卡按此干净分界（333 效果灵摆 / 37 通常灵摆）。
   - **`texts.str1`（pendulum_effect 字段）不可信**：本项目 cards.cdb 的 str1 为效果标签列（"特殊召唤"/"发动"/"是否使用「XX」的效果？"等短词），370 张灵摆卡 0 张含 ①-⑳ 编号、6804 张非灵摆卡也非空；故 `Card.cpend` 恒空，灵摆文本一律从 desc 拆分，不再读 str1、不做"DB 值优先"裁决。
   - **灵摆/通常判定用类型位**：`card.ctype & TYPE_PENDULUM` / `card.ctype & TYPE_NORMAL`。不用 `cplevel is not None` 做布尔判定——cplevel 语义是刻度值（`_builders` 由 TYPE_PENDULUM 推导 `(level>>24)&0xFF`，level 高 24 位无刻度时 cplevel=0，`is not None` 仍为真，语义混用）。
   - **通常灵摆**：主效果侧无怪兽效果（P37），仅解析灵摆段；vanilla 灵摆（刻度头后直接跟 `【怪兽描述】`、无 ①-⑳ 段）灵摆效果文本为空。

4. **非效果性规则声明的预处理**：在效果分段之前，先剥离以下非效果性文本：
   - `NAME_TREATED_AS_ARCHETYPE`
   - `SUMMON_RULE`
   - `USE_RESTRICTION`
   - `USE_FACILITATION`（P24新增·G11："可以作为N只的数量解放"等被动增益声明，非主动效果，不生成 Effect）
   - **`出场限制前导声明`**（P17修复·P42扩展·GAP-2）：在效果文本开头剥离召唤限制声明——
     - `^这张卡不能通常召唤。` → 提取为 `Card.cannot_be_normal_summoned = True`，从 effect_text 中移除该前缀
     - `^这张卡不能特殊召唤。` → 提取为 `Card.cannot_be_special_summoned = True`，从 effect_text 中移除该前缀（P42新增·GAP-2）
     此剥离适用于所有含编号或无编号的效果文本——只要效果文本以此类限制声明开头，都应在分段前剥离。限制声明不属于任何编号效果。剥离后 effect_text 再参与后续的编号匹配和效果分段。
   - **`卡名级发动次数限制前导句`**（P19修复·P46扩展·GAP-1修复）：匹配以下两种格式的频率声明，应在效果分段前剥离：
     - **格式A（标牌格式）**：`「([^」]+)」在1回合只能发动1张`。提取卡名存入 `frequency_restriction_source` 字段。
     - **格式B（自指格式·P46新增）**：`这个卡名的卡在1回合只能发动1张` / `这张卡名的卡1回合只能发动1张`。无「」括号，使用"这个卡名的卡"自指。频率限制标记为 `HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF`（见 §2.5）。
     剥离后：
     - 频率限制标记为对应的 HARD_OPT 枚举值
     - 剥离后的 effect_text 不再包含频率声明句，参与后续效果分段
     - 剥离正则（P46统一合并）：`(?:这个卡名的卡|这张卡名的卡|「[^」]+」)在1回合只能发动1张`
     - 判定优先级：先尝试格式A（标牌），若匹配失败→尝试格式B（自指）。两种格式语义等价，均产生 frequency_multiplier=1.0
     - 此剥离不仅适用于通常魔法，也适用于此类声明可能出现的陷阱卡和灵摆卡（如有）
   - **`编号效果频率限制前导句`**（P23新增·G9修复·P27扩展·ISSUE-3修复）：匹配频率限制声明的前导句（非效果文本的一部分），应在效果分段前剥离。剥离正则扩展为：
     - `这个卡名的[①②③④⑤]([②③④⑤])*效果1回合各能使用1次`
     - `这个卡名的[①②③④⑤]([②③④⑤])*的效果1回合各能使用1次`（如"这个卡名的①②③的效果1回合各能使用1次"）
     - `这个卡名的[①②③④⑤]的效果1回合只能使用1次`（P27新增·ISSUE-3修复）：**特定编号单向频率限制**。此模式中频率声明仅限制某个特定编号效果（如"这个卡名的②的效果1回合只能使用1次"），而非全部编号效果。提取规则：从声明文本中提取受限制的效果编号（如"②"→ effect_id=2），频率限制标记为 HARD_OPT_PER_EFFECT_SELECTIVE（见 §2.5），仅对指定编号效果生效，其他未提及编号效果 → frequency_restriction = NO_RESTRICTION（无限制）。若声明提及多个编号（如"这个卡名的①②的效果1回合只能使用1次"→ 效果①和效果②均受HARD OPT限制），按相同规则处理
     - 剥离后的 effect_text 不再包含频率声明，仅剩"①：...②：...③：..."等编号效果
     - 频率限制标记为 HARD_OPT_PER_EFFECT（见 §2.5），若匹配到 P27 新增的特定编号模式 → 使用 HARD_OPT_PER_EFFECT_SELECTIVE
     - 此剥离防止频率声明被误当作无编号效果的一部分参与效果分段
   - **`超量素材行`**（P28扩展·GAP-1修复）：匹配 `([修饰语]N星怪兽×M)` 格式，**跳过可选前缀（属性/种族/字段/通常）定位到核心关键词**。提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2），**不在 ICP 中生成 Effect**。剥离逻辑：
     - 正则匹配：`^(?:[\u4e00-\u9fff]+属性)?(?:[\u4e00-\u9fff]+族)?(\d+)星(?:「[^」]+」)?(?:通常)?怪兽×?(\d+)(以上)?\r?\n`
     - rank=第1捕获组（等级），min_monsters=第2捕获组，requires_same_level=True
     - 前缀提取（P28新增）：若含 `[\u4e00-\u9fff]+属性` → attribute_restriction；`[\u4e00-\u9fff]+族` → race_restriction
     - 中缀提取（P28新增·修正）：`「[^」]+」`（位于等级数字后、怪兽前）→ archetype_restriction；`通常`（位于等级数字后、怪兽前）→ extra_constraints:["必须是通常怪兽"]；注意字段和通常位于等级后而非开头前缀
     - 支持的格式变体（P28扩展）：
       - `4星怪兽×2`（无修饰）→ rank=4, min=2（原有格式）
       - `暗属性4星怪兽×2` → rank=4, min=2, attribute=暗
       - `魔法师族5星怪兽×2` → rank=5, min=2, race=魔法师族
       - `4星「六武众」怪兽×2` → rank=4, min=2, archetype=六武众
       - `8星通常怪兽×2` → rank=8, min=2, extra:["通常怪兽"]
     - specificity 计算（复合时）：若同时有属性+等级 → specificity = min(属性约束(0.80), 等级范围约束(0.75)) × 0.85¹；若同时有种族+等级 → specificity = min(种族约束(0.80), 等级范围约束(0.75)) × 0.85¹
     - 此剥离优先于效果编号匹配
   - **`融合素材行`**（GAP-1修复·P28扩展）：匹配融合怪兽的素材行格式。支持「XX」怪兽格式、无括号种族/属性格式、通常怪兽格式、`×N` 无加号格式。提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2），**不在 ICP 中生成 Effect**。剥离逻辑：
     - **正则匹配（双模式）**：
       - 模式A（「XX」怪兽开头）：`^「([^」]+)」怪兽[＋+×](.+)\r?\n` → 素材1=字段约束，素材2=复合约束
       - 模式B（种族/属性/通常怪兽开头·P28新增）：`^(?:[\u4e00-\u9fff]+族(?:·[\u4e00-\u9fff]+属性)?(?:怪兽)?|通常怪兽|效果怪兽)[＋+×](.+)\r?\n` → 素材1从前缀提取，素材2=剩余文本
     - 素材1约束提取：
       - 模式A：`「` 包围的字段名 → archetype_restriction
       - 模式B：`[\u4e00-\u9fff]+族` → race_restriction；`[\u4e00-\u9fff]+属性`（中点后）→ attribute_restriction；`通常怪兽` → extra_constraints:["必须是通常怪兽"]
     - 素材2（复合约束）：从"＋"或"×"后的文本中提取等级/属性/种族等约束
       - 等级约束提取：`(\d+)星(以上|以下)?(的)?` → level_min / level_max
       - 属性约束提取：`(暗|光|地|水|炎|风|神)属性` → attribute_restriction
       - 种族约束提取：`([\u4e00-\u9fff]+)族` → race_restriction
     - 支持的格式变体（P28扩展）：
       - `A＋B`（两素材融合）
       - `A＋B＋C`（三素材融合，如"「ABC」怪兽＋「XYZ」怪兽＋龙族怪兽"）→ 递归分割"＋"，每段独立提取约束
       - `「A」怪兽＋「B」怪兽`（双字段素材）→ 两段均为 archetype_restriction
       - `兽族怪兽＋恶魔族怪兽`（无括号种族·P28新增）→ race1=兽族, race2=恶魔族
       - `天使族·暗属性怪兽×3`（种族·属性无加号·P28新增）→ race=天使族, attribute=暗, min=3
       - `通常怪兽×2`（无括号通常·P28新增）→ extra:["通常怪兽"], min=2
     - material_specificities 数组：每段素材独立计算 specificity（字段约束=0.30，等级范围约束=0.85，属性约束=0.80，种族约束=0.80，AND复合取瓶颈×compact_penalty）
     - 复合 specificity = min(各素材specificity) × 0.95^(n-1)（n=素材数）
   - **`链接怪兽素材行`**（GAP-1扩展·P28修复）：匹配链接怪兽的素材行格式，**跳过可选前缀（种族/属性/字段/排除词/召唤方式/怪兽卡类型）定位到核心关键词「怪兽N只」**。提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2），**不在 ICP 中生成 Effect**。剥离逻辑：
     - 正则匹配：`^(?:[\u4e00-\u9fff]+族)?(?:[\u4e00-\u9fff]+属性)?(?:「[^」]+」)?(?:.{0,10}以外的)?(?:.{0,10}召唤的)?(?:卡名不同的)?(?:效果)?怪兽(\d+)只(以上)?\r?\n`
     - 前缀提取（P28新增·核心修复）：
       - 种族前缀：`[\u4e00-\u9fff]+族` → race_restriction
       - 属性前缀：`[\u4e00-\u9fff]+属性` → attribute_restriction
       - 字段前缀：`「[^」]+」` → archetype_restriction
       - 排除前缀：`.{0,10}以外的`（如"衍生物以外的"）→ extra_constraints追加排除条件
       - 召唤方式前缀：`.{0,10}召唤的`（如"链接召唤的"、"通常召唤的"）→ extra_constraints追加召唤方式限定
       - 怪兽卡类型前缀：若文本含"连接怪兽"、"灵摆怪兽"等怪兽卡类型关键词 → required_monster_card_type=对应枚举
     - 含"卡名不同" → relational_constraints=[RELATION_DIFFERENT_NAME]
     - 含"效果怪兽" → extra_constraints追加"必须是效果怪兽（不能是通常怪兽/TOKEN）"
     - 含"怪兽"且无修饰 → 仅 min_monsters=数字
     - "以上"修饰 → max_monsters=None（无上限）
     - 支持的格式变体（P28大幅扩展）：
       - `卡名不同的怪兽2只` → min=2, max=None, relational:[DIFFERENT_NAME]
       - `效果怪兽2只` → min=2, extra:["EFFECT_MONSTER_ONLY"]
       - `怪兽2只以上` → min=2, max=None
       - `机械族怪兽2只`（P28新增·种族前缀）→ min=2, race=机械族
       - `「秘旋谍」怪兽2只`（P28新增·字段前缀）→ min=2, archetype=秘旋谍
       - `炎属性怪兽2只以上`（P28新增·属性前缀）→ min=2, max=None, attribute=炎
       - `龙族·暗属性怪兽3只`（P28新增·种族+属性复合）→ min=3, race=龙族, attribute=暗
       - `昆虫族·植物族怪兽2只`（P28新增·种族OR种族）→ min=2, race_alternatives=[昆虫族, 植物族]
       - `衍生物以外的怪兽2只以上`（P28新增·排除前缀）→ min=2, max=None, extra:["不能使用衍生物"]
       - `连接怪兽以外的「英雄」怪兽1只`（P28新增·排除+字段复合）→ min=1, archetype=英雄, extra:["不能使用连接怪兽"]
       - `通常召唤的怪兽1只`（P28新增·召唤方式前缀）→ min=1, extra:["必须是通常召唤的怪兽"]
       - `电子界族连接怪兽1只`（P28新增·种族+怪兽卡类型复合）→ min=1, race=电子界族, required_monster_card_type=LINK
       - `包含「字段」怪兽的怪兽2只` → min=2, at_least_one_must_match=ARCHETYPE("字段")
       - `包含调整的效果怪兽2只以上` → min=2, max=None, at_least_one_must_match=ABILITY("TUNER") AND 效果怪兽
     - 对"包含...的怪兽"格式，at_least_one_must_match 独立提取（见 §4.1.2 at_least_one_must_match 的复合 specificity 计算规则）
     - 此剥离优先于效果编号匹配（与超量素材行、融合素材行同级）
     - **对 ISD specificity 的影响**：剥离后素材约束被正确建模到 MaterialRequirement 中，防止被误当作无编号效果或 PASSIVE 条件。P28修复后覆盖率从 40~50% 提升至 95%+
   - **`同调素材行`**（P27新增·P28扩展·GAP-1修复）：匹配同调怪兽的素材行格式，**跳过可选前缀（种族/属性/字段/怪兽类型）定位到核心关键词「调整」**。提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2），**不在 ICP 中生成 Effect**。剥离逻辑：
     - 正则匹配：`^(?:[\u4e00-\u9fff]+族)?(?:[\u4e00-\u9fff]+属性)?(?:「[^」]+」)?(?:[\u4e00-\u9fff]+怪兽)?调整[＋+](.+)\r?\n`
     - 前缀提取（P28新增）：
       - 种族前缀：`[\u4e00-\u9fff]+族` → race_restriction（如"龙族调整"→ tune 必须是龙族；"机械族调整"→ tune 必须是机械族）
       - 属性前缀：`[\u4e00-\u9fff]+属性` → attribute_restriction
       - 字段前缀：`「[^」]+」` → archetype_restriction（如"「DD」调整"→ tune 必须是 DD 字段）
       - 怪兽类型前缀（P28新增）：`[\u4e00-\u9fff]+怪兽` 且 该词为怪兽卡类型（同调怪兽/融合怪兽/超量怪兽/链接怪兽）→ requires_extra_deck_monster = True, required_monster_card_type = 对应枚举
     - 以 `＋` 或 `+` 分割素材段，逐段提取约束
     - 第1段含"调整" → requires_tuner = True
     - 后续各段提取约束：
       - 数值约束：`(\d+)只(以上)?` → min_monsters 从"调整以外"段提取（第1段"调整"默认=1只）。若第2段含"1只以上"→min=1,max=None；"2只以上"→min=2,max=None；"1只"（无"以上"）→min=1,max=1
       - 字段约束：`「([^」]+)」` → archetype_restriction
       - 类型约束：`同调怪兽` → requires_extra_deck_monster = True, required_monster_card_type = SYNCHRO；`融合怪兽`→FUSION；`超量怪兽`→XYZ；`链接怪兽`→LINK；`灵摆怪兽`→PENDULUM；`仪式怪兽`→RITUAL
       - 调整约束：`调整以外的怪兽` → requires_non_tuner = True；`调整怪兽`在第2段 → 需要2只都是调整（罕见，如某些双调整同调）
       - `包含调整的怪兽` → at_least_one_must_match = ABILITY("TUNER")
     - 支持的格式变体（P28扩展）：
       - `调整＋调整以外的怪兽1只以上` → tuner=1, non_tuner≥1, requires_non_tuner=True
       - `调整＋调整以外的怪兽2只以上` → tuner=1, non_tuner≥2, requires_non_tuner=True
       - `调整＋怪兽1只以上` → tuner=1, non_tuner≥1（任意怪兽，无额外约束）
       - `调整＋同调怪兽1只以上` → tuner=1, non_tuner≥1, requires_extra_deck_monster=True, required_monster_card_type=SYNCHRO
       - `「字段」调整＋调整以外的怪兽1只以上` → tuner=1（需字段内调整）, non_tuner≥1, archetype_restriction="字段"
       - `调整＋「字段」怪兽1只以上` → tuner=1, non_tuner≥1, archetype_restriction="字段"
       - `机械族调整＋调整以外的「超重武者」怪兽1只以上`（P28新增·种族前缀）→ tuner=1（需机械族调整）, non_tuner≥1, archetype=超重武者
       - `「DD」调整＋调整以外的怪兽1只以上`（P28新增·字段前缀）→ tuner=1（需DD调整）, non_tuner≥1
       - `地属性调整＋调整以外的地属性怪兽1只以上`（P28新增·属性前缀）→ tuner=1（需地属性调整）, non_tuner≥1, attribute=地
       - `同调怪兽调整＋调整以外的同调怪兽1只以上`（P28新增·怪兽类型前缀）→ tuner=1（需同调怪兽调整）, non_tuner≥1, 两段均为同调怪兽(阶跃要求)
       - `龙族调整＋调整以外的鸟兽族怪兽1只以上`（P28新增·种族+种族）→ tuner=1（龙族）, non_tuner≥1（鸟兽族）
       - `「共鸣者」调整＋调整以外的怪兽1只以上`（P28新增·字段卡名指定）→ tuner=1（需共鸣者字段调整）, non_tuner≥1
       - `鱼族调整＋调整以外的怪兽1只以上`（P28新增·种族前缀简短）→ tuner=1（鱼族）, non_tuner≥1
       - `包含调整的怪兽2只以上` → min=2, at_least_one_must_match=ABILITY("TUNER")
       - `调整＋调整以外的怪兽1只`（无"以上"）→ tuner=1, non_tuner=1（精确1只，无弹性）
     - **requires_extra_deck_monster 对 specificity 的影响**：当素材要求"同调怪兽"等额外卡组怪兽时，形成**阶跃式**素材要求——玩家必须先做一次额外卡组召唤才能凑齐素材。specificity 额外 ×0.50（阶跃惩罚），即从常规约束 specificity 砍半
     - **MaterialRequirement 新增字段**：`requires_extra_deck_monster: bool`（默认 False），`required_monster_card_type: Enum | None`（取值 SYNCHRO/FUSION/XYZ/LINK/PENDULUM/RITUAL），`requires_non_tuner: bool`（默认 False）。详见 §4.1.2
     - 此剥离优先于效果编号匹配（与超量素材行、融合素材行、链接怪兽素材行同级）
     - 剥离后将同调素材约束正确填充到 MaterialRequirement，防止素材行被误当作无编号效果的 condition/cost/effect 进行原子提取。P28扩展后覆盖率从 55~65% 提升至 95%+

5. **效果内部分段（"那之后"系列语义提取）**：
   **5a. "那之后，可以"——混合必发/选发语义**：
   - 若效果文本包含"那之后，可以" → 该 Effect 被拆分为两个逻辑段
   - 前段（"那之后"之前）：若不含"可以" → is_mandatory = True（必发）
   - 后段（"那之后，可以"之后）：is_mandatory = False（选发）
   - 两段各自的 atom 生成时，分别赋予对应的 is_mandatory 值
   - 此规则也适用于"那之后，...可以..."等变体（"可以"在后半段的任意位置）
   - 示例："那次战斗发生的对自己的战斗伤害变成0。那之后，可以把自己墓地存在的1只守备力1500以下的战士族调整加入手卡。"
     → 前段 atoms（LP_DAMAGE_NEGATE）→ is_mandatory = True
     → 后段 atoms（RECOVER）→ is_mandatory = False
   **5b. "那之后，"（无"可以"）——全必发语义（新增·P19修复）**：
   - 若效果文本包含"那之后，"但其后**不包含**"可以"关键词 → 前后两段均为必发（is_mandatory = True）
   - 正则判定：先检查是否存在"那之后，"，然后检查其后（直到下一个"。"或文本末尾）是否含"可以"
   - 若不含"可以" → 整个 Effect 保持 is_mandatory = True，但 atomic-level 的两段分别标记 is_mandatory = True
   - 若含"可以" → 回退到 5a 的混合语义处理
   - 示例："那5张卡加入卡组洗切。那之后，自己从卡组抽1张。"（无"可以"）
     → 前段 atoms（RECOVER_TO_DECK）→ is_mandatory = True
     → 后段 atoms（DRAW_PURE）→ is_mandatory = True
   **5c. 时序依赖（"那之后"的 AND 约束）**：
   - "那之后"表达的是**时序先后关系**：前段必须先成功结算，后段才能执行
   - 在 ICP 计分中，后段原子的价值 ×0.85（时序依赖折扣，反映"前段被无效则后段完全不发"的风险）
   - 前段原子的价值不受影响（前段是独立的，不依赖后段）
   - 此折扣仅适用于通过"那之后"连接的前后段效果，不适用于独立编号效果（如"①...②..."之间的独立触发）

   **5c-2. 隐式时序依赖检测（新增·P21修复）**：
   - 部分效果没有显式"那之后"标记，但后段原子**隐式依赖前段原子成功结算**。典型模式：
     - `REMOVAL(DESTROY/BANISH/BOUNCE/SEND_TO_GY) → LP_DAMAGE_EQUAL_TO_ATK`：伤害=被去除怪兽的ATK，若去除被无效则无"那只怪兽"可参照 → 后段 ×0.85
     - `DESTROY → LP_DAMAGE（固定值，但文本写"给与对方...伤害"紧接破坏之后）`：若破坏被无效，后续伤害可能不适用（取决于OCG裁定，保守处理 ×0.85）
     - `BOUNCE → LP_DAMAGE_EQUAL_TO_ATK`：弹回手卡后参照ATK→被弹回的怪兽已不在场上，伤害必然以弹回前状态结算，但弹回本身被无效则无对象
   - **检测规则**：在同一 Effect 的 atoms 列表中，若 atom[i].type ∈ REMOVAL 且 atom[i+1].type ∈ {LP_DAMAGE, LP_DAMAGE_EQUAL_TO_ATK} 且原子来自同一句子（以"。"或"再"分割），且后段文本含对前段目标的指代（"那只怪兽"/"那些卡"/"那张卡"）→ 后段 atom.sequential_dependency_discount = 0.85
   - **与显式"那之后"的关系**："那之后"检测优先。若已通过"那之后"匹配，则不再重复应用隐式检测（避免双重折扣）
   - **示例**："选对方场上1只怪兽破坏，给与对方那只怪兽的原本攻击力数值的伤害"
     - atom[0]: DESTROY → sequential_dependency_discount = 1.0
     - atom[1]: LP_DAMAGE_EQUAL_TO_ATK → 文本含"那只怪兽"指代前段目标 → sequential_dependency_discount = 0.85
   - 此折扣与 conditional_enhancement 的 P(素材条件满足) 是**乘数叠加关系**：
     - enhanced_atom 最终价值 = base_value × P(素材条件满足) × 0.85（若适用隐式依赖）

   **5d. "再"的语义消歧（ISSUE-1修复·P22扩展）**：
   - 游戏王文本中"再"有三种截然不同的语义，必须区分：
     - **时序依赖（"那之后，再"）**：前段必须成功→后段才能执行。等同 §2.6 5c 的"那之后"处理，后段 atoms ×0.85。
       - 中文模式：`那之后，再` / `那之后，可以再`
     - **素材条件附加（"用X为素材的场合，再"）**："再"引导的后段是前段满足某一素材条件时的**额外并行效果**，与前段无时序依赖。后段 atoms 不应受 ×0.85 折扣。
       - 中文模式：`用(.*?)为素材(作融合召唤)?的场合，再(.*?)`
     - **发动时状态条件附加（"[状态条件]的场合，再"，P22新增）**："再"引导的后段是效果发动时满足某一**场上状态条件**（如"互相连接状态"、"场上有X属性怪兽"等）时的追加效果。与前段无时序依赖——条件判断在发动时刻（而非结算后），与"素材条件"属于不同的条件维度。后段 atoms 不应受 ×0.85 折扣。
       - 中文模式：`这个效果的发动时(.*?)的场合，再(.*?)` / `(这张卡|自己).*?(场合|存在的场合)，再(.*?)`
   - **消歧检测规则**：
     1. 先检查"再"之前的文本是否含"用...为素材" / "用...作"等素材条件模式
     2. 若含素材条件 → "再" = 素材条件附加（GAP-2建模），不适用 ×0.85 时序折扣
     3. 若不含素材条件，但含"这个效果的发动时"+"场合"等发动时状态条件模式 → "再" = 发动时状态条件附加（P22新增），不适用 ×0.85 时序折扣
     4. 若不含素材条件，但前文含"那之后" → "再" = 时序依赖加强，后段 atoms ×0.85
     5. 若都不含 → 默认"再" = 追加效果（类似独立的"此外"语义），不适用折扣
   - **"再"后接"可以"的 is_mandatory 处理（P22新增）**：
     - "再"后面的文本若含"可以"（如"再让自己可以抽1张"）→ 后段原子 is_mandatory = False（选发）
     - 若"再"后面不含"可以" → 后段原子 is_mandatory 继承父 Effect 的 is_mandatory
   - **示例1**："给与对方为场上的卡数量×200伤害。这张卡用灵摆怪兽为素材作融合召唤的场合，再选对方场上1只怪兽破坏..."
     - "再"前文含"用灵摆怪兽为素材" → 素材条件附加语义
     - 前段 LP_DAMAGE 与后段 DESTROY 是并行独立效果
   - **示例2（Knightmare Phoenix）**："这张卡连接召唤的场合，...那张卡破坏。这个效果的发动时这张卡是互相连接状态的场合，再让自己可以抽1张。"
     - "再"前文含"这个效果的发动时"+"互相连接状态的场合" → 发动时状态条件附加（规则3）
     - 后段 DRAW 不依赖前段 DESTROY 是否成功——只要发动时判定"互相连接状态"满足即可
     - 后段"再"+"可以" → is_mandatory = False（选发）

6. **素材条件增强（ConditionalEnhancement）解析（GAP-2修复·新增）**：
   当 Effect 的 effect_text 包含"用X为素材作融合召唤的场合，再Y"或"用X为素材（作XX召唤）的场合，Y"的素材条件附加模式时，解析为 ConditionalEnhancement 结构：

   ```
   ConditionalEnhancement {
       material_condition: ScopeCondition  # 触发增强效果的素材条件（如含"灵摆怪兽"）
       enhanced_atoms: List[AtomEffect]     # 满足素材条件时才生效的额外原子效果列表
       base_atoms: List[AtomEffect]         # 总是生效的基础原子效果列表（无条件）
   }
   ```

   **解析步骤**：
   a. 检测 effect_text 是否匹配素材条件增强模式：`用(.*?)为素材(作(融合|同调|链接|超量|仪式)召唤)?的场合，再?(.*)`
   b. 提取 material_condition：从"用...为素材"中提取素材的约束条件
      - 含"灵摆怪兽" → ScopeCondition(MONSTER_CARD_TYPE, "PENDULUM")
      - 含字段名「XX」→ ScopeCondition(ARCHETYPE, "XX")
      - 含属性名 → ScopeCondition(ATTRIBUTE, "XX")
      - 含种族名 → ScopeCondition(RACE, "XX")
      - 含等级/ATK范围 → 对应 ScopeCondition
   c. 分割效果文本："再"之前的主体效果 → base_atoms，"再"之后的增强效果 → enhanced_atoms
   d. base_atoms 的 atoms 总是生效，不受条件约束
   e. enhanced_atoms 的 atoms 仅在素材条件满足时生效

   **ICP 聚合时的处理**：
   ```
   if effect.conditional_enhancement is not None:
       base_icp = Σ(base_atoms 的标准 ICP)
       enhanced_icp = Σ(enhanced_atoms 的标准 ICP)
       # P(素材条件满足) 的默认估计值
       if D 可用:
           P_material = D 中满足 material_condition 的怪兽密度
       else:
           P_material = 0.30  # 默认保守估计
   ```

   **发动时状态条件概率 P(state) 的默认估算模型（P22新增）**：
   当效果包含发动时状态条件附加（如"互相连接状态"），需估算该状态在发动时刻成立的概率。
   发动状态条件已由 parser 分类为 `ACTIVATION_STATE_CONDITION` 原子（类别 payload：
   `MUTUAL_LINKED`/`EXTRA_LINKED`/`ATTRIBUTE_ON_FIELD[:属性]`/`UNCLASSIFIED`），打分端按类别查表：
   
   ```
   # estimate_P_state(类别, deck) 按类别查表（probability_tables/state_material_estimates）
   st_cls = 组内 ACTIVATION_STATE_CONDITION 原子的 payload  # None 表示无条件
   if st_cls is not None:
       P_state = estimate_P_state(st_cls)   # MUTUAL_LINKED 按 D 中链接密度、EXTRA_LINKED=0.10、
                                            # ATTRIBUTE_ON_FIELD 按该属性密度、UNCLASSIFIED=0.35
   else:
       P_state = 1.0  # 无条件时不折扣
   
   if 组内含 CONDITIONAL_ENHANCEMENT 原子 and 组内含 ACTIVATION_STATE_CONDITION 原子:
       enhanced_icp = Σ(enhanced_atoms 的标准 ICP)
       effect_icp = base_icp + enhanced_icp × P_state
   ```
   
   此模型与素材条件的 P(素材条件满足) 是独立的：若一个效果同时有素材条件和发动时状态条件，两者概率相乘。
   ```
       effect_icp = base_icp + enhanced_icp × P_material
   else:
       effect_icp = standard ICP for effect.atoms
   ```

   **与 ConditionalAtomGroup（●分支）的区别**：
   - ConditionalAtomGroup：运行时变量（如破坏数量）决定触发哪个分支
   - ConditionalEnhancement：素材条件决定是否启用增强效果，增强效果与基础效果是累加关系（非互斥）

7. **● 子项目条件分支解析（P20修复·新增）**：
   当 Effect 的 effect_text 包含 ● 子弹符号（如"●1张以上：给与对方500伤害。●2张以上：可以从卡组把1只灵摆怪兽加入手卡。●3张以上：可以选场上1张卡除外。●4张：可以从卡组把1张「摇晃的目光」加入手卡。"），解析为 ConditionalAtomGroup 列表：

   **解析步骤**：
   a. 检测 effect_text 是否包含 ● 符号（U+25CF）或等效的 ASCII '*'/'·' 替代
   b. 正则分割：`●(\d+)张以上[：:](.+?)(?=●|$)` 或 `●(\d+)张[：:](.+?)(?=●|$)`
   c. 每个 ● 子项的阈值数字提取：
      - "●1张以上" → threshold=1
      - "●2张以上" → threshold=2
      - "●3张以上" → threshold=3
      - "●4张" → threshold=4（当省略"以上"时，等同"●4张以上"，因为该条件仅在≥4时可达）
   d. 每个 ● 子项的效果描述独立进行原子效果提取（同完整 Effect 的提取规则）
   e. 可选性标记：若描述含"可以"→ has_optional=True，否则 False
   f. 阈值来源推断：
      - 检查前段文本（"那之后"之前）是否含"破坏"→ threshold_source=PRECEDING_DESTROY_COUNT
      - 含"特殊召唤"→ threshold_source=PRECEDING_SPECIAL_SUMMON_COUNT
      - 含"送去墓地"→ threshold_source=PRECEDING_SENT_TO_GY_COUNT
      - 默认 → PRECEDING_COUNT
   g. 将解析结果存入 Effect.conditional_groups
   h. Effect.atoms 此时为空（所有原子效果移至 conditional_groups 中）

   **ICP 聚合时的处理**：
   ```
   if effect.conditional_groups is not None:
       # 多阈值条件分支模式
       for each group in effect.conditional_groups:
           group_icp = calculate standard ICP for group.atoms
           prob = P(threshold >= group.threshold)  # 基于前段期望产出量
           conditional_icp += group_icp × prob
       effect_icp = conditional_icp
   else:
       effect_icp = standard ICP for effect.atoms  # 传统全加模式
   ```

   **前段期望产出量估算**：
   - 当 threshold_source=PRECEDING_DESTROY_COUNT 时，期望破坏数量 = 估算的目标区域卡数中位数
     - 目标区域为"双方灵摆区域"→ 期望 2 张（双方各1张）
     - 目标区域为"对方场上全部怪兽"→ 期望 2~3 只
     - 目标区域含"自己场上"额外 + 己方期望数量
   - P(≥k) = max(0, min(1, (期望数量 - k + 1) / 期望数量))
   - 若期望=2: P(≥1)=1.0, P(≥2)=1.0, P(≥3)=0.5, P(≥4)=0.25
   - 若期望=3: P(≥1)=1.0, P(≥2)=1.0, P(≥3)=1.0, P(≥4)=0.667

   **示例（摇晃的目光）**：
   - 前段：破坏双方灵摆区域的卡全部 → 期望破坏数量=2
   - ●1张以上(LP_DAMAGE)：P(≥1)=1.0 → 0.15 × 1.0 = 0.15
   - ●2张以上(SEARCH_PENDULUM)：P(≥2)=1.0 → 1.55 × 1.0 = 1.55
   - ●3张以上(BANISH)：P(≥3)=0.5 → 2.5 × 0.5 = 1.25
   - ●4张(SEARCH_EXACT_NAME·自指)：P(≥4)=0.25 → 1.5 × 1.3(自指溢价) × 0.25 = 0.488
   - 条件分支ICP = 0.15 + 1.55 + 1.25 + 0.488 = 3.438
   - 对比旧版全加(6.65) → 修复后降低 48%，符合实际对局中不总达到4张的现实

9. **●bullet 子项 CHOOSE_ONE 解析（P45新增·GAP-1修复）**：
   当效果文本包含 ● 子项符号且 Effect 的 frequency_restriction 为 CHOOSE_ONE_PER_TURN 时（非条件分支模式，即●前无"的场合"等条件词），每个 ● 子项被视为一个独立的**子Effect**，标记为互斥组关系（多选一）。**2026-08-12 统一互斥组**：与 SHARED_OPT（"①②效果1回合只能1次使用任意1个"）合并为同一原子的两种检测模式——两者都通过 `FREQUENCY_RESTRICTION` 原子的 `shared_effect_ids` 标记组身份，打分端按此统一分组聚合（`sum×1/√n`，见 icp.md §3.3）。

   **解析步骤**：
   a. 检测 Effect 的 frequency_restriction 是否为 CHOOSE_ONE_PER_TURN 或文本含CHOOSE_ONE声明关键词。关键词检测正则（P46扩展·GAP-2修复）：`从以下效果(?:选择|选)(\d+)个(?:发动|适用)`——覆盖以下文本变体：
      - `从以下效果选择1个发动`（标准格式）
      - `从以下效果选1个适用`（P46新增·如巳剑劝请"选1个适用"）
      - `从以下效果选择1个适用`（第12期文本风格）
      - `从以下效果中选1个适用`（含"中"插入语）
      > 此前仅匹配"选择...发动"导致"选...适用"变体被完全漏判。若CHOOSE_ONE_PER_TURN频率限制未被匹配（如卡无"1回合1次"前缀），通过此文本关键词检测兜底
   b. 按 ● 符号分割为子段（兼容 `●` 和 `*` 等表示形式）
   c. 每段独立提取 cost_text（"才能发动"前的部分）和 effect_text
   d. 每段独立进行原子效果提取（§3.1）和费用原子提取（§3.2.2）
   e. 各子项的 is_targeting / is_mandatory / scope 等标志位**独立**附着（§3.3 DIV-3修复）
   f. 标记子项关系为 CHOOSE_ONE 互斥组，在 ICP 聚合中按统一互斥组公式 `sum×1/√n` 聚合（防止double-counting）

   **与条件分支●子项（规则7）的关键区别**：
   | 维度 | 条件分支●（规则7） | CHOOSE_ONE●（P45新增·规则9） |
   |------|-------------------|---------------------------|
   | 关系 | 累加（各阈值均可能触发） | 多选一（每次发动选1个执行） |
   | ICP聚合 | Σ(group_icp × P(threshold_met)) | sum(各子项ICP)×1/√n（2026-08-12 统一互斥组公式） |
   | 判定关键词 | "●N张以上：" | "从以下效果(选择|选)N个(发动|适用)"（P46扩展） |
   | 示例 | 摇晃的目光 | 巳剑之勾玉、三战之才 |

   **CHOOSE_ONE子项的ICP聚合**（2026-08-12 起）：
   ```
   # 对巳剑之勾玉（2选项）：
   # bullet1 ICP = DESTROY(2.0) × quality × timing × freq - COST_TRIBUTE(-2.0→软费用修正后-1.0)
   # bullet2 ICP = RITUAL_SUMMON(1.8) × quality × timing × freq - COST_TRIBUTE_VARIABLE(-4.0)
   # 最终Effect ICP = (bullet1_ICP + bullet2_ICP) × 1/√2
   # （历史：P45用 max+flexibility_bonus=0.3×(n-1)；2026-08-12 改为 sum×1/√n，n=1 不打折）
   ```

   **各能选择1次变体（2026-08-12 新增）**：当 choose-one 段含"…的以下效果1回合各能选择1次"（如圣魔裁决之雷"（这个卡名的以下效果1回合各能选择1次）"、电子暗黑侵略"「电子暗黑侵略」的以下效果1回合各能选择1次"）时，选项**不互斥**——每个选项1回合各能使用1次。处理：bullet **不进互斥组**（无 `shared_effect_ids`），拆为**条件相同（共享前导触发条件）、动作不同的独立效果**，各自频率=HARD_OPT_PER_EFFECT(×1.0)，ICP 正常求和。
   - 检测正则：`的?以下效果1回合各能(?:选择|适用|发动|使用)1次`——只匹配"以下效果"（bullet 语境），不匹配"这个卡名的①②的效果1回合各能使用1次"（编号声明语境，走 §2.5 HARD_OPT_PER_EFFECT）。
   - 例：圣魔裁决之雷 ①（特召/除外两个bullet）→ 拆为2独立效果（均 IGNITION×1.0），ICP = bullet1 + bullet2（而非 sum×1/√2）。
   - 区别对比：巳剑之勾玉"从以下效果选择1个发动"（无"各能选择1次"）→ 互斥组 sum×1/√2；圣魔裁决之雷"…各能选择1次" → 独立求和。

10. **"那之后，可以"可选后续拆分（P45扩展·GAP-11修复）**：
   当效果文本含"那之后，可以"时，后段是**可选后续**（非必发）。ICP计分时后段原子的价值 ×0.5（可选性折扣——玩家在50%场景中会选择执行此后续）。同时，若后段文本含"可以" → is_mandatory=False（选发）。
    正则：`那之后，可以(.+?)(?:。|$)` → 拆分前段（is_mandatory=继承原值）和后段（is_mandatory=False, value×0.5）。

11. **cost/effect 边界无"才能发动"歧义处理（P45新增·GAP-18修复）**：
   当效果文本省略"才能发动"时（如某些必发效果或不标准格式），cost/effect 边界模糊。处理规则：
   - 若文本含"丢弃N张手卡，那之后..."且无"才能发动" → "丢弃"是effect的一部分，不计为cost
   - 若文本含"丢弃N张手卡才能发动" → "丢弃"是cost，计入COST_DISCARD
   - 判定流程：先检测"才能发动"定位cost/effect边界 → 若无"才能发动" → 整段视为effect；若有"丢弃"+"那之后/再"+"可以"→检测"可以"前的"才能发动"→若无→整段effect

12. **可选替代激活费用（OptionalAlternativeActivationCost）解析（P46新增·GAP-6修复）**：
   当效果文本含"这张卡也能{把自己的...}{解放|送去墓地|除外}来发动"时，该卡存在**两种发动模式**：(A) 免费发动（baseline效果）；(B) 支付追加cost发动（enhanced效果）。框架需分别计算两条路径的ICP，最终取max。

   **解析步骤**：
   a. 预处理阶段：在效果分段前检测文本是否含 `这张卡也能.{0,30}(?:解放|送去墓地|除外)来发动` 或 `也能通过.{0,20}来发动`
   b. 若匹配 → 提取为 `OptionalAlternativeActivationCost` 结构体：
      - cost_text: 追加cost的文本（如"把自己的手卡·场上1只爬虫类族怪兽解放"）
      - cost_atoms: 解析后的费用原子（如COST_TRIBUTE）
      - enhancement_effect_id: 解锁的增强效果编号（如①）
      - enhancement_type: CHOOSE_ONE_UPGRADE / EFFECT_BOOST / UNLOCK_ADDITIONAL_EFFECT
   c. baseline路径：按不支付追加cost的情况计算ICP（如①效果仅选1个bullet适用）
   d. enhanced路径：按支付cost后的增强效果计算ICP（如①效果选两方都适用）
   e. 最终ICP = max(baseline_icp, enhanced_icp - cost_penalty)（玩家会选择净收益更高的路径）
   f. 若enhanced路径净收益 > baseline → 增强路径为默认策略
   g. 在ISD中：此卡仍保持原有的ISD值（免费路径），增强路径需额外满足cost条件→cost_ease额外计分

   **示例（巳剑劝请）**：
   - 免费路径：①效果选1个bullet → ICP ≈ max(SEARCH=2.16, SS=0.44) + flex(0.4) = 2.56
   - 增强路径：支付COST_TRIBUTE(-2.0)，①效果选两方都适用 → ICP ≈ SEARCH(2.16) + SS(0.44) - 2.0 + flex(0.5) = 1.10
   - 最终 = max(2.56, 1.10) = 2.56（免费路径更优——正常发动已够用，增强路径是额外灵活性选项）

12b. **素材消耗 cost 仅在 cost 语境提取（P63-FIX 回填）**：
   当文本含召唤关键词（融合召唤/同调召唤/超量召唤/链接召唤）时，素材消耗**仅当召唤关键词出现在 cost 语境**（"才能发动"之前）才提取为素材消耗 cost（COST_*_MATERIAL_*）。若召唤关键词出现在"才能发动"之后（效果描述部分），素材消耗是**效果输出的一部分**，不应重复计为 cost——如"为同调素材作同调召唤"效果本身即为同调召唤。判定：`'才能发动' in text` 时，检查召唤关键词是否位于 `text.split('才能发动', 1)[0]`（cost 段）；仅在 cost 段时提取。防止"同调召唤自身"类效果被双重计为素材消耗。

13. **条件性CHOOSE_ONE升级（ConditionalChoiceUpgrade）解析（P46新增·GAP-3修复）**：
   当效果文本含"把怪兽解放来把这张卡发动的场合，可以选两方适用"时，CHOOSE_ONE的选择数可在满足条件时升级（从"选1个"→"选两方"/"选全部"）。

   **解析步骤**：
   a. 检测CHOOSE_ONE效果文本中是否含升级条件：`(?:把.{0,20}(?:解放|送去墓地|除外)来|支付.{0,20}来).{0,20}(?:发动|把这张卡发动)的场合.{0,10}可以选(两方|双方|全部|\d+方)(?:适用|发动)`
   b. 提取 ConditionalChoiceUpgrade 结构体：
      - condition: 升级条件（如"把怪兽解放来把这张卡发动"）
      - condition_cost: 条件对应的cost（如COST_TRIBUTE）
      - upgraded_count: 升级后的可选数量（如2="选两方"）
      - baseline_count: 基础可选数量（如1="选1个"）
   c. 升级条件作为CHOOSE_ONE的附加维度，不改变CHOOSE_ONE的基本解析——baseline仍为max(各bullet ICP)
   d. 增强路径中：各bullet无需取max，可直接求和（全部可选），减去condition_cost
   e. 增强路径 ICP = Σ(各bullet ICP) - condition_cost + enhanced_flexibility_bonus(+0.5而非+0.4)

   > **与OptionalAlternativeActivationCost的关系**：ConditionalChoiceUpgrade是OptionalAlternativeActivationCost的子类型。当检测到CHOOSE_ONE + 可选cost + 升级条件时，两种结构同时创建并在ICP聚合中协调。

14. **"这个卡名的卡在1回合只能发动1张"自指格式剥离补充（P46新增·GAP-1修复）**：
   此规则是对规则4的补充：在效果分段前，除剥离标牌格式外，也要剥离自指格式。
   - 剥离正则（统一合并）：`(?:这个卡名的卡|这张卡名的卡|「[^」]+」)在1回合只能发动1张`
   - 格式B（自指）判定：若文本不含「」括号 → 频率限制标记为 `HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF`
   - 所有处理规则（frequency_multiplier=1.0、与ONE_TIME_USE取min聚合）与标牌格式完全相同
   - 剥离后的effect_text不再包含此句，参与后续效果分段

8. **条件性效果获得（ConditionalEffectGrant）解析（P35新增·GAP-CRITICAL修复）**：
   当效果文本包含"这张卡有「XX」在作为超量素材的场合，得到以下效果"或类似模式时，该效果并非无条件存在——必须先满足素材条件（特定卡名作为素材持续附着在此卡下），效果才被"解锁"。解析为 ConditionalEffectGrant 结构：

   **解析步骤**：
   a. 检测 effect_text 是否匹配素材条件解锁模式：`这张卡有「([^」]+)」在作为超量素材的场合，得到以下效果[。．.](.*)`
   b. 日文模式：`このカードが「([^」]+)」を(?:Ｘ|エクシーズ)素材としている場合、以下の効果を得る[。](.*)`
   c. 英文模式：`If this card has "([^"]+)" as (?:Xyz )?material, it gains the following effect\. (.*)`
   d. 提取 material_condition：(1) card_name=捕获的卡名；(2) location=ATTACHED_AS_XYZ_MATERIAL；(3) is_continuous_check=True（素材必须持续附着，素材离场则效果丢失）
   e. 将"得到以下效果"之后的文本拆分为独立Effect（该Effect的id独立编号），其 conditional_effect_grant 设置为提取的 ConditionalEffectGrant
   f. 若后续文本含 ● 子项目符号 → 按 §2.6 规则7 进一步解析为 ConditionalAtomGroup（两种条件结构可嵌套：外层=ConditionalEffectGrant控制效果是否可用，内层=ConditionalAtomGroup控制运行时阈值分支）

   **P(素材条件满足) 的默认估计值**：
   ```
   if D 可用:
       # 检查D中是否有手段将该指定素材卡用作超量召唤的素材
       material_card_in_D = D中存在该卡名的卡
       if material_card_in_D:
           # 该指定素材卡在D中 → 可用作素材的概率取决于它是否适合作为此XYZ怪兽的素材
           # 素材等级匹配（如指定素材卡等级是否等于此XYZ怪兽的rank所需等级）
           P_material = 0.50  # 默认中等概率（卡在D中，但需要场上同时有它+凑齐其他同等级素材）
           if D中该指定素材卡有自身特召能力:
               P_material = 0.65  # 自身特召能力降低了凑素材的门槛
       else:
           P_material = 0.05  # 极低概率（D中没有该指定素材卡，除非通过"卡名当作XX使用"等替代手段）
   else:
       P_material = 0.30  # 默认保守估计（全卡池中指定卡名用于素材的概率）
   ```

   **ICP 聚合时的处理**：
   ```
   if effect.conditional_effect_grant is not None:
       # 该Effect是"条件性解锁"的——仅在素材条件满足时才可获得
       raw_icp = calculate standard ICP for effect.atoms
       # timing_window_multiplier 叠加 P(素材条件满足) 折扣
       # 不与自身已有的 timing_window 冲突——这是外层条件的额外概率因子
       effect_icp = raw_icp × P_material_satisfied
   else:
       effect_icp = standard ICP for effect.atoms
   ```

   **与 ConditionalEnhancement 的区别**：
   - ConditionalEnhancement（§2.6 规则6）：召唤时一次性判定素材条件，满足则"再"获得额外增强（增强是附加在基础效果之上的并行效果，素材离场后增强不丢失）
   - ConditionalEffectGrant（§2.6 规则8）：素材条件是持续性的前提（素材必须在卡下面持续附着），满足时"解锁"一个完全独立的Effect（素材离场后效果丢失，该Effect整体不可用）
   - 关键区别：(1) 持续性——Enhancement是一次性判定，Grant是持续检查；(2) 效果归属——Enhancement的增强原子是额外append到基础Effect的，Grant解锁的是整个独立Effect

   **常见变体及覆盖范围**：
   | 文本模式 | 卡类型 | 说明 |
   |---------|--------|------|
   | "这张卡有「XX」在作为超量素材的场合，得到以下效果" | XYZ怪兽 | 标准XYZ素材条件解锁（最常见，如No.39 希望皇 霍普系列） |
   | "这张卡有「XX」在作为超量素材的场合，●..." | XYZ怪兽 | 带有●子弹符号的条件解锁效果（含嵌套ConditionalAtomGroup） |
   | "持有「XX」作为超量素材的这张卡得到以下效果" | XYZ怪兽 | 被动语态变体（效果归属同标准模式） |
   | "这张卡有「XX」在作为融合素材的场合" | 融合怪兽 | 融合素材条件解锁（较罕见，因融合素材通常离场后不保留） |

**is_mandatory 对 ICP 的影响**：
- is_mandatory = True → 效果必然发动，触发概率 = 1.0，不受 timing_word 惩罚
- is_mandatory = False → 效果可选发动，触发概率 = 0.9（默认玩家会在有利时发动），受 timing_word 惩罚（WHEN × 0.85）
- 在 TI 匹配（§5.2）中，is_mandatory = True 的原子触发概率 = 1.0；False 的原子 = 0.8

**P52-FIX-9·旧卡文本is_mandatory判定修正**：对于通过LegacyFallbackParser（见下方）解析的旧卡文本IGNITION效果，默认`is_mandatory=False`（可选发动）。规则依据：OCG起动效果本质上是玩家选择是否发动的——旧卡文本使用陈述句（"给与对方500分伤害"而非"可以给与"）是措辞惯例，不代表该效果必发。仅当触发条件为ON_*（被动触发事件）且文本无"可以"时默认`is_mandatory=True`。判定流程：(1) 若文本含"可以"或"才能发动"→is_mandatory=False；(2) 若文本不含"可以"/"才能发动"且trigger_condition∈{IGNITION, CONDITIONAL_IGNITION_*}→is_mandatory=False（P52修正）；(3) 若文本不含"可以"/"才能发动"且trigger_condition∈{ON_*}→is_mandatory=True（被动触发无选发词=必发）。**补设计2026-08-15**："才能发动"（OCG标准选发措辞，如"召唤成功的场合才能发动"）加入选发标记——原规则只认"可以"，把大量"...才能发动"的选发触发效果误判为必发。此修正消除旧卡~2%的mandatory_mult高估

#### 2.6.1 效果文本照应词指代链解析（Anaphoric Reference Resolution·P54新增·ARCH-3）

> **设计目的**：部分效果文本使用"那些怪兽"、"那只怪兽"、"那些卡"等照应词（anaphora）回指条件子句或前文中描述的实体。若scope提取器不能解析此类照应指代，会导致效果目标丢失——如管弦乐琴机械乐团效果②的"那些怪兽攻击力·守备力变成0，效果无效化"中的"那些怪兽"无法被解析为"对方场上连接状态的表侧表示怪兽"，导致ATK_BECOME/DEF_BECOME/NEGATE_EFFECT原子的scope条件丢失。

**照应词类型表**：

| 照应词 | 指代范围 | 示例 | 解析方法 |
|--------|---------|------|---------|
| "那些怪兽" | 条件子句中最近一次提到的怪兽集合 | 管弦乐琴:"对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0" | 回溯condition_text，提取最近可数怪兽实体→替换照应词 |
| "那只怪兽" | 条件子句中最近一次提到的单只怪兽 | "对方召唤怪兽时，那只怪兽破坏" | 同上，单数版本 |
| "那些卡" | 条件子句中最近一次提到的卡集合 | "对方把卡盖放时，那些卡破坏" | 回溯condition_text，提取最近可数卡实体 |
| "那个怪兽" | 条件子句中最近一次提到的单只怪兽（日式措辞） | "对方场上有怪兽召唤时，那个怪兽破坏" | 同"那只怪兽" |
| "那之后" | 前一个效果结算完成后的时序连接词 | 非照应词——这是时序连接词，不需要scope解析 | N/A（已在§2.6效果分段中处理） |

**解析算法**：

```python
def resolve_anaphoric_references(effect_text, condition_text):
    """
    解析效果文本中的照应词指代链。

    算法：
    1. 扫描effect_text中的照应词
    2. 回溯condition_text（或effect_text前半段）找最近的可数实体描述
    3. 将照应词替换为原实体的scope条件
    """
    # 照应词正则（按优先级）
    anaphora_patterns = [
        (r'那些怪兽', 'MONSTER_PLURAL'),
        (r'那只怪兽', 'MONSTER_SINGULAR'),
        (r'那个怪兽', 'MONSTER_SINGULAR'),
        (r'那些卡', 'CARD_PLURAL'),
        (r'那张卡', 'CARD_SINGULAR'),
        (r'那个效果', 'EFFECT_SINGULAR'),  # "那个效果无效" → 指代前文提到的卡的效果
    ]

    for pattern, anaphora_type in anaphora_patterns:
        match = re.search(pattern, effect_text)
        if match:
            # 1. 确定回溯搜索域
            search_domain = condition_text + ' ' + effect_text[:match.start()]

            # 2. 在搜索域中找最近的可数实体描述
            antecedent = find_nearest_entity_description(search_domain, anaphora_type)

            if antecedent:
                # 3. 构建scope条件
                scope_conditions = build_scope_from_description(antecedent)
                # 示例："对方场上连接状态的表侧表示怪兽"
                # → [CONTROL:OPPONENT, LOCATION:FIELD, LINK_STATE:LINKED, BATTLE_POSITION:FACEUP, CARD_TYPE:MONSTER]

                # 4. 替换——将照应词替换为空字符串，scope条件设为原子目标的scope
                return {
                    'resolved_scope': scope_conditions,
                    'apply_to_atoms_after_position': match.start(),
                    # 照应词后的所有原子都受此scope约束
                }

    return None  # 无照应词


def find_nearest_entity_description(text, anaphora_type):
    """
    在文本中找最近的可数实体描述。

    可数实体描述的特征：
    - "[条件]的[类型]怪兽" (如"连接状态的表侧表示怪兽")
    - "[数量]只[类型]怪兽"
    - "[scope]的[类型]卡"
    """
    # 从右向左扫描（取最近的）
    if anaphora_type in ('MONSTER_PLURAL', 'MONSTER_SINGULAR'):
        # 怪兽实体模式："[修饰词]+怪兽"
        entity_pattern = r'((?:.{0,30}?的)?(?:.{0,20}?)(?:怪兽))'
    elif anaphora_type in ('CARD_PLURAL', 'CARD_SINGULAR'):
        entity_pattern = r'((?:.{0,30}?的)?(?:.{0,20}?)(?:卡))'
    else:
        return None

    matches = list(re.finditer(entity_pattern, text))
    if matches:
        # 返回最后一个（最近的）匹配
        last_match = matches[-1]
        return last_match.group(1)
    return None


def build_scope_from_description(description):
    """
    从实体描述文本构建ScopeCondition列表。

    示例：
    "对方场上连接状态的表侧表示怪兽" →
      [ScopeCondition(CONTROL, OPPONENT),
       ScopeCondition(LOCATION, FIELD),
       ScopeCondition(LINK_STATE, LINKED),
       ScopeCondition(BATTLE_POSITION, FACEUP),
       ScopeCondition(CARD_TYPE, MONSTER)]
    """
    scopes = []

    if '对方' in description:
        scopes.append(ScopeCondition(CONTROL, OPPONENT))
    elif '自己' in description:
        scopes.append(ScopeCondition(CONTROL, OWN))

    if '场上' in description:
        scopes.append(ScopeCondition(LOCATION, FIELD))
    elif '墓地' in description:
        scopes.append(ScopeCondition(LOCATION, GY))

    if '连接状态' in description:
        scopes.append(ScopeCondition(LINK_STATE, LINKED))

    if '表侧表示' in description:
        scopes.append(ScopeCondition(BATTLE_POSITION, FACEUP))
    elif '里侧表示' in description:
        scopes.append(ScopeCondition(BATTLE_POSITION, FACEDOWN))

    if '怪兽' in description:
        scopes.append(ScopeCondition(CARD_TYPE, MONSTER))
    elif '魔法' in description:
        scopes.append(ScopeCondition(CARD_TYPE, SPELL))
    elif '陷阱' in description:
        scopes.append(ScopeCondition(CARD_TYPE, TRAP))

    return scopes
```

**管弦乐琴机械乐团实例**：

```
condition_text: "对方场上有连接状态的表侧表示怪兽存在的场合"
effect_text: "那些怪兽攻击力·守备力变成0，效果无效化"

解析步骤：
1. 检测照应词"那些怪兽"→ anaphora_type=MONSTER_PLURAL
2. 回溯condition_text找"连接状态的表侧表示怪兽"→ antecedent
3. 构建scope: [CONTROL:OPPONENT, LOCATION:FIELD, LINK_STATE:LINKED, BATTLE_POSITION:FACEUP, CARD_TYPE:MONSTER]
4. 将scope应用到ATK_BECOME(0), DEF_BECOME(0), NEGATE_EFFECT三个原子
5. 结果：这三个原子的目标正确解析为"对方场上连接状态的表侧表示怪兽"
```

**注意事项**：
- 照应词不覆盖cost_text中的实体——cost中的"把自己场上1只怪兽解放"的"怪兽"是cost目标，不通过照应词索引
- 同一效果中可出现多次照应词（如"那之后，那些怪兽..."→按时间顺序依次解析前一个照应词的替换可能改变第二个照应词的搜索域）
- 若搜索域中找不到可数实体→记录warning，照应词无法解析→该原子的scope为GENERIC_ALL（最宽的默认scope）

**P55-FIX-2·照应词指代解析"逐次消费"（Consumption）语义显式化**：

> **设计目的**：P54-ARCH-3的resolve_anaphoric_reference()在逻辑上能处理管弦乐琴中"同一照应词'那些怪兽'先后指向不同实体"的边缘情况，但依赖于一个未显式声明的假设——照应词解析应该是**按出现顺序逐次消费**候选实体。若此"消费"语义缺失，第二个"那些怪兽"可能错误地再次匹配到第一个antecedent。此修复显式建模consumed_entities追踪列表，消除边界错误风险。

**逐次消费规则**：

```python
def resolve_anaphoric_references_consuming(effect_text, condition_text, cost_text):
    """
    P55-FIX-2升级版解析算法：显式追踪已消费的antecedent实体。
    """
    # 初始化已消费实体列表
    consumed_entities = []  # List[{source, offset, entity_text, entity_scopes}]
    
    # 按照应词在effect_text中出现的先后顺序逐一解析
    anaphora_occurrences = find_all_anaphora_in_order(effect_text)
    # 示例：[(anaphora="那些怪兽", position=15), (anaphora="那些怪兽", position=68)]
    
    for each anaphora in anaphora_occurrences:
        # === 搜索优先级（P55-FIX-2显式定义）===
        # 优先级1：当前effect_text中照应词位置之前的部分（前向搜索）
        # 优先级2：condition_text中从末尾向前搜索
        # 优先级3：cost_text中从末尾向前搜索
        # 三个字段的搜索均受consumed_entities约束——跳过已消费实体
        
        antecedent = None
        
        # 优先级1：effect_text中前向搜索
        text_before_anaphora = effect_text[:anaphora.position]
        candidate = find_recent_countable_entity(text_before_anaphora, exclude=consumed_entities)
        if candidate:
            antecedent = candidate
        
        # 优先级2：condition_text中后向搜索
        if not antecedent and condition_text:
            candidate = find_recent_countable_entity(condition_text, search_from_end=True, exclude=consumed_entities)
            if candidate:
                antecedent = candidate
        
        # 优先级3：cost_text中后向搜索
        if not antecedent and cost_text:
            candidate = find_recent_countable_entity(cost_text, search_from_end=True, exclude=consumed_entities)
            if candidate:
                antecedent = candidate
        
        if antecedent:
            # 解析成功→标记为已消费
            consumed_entities.append({
                'source': antecedent.source_field,  # 'effect_text' | 'condition_text' | 'cost_text'
                'offset': antecedent.offset,
                'entity_text': antecedent.text,
                'entity_scopes': antecedent.scopes
            })
            # 替换照应词为原实体的scope条件
            replace_anaphora_with_scopes(anaphora, antecedent.scopes)
        else:
            # 无可用antecedent→warning→使用GENERIC_ALL
            log_warning(f"Unresolved anaphora '{anaphora.text}' at position {anaphora.position}")
            replace_anaphora_with_scopes(anaphora, DEFAULT_SCOPE_GENERIC_ALL)
    
    return consumed_entities

def find_recent_countable_entity(text, search_from_end=False, exclude=None):
    """
    从文本中搜索最近的可数实体描述，排除已消费实体。
    """
    # 可数实体描述模式：
    # - "[数量]只[scope]怪兽" (如"3只自己的机械族怪兽")
    # - "[数量]张[scope]卡" (如"1张对方场上的魔法卡")
    # - "[条件]的[类型]怪兽" (如"连接状态的表侧表示怪兽")
    
    pattern = r'(?:\d+只)?(?:.{0,30}?)(?:怪兽|卡)(?:之[中内])?'
    
    if search_from_end:
        # 从末尾反向搜索（condition_text和cost_text场景）
        matches = list(re.finditer(pattern, text))
        # 从后向前遍历，跳过已消费
        for m in reversed(matches):
            entity_info = {'text': m.group(), 'offset': m.start(), 'source_field': '...'}
            if not is_consumed(entity_info, exclude):
                return entity_info
    else:
        # 前向搜索（effect_text场景）
        matches = list(re.finditer(pattern, text))
        # 从后向前遍历（找"最近"的）
        for m in reversed(matches):
            entity_info = {'text': m.group(), 'offset': m.start(), 'source_field': '...'}
            if not is_consumed(entity_info, exclude):
                return entity_info
    
    return None

def is_consumed(entity_info, consumed_entities):
    """
    检查实体是否已被之前解析的照应词消费。
    """
    for consumed in (consumed_entities or []):
        # 同一source_field且offset匹配→已消费
        if (consumed['source'] == entity_info['source_field'] and
            abs(consumed['offset'] - entity_info['offset']) < 5):  # 5字符容差
            return True
    return False
```

**管弦乐琴逐次消费示例**：
```
condition_text: "对方场上有连接状态的表侧表示怪兽存在的场合"
cost_text: "以除外的3只自己的机械族怪兽为对象"
effect_text: "那些怪兽回到卡组。对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0，效果无效化"

anaphora_occurrences = [
    ("那些怪兽", position=0, in="那些怪兽回到卡组"),      # 第一个照应词
    ("那些怪兽", position=45, in="那些怪兽攻击力·守备力变成0")  # 第二个照应词
]

# 第1轮解析：第一个"那些怪兽"
# 优先级1 effect_text前向搜索→text_before=""(空)→无匹配
# 优先级2 condition_text→"连接状态的表侧表示怪兽"→not consumed→匹配！
# 但等等——这个condition_text描述的是对方怪兽，而cost_text描述的是己方"除外的3只..."
# 根据"最近的可数实体"规则——
# condition_text在文本顺序上出现在cost_text之后？
# 实际文本结构：条件子句(condition_text) → cost_text → effect_text
# 第一个"那些怪兽"出现在effect_text的最开头→
# 回溯：cost_text("以除外的3只自己的机械族怪兽为对象") ← 最近的可数实体
# → antecedent_1 = cost_text中的"除外的3只自己的机械族怪兽"
# → consumed_entities[0] = {source:'cost_text', offset: 3, entity:'3只自己的机械族怪兽'}

# 第2轮解析：第二个"那些怪兽"
# 优先级1 effect_text前向搜索→搜索"那些怪兽回到卡组"→无新实体
# 优先级2 condition_text→"连接状态的表侧表示怪兽"→not consumed！
# 因为consumed_entities[0]是cost_text中的实体，非condition_text中的实体
# → antecedent_2 = condition_text中的"连接状态的表侧表示怪兽"
# → consumed_entities[1] = {source:'condition_text', offset: 8, entity:'连接状态的表侧表示怪兽'}

# 最终结果：
# - 原子1（RETURN_TO_DECK）的scope: 除外的3只自己的机械族怪兽
# - 原子2-4（ATK_BECOME/DEF_BECOME/NEGATE）的scope: 对方场上连接状态的表侧表示怪兽
# ✓ 正确！
```

**与P54-ARCH-3原始算法的区别**：
- P54-ARCH-3：顺序回溯算法（"回溯condition_text/effect_text中最近的可数实体描述"）——逻辑上能处理同词多指，但缺少consumed_entities显式追踪
- P55-FIX-2：在P54-ARCH-3基础上新增consumed_entities显式追踪，并明确定义了三个字段的搜索优先级和已消费实体的状态管理。此修复同时澄清了I2（condition_text与effect_text的查找优先级）

---

#### 2.6.2 条件性效果增强提取规则（ConditionalEffectAmplification Extraction·P55新增·ARCH-4·规则11）

> **设计目的**：在效果文本分段后，对每个Effect的effect_text做后处理检测，识别"无条件发动 + 条件性效果增强"模式并构建ConditionalEffectAmplification结构（见§2.3 P55-ARCH-2）。

**规则11：条件性效果增强提取**

**提取时机**：在效果文本分段（规则1~5）和CHOOSE_ONE/ConditionalAtomGroup/ConditionalEnhancement/ConditionalEffectGrant提取（规则6~10）之后——作为最后一道条件解析。

**提取优先级**（互斥检测顺序）：
1. 先检测●bullet子项 → 优先ConditionalAtomGroup（规则7）
2. 再检测"再"前缀 → 优先ConditionalEnhancement（规则6）
3. 再检测"得到以下效果" → 优先ConditionalEffectGrant（规则8）
4. 最后检测"对方场上/自己墓地有X存在的场合，那些Y"模式 → ConditionalEffectAmplification（规则11·本规则）

此优先级确保条件分支语义正确——同一条效果文本不会同时被多个条件结构解析。

**检测正则**：

```python
# 模式1（对方条件增强）
PATTERN_OPPONENT_AMPLIFICATION = re.compile(
    r'对方场上.{0,30}存在的场合[,，](?:那些怪兽|那只怪兽|那些卡|它的)'
    r'(.+?)(?:[。．]|$)'
)
# 匹配："对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0，效果无效化"
# → base_effect部分 = 从"才能发动"后到条件子句之前的文本
# → amplification_effect部分 = 条件子句后的增强效果文本

# 模式2（自身墓地条件增强）
PATTERN_SELF_GY_AMPLIFICATION = re.compile(
    r'自己墓地.{0,30}存在的场合[,，]这个效果变成'
    r'(.+?)(?:[。．]|$)'
)
# 匹配："自己墓地有「闪刀姬」怪兽存在的场合，这个效果变成..."
# → base_effect部分 = 默认版本的原始效果
# → amplification_effect部分 = 增强版本的效果（替代base而非追加）

# 模式3（LP条件追加）
PATTERN_LP_AMPLIFICATION = re.compile(
    r'自己基本分比对方少的场合[,，](?:可以)?(?:再)?(.+?)(?:[。．]|$)'
)
# 匹配："自己基本分比对方少的场合，可以再选场上1张卡破坏"
# → base_effect部分 = LP条件出现之前的效果
# → amplification_effect部分 = "可以再"之后的追加效果
```

**构建流程**：

```python
def extract_conditional_amplification(effect):
    """
    对已分段的Effect做ConditionalEffectAmplification检测。
    若匹配→构建ConditionalEffectAmplification结构并更新Effect。
    """
    # 仅当effect未匹配其他条件结构时触发
    if effect.conditional_groups or effect.conditional_enhancement or effect.conditional_effect_grant:
        return  # 已匹配更高优先级的条件结构
    
    for pattern, amp_type in [(PATTERN_OPPONENT_AMPLIFICATION, 'OPPONENT_CONDITION'),
                                (PATTERN_SELF_GY_AMPLIFICATION, 'SELF_GY_CONDITION'),
                                (PATTERN_LP_AMPLIFICATION, 'LP_CONDITION')]:
        m = pattern.search(effect.effect_text)
        if m:
            # === 分割base和amplification文本 ===
            split_pos = m.start()  # 条件子句的起始位置
            base_text = effect.effect_text[:split_pos].rstrip('，。')
            amplification_text = effect.effect_text[split_pos:]
            
            # === 提取amplification条件 ===
            amp_condition = extract_amplification_condition(amplification_text)
            # condition_type: OPPONENT_HAS_LINKED_MONSTER / SELF_GY_HAS_ARCHETYPE / LP_COMPARE 等
            # P_condition_met: 从CoLinkModel或环境矩阵估算
            
            # === 原子解析 ===
            base_atoms = parse_atoms(base_text)
            amplification_atoms = parse_atoms(amplification_text)
            
            # === P54-ARCH-3联动：解析amplification中的照应词 ===
            # 如"那些怪兽"→照应回condition_text中的antecedent
            if '那些怪兽' in amplification_text or '那些卡' in amplification_text:
                amplification_atoms = resolve_anaphoric_references_in_atoms(
                    amplification_atoms, effect.condition_text, effect.cost_text
                )
            
            # === 构建ConditionalEffectAmplification ===
            effect.conditional_amplification = ConditionalEffectAmplification(
                amplification_condition=amp_condition,
                base_atoms=base_atoms,
                amplified_atoms=amplification_atoms,
                P_amplification_condition_met=amp_condition.P_condition_met,
                is_pre_condition_not_post=True  # "的场合"=发动时判定（默认）
            )
            
            # === 从Effect.atoms主列表中移除amplified_atoms ===
            # 避免在ICP聚合时重复计值——amplified_atoms通过conditional_amplification管理
            effect.atoms = [a for a in effect.atoms if a not in amplification_atoms]
            
            return  # 匹配成功后退出
```

**管弦乐琴效果②提取示例**：
```
Effect ② (after parsing):
  condition_text: ""
  cost_text: "以除外的3只自己的机械族怪兽为对象才能发动"
  effect_text: "那些怪兽回到卡组。对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0，效果无效化"

Rule 11 detection:
  1. 无●bullet→跳过ConditionalAtomGroup
  2. 无"再"前缀→跳过ConditionalEnhancement
  3. 无"得到以下效果"→跳过ConditionalEffectGrant
  4. PATTERN_OPPONENT_AMPLIFICATION匹配成功！
     split_pos = "对方场上有..."的起始位置
     base_text = "那些怪兽回到卡组"
     amplification_text = "对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0，效果无效化"
     
     → amp_condition = AmplificationCondition(
         condition_text="对方场上有连接状态的表侧表示怪兽存在的场合",
         condition_type=OPPONENT_HAS_LINKED_MONSTER,
         P_condition_met=0.65  # 从CoLinkModel估算
       )
     → base_atoms = [RETURN_TO_DECK(scope=cost_targets)]
     → amplification_atoms = [ATK_BECOME(0), DEF_BECOME(0), NEGATE_EFFECT]
         (照应词"那些怪兽"已解析为condition_text中的"对方场上连接状态的表侧表示怪兽")
     
  5. Effect.atoms = [RETURN_TO_DECK]  # amplified_atoms从主列表移除
  6. Effect.conditional_amplification = ConditionalEffectAmplification(...)
  
ICP处理（§3.4.1.1 P55-ARCH-2）：
  ICP_effect_② = RETURN_TO_DECK(3 cards) × 1.0
                + (ATK_BECOME(0) + DEF_BECOME(0) + NEGATE_EFFECT) × P(0.65)
  # base_atoms总是全额计分；amplified_atoms乘以条件概率折扣
```

---

### 2.7 旧卡文本回退解析器（Legacy Fallback Parser·P52新增·ARCH-3）

> **设计目的**：所有2008年PSCT标准化之前的OCG卡片（约占卡池15~20%）不使用"才能发动"关键字分隔cost和effect。这些旧卡使用句号(`。`)或逗号(`,`)分隔cost动作与effect结果。主解析器在"才能发动"缺失时无法分割cost_text和effect_text，需回退到此解析器。

**触发条件**：主解析器`_parse_parts()`执行后，若`cost_text == ""`（未找到"才能发动"关键字）且触发条件判定为`IGNITION`（主动起动效果）——触发LegacyFallbackParser。

**解析流程**：

```python
def legacy_fallback_parse(effect_text, C):
    """
    PSCT前旧卡文本的cost/effect边界重建。
    输入：完整的效果文本（不含编号、前导声明已剥离）
    输出：cost_text、effect_text、frequency_restriction
    """
    # Step 1：检测频率声明（通常在末尾）
    freq_match = re.search(
        r'(?:这个效果|此效果)1回合(?:最多|只能使用|可以)(?:使用)?(\\d+)次。?|'
        r'(?:这个效果|此效果)1回合1次。?|'
        r'1回合最多(\\d+)次。?',
        effect_text
    )
    freq_text = freq_match.group(0) if freq_match else ""
    if freq_match:
        effect_text = effect_text[:freq_match.start()].rstrip('。')
    
    # Step 2：以句号分割段落
    segments = [s.strip() for s in effect_text.split('。') if s.strip()]
    
    if len(segments) < 2:
        # 无法拆分 → 整段当作effect
        return {"cost_text": "", "effect_text": effect_text, "frequency": None}
    
    # Step 3：用CostVerbPattern表检测第一段是否为cost
    cost_patterns = [
        (r'把自己场上(?:存在)?的.{0,30}(?:送去墓地|送入墓地)', 'COST_SEND_TO_GY'),
        (r'把自己场上.{0,10}(?:解放|作为祭品)', 'COST_TRIBUTE'),
        (r'丢弃.{0,10}手卡', 'COST_DISCARD'),
        (r'把自己(?:场上|墓地).{0,10}除外', 'COST_BANISH_SELF'),
        (r'把自己场上.{0,10}破坏', 'COST_DESTROY_SELF'),
        (r'支付.{0,10}(?:基本分|生命值)', 'COST_LP'),
        (r'基本分变成一半', 'COST_SELF_LP_HALF'),
        (r'让自己(?:场上|手卡).{0,10}回到(?:手卡|卡组)', 'COST_RETURN'),
        (r'把这张卡.{0,10}(?:超量|XYZ)素材取除', 'COST_DETACH_XYZ_MATERIAL'),
        (r'把自己场上表侧表示的永续魔法或者永续陷阱卡送去墓地', 'COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY'),
        (r'把手卡(?:·|的)这张卡送去墓地', 'COST_SEND_SELF_TO_GY_FROM_HAND'),
        (r'把场上的这张卡送去墓地', 'COST_SEND_SELF_TO_GY'),
    ]
    
    is_cost_segment = False
    cost_type = None
    for pattern, ctype in cost_patterns:
        if re.search(pattern, segments[0]):
            is_cost_segment = True
            cost_type = ctype
            break
    
    if is_cost_segment:
        cost_text = segments[0] + '。'
        effect_text = '。'.join(segments[1:]) + '。'
    else:
        # 第一段不是已知cost动词→整段当作effect
        cost_text = ""
        effect_text = '。'.join(segments) + '。'
    # ===== P58-5（定案）：逐句分类扩展 =====
    # 代码实现（legacy_parser/parse_apply.py）将上述「首段-only」规则扩展为全句扫描：对每句独立用
    # COST_VERB_PATTERNS 分类，并带 4 个守卫：(1) 对手支付LP/攻击宣言的保护；(2) 「才能特殊召唤」规则句保护；
    # (3) COST_SELF_LP_HALF 非首句不算 cost；(4) 效果动词优先于后置 cost 动词。此扩展解决真实旧卡多句文本
    # 的 cost/effect 边界（比首段-only 更准），作为本规则的扩展层保留。
    
    # Step 4：判定is_mandatory（P52-FIX-9）
    # 旧卡IGNITION效果→默认可选（非必发）
    if trigger_condition in {IGNITION, CONDITIONAL_IGNITION_FROM_HAND}:
        is_mandatory = '可以' in effect_text  # 仅文本含"可以"时标记为可选
        # 但实际上OCG中IGNITION总是可选——陈述句只是措辞惯例
        is_mandatory = False  # P52修正：旧卡IGNITION统一为可选
    
    return {
        "cost_text": cost_text,
        "effect_text": effect_text,
        "frequency_restriction": freq_restriction,
        "is_mandatory": is_mandatory,
        "cost_type": cost_type
    }
```

**cost scope约束提取（P52-FIX-3联动）**：在LegacyFallbackParser识别出cost_text后，进一步从cost_text中提取目标scope条件（如"表侧表示的永续魔法或者永续陷阱卡"），存入`CostAtom.scope_constraints`用于后续availability_factor计算（见§3.2.2 P52-FIX-3/10）。

**适用范围限制**：
- 仅当卡片无编号效果（无①②③...）时触发——有编号的效果通常已具备PSCT格式
- 仅当trigger_condition最终判定为IGNITION/IGNITION_FROM_HAND等主动效果时触发——被动触发的ON_*效果天然使用condition/cost/effect三段式
- 对于既有句号分隔又有部分PSCT特征的混合文本，主解析器优先（"才能发动"关键字存在时LegacyFallbackParser不触发）

**影响范围**：~500+张PSCT标准化前旧卡。板块轰击者（ID=114932）是此解析器的典型受益者——"把自己场上存在的1张表侧表示的永续魔法或者永续陷阱卡送去墓地。给与对方基本分500分伤害。这个效果1回合可以使用最多2次。"将被正确解析为cost_text="把自己场上存在的1张表侧表示的永续魔法或者永续陷阱卡送去墓地。"和effect_text="给与对方基本分500分伤害。"及frequency_restriction=TWICE_PER_TURN。

---


## 附录A：完整文本模式匹配正则库（简体中文 + 英文 + 日文）

（由于篇幅，此处列出核心中文模式，完整 EN+JP 映射在实际实现中保持一致）

### 抽卡
```
中文: (从(自己)?卡组)(抽|抽出|抽取)(\d+)张
中文: 抽.*(\d+)张.*手卡
中文: 直到手卡变成(\d+)张.*从卡组抽
英文: draw (\d+) card
英文: until.*hand.*draw
日文: カードを(\d+)枚ドロー
```

### 检索
```
中文: (从卡组|デッキから).{0,15}(加入手卡|手札に加える|手牌加)
中文: 把.*从卡组.{0,20}加入手卡
英文: add.*from.*deck.*to.*hand
日文: デッキから.{0,20}手札に加える
```

### 特殊召唤
```
中文: 特殊召唤
英文: Special Summon
日文: 特殊召喚
```

### 破坏
```
中文: 破坏(?!无效)  # 仅匹配破坏，不匹配"破坏无效"类抗性文本
英文: destroy(?!.*negate)
日文: 破壊する
```

### 除外
```
中文: 里侧表示除外          # → BANISH_FACEDOWN (优先级高于普通除外)
中文: 除外(?!.*无效)         # → BANISH (表侧除外，默认)
英文: banish face-down       # → BANISH_FACEDOWN
英文: banish(?!.*negate)      # → BANISH
日文: 裏側表示で除外する       # → BANISH_FACEDOWN
日文: 除外する                 # → BANISH
```

# === 触发条件 ===
# "之际" (AT_THE_MOMENT_OF) 窗口判定
# P42修正·CR-2："之际"效果不会错过时点，timing_word_multiplier = 1.0（窗口窄度已由timing_window单独建模）
中文: (之际)(?!.*场合)(?!.*时) → timing_word = AT_THE_MOMENT_OF, timing_word_multiplier = 1.0
#   示例："对方只把怪兽1只特殊召唤之际" → AT_THE_MOMENT_OF + ON_SPECIAL_SUMMON_ATTEMPT
# "时" vs "场合" 判定
中文: 场合 → timing_word = IF
中文: (时)(?!.*场合) → timing_word = WHEN
# === P26新增·I5修复：FLIP格式的 timing_word 判定 ===
# "反转："格式无"时"或"场合"关键字，FLIP效果在OCG规则中在反转后必然发动（必发），不miss timing
中文: ^反转[：:] → timing_word = IF, timing_word_multiplier = 1.0, is_mandatory = True
# 若 context 中含"时"关键字（如"反转时"）→ 仍使用 WHEN 判定（保留原有逻辑）

### 触发条件（新增）
```
# === 原有补充 ===
中文: 被对方的效果破坏 → ON_DESTROYED_BY_OPPONENT_EFFECT
中文: 因对方从场上离开 → ON_LEFT_FIELD_BY_OPPONENT
中文: 被对方战斗破坏     → ON_DESTROYED_BY_OPPONENT_BATTLE
中文: (自己|对方)场上有.*的场合才能发动（且卡类型为魔法/陷阱） → ON_ACTIVATION_CONDITIONAL

# === P26新增·G2修复：经典FLIP触发 ===
# 优先匹配"反转："开头的经典FLIP格式（覆盖反转召唤+被战斗翻开+被效果翻开）
中文: ^反转[：:] → ON_FLIP, triggered_passive = True（若效果后续为"永续"或"只要这张卡在场上存在"等持续描述，则标记为复合模式）
# 若文本含"反转召唤"而非仅"反转"→ 回退为 ON_FLIP_SUMMON
中文: 反转召唤成功时 → ON_FLIP_SUMMON
# 判定优先级：^反转[：:] (ON_FLIP) > 反转召唤 (ON_FLIP_SUMMON)

# === 非效果性规则声明（P9修复）===
中文: 在规则上也当作「([^」]+)」卡使用
        → NAME_TREATED_AS_ARCHETYPE（非效果，spell_speed=0，追加到 archetypes）
中文: 这张卡在规则上也当作「([^」]+)」卡使用
        → NAME_TREATED_AS_ARCHETYPE

# === 仪式召唤条件（RITUAL_CONDITION）===
中文: 「([^」]+)」降临
        → RITUAL_CONDITION（预处理剥离，ritual_spell_required = 第1捕获组）
中文: 「([^」]+)」降临。
        → RITUAL_CONDITION（同）
# 若「」中内容可匹配已知字段名 → ritual_spell_required = "ARCHETYPE:字段名"

# === 卡名替代（NAME_TREATED_AS_SPECIFIC_CARD）===
中文: (这张卡的)?卡名(只要在[^存]*存在)?当作「([^」]+)」使用
        → NAME_TREATED_AS_SPECIFIC_CARD（treated_as_name = 第3捕获组）

# === 主动战斗破坏触发（ON_BATTLE_DESTROYED_OPPONENT_MONSTER）===
中文: 这张卡战斗破坏(对方)?怪兽时
        → ON_BATTLE_DESTROYED_OPPONENT_MONSTER
中文: (自己)?怪兽战斗破坏对方怪兽(时|场合)
        → ON_BATTLE_DESTROYED_OPPONENT_MONSTER

# === 召唤方式条件（summon_origin_requirement）===
中文: 仪式召唤的这张卡  → summon_origin_requirement = RITUAL_SUMMONED
中文: 融合召唤的这张卡  → summon_origin_requirement = FUSION_SUMMONED
中文: 同调召唤的这张卡  → summon_origin_requirement = SYNCHRO_SUMMONED
中文: 超量召唤的这张卡  → summon_origin_requirement = XYZ_SUMMONED
中文: 链接召唤的这张卡  → summon_origin_requirement = LINK_SUMMONED
中文: 从额外卡组特殊召唤的这张卡 → summon_origin_requirement = SPECIAL_SUMMONED_FROM_EXTRA
中文: 通常召唤的这张卡    → summon_origin_requirement = NORMAL_SUMMONED
中文: 这个方法特殊召唤的这张卡 → summon_origin_requirement = SPECIAL_SUMMONED_BY_OWN_RULE  # P53-ARCH-9新增

# === 召唤素材条件（summon_material_condition）===
中文: 只使用仪式怪兽作仪式召唤的这张卡 → SummonMaterialCondition(material_filter_type=ALL_RITUAL_MONSTERS)
中文: 只使用通常怪兽作仪式召唤的这张卡 → SummonMaterialCondition(material_filter_type=ALL_NORMAL_MONSTERS)
中文: 只使用效果怪兽作仪式召唤的这张卡 → SummonMaterialCondition(material_filter_type=ALL_EFFECT_MONSTERS)
中文: 只使用「([^」]+)」怪兽作(仪式|融合|同调)召唤的这张卡 → SummonMaterialCondition(material_filter_type=ALL_ARCHETYPE, filter_value=第1捕获组)

# === 保护范围子集过滤（scope_filter）===
# 在提取保护效果的 scope 时，同时检查是否有卡牌子集修饰
中文: (自己场|场上)的仪式怪兽      → scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "仪式")
中文: (自己场|场上)的融合怪兽      → scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "融合")
中文: (自己场|场上)的同调怪兽      → scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "同调")
中文: (自己场|场上)的超量怪兽      → scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "超量")
中文: (自己场|场上)的链接怪兽      → scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "链接")
中文: (自己场|场上)的「([^」]+)」怪兽 → scope_filter = ScopeCondition(ARCHETYPE_MONSTER, 第1捕获组)
中文: 这张卡用(融合|同调|超量|链接|仪式)召唤才能从额外卡组特殊召唤
        → SUMMON_RULE
中文: 这张卡不能通常召唤。必须用.*才能特殊召唤
        → SUMMON_RULE

# === 召唤之际（无效召唤窗口） ===
中文: 对方只把怪兽1只特殊召唤之际
        → ON_SPECIAL_SUMMON_ATTEMPT + trigger_constraint: OPPONENT_SS_EXACTLY_ONE
中文: 对方(把)?怪兽特殊召唤之际
        → ON_SPECIAL_SUMMON_ATTEMPT
中文: 怪兽(把)?特殊召唤之际
        → ON_SPECIAL_SUMMON_ATTEMPT
# === 泛用召唤之际（全三态，补设计2026-08-15） ===
中文: 召唤·反转召唤·特殊召唤之际
        → ON_SUMMON_ATTEMPT
中文: 召唤·特殊召唤之际 / 召唤之际 / 反转召唤之际 / 灵摆召唤之际
        → ON_SUMMON_ATTEMPT

# === 召唤无效（NEGATE_SUMMON） ===
中文: 那次特殊召唤无效(，|。)那只怪兽破坏
        → NEGATE_SUMMON
中文: 那次特殊召唤无效(并|且)破坏
        → NEGATE_SUMMON
中文: 那次召唤无效(，|。)那只怪兽破坏
        → NEGATE_SUMMON（含通常召唤无效，价值同 NEGATE_SUMMON）

# === 超量素材相关触发 ===
中文: 作为超量素材被取除(的|之)场合 → ON_DETACHED_AS_XYZ_MATERIAL
中文: 超量素材的这张卡为让超量怪兽的效果发动而被取除的场合 → ON_DETACHED_AS_XYZ_MATERIAL
中文: 成为超量素材的场合 → ON_ATTACHED_AS_XYZ_MATERIAL
英文: detached.*(as|from).*Xyz Material → ON_DETACHED_AS_XYZ_MATERIAL
英文: becomes.*Xyz Material → ON_ATTACHED_AS_XYZ_MATERIAL
日文: エクシーズ素材として取り除かれた場合 → ON_DETACHED_AS_XYZ_MATERIAL
日文: エクシーズ素材になった場合 → ON_ATTACHED_AS_XYZ_MATERIAL

# === spell_speed 对方关键词检测（P16修复）===
# 若触发条件文本含"对方"且该事件天然发生在对方回合
# → 直接推演 spell_speed≥2
中文: 对方(特殊召唤|召唤|把怪兽|把卡|发动|进行)
        → 若匹配触发条件且触发事件为对方主动行为 → spell_speed=2
# 配合 ")?之际" 时自动判定 ON_SPECIAL_SUMMON_ATTEMPT + spell_speed=2

# === 手发起动效果 ===
中文: 从手卡特殊召唤(?!.*的场合)(?!.*时) → IGNITION_FROM_HAND 候选
      （需结合上下文：无"时/场合"触发词 + cost不含"把自己解放" → 确认）

# === 自肃时间窗口 ===
中文: 直到回合结束时 → TURN_END
中文: 这个回合 → THIS_TURN
中文: 只要这张卡在场上存在 → WHILE_ON_FIELD
中文: 这个效果的发动后 → POST_ACTIVATION
```

### 无视召唤条件
```
中文: 无视召唤条件
英文: ignoring (its|their) Summoning conditions
日文: 召喚条件を無視して
→ 对应 RIDER_IGNORE_SUMMON_COND，附着的 SPECIAL_SUMMON 原子价值 ×1.5
```

### 回到卡组最下方
```
中文: 回到卡组最下面|返回卡组最下方
→ 对应 SPIN_TO_BOTTOM (价值 1.9)
```

### 召唤无效（NEGATE_SUMMON）
```
中文: (那次|这个)特殊召唤无效.*破坏
        → NEGATE_SUMMON（价值 3.5，同 NEGATE_ACTIVATION_AND_DESTROY）
中文: (那次|这个)召唤无效.*破坏
        → NEGATE_SUMMON
```

### 封锁/封禁（LOCK / Floodgate）
```
中文: (不能|无法)(用|以)(抽卡|抽牌)以外.{0,10}(从卡组|从自己卡组).{0,10}(加入手卡|加手)
        → LOCK_SEARCH_DECK
中文: 双方不能用.{0,10}(从卡组|卡组).{0,10}(加入手卡|加手|检索)
        → LOCK_SEARCH_DECK (scope=BOTH_PLAYERS, symmetry_multiplier=0.80)
中文: 不能从卡组把卡加入手卡
        → LOCK_SEARCH_DECK
中文: 不能从卡组特殊召唤
        → LOCK_SS_FROM_DECK
中文: 不能从额外卡组特殊召唤
        → LOCK_SS_FROM_EXTRA
中文: 不能从墓地特殊召唤
        → LOCK_SS_FROM_GY
中文: 不能从卡组把卡送去墓地
        → LOCK_DECK_TO_GY (P31新增·GAP-1)
中文: 不能把怪兽特殊召唤
        → LOCK_NO_SS_AT_ALL（自肃型封锁，已归入 §4.3 自肃体系）

# 范围判定（symmetry_multiplier）
中文: 双方(不能|无法)      → scope = BOTH_PLAYERS → symmetry_multiplier = 0.80
中文: 对方(不能|无法)      → scope = OPPONENT_ONLY → symmetry_multiplier = 1.0
# 默认：若 PASSIVE 类型且效果文本含"只要这张卡在"→ 通常为 BOTH_PLAYERS
```

### 无效
```
中文: 无效
英文: negate
日文: 無効にする
```

### LP免伤（LP_DAMAGE_NEGATE）
```
中文: (那次)?战斗(发生的)?(对自己的)?(战斗)?伤害变成0  → LP_DAMAGE_NEGATE
中文: 自己受到的全部战斗伤害变成0  → LP_DAMAGE_NEGATE_ALL
中文: 对方怪兽的战斗发生的对自己的战斗伤害变成0  → LP_DAMAGE_NEGATE
中文: 这个回合，自己受到的全部伤害变成0  → LP_DAMAGE_NEGATE_ALL（含效果伤害保护，价值×1.5）
英文: battle damage.*becomes 0  → LP_DAMAGE_NEGATE
英文: all damage.*becomes 0  → LP_DAMAGE_NEGATE_ALL
日文: 戦闘ダメージが０になる  → LP_DAMAGE_NEGATE
```

### 伤害步骤子阶段
```
中文: 伤害计算时  → ON_DAMAGE_STEP_CALC（伤害步骤子阶段③，timing_window=0.15）
中文: 伤害步骤开始时  → ON_DAMAGE_STEP_START（伤害步骤子阶段①，timing_window=0.25）
中文: 伤害计算后  → ON_DAMAGE_STEP_AFTER（伤害步骤子阶段④，timing_window=0.20）
中文: 伤害步骤结束时  → ON_DAMAGE_STEP_END（伤害步骤子阶段⑤，timing_window=0.22）
中文: 伤害步骤（无子阶段指定）→ ON_DAMAGE_STEP（默认，timing_window=0.20）
# 子阶段提取优先级：先匹配最精确的子阶段文本，无匹配则回退到 ON_DAMAGE_STEP
```

### 发动次数限制
```
中文: 这个卡名的效果1回合只能使用1次
中文: 1回合1次
中文: 这个卡名.*效果1回合各能使用1次
中文: 决斗中只能使用1次
英文: once per turn
英文: hard once per turn
日文: このカード名の効果は１ターンに１度しか使用できない
```

### 抗性
```
# === 参数化保护提取（优先于离散枚举）===
# source_filter 提取
中文: 从额外卡组特殊召唤的(其他)?怪兽  → source_filter = EXTRA_DECK_MONSTER
中文: 从主卡组特殊召唤的(其他)?怪兽    → source_filter = MAIN_DECK_MONSTER
中文: 对方的(其他)?怪兽               → source_filter = OPPONENT_MONSTER
中文: 对方从额外卡组特殊召唤的(其他)?怪兽 → source_filter = OPPONENT_EXTRA_DECK_MONSTER
中文: (其他)?怪兽                     → source_filter = MONSTER
中文: 魔法卡                          → source_filter = SPELL
中文: 陷阱卡                          → source_filter = TRAP

# duration 提取
中文: 这个回合                   → duration = THIS_TURN
中文: 直到结束阶段|直到回合结束    → duration = UNTIL_END_PHASE
中文: 只要这张卡在场上(表侧表示)?存在 → duration = PERMANENT

# effect_type 提取
中文: 不受.*效果影响               → effect_type = ALL_EFFECTS
中文: 不受.*发动的效果影响          → effect_type = ACTIVATED_EFFECTS
中文: 不受.*怪兽发动的效果影响      → effect_type = MONSTER_ACTIVATED_EFFECTS

# === 离散抗性（回退兜底）===
中文: 不受.*影响
中文: 不会成为.*对象
中文: 不.*被.*破坏
中文: 不.*被.*战斗破坏
中文: 不.*被.*效果破坏
英文: unaffected by
英文: cannot be targeted
英文: cannot be destroyed
日文: 影響を受けない
日文: 対象にならない
日文: 破壊されない
```

### 自肃
```
中文: 不是.*不能特殊召唤
中文: 不能把怪兽特殊召唤
中文: 只能特殊召唤.*怪兽
中文: 这个回合.*不能.*召唤
英文: cannot Special Summon.*except
英文: cannot Summon
```

### 灵摆召唤专属自肃（P4修复）
```
中文: 不是.*不能灵摆召唤
        → LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE / LOCK_PENDULUM_SUMMON_ONLY_RACE / LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE
中文: 自己不是(风|光|暗|地|水|炎)属性怪兽不能灵摆召唤
        → LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE, 基准惩罚 0.8
```

### 使用方式限制（P3修复）
```
中文: 把这张卡作为(同调|融合|链接|超量)素材的场合，(不是|不能).*
        → USE_RESTRICTION
中文: 这张卡不能作为(同调|融合|链接|超量)素材
        → USE_RESTRICTION
```

### 触发条件附加约束（TriggerConstraint）
```
# 约束提取（在判定触发条件后，检查condition_text中的附加过滤）
中文: 和特殊召唤的怪兽进行战斗(的|时)伤害步骤开始时
        → 基础触发 ON_DAMAGE_STEP + trigger_constraint: OPPONENT_MONSTER_IS_SPECIAL_SUMMONED
中文: 自己基本分比对方(少|多)(的)?场合
        → 触发条件 + trigger_constraint: SELF_LP_LOWER
中文: 自己场上有[数字]只以上[种族]族怪兽的场合
        → 触发条件 + trigger_constraint: FIELD_CONDITION

# === BATTLE_OPPONENT_ATK_RANGE（P9修复）===
中文: (和|与).?攻击力(\d+)以上.+怪兽.*战斗.*(的|时)攻击宣言时
        → 基础触发 ON_ATTACK_DECLARED + trigger_constraint: BATTLE_OPPONENT_ATK_RANGE(min_atk=数字)
中文: (和|与).?攻击力(\d+)以下.+怪兽.*战斗
        → 基础触发 + trigger_constraint: BATTLE_OPPONENT_ATK_RANGE(max_atk=数字)
中文: (和|与).?攻击力(\d+).*的怪兽.*进行战斗
        → 若含"以上"→ min_atk=数字；若含"以下"→ max_atk=数字

# 回合约束（优先提取，在匹配 trigger_condition 之前剥离）
中文: ^对方回合的  → trigger_constraint: OPPONENT_TURN，剥离前缀后继续匹配
中文: ^自己回合的  → trigger_constraint: OWN_TURN，剥离前缀后继续匹配
中文: ^对方回合  → trigger_constraint: OPPONENT_TURN
中文: ^自己主要阶段(?!才能发动)  → trigger_constraint: OWN_TURN（若已归入 trigger_condition=ON_MAIN_PHASE 则不重复提取）
```

### 效果自身抗性（P5修复）
```
中文: 这个效果不会被无效化
        → Effect.is_negation_immune = True
英文: this effect cannot be negated
```

### 种族提取
```
中文: ([\u4e00-\u9fff]+)族       # 提取: 雷族/龙族/战士族/魔法师族/不死族 等
英文: ([A-Z][a-z]+(?:-Type)?)    # 提取: Dragon/Thunder/Warrior
日文: ([\u30a0-\u30ff]+)族        # 提取: ドラゴン族/雷族
```

### 属性提取
```
中文: ([光暗地水炎风神])属性      # 提取: 光/暗/地/水/炎/风/神
英文: (LIGHT|DARK|EARTH|WATER|FIRE|WIND|DIVINE)
日文: (光|闇|地|水|炎|風|神)属性
```

### 复合scope条件（种族·属性·等级 AND 组合 + OR 分割）
```
中文: ([^·\u30fb]+)·([^·\u30fb]+)·([^·\u30fb]+)怪兽  # 提取: 雷族/光属性/4星
      或逐项匹配 (\S+族)·(\S+属性)·(\S+怪兽)
拆分策略: 按 [·・] 分割后逐项匹配 scope 各子正则

# OR 语义分割
中文: (.+?)或者(.+?)  # 将文本按"或者"分割为多个候选，各自生成独立 ScopeGroup
                      # 例: "「A」或者「B」" → [ScopeGroup([A]), ScopeGroup([B])]

# 新增 scope 类型提取
中文: (魔法·陷阱卡|魔法卡|陷阱卡|怪兽卡)  # → CARD_TYPE
      提取: value = "SPELL/TRAP"（魔法·陷阱卡时）或 "SPELL"/"TRAP"/"MONSTER"
中文: (融合怪兽|同调怪兽|超量怪兽|链接怪兽|仪式怪兽|效果怪兽|通常怪兽)  # → MONSTER_CARD_TYPE
中文: (特殊召唤的怪兽|通常召唤的怪兽)  # → SUMMON_TYPE
      提取: value = "SPECIAL_SUMMONED" 或 "NORMAL_SUMMONED"
中文: (攻击表示|守备表示|里侧守备表示|表侧攻击表示|表侧守备表示)  # → BATTLE_POSITION
中文: (自己场上|对方场上)  # → CONTROL
      提取: value = "OWN" 或 "OPPONENT"

# 能力标签（ABILITY）提取
# 匹配调整/二重/灵魂/反转/卡通/同盟等怪兽能力标签
# 需排除假阳性："调整"可能出现在种族名之后（如"战士族调整"），需确认不是种族名的一部分
中文: (调整|二重|灵魂|反转|卡通|同盟)(?!族)  # → ABILITY
      提取: value = "TUNER"/"GEMINI"/"SPIRIT"/"FLIP"/"TOON"/"UNION"
# 排除规则：若匹配词紧接在"族"字后面（如"龙族调整"），确认是独立的能力标签
# 若匹配词独立出现（如"调整怪兽"），直接提取
中文: (?<=族)(调整|二重|灵魂|反转|卡通|同盟)  # 紧随"族"后的能力标签 → 确认为 ABILITY

# 字段卡 vs 字段怪兽 区分
中文: 「[^」]+」卡  # → ARCHETYPE_CARD（含怪兽+魔法+陷阱）
      需排除: 「[^」]+」卡组 / 「[^」]+」卡片（假阳性）
中文: 「[^」]+」怪兽  # → ARCHETYPE_MONSTER（仅怪兽）
```

### 超量素材叠放
```
中文: (把|将).{0,30}作为.{0,10}超量素材
中文: (在.{0,10}下面重叠|重叠在.{0,10}下面)
中文: (叠放|叠光)
英文: attach.*(as|to).*Xyz Material
日文: エクシーズ素材とする
```


### 表示形式变更
```
中文: (变成|变为|变更)(守备表示|攻击表示|里侧守备表示|表侧攻击表示|表侧守备表示)
中文: (攻击表示|守备表示)的怪兽(变成|变为)(守备表示|攻击表示)
中文: (全部|所有).*变成(守备表示|攻击表示)
英文: change.*to (Attack|Defense) Position
英文: change.*to face-down Defense Position
日文: (守備表示|攻撃表示)にする
日文: 裏側守備表示にする
```

### 超量素材取除（COST_DETACH_XYZ_MATERIAL）
```
中文: 把这张卡(\d+)个超量素材取除
→ 费用价值 -0.8/个，计入 §3.2.2 COST_DETACH_XYZ_MATERIAL

# === 代破效果（DESTROY_SUBSTITUTE）提取（P25增强·GAP-1修复）===
# 优先于 COST_DETACH 匹配——若语境是"作为代替"而非"才能发动"的cost
中文: (可以|能)(作为代替|代替)(把|将)这张卡(\d+)个超量素材取除 → DESTROY_SUBSTITUTE_DETACH
中文: (可以|能)(把|将)这张卡(\d+)个超量素材取除(作为代替|代替)     → DESTROY_SUBSTITUTE_DETACH
中文: (可以|能)(作为代替|代替)(把|将)这张卡送去墓地    → DESTROY_SUBSTITUTE_SEND_SELF
# P25扩展：匹配含来源位置描述的代破除外变体
中文: (可以|能)(作为代替|代替)(把|将)(手卡·墓地|手卡|墓地|场上|自己场上)的这张卡除外 → DESTROY_SUBSTITUTE_BANISH_SELF（提取 source_locations 从匹配组）
中文: (可以|能)(作为代替|代替)(把|将)这张卡除外        → DESTROY_SUBSTITUTE_BANISH_SELF（兼容旧格式，默认source_locations={FIELD}）

# 代破效果特殊处理：spell_speed强制=0，trigger_condition不按ON_DESTROYED处理，
# frequency=RESOURCE_BOUNDED，ICP使用destroy_substitute_score路径
# P25新增：source_locations 提取后存入代破原子，影响 value 乘数（手卡×1.30，墓地×0.90，场上×1.0）
```

### 自身送墓作为费用（COST_SEND_SELF_TO_GY）
```
中文: 把场上的这张卡送去墓地才能发动
        → COST_SEND_SELF_TO_GY（费用扣分 -2.5）
中文: 把场上的这张卡送去墓地.{0,10}才能发动
        → COST_SEND_SELF_TO_GY
英文: send this card (you control )?to the (GY|Graveyard); and if you do
        → COST_SEND_SELF_TO_GY
日文: フィールドのこのカードを墓地へ送って発動できる
        → COST_SEND_SELF_TO_GY
```

### 攻击力变化时间性区分（ATK_GAIN 永久/临时/在场持续）
```
# 临时性关键词（包含任一 → TEMPORARY）：
中文: 直到回合结束|直到结束阶段|直到这个回合的结束|这个回合内|这回合|本次战斗中|直到结束流程
英文: until the end of this turn|until the End Phase
日文: ターン終了時まで|エンドフェイズまで

# 无上述关键词 → 判定在场持续（WHILE_ON_FIELD）还是真正永久（PERMANENT）
# 在场持续（默认，绝大多数无时限ATK上升归此类）：
中文: (这张卡|那只怪兽)的攻击力上升(\d+).{0,5}$  # 后无时间限定词，且无"只要"永久标记 → WHILE_ON_FIELD
# 真正永久（极罕见，需显式永久标记）：
中文: 只要这张卡在场上(表侧表示)?存在.*攻击力上升
        → ATK_GAIN_PERMANENT
```

### 等级变化提取
```
# 自身等级变更
中文: (这张卡的)?(等级|星级)(变成|变为)(\d+)星
中文: (这张卡的)?(等级|星级)(上升|下降)(\d+)
英文: (this card's )?[Ll]evel becomes (\d+)
日文: (このカードの)?レベルは(\d+)になる

# 其他怪兽等级变更
中文: (选择|选).{0,10}(等级|星级)(变成|变为|上升|下降)(\d+)

# 等级变为任意值
中文: 等级变成(1~\d+的任意等级|任意等级)
→ 子类型：LEVEL_MODULATION

# 时间性区分（同ATK_GAIN规则）
# 含时间限制关键词 → LEVEL_CHANGE_SELF_UNTIL_END（价值×0.7）
```

### 属性赋予/变更提取
```
# 自身属性变更
中文: (这张卡的)?属性(也?)(变成|变为|当作|也当作|视为)([光暗地水炎风神])属性
中文: 这张卡(也?)(有|拥有).*属性
英文: (this card's )?[Aa]ttribute (also )?(becomes|is also treated as)

# 其他怪兽属性变更
中文: (选择|选).{0,10}属性(变成|变为)([光暗地水炎风神])属性

# 属性赋予全场
中文: (自己场上|场上)的怪兽(也?)当作([光暗地水炎风神])属性
→ 子类型：ATTRIBUTE_GRANT_ALL
```

### 种族赋予/变更提取
```
# 自身种族变更
中文: (这张卡的)?种族(也?)(变成|变为|当作|也当作|视为)([\u4e00-\u9fff]+)族
英文: (this card's )?[Tt]ype (also )?(becomes|is also treated as)

# 其他怪兽种族变更
中文: (选择|选).{0,10}种族(变成|变为)([\u4e00-\u9fff]+)族

# 种族赋予全场
中文: (自己场上|场上)的怪兽(也?)当作([\u4e00-\u9fff]+)族
→ 子类型：RACE_GRANT_ALL
```

### 控制权转移方向性区分（TAKE_CONTROL vs GIVE_CONTROL）
```
# 夺取对方怪兽（正收益）→ TAKE_CONTROL_FROM_OPPONENT
中文: (选择|选)对方场上.*得到(那个)?控制权
中文: 得到.*对方.*怪兽.*控制权
英文: take control of.*opponent.*monster

# 送怪兽给对方（战术性负面）→ GIVE_CONTROL_TO_OPPONENT
中文: (自己场上).{0,10}控制权移给对方
中文: 对方得到(这|那)张卡的控制权
中文: 控制权交给对方
英文: give control of.*to.*opponent
```

### 目标范围：自己/对方场上全部怪兽（SELF_ALL_MONSTERS / OPPONENT_ALL_MONSTERS）
```
# 自己场上全部怪兽
中文: 自己场上的全部怪兽|自己场上所有怪兽|自己场上的怪兽(全部|都)

# 对方场上全部怪兽
中文: 对方场上的全部怪兽|对方场上所有怪兽|对方场上的怪兽(全部|都)

# 自己场上全部卡（含魔陷）
中文: 自己场上的全部卡|自己场上所有卡
```

### 条件式起动效果（CONDITIONAL_IGNITION）
```
中文: 这张卡在(手卡|手牌).*存在.*才能发动
        → CONDITIONAL_IGNITION_FROM_HAND
中文: 这张卡在墓地.*存在.*才能发动
        → CONDITIONAL_IGNITION_FROM_GY
中文: 这张卡在手卡·墓地存在.*才能发动
        → CONDITIONAL_IGNITION_FROM_HAND_GY
中文: 这张卡在除外(状态)?.*存在.*才能发动
        → CONDITIONAL_IGNITION_FROM_BANISH
```

### 召唤规则（SUMMON_RULE）
```
中文: 这张卡用(融合|同调|超量|链接|仪式)召唤才能从额外卡组特殊召唤
        → SUMMON_RULE（融合/同调/超量/链接怪兽的固有出场规则）
中文: 这张卡不能通常召唤。必须用.*才能特殊召唤
        → SUMMON_RULE（替代出场路径不可用，仅指定方式）
中文: 这张卡不用(融合|同调|超量|链接)召唤不能特殊召唤
        → SUMMON_RULE
```

### 魔法/陷阱带条件发动（ON_ACTIVATION_CONDITIONAL）
```
# 适用于魔法/陷阱卡，非"自身在[区域]存在"模式
中文: (自己|对方)场上有[^的]*的场合才能发动
        → ON_ACTIVATION_CONDITIONAL
# 典型子模式:
中文: 自己场上有(\d+)星以上的([\u4e00-\u9fff]+)族怪兽存在的场合才能发动
        → 条件为等级+种族组合，在 4.3 COND 中单独扣分
```

### 正规召唤（FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON）（P9修复）
```
# 判定优先级高于普通 SPECIAL_SUMMON
# 融合召唤
中文: 融合召唤(?!.*无视召唤条件)
        → FUSION_SUMMON（正规融合召唤，source_location_multiplier = EXTRA_DECK_FORMAL = 1.2）
中文: 融合召唤.*无视召唤条件
        → SS_FROM_EXTRA_DECK + RIDER_IGNORE_SUMMON_COND（绕过手续，非正规）
# 同调召唤
中文: 同调召唤(?!.*无视召唤条件)
        → SYNCHRO_SUMMON（正规同调召唤）
# 超量召唤
中文: 超量召唤(?!.*无视召唤条件)
        → XYZ_SUMMON（正规超量召唤）
# 链接召唤
中文: 链接召唤(?!.*无视召唤条件)
        → LINK_SUMMON（正规链接召唤）

# 素材来源提取（从正规召唤效果文本中）
中文: (自己的|我方).*手卡.*场上.*素材.*融合召唤
        → material_sources: [{HAND, FIELD}]，消耗数量 = 默认2
中文: 手卡.*场上.*怪兽作为(融合|同调|链接)素材
        → material_sources: [{HAND, FIELD}]，消耗数量 = 默认2
中文: 场上.*怪兽作为(融合|同调|超量|链接)素材
        → material_sources: [{FIELD}]，消耗数量 = 默认1（超量常见）或默认2（融合常见）
```

### 关系性素材约束（RelationalConstraint）（P9修复）
```
# 相同种族
中文: 相同种族              → RELATION_SAME_RACE
# 属性不同
中文: 属性不同              → RELATION_DIFFERENT_ATTRIBUTE
# 属性相同
中文: 属性相同|相同属性       → RELATION_SAME_ATTRIBUTE
# 种族不同
中文: 种族不同              → RELATION_DIFFERENT_RACE
# 卡名不同（P22新增）
中文: 卡名不同的怪兽         → RELATION_DIFFERENT_NAME
# 等级相同
中文: 等级相同|相同等级       → RELATION_SAME_LEVEL
# 等级合计
中文: 等级合计(\d+)          → RELATION_LEVEL_SUM_EQ（value=数字）
中文: 等级合计(\d+)以上      → RELATION_LEVEL_SUM_GE（value=数字）
中文: 等级合计(\d+)以下      → RELATION_LEVEL_SUM_LE（value=数字）
```

### 字段提取说明

字段归属一律从 `strings.conf` 的 `!setname` 映射表查询，不再使用任何启发式方法。详见 §2.2。

### 链接区域/空间关系提取（P18修复·P22扩展）
```
# 所连接区（Link Zone）
中文: (作为)?这张卡所连接区(的(自己|对方)场上)?  → SPATIAL=LINKED_ZONE
中文: 这张卡的连接端                    → SPATIAL=LINK_ARROW_POINTS_TO
中文: (这张卡|此卡)的连接端的?           → SPATIAL=LINK_ARROW_POINTS_TO

# 同列/相邻
中文: (和|与)这张卡相同纵列              → SPATIAL=SAME_COLUMN
中文: 相邻(的)?区域                     → SPATIAL=ADJACENT_ZONE

# 特定怪兽区域
中文: (主要|主)怪兽(卡)?区域             → ZONE=MAIN_MONSTER_ZONE
中文: 额外怪兽(卡)?区域                  → ZONE=EXTRA_MONSTER_ZONE

# 互相连接状态检测（P22新增）
中文: 互相连接(状态)?的场合|互相连接(状态)?时|处于互相连接(状态)?
        → 状态条件：该链接怪兽与另一只链接怪兽的箭头互相指向
中文: 额外连接(状态)?的场合               → 状态条件：互连+联合状态（极稀有）

# 链接怪兽素材行剥离正则（P22新增·P28扩展）
# 核心正则：跳过可选前缀（种族/属性/字段/排除词/召唤方式/怪兽卡类型），定位到"怪兽N只"
中文: ^(?:[\u4e00-\u9fff]+族)?(?:[\u4e00-\u9fff]+属性)?(?:「[^」]+」)?
      (?:.{0,10}以外的)?(?:.{0,10}召唤的)?(?:卡名不同的)?(?:效果)?怪兽(\d+)只(以上)?
      → min_monsters=数字, 前缀提取race/attribute/archetype/extra_constraints
# 格式1-5（原有+P28扩展）:
中文: ^卡名不同的怪兽(\d+)只(以上)?          → min_monsters=数字, relational:[DIFFERENT_NAME]
中文: ^效果怪兽(\d+)只(以上)?              → min_monsters=数字, extra:["EFFECT_MONSTER_ONLY"]
中文: ^怪兽(\d+)只(以上)?                 → min_monsters=数字
中文: ^[\u4e00-\u9fff]+族怪兽(\d+)只(以上)?   → min_monsters=数字, race=种族（P28新增）
中文: ^「([^」]+)」怪兽(\d+)只(以上)?       → min_monsters=数字, archetype=字段（P28新增）
中文: ^[\u4e00-\u9fff]+属性怪兽(\d+)只(以上)? → min_monsters=数字, attribute=属性（P28新增）
中文: ^.{0,10}以外的怪兽(\d+)只(以上)?      → min_monsters=数字, extra:["排除条件"]（P28新增）
中文: ^包含「([^」]+)」怪兽的怪兽(\d+)只     → min_monsters=数字, at_least_one:ARCHETYPE(字段)
中文: ^包含调整的效果怪兽(\d+)只以上         → min_monsters=数字, at_least_one:ABILITY(TUNER)+EFFECT

# 融合素材行剥离正则（GAP-1修复·P28扩展）
# 模式A：「XX」怪兽＋...
中文: ^「([^」]+)」怪兽[＋+×](.+)          → 素材1=archetype, 素材2=复合约束
# 模式B：种族/属性/通常怪兽＋...（P28新增）
中文: ^(?:[\u4e00-\u9fff]+族(?:·[\u4e00-\u9fff]+属性)?(?:怪兽)?|通常怪兽|效果怪兽)[＋+×](.+) → 素材1=race/attribute/extra, 素材2=剩余

# 同调素材行剥离正则（P27新增·P28扩展）
# 核心正则：跳过可选前缀（种族/属性/字段/怪兽类型），定位到"调整"
中文: ^(?:[\u4e00-\u9fff]+族)?(?:[\u4e00-\u9fff]+属性)?(?:「[^」]+」)?(?:[\u4e00-\u9fff]+怪兽)?调整[＋+](.+)
      → tuner=1, 前缀提取race/attribute/archetype, 后段=素材约束
中文: ^调整[＋+](.+)\r?\n                   → tuner=1, 无前缀（P27原有）

# 超量素材行剥离正则（P28扩展）
# 核心正则：跳过可选前缀（属性/种族），定位到"N星[字段][通常]怪兽×M"
中文: ^(?:[\u4e00-\u9fff]+属性)?(?:[\u4e00-\u9fff]+族)?(\d+)星(?:「[^」]+」)?(?:通常)?怪兽×?(\d+)(以上)?
      → rank=等级, min_monsters=数量, 前缀提取attribute/race, 中缀提取archetype/extra
中文: ^(\d+)星怪兽×?(\d+)(以上)?            → rank=等级, min_monsters=数量（无前缀·原有）
```

### "各"（EACH）AND 来源约束提取（P18修复）
```
# "各" 表示多来源 AND 关系（非 OR）
中文: 从.{0,30}各.{0,5}(把|将)          → source_locations_and = True
中文: 各把(\d+)只                        → source_locations_and = True
# 示例："从自己的手卡·卡组·墓地各把1只「科技属」怪兽特殊召唤"
# → source_locations = {HAND, DECK, GY}, source_locations_and = True
```

### 守备表示特召提取（P18修复）
```
# 特殊召唤时指定表示形式
中文: 守备表示特殊召唤                  → battle_position = FACEUP_DEFENSE
中文: 里侧守备表示特殊召唤               → battle_position = FACEDOWN_DEFENSE
中文: 攻击表示特殊召唤                  → battle_position = FACEUP_ATTACK
中文: 表侧守备表示特殊召唤               → battle_position = FACEUP_DEFENSE
```

### 取对象免疫精细化区分（P18修复）
```
# "不能作为对象" vs "不会成为对象"
中文: 不能把.{0,20}作为(效果)?的?对象     → TARGET_IMMUNE_CANNOT_BE_TARGETED (1.6)
中文: 不能选择.{0,20}作为(效果)?的?对象   → TARGET_IMMUNE_CANNOT_BE_TARGETED (1.6)
中文: 不会成为(效果)?的?对象              → TARGET_IMMUNE (1.5)
```


---


## 补充 8：P42 OCG规则书合规修正的完整代码 (AMBIG)

框架 P42 修正了 spell_speed 推演和 timing_word 处理。以下整合所有合规修正：

```python
def determine_spell_speed(effect: Effect, card: Card) -> int:
    """
    确定效果的法术速度（SS1/SS2/SS3）。
    严格遵守OCG规则书：怪兽诱发效果默认SS1，仅Quick Effect关键词赋予SS2。
    """
    
    # === 天然SS0（不进入连锁） ===
    if effect.trigger_condition in (
        "PASSIVE", "PASSIVE_SUBSTITUTE", "SUMMON_RULE",
        "AUTO_APPLY_ON_SUMMON", "PENDULUM_SCALE_PASSIVE",
        "USE_RESTRICTION", "USE_FACILITATION",
        "NAME_TREATED_AS_ARCHETYPE", "NAME_TREATED_AS_SPECIFIC_CARD"
    ):
        return 0
    
    # === 天然SS3（反击陷阱） ===
    if card.card_type == "TRAP" and card.trap_type == "COUNTER":
        return 3
    
    # === 天然SS2（速攻魔法、陷阱卡） ===
    if card.card_type == "SPELL" and card.spell_type == "QUICKPLAY":
        return 2
    if card.card_type == "TRAP":
        return 2
    
    # === Quick Effect关键词检测（怪兽效果→SS2） ===
    if card.card_type == "MONSTER":
        quick_effect_patterns = [
            r'对方回合也能发动',
            r'自己·对方回合',
            r'双方回合',
            r'任一方的回合',
            r'在自己或对方回合',
            r'自己·对方的(?:回合|主要阶段|战斗阶段|伤害步骤|结束阶段|准备阶段|抽卡阶段)',
        ]
        text = f"{effect.condition_text} {effect.effect_text}"
        for pattern in quick_effect_patterns:
            if re.search(pattern, text):
                return 2
    
    # === ON_SPECIAL_SUMMON_ATTEMPT（召唤无效窗口→SS2） ===
    if effect.trigger_condition == "ON_SPECIAL_SUMMON_ATTEMPT":
        return 2
    
    # === 对方关键词 + 对方主动事件 → SS2 ===
    if card.card_type == "MONSTER" and "对方" in effect.condition_text:
        opponent_event_patterns = [
            r'对方(特殊召唤|召唤|把怪兽|把卡|发动|进行|怪兽攻击)',
        ]
        for pattern in opponent_event_patterns:
            if re.search(pattern, effect.condition_text):
                return 2
    
    # === 默认SS1（怪兽诱发效果） ===
    return 1


def get_timing_word_multiplier(timing_word: str) -> float:
    """
    P42-CR-2修正：
    - IF（场合）：×1.0（不卡时点）
    - WHEN（时）：×0.85（可能miss timing）
    - AT_THE_MOMENT_OF（之际）：×1.0（不会miss timing，"之际"窗口窄度已由timing_window单独建模）
    """
    multipliers = {
        "IF": 1.0,
        "WHEN": 0.85,
        "AT_THE_MOMENT_OF": 1.0,
    }
    return multipliers.get(timing_word, 1.0)
```

---


## 补充 9：频率限制聚合实现 (AMBIG·澄清)

框架 §2.5 中描述：HARD_OPT_PER_EFFECT + RESOURCE_BOUNDED 取min，但未规定≥3个约束共存时的处理。以下为统一聚合函数：

```python
def aggregate_frequency_multiplier(effect: Effect, card: Card) -> float:
    """
    聚合所有频率约束，取最严格的（最低值）。
    约束来源优先级：
    1. 物理一次性（physical_one_time）：×1.0
    2. HARD_OPT_CARDNAME / HARD_OPT_PER_EFFECT：×1.0
    3. ONE_TIME_USE（魔陷天然）：×1.0
    4. RESOURCE_BOUNDED（素材/指示物限制）：resource_multiplier
    5. NO_RESTRICTION：×2.0（默认）
    
    核心规则：所有约束取min。
    """
    multipliers = []
    
    # 魔陷天然一次性
    if card.card_type in ("SPELL", "TRAP"):
        multipliers.append(1.0)
    
    # 文本频率声明
    freq_map = {
        "HARD_OPT_CARDNAME": 1.0,
        "HARD_OPT_CARDNAME_VARIANT_LAUNCH": 1.0,
        "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF": 1.0,
        "HARD_OPT_PER_EFFECT": 1.0,
        "CHOOSE_ONE_PER_TURN": 1.0,
        "ONE_TIME_USE": 1.0,
        "SOFT_OPT": 1.5,
        "NO_RESTRICTION": 2.0,
    }
    if effect.frequency_restriction in freq_map:
        multipliers.append(freq_map[effect.frequency_restriction])
    
    # RESOURCE_BOUNDED计算
    if effect.frequency_restriction == "RESOURCE_BOUNDED":
        resource_limit = calculate_resource_bound(effect, card)
        multipliers.append(resource_limit)
    
    # 物理一次性修正（P35/P36/P42-GAP-5）
    physical_one_time = check_physical_one_time(effect, card)
    if physical_one_time:
        multipliers.append(1.0)
    
    # NO_RESTRICTION特殊修正
    if effect.frequency_restriction == "NO_RESTRICTION":
        # SS_SELF类主动效果默认折扣×1.5（P24-G13）
        if has_ss_self_atom(effect) and card.card_type == "MONSTER":
            multipliers.append(1.5)
        # 墓地触发回收效果物理约束×1.5（P36）
        if is_grave_recovery_effect(effect):
            multipliers.append(1.5)
    
    if not multipliers:
        return 1.0
    
    return min(multipliers)


def check_physical_one_time(effect: Effect, card: Card) -> bool:
    """
    检查效果是否物理上等价于ONE_TIME_USE。
    """
    # P35白名单：自身召唤触发+自身约束
    physical_one_time_triggers = {
        "ON_SUMMON", "ON_NORMAL_SUMMON", "ON_XYZ_SUMMON", "ON_SYNCHRO_SUMMON",
        "ON_FUSION_SUMMON", "ON_LINK_SUMMON", "ON_RITUAL_SUMMON"
    }
    if effect.trigger_condition in physical_one_time_triggers:
        if "这张卡" in effect.condition_text:
            return True
    
    # P42-GAP-5：Spirit怪兽回手物理一次性
    if (card.is_spirit or card.inferred_spirit):
        if any(atom.type == "SELF_RETURN_TO_HAND" for atom in effect.atoms):
            return True
    
    return False
```

---


## 补充 10：template_regex_generator.py —— 模板表驱动的正则生成器 (P46-ARCH-1)

这是框架 P46 提出的架构性改造的核心实现。

```python
"""
template_regex_generator.py
从OCG标准措辞模板表自动生成正则表达式。
解决"30个版本累计344次修补"的根本架构缺陷。
"""

import re
from typing import Optional
from dataclasses import dataclass, field

@dataclass
class RegexTemplate:
    template_id: str
    category: str           # 如 "frequency", "choose_one", "cost", "rider"
    template: str            # 含占位符 {NAME}/{N}/{选择|选} 的模板
    known_variants: list[str] = field(default_factory=list)
    target_output: str       # 解析目标（如枚举值、数据结构）
    priority: str              # "高" / "中" / "低"

class RegexGenerator:
    """
    从模板表生成正则。
    使用方法：
        gen = RegexGenerator()
        gen.add_template(...)
        pattern = gen.generate("FREQ_LAUNCH_001", NAME="青眼白龙")
        match = pattern.search(text)
    """
    
    def __init__(self):
        self.templates: dict[str, RegexTemplate] = {}
        self._init_default_templates()
    
    def _init_default_templates(self):
        """加载框架§2.0中定义的所有模板"""
        defaults = [
            # 频率限制模板
            RegexTemplate("FREQ_LAUNCH_001", "frequency",
                r'「(?P<name>[^」]+)」在1回合只能发动1张',
                [], "HARD_OPT_CARDNAME_VARIANT_LAUNCH", "高"),
            RegexTemplate("FREQ_LAUNCH_002", "frequency",
                r'这个卡名的卡在1回合只能发动1张',
                [r'这张卡名的卡1回合只能发动1张'], 
                "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF", "高"),
            RegexTemplate("FREQ_CARDNAME_001", "frequency",
                r'这个卡名的效果1回合只能使用1次',
                [], "HARD_OPT_CARDNAME", "高"),
            RegexTemplate("FREQ_PER_EFFECT_001", "frequency",
                r'这个卡名的(?:[①②③④⑤])(?:[①②③④⑤])?效果1回合各能使用1次',
                [r'1回合可以各使用1次'], "HARD_OPT_PER_EFFECT", "高"),
            RegexTemplate("FREQ_CHOOSE_001", "frequency",
                r'1回合1次.{0,10}(?:以下效果|从以下).{0,10}(?:选择|选)(?P<n>\d+)个(?:发动|适用)',
                [], "CHOOSE_ONE_PER_TURN", "高"),
            
            # CHOOSE_ONE模板
            RegexTemplate("CHOOSE_001", "choose_one",
                r'从以下效果(?:选择|选)(?P<n>\d+)个(?:发动|适用)',
                [], "CHOOSE_ONE", "高"),
            RegexTemplate("CHOOSE_UPGRADE_001", "choose_one",
                r'(?P<cost>.{0,30})来发动的场合.{0,5}(?:可以选|选)(?:两方|(?P<n>\d+)方)适用',
                [], "ConditionalChoiceUpgrade", "中"),
            
            # 费用模板
            RegexTemplate("OPT_COST_001", "cost",
                r'这张卡也能(?:把自己|通过).{0,30}(?:解放|送去墓地|除外)来发动',
                [], "OptionalAlternativeActivationCost", "中"),
            
            # 自伤模板
            RegexTemplate("SELF_DAMAGE_001", "atom",
                r'自己受到(?P<damage>\d+)伤害',
                [r'自己受到(?P<damage>\d+)点伤害'], "SELF_LP_DAMAGE", "中"),
            
            # 攻击限制模板
            RegexTemplate("RIDER_DIRECT_001", "rider",
                r'(?:这个|此)效果特殊召唤的怪兽不能直接攻击',
                [], "RIDER_CANNOT_DIRECT_ATTACK", "中"),
            RegexTemplate("RIDER_ATTACK_001", "rider",
                r'(?:这个|此)效果特殊召唤的怪兽不能攻击(?!.*直接)',
                [], "RIDER_CANNOT_ATTACK", "中"),
            
            # bullet CHOOSE_ONE模板
            RegexTemplate("BULLET_CHOOSE_001", "bullet",
                r'\n●(?P<content>.+?)(?=\n●|\n(?:\d+[．.：:]|$))',
                [], "bullet_item", "高"),
        ]
        
        for tmpl in defaults:
            self.add_template(tmpl)
    
    def add_template(self, tmpl: RegexTemplate):
        self.templates[tmpl.template_id] = tmpl
    
    def generate(self, template_id: str, **kwargs) -> re.Pattern:
        """
        生成正则表达式。
        
        参数 kwargs 用于替换模板中的占位符：
        - NAME → 具体卡名
        - N → 数字
        
        返回预编译的正则对象。
        """
        if template_id not in self.templates:
            raise ValueError(f"Unknown template: {template_id}")
        
        tmpl = self.templates[template_id]
        pattern = tmpl.template
        
        # 替换占位符
        if "NAME" in kwargs:
            pattern = pattern.replace("{NAME}", re.escape(kwargs["NAME"]))
        if "N" in kwargs:
            pattern = pattern.replace("{N}", str(kwargs["N"]))
        
        # 默认占位符替换为通配模式（若未提供具体值）
        pattern = pattern.replace("{NAME}", r'(?P<name>[^」]+)')
        pattern = pattern.replace("{N}", r'(?P<n>\d+)')
        pattern = pattern.replace("{选择|选}", r'(?:选择|选)')
        
        return re.compile(pattern, re.DOTALL)
    
    def match_template(self, text: str, template_id: str) -> Optional[re.Match]:
        """尝试用指定模板匹配文本"""
        pattern = self.generate(template_id)
        return pattern.search(text)
    
    def match_category(self, text: str, category: str) -> Optional[tuple[str, re.Match]]:
        """在指定类别中搜索第一个匹配的模板"""
        for tid, tmpl in self.templates.items():
            if tmpl.category == category:
                match = self.match_template(text, tid)
                if match:
                    return (tid, match)
        return None
    
    def add_known_variant(self, template_id: str, variant_regex: str):
        """添加已知变体（框架迭代中发现的文本变体）"""
        if template_id in self.templates:
            self.templates[template_id].known_variants.append(variant_regex)
```

---


## 补充 17：魔法·陷阱卡的触发条件分类体系 (GAP)

### 17.1 问题

框架 §2.4 的触发条件体系完全从怪兽视角设计——IGNITION（主要阶段主动发动）、ON_SUMMON（召唤触发）、ON_DESTROYED（被破坏触发）等全部基于"怪兽在场→事件触发"模型。**魔法卡和陷阱卡没有召唤事件、没有离场触发（除少数例外），但框架未定义魔陷卡应如何分类。**

这导致解析器对大量魔陷卡返回 `UNKNOWN` 触发条件（审计显示 ~3,000 张卡），虽然效果原子被正确提取，但 timing_window 取回退值 0.50（UNKNOWN默认），而非正确的 1.0（主动发动）。

### 17.2 按卡片类型的触发条件继承规则

**规则：魔法·陷阱卡的触发条件不由文本推断，由其卡片类型自然决定。**

| 卡片类型 | 触发条件 | spell_speed | timing_window | 说明 |
|---------|----------|-------------|---------------|------|
| 通常魔法 (NORMAL SPELL) | `IGNITION` | 1 | 1.0 | 仅己方主要阶段从手卡主动发动 |
| 速攻魔法 (QUICKPLAY SPELL) | `IGNITION` | 2 | 1.0 | 己方回合可手发/盖放后对方回合可发 |
| 仪式魔法 (RITUAL SPELL) | `IGNITION` | 1 | 1.0 | 发动仪式召唤，仅己方主要阶段 |
| 通常陷阱 (NORMAL TRAP) | `IGNITION` | 2 | 1.0 | 盖放后下回合起可发（对方回合也可） |
| 永续陷阱 (CONTINUOUS TRAP) | `PASSIVE` + `IGNITION` | 2 | 1.0 | 持续效果为PASSIVE，起动效果为IGNITION |
| 反击陷阱 (COUNTER TRAP) | `IGNITION` | 3 | 1.0 | 最高 spell_speed，响应对方发动后连锁 |
| 永续魔法 (CONTINUOUS SPELL) | `PASSIVE` + `IGNITION` | 1 | 1.0 | 同永续陷阱，spell_speed=1 |
| 装备魔法 (EQUIP SPELL) | `IGNITION` | 1 | 1.0 | 发动时选目标，装备后PASSIVE增益 |
| 场地魔法 (FIELD SPELL) | `PASSIVE` + `IGNITION` | 1 | 1.0 | 场地持续效果+可能有的起动效果 |

**关键例外：**
- 部分永续陷阱有"卡的发动时的效果处理"（如"这张卡的发动时，可以..."），这在OCG中属于卡的发动时适用的效果，不是独立的效果编号。框架中应作为该卡 `IGNITION` 效果的 atom 提取，不创建独立的 ON_ACTIVATION 效果。
- 部分永续魔法/陷阱有被动触发式效果（如"1回合1次，自己把魔法卡发动的场合才能发动"），此时触发条件不从卡片类型继承，而按正常的ON_*流程判定。
- 部分陷阱卡（如"强制脱出装置"）无触发条件——它们是"free chain"陷阱，可在任意时机发动。此类卡的触发条件 = `IGNITION`（主动选择时机发动），spell_speed=2。

### 17.3 判定流程

```
对于 card_type ∈ {SPELL, TRAP}：
1. 先检查文本是否含明确的ON_*触发条件（如"对方把怪兽特殊召唤的场合才能发动"）
   → 若有，按正常ON_*流程判定（不继承卡片类型默认）
2. 若文本含持续效果关键词（"只要这张卡在场上存在" + 无"发动"关键词）
   → 该部分为 PASSIVE
3. 若文本含"才能发动" 且无ON_*匹配
   → IGNITION（spell_speed由卡片类型决定：陷阱=2, 速攻魔法=2, 其他=1）
4. 若以上均不匹配
   → IGNITION（默认：魔法陷阱是主动发动的卡）
```

### 17.4 对ICP计分的影响

魔陷卡使用卡片类型默认触发条件后：
- timing_window 从 0.50（UNKNOWN）修正为 1.0（IGNITION）→ ICP贡献翻倍
- spell_speed 从文本推断改为卡片类型决定 → 更准确
- EFFECTIVENESS（§5）中的"发动时机灵活度"正确反映：速攻魔法(SS2) > 通常魔法(SS1); 反击陷阱(SS3) > 通常陷阱(SS2)

---


## 补充 18：原子提取简化措辞模式 (GAP)

### 18.1 问题

框架 §3.2.1 定义的原子提取正则基于"完整OCG标准措辞"，如 `从卡组.{0,15}加入手卡` 要求明确写出"从卡组"。但实际文本中存在大量简化措辞：
- "那张卡破坏" → 无来源限定、无scope的bare destruction
- "加入手卡" → 未写明"从卡组"（上下文隐含）
- "特殊召唤" → 未写明来源区域
- "回到卡组" → 无"对方/自己"限定

审计显示 ~2,754 张卡存在"0原子但文本含效果关键词"的问题，核心原因是原子提取正则对简化措辞覆盖不足。

### 18.2 补充的原子提取模式

在现有 `extract_atoms` 流程末尾，新增回退模式（仅在前述精确模式均未匹配时生效）：

```python
# === 回退：简化措辞原子提取（仅当精确模式未命中时） ===

# BARE_DESTROY: "(那张/那些/这些)卡破坏" + 无明确来源
if not any(a.type == 'DESTROY' for a in atoms):
    if re.search(r'(?:那张|那些|这些|场上的|对方场上|自己场上).{0,10}破坏', text):
        atoms.append(AtomEffect(type='DESTROY', base_value=1.8,  # 略低，因无scope = 泛用
                                scopes_groups=[]))

# BARE_SEARCH: "加入手卡" 无"从卡组"前缀
if not any(a.type and a.type.startswith('SEARCH') for a in atoms):
    if re.search(r'(?:加入手卡|加入到手卡)', text) and '从卡组' not in text:
        # 不标注source_location（上下文决定），base_value略低
        atoms.append(AtomEffect(type='SEARCH_ANY_CARD', base_value=1.2))

# BARE_SS: "特殊召唤" 无来源区域
if not any(a.type and (a.type.startswith('SS_') or 'SUMMON' in a.type) for a in atoms):
    if '特殊召唤' in text and not re.search(r'从(?:卡组|手卡|墓地|除外|额外卡组)', text):
        atoms.append(AtomEffect(type='SS_UNSPECIFIED', base_value=1.0,
                                source_locations={'UNKNOWN'}))

# BARE_SPIN: "回到卡组" 无明确对方/自己
if not any(a.type == 'SPIN' for a in atoms):
    if re.search(r'(?:回到|返回)卡组', text):
        atoms.append(AtomEffect(type='SPIN', base_value=1.5))  # 泛用回卡组

# BARE_BOUNCE: "回到手卡" + 对方
if not any(a.type == 'BOUNCE' for a in atoms):
    if re.search(r'(?:回到|返回).{0,5}手卡', text) and '对方' in text:
        atoms.append(AtomEffect(type='BOUNCE', base_value=1.3))

# BARE_MILL: "送去墓地" 从卡组 无"对方"上下文
if not any(a.type == 'MILL_DECK_TOP' for a in atoms):
    if re.search(r'从卡组.{0,15}(?:送去墓地|送入墓地)', text):
        atoms.append(AtomEffect(type='MILL_DECK_TOP', base_value=0.6))
```

### 18.3 简化措辞原子的base_value调整

简化措辞的原子因缺少scope/来源限定，base_value应在原完整措辞的60~85%之间：

| 原子类型 | 完整措辞base_value | 简化措辞base_value | 折扣原因 |
|---------|-------------------|-------------------|---------|
| DESTROY | 2.0 | 1.8 | 无scope限定 → 泛用但质量略低 |
| SEARCH | 1.5~1.6 | 1.2 | 无来源标注 → 不支持source_location bonus |
| SS_UNSPECIFIED | N/A (新) | 1.0 | 无来源 = 最低价值（通常是对手场上SS） |
| SPIN | 1.8 | 1.5 | 无"对方/自己"区分 |
| BOUNCE | 1.5 | 1.3 | 同上 |

---


## 补充 19：PASSIVE上下文下的NEGATE原子提取排除规则 (GAP)

### 19.1 问题

框架 §3.2.1 G 定义了 NEGATE 原子（NEGATE_EFFECT_UNTIL_END、NEGATE_EFFECT、NEGATE_EFFECT_WHILE_FIELD、NEGATE_EFFECT_AND_DESTROY 等；2026-08-16 按康/擦语义拆分命名），但未区分"主动无效"（对方发动效果→连锁无效）和"永续阻止"（只要这张卡在场上存在，对方不能发动XX）。

在 PASSIVE 或 PASSIVE_SUBSTITUTE 触发条件下，文本中的"不能发动"、"效果无效"等关键词表示的是**持续预防**（永续效果/永续类效果），不是**反应式无效**（进入连锁的无效效果）。但当前代码将两类均提取为 NEGATE 原子，导致 ~131 张卡的 PASSIVE 效果被错误赋予 NEGATE 价值。

### 19.2 判定规则

**规则：若 Effect 的 trigger_condition ∈ {PASSIVE, PASSIVE_SUBSTITUTE, PENDULUM_SCALE_PASSIVE}，则不应提取 NEGATE 类原子。**

理由：
- PASSIVE效果是"只要这张卡在场上存在，[效果]"——这是持续适用的规则，对方无法以"发动卡/效果"的方式应对（只能以"先去除C再发动"的方式绕过）
- NEGATE 原子的价值来自"反应窗口"（对方发动→我连锁无效）——PASSIVE没有这个窗口
- PASSIVE的"不能"效果应通过 LOCK 原子建模（如 LOCK_ACTIVATE_SPELL、LOCK_ACTIVATE_TRAP），它反映的是持续封锁价值，而非一次性的无效+破坏价值

### 19.3 例外

以下情况即使在 PASSIVE 上下文中也应提取 NEGATE：
- 文本明确描述一次性的无效：如"1回合1次，对方把怪兽的效果发动时才能发动。那个发动无效并破坏。"——此效果虽在 PASSIVE 卡上，但有独立的 ON_OTHER_CARD_ACTIVATE 触发（不是PASSIVE的一部分），会在独立的 Effect 对象中被正确解析。

### 19.4 代码实现

```python
def _extract_negate(atoms, text, card, trigger_condition):
    # 补充19：PASSIVE上下文不提取NEGATE
    if trigger_condition in (T.PASSIVE, T.PASSIVE_SUBSTITUTE, T.PENDULUM_SCALE_PASSIVE):
        return
    # ... 原有NEGATE提取逻辑 ...
```

---


## 补充 20：ON_ACTIVATION_CONDITIONAL 扩展——非场上条件的魔陷发动 (GAP)

### 20.1 问题

框架 §2.4 定义 `ON_ACTIVATION_CONDITIONAL` 为"自己/对方场上有[条件]的场合才能发动"，触发条件仅限于**场上条件**。但实际存在大量非场上条件的魔陷发动限制：
- LP条件："自己基本分比对方少的场合才能发动"
- 手卡条件："自己手卡是0张的场合才能发动"
- 墓地条件："自己墓地有[XX]存在的场合才能发动"
- 除外条件："自己的除外状态的卡有3张以上的场合才能发动"
- 卡组条件："自己卡组的卡在5张以下的场合才能发动"
- 回合条件："这个卡名的卡在1回合只能发动1张"（频率限制，非发动条件）

这些条件被代码捕获为 TriggerConstraint（SELF_LP_LOWER、GY_HAS_ARCHETYPE_CARDTYPE、HAND_EMPTY、BANISH_COUNT、DECK_COUNT），但触发条件仍按补充17 归类为 **IGNITION**——非场上条件不判 `ON_ACTIVATION_CONDITIONAL`。**Phase B 裁决（补充17 vs 补充20）**：补充20 的"将 ON_ACTIVATION_CONDITIONAL 覆盖范围扩展为任意游戏状态条件"设计**未在代码落地**（`rules_ignition.py` 规则12 仅当命中场上条件正则才判 ON_ACTIVATION_CONDITIONAL）；落地的是本节下表的 TriggerConstraint 映射。非场上条件的"的场合才能发动"不改变触发条件枚举。

### 20.2 扩展定义

`ON_ACTIVATION_CONDITIONAL` 仅覆盖**场上条件**（§2.4.1.8、补充17 §17.3）；非场上条件不扩展其覆盖范围（Phase B 定案：代码 `rules_ignition.py` 规则12 仅场上条件正则命中）。下表为各类条件的 **TriggerConstraint 映射**（代码已实现）：条件仅贡献约束折扣，不改变触发条件枚举（非场上→IGNITION）。

| 条件类型 | 示例文本 | TriggerConstraint 映射 |
|---------|---------|----------------------|
| 场上条件 | "自己场上有「XX」存在的场合才能发动" | FIELD_CONDITION |
| LP条件 | "自己基本分比对方少的场合才能发动" | SELF_LP_LOWER |
| 墓地条件 | "自己墓地有「XX」仪式魔法卡存在的场合才能发动" | GY_HAS_ARCHETYPE_CARDTYPE |
| 手卡条件 | "自己手卡是0张的场合才能发动" | (新增) HAND_EMPTY |
| 除外条件 | "自己的除外状态的卡有3张以上的场合才能发动" | (新增) BANISH_COUNT |
| 卡组条件 | "自己卡组的卡在5张以下的场合才能发动" | (新增) DECK_COUNT |

### 20.3 判定流程

```
对于 card_type ∈ {SPELL, TRAP}：
1. 若文本含"才能发动"且含"的场合"模式 → 检查条件类型：
   a. 含场上描述（"场上"+"存在"） → ON_ACTIVATION_CONDITIONAL + FIELD_CONDITION constraint
   b. 非场上条件（LP/手卡/墓地/除外/卡组/回合） → 触发条件枚举仍为 IGNITION
      （补充17 §17.3 步骤3），仅附加对应 TriggerConstraint 折扣（见 20.2 表）
2. 若无"的场合"但含"才能发动" → IGNITION（无条件发动）
```

### 20.4 timing_window 影响

IGNITION 与 `ON_ACTIVATION_CONDITIONAL` 的 timing_window 均为 1.0（发动时机可控，见 `timing.py` 基础表）。发动条件的代价通过 TriggerConstraint 提供额外折扣：
- FIELD_CONDITION ×0.85
- SELF_LP_LOWER ×0.80
- GY_HAS_ARCHETYPE_CARDTYPE ×0.70
- HAND_EMPTY ×0.75
- BANISH_COUNT ×0.70
- DECK_COUNT ×0.85

多个条件同时存在的复合折扣 = min(各条件乘数)。

---


## 补充 21：`is_negate` 判定规则细化——独立去除句不应被误判 (GAP)

### 21.1 问题

框架 §3.2.1 定义了 `is_negate` 标志用于阻止从否定效果（"那个效果无效并破坏"）中错误提取 DESTROY/BANISH 等去除原子。但当前判定正则：

```python
is_negate = (
    bool(re.search(r'(?:那个|该|那些|对象).{0,10}(?:效果|发动|召唤).{0,10}(?:无效|破坏)', text)) or
    ...
)
```

对"那些卡破坏"（独立去除句，非否定语境）也返回 True——因为"那些"匹配第一组、"破坏"匹配最后一组，中间即使没有"效果|发动|召唤"也能通过 `.{0,10}` 短路匹配。

这导致所有含"那些"+"破坏"的独立去除效果（如废品破坏王、暗黑界的龙神等）的全部去除原子被跳过。审计显示约 **800+ 个怪兽效果**因此丢失 DESTROY/BANISH 原子。

### 21.2 修正规则

`is_negate` 应仅在以下两种")明确否定语义"模式下为 True：

**模式A：否认效果+破坏（否定对方的发动的卡）**
- "那个效果无效并破坏" → is_negate = True
- "那个发动无效并破坏" → is_negate = True
- "那次特殊召唤无效并破坏" → is_negate = True
- 关键："无效" 和 "破坏" 必须在同一句中，且"无效"在前

**模式B：不能对应发动（Anti-chain）**
- "不能对应这个效果的发动把魔法·陷阱·怪兽的效果发动" → is_negate = True
- 关键："不能对应" + 发动

**以下模式不应设为 is_negate：**
- "那些卡破坏" — 独立去除句，无"无效"上下文
- "那张卡除外" — 同上
- "选对方场上1张卡破坏" — 明确的非否定去除
- "这张卡被破坏时" — 触发条件描述，非否定语义

### 21.3 修正后的判定正则

```python
def _is_negate_context(text: str) -> bool:
    """判定文本是否处于否定语义上下文（应阻止去除原子提取）"""
    # 模式A：无效+破坏在同一个语义单元中
    if re.search(r'(?:那个|该|那次).{0,5}(?:效果|发动|召唤).{0,5}无效', text):
        if re.search(r'破坏', text):
            return True
    if re.search(r'(?:无效|不能发动).{0,10}(?:那个|该|那次)', text):
        return True
    # 模式B：Anti-chain
    if re.search(r'不能对应.{0,10}发动', text):
        return True
    return False
```

### 21.4 对评分的影响

修正后，~800个被误跳过的去除原子将被正确提取，对应卡的 DESTROY/BANISH ICP 贡献恢复。

---


## 补充 22：旧卡非PSCT文本的触发条件回退规则 (GAP)

### 22.1 问题

框架 §2.4 的 IGNITION 判定以"才能发动"为核心关键词：

```
11. CONDITIONAL_IGNITION
   if '才能发动' in text:
       ...
       return T.IGNITION
```

但在第9期统一PSCT（效果文本规范）之前，大量旧卡使用非标准措辞：

| 旧卡措辞 | 标准PSCT对应 | 当前判定 |
|---------|------------|---------|
| "可以...发动" | "才能发动" | 漏判→UNKNOWN |
| "...场合，可以..." | "...的场合才能发动" | 漏判→UNKNOWN |
| "1回合1次，..." | "1回合1次，...才能发动" | 漏判→UNKNOWN |
| "自己的主要阶段时，..." | "自己主要阶段才能发动" | 漏判→UNKNOWN |
| 无触发词，直接描述效果 | IGNITION | 漏判→UNKNOWN |

这导致约 **800+ 张旧怪兽卡**的触发条件被误判为 UNKNOWN。

### 22.2 回退规则

**规则：若文本不含任何 ON_* 触发事件模式，但含主动发动语义关键词，则回退为 IGNITION。**

主动发动语义关键词（按优先级）：
1. `才能发动` — 标准PSCT（已在框架中覆盖）
2. `可以发动` — 旧卡变体（如"选择对方场上1只怪兽可以发动"）
3. `可以.{0,20}(?:特殊召唤|加入手卡|破坏|除外|送去墓地)` — 旧卡"可以+效果动词"模式
4. `1回合1次` — 频率限制暗示这是一个可主动发动的效果
5. `自己的主要阶段` — 明确的时机窗口，暗示主动发动
6. `发动。` — 句末发动声明（旧卡格式）

### 22.3 判定流程修正

在现有 `_detect_trigger` 的步骤11（IGNITION判定）中，扩展"才能发动"检查为：

```python
# 步骤11：扩展IGNITION判定
has_activation_marker = (
    '才能发动' in text or           # 标准PSCT
    '可以发动' in text or            # 旧卡变体
    bool(re.search(r'可以.{0,20}(?:特殊召唤|加入手卡|破坏|除外|送去墓地)', text)) or
    '1回合1次' in text or            # 频率限制暗示
    '自己的主要阶段' in text or       # 时机窗口暗示
    bool(re.search(r'发动[。]', text))  # 句末发动声明
)

if has_activation_marker and no_on_event_matched:
    # 进一步判断来源位置
    if re.search(r'(?:这张卡|此卡)在手卡.{0,10}墓地', text):
        return T.CONDITIONAL_IGNITION_FROM_HAND_GY
    if re.search(r'(?:这张卡|此卡)在手卡', text):
        return T.CONDITIONAL_IGNITION_FROM_HAND
    # ... 其他位置判断 ...
    return T.IGNITION
```

### 22.4 边界保护

为避免旧卡回退规则误覆盖真正的 ON_* 触发效果，需满足：
- 在回退到 IGNITION 之前，必须确保所有 ON_* 模式（步骤7-10）均未命中
- 若文本同时含"时"或"场合" + 明确的被动事件关键词（"被破坏"、"被送去墓地"等），ON_* 触发判定应优先于回退规则
- "可以发动"检测仅适用于"可以"作为助动词修饰"发动"的场合，不适用于"对手可以发动"等描述对方行为的场景

---


## 补充 23：SUMMON_RULE 召唤规则变体覆盖 (GAP)

### 23.1 问题

框架 §2.4.1.2 定义的 SUMMON_RULE 判定正则为：

```
"才能从额外卡组特殊召唤" 或 "不能通常召唤。必须用[方式]才能特殊召唤"
```

但实际 OCG 文本中存在多种召唤规则变体未被覆盖：

| 变体 | 示例 | 当前判定 |
|------|------|---------|
| "不用XX召唤不能特殊召唤" | 流天类星龙"不用同调召唤不能特殊召唤" | 漏判→UNKNOWN |
| "这张卡不能特殊召唤" | 炎狱死亡枪手"这张卡不能被特殊召唤" | 漏判→UNKNOWN |
| "只能通过XX来召唤" | "只能通过解放...来召唤" | 漏判→UNKNOWN |
| "这张卡用XX才能特殊召唤" | "这张卡用融合召唤才能特殊召唤" | 部分覆盖 |
| "必须用XX才能从额外卡组特殊召唤" | 标准PSCT | 已覆盖 |

### 23.2 补充的正则模式

```python
SUMMON_RULE_PATTERNS = [
    # 标准PSCT
    r'才能从额外卡组特殊召唤',
    r'不能通常召唤.{0,20}必须用',
    # 变体1：否定型召唤规则
    r'不用.{0,10}(?:召唤|特殊召唤).{0,5}不能(?:特殊召唤|召唤)',
    # 变体2：禁止特殊召唤声明
    r'(?:这张卡|此卡)不能(?:特殊召唤|被特殊召唤)',
    # 变体3：唯一召唤方式声明
    r'只能通过.{0,20}(?:来召唤|才能特殊召唤|来特殊召唤)',
    # 变体4：旧卡格式
    r'这张卡用.{0,10}才能(?:从.{0,10})?特殊召唤',
]
```

### 23.3 SUMMON_RULE 的处理（2026-08-11 Type1/Type2 拆分后）

补充23的变体识别正则现在按"召唤句是否含玩家动作"分流到两个触发（见 §2.4.1.2）：

**Type 1 SUMMON_RULE（无动作的纯方法限制）**——不是效果，不进入连锁、不需要发动声明：
- spell_speed = 0
- 不生成 row1 效果；仅作为 `CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD` 声明原子（ceffects[0]）存在
- ICP 计分中完全跳过
- 仅在 ISD（§4.1.2）中作为"禁止替代出场路径"约束依据

**Type 2 INHERENT_SUMMON（含动作的固有自召）**——不入连锁但本身是有效果价值的行为：
- spell_speed = 0
- 生成 row1 效果，`SS_*`/`SS_FROM_*` 原子正常提取计分
- ICP 计入 + 非连锁溢价 ×1.1（只能被"召唤无效"类拦截、不能被效果无效拦截）
- 出场条件可行性由 ISD（§4.1.1 P53-ARCH-9）建模

**判定分流**：变体1"不用XX召唤不能特殊召唤"（流天类星龙）→ Type 1；变体2"这张卡不能特殊召唤"→ Type 1（或 CANNOT_SPECIAL_SUMMON 声明）；变体3"只能通过XX来召唤"→ Type 1；变体4"这张卡用XX才能特殊召唤"→ Type 1；含动作的"把XX除外/解放/送去墓地的场合才能特殊召唤"→ Type 2 INHERENT_SUMMON。

---


## 补充 25：已有原子类型的提取正则扩展 (GAP)

### 25.1 问题

部分已有原子类型的提取正则过于严格，导致常见的措辞变体漏检。审计中识别出以下主要漏检模式：

| 已有原子 | 问题 | 漏检模式 | 影响 |
|---------|------|---------|------|
| `ATK_GAIN` | 只匹配 `攻击力[上升\|提升\|增加]` | 漏检 "攻击力...直到回合结束时上升" | ~187 |
| `DEF_GAIN` | 同上 | 漏检临时守备力变化 | ~30 |
| `BOUNCE` | 需 `回到持有者手卡` + `对方` | 漏检 "那只怪兽回到手卡" | ~109 |
| `LP_DAMAGE` | 需 `给予...\d+伤害` | 漏检 "给与对方...的伤害" | ~36 |
| `LP_RECOVER` | 需 `回复` + `基本分` | 漏检 "基本分回复" 语序 | ~5 |
| `PIERCING_DAMAGE` | 需 `贯穿` 关键词 | 漏检 "守备力超过...给与伤害" | ~22 |
| `DIRECT_ATTACK` | 需 完整措辞 | 漏检简化措辞 | ~10 |
| `TAKE_CONTROL` | 需 `得到...控制权` 顺序 | 已在补充18中双向匹配修复 | — |

### 25.2 扩展的正则

```python
# ATK_GAIN — 扩展：匹配临时变化（直到回合结束时/直到结束阶段时）
if re.search(r'(?:攻击力|ATK).{0,20}(?:上升|提升|增加|变成|变为)', text) or \
   re.search(r'(?:上升|提升|增加|变成).{0,20}(?:攻击力|ATK)', text):
    base = 0.25 if re.search(r'直到(?:回合|结束阶段)', text) else 0.38
    atoms.append(AtomEffect(type='ATK_GAIN', base_value=base))

# DEF_GAIN — 同上扩展
if re.search(r'(?:守备力|DEF).{0,20}(?:上升|提升|增加|变成|变为)', text) or \
   re.search(r'(?:上升|提升|增加|变成).{0,20}(?:守备力|DEF)', text):
    base = 0.20 if re.search(r'直到(?:回合|结束阶段)', text) else 0.30
    atoms.append(AtomEffect(type='DEF_GAIN', base_value=base))

# BOUNCE — 扩展：接受简化的"回到手卡"措辞（不需"持有者"）
if re.search(r'(?:那只|那些|这些|对方场上).{0,10}(?:回到|返回).{0,5}手卡', text):
    atoms.append(AtomEffect(type='BOUNCE', base_value=1.3))

# LP_DAMAGE — 扩展：接受无具体数值的伤害描述
if re.search(r'给与.*?(?:伤害|效果伤害)', text) and not any(a.type == 'LP_DAMAGE' for a in atoms):
    m = re.search(r'(\d+)', text)
    if m:
        atoms.append(AtomEffect(type='LP_DAMAGE', base_value=min(int(m.group(1)) / 1000 * 0.5, 2.0)))
    else:
        # 无具体数值 → 保守估计
        atoms.append(AtomEffect(type='LP_DAMAGE', base_value=0.8))

# LP_RECOVER — 扩展：双向语序
if (re.search(r'回复.*?基本分', text) or re.search(r'基本分.*?回复', text)):
    atoms.append(AtomEffect(type='LP_RECOVER', base_value=0.3))

# PIERCING_DAMAGE — 扩展：接受"超过...给与伤害"措辞
if re.search(r'贯穿', text) or re.search(r'(?:守备力|守备|防御).{0,10}(?:超过|大于|高于).{0,10}(?:给与|给予)', text):
    atoms.append(AtomEffect(type='PIERCING_DAMAGE', base_value=0.5))

# DIRECT_ATTACK — 扩展：接受简化措辞
if re.search(r'可以直接攻击', text) or re.search(r'直接攻击(?:对方)?(?:玩家)?', text):
    atoms.append(AtomEffect(type='DIRECT_ATTACK', base_value=0.3))
```

### 25.3 临时效果 vs 永久效果的 base_value 区分

临时ATK/DEF变化（"直到回合结束时"、"直到结束阶段时"）的 base_value 取永久效果的 ~65%：
- ATK_GAIN: 永久0.38 → 临时0.25
- DEF_GAIN: 永久0.30 → 临时0.20
- 理由：临时效果仅持续1回合，对方可以通过"等1回合再处理"规避

