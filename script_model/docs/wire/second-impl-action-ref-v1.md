# 全池 O-ACTION 记录核验（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第九段。`O-ACTION` 只有 418 条
`record_exact` 记录（其余 9,976 条是 `same_ptr`），本片核有记录部分的终点与实参。

## 1 范围与分母

| 项 | 值 |
| --- | --- |
| `O-ACTION` 开放实例 | 10,394 |
| 同指针有记录（`record_exact`） | **418**（本片判定） |
| `same_ptr`（无本义务记录，未判） | 9,976 |

418 与 `instance-ledger-v1.md` 的 `O-ACTION` `record_exact` 逐数对齐。
9,976 条没有记录是动作原子表覆盖问题（Q8），不是本片能判的内容。

## 2 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| A1 记录身份 | representation 恰 1 个且 `kind=='action_ref'`；`evidence.source_sha256` == 自算脚本 sha | `C17_representation`／`C17_sha_mismatch` |
| A2 调用 | `evidence.source_ptr` 上是已映射的调用 | `C17_call_absent` |
| A3 终点 | 调用经冻结合同映射后的 primitive id == `payload.primitive_id` | `C17_primitive` |
| A4 实参 | 数目/槽号/指针/种类/字面量与源码一致（与 O-DEP 共用 `_arg_check`） | `C8_argc_mismatch`／`C8_arg_slot_mismatch`／`C8_arg_ptr_mismatch`／`C8_arg_kind_mismatch`／`C8_arg_literal_mismatch` |

**未判**：终点不在合同（`action_endpoint_out`）、实参是字符串/`nil`、`effect_note`、`reason`。

## 3 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 判定记录 | **418** |
| `content_proven` | **418** |
| `content_failed` / `content_unjudged` | 0 / 0 |
| 未判实参槽 | 0 |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`；交付 `pool_delivery_full9` |
| 双跑一致 | `summary.json` SHA-256 `816fbf8921812437138e71d99a5a9b307acc5c43ef97791f8c241ba75302ea07` |
| 运行时长 | 约 2 分 50 秒 |

## 4 本批不表示什么

- **不表示 9,976 条 `same_ptr` 实例正确或错误**：没有动作记录，本片不判（Q8）。
- **不表示 `effect_note`／`reason` 正确**：未判。
- **不表示运行时动作语义**：只核静态终点与实参。
- **不表示其它义务正确**。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_action \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（77 项，含本族 4 项）。

**本文件不构成条款、不构成实施授权，也不构成对 Q8 动作原子表的代选。**
