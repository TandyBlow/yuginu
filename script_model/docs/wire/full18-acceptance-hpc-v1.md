# full18 全池验收（HPC，2026-11-19）

本文件记录 `<indexed>` 修复后的 full18：交付、全池内容核验、同代逐实例账本、逐脚本判定。
**机器实例缺口为零**：2,647,430 个开放实例全部 `record_exact`。**项目仍不完整**：
goal 要求的 ≥26,475 条人工抽审仍是 **0/26,475**（人类执行，agent 不得冒充）。

## 1 交付与作业

| 项 | 值 |
| --- | --- |
| 作业 | `266836`（`cpu`，64G，`--time=04:00:00`），2026-11-19 提交并完成 |
| 交付 | `script_model/_out/pool_delivery_full18` |
| 卡片 / 记录 | **13,224 / 2,647,430** |
| 未认领实例 | **0** |
| 合同版本 | `criteria-v6` / `primitives-v4` / `fields-v6` |
| `manifest_sha256` | `f56c7ea301dfd5aeb91d971de03622a15b5eb0443d45123523e7cb3dc1d61963` |
| 内容核验 | 13,224 脚本、2,647,430 记录、**agrees 2,647,430**、unjudged **0**、**differs 0** |
| 逐实例账本 | 2,647,430 实例；`record_exact` **2,647,430**、`record_same_ptr` **0**、`no_record` **0** |
| 逐脚本判定 | **13,224 accepted_clean**；blocked **0**、unverified **0**；`pending_ruling` 13,089 卡 |

## 2 与 full17 的差

| 项 | full17 | full18 |
| --- | --- | --- |
| 记录 | 2,647,418 | **2,647,430** |
| `unclaimed` | 12 | **0** |
| `record_same_ptr` | 12 | **0** |
| `no_record` | 0 | 0 |
| `differs` | 0 | 0 |
| blocked / unverified / clean | 0 / 0 / 13,224 | 0 / 0 / **13,224** |

12 个残余是 `Call + DynIndex` 被调者；`<indexed>` 终点与接收者 `Index` 后，生产与独立
核验器均通过。本地对 full16 的 536 个历史 `same_ptr` 重放 **536/536** 通过。

## 3 独立复核（本地，`[本轮实测]`）

- `scripts.jsonl`：13,224 行，`accepted_clean` 13,224，blocked 0，unverified 0。
- `per_script.jsonl`：13,224 行，`differs` 合计 0，status 合计 `agrees` 2,647,430。
- `diffs.jsonl`：0 字节（SHA-256 `e3b0c442…b855`）。
- 逐实例账本：classes 只有 `record_exact` 2,647,430；`reasons` 为空。

## 4 仍未完成

- **人工抽审**：抽样框 26,475 行已备（`human-audit-plan-v1.md`），**0/26,475**；
  必须人类执行，agent 不得冒充。goal 的该硬条件未满足，项目不能声明完成。
- `pending_ruling` 13,089 卡对应 42,685 个 O-DEP 位点：创建 28,268、注册 1,771、
  hint 12,646。创建/注册位点按 `covered_or_pending` 归类，由 O-REG 记录承接（抽查
  `c10000` 的 3 个创建位点均为 `.../values/0#O-REG`）；hint 位点
  （`Duel.Hint`/`Duel.HintSelection`）只有 `struct_slot`；Q8 动作表虽含 `Duel.Hint`，
  但账本给该位点的义务是 O-DEP，full18 未产出 O-ACTION/O-DEP 记录，归属 Q-HINT 未裁定。
  这些不是实例缺口（实例账本全 exact）；未作新裁定，未加记录。
- 覆盖核验只覆盖受检字段；跨语句数据流、运行时值、生命周期语义不在受检范围。

## 5 证据（本文件同目录）

| 文件 | 内容 | SHA-256 |
| --- | --- | --- |
| `full18-acceptance-hpc-v1.json` | 判定 + 逐实例 + 内容摘要 | — |
| `full18-delivery-summary-v1.json` | 交付 summary | `c913bf3e…28187` |
| `full18-content-hpc-v1.json` | 内容核验 summary | `48ba8275…1e584` |
| `full18-instance-ledger-v1.json` | 逐实例账本 summary | `8834f9c8…6bf27` |
| `full18-acceptance-hpc-summary-v1.json` | 判定 summary | `6a86b4cd…5b546` |

`per_script.jsonl` `207eab85…6d521`；`coverage.jsonl` `a1be309c…65ac6`；
`diffs.jsonl` `e3b0c442…b855`（0 字节）；`instances.jsonl` `09776185…510136`；
`scripts.jsonl` `916c861a…d04de`；`manifest.jsonl` `7baf57f3…c10b`。
取回包 `hpc_outputs18.tar.gz`（18,024,486 bytes）在本地 `hpc_runs18/`。

## 6 本文件不表示什么

- **不表示项目完成**：人工抽审 0/26,475；12,646 个 hint 位点的 Q-HINT 归属仍未裁定。
- **不表示 `accepted_clean` 等于全语义证明**：它只表示受检记录与独立复核一致。
- **不表示人工抽审已被代理**：人类执行是硬条件，agent 未冒充。
- **不表示冻结账本或固定语料被改动**：旧交付保留。

**本文件不构成完成声明，也不构成对任何未决裁定的代选。**
