# Yuginu R7 实验报告：真实引擎路线回放、搜索失败诊断、自动规划与局部模板迁移

分支：`experiment/circular-v2-solver`  
基线提交：`41a5854`（`Add isolated player Lucina replay for first-divergence diagnostics`）  
原则：所有合法性判断都经过真实 `MDPro3` 只读 `ocgcore.dll` + `script.zip` + `cards.cdb`，通过 `script_model.engine.ffi.Core` / `DuelSession` 执行；未修改用户 MDPro3 安装；未合并 `master`。

交付物：

- 源码：`experiments/circular_v2/r7/`、修改后的搜索钩子/状态键：`experiments/circular_v2/{goaless_engine,goaless_search,goaless_hooks,goaless_result,goaless_prompt_stats,state_key}.py`、`experiments/circular_v2/r4/{graph_search,graph_search_runtime}.py`
- 新增测试：`experiments/circular_v2/tests/test_r7_route.py`、`test_r7_search.py`、`test_r7_templates.py`、`test_r7_isolation.py`
- 结果目录：`experiments/circular_v2/r7_results/{A,B,C,D,summary}/`
- 中文完整逐提示回放：`experiments/circular_v2/r7_results/C/route_replay_candidate_zh.txt`（878 行）与 `route_replay_original_zh.txt`（原卡组）

---

## 一、独立语义路线回放（真实 Lua + ocgcore）

### 1.1 回放器与输入

`experiments/circular_v2/r7/route_replay.py` 读取玩家提供的 `experiments/circular_v2/r6_acceptance/r7_lucina_replay.json`，由 `route_ops.py` 把每个语义操作翻译为真实引擎提示与响应（不直接改内存、不直接构造终盘），每一步记录：

- 引擎提示类型、原始选项全集、实际选项、对应卡片/效果标签（`activate:...:d...`、`yes:...`、`chain:...`）
- 响应前的盘面与事件、响应后的盘面与事件、原始响应编码（kind/value/hex/prompt_hash）
- 剩余通常召唤次数、连锁状态、发动次数限制/自锁、手牌/场上/墓地/卡组变化
- 可复现前缀（`entries` 每步前缀长度、hash）

`route_engine.RecordDriver` 保存真实 prompt 钩子与原始 payload；`route_steps.StepExecutor` 按提示名/标签精确选择玩家路线操作；失败分类覆盖题面要求：`route_description_missing_condition`、`card_db_anomaly`、`lua_script_anomaly`、`engine_version_difference`、`protocol_decode_error`、`legal_action_generation_omission`、`position_selection_error`、`count_limit_handling_error`、`effect_recognition_error`、`response_encoding_error`。

### 1.2 合法性结论

两个卡组均独立完整复现，无失败步骤：

| 卡组 | 合法 | 步骤完成 | 提示记录 | 17 项检查 | 失败 |
|---|---:|---:|---:|---:|---:|
| `耀圣_candidate.ydk` | 是 | 16/16 | 110 | 17/17 通过 | 0 |
| `耀圣.ydk`（原始） | 是 | 16/16 | 109 | 17/17 通过 | 0 |

玩家路线的 17 项真实引擎检查全部通过：`lucina_center`（小红自跳中央）、`blue_center`（小蓝中央自跳）、`chick_be_material_trigger` / `chick_trigger_after_synchro`（小鸡同调送墓后墓地检索触发）、`rooster_decline_level_drop`（大鸡复活时放弃降星）、`crystal_not_center` / `center_free_after_crystal`（水晶翼非中央放置并腾出中央）、`wind_center_defense`（小绿中央守备）、`wind_summon_yellow`（小绿触发拉小黄）、`yellow_place_red_faceup`（小黄 SET 红阵表侧）、`wind_level_plus_3`（小鸡给中央小绿升 3 星：6→9）、`wind_recover_hand`（小绿素材送墓回手）、`final_field_expected`、`final_backrow_expected`、`final_hand_contains_wind`、`normal_summon_used`、`baronne_center_optional`（鲜花中央）。

首次不可执行操作：无；因此不存在需要归类的失败项。路线中可选的降星/追加同调在真实引擎均以 `SELECT_YESNO`/`SELECT_EFFECTYN` 拒绝项出现并成功跳过，且计数限制/自锁状态与卡文一致。

### 1.3 玩家路线中文完整回放（16 步总览）

完整 110 条提示逐条中文记录（含每一步选项全集、盘面变化、事件、原始响应）保存在 `r7_results/C/route_replay_candidate_zh.txt`。16 步核心路线如下：

