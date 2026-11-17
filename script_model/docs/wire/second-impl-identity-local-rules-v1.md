# 全池 O-IDENT 本地绑定规则核验（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第六段。`O-IDENT` 有 470,709 个开放实例；
本片只判其中**语义可由源码独立确定**的两类规则：

- `IR-LOCAL-CREATE`：接收者是本地创建/克隆的 Effect；
- `IR-LOCAL-QUERY`：接收者是本地查询的结果。

其它规则（参数、别名、库命名空间、链式接收者）需要未决裁定或跨脚本解析，本片如实不判。

## 1 范围与分母

| 项 | 值 |
| --- | --- |
| `O-IDENT` 开放实例 | 470,709 |
| 同指针有记录（`record_exact`） | **361,517** |
| 其中本地规则（本片判定） | **242,349** |
| 其它规则（未判） | 119,168 |
| `same_ptr`（无本义务记录，未判） | 109,192 |

361,517 与 `instance-ledger-v1.md` 的 `O-IDENT` `record_exact` 逐数对齐。
未判规则分布：`IR-PARAM-HANDLER` 44,247、`IR-PARAM-SELF` 44,215、`IR-ALIAS` 17,559、
`IR-CHAIN-RECV` 11,501、`IR-LIB-TABLE` 1,327、`IR-LIB-NS` 319。

## 2 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| I1 记录身份 | representation 恰 1 个且 `kind=='identity_proof'`；`evidence.source_sha256` == 自算脚本 sha | `C14_representation`／`C14_sha_mismatch` |
| I2 链形状 | `chain` 长度 == 2，且 `chain[-1]` == 调用指针 | `C14_chain_shape` |
| I3 接收者 | 接收者是简单名字（`receiver_kind=='name'`） | `receiver_shape`（未判） |
| I4 可见绑定 | 接收者在调用点有**词法唯一可见**的 `local`/赋值（按 V2 指针块路径判，见 `correspondence_binding`） | `binding_none`／`binding_ambiguous`（未判） |
| I5 创建来源（CREATE） | 该绑定的右值必须是 `Effect.CreateEffect(...)` 或 `x:Clone()` | `binding_rhs_unsupported`（未判） |
| I6 链头 | `chain[0]` == 该可见绑定的值指针 | `C14_chain_mismatch` |

## 3 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 判定记录（本地规则） | **242,349** |
| proven | **241,519** |
| `C14_chain_mismatch` | **239** |
| 绑定歧义（未判） | 574 |
| 创建来源不支持（未判） | 17 |
| 有冲突的脚本 | **60 / 13,224** |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`；交付 `pool_delivery_full9` |
| 双跑一致 | `summary.json` SHA-256 `2d511f3abe91f485626ee6a24362c069f3f6794d314c9f4844977e18844602a6` |
| 运行时长 | 约 3 分 5 秒 |

## 4 239 条链头冲突：与 O-DECL-ATTR 的交叉确认

239 条冲突的模式与 `second-impl-decl-content-pool-v1.md` §4 的 228 条 `effect_binding`
冲突相同：**调用在循环或分支内，记录绑到其后或作用域外的同名声明**。

- 两个字段（`identity_proof.chain[0]` 与 `decl_slot.effect_binding`）由不同记录族给出，
  却在同一批脚本上给出同一类错误；样本路径逐条重合（`c10060427`、`c11136371`、
  `c12181376` 等）。
- identity 侧多出 11 条：有些调用没有 `O-DECL-ATTR` 记录，但 `O-IDENT` 记录了绑定。
- 因此这不是某一族的孤立笔误，而是**绑定生成逻辑在分支/循环作用域上的共同缺陷**。
  **本批不修**：`script_model/wire/` 生产代码冻结待裁定。

## 5 本批不表示什么

- **不表示 119,168 条其它规则正确**：PARAM/ALIAS/LIB/CHAIN 均未判（需要 A-3 等裁定或跨脚本解析）。
- **不表示 574 条绑定歧义与 17 条来源不支持正确**：未判。
- **不表示 `recv_kind` 正确**：本片不判接收者的运行时对象种类，只判链头指针与源码绑定的关系。
- **不表示 109,192 条 `same_ptr` 实例已覆盖**。
- **不表示其它义务正确**：`O-REG`、`O-TRIGGER`、`O-ACTION` 不在本片。
- **不表示运行时语义**：不判分支是否执行、循环是否进入。
- **不表示全池验收**。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_identity \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、50 条冲突样本、失败脚本数）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（63 项，含本族 7 项）。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
