# ROUND12_REPORT — 基于 Lua V2 的全卡池效果关系检索与指定卡片战术发现

分支：`experiment/circular-v2-solver`（基于 R11 commit `4ef1ddf808df0d542de746e8bf1e3540a37fd4a8`）。
所有实验通过通用代码执行；没有手写目标卡 partner 列表、没有在检索代码内写目标卡特判、
没有按卡名/卡号打分，没有恢复旧 GA/旧评分系统，没有修改 MDPro3 安装或主分支。

## 交付物与复现命令

| 交付物 | 位置 / 命令 |
|---|---|
| V2 全池审计（16 问） | `V2_SEMANTICS_AUDIT.md`；`python -m experiments.circular_v2.r12.v2_audit` → `r12_results/v2_audit.json` |
| 通用 V2 提取器 | `experiments/circular_v2/r12/extract_v2.py` + `extract_semantics.py` + `v2_*.py` |
| 全池关系索引构建 | `python -m experiments.circular_v2.r12.index_build --source v2 --out experiments/circular_v2/r12_results/index_build_v2.json`（默认写 gitignored `r12_cache/index_v2.sqlite3`） |
| 目标卡反向检索 CLI | `python -m experiments.circular_v2.r12.discover --card 36458063 --depth 3`；通用参数 `--seed --max-options --max-providers --max-expansions --time-limit --max-combo --json-stdout` |
| 魔女的一击实验 | `python -m experiments.circular_v2.r12.experiment_wuzhi` → `wuzhi_freeze.json`, `wuzhi_analysis.json`, `wuzhi_E1_full_index.json`, `wuzhi_routes.csv`, `wuzhi_candidates.csv`（大文件 `wuzhi_discover_d3.json` 81MB 已加入 .gitignore，可由命令重生成） |
| 真实引擎定向验证 | `python -m experiments.circular_v2.r12.verify_scenarios` → `r12_results/engine_verification.json` |
| 其他类型 generality | `python -m experiments.circular_v2.r12.generality` → `r12_results/generality.json` |
| V2 vs raw Lua 对比 | `python -m experiments.circular_v2.r12.compare_v2_lua` → `r12_results/v2_vs_lua.json` |
| 性能测量 | `python -m experiments.circular_v2.r12.benchmark` → `r12_results/performance.json` |
| 路线→卡组约束研究 | `python -m experiments.circular_v2.r12.route_constraints` → `r12_results/route_constraints.json` |
| R11 压制统计修正 | `python -m experiments.circular_v2.r12.r11_stats_corrected` → `ROUND11_STATISTICS_CORRECTED.md`, `r12_results/r11_stats_corrected.json`（原 R11 文件未动） |
| 自动测试 | `python -m pytest experiments/circular_v2/tests/test_r12.py -q`（新增 6 项）；原 149 项测试保持通过 |

## 一、R11 压制统计修正（A）

原 `r11_results/suppression/suppression.json` 保留不改。旧统计把 A 全样本（n=11）的
下界/比率减去 B 可重放子集（m=9 或 5）的比率，且未验证样本被当成 B 的分母/失败。
修正后只在**同一样本**上配对，未知样本单列并给出全样本上下界：

- `yaosheng_hana`：预算 2 配对 n=9（A 9/9，B 6/9）→ 配对压制率 `0.3333`；
  全样本下界/上界 `[0.0909, 0.4545]`（2 个未知样本）。
- `math_laplace`：预算 2 配对 n=5（A 5/5，B 4/5）→ 配对压制率 `0.2000`；
  全样本下界/上界 `[-0.4545, 0.6364]`（6 个未知样本）。
- 输出按 `verified_same_plan`、`replanned_success`、`interrupted_with_interference`、
  `interrupted_by_board`、`plan_executed_goal_missing`、`no_replay_record`、
  `search_incomplete`、`semantic_or_model_failure` 分类计数，未把未知当作失败。

