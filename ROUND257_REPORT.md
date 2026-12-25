# ROUND257_REPORT — 通用牌效数学建模与真实引擎验证

分支：`experiment/circular-v2-solver`（不合并 master，不进入 R25.8）。
本轮没有生成新的牌效标量或新的卡组评分公式；结论是“可定义的对象是什么、哪些可客观比较、哪些只能给区间/不可比”。

## 0. 交付物与数据文件

| 文件 | 内容 |
|---|---|
| `ROUND257_REPORT.md` | 本报告 |
| `experiments/circular_v2/r257_results/MATH_MODEL.md` | 状态/事件/双模拟/四域定义、公式、推导、适用条件 |
| `experiments/circular_v2/r257/*.py` | 状态 `state.py`、观察 `observe.py`、事件 `events.py`、动作 `actions.py`、等价 `equivalence.py`、四域 `regimes.py`、玩具模型 `toy_models.py`、引擎场景 `engine_lab.py`、案例 `cases_*.py`、审计 `audit_*.py`、相关卡扫描 `related_cards.py`、对照 `compare.py`、反例 `counterexamples.py`、总入口 `run_all.py`（全部 ≤200 行） |
| `experiments/circular_v2/tests/test_r257_*.py` | 性质/模型/审计/引擎测试 24 个 |
| `r257_results/toy_experiments.json` | 四域玩具实验（精确值） |
| `r257_results/audit_r256.json` | R25.6 审计数据（16,959 bytes，sha256 `0804a74f…`） |
| `r257_results/cases/*.json` | 27 个真实引擎案例标准化记录 + `summary.json` + `d7_copy_marginals.json` |
| `r257_results/related_cards.json` | 魔女的一击相关卡自动扫描（筛选条件、排除理由、潜在漏检、引擎验证映射） |
| `r257_results/compare_r256.json` | 新旧方法对照（A/B/C/人类/控制卡组） |
| `r257_results/counterexamples/counterexamples.json` | E1–E9 反例集合 |
| `r257_results/test_log.txt` | 全量 `pytest experiments/circular_v2/tests` 原始日志 |

## 1. A. R25.6 审计结论（代码位置 + 实测）

代码位置（`audit_r256.json:chain`）：`eval_sem.card_sem` = `r256/eval_sem.py:12`，`eval_sem.analytic` = `eval_sem.py:83`，`eval_slots.is_startup` = `eval_slots.py:11`（`STARTUP_TAGS` 含 `"search"`），`build_classes` = `eval_slots.py:27`，`alloc` = `eval_slots.py:84`，`search.metric_vec` = `search.py:10`，`Search._neighbors` = `search.py:95`，`Search.climb` = `search.py:134`，`deckspace.priority_pool` = `deckspace.py:46`，`deckspace.make_seed` = `deckspace.py:62`，`evaluate.evaluate` = `evaluate.py:9`。

1. **为什么选怨念/影灵衣而不选灰流丽/增殖的G**
   - `priority_pool` 排序键 `(-part, hand_trap, has_actions, cid)`：怨念（87988305）位置 19、part 1，影灵衣（88240999）位置 20、part 1，二者 `has_actions=True`；灰流丽（14558127）位置 21、part 1，增殖G（23434538）位置 22、part 1，`has_actions=False`。
   - `Search._neighbors` 只取 `priority_pool` 中未满编的前 10 个：加武(4)、纳布拉(5)、除武(6)、骷髅大王(9)、水母(10)、狼獾(12)、瓢虫(13)、代理马(14)、防火防守者(15)、电脑网挖矿(17)。灰流丽/G 排在 21/22，种子之后永远进不了邻域。
   - 种子（seed=256、mode=tactic）里有 怨念×3、影灵衣×3、灰流丽×1、增殖G×1、骷髅×1、水母×1、屋敷童×1、小丑与锁鸟×1；最终 A 保留 怨念×3、影灵衣×1、骷髅×2、水母×1。
   - 反事实：把 怨念×3 + 影灵衣×1 换成 灰流丽×3 + 增殖G×1，全部排序指标完全相同（target .319806、startup .426861、handtrap .639311、robust .068985、routes 4.270237、caps 2.721961、extra_used 3.115635）；差异仅在 `D.cards`、`D.event_type_union`（`TO_GRAVE`→空）、`compromise.prob_has_any_action` 与说明性列表。即 R25.6 对它们**完全不可区分**，选择是排序键平局规则 + top-k 截断的产物。
