# 切片 S：源码调用点 ↔ 账本记录行的充分对应条件（v1，已执行）

2026-11-17 接任批次。上位 `project-goal-pi-v1.md`，停点 `handover-state-v1.md`。
本文件只回答断点 `G-4b`／`R-9` 的一个问题：**给定源码里某一次调用，账本里哪一行才是它。**

状态词按 `handover-state-v1.md` §三：本批的判据**已执行**、负控制**已执行**；
「已执行」只覆盖下列 25 个脚本 / 568 次调用，不是全池验收。

**2026-11-18 增补 C3'（调用-only 枚举锚点）**：原版 2 条「函数体只有调用语句」的调用
无锚点；现以「函数体每条语句都是调用 ∧ 账本在每个语句根恰有一条 Invoke 行」锚定下标，
2 条转为 `index_anchor=enumeration`，`index_not_anchored=0`。本文件数字为增补后重跑；
旧版 `calls.jsonl` SHA `096da273…`／`summary.json` SHA `69de78b4…` 不再引用。

**本批不重开任何已收口子稿。** `P-3`／`P-4` 与「调用作语句 → `/body/<i>/expr`」沿用
`a2-r1-invoke-correspondence-draft-v1.md` §2.3 的**已定义**行；`a2-d1*` 四个子稿未改动。
不改冻结合同，不改 `script_model/wire/` 生产代码；新代码在 `docs/wire/slice_stage/`。

## 1 切片 S 的定义

| 项 | 定义 |
| --- | --- |
| 语法形态 | 具名函数声明体**顶层**、接收者为**简单名字**的冒号调用语句：`recv:method(args)` 作为 `CallStep` |
| 函数根 | 仅 `function f(...)`／`function A.f(...)`／`local function f(...)`；声明名在脚本内唯一且不同名于嵌套函数 |
| 函数体 | 只含 `local`／`assign`／`call_stmt`／`return`；含 `if`／循环／嵌套函数等即整个函数退出切片并记原因 |
| 独立位置 | `/functions/<声明名>/body/body/<语句下标>/expr`（下标 0 起，源码顺序，`;` 不计语句） |
| 脚本集合 | `sorted(script/c*.lua)[:25]`（c10000.lua … c10065487.lua）。**这是上界切片，不是抽样，不代表全池** |

退出切片的形态**逐条记原因**（`unsupported_statement:if` 90、`unsupported_statement:while` 1、
`call_stmt_not_invoke` 37、`receiver_not_simple_name` 3），不静默丢弃。

## 2 判据（定义 / 独立证据 / 失败出口 / 本批执行结果）

