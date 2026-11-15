# 固定全集语义翻译——执行状态表 v1（首轮执行交付）

- 编制：2026-11-16（后台 goal 首轮）
- 上位目标：`project-goal-pi-v1.md`（锁定总目标，本文件不改变其任何条件）
- 本文件回答四件事：**每条验收要求对应仓库哪个入口、现状如何、依赖顺序、哪些决定必须用户裁定**。
- 本文件的数字分两类：`[本轮实测]`＝本轮在本工作树重跑得到；`[沿用]`＝沿用既有材料、本轮未重测，不计作已核验事实。

## 一、锁定输入与实测基线

| 事实 | 值 | 证据 |
|---|---|---|
| 冻结语料 | `D:/software/MDPro3/Data/script.zip`，SHA-256 `daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef` | `[本轮实测]` 全文件 SHA 重算 |
| 语料条目 | 13,225 项 = 13,224 个 `.lua` + 1 个 LICENSE；`.lua` 中 13,221 张卡（`script/c*.lua`）+ 3 个公共库（`constant.lua`/`procedure.lua`/`utility.lua`） | `[本轮实测]` zip 名单分类 |
| V2 表示库 | `script_model/_out/v2.sqlite3`，`v2_script` 13,224 行，`meta.build_zip_hash` 与上方 SHA 相同 | `[本轮实测]` SQL 只读 |
| 冻结总账 | `node_ledger.jsonl`，1,212,575 行、13,224 路径；实例状态：`gap` 2,647,358 / `unproven` 72 / `translated` 20,161 / `not_applicable` 27,016 | `[本轮实测]` 流式统计 |
| 开放实例总量 | **2,647,430** = gap 2,647,358 + unproven 72 | `[本轮实测]` 与 backlog 合计逐项相等 |
| 17 组缺口 | `backlog.json`：17 项、合计 2,647,430 位点、13,224 去重卡 | `[本轮实测]` 见下表 |
| 合同外方法面 | 167 个方法 / 4,981 张卡（13,221 卡口径，不含 3 库）；逐方法卡数与前 10 名已冻结 | `[本轮实测]` `contract-gap-v1.json` + `verify_contract_gap.py` |
| 总账路径可解析 | 声明目录 `_out/completeness_fix_f40264b/node_ledger.jsonl` 已不在工作树；按该目录 `artifact_manifest.json` 的 SHA `83c250…` 在 `_out/completeness_final/` 找到逐字节相同副本 | `[本轮实测]` 本轮修复见 §五 |

17 组缺口位点（`[本轮实测]`，与上表 open 合计一致）：

| 族 | 位点 | 族 | 位点 | 族 | 位点 |
|---|---|---|---|---|---|
| G-structure | 1,143,778 | G-trigger | 33,580 | G-condition | 12,929 |
| G-dep | 563,622 | G-oper | 30,924 | G-limit | 11,727 |
| G-identity | 470,709 | G-target | 19,660 | G-action | 10,394 |
| G-decl | 232,674 | G-helper | 13,112 | G-duration | 8,280 |
| G-reg | 77,270 | G-fidelity | 13,224 | G-cost | 5,207 |
| G-dynamic | 268（250 卡） | G-review | 72（70 卡） | | |

口径关系（本轮实测）：总账 15 个义务码中，`O-DEP` 577,002 在 backlog 里拆成 G-dep 563,622 + G-helper 13,112 + G-dynamic 268；`O-UNCLASSIFIED-GAP` 72 即 G-review。

### 1.1 保真（O-FIDELITY）全池现状——本轮新测，替换旧口径

冻结保真检查器对全池逐脚本判定（`[本轮实测]`，证据=`fidelity-surface-v1.json` + `verify_fidelity_surface.py`）：

| 结果 | 卡数 | 说明 |
|---|---|---|
| 通过 | **5,482** | 冻结口径下可闭合 O-FIDELITY（另有公共库 `constant.lua` 通过） |
| 仅数值字面量写法不同 | **4,504** | 源写 `0xff0000`、V2 记 `16711680`；两侧按数值相等后即通过 |
| 真实结构差异 | **1** | `script/c15033525.lua`：源 `(TYPE_MONSTER)` 的括号在 V2 丢失 |
| 顶层 `local` 语句 | **1,965** | 冻结扫描器 strict 模式只接受顶层 `function` 定义；V2 侧 `top_body` 已建模 |
| 顶层其它语句 | **473** | 同上（顶层赋值等） |
| 子集外语句/表达式 | **796** | WhileStep 600、ForNumStep 143、FuncLit 22、LabelStep 20、RepeatStep 7、LocalFuncDef 2、BreakStep 2 |
| 合计 | 13,221 | 即冻结口径下 **7,739 卡**当前不可闭合 O-FIDELITY |

