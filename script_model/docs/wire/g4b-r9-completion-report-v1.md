# `G-4b`／`R-9` 主线程完成报告（v1，2026-11-18）

本文件按 `project-goal-pi-v1.md` 的「完成后必须报告」要求，汇总本接任批次对断点
**「给定源码里某一次调用，账本里哪一行才是它」** 的判据、执行、控制、数字来源与边界。
它不重开任何已收口子稿，不改冻结合同，不改 `script_model/wire/`，不代选任何未决裁定。

状态词按 `handover-state-v1.md` §三：**已执行**只指本文件列出的范围，不等于全池完成；
**沿用**指已提交证据、本回合未重跑。

## 1 判据与失败出口（切片 S，本回合重跑）

判据全文与论证见 `second-impl-correspondence-v1.md` §2–§3。本回合重跑输入身份与结果：

| 项 | 值（`[本轮实测]`） |
| --- | --- |
| zip SHA-256 | `daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef` |
| 账本 SHA-256 / 行数 | `83c2502983c9cbfeed6bc1ef07a8b2eef7743c903b071089c589de23b53d8ae8` / 1,212,575 |
| 切片 | 25 脚本（`sorted(script/c*.lua)[:25]`），568 次调用 |
| 重跑产物 | `calls.jsonl` SHA-256 `6c98011458ce17d2208cf922734367bec5c7c79cafd1b2d2b61a43e79b8b314c`；`summary.json` SHA-256 `e437185eb033f0b2b1993b43e173a8ddc9596974802582b40a009ec094996ce3`（双跑逐字节相同；C3' 增补后） |

| 判据 | 定义（摘要） | 失败出口 | 控制编号 | 执行状态 |
| --- | --- | --- | --- | --- |
| **C1 版本闸** | 脚本 sha256 等于该脚本每条账本行的 `source_sha256` | `C1_row_sha_mismatch` | 无专项控制 | 已执行，0 冲突 |
| **C2 函数根** | 声明名脚本内唯一且不同名于嵌套函数 | `duplicate_function_name`／`name_collides_with_nested_function`（退出切片） | 无专项控制 | 已执行，0 退出 |
| **C3 序号锚定** | 同函数每条非调用语句在对应 `/body/body/<i>` 恰有一行且 kind 相符 | `C3_anchor_absent`／`C3_anchor_kind_mismatch` | 无专项控制 | 已执行，锚点 177/177 一致 |
| **C3' 枚举锚定** | 全调用函数：语句根 `/body/body/<i>/expr`（i=0..n-1）在账本恰各一行 Invoke | `C3_enumeration_mismatch` | **K10**（删行 → 显式失败） | 已执行，2 次调用转为枚举锚定；`index_not_anchored` 0 |
| **C4 位置与字段** | 独立算出的指针上恰有一行，且 function／kind／method／receiver／span 全符 | `C4_row_absent`／`C4_row_multiple`／`C4_function_field_mismatch`／`C4_kind_mismatch`／`C4_method_mismatch`／`C4_receiver_mismatch`／`C4_span_mismatch` | **K5**（挪行 → `C4_row_absent`） | 已执行，568/568 |
| **C5 置换歧义** | 两调用在账本可检字段全同则拒绝判为同一次出现 | `C5_swap_ambiguous` | 无专项控制 | 已执行，0 组 |
| **C6 取键** | 该行 `O-REPR-STRUCT` 恰 1 条；交付中该 `id` 记录恰 1 条且指针/摘要一致 | `C6_key_absent`／`C6_key_multiple`／`C6_record_absent`／`C6_record_multiple`／`C6_record_obligation_mismatch`／`C6_record_ptr_mismatch`／`C6_record_sha_mismatch` | **K1**（删记录 → `C6_record_absent`） | 已执行，568/568 |
| **C7 结构载荷** | 恰 1 个 `struct_slot`，`node_kind`／`name`／`child_keys` 与源码形态一致 | `C7_representation_count`／`C7_representation_kind`／`C7_struct_node_kind`／`C7_struct_name`／`C7_struct_child_keys` | 无专项控制 | 已执行，568/568 |
| **C8 终点与实参** | 合同终点调用的 `O-DEP` 目标、实参数目/slot/ptr/kind/值逐一相符 | `C8_dep_absent`／`C8_dep_multiple`／`C8_dep_not_owed`／`C8_endpoint_mismatch`／`C8_argc_mismatch`／`C8_arg_slot_mismatch`／`C8_arg_ptr_mismatch`／`C8_arg_kind_mismatch`／`C8_arg_literal_mismatch` | **K2**（错参 → `C8_arg_literal_mismatch`）、**K3**（错目标 → `C8_endpoint_mismatch`） | 已执行：545 proven／0 failed／23 unjudged（方法不在合同终点） |
| **C9 反向覆盖** | 账本每条 `Invoke` 行必须落回源码同一位置 | `C9_row_without_source`／`C9_index_out_of_range`／`C9_function_without_source` | **K4**（增行 → `C9_row_without_source`）、**K5**（挪行 → 同时触发） | 已执行：568 命中／无出处 0／表外 12 函数 + 3 形态 |

