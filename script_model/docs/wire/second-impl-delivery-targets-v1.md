# 交付 deps／target_refs／版本值审计（v1，已执行）

2026-11-18。`verify_pool_delivery.py` 检查 deps 定位字段唯一、instance 键在 Ω／公共库，
但不检查：`primitive_id`／`domain_id` 是否属于冻结合同；`target_refs` 的键集、枚举与
类型；`contract_versions` 的版本值。本片补这三项，纯只读。

## 1 判据

| 项 | 判据 | 失败出口 |
| --- | --- | --- |
| deps 定位 | `kind ∈ {instance, function_domain, primitive}`；`key`／`domain_ref`／`primitive_id` 恰一个非空 | `fail_dep_kind`／`fail_dep_locator` |
| deps 目标 | `primitive_id` ∈ 冻结合同四节 id；`domain_id` ∈ 库函数域 | `fail_dep_primitive`／`fail_dep_domain` |
| `target_refs` | 键集 == `{path, artifact, key, ptr, sha256}`；artifact ∈ 合同枚举；path/key 非空；ptr 为 str/null；sha256 为 hex64/null | `fail_ref_keys`／`fail_ref_artifact`／`fail_ref_path_key`／`fail_ref_ptr`／`fail_ref_sha` |
| 版本值 | `criteria/primitives/fields` == 冻结合同文件的 `version`；`roster_sha256` 为 hex64 | `fail_version`／`fail_roster_sha` |

`instance` 键的 Ω／公共库归属由 `verify_pool_delivery.py` 负责，本片不重复；
`target_refs.key` 的存在性**不在本片**（见 §4）。

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 记录 | **2,237,095** |
| deps | **1,957,892**：instance 1,955,692、function_domain 2,200、primitive **0** |
| 含 `target_refs` 的记录／引用 | **64,181**／**64,181** |
| 各类失败计数 | **全 0** |
| 版本值 | `criteria-v4`／`primitives-v2`／`fields-v3`（与合同文件 `version` 一致） |
| `roster_sha256` | 全部为 64 位十六进制（值本身未独立重算，见 §4） |
| 双跑一致 | `summary.json` SHA-256 `fd302c9e44060d07a010b74007027e465fd94172e289f9960a2c565beb6b615d` |
| 运行时长 | 约 22 秒 |

## 3 控制

单元测试 4 项（`tests/test_delivery_target_audit.py`）：干净记录；错 primitive/domain、
未知 dep kind、双定位字段；`target_refs` 缺键/坏枚举/坏 sha；版本不符与 roster 格式错。

无交付产物整件篡改控制；这是判据级控制。

## 4 本批不表示什么

- **不表示 `target_refs.key` 真实存在**：键集/格式已核；后续片
  `target-refs-key-space-v1.md` 实测 64,181 个键全部是函数根键、0 个精确命中账本实例键；
  键空间归属待裁定。
- **不表示 `roster_sha256` 值正确**：只核格式；该 SHA 的来源 roster 文件不在当前工作树，
  无法独立重算。
- **不表示 deps 的语义正确**：只核目标属于合同与定位字段形态。
- **不表示 payload 值类型正确**：类型由现有核验器负责。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.delivery_target_audit --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