公共库同口径：`constant.lua` 通过；`procedure.lua` 因 ForNumStep 拒收；`utility.lua` 因表达式层 FuncLit 拒收（2 库计入 7,741 个脚本级拒收）。

对既有「780 卡」说法的核对（`[本轮实测]`）：按探测报告自己的口径（V2 含 WhileStep/RepeatStep/GotoStep/BreakStep 节点 与 Lua 词法含 while/repeat/goto/break），复现为 **780 卡**，两种口径逐卡相同；另有 2 个公共库命中。**该 780 只是「含循环/跳转构造」的一个面，不等于保真拒收全貌**（上表 7,739 卡才是当前冻结检查器的卡级拒收集合，其中 796 卡的首个拒因是这些构造）。

### 1.2 全池认领面（按现行判据，本轮实测）

用与试点完全相同的构造器，对 13,224 个脚本逐实例分派总账里的 2,647,430 个开放实例（证据：`pool-coverage-v1.json`，逐卡明细经 `verify_pool_preview.py` 对总账校验）：

| 义务 | 位点 | 已认领 | 未认领 |
|---|---|---|---|
| O-REPR-STRUCT | 1,143,778 | 1,143,778 | 0 |
| O-DEP | 577,002 | 342,338 | 234,664 |
| O-IDENT | 470,709 | 315,551 | 155,158 |
| O-DECL-ATTR | 232,674 | 226,643 | 6,031 |
| O-REG | 77,270 | 57,953 | 19,317 |
| O-TRIGGER | 33,580 | 695 | 32,885 |
| O-OPERATION | 30,924 | 27,858 | 3,066 |
| O-TARGET | 19,660 | 19,158 | 502 |
| O-FIDELITY | 13,224 | 0（另走保真扫描） | 13,224 |
| O-CONDITION | 12,929 | 12,296 | 633 |
| O-LIMIT | 11,727 | 11,726 | 1 |
| O-ACTION | 10,394 | 418 | 9,976 |
| O-DURATION | 8,280 | 8,125 | 155 |
| O-COST | 5,207 | 4,491 | 716 |
| O-UNCLASSIFIED-GAP | 72 | 0 | 72 |
| **合计** | **2,647,430** | **2,171,030（82.0%）** | **476,400（18.0%）** |

由此得到的关键结论（`[本轮实测]`）：

- 结构层几乎全认领（结构 100%、次数限制 11,726/11,727），说明**瓶颈不在结构抽取**；
- 未认领集中在依赖（234,664）、身份（155,158）、触发码（32,885）、生命周期（19,317）、动作（9,976）五族；
- 把「除保真外全部认领」与「保真通过」相交，现行判据下**至多 29 张卡**可能闭合（13,221 卡的 0.22%），其中 8 张是试点卡。
- 所以「全池零缺口」在**不改冻结合同范围**的前提下不可达；这不是构造器缺陷的推断，而是逐实例实测的边界。

## 二、验收要求 → 仓库入口 → 现状 → 证据

