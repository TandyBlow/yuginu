# ROUND13 报告：基于 Lua V2、对象约束、时间约束与真实引擎验证的自动战术发现

目标卡：魔女的一击（36458063）。分支：`experiment/circular-v2-solver`（基线提交 `abe5df3`）。
冻结清单：`experiments/circular_v2/r13_results/freeze.json`（25 个求解/引擎模块 SHA256、默认配置、种子 7、隔离扫描结果）。
真实引擎：仓库内 `native_duel.DuelSession` + ocgcore（V2 模式），全部结论以 `engine_verify.py` 的 L0–L6 级别记录。

## 一、对 15 个问题的直接回答

1. **为什么 R12 找到了相关卡却没有组成路线？** 直接原因是逐目标截断与排名，不是缺少候选。R12 d3 冻结配置复跑 162 条路线，`EVENT_CHAIN_NEGATED:opponent` 目标产生 2448 个排序选项，`max_options=24` 截掉 2424 个；`max_routes=120` 使每个目标只保留 3 个不同 provider 卡。青冰白夜龙 79473793 的 `transformed_provider(e1, transform=强制转移31036355)` 候选存在且 satisfied，最好排名第 25（kept 但不在前 3），强制转移变体排名第 521（未 kept）；神之宣告 41420027 最好排名第 29（kept 未入选）；光与暗之龙 47297616 无未验证谓词、排名第 7，进入 18 条路线；王家的神殿 29762407 只作为嵌套 provider 出现 108 次。除 B/C（预算/截断/排名）外，还有 A/D（`chain_info` 只留 slots 无自身/目标绑定，`event_reason` 被去重丢弃，无链级/时间变量）和 E（所有场景预置场上的卡/手牌只作为 base 假设）。完整记录见 `r13_results/r12_diagnosis.json`（527KB，含每卡 V2 语义、候选打分、10 组消融）。
2. **对象绑定是什么，为什么必须？** 求解器用变量把跨步骤的同一对象绑在一起：同一变量解析到同一张卡，并在控制权转移步骤更新 `side_of` 归属（我方→对方）。D 路线里 紫炎的间者 的目标变量与之后对方连锁发动的 死灵骑士是同一变量/同一张卡（测试断言 `target[0].card == 78700060`），法皇/召唤僧等发动者是另一个变量；若没有对象绑定，就无法表达“把我方的死灵骑士送给对方，让对方用它无效我方怪兽效果”这一因果链。R12 的 `chain_info` 只留 `slots=[CHAININFO_TARGET_CARDS]`、无目标身份，月之书/青冰的对象关系也没有落到变量上。
3. **时间约束的独立作用？** 有可量化作用：关闭时间约束（`ignore_time_constraints=True`，允许陷阱盖放当回合发动、取消每回合通常召唤分配）后仍产出 6 条抽象计划，但全部把魔女的一击安排为“第 1 回合盖放并第 1 回合发动”，引擎 0/6 通过（`planned_idle_action_unavailable`，真实规则要到第 2 回合才可发动）；启用时间约束时同配置 6 条计划中 5/6 通过引擎 L5+，经 CEGAR 后选定路线 L6。盖放→可发动的跨回合边、同回合通常召唤槽、触发所在回合都是求解约束。
4. **是否自动重新发现已知战术？** 是，至少两条类已知组合：R13 在 B 组（定向初始状态由求解器自行生成具体卡，无手写路线）e1 扫 80 条计划，通过 12 条含 神之宣告 41420027 的路线，其中一条真实引擎 L6 重放：手卡 [魔女的一击, 炼装勇士·银鸟 7868571]，对方魔陷区盖放 神之宣告，第1回合盖放魔女，第2回合通常召唤银鸟→神之宣告无效召唤→魔女 e1 发动并破坏对方 5 张手卡（`known_rediscovery.json`）。另有 6/6 条 `反冲 43340443` 同型路线 L6。R12 S2 的青冰/强制转移具体变体在本轮冻结预算内未出现（provider 顺序上 死灵骑士 的激活者变体先耗尽预算；见未解决问题）。
5. **有没有发现以前没给过的新战术？** 有：D 组（双方空场、双方都未预置场上卡）4 张手牌路线——紫炎的间者把 死灵骑士 送给对方，通常召唤 召唤僧/电子暗黑龙骨/秘仪之力5-法皇 等触发怪兽效果，对方场上的 死灵骑士 强制解放自身无效该怪兽效果，产生 `EVENT_CHAIN_NEGATED(opponent)`，我方盖放的 魔女的一击 e3 发动并破坏对方全部手卡；选定路线真实引擎 L0–L6 全部通过（见第四节）。替代激活者 3019642、3376703 也各有 L6 验证。
6. **双方空场下能否不靠预置把对方怪兽造出来？** 能造出“对方场上的怪兽”：用我方手牌的 紫炎的间者 把我方通常召唤的 死灵骑士 控制权转给对方，无需对方原有怪兽。但仍不是零对方资源：魔女的一击 e3 要求对方 HAND/ONFIELD 存在卡；本路线使用 `opponent_initial_hand=5` 的通用起手假设作为破坏对象（`opp_hand_sensitivity.json`：`opp_hand=0` 在冻结预算内 0 方案；1/2/3/5 各 4 方案，并记录 `opponent_initial_hand_N` 假设）。所以是“双方空场 + 对方 5 张通用手牌”，不是对方全空无资源；让对方场上有怪兽也可由我方送过去，但当前实现仍要至少 1 张对方手牌或场上卡满足 e3。
7. **需要对方场上有怪兽/对方资源吗？** 不需要对方场上有怪兽（D 组全程对方初始场空，怪兽来自我方转移）；需要对方至少有手牌/场上资源 ≥1（标准起手 5 张最自然），否则魔女的一击没有合法目标。对方卡组内容完全不参与（对方 40 张卡组仅为引擎要求填通用卡，求解器索引约束里没有引用对方卡组）。
8. **需要对方主动配合吗？** D 路线不需要。真实引擎记录中对方玩家全部 10 个 prompt 选项为 `no_chain` 或 `to_ep`，自愿动作 0 次；`死灵骑士` 的强制无效由引擎按脚本自动进入连锁（`chain_activate 78700060` controller=1），可选响应分支我方一律 `no_chain` 也成功。注意这不是“抗干扰”：对抗性对方策略下，对方在自己回合把 5 张手牌中的 雷击 盖放后发动 `activate:c12580477` 破坏我方 死灵骑士，第 2 回合我方 紫炎的间者 失去合法目标，路线失败（`failure_reason=planned_idle_action_unavailable`）。B 组的 反冲/神之宣告路线则需要对方主动发动陷阱（定向状态阶段）。
9. **最少初始手卡数？** D（双方空场）：4 张 = [魔女的一击, 死灵骑士, 紫炎的间者, 激活者]。`max_hand=1/2/3` 搜索正常结束（非预算耗尽）均 0 方案（`perf.json` completeness：节点 60/120/120）；`max_hand=4` 找到 4 条方案（节点 576），经 1 条 CEGAR 规则（拒绝错误触发假设）后 1 条通过 L6。放宽初始状态时：仅我方预置（B_our_only：魔女已盖、死灵骑士已在场）可降到 2 张手牌 [紫炎的间者, 激活者]；B 全部预置（魔女已盖 + 对方反冲已盖）只需 1 张手牌（可通常召唤怪兽）。
10. **能否从声明的合法初始手牌完整重放？** 能。选定 D 路线 L6：同一声明初始状态、seed=7，独立跑两次引擎，动作序列（label/player）、事件序列、最终快照全部一致（`replay_diff=null`）。计划 JSON 记录了初始手牌、卡组填充、额外卡组、初始怪兽/魔陷区、对方手卡数、每步动作、对象绑定、假设、来源 trace/provenance。
11. **实际获得什么资源增益？** 引擎前后快照：我方 4 张手牌全部进入我方墓地（魔女的一击、紫炎的间者、召唤僧、死灵骑士，死灵骑士是我方卡被送过去后解放，仍归我方墓地，只计一次），对方 5 张手卡全部进对方墓地；LP 双方 8000 不变。魔女的一击发动后事件归因：对方手/场→墓地 5 张。净卡数：对方损失 5，我方花费 4，+1 卡差；若对方只有 1 张手牌则净 -3，因此收益严格依赖对方资源量（5 张通用起手是常见开局，但非保证）。
12. **不发动魔女的一击能做什么？** 反事实 B（同初始手牌/状态，照常盖放并完成 紫炎转移→召唤僧→被死灵骑士无效，只在魔女发动提示选 `no_chain`）：我方墓地 3 张、魔陷区仍留盖放的魔女，对方手牌仍 5、墓地 0、被破坏 0；只实现“无效自己的怪兽效果”，无对方资源损失。反事实 C（初始手牌去掉魔女仅 [死灵骑士, 紫炎的间者, 召唤僧]）：同样结局，对方 5 张手牌无损。即没有魔女，这条线只是自耗资源。
13. **哪些配件有独立价值，哪些是专用砖？** 魔女的一击是收益核心；紫炎的间者、激活者、死灵骑士共同构成“制造对方无效事件”的专用组合：移除激活者 423585 后求解器自动找到替代者 电子暗黑龙骨 3019642、秘仪之力5-法皇 3376703 并真实引擎 L6（激活者槽位可替代，具有多个通用触发怪兽）；移除紫炎 7672244 后仍能找到 4 条 5 卡抽象替换（迷拟宝箱鬼·三头犬 23920796 + 强制转移 31036355 等），但真实引擎全部失败——CEGAR 依次学到 23920796 e1、80551022 e1 的错误触发假设，后续 57384901 陷阱路线也因引擎不提供发动而失败，冻结预算内无已验证替换；移除死灵骑士 78700060 后 0 方案。结论：激活者最通用（可替换），死灵骑士/紫炎目前是专用砖；死灵骑士本身单卡是有效果的无效系，是否“砖”取决于卡组是否本来需要它。
14. **能否迁移到其他目标卡？** 目前很有限。冻结求解器跑 20 张目标卡（9 张 R12 已知卡 + 斩机圆武 36521307/斩机超阶乘 87804365/耀圣之花诗 卢西娜 13597785 + 8 张留出卡）：20/20 成功抽取带激活事件的 V2 语义；5/20 生成抽象计划；只有 1/20（魔女的一击本身，L5 引擎验证）达到 L5+。神之宣告、斩机圆武、诅咒之棺、光来的奇迹的首条计划均停在 `precondition_step_not_executed`（假设了某个触发/伙伴效果在环境中自动发生，被引擎否决）。留出卡 0 张引擎验证。原因见第 15 条。
15. **距自动组卡还缺什么数学/工程？** ① 语义补全：触发条件上下文（如独法师“自身已在场且非自身召唤”被 V2 丢成 `EVENT_SUMMON_SUCCESS`）、受领条件/faceup/里侧限制、链级关系、对方可选/强制区分、限制类 prose（如“自己场上有怪兽不能召唤”）；② CEGAR 规则语言要覆盖“计划动作未被提供”（本轮只自动学了两类：错误触发假设、无效目标发动）及目标合法性/发动条件失败，并沉淀为可复用的结构化约束；③ 搜索效率与生成顺序：当前按 provider 顺序深度优先，一个高排名 provider 的激活者变体会填满计划名额/预算（青冰路线被挤后）；需要按“每 provider 首解”广度化、unsat 子目标缓存、更紧的节点预算记账；④ 资源/状态模型：副卡组/额外卡组、墓地/除外区、LP、一次/回合计、隐藏信息与对手干扰策略；⑤ 从单目标路线到卡组：候选池覆盖全卡池、价值评估（卡差/场面/条件概率）与真实引擎闭环、对抗与不确定性下的稳健性；⑥ 当前 CEGAR/引擎/求解没有独立的 unsat 证明，只能报告“预算内/给定候选集内”。

