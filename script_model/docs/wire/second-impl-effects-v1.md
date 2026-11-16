# 独立第二实现 · 切片 v5：效果事实（G-trigger 前置）

本文件记录一次**有界切片**的实测结果：只凭源码算「哪个效果对象被装配了什么」，
再与生产 V2 的效果记录做中性对账，并跑真实负控制。它**不**是对生产语义的判定，
也**不**表示本切片的启发式已被接受为正确语义（见文末「未获接受的部分」）。

## 1. 这一片要解决什么

G-trigger 族的缺口问的是「触发点为什么没被认出」。要判断这一点，先要有一个独立
答案：**源码里到底装配了哪些效果对象，每个对象的类型组合（`SetType`）和事件/效果
码（`SetCode`）是什么**。生产侧如果把这些记错或记漏，后面所有触发判定都会跟着错。

## 2. 独立判据（只看源码，不抄名单）

判定「某个变量是效果对象」只用源码里看得见的三类依据：

1. `x = Effect.CreateEffect(...)` → 创建；
2. `x = y:Clone()` **且** y 是同作用域里更早被认定为效果对象 → 克隆；
   （`sg = sg1:Clone()` 这种组的克隆不算，靠第 2 条的前半句排除）
3. `x = f(...)` 且 f 的**定义**（同脚本 → `utility.lua` → `procedure.lua`）最终返回
   一个效果对象 → 辅助构造；包装型工厂（`AddRitualProcGreater2` → `AddRitualProcUltimate`）
   继续向下判定，限深 4 层，互相转调的环由占位缓存阻断；找不到定义时返回「不知道」，
   不猜。

属性归属：某次创建之后、同名变量下一次创建之前的 `Set*` 调用属于该次创建；同一
作用域同名多次创建按出现顺序编号（第 2 次记序号 2，与生产 `e2#2` 同口径）。
装配动作按引擎命名约定取以 `Set` 开头的方法——这是**命名约定**，不是从生产规则表
抄来的名单。

## 3. 输入、命令、产物

- 输入：`script.zip`（sha256 `daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef`）。
- 有界样本：`sorted(corpus)[::13]` → 1,018 个脚本（确定性等距，可复现）。
- 全池枚举：13,224 个脚本（只为回答码册覆盖面，不做全池语义断言）。

```
PYTHONPATH=script_model/docs/wire python -m second_impl.run_review extract-effects <sample.json> <extract.json>
PYTHONPATH=script_model/docs/wire python -m slice_stage.run_stage effects-compare <extract.json> <compare.jsonl>
PYTHONPATH=script_model/docs/wire python -m slice_stage.run_stage effects-negatives <negatives.json>
PYTHONPATH=script_model/docs/wire python -m second_impl.run_codepairs <codepairs.json>
```

产物：`second-impl-effects-v1.json`（提取摘要）、`second-impl-effects-compare-v1.json`
（对账摘要）、`second-impl-effects-negatives-v1.json`（负控制）、
`second-impl-codepairs-v1.json`（全池码对枚举）。提取耗时 9.0 秒（1,018 脚本），
全池枚举 194 秒。

## 4. 结果

### 4.1 有界样本对账（2,908 个效果对象，全部配对成功）

| 项 | 一致 | 不一致 | 说明 |
| --- | --- | --- | --- |
| 效果身份（变量+序号+作用域） | 2,908 | 0 | 两侧效果集合完全相同 |
| `SetType` 类型组合 | 2,693 | 0 | 其余 215 个两侧都无 `SetType` |
| `SetCode` 码 | 2,398 | 132 | 见 4.2 |
| 装配属性序列（名称与顺序） | 2,908 | 0 | 逐条一致，含重复属性 |

提取来源分布：`create` 2,689、`clone` 214、`helper_created` 5。

### 4.2 132 个码差异——同一类缺口

132 条全部是「独立侧有文本、生产侧为 `None`」，没有一条是两侧各有一个不同的值：

- 122 条是**组合表达式**码，例如 `EVENT_PHASE+PHASE_END`、`EVENT_PHASE+PHASE_STANDBY`；
- 10 条是**数字字面量**码，例如 `20932152`、`37511832`。

也就是说：生产的 `SetCode` 只认出「单个具名常量」，组合表达式与数字字面量一律丢成
空。独立侧保留逐字文本，因此这类差异说明的是**生产表示覆盖不到这两种写法**，不是
两侧解析对不上。这与池级归因里 `value_literal_unsupported` 这一标签是同一现象的
不同测法。是否需要扩展表示（以及扩到哪种写法）属于待裁定事项，不在本切片内自行决定。

### 4.3 全池码对枚举（13,224 脚本，回答「码册覆盖面」）

- 有 `SetCode` 的效果位点共 **33,553** 个；
- 不同 `(类型组合, 码)` 对共 **983** 个，其中 131 个对没有 `SetType`（2,658 个位点）；
- 落在冻结码册 7 个对上的位点是 **699** 个（约 2.1%）；也就是说 97.9% 的码位点
  用的组合不在冻结码册里。

这组数字只回答「冻结码册覆盖了哪些组合」，不评价码册该不该扩。

## 5. 负控制（实际执行，不是计划）

| 控制 | 注入的错误 | 期望 | 实际 |
| --- | --- | --- | --- |
| `drop_settype` | 删掉一条 `SetType` | 类型消失 | 检出 |
| `wrong_code` | 改掉一条 `SetCode` | 码变 | 检出 |
| `invent_effect` | 凭空加一个效果 | 效果数增加 | 检出 |

三项全部 `detected=true`（`second-impl-effects-negatives-v1.json`）。

## 6. 开发中自暴露并修掉的缺陷（都已进测试）

1. **`Clone` 被当成属性**：`local e2=e1:Clone()` 起初被记成 e1 的一条 `Set` 属性，
   导致 `e1@spop` 属性数 5 对生产 4。改为「装配动作只取 `Set*`」后一致。
2. **组克隆被当成效果**：`local sg=sg1:Clone()` 被误判为效果对象（来源 `clone`），
   生产侧没有该效果。改为「接收者必须是同作用域已认定的效果对象」。
3. **包装型工厂没跟到底**：`aux.AddRitualProcGreater2` 只是转调
   `AddRitualProcUltimate`，起初判为「不是效果」，样本里出现 2 个
   `effect_missing_in_independent`。改为按返回表达式递归下钻（限深+环防御）后归零，
   并由 `test_wrapper_factory_chain_is_followed` 与
   `test_mutually_recursive_wrappers_terminate` 固定。

## 7. 未覆盖的边界（明确记录，不当作已覆盖）

- 动态索引调用 `f()(...)` 里的内层调用（与 v1 切片同一边界，6 个位点）；
- `SetCode` 的实参不是字面量/常量的情况（例如传入函数参数），本切片只照录文本，
  不推断其值；
- 在嵌套闭包内部创建、却在外层作用域被引用的效果对象，编号口径未与生产逐一对齐；
- `helper_created` 只覆盖「定义能找到且返回效果」的辅助构造函数，找不到定义的不猜。

## 8. 未获接受的部分

本切片的效果事实（来源分类、属性归属、序号身份）是一份**可复核的独立测量**，
不是被接受为正确的语义定义；它证明了「在这一批脚本上两侧能对上、对不上的地方能
归因」，但没有证明生产的触发语义正确，也没有证明本实现覆盖全池。后续按族扩展时
以同样口径继续，不以此文件代替验收。
