# v8 集成——装配契约与实施计划（送审稿）

状态：待审，批准后再实施。基线 HEAD=`95024c6`；REASON 已按
[关闭记录](reasons-ledger-closeout.md)以 `8e8452f` / `95024c6` 正式关闭，
step-3 按 `95e164d` 关闭。本轮仅新增计划和只读探测附件，未提交，生产代码未改。
2026-10-26 按首轮复核补明四处措辞：①尾键序列化同 `_dump` 参数（§二.1）、
②parameters_summary 写出键序（§二）、③status=error 实现机制（§三）、
④入库/留本地边界（§六.5）；另加 `fields` 非键清单注记（§二.4）。
二轮复核整改：②键序改为递归排序、族/维层禁按构造序（§二）；
④锚定改为核验器内嵌清单+`--frozen-manifest` 覆盖，并明示系新增做法（§六.5）。
计划已批准。

交付（2026-10-26）：按本计划完成实施与全部验收。全池双跑四件确定性产物
逐字节（23,162 行、exit 0），atoms 全件 SHA=开工前只读投影锚
`00d208…bed6`；主核验（字节前缀/联表投影/冻结兼容/run 契约+38 件清单
漂移闸）、摘要面（独立重算=冻结投影+键序契约+错误分账对账）、源重放面
（35,288 指针逐个回查源 AST）全过；旧 v7/actions/reasons 核验器原样复跑
全过；364 项测试（335 旧+29 新）全绿；突变 sweep 20 面全部被专门判据拒收
（首跑 M07 因单项词 reverse 无操作改靶 ≥2 词项行、M17 暴露 exit_code
断言在 verify_core 缺位已下沉修复，复跑 20/20）；30 键装配抽审（清单交付
前冻结）机械核对全过。产物五件与 review_outputs 附件留本地不入库（§六.5
边界）。

首轮独立复核五项整改（2026-10-26，暂不通过→整改后复送）：
①P1 候选完整身份——attach 逐行校验行自身 path 与驱动 SQL path 一致
（param_path_mismatch），attach+fold 合并为 assemble 单点入口，折叠期
KeyError/ValueError 折入 ParamError(assembly)，驱动逐卡隔离边界完整；
②P2 run 契约独立成 verify_export_v8_contract.py：两份 run 各自固定 15 键/
精确类型（bool≠int）/版本标记全真、计数与实际产物行数对账、环境字段存在
与类型另核；③P2 摘要递归严格相等（bool/int/float 不混、dict 键序参与）+
scope_notes 固定字符串契约+错误账非负整数；④P2 输入契约——verify_core
可带 db：build_complete=1、meta/coverage/run 三方 zip hash 一致、per_card
请求 path 去重=run.rows 且 ⊆ DB 实际集（全池=DB 全集，零原子卡必查）；
⑤P2 证据——audit30 逐键证据链（先例引用 7 键=reasons-8e8452f
source-review + 95024c6 reviewer-audit，23 键本轮补做源码审阅：script.zip
Lua SHA 对账+span±4 行摘录+逐键注记，先例复用不冒充新增审阅数量）；
交付说明补附件清单+SHA256。回归：373 测试（+9）、sweep 24 面（M21-M24
双份同步篡改）、双跑逐字节且 atoms SHA 仍=00d208…bed6、四面池级核验与
旧核验器复跑全过。

本阶段把已关闭的动作参数层与 REASON 源码参数层装配进 **export_v8**。
族、槽位、三态、符号分解和 S1–S3 判据全部沿用；v6/v7、两个旁路层和评分消费侧保持既有边界。
本计划需审定：atoms 两个尾键、独立参数摘要、五件产物与卡包提交边界。

## 一、只读基线与适用域