## 二、R12 诊断与消融摘要（详细见 r13_results/r12_diagnosis.json）

R12 冻结 d3 复跑：162 条路线，12863 次扩展，51.37s，RSS 963MB；截断：`event_providers` 59674、`max_options` 69647、`transforms` 26、`exists_providers` 858869、`selfloc_providers` 478805、`pruned_cycles` 88。含 79473793/41420027/31036355 的路线均为 0。

关键消融（配置 → 路线数 / 青冰 / 41420027 / 31036355 / 光暗龙 / 神殿，耗时，预算耗尽）：

- depth1_frozen → 162 / [0,0,0,18,54] / 0.2s / False
- depth2_frozen → 162 / [0,0,0,0,54] / 24.5s / False
- depth4_frozen_tl45 → 0 / 全 0 / 45.5s / True（时间耗尽，不能据此断言不存在）
- depth3_max_options64_keep16_combo32 → 0 / 全 0 / 45.3s / True
- depth2_no_pick_mr2000 → 4000 / [0,0,0,0,186] / 24.6s / False
- depth3_no_pick_mr2000 → 4000 / [0,0,537,537,2804] / 48.9s / False（取消逐目标 pick 后 31036355/光暗龙出现，青冰仍 0）
- depth3_max_transform0 → 162 / [0,0,0,0,108] / 24.8s / False
- depth3_max_transform300 → 108 / 全 0 / 45.3s / True
- depth3_max_providers500 → 54 / 全 0 / 45.3s / True
- depth3_rank_reverse → 0 / 全 0 / 45.3s / True