2. **为什么一次检索 = 启动成功**：`is_startup` 把 `"search"` 当作启动标签；`r255` pseudo_one 战术 `r256-81e6632f58ec`（tags=`["search"]`，steps=`activate 57160136, costs [{3723262 HAND}], search [3723262]`，E=[]）进入 startup；A 的 startup 0.426861 = two_card 0.337231 + pseudo_one 0.124945 − 重叠；去掉 `"search"` 标签或去掉该战术都得 0.337231，纯 search 贡献 0.08963。同时 A 的 `prob_no_tactic`=0.572979，即 57.3% 的手牌没有战术却仍被 startup 指标部分覆盖。
3. **为什么方程式/乘武投入高**：
   - 方程式（14025912）0→3 张：target .097978→.296267→.31809→.319806（边际 .198289/.021823/.001716），handtrap 同步 .783428→.639311（每加一张 -0.0416→-0.0547）；它在 6 条战术中作为 named D（`05728…, f0fdd…, f6ed…, 5567…, 23ff…, 4a34…`）。
   - 乘武（52354896）0→3 张：target .304141→.3102→.315393→.319806（边际 .006059/.005193/.004413）；它作为 `match` 槽位匹配 15 条战术（H:match 在 05728 等，D:match 在 f6ed/18934949/64cd/24c7 等，另有 6 条 H+D 同用），并作为 witness 参与 D match。
   - 字典序 AXES=`['target','startup','handtrap','robust','routes','caps','extra_used']` 且 `climb` 接受任意字典序严格改进：方程式 2→3 张 target +0.001716 即接受，代价 handtrap -0.05465、routes +0.003983。Pareto 极端对比：best_target 向量 target .3154/handtrap .7418，best_handtrap 向量 target .2891/handtrap .8773。
4. **路线重复**：expected_routes 4.270237 vs 期望不同 endpoint 签名 3.640634（比值 1.1729）；27.9831% 的手牌存在同 endpoint 重复命中；8 条 G3 战术共享 endpoint `(88021907,'G3',17946349,17946349,(88021907,))`；示例手牌 `[36521307,16360142,17946349,3723262,13090893]` 命中 16 条战术但只有 12 个不同 endpoint。R25.6 不计算后继状态，所以计数是“见证数”而非不同状态数。
5. **废件率 0 的意义**：brick 是逐卡语义标志（`hand_trap=False and has_actions=False and normal_summonable=False and self_special=False`）。A 的 brick 卡牌列表为空、prob_any_brick=0.0，但 prob_no_tactic=0.572979、prob_no_full_but_compromise=0.572979、prob_has_any_action=0.999991。乘武×3 被标 unidentified→brick=False。人类卡组报出 0.3376 的 bricks 来自 无限泡影×2 + 三战之才×1 被标 brick+unidentified；同时人类手坑率报 0.8506，若把无限泡影（已在 D5 引擎验证为手坑）计入应为 0.9。
6. **求解器覆盖偏差**：人类主卡组仅 26/40 张在 small pool 内，池外 8 种（无限泡影×2、三战之才×1、备份员@火灵天星×3、欢聚友伴·茸茸长尾山雀×2、幽鬼兔×2、抹杀之指名者×1、防火守护者×1、小世界现象×2）；额外 4/15 在池内；20 条战术中 19 条在人类卡组有 named 支撑、12 条 E 目标在人类额外。人类报告值 target .1182 / startup .3593 / routes 1.0279，程序 A .3198 / .4269 / 4.2702——差异同时受覆盖偏差与指标定义影响，不能直接当强弱结论。
7. **字典序牺牲其他收益**：见第 3 条（2→3 张方程式与 joubu 的边际都显示 target 微小增量覆盖 handtrap 大幅下降）。

## 2. B. 状态、事件与等价（实现：`state.py/observe.py/events.py/actions.py/equivalence.py`）

