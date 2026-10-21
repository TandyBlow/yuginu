# AtomEffect V2 格式规范（②交付：版本 2.0）

> 依据：V2 定稿规格（一轮十二条+二轮九项+三轮修正）与①全量清点缺口表。
> 本文是含义层的唯一权威描述；配套交付：`script_model/format/`（dataclass+JSON Schema+
> 校验器）与 `script_model/docs/format/samples/`（固定样例 6 张，含原始 .lua）。
> ②评审修正（2026-10-18 二轮）：round-trip 措辞由"逐字节"更正为「结构等价+键序
> 稳定」；新增样例 c49721684 落实 GetID/注入全局/立即调用/真多重绑定；
> c3280747 误合并的两条赋值已拆分；checker 升级为十道（schema-first）。

## 0. 定位与分层

- **脚本主源**：MDPro3 `script.zip`（13,221 卡片脚本 + constant/utility/procedure 三公共库）是
  效果含义的唯一权威；文本降级为校验源。
- **含义层与评分层分离**：V2 记录脚本表达的语义（处理函数、步骤、引用、状态），
  **不含任何评分参数**（权重/档位/原子基值属评分层，⑤ 接线）。
- **处理函数优先**：先存全部实际注册的处理函数（含 SetValue/SetLabel 接收函数）；
  四阶段（发动检查/代价/对象/结算）只是发动型效果的一个**视图**（PhasesView），
  不是第二份存储；召唤手续与持续适用用各自结构表达。
- **脚本原生语义保留**：SetCategory/SetOperationInfo 等引擎接口调用按原样进入含义层
  （灰流丽经 IsHasCategory 查所响应效果的依据）；移出的仅是 Yuginu 评分 category。

## 1. 顶层结构（CardScript）

一张卡/一件公共库 = 一个 CardScript JSON：

| 字段 | 类型 | 说明 |
|---|---|---|
| node | 常量 "CardScript" | 节点标签（所有对象带 `node`=类名） |
| format_version | const "2.0" | 必填，格式头（schema 层面即 const，别值拒绝） |
| card_id | int | 与 cards.cdb `datas.id` 同 id 空间 |
| kind | card/lib | 公共库 utility/procedure 同一结构 |
| source | SourceRef | zip 内路径 + 文件 SHA-256 + zip SHA-256（构建一致性锚，checker 复核） |
| engine_env | EngineEnv | 引擎环境假设（§8.4）；namespaces/injected_globals 记**本脚本实际引用**者 |
| top_body | Block | 脚本顶层语句（如 `local s,id=GetID()` 绑定；无则省略） |
| functions | {名: FunctionDef} | 脚本全部命名函数，处理函数体的唯一存储 |
| effects | [EffectRecord] | 全部实际注册的效果（origin 与①lifecycle 同口径） |
| shared_slots | [SharedSlot] | 共享变量台账（含 aux 槽与未解析写者降级） |
| status | complete/partial | **必填**；存在 UNEXPLAINED 节点（含 SharedSlot.unresolved_writer）⇔ partial |
| unexplained_ids | [str] | **必填**；UNEXPLAINED 节点引用键汇总，checker 校验集合相等 |

## 2. 节点身份与溯源

- **node 标签**：每个 JSON 对象首键 `node`=节点类名；dataclass ⇄ JSON 一一对应
  （`from_dict`/`to_dict` 结构等价 round-trip + 键序稳定，checker 强制）。
- **稳定引用键**：
  - 函数：`fn/<dotted 名>`（如 `fn/c2139640.target`）；
  - 效果：创建处局部变量名；非 `initial_effect` 作用域创建的加 `@<函数名>`
    （如 `e1@desop`）；
  - 步骤级引用（SharedSlot writers/readers 等）：`<函数名>@<行号>`，只可指向
    带 span 的语句；同行多语句追加 `#2` 起递增，n 不得超该行**已登记语句数**
    （③转换器生成时全部语句带 span）；跨脚本引用加 `ext:<文件>@<符号>` 前缀；
  - 共享槽：`slot/<name>`（UNEXPLAINED 汇总时的引用键）。
