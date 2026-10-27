# 语义表示基础层与首批整卡翻译闭合试点——计划（送审稿 v1）

前置：完整性缺口总账已正式关闭（`92f9c11`，closed/gap_listed=0/13,224，
[closeout](completeness-closeout.md)）；v8 与总账九件产物为只读基线。
本轮按总账 backlog 另立补齐计划（总账计划 §五.4 约定）。

**本轮送审范围**：§三 翻译目标与证明规则（判据表）、§四 试点卡名单、
§五 产物契约。批准后先交付「应闭合实例全集对账」原型复核口径，再进记录
构造（沿总账 §五.1→§五.2 两步放行先例）。

**两个完成标准分开声明**：本试点验收 = **判据表冻结 + 8 张卡在新判据下
translation_status=closed（267 个开放义务实例逐实例有着落）+ 独立复核
通过**。**全池扩产不获放行**——试点通过后按共享能力/依赖簇另立扩池计划；
G-dynamic（268 实例）与 G-review（72 实例）两族明确不在本轮；评分消费/
调分/GA 接线继续后置。判据不满足宁可 gap_listed，不许冒充 closed。

## 一、基线与数字宇宙（以下数字全部本机实测）

- 总账：17 组缺口、2,647,430 个开放义务实例、13,224 卡（backlog.json
  totals）。主要阻塞：O-REPR-STRUCT 1,143,778 / O-DEP 563,622 /
  O-IDENT 470,709 / O-ACTION（非 wired）10,394。
- 满足判据现状（`completeness_aggregate.instances_for`，冻结）：仅四条——
  ①wired_action 的 O-ACTION 且有 v8 原子引用→translated；②text_only→
  not_applicable；③O-IDENT 且身份 proven（Duel/Effect/aux 词法接收者）→
  not_applicable；④needs_review→unproven。**其余一律 gap**：既有 v8
  atoms/S1–S3 产物虽存在，但审计判据未把它们作为义务表示来源，试点
  判据表是它们的首次入账通道。
- 义务实例键 = `path#ptr#obligation[#role]`（审计冻结格式）；实例状态 ∈
  translated / not_applicable（须 basis）/ gap / unproven。
- 试点宇宙：8 张卡合计 **272** 个义务实例，其中开放 **267**、现判据已
  闭合 **5**（wired 原子等）；覆盖 17 族中的 **15 族**。
- 库卡 utility.lua 自身 4,448 实例全开放；本轮只做**可达函数域的部分
  闭合**（见 §三 O-DEP），不宣称整库闭合，库卡 translation_status 保持
  gap_listed。

## 二、目标与非目标

目标：让第一批真实卡从 `gap_listed` 变为 `closed`，并在此过程中冻结
「什么表示、什么证据、什么依赖闭合算完成一条义务」的基础判据，使同一套
判据可直接用于扩池。非目标：全池扩产、G-dynamic/G-review 归类翻译、
评分/GA 接线、任何冻结件改动。

## 三、翻译目标与证明规则（判据表，本轮冻结对象）

三条原则，先于逐类判据：

1. **判据守恒**：闭合记录认领的实例键集合 ⊆ 冻结总账实例键全集
   （逐键对账，不得发明义务；未认领实例=开放，双向断言）。
2. **依赖闭包递归**：一条义务的表示所引用的依赖目标，其自身义务必须
   同样闭合（handler 体、过滤器体、可达 helper 函数体均递归入账；
   跨文件 helper 以函数为单位闭包，不扩展到整库）。
3. **反向来源**：每条表示可回指唯一源位置（path+ptr+源 SHA）；源删除
   或篡改后判据必须失败——此性质由突变负例承重，不由文档声明承重。

逐义务类判据（表示形态 / 证据 / 闭合判据）：

