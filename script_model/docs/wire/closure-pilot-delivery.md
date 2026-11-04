# 语义表示基础层与首批整卡翻译闭合试点——交付报告 v5（第四轮收口后送审）

计划口径：`closure-pilot-plan.md` v2.5；冻结合同：
`script_model/docs/wire/closure_contract/`（manifest 逐件 SHA 闸，本轮未改动）。
本版针对独立复核 `review_outputs/closure-independent-2d105e0/` 五项整改 +
`review_outputs/closure-independent-d0b7561/` 两项收口 + 
`review_outputs/closure-independent-1921e71/` 的 A1/A2 两项一致性整改：
**8 张请求根卡 closed、Ω=342 全域 unclaimed=0、R_base 5/5 pass、D 四域 closed、
退出码 0**。全池扩产、G-dynamic/G-review、评分/GA 不在本轮。

## 零、第二轮整改对照

| 复核项 | 整改 | 本版证据 |
|---|---|---|
| R1 保真遗漏函数外执行上下文 | Lua 侧改为**整脚本结构扫描**：整份源码一次词法化，沿顶层切语句，只接受 `function <name>(...) ... end` 定义（其余顶层构造一律拒收），每个函数的定义上下文由切分确定，不再按名字抽子串。V2 侧同时要求顶层语句未建模即拒收（`top_body` 非空⇒红）。库文件用「深度 0 定义采集」口径（整库保真不在本轮，但被条件包裹后四函数不再出现在顶层⇒红）。核验器自带扫描器同规则 | 复核两探针（文件尾部 `c11125718.initial_effect=nil`、整文件包进 `if false then … end`）生产 report 与核验器 `_scan` 均转红、报告与本例不再相同；正控制仍绿 |
| R2 域状态未随开放依赖传播 | 域→域必要依赖取自该域 O-DEP 的 `function_domain` dep；域闭合做**最小不动点递归**：被依赖域开放（或落环）⇒ 本域开放，账为 `{stage: fold, key: <依赖域>, reason_code: domain_open}`，环为 `cycle_unproved`；根卡的 `domain_open` 沿用 roster reach。核验器 `verify_closure_contract_domains` 独立重算同一规则并逐字段对账 | 注入 AddCodeList 构造故障：AddCodeList `audit_failed`/claimed=0；**EnableChangeCode 转 `gap_listed`（claimed=50、failures=[domain_open/AddCodeList]）**；受其支持的两张根卡 `gap_listed` |
| R3 action 实参未逐字段回查 | `action_ref` 由源 args 独立产生完整参数事实 `{slot, ptr, value_kind, literal}` 并**逐字段类型敏感比较**，另核 `slot` 顺序唯一、实参个数、键集精确 | 复核错件（首参 `slot=99`、`ptr=/FORGED`，其余字段合法）四入口全部 exit 1 |
| R4 精确类型/键集未递归覆盖载荷 | 新增 `verify_closure_contract_nested`：12 类表示载荷的**嵌套键集与精确类型** schema（bool≠int、`1.0`≠`1`、nullability、literal 允许真布尔），四个入口必经；语义比对统一改为 `strict_eq` 类型敏感递归相等 | 复核四错件（`count=true`、`count=1.0`、`mismatches=false`、dep `args[0]` 多一个 `FORGED` 键）四入口全部 exit 1 |
| R5 折叠异常仍越界 | `fold` 改为**逐卡/逐域事务**：主体折叠异常→该主体 `audit_failed` + 失败账（`fold/fold_failed`），run 收到 `fold_errors` 后**抹掉该主体已写记录**并复折，健康主体照常完整交付，总退出 1；输入闸仍 exit 2 零产物 | 在 `_base_row` 注入 P3 异常：exit 1、三件产物齐全、P3 `audit_failed`/claimed=0/记录 0 条、其余 7 卡 closed（records 315） |

## 零点五、第三轮收口整改（失败合同 + 30 键证据）

