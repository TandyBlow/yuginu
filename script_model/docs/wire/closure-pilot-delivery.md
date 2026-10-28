# 语义表示基础层与首批整卡翻译闭合试点——交付报告 v2（复核整改后送审）

计划口径：`closure-pilot-plan.md` v2.5；冻结合同：
`script_model/docs/wire/closure_contract/`（manifest 逐件 SHA 闸，本轮未改动）。
本版针对独立复核 `review_outputs/closure-independent-7f759e8/` 的 R1–R5
五组阻断项整改：**8 张请求根卡 closed、Ω=342 全域 unclaimed=0、R_base 5/5
pass、D 四域 closed、退出码 0**。全池扩产、G-dynamic/G-review、评分/GA
不在本轮。

## 零、复核整改对照（R1–R5）

| 复核项 | 整改 | 本版证据 |
|---|---|---|
| R1 保真丢结构 | Lua 侧改为**递归下降结构解析**（块归属/实参分组/运算符/括号/绑定目标/返回值个数），V2 侧同构规范化；子集外构造直接拒收。核验器改为**自带独立扫描器**（`verify_closure_scan*`，不导入生产模块）重新对账。D 四函数逐函数保真正控制，失败写入 domain `failures{stage=fidelity, reason_code=fidelity_mismatch}` 并传播 `domain_open` 到支持根卡 | 正控制：8 卡全函数 + 4 域函数全绿；复核原四探针（动作移出 if、实参分组、`or→and`、`:`→`.`）全部转红；15 面负例矩阵全红；域保真失败传播有单测 |
| R2 依赖未证明 | 依赖改为**按源语义独立推导的必要集**（结构/身份/码/限制/时长/动作无依赖；DEP 原语无、域目标一条；声明委托父键；REG=assembly 键集；handler=体内键+参数绑定点；值表达式=父结构键），deps 必须与必要集逐字段相等，禁止自环/无证明环。参数型 handler 解析到默认赋值 `condition=Auxiliary.TRUE`，deps 含绑定赋值实例键；`SetValue(code)` 走标量分支并携带调用实参→形参 ABI 绑定注记 | 删除全部 deps、加自环两类错件四入口全红；`EnableChangeCode` 的 SetCondition 记录 `definition=Auxiliary.TRUE`、deps 含 `.../branches/0/body/body/0#O-REPR-STRUCT`；SetValue 记录 note=`ABI code=70095154@…/args/1` |
| R3 语义错配漏检 | 每类表示按**源调用独立重推期望载荷**并逐字段比较：handler 目标定义+形参+body_domain_id+target_refs；dep 原语/域由方法名反查合同条目；identity 由接收者语境推 rule+recv_kind+链形状；decl 由源实参+创建点推 role/binding/arg；lifecycle 由效果对象推 creation/assembly/registration/owner/ledger_refs；struct child_keys 逐键重推；representation.identity 逐字段；target_refs 精确集 | 复核 8 类合法目标错件（cost↔target、action→PC-SET-TYPE、Effect→Group、decl 常量/绑定、lifecycle 换效果、value slot_ptr、child_keys、identity.function、target_refs 清空）四入口全部拒收 |
| R4 公共合同缺失 | 新增**字段合同闸** `verify_closure_contract`（四个验收入口必经）：递归键序/精确键集/枚举/类型（bool≠int、`8.0` 拒绝）、id↔Ω↔义务、表示非空与义务↔kind 分支、豁免前提（Ω 记录不得 not_applicable；base 逐条对账 roster+criteria+v8）、run schema/请求精确集/七输入真实 SHA/全部 counts/退出码复算、root/domain 唯一性与精确集合、身份/supports_roots/failures/状态全量核对 | 复核 6 类公共合同错件（空表示、伪义务、冒用豁免、run 伪造、counts 篡改、重复根卡/漏卡、key_order）四入口全红 |
| R5 逐卡隔离缺失 | 构造与折叠改为**逐卡/逐域事务**：异常时该卡（或该域函数）零记录提交，卡行 `audit_failed`+`failures` 落账；健康卡继续交付；总体退出 1；输入闸仍 exit 2 零产物 | 注入 P1 `closure_structure.build` 异常：P1 audit_failed/claimed=0，其余 7 卡 closed，三件产物齐全，exit 1；注入 AddCodeList 异常：该域 audit_failed、支持根卡 `domain_open` |

