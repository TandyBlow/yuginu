# 语义表示基础层与首批整卡翻译闭合试点——计划（送审稿 v2.5）

v1 暂不通过（2026-10-27 独立复核五处，见
[review-v1](../../../review_outputs/closure-pilot-plan-independent/review-v1.md)），
v2 整改后于 2026-10-27 复核：**R/D 逐键清单通过**（Ω=342）；v2.1 复核
（2026-10-28）确认 40 项原语、指针式豁免删除、Ω 键集与冻结 ZIP/DB SHA，
余三组整改（委托目标可实现性、夹具重放纪律、字段/源锚一致性，见
[v2.1 复核](../../../review_outputs/closure-pilot-plan-v21-independent/review.md)）。
v2.2 复核确认委托/原子分支/稳定投影/锚点；v2.3 复核确认 27/27 与五探针，
指出四处**入口级漏检**（守恒仅专用夹具/类型漂移被接受/委托子槽 /args/999
同步引用通过/E4 字段改错通过）；v2.4 引入入口级闸门后 v2.4 复核确认闸门
本体判据正确，但发现**接线缺陷：G1–G3 未接入主循环**（闸门调用次数=0，
三个错件仍 exit 0，见
[v2.4 复核](../../../review_outputs/closure-pilot-plan-v24-independent/review.md)）。
本 v2.5 落实**共同判定入口**：evaluate()=闸门+判据的唯一通道，正控制与
突变对象都强制经它裁决；main() 结束断言 **gate_calls ≥ 2×checked**
（当前 54=2×27），接线丢失即转红不再静默绿；--selftest 扩为 **12 探针**
（五个入口级：base 键认领/伪造父键/args999 同步引用/E4 from/E4 kind，
全部经 evaluate 复测，且断言闸门确被调用）。R/D 与已通过范围保持不动。本轮送审=材料包
`review_outputs/closure-pilot-plan-v2/`（四合同+anchors.json+
fixtures_shape/gates/criteria/selfcheck 四件）；口径通过后放行闭合
记录构造。
**两个完成标准分开声明**：试点验收 = 判据冻结 + 8 张请求根卡 closed
（267 开放实例逐实例有着落）+ 依赖域 D 闭合（75 键）+ 独立复核通过。
全池扩产不获放行；G-dynamic（268）/G-review（72）不在本轮；评分/GA 后置；
v8 与已关闭总账只读。判据不满足宁可 gap_listed，不许冒充 closed。
源身份：冻结 Lua zip=MDPro3 script.zip（SHA `daeb8479…`，与 DB
build_zip_hash 对账），全部行号以它为准（v2 曾误引他 zip 行号，已更正）。

## 一、基线与数字宇宙（v2 更正，全部实测可复跑）

- 总账：17 组缺口、2,647,430 开放实例；**13,224=13,221 卡+3 库（脚本数）**。
- 满足判据现状（冻结 instances_for 四条）：仅 wired 原子抵 O-ACTION、
  text_only 豁免、O-IDENT 词法 proven（Duel/Effect/aux）、needs_review
  记 unproven；其余一律 gap。v8/S1–S3 产物按已证明适用范围入账（P5 原则）。
- **R（8 张请求根卡）=272 实例；R_open=267；R_base=5**。5 个既有满足
  实例逐一列名核验（roster root_base 节）：P8 Stringid 结构豁免、
  P8 SendtoGrave v8 原子（SEND_TO_GY）、P3/P4 aux 接收者身份豁免、
  P5 Stringid 结构豁免——非「两个 wired 满足实例」。
- **D（传递依赖域）=75 键**：AddCodeList 22、EnableChangeCode 50、
  TRUE 1、bit.band 2（**四个函数体**合计 75 为已确认下界，进入边 E1–E5
  逐条有依据）。utility.lua 4,448 总/4,435 开放（非全开放）。
- **Ω=R_open∪D=342**。utility.lua V2 effects 数组为空：域内生命周期即
  调用行 O-REG 实例（已含 75 内），**不存在可反引的 /effects/N 行**；
  P4 卡内 EffectRecord=0（效果在 helper 域创建，属特设覆盖项）。
