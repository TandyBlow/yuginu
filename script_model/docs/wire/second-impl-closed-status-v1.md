# 总账 closed 状态核验：translated 完成记录与 not_applicable（v1，已执行）

2026-11-17/18 接任批次，第 5 步「按缺口族扩展」的第十六段。总账把实例标成
`translated`（20,161）或 `not_applicable`（27,016）；此前只核过 open 实例。
本片核这两类 closed 声明。

## 1 `translated`：完成记录必须能在 v8 工件里逐字段找到

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| T1 工件 | `representation.kind=='atom'` 且 `artifact=='v8_atoms'` | `C24_representation` |
| T2 键形态 | `key` 是 1～2 个对象，每个含 `path/site/atom_type/function/script_sha256` | `C24_key_shape` |
| T3 原子存在 | 每个键在 `export_v8/atoms.jsonl` 中**恰有 1 条**同五字段的原子 | `C24_atom_missing`／`C24_atom_multiple` |

**实测（`[本轮实测]`）**：

| 项 | 值 |
| --- | --- |
| `translated` 条目 | **20,161**（全部 O-ACTION） |
| 单键条目 | 17,160 |
| 双键条目 | 3,001 |
| 全部键找到唯一原子（proven） | **20,161** |
| `C24_*` 冲突 | **全 0** |
| v8 原子总数 | **23,162** |
| 被引用原子 | **23,162**（未引用 0） |

键引用数 = 17,160×1 + 3,001×2 = **23,162** = 原子总数，且每个键恰命中 1 条 ⇒
20,161 条完成记录与 23,162 个 v8 原子构成**完美配对**（无孤儿原子、无缺记录的条目）。

**首轮误判披露**：最初把 `translated` 的完成记录当成 closure 交付记录去比对，得到
"20,161 条缺失"；读取条目后发现 `representation.artifact=='v8_atoms'`——完成记录在
v8 工件里，不在 closure 交付里。判据已改为对 `export_v8/atoms.jsonl` 核验；这不是
为了让数字归零，而是 artifact 字段本身指明了正确对象。

## 2 `not_applicable`：不得在 closure 交付里出现记录

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| N1 | 27,016 条 `not_applicable` 的 id 在 `pool_delivery_full9`（2,237,095 条记录）中不出现 | `C25_not_applicable_record` |

**实测**：`not_applicable` 27,016；命中 closure 记录 **0**；`translated` 在 closure 中
出现 **0**（符合上节：它们在 v8 工件里，本项只作观察）。

## 3 结论（限缩）

- 总账的 20,161 条 `translated` 声明，逐条能在 v8 原子工件里找到对应记录，且原子集合
  被完全引用——**完成记录可追溯**这一条在该类上成立。
- 27,016 条 `not_applicable` 没有被 closure 交付"偷偷记录"。

## 4 本批不表示什么

- **不表示 v8 原子的语义正确**：只核了五字段身份与配对，`atom_type`（DESTROY/SEARCH 等）
  与源码动作是否相符未判。
- **不表示 `not_applicable` 的判定正确**：只证明没有 closure 记录，不证明"不该有义务"。
- **不表示 open 实例或其余义务有变化**。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.ledger_translated_atoms \
    --out .git/pi-semantic-goal/runs/<run>
PYTHONPATH=script_model/docs/wire python -m slice_stage.ledger_status_consistency \
    --out .git/pi-semantic-goal/runs/<run>
```

双跑 `summary.json` 逐字节相同：atoms `0c74b04c…`、status `ba16b348…`；运行约 6 秒 / 55 秒。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（123 项，含本片 7 项）。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
