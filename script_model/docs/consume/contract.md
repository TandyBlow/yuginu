# ④ 消费契约草案

状态：已扩展 12 类 helper 入口及闭包工厂，C7 条件快照与 C8 循环已实现；
45 例消费测试通过，载入期 74 条结构装配、2 条 handler_scope（L11/L12 单独显式调用测试）。
另已接入 47 次列明运行时请求，六张样例的 11 个同版引擎场景对照通过；
范围与保留项见 [引擎验收](engine-acceptance.md)。不据此推导全池语义等价。
结果见 [report-run.md](report-run.md)、[report-76.tsv](report-76.tsv) 与
[完整派生轨迹](report-traces.jsonl)。结构模式仍将 AddCodeList 留待执行；live 模式执行真实引擎调用。
本目录不改变③.1的输入 JSON、转换器或台账。
③.1基线提交为 `684dbb0`；具体哈希及计数见 [baseline.json](baseline.json)。

## 1. 输入与完成标准

| 输入项 | 当前基线 | 消费要求 |
| --- | ---: | --- |
| card + lib | 13,224 | 读取 V2 JSON，保留 source、函数和节点定位 |
| lib_created_effect | 76 | 逐条保留并追踪 helper 装配，不把找到定义视为已经解析语义 |
| rt_det | 287,847 | 原输入中 rt_det 为真的 JSON 节点出现次数；维持③计数口径 |
| clone | clone_of + 增量 attrs | 克隆发生时取源绑定和属性快照，再应用自身增量 |
| unresolved_register | 0 | 当前池输入闸门；消费者仍须支持不透明注册节点 |

进入消费前核对 `build_complete=1`、zip 哈希、各 LibRef 哈希、format_version=2.0，
并核对当前池计数与基线。错配停止该次验收，不使用旧 `v2.hpc.sqlite3` 替代新库。
`engine_env.libs` 是出处清单，排序不表示加载顺序；aux 与 Auxiliary 的别名关系
来自本版 utility.lua 的 `aux=Auxiliary`。不能按清单排序执行库的初始化语句。

验收分为结构消费、运行时适配、同版引擎对照三个层次，分别报告结果。
结构样例或确定性适配器通过，不等于同版引擎行为已经验证；原格式规格要求的
六张样例读取 V2 执行并对照同版引擎的受控场景结果，见独立引擎报告；尚未穷举行为路径。

## 2. 执行入口与结果

消费者读取 `functions`/`top_body` 中的 V2 步骤，不重新解析 Lua 源码补建漏失效果。
按实际执行路径处理局部声明、赋值、作用域、调用与返回；`initial_effect` 是函数体，
不能当成顶层 chunk。其余 handler 仅在被调用时进入，不能按声明顺序提前执行。
循环中的同一创建点每次执行产生独立实例。

`effects` 是创建点、增量动作、注册及诊断的索引；函数步骤是执行顺序的依据。
同一次 Set*/RegisterEffect 在步骤和效果记录中出现两处，也只执行一次。
`handlers`、`labels`、`label_object`、`view`、`op_info` 是索引或派生视图，
不得再次当成独立写操作执行。仅对 `attrs` 按最终列表做扁平合并不能满足快照语义。

每个结果至少能回溯 `(script path, function, node_id/JSON 路径, span)`，记录：

- 已创建效果实例、其源绑定/克隆时点、快照和自身动作；注册与创建分开。
- 有序事件：创建、Set*、克隆、注册、helper 调用及其额外副作用。
- 运行时需求：节点位置、参数、求值上下文；无适配值时保留待求值表达式。
- 未完成项：原 `unexplained.code`、原因及依赖出处；不能把未知默认成空属性或成功。

派生结果与原始 JSON 分离。消费解析成功不改写③的 status/unexplained_ids，
也不把新展开的库表达式计入原输入的 rt_det 总数。

## 3. clone 的创建时快照