- 域边界未预先封死：实施中发现 roster 外缺口按 P2 回报边界，不强制 closed。

## 二、目标与非目标

目标：冻结「什么表示、什么证据、什么依赖闭合计完成一条义务」并让 8 张
请求根卡 closed（验收对象=请求根卡，**不要求 utility.lua 整库闭合**）。
非目标：全池扩产、G-dynamic/G-review、评分/GA 接线、冻结件改动。

## 三、翻译目标与证明规则 v2（判据表；机器版=criteria_draft.json）

五原则：**P1 判据守恒**——认领集 C 与未认领集 U 是所审域开放全集 Ω 的
互斥分割，交付时 |U|=0；键逐字取自冻结总账，不得发明，R_base/域外键
不得计入认领。**P2 依赖闭包递归**——依赖目标义务递归闭合；函数域按
roster 边进入；函数值引用、默认实参、间接回调、跨文件边均入闭包
（不只找 Call 节点）；未解析目标保留 gap；递归/互引函数只可经显式递归
表示证明，禁止 visited 或互指 closed 记录自动销账。**P3 反向来源**——
表示回指唯一源位置，目标引用带身份（path+function+SHA）；源删除/篡改
须由核心判据变红。**P4 原语信任边界**（§四）。**P5 既有产物复用**——
v8/S1–S3 按已证明适用范围入账，不足保留开放；R_base 5 键逐条核验既有
证据，不跳过。**P6 无指针式豁免**——豁免仅限显式两条（EX-TEXT-ONLY/
EX-IDENT-PROVEN），每条须核验适用义务与源形态前提，不得只验 basis_id
在列表中；非字面量声明实参不是豁免对象（v1 EX-DECL-ARGS-NONLITERAL
已删除）。

逐义务判据（表示/闭合/负例；完整 payload 见 criteria_draft.json）：

| 义务 | 表示 | 闭合判据与负例（要点） |
|---|---|---|
| O-REPR-STRUCT | struct_slot（node_kind/子槽/运算符原拼写/字面量/ConstRef 名照录） | 逐槽与 V2 独立重放对应；负例=只有指针无载荷 |
| O-IDENT | identity_proof（规则 id+绑定链） | identity_rules_v2 逐条命中（IR-PARAM-SELF/HANDLER、IR-LOCAL-CREATE/QUERY、IR-ALIAS、IR-LIB-NS/TABLE、IR-CHAIN-RECV、IR-FIELD-RECV）；证不出=不得 closed |
| O-DEP | dep_record（target kind+实参事实照录） | primitive 在合同内；函数域在 roster 且递归闭合；负例=合同外终点、目标域未闭合仍 closed |
| O-DECL-ATTR | decl_slot（role+效果对象绑定+实参事实） | role 与冻结 SET_ROLE 一致；槽挂错对象=红；**非字面量实参委托（父结构承载）**：总账不为叶节点建义务实例——parent_struct{key=Ω 内父调用 O-REPR-STRUCT 实例键, slot_ptr=子槽指针}，表达式载荷由父实例 struct_slot 承载且 deps 引用该父键（须闭合）；发明叶节点键/self-dep/仅 ptr 无载荷/父实例未闭合=拒收（FX03 正例、FX24/FX26 负例） |
| O-TRIGGER | code_slot（effect_type+code+码册 class+装配语境） | 义务=effect_code_contextual，**不收窄为事件**：(type,code)∈码册**且与源调用及装配语境对应（source→payload 判据，FX02）**；七实例中仅 P7 EVENT_SUMMON_SUCCESS 是事件码，其余按 passive_property/rule_grant/rule_modifier/rule_restriction 分类（码册 7 项见判据表）；负例=非 EVENT 码冒充事件、载荷与源不符（两码均在码册时仍须红） |
| O-CONDITION/COST/TARGET | handler_function（定义引用+体内域闭合） | 解析到函数定义+体内递归；S1–S3 覆盖内并引（带适用范围声明） |
| O-OPERATION | handler_function **或 value_expression**（按载荷二分） | 函数回调按 PC-SET-VALUE **ABI 分派**：定义形参照录并逐个绑定（P6 valcon(e,re,r,rp) 四参、r 绑进 bit.band 域，FX06 正例/FX21 错位负例）；SetValue(code) 标量载荷=表达式+参数绑定闭合，不要求解析到函数定义；负例=标量被误判 handler（FX04）、按统一两参签名致实参无绑定 |
| O-LIMIT / O-DURATION | limit_slot / duration_slot | count/code/scope 标志逐项对照枚举闭集；reset 掩码成员照录分解 |
| O-REG | lifecycle_record（creation→assembly→registration→runtime_context 各关系独立取证） | **总账行仅作 source_ledger_refs 来源证据，禁止作表示本体（反自引删除）**；候选逐个判定去向；负例=ledger_ref 冒充表示 |
| O-ACTION | wired=atom_ref（v8 身份字段逐字段锁）；非 wired=action_ref（**primitive_id+实参事实+reason 槽+合同状态影响约定**） | PayLPCost 落 PC-DUEL-PAYLPCOST 条目（写 LP）；合同外动作=红 |
| O-FIDELITY | fidelity_report | **逐语句逐表达式对应**：独立 Lua 清单（verifier 自带扫描，不导入转换器 parser）×V2 清单，对应字段=种类/运算符/字面量/常量名/Name id/方法名/字段名/实参顺序/隐式 self/分支结构/返回个数/绑定目标；规范化白名单 N1–N5 外不允许；子集外构造拒绝闭合；范围=R 全卡+D 四函数域（utility.lua 整卡保真不在本轮）；负例=同形错树（==↔~=、3000↔300、PIERCE↔DIRECT_ATTACK）+漏表达式+错绑定必须由本判据红 |