- **键序约定**：对象键按 dataclass 声明序（node、基类字段 span/unexplained/
  rt_det、业务字段）；值等于默认值的可选键必须省略——checker 强制（schema 之外
  加键序约束，键序打乱即 FAIL）。
- **source_span**：所有节点可带 `span`（源码起始行，1 基，与①明细同一行号源）。
- **UNEXPLAINED 的可定位约束**（三审补）：除 EffectRecord（node_id）与
  SharedSlot（slot/<名>）外，携带 unexplained 的节点必须带 span——`<函数>@None`
  无定位意义，checker 记 FAIL；官方序列化中 key 省略即"取默认值"。
- **未知两分**（评审定稿口径）：
  - `rt_det: true` = **RUNTIME_DETERMINED**：运行时求值但计算方式完整保存
    （玩家选择/随机/引擎状态），**不计未解释**；
  - `unexplained: {code, detail}` = **UNEXPLAINED**：附失败原因，计入未完成，
    逐节点标记并由卡级 status/unexplained_ids 汇总。
- **不合并同字段动作**：同字段多次 Set* 按源码序全部保留（后写覆盖是引擎行为，
  动作史不抹）；未知数量不默认 1（OpInfo.count 缺席=未静态可知）。

## 3. 表达式语言（expr）

| 节点 | 字段 | 覆盖的 Lua 形态 |
|---|---|---|
| Lit | value | 字面量（含 nil；十六进制按 Lua 语义转十进制，如 0xaf→175） |
| ConstRef | name | 引擎/库常量**符号名**（CATEGORY_DESTROY 等；不写死数值，§9） |
| Name | id | 标识符，允许点路径（`Card.GetLevel`、`aux.Stringid`） |
| Field | obj, name | 字段访问 `obj.name`（含 `tc.mat_filter` 动态字段） |
| DynIndex | obj, key | 动态索引 `obj[expr]` |
| Invoke | obj, method, args | 方法调用 `obj:method(args)` |
| Call | callee, args | 函数调用；**callee 是任意表达式**（§8 动态分派裁决） |
| Paren | expr | `(exp)` 单值调整——多值规则 ②（样例 ◆，③转换即得） |
| FuncLit | params, body, varargs | 匿名函数（内联处理函数） |
| BinOp | op, lhs, rhs | 二元运算（左结合展开） |
| UnOp | op, operand | 一元运算（not/-/#） |
| Vararg | — | 表达式位置的 `...` |
| TableLit | entries | 表构造器 `{}`，**源序保真**（多值规则 ③） |
| TableEntry | key, value | TableLit 字段：**key 缺席**（canonical 序列化省略默认 None）是数组部 `exp`，否则 `[k]=exp`/`name=exp`——③勿写字面 `"key": null` |

约定：`Duel.X(...)` = Call(Field(Name Duel, X), args)；`g:GetFirst()` =
Invoke。**多值调整三规则**（Lua 手册 §3.4.9/3.4.6，二轮评审补表达）：

1. Call/Invoke **实参列表末位**表达式展开多值，其余位置单值截断——`f(g())`
   多值、`f(h(), g())` 仅 g 展开；实参位置的 `table.unpack(t)`/`select(...)`
   即此规则；
2. **Paren**=`(exp)` 单值调整——`f((g()))` 以 Paren 包裹与 `f(g())` 区分；
   Paren 作 callee 时静态性随内层表达式（`(f)(x)` 视为静态，不强制 rt_det）；
3. TableLit **entries 源序**：末位 entry 且 key 为空（数组部形式）时其 value
   展开，否则截断——`{a=1, g()}` 展开、`{g(), a=1}` 截断。
   ReturnStep.values 末位同理展开。

处理函数引用作实参/返回值是 function 引用值（样例 D 的 `Card.GetLevel`
实参）。

## 4. 步骤与控制流（steps）

容器唯一：**Block**（body 有序步骤列表，顺序=执行序）。