到达克隆步骤时，在当前执行环境解析 `clone_of` 源表达式，锁定当时的效果实例，
取得当时已生效的属性状态，再按后续执行顺序应用 clone 自身增量。
不能把源名字当成始终指向同一个 node_id，也不能等源最终装配完后再复制全部 attrs。

- 源变量后续重绑定不改变已有 clone 的来源；别名解析到当时同一效果实例。
- 源效果后续 Set* 不影响已有 clone；clone 自身 Set* 同样不回写源或兄弟 clone。
- 链式 clone 逐次取快照，包含中间 clone 在下一次克隆前已生效的增量。
- `source:Clone()` 与 `Effect.Clone(source)` 采用同一规则；Assign 写回已有绑定。
- handlers 等继承有效属性状态后再派生，不能因 clone 自身 handlers 为空就丢掉继承槽位。
- 属性槽位里的卡、Group、Effect 等引用保持指向对象的身份；快照不表示递归冻结整个决斗世界。
  例如源后来 SetLabelObject(other) 不改变 clone 复制的引用槽位，原被引用对象本身仍可能变化。

分支条件、循环或源表达式不能求值时，保留有路径条件的待解析快照；不把不同路径
简单按源码行号拼接成确定状态。若输入本身缺少本应存在的效果创建记录，报告输入缺口，
不放宽 `_route`，也不从原 Lua 补造一个“已解析”效果。

`clone_of` 仍为源表达式，原 attrs 仍只存增量；快照属于④派生结果，不回填③记录。

C7 的未知条件在主轨迹上停止并标记 pending；独立重放候选路径形成带条件的快照，
不把候选视为已确定路径。候选事件与实例放在 alternatives，独立于主轨迹和 rt_det 基线。
最多推导 16 次候选；到限保留 pending 和 path_limit_reached。循环每轮新建局部作用域，
支持数值 for、确定表的 ipairs、while/repeat、break/return；未知数值边界或迭代器不猜值。
空循环也消耗步数预算；goto 仍为 unsupported。

## 4. 76条库效果的范围

逐条输入见 [lib-created-effects.tsv](lib-created-effects.tsv)：76个 `(path,node_id)`
与③新台账一一对应。列中包含所属函数、创建行、helper、定义位置/哈希、包装调用链、
直接 Auxiliary 依赖、参数字段引用及完整参数 JSON；`resolution_status=located_not_executed`。
定义与直接依赖已定位；尚未执行库函数，也未证明所有传递依赖和引擎行为都已覆盖。

下表行号为同包原始库文件的逻辑行号。参数值、缺省参数和卡内回调不能仅凭 helper 名推断。

| helper（aux.） | 条数 | 定义 | scope_profile：可解析结构与运行时边界 |
| --- | ---: | --- | --- |
| AddThisCardInGraveAlreadyCheck | 37 | utility:1499 | grave_check：返回 e1 的 Type/Code/Condition 与注册；Condition 执行时读 re、LabelObject，可能再创建/克隆效果，须运行时适配 |
| AddRitualProcGreater2 | 14 | procedure:1931 → Ultimate:1747 | ritual：包装参数、Greater、Card.GetLevel、默认位置与 pause；Target/Operation 闭包及筛选/召唤过程延后 |
| AddRitualProcEqual2 | 6 | procedure:1919 → Ultimate:1747 | ritual：同上，Equal、Card.GetLevel |
| AddRitualProcEqualCode | 1 | procedure:1914 → Equal:1911 → Ultimate:1747 | ritual：保留 AddCodeList、IsCode 筛选闭包及 Card.GetOriginalLevel，不能与 Equal2 混为一类 |
| AddRitualProcGreater2Code2 | 1 | procedure:1938 → Greater2:1931 → Ultimate:1747 | ritual：双 code 的 AddCodeList/筛选闭包，保留 Greater2 的参数含义 |
| AddUrsarcticSpSummonEffect | 6 | utility:938 | ursarctic：静态槽位、四个 handler 引用、注册；cost/target/operation 的决斗状态延后 |
| AddDrytronSpSummonEffect | 5 | utility:999 | drytron：静态槽位、携带 func 的 Operation 闭包、注册；另保留 AddCustomActivityCounter 副作用 |
| EnableNeosReturn | 2 | utility:222 | neos：创建 e1，克隆并注册 e2，返回 e1,e2；只取首返回值也不能丢 e2 或把 e2 的改动回写 e1 |
| AddLinkProcedure | 1 | procedure:2125 | link：当前实例 min=max=1，无需执行 c:GetLink 的缺省分支；三个闭包及材料选择/释放等运行时操作延后 |
| AddEquipSpellEffect | 1 | utility:1834 | equip：解析当前参数和缺省 pause/skip_target，返回 e1；仍保留另建并注册的 e2 装备限制效果 |
| BecomeOriginalCode | 1 | utility:1949 | original_code：静态 Type/Code/Property/Reset 与注册；Value 来自 tc:GetOriginalCodeRule()，保持运行时表达式 |
| EnableChangeCode | 1 | utility:433 | change_code：当前实例显式 LOCATION_MZONE，可确定最终 Range；保留 AddCodeList 及源码中实际发生的 GetOriginalType 读取 |