结论：逐目标截断/排名（B/C）是直接主因；A/D（对象/链/时间语义）与 E（预置状态）是更深层缺口，R13 正是针对这些实现的。

## 三、R13 求解器结构（冻结文件在 r13_results/freeze.json）

- `schema.py/schema_parts.py`：把 V2 effect JSON 归一化为 profile（事件、目标、exists、cost、chain_info、reason_types、provisions）；每个字段保留 span/rule 可回溯。
- `builders.py/builder_helpers.py`：部分计划、变量绑定、初始状态（手牌/双方场/墓地/额外）、时间轴（`turn`、`ns_by_turn`、`trap_set_turn`）、trace/provenance、预算。
- `reqs.py`：通用要求求解：同一 Lua 取对象调用（SelectTarget/IsExistingTarget）产生的 self/opponent 原子合并为 OR 组；否则 AND；存在/位置/对象绑定校验；cost 记录。
- `targets.py/targets_place.py/targets_ctrl.py`：手牌/场上/盖放/待一回合/王家神殿类 same-turn 陷阱使能/通用对方怪兽/控制权转移（control_change/control_swap）。
- `chain.py/events.py/util_lists.py`：逆推目标事件（如 EVENT_CHAIN_NEGATED）的提供者（V2 index `provs("event", ev)`），按卡类型放置、按 V2 reason 约束选择触发/连锁卡片，构造连锁、同回合触发、通常召唤槽；支持对象绑定与占用同一张卡。
- `planner.py`：目标效果准备→事件反向链→要求满足→目标发动步骤；按 rank_key 排序；`finalize.py/explain.py/naming.py` 输出机器/中文计划。
- `engine_spec.py/engine_policy.py/engine_policy_moves.py/engine_labels.py/engine_driver.py`：从计划初始状态构造真实 DuelSession spec，策略按计划匹配 SELECT_IDLECMD/SELECT_PLACE/SELECT_CARD/SELECT_CHAIN 等 prompt，支持对方 pass/any_choice/adversarial 模式。
- `engine_levels.py/engine_effect_check.py/engine_verify.py`：L0–L6 评估、资源变化校验、重放判定；记录动作/事件/快照/最终状态。
- `cegar.py`：规划→引擎验证→失败反例提炼作用域规则→重规划；规则按（目标卡、事件、provider 卡、effect、上下文）限定，不封卡 ID。
- `discover_tactic.py`：CLI（任意卡/效果/初始状态/预算/种子/引擎验证/CEGAR/JSON/断点续跑）。
- `diagnose_*.py`（诊断代理产出）：R12 轨迹、语义抽取、消融与报告；未改 r12 任何文件或冻结结果。