| 级 | 判据（全部可检验） | 独立证据 | 失败出口 | 本批（实测） |
| --- | --- | --- | --- | --- |
| **C1 版本闸** | 脚本字节 `sha256`（本工具从冻结 zip 自算）== 该脚本每条账本行的 `source_sha256` | 冻结 zip + 账本 | `C1_row_sha_mismatch`（整脚本） | 0 |
| **C2 函数根** | 声明名在脚本内唯一 ∧ 不与任何嵌套函数声明同名 | 源码 AST | 不产判定：`duplicate_function_name`／`name_collides_with_nested_function`（函数退出切片） | 0 |
| **C3 序号锚定** | 同函数体内每条 `local`/`assign`/`return`，在 `/body/body/<i>` 上恰有一行且 `node_kind` 为 `LocalAssign`/`Assign`/`ReturnStep` | 源码 AST + 账本 | `C3_anchor_absent`／`C3_anchor_kind_mismatch` ⇒ 该函数所有调用记 `C3_index_not_anchored`（未证） | 177/177 锚点一致；`C3_index_not_anchored` 0 |
| **C3' 枚举锚定** | 函数体每条语句都是 `call_stmt` 时：源码语句数 n，账本在该函数**语句根** `/body/body/<i>/expr`（i=0..n-1）恰各一行 `Invoke`，且无其他语句根的 Invoke 行（嵌套子指针 `/obj`、`/args/<j>` 不计） | 源码 AST + 账本 | `C3_enumeration_mismatch` ⇒ 该函数所有调用记未证 | 2 个函数、2 次调用锚定（`index_anchor=enumeration`） |
| **C4 位置与字段** | 独立算出的 `/functions/<f>/body/body/<i>/expr` 上**恰有一行**，且 `function==f`、`node_kind=='Invoke'`、`callee.method==源码方法名`、`callee.receiver_lexical==源码接收者名`、`span==源码行号` | 源码 AST + 账本 | 无行/多行 ⇒ `C4_row_absent`／`C4_row_multiple`（**未证**）；字段冲突 ⇒ `C4_function_field_mismatch`／`C4_kind_mismatch`／`C4_method_mismatch`／`C4_receiver_mismatch`／`C4_span_mismatch`（**已证不一致**） | 568/568 通过；0 失败 |
| **C5 置换歧义** | 同函数内两条调用的 `(method, receiver, 行号, 实参逐字文本)` 若全同，则两条都不可分辨账本行互换 | 源码 AST | `C5_swap_ambiguous`（未证，不产出对应结论） | 0 组 |
| **C6 取键** | 该行 `translation[]` 中 `obligation=='O-REPR-STRUCT'` 恰 1 条；**逐字取**其 `id`；交付中该 `id` 的记录恰 1 条；`obligation`／`evidence.source_ptr`／`evidence.source_sha256` 与行一致 | 账本 + 交付 | `C6_key_absent`／`C6_key_multiple`／`C6_record_absent`／`C6_record_multiple`／`C6_record_obligation_mismatch`／`C6_record_ptr_mismatch`／`C6_record_sha_mismatch` | 568/568 通过 |
| **C7 结构载荷** | 该记录恰 1 个 representation，`kind=='struct_slot'`，`payload.node_kind=='Invoke'`、`payload.name==方法名`、`payload.child_keys==['obj','method','args']` | 源码 AST + 交付 | `C7_representation_count`／`C7_representation_kind`／`C7_struct_node_kind`／`C7_struct_name`／`C7_struct_child_keys` | 568/568 通过 |
| **C8 终点与实参** | 仅当方法属于冻结合同的 20 个冒号终点：账本行带 `O-DEP`；交付在该指针上恰 1 条 `O-DEP`；`target.primitive_id` == 合同 id；实参数目、槽号、`ptr==<ptr>/args/<j>`、`value_kind`、`lit` 数值逐个一致。`const_ref`/`name` 由**源码名是否在 `constant.lua` 的 856 个赋值名里**判定 | 冻结合同 + `constant.lua` + 源码 AST + 交付 | `C8_dep_absent`／`C8_dep_multiple`／`C8_dep_not_owed`／`C8_endpoint_mismatch`／`C8_argc_mismatch`／`C8_arg_slot_mismatch`／`C8_arg_ptr_mismatch`／`C8_arg_kind_mismatch`／`C8_arg_literal_mismatch` | 545 条比对通过、0 失败；23 条方法不在合同 → `content=unjudged`（`endpoint_outside_contract`） |
| **C9 反向覆盖** | 账本里每条 `/functions/<f>/body/body/<i>/expr` 形态的 `Invoke` 行必须落回源码同一位置 | 源码 AST + 账本 | `C9_row_without_source`／`C9_index_out_of_range`／`C9_function_without_source`；函数或形态表外记 `out_of_scope_*`（不算失败） | 568 命中、0 无出处、12 `out_of_scope_function`、3 `out_of_scope_shape` |

**判定合成**：`correspondence=proven` ⇔ C2 ∧（C3 ∨ C3'）∧ C4 ∧ ¬C5；`disproven` ⇔ 任一 C4 字段冲突；
其余为 `unproven`（缺行、多行、未锚定、置换歧义、版本不符）。
`content` 只在 `correspondence=proven` 上判；C6/C7/C8 任一失败即 `failed`，方法不在合同即 `unjudged`。
**两者不互相替代。**

## 3 为什么这组判据是"充分"的（论证与前提）