| # | 目标要求 | 仓库入口 | 现状 | 证据 |
|---|---|---|---|---|
| R1 | 全集固定、缺口不能消失 | `wire/closure_inputs.py`（`LEDGER`/`resolve_ledger`）、`wire/closure_runmeta.py`（`BUILD_ZIP_HASH`）、`_out/completeness_final/node_ledger.jsonl`、`backlog.json` | 输入身份可解析、总账可读、分母不删 | `[本轮实测]` §一；`8d35e54`；合同外方法面另有 `verify_contract_gap.py` |
| R2 | 17 组缺口逐项留账 | `backlog.json`、`closure_contract/field_contract.json`（enum15）、`docs/wire/verify_closure_rows.py` | 账在；**全池逐实例闭合器只覆盖试点 12 个脚本（342/2,647,430）** | `[本轮实测]` backlog 合计；试点产物 SHA |
| R3 | 动态内容保留完整表达式 | `convert/`（V2 构造）、`v2.sqlite3`、`wire/closure_fidelity_v2.py`（V2→规范形）、`wire/closure_fidelity_parse.py`（Lua→规范形） | 表达式层可达；**数值字面量原拼写丢失、子集外语句无规范化映射** | `[本轮实测]` §1.1 + `verify_fidelity_surface.py` |
| R4 | 裁定先于批量实施 | 本文件 §五；`second-impl-design-draft-v1.md` v148、`numeric-canonical-spec-draft-v1.md` v1、`expr-contract-expansion-draft-v1.md` | 未决裁定见 §五；既有已通过范围按 §三继承 | 本文件 |
| R5a | 机器侧证据（形状/键集/双向覆盖/双跑/负控制） | `docs/wire/verify_closure_{contract,rows,replay,independent,fidelity,determinism,source_review}.py` | 试点范围内全绿且本轮复跑一致；**全池未跑** | `[本轮实测]` 五件核验器 exit 0 |
| R5b | 内容侧独立重算 | `docs/wire/verify_closure_independent.py`（试点 12 脚本）、`second-impl-design-draft-v1.md` | 试点有独立重算；**全池第二实现未实现、设计未验收** | `[沿用]` 设计状态表「实施未执行/无授权」 |
| R5c | 分层人工抽审 ≥1%（26,475 条） | `docs/wire/closure-pilot-source-review30.json`（30 键） | 试点 30 键；**全池抽样未开始** | `[本轮实测]` 文件存在与核验器 |
| R6 | 逐脚本可查看（原文/翻译/位置/依赖/核验/缺口） | `wire/card_view.py` + `wire/card_render.py`（本轮新增）；原料 `v2.sqlite3`、总账、`_out/closure_pilot_p1/` | **查看件已实现**（单脚本一件 Markdown：原文/翻译/效果属性/义务账/依赖/保真/剩余缺口）；**全池 13,224 件尚未成批生成** | `[本轮实测]` 测试 10 passed；样例 `script/c11125718.lua` |

## 三、批准范围对照（历史约束 vs 本次授权）

| 历史表述 | 出处 | 本次是否被 `project-goal-pi-v1.md` 授权 | 处理 |
|---|---|---|---|
| 「全池扩产不获放行」 | `closure-pilot-plan.md` v2.5 §二 | 是（目标即全池逐脚本） | 可做，但不得改冻结合同、不得改冻结基线 |
| 「本批=只读探测、生产代码零改动、冻结合同零触碰」 | `closure-expansion-probe-plan.md` 卷首 | 仅限该批 | 本 goal 可改生产代码；冻结合同修改仍须裁定 |
| 「扩产计划另行编制送审；关闭记录不构成开工授权」 | `closure-expansion-probe-closeout.md` §七，`closure-pilot-closeout.md` §五 | 是 | 本文件即扩产执行状态；计划性内容按 §四推进 |
| 「判据不满足宁可 gap_listed」 | `closure-pilot-plan.md` §二 | 继续有效 | 不得把不可闭合实例记成 closed |
| 试点已通过范围（criteria-v4 / primitives-v2 / fields-v3 / roster、DEP-002…008 方法、DEP-001 K′、D-1a/D-1b/D-1c-1/D-1c-2 限定设计） | 各 closeout | **继承，不重开** | 后续只在未决边界上追加 |

## 四、依赖顺序（按可验证性排，不按工作量排）

1. **D0 核验基础（本轮已完成）**：总账可解析、流程可跑、试点产物可逐字节复现、冻结分母双 pin 可核。
2. **D1 合同范围裁定（阻塞面最大）**：§五 Q1–Q11。实测边界是「不改合同至多 29 卡可闭合」，所以这一层决定「未完成缺口为零」是否可达。
3. **D2 全池闭合驱动器**：现有 `closure_run` 只认 8 卡 + 4 域（`closure_inputs.REQUEST`/`DOMAIN_FNS`、`closure_fold`、`closure_runmeta.request` 钉点）。需新增按总账逐脚本计算 Ω、逐实例分派、逐卡折叠的全池编排；不依赖 D1 的全量结论即可先覆盖当前可闭合的 5,483 卡。
4. **D3 第二实现**：独立从源码重算内容与关系，依赖 Q12（核验器选择与版本身份 A-4a）与 A-1/A-2/A-3。
5. **D4 G 族判据**：G-dynamic 268、G-review 72 的闭合判据尚未定义（清单已冻结，见 `gfamily-calibration-v1.md`）。
6. **D5 逐脚本查看交付**：查看件已实现（`card_view.py`），待成批生成 13,224 件。
7. **D6 全池两类证据与抽样**：机器侧全池核验、第二实现全池对账、26,475 条人工抽审。

## 五、待用户裁定清单（可签字选项表）

> 规则：agent 不代选；未裁定期间继续做与该项无关的工作。任一项涉及冻结合同文件（`docs/wire/closure_contract/`）的修改都需单独批准。
> 量级说明：每条后面的「影响」都是 §1.1/§1.2 的实测数字，不是估计。

