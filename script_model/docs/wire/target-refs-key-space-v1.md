# `target_refs` 键空间核对：函数根 vs 实例键（v1，已执行）

2026-11-18。`delivery_target_audit` 核了 `target_refs` 的键集/枚举/类型，但未核
`key` 的存在性。本片按冻结合同文字核对「`key` = Ω 内实例键」；结果是一处**键空间
不一致**，留证待裁定，不修记录、不改合同。

## 1 冻结合同文字

`field_contract.json` 的 `evidence`：

```
target_refs: [{path: str, artifact: str, key: str(Ω 内实例键),
               ptr: str|null(key 实例 span 内子槽指针), sha256: hex64|null}]
```

按此文字，`key` 应是账本实例键（`path#ptr#obligation[...]`），`ptr` 是该实例 span 内的子槽。

## 2 实测（`[本轮实测]`）

对全池 2,237,095 条记录的 `evidence.target_refs`：

| 项 | 值 |
| --- | --- |
| 引用 | **64,181** |
| 去重键／路径 | **59,514**／**12,954** |
| 键形态 | **function_root 64,181（100%）**：`<path>#/functions/<name>` |
| `ptr` 与键的关系 | **same 64,181（100%）**：`ptr` 就是该函数根指针，不是子槽 |
| 与账本 `translation[].id` 精确相等的键 | **0**（59,514 个去重键全部未命中） |
| 来源记录 | `handler_function` 61,981（O-CONDITION 12,871、O-TARGET 19,193、O-OPERATION 24,713、O-COST 5,204）；`dep_record` 2,200（O-DEP 库函数域） |
| 双跑一致 | `summary.json` SHA-256 `cbcdcf12056bc99ed3d70306caf597921150be34eb6132511bb9900bfcc81dd9` |

示例：`script/c10000.lua#/functions/c10000.spcon`，`ptr=/functions/c10000.spcon`，
记录为 O-CONDITION 的 `handler_function`。

### 2.1 目标定义存在性（续测）

对 59,514 个去重目标 `(path, functions/<name>)` 逐脚本核：

| 项 | 值 |
| --- | --- |
| 去重目标 | **59,514** |
| 目标函数是该脚本顶层声明 | **59,514**（缺失 0） |
| `sha256` 与脚本自算 SHA 一致 | **59,514**（不符 0） |
| 双跑一致 | `summary.json` SHA-256 `30e7c2f474b2b77ee5813f9b24258ec018748b8b4215d079fc41b788210ca1ae` |
| 模块 | `target_refs_targets.py` |

⇒ 引用**不是悬空的**：每个 key 指向的目标函数都在该脚本里真实声明，脚本摘要一致。
因此 §3 的问题是**键空间定义**（Ω 是否包含函数根键），不是断链。

## 3 这是什么

两种可能，**本片不选**：

1. **Ω 包含函数根键**：`a2-omega-instance-key-method-draft-v1.md`（A-2，尚未通过设计核对）
   可能把函数根作为实例键；若裁定如此，这些引用合法，只是现有账本没有对应的
   `translation[].id`，存在性判据要改为节点键空间。
2. **记录偏离合同文字**：合同要求实例键，记录写的是表示层节点键（函数根）；需要改记录
   或改合同文字，二者都要裁定。

现有 `verify_pool_delivery.py` **不检查** `target_refs.key`，所以该差异此前不可见；
`delivery_target_audit` 只揭示格式一致，不构成"键已存在"的证据。

## 4 方案与影响（供裁定；不代选）

| 方案 | 动作 | 影响 |
| --- | --- | --- |
| A 认函数根属于 Ω | 裁定 Ω 键空间包含 `/functions/<name>` 节点键；存在性判据改核 V2 节点/函数根 | 64,181 引用可核；需同步 `a2-omega` 与合同文字 |
| B 改记录为实例键 | 给 handler/dep 目标找对应实例键；但函数定义处通常无账本实例 | 可能需新增实例或新键类型；生产改动 + 全池重生成 |
| C 改合同文字 | 把 `key` 定义改为「表示层节点键（path#ptr）」 | 合同修改需授权；记录不动；`ptr` 语义需改为可选冗余 |
| D 维持不判 | 不改 | 64,181 引用保持未验证；traceability 缺口显式留账 |

## 5 本批不表示什么

- **不表示这些引用错误**：目标函数存在且 SHA 一致（§2.1）；键空间选择仍未判。
- **不表示 A-2/Ω 已通过**：本片不选 A/B/C/D。
- **不表示账本缺少这些实例是缺陷**：账本没有函数根实例行；是否应有属 A-2 裁定。
- **不表示 `target_refs` 的语义正确**：只核键形态与存在性。
- **不表示全池验收**。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.target_refs_existence --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