| 复核项 | 整改 | 本版证据 |
|---|---|---|
| A1 构造故障仍保留 base 账 | `_root_row` 的构造异常分支与折叠异常分支统一为 `base_verified=[]`（该卡零交付，不报 base 账面），两条失败路径的卡行因此一致 | P1（无 R_base）与 P3（有 R_base）构造故障均 `audit_failed`/claimed=0/base 空/零记录；P3 构造与 P3 折叠两次运行的 315 条记录逐字节相同、卡行一致；`verify_closure_contract` 只剩 `unclaimed_nonzero:27` |
| A2 冻结分母被缩小 | `root_base`/`root_total` 改由冻结 roster 推导（R_base 5 条、请求义务 267 条 ⇒ 272），`base_pass`/`base_fail` 仍按实际交付核验结果统计；生产 `closure_runmeta.counts` 与核验器 `verify_closure_contract_run.expected_counts` 同口径 | P3 故障 run：`root_base=5`、`root_total=272`、`root_open=267`、`base_pass=4`、`base_fail=0`、`unclaimed=27`；健康 run 仍 5/272、`base_pass=5` |
| A 失败输出违反冻结失败合同 | 失败账只用冻结枚举：`reason_code` 取 `missing_record`/`domain_open`/`cycle_unproved` 等批准值（`fold_failed`、`domain_cycle` 已删除）；`audit_failed` 行按「该主体零记录提交」口径重写——`claimed=0`、`base_verified=[]`（未交付主体不报 base 账面），卡行因此只是「已提交记录集 + 合同 + 域依赖」的纯函数，与独立重算完全对齐。核验器新增 `STAGES`/`REASON_CODES` 枚举闸，任何枚举外取值直接拒收 | P3 折叠故障：`failures=[{records, P3 path, missing_record}]`、`base_verified=[]`、records 315、7 卡 closed、exit 1；`verify_closure_contract` 仅返回 `unclaimed_nonzero:27`（真实缺口），无形状/枚举/口径冲突。AddCodeList 构造故障：域 `audit_failed`/base 空、EnableChangeCode `gap_listed`（domain_open）、仅 `unclaimed_nonzero:22`。健康产物字节不变（records `8e94ac7b…`、cards `2098f73f…`、run `c3fbf759…`） |
| B1 8 个义务标签取错字段 | `obligation` 一律取记录 `obligation` 字段（不再是 id 末段角色后缀），选择器也按该字段覆盖 14 类义务 | 30 条标签与记录、与 id 第三段三方一致；覆盖集合恰好 14 类义务 |
| B2 注记与源码矛盾 | 30 条注记逐条重读冻结源码重写，行号引用一律用 `L<n>` 并可复核；三处错例（c18325492 无 SetCondition、c16229315 无 SetCode/SetCondition 且真装配为 SetCategory/SetDescription/SetType/SetRange/SetCost/SetTarget/SetOperation、c64892035 的 SetReset 属 atklimit 另建效果）已按源码更正 | 注记内每个 `L<n>` 与所引函数/方法名在该行原文中出现（脚本自动核对 0 冲突） |
| B3 审阅核验器接受拼接/伪造 | `verify_closure_source_review` 现在校验：id 的 path/ptr/义务三段与条目一致、义务∈冻结 14 类且等于记录字段、表示类型等于记录、ZIP 正文 SHA 等于该卡正文且等于冻结 zip 哈希、保存的 V2 子树与实际节点逐字段类型敏感全等、语句行号由节点 span 独立重算、摘录等于该行原文、记录 `evidence.source_ptr` 指同一节点、覆盖集合（14 义务 / 8 根卡 / 4 域函数）完备 | 复核四类错件（伪造 v2_node、伪造义务、zip SHA 全零、跨卡拼接 path+正文 SHA）全部拒收；另有摘录换行、错表示、重复条目、空注记负例 |
| 例行 行限 | `test_closure_review.py` 216→89 行，错件集合拆到 `closure_mutations_cases.py`（133 行） | 全部改动文件 ≤200 行 |

## 一、逐键源码抽审（补齐上轮材料缺口）

`closure-pilot-source-review30.json`：30 个 Ω 键的逐键审阅记录，选择口径
「义务全覆盖（14 类）+ 全 8 根卡 + 全 4 域函数 + 等距补足」。每条锁定：
Ω 键、源指针、函数、义务、表示类型、ZIP 正文 SHA、所在语句行号、Lua 原文
摘录、V2 节点摘录、机械核对项、**人工审阅注记**（30 条互不重复）。
`verify_closure_source_review.py` 独立复核：id 的 path/ptr/义务三段一致、义务取
记录字段且∈冻结 14 类、表示类型一致、ZIP 正文 SHA 与冻结 zip 哈希相符、保存的
V2 子树与实际节点逐字段全等、语句行号由 span 重算、摘录等于该行原文、记录
`evidence.source_ptr` 指同一节点、覆盖集合完备；生成器
`build_closure_source_review.py` 重跑保持选择确定且不覆盖注记。

## 二、交付物