## 四、原语合同与 R/D 逐键清单

**原语合同 v2**（primitives-v2-draft）：终点按覆盖单位分节计数——引擎
31（工厂 1+装配 14（共享 PC-ASSEMBLY-COMMON 基座，各条目只声明槽位与
参数角色）+读 12+动作 2+注册 1+过滤器引用 1）+库函数域 4+库引用非域 1
（Stringid）+lua_std 4，**合计 40**。v2 整改：补 `Card.IsAbleToGrave`
（P8 两处过滤器槽位）；SelectMatchingCard 修为八实参 ABI
`Duel.SelectMatchingCard(tp,f,p,l1,l2,min,max,extra)`（七参旧 ABI 会把
选择玩家当成过滤器，FX21）；SetValue 回调 ABI 按效果码/语境分派、定义
形参照录（P6 valcon 四参，FX06/FX25）；全部行号改为冻结 zip
（EnableChangeCode @433、AddCodeList @533、TRUE @91、bit.band @15）。
每个外部条目带确切行号依据或可信假设声明。

**roster v2**（已通过范围保持）：`domain_roster_draft.jsonl` 354 行=
meta+counts+**5 条进入边逐条依据**（E1 P3→AddCodeList 调用@c64342551；
E2 P4→EnableChangeCode 调用@c26439287；E3 EnableChangeCode→AddCodeList
传递调用@utility.lua:434；E4 EnableChangeCode→TRUE **默认实参函数值
引用**@utility.lua:437 `condition=Auxiliary.TRUE`（非 Call 节点，
SetCondition(condition)@443 间接回调）；E5 P6→bit.band@utility.lua:15-16
——本池有 Lua 实现故入域而非引擎黑盒）+267 个 R_open 键+5 个 R_base 键
（basis_id 规范映射 EX-TEXT-ONLY/EX-IDENT-PROVEN+ledger_basis 冻结原文，
双字段锁定；v2 复核后重生成，**342 个 key 行逐字节不变**）+75 个 D 键。
键=总账 translation[i].id 原文。闭包以函数为单位；依赖环不得自动销账
（P2）。域外目标未解析=保留 gap。

