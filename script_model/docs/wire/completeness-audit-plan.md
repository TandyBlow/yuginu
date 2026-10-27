# 全卡池 Lua→语义原子完整性审计与补齐——计划（送审稿 v2）

当前复送：f40264b 四组独立复核整改已落实；GetID 漏映射、位置/视图单位、
两份 run 完整合同和主账嵌套键序均有专门拒收判据，402 项测试与全池复验
通过。见[整改复送说明](completeness-fix-f40264b.md)。总账仍待独立验收，
本记录不扩大此前的批准范围。

接手进展（2026-10-27）：§五.2 生产实现、独立核验及本轮全池验证材料
已完成，候选待独立复核；386 项回归与最终 10 项专项测试通过，全池
1,212,575 行独立回放、双跑逐字节及 fresh 重建对照通过。证据入口：
[完整性总账交付候选](completeness-delivery.md)。下文既有批准边界保持；
总账独立验收与全卡翻译完成仍分别声明。

状态：v2 独立复核通过（2026-10-27）；v1 六项修订已确认，数字以
review_outputs/completeness-plan-independent/recount.json 为准。
本轮先批准 §五.1 分类表、义务清单、产物 schema 与最小正反夹具的准备及送审；
其口径复核通过后，再进入 §五.2 总账生产装配、CLI 与核验器实现。
§五.1 v3 三面整改独立复核已通过（2026-10-27），现批准进入 §五.2；
复核结论及冻结附件 SHA：`review_outputs/completeness-taxonomy-independent/v3-recheck/`。
本次放行仅覆盖缺口总账实现；总账交付及全卡翻译完成仍分别验收。
**两个完成标准分别声明**：本阶段验收=**完整、可复核的缺口总账**（逐项分类
有着落、逐节点可回查、开放缺口逐条列账）；**全卡原子翻译完成**=全部语义
义务闭合，须在总账落地并补齐各缺口后另行验收，本阶段不宣称。评分消费/
调分/GA 后置；v8（be68ff1）保持已关闭、只读基线。各步骤按上述审批边界推进。

## 一、基线与数字宇宙（以 recount.json 独立重数为准）

- 输入 13,224 行（13,221 卡+3 库）；v8 冻结账 gap 两类：unsupported_call
  127,439、unexplained_construct 76。converter complete=13,145/partial=76
  只是转换层状态，不作完整性证据。
- **wired=十二族/十一个 API**（SendtoHand 双视图 SEARCH/SEND_TO_HAND）。
- 规范树非 wired Duel 调用 **127,444**（203 方法）≠ v8 gap 127,439：
  差额=GetMatchingGroup 4 + SetSelectedCard 1，两宇宙口径不同（原始扫描
  vs site 账），总账须逐位置解释并声明可达性/排除口径，不得写为同一全集。
- 按名称粗分仅作导航：query 57,076/hint 17,569/select 16,268/confirm
  2,992/other 33,534。**前缀不构成分类依据**：GetControl（153 次）实为
  控制权变更；GetChainInfo 跨两类；SetCode 语义随效果类型与实参而定
  （EFFECT_UPDATE_ATTACK 2,078、EFFECT_DISABLE、EFFECT_SPSUMMON_PROC…）。
- 词法接收者≠对象身份：e1/c/g 是变量名。同名方法跨全部词法接收者：
  SetCode 33,580、SetCountLimit 11,727、SetReset 8,280、SetCondition
  12,929（仅 e1 名下分别为 16,848/5,361/6,108/5,526——v1 探测的实质误读
  在此更正）；均仍只是同名调用数，Effect 身份待证明。
- callee 无 name 的调用 3,478=**Name 3,216（GetID 1,965）+Call 262+
  DynIndex 6**：按调用形态分别列账，Name 可静态命名但目标函数身份未证明；
  `<chained>` 16,270 单独表达接收者/目标解析状态，不并入动态。
