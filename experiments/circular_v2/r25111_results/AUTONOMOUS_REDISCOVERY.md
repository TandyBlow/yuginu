# 自主重新发现（R25.11.1 P4/P12）

- 运行时长 23.34s；牌组使用通用 7 组件×3 + 6 张额外候选，手牌=起始卡+4填充；未读取验收答案文件。
- 单卡无目标探测（正常/禁通召）与目标导向 H 案例分开保存。

## 无目标单卡探测（top route by route_score，非完整帕累托前沿）

- single_60764609: status=DEPTH_BOUNDED, n_routes=10, goal=False, verify=[(True, True, True)]
  - steps: activate:60764609:e1 -> activate:98567237:e1 -> trigger:97651498:e1 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> link_summon:49867899(28803166,60764609) -> activate:49867899:e1(60764609,60764609) -> trigger:28143384:e1(19000848)
  - field={'28143384': 1, '49867899': 1} szone={} normal_used=False legal={'value:followup': 1, 'value:next_turn': 1, 'value:recycle': 1} cond={'grave:bounce': 1, 'value:followup': 1, 'lock:continuous': 1}
- single_60764609_nonormal: status=DEPTH_BOUNDED, n_routes=10, goal=False, verify=[(True, True, True)]
  - steps: activate:60764609:e1 -> activate:98567237:e1 -> trigger:97651498:e1 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> link_summon:49867899(28803166,60764609) -> activate:49867899:e1(60764609,60764609) -> trigger:28143384:e1(19000848)
  - field={'28143384': 1, '49867899': 1} szone={} normal_used=False legal={'value:followup': 1, 'value:next_turn': 1, 'value:recycle': 1} cond={'grave:bounce': 1, 'value:followup': 1, 'lock:continuous': 1}
- single_98567237: status=DEPTH_BOUNDED, n_routes=10, goal=False, verify=[(True, True, True)]
  - steps: activate:98567237:e1 -> trigger:97651498:e1 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> activate:98567237:e2(28803166,60764609) -> trigger:46640168:e1(28803166) -> link_summon:49867899(46640168,28803166) -> activate:49867899:e1(60764609,46640168) -> trigger:28143384:e1(19000848)
  - field={'28143384': 1, '49867899': 1} szone={} normal_used=False legal={'value:followup': 1, 'value:next_turn': 1, 'value:recycle': 1} cond={'grave:bounce': 1, 'value:followup': 1, 'lock:continuous': 1}
- single_98567237_nonormal: status=DEPTH_BOUNDED, n_routes=10, goal=False, verify=[(True, True, True)]
  - steps: activate:98567237:e1 -> trigger:97651498:e1 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> activate:98567237:e2(28803166,60764609) -> trigger:46640168:e1(28803166) -> link_summon:49867899(46640168,28803166) -> activate:49867899:e1(60764609,46640168) -> trigger:28143384:e1(19000848)
  - field={'28143384': 1, '49867899': 1} szone={} normal_used=False legal={'value:followup': 1, 'value:next_turn': 1, 'value:recycle': 1} cond={'grave:bounce': 1, 'value:followup': 1, 'lock:continuous': 1}
- single_97651498: status=DEPTH_BOUNDED, n_routes=10, goal=False, verify=[(True, True, True)]
  - steps: normal_summon:97651498 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> link_summon:49867899(28803166,60764609) -> activate:49867899:e1(97651498,60764609) -> trigger:28143384:e1(19000848)
  - field={'28143384': 1, '49867899': 1} szone={} normal_used=True legal={'value:followup': 1, 'value:next_turn': 1, 'value:recycle': 1} cond={'lock:continuous': 1}
- single_97651498_nonormal: status=EXHAUSTED_COMPLETE, n_routes=0, goal=False, verify=[]
- single_28803166: status=DEPTH_BOUNDED, n_routes=10, goal=False, verify=[(True, True, True)]
  - steps: normal_summon:28803166 -> trigger:28803166:e1(60764609) -> link_summon:2463794(28803166)
  - field={'2463794': 1} szone={} normal_used=True legal={'value:followup': 2, 'value:next_turn': 1, 'value:recycle': 1} cond={}
- single_28803166_nonormal: status=EXHAUSTED_COMPLETE, n_routes=0, goal=False, verify=[]
- single_96576187: status=DEPTH_BOUNDED, n_routes=9, goal=False, verify=[(True, True, True)]
  - steps: normal_summon:96576187 -> link_summon:2463794(96576187) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> link_summon:49867899(28803166,60764609) -> activate:49867899:e1(96576187,60764609) -> trigger:28143384:e1(19000848)
  - field={'28143384': 1, '49867899': 1} szone={} normal_used=True legal={'value:followup': 1, 'value:next_turn': 1, 'value:recycle': 1} cond={'lock:continuous': 1}
- single_96576187_nonormal: status=EXHAUSTED_COMPLETE, n_routes=0, goal=False, verify=[]

## 目标导向发现（自主求解，不提供路线）

- H1_eng_2lvl6: goal=True states=28 routes=2
- H2_eng_caesar: goal=True states=25 routes=2
- H3_eng_desirae_equip: goal=True states=4 routes=2
- H4_tract_desirae_equip: goal=True states=2 routes=2
- H5_lurrie_desirae_equip: goal=False states=0 routes=0
- H6_lacrima_caesar: goal=True states=6 routes=2
- H6_lacrima_desirae_equip: goal=False states=0 routes=0
- H7_tract_unchained: goal=True states=655 routes=2
- H7_tract_desirae_equip: goal=True states=2 routes=2

## 限制
- 只保存按 route_score 排序的最高路线与状态计数；未保存完整非支配终场集合；探索预算 depth=12/expansions=1400，H5/H6 的goal=false 是预算内未找到而非证明不存在。

