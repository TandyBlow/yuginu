# 记录与 evidence 键集精确审计（v1，已执行）

2026-11-18。合同 `closure_records_jsonl.fields` 规定 8 个顶字段，`evidence` 规定
3 个键。现有核验器只查部分值与 `evidence` 两个值，不查键集是否**恰好**相等
（缺键或多键都可能通过）。本片逐记录核。

## 1 判据

| 项 | 判据 | 失败出口 |
| --- | --- | --- |
| 顶记录 | 键集恰为 `{id, obligation, claim, basis_id, representations, evidence, deps, contract_versions}` | `record_key_mismatch` |
| evidence | 键集恰为 `{source_ptr, source_sha256, target_refs}` | `evidence_key_mismatch` |

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 记录 | **2,237,095** |
| 顶键集不符 | **0** |
| evidence 键集不符 | **0** |
| 双跑一致 | `summary.json` SHA-256 `9d817bbcb1d3ddccef6ec798f1daa8ca57f1f0fc374a78a75b87565269d209bc` |

## 3 控制

单元测试 2 项（`tests/test_record_keys_audit.py`）：干净；缺 `basis_id`、多键、
evidence 缺 `target_refs` 各命中对应出口。

无交付产物整件篡改控制；这是判据级控制。

## 4 本批不表示什么

- **不表示字段值正确**：只核键集；值与类型由现有核验器与其它片负责。
- **不表示 payload 内部键集**：另有 `second-impl-payload-keys-v1.md`。
- **不表示 `deps`/`target_refs` 内容正确**：另有目标审计片。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.record_keys_audit --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
