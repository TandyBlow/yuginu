# SEARCH_FAILURE_AUDIT —— R17 真实 40 卡搜索失败诊断

本报告检查 A/B 两组 seed 1/7 的 R17 失败原因；所有结论来自引擎实际搜索统计，不把静态语义可达当作胜利。


## A_zhanji_vs_yaosheng seed 1

- 状态: `BUDGET_EXHAUSTED`; found=False; route_len=0; 耗时 25.013s
- 节点: decision_expansions=390/1500; engine_steps=2442; max_depth=165; cycles=125; dedup_pruned=308
- 叶子原因: {'turn_changed': 120, 'cycle_SELECT_IDLECMD': 119, 'cycle_SELECT_CHAIN': 6}
- 首动作分布: {'activate:c89558743:2:5:d0': 389, 'None': 1}
- 代表失败前缀: ['activate:c89558743:2:5:d0', 'place:1/8/0', 'no_chain', 'select:c94145021@p1:2:3', 'select:c42141493@p1:1:5', 'select:c36521307@p1:1:1', 'activate:c36521307:2:1:d584340912', 'select:c16360142@p1:1:1', 'place:1/4/2', 'position:1', 'summon:c17946349:2:3', 'place:1/4/1']
- 假设检查:
  - [命中] 起始手牌无致命伤害: root field ATK=0; 需展开而非手牌直击
  - [未命中] 合法行动缺口: unsupported=None
  - [命中] 状态合并/去重误剪: dedup_pruned=308 por=0
  - [命中] 自锁/限制未处理: root restrictions={'0': {'cannot_ss': False, 'cannot_summon': False, 'cannot_activate': False}, '1': {'cannot_ss': False, 'cannot_summon': False, 'cannot_activate': False}}
  - [未命中] 深度/步数上限: max_depth=165 limit_hit=False
  - [命中] 排序偏置（首动作集中）: top_first=389/390
  - [命中] 循环/回到同状态: cycles=125 leaf={'turn_changed': 120, 'cycle_SELECT_IDLECMD': 119, 'cycle_SELECT_CHAIN': 6}
  - [命中] 搜索爆炸/预算耗尽: expansions=390 budget_left=1110
  - [命中] 缺少计划引导: max_legal=12; H1 为排序 DFS，无显式资源反向计划
  - [未命中] 动作/卡牌过集中: top_card=105/427

## A_zhanji_vs_yaosheng seed 7

- 状态: `FOUND_LETHAL`; found=True; route_len=144; 耗时 2.539s
- 节点: decision_expansions=59/1500; engine_steps=139; max_depth=128; cycles=0; dedup_pruned=0
- 叶子原因: {'win': 1}
- 首动作分布: {'activate:c36521307:2:0:d584340912': 58, 'None': 1}
- 代表失败前缀: ['activate:c36521307:2:0:d584340912', 'select:c17946349@p1:1:1', 'place:1/4/2', 'position:1', 'activate:c79015062:2:2:d1264240992', 'place:1/8/0', 'select:c86605184@p1:2:2', 'place:1/4/1', 'position:1', 'select:c36521307@p1:1:1', 'summon:c20455229:2:3', 'place:1/4/3']
- 假设检查:
  - [命中] 起始手牌无致命伤害: root field ATK=0; 需展开而非手牌直击
  - [未命中] 合法行动缺口: unsupported=None
  - [未命中] 状态合并/去重误剪: dedup_pruned=0 por=0
  - [命中] 自锁/限制未处理: root restrictions={'0': {'cannot_ss': False, 'cannot_summon': False, 'cannot_activate': False}, '1': {'cannot_ss': False, 'cannot_summon': False, 'cannot_activate': False}}
  - [未命中] 深度/步数上限: max_depth=128 limit_hit=False
  - [命中] 排序偏置（首动作集中）: top_first=58/59
  - [未命中] 循环/回到同状态: cycles=0 leaf={'win': 1}
  - [未命中] 搜索爆炸/预算耗尽: expansions=59 budget_left=1441
  - [命中] 缺少计划引导: max_legal=15; H1 为排序 DFS，无显式资源反向计划
  - [未命中] 动作/卡牌过集中: top_card=18/183