| 义务 | 表示形态 | 闭合判据 |
|---|---|---|
| O-REPR-STRUCT | 结构槽位记录：非调用节点（LocalAssign/BinOp/If/Return/Assign/FuncLit/Goto/Label）与调用实参树逐槽保存（节点类型、子键、字面量照录），不求值 | 记录槽与 V2 树逐槽对应、指针可解析；试点卡内全部结构节点全覆盖 |
| O-IDENT | 身份证明记录：绑定链（`e1`←CreateEffect 返回@site、形参角色、`g`←查询返回）；Duel/Effect/aux 词法 proven 沿用 | 冻结身份规则逐条命中（沿 S1 绑定求值先例）；证不出=该卡不得 closed |
| O-DEP | 依赖闭合记录：Duel 引擎调用→引擎 API 引用（名+实参事实照录）；Card/Group 过滤器→过滤器表示+体内递归；math/bit/string→标准库映射表；本地/跨文件 helper→函数闭包记录指针 | 依赖目标可解析且目标义务闭合（递归）；引用主形态=Field 点路径值引用（S1 教训，不按静态 Name 假设） |
| O-DECL-ATTR | 声明槽位记录：每 Set* 调用→(role, 实参事实) | role 与冻结 SET_ROLE 表一致、实参可回查源 |
| O-TRIGGER | 事件槽：SetCode(EVENT_*) 枚举+注册语境 | 同上，事件名进枚举闭集 |
| O-CONDITION / O-COST / O-TARGET / O-OPERATION | handler 记录：函数身份解析到定义指针+体内义务递归闭合；该 site 在 S1–S3 覆盖内时并引既有产物 | 四角色与 ROLE_OBLIGATION 冻结表一致；handler 体不是豁免区 |
| O-LIMIT / O-DURATION | 计数/重置槽：count、code 表达式事实、reset 掩码照录分解 | 槽位可回查源；掩码分解逐项对照枚举闭集 |
| O-REG | 引用冻结总账 EffectRecord 行+逐源创建候选去向/不适理由 | 与 EffectRecord 逐键一致（总账已有账，闭合记录只引用不重算） |
| O-ACTION | wired：既有 v8 原子引用（现状沿用）；非 wired：动作引用记录（动作名+实参事实+reason 槽照录，REASON 先例） | 记录回指调用点；wired 合成面逐字段锁 |
| O-FIDELITY | 整卡保真：独立 Lua 侧语句清单（verifier 自带扫描，不导入转换器 parser）与 V2 树块级节点对账（函数数/语句数/跨度覆盖） | 全语句覆盖断言；**删一条语句后对账必须失败**（突变承重） |
| O-UNCLASSIFIED-GAP | 无（不在试点） | 保持 unproven 开放 |

用户点名能力的落点：条件=O-CONDITION handler 记录+分支守卫进结构槽；
分支=IfStep/orelse 结构槽（S3 先例，试点卡无 S3 覆盖 site 时由结构槽
承重）；返回值=ReturnStep 结构槽+表达式事实（NATIVE_RETURN 先例）；
变量=O-IDENT 绑定链；效果声明/次数限制/持续时间=声明槽；动作与函数
依赖=O-ACTION/O-DEP 两行。

## 四、试点卡名单（8 张，特征分层，数字实测）

| # | 卡 | 形状特征 | 义务总/开放 | 开放族分布 |
|---|---|---|---|---|
| P1 | c11125718 ランサー・ドラゴニュート | 静态单效果（PIERCE），最小真实卡 | 17/17 | decl2 dep3 reg2 struct5 ident3 trig1 fid1 |
| P2 | c18724123 インフェルニティ・アーチャー | 静态+条件（手卡为零查询） | 29/29 | cond1 decl3 dep6 reg2 struct10 ident5 trig1 fid1 |
| P3 | c64342551 バグロス Mk－3 | 条件+环境查询+aux.AddCodeList | 28/27 | cond1 helper1 decl3 dep5 reg2 struct9 ident4 trig1 fid1 |
| P4 | c26439287 プロト・サイバー・ドラゴン | 单 helper（跨文件 EnableChangeCode，15 行） | 4/3 | helper1 struct1 fid1 |
| P5 | c68018709 失楽の聖女 | 次数限制（DUEL 级）+文本描述 | 36/35 | limit1 decl6 dep7 reg2 struct10 ident7 trig1 fid1 |
| P6 | c18325492 ジャイロイド | 次数限制+值函数（bit 引擎依赖） | 40/40 | limit1 oper1 decl6 dep8 reg2 struct12 ident8 trig1 fid1 |
| P7 | c64892035 遅すぎたオーク | 持续时间 SetReset+运行时二级效果创建 | 53/53 | dur1 oper1 decl6 dep10 reg4 struct18 ident10 trig2 fid1 |
| P8 | c16229315 ゲール・ドグラ | 全套 cost/target/operation；wired SendtoGrave（已闭合 2 实例）与非 wired PayLPCost 同卡呈现 | 65/63 | action1 cost1 target1 oper1 decl7 dep13 reg2 struct27 ident9 fid1 |