| 步 | 操作 | 真实引擎结果摘要 |
|---:|---|---|
| 0 | 小红（13597785）手牌自跳中央守备/攻击表示 | 中央 seq2，通常召唤未用 |
| 1 | 小红检索效果从卡组检索小鸡（12375297） | 小鸡入手，发动次数记录 |
| 2 | 通常召唤小鸡（Lv1 tuner） | 手牌减少，通常召唤次数变为已用 |
| 3 | 小红 + 小鸡同调召唤大鸡（42302563，Lv7） | 两素材送墓，大鸡上场 |
| 4 | 小鸡墓地触发（作为同调素材送墓）检索小蓝（59581480） | 小蓝入手 |
| 5 | 大鸡复活效果复活墓地小鸡，拒绝“降 3 星”可选项 | 小鸡回场且保持 Lv1；大鸡 Lv7 不变 |
| 6 | 大鸡 + 小鸡同调水晶翼（50954680，Lv8），非中央放置 | 水晶翼在非中央区，中央 seq2 空出 |
| 7 | 小蓝手牌自跳中央 | 小蓝占中央 |
| 8 | 小蓝放置绿阵（64491754）表侧到魔陷区 | 绿阵在 SZONE 表侧 |
| 9 | 绿阵发动：送墓小蓝为代价，从卡组特召小绿（56651978）到中央守备 | 小蓝进墓，小绿 Lv6 中央 |
| 10 | 小绿召唤触发：从卡组特召小黄（85976588） | 小黄下场 |
| 11 | 小黄放置红阵（24092792）表侧到魔陷区 | 两张阵表侧 |
| 12 | 红阵发动：送墓小黄为代价，复活墓地小鸡 | 小黄进墓，小鸡 Lv1 回场 |
| 13 | 小鸡给中央小绿发动 +3 星效果（Lv6→Lv9），拒绝附带可选同调 | 小绿 Lv9，中央 |
| 14 | 小绿 + 小鸡同调鲜花（84815190，Lv10）到中央 | 鲜花 Lv10 中央 |
| 15 | 小绿同调素材送墓触发回手 | 小绿回手；终盘：鲜花+水晶翼，绿阵/红阵表侧，小绿在手，通常召唤已用 |

终盘与玩家期望一致：场上 `[鲜花 Lv10 中央, 水晶翼 Lv8 非中央]`，魔陷表侧 `[绿阵, 红阵]`，手牌含小绿，通常召唤活动已使用。

---

## 二、路线逐决策动作完备性与失败诊断

`route_diag.py` / `route_checkpoints.py` 在真实引擎中回放路线的同时采集每个决策检查点（59 个真实决策），用 `choice_filter.p0_legal_choices` + 默认排序计算原始/过滤后合法选项、正确动作是否存在、默认排序排名、是否被剪枝/过滤、状态哈希/盘面哈希。

### 2.1 静态结论（全部 59 决策）

- 原始生成缺失正确动作：**0**（`correct_action_missing_from_raw = []`）
- 过滤/剪枝后缺失正确动作：**0**（`correct_action_missing_from_filtered = []`）
- 正确动作被剪枝/过滤原因计数：**{}**（无）
- 默认排序排名直方图：`{1: 36, 2: 16, 3: 3, 4: 1, 6: 3}`；排名 >1 共 23/59
- 状态哈希：59 个决策得到 **59 个互不相同** state_hash；盘面哈希（`board_key`）只有 **35 个**，存在 19 组盘面重复（如 cp [0,1]、[6,7,8]、[52,53] 等）
- 结论：**现有动作生成器没有漏动作**；路线决策上下文（提示、可选动作集合、尾部上下文）使状态哈希唯一；若只用盘面哈希合并状态，会错误合并上下文不同的决策状态。R7 修复了 `state_key.canon_snap`：**从状态身份中去除引擎自增 `chain_id`**（它只是计数器，不是状态身份），使跨 session 的等价状态能正确对齐；否则路线检查点在搜索中会因不同 session 的 `chain_id`（如 269 vs 263）误判 `state_not_reached`。修复后路线检查点与搜索状态哈希可比，且没有错误合并。

### 2.2 既有搜索失败表（300 节点 / 30 秒，默认顺序 seed 7）

各算法首次偏离与状态计数：

