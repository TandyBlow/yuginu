"""Generate R259_CORRECTIONS.md (P0 audit; historical results untouched)."""

TEXT = """# R25.9 历史实现与结果审计更正（R25.10 P0）

本文件只审计并记录 R25.9 的问题；`experiments/circular_v2/r259/` 与
`experiments/circular_v2/r259_results/` 均未改动，R25.10 所有新实验写入
`experiments/circular_v2/r2510_results/`。

## 1. 人工效果分（recipes_fill.py）

`r259/recipes_fill.py::linked_fillers` 对候选填充卡使用硬编码加分并排序：
听牌者 +2、触发产生者 +1、setcode 重合 +3、属性 +1、种族 +1、可从手卡特召 +2、
可通常召唤 +1；按 `(-score, hash)` 排序。`r259/recipes_counts.py::allocate_fill`
传入固定序列 `[2]+[1]*6+[2]*6+[1]*6`，第一轮先给每张 2 张副本，属于固定
“2 张优先”策略。`r2510` 不再调用这些人工分和固定序列：候选来自语义动作与
需求推导，副本数来自路线需求、覆盖率（超几何）与反事实测试。

## 2. 手牌评估（handeval.py）p_brick 与 p_combo 定义问题

- `has_starter = any(all(any(r[0][j][0]) for r in roles_in) for j in range(len(tactics)))`：
  内层 `any(r[0][j][0])` 对非空元组恒为真，实际没有检查槽位与 card id/filter 的匹配。
- `p_combo` 把对手行动依赖（`opponent_play_required`）的战术也计入，未排除对手事件。
- `p_brick` 只覆盖“无 starter 且无 extender”的极窄情况；extender 定义为任一主卡组
  非额外卡满足 `hand_self_special OR (normal_summonable AND actions 非空)`，
  几乎所有怪物都算 extender，因此低报卡手率。
- `exact_metrics` 的 `extra_ok` 只看额外槽位数量，不检查素材是否可凑齐。
- D5 历史报告 0.19%（1281/658008）卡手仅统计 救金鱼/神数的神击/锻冶师
  组合；真实引擎 200 手抽样分类：engine_verified_line 74（约 37%）、
  starter_no_line 125（62.5%）、brick 1（0.5%）。模型 p_combo=0.3526
  与引擎 37% 接近但构成不同。

## 3. S5 联合收益判据与 counterfactual

`r259/joint.py::verify_pair` 把 A、B 两条计划步骤拼接后顺序执行；
`r259/joint_cf.py::_counterfactual` 把 key_cid（starter 或卡组里第一个具体卡）
替换成中性 twin，只能证明拼接计划依赖该卡，不能证明“A、B 单独都无用、
联合才新增收益”。`verify_pair_in_deck`（D5 实际使用）甚至不做反事实，只验证
顺序执行。`composition_effect.py` 通过事件名/资源名重叠给 S5 证据；D5 的 S5
C_event 属于表层事件重合。D5 第二条战术依赖对手行动（对手 侦察兵
85087012 / 增援等），不是自足组合。R25.9 报告中“消防员组件因果链”被过度归因。

## 4. D5 卡组专项审计

- D5 主卡 40：3×救金鱼(9251497)、3×脉冲灭火员(38339996)、3×空中灭火机(64612053)、
  3×刻魔的咏圣(98567237)、2×神数蝇王(22617205)、1×涡轮湍流消防战车(37495766)，
  另有 25 张填充（多数 2 张，教导圣女 1 张），其中包含红泪(28803166)、
  锻冶师(60764609)、光道魏丝(96576187)、斩机圆武(36521307)、救援ACE消防栓等。
  额外卡组为空（extra=[]）。
- 咏圣+神数蝇王：咏圣 e1 合法检索神数蝇王(22617205)并从手卡丢弃；但神数蝇王
  的墓地效果需要自己场上有星骑士/神数怪兽且对手有盖卡，丢弃它不会触发任何
  效果，也不产生终场。这是合法但零收益的检索+丢弃。
- 消防员组件：救金鱼不是启动点，只在空中灭火机 e3 中充当丢弃素材；脉冲灭火员/
  空中灭火机链条部分依赖对手行动；救金鱼 3 张来自 `recipes_counts.py`
  的变量槽位枚举（81 次评估，chosen_var 全 3），不是路线需求推导。
- 25 张未验证填充：在 R259 中不参与 tactics，但占 25/40 槽位；若禁止这些卡，
  主卡只剩 15 张，不满足 40 张下限，R259 的 `allocate_fill` 会重新补入填充。
  0.19% 卡手率不可信（见 §2）；引擎 200 手抽样为 0.5% brick，且另有 62.5%
  starter_no_line。
- 额外卡组为空的根因不是“现有 combo 不需要额外”，而是：
  1) `r259/extra_planner.py::discover_extra` 只按 hash 抽最多 8 个额外目标；
  2) `r259/extra_materials.py::material_sets` 只把单个可通常召唤/手卡自特召的
     怪兽当素材，不用 combo 产生的 token/墓地复活/额外怪，且 MAX_SETS=160、
     每目标 ≤6 次尝试、达到 max_verify 即停；
  3) mixed_500 发现日志：77894049 xyz 3 sets 0 attempts；18969888 synchro 0 sets；
     42302563 synchro 160 sets 6 attempts 0 ok；40673853 xyz 6 sets 2 attempts 2 失败；
  4) `exp_joint` 曾在 85692042 励辉士 入魔蝇王上发现 5 条 Xyz 线，但没有接回
     builder；
  5) D5 的 core_main 来自 tactic_req，没有额外战术，`extra_max_verify=4`，
     builder 选择时 extra 为空。
  因此是候选生成、素材建模、搜索预算和评估未奖励续行共同造成的空额外。

## 5. 其他人工阈值/风险清单

- `linked_fillers` 的人工分与固定排序；`allocate_fill` 固定 2 张优先；
  `recipes_counts.py` 的 variable_k、Pareto 字典序阈值；
  `handeval.py` 的 p_brick/p_combo/extender/utility 定义；
  `extra_planner.py` MAX_SETS=160、≤6 次尝试、额外目标抽样上限；
  `joint.py` 的 S5 事件重叠判据和仅 starter/named 卡的反事实。
- 候选池不是全卡池：R25.9 的 `all` 是 1800 张并集，D5 来自 mixed_500；R25.10
  改用 cards.cdb 全池 14552 个非 token 卡（12278 主卡 + 2274 额外）。
- 答案泄漏风险：R25.9 的 D1 有 `witch_preloaded_route` 预置路线；若干实验使用
  已知卡表/历史成功路线/特定卡池；R25.10 的搜索器只从 `--target` 参数读目标，
  不读取人类卡组、历史路线或卡名表（见 freeze/novelty 与报告 P13 说明）。

## 6. R25.10 的新口径（不沿用旧结论）

- 不再用人工效果分、固定副本数、历史出现频率选择组件。
- 1 卡启动、咏圣+任意手卡、2 卡/3 卡组合与额外卡组均重新从真实语义与引擎
  验证；新结果见 ROUND2510_REPORT.md 与各专项报告。
"""