探测：[probe.py](../../../review_outputs/v8-plan-review/probe.py)、
[probe.json](../../../review_outputs/v8-plan-review/probe.json)。零生产导入，
从冻结 v7、actions、reasons 按完整键联表并核对 function，仅在内存计算拟议投影体积和 SHA；
未写出 v8 atoms 或运行生产装配。输入 ZIP hash、源产物 SHA、相同验收参数均记入 JSON。

行域：23,162；输入：13,224 脚本（13,221 卡＋3 库）。两个 applicable 必须独立：

| actions.applicable | reasons.applicable | 记录数 |
|---|---|---:|
| true | true | 2,724 |
| true | false | 5,905 |
| false | true | 13,748 |
| false | false | 785 |

- actions：8,629 适用 / 14,533 不适用；14,534 维实例；const=8,966、non_literal=5,568、missing=0。
- reasons：16,472 适用 / 6,690 不适用；根 const=15,531、non_literal=941、missing=0；
  syntax const=15,531、composition=939、opaque=2、missing=0。
- REASON 词项 17,642，运算节点 1,172；去重 reason/term 指针为 13,471/14,641。
  SEARCH/SEND_TO_HAND 同 site 保留双记录，分别记记录数与物理指针数。
- 新字段指针均不在冻结 guards 档案中：actions 14,534、reason 根 13,471、terms 14,641、
  operators 1,172、opaque_at 2 个去重(path,ptr)，各组命中均为 0。不能据 atoms.guards
  宣称这些参数或词项各自已有守卫档案；不同组之间也不直接相加当唯一指针数。

同输入、零错误全池的冻结清单为 **38 件**：REASON 开工时 34 件，加已关闭 REASON 双跑的
4 件；见 [frozen-sha256.json](../../../review_outputs/v8-plan-review/frozen-sha256.json)。
旧关键哈希另与 REASON、step-3、S4 关闭证据核对，不以新探测替代已关闭结论。

## 二、v8 产物与字段契约（五件）

默认目录：`docs/wire/export_v8/`、`export_v8_repeat/`。

1. **atoms.jsonl**：记录键、记录序、旧全部字段及嵌套键序沿用 v7；尾部按固定次序追加：
   - `actions`：冻结动作参数行去四身份键后精确投影，固定为 `{applicable,dimensions}`。
     dimensions 的键序、每维 `{value,ptr,lit}` 与原旁路完全一致；不适用为 false/{}。
   - `reasons`：冻结 REASON 行去四身份键后精确投影，固定为 `{applicable,reason,syntax}`。
     不适用为 false/null/null；适用行保留根三态与完整 syntax 五键、词项/运算数组原序。
   四身份键为 path/site/atom_type/function；不重复塞入内嵌对象。
   保留旧顶层 `reason`、`pos`、`sequence`、`*_expr`、atom_type/sub_type；
   新 `reasons.reason` 与旧顶层 `reason` 各按原契约保留，不互相替换或回写。
   两尾键的序列化与 v7 行同参数：`json.dumps(..., ensure_ascii=False)`、默认
   分隔符 `, `/`: `、行尾 `\n`（即 `wire/export.py` `_dump` 的写出约定）；
   追加次序固定 actions→reasons，旧字段不重新序列化——实现即冻结 v7 行字节
   去根对象右括号后按固定次序拼接两键再闭括号，§四.1 字节前缀只作验收判据。
2. **gaps.jsonl**：零错误全池与 v7 逐字节一致。
3. **guards.jsonl**：仍为 v7/S3 的 38,887 行四族档案，逐字节一致；
   不扩充参数/词项指针族，不新增默认空链冒充已证明守卫，不沿 helper 传播条件。
4. **coverage.json**：v7 全部顶层键逐键不变，包括 `schema_version=1`、`fields`、
   `schema_notes` 和整个 `semantics_summary`；仅新增 `parameters_summary`，定义见下节。
   `fields` 是旧字段的 known/unknown 计数账（`fields.field_counts`），不是 atoms
   键清单：新增两尾键不回写 `fields`，它与其余旧键一律逐键不动。
