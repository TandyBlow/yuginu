# 待裁定：记录声称的「接收者种类」能否由 ABI 证明

## 1. 现象与数量

全池交付里有一类记录：`O-IDENT` 的 `recv_kind` 写 `Card` / `Effect`，而链的最后一环是
**函数参数**（例如 `function s.spcon(e,tp)` 里的 `e`，或过滤器 `function s.filter(c)` 里的 `c`）。

按当前判据，参数名只能证明「这个名字在源码里存在」，不能证明它是 Card 还是 Effect，
所以这类记录一律记「未判（只有绑定依据）」，不算一致：

| 范围 | 未判条数 |
| --- | --- |
| 校准集（319 脚本） | 3,025 |
| 全池（13,224 脚本） | 88,427 |

## 2. 为什么不能自己判

源码里没有写类型。能证明它的是**游戏引擎的回调约定**：`SetCondition/SetCost/SetTarget/
SetOperation` 的回调第一个参数是效果对象（`e`），`Card.IsXxx` 类过滤器/判定函数的第一个
参数是卡（`c`），选择函数返回的组是 Group……

冻结的 `primitive_contract.json` 里，这些回调只写了**参数名**：
`"callback": {"abi": "(e,tp,eg,ep,ev,re,r,rp)→bool"}`，**没有写类型**。合同是验收判据的
唯一来源；引擎语义不在合同里，我按「不臆造判据」的约束不能自己补。

## 3. 三个可选方案（请择一签署）

| 方案 | 具体动作 | 直接后果 | 代价 |
| --- | --- | --- | --- |
| **A. 合同补 ABI 类型** | 在 `primitive_contract.json` 的回调 ABI 里写明各参数类型（`e:Effect`、`c:Card`、`g:Group`、`tp:int`…），并给冻结源依据 | 88,427 条记录可按参数名 + 角色绑定自动判定，全部变成可判（一致或差异） | 需要你签署合同修订；改的是冻结合同，必须你批 |
| **B. 维持不写类型** | 不改合同 | 这 88,427 条永久停在「未判」；验收口径必须写成「接收者种类不由记录声称，或声称但不判」 | 全池验收时这批不能算「已证明」，只能算「按口径不要求」 |
| **C. 记录不再声称种类** | 生产侧把这类记录的 `recv_kind` 去掉（改为只记 `rule_id` 与链），或改记 `Param` 这类来源断言 | 记录不再包含无法证明的断言；88,427 条从「未判」变成「字段不存在」 | 生产产物变化（记录条数不变，字段变化），需要重跑交付与核验；语义信息量下降 |

## 4. 我已按 B 执行的部分

在方案未定期间，我没有把这类记录算成一致，也没有删除它们：它们在核验结果里如实标
`receiver_grounded_only`（未判），并在逐脚本查看件的第 8 节显示为「未判（只有绑定依据）」。

## 5. 另一个同类待裁定：`Clone` 的属性继承

24 个触发位点的效果由 `local e4=e3:Clone()` 得到，随后只写 `SetCode`，类型继承自 `e3`。
冻结合同里**没有** `Effect.Clone` 条目，所以「Clone 复制哪些属性」没有判据来源。
可选：①合同补一条 `Effect.Clone`（声明复制全部已设属性）；②维持现状，这 24 个位点
保持未认领。影响计数见 `setcode-coverage-v1.md` §4。

## 6. 第三个待裁定：提示调用算不算依赖

`Duel.Hint(HINT_SELECTMSG,tp,HINTMSG_TARGET)` 这类语句全池 13,463 条：不在交付里，也没有
依赖记录。合同 `PC-DUEL-HINT` 的 `rw` 写「提示流（不改变牌面状态）」，既在合同内（可以按
`O-DEP` 的「目标可解析」记），又不改变状态（生产只记结构）。合同没有一句判据说该不该记。

