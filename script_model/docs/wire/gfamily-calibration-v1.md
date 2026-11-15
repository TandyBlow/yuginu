# G-dynamic / G-review 校准集 v1（清单已机器核验，闭合判据待裁定）

- 编制：2026-11-16（后台 goal，按 `project-goal-pi-v1.md` 的推进顺序）
- 证据文件：`gfamily-inventory-v1.json`（清单）+ `verify_gfamily_inventory.py`（独立重算核验器，零生产导入）
- 状态：**清单成立**（本轮机器核验通过）；**没有设计闭合判据、没有改冻结合同、没有把任何实例记成已闭合**。

## 一、这两族到底是什么（全量实测，不是抽样）

`verify_gfamily_inventory.py` 从三件冻结输入（`script.zip` SHA `daeb8479…`、冻结总账 SHA `83c250…`、`v2.sqlite3`）逐实例重算：在总账 `translation[]` 里 `status∈{gap,unproven}` 且 `gap_id` 为这两族的位点，取它在 V2 树里的节点，按「被调用表达式长什么样」分类。结果：

| 族 | 位点 | 卡 | 形状 |
|---|---|---|---|
| G-dynamic | **268** | **250** | `aux.NecroValleyFilter(f)(…)` 259；`aux.RitualUltimateTarget(…)(…)` 2；`aux.RitualUltimateOperation(…)(…)` 1；`t[k](…)` 6 |
| G-review | **72** | **70** | `Duel.RDComplete()` 42；`Duel.CalculateDamage(…)` 30 |

（两族各有 1 张卡重叠；G-dynamic 的 250 卡合计 82,344 个开放实例，G-review 的 70 卡合计 12,643 个——要关闭某张卡，它全部义务都要有着落，不是只关这 1 个位点。）

## 二、机制：为什么这 340 个位点关不掉

O-DEP 的闭合判据要求「依赖终点在冻结原语合同内（40 条终点）或落在冻结 roster 的函数域内」。这 340 个位点两类都不满足：

1. **调用一个「返回函数的函数」（265 个位点）**
   例：`if aux.NecroValleyFilter(tc) then …` 里真正被调用的是 `aux.NecroValleyFilter(tc)` 的返回值。核验器确认这三个 helper 都在公共库里、且函数体第一条语句就是 `return function(…)`：
   - `Auxiliary.NecroValleyFilter` — `script/utility.lua:920`
   - `Auxiliary.RitualUltimateTarget` — `script/procedure.lua:1842`
   - `Auxiliary.RitualUltimateOperation` — `script/procedure.lua:1862`
   三者都**不在**冻结的 40 条终点内（`in_contract=false`，核验器逐条重算）。于是「这次调用的终点是谁」没有合同身份可对；同时 `procedure.lua:1872` 自身又用 `Auxiliary.NecroValleyFilter(Auxiliary.RitualUltimateFilter)`，形成库间高阶调用链。
2. **用下标当函数（6 个位点）**
   `val[i](c,…)`、`checks[i+1](…)`、`Auxiliary["RitualCheck"..x](…)` 这类：被调表达式是先算下标再调用，V2 已完整记录下标表达式，但合同里没有「下标被调」的依赖映射。
3. **两个引擎接口不在合同里（72 个位点）**
   `Duel.RDComplete()`（42）与 `Duel.CalculateDamage(…)`（30）不在冻结的 31 条引擎终点内；总账把这两类标成 `needs_review` / `static_duel`，没有可对照的终点条目。

**核验器做了什么、没做什么**：它证明上面每个数字、每个形状、每个 helper 的定义行与「不在合同内」都成立（清单里逐字段冻结，任一处被改即 exit 1，已用篡改计数做过负控制）。它**不**证明这些位点应该怎么闭合——那是判据问题，见下节。

## 三、要闭合必须先裁定的三件事（不代选）

**Q-G1 高阶调用（265 位点）**
- 选项 A：把 3 个函数工厂加进「库函数域」并新增「调用返回值」表示规则：内层调用（如 `aux.NecroValleyFilter(tc)`）作为依赖目标登账，外层调用的实参照录，依赖目标递归闭合。
- 选项 B：把 3 个工厂当作引擎级不透明终点（写进引擎终点表），代价是它们的函数体不再纳入闭合义务。
- 选项 C：维持开放（这 250 卡永远保留 268 个缺口）。
- 共同前提：都属于改 `closure_contract/`（Q5 授权面）。选 A 还要回答依赖类别草案里未决的 L3 问题（关系是否必须写进 `deps`）。

**Q-G2 下标被调（6 位点）**
- 选项 A：新增「动态被调」映射：要求下标表达式与接收者都完整记录，依赖目标标为「动态」且不可判为闭合（显式未闭合，而不是 unknown 冒充）。这在语义上诚实但**不会**让这 6 个位点变成已闭合。
- 选项 B：只在下标可静态求值（如字符串常量拼接）时才闭合，其余保留开放。
- 选项 C：维持开放。

**Q-G3 两个引擎接口（72 位点）**
- 选项 A：补进引擎终点表（需给出实参角色与 ABI，如 `Duel.CalculateDamage(card,target[,battle])`）。
- 选项 B：维持开放（70 卡不能闭合）。

## 四、判据一旦裁定后的校准流程（现在就固定下来，避免事后改口径）

1. 对 340 个位点逐位点跑新判据：必须给出「目标身份 + 实参事实 + 闭合依据」，任一缺失即判未闭合。
2. 负控制：把目标身份改错、把内层调用改成另一个 helper、把下标换成常量——三种篡改都必须判红。
3. 整卡复核：这 250 + 70 张卡的 94,987 个开放实例里，不得因为新判据把别的义务「顺带关掉」；被新判据覆盖的实例集合要能逐键枚举。
4. 只有第 1–3 步全过后，才把这两族从缺口账上移走；抽样人工复核（按目标要求的分层口径）不因此免除。

## 五、本轮没有做的事

- 没有新增/修改任何合同条文（`closure_contract/` 零改动）。
- 没有把这些位点标成已闭合，也没有改总账状态。
- 没有替代 `dependency-classes-spec-draft-v1.md` 的未决裁定（DEP-003/004/010、L3）。