| 类别 | 文件 | 职责 |
|---|---|---|
| 输入闸 | `wire/closure_inputs.py` | 合同 SHA 闸、Ω/R_base/roster 边、冻结总账行装载与守恒输入侧断言 |
| 保真 | `wire/closure_fidelity.py` + `_tokens.py` + `_parse.py` + `_statements.py` + `closure_fidelity_v2.py` | **整脚本**词法/顶层切分 + 表达式层 + 语句层；V2 同构规范形；逐函数全等报告 |
| 构造 | `wire/closure_structure.py` / `closure_identity.py` / `closure_deps.py` / `closure_declarations.py` / `closure_handlers.py` + `closure_handler_bind.py` / `closure_lifecycle.py` / `closure_actions.py` | 各义务表示构造（与 v1/v2 相同职责，本轮未改语义） |
| 折叠 | `wire/closure_fold.py` / `closure_base.py` / `closure_domains.py` / `closure_run.py` / `closure_runmeta.py` | R_base 账面、域依赖闭包、逐卡/逐域事务折叠、run 七输入 SHA、退出码 0/1/2 |
| CLI | `cli_wire.py` + `cli_phases.py` | `python -m script_model.cli wire-closure --out <dir> [--expect-build-zip-hash]` |
| 核验 | `docs/wire/verify_closure_contract*.py`（schema/nested/records/cards/derive/domains/run） | 冻结字段合同闸：递归键序、嵌套键集与精确类型、id↔Ω↔义务、豁免前提、deps 必要集与无环、域依赖闭包重算、root/domain 精确集合与状态、run 复算。四个入口必经 |
| 核验 | `docs/wire/verify_closure_rows.py` / `verify_closure_replay.py` + `_common/_expect*/_payloads/_payload_handlers` | 键守恒/base 对账、逐记录独立重推（含 action 实参 slot/ptr） |
| 核验 | `docs/wire/verify_closure_fidelity.py` + `verify_closure_scan*.py` | 核验器自带整脚本扫描器的独立复扫 + 15 面负例 + 域保真状态 |
| 核验 | `docs/wire/verify_closure_independent.py` / `verify_closure_determinism.py` / `verify_closure_source_review.py` | 独立折叠/域状态/supports/counts、双跑逐字节、30 键抽审复核 |
| 测试 | `wire/tests/test_closure_{records,mutations,review,fidelity,isolation,failure_contract,source_review}.py` + `closure_mutations_cases.py` | 16+22+3(27 sub)+9(44 sub)+5(18 sub)+2+6(44 sub)：含复核 21+7 错件、16 面保真、构造/域/折叠隔离、构造↔折叠失败口径一致与冻结分母、抽审 8 类篡改拒收 |
| 证据 | `docs/wire/closure-pilot-verification.json`、`docs/wire/closure-pilot-source-review30.json` | 数字、产物 SHA、合同版本、核验矩阵、30 键审阅记录 |

产物（本地可再生，`script_model/_out/` 已 gitignore）：
`script_model/_out/closure_pilot_p1/` 下 `closure_records.jsonl`（342 行）、
`closure_cards.jsonl`（12 行=8 root+4 domain）、`closure_run.json`。

## 三、闭合结果（实测）

| 维度 | 值 |
|---|---|
| Ω | 342（R_open 267 + D 75） |
| 认领记录 | 342；unclaimed=0；无发明键、无重复、无环 |
| 请求根卡 | 8/8 closed |
| 域行 | 4/4 closed（AddCodeList 22、EnableChangeCode 50、TRUE 1、bit.band 2） |
| R_base | 5/5 pass |
| run 计数 | root_total=272、root_open=267、root_base=5、domain_keys=75、base_pass=5、base_fail=0、cards_audit_failed=0 |
| 退出码 | 0 |
| 产物 SHA | records 8e94ac7b…、cards 2098f73f…、run c3fbf759… |
| 合同版本 | criteria-v4 / primitives-v2 / fields-v3 / roster_sha256=5255fd38… |

义务分布：O-REPR-STRUCT 131、O-DEP 67、O-IDENT 59、O-DECL-ATTR 39、O-REG 17、
O-TRIGGER 8、O-FIDELITY 8、O-OPERATION 4、O-CONDITION 3、O-LIMIT 2、O-ACTION 1、
O-COST 1、O-TARGET 1、O-DURATION 1。
表示分布：struct_slot 131、dep_record 67、identity_proof 59、decl_slot 39、
lifecycle_record 17、code_slot 8、fidelity_report 8、handler_function 8、
limit_slot 2、value_expression 1、action_ref 1、duration_slot 1。

## 四、核验矩阵

