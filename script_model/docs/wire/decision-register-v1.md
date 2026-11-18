# 待裁定事项登记（v1，2026-11-18）

> **2026-11-18 更新**：用户原话“你代我裁定和授权吧，我也看不懂”，将本表条目的决定权
> 委托给 agent。逐项选择、理由与可逆性见 `delegated-rulings-v1.md`；本表保留为问题
> 来源与范围证据，不再是“等待签署”的状态。人工抽审 ≥26,475 条仍不可代行。

本文件把当前**需要用户签署或人类执行**的事项集中成一张可签字清单：问题、实测范围、
已有选项材料、被阻塞的工作。**只登记，不代选、不改冻结区、不把未决项算成通过。**
选项细节以所引文件为准；本文件不复述全文。

数字来源：`[实测]`＝本工作树已提交证据重跑/重算；`[沿用]`＝既有材料，本轮未重测。

## 1 语义与合同裁定

| ID | 问题（一句话） | 当前范围 | 已有选项材料 | 被阻塞的工作 |
| --- | --- | --- | --- | --- |
| **A-1** | `R3_bind`／`R3_body`／`R4` 分支 B／`R5` 的 L3 绑定判据 | `C10_binding_mismatch` **228** 条、身份链冲突 **239** 条（均 60 脚本）`[实测]`；绑定歧义 422 + 574 + 81 条`[沿用]`；`binding_null` 31,555 条`[实测]` | `ruling-binding-scope-defect-v1.md`（A 修生产／B 后处理／C 保留）；`a2-omega-instance-key-method-draft-v1.md`（未通过设计核对）；`impl008-instance-qualification-crosswalk-draft-v1.md` | 绑定类 proven 判定、逐脚本验收的绑定面 |
| **A-3** | must-alias 定义与参数/返回值 ABI 种类 | `O-IDENT` `recv_kind` 未判 **112,241** 条`[沿用]`；ABI 种类断言面 **88,427** 条`[沿用]`，两者口径不同 | `ruling-abi-typing-v1.md` §1–§4（A 合同补 ABI／B 维持不判／C 记录不声称） | 接收者运行时种类、参数型 handler 2 条、`IsAbleToGrave` 冒号/点号等价判断 |
| **A-4a** | 核验器选择与版本身份（以哪套核验器、哪个版本为准） | 全部核验套件；逐脚本验收的版本 pin | `second-impl-design-draft-v1.md` v148；`dep009-u1-verifier-read-record-draft-v1.md`（独立范围讨论） | 验收口径锁定、复核可复现性 |
| **Q-CONTRACT-DOMAIN** | 合同外引擎/卡方法没有可表示的载荷类型（是否扩词汇） | 结构单覆盖 **275,159** 实例（**1,027** 条目＝1,026 具名＋`None` 伪条目）、**12,905** 卡`[实测]`；其中库表接收者 **167** 方法／**4,981** 卡`[实测]`；交集 160，7 个 `bit.*` 有身份记录，866 个引擎/卡方法`[实测]` | `ruling-abi-typing-v1.md` §9（A 新增 `domain_call_slot`＋码册／B 放宽 `dep_record.domain_id`／C 认不可表示）；`contract-domain-reconciliation-v1.md`（口径对账） | 275,159 实例的可表示性；Q10 的一部分 |
| **Q-§7** | 公共库返回的效果对象（`aux.AddXxx` 创建后 `return`）算不算效果对象 | `O-REG` 缺口 **76** 条`[沿用]`；`/effects/N` 未判 **78** 条`[沿用]`；`decl_slot.binding_null` 的库返回类 **152** 条`[实测]`；参数型 handler **2** 条`[实测]`；生命周期创建来源不支持 **6** 条、身份 rhs 不支持 **17** 条`[沿用]`；acceptance 的 blocked 面 **136 卡全部**由此口径造成（按待裁定处理则 0 blocked）`[沿用]` | `ruling-abi-typing-v1.md` §7（A 认领库内创建点＋`origin/library_return`／B 维持不认领／C 只记依赖）；`acceptance-q7-impact-v1.md`（验收口径影响） | 上述记录；`O-REG` 缺口闭合；blocked 判定口径 |
| **O-FIDELITY** | 逐实例记录形态：脚本级保真判定 vs 逐实例账本 | **13,224** 条 `/source` 实例无记录`[沿用]`；76 个 partial 脚本`[实测]` | `ruling-abi-typing-v1.md` §8（A 发脚本级记录／B 认脚本级口径／C 改账本不可行） | `no_record` 13,224 条；`accepted_clean` |
| **Q7** | 触发码册扩到什么范围 | `O-TRIGGER` 未认领 **32,885** 位点`[沿用]`；全池不同 `(类型,码)` 对 **983**，落在冻结 7 对上的位点 **699**`[沿用]`；组合在册却没记录 **0**`[沿用]` | `fullcorpus-execution-state-v1.md` §五 Q7（A 全池码册／B 维持 7 条／C 按族分批）；`setcode-coverage-v1.md` | `O-TRIGGER` 32,881 条 `same_ptr` |
| **Q8** | 动作原子表是否扩到合同外动作 | `O-ACTION` 未认领 **9,976** 位点`[沿用]`；wired 原子 **12** 类 | `fullcorpus-execution-state-v1.md` §五 Q8（A 扩原子/允许 `action_ref` 承载／B 维持）；`ruling-candidates-v1.json`（动作枚举） | `O-ACTION` 9,976 条 `same_ptr` |
| **Q6 / G 族** | G-dynamic 268、G-review 72 的闭合判据（高阶调用、下标被调、两个引擎终点） | 340 位点／319 卡`[沿用]`；对应关系已 proven，闭合判据未定 | `fullcorpus-execution-state-v1.md` §五 Q6（A 扩库域+高阶调用+两终点／B 维持／C 拆开分别裁）；`gfamily-calibration-v1.md` | G 族闭合；Q-G1…Q-G3 |
| **Q10** | 合同外终点（依赖面）是否扩表 | `O-DEP` 未认领 **234,664** 位点`[沿用]`；池内合同外方法 167／4,981 卡`[实测]`；全池调用点合同外终点 4,862 名字／388,070 点`[沿用]` | `fullcorpus-execution-state-v1.md` §五 Q10（A 扩终点表／B 维持） | O-DEP 未认领面；`IsAbleToGrave` 类 |
| **新-1** | `c:IsAbleToGrave()` 冒号调用是否等价于点号合同条目 `Card.IsAbleToGrave(c)` | **604** 条 `O-DEP` 记录`[实测]`（表外） | 本登记：A 按方法名映射冒号→点号（接收者类型未证）／B 维持未判／C 扩合同加冒号形式 | 604 条记录 |
| **新-2** | `Auxiliary.Stringid` 等 `lib_refs_non_domain` 是否算 `O-DEP` 终点 | **2** 条记录`[实测]` | 本登记：A 入终点表／B 维持 text-only 豁免 | 2 条记录 |
| **新-3** | `target_refs.key` 的键空间：Ω 实例键 vs 表示层函数根键 | **64,181** 引用（59,514 去重键）全部为函数根键，0 命中账本实例键；目标函数 59,514 全存在、SHA 一致`[实测]` | `target-refs-key-space-v1.md`（A 认函数根入 Ω／B 改记录／C 改合同文字／D 维持不判） | 键空间选择；traceability 口径 |
| **新-4** | `summary.manifest_sha256` 的哈希约定：无换行逐行拼接 vs 文件字节 | 字段匹配无换行拼接（`6bf94fa8…`），文件 SHA 为 `3719846a…`；算术自洽`[实测]` | `summary-manifest-hash-v1.md`（A 认字段约定／B 改生成器／C 双字段） | 独立核验该字段的口径 |
| **新-5** | 账本欠但交付无记录：`SetReset` 减法/嵌套、动态次数、未解析 handler、2 条注册 | **131 调用**（O-DURATION 127、O-LIMIT 1、O-OPERATION 1、O-REG 2）`[实测]` | `unrecorded-positions-full9-v1.md` §4（A 改生产／B 改合同／C 保留） | 131 调用的记录 |
| **新-6** | 源码语义不在账本：未使用效果身份、公共库返回注册 | **131 调用**（O-IDENT 81、O-REG 50）`[实测]` | `unrecorded-positions-full9-v1.md` §4（身份：A 扩账/新账／B 认口径／C 保留；注册：并入 Q-§7） | 131 调用的登记口径 |
| **新-7** | `struct_slot.child_keys` 缺 schema required 字段 | **963** 行（ForIn 418／ForNum 264／FuncLit 141／Goto 82／Label 58）`[实测]` | `second-impl-struct-child-keys-v1.md` §4（A 修生产／B 收窄合同／C 保留） | 963 行的结构完整性 |
| **wire 冻结** | `script_model/wire/` 生产代码是否允许修改（既有 10+ 文件改动追认或回退） | 前一个 agent 已改 10+ 文件（未追认）；影响交付重生成与全部 SHA | `handover-state-v1.md` §二；当前无签字选项表 | 修绑定规则、扩码册/动作/终点、重生成交付 |

