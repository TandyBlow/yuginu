# 语义表示基础层与首批整卡翻译闭合试点——交付报告（送独立复核）

计划口径：`closure-pilot-plan.md` v2.5（复核通过，材料包
`review_outputs/closure-pilot-plan-v2/`）；冻结合同：
`script_model/docs/wire/closure_contract/`（manifest 逐件 SHA 闸，本轮未改动）。
本报告覆盖计划 §八 第 2–3 步：按 P1→P8 构造闭合记录、四个依赖函数域、
CLI + 四件 verifier + 突变与双跑。**结论：8 张请求根卡 closed、Ω 全域
unclaimed=0、R_base 5 项 pass、退出码 0**，送独立复核；全池扩产、G-dynamic/
G-review、评分/GA 接线均不在本轮。

## 一、交付物

| 类别 | 文件 | 职责 |
|---|---|---|
| 输入闸 | `wire/closure_inputs.py` | 合同 SHA 闸、Ω/R_base/roster 边、冻结总账行装载与守恒输入侧断言 |
| 构造 | `wire/closure_structure.py` | O-REPR-STRUCT：node_kind/child_keys/op/literal/const_ref/name 照录 |
| 构造 | `wire/closure_identity.py` | O-IDENT：identity_rules_v2 逐条求值 + 语境链（handler 装配点/调用点/绑定点/定义点） |
| 构造 | `wire/closure_deps.py` | O-DEP：原语合同查表、实参事实、域目标带 path/function/SHA |
| 构造 | `wire/closure_declarations.py` | O-DECL-ATTR/TRIGGER/LIMIT/DURATION：role+效果绑定+父结构委托、码册+装配语境、count/scope、reset 掩码 |
| 构造 | `wire/closure_handlers.py` | O-CONDITION/COST/TARGET/OPERATION：定义引用（含 Field 形 handler）+形参照录+体内域键依赖；标量/参数载荷走 value_expression 委托 |
| 构造 | `wire/closure_lifecycle.py` | O-REG：creation/assembly/registration/runtime_context 四关系独立取证，总账行只作 `source_ledger_refs` |
| 构造 | `wire/closure_actions.py` | O-ACTION：wired=v8 atom_ref（逐字段锁）；非 wired=action_ref（原语+实参+reason/effect_note） |
| 装配 | `wire/closure_fold.py` / `closure_run.py` / `closure_runmeta.py` | 逐卡/逐域折叠、base 核验、run 计数与七件输入 SHA、退出码 0/1/2、稳定投影 |
| CLI | `cli_wire.py` + `cli_phases.py` | `python -m script_model.cli wire-closure --out <dir> [--expect-build-zip-hash]` |
| 核验 | `docs/wire/verify_closure_rows.py` | 键守恒互斥分割、base_verified 与 roster 逐条对账（atom/exemption 两态） |
| 核验 | `docs/wire/verify_closure_replay.py` + `_common.py` + `_payloads.py` + `_payload_handlers.py` | 逐记录独立重推：源 ptr/SHA、13 类载荷逐字段、deps 闭合、target_refs 身份（零生产导入） |
| 核验 | `docs/wire/verify_closure_fidelity.py` | R 八卡全函数+D 四域函数的 Lua×V2 逐语句逐表达式对账；12 面负例矩阵 |
| 核验 | `docs/wire/verify_closure_independent.py` | 独立重算折叠/域状态/supported_domains/run counts/无 provenance 字段 |
| 核验 | `docs/wire/verify_closure_determinism.py` | 双跑逐字节 + 稳定投影（去 `inputs.source_db`）+ 无环境字段 |
| 测试 | `wire/tests/test_closure_records.py` / `test_closure_mutations.py` | 16+22 项：正控制、15 项产物级、21 项记录级语义负例 |
| 证据 | `docs/wire/closure-pilot-verification.json` | 本轮数字、产物 SHA、合同版本、核验矩阵 |

产物（本地可再生，`.gitignore` 覆盖 `script_model/_out/`）：
`script_model/_out/closure_pilot_p1/` 下 `closure_records.jsonl`（342 行）、
`closure_cards.jsonl`（12 行=8 root+4 domain）、`closure_run.json`。

## 二、闭合结果（实测）

| 维度 | 值 |
|---|---|
| Ω | 342（R_open 267 + D 75） |
| 认领记录 | 342；unclaimed=0；无发明键、无重复认领 |
| 请求根卡 | 8/8 closed |
| 域行 | 4/4 closed（AddCodeList 22、EnableChangeCode 50、TRUE 1、bit.band 2） |
| R_base | 5/5 pass（4 exemption + 1 atom_ref；逐条与 roster 对账） |
| run 计数 | root_total=272、root_open=267、root_base=5、domain_keys=75、base_pass=5、base_fail=0 |
| 退出码 | 0（`unclaimed=0` 且 8/8 closed 且 base 全 pass） |
| 合同版本 | criteria-v4 / primitives-v2 / fields-v3 / roster_sha256=5255fd38… |

