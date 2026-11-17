# 全池角色族内容核验：O-CONDITION / O-TARGET / O-OPERATION / O-COST（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第五段。四个族的记录载荷有两种：
`handler_function`（函数引用）与 `value_expression`（值），本片按载荷种类分别判。

## 1 范围与分母

| 族 | 开放实例 | 同指针有记录（`record_exact`） | `same_ptr`（无记录，未判） |
| --- | --- | --- | --- |
| `O-CONDITION` | 12,929 | 12,871 | 58 |
| `O-TARGET` | 19,660 | 19,193 | 467 |
| `O-OPERATION` | 30,924 | 27,931 | 2,993 |
| `O-COST` | 5,207 | 5,204 | 3 |
| **合计** | **68,720** | **65,199** | **3,521** |

65,199 = 12,871 + 19,193 + 27,931 + 5,204，与 `instance-ledger-v1.md` 的逐族
`record_exact` 对齐；3,521 条 `same_ptr` 实例没有本义务记录，不在本片。

**方法不是一对一**：`O-OPERATION` 的调用方法既可能是 `SetOperation`，也可能是 `SetValue`
（后者在载荷种类上同样可能是 `handler_function` 或 `value_expression`）。本片按
**载荷种类**判，不按方法名硬映射。

## 2 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| R1 记录身份 | representation 恰 1 个且 kind ∈ {`handler_function`, `value_expression`}；`evidence.source_sha256` == 自算脚本 sha | `C13_representation`／`C13_sha_mismatch` |
| R2 处理函数 | 实参第一个是**本脚本顶层函数名**时：`definition.function` == 源码实参文本、`definition.path` == 本脚本、`definition.script_sha256` == 自算 sha、`params` == 声明形参表 | `C13_definition_name`／`C13_definition_path`／`C13_definition_sha`／`C13_params` |
| R3 值表达式 | `expr_kind` == 源码实参独立判定（`const_ref`／`name`／`expr`）；`const_ref`／`name` 的值相等；非字面量必须带 `parent_struct`，其 `slot_ptr == <ptr>/args/0`、`key` == 该行 `O-REPR-STRUCT` 的 id | `C13_expr_kind`／`C13_const_ref`／`C13_name`／`C13_parent_missing`／`C13_parent_slot_mismatch`／`C13_parent_key_mismatch` |

**未判（不是失败）**：实参不是本脚本顶层函数（外部库函数、局部变量、内联函数）的
`handler_function` 记录；实参是字面量的 `value_expression` 记录；`body_domain_id`。

## 3 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 判定记录 | **65,199** |
| handler：本脚本函数 | **60,089**，全部 proven |
| handler：外部/局部/内联（未判） | **1,892** |
| value：proven | **3,218** |
| `content_proven` | **63,307** |
| `content_failed` | **0** |
| `content_unjudged` | **1,892** |
| 各 `C13_*` 冲突 | 全 0 |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`；交付 `pool_delivery_full9` |
| 双跑一致 | `summary.json` SHA-256 `d5d6d29a2816b95fc5008b4440e58a43087e0ba5d9800d05f51bc7c616f4ca10` |
| 运行时长 | 约 4 分 24 秒 |

## 4 与既有材料的关系

- `second-impl-role-content-v1.md` 在校准集上比对 2,762 条角色绑定记录；本片扩到全池
  65,199 条，并把 `handler_function` 的 definition/params 与 `value_expression` 的
  `expr_kind`/`parent_struct` 分开判。
- 角色记录与 O-DEP/O-DECL-ATTR 共用同一批调用位置；对应前提仍由
  `second-impl-node-correspondence-v1.md` 保证。
- 本片不改冻结合同、冻结语料、交付产物与生产代码。

## 5 本批不表示什么

- **不表示 3,521 条 `same_ptr` 实例已覆盖**。
- **不表示 1,892 条外部/局部/内联处理函数正确**：未判（需要跨脚本解析或运行时绑定）。
- **不表示 `params` 语义正确**：只比形参名字列表，不比参数类型或 ABI。
- **不表示 `body_domain_id` 正确**：未判。
- **不表示其它义务正确**：`O-IDENT`、`O-REG`、`O-TRIGGER`、`O-ACTION` 不在本片。
- **不表示运行时语义**：handler 指向的函数是否真的会被引擎调用，不在本片。
- **不表示全池验收**。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_roles \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、冲突样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（56 项，含本族 7 项）。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
