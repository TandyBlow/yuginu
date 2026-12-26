# R25.8 自主构筑器审计（P0）

审计对象：`experiments/circular_v2/r258/`（61 个模块）、冻结结果 `r258_results/`，以及被其复用的 `r256/tactics_db.py`、`r256/pools.py`、`r256/evaluate.py`。审计以代码现状为事实源；历史冻结结果保留不动，本轮修正以新增对照实验呈现（见 §11 与 `ROUND259_REPORT.md`）。

## 0. 结论摘要（回答 P0 十问）

| # | 问题 | 结论 | 严重度 |
|---|---|---|---|
| 1 | 如何初始化/生成候选/决定数量 | 空卡组 → 冻结池上按战术槽位与哈希 tie-break 填 40；数量来自 1 换 1 爬山接受，非复制优化 | 高 |
| 2 | 哪些是真正自动发现 | **几乎全部卡片与战术是预设/固定集合**；r258 不发现任何新候选或新战术 | 严重 |
| 3 | 为什么脉冲灭火员投入 3 | 两条目标路径（旧 `hand_trap` 标记 + 环境 `impact_rate=1.0`）都奖励它；3 = 上限且 `dup` 不在目标键 | 严重 |
| 4 | 脉冲灭火员是否有配套资源 | 有（消防栓×2 等），但环境探针把目标硬编码到卡组第 0 张，高估可用率；且它不是干扰 | 高 |
| 5 | 圆武投入时是否准备兑现组件 | 只有 1 条验证线用到径武（17946349）；其余斩机卡来自池配额/填充，未经联合验证 | 高 |
| 6 | 场值/抽卡/对方资源变化是否误计为干扰 | **是**。`has_impact` 把抽卡、己方场值增加、任意对方资源变化都算 impact | 严重 |
| 7 | 多手坑独立性假设 | 有：`union_items_prob` 乘 `(1-p_i)`，`success` 乘 `(1-startup)(1-impact)`；双坑只测 7 对且不进目标 | 高 |
| 8 | `unknown_handtrap_fraction` 来源 | `env_table.deck_metrics` 中 `unknown_copies / handtrap_copies`；A=0.5385，C/D/E=0.4375 | 中 |
| 9 | 有多少配合能在同一 40 卡兑现 | 34 条「已验证」战术坍缩为 3 个核心；冻结构建未做卡组级引擎验证 | 高 |
| 10 | r254–r258 重复/缺失/不兼容 | 3 套反事实、2 套状态模型、4 套概率、2 套语义、2 套评价器；接口漂移见 §10 | 高 |

## 1. 自主构筑器如何初始化卡组、生成候选、决定卡片数量

- 入口 `r258/build.py:33-58`：读取 `pool`（默认 `r258_pool`）→ `sem_cache.build_sem` → `tactics_db.ensure(pool)`（**直接返回已有 tactics JSON，不重新发现**）→ `builder_seed.make_seed` → `builder_search.BuildSearch.climb`。
- 初始化 `r258/builder_seed.py:19-48`：`main, extra = Counter(), Counter()`；遍历全部已加载战术的 `H`/`D` 槽位，把命名卡各加 1 张（上限 copy_limit）及 `E` 槽位额外卡各加 1 张。没有从卡池自动枚举候选。
- 候选生成 `r258/builder_neighbors.py:37-56`：按 `(-main[c], 非手坑优先, part[c], 哈希)` 取前 6 个 donor，与所有未达上限的 recipient 做单卡替换；额外卡 `:59-86` 仅 add/swap/del。
- 数量决定 `r258/builder_search.py:109-141`：分批（20）爬山，比较 `KEYS[mode]` 字典序元组；首次严格改进即接受；同分用 sha256 哈希 tie-break（不使用卡号顺序，见 `r258/builder_seed.py:9-11`）。
- 复制数没有任何代价项：`KEYS`（`builder_search.py:11-22`）不含 `dup`；数量只通过「至少上手 1 张的概率」单调增加而增长到 3。`r258/builder_neighbors.py` 无减到 0 的显式 copy 搜索，只靠 donor 排序自然发生。
- `main_size`/`extra_limit`/`copy_limit` 来自 `r256/constraints.py:57-63`；未加载禁限卡表（`build.py:46-47` 未调用 `with_banlist`）。

