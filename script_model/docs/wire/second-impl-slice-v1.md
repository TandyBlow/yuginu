# 独立第二实现：有限语义切片 v1（G-dynamic / G-review）

日期：2026-11-16　范围：校准集（固定源码）　性质：**局部结论，不是验收**

## 0. 这份东西回答什么

问题：生产侧把 `aux.NecroValleyFilter()(tc)`、`Duel.CalculateDamage(...)` 这类
位点记成什么样，是对的还是错的？只看生产自己的记录无法回答，因为记录和产生
记录的代码同源。

做法：另写一套**只读 Lua 源码**的提取端（不引用生产任何模块、不读生产产物），
先把每个位点的**逐字内容**算出来并固化，再拿固化结果与生产结构做中性对账。
两套实现都从源头看同一份源码，因此「对账一致」是有信息量的；但一致不等于
正确（见 §7 边界）。

## 1. 输入（固定）

| 输入 | 值 |
|---|---|
| 源码包 | `D:/software/MDPro3/Data/script.zip`，SHA-256 `daeb8479…b39ef` |
| 语料 | 该包内全部 13,224 个 `.lua`（13,221 卡 + `constant.lua`/`procedure.lua`/`utility.lua`） |
| 合同输入（只读） | `docs/wire/closure_contract/primitive_contract.json`（用于判定「合同外方法」，不抄方法清单作判据） |

独立提取端**不读**：生产 `v2.sqlite3`、总账、`records`、`payload`、`deps`、
`evidence`、保真检查器。生产产物只在 §5 比较阶段读取。

## 2. 支持形状（本切片实际核对的内容）

| 形状 | 源码写法 | 本切片核对的实质内容 |
|---|---|---|
| `call_of_call` | `f(args1)(args2)` | 内层被调表达式原文、内层实参原文与顺序、外层实参原文与顺序 |
| `index_call` | `obj[key](args)` | 被调下标表达式的逐字原文（含拼接/算术）、实参原文与顺序 |
| `field_call`（仅指定方法） | `Duel.M(args)` | 接收者名、方法名、实参原文与顺序 |

除实参内容外，每个位点还记录并核对两项**关系**：所属函数名（含形参表）与
是否位于 `if` 条件内（条件文本按嵌套顺序逐字保留）。

## 3. 未覆盖边界（明确不做）

- 不求值、不推断类型、不判断运行时会走哪条分支；
- 不核对循环深度、闭包捕获、跨函数数据流、返回值来源；
- 不核对方法是否在合同内（只在 G-review 族用合同判定「合同外」，结论单列）；
- 不核对字符串转义的全部细节，也不核对数字字面量的原拼写（十六进制/浮点按
  数值比较，写法差异不计入语义差异，见 §6）；
- 不覆盖 `aux.*` 库函数体内部语义（本切片只看调用点本身）。

## 4. 独立提取端

代码：`docs/wire/second_impl/`（只依赖标准库与包内模块；不引用任何生产模块，
由 `test_second_impl_lua.py::PackageIndependenceTests` 扫描 import 静态证明）。

| 文件 | 职责 |
|---|---|
| `lua_lex.py` | 词法器：注释/长括号/字符串/十六进制与浮点数字面量，逐 token 记行号与偏移 |
| `lua_expr.py` | 表达式解析（优先级爬升），节点保留源串切片 |
| `lua_expr_suffix.py` | 调用实参与函数体解析（挂在同一个 Parser 上） |
| `lua_parse_stmt.py` | 块控制流解析（if/while/for/repeat） |
| `lua_parse_simple.py` | 简单语句解析（do/function/local/赋值/return/break/goto） |
| `slice_sites.py` | 从 AST 取位点：形状、逐字原文、函数/条件上下文 |
| `slice_norm.py` | 归一形（两实现共用同一比较口径，规则不来自生产代码） |
| `slice_discover.py` | 在固定语料上认定切片成员集合 |
| `run_slice.py` | 独立侧命令：`discover` / `extract` |

比较阶段与负控制在独立包**之外**：`docs/wire/slice_stage/`（`compare_stage.py`
对账、`prod_nodes.py` 读生产 V2 调用节点、`negatives_stage.py` 变异、`run_stage.py`
命令）。这样「独立提取端读不到生产产物」是目录结构与 import 关系上的事实，而不
只是口头约定。

独立侧的固化证据：`second-impl-slice-v1.json`（340 个在范围位点的逐字内容，含
全文 extract 的 SHA-256）、`second-impl-slice-discovery-v1.json`（集合口径）、
`second-impl-slice-compare-v1.json`（对账汇总）、
`second-impl-slice-negatives-v1.json`（负控制）。

解析器在全部 13,224 个脚本上 **0 错误**（26 秒），因此「解析不了所以没位点」
不是本切片的隐含缺口。

## 5. 实际结果（可复跑命令与产物）

复跑命令（仓库根目录）：

```
PYTHONPATH=script_model/docs/wire python -m second_impl.run_slice discover <discovery.json>
PYTHONPATH=script_model/docs/wire python -m second_impl.run_slice extract  <discovery.json> <extract.json>
PYTHONPATH=script_model/docs/wire python -m slice_stage.run_stage  compare  <extract.json> <compare.jsonl>
PYTHONPATH=script_model/docs/wire python -m slice_stage.run_stage  negatives <negatives.json>
```

### 5.1 集合口径（对既有说法的核对）