## 四、魔女的一击实验组 A–F 与真实引擎结果

### 4.1 选定 D 路线（双方空场；4 张手牌；L6）

初始：我方手卡 `[魔女的一击 36458063, 死灵骑士 78700060, 紫炎的间者 7672244, 召唤僧 423585]`；双方场上空；对方手卡 5 张通用起手；双方卡组填充通用卡（对方卡组不被求解器引用）。

- 第1回合：盖放 魔女的一击；通常召唤 死灵骑士。
- 第2回合：发动 紫炎的间者（目标=我方 死灵骑士），死灵骑士控制权转给对方；通常召唤 召唤僧；召唤僧触发效果；对方场上的 死灵骑士 强制解放自身，无效并破坏召唤僧（连锁后产生 `EVENT_CHAIN_NEGATED(opponent)`）；我方连锁发动盖放的 魔女的一击 e3，破坏对方全部手卡。

引擎记录（seed=7，重放两次一致）：`chain_activate 7672244` → `chain_activate 423585`、`chain_activate 78700060(controller=1)`、`chain_negated` → `chain_activate 36458063` → 5 次 `move 12580477: p1 hand→p1 grave` → 魔女进我方墓地。初始/最终计数：我方手 4→0、墓 0→4；对方手 5→0、墓 0→5、LP 均 8000。级别 L0–L6 全 true，失败原因 null；资源检查 `destroy opponent: opp_decrease hand=5, moved_out=5`。

