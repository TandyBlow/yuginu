# payload 必填键审计（v1，已执行）

2026-11-18。现有 `verify_pool_delivery.py` 检查「payload 键 ⊆ 合同键集」与值类型，
但**不检查必填键缺失**：合同 `common.type_expr` 规定未标 `(opt)` 的字段必填，缺键的
payload 仍能通过「键不多、类型对」两项。本片补这一机器侧缺口。

## 1 判据

独立解析 `closure_contract/field_contract.json` 的 `payload_types`：

- 顶层与嵌套对象：未标 `(opt)` 的键必须存在；标 `(opt)` 的键可缺；
- 数组：逐元素递归；
- union：值为对象时按对象分支递归（`T|null` 的 null 分支不要求键）；
- 只判**存在性**，不判值类型（类型由现有核验器负责）。

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 记录 | **2,237,095** |
| representation | **2,237,095** |
| 合同 payload 类型 | 13 种，全部可解析 |
| 未知 kind | 0 |
| 必填键缺失的 payload | **0** |
| 双跑一致 | `summary.json` SHA-256 `6959c1824ca1a604d2373b8e6ec0b73ea9e39d853fc4b66e3226c3e8acdb01e2` |
| 运行时长 | 约 25 秒 |

## 3 控制

单元测试 4 项（`tests/test_payload_key_audit.py`）：

| 构造 | 预期 |
| --- | --- |
| 完整 payload（含可选键缺失） | 无缺失 |
| 缺顶层必填键 | 报 `k.a` |
| 嵌套对象与数组元素缺必填键 | 报 `k.b.c`、`k.e[0].f` |
| union 对象分支缺键 / null 分支 | 前者报缺，后者不报 |

无交付产物整件篡改控制；这是判据级控制。0 缺失不等于 payload 值正确。

## 4 本批不表示什么

- **不表示值类型正确**：类型违规由现有核验器单独报告，本片不处理、不吸收。
- **不表示 payload 语义正确**：只判键存在。
- **不表示顶层记录字段（id/evidence/deps 等）完整**：本片只审 `payload`；
  顶层字段由 `verify_pool_delivery.py` 的既有检查覆盖。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.payload_key_audit --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