## 二、通用效果关系表示与来源追踪（C）

索引 schema（SQLite）：`card(card_id, sha, status, json)` +
`provision(card_id, effect_id, kind, name, direction, json)` +
`requirement(card_id, effect_id, kind, name, direction, json)`。

- requirement 原子 kind：`event`, `event_any`, `exists_card`, `self_location`,
  `trap_ready`, `cost`, `phase`, `turn_player`, `event_reason`, 以及未语义化
  predicate（numeric_check/location_count/chain_info 等，标记未验证）。
- provision 原子 kind：`event`, `op`, `capability`, `restriction`,
  `passive_effect`, `property`。
- 每个原子保留来源字段：`card_id`、`effect_id`（含 clone 来源）、V2 `span`（effect/
  call 节点位置）、`rule`（推导规则，如 `v2:setcode+condition_actor`、`v2:duel_call`、
  `v2:cost_handler`、`v2:engine_event`、`v2:custom_event`）。
- 未解决/近似项不丢弃：`unresolved`、`approximations`、`via_custom`、原 `raw_event`、
  `actor_checks` 均保留；所有目标卡使用同一套提取/检索代码，无按卡特判。
- 关系是方向性的需求↔提供原子（不是卡对卡分数），支持多层反向展开、AND（同一 effect
  全部 requirements 合取）及 OR（同 goal 多 provider/transform 选项），并记录共享资源、
  冲突/unverified、候选裁剪统计。

## 三、顶层 12 问直接回答

### 1. 卡池里有多少卡能被程序有效理解？
V2 共 13221 张卡脚本（cards.cdb 14810 行中的 89.27%）：13145 张 complete（99.43%），
76 张 partial（0.57%），3 个库文件 complete；V2 构建 0 fail，wall 98.75s。
我们的通用提取器对 13221 张卡 0 错误构建索引，得到 38453 effect、137508 requirement、
82845 provision。结构层面可读，但不是全部语义：14784 个 predicate goal 未语义化
（numeric_check 6474、location_count 5319、event_reason 1414、chain_check 521 等），
12973 张卡含 `rt_det`（286906 个运行期相关节点），10917 个 passive_effect 只保留原始码。
所以“可程序化提取结构”的比例是 13221/13221（100% 脚本无提取崩溃），
“complete 解析”为 13145/13221（99.43%），“完整语义+合法性”远低于此，需引擎验证。

### 2. Lua V2 是否有独立增益？
有，但主要是**关系化检索**的增益，不是完整语义理解。A(raw Lua regex)/B(V2)/C(合并)
在同一 13221 卡池、同一目标魔女的一击、同样 depth=2/预算下：

- A：35189 effects、22686 req、20581 prov、2201 缺失 handler body；检索 4.50s/137MB，
  78 候选、4 路线，已知 provider 候选命中 0/5。
- B(V2)：38453 effects、137508 req、82845 prov、0 缺失；检索 24.28s/455MB，
  6157 候选、162 路线，已知 provider 候选命中 5/5。
- C(A∪B)：40058 effects、160152 req、103336 prov；检索 30.02s/550MB 触发预算耗尽，
  7267 候选、108 路线，已知 provider 候选 2/5（原始原子噪声反而污染检索）。

结论：V2 提供了一个可用的通用语义抽取底座和跨卡检索关系，但它仍需补充语义层
（predicate/数值/绑定条件）和真实引擎校验；C 并非自动更好。

### 3. 程序能否从魔女的一击自动推出要寻找什么效果？
能从事先冻结的通用提取规则推导出目标 effects 的需求集合：
魔女的一击 `36458063` e1/e2/e3 均要求对方执行者（actor=opponent）的
`EVENT_SUMMON_NEGATED`、`EVENT_SPSUMMON_NEGATED` 或（custom 映射后的）
`EVENT_CHAIN_NEGATED`，并且需要 `self_location=SZONE`、`trap_ready`（先盖放）、
存在对方手卡/场上的卡、发动代价/资源等。冻结配置在
`wuzhi_freeze.json`（depth=3, seed=0, max_options=24, max_providers=120,
max_cards=40, max_expansions=30000, time_limit=180, max_combo=16,
keep_child_options=8, max_transform=60）中记录，之后才做人工/引擎验收。