按 P1→P8 顺序闭合，每卡闭合即独立可验收（先证明能完整翻译并独立验收
一张卡，再谈批次）。P3/P4 的跨文件闭包域=utility.lua 中
EnableChangeCode（15 行）、AddCodeList（14 行）可达函数体；P8 的
SelectMatchingCard/Hint 走 O-DEP 过滤器/交互分支。选卡程序与逐卡统计
可复跑：`_tmp_pilot_cardpick.py`（工作区根，含全部谓词与来源）。

## 五、产物契约（旁路层，冻结件只读）

- `docs/wire/closure_contract/`：冻结判据表（机器可读）、实例键对账
  manifest、最小正反夹具（入库，沿 completeness_contract 先例）。
- 产物（留本地，不入库，沿 v8 边界先例）：`closure_records.jsonl`
  （主产物，主键=实例键；列：表示、证据 kind、deps 实例键表、basis）、
  `closure_cards.jsonl`（逐卡折叠：认领数/开放数/translation_status）、
  `closure_run.json`（schema=closure v1：判据表版本、冻结总账五件与
  源 zip SHA、产物 SHA、退出码 0/1/2）。
- CLI：`wire-closure --cards <path…>`（cli_wire.py 追加入口）。退出码：
  0=交付且逐卡 closed 判定成立；1=存在开放/失败卡；2=闸门/版本拒绝零产物。
  exit 0 与 closed 数解耦陈述。

| 文件 | 职责 | 行限 |
|---|---|---|
| wire/closure_inputs.py | 总账实例键装载+守恒双向断言 | ≤200 |
| wire/closure_structure.py | 结构槽位记录 | ≤200 |
| wire/closure_identity.py | 身份证明（冻结规则装载+绑定链） | ≤200 |
| wire/closure_deps.py | 依赖闭合（引擎/过滤器/标准库/helper 指针） | ≤200 |
| wire/closure_declarations.py | 声明/触发/限制/时长槽 | ≤200 |
| wire/closure_actions.py | 动作引用（wired 合成+非 wired） | ≤200 |
| wire/closure_fidelity.py | 语句级保真对账 | ≤200 |
| wire/closure_run.py | 装配+逐卡折叠+run | ≤200 |
| wire/closure_rules.py | 判据表装载+逐实例裁决 | ≤200 |
| cli_wire.py | wire-closure 入口 | ≤200 |
| docs/wire/verify_closure_rows.py / _replay.py / _fidelity.py / _independent.py | 行守恒/回放/保真/独立折叠重算 | 各≤200 |
| wire/tests/test_closure_*.py | 夹具/负例/突变承重 | 各≤200 |

## 六、独立核验与验收面

1. **行守恒**：闭合记录键集 ⊆ 总账实例键集，且 267 个开放实例与记录
   认领集恰互补（verifier 独立重算，零生产导入）。
2. **回放（账→源）**：每条表示回查源 JSON+源 SHA+目标引用存在性；
   deps 表逐键递归核对闭合状态。
3. **保真**：独立语句清单对账+删语句负例必须红。
4. **独立折叠**：verifier 从冻结总账+记录独立重算 8 卡
   translation_status，与 closure_cards 逐字段全等；单卡隔离复算。
5. **突变锁（≥12，全承重、可复跑）**：伪造 closed（无源指针/键不在账）、
   发明义务键、deps 目标开放仍 closed、删语句对账仍绿、e1 冒充 proven、
   声明 role 篡改、表示引用错 SHA、判据表与记录不一致、折叠与记录脱钩、
   记录键序/精确类型漂移、wired 合成面字段篡改、库函数域越界（把整库
   记成已闭合）。
6. 纪律沿用：红灯=语义断言失败非无关异常；突变定义+锚点落
   review_outputs/closure-{commit}/；快照改动 try/finally 恢复；双跑
   逐字节；全池扫描不上（仅 8 卡+两库函数域，本机执行）。

## 七、实施顺序（批准后）

1. 判据表+夹具冻结 → 「应闭合实例全集对账」原型（267 实例逐键清单）
   先行送审复核口径。
2. 记录构造+保真对账，按 P1→P8 逐卡闭合；每卡交付逐实例闭合清单。
3. CLI+verifier 四件+突变 12+双跑逐字节+编译与行限闸。
4. 归档 review_outputs/closure-{commit}/，提交推送后送独立复核。
5. 试点通过后另立扩池计划（按共享能力/依赖簇分批）；评分接线继续后置。