## 五、试点卡名单（8 张保留；注释更正）

| # | 卡 | 形状特征 | 义务总/开放 |
|---|---|---|---|
| P1 | c11125718 | 静态单效果（**EFFECT_PIERCE，非 EVENT 码**） | 17/17 |
| P2 | c18724123 | 静态+条件（手卡为零查询） | 29/29 |
| P3 | c64342551 | 条件+环境查询+aux.AddCodeList | 28/27 |
| P4 | c26439287 | 单 helper EnableChangeCode；**卡内 EffectRecord=0（效果在 helper 域创建，特设覆盖项）** | 4/3 |
| P5 | c68018709 | 次数限制（DUEL 级）+文本描述 | 36/35 |
| P6 | c18325492 | 次数限制+值函数（bit.band 入域） | 40/40 |
| P7 | c64892035 | 持续时间 SetReset+运行时二级效果（EVENT_SUMMON_SUCCESS+运行时 CANNOT_ATTACK） | 53/53 |
| P8 | c16229315 | 全套 cost/target/operation；wired SendtoGrave+非 wired PayLPCost 同卡 | 65/63 |

按 P1→P8 逐卡闭合，每卡独立可验收。选卡程序 `_tmp_pilot_cardpick.py`
（工作区根，未入库）：八层池谓词可复跑（命中 30/138/15/163/11/10/53/176），
点名卡逐张断言落在对应池内，末尾断言锚点 272/267/15。

## 六、产物与字段合同（机器版=field_contract_draft.json）

- `closure_records.jsonl`：主键 id（Ω 内，全表唯一）；claim ∈
  translated/not_applicable（basis_id 必须在豁免声明中）；representations
  ≥1（kind/artifact/identity{path,function,script_sha256}/payload）；
  evidence{source_ptr,源 SHA,target_refs}；**deps 为本合同新边格式**
  （instance/function_domain{path,function}/primitive 三种，跨文件显式
  声明，**不改写、不重释冻结总账 deps 字段**）；contract_versions 锁
  四版本+roster SHA。拒绝：重复认领、发明键、伪造豁免、身份错配、
  deps 目标开放仍 closed、ledger_ref 冒充表示。
- `closure_cards.jsonl`：root/domain 两种行形、唯一键 (scope, path|domain_id)。
  root 行含 base_verified（**kind 二分**：atom_ref 时 basis_id/ledger_basis
  为 null 且必须带 v8 身份 atom 字段；exemption 时 basis_id 规范值+
  ledger_basis 冻结原文双字段必填）、supported_domains、failures
  （reason_code 枚举）；domain 行带 identity（path+function+script_sha256）
  与 supports_roots。**共享域折叠规则**：root closed ⟺ 本卡 unclaimed=0
  且 base 全 pass 且 supported_domains 全 closed；共享域开放 ⇒ 其
  supports_roots 全部 gap_listed；audit_failed=该行零记录提交+failures
  落账（S4 先例）。payload_types 逐 kind 定型（13 种表示的必填键/类型/
  空值；非字面量委托=parent_struct 字段落定）。
- `closure_run.json`：schema=closure-run-v1；inputs 七件 SHA（总账五件+
  v8 atoms+冻结 zip；source_db 仅 provenance）；**双跑比较=稳定投影**：
  run 递归键序序列化后去除 inputs.source_db 的字节 + records/cards 全文件
  （records/cards 内禁 provenance 字段；run 其余部分仍禁环境字段）；
  request=精确请求集；counts 逐字段类型化、分开统计
  cards_closed/cards_gap_listed/cards_audit_failed。
- **退出码统一**：0=请求根卡全部 closed 且全域 unclaimed=0 且 base 全
  pass；1=存在 gap_listed 或 audit_failed；2=闸门/版本拒绝零产物。
  删除 v1「exit 0 与 closed 数解耦」表述（口径冲突）。
- 公共纪律：递归键序（禁构造序）、LF、精确类型（布尔非 0/1）、双跑
  逐字节、run 无环境字段。

## 七、独立核验与突变