5. **run.json**：沿用 v7 字段集，`schema` 改为 `v8`，新增 `parameters:true`；
   `sem:true`、guards 数、源库/选集/hash/evidence 参数、退出码与产物账核对。
   时间、耗时、db/out 环境路径继续仅按既有 run 契约比较，不要求整件跨次字节相等。

四件确定性产物（atoms/gaps/guards/coverage）双跑及最终代码独立重建逐字节相同；
run 固定键集/类型及稳定字段另核。v6/v7 run 字段集和值仍按各自旧契约，不增加 parameters。

只读投影：v7 atoms=38,720,730 字节；actions 净增 3,178,579、reasons 净增 6,683,967；
拟议 v8 atoms=48,583,276 字节，SHA=`00d208842d076ffe106a05f378aa65b54d31bdf95a6ff8178ef6b5d103d1bed6`。
这是冻结输入、当前序列化约定下的精确投影对账值，不作为覆盖收益或性能门槛，亦不代表峰值内存。

### parameters_summary 固定契约

顶层固定键：`schema_version:1`、`rows`、`parameter_error_cards`、`error_stages`、
`scope_notes`、`actions`、`reasons`。

- rows=已提交 atoms 数；parameter_error_cards 只计参数推导/联表阶段失败的去重脚本 path。
  error_stages 固定 `{actions:0,reasons:0,assembly:0}`，按本脚本首个失败阶段加一，
  和=parameter_error_cards；基础导出失败或 S1–S3 失败不重复计入此账。
- scope_notes 固定 actions/reasons 两键：说明各自调用点证据边界、non_literal 的含义、
  不求值、不推定 cost/effect，以及新指针不在四族 guards 档案保证内。
- actions 固定 `{key_check,by_family,dimension_instances,dimensions}`；字段语义与冻结
  actions coverage 同名字段一致。key_check 固定 records/unique_path_site_atom/applicable/not_applicable；
  dimensions 各族/维的 rows/states/const_names/non_const_nodes 按原账，三态固定键含零。
- reasons 固定 `{key_check,by_family,reasons,unique_reason_pointers,unique_term_pointers}`；
  reasons 内各族 rows/root_states/syntax_forms/root_nodes/root_const_names/term_occurrences/
  operator_occurrences/opaque_why 与关闭契约同名字段一致；三态、四形态、+/| 固定键含零。
- 两层 key_check.records、unique_path_site_atom 及 by_family 均以全部成功记录为分母，
  只有 applicable 和族内维/根统计分别取自己的适用域；不共用一个 applicable。
- 统计从已提交卡包折叠；根节点类型须回查本次 AST，missing 不计节点类型。
  去重按(path,ptr)，词项仍按出现次数；不把去重指针数当作记录数，不复制冻结 coverage 数字。
- 写出键序：与 `finalize_summary.plain()` 同法**递归按排序键**写出所有映射，含
  `by_family`、`dimensions` 族/维层、`reasons` 族层、三态/四形态/`+`/`|` 固定键集、
  `const_names`/`root_const_names`/`non_const_nodes`/`opaque_why`；仅顶层 7 键、
  `key_check` 4 键、每维/每族显式 schema 键按构造序。`FAMILIES`/`DIMENSIONS`
  构造序非排序序（冻结两份 coverage 实测各族/维层全为排序键），族/维层不得按
  构造序。双跑逐字节相等不依赖输入行序。
- summary 不增加输入源元数据副本或 errors 列表；源 hash/脚本行数由旧 coverage.meta/per_card 与 DB
  核对，失败详情进入 per_card/error gap，不能仅靠一个错误计数替代错误账。
- 零错误全池，两层摘要精确等于各自冻结 coverage 上述字段投影；保留既有账目闭合断言。
  error 卡只改变错误账及健康部分的分母，不残留失败卡的任何成功计数。

