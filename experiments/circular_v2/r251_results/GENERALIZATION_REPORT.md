# 留出泛化实验（P1）

数据：`heldout.json`、`exp_heldout.py`。8 个未参与 R25/R251 开发的卡组（`experiments/circular_v2/r23/decks/`）：

| 卡组 | 卡数 | actions | unmodeled 卡数 | 探索态 | 最佳 profile | 预算耗尽 |
|---|---|---|---|---|---|---|
| icebarrier_40 | 30 | 40 | 5 | 5 | lock 1 | 否 |
| hero | 37 | 56 | 6 | 6 | —（无 cap） | 否 |
| fiendsmith | 41 | 84 | 20 | 18 | — | 否 |
| labrynth | 28 | 48 | 15 | 2 | — | 否 |
| floowandereeze_40 | 24 | 39 | 13 | 20 | protection 1 | 是 |
| dogmatika | 30 | 47 | 9 | 1 | — | 否 |
| vs | 38 | 72 | 15 | 1 | — | 否 |
| speedroid | 32 | 51 | 8 | 18 | — | 否 |

- 全部 8 个卡组在无手写规则的情况下被编译（24–41 张卡、39–84 个 action），未出现崩溃。
- 正向搜索用“卡组前 5 张主卡”作确定性冒烟手牌（非完整起手枚举），预算 50–60 节点，1–20 态；除 icebarrier/floowandereeze 外未发现有效 cap，主因是大量条件/过滤方法为 unmodeled（每卡 5–20 个 unmodeled 项），以及冒烟手牌不含关键卡。
- 总耗时 ~55.97s（含每个卡组冷编译）。
- 未完成：新增 ≥2 套全新卡组（本轮直接使用 R23 留出卡组）；留出集上的真实引擎验证；不同起手抽样的统计。