- 状态 schema 为 `r257_state_v1` 纯 dict：双方 LP、hand/mzone/szone/grave/banished(+位置)/extra/extra_faceup/deck_count/deck_order_known、chain、constraints（normal_summon_activity/flags/restrictions/blocked_effects）。
- 观察 `observe(state, observer)` 对非自己方手牌、里侧场上卡、里侧除外卡、对手卡组顺序遮蔽；`observation_digest` 给出可哈希观察等价类。
- 事件词汇 `events.normalize` 覆盖 30 类；无效映射由真实引擎标定（见 §4）。`summon_negated` 是启发式：`summoning` 无对应 `summoned` 且该卡 MZONE→GY/除外。
- 等价只用行为（强双模拟 `partition_refinement`：动作+事件+终局标签），不按区域卡牌集合；`outcome_equivalent` 更弱，不用于合并。
- `available_resource_count` 故意抛 `NotDefinedError`：B8 的“可用资源数”不是状态直接量。可计算的是物理卡牌数 `P(s,i)`、合法动作数 `|A(s)|` 与可达终局集合。D1 实证：5 张方程式（无墓地目标）只有 5 个 `sset` 动作（0 个 activate/summon）；5 张圆武有 5 summon + 5 mset + 5 activate = 15 个卡牌动作。同为物理 5 张，动作集完全不同。

## 3. C. 四类评价域与数学结论（详见 `MATH_MODEL.md`）

- **R0 无对手交互**：`solo` 给出可达终局集合、`win_prob`、`guaranteed_win_prob`、`sure_win`；无 chance 时为确定性结果，有抽牌 chance（已知卡组多重集）时为条件概率。
- **R1 指定对手状态**：对手纯策略 `Σ_1`（按观察信息集），`V_σ = best_response`，收益区间 `[min_σ,max_σ]`，支配关系，`minimax`。
- **R2 指定对手卡组**：加入抽牌 chance 后计算 profile 与 `maximin`。玩具 `r2_fixed_deck`：combo_heavy 下 s maximin 0.6667 > t 0.3333；attack_heavy 下翻转为 s 0.3333 < t 0.6667。
- **R3 任意合法对手行为**：模型族支配 `s ⪰_R3 t ⇔ ∀M∀σ V^M_σ(s) ≥ V^M_σ(t)`、族必胜（sure_win）。偏序（预序）而非全序。
- **重点问题（无对手分布是否有数学意义）**：有。定义层面四域都成立；不存在由规则唯一决定的标量排序（翻转 + 不可比反例），但这不等于“任何函数都不存在”（常函数/任取全序扩张在数学上存在）。区别见 `MATH_MODEL.md §4` 的 存在性/唯一性/可计算性/适用性 四栏。

## 4. D. 真实引擎案例（27 个，全部 `engine_verification=true`，`all_verified=true`）

每个 `r257_results/cases/*.json` 含：初始状态、输入/脚本、执行轨迹、事件简表、事件计数、无效分类、终局状态、状态差、数学预测、逐项检查、不可表达部分、分类标签。

