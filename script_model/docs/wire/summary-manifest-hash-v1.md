# `summary.manifest_sha256` 约定核对（v1，已执行）

2026-11-18。交付 `summary.json` 的 `manifest_sha256` 与 `manifest.jsonl` 文件 SHA 不等。
本片定位原因并留证；不判字段应改约定，也不改交付/生产代码。

## 1 实测（`[本轮实测]`）

| 计算方式 | SHA-256 |
| --- | --- |
| `manifest.jsonl` 文件字节（含换行） | `3719846a18626a78be2fa95d80385b6b207b9c208eeb1f5ba2f9c5ad9958209e` |
| 逐行 canonical JSON 拼接（**无换行分隔**） | `6bf94fa886a8c64ae023a214a36d0c1186400ecf7b8d7190cba5a5576b86b77c` |
| `summary.manifest_sha256` | `6bf94fa886a8c64ae023a214a36d0c1186400ecf7b8d7190cba5a5576b86b77c` |

⇒ 字段匹配 **无换行逐行拼接** 约定（`matches_concat_lines=true`），**不匹配文件 SHA**
（`matches_file=false`）。`summary.totals` 算术自洽（claimed==records；
claimed+unclaimed==instances）。

## 2 来源

`script_model/wire/closure_pool_deliver.py:66-68` 每写一行：

```
manifest.write(json.dumps(line, ensure_ascii=False, sort_keys=True) + '\n')
manifest_sha.update(json.dumps(line, ensure_ascii=False, sort_keys=True).encode('utf-8'))
```

哈希累加**不含行间换行**；文件写入含 `\n`，因此文件 SHA 与字段不同。字段名
`manifest_sha256` 未在冻结合同中说明约定（`field_contract.json` 的 `closure_run_json`
未覆盖该字段）。

## 3 影响与选项（供裁定；不代选）

| 方案 | 动作 | 影响 |
| --- | --- | --- |
| A 认字段约定 | 文档写明「无换行逐行 SHA」；验收按此核 | 无需改代码/交付；字段名仍有歧义 |
| B 改生成器 | 累加时带换行（或直接对文件字节求 SHA） | 改 `script_model/wire/` 生产代码；重生成 summary（记录文件不变） |
| C 双字段 | 保留现字段，另加 `manifest_file_sha256` | 合同/schema 扩展；需授权 |

此前不可见的原因：`verify_pool_delivery.py` 不检查该字段。

## 4 本批不表示什么

- **不表示 manifest 或记录文件损坏**：文件字节、逐卡 sha/行数由现有核验器核；本片只核
  summary 字段的哈希约定。
- **不表示字段值错误**：按生成器约定它是正确的；按文件 SHA 约定它不成立。
- **不表示已选 A/B/C**。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.summary_manifest_hash --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
