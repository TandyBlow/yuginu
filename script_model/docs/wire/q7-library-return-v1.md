# Q-§7 库返回效果认领（v1，2026-11-18）

按 `delegated-rulings-v1.md` 的 **Q-§7 A** 实施：卡内 `aux.X(...)` 返回的效果对象，
在公共库内找到已证明的 `Effect.CreateEffect` 创建点；记录显式写
`origin=library_return` 与该创建点。**未完成全量验收**：full12 仍需重生成并在 HPC
重跑；136 blocked 是否全部消除取决于 76 个 helper 是否都满足证明规则。

## 1 合同修订（`fields-v3` → `fields-v4`）

`lifecycle_record.creation` 增加：

| 字段 | 值 |
| --- | --- |
| `origin` | `local_create`／`library_return` |
| `lib_creation_ptr` | `null` 或 `<公共库路径>#<创建点 JSON 指针>`，如 `script/procedure.lua#/functions/Auxiliary.AddRitualProcUltimate/body/body/1/values/0` |

`closure_contract/manifest.json` 的 `field_contract.json` pin 已同步；修订记录见
`closure_contract/amendments-v1.md`。

## 2 证明规则（只认可证）

卡内赋值右值必须是：

- `aux.X(...)`／`Auxiliary.X(...)`／裸 `X(...)`，且该命名在卡内函数未被参数/局部遮蔽；
- 在三个公共库（`utility.lua`／`procedure.lua`／`constant.lua`）中找到同名函数；
- 该函数**每个带值 return** 都返回同一已证明创建：
  - `return <local>`：`local` 在使用点最近的可见赋值是 `Effect.CreateEffect`/`Effect.GlobalEffect`/已证明 `Clone`；
  - `return X(...)`：递归解析 X（深度 ≤4、防环），X 的每个带值 return 也满足本规则；
  - `return nil/false` 或无值 return：允许（分支不返回效果）；
  - 其它形态：不认领。
- 多个 return 指向不同创建点：不认领。

## 3 实现

| 文件 | 改动 |
| --- | --- |
| `wire/closure_lifecycle_lib.py` | 新增：跨三库的递归创建点证明 + 遮蔽检查 |
| `wire/closure_lifecycle.py` | `_record` 在直接创建失败时走库返回；`creation` 写 `origin`／`lib_creation_ptr`；`/effects/N` 无函数时从 `source_candidates` 取函数 |
| `docs/wire/verify_closure_expect.py` | 独立实现 `assignment_at`／`_utility_returns`／`library_creation_at`（不导入生产） |
| `docs/wire/verify_closure_expect_more.py` | `expected_lifecycle` 产出同样字段 |
| `docs/wire/slice_stage/records_reg.py` | 全池 O-REG 检查：`origin=library_return` 时独立复核库内创建点与返回链 |
| `docs/wire/verify_closure_contract_nested.py` | `creation` 形状加两字段 |
| `docs/wire/tests/test_records_library_creation.py` | 正例/错引用/缺引用 3 项 |

## 4 定向实测（`[本轮实测]`）

- `c12157563` 的 `local e1=aux.AddRitualProcEqual2(...)`：库函数在 `procedure.lua`，
  其 `return` 调用 `Auxiliary.AddRitualProcUltimate`，后者返回
  `/functions/Auxiliary.AddRitualProcUltimate/body/body/1/values/0` 的创建。
- 重生成该卡后，`/effects/0#O-REG` 记录出现：
  `origin=library_return`、`lib_creation_ptr=script/procedure.lua#/functions/Auxiliary.AddRitualProcUltimate/body/body/1/values/0`。
- 4 卡全池内容核验：670 条记录，**differs 0**；库记录 `agrees`。

## 5 测试

wire 生产测试 **741 passed / 105 skipped / 175 subtests**；docs 独立核验测试
**201 passed**（含新增 3 项）。

## 6 未完成

- full12 重生成 + HPC `full_pool_content`/`acceptance`：见 `goal-hpc-continuation-v1.md`；
  136 blocked 的消除数待实测，不得预先声称。
- 库 helper 若不满足规则（返回不同创建/非效果对象/不可解析），仍保持未认领并逐条留证。
- 26,475 条人工抽审未开始；A-3／Q10／Q7／Q8 未动。

**本文件不构成完成声明，也不构成对任何未决裁定的代选。**
