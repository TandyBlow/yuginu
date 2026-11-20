# full14 全池验收（HPC，2026-11-19）

本文件记录 Q-§7 B/C/D + A-3 + Q10 + Q7 + Q8 后的 full14：全池内容核验、
**按 full14 同代重生成的逐实例账本**、逐脚本判定。**项目仍未完成**：353,076 个
`record_same_ptr` 仍是 Q-CONTRACT-DOMAIN 待裁定项，26,475 条人工抽审未开始。

## 1 交付与作业

| 项 | 值 |
| --- | --- |
| 作业 | `266377`（`cpu`，64G，`hpccpu01`），2026-11-19 00:05:48–00:40:37 CST |
| 交付 | `script_model/_out/pool_delivery_full14` |
| 卡片 / 记录 | **13,224 / 2,294,354** |
| 合同版本 | `criteria-v6` / `primitives-v4` / `fields-v5` |
| `manifest_sha256` | `e0bdec20062b81256d34713616299c9315aa32aeee91ed4796e0a952814986eb` |
| 内容核验 | 13,224 脚本、2,294,354 记录、**agrees 2,294,354**、unjudged **0**、**differs 0** |
| 逐实例账本 | 2,647,430 实例；`record_exact` **2,294,354**、`record_same_ptr` **353,076**、`no_record` **0** |
| 逐脚本判定 | **13,224 accepted_clean**；blocked **0**、unverified **0**；`pending_ruling` 13,204 卡 |

`full14` 相对 full12：记录 2,250,343 → **2,294,354**（+44,011）；`no_record` 130 → **0**；
blocked 113 → **0**；unverified 13,068 → **0**。

## 2 独立复核（本地，`[本轮实测]`）

- `scripts.jsonl`：13,224 行，`accepted_clean` 13,224，`blocked` 0，`unverified` 0。
- `per_script.jsonl`：13,224 行，`differs` 合计 0，status 合计 `agrees` 2,294,354。
- `diffs.jsonl`：0 字节（SHA-256 `e3b0c442…b855`）。
- 逐实例账本：`no_record` 0；`record_same_ptr` 353,076 全部 `other_obligation_same_ptr`。

## 3 仍未完成（不代选）

- **Q-CONTRACT-DOMAIN**：353,076 个 `record_same_ptr` 实例（O-DEP 229,202、O-IDENT
  109,192、O-DECL-ATTR 6,031、O-TRIGGER 4,465、O-OPERATION 2,992、O-TARGET 467、
  O-REG 438、O-DURATION 155、O-CONDITION 58、O-COST 3、O-LIMIT 1、O-UNCLASSIFIED 72）
  只有结构原子/兄弟义务覆盖，`domain_call_slot` 载荷与码册尚未实现；这是
  `accepted_clean` 之外的**待裁定语义**，不得读成已证明。
- **O-UNCLASSIFIED-GAP** 72 个 `needs_review` 实例仍是 `record_same_ptr`。
- **人工抽审** ≥26,475 条：人类执行，未开始；agent 不得冒充。
- 覆盖核验只覆盖受检字段；跨语句数据流、运行时值、生命周期语义不在受检范围。

## 4 证据（本文件同目录）

| 文件 | 内容 | SHA-256 |
| --- | --- | --- |
| `full14-acceptance-hpc-v1.json` | 判定 + 逐实例 + 内容摘要 | — |
| `full14-delivery-summary-v1.json` | 交付 summary | `2134a101…3985d` |
| `full14-content-hpc-v1.json` | 内容核验 summary | `657c088e…e5bd` |
| `full14-instance-ledger-v1.json` | 逐实例账本 summary | `6c819d90…d6a0` |
| `full14-acceptance-hpc-summary-v1.json` | 判定 summary | `9567e183…c950` |

`per_script.jsonl` `6ef4fb3e…f303`；`coverage.jsonl` `a83d02cc…b8f7`；
`diffs.jsonl` `e3b0c442…b855`（0 字节）；`instances.jsonl` `fc1ac7ef…7fe2`；
`scripts.jsonl` `4b867454…a6b4`；`manifest.jsonl` `67e2ff3b…71fd`。
取回包 `hpc_outputs14.tar.gz`（18,913,253 bytes）在本地 `hpc_runs14/`。

## 5 本文件不表示什么

- **不表示项目完成**：Q-CONTRACT-DOMAIN 待裁定项、72 个 unclassified gap、
  26,475 条人工抽审未做。
- **不表示 `accepted_clean` 等于全语义证明**：它只表示受检记录与独立复核一致。
- **不表示 `record_same_ptr` 已证明**：它们是待裁定覆盖。
- **不表示冻结账本或固定语料被改动**：full12 及此前产物保留。

**本文件不构成完成声明，也不构成对任何未决裁定的代选。**
