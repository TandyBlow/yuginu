# 校准集对应核验：G-dynamic 268 + G-review 72（v1，已执行）

2026-11-17 接任批次，接在 `second-impl-correspondence-v1.md`（切片 S）之后。
本文件把「源码调用点 ↔ 账本行」的对应判据接到 **G-dynamic / G-review 校准集**，
只判**同一次出现**，不判闭合——闭合需要 `Q-G1`…`Q-G3` 裁定（`gfamily-calibration-v1.md`）。

## 1 输入与映射规则

| 项 | 值 |
| --- | --- |
| 站点集合 | `second-impl-slice-v1.json`（独立提取端已固化的 340 条；本文件不重算集合） |
| 站点形状 | `call_of_call` 262（`aux.NecroValleyFilter` 259、`aux.RitualUltimateTarget` 2、`aux.RitualUltimateOperation` 1）、`index_call` 6、`field_call` 72（`Duel.RDComplete` 42、`Duel.CalculateDamage` 30） |
| 涉及脚本 | 319（250 G-dynamic ∪ 70 G-review，交集 1；含 `procedure.lua`／`utility.lua` 两个公共库） |
| 源码包 SHA-256 | `daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef` |
| 冻结账本 SHA-256 | `83c2502983c9cbfeed6bc1ef07a8b2eef7743c903b071089c589de23b53d8ae8` |

**指针映射**：`correspondence_map.py` 把源码 AST 逐节点映射到 V2 指针，字段名取自固定
schema `script_model/format/schema/atom_effect_v2.schema.json`（`A-3` 允许作词表），
由 `test_correspondence_map.py::SchemaPinTests` 逐字段钉住。表外形态记
`mapping_undefined:<kind>`，不猜。

路径规则与切片 S 同源，并补齐表达式/控制流：`/branches/<k>/cond`、`/branches/<k>/body/body/<i>`、
`/orelse/body/<i>`、`/values/<j>`、`/lhs`、`/rhs`、`/operand`、`/expr`（`Paren`）、
`/callee`、`/args/<j>`、`/obj`、`/key`、`/iter_exprs/<j>`、`/body`（循环/FuncLit）。

## 2 判据（站点级）

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| **T1 定位** | 用 `(function, line, call_text)` 在独立映射结果中**恰有一处**命中 | `T1_site_not_found`／`T1_site_ambiguous` |
| **T2 行** | 独立算出的指针上恰有一行；`node_kind=='Call'`；`span==所在语句起始行`；`callee.form` 与形状一致（`chained_call`／`dynindex`／`field`）；`field_call` 还须 `receiver`／`method` 一致 | `T2_row_absent`／`T2_row_multiple`／`T2_kind_mismatch`／`T2_span_mismatch`／`T2_form_mismatch`／`T2_field_mismatch` |
| **T3 结构载荷** | 该行 `O-REPR-STRUCT` 条目恰 1 条；交付中该 `id` 记录恰 1 条；`evidence.source_ptr`／`source_sha256` 一致；`struct_slot` 的 `node_kind=='Call'`、`child_keys==['callee','args']` | `T3_key_absent`／`T3_key_multiple`／`T3_record_absent`／`T3_record_multiple`／`T3_record_ptr_mismatch`／`T3_record_sha_mismatch`／`T3_representation`／`T3_struct_node_kind`／`T3_struct_child_keys` |
| **T4 反向** | 这 319 个脚本里，独立映射出的 `Call`/`Invoke` 指针集合与账本同 kind 行的指针集合**双向相等** | `T4_unmatched_ledger`／`T4_unmatched_source` |

`span` 口径：表达式级节点取**最近祖先语句起始行**（`anchors.span_semantics` 自述口径）；
本片不单独证明该口径，只在 24,337 个节点上验证它与源码一致。

## 3 实测结果

