# R22 跨卡组泛化：第三卡组英雄（Hero）与来源

## 1. 第三卡组来源与合规

- 文件：`experiments/circular_v2/r22/decks/hero_third.ydk`（因 `.gitignore` 含 `*.ydk`，提交时需 `git add -f` 保留）。
- 来源：`experiments/circular_v2/r17/_survey_tmp/bindings-search/ygo-agent/assets/deck/Hero.ydk`，sha256 `9f406364572268736c432491665f13bc8aec9b57f93e3783ef3248680b35904c`，副本同哈希。
- 结构：主卡组 40、额外 15（10 融合 + 3 连接 + 1 超量）；融合为主，按任务要求作为未在 R1–R21 用户实验中使用过的第三卡组，公开来源可追溯。详见 `r22_results/third_deck_provenance.json`。
- 规则与数据源哈希：cards.cdb `38084ff6…`、v2.sqlite3 `1b93e8b3…`、index_v2.sqlite3 `acdd2978…`、ocgcore.dll `4a6a1617…`。
- 冻结后未针对英雄调参；发现/评估使用同一冷启动代码与读取守卫，隔离违规 0。

## 2. 冷启动发现结果

开发种子 15001–15020，E2，250 节点/3.5s，4 workers：173 条战术（原始 888，去重率 0.805），80 条源轨迹（1 胜 79 败），引擎节点 4875，321.2 nodes/s，21.3 tactics/s；超图 173 超边、94 节点、154 平衡/19 非平衡、14 胜源边、159 仅败源边、116 限制边；隔离违规 0。英雄的融合/连接素材在 `resources/material_rules.py` 中生成通用素材要求，许多文本含通常召唤/攻守/等级限定被标 unmodeled 并被规划拒绝，而不是猜满足。

## 3. 正式评估（100 种子 14201–14300）

英雄所有方法结果：
- empty 0/100；single 0/100（全部 plan_fail exhausted）；win_only 0/100（planner_exhausted 100）；failure_only/balanced/cross/repair 0/100（exhausted 75–77、time_limit 22–24、max_attempts 1）；hyper 0/100（plan_fail 73——其中 time_limit 59/exhausted 14；prompt_mismatch 20；op_not_available 7）；H1 0/100（node_budget 100）；R21 对照不适用（无冻结英雄记录）。
- 配对 McNemar：所有对比 0 vs 0，p=1.0。

## 4. 首次失败与差距分析

- 规划层：多数种子规划耗尽或超时（repair exhausted 75/100、time_limit 24/100），说明资源前提取/重建不够或目标（致死）无法从抽象状态推出；H1 也 0 胜，说明英雄本身在当前对手（斩机）下胜率/搜索难度更高，不能仅归因于 R22。
- 执行层：hyper 有 20/100 prompt_mismatch、7/100 op_not_available，说明从策略窗口抽出的 op 序列与英雄融合/连接素材选择/提示窗口的引擎实际多义性不匹配；这类“可抽象规划但无法按提示执行”是局部战术模型需补的关键语义（目标卡选择、素材多选顺序、连锁窗口）。
- 泛化结论：冷启动局部发现/超图/HTML/一个 A/B/C/D 组合样例均在英雄上可运行，但**没有证据表明 R22 在英雄上能获得胜利或优于 H1**；当前结果支持“流程可迁移”，不支持“制胜策略可泛化”。剩余工作应优先补执行语义与搜索剪枝，再做更大种子规模。