CEGAR 过程：迭代0 排名第一计划用 独法师 263926（V2 把它标成 `EVENT_SUMMON_SUCCESS` 触发，但 Lua 实际条件要求“独法师已在场且别的怪兽召唤”，引擎未发动），L2 失败并学到 `own_summon_trigger(263926, e4)`；迭代1 重新规划得到 召唤僧 路线并通过 L6（pruned 8，迭代2规则数1）。

### 4.2 分组结果（r13_results/wuzhi_groups.json）

| 组 | 配置/结果 | 计划/引擎 |
|---|---|---|
| A 抽象可满足 | 允许 open/unverified/given/generic；nodes 401，candidates 294，propagations 176，cache_hits 16，1.81s | 4 条方案（e1）；top 与 B 相同，open=0/unverified=0 |
| B 定向初始状态（求解器生成具体卡） | e1，allow_our/opp_given；nodes 413，candidates 300，0.11s | 6/6 条 L6（手卡 1 张可召唤怪；魔女盖放给定；对方 反冲 盖放给定）；神之宣告需更宽扫描（80 计划中 12 条，L6） |
| B 仅我方给定 | e3；allow_our_given；nodes 1200，2.34s | 4 条（手牌 2：紫炎+激活者；魔女已盖、死灵骑士已在场给定）；首条因 独法师 L1 失败，替代激活者存在 |
| C 对方可有通用怪兽 | e3；allow_opp_generic_monster；nodes 1002，0.40s | 4 条；top 路线与 D 相同（未使用通用怪兽占位） |
| D 双方空场 | e3；CEGAR 2 轮；nodes 1002/轮，candidates 725，propagations 96，iter1 pruned 8，1.75s 总（含引擎重放） | 选定路线 L6；另有 5/6 原始计划 L5+（1 条因 独法师 停在 L1） |
| E 响应集合 | 见下 | 见下 |
| F 手牌压缩 | 见下 | 见下 |

