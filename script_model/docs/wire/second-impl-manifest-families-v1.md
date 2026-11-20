# manifest `by_family` 逐族对账（v1，已执行）

2026-11-18。`verify_pool_delivery.py` 只核「`by_family` 之和 == 记录数」；逐族计数若
互相补偿（一多一少）求和仍可相等。本片逐卡逐族比对 manifest 声明与实际记录义务分布。

## 1 判据

对每张卡：manifest 行 `by_family[义务]` == 该卡记录文件内 `obligation` 的实际条数；
键集也须一致（一侧为 0 视为差异）。只比计数，不比重。

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 卡 | **13,224** |
| 逐卡×族检查 | **117,764** |
| 不一致卡／族 | **0／0** |
| 双跑一致 | `summary.json` SHA-256 `2f88476d14ebe8250710e39a652b6e5e47dbb63ef42e5cfce3bbe3958a4dfb0f` |
| 运行时长 | 约 20 秒 |

## 3 控制

单元测试 2 项（`tests/test_manifest_family_audit.py`）：完全一致；一多一少（O-DEP 2→3、
O-IDENT 1→0）被逐族捕获（补偿性错配无法通过求和检查，但本片会报两族差异）。

无交付产物整件篡改控制；这是判据级控制。

## 4 本批不表示什么

- **不表示 manifest 的 `sha256`／`bytes`／`records` 正确**：这些由
  `verify_pool_delivery.py` 核。
- **不表示记录内容正确**：只核义务计数分布。
- **不表示总账认领数一致**：本片只对 manifest 与交付文件；账本侧由总账/实例账本核。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.manifest_family_audit --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