| 组 | 案例 | 关键结果 |
|---|---|---|
| D1 | `d1_dead5` | 5×方程式、空墓地：只给 5 个 sset，无 activate/summon，无 move 事件 |
| D1 | `d1_starter5` | 5×圆武：5 activate + 5 summon + 5 mset |
| D1 | `d1_maru_activate` | 圆武 cost 选择给 3 个斩机（乘武/径武/减武），之后 deck-1、grave+1、mzone+1、hand-1，atk 1500 |
| D2 | `d2_hand` | 手牌 3 青眼 + 2 通常怪兽：青眼无 summon/mset/activate（需祭品） |
| D2 | `d2_field_empty_lp8000` | 场上 3 青眼直击 3×3000=9000 → `win(player 0)`，LP -1000 |
| D2 | `d2_field_def_lp8000` | 对手 3000 DEF 阻挡：首次攻击破坏阻挡者 0 伤害，余 2 次直击 6000 → LP 2000，未胜 |
| D2 | `d2_field_def_lp5500` | 同上，LP -500 → `win(player 0)` |
| D2 | `d2_grave` | 3 青眼在墓地：无青眼动作，无事件 |
| D3 | `d3_heatsoul_lp8000_draw` | 支付 1000 LP、抽 1，LP 7000，自身留场 |
| D3 | `d3_heatsoul_lp1500_extrasummon` | 支付后 LP 500≤2000：SELECT_YESNO 选是 → 除外自身 → 额外特召 Link≤3 电子界（烽火猞猁 14812471） |
| D3 | `d3_heatsoul_lp1000_selfloss` | 支付到 0 立即 `win(player 1)`；抽卡/特召事件仍出现但已输 |
| D4 | `d4_super_factorial` | 盖放→对方回合发动→3 墓地斩机（选择取消勾选 36521307，保留 16360142/17946349）→ 拉普拉斯 88021907 超量，overlays=[17946349,16360142]，去除 36521307，随机选对方 1 手牌 38339996 送墓；我方墓地剩 2 张 |
| D5 | `d5_ash_vs_reinforcement` | 灰流丽：`chain_disabled`（效果无效），增援进墓，检索被阻止（对方手牌 4，卡组战士未加入手牌） |
| D5 | `d5_maxx_g_opponent_turn` | 增殖G 在对方回合连锁圆武发动；对方圆武特召成功且 player 0 抽 1（我方回合发动则本回合结束失效——实测） |
| D5 | `d5_skull_meister_gy_effect` | 骷髅大王：`chain_disabled`，墓地效果无效；代价把场上青眼返回手牌，但 14785765 未被特召、留在墓地 |
| D5 | `d5_impermanence_vs_mill_card` | 无限泡影连锁卡片炮击士：`chain_disabled`；对方代价已支付（3 张卡送墓），怪兽留场 |
| D5 | `d5_nekroz_decisive_armor` | 决战兵器之影灵衣：手牌-1、墓地+1，atk 3300→4300（同一回合内实测） |
| D5 | `d5_akuryo_evil_spirit` | 怨念之邪恶灵：从手牌送墓 + 墓地 8 星恶魔 28423537 特召（atk 3000），对方增援仍照常结算（不是无效效果） |
| D6 | `d6_summon_negated` | 神之宣告 vs 通常召唤：无 `chain_negated/disabled`，`summoning` 无 `summoned` + 怪兽进墓；魔女的一击被提供并发动，对方 5 手牌→0，神之宣告支付 4000 LP |
| D6 | `d6_activation_negated_spell` | 神之宣告 vs 增援发动：`chain_negated`；魔女被提供并发动，对方手牌→0 |
| D6 | `d6_activation_negated_monster` | 天罚 vs 圆武效果发动：`chain_negated`；天罚丢 1 手牌；魔女被提供并发动；圆武进墓 |
| D6 | `d6_effect_negated_no_witch` | 灰流丽 vs 增援：仅 `chain_disabled`；整条轨迹中魔女从未被提供（脚本保留未用） |
| D6 | `d6_yashiki_activation_negated` | 屋敷童 vs 方程式：`chain_negated`；无特召；魔女被提供并发动，对方手牌→0 |
| D6 | `d6_solemn_strike_triggers_witch` | 扫描发现的神之通告（40605147）无效圆武发动：`chain_negated`；魔女被提供并发动 |
| D6 | `d6_red_reboot_negates_witch` | 扫描发现的红色重启（23002292）无效魔女自身发动：第二个 `chain_negated`，魔女效果未处理，对方手牌保留 4 张 |
| D7 | `d7_rescue_ace_combo` | 召唤 空中起吊员 65734501 → 检索总部 63899465 入手；空中灭火机 64612053 触发从手卡特召；2 体站场（等级 4+6 不能超量烈焰龙） |
| D7 | `d7_salamangreat_combo` | 召唤 小妖 11962031 → 检索狼獾 13173832；孔雀 89662401 触发从手卡特召；2 体站场（等级 2+4 不能超量 rank-4 烈焰龙） |

D7 边际（引用审计数据）：方程式 0→3 边际 target .1983/.0218/.0017（递减）；乘武 .0061/.0052/.0044；玩具副本边际 0.4/0.3/0.2，组合边际随另一卡数量 .0667→.1333→.2（递增），组合关系由“同卡冗余”和“跨卡依赖”改变。

## 5. E. 引擎与模型一致性分类