| 节点 | 语义 |
|---|---|
| CallStep | 求值并丢弃结果 |
| LocalAssign / Assign | 局部声明 / 赋值；**多目标多值保序**（多重赋值不拆分——Lua 同时求值语义） |
| IfStep | branches = if/elseif/else 分支链（与①作用域机同口径：elseif 是链上后续分支）；orelse=else 块；**分支显式** |
| WhileStep / RepeatStep | while 先测后行；repeat **先行后测**（until 语义保真） |
| ForNumStep / ForInStep | 数值/泛型 for；循环变量是块内遮蔽（同①作用域机） |
| DoStep | 纯作用域块 |
| BreakStep / ReturnStep | break；return 多返回值保序 |
| GotoStep / LabelStep | `goto name` / `::name::`（§8.1 裁决） |
| LocalFuncDef | `local function` 糖（=LocalAssign+FuncLit） |

**能区分的能力**（定稿要求逐条可满足）：抽后弃 vs 弃后抽=步骤顺序；分支提前终止
=ReturnStep/BreakStep 位置；提前返回=ReturnStep 在块中任意深度。

## 5. 处理函数与效果记录（effect）

- **FunctionDef**（functions 表）：params/varargs/body/role；处理函数（condition/
  cost/target/operation/value/procedure…）与辅助函数（filter 等）同表存储，
  处理函数由 EffectRecord.handlers 按角色引用（`fn/` 键）。
- **EffectRecord**：
  - `origin`：create / global_effect / clone（与①lifecycle 调用位置单口径一致，
    不重复相加）；clone 带 `clone_of`（:Clone 方法与 Effect.Clone 静态都计，
    源须解析为已绑定效果记录）；`clone_of` 保存源表达式，`attrs` 仅存 clone 后
    的增量 Set*，handlers/labels/view 也仅由增量派生。消费者按克隆发生时的
    源绑定及属性状态，沿 clone_of 解析继承快照后再应用自身增量；源变量后续
    重绑定或源效果后续 Set* 均不改变已有 clone，链式 clone 也逐次取快照。
    clone_of 保持源表达式形态，不是已展开的源属性副本；
  - `creation`：CreateEffect 调用表达式；`register`：[RegEntry]（via 枚举
    c:RegisterEffect / tc:RegisterEffect / Duel.RegisterEffect / other + 目标表达式
    ——效果授予（tc）与玩家字段效果（Duel）由此区分）；
  - `attrs`：**全部 Set\* 调用按源码序**入 AttrAction{set, args}（保真不合并）；
    SetDescription 的 aux.Stringid 调用、SetReset 的常量和式均按表达式记录；
  - `handlers`：{角色: `fn/…`}；`view`：PhasesView（发动型专用，四槽位引用，
    缺席槽位=该效果未设）；
  - `op_info`：SetOperationInfo 逐调用 OpInfo（args 保真 + categories/count/target/
    locations 提取列；count 缺席=未静态可知，不默认 1）；
  - `labels`/`label_object`：从 attrs 提升的标签便捷视图（§7.2）；
    **动态** SetLabel/SetLabelObject 调用保留在处理函数步骤里（样例 E），不提升。
- **chk 两分支**：`if chk==0 then return 可行性 end` 守卫保留为普通 IfStep
  （chk0_if 全池 21,237 处）；含义解读（chk=0 查可行性 / chk≠0 实际执行）写入
  处理函数 role 描述与③转换规则，不做结构拆分。
- **召唤手续/持续适用**：CompleteProcedure/Ritual/Fusion 流程就是 activate 步骤块
  中的普通步骤（样例 D）；持续型 FIELD/SINGLE 效果无 PhasesView，靠 attrs
  （SetType/SetRange/SetTargetRange/SetCode/SetValue）+ value 处理函数表达
  （样例 E e2）。

## 6. 状态与引用模型（refs）

**不预设有效期**：引用分开记录三点——指向什么、关联是否有效、什么事件改变或清除。

