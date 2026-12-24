# ENGINE_PERFORMANCE_AUDIT —— R17 P0/P1 引擎审计、状态复制与性能测量

## 1. 环境与方法

- 本机：Windows 11 Home China，Python 3.12.3，20 逻辑 CPU；无 WSL/Docker（因此 POSIX fork/COW 方案仅作理论比较，未在本机实现）；无 ASan/UBSan/Valgrind 可用（Windows MSVC 常规 Release 构建）。
- MDPro3 安装目录只读访问；未替换其正式 DLL。实验 DLL 在独立目录：
  - baseline（未改上游）：`r17/_vendor/ocgcore-base/build/bin/x64/Release/ocgcore.dll`，SHA256 `0e118db9514fb2f68aabd0f2fe9cb699534e522220e03aee674a4185052bd7d8`
  - arena（实验）：`r17/_vendor/ocgcore-arena/build/bin/x64/Release/ocgcore.dll`，SHA256 `4a6a1617f2d1066768ec9bdbc5f04335eeee41db210c041d90f926db7dc8fdd6`
  - MDPro3 原包：SHA256 `8d101622f13e1e7117eb74bcba122630a37594c0741d28c8045a014adcf6ee29`
- 计时：`time.perf_counter()`；每项按 3 次或更多次取中位/P50/P95/P99；搜索基准统一共享一个 `Corpus`（避免把 90ms 重复构造混入算法速度），另单独测量 fresh/无共享基线。
- 内存：`tracemalloc`（Python 对象峰值）、`psutil` 进程 RSS、arena `r17_arena_stats`（reserved/committed/live/poisoned 等）。

## 2. P0 开源调研结论

| 项目/实现 | 方案 | 与本项目关系 |
|---|---|---|
| Armytille/ygo-combo-solver（AGPL） | 静态链接修改版 edo9300 core；VirtualAlloc `MEM_WRITE_WATCH` arena；GetWriteWatch 脏页镜像/undo；Lua allocator hook；声称 snapshot 0.084ms | 主要架构参考；未复用其代码，按 MIT 上游 clean-room 实现 |
| MirrorForce | dlmalloc arena 类思路 | 仅作对比，未采用 |
| rifa-456/ygopro-core | 显式图结构深拷贝、新 ABI（AGPL） | 与现有 ABI/脚本不兼容，未采用 |
| ocgcore-bridge | POSIX fork | 本机无 POSIX，Windows 无安全等效实现 |
| MDPro3-Combo | 重启进程 + 重放 | 对应方案 A/E，已有默认 replay 后端 |
| ygo-ai/koishipro | WASM heap slice | 运行环境不同 |
| ygoenv | 无快照能力 | 参考价值有限 |
| 上游 Fluorohydride/ygopro-core | 无快照 API；Lua 5.4.6 stock 无 VM clone | 本项目基础源码 |

结论：没有可直接拿来即用的、与 MIT 上游/现有 Lua 5.4.6 兼容的完整状态复制实现；自行实现 arena + Lua hook + Python 状态捕获 + 重放后端。

## 3. 源码匹配与独立构建

- 本机 MDPro3 DLL 导出 21 个符号，链接时间 2026-02-12，Lua 5.4.6（`luaL_newstate` 等）。匹配上游 `Fluorohydride/ygopro-core` commit `2032a6a02596258a55408bb28d0446deef034295`（2026-02-10），配 Lua 5.4.6，premake VS2022 Release x64（静态 CRT、LTCG，Lua 按 C++ 编译并移除 `lua.c/luac.c/linit.c/onelua.c`）。
- MDPro3 自带 vendored fork（SethPDA/electrolyteJ）与上游不一致（例如 SELECT_CHAIN 响应头 12 字节 vs 11 字节），未作为基础。
- 重建未改基线 DLL 与 MDPro3 DLL 在 25 个 R16 场景上逐字段比对 25/25 一致（`r17_results/dll_compare.json`，mismatches=[]）。
- arena 改动：全局 `operator new/delete` 路由到当前线程 arena；Lua `luaL_newstate` hook 使用 arena allocator；`create_duel_arena/duel_lua_gc/duel_query_state` 等导出；`mtrandom::state_hash()`；`r17_arena.cpp`（size classes 16..4096 + large list + VirtualAlloc reserve + MEM_WRITE_WATCH + lazy commit + mirror/undo）；`r17_state.cpp`（136 字节 native digest）。
- 自动化下载/应用补丁/构建脚本：`r17/native/build_engine.py`（上游 tarball + Lua 5.4.6 + `patched/` + premake vs2022 + msbuild）；补丁 `r17/native/patches/arena.patch`。