E 组细节：
- E1 存在一种对方选择成功：pass 策略 L5+；`any_choice` 索引 0/1/2 三种选择全部同样 L5+（本路线对方无选择点）。
- E2 不需要对方主动配合：对方 10 个 prompt 均为 `no_chain`/`to_ep`，自愿动作 0；引擎自动强制连锁为 召唤僧(controller=0) 与 死灵骑士(controller=1)；紫炎是我方主动发动。
- E3 任意合法响应：对方无多选项；注意若对方“非主动但受迫”的引擎强制行为符合实际规则，则该结论也依赖 死灵骑士 脚本被引擎自动连锁的实现。
- 对抗性对方（held-out 类别，不是 E1–E3 定义的成功条件）：对方先盖放 5 张 雷击 再发动 `activate:c12580477:8:0:d0` 破坏我方 死灵骑士，我方第2回合无法发动紫炎 → `planned_idle_action_unavailable`，路线失败。即“不需要对方配合”≠“能抗对方主动干扰”。

F 组手牌压缩：
- D 双方空场：max_hand 1/2/3 → 0 方案且搜索正常结束（`budget_exhausted=False`，节点 60/120/120，0.014/0.045/0.114s）；max_hand 4 → 4 方案（节点 576，0.327s）；max_hand 5 → 4 方案（预算 2500 用尽）。首条抽象方案用 独法师（L1 失败），1 次 CEGAR 后 召唤僧 方案 L6。合理上限：手牌要求 ≤4，且在给定候选池与抽象约束下 ≤3 已穷尽。
- B_our_only：max_hand 1..4 均有方案（手牌 1 时可借给定 W/死灵/亚空间跳跃装置 3 张场上卡，属于放宽状态，不是 D 的手牌压缩）。
- 对方手牌敏感度（opp_hand_sensitivity.json）：opp_hand=0 → 0 方案（预算 2500 用尽）；1/2/3/5 → 各 4 方案，均带 `opponent_initial_hand_N` 假设。

## 五、资源账本与反事实（r13_results/counterfactual.json）

| 实验 | 初始差异 | 最终状态 | 关键结果 |
|---|---|---|---|
| A 完整路线 | 原 4 卡手牌 | 我方墓 4（36458063/78700060/7672244/423585），对方手 0 墓 5 | L6；魔女归因破坏 5 张（全部对方手牌） |
| B 同初始状态不发动魔女 | 同 A，魔女已盖但不发动 | 我方墓 3、魔女留场（szone 1）；对方手 5 墓 0 | L3；破坏 0；证明 5 张破坏全部归因魔女发动 |
| C 同初始状态无魔女卡的替代展开 | 手牌 [78700060,7672244,423585] | 我方墓 3；对方手 5 墓 0 | 无对方损失；反事实说明其余 3 卡自耗无收益 |
| D 移除组件后重规划（移除紫炎 7672244） | allow 重搜 | 4 条 5 卡抽象方案：23920796 + 强制转移 31036355 + 激活者 | 引擎全部失败（计划动作不可用）；CEGAR 学 23920796 e1、80551022 e1；iteration2 57384901 陷阱路线也失败，最终无已验证方案 |
| E1 替代激活者（禁 423585） | 重搜 | 4 方案：263926（L1 失败）、3019642、3376703 及另一条 | 3019642、3376703 各 L6（破坏 5） |
| E2 替代无效者（禁 78700060） | 重搜 | 0 方案 | 冻结预算内无替代 |

资源归因防重复：死灵骑士初始属我方，经紫炎转移后在对方场上发动并解放，事件 `from.player=1` 的解放移动回溯到其 original owner 我方，最终只出现在我方墓地一次（我方墓 4 张而非 5）；魔女破坏的 5 张只统计对方手牌→对方墓地。

## 六、通用性（r13_results/generality.json）

20 张目标卡：36458063 魔女的一击、78700060 死灵骑士、79473793 青冰白夜龙、47297616 光与暗之龙、41420027 神之宣告、31036355 强制转移、14087893 月之书、12580477 雷击、29762407 王家的神殿、36521307 斩机 圆武、87804365 斩机超阶乘、13597785 耀圣之花诗 卢西娜、8 张留出（2511 白银之城的狂时钟、96540 下拍、1804528 诅咒之棺、96012004 幸运机会！、44818 圣夜骑士团·奥比泰尔、365213 光来的奇迹、5861892 秘仪之力EX-光之支配者、17330916 娱乐伙伴 琴键猴）。

