# 字段类型违规归因：52,371 处（v1，只读，未修）

2026-11-18 接任批次。`verify_pool_delivery.py` 新增 payload 类型检查后，
`pool_delivery_full9` 报出 52,371 处字段类型违规。本片**只统计与归因**，不改记录、
不改冻结合同、不改 `script_model/wire/` 生产代码，也不裁定处理优先级。

## 1 口径

输入：`script_model/_out/pool_delivery_full9/records/*.jsonl`（13,224 文件、2,237,095 条
记录），规格取自冻结合同 `closure_contract/field_contract.json`。按 representation 逐条计：

| 类别 | 违规条件 |
| --- | --- |
| `decl_effect_binding_null` | `decl_slot.payload.effect_binding` 为 null（合同要求 `str`） |
| `ident_recv_kind_outside_enum` | `identity_proof.payload.recv_kind` 不在 `{Card, Effect, Group, Auxiliary, Table, EngineNS, Player, Int}` |
| `limit_code_expr_null` | `limit_slot.payload.code_expr` 为 null（合同要求对象） |

`effect_binding` 为 null 的原因，由本片**重解析源码**后复刻生产端 `closure_v2.creation_ptr`
的可见规则再分类；分类优先级：`top_create_would_bind` > `nested_create` >
`clone_creation` > `local_assignment_other` > `non_local_assignment` >
`no_assignment_in_function`。

| 成因类 | 定义 |
| --- | --- |
| `non_lexical_receiver` | 调用接收者不是裸名字（链式调用 / 字段），生产端 `receiver_lexical` 为空 |
| `top_create_would_bind` | 函数顶层存在 `local v=Effect.CreateEffect(...)`，按生产规则应绑定——可证伪校验项 |
| `nested_create` | 同函数内 `v` 的创建只出现在 if/loop/do/函数字面量内部（非顶层） |
| `clone_creation` | 同函数内 `v` 只由 `<expr>:Clone()` 赋值 |
| `local_assignment_other` | 同函数内 `v` 有 local 赋值，但右值不是直接创建（如返回效果的库函数） |
| `non_local_assignment` | 只有普通赋值 `v=...`（生产端只扫 `LocalAssign`） |
| `no_assignment_in_function` | 函数内无对 `v` 的赋值（参数 / 全局） |
| `unjoined_site` | 记录的 `source_ptr` 在重解析结果中找不到对应调用 |

## 2 实测结果（`[本轮实测]`）

三类合计 **52,371**，与核验器计数逐项相等：

| 类别 | 计数 |
| --- | --- |
| `decl_effect_binding_null` | **31,555** |
| `ident_recv_kind_outside_enum` | **17,561** |
| `limit_code_expr_null` | **3,255** |

`effect_binding` null 的成因拆分（合计 31,555）：

| 成因类 | 计数 | 占该类 |
| --- | --- | --- |
| `nested_create` | **26,681** | 84.6% |
| `clone_creation` | **3,942** | 12.5% |
| `no_assignment_in_function` | **776** | 2.5% |
| `local_assignment_other` | **152** | 0.5% |
| `non_lexical_receiver` | **4** | 0.01% |
| `top_create_would_bind` | **0** | 可证伪校验：未发现按规则本应绑定的反例 |
| `non_local_assignment` | **0** | — |
| `unjoined_site` | **0** | — |

`recv_kind` 越界分布：`IR-ALIAS|Param` **17,559**；`IR-PARAM-HANDLER|Event` **2**。

其他检查：`decl_slot.arg.parent_struct` 在 `const_ref|name|expr` 实参上缺失 **0**。

`limit_slot.code_expr` null **3,255** 与 `second-impl-duration-limit-content-v1.json` 的
`code_absent_proven = 3255` 相等（另一套独立判据的交叉核对）。

`effect_binding` null 的角色分布（前 10，完整表在证据 JSON）：
`effect_code_contextual|const_ref` 8,181；`effect_duration|expr` 5,561；
`effect_kind|const_ref` 5,150；`effect_property|const_ref` 2,191；
`handler_value|expr` 1,765；`handler_value|lit` 1,198；`handler_operation|expr` 959；
`handler_value|const_ref` 876；`effect_kind|expr` 864；`handler_condition|expr` 757。

