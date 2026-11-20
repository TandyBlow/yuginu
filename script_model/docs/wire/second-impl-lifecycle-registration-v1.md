# 全池 O-REG 生命周期记录核验（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第七段。核 `lifecycle_record` 的
注册点、创建绑定、来源候选与装配键。

## 1 范围与分母

| 项 | 值 |
| --- | --- |
| `O-REG` 开放实例 | 77,270 |
| 同指针有记录（`record_exact`） | **76,652** |
| 唯一生命周期（按 `(registration.call_ptr, creation.call_ptr)` 去重） | **38,353** |
| 同一生命周期的第二条记录（创建点 / `/effects/N` 两份） | 38,299 |
| `same_ptr` + `no_record`（未判） | 465 + 153 |

76,652 = 38,353 + 38,299，与 `instance-ledger-v1.md` 的 `O-REG` `record_exact` 逐数对齐；
`/effects/N` 行与创建点行是同一份载荷的两处登记，本片只判一次。

## 2 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| L1 记录身份 | representation 恰 1 个且 `kind=='lifecycle_record'`；`evidence.source_sha256` == 自算脚本 sha | `C15_representation`／`C15_sha_mismatch` |
| L2 注册 | `registration.call_ptr` 是 `RegisterEffect` 调用（冒号 `c:RegisterEffect(e)` 或 `Duel.RegisterEffect(e,tp)`）；`arg_ptr == <call>/args/0` | `C15_registration_absent`／`C15_registration_shape`／`C15_arg_ptr` |
| L3 宿主 | `runtime_context.owner` == 源码注册实参名 | `C15_owner` |
| L4 创建 | 该名字在注册点有**词法唯一可见**绑定，`creation.call_ptr` == 该绑定值；右值是 `Effect.CreateEffect` 或 `x:Clone()` | `binding_none`／`binding_ambiguous`／`creation_rhs_unsupported`（未判）；`C15_creation_mismatch` |
| L5 来源候选 | `creation.source_candidates` 中 `verdict=='used'` 的项包含 `creation.call_ptr` | `C15_source_candidates` |
| L6 装配键 | `assembly` 每个键必须 `<本脚本 path>#<ptr>#O-DECL-ATTR`，且该 ptr 是同函数、同接收者、`Set*` 方法的真实调用 | `C15_assembly_key` |

**装配完整性不作判据**：`SetLabel`／`SetLabelObject` 与兄弟分支里的 `Set*` 调用不在
`assembly` 里（本片 4,187 条此类调用），这属于装配词汇与分支语义，未定义，本片只做
**一方向**校验（列出的键必须真实且属于同一效果变量）。

## 3 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 唯一生命周期 | **38,353** |
| 注册判据通过 | **38,353** |
| `content_proven` | **38,266** |
| `content_unjudged` | **87**（绑定歧义 81、创建来源不支持 6） |
| `content_failed` | **0** |
| `assembly` 键 | **224,991**，全部有效 |
| 未列入 assembly 的 `Set*` 调用（观测） | 4,187 |
| 各 `C15_*` 冲突 | 全 0 |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`；交付 `pool_delivery_full9` |
| 双跑一致 | `summary.json` SHA-256 `288430065ddfa7121ab13fee413ba2bce18e91759758f6e2a08f53339967edeb` |
| 运行时长 | 约 2 分 49 秒 |

## 4 与其它分片的关系

- 创建绑定与 `second-impl-decl-content-pool-v1.md` / `second-impl-identity-local-rules-v1.md`
  使用同一套词法可见性；本片 81 条绑定歧义与那两片的 574/422 条是同一机制的不同分母。
- 本片**没有**复现出那 228/239 条绑定缺陷：生命周期记录里的 `creation.call_ptr` 是由
  创建点驱动的，与 `effect_binding`/`chain[0]` 的生成路径不同；这不代表那些缺陷被否定。
- 本片不改冻结合同、冻结语料、交付产物与生产代码。

## 5 本批不表示什么

- **不表示 618 条 `same_ptr`/`no_record` 实例已覆盖**（465 + 153）。
- **不表示 87 条未判生命周期正确**（绑定歧义 81、创建来源不支持 6）。
- **不表示 `owner_kind`／`receiver_kind`／`runtime_context.range` 正确**：未判（ABI/运行时语义）。
- **不表示 assembly 完整性正确**：4,187 条未列入的 `Set*` 调用语义未定义。
- **不表示运行时语义**：注册是否执行、范围是否生效，不在本片。
- **不表示其它义务正确**：`O-IDENT` 其它规则、`O-TRIGGER`、`O-ACTION` 等不在本片。
- **不表示全池验收**。

## 6 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_lifecycle \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、冲突样本、失败脚本数）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（69 项，含本族 6 项）。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