**Q1 数值字面量写法（影响 4,504 卡）**
- 现状：源 `0xff0000`、`0x1a` 等十六进制/浮点写法在 V2 只剩数值（`16711680`、`26`），冻结判据要求「字面量原拼写」对应，故这 4,504 卡被判不一致；按数值相等比较即全部通过。
- 选项 A：改判据——允许「数值字面量按值相等」（新增规范化 N6，属冻结合同修改）。影响：`closure_contract/criteria.json` 改版，全部试点产物需重跑比对。
- 选项 B：改表示——V2 `Lit` 增加原拼写字段（转换器改 + 全池重导出 V2）；判据不动。影响：`v2.sqlite3` 身份变化，总账/试点的 SHA 引用需重签。
- 选项 C：维持现状，这 4,504 卡保持不可闭合。

**Q2 子集外语句（影响 796 卡；与「780 卡」口径重叠）**
- 现状：冻结保真只覆盖一个语句子集；While 600、ForNum 143、FuncLit 22、Label 20、Repeat 7、LocalFuncDef 2、Break 2（卡级首因）无规范化映射，遇到即拒。
- 选项 A：扩保真合同到这些语句种类（判据+映射+负例），属冻结合同修改。
- 选项 B：维持「子集外＝永久 gap」，则总目标「未完成缺口为零」不可达，需要明确改写完成定义（本 goal 不允许 agent 自行改写）。

**Q3 顶层语句（影响 1,965 + 473 = 2,438 卡）**
- 现状：扫描器 strict 模式拒收顶层非 `function` 语句；V2 侧 `top_body` 已建模（例：`script/c10019086.lua` 的 `local s,id,o=GetID()`）。
- 选项 A：把顶层语句纳入保真对账（扫描器与映射实现，属实现对齐；判据清单本已列 LocalAssign/Assign，但「顶层只允许 function」是试点计划的收窄）。
- 选项 B：维持拒收。

**Q4 括号保留（影响 1 卡：`script/c15033525.lua`）**
- 现状：源 `(TYPE_MONSTER)` 的括号在 V2 丢失（转换器做了额外规范化）。
- 选项 A：转换器保留括号（V2 重导出）。选项 B：判据允许冗余括号消除（合同修改）。选项 C：维持。

**Q5 冻结合同修订的授权边界（总开关）**
- Q1–Q4 的 A 方案、以及下面 Q7–Q10 都要动 `docs/wire/closure_contract/`。需要一次性说明：哪些条款可改、改后是否沿用试点 8 卡重跑、旧产物是否作废、谁能签。
- 另有既有未决项沿用不动：A-1（L3）、A-2（Ω 对应）、A-3（must-alias）、A-4a（核验器选择与版本身份）、DEP-010 条文未入合同、IMPL-011 缺 K-3 外部保证。

**Q6 G 族判据（影响 340 位点 / 320 卡）**
- 详见 `gfamily-calibration-v1.md`：高阶调用 265 位点（`aux.NecroValleyFilter` 259 为主）、下标被调 6、缺引擎终点 72（`Duel.RDComplete` 42、`Duel.CalculateDamage` 30）。
- 选项：A 扩「库函数域 + 高阶调用表示 + 两个引擎终点」；B 维持开放；C 拆开分别裁（三个形状影响不同）。

**Q7 触发码册扩容（影响 O-TRIGGER 未认领 32,885 位点）**
- 现状：冻结码册只有 7 个 `(effect_type, code)` 组合（试点选的），全池 33,580 个触发位点里只有 695 个能对上；典型未认领如 `EFFECT_SPSUMMON_CONDITION`、`EFFECT_UPDATE_ATTACK`、`EFFECT_CANNOT_ATTACK_ANNOUNCE`。
- 选项 A：把码册扩到全池出现的码（判据+分类规则），B 维持 7 条（这 32,885 位点永久开放），C 按族分批扩容。

**Q8 动作原子表（影响 O-ACTION 未认领 9,976 位点）**
- 现状：wired 原子只覆盖 12 类动作；其余动作位点没有合同条目可落。
- 选项 A：扩充动作原子/允许 `action_ref` 承载未 wired 动作；B 维持现状。

**Q9 身份规则集（影响 O-IDENT 未认领 155,158 位点）**
- 现状：`identity_rules_v2` 只有 10 条（试点的接收者形态）；池内其余接收者形态无法证明身份。
- 选项 A：按接收者形态扩规则（每条要负例）；B 维持（这些位点保持 unproven）。

