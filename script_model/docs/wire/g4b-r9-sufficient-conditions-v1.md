# `G-4b`／`R-9`：同一次出现的充分条件（v1，可检验判据 + 纸面控制）

本文件只回答一个问题：**给定源码里某一次调用，凭什么说账本里这一行就是它。**
它不改冻结合同、不改冻结账本、不改交付、不改 `script_model/wire/` 生产代码，
也不选择任何未决裁定。它是判据定义与纸面控制，不是验收结论。

## 0 为什么“在该过滤下唯一”不够

“唯一”是**结果**：给定一个过滤条件，账本里只有一行满足。它没有说明这一行与源码
里的那一次调用是**同一个对象**——过滤器可以换一个条件，唯一性仍在，但选中的可能是
另一次同名调用。本文件把同一性写成**交换图**：

```
源码出现 occ  --P（纯语法映射）-->  V2 指针 ptr  --L（账本索引）-->  账本行 row
      |                                                            |
      +---------------- F（源码侧字段） ----------------------------+
                              G（行侧字段） 必须相等
```

判据不是“row 满足某个过滤条件”，而是：`P(occ)` 由源码独立算出、在账本中恰有一行、
该行的源码侧字段与 `F(occ)` 逐项相等，且反向覆盖堵住“凭空增加”。唯一性由
`P` 的单射性与 `L` 的函数性推出，不作为前提。

## 1 对象与记号

| 记号 | 定义 |
| --- | --- |
| `occ` | 源码出现：`(path, fn, block_path, stmt_index, expr_suffix)`；`block_path` 是从函数体到使用点的块边序列（`body`／`branches/<j>`／`orelse`／函数字面量体），`stmt_index` 是所在语句表的行号，`expr_suffix` 是从语句到调用节点的后缀 |
| `P(occ)` | 纯语法映射：源码 AST + 冻结常量 → RFC6901 指针（P-1…P-6，见 `a2-r1` 与 `correspondence_map`） |
| `L(ptr)` | 账本索引：`(path, ptr)` → 行；0 行记 `ABSENT`，多行记 `MULTI` |
| `F(occ)` | 源码侧可检字段：`function`、`node_kind`、`callee.form`、`callee.method`、`callee.receiver_lexical`、`span`（源行/节点号） |
| `G(row)` | 同一组字段在账本行上的投影 |
| `rec(id)` | 交付记录索引：`id = path#ptr#obligation` → 记录 |
| `S` | 切片语法域：具名函数声明体顶层、接收者为简单名字的冒号调用语句（切片 S） |

## 2 判据（可检验）

每条判据给出**谓词**、**失败出口**、**执行状态**。状态词按 `handover-state-v1.md`
§三：`已执行` 只指本工作树跑过并留下产物；`纸面` 指设计已写、实例未跑。

