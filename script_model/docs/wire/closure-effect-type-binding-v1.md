# 效果类型绑定的作用域缺陷（生产侧修复，2026-11-16）

## 1. 现象

独立第二实现在全池诊断里只报了 1 条差异：`script/c42717221.lua` 的
`/functions/c42717221.atkop/body/body/1/branches/0/body/body/3/expr`（`SetCode(EFFECT_CANNOT_ATTACK)`），
记录声称 `effect_type = EFFECT_TYPE_SINGLE`，源码写的是
`EFFECT_TYPE_FIELD`（第 65 行）。

## 2. 源码事实

```
64     local e1=Effect.CreateEffect(c)
65     e1:SetType(EFFECT_TYPE_FIELD)
66     e1:SetCode(EFFECT_CANNOT_ATTACK)
...
72     if ... then
73         local e1=Effect.CreateEffect(c)
74         e1:SetType(EFFECT_TYPE_SINGLE)
75         e1:SetCode(EFFECT_UPDATE_ATTACK)
```

同一个函数里 `e1` 被**第二个分支重新绑定**。第一个效果类型是 FIELD，第二个是 SINGLE。

## 3. 生产侧为什么给错了

`closure_declarations.code_slot()` 收集 `SetType/SetRange/SetTargetRange/SetProperty` 时，
只用「同一文件 + 同一函数 + 接收者名字相同」做匹配，**不区分第几次绑定**，并且后遍历到的
值覆盖先前的值（最后一行胜）。于是第 66 行的记录拿到的是第 74 行的 `EFFECT_TYPE_SINGLE`。
第 74 行的类型恰好命中码册，所以记录生成了；真实类型 `(EFFECT_TYPE_FIELD, EFFECT_CANNOT_ATTACK)`
不在冻结合同码册里，若按源码绑定本应不生成该记录。

同类函数 `closure_attr_src.effect_type_of()` 有完全相同的「同名、最后一行胜」问题。

## 4. 修复

两处都改为**按绑定实例**取值：

- 新增 `_binding_spans(path, fn, var, rows)`：找出该函数内 `var ← Effect.CreateEffect/Clone`
  的绑定行号（按调用行的 `span`，语句里的赋值目标名从 V2 AST 读取）。
- `_nearest_binding(spans, span)`：取使用点之前最近的一次绑定。
- `_same_binding(row, other, ...)`：属性行与记录行必须落在**同一次绑定**之内；没有行号
  （`span` 缺失）的属性行一律不借。
- 同一绑定内出现多行 `SetType` 时，取离记录行最近的一行，结果与遍历顺序无关。

## 5. 影响（全池，13,224 脚本）

| 项 | 修复前 | 修复后 |
| --- | --- | --- |
| 记录总数 | 2,229,314 | 2,229,318 |
| 记录数发生变化的脚本 | — | 6 |
| 其中记录变多 | — | 5（补回真实类型命中码册的触发记录） |
| 其中记录变少 | — | 1（`c42717221`，真实类型不在码册，原记录是借来的） |

逐脚本：

| 脚本 | 记录数 | 变化 |
| --- | --- | --- |
| `c29265962` | 276→277 | +1 `O-TRIGGER`（`EFFECT_TYPE_SINGLE` + `EFFECT_CANNOT_ATTACK`，源码第 57-58 行） |
| `c42717221` | 329→328 | −1 `O-TRIGGER`（源码是 FIELD，码册无此组合） |
| `c50933533` | 284→285 | +1 `O-TRIGGER`（`EFFECT_TYPE_SINGLE` + `EFFECT_PIERCE`，第 58-59 行） |
| `c57511992` | 296→297 | +1 `O-TRIGGER`（`EFFECT_TYPE_SINGLE` + `EFFECT_CHANGE_CODE`，第 58-59 行） |
| `c63144961` | 268→269 | +1 `O-TRIGGER`（`EFFECT_TYPE_SINGLE` + `EFFECT_DIRECT_ATTACK`，第 83-84 行） |
| `c79867938` | 105→106 | +1 `O-TRIGGER`（`EFFECT_TYPE_SINGLE` + `EFFECT_INDESTRUCTABLE_COUNT`，第 15-18 行） |

新增的 5 条逐条核对过源码：类型行与码行相邻且同属一次绑定。少的 1 条正是被独立实现抓到的那条。

## 6. 验证

- 试点三件产物（`closure_records/cards/run`）修复后重新生成，SHA 仍为
  `8e94ac7b / 2098f73f / c3fbf759`，与仓库基线逐字节一致。
- 全池交付重跑（`script_model/_out/pool_delivery_full2`，1,202.6 s），
  `verify_pool_delivery.py` → `failures=none`，13,224 卡、2,229,318 记录。
- 独立第二实现按「校准后的受检字段」重跑全池：`agrees 1,967,249 / unjudged 262,069 / differs 0`。
- 新增测试 `test_closure_declarations_scope.py`（4 项）：两个绑定互不借用、最近绑定选择、
  无行号的行不借。

## 7. 边界

- 这是生产侧内容修复，**不是**冻结合同改动；码册（`criteria-v4`）未变。
- 少掉的 1 条记录让 `O-TRIGGER` 未认领数 +1：这是真实缺口（码册缺
  `(EFFECT_TYPE_FIELD, EFFECT_CANNOT_ATTACK)`），不是回归。
- 本次只修「同名局部变量复用」这一类；跨分支/跨函数的数据流仍未建模（见
  `second-impl-scoped-evidence-v1.md` 的未受检字段）。
