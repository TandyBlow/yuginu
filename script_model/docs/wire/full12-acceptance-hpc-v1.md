# full12（Q-§7 批次）全池验收（HPC，2026-11-18）

本文件记录 Q-§7 库返回效果认领后的 full12：全池内容核验、**按 full12 重生成的逐实例账本**、
逐脚本判定。**项目仍未完成**：113 卡 blocked、13,068 卡 unverified、26,475 条人工抽审未开始。

## 1 交付与作业

| 项 | 值 |
| --- | --- |
| 交付 | `script_model/_out/pool_delivery_full12` |
| 卡片 / 记录 | **13,224 / 2,250,343**（full11 +23） |
| 未认领开放实例 | 397,087（full11 397,110 −23） |
| `manifest_sha256` | `a586cc16ef7824ceaaf48d977da18a1398fdb228105d5ffda33e42296e03a6f0` |
| 内容核验 | job `263912`：13,224 脚本、2,250,343 记录、agrees **2,155,651**、unjudged 94,692、**differs 0** |
| 逐实例账本 | job `264326`：`record_exact` 2,250,343／`record_same_ptr` 396,957／`no_record` **130** |
| 逐脚本判定 | job `264326`：**43 clean / 13,068 unverified / 113 blocked** |

## 2 与 full11 的差

| 项 | full11 | full12 |
| --- | --- | --- |
| blocked / unverified / clean | 136 / 13,045 / 43 | **113 / 13,068 / 43** |
| `no_record` 实例 | 153（O-REG）＋13,224（O-FIDELITY，full9 账本口径） | **130**（O-FIDELITY 已全部有记录） |
| Q-§7 认领 | 0 | **23** 个 O-REG 实例（23 卡从 blocked 转 unverified） |
| `differs` | 0 | **0** |

`c12157563`（`aux.AddRitualProcEqual2` → `procedure.lua` → `AddRitualProcUltimate`）已不在
blocked 名单。剩余 130 个 `effect_key_without_records` 分布在 113 卡，是库 helper 未满足
证明规则的部分。

## 3 必须记住的口径坑

第一次 full12 acceptance（job `263912`）用的是 **full9 生成的 `instances.jsonl`**，仍显示
136 blocked；job `264326` 按 full12 重生成逐实例账本后才是 **113**。
**规则：逐实例账本必须与被验收交付同一代重生成**；否则新记录不会被计入。
full11 acceptance 的 136 对 full11 成立（full11 无 Q-§7 新记录），但不能拿来判断 full12。

## 4 剩余未判（不代选）

- 113 blocked：全部 `instance_no_record`（Q-§7 未证明的 helper）；需逐条分析返回形态。
- 13,068 unverified：`receiver_grounded_only` 88,427（A-3）、
  `endpoint_not_in_contract` 6,208（Q10）、`rule_unchecked` 57。
- `record_same_ptr` 396,957：只有结构原子覆盖的实例（Q-CONTRACT-DOMAIN）。
- 26,475 条人工抽审：人类执行，未开始。

## 5 证据（本文件同目录）

| 文件 | 内容 | SHA-256 |
| --- | --- | --- |
| `full12-delivery-summary-v1.json` | 交付 summary | — |
| `full12-content-hpc-v1.json` | 内容核验 summary | `813fbded…bb1f8` |
| `full12-instance-ledger-v1.json` | 逐实例账本 summary | `a6bdc16b…2d38a` |
| `full12-acceptance-hpc-v1.json` | 判定 summary | `9e81acf1…98ee4` |
| `full12-acceptance-hpc-blocked-v1.txt` | 113 卡清单 | — |

`per_script.jsonl` `d54823c4…63d3e`；`coverage.jsonl` `6b5ab8e1…868d1a`；
`diffs.jsonl` `c4387ac1…55aea`；`acceptance12b/scripts.jsonl` `1d634580…3559b`；
`instances.jsonl` 2,647,430 行。取回包 `hpc_outputs12.tar.gz`（3,535,496 bytes）与
`hpc_outputs12b.tar.gz`（16,121,747 bytes）在 HPC `~/yuginu/runs/`。

## 6 本文件不表示什么

- **不表示项目完成**：113 blocked + 13,068 unverified + 人工抽审未开始。
- **不表示剩余 113 卡无法闭合**：是证明规则未覆盖的形态，需逐条分析。
- **不表示未判字段已被证明**：A-3／Q10 仍是未判。
- **不表示全语义验收**：跨语句数据流、运行时值、生命周期语义等不在受检范围。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
