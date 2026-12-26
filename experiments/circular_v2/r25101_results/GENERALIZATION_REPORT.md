# 泛化报告（P14）

冻结刻魔算法/参数后，冷启动运行以下主题；替换答案未预设：

| 卡号 | 名称 | 搜索状态 | 路线数 | 引擎 | 替换计划 | 优化状态 |
|---|---|---|---|---|---|---|
| 36521307 | 斩机圆武 | VERIFIED | 14 | ENGINE_REJECTED | True | ENGINE_REJECTED |
| 87804365 | 斩机超阶乘 | PROVEN_IMPOSSIBLE | 0 | None | None | NOT_ATTEMPTED |
| 13597785 | 耀圣之花诗 卢西娜 | PROVEN_IMPOSSIBLE | 0 | None | None | NOT_ATTEMPTED |
| 81439173 | 愚蠢的埋葬 | BUDGET_EXHAUSTED | 0 | None | None | NOT_ATTEMPTED |
| 37617348 | 救援ACE队 消防栓 | VERIFIED | 20 | VERIFIED | True | VERIFIED |
| 9396662 | 冰结界的镜魔师 | VERIFIED | 1 | VERIFIED | False | UNSUPPORTED |
| 36458063 | 魔女的一击 | PROVEN_IMPOSSIBLE | 0 | None | None | NOT_ATTEMPTED |

## 说明

- **斩机圆武** (36521307): 名称解析=resolved_by_name；优化={'status': 'ENGINE_REJECTED', 'candidate_count': 3, 'route_successes': 3, 'seconds': 1.8, 'experiments': {'A': {'verified': 0, 'rejected': 0}, 'B': {'verified': 0, 'rejected': 0}, 'C': {'verified': 0, 'rejected': 0}, 'D': {'verified': 0, 'rejected': 0}, 'E': {
- **斩机超阶乘** (87804365): 名称解析=closest_db_match_to_超阶乘至拉普拉斯；优化={'status': 'NOT_ATTEMPTED', 'reason': 'no_route_found'}
- **耀圣之花诗 卢西娜** (13597785): 名称解析=closest_db_match_to_耀圣小红；优化={'status': 'NOT_ATTEMPTED', 'reason': 'no_route_found'}
- **愚蠢的埋葬** (81439173): 名称解析=resolved_by_name；优化={'status': 'NOT_ATTEMPTED', 'reason': 'no_route_found'}
- **救援ACE队 消防栓** (37617348): 名称解析=starter_choice_for_救援ACE；优化={'status': 'VERIFIED', 'candidate_count': 8, 'route_successes': 8, 'seconds': 1.56, 'experiments': {'A': {'verified': 0, 'rejected': 0}, 'B': {'verified': 0, 'rejected': 0}, 'C': {'verified': 0, 'rejected': 0}, 'D': {'verified': 0, 'rejected': 0}, 'E': {'verif
- **冰结界的镜魔师** (9396662): 名称解析=resolved_by_name；优化={'status': 'UNSUPPORTED', 'reason': 'no_concrete_search'}
- **魔女的一击** (36458063): 名称解析=resolved_by_name；优化={'status': 'NOT_ATTEMPTED', 'reason': 'no_route_found'}

## 负面结果与状态边界

- **名称解析**：`超阶乘至拉普拉斯`、`耀圣小红`、`救援ACE` 在本地 DB 无完全同名记录，已使用最近匹配并保留原名称说明。
- **`PROVEN_IMPOSSIBLE` 的有限域**：`斩机超阶乘`、`耀圣之花诗 卢西娜`、`魔女的一击` 的初始域为“起手仅目标卡、无其他卡、无对手事件”，在该域内首步无合法动作即 exhausted；不能据此推断含配合卡的完整主题不可行。`魔女的一击` 四卡主动触发需要对手事件语义，本轮未求解（域外 UNSUPPORTED）。
- **`斩机圆武` 引擎拒绝**：形式搜索找到 14 条路线，但排序后首条“圆武①特召自身→圆武②检索斩机方程式”被真实引擎拒绝（场上有圆武、墓地西格马正确，但手牌无方程式）。核对卡文：圆武②要求在场时另有「斩机」怪兽召唤·特殊召唤，模型误把自身特召当作②的触发，属 V2 触发条件过近似；单步路线 `r25101-cdd35ffa9126`（仅①）引擎验证通过。
- **`愚蠢的埋葬`**：`BUDGET_EXHAUSTED`（15s 时间预算耗尽，未穷举）。
- **`冰结界的镜魔师`**：找到 1 条引擎验证路线，但替换计划为`no_concrete_search`（路线不含具体检索实体），优化状态 `UNSUPPORTED`。
