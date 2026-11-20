# 字符串 / `nil` 字面量实参核验（v1，已执行）

2026-11-18，第 5 步「按缺口族扩展」的补充段。`O-DEP` 有 25,136 个实参槽、
`O-DECL-ATTR` 有 20 个实参槽此前因「字符串/`nil` 字面量种类与字面量未验证」未判。
本片把这两类字面量按源码独立判定为合同 `lit`，再把原未判槽判掉；不改原报告数字。

## 1 判据

`classify_arg`（`correspondence_source.py`）新增：

| 源码实参 | 独立预期 |
| --- | --- |
| `nil` | `value_kind='lit'`，`literal=null` |
| 单/双引号串，串内**无**反斜杠转义 | `value_kind='lit'`，`literal` = 去掉引号后的内容 |
| 含转义、长字符串等未建模写法 | 保持 `value_kind=None`（未判） |

表示约定的依据（记录样本，人工核对）：
`script/c10000000.lua` 的 `Duel.IsExistingTarget(...,nil)` 对应记录为
`{"value_kind":"lit","literal":null}`；`script/c11398951.lua` 的 `"Equal"` 对应
`{"value_kind":"lit","literal":"Equal"}`。源码侧仍独立给出预期，记录值不符即报
`C8_arg_literal_mismatch`（负例见 §3）。

## 2 实测结果（`[本轮实测]`）

| 套件 | 判前 | 判后 | 冲突 |
| --- | --- | --- | --- |
| `O-DEP` 实参槽 | 500,154 judged / **25,136 unjudged** | **341,604 / 341,604 proven**，`unjudged_args 0` | `C8_*` 全 0 |
| `O-DECL-ATTR` 实参 | 226,619 proven / **20 unjudged** | **226,639 / 226,639 proven**（`arg_proven`） | 实参 `C9_*` 全 0 |

未受影响项（同轮重跑，计数不变）：

| 套件 | 结果 |
| --- | --- |
| 切片 S | 568 对应 proven；内容 545 proven / 23 unjudged（合同外终点）；K1–K5 全捕获；`summary.json` SHA `69de78b4…` 不变 |
| 角色族（含公共库 handler） | 65,197 proven / 2 unjudged / 0 failed |
| `O-DECL-ATTR` 绑定 | `binding_null` 31,551、`binding_ambiguous` 422、`C10_binding_mismatch` 228（**与判前相同，未变**） |
| `O-DEP` 账本不欠义务 | 55,004（观察项，非失败） |

双跑一致：`dep summary` SHA-256
`98b81e2057ed604182d85870a694f587641a3b84bc243f49b98f5ee7fb4bd968`；
`decl summary` SHA-256
`cbffaf20b76c44430ca3fea7828c37f866e0ce20c27208bc0f3cd905e790176c`；
两次全池逐字节相同。

池内**没有**出现含转义或长字符串的实参槽：`unjudged_args = 0` 表示所有待判槽都已判，
不是"把未建模写法算进 proven"。

**后续分母变化**：本片之后 `O-DECL-ATTR` 纳入了 4 条链式收尾调用，记录分母变为
226,643（实参仍全 proven），见 `second-impl-decl-chain-calls-v1.md`；`O-DEP` 终点表
扩展后 `checked` 为 341,732、表外记录 734→606，见 `second-impl-dep-lua-std-v1.md`。
本文件数字是本片运行时的分母，不回改。

## 3 控制

| 编号 | 类别 | 构造 | 结果 |
| --- | --- | --- | --- |
| 单元 1–4 | 分类器 | 字符串→`lit`；`nil`→`lit null`；含转义串→未判；映射调用三实参 | 4/4 通过（`test_correspondence_classify.py`） |
| 单元 5 | 错参（`nil`） | 源码/记录均为 `lit null` | `content_proven` |
| 单元 6 | 错参（字符串） | 源码 `lit "Equal"`、记录 `"Unequal"` | `C8_arg_literal_mismatch` |

本片**没有**做交付产物整件篡改控制；上表是判据级控制。全池 0 冲突不等于已证明全对。

## 4 本批不表示什么

- **不表示转义/长字符串字面量已覆盖**：判据保留未判分支；本池未出现，故未触发。
- **不表示 `expr` 实参内部结构正确**：只核对种类与指针，未比较表达式内部。
- **不表示绑定缺陷已修**：`C10_binding_mismatch` 228 条原样保留。
- **不表示 `O-DECL-ATTR` 的 31,551 条 `binding_null` 已判**：仍按未判计。
- **不表示其它义务族有变化**：`O-IDENT`、`O-REG`、`O-TRIGGER`、`O-ACTION` 不在本片。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_dep --out <run>
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_decl --out <run>
python -m pytest script_model/docs/wire/tests/ -q
```

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