- 非调用结构节点（同属语义义务全集）：LocalAssign 101,950、BinOp 227,795、
  IfStep 64,028、ReturnStep 75,814、Assign 8,687、FuncLit 141、Goto 82、
  Label 58——语法计数≠等量缺口，但不许从义务全集消失。
- 效果生命周期（不同单位不得互差定性）：effects 静态记录 38,453=
  origin create 35,548+clone 2,905（clone_of 2,905）；源树 CreateEffect
  同名调用 35,523+GlobalEffect 4+Clone 全接收者 3,175；注册调用
  RegisterEffect 同名调用合计 38,443（含 Duel 2,854；34,497 仅为 c/tc
  两个词法接收者合计），运行时创建次数不可静态计数。v1 所称
  「2,930 缺口」作废，改记为**待解释统计差**。

## 二、分类与语义义务（两层分离）

**accounting 层（归账）**：13 类仅作首版导航目录；分类表为逐 API 规则——
每条含：方法/形态精确定义、接收者身份证据要求、结构位置约束、与其他规则
的优先级/互斥依据、Lua 侧依据（原 Lua 摘例+SHA）；重叠方法（GetChainInfo/
SelectTarget/Announce*/Confirm*）按实参与位置拆分或显式多角色；无法判定者
给 unknown 显式状态。residue=0 **只闭合归账层**（每节点有类），不证明翻译。

**translation 层（语义义务/翻译状态）**：每节点/每效果记录的义务集合——
动作语义（现有原子族或 backlog）、条件/代价/对象/触发、次数限制/持续时间、
返回值/过滤器/控制依赖（查询选择虽非动作亦须检查其表示，不得豁免）、
依赖闭包（helper、动态目标、跨函数/跨卡、库内开放依赖须映到受影响卡）。
翻译状态 ∈ 已翻译（原子/字段引用）/已列缺口（gap ID）/经证明不适用（依据）。
**backlog=全部未满足义务的汇总**，不限于 missing_action_candidate 与
declaration_surface。per_card 双状态：`accounting_status`（分类完成与否）
与 `translation_status`（closed=全部义务有表示+源/目标证据+依赖闭合+开放
缺口为零+反向来源检查通过；否则 gap_listed）。exit 0 仅表示审计执行与
总账交付成功，另列 closed/gap_listed/审计失败三数。

**范围**：全量 Call/Invoke + 全部非调用结构节点 + 效果生命周期 + 依赖。
结构语义以结构与表达式完整保存（不求值）；只有树指针而无依赖/语境对应
不算闭合。**Lua→V2 保真不在两套 walker 覆盖内**：引用既有转换验收证据并
声明适用范围；未证明处列缺口，或另立同版原 Lua/AST→V2 对应与源清单检查；
原始 Lua 删语句后双扫描仍一致的负例必须能被该层发现（源版本/SHA 对账入
总账 run 契约）。

## 三、产物契约（旁路层 `docs/wire/completeness/`，v8 只读）

1. **node_ledger.jsonl**（全量逐节点对应，主产物）：主键=稳定源码位置
   (path, RFC6901 source_pointer, node_kind)；列：callee/receiver 形态与
   证据（创建点绑定/指针链/未证明）、归账规则 ID、语义义务清单、翻译状态、
   输出原子/字段引用、gap ID；保留一对多/多对一；合成视图不冒充第二动作
   （沿用 S3 先例）。效果记录另含 EffectRecord→创建/克隆源位置及注册/
   属性动作关系、每个源创建候选的去向或不适理由。
2. **coverage_matrix.json**（池级表）：node_ledger 的独立聚合，按类别/
   规则/翻译状态分桶；顶层对账键=全池扫描调用点与非调用节点总数、分类
   覆盖、生命周期三方对账（effects 记录/创建克隆调用/注册调用，单位分开
   陈述）、127,444 vs 127,439 逐位置解释、residue=0（归账层）。
