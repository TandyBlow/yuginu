# Q-CONTRACT-DOMAIN `domain_call_slot`（v1，2026-11-19）

按 `delegated-rulings-v1.md` Q-CONTRACT-DOMAIN A：给「只有结构原子/兄弟义务覆盖」的
开放实例补**调用语义**载荷。**不改变义务标签**：记录仍用该实例的 obligation/id；
`domain_call_slot` 证明的是指针处那次调用的终点、接收者位置与实参，不是该义务的
专属关系（如身份链、注册绑定）。full15 未跑前不写全池数。

## 1 合同（`fields-v5` → `fields-v6`）

```
domain_call_slot: {endpoint: str, call_ptr: str,
  receiver: {kind: str, ptr: str|null},
  args: array<{slot: int, value_kind: enum{lit|const_ref|name|expr},
               literal: str|int|float|bool|null, ptr: str|null}>, order: int}
```

## 2 生产与核验

- `wire/closure_domain.py`：仅对 `Invoke`/`Call` 指针兜底；非调用不产记录。
- `wire/closure_run.py::_dispatch`：义务构造器未产出记录的开放实例，加兜底。
- `slice_stage/records_domain.py`：独立 AST 重新取终点/接收者/实参；`expr` 实参只比
  slot 数，`lit=null` 接受源码 `nil`，数字按值、字符串去引号。
- `slice_stage/full_pool_content.py`：按表示 kind 分派到 `records_domain`。

## 3 定向实测（`[本轮实测]`）

113 卡（此前 full14 的 4,409 个 `record_same_ptr`）：

| 项 | full14 | +Domain 兜底 |
| --- | --- | --- |
| 记录 | 26,103 | **30,504** |
| `full_pool_content` | 26,103 agrees | **30,504 agrees / 0 differs** |
| 逐实例 | exact 26,103 / same_ptr 4,409 | **exact 30,504 / same_ptr 8** |
| acceptance | 113 clean | **113 clean** |

2,204 卡样本（i%6==1）：

| 项 | full14 同代码 | +Domain 兜底 |
| --- | --- | --- |
| 记录 | 383,034 | **442,520** |
| `full_pool_content` | 383,034 agrees | **442,520 agrees / 0 differs** |
| 逐实例 | exact 383,034 / same_ptr 59,594 | **exact 442,520 / same_ptr 108** |
| acceptance | 2,204 clean | **2,204 clean** |

## 3.1 full15 实测与修正（`[本轮实测]`）

full15（作业 266414）：13,224 脚本 / **2,646,894 记录** / agrees 2,646,852 /
**differs 42**；42 条全是 `receiver_kind_differs`，集中在 `c24207889.lua`：
V2 把 `c[p][race]:Clear()` 的接收者写成 `DynIndex`，独立 AST 写 `index`。
生产与核验器统一 `DynIndex`→`Index` 后，单点复现为 `agrees`；full16 重跑验证。
逐实例账本：`record_exact` 2,646,894、`record_same_ptr` **536**（full14 为 353,076）。
full16（作业 266424）：2,646,894 记录 / **agrees 2,646,894 / differs 0**；
同代账本 exact 2,646,894、same_ptr 536（全是 `chained_call`/`dynamic_call`：
`aux.X()(c)` 这类被调者本身是调用的形态）；acceptance 13,224 clean。
生产/核验器给这类动态调用写 `<dynamic>` 终点后，full17（作业 266488）重跑验证。

本地对 full16 的 536 个 same_ptr 逐条重放（`[本轮实测]`）：524 个可由
`domain_call_slot` 产出并通过独立核验；**12 个不是调用节点**（链式调用的
`lhs`/`operand` 子表达式，如 `c22398665.RitualCheck` 的 `.../lhs/lhs/lhs`），
`domain_call_slot` 不能也不应替它们编造 `call_ptr`。因此 full17 完成后的剩余
`record_same_ptr` 预期为 **12**（若 full17 未超时），不是 0；这 12 个由结构原子覆盖，
属 Q-CONTRACT-DOMAIN 的边界待裁定项。

full17 交付已实测（`[本轮实测]`）：`cards=13224`、`records=2647418`、
`unclaimed=12`（O-DEP 6 + O-IDENT 6）、`manifest_sha256=d5b866bd…00efd5`、
`fields-v6`。full17 原作业 `266488` 在 2h 限制下于内容核验阶段超时，但**交付本身已完整**；
已另提 eval-only 作业 **266730**（不重生成，只跑内容核验 + 同代账本 + acceptance）。

full17 的 12 个残余随后定位为 **Call + DynIndex 被调者**（`c22398665.RitualCheck`、
`val[i](...)` 等）。生产/核验器增 `<indexed>` 终点与接收者 `Index` 后，本地对 full16
全部 536 个 same_ptr 重放 **536/536 产出并通过独立核验**；full18 作业 **266836**
（4h）重生成 + 内容 + 同代账本 + acceptance。

## 4 未完成

- full15 全池重生成 + 同代账本 + acceptance 未跑；上面的 113/2,204 是定向实测。
- 非调用指针不兜底：113 卡剩 **8** 个、2,204 卡剩 **108** 个 `record_same_ptr`；
  全池量待 full15 实测。这些是结构原子已表达、但没有调用可写的形态。
- `domain_call_slot` **不证明**义务专属语义（身份/注册/角色）；它只证明调用。
- 26,475 条人工抽审 **0/26,475**（未执行，agent 不得冒充）；12 个非调用链子表达式仍是待裁定项。

**本文件不构成完成声明。**
