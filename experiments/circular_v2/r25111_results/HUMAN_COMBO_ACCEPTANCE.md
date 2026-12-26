# 外部验收 H1–H8（R25.11.1 P12）

- 冻结目录 `r25111_acceptance/acceptance_cases.json` (sha256 c3df662a..., README f00795f6...)，生产搜索模块未导入。
- 本轮为程序自主求解+引擎复验结果；H8 扰动矩阵未执行。

- H1_eng_2lvl6: goal_met=True, n_goal_states=28, n_routes=2, engine_verify=[(True, True, True)]
  - 路线: activate:60764609:e1 -> activate:98567237:e1 -> trigger:97651498:e1 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> link_summon:49867899(28803166,60764609) -> activate:49867899:e1(60764609,60764609) -> trigger:28143384:e1(19000848) -> trigger:19000848:e2 -> activate:71593652:e1(97651498,28803166) -> activate:49867899:e2(46640168)
  - 终场: field={'28143384': 1, '46640168': 1} szone={'49867899': 1} equips=[{'equip': 49867899, 'target': 46640168, 'from': 'FIELD'}] xyz_mats={} legal={'value:next_turn': 1, 'value:recycle': 1} static=None cond={'lock:continuous': 1, 'protect:target': 1}
- H2_eng_caesar: goal_met=True, n_goal_states=25, n_routes=2, engine_verify=[(True, True, True)]
  - 路线: activate:60764609:e1 -> activate:98567237:e1 -> trigger:97651498:e1 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> link_summon:49867899(28803166,60764609) -> activate:49867899:e1(60764609,60764609) -> trigger:28143384:e1(19000848) -> trigger:19000848:e2 -> activate:71593652:e1(97651498,28803166) -> xyz_summon:79559912(28143384,46640168)
  - 终场: field={'49867899': 1, '79559912': 1} szone={} equips=[] xyz_mats={'79559912': [28143384, 46640168]} legal={'value:next_turn': 1, 'value:recycle': 1} static=None cond={'negate:activation': 1, 'negate:activation_destroy': 1, 'lock:continuous': 1}
- H3_eng_desirae_equip: goal_met=True, n_goal_states=4, n_routes=2, engine_verify=[(True, True, True)]
  - 路线: activate:60764609:e1 -> activate:98567237:e1 -> trigger:97651498:e1 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> activate:98567237:e2(28803166,60764609) -> trigger:46640168:e1(28803166) -> link_summon:49867899(46640168,28803166) -> activate:49867899:e1(46640168,2463794) -> activate:49867899:e2(11464648)
  - 终场: field={'11464648': 1} szone={'49867899': 1} equips=[{'equip': 49867899, 'target': 11464648, 'from': 'FIELD'}] xyz_mats={} legal={} static=None cond={'lock:continuous': 1, 'protect:target': 1, 'protect:effect': 1}
- H4_tract_desirae_equip: goal_met=True, n_goal_states=2, n_routes=2, engine_verify=[(True, True, True)]
  - 路线: activate:98567237:e1 -> trigger:97651498:e1 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> activate:98567237:e2(28803166,60764609) -> trigger:46640168:e1(28803166) -> normal_summon:28803166 -> link_summon:49867899(46640168,28803166) -> activate:49867899:e1(46640168,2463794) -> activate:49867899:e2(11464648)
  - 终场: field={'11464648': 1} szone={'49867899': 1} equips=[{'equip': 49867899, 'target': 11464648, 'from': 'FIELD'}] xyz_mats={} legal={} static=None cond={'lock:continuous': 1, 'protect:target': 1, 'protect:effect': 1}
- H5_lurrie_desirae_equip: goal_met=False, n_goal_states=0, n_routes=0, engine_verify=[]
- H6_lacrima_caesar: goal_met=True, n_goal_states=6, n_routes=2, engine_verify=[(True, True, True)]
  - 路线: normal_summon:28803166 -> trigger:28803166:e1(60764609) -> link_summon:2463794(28803166) -> activate:2463794:e1(28803166) -> activate:60764609:e3 -> link_summon:49867899(28803166,60764609) -> activate:49867899:e1(28803166,28803166) -> trigger:46640168:e1(60764609) -> xyz_summon:79559912(46640168,60764609)
  - 终场: field={'49867899': 1, '79559912': 1} szone={} equips=[] xyz_mats={'79559912': [46640168, 60764609]} legal={} static=None cond={'negate:activation': 1, 'negate:activation_destroy': 1, 'lock:continuous': 1}
- H6_lacrima_desirae_equip: goal_met=False, n_goal_states=0, n_routes=0, engine_verify=[]
- H7_tract_unchained: goal_met=True, n_goal_states=655, n_routes=2, engine_verify=[(True, True, True)]
  - 路线: activate:98567237:e1 -> trigger:97651498:e1 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> link_summon:49867899(28803166,60764609) -> activate:49867899:e1(97651498,60764609) -> trigger:28143384:e1(19000848) -> link_summon:24269961(49867899,28143384) -> trigger:24269961:e1
  - 终场: field={'24269961': 1} szone={} equips=[] xyz_mats={} legal={'value:followup': 2, 'grave:send': 1, 'removal:destroy': 1} static=None cond={'value:followup': 2, 'value:next_turn': 1, 'value:recycle': 1, 'grave:bounce': 1}
- H7_tract_desirae_equip: goal_met=True, n_goal_states=2, n_routes=2, engine_verify=[(True, True, True)]
  - 路线: activate:98567237:e1 -> trigger:97651498:e1 -> link_summon:2463794(97651498) -> activate:2463794:e1(28803166) -> trigger:28803166:e1(60764609) -> activate:60764609:e3 -> activate:98567237:e2(28803166,60764609) -> trigger:46640168:e1(28803166) -> normal_summon:28803166 -> link_summon:49867899(46640168,28803166) -> activate:49867899:e1(46640168,2463794) -> activate:49867899:e2(11464648)
  - 终场: field={'11464648': 1} szone={'49867899': 1} equips=[{'equip': 49867899, 'target': 11464648, 'from': 'FIELD'}] xyz_mats={} legal={} static=None cond={'lock:continuous': 1, 'protect:target': 1, 'protect:effect': 1}

## 冲突记录

- 任务书 H3 称赫赫君王可“同时无效两张表侧卡、同回合再发动受限”；本地 cards.cdb/Lua 的 11464648 没有无效类效果，仅有融合召唤送墓、装备时不受非刻魔效果影响、送墓回收。保留该冲突，不伪造验收成功。
- H8 扰动（禁止组件/改投入/预抽检索目标/禁通召/加入光恶魔/改额外区/换素材/加干扰/改槽位）未完整执行；已有单卡禁通召与装备破坏探针作为部分扰动证据；赫赫君王送墓回收效果未做引擎探针。

