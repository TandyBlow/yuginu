# 冻结总账与 backlog 一致性核验（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第十五段。总目标是"以现有 2,647,430 个
开放实例、17 组缺口建立起始账本"；本片核这本账**内部**是否自洽、与 `backlog.json`
是否逐组对齐。不重算分母。

## 1 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| L1 id 形态 | 每条 `translation[].id` == `<path>#<ptr>#<obligation>`，或带一个非空角色后缀 `<...>#<role>` | `C23_id_format` |
| L2 id 唯一 | 全账本 id 无重复 | `C23_id_duplicate` |
| L3 义务码 | `obligation` ∈ backlog 登记的 15 个义务码 | `C23_obligation` |
| L4 状态 | `status ∈ {gap, unproven, translated, not_applicable}` | `C23_status` |
| L5 gap 归属 | `gap/unproven` ⇒ `gap_id` ∈ 17 组；其余状态不得带 `gap_id` | `C23_gap_id`／`C23_closed_with_gap` |
| L6 分组计数 | 每组 open 实例数 == backlog `call_sites`；每组去重卡数 == backlog `cards` | `C23_group_count`／`C23_group_cards` |

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 总账行 | **1,212,575** |
| `translation` 条目 | **2,694,607** |
| 带角色后缀的 id | **122,307**（8 种：`effect_code_contextual` 33,580、`handler_operation` 21,239、`handler_target` 19,660、`handler_condition` 12,929、`effect_count_limit` 11,727、`handler_value` 9,685、`effect_duration` 8,280、`handler_cost` 5,207） |
| `C23_*` 冲突 | **全 0**（形态/重复/义务码/状态/gap/分组计数/卡数） |
| 17 组计数与 `backlog.json` | **17 / 17 相等**（含 `G-dep` 563,622、`G-helper` 13,112、`G-dynamic` 268 三组同为 O-DEP 拆分） |
| 17 组去重卡数与 backlog | **17 / 17 相等** |
| 开放实例合计（由逐组相等推得） | 2,647,430 |
| 输入身份 | 账本 `83c250…3d8ae8`；backlog `560fc254…`（自算） |
| 双跑一致 | `summary.json` SHA-256 `7e7955c8f165884b2e2959df3c8e17095e299b94d993a68814137f16bc3edf3d` |
| 运行时长 | 约 59 秒 |

## 3 结论与边界

- 冻结总账在 id 形态、唯一性、义务码、状态、gap 归属、分组计数六个维度上**自洽**，
  并与 backlog 的 17 组逐组对齐；分母不可动这一条由逐组相等与条目总数共同支撑。
- 带角色后缀的 id 不是格式错误：同一节点上的同义务多实例（handler、trigger 等）用
  `#<role>` 区分；本片把该约定登记为**观测**，不是合同条文。

## 4 本批不表示什么

- **不表示账本内容正确**：`translated`／`not_applicable` 的取值是否成立、某个位点该不该
  开放，不在本片。
- **不表示 backlog 的 `source_ptrs` 完备**：每组只冻结 20 个样本，不是全集。
- **不表示 Ω roster 完整**：只核了总账内部与 backlog 的一致性。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.ledger_integrity \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、17 组对照、id 角色直方图、差异样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（116 项，含本片 6 项）。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
