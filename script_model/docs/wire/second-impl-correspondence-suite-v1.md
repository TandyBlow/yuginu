# 对应 + 内容核验套件 · 状态索引（v1，2026-11-17）

本文件只是**索引与现状表**，不构成验收、不改变任何既有结论。每一行的判据、失败出口、
样本与「不表示什么」都在对应分文件里，必须连读。

主线程完成报告：`g4b-r9-completion-report-v1.md`（判据／控制／数字来源／边界汇总；
不含新判据，不代选裁定）。待裁定事项登记：`decision-register-v1.md`（范围、选项材料、
被阻塞工作；不代选）。阻塞状态审计：`blocked-state-v1.md`（同一阻塞三轮以上；未完成）。

## 1 已交付的判据套件

| 分文件 | 覆盖 | 判定规模 | 结果 | 证据 |
| --- | --- | --- | --- | --- |
| `second-impl-correspondence-v1.md` | 切片 S：语句位冒号调用 ↔ 账本行 | 25 脚本 / 568 调用 | 对应 568 proven（语句锚 566 + C3' 枚举锚 2）；内容 545 proven / 23 unjudged；控制 K1–K5、K10 全捕获 | `second-impl-correspondence-v1.json` |
| `second-impl-calibration-correspondence-v1.md` | G-dynamic 268 + G-review 72 校准集 | 340 站点 / 24,337 调用节点 | 340/340；反向 0 差异；K6–K9 全捕获 | `second-impl-calibration-correspondence-v1.json` |
| `second-impl-pool-correspondence-v1.md` | 全池 `Call`/`Invoke` 行 | 680,863 | 双向 0 差异；并留证 endpoint 862,979 口径问题 | `second-impl-pool-correspondence-v1.json` |
| `second-impl-node-correspondence-v1.md` | 全池 14 类源码节点行 | 1,160,898 | 逐行命中；14 类计数相等 | `second-impl-node-correspondence-v1.json` |
| `second-impl-dep-content-v1.md` | 全池合同终点 O-DEP | 341,604 欠义务调用 | 目标/实参 0 冲突；25,136 实参槽未判 | `second-impl-dep-content-pool-v1.json` |
| `second-impl-decl-content-pool-v1.md` | 全池 O-DECL-ATTR | 226,639 | 实参 0 冲突；`effect_binding` **228 冲突**（60 脚本） | `second-impl-decl-content-pool-v1.json` |
| `second-impl-duration-limit-content-v1.md` | 全池 O-DURATION / O-LIMIT | 19,851 | 19,770 proven / 81 unjudged / 0 failed | `second-impl-duration-limit-content-v1.json` |
| `second-impl-roles-content-v1.md` | 全池 O-CONDITION / TARGET / OPERATION / COST | 65,199 | 63,307 proven / 1,892 unjudged / 0 failed | `second-impl-roles-content-v1.json` |
| `second-impl-roles-library-handlers-v1.md` | 角色族公共库 handler 扩展 | 1,890 | 1,890 proven；2 参数型未判；0 failed（合计 65,197 / 2） | `second-impl-roles-library-handlers-v1.json` |
| `second-impl-literal-args-v1.md` | O-DEP / O-DECL 字符串与 `nil` 字面量实参 | 25,156 槽 | 25,156 全部 proven；0 冲突 | `second-impl-literal-args-v1-dep.json`、`second-impl-literal-args-v1-decl.json` |
| `contract-domain-reconciliation-v1.md` | 合同外方法 1,027 / 167 口径对账 | 275,159 实例 / 167 方法 | 1,027=1,026 具名+`None`；A 复现 167/4,981；交集 160；7 个 `bit.*` 有身份记录；不代选 | `contract-domain-reconciliation-v1.json` |
| `second-impl-decl-chain-calls-v1.md` | O-DECL-ATTR 链式收尾调用纳入 | 4 条 | 4 条实参 proven；`binding_null` 31,551→31,555（与字段类型统计对齐）；`shape_out` 0 | `second-impl-decl-chain-calls-v1.json` |
| `second-impl-dep-lua-std-v1.md` | O-DEP 终点表扩展（lua_std + 库别名） | 128 条 | 128/128 proven；表外 734→606；604 条冒号/点号等价未判、2 条 lib_ref 未判 | `second-impl-dep-lua-std-v1.json` |
| `second-impl-payload-keys-v1.md` | 全池 payload 必填键存在性 | 2,237,095 representation | 必填键缺失 0；13 种载荷类型全部可解析；`(opt)` 正确放宽 | `second-impl-payload-keys-v1.json` |
| `second-impl-delivery-targets-v1.md` | deps 目标 / `target_refs` / 版本值 | 1,957,892 deps；64,181 refs | 失败全 0；版本值匹配合同；roster SHA 仅核格式 | `second-impl-delivery-targets-v1.json` |
| `target-refs-key-space-v1.md` | `target_refs.key` 键空间核对 | 64,181 refs | 100% 函数根键；ptr 全等于键指针；0 命中账本实例键；目标函数 59,514 全存在、SHA 一致；待裁定 | `target-refs-key-space-v1.json`、`target-refs-targets-v1.json` |
| `second-impl-identity-objects-v1.md` | representation `identity` 对象 | 2,237,095 | 键集/路径/SHA/函数全过；失败 0 | `second-impl-identity-objects-v1.json` |
| `second-impl-manifest-families-v1.md` | manifest `by_family` 逐族对账 | 13,224 卡 / 117,764 族 | 不一致 0／0 | `second-impl-manifest-families-v1.json` |
| `second-impl-manifest-source-v1.md` | manifest 路径覆盖与源 SHA | 13,224 路径 | 缺/多 0／0；SHA 不符 0 | `second-impl-manifest-source-v1.json` |
| `second-impl-record-keys-v1.md` | 记录与 evidence 键集精确匹配 | 2,237,095 | 顶键集/evidence 不符 0／0 | `second-impl-record-keys-v1.json` |
| `second-impl-summary-families-v1.md` | summary `by_family` 三面对账 | 15 族 | claimed/total/算术不一致 0／0／0 | `second-impl-summary-families-v1.json` |
| `second-impl-call-only-anchor-pool-v1.md` | C3' 池级：全调用函数枚举锚点 | 1,209 函数 / 1,485 语句 | 全部锚定；跳过同名/嵌套 0／0；不匹配/缺根/多根 0／0／0 | `second-impl-call-only-anchor-pool-v1.json` |
| `second-impl-function-anchors-v1.md` | 顶层函数下标锚定覆盖 | 93,607 函数 | 语句锚 92,398 + 枚举锚 1,209；无锚 0；未知种类 0 | `second-impl-function-anchors-v1.json` |
| `second-impl-block-anchors-v1.md` | 语句块下标锚定覆盖（递归，含 FuncLit 体） | 163,323 块 | 语句锚 147,588 + 枚举锚 15,695 + 前缀锚 1；含调用无锚 0；无锚 39 均不含调用 | `second-impl-block-anchors-v1.json` |
| `unrecorded-positions-full9-v1.md` | 剩余未记录源码位点归因 + 逐位置核验 | 253 位点 / 262 调用 | 131 调用账本欠而缺记录（时长 127/限制 1/处理 1/注册 2）；131 调用不在账本（身份 81/注册 50）；0 误分类 | `unrecorded-positions-full9-v1.json`、`unrecorded-positions-verify-v1.json` |
| `acceptance-q7-impact-v1.md` | Q-§7 对逐脚本验收判定的影响 | 136 blocked 卡 | 全部为 Q-§7 原因；按待裁定处理则 0 blocked / 13,181 unverified / 43 clean | `acceptance-q7-impact-v1.json` |
| `second-impl-struct-call-names-v1.md` | 全池结构载荷 `name` 对账 | 663,743 行 | name 不符 0；literal/const_ref/op 非空 0／0／0 | `second-impl-struct-call-names-v1.json` |
| `second-impl-struct-child-keys-v1.md` | `child_keys` 与 schema 字段集对账 | 1,143,778 行 | 缺 required **963**（ForIn 418/ForNum 264/FuncLit 141/Goto 82/Label 58）；多余 0 | `second-impl-struct-child-keys-v1.json` |
| `second-impl-struct-binop-op-v1.md` | 结构载荷 `op` 全池对账 | 227,795 行 | `op` 不符 0；源码指针未命中 0 | `second-impl-struct-binop-op-v1.json` |
| `summary-manifest-hash-v1.md` | summary `manifest_sha256` 约定 | 13,224 行 manifest | 字段匹配无换行拼接，不匹配文件 SHA；算术自洽；待裁定 | `summary-manifest-hash-v1.json` |
| `second-impl-identity-local-rules-v1.md` | 全池 O-IDENT 本地规则 | 242,349 | 241,519 proven；**239 链头冲突**（60 脚本） | `second-impl-identity-local-rules-v1.json` |
| `second-impl-lifecycle-registration-v1.md` | 全池 O-REG 生命周期 | 38,353 唯一生命周期 | 38,266 proven / 87 unjudged / 0 failed；assembly 224,991 键全有效 | `second-impl-lifecycle-registration-v1.json` |
| `second-impl-trigger-code-slot-v1.md` | 全池 O-TRIGGER 码槽 | 699 条记录 | code/effect_type 699/699 proven | `second-impl-trigger-code-slot-v1.json` |
| `second-impl-action-ref-v1.md` | 全池 O-ACTION 记录 | 418 条记录 | 终点与实参 418/418 proven | `second-impl-action-ref-v1.json` |
| `second-impl-effects-correspondence-v1.md` | 全池 `/effects/N` 行 | 38,453 | 38,375 proven / 78 unjudged（公共库返回）/ 0 failed | `second-impl-effects-correspondence-v1.json` |
| `second-impl-identity-structural-v1.md` | 全池 O-IDENT 链结构 | 361,517 | 结构 361,517 全过；35 条链尾例外（观测）；语义仍不判 | `second-impl-identity-structural-v1.json` |
| `second-impl-identity-receiver-v1.md` | 全池 O-IDENT 接收者语法形态 | 361,517 | 360,943 proven / 574 ambiguous / 0 failed | `second-impl-identity-receiver-v1.json` |
| `second-impl-identity-kind-v1.md` | O-IDENT `recv_kind` 可证子集 | 249,276 | 全部 proven；112,241 未判（ABI） | `second-impl-identity-kind-v1.json` |
| `second-impl-artifacts-identity-v1.md` | V2 表示库 + `/source` 行身份 | 13,224 | 全部通过；76 个 partial 各恰 1 个 `lib_created_effect` 未归因节点 | `second-impl-artifacts-identity-v1.json` |
| `second-impl-ledger-integrity-v1.md` | 冻结总账 + backlog 一致性 | 1,212,575 行 / 2,694,607 条 | 六维自洽；17/17 组计数与卡数相等 | `second-impl-ledger-integrity-v1.json` |
| `second-impl-closed-status-v1.md` | closed 状态：translated ↔ v8 原子 / not_applicable | 20,161 + 27,016 | translated 20,161 全配对 v8 原子（23,162 全覆盖）；NA 无 closure 记录 | `second-impl-closed-status-v1.json` |
| `second-impl-atoms-content-v1.md` | v8 原子族 API 与位置 | 23,162 | API/身份/行号全过；22 条函数字面量行号未判 | `second-impl-atoms-content-v1.json` |