- 20/20 抽取到 active+event 的 V2 profile；
- 5/20 产生计划：魔女的一击（L5 资源变化，重放关闭）、神之宣告、斩机 圆武、诅咒之棺、光来的奇迹（均 L1，`precondition_step_not_executed`）；
- 15/20 `search_complete_no_plan`（空场初始状态/候选约束下无方案；注意 `max_providers=40/max_targeting=10/max_nodes=700` 的搜索上限，不代表全卡池不存在）；
- 回合制回归目标 斩机 圆武 找到两条 trigger e2/e3 抽象计划但引擎前置步骤未执行；斩机超阶乘、耀圣之花诗 卢西娜 在该配置下无方案；留出卡 0 张达到引擎验证。

## 七、性能、搜索统计与完整性（r13_results/perf.json）

| 方案 | 节点 | 候选 | 传播 | cache命中 | 计划/结果 | 首个解(s) | 总耗时(s) | 备注 |
|---|---|---|---|---|---|---|---|---|
| R12 d3 基线 | expansions 12863 | — | — | — | 162 路线，关键卡路线 0 | — | 51.37 | RSS 963MB；截断 max_options 69647/event_providers 59674 |
| R13 对象绑定+时间约束 | 1002 | 725 | 104 | 0 | 6 计划，5/6 L5+ | 0.403 | 0.407 | 完整 D 配置（1000 节点上限，exhausted=True） |
| R13 关闭时间约束 | 1002 | 680 | 104 | 0 | 6 计划，0/6 通过（全部第1回合盖放+发动） | 0.371 | 0.375 | 时间约束 ablation |
| R13 CEGAR | 1002×2 轮 | 725×2 | 96×2 | 0 | 迭代0 独法师 L1 失败→规则；迭代1 召唤僧 L6 | 0.616/0.444 | 1.75（含引擎重放） | pruned 8（iter1） |

候选域：EVENT_SUMMON_NEGATED 29 行/24 卡，EVENT_SPSUMMON_NEGATED 52 行/48 卡，EVENT_CHAIN_NEGATED 391 行/381 卡；召唤触发激活者 86 个，简易魔法 123 个，control_change 170 行，control_swap 22 行；这些选项的朴素笛卡尔积估计 23,660,592,384，而约束传播下 D 路线只探索约 1000 个节点/725 个候选。缓存命中在单目标内为 0（事件缓存命中需跨重复查询，A 组重复事件命中 16），无全局 unsat 缓存。

小规模穷举/完整性检查：
- D 目标 e3 `max_hand≤1/2/3`：0 方案，`budget_exhausted=False`（在配置的候选上限 `max_providers=60`、`max_targeting=12` 以及激活者/简易魔法列表内搜索正常结束；**不是**全卡池数学证明）。
- `max_hand=4`：4 方案，576 节点，正常结束。
- 预算对比：`max_nodes=20/200` 时 `budget_exhausted=True` 仍可产出 4 个解（节点计数是高层扩展数、检查点在部分循环边界，约 21/201），说明小预算得到的“0 方案”不能解释为不存在；所有报告都把 `budget_exhausted` 单独列出。
- 关于“全池不存在”：本报告不做全池否定证明；只陈述冻结配置、候选上限、节点/时间预算下的结果。

## 八、隔离、冻结与可复现

- 冻结：`r13_results/freeze.json` 记录 25 个核心求解/引擎模块 SHA256、字节行数、DEFAULT_CFG/分组配置、seed=7；冻结生成时间 2026-12-23，之后未改核心求解代码，所有最终结果用冻结代码重跑（r12_diagnosis.json 生成在前，独立于 r13 代码，未改动）。
- 隔离扫描：核心模块中检索已知卡号 36458063/78700060/7672244/423585/263926/79473793/47297616/65240384/14087893/31036355/41420027/29762407 以及 `verify_cases/verify_common/verify_scenarios/r12_results/engine_verification` 均 0 命中；测试 `test_solver_modules_have_no_card_hardcode_or_r12_route_imports` 固化该检查。已知卡号只出现在测试/实验脚本/fixture（如引擎 runner 的通用填充卡 12580477 雷击仅作为卡组/手牌填充物，不参与求解规则）。
- 披露：开发阶段我通过人工引擎试验和 R12 冻结结果了解过目标路线概念；冻结求解器通过通用 V2 索引、约束传播和引擎反馈 rediscover，输出随索引与预算变化；已知路线未作为求解器输入或剪枝白名单。