## 三、生产装配、CLI 与原子提交

拟新增独立驱动 `wire/export_v8.py`：
`run_export_v8(db,out,cards=None,expect_zip=DEFAULT_BUILD_ZIP_HASH,evidence=None)`，返回(code,reason)。
重用 `gate.load_rows`、`export._export_row(...,sem=True)`、`ledger.build_coverage`、
`export_sem` 摘要接口，保持旧导出器入口、签名和返回结构不动。

- 每脚本给 `_export_row` 独立 invoke 临时桶；旧函数内部即使已完成其卡级合并，也只合并进
  该临时桶，不能提前接触 v8 池级桶。S1–S3 和旧协议组仍由原规则在本次 DB 上推导。
- 参数适配器以本次 v7 原子候选为输入：actions 调用关闭的 identity/DIMENSIONS/dimension_states；
  reasons 调用关闭的 record_facts。全部行包括无维行均传 atom_type 过身份闸。
  适配器产出带完整身份键的临时行，再按键核对集合全等及 function 后投影；
  重复/缺失/额外键、function 不符、原子已有保留新键均报 assembly 错误，不能按列表 zip 对齐。
- 参数构建只复用已关闭的纯判据，不运行两个旁路驱动写临时文件再读回，也不读取 v7、
  actions、reasons、probe、常量值表或旧 run.json。08c evidence 沿用既有显式输入接口。
- 两层及其统计都成功后，才提交 atoms、普通 gaps、guards、protocol groups、site_stats、
  invoke_stats、S1–S3 摘要和新参数摘要，并在最终决定后 finalize per_card。
  参数失败时该脚本以上成功贡献全部丢弃，健康脚本继续；该卡仅保留 status=error 与
  带 stage 的已清洗 error gap，不降级成 v7 行或空的新对象，不写半卡。
  status=error 的实现：清洗后的 stage 消息在 `finalize_card` 之前追加进该卡
  errors，由既有优先级产生（`ledger.finalize_card` 只认 card.errors，该函数
  不改）；v8 驱动不新增状态分支。
- S1–S3 装配失败沿用 semantic_error_cards；参数阶段失败仅计 parameter_error_cards，
  semantic_error_cards 不因参数失败增加。两者均按失败 path 计，不能要求其和等于所有 error 卡数
  （解析/源 SHA 等前置失败属于基础错误）。成功摘要的 rows 同为最终已提交 atoms 数。
- 退出码沿用 0/1/2：零错误／交付健康部分且有脚本错误／输入闸门或版本策略拒绝零新产物。
  任一版本失败在创建输出/写文件前返回 2；不删除或覆盖已有冻结件来伪造“零产物”。

CLI 新增 `wire-export-v8`，db/out/cards/expect-build-zip-hash/evidence-bindings 全部真实透传，
默认 out=export_v8。旧 wire-export、wire-export-v7、wire-actions、wire-reasons 行为和默认路径保持。
全池验收显式传入探测 JSON 所记同一 hash 与 08c evidence 参数，避免把不同证据输入当作装配回归。

选集契约沿用旧导出：`--cards` 精确选择卡，不附带三库；空选集/不存在 id 拒收。
基准、两旁路与 guards 仅由 verifier 按选中 path 筛选，保持 v7 相对行序；摘要从该选集独立重算，
不套全池常数、不读取全池旁路统计当作选集账。健康空卡也计入 input/per_card 请求集。

## 四、独立核验与验收面

1. **字节兼容**：直接读原始字节行。每条 v8 行必须以“同序 v7 原始行去末尾根对象右括号，
   接 `, "actions":`”为精确字节前缀；最后两键固定 actions/reasons，旧字段/嵌套键序不变。
   JSON 剔键投影仅作辅助；空白、转义或数值拼写改变即使解析值相等也拒收。