| 算法 | 探索节点 | 耗时 s | 首次偏离 cp/步/类型 | 失败归类 | 结果分布（59 行） |
|---|---:|---:|---|---|---|
| dfs | 300 | 7.08 | cp6 / 步2 normal / SELECT_CHAIN `no_chain` | `correct_action_not_explored_budget` | state_not_reached 52, reached_and_taken 6, budget 1 |
| bfs | 300 | 12.32 | cp7 / 步3 synchro / SELECT_IDLECMD | `correct_action_not_explored_budget` | state_not_reached 51, reached_and_taken 7, budget 1 |
| fair | 300 | 12.82 | cp1 / 步0 special_center / SELECT_POSITION `position:1` | `correct_action_not_explored_budget` | state_not_reached 57, reached_and_taken 1, budget 1 |
| novelty | 300 | 10.95 | cp8 / 步3 synchro / SELECT_CARD | `correct_action_not_explored_budget` | state_not_reached 50, reached_and_taken 8, budget 1 |
| hybrid | 271 | 7.74 | cp8 / 步3 synchro / SELECT_CARD | `correct_action_not_explored_budget` | state_not_reached 50, reached_and_taken 8, budget 1 |

逐决策 59 行要求列完整输出在：

- `r7_results/C/decision_diag_dfs.md`（列：step / legal_action_count(filtered) / correct_rank / visited / pruned / cumulative_nodes / nodes_before_correct_action / failure_reason）
- `r7_results/C/decision_diag_table.json`（含 5 个算法全部 59 行及原始/过滤合法数、排名、累计节点、失败原因）
- `r7_results/C/route_diag_default_300.json` 与 `route_diag_default_300_zh.txt`（完整诊断快照与表）

**精确失败原因**不是“缺动作”，也不是“正确路线被误剪枝/误合并”，而是：

1. 正确动作在 23/59 个决策中默认排序排名 >1（最高第 6），DFS/BFS 在排序靠前的分支投入大量节点；
2. 搜索达到 300 节点预算时，大量后续路线检查点尚未被访问（各算法仅到达 1–8 个 route 检查点），首次分歧发生在路线早期（步 0–3）；
3. 即使把 DFS 拉到 5900 节点/300 秒，最大深度只到 29，仍未到达水晶翼/完整终盘（见第九节）。

---

## 三、实际搜索空间测量

`space_measure.py` 对真实路线 110 条引擎提示逐条统计（`r7_results/C/space_measure.json`）。

- 合法完整回放：是；语义步：16
- 提示总数：**110**；真实决策（选项数 >1）：**59**；被迫/单一操作：**51**；决策占比：**0.5364**
- 原始分支乘积：**2,032,661,553,400,969,718,516,416,512,000**（log10 = **30.3081**）
- 过滤后分支乘积（59 个决策的 `filtered_count` 乘积）：**2,681,722,107,146,197,938,261,196,800**（log10 = **27.4284**）
- 单提示最大合法选项：**14**
- 低价值/高成本决策位置：位置选择 8 次（合计 16 选项，乘积 256，最大 2），素材/选卡 12 次（乘积 63,221,760，最大 14），效果发动 16 次，含 `no_chain` 可选连锁 11 次（乘积 3,072，最大 3），被迫连锁提示 47 次

决策类型成本（次数 / 选项和 / 乘积 / 最大分支）：

| prompt | 次数 | 选项和 | 分支乘积 | 最大分支 |
|---|---:|---:|---:|---:|
| SELECT_IDLECMD | 13 | 68 | 377,213,760 | 12 |
| SELECT_POSITION | 8 | 16 | 256 | 2 |
| SELECT_CARD | 12 | 67 | 63,221,760 | 14 |
| SELECT_PLACE | 10 | 47 | 3,386,880 | 7 |
| SELECT_CHAIN | 11 | 23 | 3,072 | 3 |
| SELECT_EFFECTYN | 3 | 6 | 8 | 2 |
| SELECT_YESNO | 2 | 4 | 4 | 2 |

低战术价值预算消费者判断：

- **位置选择**单看分支最小（8 次、分支乘积 256），但**不可安全合并**：真实脚本里存在卡文 `GetSequence()==2` 的中央约束，包括自跳中央 [小红 13597785、小蓝 59581480、小黄 85976588]、效果条件要求中央（小绿触发 `e2`）、升星目标要求中央（小鸡 `e2`），原始 Lua 中 `GetSequence()==2` 引用覆盖多张关键卡；把 5 个主要怪兽区合并会改变合法性与可达性。因此位置选择应保持为显式状态维度，安全做法是“预留给中央约束”而不是剪掉。
- **效果发动/连锁拒绝**分支中等，但很多来自 `SELECT_IDLECMD` 的多种可选启动（13 次、最大 12 分支）和 `SELECT_CHAIN` 可选连锁（11 次）；可选连锁的 `no_chain` 是合法路线的一部分（路线主动拒绝降星/可选同调），可用排序/模板默认拒绝节省，但不能静态删除，因为不同开局下触发顺序会变化。
- **选卡/素材选择**是乘积最大的来源（12 次、最大 14 分支，主要来自同调素材与检索卡选择），存在重复卡片副本与等价站位选择；状态表示必须保留卡片身份/区域，不能简单合并素材组合。

