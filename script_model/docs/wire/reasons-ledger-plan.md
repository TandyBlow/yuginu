# 下一阶段：REASON 性质账（源码参数证据层）

状态：本轮下发的下一阶段实施契约；按第六节推进。本轮仅完成计划、只读探测与
特殊观测的源码核对，生产开发尚未开始。基线HEAD=95e164d，step-3已关闭。

排期：先补REASON性质证据，再另立v8装配计划。族扩展、动作接线细分、评分消费侧
继续分阶段；本批不改旧atom_type/sub_type、位置旁路、S1–S4或v6/v7产物。

## 一、结论与证明边界

交付调用点实际reason槽的根节点三态，以及能够完整拆出的符号表达式结构。
这是源码传参证据；不输出is_cost/is_effect，不计算常量数值、位集合或实际动作性质。
handler阶段另作并列观察，不从cost/operation阶段补reason，不用reason改写阶段归属。

按零起始args槽声明：

| 族 | reason槽 | 冻结v7参数指针对照 |
|---|---:|---|
| DESTROY | 1 | v7未定义reason_expr；独立AST核对 |
| DRAW | 2 | reason_expr |
| LP_DAMAGE | 2 | reason_expr |
| LP_RECOVER | 2 | v7未定义reason_expr；独立AST核对 |
| SEARCH | 2 | 同path/site的SEND_TO_HAND.reason_expr |
| SEND_TO_GY | 1 | reason_expr |
| BANISH | 2 | reason_expr |
| SEND_TO_HAND | 2 | reason_expr |
| SEND_TO_DECK | 3 | reason_expr |

SPECIAL_SUMMON、SPECIAL_SUMMON_STEP、SPECIAL_SUMMON_COMPLETE没有本批reason维，
输出applicable=false；不从summon_type或额外实参猜reason。
SEARCH/SEND_TO_HAND仍保留两个记录键，记录级计数与去重指针数分开。

### 1. 根节点三态

reason固定为{value,ptr,lit}：
- const：实参根为ConstRef，name为非空字符串，value原样抄name，ptr为槽位指针。
- non_literal：存在实参且根非ConstRef，value=null，保留ptr；含Lit、Name、BinOp、
  Call、Invoke、FuncLit，不做绑定、别名或跨函数参数传播。
- missing：仅由idx>=len(args)决定，value=null、ptr=null。

显式Lit(nil)/Lit(0)均为non_literal；槽内原始null、标量、无标签/空标签映射、坏ConstRef
为结构错误。全部行先调用已关闭的actions.identity并传atom_type，校验RFC6901函数段、
词法function、本族Duel Call/Invoke及args列表；无维行也须通过调用身份闸。

### 2. 符号结构：完整分解才给terms，不做部分猜测

syntax固定为{form,terms,operators,why,opaque_at}。

| form | 条件 | terms/operators | why/opaque_at |
|---|---|---|---|
| const | 根为有效ConstRef | 一个{name,ptr}词项；operators=[] | null/null |
| composition | 根为BinOp，整树仅由ConstRef叶与+或\|构成 | 完整叶词项与{op,ptr}运算节点 | null/null |
| opaque | 不能按以上规则完整拆出 | 两个列表均为空 | 阻断原因与实际节点指针 |
| missing | reason缺参 | 两个列表均为空 | null/null |

terms按AST左→右叶序，operators按根→左→右前序；不是执行顺序。
保留重复名称、不同指针、原始运算符和树形位置，不做集合去重、排序归并、常量折叠。
加法不当作位或：REASON_COST+REASON_COST必须仍是两词项和一个+，不推出任何位成员。
ConstRef名不设REASON_前缀白名单；POS_FACEUP/SEQ_DECKSHUFFLE也照录。

Name即使名为REASON_COST也不当ConstRef；带数字叶的加法不拆；减法、乘法、位与、
bit.bor(...)、Call/Invoke返回值、闭包、表索引均不求值。常量藏在这些形态内部也不提升。
一旦任一分支阻断，整个syntax为opaque，清空临时terms/operators；reason根指针仍保留。
不进入闭包体，不做callee/helper展开。

why固定取首个AST前序阻断：non_const_leaf（Name/Lit/Field/DynIndex）、
unsupported_operator、call_or_invoke、closure、unsupported_node。
opaque_at必须是该reason表达式内实际阻断节点的指针，不能伪造到另一个调用。
判据实际读取的节点字段必须合法：ConstRef.name非空；BinOp有非空op与合法lhs/rhs节点。
支持的表达式读取中遇结构损坏须脚本级拒收，不用catch-all伪装opaque；opaque子树不继续解释。