| 方案 | 动作 | 后果 |
| --- | --- | --- |
| A. 判为依赖 | `O-DEP` 记录提示调用 | 13,463 条从「未记录」变成记录，需重跑交付与核验 |
| B. 判为结构 | 明确写「提示调用只做结构表示」 | 13,463 条成为「按口径不需要」，覆盖率口径随之改为 0 缺口 |
| C. 维持未定 | 不改 | 这 13,463 条永久列为待裁定，不能计入任何一侧 |

## 7. 相关但已解决的部分

同一批记录里，`IR-ALIAS` 声称 `recv_kind: Param` 的 17,537 条**已经能判**：
「这个值来自函数参数」是来源断言，源码的参数表和局部绑定就能核，已按此判定
（参数直接使用 → 一致；`local p=tp` 再使用 → 一致，注 `local_alias_of_parameter`；
绑定到字面量却声称 Param → 不一致）。所以本裁定只影响 88,427 条**种类断言**。

## 7. 第四个待裁定：公共库返回的效果对象（`aux.AddXxx`）

### 7.1 现象

逐实例账本（`instance-ledger-v1.md` §5）里 `O-REG` 剩余 153 条，其中 **76 条**是这种写法：

```lua
local e0=aux.AddThisCardInGraveAlreadyCheck(c)   -- 卡脚本里的一行
```

`aux.AddThisCardInGraveAlreadyCheck` 在 `script/utility.lua` 里定义，它内部
`local e1=Effect.CreateEffect(c)`、配好属性、`c:RegisterEffect(e1)`，然后 `return e1`
（有些这种助手在某些分支 `return` 空值）。

冻结总账把这些卡的这个效果记成一条 `O-REG`，`source_candidates` 指向**卡脚本里那次调用**。
现行身份规则要求「创建点必须由源码绑定证明是效果对象」，跨函数返回值一律不认领，
所以这 76 条没有记录 —— 这是**规则边界**，不是漏项。

### 7.2 三个可选方案（请择一签署）

| 方案 | 具体动作 | 直接后果 | 代价 |
| --- | --- | --- | --- |
| **A. 认领库内创建点** | 证明「helper 的每个 `return` 都返回同一个局部，且该局部由 `Effect.CreateEffect` 绑定」后，记录写 `creation.call_ptr = 卡内调用点`，另加 `origin: library_return` 与 `lib_creation_ptr`（指向 `script/utility.lua` 内创建点） | 76 条 `O-REG` 有记录；记录显式表达「效果对象由公共库创建并返回」 | 需要新字段（`origin`/`lib_creation_ptr`），属合同字段扩展 → 要你批；证明器要能分辨 `return false` 分支 |
| **B. 维持不认领** | 不改 | 这 76 条永久记缺口；验收口径写「公共库返回效果不在认领范围」 | 全池完成率里这 76 条不能算通过 |
| **C. 只记依赖** | 记录一条 `O-DEP`（卡 → `Auxiliary.AddXxx`），`O-REG` 仍算缺口 | 依赖关系被表达，注册语义仍缺 | 需要裁定「`O-REG` 缺口与 `O-DEP` 记录并存」是否可接受 |

### 7.3 我按 B 执行的部分

未改冻结总账、未改合同；这 76 条在逐实例账本里如实记 `no_record`
（`reason=effect_key_without_records`，归因表见 `instance-ledger-v1.md` §5）。

## 8. 第五个待裁定：`O-FIDELITY` 的逐实例记录形态

逐实例账本里有 **13,224 条** `O-FIDELITY` 实例（每个脚本一条，`ptr=/source`）**没有任何
记录**：保真检查现在是脚本级判定（`closure_fidelity` 报告），冻结总账却按脚本发实例。

三个方案：

| 方案 | 具体动作 | 直接后果 |
| --- | --- | --- |
| **A. 发脚本级记录** | 每个脚本发一条 `O-FIDELITY` 记录，`payload` 放保真报告摘要（语句数、差异类别、子集外语句数） | 13,224 条实例有记录；账本 `no_record` 归零 |
| **B. 认账本口径** | 认定「`O-FIDELITY` 是脚本级义务，不要求逐实例记录」，在验收口径里把它单列，不参与实例完成率 | 实例账本保留 13,224 条 `no_record`，但明确不计入缺失 |
| **C. 改账本** | 把 `/source` 实例改成脚本级条目 | **不可行**：账本冻结，不许改 |