---

## 四、自动规划与语义依赖分析（与纯前向搜索对比）

### 4.1 方法

R7 新增一个与纯前向搜索不同的方法：**语义事实抽取 + 抽象状态 A* 规划器 + 计划约束的真实引擎搜索排序**。

- `semantics.py` / `semantics_lua.py` / `semantics_effects.py`：从 V2 JSON（`v2.sqlite3` 的脚本结构）+ 原始 Lua 通用抽取卡面事实：效果类型（启动/诱发/诱发即时）、事件、来源位置、选择/代价 filter、type mask、等级变化、自跳、中央约束、同调 procedure（素材要求、tuner/non-tuner、最少数量）、发动次数限制、自锁；不包含任何卡名/卡号特判。
- `plan_ops.py` / `plan_state.py` / `plan_effects.py` / `symbolic_planner.py`：把事实投影成抽象算子（自跳、通常召唤、搜索、放置魔陷、特召、等级变化、同调等），用 A* 在抽象状态空间搜索目标（启发式=未满足目标数），仅做规划，不替代真实引擎；生成的计划只用于真实引擎搜索的动作排序（`plan_guide.py`），**任何合法动作都不被删除**，引擎仍负责合法性裁决与完整扩展。
- `auto_targets.py`：从卡组/额外/效果图自动生成通用目标与依赖（额外怪兽可达性、素材组合、素材竞争、效果生产-消费图、互相支援资源、自跳资源）。

### 4.2 结果对比

| 方法 | 目标 | 发现节点 | 深度 | 耗时 | 峰值内存 | 结果 |
|---|---|---:|---:|---:|---:|---|
| 纯前向 DFS（B 目标） | 完整终盘 | 300 节点预算内未发现；长跑 5900 节点/300 秒未发现 | 最大 29 | 300.76 s（长跑） | 173.5 MB | 失败 |
| BFS/fair/novelty/hybrid（300 节点） | 完整终盘 | 均未发现 | — | 7–13 s | — | 失败 |
| 符号规划器 `plan_goal` | B 目标 | 1414 次扩展 / 16 步计划 | — | 0.284 s | — | 规划成功 |
| 计划引导真实搜索（默认 DFS） | B 目标 | **59 节点**（第 25 节点先到鲜花，第 59 节点完整终盘） | **58** | **0.76 s**（含建计划总 0.94 s） | **4.3 MB** | 成功 |

计划器找到的是一条**合法但与玩家口述不同的路线**（例如通常召唤小蓝并用小红作祭品、小黄留在场上、最后以大鸡/小鸡同调水晶翼），证明它没有复制玩家操作顺序；真实引擎验证了 101 条前缀响应全部合法并达成指定终盘。静态规划器的不完备性也可见于 A 的通用子目标实验（见第六节）：对部分额外怪兽，抽象 planners 会过近似素材过滤条件，计划找到但真实搜索需要回退。

---

## 五、自动目标生成（Section 6 / 隔离 A）

`r7_results/A/auto_targets.json` 由 `auto_targets.generate_auto_targets` 仅从输入卡组/额外/效果数据库与 V2/原始脚本生成，不读取玩家接受卡表，也不把额外卡组数量作为卡组评分：

- 额外怪兽目标：15 个；其中可达性判断为可达 14 个（`reachable_extras`）
- 两额外怪兽配对：12 组（按素材竞争、共同 tuner、无需等级变化等通用维度排序）；示例首位：`[5914858 调狱神 朱诺拉, 42302563 狱花之大耀圣 鹤望兰]`，共同素材 `[9742784, 12375297]`，素材竞争数 2、同 tuner、无需等级变化
- 素材竞争条目：23 条；效果图边：12 条；互相资源支援：16 组
- 通用子目标：20 个（`auto_extra_reachability` + `auto_two_extra_monsters`）

隔离 A 的独立搜索（不读玩家路线/不读指定终盘/不读模板）：