**共同前提**：`Call`/`Invoke` 与 14 类节点的位置对应已由前四行证明；内容判据只在这之后读记录。
**共同边界**：对应成立 ≠ 内容正确；内容 proven ≠ 未受检字段正确。

## 2 代码（`script_model/docs/wire/slice_stage/`）

| 模块 | 职责 |
| --- | --- |
| `correspondence_map.py` + `_const` / `_stmt` / `_map_call` | 源码 AST → V2 指针（P-1…P-6 可执行版） |
| `correspondence_source.py` | 切片 S 的源码事实与实参分类 |
| `correspondence_data.py` | zip / 账本 / 交付 / 合同只读取数 |
| `correspondence_checks.py` / `_content.py` | 切片 S 的 C1–C8 |
| `correspondence_reverse.py` | 反向覆盖 |
| `correspondence_controls*.py` | K1–K5 负控制 |
| `correspondence_calibration*.py` | 校准集 T1–T4、K6–K9 |
| `correspondence_pool.py` / `correspondence_nodes.py` | 全池调用行 / 14 类节点行 |
| `correspondence_dep*.py` | O-DEP 内容 |
| `correspondence_decl*.py` | O-DECL-ATTR 内容 + `effect_binding` |
| `correspondence_binding.py` | 指针块路径的词法可见性 |
| `correspondence_slots*.py` | O-DURATION / O-LIMIT |
| `correspondence_roles*.py` | O-CONDITION / TARGET / OPERATION / COST |
| `correspondence_identity.py` | O-IDENT 本地规则 |
| `correspondence_lifecycle.py` | O-REG 生命周期 |
| `correspondence_trigger.py` | O-TRIGGER 码槽 |
| `correspondence_action.py` | O-ACTION 记录 |
| `correspondence_effects.py` | `/effects/N` 行对应 |
| `correspondence_identity_struct.py` | O-IDENT 链结构 |
| `correspondence_identity_receiver.py` | O-IDENT 接收者语法形态 |
| `correspondence_identity_kind.py` | O-IDENT `recv_kind` 可证子集 |
| `correspondence_artifacts.py` | V2 表示库 + `/source` 行 |
| `ledger_integrity.py` | 总账 + backlog 一致性 |
| `ledger_translated_atoms.py` / `ledger_status_consistency.py` | closed 状态 |
| `atoms_content.py` | v8 原子内容 |
| `contract_domain_reconcile.py` | 合同外方法 1,027 / 167 口径对账（只读） |
| `payload_key_audit.py` | payload 必填键存在性审计（只读） |
| `delivery_target_audit.py` | deps 目标 / `target_refs` / 版本值审计（只读） |
| `target_refs_existence.py` | `target_refs.key` 形态与存在性核对（只读） |
| `target_refs_targets.py` | `target_refs` 目标函数与脚本 SHA 核对（只读） |
| `identity_object_audit.py` | representation `identity` 对象审计（只读） |
| `manifest_family_audit.py` | manifest `by_family` 逐族对账（只读） |
| `manifest_source_audit.py` | manifest 路径覆盖与源 SHA（只读） |
| `record_keys_audit.py` | 记录/evidence 键集精确审计（只读） |
| `summary_family_audit.py` | summary `by_family` 三面对账（只读） |
| `summary_manifest_hash.py` | summary `manifest_sha256` 约定核对（只读） |
| `struct_call_names.py` | 全池结构载荷 name 对账（只读） |
| `struct_child_keys_audit.py` | `child_keys` 与 schema 字段集对账（只读） |
| `struct_binop_op.py` | BinOp 结构载荷 `op` 对账（只读） |
| `call_only_anchor_pool.py` | C3' 池级全调用函数锚点（只读） |
| `function_anchor_pool.py` | 顶层函数下标锚定覆盖（只读） |
| `block_anchor_pool.py` | 语句块下标锚定覆盖（只读） |

