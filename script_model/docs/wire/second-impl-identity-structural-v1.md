# 全池 O-IDENT 结构对应核验（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第十一段。`O-IDENT` 还有 119,168 条
记录的规则语义未能判定（参数/别名/库命名空间/链式接收者）；本片只判它们的**链结构**，
把「记录里的指针是否真的落在源码树上」这件事与语义分开。

## 1 范围

| 项 | 值 |
| --- | --- |
| `O-IDENT` 有记录（`record_exact`） | **361,517**（全部纳入结构核验） |
| 其中规则语义已在 `second-impl-identity-local-rules-v1.md` 判过 | 242,349 |
| 其它规则（本片只判结构） | 119,168 |

## 2 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| S1 记录身份 | representation 恰 1 个且 `kind=='identity_proof'`；`evidence.source_sha256` 一致 | `C19_representation`／`C19_sha_mismatch` |
| S2 链非空 | `chain` 至少 1 项 | `C19_chain_empty` |
| S3 指针可解析 | 每个 `chain` 元素都是本脚本源码树里的指针：映射节点、其前缀块、或 `/functions/<名>` 函数根 | `C19_chain_pointer` |
| S4 链尾 | `chain[-1] == source_ptr`；`IR-PARAM-SELF` 例外（见 §4） | `C19_tail` |
| S5 链头（仅 `IR-PARAM-SELF`／`IR-PARAM-HANDLER`／`IR-ALIAS`） | `chain[0] == /functions/<所在函数>` | `C19_head` |

**本片不判**：`recv_kind`、`rule_id` 的含义、接收者的运行时对象种类、跨脚本解析。

## 3 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 判定记录 | **361,517** |
| `struct_ok` | **361,517** |
| `C19_*` 冲突 | 全 0 |
| `IR-PARAM-SELF` 链尾例外（观测） | **35** |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`；交付 `pool_delivery_full9` |
| 双跑一致 | `summary.json` SHA-256 `1260f645e636f7c27795d5794f5ed8b20b0dedd0b09983a7c87f5f818f53ff21` |
| 运行时长 | 约 2 分 40 秒 |

## 4 `IR-PARAM-SELF` 的 35 条链尾例外

这 35 条的 `chain[-1]` 不是调用点，而是另一个函数体里的语句（handler 链），
例如 `c10032958.reg` 的记录链到 `c10032958.effop` 的语句。契约没有定义链的构造规则，
本片把它们记 `tail_exception`（不影响 `struct_ok`），**不判对错**；若后续裁定链尾必须
是使用点，这 35 条按新判据重跑即可。

## 5 本批不表示什么

- **不表示 119,168 条规则语义正确**：`recv_kind`／规则含义／跨脚本目标全部未判。
- **不表示链头/链尾规则是合同条文**：S4/S5 是**观测到的不变量**（样本 100% 一致），
  不是冻结合同的明确定义；违反项按异常上报，不自动等于缺陷。
- **不表示运行时身份**：不判分支执行、对象种类。
- **不表示其它义务正确**。
- **不表示全池验收**。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_identity_struct \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（89 项，含本片 6 项）。

**本文件不构成条款、不构成实施授权，也不构成对 A-3 或任何规则的代选。**
