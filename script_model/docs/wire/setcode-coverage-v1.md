# 码在册却没有触发记录的位点（全池 1,516 个）

## 1. 这份材料回答什么

覆盖诊断里有一类位点最容易被误当成实现漏项：源码写了 `SetCode(C)`，`C` 这个常量**在
冻结码册里出现过**，但交付里没有对应的触发记录。如果这类位点很多，说明是生产漏认领；
如果是「码在册、但源码的类型与码册的组合不同」，那属于码册范围问题。

结论先给：**在冻结码册的组合范围内，生产没有漏掉任何一条触发记录（0 条）**。
1,516 个位点全部落在下面三种口径原因上。

## 2. 判据（只看源码与冻结合同）

1. 找 `SetCode(C)` 所在语句的效果变量 `v`；
2. 在同一函数里按书写顺序（含嵌套分支）找 `v` 的绑定：`Effect.CreateEffect(...)` 或 `x:Clone()`；
   取该 `SetCode` 之前最近一次绑定作为「同一次绑定」区间；
3. 在该区间内找**接收者也是 `v`** 的 `SetType(T)`；
4. 按 `T` 的形态分类：含 `+` 是组合类型；否则看 `(T, C)` 是否在码册里。

## 3. 结果（全池 13,224 脚本）

| 原因 | 位数 | 含义 |
| --- | --- | --- |
| 组合类型不在码册 | 1,220 | 源码写 `EFFECT_TYPE_TRIGGER_F+EFFECT_TYPE_SINGLE` 这类组合，码册只列单一类型 |
| 单一类型 + 码的组合不在码册 | 272 | 例如 `(EFFECT_TYPE_FIELD, EFFECT_CANNOT_ATTACK)` |
| 该效果对象自己的绑定里没有 `SetType` | 24 | 效果由 `x:Clone()` 得来（类型继承自被克隆对象），合同没有 `Clone` 条目，不能自行推断 |
| **组合在码册、但没记录** | **0** | 生产在码册范围内没有漏认领 |

按码看最集中的几个：

| 码 | 组合类型 | 组合不在册 | 无 SetType |
| --- | --- | --- | --- |
| `EVENT_SUMMON_SUCCESS` | 1,220 | 24 | 12 |
| `EFFECT_CANNOT_ATTACK` | 0 | 117 | 10 |
| `EFFECT_PIERCE` | 0 | 56 | 2 |
| `EFFECT_INDESTRUCTABLE_COUNT` | 0 | 43 | 0 |

`EVENT_SUMMON_SUCCESS` 几乎全部是组合类型（`EFFECT_TYPE_TRIGGER_O+EFFECT_TYPE_SINGLE` 之类），
说明码册的「类型×码」键与脚本实际写法不匹配，这是 Q7 码册范围问题，不是记录漏项。

## 4. 24 个「自己绑定里没有 SetType」的例子

```
local e3=Effect.CreateEffect(c)
e3:SetType(EFFECT_TYPE_TARGET)
e3:SetCode(EFFECT_CANNOT_CHANGE_POSITION)
...
local e4=e3:Clone()
e4:SetCode(EFFECT_CANNOT_ATTACK)   -- 类型继承自 e3，但源码里没有第二处 SetType
```

要认领这类位点，需要合同写明「`Clone` 复制哪些属性」。冻结的
`primitive_contract.json` 里没有 `Effect.Clone` 条目（全文搜索 `Clone` 无命中），
所以我按「不臆造判据」留在未认领，不自行推断。

## 5. 与裁定的关系

- 本材料是 Q7（码册范围）的实测影响：若码册扩到「组合类型」与「实际出现的单一类型×码」，
  可多认领 1,492 个触发记录（1,220 + 272），并让码册键与脚本写法一致。
- 另有 24 个位点需要第二个裁定：合同是否声明 `Clone` 的属性继承规则。
- 无论哪种裁定，**生产侧在现有码册内没有漏项**这一结论不受影响。

## 6. 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.setcode_attribution \
    script_model/_out/pool_delivery_full2 <out_dir>
```

输出 `setcode.json`：`cases` 总数、按原因计数、按码计数、样例位点。本文数字取自
`.git/pi-semantic-goal/runs/setcode8/setcode.json`。