单测：`python -m pytest script_model/docs/wire/tests/ -q`（191 项）。

## 3 本轮发现的真实缺陷（留证，未修）

| 缺陷 | 规模 | 证据 |
| --- | --- | --- |
| `effect_binding` / `identity chain[0]` 绑到调用点不可见或更晚的同名声明 | 228 + 239 条，60 个脚本 | 两族交叉确认；三例人工核对源码 |
| `mask_members` 在含减法的掩码上只列减号之后的项 | 67 条 | 观测保留；语义待裁定，未判 |

**未修原因**：`script_model/wire/` 生产代码冻结，改动需用户裁定。
**裁定准备**：`ruling-binding-scope-defect-v1.md`（A 修生产 / B 后处理改记录 / C 保留为已知未完成；
只列选项与影响，不代选）。

## 4 尚未覆盖（按规模）

| 族 / 项 | 规模 | 缺什么 |
| --- | --- | --- |
| `O-IDENT` 运行时种类 | 112,241 条未判（249,276 条可证子集已核） | ABI 参数/返回角色 / A-3 |
| `O-TRIGGER` 其余 | 32,881 条 `same_ptr` | 码册范围（Q7）；`code_class` 规则 |
| `O-ACTION` 其余 | 9,976 条 `same_ptr` | 动作原子表（Q8） |
| `O-FIDELITY` | 13,224 | 记录形态裁定 |
| `O-FIDELITY` 交付记录形态 | 13,224 | 记录形态裁定（账本行已核） |
| `/effects/N` 非直接创建 | 78 | Q-§7 公共库返回效果 |

## 5 复现

每个分文件 §复现 给出各自命令；统一入口：

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.<module> --out <dir>
```

全池耗时：调用对应 ~2m40、节点对应 ~3m、O-DEP ~4m、O-DECL-ATTR ~3m50、
O-DURATION/LIMIT ~2m45、角色族 ~4m24、O-IDENT ~3m05、O-REG ~2m49、O-TRIGGER ~2m44、O-ACTION ~2m50、`/effects` ~2m21、O-IDENT 结构 ~2m40、O-IDENT 接收者 ~2m39、O-IDENT recv_kind ~2m40、表示库身份 ~11s、总账一致性 ~59s。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