3. **per_card.jsonl**（13,224 行）：逐卡 accounting_status、
   translation_status、义务计数、开放缺口清单（含 unexplained 76 卡逐项）、
   库依赖映入；verdict 由 node_ledger 独立折叠可重算。
4. **backlog.json**：全部未满足义务汇总（动作候选/helper/动态/依赖/
   十二族既有未证明字段），每项含义务来源节点指针与涉及卡数。
5. **run.json**：本阶段自有契约（schema=completeness v1）：taxonomy 与
   义务清单版本、源版本/各输入 SHA、输入卡库集合、产物 SHA、退出码 0/1/2
   与部分失败交付机制、稳定字段集/键序/精确类型逐项定义——不借「同 v8」
   措辞；v8 对接（wired 记录引用）按完整身份+function+关系类型逐条核对。

## 四、独立核验与验收面

1. **归账完整（V2→账）**：verifier 零生产导入、独立实现 walker 重扫，
   node_ledger 键集合与重扫节点集合**逐键全等**（含非调用结构节点）；
   分类规则可复算：逐节点按冻结表重判，类别/规则 ID/义务一致；residue=0
   断言仅此层。
2. **逐节点回放（账→源）**：每个节点全量（非抽样）回查源 JSON：指针解析、
   方法/接收者形态与记录一致；wired 引用逐条对 v8 冻结件（身份+function+
   关系类型）。
3. **翻译层诚实性**：translation_status=closed 的卡，verifier 重验其义务
   闭合链（表示存在+源对应+依赖闭合+零开放缺口）；本阶段预计大量
   gap_listed——这是交付物而非失败；exit 0 与 closed 数解耦。
4. **Lua→V2 保真层**：引用既有证据+适用范围声明；源版本/SHA 核验入 run；
   未证明项列账。
5. **突变锁**（≥）：GetControl 型前缀误分、GetChainInfo 重叠、非 Effect 的
   e1、普通 Name 调用误入动态、无调用 return/赋值逃逸、helper 依赖未入
   backlog、同 site 多视图合并、node_ledger 与聚合脱钩、翻译状态伪造
   closed、生命周期单位互差、源版本陈旧。夹具至少含复核列举八例。
6. 30 键抽审沿用（覆盖十二族+各类目+库+partial 卡）；双跑逐字节+fresh
   重建+编译与 ≤200 行闸+语义断言失败不充数。

## 五、实施顺序（批准后）

1. 分类表+义务清单冻结（逐条 Lua 依据+全池命中数+互斥依据）→ **先行
   送审确认口径**；最小正反夹具同步送审（复核列举八例为底线）。
2. 扫描/node_ledger/聚合装配 → CLI `wire-completeness` → 独立 verifier。
3. 逐面突变+全池双跑逐字节+fresh 重建+30 键抽审。
4. 归档 review_outputs/completeness-{commit}/，提交推送后送独立复核；
   总账通过后按 backlog 逐族另立送审。

| 文件 | 职责 | 行限 |
|---|---|---|
| wire/completeness_scan.py | 全量节点扫描（调用+非调用结构+效果记录） | ≤200 |
| wire/completeness_classify.py | 冻结分类表/义务清单装载+判定+身份证据 | ≤200 |
| wire/completeness_run.py | node_ledger/聚合/逐卡/backlog/run 装配 | ≤200 |
| cli_wire.py / cli_phases.py | wire-completeness 入口 | 各≤200 |
| docs/wire/verify_completeness*.py | 独立核验（重扫/回放/折叠/保真层） | 各≤200 |
| wire/tests/test_completeness*.py | 夹具/负例/突变承重 | 各≤200 |

既有生产模块不改；v8 冻结件只读。分类判定歧义（如 SetCode 按效果类型拆分
的粒度）实施前回报，不自行裁决；若必须修改冻结模块，先报阻碍与最小修订。