| A 运行 | 设定 | 结果 |
|---|---|---|
| 无目标前向 DFS | 300 节点 / 30 s | 16.0 s，探索 300 节点，最大深度 26，平均分支 2.60，独立 session 164，峰值 32.8 MB；未发现完整终盘（场上最多 1 张额外怪兽：鲜花在第 12 节点出现，约 0.15 s） |
| 通用子目标 1（额外 33158448 可达） | 规划+引导搜索 300 节点 / 30 s | 计划 36 扩展/4 步/0.009 s 找到；真实搜索 300 节点 14.2 s 未达成（抽象素材过滤过近似，引擎拒绝后回退） |
| 通用子目标 2（自动生成的可达额外目标 84815190） | 同上 | 计划 41 扩展/5 步/0.006 s；真实搜索 **12 节点、0.31 s 达成**（不是 B 的指定终盘目标，而是自动目标列表第 2 项） |
| 通用子目标 3（额外 87188910 可达） | 同上 | 计划 4392 扩展/11 步/1.15 s 找到；真实搜索 300 节点 13.5 s 未达成 |

因此 A 在没有指定终盘时能自动生成多种通用目标，并能独立达成其中部分（含第 12 节点的单个额外目标），但**没有在预算内独立发现完整玩家终盘**；其障碍是目标选择空间、抽象规划过近似与真实搜索分支/预算。

---

## 六、自动局部组合模板提取与跨开局迁移（隔离 D）

### 6.1 提取

`templates_r7.py` / `template_replay.py` 从 **B 程序发现路线**的 101 条真实前缀自动提取模板（来源标记 `program-discovered`，不是玩家答案）：

- 16 个原子单元（U0–U15），45 个唯一短模板（长度 1–3 单元，带出现位置），6 个链块（C0/C3/C6/C9/C12/C15）
- 每个模板记录：前置条件（必需卡片位置、中央空位、额外卡需求、通常召唤是否可用、魔陷区空位、发动次数限制）、消耗/获得资源、占用/释放区域、通常召唤变化、自锁、后续可触发效果、通配 filler 选择
- 模板执行器 `template_chain.run_template_chain` 在真实引擎中逐条提示匹配执行，支持：自动处理单一选项/对手 pass、拒绝可选效果、块级 precondition 跳过、细化到单元级 fallback、区域占用时选择合法替代位置并**预留后续中央约束**（`place_zone_adapted_avoid_center`）

### 6.2 变体测试结果（真实引擎终盘检查）

| 变体 | 说明 | 成功 | 块应用 | 步骤 | 适应/拒绝 | 结论 |
|---|---|---:|---:|---:|---:|---|
| base | 程序发现基础开局 | 是 | 6/6 | 51 | adapt 2 / decline 8 | 完整终盘 |
| deck_order_changed | 同起手不同卡组顺序 | 是 | 6/6 | 51 | 2 / 8 | 完整终盘 |
| other_hand_fillers | 同 starter 换其他手牌 filler | 是 | 6/6 | 51 | 2 / 8 | 完整终盘 |
| hand_order_changed | 同卡不同手牌顺序 | 是 | 6/6 | 51 | 2 / 8 | 完整终盘 |
| extra_optional_activation | 手里额外可选效果卡 | 是 | 6/6 | 51 | 2 / 8 | 完整终盘 |
| partial_material_in_hand | 关键素材已在手且卡组无该卡（跳过检索单元） | 是 | 5/6 + 单元 fallback | 49 | 2 / 8 | 完整终盘（检索单元被 precondition 跳过，通常召唤单元继续） |
| deck_missing_search_target | 缺失必需卡组卡 | 否 | 1/6 | 7 | 0 / 0 | 优雅停止，13 个单元前置失败 |
| monster_zone_occupied | 左区预先有怪兽 | 是 | 6/6 | 51 | 9 / 8 | 完整终盘（9 次区域适应，含避免占中央） |
| extra_deck_content_changed | 移除必需额外卡 | 否 | 5/6 | 46 | 2 / 8 | 优雅部分终盘（仍有鲜花/两阵/小绿在手，缺水晶翼） |

关键观察：模板对“同开局不同顺序/不同手牌/额外可选/局部素材已在手/区域占用”可复用；对缺失必需资源不会凭空成功，但能优雅降级而不崩溃。模板来源标注明确：迁移实验使用程序发现模板；玩家路线仅用于单元测试 `test_player_route_only_for_manual_template_unit_test` 的手工来源标注验证，不参与迁移实验。

---

## 七、性能、预算、随机性与 V2 对比（Section 9）

### 7.1 节点/时间预算矩阵（B 指定终盘，计划引导真实搜索）