「充分」的论证链（`second-impl-correspondence-v1.md` §3）：映射由源码 AST 确定且不含账本取值 →
函数名唯一 + 语句下标唯一 ⇒ 单射 → JSON 指针在单一文档内定位唯一节点 → C4 五字段来自源码侧
独立预期 → C3 锚定下标、C9 堵住"凭空增加" → C5 对不可分辨的互换如实记未证。
**前提**：源码位置 → V2 指针的映射约定就是生产实际使用的约定；本批只做数据检验（568/568、反向 0 无出处），
**不是演绎证明**，不能排除小范围巧合一致。

## 2 按优先级五步的执行状态

| 步骤 | 交付 | 证据 | 结果 | 状态 |
| --- | --- | --- | --- | --- |
| 1 判据定义 + 失败出口 + 纸面控制 | `second-impl-correspondence-v1.md` §2–§4 | 同左 | C1–C9、C3' 全定义；K1–K5、K10 设计 | 已执行（本回合重跑） |
| 2 有限语义切片 | 同上 §1、§5 | `calls.jsonl` / `summary.json` | 25 脚本 / 568 调用；对应 568 proven；内容 545 proven / 23 unjudged / 0 failed | 已执行（本回合重跑） |
| 3 四类负控制 | 同上 §4 | 控制输出 | 漏译 K1、错参 K2、错目标 K3、增译 K4、错位置 K5、枚举锚点 K10：**6/6 捕获** | 已执行（本回合重跑） |
| 4 接回 G-dynamic 268 + G-review 72 | `second-impl-calibration-correspondence-v1.md` | `sites.jsonl` SHA `7aecefc6…c95a`；`summary.json` SHA `9782677c…0d5` | 340 站点全覆盖；T1–T4 340/340；24,337 节点双向 0 差异；K6–K9 全捕获 | 已执行（本回合重跑，产物与已提交证据逐字节相同） |
| 5 按缺口族扩展 | `second-impl-correspondence-suite-v1.md` §1 所列分文件 | 各分文件 `.json` | 21 个分套件（全池调用 680,863、节点 1,160,898、O-DEP 341,604、O-DECL 226,639、时长/限制 19,851、角色 65,199、身份 242,349、O-REG 38,353、O-TRIGGER 699、O-ACTION 418、`/effects` 38,453、表示库 13,224、总账 1,212,575、closed 状态、v8 原子 23,162 等）；账本 16 类行全部有对应套件：14 类节点 1,160,898 + `EffectRecord` 38,453 + `SourceRef` 13,224 = 1,212,575。本回合另扩角色族公共库 handler：1,890 proven / 2 参数型未判 / 0 failed（`second-impl-roles-library-handlers-v1.md`）；字符串/`nil` 字面量实参：25,156 槽全部 proven（`second-impl-literal-args-v1.md`）；C3' 池级：1,209 全调用函数 / 1,485 语句全部锚定（`second-impl-call-only-anchor-pool-v1.md`）；顶层函数锚定：93,607 个函数全部有语句锚或枚举锚（`second-impl-function-anchors-v1.md`）；语句块锚定：163,323 块（含 FuncLit 体），含调用无锚 0（`second-impl-block-anchors-v1.md`） | 已执行（本回合重跑角色族、O-DEP、O-DECL、C3' 池级、顶层函数与语句块锚定；其余族套件数字沿用已提交证据；账本行类划分本回合实测） |

校准集判据（`T1`–`T4`，定义与出口见该文件 §2）：