## 二、已完成的只读探测与冻结基线

证据：[probe.py](../../../review_outputs/reasons-plan-review/probe.py)、
[probe.json](../../../review_outputs/reasons-plan-review/probe.json)。零生产导入，按冻结v7键
回查同版V2；JSON记录build hash、v7 SHA256、逐族全分布、样例及原Lua SHA核验片段。

- 全部23,162记录；九族适用16,472，三特召族不适用6,690。
- 适用记录根三态：const=15,531、non_literal=941、missing=0。
- syntax：const=15,531、composition=939、opaque=2、missing=0。
- 939个composition全为+；共1,172个运算节点，\|在池内为0，由夹具承重。
- 完整词项出现17,642次，去重(path,ptr)为14,641；reason根指针去重为13,471。
  SEARCH与SEND_TO_HAND的3,001条重叠解释记录数与物理指针数之差。
- v7旧参数指针可对照13,251记录（含SEARCH借同site基础记录）；DESTROY/LP_RECOVER
  合计3,221记录仅用独立AST槽位核对，不伪造不存在的v7字段。

| 族 | 行数 | const | composition | opaque | missing |
|---|---:|---:|---:|---:|---:|
| DESTROY | 2,938 | 2,876 | 62 | 0 | 0 |
| DRAW | 891 | 891 | 0 | 0 | 0 |
| LP_DAMAGE | 909 | 909 | 0 | 0 | 0 |
| LP_RECOVER | 283 | 283 | 0 | 0 | 0 |
| SEARCH | 3,001 | 3,001 | 0 | 0 | 0 |
| SEND_TO_GY | 2,543 | 1,889 | 654 | 0 | 0 |
| BANISH | 1,770 | 1,569 | 201 | 0 | 0 |
| SEND_TO_HAND | 3,183 | 3,183 | 0 | 0 | 0 |
| SEND_TO_DECK | 954 | 930 | 22 | 2 | 0 |

特殊观测已逐条定位原Lua，按记录6条、去重site为5：
- c71750854的两处Destroy第二实参为POS_FACEUP；
- c96113307同一SendtoHand第三实参为SEQ_DECKSHUFFLE，SEARCH/SEND_TO_HAND各计一行；
- utility.lua的PlaceCardsOnDeckTop/Bottom各一处reason形参Name，保持opaque。

前四条不是丢行/未知/改槽的理由，更不据此改脚本或判运行时非法；
记录数、去重调用位点数、词项出现数分别记账，不能混用。
Name形参不沿卡内/跨库调用链追实参。此阶段不重开共享语义规则。

## 三、产物与接口

目录：docs/wire/semantics-reasons/与semantics-reasons_repeat/，两件：

1. semantics-reasons.jsonl：固定字段{path,site,atom_type,function,applicable,reason,syntax}，
   23,162键与v7全等；适用行按第一节填充；不适用行reason=null、syntax=null。
   行按path→site→atom_type排序，词项和运算节点保持规定结构序。
2. semantics-reasons-coverage.json：schema_version=1、build_zip_hash、input_rows、rows、
   key_check、by_family、reasons、unique_reason_pointers、unique_term_pointers、errors。
   key_check含records/unique_path_site_atom/applicable/not_applicable；by_family计全部12族。
   reasons按九族列rows、root_states、syntax_forms、root_nodes、root_const_names、
   term_occurrences、operator_occurrences、opaque_why；状态/形式固定键含0，运算键固定+和\|。
   根节点类型账只计存在实参，missing不入root_nodes；所有成功账仅从已提交脚本折叠。

生产仅读DB，_records同链产生候选；可调用已闭合actions.identity，不改其行为。
不读v7/step-3旁路/本轮probe，不加载冻结常量值表；新判据不通过改旧DIMENSIONS来实现。
CLI为wire-reasons，透传db/out/expect-build-zip-hash；暂按全池交付。
逐脚本完整构建行与统计包后再提交；后续记录失败则该脚本零行、零成功统计，健康脚本继续。
退出码0/1/2沿用：成功／有脚本错误但交付健康部分／池级闸门拒绝零新产物。
coverage无时间字段，错误文本清洗环境路径；输入脚本包括库。

