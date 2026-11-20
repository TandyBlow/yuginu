# manifest 源覆盖与 `script_sha256` 核验（v1，已执行）

2026-11-18。`verify_pool_delivery.py` 只遍历 manifest 中已有的卡；**manifest 少一行
会静默跳过整卡**，且不核 manifest 的 `script_sha256` 是否等于冻结 zip 内文件 SHA。
本片补这两项。

## 1 判据

| 项 | 判据 | 失败出口 |
| --- | --- | --- |
| 路径覆盖 | manifest 路径集合 == 冻结 zip 内全部 `.lua` 路径集合 | `missing_from_manifest`／`extra_in_manifest` |
| 源摘要 | 每行 `script_sha256` == 自算 zip 文件 SHA-256 | `sha_mismatch`（样本入 `sha_mismatches`） |

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| zip `.lua` | **13,224** |
| manifest 行 | **13,224** |
| 缺行／多行 | **0／0** |
| `script_sha256` 不符 | **0** |
| 双跑一致 | `summary.json` SHA-256 `625f79590f0f224b364b8338bedab3afc61d76ebe815695aef69324824feb92d` |

## 3 控制

单元测试 2 项（`tests/test_manifest_source_audit.py`）：路径/摘要全符；错 SHA 与
manifest 缺一行（zip 多一个 `.lua`）各命中对应出口。

无交付产物整件篡改控制；这是判据级控制。

## 4 本批不表示什么

- **不表示交付文件 `sha256`／`bytes`／行数正确**：由 `verify_pool_delivery.py` 核。
- **不表示记录内容或计数正确**：只核 manifest 路径覆盖与源摘要。
- **不表示账本卡集合一致**：本片只对 manifest 与 zip；账本侧由总账核验负责。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.manifest_source_audit --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