| 节点预算 | 成功 | 发现节点 | 发现时间 s | 总耗时 s | 峰值内存 KB |
|---:|---|---:|---:|---:|---:|
| 300 | 是 | 59 | ~0.87–0.94 | 1.04 | ~4.3 MB |
| 1000 | 是 | 59 | ~0.87–0.94 | 1.11 | 同上 |
| 3000 | 是 | 59 | ~0.90–0.94 | 1.10 | 同上 |
| 10000 | 是 | 59 | ~0.94 | 1.14 | 同上 |

| 时间预算 s | 成功 | 发现节点 | 发现时间 s | 总耗时 s |
|---:|---|---:|---:|---:|
| 10 | 是 | 59 | ~1.05 | 1.24 |
| 30 | 是 | 59 | ~0.92 | 1.19 |
| 60 | 是 | 59 | ~0.83 | 1.00 |
| 300 | 是 | 59 | ~0.91 | 1.11 |

### 7.2 多种随机种子/动作顺序

- 计划引导 B：4 个种子（7/11/23/101）全部成功，均 59 节点、59 深度、约 1.06–1.14 s；4 种顺序 × 2 个种子（default/reverse/seeded_random/rotate）全部成功，均 59 节点、约 0.81–1.14 s，说明计划约束下的发现稳定，不依赖偶然排序。
- 纯前向 B（300 节点 / 30 s，DFS）：4 种顺序 × 2 个种子共 8 组全部失败；最大深度 19–35，耗时 9.8–16.8 s（顺序敏感但都未发现完整终盘）。
- 长跑纯前向 DFS（seed 7，默认顺序，节点 10000 / 时间 300 s）：300.76 s 时触发时间预算，探索 **5900** 节点、2600 决策、5949 分支（平均分支 2.288）、独立 session 3481、唯一状态 6357、最大深度 29、重复状态剪枝 166、环路 14；峰值内存 **173,538.9 KB（约 173.5 MB）**；首次发现鲜花在第 12 节点（0.146 s），水晶翼/两者/完整终盘均未发现。由于顺序确定，300/1000/3000 节点与 10/30/60 秒预算均是该长跑前缀，均未发现终盘。

### 7.3 首次发现时间汇总（真实引擎）

| 里程碑 | 计划引导 B | 长跑前向 DFS（5900 节点/300s） | A 无目标前向（300 节点） |
|---|---|---|---|
| 鲜花（84815190） | 节点 25，深度 24，0.326 s | 节点 12，深度 11，0.146 s | 节点 12，0.15 s（仅额外怪兽观测） |
| 水晶翼（50954680） | 节点 59，深度 58，0.760 s | 未发现 | 未发现 |
| 两者同场 | 节点 59，0.760 s | 未发现 | 未发现 |
| 完整终盘 | 节点 59，0.760 s | 未发现 | 未发现 |

`prefix replay count` 用 `fresh_sessions` 表示：计划引导 B 为 **1**（同一条 live 路径复用，无额外前缀重放）；前向长跑为 **3481**；A 无目标 300 节点为 **164**；平均分支 `branches_generated/decisions`：计划 B **3.569**，前向长跑 **2.288**，A 无目标 **2.596**。

### 7.4 Lua vs Lua V2 脚本源对比（同一计划引导 B）

| 脚本源 | 成功节点 | 深度 | 耗时 s | 搜索耗时 s | 回放耗时 s | 峰值内存 KB | 分支数 | fallback |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| lua | 59 | 58 | 0.851 | 0.732 | 0.061 | 4,135 | 207 | 无 |
| v2 | 59 | 58 | 1.034 | 0.869 | 0.370 | 9,799 | 207 | `script/c5559570.lua` |

结论：V2 结构化语义对**离线语义抽取/规划**很有价值（R7 语义层直接读取 `v2.sqlite3`），但引擎侧切换 V2 脚本源没有减少搜索节点或分支数（同为 59 节点/207 分支），反而更慢、峰值内存约 2.4 倍，且存在一个脚本回退。V2 不是直接搜索加速器；它更适合作为语义分析输入。

---

## 八、A/B/C/D 隔离与可复现性

| 组 | 目录 | 允许输入 | 禁止/隔离验证 |
|---|---|---|---|
| A | `r7_results/A/` | 基础卡组 spec + 自动生成的通用目标 | 源码不引用 `load_replay`、`r7_lucina_replay`、`route_replay`、`route_checkpoints`、`template_*` 等；测试 `test_r7_isolation` 静态检查 |
| B | `r7_results/B/` | 基础卡组 spec + 指定终盘（鲜花/水晶翼/两阵/小绿在手） | 不读玩家操作顺序、不读路线 replay/模板；同静态检查 |
| C | `r7_results/C/` | 玩家完整路线与诊断 | 仅在 C 中读取 `r7_lucina_replay.json`；不向 A/B 提供正确动作顺序/缓存 |
| D | `r7_results/D/` | 由 B 程序发现前缀提取的模板；手工来源仅用于单元测试 | 模板 `source_tag=program-discovered`；`template_variations` 源码不含 `ROUTE_CODES`/`load_replay`/`route_replay`；手工模板仅 `source_tag=manual` 单测，不进入迁移实验 |