## 2. 哪些卡片来自自动发现，哪些来自固定候选/预设身份/默认填充

**结论：r258 的卡池与战术库都是预置产物，不存在本轮意义上的自动发现。**

- 池构造 `r258/pool.py:8-44`：
  - 第 6 行 `from ...ht_validate import SAMPLES` 把**验证夹具**中的正向手坑样本加入池（与 `ht_validate.py:8` "never imported by ... builder" 的注释矛盾）；冻结池 `r258_results/pools/r258_pool.json` 记录 `added_main_cids` 共 9 个，全是夹具卡（38339996、52038441、59438930、62015408、37617348、42141493 等）。
  - 第 8 行硬编码 `EXTRA_MAIN = (37617348, 42141493)`（Rescue-ACE 消防栓、欢聚友伴水母）。
  - 底池来自冻结的 `r256_results/pools/small.json`（72 主 / 24 额外），由 `r256/pools.py:16-76` 的配额拼装：电子界/斩机 setcode 查询、手坑/解场 SQL 短名单、随机干扰物、YDK 并集（无计数/标签）。
- 战术库 `r256/tactics_db.py:64-80`：若 `r256_results/tactics/r258_pool.json` 存在则直接返回；冻结文件含 34 条战术，全部是预先生成的 `r253`（8）或 `r255`（26）命名战术：8 条圆武/径武 Xyz 变体 + 25 条脉冲灭火员/消防栓变体 + 1 条检索线。`generic`/`main` 发现段为空。
- 其他固定身份：`r258/env_probe.py:12-21` 的 `PROBE_GROUPS`/`BRANCH_CARDS` 硬编码 19 张手坑卡号；`env_probe_util.py:6-7` 硬编码 `NORMAL_FILLER=89631139`、`RESCUE_TARGET=37617348`；`synergy.py:11-15` 硬编码 7 对手坑。
- 默认填充：`builder_seed.py:49-69` 在 40 张填满时按 `tactic_support` 增量、手坑标记、`has_actions`、哈希贪心补齐。
- 结果：R25.8 报告的 A–E 卡组 40 张主卡全部来自 81 张冻结池；不存在从更大卡池或空白卡池的自动发现路径。

## 3. 为什么脉冲灭火员（38339996）在多套构筑中投入 3 张

- 模式 A：`builder_search.KEYS["A"]` 含 `handtrap`（`builder_search.py:12`）→ `r256/evaluate.py` 的 `D` 维 → `r256/eval_sem.py:26,88-93` 统计 `sem.hand_trap`。`r258_results/cache/sem_r258_pool.json` 把 38339996 标为 `hand_trap:true`。A 卡组 67750322×3 + 38339996×3 = 6 手坑拷贝，`handtrap=0.57712` 与冻结向量一致。
- 模式 B/C/D/E：`builder_search.py:13-21` 的键含 `self_special`、`usable_any*`、`yaosheng_impact`、`zhanji_impact`、`min_impact`；`builder_metrics.py:66-95` 读取 `P_impact_any_measured`。环境探针给 38339996 的 `P_legal_route≈0.90-0.92`、`impact_rate=1.0`，但同批分支 `same_endboard_rate=0.9167`、`loss_rate=0.0`。`env_table.py:131-143,168` 把任何 `lr>0, ir>0` 的 `handtrap_like` 卡放进 `impact_items` 并做并集。
- `builder_seed.py:39-48` 从命名槽位先放入（25 条战术的 H 槽为 38339996）；`builder_neighbors._rec_key`（`builder_neighbors.py:21-26`）按 `legal*impact` 把它排到最优先 receptor。
- 为什么是 3：3 是 `copy_limit` 上限；`P_have` 随拷贝数从 2 张 0.237 升到 3 张 0.338（`r258_C_..._eval.json`），而 `KEYS` 中没有 `dup`/重复惩罚，所以只要目标键单调上升就走到 3。

## 4. 脉冲灭火员是否真正具备对应卡组的配套资源