| 项 | 既有材料 | 本切片独立重算 | 依据 |
|---|---|---|---|
| G-dynamic 卡数 | 250 | **250** | `second-impl-slice-discovery-v1.json` → `families.G-dynamic.cards` |
| G-dynamic 位点 | 268 | **268**（`call_of_call` 262 + `index_call` 6） | 同上 `sites` / `shapes` |
| G-review 卡数 | 70 | **70** | `families.G-review.cards` |
| G-review 位点 | 72 | **72**（`field_call` 72） | 同上 |
| 两族交集 | 未核 | **1 卡**（`script/c21501961.lua`） | `families.intersection` |
| 两族并集 | 曾被写作 320 | **319 卡** | 同上 `union_cards` |

结论：**不能把两族卡数直接相加**。并集是 319，交集那 1 张卡同时含两族位点，
所以「250 + 70 = 320」多算了一张。原 250 / 70 / 268 / 72 四个数字被独立重算
复现，保持不变；起始缺口一条未删。

### 5.2 逐位点对账

| 结果 | 位点 | 说明 |
|---|---|---|
| matched | **340 / 340** | 独立签名与生产结构逐层相等（含实参表达式与顺序） |
| signature_mismatch | 0 | — |
| missing_in_production | 0 | — |
| production_only | 0 | 同族形状下生产没有多出独立端看不到的位点 |
| 函数上下文一致 | 340 / 340 | 位点所属函数名与生产指针中的函数段相同 |
| 条件上下文一致 | 340 / 340 | 「位点在 if 条件内」的观测与生产指针是否落在 `/cond` 相同 |

340 = 268（G-dynamic）+ 72（G-review）。

为了让比较公平，比较阶段对两类**表示差异**做了显式归一，并单列而不隐藏：

| 差异 | 生产侧表示 | 独立侧表示 | 处理 |
|---|---|---|---|
| 字符串字面量 | `Lit` + 内容（`"Greater"` → `Greater`） | `string` + 带引号原文 | 去引号后比较 |
| `nil` | `Lit` + `null` | `literal: nil` | 归一为 `nil` |
| 布尔 | `Lit` + `true/false` | `literal: true/false` | 归一为 `bool` |
| 动态下标节点名 | `DynIndex` | `index` | 同名归一为 `index` |
| 一元运算 | `UnOp{op, operand}` | `unop{op, operand}` | 同形归一 |

这几条是**表示层**差异，不是语义差异；它们的来源在源码侧无歧义（字面量内容、
下标表达式、运算符都逐字保留在独立侧记录里）。

## 6. 负控制（实际运行，含变异前后与诊断）

产物：`second-impl-slice-negatives-v1.json`。四条用例全部检出预设错误：

| 用例 | 变异 | 预期诊断 | 实际诊断 |
|---|---|---|---|
| 漏译 | 把 `aux.NecroValleyFilter()(tc)` 整段替换为 `false` | 独立视图丢失该位点 | `dynamic_sites 1→0`，该位点消失 ✔ |
| 错参 | 把实参 `(tc)` 改为 `(tp)` | 签名改变 | `('name','tc')` → `('name','tp')` ✔ |
| 凭空增译 | 注入一行 `aux.NecroValleyFilter()(nil)` | 独立视图多出位点 | `dynamic_sites 1→2` ✔ |
| 比较端捕获 | 同上错参变异后再跑对账 | 不再全 matched | `matched` → `signature_mismatch` ✔ |

「稳定报错但没抓到预设错误」不算检出，所以每条都记录了 `expected` / `observed`
与实际差异文本；四条的 `detected` 均为 true。

## 7. 本切片证明了什么、没证明什么

**有证据支持的局部结论**：
1. 在 319 张校准集卡上，独立解析出的 340 个位点，其调用表达式、实参表达式与
   顺序、所属函数、是否在条件内，与生产 V2 结构逐项一致；
2. 该校准集的成员集合（250 / 70 / 1 / 319）可以只由源码独立重算；
3. 独立端与比较端能捕获漏译、错参、增译三类错误（负控制实测）。

**不能由本切片推出**：
- 不能说这 340 个位点在生产记录里的**语义处理**（动态终点如何闭合、引擎外
  端点如何表示）是正确的——本切片没有核对任何闭合记录；
- 不能说其余 12,000+ 脚本的语义已被独立核对；
- 不能说 `verify_closure_independent.py`/`verify_pool_preview.py`/
  `verify_pool_delivery.py`/`verify_fidelity_surface.py` 是内容侧独立实现：前者
  只读 roster/records 做认领与折叠复算，后两者只做统计与来源字段核对，最后
  一个调用生产保真模块；
- 两实现一致**不单独构成正确性证明**：它们可能共享同一个误解（例如都把
  `aux.NecroValleyFilter()` 的内层空实参当作「无参工厂」）。要证伪这一点需要
  第三方依据（引擎/Lua 参考），不属本切片。

## 8. 后续切片（已落地）

- `second-impl-factory-v1.md`：G-dynamic 的**工厂关系**（262 个 chained call 全部
  解析到「返回闭包」的定义，生产只保留嵌套调用形状）。
- `second-impl-review-v1.md`：G-review 的**装配角色关系**（72 个位点里 71 个与
  生产 role 一致，1 个两侧一致地判为未装配）。

## 9. 下一步（按缺口族扩大）

1. 把切片从「位点内容」扩到「位点语义」：G-dynamic 的闭包返回关系、G-review
   的端点缺失归类，各自需要独立侧从源码读出的前提（工厂函数定义体、调用点
   实参绑定），再与生产记录逐项对账；
2. 按族扩展：先把同样方法用于 G-trigger（码册外码）与 G-ident（接收者身份），
   每族都重复「独立提取 → 固化 → 对账 → 负控制」四步；
3. 需要用户裁定的条款（合同是否扩表、动态终点如何表示）继续单列，不阻塞
   其他族的切片实现。