**Q10 原语/域终点（影响 O-DEP 未认领 234,664 位点）**
- 现状：合同 40 条终点 + 4 个库函数域；池内合同外方法 167 个 / 4,981 卡（`contract-gap-v1.json`），另加高阶调用与动态被调。
- 选项 A：扩终点表（引擎/库函数域，逐条给实参与 ABI）；B 维持。

**Q11 其余认领缺口归因（O-REG 19,317、O-DECL-ATTR 6,031、O-OPERATION 3,066、O-COST 716、O-CONDITION 633、O-TARGET 502、O-DURATION 155、O-LIMIT 1）**
- 现状：这些缺口**尚未逐实例归因**——可能是构造器适用面（试点形状），也可能是合同条目不足。本轮只给出计数，不作结论。
- 处置：下一轮做逐实例归因后再提裁定项；在此之前不把它们计入任何「可实现」估计。

**Q12 抽审与第二实现口径**
- 抽审：目标要求 ≥1%（26,475 条实例）；分层口径与分母需确认。
- 第二实现：设计 v148 仍未验收（A-1/A-2/A-3/A-4a 未决），实施未开始。

## 六、本轮已提交改动（每项均已验证）

| 提交 | 目的 | 验证 |
|---|---|---|
| `8d35e54` | 总账按声明 manifest SHA 解析（声明目录缺件、镜像逐字节相同才接受） | 流程可跑；试点三件 SHA 逐字节复现；五件核验器 exit 0 |
| `138a054` | `;` 空语句不再算语句（此前伪造 `noop` 把语句表错位） | 全池实测：保真通过 5,482→5,483；真实结构差异仅剩 1 卡；试点 SHA 不变 |
| `64d6a7b` | closeout 两项加固：构造/折叠故障整文件逐字节比较；run 计数对冻结合同字面 pin 与 roster counts 行双核 | 故障双跑整文件一致；pin 漂移用例按预期报错；闭包子集 49+8 测试通过 |
| `4b85f9d` | 首轮执行状态表（本文件） | 数字均为本轮实测 |
| `503ef1f` | G-dynamic/G-review 全量清单 + 独立核验器 + 校准说明 | 清单核验 exit 0；篡改计数即 exit 1；两次生成逐字节相同 |
| `5b216de` | 全池认领预览驱动器（测量，不是闭合交付） | 8 张试点卡认领数 = 试点记录数 − 1（O-FIDELITY 另计）；500 卡样本 104,731 位点/86,146 认领 |
| `0092a8b` | 逐脚本查看件（Markdown：原文/翻译/效果/义务/依赖/保真/缺口） | 10 项测试通过，含缩进与源行号锚点 |
| `5e23eda` | 合同外方法面独立核验器 + 冻结清单 | 167 方法/4,981 卡复现探测批数字；篡改即 exit 1 |
| `8e38ccb` | 保真面全池独立核验器 + 冻结清单 `fidelity-surface-v1.json` | 13,224 脚本逐脚本重算，13 类计数与逐类卡片集合摘要冻结；两次重跑逐字节相同 |
| `aeb59c8` | zip 只读句柄复用（此前逐卡重开 zip 扫 1.3 万条中央目录） | 试点三件 SHA 不变；全池预览从卡死变为可完成 |
| `0fe0a74` | 预览逐卡落盘 + 进度输出 | 全池运行可观察、可断点续看 |
| `84de4ea` | 预览/查看件接入 CLI（`wire-pool-preview`、`wire-card-view`） | CLI 实跑写出 1 件查看件并 exit 0 |
| `9db3c88` / 其后 | 预览件独立核验器 + 自测 | 全池预览核对：scripts=13224、sites=2647430、claimed=2171030、unclaimed=476400、failures=none |
| `e3f127f` | 认领面与保真合成账 `pool-coverage-v1.json` | 逐族认领/未认领；fully_claimable=29；两次重跑输出相同 |

## 七、下一步（不需要裁定即可推进）

1. 全池闭合驱动器（D2）：按总账逐脚本建 Ω、复用现有构造器、逐卡给 closed/gap_listed 与拒因；先在已通过保真的 5,483 卡上取实测通过率。
2. 把探测批 30 件取证脚本中的核验入口转成版本化核验器并补独立复核（目标要求 6）。
3. 逐脚本查看交付（D5）原型：单卡「原文 + V2 翻译 + 行号对应 + 依赖 + 核验状态 + 剩余缺口」。
4. 全池核验器补齐：现有 rows/replay/independent/fidelity/determinism/source_review 均以试点 Ω 为输入，需要参数化到任意脚本集合。
