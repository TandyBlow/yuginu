# 17 组起始缺口逐实例留账（v1）

总目标要求「以现有 2,647,430 个开放实例、17 组缺口建立起始账本，逐项保留完成记录」，
并且「不得通过删脚本、删义务或换统计口径提高完成率」。本文件就是对这句话的**对账**：
分母照抄冻结账本，不重算、不删项；覆盖按逐实例位点算。

## 1. 分母（不可动）

| 项 | 值 | 来源 |
| --- | --- | --- |
| 开放实例 | **2,647,430** | `_out/completeness_final/backlog.json`，SHA 前 12 位 `560fc254df6b` |
| 缺口组 | **17** | 同上（`G-reg`…`G-review`，见 §3 表） |
| 去重卡 | 13,224 | 同上 |

账本里每组存的是 **20 个位点样本**（`source_ptrs`），不是全部实例；所以本文件能给的
逐实例结论只覆盖这 **340** 个位点。全量的「有多少记录/多少未记录」在
`coverage-attribution-v1.md`（按义务枚举源码位点），两者口径不同，不能相加。

> **未完成项（必须在总目标层面继续可见）**：总目标要求的 **2,647,430 个实例的逐实例
> 生命周期账本尚未建立**。本文件覆盖 340 个位点（占分母 0.013%），是抽样对账，不是
> 那份账本。谁把本文件当成「起始账本已完成」，就是把抽样当全量。

## 2. 逐实例对账结果（当前交付 `pool_delivery_full3`）

| 组 | 义务 | 起始位点（总账） | 账本位点 | 本组义务覆盖 | 由别的义务覆盖 | 无记录 |
| --- | --- | --- | --- | --- | --- | --- |
| G-action | O-ACTION | 10,394 | 20 | 3 | 17 | 0 |
| G-condition | O-CONDITION | 12,929 | 20 | 20 | 0 | 0 |
| G-cost | O-COST | 5,207 | 20 | 20 | 0 | 0 |
| G-decl | O-DECL-ATTR | 232,674 | 20 | 19 | 1 | 0 |
| G-duration | O-DURATION | 8,280 | 20 | 20 | 0 | 0 |
| G-limit | O-LIMIT | 11,727 | 20 | 20 | 0 | 0 |
| G-oper | O-OPERATION | 30,924 | 20 | 18 | 2 | 0 |
| G-target | O-TARGET | 19,660 | 20 | 20 | 0 | 0 |
| G-trigger | O-TRIGGER | 33,580 | 20 | 2 | 18 | 0 |
| G-dep | O-DEP | 563,622 | 20 | 12 | 8 | 0 |
| G-dynamic | O-DEP（表达式形态） | 268 | 20 | 20 | 0 | 0 |
| G-fidelity | O-FIDELITY | 13,224 | 20 | — | — | 20 |
| G-reg | O-REG | 77,270 | 20 | 20 | 0 | 0 |
| G-structure | O-REPR-STRUCT | 1,143,778 | 20 | 20 | 0 | 0 |
| G-helper | O-DEP | 13,112 | 20 | 4 | 16 | 0 |
| G-identity | O-IDENT | 470,709 | 20 | 15 | 5 | 0 |
| G-review | O-UNCLASSIFIED-GAP | 72 | 20 | 0 | 20 | 0 |
| **合计** | | **2,647,430** | **340** | **233** | **87** | **20** |

## 3. 「由别的义务覆盖」和「无记录」分别是什么

- **G-action 17**：`Duel.Release(g,REASON_SPSUMMON)` 这类动作**不在冻结合同的动作清单**里
  （合同只列 `SendtoGrave`、`PayLPCost` 等），交付只给结构原子 → 属 Q10/Q8 范围。
- **G-dep 8 / G-helper 16 / G-identity 5**：同因——`g:CheckWithSumGreater(...)`、
  `c:IsControler(tp)` 这类终点不在合同里，只有结构原子（Q10）。
- **G-trigger 18**：`SetCode` 语句上有 `O-DECL-ATTR`/`O-DEP`/`O-IDENT`，但没有 `O-TRIGGER`；
  原因是「效果类型 × 码」的组合不在冻结码册里（Q7，见 `setcode-coverage-v1.md`）。
- **G-decl 1 / G-oper 2**：该位点在生产里被归到兄弟义务（`SetValue` 字面量归 decl 槽、
  处理函数绑定的角色记录落在函数那一侧），不是缺口。
- **G-review 20**：`needs_review` 语句按设计只出结构原子——这 72 个位点本来就是这个用途。
- **G-fidelity 20**：`O-FIDELITY` 不产记录，它由冻结保真检查器判定（5,482 卡通过、
  4,504 卡只差数值写法、1 卡结构差异、其余为子集外语句），见
  `fullcorpus-execution-state-v1.md` §1.1。**这一格是本文件唯一没有逐实例记录证据的组**，
  不能算通过。

## 4. 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.gfamily_ledger \
    script_model/_out/pool_delivery_full3/records .git/pi-semantic-goal/runs/gfamily2
```

产出 `gfamily-ledger.json`：含每组 `baseline_open`（照抄账本）、`ledgered_ptrs`、
`covered`、`covered_via_instance_mapping`、`covered_by_other_obligation`、`no_record`、
以及未覆盖位点的样本与它们身上实际存在的义务。

`test_gfamily_ledger.py`（7 项）钉住：17 组一个不能少、合计 2,647,430 不能被改小、
账本 SHA 前缀、空交付不改变分母、单条记录只覆盖自己那一个位点、别族义务不算覆盖、
`G-dynamic` 由结构原子覆盖。

## 5. 覆盖不等于语义完成（反含糊）

「由别的义务覆盖」只说明**那个位点上有记录**，不说明效果语义被表达了。按记录内容分：

- **结构原子（`O-REPR-STRUCT`）只记语法结构**：哪条语句、调用什么字段、参数几个。
  它不表达「这个效果做什么」。所以 G-action 17、G-dep 8、G-helper 16、G-identity 5
  里那些「只有结构原子」的位点，语义仍是缺口（合同没收录该终点，属 Q10/Q8 待裁定）。
- **G-review 20（72 个位点）**：`needs_review` 语句按设计只出结构原子。这**不**等于
  缺口已被处理——它等的是 §Q6 的裁定（G 族与抽样定义），不能算通过。
- **G-fidelity 20**：`O-FIDELITY` 没有逐实例记录，本组在账本上仍是零证据。

也就是说：340 个位点里「有记录」的 320 个，不等于「语义已翻译」的 320 个。

## 6. 边界

- 本文件证明的是「340 个账本位点里，哪些已经有记录、哪些没有」，**不**证明全量
  2,647,430 个实例的状态；全量覆盖诊断见 `coverage-attribution-v1.md`。
- 「有记录」不等于「记录正确」；记录正确性由独立第二实现按受检字段判，见
  `second-impl-scoped-evidence-v1.md`。
- 账本是冻结基线：本文件只读它，不改它。发现账本缺项时按总目标要求「追加登记」，
  追加项单列，不并入起始分母。