A/B/C/D 结果目录和缓存分别独立；`experiment_suite.py` 只按顺序调用各自的输入接口，不把 C 的路线数据或 D 的模板传给 A/B。

---

## 九、逐题结论（题面 9 问 / 10 项）

1. **玩家路线是否真正合法？** 是。候选卡组与原卡组都在真实 Lua+ocgcore 上独立 16/16 步合法回放，17 项语义/引擎检查全通过，无失败步骤；中文完整回放见 `r7_results/C/route_replay_candidate_zh.txt`。
2. **R6 为什么没找到？** 不是合法动作生成缺失（59/59 决策正确动作都在 raw 和 filtered 合法选项中），也不是正确路线被错误剪枝/合并；精确原因是默认排序把正确动作排在 >1 位（23/59 决策，最高第 6），前向 DFS/BFS/fair/novelty/hybrid 在 300 节点预算内只在早期 1–8 个路线检查点，首次分歧在步 0–3 就耗尽了预算；路线总分支乘积约 2.03×10^30（log10 30.31），前向长跑 300 秒/5900 节点仍只到最大深度 29、只见到鲜花而见不到水晶翼/完整终盘。此外原先 `state_key` 把引擎自增 `chain_id` 当作状态身份，导致跨 session 等价状态无法正确对齐，R7 已移除该计数器。
3. **现有合法动作生成是否漏动作？** 否。所有 59 个路线决策的正确动作都在真实引擎 raw choices 中，也都通过 `p0_legal_choices` 过滤后保留；无 `pruned_reason`，无缺失。
4. **是否存在错误剪枝？** 对玩家路线不存在；`pruned_reason_counts = {}`。状态身份上，盘面哈希只有 35 个不同值（19 组重复）而完整 state_hash 59 个全唯一，说明不能仅靠盘面合并；R7 修正了 `chain_id` 归一化（解决跨 session 假不等价），未引入错误合并。
5. **正确路线实际决策深度和分支规模？** 路线有 110 个引擎提示、59 个真实决策、51 个被迫操作；原始分支乘积 2.03×10^30（log10 30.31），过滤后 2.68×10^27（log10 27.43），单提示最大 14 选项；逐决策固定深度/节点上，计划引导搜索在节点 59、深度 58 达成正确终盘，平均分支 3.569。
6. **程序能否在不知道玩家操作顺序下找到完整终盘？** 能，但当前依赖通用符号规划器生成计划再约束真实引擎搜索：B 在只给定终盘目标与卡组/语义/脚本的情况下，59 节点/深度 58/约 0.76 秒找到完整终盘；计划路线与玩家路线不同（例如通常召唤小蓝并用小红作祭品），且未读取玩家中间顺序。纯前向搜索在 300 秒/5900 节点内仍未找到。
7. **程序能否在不知道目标终盘下独立发现这套战术？** 部分能、完整终盘还不能。A 的无目标前向搜索 300 节点/30 秒未找到完整终盘；自动生成通用子目标后，真实搜索能在 12 节点/0.31 秒独立达成其中一个自动可达额外目标（鲜花），其余通用目标在 300 节点内未达成（静态规划过近似素材过滤）。完整终盘没有在无目标/无指定终盘条件下被自动发现，剩余障碍见第 10 条。
8. **Lua V2 是否真的能提升搜索？** 引擎搜索层面没有：lua 与 v2 在计划引导下同为 59 节点/58 深度/207 分支，v2 耗时约 0.85→1.03 s、峰值内存约 4.1→9.8 MB，且有一个 fallback；但 V2 的结构化脚本 JSON 被 R7 用于离线语义事实抽取和规划，属于语义层收益，不是搜索执行层加速。
9. **局部组合模板是否提升跨开局复用？** 能提升兼容变体复用：基础、卡组顺序、其他手牌、手牌顺序、额外可选发动、局部素材已在手、区域占用 7/9 变体都达到完整终盘（局部素材变体通过单元级 fallback 跳过不可用检索单元）；模板执行在真实引擎逐步验证，区域适应会预留后续中央约束。但缺失必需卡组/额外资源时模板不能自行补全，只能优雅停止/部分完成，说明模板复用需要与单元级回退和资源重规划配合。
10. **支撑真正自动构筑还剩下哪些具体障碍？** 具体包括：
   - 自动目标生成虽产出 15 额外目标/12 配对/效果图等，但仍缺少目标价值与资源代价评估；无目标搜索目前无法稳定把“局部可达”推进到“完整终盘”，自动目标中也有 1 个不可达额外目标与多个泛化配对噪声；
   - 抽象规划器过近似真实引擎素材过滤/费用条件（如通用子目标 33158448、87188910 计划可生成但真实搜索 300 节点内失败），需要把引擎可执行性反馈回规划或扩大 plan-guided fallback；
   - 原始/过滤分支乘积仍达 10^30/10^27，前向搜索 5900 节点/300 秒只探索到深度 29，内存 173 MB；需要保留中央/区域语义的安全剪枝、等价状态/对称性判定和更强目标分解，不能直接合并位置或素材；
   - 模板迁移目前是基于固定程序发现序列的块/单元执行，缺少跨模板重新组合、缺失资源重规划、条件重写；区域占用虽能自适应避免中央，但需更一般的资源/区域约束求解；
   - V2 脚本覆盖仍有缺口（如 `script/c5559570.lua` fallback），V2 执行更慢且内存更高，应作为语义源而非直接替换 Lua 执行层；
   - R7 按题面未做综合评分、GA、全池自动构筑、神经网络训练；要把当前规划/模板/真实性搜索能力接入卡组评分与构筑管线，仍需能对大卡池自动定义目标价值、预算分配、失败恢复和可扩展缓存。