- 引擎确认合法并执行：上表所有 case 的 `checks=true`（含 D1 的 sset/activate、D4 完整超量线、D5/D6 的无效与触发）。
- 引擎确认不可用（未提供）：D2 手牌/墓地青眼动作、D6 灰流丽后魔女发动、D7 小妖+孔雀超量（等级不满足）、D3 LP 1000 已判负后仍在处理效果（引擎在 LP≤0 后仍继续发事件，模型层应以 `win` 截断）。
- 数学模型可推导：玩具游戏全部精确值（R0–R3）、命题 1–5 的有限博弈推导（`MATH_MODEL.md`）、D1/D2/D3/D4 的检查项。
- 模型暂时无法推导/不可表达：真实全卡池状态空间、无限循环截断后的完整规则化、对手混合策略、连锁细节的完整公理；这些写入 `MATH_MODEL.md §9` 与每个案例的 `unexpressible_parts`（本轮案例中该字段为空数组，表示“未发现单个案例内不可表达的动作”，不代表全规则可表达）。
- 信息不足无法比较：hybrid 模型的 s/t 不可比（interval [0,1]）；hidden_info observed_best 0.5 vs prophet 1.0。

## 6. F. 数学性质与反例（`counterexamples/counterexamples.json`）

| 编号 | 命题 | 结果/证据 |
|---|---|---|
| E1 | 动作顺序/事件类型不同 ⇒ 不可按区域合并 | D6 两个案例同卡牌集合、魔女触发不同；toy 同观察不同后继 `partition_refinement` 分开 |
| E2 | 重复记录相同路线不增值 | noop 自环 win_prob=0，noop 与 LOSE 非双模拟 |
| E3 | 无收益循环 vs 积累循环 | gain G0=G1=1.0 胜率，但 G0/G1 非双模拟（资源量不同） |
| E4 | 重复操作/副本边际 | duplicate 0.4/0.3/0.2；synergy 边际递增；R25.6 copy table 同理 |
| E5 | 必胜 vs 非必胜 | solo passive s,t win_prob=1.0；burn 中 t 支配 s；R2 下 combo_heavy/attack_heavy 翻转 |
| E6/E8 | 信息不足/未知信息 | observed 0.5 vs prophet 1.0；hybrid 区间 [0,1] |
| E7 | 卡名无关性必须同步规则引用 | base=1，rename(rule+state)=1，rename(state only)=0 |
| E9 | 单一标量排序不拟合所有对手模型 | combo s>t、beatdown t>s、hybrid 不可比；R2 翻转为 true |
| B8 | 可用资源数未定义 | `available_resource_count` 抛 `NotDefinedError`；D1 同 5 张不同动作数 |

## 7. G. 新旧方法对照（`compare_r256.json`）

| 卡组 | R25.6 target | startup | handtrap | routes | 物理张数(主+额) | 主/额 distinct | 引擎抽样覆盖率 (200 手) |
|---|---:|---:|---:|---:|---:|---:|---|
| program_A | .3198 | .4269 | .6393 | 4.2702 | 40+10=50 | 18/10 | 静态 .45，engine_ok 90，fail 0，uncovered 110 |
| program_B | .2769 | .5769 | .8195 | 4.3689 | 40+10=50 | 17/10 | 静态 .575，engine_ok 115，fail 0，uncovered 85 |
| program_C | .3198 | .5769 | .5771 | 4.4806 | 40+10=50 | 17/10 | 静态 .575，engine_ok 115，fail 0，uncovered 85 |
| human_zhanji | .1182 | .3593 | .8506 | 1.0279 | 40+15=55 | 25/15 | 静态 .42，engine_ok 84，fail 0，uncovered 116 |
| r253_control | .2433 | .5436 | 0.0 | 1.8202 | 40+15=55 | 26/15 | 静态 .52，engine_ok 104，fail 0，uncovered 96 |

