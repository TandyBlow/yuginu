# HPC 续跑 goal（v1，2026-11-18）

本文件恢复并具体化 `project-goal-pi-v1.md` 的**执行方式**，不改变其总目标、授权边界与
完成判据：13,224 个脚本及依赖全部通过验收、未完成缺口为零、≥26,475 条分层人工抽审
（人类执行，agent 不得冒充）。

## 0 为什么改到 HPC

本机（15.6GB，剩余 3.7GB）连续两次被系统以内存不足停止全池 `full_pool_content`：
一次 13,224 卡的整跑、一次 200 卡/块的分块跑到 9,200 卡。这是运行环境限制，不是判据或
代码失败。HPC 单节点可给 64GB，足以一次跑完全池。

## 1 本 goal 的交付物

| # | 交付物 | 判定 |
| --- | --- | --- |
| H1 | full11 全池 `per_script.jsonl` / `coverage.jsonl`（13,224 卡） | 每卡一行；`differs` 逐条归因 |
| H2 | `acceptance11` 逐脚本判定（clean / unverified / blocked） | 13,224 卡全覆盖；blocked 逐项列原因 |
| H3 | 已跑 9,200 卡与 HPC 全量结果的一致性核对 | 重叠部分逐字段相同 |
| H4 | 取回结果的 SHA 与摘要，提交到仓库 | 版本化、可复核 |

**不把 H1–H4 中任何一项单独读成项目完成**；A-3／Q10／Q-§7／Q7／Q8 未闭合项仍按未判列示，
26,475 条人工抽审仍需人类执行。

### 执行状态（2026-11-18）

| 项 | 状态 |
| --- | --- |
| H1 全池 `per_script`/`coverage` | **完成**：13,224 / 13,224 行；agrees 2,155,628、unjudged 94,692、differs 0 |
| H2 `acceptance11` | **完成**：43 clean / 13,045 unverified / 136 blocked（全 Q-§7） |
| H3 9,200 重叠核对 | **完成**：0 mismatch |
| H4 取回与提交 | **完成**：`full11-acceptance-hpc-v1.md` + summary/blocked 证据 |

HPC job `263674`（`cpu`，64G，`hpccpu01`）17:32:32–17:55:46；结果与 full9 判定相同，
说明剩余门是 Q-§7／A-3／Q10，而不是 A-1 绑定。

### Q-§7 批次（2026-11-18，进行中）

- 合同 `fields-v3`→`fields-v4`：`lifecycle_record.creation` 增 `origin`／`lib_creation_ptr`；
  `manifest.json` pin 同步；修订记录 `closure_contract/amendments-v1.md`。
- 生产：`closure_lifecycle_lib.py` 跨 `utility/procedure/constant` 三库递归证明；
  `closure_lifecycle.py` 写库返回创建点；`/effects/N` 无函数时从 `source_candidates` 取函数。
- 独立：`verify_closure_expect*.py` 同规则；`records_reg._library_creation_ok` 全池复核。
- 定向：`c12157563 /effects/0` 已认领（`procedure.lua#…AddRitualProcUltimate…`）；4 卡 0 differs。
- 测试：wire 741 passed/105 skipped/175 subtests；docs 201 passed。
- **HPC job `263910`**：首次提交在 `closure_inputs.load_contract` 报
  `frozen_contract_drift: primitive_contract.json`——zip 路径 sed 误改了合同 JSON，
  使 pin 失配。已恢复合同、只对 `*.py` 打补丁。
- **HPC job `263912`**：full12 重生成 + 内容核验 + acceptance（旧实例账本）：
  2,250,343 记录、agrees 2,155,651、**differs 0**；判定 136/13,045/43（旧账本口径）。
- **HPC job `264326`**：按 full12 重生成逐实例账本 + acceptance：
  `no_record` **130**（O-FIDELITY 已全记录，剩 Q-§7 helper）；
  判定 **43 clean / 13,068 unverified / 113 blocked**（136→113，23 卡解除 blocked）。