| 判据 | 失败出口 | 控制编号 | 执行状态 |
| --- | --- | --- | --- |
| T1 站点定位（`function,line,call_text` 恰一处） | `T1_site_not_found`／`T1_site_ambiguous` | 无专项控制 | 已执行，340/340 |
| T2 行与字段（指针恰一行；kind/span/form/receiver/method） | `T2_row_absent`／`T2_row_multiple`／`T2_kind_mismatch`／`T2_span_mismatch`／`T2_form_mismatch`／`T2_field_mismatch` | **K7**（改 form → `T2_form_mismatch`）、**K9**（挪行 → `T2_row_absent`） | 已执行，340/340 |
| T3 结构载荷 | `T3_key_absent`／`T3_key_multiple`／`T3_record_absent`／`T3_record_multiple`／`T3_record_ptr_mismatch`／`T3_record_sha_mismatch`／`T3_representation`／`T3_struct_node_kind`／`T3_struct_child_keys` | **K6**（删记录 → `T3_record_absent`） | 已执行，340/340 |
| T4 反向双向覆盖 | `T4_unmatched_ledger`／`T4_unmatched_source` | **K8**（增行 → `T4_unmatched_ledger`） | 已执行，0 差异 |

## 3 数字来源与复现

| 数字 | 来源 | 命令 | 输入摘要 | 输出摘要 |
| --- | --- | --- | --- | --- |
| 切片 S：568 proven / 545 content / 23 unjudged / K1–K5、K10 6/6 | **实测（本回合重跑）** | `python -m slice_stage.correspondence --out <run> --limit 25` | zip SHA `daeb8479…`；账本 SHA `83c250…`、1,212,575 行；交付 `pool_delivery_full9` | `calls.jsonl` SHA `6c980114…`；`summary.json` SHA `e437185e…`（双跑相同） |
| 校准集 340/340、24,337 双向 0 差异、K6–K9 4/4 | **实测（本回合重跑）** | `python -m slice_stage.correspondence_calibration --out <run>` | 319 脚本；340 站点 | `sites.jsonl` SHA `7aecefc6…`；`summary.json` SHA `9782677c…`（与已提交证据相同） |
| 全池调用 680,863 双向 0 差异 | **实测（本回合重跑）** | `python -m slice_stage.correspondence_pool --out <run>` | 13,224 脚本；账本 Call/Invoke 行 | `summary.json` SHA `456cdb46…`（与已提交证据相同）；unmatched 0/0 |
| 全池节点 1,160,898 逐行命中 | **实测（本回合重跑）** | `python -m slice_stage.correspondence_nodes --out <run>` | 14 类节点、4,013,720 节点 | `summary.json` SHA `b0bbf086…`（与已提交证据相同）；matched 1,160,898/1,160,898 |
| 各族内容核验计数 | 沿用 | 见 `second-impl-correspondence-suite-v1.md` §5 | 见各分文件 §复现 | 见各 `.json` |
| 账本 16 类行划分 | **实测（本回合流式统计）+ 三份证据求和** | 见 §7 | `node_ledger.jsonl` 1,212,575 行 | 14 类节点 1,160,898 + `EffectRecord` 38,453 + `SourceRef` 13,224 = 1,212,575 |
| 角色族公共库 handler 1,890 proven / 2 unjudged | **实测（本回合重跑）** | `python -m slice_stage.correspondence_roles --out <run>` | 13,224 脚本 / 65,199 记录 | `summary.json` SHA `aef1eed3…`（双跑相同）；`content_failed` 0 |
| 字面量实参 25,156 槽全部 proven | **实测（本回合重跑）** | `python -m slice_stage.correspondence_dep` / `correspondence_decl` | 341,604 O-DEP 调用 / 226,639 O-DECL 记录（链式扩展前） | dep SHA `98b81e20…`；decl SHA `cbffaf20…`；`unjudged_args` 0；双跑相同 |
| O-DECL 链式收尾调用 4 条纳入 | **实测（本回合重跑）** | `python -m slice_stage.correspondence_decl --out <run>` | 226,643 记录 | `arg_proven` 226,643；`binding_null` 31,555；`shape_out` 0；SHA `53883db2…`（双跑相同） |
| O-DEP 终点表扩展 128 条 | **实测（本回合重跑）** | `python -m slice_stage.correspondence_dep --out <run>` | 396,736 终点调用 | `checked` 341,732，全 proven；表外 734→606；SHA `8afb3560…`（双跑相同） |
| payload 必填键缺失 | **实测（本回合重跑）** | `python -m slice_stage.payload_key_audit --out <run>` | 2,237,095 representation | 缺失 **0**；SHA `6959c182…`（双跑相同） |
| deps 目标 / `target_refs` / 版本值 | **实测（本回合重跑）** | `python -m slice_stage.delivery_target_audit --out <run>` | 1,957,892 deps；64,181 refs | 失败全 0；SHA `fd302c9e…`（双跑相同） |
| `target_refs.key` 存在性 | **实测（本回合重跑）** | `python -m slice_stage.target_refs_existence --out <run>` | 64,181 refs / 59,514 去重键 | 函数根键 64,181；命中账本实例键 0；SHA `cbcdcf12…`（双跑相同） |
| `target_refs` 目标函数 | **实测（本回合重跑）** | `python -m slice_stage.target_refs_targets --out <run>` | 59,514 去重目标 | 全部存在、SHA 一致；SHA `30e7c2f4…`（双跑相同） |
| representation `identity` 对象 | **实测（本回合重跑）** | `python -m slice_stage.identity_object_audit --out <run>` | 2,237,095 representation | 键集/路径/SHA/函数全过；SHA `7c9ce70f…`（双跑相同） |
| manifest `by_family` 逐族 | **实测（本回合重跑）** | `python -m slice_stage.manifest_family_audit --out <run>` | 13,224 卡 / 117,764 族 | 不一致 0／0；SHA `2f88476d…`（双跑相同） |
| manifest 覆盖与源 SHA | **实测（本回合重跑）** | `python -m slice_stage.manifest_source_audit --out <run>` | 13,224 路径 | 缺/多 0／0；SHA 不符 0；SHA `625f7959…`（双跑相同） |
| 记录/evidence 键集 | **实测（本回合重跑）** | `python -m slice_stage.record_keys_audit --out <run>` | 2,237,095 记录 | 不符 0／0；SHA `9d817bbc…`（双跑相同） |
| summary `by_family` 三面 | **实测（本回合重跑）** | `python -m slice_stage.summary_family_audit --out <run>` | 15 族 | 不一致 0／0／0；SHA `510f7795…`（双跑相同） |
| summary `manifest_sha256` 约定 | **实测（本回合重跑）** | `python -m slice_stage.summary_manifest_hash --out <run>` | 13,224 行 manifest | 匹配无换行拼接、不匹配文件 SHA；SHA `e71a844a…`（双跑相同） |
| C3' 池级枚举锚点 | **实测（本回合重跑）** | `python -m slice_stage.call_only_anchor_pool --out <run>` | 13,224 脚本 / 1,209 函数 | 全部锚定；跳过同名/嵌套 0／0；不匹配/缺根/多根 0／0／0；SHA `6111c7eb…`（双跑相同） |
| 顶层函数锚定覆盖 | **实测（本回合重跑）** | `python -m slice_stage.function_anchor_pool --out <run>` | 93,607 函数 | 语句锚 92,398 + 枚举锚 1,209；无锚 0；SHA `8a89fc58…`（双跑相同） |
| 语句块锚定覆盖 | **实测（本回合重跑）** | `python -m slice_stage.block_anchor_pool --out <run>` | 163,323 块（含 FuncLit 体） | 语句锚 147,588 + 枚举锚 15,695 + 前缀锚 1；含调用无锚 0；SHA `cd5091e1…`（双跑相同） |
| 单测 183 项 | **实测（本回合重跑）** | `python -m pytest script_model/docs/wire/tests/ -q` | — | `183 passed` |

