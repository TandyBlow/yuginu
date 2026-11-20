# v8 原子记录内容核验：族 API 与位置（v1，已执行）

2026-11-17/18 接任批次，第 5 步「按缺口族扩展」的第十七段。上一片证明了总账 20,161 条
`translated` 与 23,162 个 v8 原子**完美配对**；本片核这些原子记录**自身**的 API 与位置。

## 1 判据（族规则来自工件自述）

`export_v8/coverage.json` 为 12 个原子族写明对应引擎 API。逐原子核：

| 级 | 判据 | 失败出口 |
| --- | --- | --- |
| A1 站点 | `site` 是源码里已映射的调用 | `C26_site_not_call` |
| A2 API | 调用是 `Duel.*` 点号调用，且方法属于该族规则声明的 API（如 DESTROY→`Destroy`、SEARCH/SEND_TO_HAND→`SendtoHand`、SPECIAL_SUMMON→`SpecialSummon`） | `C26_api` |
| A3 行号 | 原子 `span` == 调用所在语句起始行；**函数字面量体内**的调用因 v8 span 语义未定义而如实未判 | `C26_span`／`span_unjudged` |
| A4 摘要 | 原子 `script_sha256` == 自算脚本 sha256 | `C26_sha` |

**未判**：`SEARCH` 与 `SEND_TO_HAND` 共用 `Duel.SendtoHand`，其区分依赖组实参的来源
（LOCATION_DECK vs 其它）的数据流，本片不判。

## 2 实测结果（`[本轮实测]`）

| 项 | 值 |
| --- | --- |
| v8 原子 | **23,162** |
| 12 族映射（coverage.json） | 已提取并写入证据 JSON |
| `atoms_proven`（API + 身份 + 行号） | **23,162** |
| 行号可判 / 未判 | 23,140 / **22**（函数字面量体内，v8 span 取外层语句行，语义未定义） |
| `C26_*` 冲突 | **全 0**（站点/API/行号/摘要） |
| 输入身份 | zip `daeb8479…4b39ef`；`atoms.jsonl`、`coverage.json` 自算 sha |
| 双跑一致 | `summary.json` SHA-256 `1c3c5f936e4d89b5b1d3ee4d4a0421ecab8d0883dc08ec1a216de716d6bcab94` |
| 运行时长 | 约 32 秒 |

## 3 边界说明

- **族规则是工件自述**：API 映射取自 `coverage.json` 的 `families[*].rules`，不是从原子
  观察反推；12 族的 `mapped` 计数合计 23,162，与原子总数相等。
- **22 条行号未判**：`c18631392` 等脚本把 handler 写成函数字面量，v8 原子的 `span`
  取的是外层语句（`return function(...)` 的 `return` 行），而调用在字面量体内。
  本片不把这种表示差异算成错误。
- **`atom_type` 与源码动作的更深语义**（如 SEARCH 的来源判定、SPECIAL_SUMMON 协议）
  未判：只核了 API 名与位置。

## 4 本批不表示什么

- **不表示 SEARCH/SEND_TO_HAND 的区分正确**：共用 API，来源数据流未判。
- **不表示 22 条函数字面量原子的行号正确**。
- **不表示原子参数/目标表达式语义正确**：只核站点、API 名、行号、脚本摘要。
- **不表示 open 实例或 closure 交付有变化**。
- **不表示全池验收**。

## 5 复现

```
PYTHONPATH=script_model/docs/wire python -m slice_stage.atoms_content \
    --out .git/pi-semantic-goal/runs/<run>
```

产出 `summary.json`（输入身份、12 族方法表、计数、样本）。双跑逐字节相同。
单测：`python -m pytest script_model/docs/wire/tests/ -q`（129 项，含本片 6 项）。

**本文件不构成条款、不构成实施授权，也不构成对任何未决裁定的代选。**
