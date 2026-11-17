# 全池 Call/Invoke 对应核验（v1，已执行）

2026-11-17 接任批次，接在切片 S（`second-impl-correspondence-v1.md`）与校准集
（`second-impl-calibration-correspondence-v1.md`）之后。本片把「源码调用点 ↔ 账本行」
的对应判据扩到**全池 13,224 个脚本的 `Call`/`Invoke` 节点**。

这是**对应核验**，不是内容验收；`correspondence=proven` 不表示记录内容正确。

## 1 口径

| 项 | 定义 |
| --- | --- |
| 左边（源码） | 独立解析器 + 通用指针映射（`correspondence_map.py`）产出的 `Call`/`Invoke` 节点，**每个节点计一次** |
| 右边（账本） | `node_ledger.jsonl` 中 `node_kind ∈ {Call, Invoke}` 的行 |
| 对应 | 独立算出的指针在账本中恰有一行；`span == 所在语句起始行`；`callee` 字段见 §2 |
| 反向 | 账本每个 `Call`/`Invoke` 指针都必须是独立映射产出的指针之一 |
| 计数 | **单次计数**：同一个调用节点不因嵌套层数重复计 |

## 2 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| P1 位置 | 独立指针在账本中恰有一行 | `unmatched_source`（源码有、账本无）／`unmatched_ledger`（账本有、源码无） |
| P2 行号 | `span == 最近祖先语句起始行` | `field_mismatch` |
| P3 形状 | `Invoke`：`callee.method` == 源码方法名；接收者是简单名字时还要求 `callee.form=='field'` 且 `receiver_lexical` == 源码名。`Call`（字段/名字调用）：`callee.method` == 源码被调名。`call_of_call`：`callee.form=='chained_call'`。`index_call`：`callee.form=='dynindex'` | `field_mismatch` |

**非名字接收者**（接收者是调用结果、下标、括号）的 `callee.form` 只作观察、不参与对应判据：
它们的 `form` 取值（`chained_call`／`other`）是生产侧的分类习惯，不是源码事实；
对应仍由指针 + 方法名 + 行号决定。观察值见 §3。

## 3 实测结果

| 项 | 值（`[本轮实测]`） |
| --- | --- |
| 脚本 | **13,224**（13,221 卡 + 3 库） |
| 独立映射调用节点 | **680,863** |
| 账本 `Call`/`Invoke` 行 | **680,863** |
| 匹配 | **680,863** |
| `unmatched_source` | **0** |
| `unmatched_ledger` | **0** |
| `field_mismatch`（行号/方法/接收者） | **0** |
| 形状分布 | `invoke` 458,943；`field_call` 218,436；`name_call` 3,216；`call_of_call` 262；`index_call` 6 |
| 非名字接收者的 `callee.form`（观察） | 调用结果→`chained_call` 1,798；`Invoke` 结果→`chained_call` 14,472；下标→`other` 23；括号→`other` 22；字段→`field` 2 |
| 输入身份 | zip SHA-256 `daeb8479…4b39ef`；账本 SHA-256 `83c250…3d8ae8`，1,212,575 行 |
| 双跑一致 | `summary.json` SHA-256 `456cdb460bf56b44dbeb42eca2b27b0e78de95e0afb95a3f31895b301a5d8d20` |

**结论（限缩）**：在这 13,224 个脚本上，账本每一条 `Call`/`Invoke` 行都能被源码独立定位到
**唯一**一个调用节点；源码每个调用节点也都恰有一条账本行；行号与方法名逐条一致。
`unmatched_ledger 0` 同时说明：没有"账本凭空的调用行"。

## 4 与既有材料的口径差异（重要，留证不改旧报告）

`second-impl-endpoints-v1.md` 报「全池 862,979 个调用点」。本轮重跑同一取数路径
（`second_impl/slice_endpoints.py`）复现出 **862,979**；但**单次计数**在同样的三种形状
（`invoke` + `field_call` + `name_call`）上是 **680,595**。两者差 **182,384**。

| 项 | 值 | 来源 |
| --- | --- | --- |
| `slice_endpoints.endpoints()` 计数 | **862,979** | `[本轮实测]` 全池重跑，逐脚本加总 |
| 同形状单次计数 | **680,595** | `[本轮实测]` `correspondence_map` 逐节点一次 |
| 差 | **182,384** | 算术 |
| 有差异的脚本 | **12,029 / 13,224** | `[本轮实测]` |

**机制（代码路径 + 样本实测）**：`slice_effects_ast._walk` 把每条语句都加入待数集合，
而 `_calls(stmt)` 会下钻整棵语句子树（只在遇到嵌套函数时停止）。于是 `if`／`while`／`for`／`do`
**块内的调用**会被数两次以上：一次来自外层复合语句的 `_calls`，一次来自块内语句自己的条目；
嵌套两层就三次。样本核对（前 300 个脚本）：该路径多出的 **4,357** 次全部能在单次计数里找到
同一条调用（重复计数），**0 条**是单次计数没有的新调用节点。

**影响**：`second-impl-endpoints-v1.md` 的 862,979 不是"调用点单次计数"，其 55.0%／45.0%
的合同覆盖比例用的是这个偏大的分母。**不能把它与本账本的 680,863 或任何单次计数互换。**
旧报告不在此改写（按 goal 约束，旧数字保留原口径）；本文件只登记新测量与差异。

## 5 控制与边界

- 本片是**测量**，不是受控实验：没有对 1.5 GB 账本做逐条篡改。对应判据的负控制由
  切片 S（K1–K5）与校准集（K6–K9）提供，那一层的输入是可复制的单脚本/单站点。
- 本片**不判内容**：只核对位置、行号、方法名/接收者；实参、条件、目标身份、依赖关系、
  身份规则、装配语义都不在本片。
- 本片**只覆盖 `Call`/`Invoke`**：`LocalAssign`、`IfStep`、`BinOp`、`Field`、`Paren` 等
  其它节点的账本行不在本片；它们由切片 S 的锚点（177 条）与校准集的 24,337 个调用
  上下文间接覆盖，但未做全池逐节点对应。
- 本片**不重新裁定映射规则**：字段名来自固定 schema；映射规则来自已收口子稿（`P-1`…`P-6`
  与 `D-1a`…`D-1c-2`），本片只是把它们执行到大样本上。执行一致不构成对规则本身的演绎证明。
- 本片**不改** `script_model/wire/` 生产代码、冻结合同、冻结语料或交付产物。

## 6 本批不表示什么

- 不表示全池语义验收通过；不表示 `G-4b`／`R-9` 在所有义务类型上闭合。
- 不表示账本内容正确：一条行可以被正确定位，同时载荷写错（那属于内容侧，另判）。
- 不表示 `O-DEP`／`O-IDENT`／`O-TRIGGER`／`O-DECL-ATTR` 等义务的覆盖缺口已减少。
- 不表示 `862,979` 这个旧数字被删除或作废；它是旧口径，本文件给出的是同输入的单次计数。
- 不表示人工抽审、Q-CONTRACT-DOMAIN、ABI 参数种类等未决事项有任何进展。

## 7 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_pool \
    --out .git/pi-semantic-goal/runs/<run>
```

约 2 分 40 秒；产出 `summary.json`（输入身份、计数、差异样本）。
双跑 `summary.json` 逐字节相同；本文件引用的 SHA 取自 `runs/pool_corr_full5`。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