## 4. 初始化 ~110ms 精确分解（`r17_results/audit_engine.json`、`benchmark.json`）

### 4.1 Corpus 构造 90.5ms 中位

| 组成 | 中位 ms |
|---|---|
| `zipfile.ZipFile(script.zip)` 打开 | 46.2 |
| `script.zip` SHA256 | 11.9 |
| `cards.cdb` SHA256 | 9.3 |
| baseline 3 个 Lua 库读取+SHA（constant/procedure/utility） | 16.5（2.6/8.1/5.8） |
| ocgcore.dll SHA256 | 2.1 |
| sqlite connect | 0.3 |
| 其余构造开销 | ~4.2 |

### 4.2 Session/阶段（`audit_engine.json`）

| 场景 | 版本 | total | create_duel | load sm_setup | advance | close |
|---|---|---|---|---|---|---|
| empty | original V2 | 27.3ms | 26.0ms | 0.6ms | 0.1ms | 0.3ms |
| empty | arena V2 | 11.2ms | 5.6ms | 0.4ms | 1.0ms | 0.3ms |
| nine_card | original V2 | 33.9ms | 6.9ms | 26.0ms | 0.3ms | 0.6ms |
| nine_card | arena V2 | 6.4ms | 3.3ms | 2.3ms | 1.7ms | 0.6ms |
| three_be | original V2 | 9.0ms | 7.1ms | 1.3ms | 0.2ms | 0.4ms |
| three_be | arena V2 | 4.6ms | 3.3ms | 0.5ms | 0.1ms | 0.2ms |
| real_40_zhanji | original V2（冷 V2） | 160.3ms | 7.4ms | **152.2ms** | 0.2ms | 1.0ms |
| real_40_zhanji | original Lua | 30.0ms | 7.6ms | 21.5ms | 0.2ms | 0.9ms |
| real_40_zhanji | arena V2（共享热缓存） | 14.7ms | 4.8ms | 9.0ms | 0.2ms | 0.6ms |

- fresh Runner 初始化中位：original V2 103.1ms，arena V2 106.3ms（基准重测；审计运行 112.1/117.9ms，Corpus 构造主导）；shared Corpus：original 8.02ms，arena 4.53ms。
- 40 卡冷 V2 发射缓存：第一次 125.1ms，第二次 21.0ms；shared arena 40 卡 13.3ms（中位，噪声较大）。
- 低风险优化消融：共享 Corpus（最大收益，-80~-100ms）；V2 发射/脚本缓存（40 卡冷→热 -100ms）；arena create_duel 比 original 快约 2–4ms；stop Lua GC 步级影响小（43 步 direct 场景 history 0.040ms/step vs no_history 0.021ms、gc_on 0.023ms，噪声大）；预加载/日志减少未单独做成新开关，日志回调路径在 native digest 替换中受益。

## 5. 状态复制与后端

### 5.1 实现的方案

- **A 快速重建+重放**：默认 `backend="replay"`；`save()` 保存历史前缀，`fork()` 新建 Runner 重放。无需改引擎，100% 规则一致，但每分支需 ~8–9ms（共享 Corpus）/~103–106ms（fresh）。
- **C 可回滚持久环境（arena）**：`backend="arena"`；C++ `new/delete` + Lua 分配统一进 arena；`MEM_WRITE_WATCH` 记录脏页，checkpoint 存元数据与脏页位图，第一层保留镜像，嵌套 checkpoint 用父 undo 日志；restore 只复制脏页并重置写监视。搜索内分支创建约 0.11ms/分支（两分支 0.220ms），save+restore+pop 229.9µs。
- **E checkpoint + 局部重放**：replay backend 的 `save`/`restore` 即历史重放；arena backend 同时支持 native checkpoint 和独立 `fork()`（重放历史）用于隔离子状态。
- **B 原生深拷贝 / D OS fork / F 通用 undo log / G 独立 Lua VM 克隆**：未实现；见 ENGINE_STATE_INVENTORY.md 的可行性与风险分析。