## 4 与账本/交付不一致之处（留证，未改规则凑相等）

| 项 | 规模 | 处置 |
| --- | --- | --- |
| 切片 S 对应/内容/反向冲突 | 0 | 0 不等于"已证明全对"；未判项见 §5 |
| `effect_binding` 绑到不可见/更晚的同名声明 | 228 条（60 脚本） | 观测保留；选项见 `ruling-binding-scope-defect-v1.md`，未修 |
| `identity_proof.chain[0]` 同类冲突 | 239 条（60 脚本） | 同上；两族交叉确认 |
| 含减法的 `mask_members` 只列减后项 | 67 条 | 语义未定义，如实未判 |
| `O-DEP` 映射表外记录 | 606 条（`IsAbleToGrave` 冒号/点号 604＋`Stringid` 2） | 单列，不判；见 `second-impl-dep-lua-std-v1.md` |
| `target_refs.key` 键空间 | 64,181 引用 | 全部为函数根键，0 命中账本实例键；目标函数 59,514 全存在、SHA 一致；键空间待裁定，见 `target-refs-key-space-v1.md` |
| 剩余未记录源码位点 | 253 位点 / 262 调用 | 131 调用账本欠而交付缺记录（时长 127/限制 1/处理 1/注册 2）；131 调用源码语义不在账本（身份 81/注册 50）；逐位置核验 0 误分类；见 `unrecorded-positions-full9-v1.md` |
| acceptance `blocked` 分类 | 136 卡 | 全部由 Q-§7 `effect_key_without_records` 造成；按待裁定处理则 0 blocked / 13,181 unverified / 43 clean；见 `acceptance-q7-impact-v1.md` |
| 结构载荷 `name` | 663,743 Call/Invoke 行 | 不符 0；literal/const_ref/op 非空 0／0／0；见 `second-impl-struct-call-names-v1.md` |
| 结构载荷 `child_keys` | 1,143,778 行 | 缺 schema required **963** 行（ForIn 418/ForNum 264/FuncLit 141/Goto 82/Label 58）；待裁定，见 `second-impl-struct-child-keys-v1.md` |
| 结构载荷 `op`（BinOp） | 227,795 行 | 不符 0；见 `second-impl-struct-binop-op-v1.md` |
| `summary.manifest_sha256` 约定 | 13,224 行 manifest | 字段为无换行逐行拼接 SHA，不是文件 SHA；待裁定，见 `summary-manifest-hash-v1.md` |

