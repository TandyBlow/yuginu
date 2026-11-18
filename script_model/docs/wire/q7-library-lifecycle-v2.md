# Q-§7 库生命周期与空/无注册（v2，2026-11-18）

按 `delegated-rulings-v1.md` 的 **Q-§7 B/C/D** 实施：把 full12 剩余 113 卡的
130 个 `effect_key_without_records` 逐条分类，扩展**证明规则与记录**，不放宽验收。
**尚未做 full13 全池重生成与验收**，最终 blocked 数不得预先写 0。

## 1 130 个实例的分类（逐条实测）

| 类 | 数量 | 形态 | 记录 |
| --- | --- | --- | --- |
| 库内创建并注册 | 53 | 卡内 `local e0=aux.X(c)`；库函数创建、装配、`RegisterEffect` 都在库内 | `assembly` 指向库内 `O-DECL-ATTR` 键；`registration.call_ptr` 为 `script/utility.lua#/...`；`runtime_context.lib_owner` 为库内变量 |
| 本地创建 + 空装配 | 51 | 50 个 `local e2=e1:Clone()`（克隆继承属性，无独立装配）+ 1 个只调用 `SetLabel`（不在合同装配表） | `assembly: []`；克隆/直接创建仍证明；注册绑定照常 |
| 本地创建 + 无直接注册 | 24 | 模板效果（`e3:SetLabelObject(e2)` 交给 grant 效果）或未使用分支 | `registration: null`；`grant_refs` 列出 `SetLabelObject` 语句；空/无由同绑定穷举证明 |
| 库效果 Clone | 2 | `local e2=e1:Clone()`，`e1` 来自库返回 | `origin=library_return` + `lib_creation_ptr` 指向**被克隆的库创建点**；装配/注册仍在卡内 |

合计 53 + 51 + 24 + 2 = 130。

## 2 证明规则（只认可证）

- **B 库内生命周期**：`lib_creation_ptr` 的库函数内，创建局部 `var` 的每个
  `Set*`（合同 `engine_assembly` 方法）与 `RegisterEffect` 都必须
  `assignment_at(...)[0] == 创建语句`；装配键只列这些同绑定语句。
- **C 空装配**：记录的空 `assembly` 必须通过源码穷举证明：同一绑定内没有任何
  合同 `engine_assembly` 方法。克隆没有独立装配，`SetLabel` 不在装配表内。
- **C 无注册**：`registration: null` 必须通过同一函数/库函数穷举证明没有
  `RegisterEffect(该变量)` 在同一绑定；`SetLabelObject` 引用该效果的语句
  单独记入 `grant_refs` 并逐条核对绑定。
- **D 库效果 Clone**：`e:Clone()` 的接收者最近绑定若是 `aux.X(...)` 且该库函数
  每个带值 return 指向同一已证明创建，则 `lib_creation_ptr` 指向该库创建点；
  卡内 Clone 的装配/注册仍按卡内绑定核对。
- 任一证明失败：不产记录（仍按原口径 blocked），不猜、不补。

## 3 合同与实现

合同由 `fields-v4` → `fields-v5`（`closure_contract/amendments-v1.md`）：

- `registration` 允许 `null`；库内注册指针写 `<公共库路径>#<语句指针>`。
- `runtime_context` 增 `lib_owner` 与 `grant_refs`。
- `assembly` 允许公共库语句键。

| 文件 | 改动 |
| --- | --- |
| `wire/closure_lifecycle_lib.py` | 库内生命周期（装配/注册/变量）+ 库效果 Clone 的创建点证明；按库创建点缓存 |
| `wire/closure_lifecycle.py` | 合并卡内/库内装配；空装配与无注册放行；`grant_refs`；`fields-v5` 字段 |
| `docs/wire/slice_stage/records_reg.py` | 库内装配/注册复核、空装配穷举、无注册穷举、`grant_refs` 核对、库效果 Clone 复核 |
| `docs/wire/verify_closure_expect*.py` | 独立实现同规则 |
| `docs/wire/verify_closure_contract_nested.py` | `fields-v5` 形状 |
| `docs/wire/tests/test_records_lifecycle_forms.py` | 库内/空/无/Clone 5 项 |
| `wire/tests/test_closure_lifecycle_forms.py` | 生产侧 6 项 |

## 4 定向实测（`[本轮实测]`）

- 113 卡定向交付（`_tmp_deliv130`）：25,659 条记录；130/130 目标实例均有记录。
- `full_pool_content`（113 卡）：**0 differs**；O-REG 959 条全部 `agrees`
  （906 原有 + 47 库内装配 + 6 库内方法）。
- `lifecycle_record` 形状：959/959 通过 `check_payload`。
- 测试：wire+docs **953 passed / 105 skipped / 175 subtests**。

## 5 本地端到端（113 卡，`[本轮实测]`）

在 Q-§7 B/C/D + A-3 + Q10 合并后的定向交付上：

| 项 | 值 |
| --- | --- |
| 记录 | 25,712 |
| `full_pool_content` | 25,712 `agrees` / **0 differs** |
| 逐实例账本（113 卡裁剪账本） | `record_exact` 25,712 / `record_same_ptr` 4,800 / `no_record` **0** |
| acceptance | **113 / 113 `accepted_clean`** |

## 6 HPC 待跑

- full14 全池重生成 + `full_pool_content` + **同代**逐实例账本 + acceptance。
- full14 的 blocked / unverified / clean 以实测为准；本条不预写结果。
- 2026-11-18 20:20 起 HPC 主机名/内网不可达（VPN 断开），full13 作业 `265377`
  的取回与 full14 提交待网络恢复；不以本地 113 卡结果代替全池。
- 旧 full12 与 full11 产物保留，不重写。

## 6 不表示什么

- **不表示项目完成**：A-3（88,427 `receiver_grounded_only`）、Q10（6,208
  `endpoint_not_in_contract`）、Q7/Q8、26,475 条人工抽审仍未做。
- **不表示 113 blocked 已全部解除**：full13 验收前不得写 0。
- **不表示 `registration:null` 等于运行时未注册**：它是源码「同一绑定没有直接
  `RegisterEffect`」的记录；grant 模板由引擎在 grant 时注册，不在本记录断言内。
- **不表示未判字段已证明**。

**本文件不构成完成声明，也不构成对任何未决裁定的代选。**
