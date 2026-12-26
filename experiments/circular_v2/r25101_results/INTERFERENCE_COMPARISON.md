# 手坑干扰比较（P12）

| 手坑 | 原路线窗口 | 原ok | 路里窗口 | 路里ok | 原终场 | 路里终场 |
|---|---|---|---|---|---|---|
| 灰流丽(ash) | SELECT_CHAIN | False | SELECT_CHAIN | False | [] | [] |
| 效果遮蒙者(veiler) | SELECT_CHAIN | True | SELECT_CHAIN | True | [49867899, 28143384] | [49867899, 28143384] |
| 无限泡影(imperm) | SELECT_CHAIN | True | SELECT_CHAIN | True | [49867899, 28143384] | [49867899, 28143384] |
| 幽鬼兔(ghost_ogre) | SELECT_CHAIN | False | SELECT_CHAIN | False | [60764609] | [60764609] |
| D.D.乌鸦(dd_crow) | SELECT_CHAIN | True | SELECT_CHAIN | True | [49867899, 28143384] | [49867899, 28143384] |
| 屋敷童(ghost_belle) | SELECT_CHAIN | False | SELECT_CHAIN | False | [28803166] | [] |
| 小丑与锁鸟(droll) | SELECT_CHAIN | False | SELECT_CHAIN | False | [49867899, 28143384] | [49867899, 28143384] |
| 原始生命态 尼比鲁(nibiru) | SELECT_CHAIN | False | SELECT_CHAIN | False | [27204312] | [27204312] |

## 汇总

- **original** `r2510-2ff7ebb1cbe0`: {'n_probes': 8, 'injected': 8, 'survived': 3, 'stopped': 5, 'no_window': 0}
- **lurrie_improved** `r25101-c4908f9f4d36`: {'n_probes': 8, 'injected': 8, 'survived': 3, 'stopped': 5, 'no_window': 0}

说明：引擎从被干扰后的真实状态继续，不回滚、不补资源；未注入窗口与注入后失败分别计数。路里路线未使用通常召唤，在被阻止继续展开时仍保留通召权，但失去墓地镇魂棺的对手回合线。
