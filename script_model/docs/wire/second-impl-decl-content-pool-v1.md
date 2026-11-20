# 全池 O-DECL-ATTR 内容核验：实参与 effect_binding（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第三段。在节点对应已成立的前提下，
对全池 `O-DECL-ATTR` 记录核两件事：**声明实参**与**效果绑定**。

绑定判据用的是**指针块路径**上的词法可见性，不是行号近似；这与
`clone-creation-identity-v1.md` §2b 记录的「分支内改值 / 块外 local」坑相对应。

## 1 范围与分母

| 项 | 值 | 来源 |
| --- | --- | --- |
| `O-DECL-ATTR` 开放实例 | 232,674 | 冻结账本（`instance-ledger-v1.md`） |
| 同一指针上有 `O-DECL-ATTR` 记录 | **226,643** | 交付 `pool_delivery_full9` |
| 其中形状在判据内（冒号 + 名字接收者） | 226,639 | 本片 |
| 形状表外 | 4 | 未判 |
| 同指针上无本义务记录 | 6,031 | 未判（`record_same_ptr`，不在本片） |

226,643 = 226,639 + 4，与 `instance-ledger-v1.md` 的 `record_exact` 226,643 逐数对齐。

## 2 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| D1 记录身份 | representation 恰 1 个且 `kind=='decl_slot'`；`evidence.source_ptr` == 调用指针；`evidence.source_sha256` == 自算脚本 sha256 | `C9_representation`／`C9_ptr_mismatch`／`C9_sha_mismatch` |
| D2 实参 | `arg.value_kind` == 源码 `args[0]` 的独立判定；`lit` 比字面量；`const_ref`/`name` 比名字；非 `lit` 必须带 `parent_struct`，其 `slot_ptr == <ptr>/args/0`、`key` == 该行 `O-REPR-STRUCT` 的 id | `C9_arg_kind_mismatch`／`C9_arg_literal_mismatch`／`C9_arg_const_mismatch`／`C9_arg_name_mismatch`／`C9_parent_missing`／`C9_parent_slot_mismatch`／`C9_parent_key_mismatch` |
| D3 绑定 | `effect_binding` 必须等于**词法唯一可见**的创建/克隆值指针：同块内声明序号更早，或声明块是调用块的祖先且声明语句在「包含调用块的那条语句」之前；RHS 必须是 `Effect.CreateEffect(...)` 或 `x:Clone()` | `C10_binding_mismatch` |

**未判（不是失败）**：`effect_binding` 为 null（31,551）；可见绑定 0 个或多于 1 个（422）；
RHS 不是 CreateEffect/Clone（0）；源码实参是字符串/`nil`（20）；形状表外（4）。

## 3 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 判定记录 | 226,639 |
| 实参 proven | **226,619** |
| 实参 failed | **0** |
| 实参未判（字符串/`nil`） | 20 |
| 绑定 proven | **194,438** |
| 绑定 null | 31,551 |
| 绑定歧义（0 或多于 1 个可见声明） | 422 |
| 绑定冲突 | **228** |
| `content_proven` | **194,438** |
| `content_failed` | **228** |
| `content_unjudged` | 31,973 |
| 有内容失败的脚本 | **60 / 13,224** |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`，1,212,575 行 |
| 双跑一致 | `summary.json` SHA-256 `24852c8b4a0d3fc79c964544d0ec90874a19a27ea9da1c4aca90b29b5a3e111e` |
| 运行时长 | 约 3 分 50 秒 |

## 4 228 条绑定冲突（留证，不改记录凑相等）

模式：调用在**循环或分支内**用一个同名局部变量，记录却把 `effect_binding` 指到**循环/分支之后**
或用作用域外的另一次同名声明。逐条样本中的 3 例已人工核对源码：

| 脚本 | 调用 | 唯一可见绑定（源码） | 记录指向 |
| --- | --- | --- | --- |
| `script/c12181376.lua` | `activate` 内 `while` 体 `e1:SetType`（行 25） | `while` 体内 `local e1=Effect.CreateEffect(c)`（行 24） | 循环之后 `local e1=...`（行 33，语句 4） |
| `script/c10060427.lua` | `e3:SetCode`（行 25） | 行 24 `local e3=e2:Clone()` | 行 28 的第二个 `local e3=Effect.CreateEffect` |
| `script/c11136371.lua` | `plop` 内分支/循环里的 `e1:SetCode`（行 37） | 行 36 的 `local e1=Effect.CreateEffect(...)` | `body/body/5/values/0`（分支之外的后续声明） |

这三例的共同点：**记录绑定的是一个在调用点不可见的同名声明**。这不是"同名即同一变量"的
命名约定问题，而是词法作用域上的错误。**本批不修**：`script_model/wire/` 生产代码冻结待裁定。

另外 31,551 条 `effect_binding == null` 属于已知的字段类型违规面
（`verify_pool_delivery.py` 报的 52,371 处之一），本片只记未判，不把它算成内容冲突。

## 5 与既有材料的关系

- `second-impl-records-attr-v1.md` 在**校准集**上对 7,126 条 `O-DECL-ATTR` 做了结构比对；
  本片把口径扩到全池 226,639 条，并首次把 `effect_binding` 按词法可见性判定。
- 绑定判定复用 `clone-creation-identity-v1.md` §2b 的教训（分支改值、块外 local），
  但实现是指针块路径，不是行号近似。
- 本片不改冻结合同、冻结语料、交付产物与生产代码。

## 6 本批不表示什么

- **不表示 31,973 条未判记录正确**：`effect_binding` 为 null 或可见绑定不唯一时不判。
- **不表示 6,031 条无记录实例已覆盖**：它们没有同义务记录，本片不判。
- **不表示 `role` 正确**：`decl_slot.role` 依赖外部 `SET_ROLE`（`IMPL-005`④），未判。
- **不表示其它义务正确**：`O-IDENT`、`O-REG`、`O-DEP`（另一片）、`O-TRIGGER`、
  `O-CONDITION`、`O-TARGET`、`O-COST`、`O-LIMIT`、`O-DURATION` 不在本片。
- **不表示运行时语义**：绑定只回答「词法上唯一的创建/克隆点」，不回答运行时是否执行到。
- **不表示全池验收**：本片只覆盖一个义务族。

## 7 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_decl \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、50 条冲突样本、失败脚本数）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（40 项，含可见性 5 项与声明判据 5 项）。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