## 一、交付物

| 类别 | 文件 | 职责 |
|---|---|---|
| 输入闸 | `wire/closure_inputs.py` | 合同 SHA 闸、Ω/R_base/roster 边、冻结总账行装载与守恒输入侧断言 |
| 保真 | `wire/closure_fidelity.py` + `_tokens.py` + `_parse.py` + `_statements.py` + `closure_fidelity_v2.py` | Lua 结构扫描（词法/函数抽取/表达式层/语句层）与 V2 同构规范形；逐函数全等报告 |
| 构造 | `wire/closure_structure.py` | O-REPR-STRUCT：node_kind/child_keys/op/literal/const_ref/name 照录 |
| 构造 | `wire/closure_identity.py` | O-IDENT：identity_rules_v2 + 语境链（装配点/调用点/绑定点/定义点/创建点） |
| 构造 | `wire/closure_deps.py` | O-DEP：原语合同查表、实参事实、域目标身份 |
| 构造 | `wire/closure_declarations.py` | DECL/TRIGGER/LIMIT/DURATION |
| 构造 | `wire/closure_handlers.py` + `closure_handler_bind.py` | handler 定义/形参绑定（默认赋值+调用实参）/标量值表达式 |
| 构造 | `wire/closure_lifecycle.py` | O-REG 四关系独立取证（总账行仅 source_ledger_refs） |
| 构造 | `wire/closure_actions.py` | O-ACTION：wired atom_ref / 非 wired action_ref |
| 装配 | `wire/closure_fold.py` / `closure_run.py` / `closure_runmeta.py` | 逐卡/逐域事务、base 核验、D 逐函数保真、run 七输入 SHA、退出码 0/1/2 |
| CLI | `cli_wire.py` + `cli_phases.py` | `python -m script_model.cli wire-closure --out <dir> [--expect-build-zip-hash]` |
| 核验 | `docs/wire/verify_closure_contract*.py`（schema/records/cards/derive/run） | 冻结字段合同闸：所有入口必经 |
| 核验 | `docs/wire/verify_closure_rows.py` | 键守恒互斥分割 + base 对账 |
| 核验 | `docs/wire/verify_closure_replay.py` + `_common/_expect*/_payloads/_payload_handlers` | 逐记录独立重推（零生产导入） |
| 核验 | `docs/wire/verify_closure_fidelity.py` + `verify_closure_scan*.py` | 核验器自带扫描器的独立复扫 + 15 面负例矩阵 + 域保真状态 |
| 核验 | `docs/wire/verify_closure_independent.py` | 独立折叠/域状态/supports/counts/无 provenance |
| 核验 | `docs/wire/verify_closure_determinism.py` | 双跑逐字节 + 稳定投影 + 无环境字段 |
| 测试 | `wire/tests/test_closure_records.py` / `test_closure_mutations.py` / `test_closure_review.py` / `test_closure_fidelity.py` / `test_closure_isolation.py` | 16+22+3(21 sub)+8(33 sub)+3 项，共 52 passed / 54 subtests，含复核 21 错件与 R5 隔离 |
| 证据 | `docs/wire/closure-pilot-verification.json` | 数字、产物 SHA、合同版本、核验矩阵 |

产物（本地可再生，`script_model/_out/` 已 gitignore）：
`script_model/_out/closure_pilot_p1/` 下 `closure_records.jsonl`（342 行）、
`closure_cards.jsonl`（12 行=8 root+4 domain）、`closure_run.json`。

## 二、闭合结果（实测）

| 维度 | 值 |
|---|---|
| Ω | 342（R_open 267 + D 75） |
| 认领记录 | 342；unclaimed=0；无发明键、无重复、无环 |
| 请求根卡 | 8/8 closed |
| 域行 | 4/4 closed（AddCodeList 22、EnableChangeCode 50、TRUE 1、bit.band 2） |
| R_base | 5/5 pass |
| run 计数 | root_total=272、root_open=267、root_base=5、domain_keys=75、base_pass=5、base_fail=0、cards_audit_failed=0 |
| 退出码 | 0 |
| 合同版本 | criteria-v4 / primitives-v2 / fields-v3 / roster_sha256=5255fd38… |

