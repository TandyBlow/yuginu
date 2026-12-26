# 虚拟池穷举验证 A-T（R25.10.2 P12）

- 通过: 20/20

| 案例 | 通过 | 穷举状态 | 求解状态 | 漏解 | 假解 | 秒 | 峰值KB |
|---|---|---|---|---|---|---|---|
| A | True | 2 | 2 | [] | [] | 0.001 | 5.0 |
| B | True | 3 | 3 | [] | [] | 0.0016 | 9.8 |
| C | True | 4 | 4 | [] | [] | 0.0025 | 19.6 |
| D | True | 1 | 1 | [] | [] | 0.0 | 1.1 |
| E | True | 1 | 1 | [] | [] | 0.001 | 1.1 |
| F | True | 6 | 6 | [] | [] | 0.0046 | 25.2 |
| G | True | 3 | 3 | [] | [] | 0.0015 | 8.9 |
| H | True | 3 | 3 | [] | [] | 0.002 | 9.1 |
| I | True | 5 | 5 | [] | [] | 0.004 | 25.2 |
| J | True | 2 | 2 | [] | [] | 0.002 | 5.4 |
| K | True | 2 | 2 | [] | [] | 0.001 | 5.1 |
| L | True | 1 | 1 | [] | [] | 0.001 | 1.1 |
| M | True | 1 | 1 | [] | [] | 0.0 | 1.4 |
| N | True | 4 | 4 | [] | [] | 0.005 | 25.1 |
| O | True | 3 | 3 | [] | [] | 0.004 | 9.0 |
| P | True | 7 | 7 | [] | [] | 0.0041 | 31.4 |
| Q | True | 3 | 3 | [] | [] | 0.002 | 9.0 |
| R | True | 4 | 4 | [] | [] | 0.0027 | 19.7 |
| S | True | 3 | 3 | [] | [] | 0.0025 | 9.0 |
| T | True | 4 | 4 | [] | [] | 0.003 | 19.7 |

## 案例说明

- A: 省通召但手里没有可通召怪；checks={"normal_cap_present": true, "safe": true}
- B: 省通召可开启第二次完整展开；checks={"field2_reachable": true, "saved_normal_required": true, "safe": true}
- C: 同一起手/代价按不同顺序执行；checks={"both_terminals": true, "no_false_both": true, "safe": true}
- D: 检索目标已在手，仍可检索另一张继续；checks={"deck_copy_available": true, "safe": true}
- E: 目标上手且所有替代路线失效；checks={"no_field": true, "safe": true}
- F: 卡组特召目标上手但手里也能特召；checks={"field3": true, "safe": true}
- G: 两个起动点争抢通召；checks={"both_single": true, "no_both": true, "safe": true}
- H: 两个起动点接力顺序；checks={"field2": true, "safe": true}
- I: 两张同名起动点一张HOPT另一张另有效果；checks={"both": true, "hopt_recorded": true, "safe": true}
- J: 原计划中断后剩余手牌替代路线；checks={"field5": true, "safe": true}
- K: 同场不同手牌阻抗不得合并；checks={"diff_key": true, "safe": true}
- L: 墓地数量不同但表面能力相同；checks={"diff_key": true, "same_caps": true, "safe": true}
- M: 墓地数量相同但卡不同能力不同；checks={"diff_caps": true, "diff_key": true, "safe": true}
- N: 省手牌但损失下回合续航；checks={"both_tradeoff": true, "hand1_tradeoff": true, "safe": true}
- O: 两个资源单独禁用无损失联合禁用损失；checks={"joint_needs_one": true, "safe": true}
- P: 当前高收益选择耗尽后续资源；checks={"late_reachable": true, "greedy_kept": true, "safe": true}
- Q: 更换融合素材顺序/组合恢复融合能力；checks={"fusion": true, "safe": true}
- R: 同终场不同资源/次数剩余；checks={"both_states": true, "safe": true}
- S: 多个阻抗共享同一代价不可同时兑现；checks={"not_both": true, "at_least_one": true, "safe": true}
- T: 所有起手都有单卡动作但无有效终场；checks={"actions_exist": true, "no_field_terminal": true, "safe": true}
