# 全池 O-DURATION / O-LIMIT 内容核验（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第四段。覆盖两个小义务族：

- `O-DURATION`：`SetReset(mask[,count])` 的 `duration_slot {mask_members, count}`；
- `O-LIMIT`：`SetCountLimit(count[,code])` 的 `limit_slot {count, code_expr, scope_flags}`。

## 1 范围与分母

| 项 | `O-DURATION` | `O-LIMIT` |
| --- | --- | --- |
| 开放实例 | 8,280 | 11,727 |
| 同指针有记录（`record_exact`） | 8,125 | 11,726 |
| 本片判定 | 8,125 | 11,726 |
| 无本义务记录（`record_same_ptr`） | 155 | 1 |

19,851 = 8,125 + 11,726，与 `instance-ledger-v1.md` 的逐族 `record_exact` 对齐；
156 条 `same_ptr` 实例不在本片（无记录可判）。

## 2 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| U1 记录身份 | representation 恰 1 个且 kind 为 `duration_slot`／`limit_slot`；`evidence.source_ptr` 命中调用；`source_sha256` == 自算脚本 sha256 | `C12_representation`／`C12_sha_mismatch` |
| U2 掩码（DURATION） | mask 表达式**不含减法**时：`mask_members` == 源码里的常量名**按源码顺序**；含减法时**不判**（见 §4） | `C12_mask_mismatch` |
| U3 计数（DURATION） | 第二实参是整数字面量 ⇒ `count` 相等；无第二实参 ⇒ `count` 必须为 null；动态实参（名字/表达式）⇒ 不判 | `C12_count_mismatch`／`C12_count_unexpected` |
| U4 计数（LIMIT） | 第一实参是整数字面量 ⇒ `count` 相等；否则不判 | `C12_limit_count_mismatch` |
| U5 码表达式（LIMIT） | 无第二实参 ⇒ `code_expr` 必须为 null；有则 `ptr == <ptr>/args/1`，常量名 ⇒ `value_kind=='const_ref'` 且值相等，其余 ⇒ `value_kind=='expr'` | `C12_limit_code_missing`／`C12_limit_code_unexpected`／`C12_limit_code_ptr`／`C12_limit_code_kind`／`C12_limit_code_value` |

`limit_slot.scope_flags` 未判：它取决于调用点上下文语义，本片没有独立判据。

## 3 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 判定记录 | 19,851 |
| `content_proven` | **19,770** |
| `content_failed` | **0** |
| `content_unjudged` | **81** |
| 掩码 proven | 8,057 |
| 掩码含减法（未判） | 67 |
| 掩码表达式判不了（含调用/下标等） | 1 |
| 计数 proven（字面量） | 12,140 |
| 计数无第二实参且 `count=null`（proven） | 7,698 |
| 计数动态（未判） | 13 |
| `code_expr` proven | 8,471 |
| 无第二实参且 `code_expr=null`（proven） | 3,255 |
| 各 `C12_*` 冲突 | 全 0 |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`；交付 `pool_delivery_full9` |
| 双跑一致 | `summary.json` SHA-256 `e2f69fc610f12351b397cc1cb68ddbff58d4d5595a92353285ca9054ebac8030` |
| 运行时长 | 约 2 分 45 秒 |

## 4 67 条含减法的掩码：观测与未判（规则校准披露）

源码形如 `RESET_EVENT+RESETS_STANDARD-RESET_TOFIELD+RESET_PHASE+PHASE_END`，
交付的 `mask_members` 只列**减号之后**的项（`['RESET_PHASE','PHASE_END']`），
不列 `RESET_EVENT`／`RESETS_STANDARD`。67 条全部呈现这一模式（例见
`script/c11738489.lua`、`script/c12451640.lua`、`script/c15735108.lua`、`script/c18861006.lua`）。

- 冻结合同对 `mask_members` 的措辞是「逐个列出的掩码成员」，**没有定义减法语义**；
  按位运算看，减法只清掉被减项对应的位，其余正项仍在掩码里。
- 首轮把"必须列出全部正项"写成失败出口，得 67 条冲突；本片**改为未判**，理由是该语义
  没有合同依据，不是为了让数字归零。67 条观测与样本路径保留在证据 JSON 的计数里。
- 若后续裁定「`mask_members` 只表示增量项」，这 67 条可按新判据重跑；若裁定「应列全部
  正项」，它们就是 67 条真实缺陷。**本批不代选。**

## 5 本批不表示什么

- **不表示 156 条无记录实例已覆盖**（155 + 1 条 `same_ptr`）。
- **不表示含减法掩码正确**：67 条未判；其语义待裁定。
- **不表示动态计数正确**：13 条未判（第二实参是名字/表达式）。
- **不表示 `scope_flags` 正确**：未判。
- **不表示其它义务正确**：本片只覆盖 `O-DURATION` 与 `O-LIMIT`。
- **不表示运行时语义**：掩码/计数只按源码字面与常量表判。
- **不表示全池验收**。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_slots \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（49 项，含本族 9 项）。

**本文件不构成条款、不构成实施授权，也不构成对 `mask_members` 减法语义的代选。**
