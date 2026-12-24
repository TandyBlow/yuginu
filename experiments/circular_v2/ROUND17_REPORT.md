# ROUND17_REPORT —— ocgcore 搜索引擎性能改造、状态复制、分支回溯与真实 40 卡搜索加速

配套文档：`ENGINE_PERFORMANCE_AUDIT.md`（P0 审计、初始化分解、开源调研与基准细节）、`ENGINE_STATE_INVENTORY.md`（引擎状态清单与可复制性逐项审计）。
代码：`experiments/circular_v2/r17/`（Python）、`r17/native/`（补丁/构建脚本）、本地 DLL 位于 `r17/_vendor/ocgcore-base` 与 `r17/_vendor/ocgcore-arena`（不入库）。
结果：`experiments/circular_v2/r17_results/`。

## 18 个问题的直接回答

状态标记：**[已实现]** 可运行并已跑通；**[已验证]** 有对照/差分证据；**[原型]** 仅局部或诊断用途；**[理论]** 未落地；**[未解决]** 已知障碍；**[已证伪]** 验证后否定。

1. **110ms 花在哪？** 一次 fresh `Corpus()` 构造中位数 **90.5ms**（`script.zip` 打开 46.2ms、`script.zip` SHA 11.9ms、`cards.cdb` SHA 9.3ms、baseline 3 个 Lua 库读取+SHA 16.5ms、DLL SHA 2.1ms、sqlite connect 0.3ms）；之后 `create_duel` 约 7ms、`sm_setup` 加载 1.3–152ms（取决于 V2 发射缓存冷/热）、首次 advance 0.2–0.3ms、close 0.3–1ms。R16 fresh runner 中位 103.1ms（审计运行 112.1ms，随机器状态波动）；40 卡 V2 冷启动 160.3ms 中 `load_sm_setup` 占 152.2ms。**[已实现][已验证]**
2. **其中可避免的重复时间？** `Corpus` 每个 Runner/每个分支重复构造（zip 打开、两次 SHA、baseline 库解析）、以及每分支重复 V2 脚本发射/解码。共享 Corpus 后 Runner 初始化降到 **4.5ms（arena）/ 8.0ms（original）**；40 卡热 V2 缓存 arena session 14.7ms。另有每节点 `snapshot2`+JSON digest 约 300µs，可被 native digest（中位 18.8µs，p95 22.3µs，p99 38.9µs）与缓存替代。**[已实现][已验证]**
3. **可复用的开源状态复制实现？** 主要架构参考 Armytille/ygo-combo-solver（AGPL，静态链接改过的 edo9300 core，VirtualAlloc `MEM_WRITE_WATCH` arena、GetWriteWatch 镜像/undo、Lua allocator hook，声称 snapshot 0.084ms）；其它项目如 MirrorForce（dlmalloc arena）、rifa-456/ygopro-core（显式图深拷贝、新 ABI、AGPL）、ocgcore-bridge（POSIX fork）、MDPro3-Combo（重启+重放）、ygo-ai/koishipro（WASM heap slice）等方向不同或不可直接用。上游 Fluorohydride/ygopro-core 没有快照 API；Lua 5.4.6 没有 stock VM 克隆。**未直接复用其代码**，在 MIT 上游源码上 clean-room 实现。**[已验证调研][理论/未复用]**
4. **能否独立编译本地 ocgcore？** 可以。MDPro3 本机 DLL SHA256 `8d1016...e29`，21 个导出，Lua 5.4.6，Windows x64，link 时间 2026-02-12；匹配上游 `Fluorohydride/ygopro-core` commit `2032a6a02596258a55408bb28d0446deef034295`（2026-02-10）。重建未改基线 DLL SHA256 `0e118d...bd7d8`，与 MDPro3 DLL 在 25 个 R16 战斗场景上 25/25 一致（`r17_results/dll_compare.json`）。arena DLL SHA256 `4a6a16...8fdd6`。**[已实现][已验证]**
5. **Lua VM 能否复用？** 实现了“同一持久 Lua VM + arena 内存回滚”：不做独立 VM 克隆，而是把 Lua `lua_Alloc` 路由进 per-duel arena，checkpoint 同时包含 Lua 堆、栈、registry 与 Python 侧响应/日志状态；native digest 覆盖 Lua 状态摘要。10,200 次 restore+续走差分检查通过（1.29s）。独立 Lua VM 克隆/复制仍是理论方案（Lua 5.4.6 无现成克隆 API，Eris/Pluto 是旧版本）。**[已实现持久 VM 复用][未实现独立 VM 克隆]**
6. **真实状态复制/恢复是否实现？** 是，方案 C（可回滚持久 arena）与方案 E（checkpoint+重放）实现；方案 A（快速重建+重放）保留为默认后端；方案 B 原生深拷贝未实现；方案 D OS fork/COW 本机无 WSL/Docker，Windows `RtlCloneUserProcess` 未实现且不安全；方案 F 通用 per-op undo log 未独立实现（仅 arena 内部嵌套快照 mirror/undo 日志）。checkpoint 保存 `top/free_lists/large_head/live_bytes/dirty bitmap`，恢复复制脏页并重置 write-watch。**[已实现][已验证]**
7. **哪些状态不安全/不能复制？** DLL 全局回调（`sreader/creader/mhandler`）被所有 live Core 共享，曾导致多引擎分支相互覆盖，已用 `activate_core` 按 DLL 重新安装修复；`processor_unit::ptarget` 是 card*/group*/effect* 复用联合指针（`MOVETOFIELD` 存 card*），native digest 必须按注册表校验；Lua 全局 `SM.dyn/flags/blocked/playeff` 未进入 native digest（已知语义缺口）；Windows 进程 fork/COW 不安全且未实现；MDPro3 原版 DLL 的分配不走 arena，无法原生 checkpoint；arena 之外的 host fallback 需单独计数（本次 real 40 为 0）。**[已验证][部分未解决]**
8. **有没有污染/悬空指针/随机性错误？** 修过：arena free-list 复用未更新 `BlockHeader::user_size` 导致 Lua 崩溃；跨 Core 回调覆盖；real 40 状态 native digest 把 `ptarget` card* 当 group* 解引用导致 access violation（`0x22D455B`，`SELECT_PLACE` 下 `PROCESSOR_MOVETOFIELD` unit type 53），已用 card/effect/group 注册表安全哈希修复；随机数 `mtrandom` 增加不改状态的 `state_hash()`，差分验证覆盖抽卡/洗牌/弃牌/卡组顺序。最终 quick verify 全绿，arena `poisoned=0/failed=0/host_fallbacks=0/over_aligned=0`，real 40 fallback scripts 为空。**[已实现修复][已验证]**
9. **原版 vs 优化版行为是否一致？** 差分验证：25 个 R16 V2 战斗场景（493 步）+5 个 Lua 场景+4 个自定义场景（含真实 40 卡双向起手、R13 魔女一击、灵摆/XYZ/同调/连接 setup）全部逐提示 legal/events/状态一致；分支/中链/100 步长分支/跨后端视图通过；restore fuzz 10,200 检查通过（1.2928s，总耗时 18.33s）。搜索 A/B/C/D 在 3 青眼、2 青眼、3 青眼 vs 否定攻击、真实 40 卡 budget 60 上路线/状态一致；真实 40 卡 budget 60 下 arena+opt 因 native digest 更细，探索步数 238 vs 基线 204（仍无路线、状态同为 BUDGET_EXHAUSTED，属剪枝差异，非规则差异）。**[已验证，含上述已知差异]**
10. **分支创建缩短多少？** 搜索内 arena 分支（一次 save+两次 respond/restore+pop）中位 **0.220ms/两分支**（≈0.11ms/分支，p95 0.25ms）；共享 Corpus 下 replay 分支创建 8.81ms（前缀 45 步）；fresh 初始化 103.1ms（original）/106.3ms（arena）。目标 110ms→<10ms→<1ms 在“共享 Corpus + 搜索内 checkpoint”路径达成（8.8ms / 0.11ms），但一次性 fresh 启动仍约 103ms（Corpus 构造主导）。**[已实现][已验证]**
11. **单线程吞吐提升多少？** 3 青眼斩杀中位：A replay+baseline 30.7ms → D arena+opt 9.7ms（3.2×）；2 青眼无解穷举：A 524.1ms → D 38.9ms（13.5×）；interference 场景 1019.0ms → 99.4ms（10.3×）；真实 40 卡 budget 60：zhanji 886ms → 128ms（6.9×）、yaosheng 1972ms → 182ms（10.9×）。D 在 2 青眼上 716 decision nodes/s、6,381 engine prompts/s（<1000 nodes/s 目标未达，但按 engine 步/提示计 >1000/s）。**[已实现][部分目标未达]**
12. **多进程吞吐提升多少？** 8 任务×8 次 2 青眼搜索：1/2/3/4 workers 墙钟 3.45/1.87/1.55/1.28s，tasks/s 2.32/4.27/5.17/6.27，加速 1.0/1.84/2.23/2.70×（每进程独立共享 Corpus，Windows spawn + 每进程初始化使增益次线性）。**[已实现][已验证]**
13. **1ms 目标？** 搜索内 arena checkpoint 分支约 0.11ms/分支、save+restore+pop 230µs 中位，达到 <1ms；但完整 fresh Runner/会话初始化 103–106ms，1ms 未达（瓶颈在 Corpus 构造，不在 native duel 创建/快照）。**[部分达成][未完全达成]**
14. **R16 真实 40 卡搜索改善多少？** 真实 40 卡 budget 60：zhanji arena+opt 0.128s vs replay baseline 0.886s（6.9×），yaosheng 0.182s vs 1.972s（10.9×）；full search 400 扩展 2.6–4.5s/seed（public_info，未找到斩杀）。R16 报告基线 3 青眼 0.2908s / 2 青眼 4.7061s，本机 fresh 无共享 Corpus replay 基线实测 0.1287s / 5.1990s，D 9.7ms / 38.9ms（约 13.2× / 133.6× 相对无共享实测；共享 Corpus 下相对 A 约 3.2× / 13.5×）。**[已实现][已验证]**
15. **真实开局自动发现到引擎确认胜利的路线？** 本轮到目前 **未发现**。5 组真实 40 卡对局（斩机/耀圣/R10/R11，后手合法开局 prefix_to_turn，seed 1/7，共 10 次，budget 400，public_info）全部 `BUDGET_EXHAUSTED`，未出现 unsupported/error；失败样本均为 `turn_changed`/`cycle`，未穷举，不能判“无解”。已保存 YDK 副本、种子、洗牌顺序、起手、prefix、根快照、失败原因、节点数/耗时和逐步搜索记录（`r17_results/real_search/`）；extended budget 1500（A/B 组 seed 7）仍为 `BUDGET_EXHAUSTED`（1500 扩展，11,225/13,118 步，11.4/13.3s，无 unsupported/error），同属未知，见 `real_search_extended/`。**[未找到路线][已保存可复核证据]**
16. **下一个瓶颈？** 搜索决策节点的 Python/ctypes 每步开销（`_do`、prompt 解析、合法动作枚举/排序、状态对象创建）、每节点 `snapshot2` Lua 执行（arena opt 2 青眼 46ms profile：25 次 snapshot2 ~6ms、205 digest ~6ms、239 次 `_do` ~16ms、save/restore ~5ms、init ~5ms）、public_info 下不能用 native digest 导致回退 snapshot2、以及分支因子/重复状态/隐藏信息与对手响应组合；真实 40 卡 400 扩展 2.6–4.5s 即受这些支配。**[已测量][未解决]**
17. **现有技术是否足够支撑未来卡组优化？** 足够支撑“真实引擎上的确定性分支搜索/回溯/并行评估”原型：arena 回滚在真实 40 卡/多机制场景通过 10,200 恢复检查，A/B/C/D 路线一致，性能提升 3–14×（无共享基线 14–165×）。不足以直接宣称解决真实 40 卡斩杀：搜索启发式/对手模型/状态剪枝仍是瓶颈，且 native digest 未覆盖 Lua hook 表、Windows 无 ASan/Valgrind、长时稳定性仅有限测试。**[可支撑原型][完整自动组卡/斩杀未完成]**
18. **最高期望价值的下一步？** 优先把 public_info 的快速公共状态摘要做成 native/public-only digest（去掉隐藏信息）并把 snapshot2 从决策热路径移除；其次优化每步 Python 协议解析/合法动作枚举与 `_do` 批量路径，配合 R12/R13 语义关系做动作排序（仅排序不剪枝）；再做共享 Corpus/脚本缓存的进程池与内存预算/节点淘汰；最后在真实 40 卡上扩大预算/改进排序并记录反例。**[建议][未实施]**