我按「不擅自决定」处理：现在如实记为 `no_record` + `reason=script_level_no_instance_record`。

## 9. 第六个待裁定：合同外的引擎/卡方法没有可表示的载荷类型

### 9.1 实测（交付 `pool_delivery_full9` × 冻结账本 2,647,430 个实例）

| 事实 | 数字 |
| --- | --- |
| 只有结构原子覆盖的实例 | **275,190**（占 10.4%），涉及 **12,905** 张卡 |
| 其中调用终点**不在冻结合同** | **275,159**，共 **1,027** 个不同方法 |
| 其中终点**在合同**里（却仍只有结构原子） | 31（29 条 `engine_factory`、2 条 `engine_register`，即 §5/§7 那批证不出身份的效果） |

最常见的 6 个方法（实例数）：`IsRelateToEffect` 17,958、`IsFaceup` 14,172、
`IsSetCard` 12,120、`IsType` 11,492、`GetLocationCount` 8,543、`IsCanBeSpecialSummoned` 7,254。

### 9.2 为什么现在表达不了

冻结合同把两类载荷锁死了：

- `struct_slot` 的字段是 `{node_kind, child_keys, op, literal, const_ref, name}` —— 一条
  `c:IsFaceup()` 的原子只留下「node_kind=Call，子键是 callee/args」，**没有终点名、没有实参、
  没有接收者**；
- `dep_record` 的 `target` 必须是 `{ref_kind: primitive|function_domain, primitive_id|domain_id}`，
  而 `domain_id` 只能取码册里的项；码册里 `lib_domain_functions` 只有 4 个
  （`Auxiliary.AddCodeList`、`Auxiliary.EnableChangeCode`、`Auxiliary.TRUE`、`bit.band`）。

所以这 1,027 个方法既进不了 `struct_slot`（字段不够），也进不了 `dep_record`（码册没有）。
这不是实现偷懒，是**合同没有这个词汇**；而合同是冻结的，我不能自己加。

### 9.3 三个方案

| 方案 | 具体动作 | 直接后果 | 代价 |
| --- | --- | --- | --- |
| **A. 扩展合同词汇** | 新增载荷类型 `domain_call_slot`：`{endpoint, call_ptr, receiver{kind,ptr}, args[{slot,value_kind,literal,ptr}], order}`；并为引擎/卡方法建立码册条目（可先按「引擎方法」一类登记，`kind` 标 `engine_read`/`engine_action`） | 275,159 个实例有可核验的原子表示；独立实现可逐条比对终点名与实参 | 需要你签署合同修订；验收口径、独立核验器、逐脚本查看件都要相应更新 |
| **B. `dep_record` 放宽 `domain_id`** | 允许 `ref_kind: function_domain` 且 `domain_id` = 方法名（不必在码册） | 不加新载荷类型，但破了合同现有拒收规则「deps 目标不在 roster/合同却记 closed」 | 需要修订冻结的拒收规则，等于改合同；且 `domain_id` 与码册混用，后续难分辨 |
| **C. 认「不可表示」** | 不改合同；验收口径写明「合同外方法的调用语义不要求逐实例原子表示，只保留结构原子」 | 完成条件变成「不存在**可表示**的未完成语义」 | 与总目标「完整」的字面要求冲突：这些调用是效果语义的主要部分（条件、选卡、查询都在这里） |

我的判断：只有 A 与总目标「完整、忠实」相容；B 是 A 的弱化版但会破坏码册的可追溯性；
C 会把这 10.4% 的语义永久排除在验收之外。等你签署。

### 9.4 我按 C 的现状执行的部分

未改合同、未发明字段；这 275,190 个实例在逐实例账本里记 `record_same_ptr`（
`other_obligations=['O-REPR-STRUCT']`），在逐脚本验收判定里作为**待裁定项**列出
（`Q-CONTRACT-DOMAIN`），既不算缺陷也不算通过。