| 节点 | 用途 |
|---|---|
| RefNode | 引用槽：ref_kind（player/card/group/effect/function/chain_param/unknown）+ points_to + assoc_checks + cleared_by。cleared_by 空=**未记录**，非"永不失效"；逐条依同版引擎确认后补 |
| AssocCheck | 关联有效性检查（IsRelateToEffect/IsRelateToChain/IsHasCategory…，against=对照节点） |
| ChainParam | 链上参数槽（target_player/target_param/ev/ep/custom；written_by/read_by 步骤引用）——SetTargetPlayer/Param 写、GetChainInfo 读 |
| LabelAction | 效果标签动作（target=self/label_object；数值=value，对象=obj_ref），有序不合并 |
| OpInfo | 见 §5 |
| SharedSlot | 共享变量（§7.3） |

术语：引用类型中的卡片集合一律写 **Group**（`Duel.GetMatchingGroup` 等），
不与牌库（Deck）混淆。

## 7. 状态读写与共享

1. **卡组/字段读写**：Duel.* 调用即状态操作；逐操作的读/写/清除语义在③按
   引擎对照填充（格式提供位置：调用节点 + RefNode.cleared_by）。
2. **Effect 标签**（SetLabel/GetLabel 数值标签，全池 5,402）：创建期 SetLabel 入
   attrs（提升视图 labels）；运行期读写保留在步骤（样例 E：e1.target 写、
   e2.value 读——跨处理函数经标签传值完整可见）。
3. **共享变量与 aux 槽**（缺口表「aux 跨脚本依赖」裁决）：
   - SharedSlot{scope: aux/script/global}登记跨函数/跨脚本共享的槽位；
   - `aux.FCheckAdditional` 类协议槽：公共库声明为 nil 的运行时注入点（①口径
     lib_nil_field，未解析 17 条）；**降级表达**=declared 记协议、writers 记
     本卡写入步骤（有则记）、readers 用 `ext:` 前缀记跨脚本读者、静态不可知的
     写者记 unresolved_writer（Unexplained）——不拿任意 ProjectIgnis 版本充数；
   - 样例 D 演示 `aux.GCheckAdditional`：本卡 activate@43 写入闭包、用毕清空、
     procedure.lua 的 aux.RitualCheck 跨脚本读取。

## 8. ①缺口表逐项落实

①-4 缺口表每行在 V2 的表达方式（状态：✅=样例已含；◆=节点已定义，样例未含，
③转换即得）：

| 缺口表行（全池次数） | V2 表达 | 样例 |
|---|---|---|
| repeat…until（13） | RepeatStep（先行后测） | ◆ |
| while/for 含 for-in（1467） | WhileStep/ForNumStep/ForInStep | ✅ C（ForNum） |
| **goto（82）** | GotoStep/LabelStep，§8.1 | ✅ D |
| **Lua Label（58）** | 同上 | ✅ D |
| break（49） | BreakStep | ◆ |
| 多返回值（67） | ReturnStep.values/多目标绑定+尾参展开语义 | ✅ C（table.unpack）/F（多目标绑定） |
| 多重赋值（3343） | Assign 多目标多值保序 | ✅ F（`local s,id,o=GetID()`） |
| 变参（119） | FuncLit.varargs + Vararg | ◆ |
| 匿名函数（125） | FuncLit 内联处理函数 | ◆ |
| **pcall（0）** | 不设专用节点：pcall 即普通 Call（callee=Name "pcall"），返回 (ok,result\|err) 按多值绑定处理；全池 0 次，③遇实例再评估升级 | — |
| **动态分派 <complex>（268）** | §8.2 | ✅ F（`aux.NecroValleyFilter()(c)`） |
| Effect.GlobalEffect（4） | origin=global_effect（调用位置单口径） | ◆ |
| 效果复制（3175） | origin=clone+clone_of（:Clone 别名入效果变量集，①v2 已修） | ◆ |
| GetChainInfo（2342） | ChainParam 槽 | ◆ |
| SetTargetPlayer/Param（1904） | ChainParam 槽 | ◆ |
| SetLabel/GetLabel（5402） | attrs+labels 提升视图+步骤动态读写 | ✅ E |
| **SetLabelObject/GetLabelObject（4610）** | §8.3 | ✅ E |
| GetFirstTarget（5128） | 多返回值绑定（rt_det）+ RefNode.assoc_checks 提升视图 | ✅ B（绑定）/◆（提升视图） |
| IsRelateToEffect（10156） | 步骤保留为普通 Invoke（✅ B/F 均）；AssocCheck 为提升视图 | ◆（提升视图，against 解析有 checker） |
| SetOperationInfo（16666） | OpInfo 保真 | ✅ A/B/C/D/F |
| SetValue 实参形态（②按实测桶更正） | attrs 实参表达式 | ✅ B/E（ConstRef）、E（函数引用） |
| **引擎注入全局（self_code/self_table）** | §8.4 | ✅ F（injected_globals 落实） |
| **aux 跨脚本依赖** | §7.3 降级表达 | ✅ D |