### 4. 自动发现了哪些 partner 卡/模式？
- E1 直接事件提供者（检索候选）：102 个 distinct effect / 85 张卡。
- 全索引（不限候选预算）枚举这 3 个事件：415 张卡 / 465 个 effect，例如
  自奏圣乐之阶、超战士之盾、龙辉巧-扶筐增二μβ'、暗镇魂超量龙、王家的诅咒、
  自然木鳞龙、神之宣告、光与暗之龙、青冰白夜龙、王宫的弹压、红色重启、
  混沌落穴、方舟的选别、暗黑界的惩罚等。
- 主动改造/送给对方侧的 transform 组合：2920 组（E2）；涉及强制转移、紫炎的间者、
  迷拟宝箱鬼·铠甲、下拍、异次元隧道-镜之门-等。
- 陷阱可同回合/从手卡发动提供者：24 个，包括王家的神殿 29762407、处刑人-摩休罗
  21593977、白银之城的狂时钟 2511、魔弹系列、红色重启 23002292 等。
- 路线标记计数（162 条路线）：E1=162、E2=54、E3=36、E4=18、E5=54。

### 5. 是否发现不依赖对方卡组的主动触发？
静态上 E3 有 36 条路线、E2 有 2920 个 transform 组合；真实引擎验证了一个
主动方向：S2 用我方强制转移 31036355 交换我方青冰白夜龙 79473793 与对方场上怪兽，
再用月之书 14087893 指定对方侧青冰白夜龙使其无效魔法，对方侧青冰的无效连锁
形成对方无效事件，魔女的一击合法发动并结算破坏。该路线只依赖对方场上有怪兽
（任意，不依赖具体卡组构成），不依赖对方主动选择；但仍然依赖对方拥有至少一个
可在场怪兽资源，且静态 d3 路线列表未自动拼出完整该路线（只在候选级命中相关卡），
这是当前组合/绑定语义的明显缺口。

### 6. 是否发现不依赖对方自愿配合的触发？
静态 E4=18 条路线。引擎验证 S2（强制转移+青冰+月之书）不需要对方自愿选择，
只有我方操作；但静态 E4 中还包括未验证甚至反例的路线。真实引擎找出反例：
光与暗之龙 47297616 在对方场上会强制无效我方魔法并连带无效魔女的一击自身的发动
（S3，无收益）；我方自控青冰无效自己魔法不满足 actor 归属条件（S4）。
因此“不依赖对方自愿”有真实可行例，但当前静态路线列表精度不足，不能把 18 条都当合法。

### 7. 哪些候选通过了真实引擎验证？
均标记为 `directed-state`（定向初始状态验证，不是自动全发现）：
- `S1_E1_shenzhi`：我方通常召唤巨盾守卫者，对方神之宣告 41420027 无效召唤并支付
  4000 LP（8000→4000）→ 魔女合法发动并结算破坏对方手卡/场上：8/8 检查通过，
  阶段 `engine-resolvable`，expected_gain=true。
- `S2_E4_force_swap_ice`：强制转移交换控制权 → 月之书指定对方侧青冰白夜龙 →
  青冰无效月之书 → 魔女合法发动并结算，10/10，`engine-resolvable`。
- `S5_E5_temple_same_turn`：王家的神殿 29762407 在场时，盖放当回合的魔女可发动，
  6/6，`engine-resolvable`。
- 反例：`S3_E4_darklord_counterexample` 6/6（魔女被连带无效，无收益）、
  `S4_actor_ownership_negative` 5/5（自控青冰无效自己魔法，魔女未获发动机会）、
  `S5b_no_temple_counterfactual` 5/5（无神殿时当回合魔女不合法）。