运行：34.6 秒；双跑 `summary.json` SHA-256 同为
`5c90a844477041260caa082abb9f58eb7b23fdcfaa2b917a49b7edd690210143`。

## 3 归因（生产代码位置）

- `decl_slot.effect_binding`：`script_model/wire/closure_declarations.py:57-59`——
  `var = callee.receiver_lexical`，仅当 `var` 非空时调用
  `closure_v2.creation_ptr(path, function, var)`，否则直接 None。
  `script_model/wire/closure_v2.py:83-98` 的 `creation_ptr` 只扫**函数顶层**语句，
  且只认 `LocalAssign` 的**第一个值**、callee 名为 `CreateEffect`。由此：
  - 顶层创建才可绑定 → `nested_create` 26,681；
  - `Clone` 不被接受 → `clone_creation` 3,942；
  - 库函数返回的效果对象不可见 → `local_assignment_other` 152
    （例：`script/c12157563.lua:5` `local e1=aux.AddRitualProcEqual2(...)`）；
  - handler 参数 `e` 在其它函数创建 → `no_assignment_in_function` 776
    （例：`script/c10000030.lua:31` `function c10000030.target1(e,...)`）；
  - 链式接收者 → `non_lexical_receiver` 4
    （例：`script/c15661378.lua:6` `aux.AddContactFusionProcedure(...):SetValue(...)`）。
  人工核对样例：`c10000010.atkop` 第 93 行在 `if` 内创建、第 98 行使用；
  `c10000.spop` 第 56 行 `local e2=e1:Clone()`。
- `identity_proof.recv_kind`：`script_model/wire/closure_identity.py:218` 对 `IR-ALIAS`
  固定写 `'Param'`；`:12-14` 的 `ROLE_PARAM_KINDS` 把 `ep/ev/r` 映射为 `'Event'`，
  `:207-209` 写入记录。两个值都不在冻结枚举内。
- `limit_slot.code_expr`：`script_model/wire/closure_declarations.py:190-200`——第二个
  实参不存在时 `code_expr = None`；合同只声明对象，无 null 变体。

## 4 选项与影响（供裁定；本片不选）

| 选项 | 内容 | 影响 |
| --- | --- | --- |
| A 修生产绑定规则 | 让 `creation_ptr` 接受分支内创建与 `Clone`，按词法可见性绑定 | 需解冻 `script_model/wire/`；最多 30,623 条 null 可转为指针；与 `ruling-binding-scope-defect-v1.md` 的 228+239 条同属绑定机制，需同轮验证；776 条参数场景仍不可绑 |
| B 改冻结合同字段类型 | `effect_binding` 允许 null 表「未证明」；`recv_kind` 增 `Param/Event`；`code_expr` 允许 null 表「无第二实参」 | 需裁定修改 `closure_contract/field_contract.json`；记录与生产不动；核验器由 FAIL 转 PASS，语义不变 |
| C 保留为已知类型违规 | 不修记录、不改合同、不改生产 | `verify_pool_delivery.py` 持续 FAIL（52,371 处）；其余已交割核验不受影响；记录语义未被篡改 |

## 5 本批不表示什么

- **不表示这些字段语义错误**：null / `Param` / `Event` 是生产端「未证明 / 参数类型未知 /
  事件参数」的表达，本片只判其违反冻结字段类型，不判应存什么值。
- **不表示成因分类是生产端自证**：分类由本片重解析源码、复刻 `creation_ptr` 规则得出；
  `top_create_would_bind = 0` 是唯一可证伪校验，未发现反例不等于分类绝对正确。
- **不表示 52,371 之外无其它字段违规**：本片只查上表三类 + `parent_struct` 缺失。
- **不表示公共库返回效果（Q-§7）、ABI 参数类型（A-3）、112,241 条 `recv_kind` 未判项
  已解决**：`local_assignment_other` 与它们有交集，但本片未建立映射。
- **不修任何记录、不改冻结合同、不改生产代码、不排优先级、不代选选项**。
- **不表示全池验收**。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.payload_type_attribution \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（三类计数、`by_rule`、`by_role_arg`、成因拆分、样本）。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（131 项，含本片 2 项）。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
