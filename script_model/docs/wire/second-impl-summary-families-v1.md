# summary `by_family` 三面对账（v1，已执行）

2026-11-18。交付 `summary.json` 的 `by_family`（claimed/unclaimed/total）是认领率口径；
现有核验器只核 `cards` 与 `records` 总数。本片把它与 manifest 逐族求和、账本 open
实例逐族计数、以及自身算术三面对账。

## 1 判据

| 项 | 判据 | 失败出口 |
| --- | --- | --- |
| claimed | summary `claimed` == manifest 各行 `by_family` 之和 | `claimed_mismatch` |
| total | summary `total` == 账本 `translation[].status ∈ {gap, unproven}` 逐义务计数 | `total_mismatch` |
| 算术 | `claimed + unclaimed == total` | `arithmetic_mismatch` |

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| family | **15** |
| manifest claimed 合计 | **2,237,095** |
| 账本 open 合计 | **2,647,430** |
| 三类不一致 | **0／0／0** |
| 双跑一致 | `summary.json` SHA-256 `510f7795c93f1f58522662ae12c64bc9abf7e0f19f962614a82e25f290db75d3` |

## 3 控制

单元测试 2 项（`tests/test_summary_family_audit.py`）：三面全符；claimed 多算 1 与算术
不平各命中对应出口，total 对齐时不误报。

无交付产物整件篡改控制；这是判据级控制。

## 4 本批不表示什么

- **不表示逐卡逐族计数正确**：由 `second-impl-manifest-families-v1.md` 核。
- **不表示认领记录内容正确**：只核计数口径。
- **不表示未认领实例可闭合**：`unclaimed` 是测量，不是缺陷判定。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.summary_family_audit --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