| 项 | 值（`[本轮实测]`） |
| --- | --- |
| 站点 | **340** |
| T1 定位 | 340/340 唯一命中 |
| T2 行 | **340/340 proven**，0 disproven，0 unproven |
| T3 结构载荷 | **340/340 proven** |
| T4 反向 | mapped 24,337 / ledger 24,337 / **unmatched_source 0 / unmatched_ledger 0**，319 个脚本 0 差异 |
| 字段冲突 | `span`／`callee.form`／`receiver`／`method` 0 条 |
| 映射表外 | 16 个 `table_name_field` 子树；这些子树内没有 `Call`/`Invoke` 节点（否则 T4 会出现 `unmatched_ledger`，实测 0） |
| 双跑一致 | `sites.jsonl` SHA-256 `7aecefc6c968e8b93cfbbcdb1b56947fa35c9126548da5124643b5319357c95a`；`summary.json` SHA-256 `9782677c1c8e65e0f930001bc61e133de8cc74d52e9d0ecad20204c54fe350d5` |

**这条结果比切片 S 强在哪**：切片 S 只覆盖「语句位置、简单名接收者的冒号调用」；
本片覆盖 `if` 条件/分支、循环、`orelse`、`BinOp`、`Paren`、`FuncLit`、`Call`/`Invoke`/`Field`/`DynIndex`
的任意嵌套，并且对 319 个脚本做了**全调用节点双向覆盖**——不是只对 340 个站点做点验。

## 4 负控制（先写预期，后跑）

| 编号 | 类别 | 构造 | 独立预期 | 实测 | 归因 |
| --- | --- | --- | --- | --- | --- |
| **K6** | 漏译 | 删除 `script/c10426067.lua#/functions/s.thop/body/body/1/branches/0/cond/rhs#O-REPR-STRUCT` | `T3_record_absent` | `T3_record_absent` | 位置与形状仍对，缺的是记录 |
| **K7** | 错目标 | 把同一行的 `callee.form` 由 `chained_call` 改为 `field` | `T2_form_mismatch` | `T2_form_mismatch` | 行还在，但形状证明它不是我这次调用的形态 |
| **K8** | 增译 | 在 `<站点>/args/999` 插入一条 `Call` 行 | `T4_unmatched_ledger` | `T4_unmatched_ledger` | 反向覆盖捕获账本里没有源码出处的行 |
| **K9** | 错位置 | 把站点行挪到同脚本另一处调用指针 | `T2_row_absent` | `T2_row_absent` | 原位置缺行；只有「存在一条行」过不了 |

**错参在此不可测**：这 340 个站点的终点都不在冻结合同的 40 条终点内，交付没有 `O-DEP`
记录，实参无处对照。**该类负控制由切片 S 的 K2 覆盖**（对合同终点调用）；本片不重复，也不假装做过。

## 5 本批不表示什么

- **不表示 G-dynamic / G-review 已闭合**：闭合仍需 `Q-G1`（高阶调用表示）、`Q-G2`（下标被调）、
  `Q-G3`（两个引擎终点入合同）裁定；本片只证明「这 340 个账本行确实对应源码里这次调用」。
- **不表示整卡完成**：250 + 70 张卡的 94,987 个其它开放实例不在本片范围。
- **不表示内容全对**：只核对了 `O-REPR-STRUCT` 的结构载荷；`O-DEP`（这些终点无合同条目）、
  `O-IDENT`、`O-DECL-ATTR` 等未判。
- **不表示映射覆盖全部 Lua 形态**：16 个 `table_name_field` 子树表外；嵌套函数声明表外；
  `goto`/`label`/`break` 无子节点但未参与本片调用路径。
- **不表示 `span_semantics` 口径已获条款**：它仍是既有材料自述的实测口径。
- **不表示生产代码或冻结合同有任何改动**：本批只读；新代码在 `docs/wire/slice_stage/`。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_calibration \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `sites.jsonl`（340 行）与 `summary.json`（输入身份、站点判定、反向覆盖、控制）。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（18 项，含 schema 字段钉住与站点级判据）。

**本文件不构成条款、不构成实施授权，也不构成对 Q-G1…Q-G3 的裁定。**