对照发现：
- R25.6 的 handtrap 概率在 A/B/C/human/control 上**恰好等于**按 `card_sem.hand_trap=True` 的投入张数做超几何概率（A 7 张→.639311；B 11 张→.819523；C 6 张→.577124；human 12 张→.850640），说明它只是“标志计数 + 超几何”，不涉及具体事件、代价、对手回合或状态变化；D5 证明 6 张测试手坑在不同场景产生完全不同的 `chain_disabled/chain_negated/spsummon/draw/LP` 变化。human 的 0.8506 若计入无限泡影（2 张）为 0.9。
- R25.6 的 `target` 只是“手牌命中战术见证的概率”，不是 R0 终局结果；抽样引擎验证只覆盖静态覆盖 42%–57.5% 的手牌（`uncovered` 是未知，不是“零路线”）。R25.7 把这些量标为非终局可达性上界/见证概率。
- R25.7 能识别而 R25.6 不能表达的：无效类型（召唤/发动/效果，魔女触发）、战斗与 LP 胜负（青眼 6000 伤害 vs 3000 DEF 阻挡、LP 阈值）、LP 支付边界（炽魂 1000→0 判负）、区域差异（手/场/墓同卡不同行为）、副本/组合非可加性、路线 endpoint 重复（1.1729 倍重复）。
- R25.7 依然无法解决的：全卡池精确 R0/R3 值、未覆盖手牌的终局判定、对手分布/均衡选择、无限循环的完整规则化、10 额外 vs 15 额外这类构筑差异的真实强度比较。

## 8. Q1–Q17 直接回答

**Q1. 能否在没有人工权重和对手概率分布的情况下定义通用牌效？**
能定义非标量对象（四域值函数、profile、区间、支配关系、双模拟等价类、物理/动作/可达终局区分），不能定义“由规则唯一决定的单一通用标量排序”。本轮交付的是定义与反例，不是新评分公式。

**Q2. 如果不能，数学上的障碍是什么？是否存在明确反例？**
障碍是：对手行为/模型改变同一对状态的两两顺序（combo 中 s>t，beatdown 中 t>s），且存在不可比对（hybrid profile [0,1,1] vs [1,0,1]）；任何标量若保持支配关系则对不可比对必须任意选边，若拟合不同对手模型则自相矛盾。反例是 `toy_experiments.json:regime_flip` 与 `counterexamples/E9`；但按修正后的表述，这不证明“所有通用函数不存在”——存在性、唯一性、可计算性、适用性必须分开（见 `MATH_MODEL.md §4`）。

**Q3. 哪些游戏状态之间可以建立客观支配关系？**
在固定模型（R1/R2 的对手状态/卡组、策略集合 `Σ_1`）下，若对所有 `σ` 有 `V_σ(s)≥V_σ(t)`（且至少一个严格），则 `s` 支配 `t`；在 R3 模型族上逐模型逐策略比较得到族支配；R0 下可用可达终局集合包含/必胜。具体实现见 `regimes.dominates/compare/family_compare`。

**Q4. 哪些游戏状态无法客观排序？需要补充什么信息？**
不可比：hybrid 中 s 与 t（区间同为 [0,1]，profile 交叉）；R2 中组合/攻击不同模型给出相反排序；未知手牌/卡组顺序下的隐藏信息状态（observed 0.5 vs prophet 1.0）。要排序必须补充：对手模型（状态/卡组/策略集合或分布）、或我方偏好/权重、或限制比较到某个固定模型。缺失时只能给区间、支配或“不可比”。

**Q5. 卡差与实际可用资源之间是什么关系？**
物理卡差 `P(s,i)` 可加但只是计数；可用资源数没有独立严格定义（`available_resource_count` 抛错）；可用动作 `|A(s)|` 与可达终局集合依赖区域与规则（D1：5 张死卡 5 个 sset vs 5 张圆武 15 个卡牌动作）。卡多不等于可用资源多，也不等于胜率高。

**Q6. 如何评价生命值、卡牌资源、伤害和干扰之间的转换？**
不做固定换算；记录带符号的状态转移向量 `Δres`，把价值落在终局条件上：D3（支付 1000 LP：8000→7000 抽 1；1500→500 额外特召；1000→0 立即负）说明同一转换因跨越胜负边界而价值反转；D2 说明 3 青眼 ATK 总和 9000 在空场可直击获胜，但遇 3000 DEF 阻挡只造成 6000 伤害，仅当对手 LP≤6000 获胜。干扰用事件类型与对手策略 profile 表达（D6）。

