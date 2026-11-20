# representation `identity` 对象审计（v1，已执行）

2026-11-18。`verify_pool_delivery.py` 不检查 `representations[].identity`；合同
`identity_object` 规定其形状 `{path: str, function: str|null, script_sha256: hex64}`。
本片逐 representation 核键集、脚本存在、SHA 相等、function 是该脚本顶层声明（或 null）。

## 1 判据

| 项 | 判据 | 失败出口 |
| --- | --- | --- |
| 键集 | 恰为 `{path, function, script_sha256}` | `fail_keys` |
| 脚本 | `path` 在冻结 zip 中 | `fail_path` |
| 摘要 | `script_sha256` == 自算脚本 SHA | `fail_sha` |
| 函数 | `function` 为 null 或该脚本顶层 `function`/`local function` 声明名 | `fail_function` |

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| representation | **2,237,095** |
| identity 为对象 | **2,237,095**（null 0） |
| 失败计数 | **全 0**（键集/路径/SHA/函数） |
| 双跑一致 | `summary.json` SHA-256 `7c9ce70feb3f86993c2aaf52a375cd5ccf7767375110f0124625361432f603b2` |
| 运行时长 | 约 30 秒 |

## 3 控制

单元测试 2 项（`tests/test_identity_object_audit.py`）：干净（含 `function:null`）；
错函数名、错 SHA、脚本缺失、缺键各命中对应出口。

无交付产物整件篡改控制；这是判据级控制。

## 4 本批不表示什么

- **不表示 identity 的语义正确**：不判 function 是否就是该记录应指向的处理函数，
  不判 `O-IDENT` 链（链结构/接收者另有两片）。
- **不表示 `target_refs` 键空间问题已解决**：见 `target-refs-key-space-v1.md`。
- **不表示 payload 值类型正确**：类型由现有核验器负责。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.identity_object_audit --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