verifier 零生产导入：①键守恒=「C 与 U 是 Ω 互斥分割，最终 |U|=0」
（非「267 与认领集互补」）；②逐记录回放源+目标身份；③保真核心判据
（同形错树/漏表达式/错绑定必须由它红，外层 SHA 不充数）；④独立折叠
重算逐卡 status（单卡隔离）。夹具 **27 项=6 正例+18 语义负例+2 结构
负例+1 重放负例**（fixtures-v3-draft：完整记录对象或显式声明形状；
负例=合法正控制+JSON 指针变更+具名判据拒收；FX16 反自引=关系字段
齐备的合法形状语义错件、FX17 身份错配继承完整正控制、FX21 八参完整
仅错位、**FX27=R_base 键冒充新认领**）。**自检器拆四件各 ≤200 行**：
fixtures_shape.py（形状+精确类型：必填字段/obligation 枚举/deps 必须
数组/载荷逐字段类型/artifact 枚举/identity hex64）+
fixtures_gates.py（**入口级通用闸门**，对每个对象强制：G1 守恒=认领
记录 id∈Ω\R_base+豁免注册表+claimed_keys 分区；G2 委托落地=父键∈Ω 且
为 O-REPR-STRUCT 且源 ptr 在 V2 解析为 Call/Invoke 且 slot_ptr 命名
真实 args/N 槽（/args/999 拒）；G3 边=与 roster 边表 from/to/ptr/kind
全字段一致）+ fixtures_criteria.py（轻量判据：反自引不变量/域闭包/
ABI/豁免前提/原始序列化逐字节=规范序列）+ fixtures_selfcheck.py
（**共同判定入口 evaluate()=闸门+判据唯一通道**，正控制与突变对象都
强制经它；主循环尾部断言 **gate_calls ≥ 2×checked**，接线丢失=红；
`--selftest` **12 探针**：五个入口级经 evaluate 复测（base 键认领/
伪造父键/args999 同步引用/E4 from/E4 kind，且断言闸门确被调用）+
形状三件+纯键序漂移+规范串正控制——全部检出）。当前 **checked=27/27
skipped=none failures=none gate_calls=54 exit 0**。锚点
由 generate_anchors.py 从冻结 zip+V2 span 机械生成（anchors.json，
span==行号实测对齐），原语目录行号不再手写。纪律沿用：红灯=语义断言失败、突变可复跑（定义+锚点落
review_outputs/closure-{commit}/）、快照 try/finally、双跑逐字节。
本轮仅 8 卡+四函数域，本机执行。

## 八、实施顺序（v2 收紧）

1. **本轮（v2.1）**：判据表+原语合同+字段契约+夹具四项口径送审复核
   （R/D 逐键清单已于 v2 复核通过，保持不动）。
2. 口径通过后：判据表/原语合同/字段契约/夹具冻结入
   `docs/wire/closure_contract/` → 记录构造放行，按 P1→P8 逐卡闭合
   （每卡交付逐实例闭合清单+域清单对账）。
3. CLI wire-closure+verifier 四件+突变 20+双跑逐字节。
4. 归档 review_outputs/closure-{commit}/，提交推送送独立复核。
5. 试点通过后另立扩池计划；评分接线继续后置。

| 文件 | 职责 | 行限 |
|---|---|---|
| wire/closure_inputs.py | Ω 键装载+守恒互斥分割断言 | ≤200 |
| wire/closure_structure.py / _identity.py / _deps.py / _declarations.py / _actions.py / _fidelity.py | 各表示构造 | 各≤200 |
| wire/closure_rules.py | 判据表+豁免+身份规则装载与逐实例裁决 | ≤200 |
| wire/closure_run.py | 装配+折叠+run+退出码 | ≤200 |
| cli_wire.py | wire-closure 入口 | ≤200 |
| docs/wire/verify_closure_rows.py / _replay.py / _fidelity.py / _independent.py | 守恒/回放/保真/独立折叠 | 各≤200 |
| wire/tests/test_closure_*.py | 夹具/负例/突变承重 | 各≤200 |