2. **完整键与精确投影**：先验 v7/两个旁路的原始行数和唯一性，再按完整键和 function 联表。
   检查请求集=实际核验集；适用/不适用均全保留；两层每个字段与冻结投影精确相等，
   SEARCH/基础行各保留且 reason/syntax 相同。记录序服从 v7，不照抄旁路的排序顺序。
3. **源证据重放**：verifier 零生产导入，不导入 v8 装配器/统计器；可调用已关闭的独立
   actions/reasons 镜像及契约工具，按源 AST 全行校验身份，并重放所有声明参数、词项、
   运算节点、opaque 首阻断与顺序。每个指针实际回查、属于自己的声明槽/子树；
   不以“与旁路相同”替代源侧重放，不以原有 site 守卫代替新参数指针核验。
4. **摘要与输入契约**：从内嵌记录及实际源节点独立重算新摘要；严验键集、布尔/整数类型、
   三态/四形态分账、词项/运算数和去重指针数。DB hash/build_complete/实际输入脚本数、
   per_card 请求集须相符；请求缺源 path（包括零原子脚本）拒收，不静默跳过。
5. **冻结兼容**：零错误同输入下 gaps/guards 与 v7 逐字节，coverage 旧键逐键=v7，
   整个 semantics_summary 不变；38 件冻结哈希保持。旧 v6/v7、动作参数、REASON verifier
   各自原样复跑；不为让旧 verifier 接受 v8 而修改它们。
6. **小夹具与 CLI**：335 项既有测试不回退；新增四种 applicable 交叉、六种动作族×维、
   九 reason 槽、各层合法 missing/non_literal/opaque、同 site 双记录、空卡/库/选集，
   转义函数键与单次解码。位或、重复项等池内空层沿用关闭夹具，集成再证数组不丢失或重排。
   新旧导出 CLI 真运行；新 CLI 自定义 hash 透传正反例、选集/evidence 透传及拒收零新产物。
   禁止读取所有冻结导出和旁路目录后，真实 v8 CLI 小夹具仍成功（显式 evidence 输入不在禁读范围）。
7. **失败原子性**：分别在 actions、reasons、联表/投影阶段，按 path 的第二条或后续记录
   注入；先证首条已成功，坏卡有非零词项/运算/guards/协议/Invoke 贡献，健康卡继续。
   与仅健康脚本运行逐项比较，所有成功产物和计数零残留；错误 stage/计数/退出码诚实。
   另测前置失败、S1–S3 失败及“早先健康卡有 Invoke、后卡无贡献”不覆盖池值。
8. **双跑与重建**：从最终源码经真实 CLI 全池双跑和独立 fresh 重建；四件确定性产物逐字节，
   run 只比稳定字段；实测耗时/可获得内存如实报告，不设性能靶。

小夹具 verifier 核心不硬编码全池数字；全池基线只在池级 verify()。
subset/full、正常/注入错误两个维度分开验收：不要求故障运行的 gaps/coverage 等于零错误冻结全池。

## 五、突变锁与抽审纪律

负例至少逐面覆盖：漏嵌/额外字段、两尾键顺序、JSON 值相等但旧字节改变；
按 site 合并双记录、同键 function 错配、缺/重复/额外临时行、两个 applicable 被合用；
旧顶层 reason 被新根事实覆盖、non_literal/missing 混淆、词项去重/排序、+ 改为位或、部分 opaque；
term/operator/opaque_at 指向别的调用，伪扩 guards、摘要错账/复制冻结值、遗漏元数据/请求源 path；
提前提交 atoms/guards/protocol/Invoke/两类摘要、参数失败误记 semantic_error_cards、
新 CLI 参数断线、旧 CLI 意外启用 v8。双份同步产物篡改须由专门判据拒收，不能依赖双跑差异兜底。

每项记录可复跑定义、实际目标测试的干净预跑、全部新改 Python（含测试/verifier）的编译闸、
语义失败断言分类与逐项源码快照恢复 SHA。无关异常不充承重，正常正控制单列。

