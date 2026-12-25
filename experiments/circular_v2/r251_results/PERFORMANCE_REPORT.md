# 性能与规模（P1 XIV）

数据：`performance.json`、`exp_perf.py`。环境：Windows 11、Python（uv 环境）、R12 index SQLite、V2 SQLite 273 MB。

## 索引规模

- R12 index：`card 13221 / requirement 137508 / provision 82845`。
- V2 SQLite：13,221 张卡（本轮审计全量读取）。

## 本轮实测

| 操作 | 耗时 |
|---|---|
| 单进程中 index 打开 + 计数 | ~0.1s 级，首次读表含缓存 |
| 40 张卡编译 64 actions（同进程缓存后） | 0.0s（缓存命中） |
| 同 40 张卡冷编译（独立进程） | ~8.0s |
| 正向搜索 60 态（热） | 0.246s = 4.1 ms/态 |
| 正向搜索 80 态（冷，首次导入） | 5.4s |
| 概率 DP（手 5，40 张） | <0.01s |
| 峰值 RSS（本进程） | ~103 MB（105,940 KB） |

## 观察

- 冷启动成本主要在 V2 JSON 解析（每卡读 SQLite 后 `json.loads`）与 R12 index 打开；缓存后的 forward 单步 4 ms 级。
- 未做全池 13,221 张编译/性能基准（本轮只跑特定卡组 + 审计遍历），也未做搜索剪枝/并行化。预算耗尽时 frontier 可达 601 节点（80 节点预算），大规模反向搜索需要更好的启发式与剪枝。
