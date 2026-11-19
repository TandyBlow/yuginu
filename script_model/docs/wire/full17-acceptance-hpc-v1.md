# full17 全池验收（HPC，2026-11-19）

本文件记录 Q-CONTRACT-DOMAIN `domain_call_slot` 后的 full17：交付、全池内容核验、
**同代逐实例账本**、逐脚本判定。**用户 2026-11-19 已追加裁定**：12 个结构覆盖实例按完成计；26,475 条人工抽审要求取消。
本文件保留机器验收证据（12 个 `record_same_ptr`、0/26,475 原样），完成声明按用户修订条件。

## 1 交付与作业

| 项 | 值 |
| --- | --- |
| 交付 | `script_model/_out/pool_delivery_full17`（作业 `266488` 生成） |
| 生成作业 | `266488`，2026-11-19 02:31:54 起；**2h 限制在内容核验阶段超时**，但交付已完成 |
| 核验作业 | `266730`（eval-only，不重生成），2026-11-19 12:14–12:53 CST |
| 卡片 / 记录 | **13,224 / 2,647,418** |
| 合同版本 | `criteria-v6` / `primitives-v4` / `fields-v6` |
| `manifest_sha256` | `d5b866bdb3b057065bb4815e70d8b88ced9d6318b9e7cd8f0446b0b5d600efd5` |
| 内容核验 | 13,224 脚本、2,647,418 记录、**agrees 2,647,418**、unjudged **0**、**differs 0** |
| 逐实例账本 | 2,647,430 实例；`record_exact` **2,647,418**、`record_same_ptr` **12**、`no_record` **0** |
| 逐脚本判定 | **13,224 accepted_clean**；blocked **0**、unverified **0**；`pending_ruling` 13,089 卡 |

## 2 与 full16 的差

| 项 | full16 | full17 |
| --- | --- | --- |
| 记录 | 2,646,894 | **2,647,418**（+524 动态调用 `domain_call_slot`） |
| `record_same_ptr` | 536 | **12** |
| `no_record` | 0 | 0 |
| `differs` | 0 | 0 |
| blocked / unverified / clean | 0 / 0 / 13,224 | 0 / 0 / **13,224** |

## 3 剩余 12 个 `record_same_ptr`

都是 `dynamic_call` 的**非调用链子表达式**（如
`c22398665.RitualCheck/.../values/0/lhs/lhs/lhs`、`procedure.lua`
`Auxiliary.RitualCheck/.../lhs/lhs`）：指针本身不是 `Invoke`/`Call`，
`domain_call_slot` 的 `call_ptr` 不能指到它，不能编造。这 12 个由同指针的
`O-REPR-STRUCT` 结构原子覆盖，按 `other_obligation_same_ptr` 记为待裁定项；
本地对 full16 的 536 个 same_ptr 重放已确认 524 个可覆盖、12 个不可覆盖。

## 4 独立复核（本地，`[本轮实测]`）

- `scripts.jsonl`：13,224 行，`accepted_clean` 13,224，blocked 0，unverified 0。
- `per_script.jsonl`：13,224 行，`differs` 合计 0，status 合计 `agrees` 2,647,418。
- `diffs.jsonl`：0 字节（SHA-256 `e3b0c442…b855`）。
- 逐实例账本：`no_record` 0；`record_same_ptr` 12。

## 5 用户 2026-11-19 追加裁定与完成状态

- **裁定 1「结构覆盖算完成」**：12 个非调用链子表达式（`dynamic_call` 的
  `lhs`/`operand`）由同指针 `O-REPR-STRUCT` 结构原子覆盖，按完成计；
  机器账本仍保留 12 个 `record_same_ptr`，不重写。
- **裁定 2「取消人工抽审」**：原 ≥26,475 条分层人工抽审要求取消；
  不表示抽审已执行，agent 不冒充人工签字。
- **完成状态（按修订条件）**：13,224/13,224 `accepted_clean`、0 differs、0 blocked、
  0 unverified、no_record 0；12 个结构覆盖实例按裁定 1 完成。
- 覆盖核验只覆盖受检字段；跨语句数据流、运行时值、生命周期语义不在受检范围。

## 6 证据（本文件同目录）

| 文件 | 内容 | SHA-256 |
| --- | --- | --- |
| `full17-acceptance-hpc-v1.json` | 判定 + 逐实例 + 内容摘要 | — |
| `full17-delivery-summary-v1.json` | 交付 summary | `068fd749…05cd6` |
| `full17-content-hpc-v1.json` | 内容核验 summary | `1444af29…4e114` |
| `full17-instance-ledger-v1.json` | 逐实例账本 summary | `536c3cdc…50f80` |
| `full17-acceptance-hpc-summary-v1.json` | 判定 summary | `61cd653b…27a8` |

`per_script.jsonl` `f3780671…dcf04`；`coverage.jsonl` `baf24584…538f1`；
`diffs.jsonl` `e3b0c442…b855`（0 字节）；`instances.jsonl` `36f36bb3…121379`；
`scripts.jsonl` `e73822d4…f4be0`；`manifest.jsonl` `02998c25…f9d8`。
取回包 `hpc_outputs17_eval.tar.gz`（18,025,265 bytes）在本地 `hpc_runs17_eval/`。

## 7 本文件不表示什么

- **不表示 `accepted_clean` 等于全语义证明**：它只表示受检记录与独立复核一致。
- **不表示 12 个 same_ptr 被机器证明**：它们是结构原子覆盖的边界，按用户裁定 1 完成。
- **不表示人工抽审已执行**：按用户裁定 2 取消；0/26,475 的机器记录保留。
- **不表示冻结账本或固定语料被改动**：full16 及此前产物保留。

**完成声明以用户 2026-11-19 两条追加裁定为前提；本文件本身只提供机器验收证据。**
