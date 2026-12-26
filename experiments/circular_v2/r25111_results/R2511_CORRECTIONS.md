# R25.11.1 修正记录

- 冻结验收 `r25111_acceptance/` 原样保留；生产模块未读取该目录。
- `r2510/sp_once.py`: 识别 cdb 中 83 张“1回合只能1次特殊召唤”文本卡，state 新增 sp_used；`forward_move_special/forward_extra/forward_fusion` 拦截并标记；修复 46640168 e1 对已特召镇魂棺非法复活的模型漏洞。
- `r259/option_intent.py`: 用 `strings.conf` 的 option 文本匹配记录的分支意图（revive/to_hand 等），修复 SELECT_OPTION 首项/末项选择造成引擎走错分支。
- `r25101/formal_apply`, `r2510/forward_move_ops`: 额外卡组怪兽被加入手卡/回卡组时改为扣减 extra_req（回额外），不再污染手牌。
- 装备: 新增 `r2510/equip.py`（equips/is_equipped/match_zone/prune）；`equip_self` 动作、state flags.equips、template/record/snapshot 传递；terminal 静态保护标签区分装备赋予的 protect:target/protect:effect。
- 超量素材: xyz_summon 记录 flags.xyz_mats；`forward_costs` 实现 detach cost；超量离场 prune；`capabilities._capacity` 给出取除素材次数上限。
- 终场画像: `potential_effects` 纳入 tkind 触发/连锁窗口效果（status=window_conditional），排除 `@` 合成重复 eid；新增 capacity 字段。
- 验证: 基线引擎抽样 103/114 → 修复后 114/114；新增 4 个单测通过；凯撒两次无效/第三次不提供、装备保护开关均由真实 ocgcore 事件确认。
- 数据冲突: 本地 11464648 文本无“同时无效两张表侧卡”；外部 H3 描述保留为冲突记录，未修改 MDPro3 或本地卡库。
- 未提交任何 MDPro3 修改、未合并 master、未重写历史 R25.11 结果文件（旧基线保留，新结果在 r25111_results）。

