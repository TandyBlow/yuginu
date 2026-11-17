# 2,647,430 个开放实例的逐实例对账（v1）

总目标要求「以现有 2,647,430 个开放实例、17 组缺口建立起始账本，逐项保留完成记录」。
`gfamily-ledger-v1.md` 只能覆盖冻结账本里每组 20 个样本位点（340 个，占 0.013%）。本文件
补的是**全量逐实例**那一份：直接读冻结账本自己列出的实例，不重算分母。

## 1. 分母与来源

| 项 | 值 | 来源 |
| --- | --- | --- |
| 冻结账本 | `_out/completeness_final/node_ledger.jsonl`（1.5 GB，1,212,575 行） | 由 `artifact_manifest.json` 的 SHA `83c250…` 认定 |
| 开放实例 | **2,647,430** | 每行 `translation` 里 `status ∈ {gap, unproven}` 的条目，逐条计数 |
| 缺口组 | 17 | 每条的 `gap_id`（`G-reg`…`G-review`） |
| 去重卡 | 13,224 | 账本 `path` 去重 |

分母不是本文件算出来的：它就是账本里的实例条数。删脚本、删义务、改口径都会让这个数变小，
所以它同时是**分母不可动**的机器检查。

## 2. 判定口径（四类，互斥且穷举）

| 判定 | 含义 |
| --- | --- |
| `record_exact` | 交付里有**同一 id** 的记录（指针与义务都对得上） |
| `record_same_ptr` | 同一指针上只有**别的义务**的记录（兄弟义务覆盖） |
| `record_effect_prefix` | 实例指针在 `/effects/N/...` 下，交付有 `/effects/N` 的效果级记录 |
| `no_record` | 没有对应记录，`reason` 指明是哪一类 |

`no_record` 的 `reason` 现场取证，不靠猜：`/functions/...` 语句指针去 V2 文档解析该节点，
看它是不是调用、调用的终点在不在冻结合同里；`/effects/N` 指针看该效果键上有没有记录。

## 3. 全量结果（交付 `pool_delivery_full9`）

| 判定 | 实例数 |
| --- | --- |
| `record_exact` | **2,237,095** |
| `record_same_ptr` | **396,958** |
| `no_record` | **13,377** |
| 合计 | **2,647,430** |

`no_record` 的 13,377 条只有两类：

| 原因 | 实例数 | 说明 |
| --- | --- | --- |
| `script_level_no_instance_record` | 13,224 | `O-FIDELITY`（G-fidelity）：保真检查是**脚本级**判定，不产逐实例记录。这是设计缺口，要补齐需裁定记录形态（Q6） |
| `effect_key_without_records` | 153 | `O-REG`（G-reg）：效果键上有创建点，但交付没产出注册记录。见 §5 归因 |

## 4. 按义务拆开

| 义务（组） | 总实例 | `record_exact` | `record_same_ptr` | `no_record` |
| --- | --- | --- | --- | --- |
| `O-ACTION`（G-action） | 10,394 | 418 | 9,976 | 0 |
| `O-CONDITION`（G-condition） | 12,929 | 12,871 | 58 | 0 |
| `O-COST`（G-cost） | 5,207 | 5,204 | 3 | 0 |
| `O-DECL-ATTR`（G-decl） | 232,674 | 226,643 | 6,031 | 0 |
| `O-DEP`（G-dep + G-helper + G-dynamic） | 577,002 | 342,338 | 234,664 | 0 |
| `O-DURATION`（G-duration） | 8,280 | 8,125 | 155 | 0 |
| `O-FIDELITY`（G-fidelity） | 13,224 | 0 | 0 | 13,224 |
| `O-IDENT`（G-identity） | 470,709 | 361,517 | 109,192 | 0 |
| `O-LIMIT`（G-limit） | 11,727 | 11,726 | 1 | 0 |
| `O-OPERATION`（G-oper） | 30,924 | 27,931 | 2,993 | 0 |
| `O-REG`（G-reg） | 77,270 | 76,652 | 465 | 153 |
| `O-REPR-STRUCT`（G-structure） | 1,143,778 | 1,143,778 | 0 | 0 |
| `O-TARGET`（G-target） | 19,660 | 19,193 | 467 | 0 |
| `O-TRIGGER`（G-trigger） | 33,580 | 699 | 32,881 | 0 |
| `O-UNCLASSIFIED-GAP`（G-review） | 72 | 0 | 72 | 0 |