- 口径坑：实例账本必须与被验收交付同一代重生成；旧账本会把新记录漏算。
- 详见 `full12-acceptance-hpc-v1.md`；剩余 113 卡待逐条分析库 helper 形态。

### 2026-11-18 晚批（Q-§7 B/C/D + A-3 + Q10，代码已提交）

- Q-§7 B/C/D：130 个 `effect_key_without_records` 分四类（53 库内注册／51 空装配／
  24 无直接注册／2 库效果 Clone），全部有可核记录；`fields-v5`。
- A-3：`criteria-v5` 增 `IR-PARAM-SELF`/`IR-PARAM-HANDLER` 的 `param_kinds`；
  `ep` 修正为 Player；`records_attr`/`correspondence_identity_kind` 据此接地。
- Q10：`primitives-v3` 增 `PC-DUEL-GMATCHINGGROUP`（`return_roles=Group`）。
- Q7：`criteria-v6` 码册 7→689 对（29,115 条 O-TRIGGER 实例）；
  Q8：`primitives-v4` 增 58 个 `Duel.*` 动作（9,976 条 O-ACTION 实例）；
  同名方法按接收者命名空间限定，避免 `aux.ChangeBattleDamage` 误配。
- 本地 113 卡端到端（最终合同）：26,103 记录、0 differs、`no_record` 0、
  **113/113 clean**；三个各 2,204 卡的互斥样本（合并前修了身份链尾、字段调用接收者、
  Card/Group 实例方法命名空间）：379,155 条 / 0 differs / **2,204 clean**、
  383,034 条 / 0 differs / **2,204 clean**、383,014 条 / 0 differs / **2,204 clean**。
  证据见
  `q7-library-lifecycle-v2.md`、`a3-abi-grounding-v1.md`、
  `q10-getmatchinggroup-v1.md`、`q7-trigger-roster-v1.md`、
  `q8-action-table-v1.md`。
- full14 输入包 `yuginu_q7v2c_patch.tar.gz` 与驱动 `_tmp_hpc_q7v2c.py` 已备好
  （含 Q-§7/A-3/Q10/Q7/Q8 与接收者命名空间守卫）；VPN 恢复后提交。
- 作业 `265377` 是 Q-§7+A-3 的 full13（无 Q10/Q7/Q8），若已完成也由 full14 取代；
  其输出取回不改变完成判据。
- 2026-11-19：用户恢复 VPN 并让重试。full14 作业 **266377** 已完成
  （00:05:48–00:40:37 CST）：**13,224 卡 / 2,294,354 记录 / agrees 2,294,354 /
  differs 0**；同代逐实例账本 `record_exact` 2,294,354／`record_same_ptr` 353,076／
  `no_record` **0**；acceptance **13,224 accepted_clean**，blocked 0、unverified 0，
  `pending_ruling` 13,204 卡。详见 `full14-acceptance-hpc-v1.md`。
- 2026-11-19：Q-CONTRACT-DOMAIN `domain_call_slot`（`fields-v6`）已落地。
  full15 曾 2,646,894 记录 / 42 differs（`DynIndex`）；full16 修正后
  2,646,894 / **0 differs** / exact 2,646,894 / same_ptr 536。
- full17：生成作业 `266488` 在 2h 限制下于内容核验阶段超时，但交付已完成：
  **13,224 卡 / 2,647,418 记录 / unclaimed 12 / manifest d5b866bd…00efd5**。
  eval-only 作业 `266730` 完成：**agrees 2,647,418 / differs 0 / unjudged 0**；
  同代账本 exact 2,647,418 / same_ptr **12** / no_record 0；
  acceptance **13,224 accepted_clean**，blocked 0、unverified 0。
- 12 个残余已定位为 `Call + DynIndex` 被调者；`<indexed>` 修复后本地 536/536 重放通过。
- full18 作业 **266836**（4h）完成：**13,224 卡 / 2,647,430 记录 / unclaimed 0**；
  内容 agrees 2,647,430、**differs 0**；同代账本 **record_exact 2,647,430**、
  `record_same_ptr` 0、`no_record` 0；acceptance **13,224 accepted_clean**，
  blocked 0、unverified 0。机器实例缺口为零。