| 编号 | 谓词（必须为真） | 失败出口 | 状态 |
| --- | --- | --- | --- |
| **D0 域** | `occ ∈ S` | `D0_out_of_scope`（不判，不算通过） | 已执行 |
| **D1 纯语法** | `P` 只读源码文本、冻结常量与 V2 树；不读账本/交付；解析结果唯一 | `D1_parse`／`D1_ambiguity` | 已执行 |
| **D2 指针可解析** | `P(occ)` 是合法 RFC6901 指针，在 V2 文档中解析到期望节点 | `D2_ptr_unresolved`／`D2_node_kind` | 已执行 |
| **D3 单射** | 切片内任意两个不同 `occ` 满足 `P(occ1) ≠ P(occ2)` | `D3_ptr_collision` | 已执行（568 个指针互异） |
| **D4 行存在且唯一** | `L(P(occ))` 恰为一行 | `D4_row_absent`／`D4_row_multiple` | 已执行（568/568） |
| **D5 字段保持** | `G(L(P(occ))) == F(occ)` | `D5_function_mismatch`／`D5_kind_mismatch`／`D5_form_mismatch`／`D5_method_mismatch`／`D5_receiver_mismatch`／`D5_span_mismatch` | 已执行（568/568） |
| **D6 无置换歧义** | 若两个 `occ` 的 `F` 全同，则 `P` 仍须由**位置**区分它们；不得靠文本/字段匹配补差 | `D6_swap_ambiguous` | 已执行（0 组）；纸面 P6 |
| **D7 取键** | 该行恰有 1 条 `O-REPR-STRUCT`；`rec(path#ptr#O-REPR-STRUCT)` 恰 1 条；记录 `evidence.source_ptr == ptr`，`identity.script_sha256 == sha256(path)` | `D7_key_absent`／`D7_key_multiple`／`D7_record_absent`／`D7_record_multiple`／`D7_record_ptr_mismatch`／`D7_record_sha_mismatch` | 已执行（568/568） |
| **D8 结构载荷** | 记录恰有 1 个 `struct_slot`；`node_kind`／`name`／`child_keys` 等于源码侧预期 | `D8_representation_count`／`D8_node_kind`／`D8_name`／`D8_child_keys` | 已执行（568/568） |
| **D9 终点与实参** | 合同终点：`O-DEP` 的 target 与 args（数目/slot/ptr/kind/值）逐项相等；合同外终点：记 `D9_unjudged_endpoint`，不算失败 | `D9_dep_absent`／`D9_dep_multiple`／`D9_endpoint_mismatch`／`D9_argc_mismatch`／`D9_arg_slot_mismatch`／`D9_arg_ptr_mismatch`／`D9_arg_kind_mismatch`／`D9_arg_literal_mismatch`／`D9_unjudged_endpoint` | 已执行（545 proven／23 unjudged／0 failed） |
| **D10 反向覆盖（账本→源码）** | 切片 `(path, fn)` 内每条 Invoke 行都是恰一个 `occ` 的像；无无源行、无越界下标、无无源函数 | `D10_row_without_source`／`D10_index_out_of_range`／`D10_function_without_source` | 已执行（568 命中；unattributed 0） |
| **D11 反向覆盖（交付→账本）** | 每条交付记录的 `id` 必须在账本 `translation[]` 中；`evidence.source_ptr` 等于该实例所在行的 ptr；义务码一致；无重复、无多余 | `D11_record_without_row`／`D11_record_ptr_mismatch`／`D11_record_obligation_mismatch`／`D11_record_multiple` | 已执行：切片 **5,193/5,193**；全池 **2,237,095/2,237,095**（0 伪造/0 错配/0 重复；另有 457,512 个无记录实例属缺口账，不在此判失败） |

### 2.1 充足性论证

1. `D1` 保证 `P` 是源码的纯函数；`D3` 保证切片内 `P` 是单射。因此每个 `occ` 有唯一指针，
   不同 `occ` 不会落到同一指针。
2. `D4` 保证该指针在账本中恰有一行；`L` 是索引函数，故该行由 `occ` 唯一确定。
3. `D5` 把“这一行是这次出现”从“指针碰巧存在”提升为“字段逐项相符”：`function`／`kind`／
   `form`／`method`／`receiver`／`span` 均来自源码侧独立预期。
4. `D6` 排除“靠过滤器/文本匹配补差”的识别方式；若两个出现不可区分，必须如实记未证。
5. `D7`–`D9` 把交付记录与内容接到这一行；`D10`–`D11` 堵住“凭空增加”。
6. 因此，满足 D0–D11 的行不是“过滤结果里唯一的一行”，而是**由源码地址经纯语法映射
   唯一确定、且字段与源码相符的那一行**。唯一性是 D3+D4 的推论。

**前提**：生产实际使用的“源码位置 → V2 指针”约定与本文件的 P 一致。该前提不能由本文件
自证；它由 D5 的 `span`/`kind`/`form` 字段与负控制（把行挪走即 `D4_row_absent`）检验。
**不是演绎证明**：数据检验不能排除小范围巧合一致。