固定 30 个去重记录键做装配抽审，先冻结样本清单/配额再跑交付：覆盖十二族、四种 applicable
交叉、六种动作族×维、四个 reason composition 族、两 opaque 库函数、非 REASON 名四记录/三 site、
嵌套词项、同 site SEARCH/基础记录，以及已有 S1/S2/S3 结论共存。
逐条核对 SHA 核验原 Lua→AST→已关闭旁路→v8 内嵌字段及指针；可复用已完成源码结论，
逐键注明原审阅证据和本次投影核对，不把机器重放或同一份原文重复读取冒充新增源码抽审数量。
missing/位或/重复词项等全池空层明确由集成夹具与突变承重，不制造真实池样本。

## 六、文件预算、实施顺序与退出条件

| 文件 | 职责 | 行限 |
|---|---|---|
| wire/export_v8.py | 专用驱动/卡包提交及五件输出 | ≤200 |
| wire/export_params.py | 调用已关闭判据、完整身份联表及尾部投影 | ≤200 |
| wire/export_params_summary.py | 成功包参数摘要、错误分账 | ≤200 |
| cli_phases.py / cli_wire.py | 新入口及真实参数透传 | 各≤200 |
| wire/tests/test_export_v8*.py 与夹具 | 小夹具、隔离、CLI、旧字节拒假 | 各≤200 |
| docs/wire/verify_export_v8*.py 与独立助手 | 投影/重放/摘要/兼容核验 | 各≤200 |

这是职责预算，必要时拆助手；不压缩拼接语句守行限。既有生产修改限 CLI 装配，
旧 export.py/export_sem.py 与 actions/reasons 及其判据、旧核验器不改；复用所需接口已在现有代码中。
若批准后发现必须修改冻结模块，先回报具体接口阻碍与最小修订，不能以装配名义重开规则。

1. 本计划独立复核并批准；批准前只保留本计划/只读附件，不开发、不提交、不生成 v8 正式产物。
2. 冻结 38 件哈希、同参数基线及 30 键抽审清单；先完成投影/schema 与最小正反夹具。
3. 参数适配器→卡级暂存与摘要→新 CLI→独立 verifier；覆盖真实新旧 CLI、各失败阶段，再做逐面突变。
4. 335 项旧测试不回退、全池双跑/最终代码独立重建、38 件哈希及旧 verifier、30 键装配抽审。
5. 附件归档 `review_outputs/v8-{commit}/`（被 `.gitignore` 忽略，留本地），交付说明
   列出附件清单与哈希供复核者在同机核对；提交推送范围=本计划文档、v8 生产/测试代码、
   `docs/wire/verify_export_v8*.py` 核验器。按已验证范围提交推送后送独立复核；
   复核通过再关闭。

入库/留本地边界（补明）：38 件冻结件与 v8 全部产物五件（`export_v8/`、
`export_v8_repeat/`，atoms≈48.6MB）留本地不入库，与 v4–v7 全部产物目录零入库同状；
`review_outputs/` 附件一律留本地。§四.1/§四.5 的字节兼容与冻结哈希闸门仍只能在
持有这些本地冻结件与冻结输入的机器上复现。锚定做法**新增、偏离 v4–v7 先例**
（v4–v7 核验器仅含计数/结构常量，零哈希字面量）：`verify_export_v8*.py` 内嵌
38 件清单、三源 SHA 与 atoms 投影 SHA 作默认锚——产物不入库后，这是新鲜克隆里
唯一仓库侧对照锚；CLI `--frozen-manifest` 允许本地清单覆盖内嵌值。不以提交产物
本体冒充可复现。

族扩展、动作接线细分、评分消费、常量数值/位成员求值、性质判定与守卫扩档均继续另立阶段。
本轮送审产物仅为本计划和 v8-plan-review 附件；REASON 关闭记录按原要求留本地未提交。