另外生成审查附件reason-phase-cross.json：按完整键联表冻结v7.semantics.phase与新syntax，
只报告交叉分布和上下文来源SHA，不进入生产两件产物。阶段未知仍未知；名称与阶段并存
不自动判冲突，不把operation默认成REASON_EFFECT，也不把cost默认成REASON_COST。

## 四、分层验收

L1结构与兼容：
- 键唯一且与v7全等；function/全部行调用身份一致；schema/状态/类型固定。
- reason.ptr、每个term.ptr/operator.ptr/opaque_at全量回查，验证节点类型、名字/运算符、
  所属reason子树、规定顺序；对照旧字段必须先存在再比较，缺参null不同于缺键。
- SEARCH与基础SEND_TO_HAND的reason及syntax逐字段一致，保留双记录并正确计重。
- 两件双跑+最终代码独立重建逐字节；禁止读取冻结旁路时producer仍成功。
  v6/v7、S1–S4及step-3冻结哈希保持，既有verifier复跑通过；311测试不回退。

L2判据与拒假：
- 独立verifier零生产导入，自行声明九族槽位与新三态/结构规则；可复用已关闭的独立
  identity/RFC工具，不复用生产reason分类器、分解器或统计函数，不修改旧核验器。
- 从冻结v7建键域，检查原始行数与唯一性；请求path必须存在，实际回查集等于完整请求集。
  schema、源库hash/build_complete/input_rows、零错误errors=[]及所有统计独立重算。
- const一词项无运算；composition每行terms数=operators数+1且均精确来自源树；
  opaque/missing均无词项/运算。sum(root_states)=sum(syntax_forms)=适用行数；
  non_literal=composition+opaque；root_nodes合计=const+non_literal。
- 小夹具核心不含全池常数；正常正例与双份同步篡改负例分开，必须命中专门判据。
- 夹具覆盖九槽、三态、未知前缀常量、重复词项、深嵌套/左右结合、混合+与\|、
  Name同名、Lit(0)/nil、+数字叶、-/*/&、bit.bor、Call/Invoke/闭包、损坏节点、
  无维族错误调用、RFC转义和只解一次。邻槽放不同值，避免错位突变无区分度。
- 坏脚本按path计卡内第二条记录注入；保首条成功与健康脚本继续，检验行/词项/运算/统计零残留。
- 突变锁槽位、名称推断、运算符改写/重复项去重、部分拆解冒充完整、指针他指、顺序丢失、
  opaque/missing丢行、无维身份绕过、提前提交/统计污染、元数据漏验与CLI断线。
  编译包括全部新改代码及测试；实际目标测试干净预跑、逐项快照恢复，区分语义失败与无关异常。

L2源码审阅：30个去重记录键，覆盖九适用族+三无维族、四个composition族、2个opaque库调用、
非REASON名的4记录/3site、嵌套结构和SEARCH同site双记录。可一条覆盖多层，词项逐个对原Lua。
池内missing/\|/重复词项等空层由夹具与突变承重并注明；不制造池内样本。

L3分布：同一冻结输入下逐族root/form/原名/词项/运算分布与probe.json逐键一致；
记录与去重指针分别闭合，17,642=15,531+939+1,172。阶段交叉表只报告，覆盖率不设收益门槛。

## 五、实现边界与文件预算

新增wire/reasons.py（槽位与结构判据）、wire/reasons_run.py（原子驱动及账目）；
必要时拆统计助手。CLI仅修改cli_phases/cli_wire装配；不改cli默认旧命令。
新增test_semantics_reasons*.py与verify_semantics_reasons*.py，可按职责拆分。
全部新增/改动Python文件≤200行；用助手拆分守行限，不拼接语句或借此搬动冻结判据。

## 六、执行与关闭顺序

1. 本轮探测基线已完成；先把本契约映射为行/schema与最小正反夹具，不动旧产物。
2. 实现判据与原子驱动，补独立核验核心及其自身负例，再做真实新旧CLI回归与逐面突变。
3. 全池双跑、独立重建、311项既有测试不回退、30条源码审阅与阶段交叉报告。
4. 按已验证范围提交推送，交付冻结哈希/负例清单/逐条审阅/重建命令，复核通过后关闭。

交付附件放review_outputs/reasons-{commit}/；计划与本轮只读探测未提交。
R阶段关闭后，再单独送审v8集成契约，不在本批给旧atoms或scorer增加字段。