1. **映射是函数**：`M(c) = /functions/<f>/body/body/<i>/expr` 由源码 AST 确定，不含任何账本取值。
2. **映射是单射**：函数名唯一（C2，脚本内）+ 语句下标唯一 + 固定 `/expr` 段；因此不同调用得到不同指针。
3. **指针在单一文档内定位唯一节点**：JSON 指针不允许两节点共享同一路径，所以"该指针上恰有一行"（C4）是树性质，不是"过滤器下唯一"。
4. **该位置上的行就是这次调用**：C4 的五个字段全部来自源码侧独立预期；若该行是同行同方法的另一次调用，`receiver`／`span`／实参（C8）会给出冲突。
5. **C3／C3' 与 C9 堵两个方向**：C3 用同函数内**非调用语句**的账本行钉住语句下标，防止整段下标漂移；C3' 对**全调用函数**改为穷举：每条语句都是调用，且账本在每个语句根恰有一行 Invoke，语句根集合相等即锁住下标；C9 反向要求账本每条 Invoke 行都有源码出处，防止"凭空增加"。
6. **C5 只承认证据边界**：两条调用若在所有账本可检字段上完全一样，账本行互换不可分辨——本片如实记未证，不假装同一次出现已证明。

**前提（本批未演绎证明，只做数据检验）**：源码位置 → V2 指针的映射约定（`P-3`／`P-4` + 调用作语句 → `/expr`）就是生产实际使用的约定。
若该约定错误，C4 命中率与 C9 反向覆盖率不会呈现"568/568、0 无出处"；但**命中不是演绎证明**，它排除了"约定明显不符"，不能排除"约定在小范围内巧合一致"。

**与"过滤器唯一"的区别**：过滤器法（`node_kind=='Invoke' ∧ span==行号`）的池=1 只说明"该行在该过滤下唯一"；
本判据不筛行，而是**先算位置再取行**，并用 C3/C9 双向约束。`a2-omega-instance-key-method-draft-v1.md` §5 O-3/O-4 的 4/38 同行冲突，在本判据里会落 `C4_row_absent` 或 `C4_*_mismatch`，不会被当成已证明。

## 4 负控制（先写独立预期，后跑；全部实测）

| 编号 | 类别 | 构造（只改输入副本，不改判据） | 独立预期（跑前写死） | 实测出口 | 归因 |
| --- | --- | --- | --- | --- | --- |
| **K1** | 漏译 | 删除 `script/c10000.lua#/functions/c10000.initial_effect/body/body/0/expr#O-REPR-STRUCT` 记录 | `C6_record_absent` | `C6_record_absent` | 账本行与位置仍通过，缺失落在取键后的记录上 |
| **K2** | 错参 | 把 `c10000.spop` `body/body/5/expr` 的 `O-DEP` 实参字面量 `10000` 改为 `10001` | `C8_arg_literal_mismatch` | `C8_arg_literal_mismatch` | 槽位/种类不变，只有值冲突 |
| **K3** | 错目标 | 把 `c10000.initial_effect` `body/body/2/expr` 的 `target.primitive_id` 由 `PC-SET-TYPE` 改为 `PC-GETHANDLER` | `C8_endpoint_mismatch` | `C8_endpoint_mismatch` | 方法名与源码仍一致，目标终点冲突 |
| **K4** | 增译 | 在 `c10000.initial_effect` `body/body/1/expr`（源码该处是 `local`）插入一条 `Invoke` 账本行 | `C9_row_without_source` | `C9_row_without_source` | 反向覆盖捕获"账本有行、源码无调用" |
| **K5** | 错位置（同一次出现的直接检验） | 把 `body/body/0/expr` 的真实账本行整体挪到 `body/body/1/expr` | `C4_row_absent` ∧ `C9_row_without_source` | 两条同时出现 | 原位置缺行 + 新位置无出处；**仅"存在一行"不足以通过** |
| **K10** | 枚举锚点缺失 | 删除全调用函数（`c10000080.reset`）`body/body/1/expr` 的 Invoke 行 | `C3_enumeration_mismatch` ∧ `C4_row_absent` | 两条同时出现 | 语句根集合不再相等，枚举锚点与位置同时失败 |

控制共同纪律：预期不引用产物键；K1–K5 与 K10 分别登记，不合并成"失败"；控制失败会直接体现在 `caught=false`，本批 6/6 `caught=true`。

## 5 实测结果

**输入身份**（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 冻结 zip SHA-256 | `daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef`（与 goal 锁定值相同） |
| 账本 SHA-256 | `83c2502983c9cbfeed6bc1ef07a8b2eef7743c903b071089c589de23b53d8ae8`（与 `roster.meta.ledger_sha256` 声明相同） |
| 账本行数 | 1,212,575 |
| 交付 | `script_model/_out/pool_delivery_full9`（未修改） |

