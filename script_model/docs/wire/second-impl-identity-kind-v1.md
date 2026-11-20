# 全池 O-IDENT `recv_kind` 可证子集核验（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第十三段。判 `recv_kind` 中**能从源码或
冻结合同直接推出**的四类；其余运行时对象种类需要 ABI 参数类型/返回角色，未判。

## 1 判据（规则 → 可证的接收者种类）

| rule_id | 期望 `recv_kind` | 源码依据 | 失败出口 |
| --- | --- | --- | --- |
| `IR-LOCAL-CREATE` | `Effect` | 唯一可见绑定右值是 `Effect.CreateEffect` 或 `x:Clone()` | `C21_kind` |
| `IR-ALIAS` | `Param` | 接收者是本函数形参 | `C21_kind` |
| `IR-LIB-NS` | `EngineNS`／`Auxiliary` | 裸名调用或全局命名空间点号调用 | `C21_kind` |
| `IR-LIB-TABLE` | `Table` | 接收者是非形参/非局部的全局名（库表） | `C21_kind` |

**未判**：`IR-PARAM-SELF`（`Card`）、`IR-PARAM-HANDLER`（`Effect`/`Group`）、
`IR-CHAIN-RECV`（`Card`/`Group`）——这些种类的运行时判定需要 ABI 参数类型与终点返回角色；
绑定歧义（507）与创建来源不支持（17）也如实未判。

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| `O-IDENT` 有记录 | 361,517 |
| `kind_proven` | **249,276** |
| `kind_unjudged` | **112,241**（规则未建模 111,717 + 绑定歧义 507 + 来源不支持 17） |
| `C21_kind` 冲突 | **0** |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`；交付 `pool_delivery_full9` |
| 双跑一致 | `summary.json` SHA-256 `cb3a857d74a30b64f2f57bdbe53a7ccb3e5ea830f23abcc8bcb0629430fdec62` |
| 运行时长 | 约 2 分 40 秒 |

## 3 与其它 O-IDENT 分片的关系

| 判据 | 覆盖 | 结果 |
| --- | --- | --- |
| 本地规则语义（CREATE/QUERY） | 242,349 | 241,519 proven / 239 冲突 / 591 未判 |
| 链结构（全部规则） | 361,517 | 全部通过；35 条链尾例外观测 |
| 接收者语法形态（全部规则） | 361,517 | 360,943 proven / 574 未判 / 0 冲突 |
| `recv_kind` 可证子集 | 249,276 | 全部通过；112,241 未判 |

## 4 本批不表示什么

- **不表示 `Card`／`Effect`／`Group` 的运行时种类正确**：ABI 参数类型与返回角色未裁定。
- **不表示 112,241 条未判记录正确**。
- **不表示规则含义正确**：只判了可证的四类标签。
- **不表示 239 条链头冲突已修**（见 `ruling-binding-scope-defect-v1.md`）。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_identity_kind \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（106 项，含本片 7 项）。

**本文件不构成条款、不构成实施授权，也不构成对 A-3 或 ABI 参数种类的代选。**
