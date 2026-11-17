# 全池 O-DEP 内容核验：合同终点的目标与实参（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第二段：把切片 S 的 C8
（合同终点目标与实参）扩到**全池合同终点的 396,608 次调用**。

前提是 `second-impl-node-correspondence-v1.md` 已证明这些调用行的位置与节点类型
可独立定位；本片在**已定位的行**上核内容。

## 1 范围

| 项 | 定义 |
| --- | --- |
| 合同登记 | `primitive_contract.json` 的 **35 条可调用终点**：31 引擎终点（20 个冒号写法 + 11 个点号写法）+ 4 个库函数域（`aux.AddCodeList`、`aux.EnableChangeCode`、`aux.TRUE`、`bit.band`） |
| 调用选择 | 源码调用经独立映射后，终点名落在上述 35 条里：冒号 → 方法名；点号 → `接收者.方法`；裸调用 → 名字 |
| 选中调用 | **396,608**（13,224 个脚本） |
| 账本欠 `O-DEP` 的调用 | **341,604**（全部逐条核对） |
| 账本不欠 `O-DEP` 的调用 | **55,004**（如实记未判，不算通过） |
| 范围外 | 734 条 `O-DEP` 记录落在上述 35 条之外的调用上（见 §3） |

## 2 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| E0 义务 | 账本行 `obligations` 含 `O-DEP` 才核内容；不含则记 `unjudged_ledger_obligation_absent` | `C8_dep_not_owed`（不欠却有记录） |
| E1 记录基数 | 该指针上 `O-DEP` 记录恰 1 条 | `C8_dep_absent`／`C8_dep_multiple` |
| E2 记录身份 | representation 恰 1 个且 `kind=='dep_record'`；`evidence.source_sha256` == 自算脚本 sha256 | `C8_representation`／`C8_dep_sha_mismatch` |
| E3 目标 | 引擎终点：`ref_kind=='primitive'` 且 `primitive_id` == 合同 id；库函数域：`ref_kind=='function_domain'` 且 `domain_id` == 解析后的库名 | `C8_endpoint_mismatch` |
| E4 实参 | 数目相等；槽号 == 下标；`ptr == <调用指针>/args/<j>`；`value_kind` 与源码独立判定一致；`lit` 按数值相等 | `C8_argc_mismatch`／`C8_arg_slot_mismatch`／`C8_arg_ptr_mismatch`／`C8_arg_kind_mismatch`／`C8_arg_literal_mismatch` |

**E3 的两类目标来自冻结合同自身**：`primitive_contract.json` 把 4 个条目放在
`lib_domain_functions`（`kind=='lib_function'`），其余在 `engine_endpoints`；
`field_contract.json` 的 `dep_record.target.ref_kind` 枚举正是 `{primitive, function_domain}`。
库名解析用 `script/utility.lua` 的赋值 `aux=Auxiliary`（库源码事实，不是从交付反推）。

**实参种类判定（源码侧）**：名字在 `constant.lua` 的 856 个赋值名里 → `const_ref`；
其余名字 → `name`；数字与 `true`/`false` → `lit`；字段/下标/运算/调用 → `expr`；
**字符串与 `nil` → 不判**。

**一处披露（规则修正不是凑相等）**：首轮把 E3 写成「所有终点都比 `primitive_id`」，
结果 2,190 条全部是库函数记录的 `primitive_id == null`（它们用 `domain_id`）。
修正依据是合同条目的 `kind` 与 `field_contract` 的 `ref_kind` 枚举，不是观察哪边相等；
修正后重跑全池，未改动任何数据与旧报告。

## 3 实测结果

| 项 | 值（`[本轮实测]`） |
| --- | --- |
| 脚本 | 13,224 |
| 选中调用 | 396,608 |
| 欠 O-DEP 且核过 | **341,604** |
| `content_proven` | **341,604** |
| `content_failed` | **0** |
| 各 C8 出口 | 全 0（absent/multiple/representation/sha/endpoint/argc/slot/ptr/kind/literal） |
| 实参槽（已判） | **500,154**：`const_ref` 140,521；`expr` 141,018；`lit` 124,490；`name` 94,125 |
| 实参槽（未判） | **25,136**（字符串/`nil` 字面量，种类与字面量未验证） |
| 不欠 O-DEP 的调用 | 55,004（记 `unjudged_ledger_obligation_absent`；这是账本义务覆盖观察，不是内容失败） |
| 范围外记录 | **734** 条 O-DEP 落在 35 条终点之外的调用上 |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`；合同 `primitive_contract.json` |
| 双跑一致 | `summary.json` SHA-256 `cb64e1a11eeb4508e6f1279f6bc19dd8312b631b291b60a827e550d61585ab14` |
| 运行时长 | 约 4 分 |

**734 条范围外记录**（前 2,000 个脚本的抽样归因，共 98 条）：79 条是
`c:IsAbleToGrave()` **方法写法**（合同把该终点登记为 `Card.IsAbleToGrave(c)` 静态写法），
14 条 `getmetatable`、5 条 `ipairs`（合同 `lua_std_primitives`，本片未纳入终点映射）。
这些涉及「静态写法 ↔ 方法写法」与 `lua_std` 是否算依赖终点的口径，未在本片裁定，故不判。

**结论（限缩）**：在 341,604 次欠 `O-DEP` 的合同终点调用上，交付记录的目标、
实参数目与顺序、简单实参的种类与字面量逐项一致；0 条冲突。

## 4 与既有材料的关系

- 既有 `second-impl-dep-content-v1.md` 在校准集上比对 10,915 条 O-DEP 记录；本片把口径
  扩到全池 341,604 次调用，并新增记录身份（`dep_record` 种类、脚本摘要）与两类目标
  （primitive / function_domain）检查。
- 本片依赖节点对应结论；对应与内容是两个独立判据，不互相替代。
- 本片不改冻结合同、冻结语料、交付产物与生产代码。

## 5 本批不表示什么

- **不表示 55,004 条「账本不欠 O-DEP」的调用正确**：它们未被判定；这是 G-dep 覆盖问题，
  不是内容结论。
- **不表示 734 条范围外记录正确或错误**：方法写法 / `lua_std` 的终点口径未裁定。
- **不表示字符串/`nil` 实参正确**：25,136 个槽未判。
- **不表示 `expr` 实参的内容正确**：只核对 `value_kind` 与指针，未比较表达式内部结构。
- **不表示其它义务正确**：`O-IDENT`、`O-REG`、`O-DECL-ATTR`、`O-TRIGGER`、`O-CONDITION`、
  `O-TARGET`、`O-COST`、`O-LIMIT`、`O-DURATION` 不在本片。
- **不表示执行顺序、运行时取值、跨语句数据流**。
- **不表示全池验收**：本片只覆盖一个义务族的一个子集。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_dep \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、终点表规模、计数、范围外样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（30 项，含 6 项 O-DEP 判据）。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