- R18 结果: 已找到真实胜利路线 len=144，原始引擎重放={'ok': True, 'win': {'status': 'WIN_SELF', 'winner': 1, 'reason': 1}, 'reason': None, 'final_lp': [0, 8000]}

## B_yaosheng_vs_zhanji seed 1

- 状态: `BUDGET_EXHAUSTED`; found=False; route_len=0; 耗时 25.005s
- 节点: decision_expansions=405/1500; engine_steps=3043; max_depth=114; cycles=0; dedup_pruned=473
- 叶子原因: {'turn_changed': 86}
- 首动作分布: {'no_chain': 404, 'None': 1}
- 代表失败前缀: ['no_chain', 'no_chain', 'no_chain', 'spsummon:c13597785:2:1', 'position:1', 'no_chain', 'summon:c12375297:2:1', 'place:1/4/1', 'no_chain', 'spsummon:c42302563:64:2', 'select:c12375297@p1:4:1', 'place:1/4/2']
- 假设检查:
  - [命中] 起始手牌无致命伤害: root field ATK=0; 需展开而非手牌直击
  - [未命中] 合法行动缺口: unsupported=None
  - [命中] 状态合并/去重误剪: dedup_pruned=473 por=0
  - [命中] 自锁/限制未处理: root restrictions={'0': {'cannot_ss': False, 'cannot_summon': False, 'cannot_activate': False}, '1': {'cannot_ss': False, 'cannot_summon': False, 'cannot_activate': False}}
  - [未命中] 深度/步数上限: max_depth=114 limit_hit=False
  - [命中] 排序偏置（首动作集中）: top_first=404/405
  - [未命中] 循环/回到同状态: cycles=0 leaf={'turn_changed': 86}
  - [命中] 搜索爆炸/预算耗尽: expansions=405 budget_left=1095
  - [命中] 缺少计划引导: max_legal=13; H1 为排序 DFS，无显式资源反向计划
  - [命中] 动作/卡牌过集中: top_card=249/541

## B_yaosheng_vs_zhanji seed 7

- 状态: `FOUND_LETHAL`; found=True; route_len=125; 耗时 1.812s
- 节点: decision_expansions=40/1500; engine_steps=120; max_depth=109; cycles=0; dedup_pruned=0
- 叶子原因: {'win': 1}
- 首动作分布: {'spsummon:c59581480:2:0': 39, 'None': 1}
- 代表失败前缀: ['spsummon:c59581480:2:0', 'position:1', 'activate:c59581480:4:2:d953303680', 'select:c64491754@p1:1:0', 'place:1/8/0', 'activate:c64491754:8:0:d1031868064', 'select:c59581480@p1:4:2', 'no_chain', 'select:c56651978@p1:1:2', 'place:1/4/2', 'yes:c56651978', 'no_chain']
- 假设检查:
  - [命中] 起始手牌无致命伤害: root field ATK=0; 需展开而非手牌直击
  - [未命中] 合法行动缺口: unsupported=None
  - [未命中] 状态合并/去重误剪: dedup_pruned=0 por=0
  - [命中] 自锁/限制未处理: root restrictions={'0': {'cannot_ss': False, 'cannot_summon': False, 'cannot_activate': False}, '1': {'cannot_ss': False, 'cannot_summon': False, 'cannot_activate': False}}
  - [未命中] 深度/步数上限: max_depth=109 limit_hit=False
  - [命中] 排序偏置（首动作集中）: top_first=39/40
  - [未命中] 循环/回到同状态: cycles=0 leaf={'win': 1}
  - [未命中] 搜索爆炸/预算耗尽: expansions=40 budget_left=1460
  - [命中] 缺少计划引导: max_legal=12; H1 为排序 DFS，无显式资源反向计划
  - [未命中] 动作/卡牌过集中: top_card=18/113
- R18 结果: 已找到真实胜利路线 len=125，原始引擎重放={'ok': True, 'win': {'status': 'WIN_SELF', 'winner': 1, 'reason': 1}, 'reason': None, 'final_lp': [-1900, 8000]}