## 主要结果表

### 初始化与微基准（`r17_results/benchmark.json`、`audit_engine.json`）

| 项目 | 数值 |
|---|---|
| `Corpus()` 构造中位 | 90.5ms |
| fresh Runner V2（original / arena） | 103.1ms / 106.3ms |
| shared Corpus Runner V2（original / arena） | 8.02ms / 4.53ms |
| arena branch pair（2 分支）中位 | 0.220ms（p95 0.25ms） |
| replay branch creation（共享 Corpus） | 8.81ms |
| save+restore+pop 中位 | 229.9µs（p95 420.7µs） |
| native digest | 中位 18.8µs，p95 22.3µs，p99 38.9µs |
| snapshot2 miss（首次冷 / 中位） / hit | 399µs / 153.3µs / 0.3µs |
| state_digest / fast_state_digest | 39.1µs / 11.1µs |
| respond 单步 | 中位 15.8µs（p95 55µs） |
| R7 小红 combo route replay（Lua 基线） | 225.0ms（micro）/244.5ms（scenario probe）（16 步/109 记录，legal=true） |
| 深度 10/30/60/100/200 前缀重放（replay / arena） | 9.5/12.6/11.0/12.0/16.0ms vs 5.4/5.3/6.2/8.0/8.9ms |
| real 40 arena stats（根） | reserved 256MB，committed 2.5MB，live 2.0MB，poisoned 0，fallback 0 |
| process RSS / tracemalloc peak（2 青眼 arena opt） | 134.1MB / 0.68MB |