**规模与结果**

| 项 | 值 |
| --- | --- |
| 脚本 | 25（c10000.lua … c10065487.lua） |
| 具名函数 | 108 在切片内 / 91 表外（90 含 `if`、1 含 `while`） |
| 语句锚点 | 177 需要 / 177 一致 |
| 调用点 | **568** |
| 对应 | **proven 568 / disproven 0 / unproven 0** |
| 下标锚定 | 语句锚点 **566** + 枚举锚点 **2**；`index_not_anchored` **0** |
| 反向覆盖 | matched 568 / `out_of_scope_function` 12 / `out_of_scope_shape` 3 / **无出处 0** |
| 内容 | **proven 545 / failed 0 / unjudged 23**（23 条方法不在冻结合同冒号终点内） |
| 比对实参槽 | 558 / 574（213 `const_ref`、229 `expr`、29 `lit`、87 `name`）；16 槽属 23 条 unjudged 调用，未比对 |
| 双跑一致 | `calls.jsonl` SHA-256 `6c98011458ce17d2208cf922734367bec5c7c79cafd1b2d2b61a43e79b8b314c`；`summary.json` SHA-256 `e437185eb033f0b2b1993b43e173a8ddc9596974802582b40a009ec094996ce3` |

## 6 与账本/交付不一致之处

本批 **correspondence 冲突 0 条、content 冲突 0 条、反向无出处 0 条**。
以下是**未判与边界**，不是"没有问题"：

| 项 | 数量 | 处置 |
| --- | --- | --- |
| 方法不在合同冒号终点 | 23 条调用 | `content=unjudged`；O-REPR-STRUCT 已核对，O-DEP 无从核对（Q10 范围） |
| 函数体只有调用语句 | 2 条调用 | 已由 **C3' 枚举锚点**覆盖（语句根集合相等）；`index_not_anchored=0`。C3' 依赖「账本嵌套子指针不冒充语句根」，本片逐行过滤 `/obj`、`/args/<j>` |
| 非简单接收者的 Invoke 行 | 3 条 | 表外形态（`receiver_not_simple_name`），不判 |
| 含控制流的函数 | 91 个函数、12 条 Invoke 行 | 表外，不判 |
| 点号调用语句 | 37 条 | 表外，不判 |

本批**没有**发现需要修改规则来凑相等的差异；相反方向也没有：0 冲突不等于"已证明全对"。

## 7 本批不表示什么

- 不表示 `G-4b`／`R-9` 在全池或全部语法形态上闭合；只覆盖**一种形态、25 个脚本**。
  C3' 的成立条件是「全调用函数 + 每个语句根恰一行 Invoke」；不满足时退回未证。
- 不表示 `A-2` 通过、`IMPL-008` 完成、`M-05` 非 0；设计侧汇总不变。
- 不表示内容侧语义已验收：未受检字段包括跨语句数据流、运行时值、生命周期语义、`O-IDENT` 接收者种类、`O-DECL-ATTR` 的 effect binding、注册/触发/代价/条件/目标/限制/持续义务。
- 不表示"账本行存在"即"翻译正确"：C6/C7/C8 只核对结构与依赖实参，`representations` 的其余字段未判。
- 不表示 `constant.lua` 之外的引擎常量名已覆盖：本片 0 冲突，但 `const_ref`/`name` 的判定规则只在这 856 个名字上验证过。
- 不表示 `script_model/wire/` 冻结冲突已裁定：本批未触碰该目录，既有改动未追认也未回退。
- 不表示全池统计、认领率、查看件有任何变化：本批不产出这些数字。

## 8 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence \
    --out .git/pi-semantic-goal/runs/<run> --limit 25
```

产出 `calls.jsonl`（568 行，逐调用）与 `summary.json`（输入身份、汇总、逐脚本、控制）。
单测（不依赖账本/交付产物，11 项）：

```
python -m pytest script_model/docs/wire/tests/test_correspondence.py -q
```

**本文件不构成条款、不构成实施授权，也不构成对 `A-2` 的裁定。**
