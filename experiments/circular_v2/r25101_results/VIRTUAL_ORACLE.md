# 虚拟穷举对照（P13）

通过 15/15 个 A–O 案例。

| 案例 | 问题 | 期望 | 结果 |
|---|---|---|---|
| A | 通常召唤怪可被自特召怪替换 | self-special strictly dominates | True |
| B | 自特召需要额外手卡 | not strict dominance | {'dom': False, 'worse': ['opening_slots']} |
| C | 两者都能连接召唤但一个不能作融合素材 | capability loss blocks dominance | {'dom': False, 'lost': ['fusion_material:1']} |
| D | 替换改变墓地效果 | grave effect capability differs | {'dom': False} |
| E | 省手卡但多占2张卡组组件 | incomparable | {'better': ['opening_slots'], 'worse': ['deck_component_cards']} |
| F | 保留通召但加入严重锁 | lock_count blocks dominance | {'dom': False, 'worse': ['lock_count']} |
| G | 当前终场相同但下回合资源不同 | resource difference not E0 | {'axis': ['hand_remaining']} |
| H | 同路线受干扰后不同 | interference requires external probe | {'eq': 'E0'} |
| I | 替换中间动作需调整后续非连续动作 | dependency edge | {'dep_plan': True} |
| J | 局部替换失败但全局重规划成功 | exhaustive finds route | {'n_paths': 6, 'paths': [['a', 'b', 'c', 'd'], ['a', 'b', 'd'], ['a', 'c', 'd']]} |
| K | 单替换无收益两个一起才严格更好 | only pair dominates | {'dom1': False, 'dom2': True} |
| L | 替换秘密使用测试填充卡 | filler excluded | {'filler_in_formal_pool': False} |
| M | 同名不同实体被错误复用 | identity is cid not name | {'map_diff': True, 'identity_1': True} |
| N | 同效果签名不同身份去重漏解 | formal enumeration keeps both | {'enum_keeps_both': True, 'old_dedup_drops': 97651499} |
| O | 路线接受暂时资源损失后得到更强结果 | final state dominates despite intermediate loss | {'n_paths': 1, 'has': True} |

限制：这是抽象资源/能力模型穷举对照，不替代真实引擎重放。