## 5 未判与阻塞（不得由本报告代选）

- `A-1`（`R3_bind`／`R3_body`／`R4` 分支 B／`R5` 的 L3）、`A-3`（must-alias）、`A-4a`（核验器选择与版本身份）。
- `script_model/wire/` 生产代码冻结冲突未裁定；本批未改该目录。
- `Q-CONTRACT-DOMAIN` 口径未对齐（1,027 vs 167）；`Q7` 码册、`Q8` 动作原子表、`Q-§7` 公共库返回效果、`O-FIDELITY` 记录形态。
- 未判规模：`O-IDENT` 接收者运行时种类 112,241 条；`O-TRIGGER` `same_ptr` 32,881 条；`O-ACTION` `same_ptr` 9,976 条；`/effects/N` 非直接创建 78 条。
- 汇总登记见 `decision-register-v1.md`（范围、选项材料、被阻塞工作；不代选）。
- 形态边界：`do/end`、`goto/label`、`t[k](args)`、`break` 等在 `a2-r1` 仍属映射表外；本套件对其账本行的处理以实测（节点/调用双向覆盖）为准，**不重开该子稿，也不宣称规则已闭合**。

## 6 本批不表示什么

- **不表示 `G-4b`／`R-9` 已全局闭合**：切片 S 只覆盖一种形态、25 个脚本；校准集与全池检查是位置/结构对应，不是逐调用内容全验。
- **不表示 `A-2` 通过、`IMPL-008` 完成、`M-05` 非 0**。
- **不表示内容侧语义已验收**：未受检字段包括跨语句数据流、运行时值、生命周期语义、接收者运行时种类、`effect_binding` 语义等。
- **不表示 0 冲突即"没有问题"**：未判项与表外形态逐条列在 §4／§5。
- **不表示未决裁定已被选择**：`A-1`／`A-3`／`A-4a`、合同词汇、公共库返回效果、记录形态均未动。

## 7 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence \
    --out .git/pi-semantic-goal/runs/<run> --limit 25
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_calibration \
    --out .git/pi-semantic-goal/runs/<run>
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_pool \
    --out .git/pi-semantic-goal/runs/<run>
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_nodes \
    --out .git/pi-semantic-goal/runs/<run>
python -c "import json,collections;c=collections.Counter(json.loads(l).get('node_kind') for l in open('script_model/_out/completeness_final/node_ledger.jsonl',encoding='utf-8'));print(sum(c.values()),dict(c))"
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