义务分布（记录数）：O-REPR-STRUCT 131、O-DEP 67、O-IDENT 59、O-DECL-ATTR 39、
O-REG 17、O-TRIGGER 8、O-FIDELITY 8、O-OPERATION 4、O-CONDITION 3、O-LIMIT 2、
O-ACTION 1、O-COST 1、O-TARGET 1、O-DURATION 1。
表示分布：struct_slot 131、dep_record 67、identity_proof 59、decl_slot 39、
lifecycle_record 17、code_slot 8、fidelity_report 8、handler_function 7、
limit_slot 2、value_expression 2、action_ref 1、duration_slot 1。

## 三、核验矩阵

| 面 | 命令（仓库根） | 结果 |
|---|---|---|
| CLS 全量 | `python -m script_model.cli wire-closure --out script_model/_out/closure_pilot_p1` | exit 0，342/342，8/8，4/4 |
| 守恒/base | `python script_model/docs/wire/verify_closure_rows.py` | omega=342 base=5 claimed=342 unclaimed=0 failures=none |
| 逐记录回放 | `python script_model/docs/wire/verify_closure_replay.py` | records=342 failures=0 |
| 保真 | `python script_model/docs/wire/verify_closure_fidelity.py` | cards=8 faces=12 failures=none |
| 独立折叠 | `python script_model/docs/wire/verify_closure_independent.py` | cards=12 closed=8 claimed=342 failures=none |
| 双跑 | `python script_model/docs/wire/verify_closure_determinism.py` | exit=0 两文件逐字节一致，run 稳定投影一致 |
| 回归 | `python -m pytest script_model/wire/tests -q` | 440 passed, 226 subtests passed |
| 突变 | 产物级 15 + 记录级 21 + 保真面 12 | 全部拒收（exit 1 / report=None），正控制全绿 |

突变覆盖：重复认领、发明键、base 键冒充认领、漏记录、依赖越 Ω、豁免无
basis、折叠计数篡改、域行缺失、root 状态/supported_domains/counts/provenance
篡改、base atom SHA/basis/总账原文篡改（15 项）；结构 op/字面量、身份规则/
链、原语/域依赖、handler 形参、码册 code、limit scope、duration 掩码、
lifecycle assembly、action 原语、decl role、value_expression、evidence
ptr/SHA、identity 对象 SHA、target_refs ptr/SHA、deps 越界/未知域/未知 kind
（21 项）；运算符/字面量/常量/实参顺序/漏表达式/漏语句/绑定换名/分支条件/
隐式 self + 域函数三类（12 面）。

## 四、复跑与归档

1. `python -m script_model.cli wire-closure --out script_model/_out/closure_pilot_p1`
2. 依次跑上表四件 verifier + determinism。
3. 归档 `review_outputs/closure-<commit>/`：本报告、`closure-pilot-verification.json`、
   五件核验器输出日志、`closure_records/cards/run` 三件产物与 SHA256 清单。

## 五、披露与边界（供复核裁量）

1. **两条参数型 handler**：`Auxiliary.EnableChangeCode` 内
   `e1:SetCondition(condition)`（utility.lua:443）与 `e1:SetValue(code)`（:444）
   的 handler 是形参，站点上无单一定义可解析；记为 `value_expression`
   （expr_kind/name + parent_struct 委托，父调用 O-REPR-STRUCT 键闭合，
   形参 ABI 绑定见 primitive 合同 `Auxiliary.EnableChangeCode` 条目）。函数值
   的真正落点由 O-DEP 的 E4 边（`condition=Auxiliary.TRUE` 默认实参）与其
   目标键闭合。若复核认为 O-CONDITION 只允许 `handler_function`，这两键应
   转 gap 而非 translated——列入复核确认项。
2. **O-FIDELITY 子集**：Lua 侧扫描器（`closure_fidelity.py`）支持
   function/local/assign/if/for-in/return/call 与 Name/ConstRef/Lit/BinOp/
   Field/Index/DynIndex/Invoke/Call 表达式；子集外构造返回拒收而非静默通过。
   试点 8 卡 + 4 域函数实测无越界构造；全池扩产前需先扩子集。
3. **保真核验器的导入边界**：`verify_closure_rows/replay/independent` 零生产
   导入；`verify_closure_fidelity` 复用 `wire/closure_fidelity*.py`（该模块
   是本阶段为核验目的自建的独立 Lua 扫描器，不是转换器 parser）。
4. **O-REG 的 `source_ledger_refs`**：按字段合同“仅来源证据、可为空”，
   `/effects/N` 行带 1 条 ledger_ptr，调用行 O-REG 为空数组；表示本体为
   creation/assembly/registration/runtime_context 四关系，未用总账行充数。
5. **产物不入库**：三件产物与日志在 `script_model/_out/`（gitignored），
   入库的是代码、核验器与 `closure-pilot-verification.json`；复核方按第四节
   命令本地复跑即可得到同字节产物（双跑已验证）。
6. **域边界**：本轮未发现 roster 外的开放依赖目标；若复核发现 P2 边界回报
   缺失，按计划保持 gap 而不扩 Ω。
7. 本轮未产生任何 closed 判定之外的扩池、评分或 GA 行为；v8 与既有总账只读。