### 搜索 A/B/C/D（中位，shared Corpus，`r17_results/benchmark.json`、`search_integration.json`）

| 场景 | A replay+base | B arena+base | C replay+opt | D arena+opt |
|---|---|---|---|---|
| 3 青眼斩杀（budget 200） | 30.7ms（4 exp/43 步） | 22.6ms | 29.8ms | **9.7ms** |
| 2 青眼无解（budget 60） | 524.1ms（23 exp/205 步） | 88.5ms | 466.2ms | **38.9ms** |
| 3 青眼 vs 否定攻击（干扰 1，budget 60） | 1019.0ms | 192.6ms | 975.2ms | **99.4ms** |
| 真实 40 卡 zhanji（budget 60） | 886ms | 252ms | 785ms | **128ms** |
| 真实 40 卡 yaosheng（budget 60） | 1972ms | 357ms | 1969ms | **182ms** |

路线一致性：3 青眼、2 青眼、否定攻击、真实 40 卡四场景 A–D route/status 一致；真实 40 卡 budget 60 下 D 步数 238 vs 其他 204（native digest 剪枝更细，状态仍 BUDGET_EXHAUSTED）。时间预算：3 青眼在 1/5/10/30/60/300s 均 1 条路线（~9–19ms）；真实 40 卡 1/5/10s 分别在 279/1533/3528 扩展时触发 time_exhausted 且 0 路线；30/60/300s 以 500 节点上限运行（2.1s，0 路线，明确记录 node_cap）。