回放动作/状态记录保存在 `r12_results/engine_verification.json`（每步 prompt/label/
choice、final zones、events、legal_observed）。

### 8. 是否有此前未手工提供的 partner？
有新增的自动候选（例如全索引枚举出的 415 张事件提供者、24 个陷阱加速提供者、
2920 个 transform 组合），以及在候选层出现的 神之宣告、王家的神殿、强制转移、
青冰白夜龙、混沌落穴、方舟的选别、暗黑界的惩罚、王宫的弹压、红色重启等；
自动代码没有读取任何手写 partner 列表。但需要区分：候选发现是自动的，
真实引擎验证仍是按定向构造的测试场景，不能宣称所有 415 张候选都已验证，也不能
宣称这些卡之前从未被人工讨论过。

### 9. 候选生成会漏掉哪些类型？
- 依赖未被语义化 predicate 的效果（numeric_check/location_count/LP/chain_check/turn_count）；
- 依赖连锁中具体对象/目标绑定的事件（例如青冰白夜龙需要“指定它的魔法”条件；
  静态 d3 路线未生成完整 S2 路线，只有候选卡命中）；
- 需要连续多回合资源累积、延迟处理、替代/ redirect/immune 关系的效果
  （passive_effect 只保留码，不建替代图）；
- 复杂召唤素材/同调·超量·连接条件、额外卡组 procedures；
- 依赖对方选择/随机事件/特定数值阈值、需要真实游戏状态窗口的配合；
- 76 张 partial V2 脚本、1589 张无 V2 脚本卡、未覆盖的 custom event 模式；
- 组合搜索被 `max_options/max_combo/max_providers/max_transform` 截断的分支
  （performance 中 depth=4 已触发预算耗尽，运行时层面必然有遗漏）。

### 10. 全池反向搜索的时间/空间成本
`performance.json`（目标 36458063，固定种子/预算，RTX 无关 CPU 测量）：
- depth=1：0.44s，RSS 55.5MB，544 expansions，313 候选，162 路线，无预算耗尽。
- depth=2：25.25s，479.5MB，5617 expansions，10202 候选，162 路线。
- depth=3：49.34s，745.4MB，12863 expansions，37873 候选，162 路线；
  truncations：exists_providers 858869、max_options 69647、event_providers 59674、
  selfloc_providers 478805、transforms 26；cycles pruned 88。
- depth=4：60.15s（time_limit 触发 budget_exhausted=true），783.4MB，15172 expansions，
  43877 候选，0 路线（根层预算中断，不能把 0 当不存在）。
- 消融：关闭 transform（max_transform=0）25.6s/645MB/162 路线；
  收紧 options/组合 44.1s/578MB/162 路线；收紧 providers 28.2s/588MB/162 路线；
  说明 provider 索引/组合数是主要时间与内存来源。
- 索引增量重建（无变化）：3.13s skip 13221/13221，update 0；全量 force 重建约 26–34s。
- 索引大小：V2 约 197MB，raw 约 60MB，combined 约 210MB（均 gitignored cache）。

