# 独立第二实现：装配角色切片 v3（G-review 的关系层）

日期：2026-11-16　前置：`second-impl-slice-v1.md`、`second-impl-factory-v1.md`　性质：**局部结论**

## 0. 这一片补的是什么

`Duel.RDComplete()` / `Duel.CalculateDamage(a,b,true)` 这两个引擎调用不在冻结
合同里（合同 40 个方法，两者都查不到）。它们在卡上做什么，取决于**所在函数被
装配成哪个效果的哪个角色**——同一段代码写成目标处理还是效果处理，语义不同。

v1 已核对这 72 个位点的**内容**（实参原文与顺序，340/340 一致）。v3 补的是
**关系**：位点所在函数 → 被装配到哪个效果变量、哪个角色、哪个词法作用域。

## 1. 独立侧算出的三件事

1. **词法归属**：位点落在哪个函数里（形参表一并记录）；
2. **装配关系**：整份脚本里 `eN:SetCondition/SetCost/SetTarget/SetOperation/
   SetValue/SetReplaceCode/SetDeclareCost(f)` 这类调用，把 `f` 解析到函数，
   得到「函数 → (效果变量, 角色, 装配所在函数)」；
3. **身份作用域**：同名的 `e2` 可能在不同函数里各创建一次，只有
   (效果变量, 装配所在函数) 才算同一个效果——这正是本片第一版漏掉、被对账
   暴露出来的地方（见 §5）。

## 2. 实际结果（固定源码，可复跑）

```
PYTHONPATH=script_model/docs/wire python -m second_impl.run_review extract-review \
    <discovery.json> <review-extract.json>
PYTHONPATH=script_model/docs/wire python -m slice_stage.run_stage review-compare \
    <review-extract.json> <review-compare.jsonl>
PYTHONPATH=script_model/docs/wire python -m slice_stage.run_stage review-negatives <out.json>
```

G-review 70 卡 / 72 位点（`RDComplete` 42、`CalculateDamage` 30）：

| 独立侧事实 | 数量 |
|---|---|
| 所在函数被装配为**效果处理**（`SetOperation`） | 71 |
| — 装配在 `initial_effect` 内 | 70 |
| — 装配在另一个函数 `activate` 内（`e2@activate` 那一处） | 1 |
| 未被装配（该函数没被任何 `SetXxx` 引用） | 1 |

## 3. 与生产表示的中性对账

产物：`second-impl-review-compare-v1.json`（逐位点 `review-compare.jsonl`）。

| 状态 | 位点 | 说明 |
|---|---|---|
| `role_agrees` | **71 / 72** | 独立侧 (效果变量, 角色, 作用域) 与生产 V2 `effects[].handlers` 完全一致 |
| `unwired` | 1 | 两侧都判定「该函数未被装配」（`script/c23446369.lua` 的 `s.tattack`）——是**一致的否定结论**，不是分歧 |

也就是说：这 72 个位点不但内容一致，**它们挂在哪个效果、哪个角色**也一致，
包括 `script/c86449372.lua` 里 `e2` 在两个函数里各创建一次的那个易混情形。

## 4. 负控制（实际运行，含变异前后）

产物：`second-impl-review-negatives-v1.json`，三条全部检出：

| 用例 | 变异 | 预期 | 实际 |
|---|---|---|---|
| 装配被摘掉 | `e1:SetOperation(c11508758.ctlop)` → `SetOperation(nil)` | 该函数不再有角色 | `ctlop` 角色 `['operation']` → `[]` ✔ |
| 装配改指向 | 改成 `SetOperation(c11508758.ctlcon)` | 角色迁移到另一函数 | `ctlop` 空、`ctlcon` 变为 `condition+operation` ✔ |
| 不虚构角色 | 对没有任何装配的库文件跑映射 | 映射必须为空 | `mapping_size 0` ✔ |

## 5. 这一片暴露并修掉的两个独立侧缺陷（重要）

1. **效果变量没有作用域**：`script/c86449372.lua` 里 `e2` 在 `initial_effect` 和
   `activate` 里各创建一次。第一版独立侧只按函数名归角色，把 `damop` 记成
   「属于 `e2`（顶层那个）」，对账立刻报 `role_differs`：生产说的是
   `e2@activate`。修法是把「装配调用所在的词法函数」作为身份的一部分。
2. **scope 命名约定不同**：生产在 `initial_effect` 内装配时 `node_id` 不带
   `@scope`，独立侧会写出函数名。这不是语义差异，已在比较阶段显式归一
   （`initial_effect` 与「无 scope」都记作 `<initial>`），并在报告里单列。

这两条都不是「生产错了」或「独立侧对了」的结论，而是**对账把两侧的表示差异
逐条逼出来**的例证；不归一就无法区分「真的不同」和「写法不同」。

## 6. 边界（这一片没证明的）

- 不比 handler 体内语义（`RDComplete` 之后牌面怎么变，本片不管）；
- 不做别名/闭包传播：装配目标必须是直接写出的函数名，`local f=s.op; e:SetOperation(f)`
  这种写法本片解析不到，会落成「未装配」；
- 只解析同脚本内定义的函数（跨脚本 handler 不解析）；
- 「未装配」不等于「无关」：该函数可能通过其他方式被调用（例如作为过滤器传参），
  本片不追踪；
- 与 v1/v2 一样，本片**不涉及生产闭合记录**，不能用来证明任何闭合结论。

## 7. 下一步

1. 闭包体语义片（G-dynamic 262 个工厂闭包内部的调用逐条核对）；
2. 把同一方法用到 G-trigger（码册外码）与 G-ident（接收者身份）两族；
3. 每族扩片仍按四步：独立提取 → 固化 → 中性对账 → 负控制，并像本片一样把
   「对账暴露出的自身缺陷」写进报告。