## 5. `O-REG` 剩余 153 条：逐条归因（不是口径问题）

| 归因 | 条数 | 证据 |
| --- | --- | --- |
| 创建点证不出是效果对象 | **78** | 76 条是 `local e0=aux.AddThisCardInGraveAlreadyCheck(c)` 这类**公共库返回效果**（`utility.lua` 的函数体内 `Effect.CreateEffect` 再 `return`）；2 条是同名变量在条件块里可能被改值。跨函数返回值按现行身份规则**不认领**（`clone-creation-identity-v1.md`） |
| 源码里根本没注册 | **75** | 创建 + `SetType`/`SetProperty`/`SetReset` 齐全，但该分支内没有 `RegisterEffect`（`c12381100` 的第 2、3 分支就是漏注册的死配置），或唯一注册语句属于另一个分支的绑定。这是源码事实，不是交付漏项 |

## 6. 这 2,647,430 条**不**说明什么

- `record_exact` 只说明「有这个 id 的记录」，**不**说明记录内容正确。内容正确性由独立第二
  实现按受检字段判：校准集 74,837 / 78,041 一致、0 矛盾、3,204 如实未判；全池
  2,142,403 / 2,237,095、0 矛盾（`second-impl-scoped-evidence-v1.md`）。
- `record_same_ptr`（396,958）不是「已覆盖」。按「同一指针上到底有哪些义务的记录」拆开：

| 同指针上的义务 | 实例数 | 含义 |
| --- | --- | --- |
| 只有 `O-REPR-STRUCT` | **275,190** | 只有结构原子：`struct_slot` 的字段是 `{node_kind, child_keys, op, literal, const_ref, name}`，**没有终点名与实参**，所以这些实例的调用语义并没有被表达。其中 275,159 条的终点不在冻结合同里（1,027 个方法），见 `ruling-abi-typing-v1.md` §9（Q-CONTRACT-DOMAIN） |
| `O-IDENT` + 结构原子 | 71,633 | 有身份记录（接收者是什么），没有依赖/装配语义 |
| `O-DECL-ATTR`+`O-DEP`+`O-IDENT`+结构原子 | 36,544 | 装配与依赖都有，缺的是触发码语义（`O-TRIGGER` 32,869，Q7 码册范围） |
| `O-DEP` + 结构原子 | 11,346 | 有依赖记录，缺身份记录 |
| 其它组合 | 2,245 | 见 `instance-ledger.json` |

  也就是说：396,958 条里，**275,190 条连终点名都没有留下来**，这是当前最大的语义缺口，
  且卡在合同词汇上（不是实现偷懒）。
- `no_record` 的 13,377 条没有一条被计成通过。

## 7. 复现

```
PYTHONPATH=script_model/docs/wire:. python -m slice_stage.instance_ledger \
    script_model/_out/completeness_final/node_ledger.jsonl \
    script_model/_out/pool_delivery_full9 \
    .git/pi-semantic-goal/runs/instance_ledger_full2
```

产出 `instances.jsonl`（2,647,430 行，逐实例：path / ptr / 义务 / 账本状态 / 判定 / 原因）
与 `instance-ledger.json`（本文件 §2–§4 的汇总）。全池一次约 180 秒。

双跑一致：同一输入跑两次，`instances.jsonl` 与 `instance-ledger.json` 逐字节相同
（`0a823d5f…` / `d936e5d0…`），比较器是 `slice_stage/verify_determinism.py`。

`test_instance_ledger.py` 钉住：分母必须等于账本实例条数、四类互斥穷举、
`/effects/N` 与 `/functions/...` 两类 `no_record` 的归因分支、脚本级义务单列。