### 5.2 统一后端接口与验证结果

接口：`create_engine(config)`, `engine.start(duel_spec)`, `state.legal_actions()`, `state.fork()`, `state.apply(action)`, `state.save()`, `state.restore(cp)`, `state.pop(cp)`, `state.close()`, `engine.capabilities()`；`backend` 显式选择 `replay`/`arena`/`arena_replay`，`algo="baseline"|"opt"`，`YUGINU_R17_ARENA_DLL` 可替换 arena DLL；DLL 缺失时 arena 明确报错，不静默回退；fallback_log 记录。

差分验证（`verify_backend.py`）：
- R16 V2 25 场景（493 步）+ Lua 5 场景 + 自定义 4 场景（R13 魔女一击、真实 40 卡双向、灵摆/XYZ/同调/链接 setup）：legal 动作、prompt、events、LP、阶段、手牌/卡组顺序、区域、对象、ATK/DEF、计数器、效果/限制、chain、胜事件全部一致。
- 分支套件（arena 与 original）：两个子状态不同动作、逆序、删除子状态、嵌套、中链（honest_damage_step）、100 步长分支（two_full_turns_real_draw）通过；跨后端视图一致。
- restore fuzz：5 个状态 × 10,000 次随机行动+restore（每 50 次追加二步恢复）= **10,200 检查**，1.2928s，0 errors，总验证耗时 18.33s；最终重建后 quick (`--fuzz 200`) 7/7 section 通过。
- 场景覆盖 A–O：A 两子不同动作 / B 100 步 / C 父子兄弟隔离 / D 不同顺序 / E 删除子状态 / F 嵌套 / G 中链 / H 代价支付与触发窗 (honest_damage_step/chain_active) / I 战斗伤害步 / J 跨回合持续效果 (two_full_turns_real_draw) / K 随机数/洗牌/弃牌/卡组顺序 (diff_walk + state_hash) / L 灵摆/同调/XYZ/连接与真实额外卡组 setup / M 控制权转移 (wuzhi_r13_d 自定义 + 真实 40 卡) / N 对手响应 (universal/interference 场景) / O 真实 40 卡双向开局与多回合前缀；均以差分/恢复/路线一致性证据记录（部分机制只做 setup/局部，不做完整全机制穷举，报告中明确）。

## 6. 基准 B0–B4 与专项（`r17_results/benchmark.json`）

- B0 空决斗：初始化/session 阶段见上；空 Runner 操作无战斗分支。
- B1 斩机 9 卡（`make_scenario("base")`）：session original V2 33.9ms / arena V2 6.4ms；shared arena Runner 6.59ms（`audit_engine.json`）；scenario probe：Runner 初始化 original 11.4ms / arena 5.8ms，arena 80 步 rollout 2.75ms（0.034ms/步）。
- B2 R7 小红 combo：`r7.route_replay.replay_route` Lua 基线 225.0ms（micro）/244.5ms（scenario probe），16 步/109 记录，legal=true；R7 使用旧 RecordDriver/overlay corpus，未迁移到 R16 arena 接口（限制明确记录；其状态创建/回放时间仅作基线）。
- B3 R13 魔女一击 4 卡：作为自定义差分场景 `wuzhi_r13_d` 加入 verify（80 步通过）；scenario probe：Runner 初始化 original 9.1ms / arena 4.8ms，arena 80 步 rollout 2.68ms（0.034ms/步）；该路线是多回合非单回合斩杀，未做成单回合搜索耗时。
- B4 2/3 青眼：搜索 A/B/C/D、无解穷举、first-victory route time 见下表；深度 10/30/60/100/200 前缀重放：replay 9.5/12.6/11.0/12.0/16.0ms vs arena 5.4/5.3/6.2/8.0/8.9ms。
- 真实 40 卡开局（原神/耀圣双向）、干扰（3 青眼 vs 否定攻击，universal 1 次）、多回合前缀（`prefix_to_turn` 5 步，状态 turn 2 player 1；`two_full_turns_real_draw` 230 prompt 前缀深度矩阵覆盖更长重放）。

