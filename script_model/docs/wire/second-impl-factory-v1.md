# 独立第二实现：工厂关系切片 v2（G-dynamic 的语义层）

日期：2026-11-16　前置：`second-impl-slice-v1.md`（位点内容对账 340/340）　性质：**局部结论**

## 0. 这一片补的是什么

v1 只核对了「位点长什么样」（调用表达式、实参原文与顺序）。但 G-dynamic 的
问题不是长相，而是**关系**：`aux.NecroValleyFilter()(tc)` 里，被外层调用的并不
是 `aux.NecroValleyFilter`，而是它**返回的那个函数**。这条关系如果没被表示出来，
即使位点长得一模一样，语义也是缺的。

v2 只做一件事：**只凭源码**确认这条关系，并核对生产是否表示它。

## 1. 独立侧算出的三件事

对每个 `f(args1)(args2)` 位点：

1. **内层名解析**：在同脚本定义里找 `f`；找不到就去 `script/utility.lua`、
   `script/procedure.lua` 找（`aux.`/`Auxiliary.` 视为同一命名空间）。找不到
   就记 `definition_not_found`，不猜。
2. **是否工厂**：看该定义体里是否有 `return function(...) ... end`；有则取出
   返回闭包的**形参表与可变参标志**。
3. **外层实参与闭包形参的关系**：`exact`（个数相同）/ `more` / `fewer` /
   `vararg`（闭包带 `...`）。

顺带记录闭包体内出现的调用序列（按源码顺序），作为关系证据的一部分；本片不
比较闭包体语义（见 §5）。

## 2. 实际结果（固定源码，可复跑）

```
PYTHONPATH=script_model/docs/wire python -m second_impl.run_factory extract \
    <discovery.json> <factory-extract.json>
PYTHONPATH=script_model/docs/wire python -m slice_stage.run_stage factory-compare \
    <factory-extract.json> <factory-compare.jsonl>
PYTHONPATH=script_model/docs/wire python -m slice_stage.run_stage factory-negatives <out.json>
```

G-dynamic 250 卡的 268 个位点（262 `call_of_call` + 6 `index_call`）：

| 结果 | 数量 | 内容 |
|---|---|---|
| `returns_closure` | **262 / 262** | 全部 chained call 的内层名都解析到「返回闭包」的工厂定义 |
| — 其中 `vararg` | 259 | `Auxiliary.NecroValleyFilter(f)` → 闭包 `function(target,...)`（utility.lua:920-921） |
| — 其中 `exact` | 3 | `Auxiliary.RitualUltimateTarget/Operation`（procedure.lua:1842/1862），闭包形参 9 个 / 8 个，外层实参个数恰好相等 |
| `dynamic_callee` | 6 | 下标在运行时求值（如 `checks[1+#sg](c)`、`val[i](...)`），静态不可确定被调对象；记录下标表达式原文，不猜 |

三个工厂定义（源码逐字）：

| 定义 | 位置 | 返回的闭包 |
|---|---|---|
| `Auxiliary.NecroValleyFilter(f)` | utility.lua:920 | `function(target,...)` → `return (not f or f(target,...)) and not target:IsHasEffect(EFFECT_NECRO_VALLEY)` |
| `Auxiliary.RitualUltimateTarget(filter,…,extra_target)` | procedure.lua:1842 | `function(e,tp,eg,ep,ev,re,r,rp,chk)` |
| `Auxiliary.RitualUltimateOperation(filter,…,extra_operation)` | procedure.lua:1862 | `function(e,tp,eg,ep,ev,re,r,rp)` |

## 3. 与生产表示的中性对账

产物：`second-impl-factory-compare-v1.json`（逐位点 `factory-compare.jsonl`）。

| 生产状态 | 位点 | 判定依据 |
|---|---|---|
| `structure_only` | **262** | 生产 V2 有嵌套调用结构（`Call{callee: Call{...}}`），但该文档内**没有任何承载定义/闭包关系的字段**，也没有出现 `utility.lua`/`procedure.lua`/`Auxiliary.` 的定义指向 |
| `not_applicable_static` | 6 | 动态下标，静态不可判定（独立侧同样不猜） |

配套核对（只读合同文件）：`primitive_contract.json` 声明的 40 个方法里，
`NecroValleyFilter`、`RitualUltimateTarget`、`RitualUltimateOperation` **都不在
其中**。也就是说：

- 源码里存在「工厂 → 返回闭包 → 外层调用」这条关系；
- 生产 V2 只保留了嵌套调用**形状**，没有表示这条关系；
- 冻结合同也没有可供承载它的条目。

这三句是各自独立可查的事实，不构成「必须改合同」的裁定，也不构成「生产实现
有缺陷」的判定——它只是把 G-dynamic 这条缺口的**具体缺在哪一步**写清楚了。

## 4. 负控制（实际运行，含变异前后）

产物：`second-impl-factory-negatives-v1.json`，三条全部检出：

| 用例 | 变异 | 预期 | 实际 |
|---|---|---|---|
| 工厂不再返回闭包 | 把 `Auxiliary.NecroValleyFilter` 整段改成 `return f` | 分辨率不再是 `returns_closure` | 变异前闭包 `['target']` + `vararg=true` → 变异后 `closure=null` ✔ |
| 闭包形参变化 | 删掉 `RitualUltimateTarget` 闭包的 `chk` 参数 | 闭包形参表改变 | 9 个 → 8 个 ✔ |
| 内层名为未定义 | `aux.NecroValleyFilter()` → `aux.NoSuchFactory()` | 记为 `definition_not_found` | `returns_closure` → `definition_not_found` ✔ |

## 5. 边界（这一片没证明的）

- **不比较闭包体语义**：只看「它返回了一个函数、形参是什么」，没有核对闭包
  里 `Duel.IsExistingMatchingCard(...)` 等调用是否正确（那是族内下一片）；
- **不做别名/传递分析**：内层名必须是直接写出的 `a.b` 形式，经变量间接持有的
  工厂（`local h=aux.X; h()()`）本片不解析，遇到即为 `definition_not_found`；
- **只解析同脚本 + 两个公共库**：其他脚本定义的工厂不会被找到；
- **arity 不等于正确性**：`exact` 只说明个数相等，不校验每个实参语义位置；
- 本片不涉及生产记录（records/payload），因此**不能**用来证明任何闭合结论。

## 6. 顺带发现并修掉的一个自身缺陷

写 v2 时，独立解析器对 `return function(target,...)` 丢了 `vararg` 标志：
`lua_expr.simple()` 构造函数字面量节点时只带了 `params`，没带 `vararg`，导致
`NecroValleyFilter` 的闭包被记成「定参 1 个」，arity 从 `vararg` 退化成
`fewer`。这是独立侧自己的 bug，由 v2 的交叉检查（源码里明明有 `...`）暴露，
已修并加测试 `test_vararg_closure_is_preserved` 钉住。记录在此，因为它是
「独立实现也需要被核对」的直接例证。

## 7. 下一步

1. 闭包体语义片：对 262 个工厂闭包，逐条核对闭包内调用（如
   `Duel.IsExistingMatchingCard` 的过滤器参数位置）与生产记录是否一致；
2. G-review 片：`Duel.RDComplete` / `Duel.CalculateDamage` 的 72 个位点做同样的
   「实参内容 + 上下文关系」独立核对（v1 已对账内容，尚未对账「这两个端点不在
   合同内、生产如何处置」）；
3. 按族扩展时复用同一套四步：独立提取 → 固化 → 中性对账 → 负控制。
