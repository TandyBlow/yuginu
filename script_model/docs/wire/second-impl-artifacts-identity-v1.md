# 全池表示库与 `/source` 行身份核验（v1，已执行）

2026-11-17 接任批次，第 5 步「按缺口族扩展」的第十四段。核两件此前只被"默认可用"的输入：

1. `v2.sqlite3`（V2 表示库）的脚本身份与构建状态；
2. 冻结账本里每脚本一条的 `/source`（`SourceRef`）行。

这是**身份/状态**核验，不是 V2 内容的忠实度验收。

## 1 判据

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| V1 表示库行 | 13,224 个冻结脚本各恰一行；无多余行 | `C22_v2_row_missing`／`C22_v2_extra_row` |
| V2 脚本摘要 | 行 `sha256` == 自算脚本 sha256 | `C22_v2_sha_mismatch` |
| V3 构建状态 | `status ∈ {complete, partial}`；`error` 为空；`json` 非空 | `C22_v2_status`／`C22_v2_error`／`C22_v2_json_empty` |
| S1 `/source` 行 | 每脚本恰 1 条；`source_sha256` 一致；`node_kind=='SourceRef'`；带 `O-FIDELITY` 义务；`translation` 恰 1 条且 id == `<path>#/source#O-FIDELITY` | `C22_source_missing`／`C22_source_multiple`／`C22_source_sha_mismatch`／`C22_source_kind`／`C22_source_obligation`／`C22_source_translation` |
| P1 partial 交叉 | 每个 `status=partial` 的脚本，在账本 `/effects/N` 行里至少有一个「非直接创建」候选（公共库返回效果） | `C22_partial_without_nondirect` |

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| 脚本 | 13,224 |
| `v2_script` 行 | **13,224**（无缺、无多） |
| `status=complete` | 13,148 |
| `status=partial` | **76** |
| `C22_v2_*` 冲突 | 全 0（摘要/状态/错误/空 json） |
| `/source` 行 proven | **13,224**（每脚本 1 条） |
| `C22_source_*` 冲突 | 全 0 |
| `partial` 脚本命中非直接创建 | **76 / 76** |
| `partial` 脚本的 unexplained 节点 | **76 个**（每脚本恰 1 个，code 全部为 `lib_created_effect`，`unexplained_ids` 长度一致） |
| 输入身份 | zip `daeb8479…4b39ef`；账本 `83c250…3d8ae8`；`v2.sqlite3` |
| 双跑一致 | `summary.json` SHA-256 `0fb24b34df4e0cf9261877a937c2ae38275a7a2145e505598e79bb45124ada48` |
| 运行时长 | 约 11 秒 |

## 3 交叉确认：76 个 partial 脚本就是公共库返回效果类

- 表示库自己把这些脚本标成 `status=partial`、`unexplained=1`；
- 独立判据在同样 76 个脚本的 `/effects/N` 行里找到「候选不是直接 `Effect.CreateEffect`/`Clone`」
  的创建点（`second-impl-effects-correspondence-v1.md` 的 78 条 `creation_not_direct`）。
- 两侧口径独立、结果重合：**76 个脚本 = Q-§7 的公共库返回效果类**。
- `unexplained` 归因已逐脚本核过：76 个 `partial` 脚本各恰有 1 个 unexplained 节点，
  code 全为 `lib_created_effect`（"效果由公共库 helper 创建"），`unexplained_ids`
  长度与节点数一致；**没有第二个未归因节点**。

这给出了 Q-§7 的精确范围：76 个脚本（78 条效果行）。裁定后可只重跑这一范围的表示与记录。

## 4 本批不表示什么

- **不表示 V2 内容忠实**：只核了身份、状态字段与 `/source` 行结构；V2 语义忠实度属
  `O-FIDELITY` 的另一条线（其逐实例记录形态仍待裁定）。
- **不表示 76 个 `partial` 脚本的翻译完整**：它们被标为 partial，正是未完成的部分。
- **不表示 `O-FIDELITY` 交付记录已存在**：交付侧仍无 `/source` 记录；本片只核账本行。
- **不表示其它义务正确**。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.correspondence_artifacts \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、计数、样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（110 项，含本片 4 项，使用临时
zip/账本/sqlite 构造）。

**本文件不构成条款、不构成实施授权，也不构成对 Q-§7 或 `O-FIDELITY` 记录形态的代选。**