- 有真实配套：五套卡组均含 37617348（救援ACE队 消防栓）×2，匹配其「卡组内可特召的机械族/救援ACE」检索目标；`env_table.card_support`（`env_table.py:84-107`）因此判定 supported。
- 但探针配置并非卡组实际分布：`env_probe.py:32` 对每个 38339996 样本调用 `U.our_deck(include_rescue=(cid == 38339996))`，而 `env_probe_util.py:10-14` 把 `deck[0] = 37617348` 硬编码为唯一一张；定向探测显示 5/25 窗口有消防栓 vs 无消防栓 0/48。实际卡组是 2/40。
- 更关键的是语义错位：`handtrap.capability(38339996)` 给出 `interference_effect=false, indirect_interference=true`，类别 `resource_exchange,self_special_or_indirect`；它不是对手回合干扰，而是自己回合/对方回合的展开与资源交换点。r258 把它当「干扰」优化，属于把资源卡计入干扰指标。

## 5. 圆武（36521307）投入时是否准备兑现组件

- 卡组均含 36521307×3 与 17946349（径武）×2-3；冻结战术库中 8 条 `r253` 战术以 36521307 为 H、17946349 为 D、额外目标为 9608555（转生炎兽 烈焰龙，2×4 星 Xyz）；嵌入的验证记录显示激活 36521307 支付 17946349（从卡组）→ 通常召唤 13173832 → Xyz 召唤 9608555。
- 但其余斩机卡（53577438、89743495、14025912、87804365、91269402、65037172 等）不是任何已验证战术步骤的组成部分；它们通过 `r256/pools.py:26-28`（`mathmech_main()` setcode 0x132 配额）与 seed 填充进入卡组，属于「同类卡」而非已验证兑现组件。额外卡 85692042/88021907/61399402 等也只出现在部分战术/填充中，冻结构建未做卡组级联合验证。

## 6. 环境评价中普通场值增加、抽卡、对方资源变化是否被误计为有效干扰

**是，且是系统性的。**

- `r258/env_probe_util.py:65-78` 的 `has_impact`：
  ```
  outcome != "same_endboard" or our_draw_count > 0 or opp_changed or our_gain or observed_gained
  ```
  `opp_changed` 比较手牌/墓地/除外/怪兽区/魔陷区/额外/超量素材/卡组数/LP 任意差异；`our_gain` 比较己方场值/额外/LP 增加。
- `r258/env_probe_util.py:97,112` 把 `impact_rate` 定义为 `has_impact` 比例；`env_branch_one.py:69` 把它写入分支；`env_table.py:131-143,168` 据此把卡计入 `impact_items`；`builder_metrics.py:66-95` 作为构筑主目标。
- 冻结证据：23434538（增殖的G）`same_endboard_rate=1.0, interrupt_rate=0, loss_rate=0, draw_total=33`，但 `impact_rate=0.9167`；84192580（水母）`impact_rate=1.0, draw_total=30`；38339996 `same_endboard_rate=0.9167, loss_rate=0, impact_rate=1.0`。
- `r258/counterfactual.py:95-107` 本身区分 `same_endboard`/`unexpected_help`，但环境表忽略 outcome 分类，只看布尔聚合。

## 7. 多张手坑影响是否存在未经验证的独立性假设

有，至少三处：

1. `r258/prob.py:93-117` `union_items_prob`：对同一手牌同时持有的不同卡用 `q *= (1-p_i)` 求联合无效概率——默认各卡的条件触发率独立、不竞争资源、不受先后顺序影响。`env_table.py:166-168` 用它算 `P_legal/P_resolve/P_impact`。
2. `builder_search.py:89-97`：`success_generic = 1-(1-startup)(1-usable_any)`、`env_success = 1-(1-startup)(1-env_impact)` 假设展开与干扰独立，且不区分手牌预算竞争（同一 5 张手牌既要动点又要手坑时两者不是独立事件）。
3. 联合验证只在 `r258/synergy.py:11-15` 测 7 对固定手坑、3 个种子，结果**不进目标函数**：yaosheng 42 窗仅 14 窗双合法（complement 3、resource_competition 5、overlap 5、overlap_no_extra 1），zhanji 36 窗仅 2 窗双合法；`resource_competition_or_substitute` 占多数说明第二张常不能独立生效。

## 8. `unknown_handtrap_fraction` 的具体来源

`r258/env_table.py:117-132,183-186`（`deck_metrics`）：