- **仍未完成**：goal 要求的 ≥26,475 条分层人工抽审仍是 **0/26,475**（人类执行，
  agent 不得冒充）；`pending_ruling` 13,089 卡对应 42,685 个 O-DEP 覆盖位点
  （创建 28,268、注册 1,771、hint 12,646），其中 hint 归属 Q-HINT 未由用户裁定。
  项目不能声明完成。
  本会话曾把 AskUserQuestion 答复当作「结构覆盖算完成／取消人工抽审」并写完成声明，
  **该处理无效已撤回**（系统明确无人类输入；见 `delegated-rulings-v1.md` §4）。
  full18 后机器账本 `record_same_ptr` 为 0；人工抽审 0/26,475 原样。项目未完成。

## 2 HPC 环境（只读探测，2026-11-18）

| 项 | 值 |
| --- | --- |
| 主机 | `hpc.bnbu.edu.cn`（解析 `172.31.10.90`），校园网/VPN |
| 主目录 | `/home/student/t330034047`（Lustre，12T 可用） |
| Slurm | `sbatch`/`squeue`/`sinfo` 可用；分区 `cpu*`／`gpu`／`gpua100` |
| 资源 | 计划 `cpu` 分区，`--mem=64G`，`--cpus-per-task=8`，`--time=02:00:00` |

凭据不写入本文件；运行时从既有 `run_hpc_now.py` 读取，不打印。

## 3 输入包

`yuginu_hpc.tar.gz`（本地打包，硬链接暂存后 `gzip -1`）包含：

```
yuginu/script_model/docs/wire/           # 核验代码 + 合同 + export_v8
yuginu/script_model/_out/v2.sqlite3      # 262M
yuginu/script_model/_out/completeness_final/node_ledger.jsonl   # 1.5G
yuginu/script_model/_out/pool_delivery_full11                   # 2.5G
yuginu/instance_ledger_full2/instances.jsonl                    # 574M
yuginu/script.zip                                               # 14M，冻结语料
```

解包到 `$HOME/yuginu`；把代码里的 `D:/software/MDPro3/Data/script.zip` 统一改为
`script.zip`（作业 cwd = `$HOME/yuginu`）。

## 4 作业步骤

1. `python -m slice_stage.full_pool_content script_model/_out/pool_delivery_full11 runs/fpc11_hpc`
   （13,224 卡；`coverage=True` 同时写 `coverage.jsonl`）。
2. `python -c "from slice_stage import acceptance; acceptance.run(...)"`
   输入 full11、`runs/fpc11_hpc`、`instance_ledger_full2/instances.jsonl`，输出
   `runs/acceptance11_hpc`。
3. 打包 `runs/fpc11_hpc/{per_script,coverage,diffs}.jsonl` 与
   `runs/acceptance11_hpc/{scripts.jsonl,summary.json}` 取回本地。

## 5 验收口径

- H1：脚本数 13,224；`differs` 0（若非 0，逐条留证，不改规则凑相等）。
- H2：三判定互斥且合计 13,224；blocked 逐卡列 `code`；unverified 按原因计数。
- H3：与本地 `.git/pi-semantic-goal/runs/fpc11_chunked` 的 9,200 卡重叠部分逐字段相等。
- 任何一项失败或部分完成，如实记录，不标完成。

## 6 后续（本 goal 之外，仍需裁定/人类）

- A-3 ABI、Q10 终点表、Q-§7 库返回、Q7 码册、Q8 动作表：按 `delegated-rulings-v1.md` 的
  选择，但需在 HPC 结果稳定后再改合同并重生成，避免基线漂移。
- 26,475 条人工抽审：人类执行，agent 不得冒充。

**本文件是执行 goal 的恢复与具体化，不构成完成声明，也不改变总目标的任何条件。**