---

## 十、测试与复现

### 10.1 回归与新测试

- 原有 63 个 `experiments/circular_v2/tests/` 测试保持通过。
- 新增 4 个测试模块共 19 个测试（总计 82 个）：
  - `test_r7_route.py`：路线真实引擎逐步回放、原卡组回放、59 决策动作完备性/剪枝/状态哈希、`chain_id` 状态去重归一化、区域归属
  - `test_r7_search.py`：通用符号规划、计划引导真实搜索目标达成、里程碑/内存/分支统计、Lua/V2 对照、自动通用目标生成与通用子目标真实搜索
  - `test_r7_templates.py`：程序发现模板结构/来源标注、9 个变体迁移结果（含局部素材 fallback、区域占用中央预留、缺失资源优雅失败）、手工来源玩家路线模板单测
  - `test_r7_isolation.py`：A/B/D 源码隔离与无卡号硬编码检查、独立结果目录产物存在性、诊断表要求列检查

### 10.2 复现命令（在 `D:\others\yuginu\build\circular-v2-solver` 下）

```bash
# 完整测试（63 旧 + 19 新）
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m unittest discover -s experiments/circular_v2/tests -t .

# 单独运行 R7 新测试
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m unittest \
  experiments.circular_v2.tests.test_r7_route \
  experiments.circular_v2.tests.test_r7_search \
  experiments.circular_v2.tests.test_r7_templates \
  experiments.circular_v2.tests.test_r7_isolation

# 玩家路线回放（候选与原卡组）
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r7.route_replay 耀圣_candidate.ydk
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r7.route_replay 耀圣.ydk

# 路线决策诊断 / 空间测量
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r7.route_diag
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r7.space_measure

# A/B/C/D 套件（注意：长跑前向 DFS 单独运行，套件本身不包含 300 秒长跑）
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -m experiments.circular_v2.r7.experiment_suite
```

长跑前向基线复现（约 300 秒）：

```bash
PYTHONIOENCODING=utf-8 PYTHONPATH=. python -c "
from experiments.circular_v2.r7.core import lucina_spec, ELF_CAND, write_artifact
from experiments.circular_v2.r7.experiment_perf import run_forward_long
row = run_forward_long(lucina_spec(ELF_CAND), node_budget=10000, time_budget=300.0)
print(write_artifact('B', 'forward_long.json', {'schema': 'r7_b_forward_long_v1', 'row': row}))
"
```

### 10.3 结果文件索引

- A：`r7_results/A/auto_targets.json`、`r7_results/A/independent_search.json`
- B：`r7_results/B/plan_search.json`、`experiments_b.json`、`forward_long.json`
- C：`route_replay_candidate.{json,zh.txt}`、`route_replay_original.{json,zh.txt}`、`route_static.json`、`route_diag_default_300.{json,_zh.txt}`、`decision_diag_dfs.md`、`decision_diag_table.json`、`space_measure.{json,_zh.txt}`
- D：`r7_results/D/templates.json`、`template_variations.json`
- 汇总：`r7_results/summary/suite_summary.json`