> 初版覆盖表两处更正（②评审）：`<complex>` 原标 ✅D 不成立（D 中
> NecroValleyFilter 系作实参非立即调用）；多重赋值原标 ✅C 不成立（c3280747
> 第 23 行是两条独立赋值，初版误合并——已拆分，样例 C 该行改 ◆ 由 F 补位）。

### 8.1 goto/Label（MISS 两项的裁决：定义，不证伪）

全池 82 处 goto、58 处落点标签，逐点核对：目标标签名分布 cancel×68、rcancel×4、
cancel1/2×2、SynMixTargetSelectCancel×4、SynMixTargetSelectStart×3、
RitualUltimateSelectStart×1；仅 4 处前向跳转（Start 系）。**全部出现在玩家多段
选择流程**（仪式/融合/同调召唤模板）：选材失败 `goto cancel` 跳回标签重选。
逐点普查随提交落库：`docs/format/goto-census.tsv`（140 行：path/line/kind/label/
forward，由①明细 5-detail.tsv.gz 的 Goto/Label 行 + zip 原文可复现）。
V2 以 GotoStep/LabelStep 原样保留跳转结构（目标=同函数作用域同名标签，
checker 强制可解析），语义注记为选才重试/分流控制；不做结构化改写（证据不完备
前不猜控制流等价形式）。

### 8.2 动态分派 <complex>（TBD 裁决）

①口径 `<complex>`=callee 静态不可 dotted（268 处），主流为高阶库函数立即调用
惯用法：`aux.NecroValleyFilter()(tc)`（过滤器工厂返回函数即调）。V2 表达边界：
Call.callee 是**任意表达式**（静态结构完整保留），调用目标绑定属运行时，按
rt_det 记——静态结构可见、目标解析归运行时，两头都不丢失。样例 F 的 tdop
即真实立即调用（`aux.NecroValleyFilter()(c)`，callee 本身是 Call，外层 Call
按裁决记 `rt_det: true`；checker 强制非 Name/Field callee 必须 rt_det）。

### 8.3 SetLabelObject/GetLabelObject（TBD 裁决）

标签对象=效果记录上的**引用槽**：创建期 SetLabelObject 入 attrs 并提升到
`label_object`（RefNode，ref_kind=effect/card/group 按指向）与 `labels`
（LabelAction.target=label_object）；运行期 GetLabelObject():SetLabel(...) 链
保留为步骤（样例 E：e1 挂 e2，target 处理函数经标签对象写 e2 的数值标签，
e2.value 处理函数读取——效果间经标签对象传值的完整链路）。

### 8.4 引擎注入全局（TBD 裁决）

清点更正：**GetID 不是引擎注入**，是 utility.lua:8 的库函数（函数体引用引擎注入
的 `self_code`/`self_table`）。V2 的引擎环境假设=engine_env：

- namespaces：本脚本实际引用的引擎/基础命名空间（Duel/Effect/Group/Card，+Lua
  基础库 table/math/string 与 utility 补丁的 bit）；
- injected_globals：本脚本实际引用的注入全局——引擎向每脚本提供 `self_code`
  （卡密）与 `self_table`（脚本表 cXXXXXXXX），卡片脚本硬编码的 `c11398951.*`
  前缀即 self_table 的字面展开，现代格式 `local s,id=GetID()` 的 `s` 同理
  （样例 F：injected_globals=[self_table, self_code]）；未引用则为空；