**可证伪条件**：出现以下任一情况，充分性主张被推翻，必须回退为未证：
- 源码出现有两个合法指针（D3 失败）；
- 同一指针在账本中有两行（D4 失败）；
- 存在一行 `G` 与 `F` 相符但归属另一次出现（D6/D10 失败）；
- 存在记录 `id` 指向另一行（D7/D11 失败）。

## 3 纸面控制（故意造错 → 预期出口）

| 控制 | 类别 | 动作 | 预期出口 | 状态 |
| --- | --- | --- | --- | --- |
| P1 | 漏译 | 删除该行的 `O-REPR-STRUCT` 记录 | `D7_record_absent` | 已执行（K1 同形） |
| P2 | 重复行 | 复制该账本行 | `D4_row_multiple` | 已执行（`C4_row_multiple`） |
| P3 | 错字段 | 分别改 `function`/`kind`/`form`/`method`/`receiver`/`span` | `D5_*` | 已执行（K7 改 form；其余纸面） |
| P4 | 错位置 | 把行挪到另一指针 | `D4_row_absent`＋`D10_row_without_source` | 已执行（K5/K9） |
| P5 | 增译 | 在非调用位置插入 Invoke 行 | `D10_row_without_source` | 已执行（K4/K8） |
| P6 | 置换歧义 | 同函数两次完全相同的调用，互换两行 | `D6_swap_ambiguous`（若 span 相同则不得判证） | 纸面（未跑） |
| P7 | 记录缺失 | 删除交付记录 | `D7_record_absent` | 已执行（K1/K6） |
| P8 | 记录指针 | 改记录 `evidence.source_ptr` | `D7_record_ptr_mismatch` | 已执行（`C6_record_ptr_mismatch`） |
| P9 | 记录 SHA | 改记录 `identity.script_sha256` | `D7_record_sha_mismatch` | 已执行（`C6_record_sha_mismatch`） |
| P10 | 结构载荷 | 改 `struct_slot.name`／`child_keys` | `D8_name`／`D8_child_keys` | 已执行（`C7_struct_name`＋`C7_struct_child_keys`） |
| P11 | 错参/错目标 | 改 `O-DEP` 的实参或终点 | `D9_arg_*`／`D9_endpoint_mismatch` | 已执行（K2/K3） |
| P12 | 多余记录 | 插入一条无对应行的记录 | `D11_record_without_row` | 已执行（`C11_record_without_row`） |
| P13 | 版本闸 | 改账本行的 `source_sha256` | `D1`/C1 版本闸 | 已执行（`C1_row_sha_mismatch`） |
| P14 | 枚举锚 | 删调用-only 函数的语句行 | `D10_index_out_of_range`／`D4_row_absent` | 已执行（K10） |

**已执行**的控制对应 `g4b-r9-rerun-2026-11-18.md` §4／§5 的 K1–K10 与
P2／P8／P9／P10／P12／P13（共 12 项，12/12 捕获）；**纸面**控制（P6，以及 P3 除 form
外的字段）只写了动作与预期出口，实例未跑，不得读成“已验证”。每类“故意造错 →
被捕获 → 归因”的记录在控制模块输出里，不在此表重复。

## 4 本文件不表示什么

- **不表示 `G-4b`／`R-9` 已全局闭合**：D0 的切片只覆盖一种语法形态、25 个脚本；
  校准集与全池是位置/结构对应，不是逐调用内容全验。
- **不表示本文件已执行**：判据为纸面定义；执行结果只以
  `g4b-r9-rerun-2026-11-18.md` 列出的产物为准。
- **不表示内容侧语义已验收**：D8/D9 之外的字段（跨语句数据流、运行时值、生命周期、
  接收者运行时种类、`effect_binding` 语义）未受检。
- **不表示未决裁定已被选择或认证**：A-1／A-3／A-4a、合同词汇、公共库返回效果、
  `O-FIDELITY` 记录形态均不在本文件范围。
- **不表示冻结区被修改**：本文件只是判据定义；`closure_contract/`、`format/`、
  `convert/`、`scorer/` 未动。
- **不表示全池验收或项目完成**：人工抽审 ≥26,475 条未开始；`blocked` 面未变。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