## 九、测试结果

- 新增 `experiments/circular_v2/tests/test_r13.py` 8 项：profile/OR 分组、Builder 初始状态映射、D 路线确定性与对象绑定、源码隔离扫描、D 路线真实引擎 L6、CEGAR 学习独法师规则、光与暗之龙 scoped 规则（不封卡）、B 组 e1 引擎验证；全通过。
- 全量 `pytest experiments/circular_v2/tests -q`：**163 passed in 92.06s**（原 155 项无回归 + 8 项新增）。

## 十、复现命令

```bash
python -m experiments.circular_v2.r13.freeze_manifest
python -m experiments.circular_v2.r13.experiments_wuzhi
python -m experiments.circular_v2.r13.experiments_counterfactual
python -m experiments.circular_v2.r13.experiments_generality
python -m experiments.circular_v2.r13.experiments_perf
python -m experiments.circular_v2.r13.experiments_opphand
python -m experiments.circular_v2.r13.experiments_known
python -m experiments.circular_v2.r13.diagnose_r12        # 约 7-8 分钟（R12 轨迹复跑/消融）
python -m experiments.circular_v2.r13.discover_tactic \
  --card 36458063 --effect e3 --state empty --max-hand 5 --max-turns 3 \
  --max-nodes 1000 --seed 7 --replay --cegar \
  --json-out experiments/circular_v2/r13_results/discover_36458063_cegar.json
python -m pytest experiments/circular_v2/tests/test_r13.py -q
python -m pytest experiments/circular_v2/tests -q
```

## 十一、未解决问题与诚实边界

- D 路线的“空场”是双方初始场空；仍需对方至少 1 张手牌/场上资源（用标准 5 手牌假设）；`opp_hand=0` 在冻结预算内无方案。
- 对方“无需主动配合”不等于抗干扰：对方 雷击 类去除可破坏 死灵骑士，路线失败。
- 青冰白夜龙/强制转移 S2 的具体 R12 已知卡组合在本轮预算内未自动重现（provider 生成顺序被 死灵骑士 的激活者变体占满；提高预算/广度优先策略是下一步）。
- 共享条件/计数/复杂嵌套（同一锁链多段选择、to_hand/discard 实际资源、回合计、墓地/除外、token、LP 代价真实扣减）仍多为简化假设；`open_conditions/unverified` 在非 A 组默认直接剪枝，可能漏解。
- CEGAR 自动规则仅覆盖两类失败（错误触发上下文、目标发动被无效）；计划动作未被提供、对象条件（faceup/里侧）、发动前置限制等失败目前只报告不完全学习；光与暗之龙规则按 (target_card, event, provider card, effect) 作用域记录、未全局封卡，但没有给出通用“持续无效能力会反噬目标发动”的一般化证明。
- 引擎 runner 是“按计划匹配 prompt”的解释器，能处理当前出现的 prompt 类型；遇到未覆盖的 prompt/复杂连锁选择会退回 raw[0]，可能产生非计划行为，报告用 `policy.failures/prompt_error` 暴露。
- 性能计数为高层扩展/Candidate/传播近似，不是每个约束检查的精确步数；无全局 unsat 缓存；内存峰值只记录进程 RSS（~36–300MB，随 Python/DB 缓存波动）。
- 通用性仅 1/20 目标卡引擎验证（冻结配置下），距离自动组卡还缺语义补全、CEGAR 规则泛化、全卡池状态/资源搜索及对抗评估。
