# 搜索性能与消融（P14）

## 索引与缓存

- 语义缓存：28.73 MB，14552 张卡，命中率 1.0，加载 0.335s
- 池查询 cold/hot：0.0262s / 0.0s
- 全池索引构建：306.13s，workers=10，n_cids=14552，errors={}；30 卡顺序抽样 0.0623s/卡，全量顺序外推 906.0s，多进程估计加速 2.96x
- 峰值 RSS 约 480.9 MB；状态去重比 0.0159；beam 剪枝计数 1838；首次路线深度=1，耗时=0.0s

## 逐层搜索统计

| 深度 | 子状态 | 保留 | 新能力签名 | 层耗时(s) | score_max |
|---|---|---|---|---|---|
| 1 | 16 | 16 | 15 | 0.003 | 12.75 |
| 2 | 10 | 10 | 9 | 0.007 | 22.5 |
| 3 | 12 | 12 | 11 | 0.041 | 35.25 |
| 4 | 18 | 18 | 17 | 0.058 | 41.0 |
| 5 | 68 | 48 | 35 | 0.121 | 43.75 |
| 6 | 82 | 50 | 34 | 0.339 | 55.5 |
| 7 | 405 | 60 | 50 | 0.602 | 57.25 |
| 8 | 534 | 60 | 36 | 0.712 | 67.0 |
| 9 | 1027 | 60 | 50 | 1.021 | 79.75 |

## 消融对比（同 beam/depth/time_budget）

| 变体 | 路线 | 最高层 | 扩展 | 访问 | 去重 | beam剪枝 | 停止 |
|---|---|---|---|---|---|---|---|
| forward_only | 40 | 6 | 275 | 2173 | 35 | 1838 | depth |
| backward_only | 0 | None | 0 | 0 | 0 | 0 | None |
| bidirectional | 40 | 6 | 312 | 3251 | 63 | 2879 | depth |
| no_extra | 15 | 4 | 31 | 31 | 0 | 0 | exhausted |
| no_gy_event | 25 | 5 | 93 | 109 | 0 | 16 | exhausted |
| no_cost_payoff | 25 | 5 | 111 | 127 | 0 | 16 | exhausted |
| no_multi_card | 3 | 1 | 11 | 11 | 0 | 0 | exhausted |
| no_engine_feedback | 40 | 6 | 387 | 12422 | 0 | 11975 | depth |

- no_engine_feedback 临时移除描述/素材约束，返回 40 条路线但存在引擎不可执行候选；说明引擎反馈修正对合法性的作用。
- backward_only 不做前向搜索，只输出需求图节点/边；bidirectional 用后向最高分提供者作为额外起手种子再前向搜索。

## 确定性与引擎验证统计

- 重复搜索：equal_route_ids=True，expanded_equal=True，visited_equal=True，两次耗时 1.24s / 1.24s
- 已保存路线引擎验证成功率：15/15
- 缓存命中率、语义索引构建、搜索耗时均为本机实测；多进程加速由顺序抽样外推，非全池顺序实测。

## P15 泛化迁移

- 愚蠢的埋葬(81439173)：动作=1 路线=30 最高层=6 额外路线=30 层(1/2/3)=4/0/38 验证=[('r2510-f18d0ae8dcd9', False)] 停止=depth 缺口=[]
- 斩机 圆武(36521307)：动作=3 路线=30 最高层=6 额外路线=30 层(1/2/3)=1/3/32 验证=[('r2510-028273d70e66', False)] 停止=time_budget 缺口=[]
- 冰结界的镜魔师(9396662)：动作=2 路线=1 最高层=2 额外路线=0 层(1/2/3)=0/1/0 验证=[('r2510-e6cf20f23bb0', True)] 停止=exhausted 缺口=['no auto extra-deck route']
- 魔女的一击(36458063)：动作=3 路线=0 最高层=0 额外路线=0 层(1/2/3)=0/0/0 验证=[] 停止=exhausted 缺口=['opponent-event model missing', 'unmodeled: opponent_clause', 'no route found within search budget: exhausted', 'no auto extra-deck route']
- 炎王兽 夜叉(66413481)：动作=2 路线=1 最高层=2 额外路线=0 层(1/2/3)=0/1/0 验证=[('r2510-1825933aeb98', True)] 停止=exhausted 缺口=['no auto extra-deck route']
- 爆裂斩(40012727)：动作=1 路线=0 最高层=0 额外路线=0 层(1/2/3)=0/0/0 验证=[] 停止=exhausted 缺口=['opponent-event model missing', 'unmodeled: opponent_clause', 'no route found within search budget: exhausted', 'no auto extra-deck route']
- 贯通海鳝(69846323)：动作=1 路线=1 最高层=2 额外路线=0 层(1/2/3)=0/0/1 验证=[('r2510-a9befa3d6a94', True)] 停止=exhausted 缺口=['no auto extra-deck route']
- 无限暗魔(76520646)：动作=1 路线=1 最高层=2 额外路线=0 层(1/2/3)=0/0/1 验证=[('r2510-4c4fd20f008c', True)] 停止=exhausted 缺口=['opponent-event model missing', 'unmodeled: IsCanChangePosition,opponent_clause', 'no auto extra-deck route']
- 雷火沸动质量驱动器(53276089)：动作=2 路线=0 最高层=0 额外路线=0 层(1/2/3)=0/0/0 验证=[] 停止=exhausted 缺口=['opponent-event model missing', 'unmodeled: opponent_clause,v2_approximation', 'no route found within search budget: exhausted', 'no auto extra-deck route']