**Q7. 如何区分有效动作、无效动作及重复路线？**
用合法动作是否可达非平凡终局/改变状态、以及双模拟等价类区分：D6 `d6_effect_negated_no_witch` 中魔女根本不被提供（无效机会）；D1 死卡只有 sset 无后续；同 endpoint 的 8 条 G3 战术计 1 个状态变化却被 R25.6 计 8 次（审计比值 1.1729）；`partition_refinement` 合并行为等价状态，E2/E3 区分无收益自环与积累循环（G0/G1 不合并）。

**Q8. 如何评价不同手坑在不同事件下的作用？**
不以“手坑”标签给同一价值。记录每张卡在具体事件与场景下的真实变化：灰流丽/骷髅大王/无限泡影 → `chain_disabled`（效果无效，代价与对象各不同）；屋敷童/神之通告/神之宣告 → `chain_negated`（发动无效）；神之宣告另可 `summon_negated`；增殖G → 对手特召时抽 1（且只在本回合有效，实测跨回合不触发）；影灵衣 → 改攻击力；怨念 → 复活墓地 8 星并让原效果继续结算。价值是 `(事件类型, 对手策略, 区域, LP, 代价)` 的函数（D5 六个案例）。

**Q9. 如何评价高收益、低发动机会的卡？**
用“条件收益 × 触发事件的合法性/概率”的 profile/区间，而不是固定期望：若手牌无对应目标则动作集为空（D1 死卡 5 sset，D5 中增援需卡组有战士）；若发动需对手配合（魔女的一击需对手无效召唤/发动，对手不无效则贡献 0）在 R1/R3 下只得到区间或 0–上界的策略依赖值；在 R0 下把可枚举抽牌概率乘进 `win_prob`（超几何/卡组多重集 chance）。

**Q10. 魔女的一击的发动条件是否已经得到真实引擎验证？**
是。7 个 D6 引擎案例：召唤无效（神之宣告）、魔法发动无效（神之宣告）、怪兽效果发动无效（天罚/神之通告/屋敷童）均触发；仅效果无效（灰流丽）不触发；红色重启可无效魔女自身发动使效果不处理。对应事件映射 `chain_negated`=发动无效、`chain_disabled`=效果无效、召唤无效无 `chain_*` 事件（`summoning` 无 `summoned` + MZONE→GY）。

**Q11. 程序是否自主发现了能够影响魔女的一击发动机会的卡牌？**
是。`related_cards.py` 从 `cards.cdb`+`script.zip` 自动扫描并分类：召唤无效 50 张（如神之通告、神之宣告）、发动无效 381 张、仅效果无效 308 张、RelatedChain 202 张、仅攻击无效 116 张、Disable/Immune 804 张、文本触发无效但无 API 578 张、Negate 词但无 API 79 张，另记 1589 张无自有卡名脚本。排除理由与潜在漏检在 `related_cards.json:screening`。被扫描选出的神之通告与红色重启已用真实引擎验证（`d6_solemn_strike_triggers_witch`、`d6_red_reboot_negates_witch`）。

**Q12. 新方法能否解释 R25.6 中不合理的卡牌投入？**
能解释并量化：怨念/影灵衣 vs 灰流丽/G 的差异是 `priority_pool` 排序键 `has_actions` + `_neighbors` top-10 截断所致，反事实替换后排序指标完全不变（R25.6 看不到事件类型差异）；乘武的高投入由 15 条战术槽位匹配 + 6/15 条 H+D 并用贡献，方程式由 6 条 named D 与字典序 target 优先；handtrap 每加一张以 -0.0416～-0.0547 换 target 的微增（0.0017–0.0218）；一次检索算启动贡献 0.0896，是 `STARTUP_TAGS` 标签口径。新模型能指出哪些是“见证/标签/字典序”产物，并给出真实引擎下这些卡的实际差异（D5）。

**Q13. 新方法是否存在可被利用的数学缺陷？**
有已知边界与可被利用之处，需诚实列出：
- `summon_negated` 依赖启发式事件模式（`summoning` 无 `summoned` + 移动），遇到特召无效、替换召唤、移动原因差异时可能误判；只标定了神之宣告案例。
- 策略枚举上限 8192、仅纯策略、观测粒度到区域/里手牌/里侧，未建模混合策略与随机洗牌分布。
- `best_response` 把路径成环记 0，可能低估真实循环（虽区分了积累循环，但未建模无限循环的上确界/极限）。
- R3 只在有限玩具模型族上实现，并非全规则所有合法对手；`family_compare` 的结论依赖模型族选取。
- 引擎在 LP≤0 后仍继续发事件（D2/D3 重复 `win`），若不在模型层截断会虚增可达终局；本轮案例检查依赖 `win` 事件集合，不能保证所有场景被同一规则截断。
- 扫描器只按卡名脚本 token 分类，共享脚本/辅助函数/文本改写可能漏检（`potential_misses`），且文本关键词仅作回退。