- constants_policy：常量一律 ConstRef 符号名，**取值由引擎注入，依赖确认后解析**
  （④/⑤对照同版引擎核实），含义层不写死数值；注入派生值（id/o 等）记 rt_det；
- libs：constant/procedure/utility 三库的 SHA-256（运行时加载出处清单+
  哈希，构建序 constant/procedure/utility；出处清单语义非依赖图——三库无
  命名空间互引，裁决见 docs/convert/spec.md；align 与 build 同集同序）；
- 库 helper 创建的效果（如 aux.AddRitualProcGreater2 装配仪式手续槽位）静态
  不可见：效果记录照常入库，handlers 留空并附 UNEXPLAINED（code=
  lib_created_effect，样例 F 的 e1，status=partial）——依赖确认后解除。

## 9. 验收三层与样例索引

- **语法读取**：JSON Schema（draft 2020-12）+ round-trip——`python -m
  script_model.format.check` **十道检查**全过，负例与序列化约定固化为
  `python -m unittest discover -s script_model/format/tests`（或
  `python -m unittest script_model.format.tests`，29 例=负例 9+结构 12+约定 8）：样例清单与 .lua SHA/zip SHA、
  schema-first 校验、落盘防漂移（含字段缺显式记号即报错）、round-trip 结构等价
  **与键序稳定**（canonical 逐键一致，非字节比较）、类型树、goto 同作用域可解析、
  引用解析（fn/ 步骤引用 fn@行号、AssocCheck.against）、view↔handlers 一致、
  UNEXPLAINED 集合一致（含 unresolved_writer）、状态一致。反例批测（评审 13 例）
  全部 FAIL-DETECTED，转换崩溃汇总为 FAIL 不抛 traceback。
- **含义转换**：固定样例按结构类型挑（定稿要求：灵摆/重复动作/跨函数传值齐），
  ④ 以样例验证器读取 V2 对照同版引擎执行（读取 V2 执行才算数，人工对照只计
  人工核对）。
- **评分支持**：⑤ 评分迁移；V2 不含评分参数。

| 样例 | 卡 | 结构类型覆盖 |
|---|---|---|
| c2139640.json | あまびえさん | 基本发动型四槽位、chk 分支、双玩家结算、OpInfo |
| c41546.json | DD魔導賢者トーマス | **灵摆**（lib 协助）、卡对象指定+chkc 复核+目标关联检查、效果授予（tc/RegisterEffect×2）、玩家字段效果、CountLimit |
| c3280747.json | 第六感 | **重复动作**（Fornum 循环+动态索引）、表构造器、分支 or、骰子 rt_det |
| c11398951.json | 機械天使の絶対儀式 | **goto 重试**、aux 共享槽写入、仪式手续（CompleteProcedure）、BreakEffect、方法链、函数引用实参、高阶库实参 |
| c74701381.json | DNA改造手術 | **标签对象**（效果→效果引用）、**跨处理函数经标签传值**、持续型 FIELD、SetValue 处理函数、AnnounceRace rt_det |
| c49721684.json | 巳剣之神鏡 | **GetID 注入链**（top_body 多目标绑定 s/id/o）、**立即调用**（NecroValleyFilter()(c)）、IsRelateToChain、注入派生值 rt_det、库 helper 创建效果（UNEXPLAINED 示范）、Trigger_O 事件效果 |

未入样的结构（RepeatStep/BreakStep/Vararg/匿名函数/ChainParam/Clone/
GlobalEffect）节点均已定义且有 schema 约束，③全量转换时按缺口表口径落位。

## 10. 工具链

- `python -m script_model.format.gen_schema > schema/atom_effect_v2.schema.json`
  ——由 dataclass 模型生成 JSON Schema（落盘文件受防漂移检查约束；字段缺显式
  SCHEMA 记号直接生成报错，杜绝静默 any）；
- `python -m script_model.format.check` ——六张样例十道检查；
- 依赖：luaparser（①同版 4.2.0，本阶段不解析）+ jsonschema（本地校验工具，
  非转换运行时依赖）。
