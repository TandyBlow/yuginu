# 全池 O-TRIGGER 码槽核验（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第八段。`O-TRIGGER` 只有 699 条
`record_exact` 记录（其余 32,881 条是 `same_ptr`，没有本义务记录），本片对**有记录的**
699 条核 `code_slot` 的两个可由源码确定的字段。

## 1 范围与分母

| 项 | 值 |
| --- | --- |
| `O-TRIGGER` 开放实例 | 33,580 |
| 同指针有记录（`record_exact`） | **699**（本片判定） |
| `same_ptr`（无本义务记录，未判） | 32,881 |

699 与 `instance-ledger-v1.md` 的 `O-TRIGGER` `record_exact` 逐数对齐。
**32,881 条没有记录**是码册覆盖问题（Q7），不是本片能判的内容。

## 2 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| T1 记录身份 | representation 恰 1 个且 `kind=='code_slot'`；`evidence.source_sha256` == 自算脚本 sha | `C16_representation`／`C16_sha_mismatch` |
| T2 调用 | `evidence.source_ptr` 上是 `SetCode(...)` 调用 | `C16_call_shape` |
| T3 码 | `payload.code` == 源码 `SetCode` 第一实参：常量名逐字相等；整数字面量按十进制字符串相等 | `C16_code` |
| T4 效果类型 | `payload.effect_type` == 同函数、同接收者的某个 `SetType(...)` 实参文本（精确或去空格后相等） | `C16_effect_type` |

**未判**：`code_class`（需要码册/分类规则，Q7）、`assembly_ctx`（property/range/target_range
的装配语义）、以及源码实参不是常量/整数的情形。

## 3 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 判定记录 | **699** |
| `code` proven | **699** |
| `effect_type` proven | **699** |
| `content_proven` | **699** |
| `content_failed` / `content_unjudged` | 0 / 0 |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`；交付 `pool_delivery_full9` |
| 双跑一致 | `summary.json` SHA-256 `888e7486b61aa3d5fdb4f86850ffec6607fc1d84b2789ba68b092d1e28a78173` |
| 运行时长 | 约 2 分 44 秒 |

## 4 本批不表示什么

- **不表示 32,881 条 `same_ptr` 实例正确或错误**：它们没有触发码记录，本片不判。
- **不表示 `code_class` 正确**：未判（码册/分类规则未裁定，Q7）。
- **不表示 `assembly_ctx` 正确**：未判。
- **不表示运行时触发语义**：只核静态码与效果类型文本。
- **不表示其它义务正确**。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_trigger \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（73 项，含本族 4 项）。

**本文件不构成条款、不构成实施授权，也不构成对 Q7 码册范围的代选。**