**Q14. 模型能否推广至其他系列和召唤方式？**
本轮把 D7 的跨系列（Rescue-ACE、Salamangreat）用真实引擎走通：起吊员→检索总部 + 灭火机自特召；小妖→检索狼獾 + 孔雀自特召；同时验证等级约束阻止超量。状态/事件模型本身不依赖斩机；但只做了两个系列的小 combo，未验证融合/同调/灵摆/连接召唤的完整分支与全卡池 R0 值；D4 覆盖了超量，D3 覆盖 Link 怪物的额外特召，其他召唤方式未逐类验证。

**Q15. 哪些结论已经得到数学证明，哪些经过实验验证，哪些仍然属于假设？**
- 数学证明/推导：双模拟等价保行为与值、支配关系是预序、不可比对存在（玩具反例）、卡牌价值不可加的条件性反例、R2 翻转反例、隐藏信息下 observed≤prophet 的玩具反例、E7 规则引用同步的必要性。
- 真实引擎实验验证：27 个案例（D1–D7，全部 checks=true），26 张以上扫描分类与 8 张卡（含 2 张扫描发现）的无效事件、D6 触发条件表、D5 手坑事件差异。
- 仍是假设/未证明/未覆盖：真实全卡池 R0/R3 值、完整规则下的不可计算性/复杂度、对手混合策略均衡、无限循环处理、召唤无效启发式在其他无效卡上的普适性、其他 100+ 卡系列与召唤方式的推广。

**Q16. 如果未来需要引入对手模型，理论上需要哪些信息？是否可以使用用户提供的单副对手卡组，而不预设环境概率分布？**
理论上需要：对手状态（LP/区域/表里/连锁/限制）或对手卡组多重集（R2 下顺序作为 chance）、每张未知手牌/卡组的观察信息集、对手可选动作集合与策略类（纯/混合）、终局与胜负规则截断。可以使用用户提供的单副对手卡组：在 R2 固定该卡组（不设环境概率分布），对抽牌/顺序用卡组多重集的均匀 chance 计算 `profile` 与 `maximin`，输出区间而非单一环境期望；若要跨多副对手比较，用 R3 的族支配而不需要给每副对手分配概率。

**Q17. 当前研究成果距离真正的自主卡组构筑还有多远？**
距离仍远：本轮只给出严格定义、四域小规模精确求解、27 个真实引擎案例与审计/反例，没有全卡池状态转移求解器、没有可计算的通用牌效标量；R25.6 的 R0/R1/R2/R3 全池精确值、对手模型下的 maximin、无限循环与完整规则化都需要后续工程与理论工作。可交付的基础是：双模拟状态合并判据、四域值定义与可实现接口、事件/无效分类在真实引擎上的标定、以及一组可复现反例（防止再用区域卡牌或标志计数冒充牌效）。

## 9. 运行命令与测试日志

```bash
# 全流程（toy + audit + 27 个引擎案例 + 相关卡扫描 + 对照 + 反例）
PYTHONIOENCODING=utf-8 python -m experiments.circular_v2.r257.run_all

# 全量测试并保存日志
PYTHONIOENCODING=utf-8 python -m pytest experiments/circular_v2/tests -q \
  > experiments/circular_v2/r257_results/test_log.txt
```

测试结果（`r257_results/test_log.txt`）：**409 passed, 0 failed, 0 skipped（耗时 211.58s）**；其中本轮新增 `test_r257_*.py` 24 个测试单独运行 24 passed。未执行/跳过：无（0 skipped）。R25.6 冻结目录 `experiments/circular_v2/r256/` 与 `r256_results/` 在本次运行中保持未修改；工作区原有的 `r12_results/`、`r231_results/` 脏文件未被触碰。