### 11. 对其他卡片的泛化如何？
12 张指定类型卡（真实 DB id）：斩机 圆武 36521307、耀圣之花诗 卢西娜 13597785、
斩机超阶乘 87804365、仪式怪兽古圣戴 始龙 4810828、融合电子终结龙 1546123、
同调红莲魔龙 70902743、XYZ No.39 希望皇 霍普 84013237、连接解码语者 1861629、
魔女的一击 36458063、神之宣告 41420027、强制转移 31036355、特殊胜利头奖壶7 81171949。
全部在索引中且提取无 unresolved；10/12 有路线，电子终结龙（简单融合怪兽）与
解码语者（连接怪兽）0 路线（仍有 effect/原子提取，但检索目标为 activated effect 时
未生成条件路线，属于覆盖/过滤缺失）。
固定种子 20261223 分层抽样 120 张（monster/spell/trap 各 40；全池 frame 数
8399/2793/2029）：120 张全在索引，总 effects 343、requirements 1373、provisions 776，
120/120 有提取结果，unresolved 0，114/120（95%）有用 depth=1 检索路线；
12 类型与 120 抽样耗时约 104s（含小预算每卡检索）。
已知 R1–R11 关系可恢复性：5 项定点探针（神之宣告 negate_summon、王家的神殿
trap_same_turn、强制转移 control、青冰 negate、魔女 event opponent）V2 命中 5/5；
这只是定点 spot-check，没有完整 ground truth，故不伪造 precision/recall 数值，
也不宣称所有 R1–R11 关系都已覆盖；已知错误/反例是 S3/S4/S5b 以及静态 E4 噪声。

### 12. 从任意目标到自动 40 卡卡组还缺什么？
1) 结构化语义补齐（predicate、数量、连锁对象绑定、替代/延迟、卡名/回合限制）；
2) 自动候选→真实引擎闭环验证（不能只靠定向手工状态，需把 route 动作计划转成引擎
   可执行序列并回放判定，当前 S1/S2/S5 是定向验证，自动路线尚未全量验证）；
3) 路线到卡组约束的联合求解：`route_constraints.json` 对 162 条路线自动派生
   手牌/卡组/额外资源、召唤/发动次数、回合、对方行为约束；20 个唯一资源卡 <40，
   说明“资源集合上可全 distinct 40 卡构建”只是必要条件，不代表强度/可行性；
   共同资源覆盖显示目标卡 36458063、96540、14391625 等出现在 120/162 路线，
   多数路线（126/162）仍依赖 opponent_action/choice/deck_dep，无依赖路线只有 18 条；
4) 结合 R9/R10 概率/优化器：示例手牌探针中核心卡 1/2/3 份时合成 40 卡卡组路线
   开局覆盖率约 0.000438/0.000862/0.001272（绝对值很小，仅是路线约束→概率接口演示），
   需要把多路线联合、抢占资源、死抽/砖、边际第二/第三张价值、40 卡全 distinct
   上界与真实环境合法性一起纳入优化；
5) 泛化与预算管理（full-pool 检索深度 4 已经预算耗尽，需要索引/剪枝/缓存/可证明下界）。

## 四、关键负结果与风险（不得掩盖）

- 静态关系不是合法组合：E4 静态 18 路线中有反例（光与暗之龙 S3）；S2 的完整合法
  主动路线未被 d3 路线组装自动发现，只在候选层出现相关卡。
- `depth=4` 结果是预算耗尽（0 路线），不是“不存在路线”。
- transform/approx 规则会导致误配（如原先把有自己字段特判的 effect 用于任意卡，
  已修正为上下文限制；仍有 `unverified_predicate`/`approx` 标记）。
- 全池索引与检索依赖本机 V2 数据库和 `script.zip`；`cards.cdb` 14810 行中 1589 行
  无 V2 脚本，不能把它们当作已理解。
- 没有做全自动 partner 列表引擎遍历，也没有跑完整 40 卡优化器；R12 结论只覆盖
  通用检索、定向验证、抽样泛化、约束/概率接口与性能测量。

## 五、代码与测试状态

- R12 新代码按单一职责拆分到 <=200 行文件（如 retrieve_kinds_*、retrieve_base_*、
  extract_sem_*、verify_cases_*）。
- 新增 `experiments/circular_v2/tests/test_r12.py`（6 项）：索引规模、关键原子、
  通用检索与 provenance、R11 配对统计、raw/V2 probes、S1 引擎定向验证全部通过。
- 原 `experiments/circular_v2/tests/` 150+ 项测试保留；全量命令：
  `python -m pytest experiments/circular_v2/tests -q`。