## 2 合同修订总开关（Q1–Q5，`[沿用]`）

这些修改都动 `closure_contract/`，需要 Q5 总授权；不计入上面的语义裁定表，避免重复。

| ID | 事项 | 影响 |
| --- | --- | --- |
| Q1 | 数值字面量按值相等（十六进制拼写丢失） | 4,504 卡 |
| Q2 | 保真子集外语句（While/ForNum/FuncLit/Label/Repeat/LocalFuncDef/Break） | 796 卡 |
| Q3 | 顶层非 `function` 语句纳入保真 | 1,965 + 473 = 2,438 卡 |
| Q4 | 冗余括号保留/消除 | 1 卡（`c15033525.lua`） |
| Q5 | 合同修订授权边界（谁能签、旧产物是否作废） | Q1–Q4 的 A 方案与 `Q-CONTRACT-DOMAIN` 等的前置 |

## 3 需要人类执行、不是 agent 能代做的

| 项 | 现状 | 说明 |
| --- | --- | --- |
| 分层人工抽审 ≥1% | **未开始** | 目标分母 26,475 条；机制已实现（`d5b6118`）；agent 自动复核不得冒充人工签字 |
| 全池查看件批量生成 | 暂停（用户纠偏） | `wire-card-view` 已实现；批量展示待用户恢复指令 |

## 4 本文件不表示什么

- **不表示已选任何方案**：A/B/C 只是既有材料或本登记的选项名，签署权在用户。
- **不表示范围数字以外的实例也已归因**：未列入的族仍以各自报告为准。
- **不表示 `[沿用]` 数字已在本轮重测**。
- **不表示合同/账本/交付/生产代码有任何改动**：本文件纯登记。
- **不表示全池验收**。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