- 遍历卡组中所有 `handtrap.capability(cid)["handtrap_like"]==True` 的卡，累计 `ht_copies`；
- 若该卡 `P_legal_route is None`，或 `P_legal_route>0` 且 `impact_rate is None` 且 `supported`，则 `unknown_copies += n`；
- `unknown_handtrap_fraction = unknown_copies / ht_copies`。
- 冻结 C/D/E：`unknown=7 / total=16 = 0.4375`；A：7/13 = 0.5385。未知拷贝为 9742784×2、36521307×3、89743495×2 等——它们被通用提取器标为 `handtrap_like`（`handtrap.py:22-49,158-176` 把任意 quick/trigger/事件归入），但不在 `env_probe.BRANCH_CARDS` 列表里，因此无分支条件率；分母保留、分子不计入 impact，但 `max_unknown` 也不在 `builder_search.KEYS` 中。

## 9. 当前发现的卡片配合有多少能在同一副 40 卡中真实兑现

- 34 条战术全部带 `engine_verified:true`，在 A–E 五套 40 卡中命名/额外需求均可满足（34/34），但语义上只有 3 个独立核心：
  1. 圆武→径武→4 星电子界→Xyz（8 条变体，区别仅额外目标/材料槽）；
  2. 脉冲灭火员/消防栓→消防车轴（25 条变体，多数互相覆盖、仅槽位/顺序不同）；
  3. 1 条检索线（57160136/3723262）。
- 它们都是**单战术独立验证**：`verify_tactic`（`r256/verify.py:178-196`）用中性填充卡构造 40 卡 + 指定 5 手牌回放。
- 冻结 `r258/build.py:77-85` 只在 `--verify` 时调用 `r256/validate`；`run_all.py:35-48` 与冻结 build JSON 的 `verification` 仅含 `{"legal": true}`。无「同一场对局同时完成两条战术」的联合执行记录；`r258_results/acceptance` 只做对手回合干扰 / replan。

## 10. R25.4–R25.8 的重复实现、语义缺失与接口不兼容

**重复实现**
- 反事实三套：`r254/counterfactual.py`（硬编码 FF=38339996 等卡号）、`r255/counterfactual.py`（引擎移除/替换）、`r258/counterfactual.py`（谓词差分）。
- 状态模型两套且互不兼容：`r257/state.py:45-48,80`（code-only zones、整数手牌数）vs `r258/state_model.py:8-36,57-73`（带 fid/owner 的 dict 项）。
- 概率四套：`r254/multiprob.py`、`r255/probability.py`、`r256/eval_sem.py:83-173`、`r258/prob.py:8-117`。
- 语义/提取三套：`r254/profile.py:17-93`、`r255/semantics.py:12-106`、`r258/handtrap.py:9-181`；`r258/ht_core.py:3-4` 同时依赖前两者。
- 评价两套：`r256/evaluate.py:9-195`（数组/卡组 dict）vs `r258/deck_eval.py:62-99`（Counter，`include_r256` 开关）。
- 引擎回放两套：`r255/engine_verify.py:9-86`（r6 Driver + `engine_prompts`）vs `r258/engine.py:1-89`（r17 ArenaRunner + 标签驱动），状态导出/事件解析各一套。

**语义缺失**
- `r258/env_filter.py:5-38` 忽略 `abilities`、`codes`、`not_codes`、`faceup`、rank/link 过滤，而验证样本需求含 `abilities:["IsCanBeSpecialSummoned"]`。
- `r258/env_table.py:90-107` 仅检查 `require*` 需求，不检查数量；第 105 行 `... or True` 使自排除判断恒真。
- `r258/handtrap.py:22-49,158-176` 把任意 quick/trigger/事件判为 `handtrap_like`，把 36521307/9742784/89743495 等展开卡混入；通用能力与真实环境效果错位（38339996）。
- `r258/capability_pred.py:41-69` 统计场上无效化时不检查代价/支持条件。
- `r257/events.py:118-125` 的 `summon_negated` 只是基于神之宣告校准的启发式。
- R25.5 的额外卡组依赖战术被标记 `extra_material_xys_solver_only`，Link/Synchro/Fusion 均不支持（`r255/pool_stages.py:83-86`）。