义务分布：O-REPR-STRUCT 131、O-DEP 67、O-IDENT 59、O-DECL-ATTR 39、O-REG 17、
O-TRIGGER 8、O-FIDELITY 8、O-OPERATION 4、O-CONDITION 3、O-LIMIT 2、O-ACTION 1、
O-COST 1、O-TARGET 1、O-DURATION 1。
表示分布：struct_slot 131、dep_record 67、identity_proof 59、decl_slot 39、
lifecycle_record 17、code_slot 8、fidelity_report 8、handler_function 8、
limit_slot 2、value_expression 1、action_ref 1、duration_slot 1。

## 三、核验矩阵

| 面 | 命令（仓库根） | 结果 |
|---|---|---|
| CLI 全量 | `python -m script_model.cli wire-closure --out script_model/_out/closure_pilot_p1` | exit 0，342/342，8/8，4/4 |
| 字段合同闸 | 四个入口内部首调 `verify_closure_contract.validate` | 正控制空失败集 |
| 守恒/base | `python script_model/docs/wire/verify_closure_rows.py` | omega=342 base=5 claimed=342 unclaimed=0 failures=none |
| 逐记录回放 | `python script_model/docs/wire/verify_closure_replay.py` | records=342 failures=0 |
| 保真独立复扫 | `python script_model/docs/wire/verify_closure_fidelity.py` | cards=8 faces=15 failures=none |
| 独立折叠 | `python script_model/docs/wire/verify_closure_independent.py` | cards=12 closed=8 claimed=342 failures=none |
| 双跑 | `python script_model/docs/wire/verify_closure_determinism.py` | exit=0，两文件逐字节一致，run 稳定投影一致 |
| 回归 | `python -m pytest script_model/wire/tests -q` | 456 passed, 280 subtests passed；闭包子集 52 passed / 54 subtests |
| 复核错件 | 21 项产物错件 × 四入口 | 全部 exit 1；正控制全绿 |
| 保真面 | 15 面（含复核四探针） | 全部拒收（report=None），正控制全绿 |
| 隔离 | 注入单卡/单域构造异常、域保真失败 | audit_failed/gap_listed 落账，健康卡继续，exit 1 |

## 四、复跑与归档

1. `python -m script_model.cli wire-closure --out script_model/_out/closure_pilot_p1`
2. 依次跑上表四件 verifier + determinism。
3. 归档 `review_outputs/closure-<commit>/`：本报告、`closure-pilot-verification.json`、
   五件核验器输出日志、三件产物与 SHA256 清单、复核错件重放输出。

## 五、披露与边界

1. **D 域保真的表示**：utility.lua 无 O-FIDELITY 记录（不在 Ω），域保真结论
   落在 domain 行 `failures{stage:fidelity}` 并由 fold 传播 `domain_open`；
   核验器用自带扫描器逐域函数复核该结论。
2. **参数型 handler**：`SetCondition(condition)` 解析到 `Auxiliary.TRUE`
   （默认赋值 + 无调用实参覆盖），deps 含绑定赋值实例键；`SetValue(code)`
   走已批准的标量分支，ABI 绑定注记由调用实参独立复算。若复核认为默认赋值
   不足以证明 handler 身份，该键应转 gap。
3. **保真子集**：支持 function/local/assign/if(elseif/else)/for-in/return/
   call 语句与 Name/ConstRef/Lit/BinOp/UnOp/Paren/Field/Index/方法调用/调用/
   表构造/Vararg 表达式；子集外拒绝闭合（不是静默通过）。全池扩产前需扩子集。
4. **核验器导入边界**：rows/replay/independent 零生产导入；fidelity 使用
   `docs/wire/verify_closure_scan*` 自带扫描器（不导入生产 parser/构造器）。
5. **审计口径**：`audit_failed` 仅在构造异常（逐卡/逐域回滚）时产生；记录
   缺失（含 FIDELITY 缺失）为 `gap_listed`。核验器对 `audit_failed` 行要求
   claimed=0 且 failures 指明该卡/域。
6. **产物不入库**：三件产物与日志在 `script_model/_out/`；入库的是代码、
   核验器与 `closure-pilot-verification.json`。
7. 本轮未做扩池、评分或 GA 接线；v8 与既有总账只读。