| 面 | 命令（仓库根） | 结果 |
|---|---|---|
| CLI 全量 | `python -m script_model.cli wire-closure --out script_model/_out/closure_pilot_p1` | exit 0，342/342，8/8，4/4 |
| 字段合同闸 | 四个入口内部首调 `verify_closure_contract.validate` | 正控制空失败集 |
| 守恒/base | `python script_model/docs/wire/verify_closure_rows.py` | omega=342 base=5 claimed=342 unclaimed=0 failures=none |
| 逐记录回放 | `python script_model/docs/wire/verify_closure_replay.py` | records=342 failures=0 |
| 保真独立复扫 | `python script_model/docs/wire/verify_closure_fidelity.py` | cards=8 faces=15 failures=none |
| 独立折叠 | `python script_model/docs/wire/verify_closure_independent.py` | cards=12 closed=8 claimed=342 failures=none |
| 双跑 | `python script_model/docs/wire/verify_closure_determinism.py` | exit=0，两文件逐字节一致，run 稳定投影一致 |
| 30 键抽审 | `python script_model/docs/wire/verify_closure_source_review.py` | keys=30 failures=none（含身份三段/义务/表示/zip/子树/行号/摘录/覆盖） |
| 回归 | `python -m pytest script_model/wire/tests -q` | 467 passed, 332 subtests；闭包子集 63 passed / 106 subtests |
| 复核错件 | 21 + 7 项产物错件 × 四入口 | 全部 exit 1；正控制全绿 |
| 保真面 | 15 面结构突变 + 2 面顶层上下文 | 全部拒收，正控制全绿 |
| 隔离 | 单卡构造 / 单域构造 / 域保真 / 折叠期故障 | audit_failed 或 gap_listed 落账，健康主体继续交付，exit 1 |

## 五、复跑与归档

**一键复跑（推荐）**：`bash script_model/docs/wire/run_pilot_acceptance.sh <script.zip>`

- 先校源身份：zip SHA-256 必须等于 `daeb8479…`（不是「差不多」的源就拒跑，exit 2）；
- 再按 **convert → export_v8 → 完整性总账 → wire-closure → 五件核验器 + 双跑 + 30 键抽审**
  依次执行，末尾按 §三 数字闸比对（342/0、8/8、4、272/267/5、5/0）；任一步失败即非 0；
- 日志落 `script_model/_out/acceptance/<UTC>/`。
- 源包用 `SCRIPT_MODEL_LUA_ZIP` 指定；CLI 与核验器均读该变量，不再依赖 `D:/` 绝对路径。
- `--smoke` 只验证管线可运行（跳过源身份与数字闸，产物标 `smoke-only`），**不计入验收**。
- 顺序注意：v8 导出必须先于完整性总账（总账输入闸读 `export_v8/atoms.jsonl`）。

1. `python -m script_model.cli wire-closure --out script_model/_out/closure_pilot_p1`
2. 依次跑上表五件核验器 + determinism + source-review。
3. 归档 `review_outputs/closure-<commit>/`：本报告、`closure-pilot-verification.json`、
   `closure-pilot-source-review30.json`、核验器输出日志、三件产物与 SHA256 清单、
   复核错件与探针重放输出。

## 六、披露与边界

1. **保真的两种口径**：根卡脚本按「顶层只允许函数定义」严格核验；库文件
   `script/utility.lua` 按「块深度 0 采集定义」核验（整库保真不在本轮范围），
   被条件包裹后四个域函数不再出现在顶层⇒拒收。子集外语法一律拒收，不静默通过。
2. **D 域保真的表示**：utility.lua 无 O-FIDELITY 记录（不在 Ω），域保真结论落在
   domain 行 `failures{stage:fidelity}` 并由 fold 传播 `domain_open`；核验器用自带
   扫描器逐域函数复核该结论。
3. **参数型 handler**：`SetCondition(condition)` 解析到 `Auxiliary.TRUE`（默认赋值 +
   无调用实参覆盖），deps 含绑定赋值实例键；`SetValue(code)` 走已批准的标量分支。
4. **域依赖口径**：域闭合只承认「被依赖域已闭合」；依赖取自本域 O-DEP 记录的
   `function_domain` dep，环记为 `cycle_unproved` 不得销账。本轮四域无环。
5. **失败主体口径**：主体（卡/域）构造或折叠异常时一律零记录提交、`audit_failed`、
   失败账 `records/missing_record`（key=主体）、`base_verified=[]`；两条失败路径
   的卡行因此完全一致（同一张带 R_base 的卡，构造故障与折叠故障的 315 条记录
   逐字节相同）。`root_base`/`root_total` 仍由冻结 roster 给出（5/272），
   `base_pass`/`base_fail` 只统计已交付行的核验结果（故障 run：4 pass / 0 fail）。
   故障运行仍 exit 1，核验器如实报 `unclaimed_nonzero`（真实缺口）。
6. **核验器导入边界**：rows/replay/independent/source-review 零生产导入；fidelity
   使用 `docs/wire/verify_closure_scan*` 自带扫描器（不导入生产 parser/构造器）。
7. **审计口径**：`audit_failed` 仅在构造/折叠异常（逐主体回滚）时产生；记录缺失
   （含 FIDELITY 缺失）为 `gap_listed`。
8. **产物不入库**：三件产物与日志在 `script_model/_out/`；入库的是代码、核验器、
   `closure-pilot-verification.json` 与 30 键审阅记录。
9. 本轮未做扩池、评分或 GA 接线；v8 与既有总账只读。