helper 扩展须将实参与形参绑定，闭包保留其捕获环境；命名 handler 保留同版函数引用。
不能把返回闭包当成当场执行 callback，也不能只实例化首个返回效果而忽略其余副作用。
helper 内创建的实例使用调用位置与调用实例标识区分，不与卡内同名 e1 冲突。

当前 12 类入口与所需闭包工厂均执行同版 V2 函数体。在无 adapter 的结构模式中，AddCodeList 的 IsStatus 分支
依赖引擎状态，完整调用连同定义哈希/位置与实参作为 side_effect_pending 保存；不执行
其条件写入，也不假定复制状态为 false。Drytron 的 AddCustomActivityCounter 等调用
作为 runtime_pending 保存。结构装配完成并不表示这些副作用已在引擎落地。
76 个创建点以外的卡内未支持 helper 同样出现在报告与轨迹，不宣称整卡已完全消费。

可解析范围是“装配结构、引用、参数传递及有条件的动作”，不是“76条都能静态求出最终行为”。
任何未实现 helper 或未知状态，均保留带依赖的未完成项；找到了12个定义不能将76条直接清零。

## 5. rt_det 与不透明注册

287,847按③ `_count_rt` 的 JSON 出现次数计，包含原步骤和派生索引的重复表达式位置。
不去重、不重跑分类、不把 clone 继承或 helper 展开出的节点累计到这个基线数字。
实际调用次数、原输入标记数、派生表达式数分别记录，不能混用。

每次执行运行时节点都带调用环境交给适配器；相同源码节点在不同调用/状态下不共享旧值。
适配器缺失时生成显式待求值节点；作为分支条件时阻止伪造确定路径，不能默认为 false/0/nil。
未标 rt_det 的动作也可能需要引擎适配，不能把“未标”当成“可无副作用地常量求值”。

当前池输入必须满足 unresolved_register=0。合成样例允许大于0，用于验证向前兼容：
保留原代码、实参表达式、via、target 和 span；不挂到最近创建的效果，不静默丢弃。
“输入残余动态为0”与“消费实现尚不支持某节点”是两类诊断，不能相互冲抵。

## 6. 实现前验收样例与最小闭环

样例与判据见 [acceptance.md](acceptance.md)。已完成直线装配、12 类 helper 的结构层、
条件候选快照和有界控制流扩展；76 行恰各一次，逐入口计数与 baseline 精确对表。
载入期保留 2 个 handler_scope，显式调用测试只验证其 helper 创建表达式，不声称完整 handler
或运行时上下文已验证。新增 live 适配与 V2 原生编译后端已完成列明请求和六卡受控场景，
不改变该结构报告的状态口径；未完成的清单外 helper 与原生动作见 [引擎验收](engine-acceptance.md)。