**接口不兼容/工程债**
- `r258/evaluate.py:11-16` 从 `r258_results/tactics` 读战术，而战术实际在 `r256_results/tactics`（目录不存在）。
- `r258/build.py:7-10` 依赖 r256 的 `validate/eval_sem/pipeline/tactics_db`，但 r258 的向量、评价与 r256 不同源；`max_evals` 冻结 130 vs CLI 120 vs run_all 110。
- `r257/state.py` 与 `r258/capability_pred.py` 不可互换（hand 类型不同）。
- `r255/semantics.py` 依赖 `r254.profile`，`r254` 又依赖 `r251`，形成跨轮强耦合，r259 复用前需冻结接口。

## 11. R25.9 的修正与对照实验（将在 `r259_results/` 落地）

1. **重新定义干扰**：区分「改变对手终场/失去能力」（`loss`/`lost_output`/`compromise_endboard`）、「打断原路线但输出等价」（`interrupt`）、「仅自身抽牌/资源增加」（`self_gain`）、「对方资源增加」（`opp_gain`）、`unexpected_help`。构筑目标不再把抽卡/场值/对方资源变化计为干扰；只把「对手能力丢失/削弱」计入 `interference`，其余单列为资源维度（P10 定义）。
2. **取消预设候选**：卡池只以 cid 集合输入；所有战术由 `r259` 语义索引 + 规划器 + 真实引擎从池内自动发现；验收答案（历史路线）单独存放，solver 不读取。
3. **复制数代价化**：数量由精确起手枚举上的多目标（动点概率、展开后可用手牌、重复冲突、废件率、资源冲突）Pareto 决定，不设固定 3 张，不做字典序单目标。
4. **联合执行**：`r259` 新增同一场真实对局的联合回放（A→B、A→B→A、共享素材、代价触发），证据分级 S0–S6；不再用单战术 witness 充当联合证据。
5. **额外卡组**：新增 Link/Synchro/Xyz/Fusion 材料规划与真实引擎提示匹配（已实测四类提示序列，见 `ROUND259_REPORT.md` §P5）。
6. **独立性假设**：联合概率改用「按起手枚举的可行性并集」与真实分支样本；不再用 `(1-startup)(1-impact)`。
7. **语义统一**：r259 只依赖 `r255.semantics` + `r254.profile` 的只读接口；状态/事件使用 `r257.state/events` 与引擎事件原始记录，不再新建第三套。

对照实验（r259 新增）：
- R258-CF1：以修正的 `interference` 定义重算 r258 A–E 的环境指标，对照原 `impact_rate`（预期：G/水母/灭火员不再被计为干扰）。
- R258-CF2：同一 `r258_pool` 上禁用预置战术库，由 r259 自动发现重新生成战术，与旧 34 条对比核心数与引擎通过率。
- R258-CF3：对 r258 C 卡组做联合起手引擎回放（旧验证仅单战术），统计真实可兑现比例。

## 12. 追加发现：规划器全局支持索引的历史频率泄漏（R25.9 修正）

- `r255/support_index.py:first_support` 在**全局卡牌索引**上按历史卡组出现频率 `_known_counts` 排序返回支持牌；`r255/plan_moves_util.py:_sel` 与 `r255/plan_state.py` 的 `candidates` 直接调用它，且先做 `out[:target_cap]` 截断。
- 后果：(1) 池外卡可被当作支持牌补全（池边界泄漏）；(2) 排序依赖历史卡组频率（违反「不以历史人类卡组频率判价值」）；(3) `target_cap=2/3` 时池内正确目标排在截断之后 → 发现失败（R25.5 已知 target_cap 截断遗漏的另一来源）。
- R25.9 修正：`r259/poolpatch.py:patch_support` 把 `first_support` 替换为**仅池内、确定性哈希顺序、无隐藏截断**的查找；`patch_planner_limits` 把 `target_cap` 默认提到 24 并保留参数对照。`tactic_discover.discover` 每次先调用两个补丁。
- 运行时验证：`r259/audit_isolation.py:runtime_pool_isolation` 在 mixed_50 上探测非池卡返回空、结果全部属于池、重复调用一致（见 `ISOLATION_AUDIT.md`）。
- 对照状态：R258-CF1（重定义干扰重算 A–E）与 R258-CF3 未在本轮完成（时间预算）；R258-CF2（同一 r258_pool 禁用预置战术库 → r259 自动发现）已在实验 A/C 的 case 池上部分覆盖（同卡牌集合冷启动），完整 r258_pool 对照留待下一轮。