### 6.1 搜索 A/B/C/D（中位，shared Corpus）

| 场景 | A replay+base | B arena+base | C replay+opt | D arena+opt | D nodes/s | D prompts/s |
|---|---|---|---|---|---|---|
| 3BE lethal (budget 200) | 30.66ms | 22.57ms | 29.76ms | **9.72ms** | 433 | 4,654 |
| 2BE exhaustive (budget 60) | 524.09ms | 88.54ms | 466.18ms | **38.92ms** | 716 | 6,381 |
| 3BE vs Negate (interference 1) | 1019.0ms | 192.6ms | 975.2ms | **99.4ms** | — | — |
| 真实40 zhanji budget 60 | 886ms | 252ms | 785ms | **128ms** | — | — |
| 真实40 yaosheng budget 60 | 1972ms | 357ms | 1969ms | **182ms** | — | — |

- 单次 fresh 无共享 Corpus replay 基线（`fresh_reference`）：3BE 0.1287s（4 扩展/43 步），2BE 5.1990s（23/205）；D 相对为 13.2×/133.6×；相对 R16 报告 0.2908s/4.7061s 约 30×/121×（注意基准条件不同：共享 Corpus、优化算法）。
- 目标评估：
  - 分支创建 110ms→<10ms→<1ms：in-session arena 分支 0.11ms（达成 <1ms）；共享 Corpus replay 分支 8.81ms（达成 <10ms）；fresh 启动 103–106ms（未达）。
  - 单线程搜索 ≥1000 nodes/s：decision nodes 433/716 nodes/s 未达；按 engine steps/prompts 4,654/6,381 prompts/s 超过 1000，报告区分口径。
  - 10×/100× 真实加速：对比无共享基线 3BE 13.2× / 2BE 133.6×；对比共享 A 约 3.2× / 13.5×；不能把 fresh 启动成本算成 100×。
- 时间预算：3BE 在 1/5/10/30/60/300s 均 1 条路线（~9–10ms）；真实 40 卡 1/5/10s 分别为 279/1533/3528 扩展时 time_exhausted（0 路线）；30/60/300s 明确用 500 节点上限（~2.1s，0 路线，node_cap 记录）。
- 多进程：1/2/3/4 workers 2.321/4.268/5.168/6.269 tasks/s，加速 1.0/1.84/2.23/2.70×；每进程独立 Corpus 初始化与 spawn 成本计入。
- 内存：2BE arena opt tracemalloc 峰值 0.68MB；进程 RSS 134.1MB；arena committed 2.5MB/live 2.0MB（reserved 256MB 虚拟保留）；fallback 0；poisoned 0。

## 7. 已发现的问题与限制

- Lua 分配 free-list 复用未更新 `user_size` 导致 Lua 崩溃（已修）。
- 多 Core 共享 DLL 全局回调互相覆盖（已用 `activate_core` 修复）。
- `processor_unit::ptarget` 类型复用（card*/group*/effect*）导致 native digest 在真实 40 卡 `SELECT_PLACE/MOVETOFIELD` 状态崩溃（已用注册表验证修复）。
- native digest 未覆盖 Lua `SM.dyn/flags/blocked/playeff` 表；public_info 仍用 snapshot2+fast digest；高复杂度脚本下可能出现假循环剪枝（已知风险，待做 public-only native digest）。
- Windows 无 ASan/Valgrind/OS fork；长时百万节点与内存上限测试未做；独立 Lua VM 克隆/原生图深拷贝未实现。
- `snapshot2` miss：首次冷调用 399µs；100 次 miss 中位 153.3µs（min 145.4µs，p95 216µs）；hit 0.3µs。