B0/B1/B3（`benchmark_scenarios.json`）：empty/9-card/R13 4-card arena rollout 80 步分别 4.8/2.7/2.7ms（0.034–0.061ms/步），初始化的 original/arena：empty 见审计、9-card 11.4/5.8ms、R13 9.1/4.8ms；B2 R7 路线 225–245ms。

### 真实 40 卡自动开局搜索（`r17_results/real_search/summary.json`）

5 组（A 原神 vs 耀圣、B 耀圣 vs 原神、C R10 vs 原神、D R11 vs 耀圣、E R10 vs R11）× seed 1/7，后手合法开局（prefix 5 步），`public_info`，budget 400：10/10 `BUDGET_EXHAUSTED`，400 扩展，2688–4996 步，2.6–4.5s，无 error/unsupported，失败原因 `turn_changed`/`cycle`。每组记录包含：YDK 副本、种子、主/额外洗牌顺序、实测起手、prefix、根快照、节点/耗时、失败原因样本。扩展预算尝试保存于 `r17_results/real_search_extended/`。

## 正确性与工程

- `verify_backend.py`：full 验证包含 25 R16 V2 战斗场景、5 Lua 场景、4 自定义场景、arena/original 分支套件、中链、100 步长分支、10,200 次 restore fuzz（最终 DLL 全 7/7 section 通过，总耗时 18.33s，restore fuzz 10,200 检查/1.2928s）；quick（fuzz 200）在最终 DLL 上 7/7 section 通过。
- pytest：新增 `tests/test_r17_backend.py` 7 项（save/restore/pop、fork 隔离、随机与真实 40 卡差分、native digest real40 回归、搜索路线一致、time_limit、原生资源释放）通过；全量 `experiments/circular_v2/tests` 回归 **221 passed in 131.77s**（214 原有 + 7 新增）。
- 原生打包：`r17/native/` 含上游 commit/许可证、`patched/` 文件、`patches/arena.patch`、`lua_premake5.lua`、`build_engine.py`、`build.bat`、`compare_dll.py`；二进制只在本地 `_vendor`（gitignore）。已实际运行 `build_engine.py --variant arena` 下载上游+Lua 5.4.6、应用补丁、premake vs2022 + MSBuild 并产出可用 DLL（重建产物在独立 `_build_test/out_arena`，7/7 R17 测试通过；PE/PDB 元数据使字节 SHA 与既有本地 DLL 不同，接口/行为一致）。
- 复现命令：
  `python -m experiments.circular_v2.r17.audit_engine`
  `python -m experiments.circular_v2.r17.verify_backend --fuzz 10000`
  `python -m experiments.circular_v2.r17.benchmark`
  `python -m experiments.circular_v2.r17.run_search`
  `python experiments/circular_v2/r17/native/build_engine.py --variant arena`

## 剩余障碍与未完成项

- 真实 40 卡后手当回合斩杀尚未找到（预算/搜索启发式限制，未知而非证明无解）。
- native digest 未包含 Lua `SM` hook 表，`public_info` 仍走 snapshot2+fast digest；存在异常脚本下假循环剪枝风险。
- 搜索决策节点吞吐低于 1000 nodes/s 目标（engine 步/提示吞吐达标）。
- Windows 无 ASan/UBSan/Valgrind；长时（>分钟/百万节点）内存与稳定性未完整覆盖；独立 Lua VM 克隆、原生图深拷贝、Windows fork/COW 未实现。
- 一次性 fresh 启动约 103ms 受 Corpus 构造限制（共享 Corpus 可降至 ~4.5–8ms）。
