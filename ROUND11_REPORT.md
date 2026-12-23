# ROUND11_REPORT — 主/额外交叉、灵摆狱神语义、真实终场与对手抑制

所有数字来自本分支 `experiment/circular-v2-solver`（基线 `763018d`）的实际运行结果；结构化
产物位于 `experiments/circular_v2/r11_results/`。类型标注：**引擎实测** = 真实 ocgcore
执行并验证；**数学推导** = 精确手牌概率/路由覆盖；**采样** = 固定种子真实引擎配对；
**下界/上界** = 搜索未完成时 verified/unknown 区间；**未验证假设** = 明确写出。

## 顶部 11 问直接回答

1. **18.67pp 中主卡与额外各占多少？** 150 种子 full goal 引擎验证差 18.67pp（A 64.67% →
   C 83.33%）**100% 来自主卡**：Δmain_14=Δmain_15=+18.67pp CI [10.72,26.62]，
   Δextra_human=Δextra_program=0.0pp CI [0,0]，Interaction=0。100 种子 holdout 复现：
   Δmain=+21.0pp CI [11.23,30.77]，额外差与交互精确为 0。数学精确覆盖同样 Δmain=25.90pp、
   额外差=0。第 15 张额外卡（`5559570`）仅作用于专项目标（`t0015`：14额外 0% / 15额外 88.81%）
   与个别单额外目标（`t0006/t0008` 有主卡×额外交互 20.77/40.18pp），不影响 full 聚合。
   路由复用审计：173 条路由中 18 条需要 `5559570`，14 额外过滤全部 18 条，
   `selected_extra_violations=0`；错误复用高估=0.0pp（`probability_r10` 内部已过滤）。

2. **补全灵摆语义后，单张狱神怪兽能否做出玩家认知的单卡连招？** **能，部分能**（真实引擎）：
   `70488851` 单卡 `single_strict` 从 R10 的 0/21 提升到 **14/21 引擎验证**，包含
   `hana(鲜花 84815190)`、`crystal(水晶翼 50954680)`、`t0004(鲜花)` 等，标准路线为
   `place_pzone → pzone_destroy(送额外表侧) → trigger 检索牌组 0x1ce → ...`；`97556336`
   14/21，`25661743` 11/21；`10266279` 仍 0/21（`abstract_model_not_found`：单卡无第二刻度、
   无 0x1ce/0x1d8 特召触发，属于当前模型/搜索未找到，不是全池不可能性证明）；`12375297`
   单卡 0/21。两卡组合 `pair_matrix` 92/210 引擎验证（含 123 的配对 25/54）；重复张
   `duplicate_strict` 34/84（975 可 hana/crystal，704 可 hana，102 因卡组仅 1 张未构造重复手牌）。

3. **程序能否跑真实先攻回合进入对方回合并完成多种干扰？** **能**（真实引擎）：构建了
   11 个 `real_opening_endboard`（E 系列）+ 5 个定向终场（T 系列），每个都记录完整初始
   卡组顺序、初始手牌、动作序列、引擎 trace、对手 6 张可用手牌（5 起手 + 1 抽牌标记；
   Debug 模式不自动抽牌，已在记录中写明，不与先攻 5 张混同）；用完整合法前缀回放恢复到
   对方主阶段 1（turn_player=1, phase=4, SELECT_IDLECMD, player=1）。干扰矩阵测试 38 个
   对手动作：36 个产生真实响应窗口，75 个单干扰合法执行且全部命中窗口，19 个双动作组合
   全部由引擎接受；同时完成了“我方先攻+对方 1/2 张手牌干扰”与“我方后攻面对对手真实终场”
   两个环境小样本（见 P0-D）。

4. **鲜花/水晶翼/红阵/小绿/虹光/小车实际影响多大？** 程序自发现 E 终场命中分布（事后按卡号
   分类，不参与搜索）：鲜花 11/11，水晶翼 10/11，红阵（24092792）9/11，电光赛道名将 2/11，
   小绿在手 11/11，虹光 0，小车 0；额外定向 T 终场补充：虹光 2，小车 1，电光 2。
   干扰矩阵中真实响应选项卡号分布：`56651978` 41 次、`24092792` 33 次、`84815190` 1 次；
   说明在所选对手动作上“小绿/红阵”是主要合法响应入口，鲜花/水晶翼仅在特定时机出现。
   抑制实验（耀圣 hana，9 个可回放样本）：固定 first-legal 预算 1 打断 2/9，预算 2/3 打断
   3/9（单样本 E001/E003/E005 等可测到中断）；但受策略选项与样本量限制，不能给出单品卡
   排序。没有把不同目标抑制率相加，也没有预设卡片价值。

5. **单次、双次、全终场联合干扰价值？** 同一对手手牌/牌序/种子下：耀圣 hana 可回放 9 例，
   A 空场（等价）9/9 成功；B 真终场不干扰 9/9（连续效果未改变该目标成功）；
   C 一次合法干扰 7/9（paired suppression 2/9=0.222，overall bound point 0.0404）；
   D 两次 6/9（paired 3/9=0.333，bound point 0.1515）；预算 3 与 2 相同 6/9。
   斩机 `math_laplace` 可回放 5 例：预算 1 5/5，预算 2/3 4/5（paired 0.2）。
   **联合干扰不是单调增加**：早期版本出现“第一合法策略自己链接鲜花到己方水晶翼上把己方
   无效化”导致预算 2 反而 9/9 成功；修正（己方卡已在 chain 中时不主动连锁）后预算 2≥1。
   全探索组合只做了 19 个组合（有显式上限），不是穷举。

6. **能否不靠预设卡值区分终场价值？** 部分可以：以引擎可执行的对手计划回放为度量，
   不同真实终场在相同对手手牌下出现可重复的打断差异（如预算 2 下 3/9 对 6/9），且不用
   手写卡牌评分；但样本仅 11 个终场/单一 main goal，不同目标（hana vs math_laplace）和
   预算下数值不具可比性。**没有证明存在统一标量**，本报告保留多维结果而不合成总分。

7. **耀圣与斩机对手评价是否变化？** 变化显著，且分开报告：耀圣 hana 空场 A 有 9/11 可搜索
   验证（2 unknown），预算 2 抑制 1/3 可回放样本；斩机 `math_laplace` 只有 5/11 可验证
   （4 unknown、2 搜索失败），预算 2 仅 4/5 成功、1 个被打断。两个对手的搜索不完备率、
   目标难度与抑制值不同，不能混合。

8. **当前 unknown 率是否足以影响卡组排名？** 足以让纯下界/上界排名不闭合：交叉实验
   A/B unknown 35.33%（53/150）、C/D 16.67%（25/150）；区间 A∈[64.67,100]%、
   C∈[83.33,100]% 重叠，最坏情况下 A 的 53 个 unknown 可改变主卡差结论（配对差上界可跨 0）。
   耀圣 hana 空场 unknown 2/11，斩机 4/11；因此所有抑制率均同时报告点估计、paired 与
   lower/upper 区间，不把 unknown 当失败或成功。

9. **真实抑制评价后 R10 的 3 红阵/3 小黄还成立吗？** 只得到方向性、小样本证据：
   holdout 12 种子 full goal 引擎验证，`expanded_full`（含 24092792×3 等）11/12=91.67%，
   把 1 张 24092792 换成 97556336 的变体降到 10/12=83.33%；`program_r9` 10/12=83.33%，
   `program_r9_3rd_102`（123→102 交换）8/12=66.67%；原始人手比例 5/12=41.67%。
   样本量 12，CI 很宽，**不能宣称 3 红阵/3 小黄已被统计证明**；“小黄”卡号在现有卡表/
   别名映射中未独立锁定，未单独评测；没有加入重复卡惩罚或多样性奖励。

10. **系统是否已准备好用真实战术表现评价任意候选卡组？** 未完全就绪。已有可复用的
    真实引擎管线：前缀回放终场数据库、合法干扰枚举、对手计划回放/有界重规划、配对下界
    与公开信息策略；但正式比较还需要更大样本（≥150 终场/手牌）、更完整的搜索（重规划池
    只有 2 条备选抽象计划）、计数物/连续效果补全和策略覆盖，否则只能做小规模可信诊断。

11. **扩展到更大卡池/40 张全不同卡组的剩余技术障碍？** ① 快照 `snap2` 未导出 counters 与
    连续效果的具体绑定对象（已在记录中标记 `unsupported`）；② 引擎 Debug 模式不自动抽牌，
    对手/后攻第 6 张按元数据手工放入手牌；③ 灵摆抽象层未覆盖所有条件分支（例如 102 e2
    从牌组里侧除外只做数量门槛检查，不删牌组；`proc_summon` 只覆盖 1融合+1同调+1超量）；
    ④ 重规划仅有界尝试 2 条备选；⑤ 干扰组合有选项/组合上限（单动作 8 选项、组合 8 组）；
    ⑥ 对手策略仍是公开信息 first-legal/wait 等有限策略，不是完整不完全信息 AI；
    ⑦ 未做 40 张全不同卡组优化或任意卡池扩展，也未把外部攻略路线写入搜索缓存。

---

## 0. 代码与语义改动

- `experiments/circular_v2/r11/semantics_r11.py` + `semantics_r11_parse.py`：通用语义补全，
  不写单卡专属连招：
  - PZONE 范围效果 → `source_locations=["LOCATION_PZONE"]`、`pzone_effect`、自毁、
    抽牌/弃牌、`SelectFromOptions` 选项映射（`option_choice`）。
  - 灵摆怪兽手牌 → 灵摆区放置（`place_pzone`）、双方刻度之间灵摆召唤
    （`pendulum_summon`，手中任意等级怪兽 + 表侧额外灵摆怪兽，严格位于刻度之间，
    每回合一次 used 标记）。
  - 从场上送墓/解放/作为素材的灵摆怪兽改送表侧额外（`extra_faceup_moved`）。
  - `EFFECT_SPSUMMON_PROC` 融合+同调+超量返回额外并特召（`proc_summon`）。
  - `EVENT_TO_DECK` 表侧额外触发回收（`trigger_extra_faceup` + `LOCATION_EXTRA_FACEUP`）。
  - `IsSetCard(...)` 多编号合并、`IsFaceupEx` 表侧标记。
- `pendulum_state.py` / `pendulum_rules.py` / `pendulum_ops_gen.py` /
  `pendulum_ops_eff.py` / `pendulum_exec*.py`：抽象状态（`pzone`、`extra_faceup`）、
  触发器/费用检查、算子生成、执行器标签匹配与选择提示处理。
- `prefix_runner.py` / `prefix_util.py`：真实对局驱动器；记录每个 prompt 的原始响应字节，
  支持完整合法前缀重放、自动过回合到对方主阶段、任意 active_player 计划执行。
- `endboards.py` / `targeted_endboards.py` / `snapshot_r11.py`：真实终场 DB、完整状态
  提取与 diff（含双方手牌/牌序/怪兽位置/魔陷/墓地/除外/额外/超量素材/活动计数/连续/
  限制/阶段；counters 明确 unsupported）。
- `interference_core.py` / `interference.py`：真实窗口枚举、单响应分支、双动作组合。
- `policies.py` / `policy_validation.py`：公开信息状态、first-legal/wait/perfect-info
  策略及隐藏信息一致性检查。
- `suppression_core.py` / `suppression.py`：A/B/C/D 反事实、配对下界/上界、有界重规划。
- `env_hand.py` / `env_second.py` / `opponent_tactics.py` / `deck_eval.py` /
  `performance.py` / `cross_math.py` / `cross_engine*.py` / `yushen.py`。

## 1. P0-A 主/额外交叉（详见 `ROUND11_CROSS_REPORT.md`）

产物：`r11_results/cross/math.{json,csv}`、`engine_r10_150.{json,csv}`、
`engine_holdout_100.{json,csv}`。关键数字见顶部第 1 问与独立交叉报告。

## 2. P0-B 灵摆/狱神语义与重跑实验

`r11_results/yushen/matrix_r11.json`（711 行，预算 max_expansions=2500、time=8s；
R10 对比预算 1000/6s，已记录预算差异）：engine_verified 267、budget_exhausted 194、
abstract_only 85、abstract_model_not_found 165。单卡 strict（21 目标）：975=14、704=14、
256=11、102=0、123=0。pair_matrix 92/210；duplicate 34/84；targeted_hand 30/102；
单卡+任意 cost 40/105；单卡+本家 32/105。语义测试与回归全部通过。

## 3. P0-C 真实终场数据库

- `r11_results/endboards/endboards_E.{json,jsonl}`：11 个由程序搜索+真实引擎完整先攻
  产生的 `real_opening_endboard`（种子 900000–900011，耀圣对手 6 张可用手牌，记录完整
  初始牌序/手牌/动作/前缀/状态）；全部可按前缀重放恢复。
- `r11_results/endboards/endboards_T.{json,jsonl}`：5 个定向目标真实终场
  （虹光×2、小车×1、电光×2），同样由程序搜索产生并完整回放。
- 未在正式数据库中加入人工合成终场；`abstract_planned_endboard` 是搜索计划层，
  与真实引擎终场分开标注。

## 4. P0-D 对手环境（分开统计）

- `r11_results/environments/we_first_opponent_hand.json`：我方先攻、对方 6 张可用手牌，
  对方可主动用 1/2 张响应（5 例）：无干扰基线 5/5；预算 1 5/5（1 次干扰均未打断）；
  预算 2 2/5（3 例 `interrupted_with_interference`）。
- `r11_results/environments/we_second_opponent_endboard.json`：对手先攻做出真实终场，
  我方后攻用 6 张可用手牌（3 例，对手耀圣/我方斩机 math_laplace）：空场基线 3/3；
  面对真实终场无干扰 3/3；对方 1 次干扰 2/3（1 例被干扰打断）。

## 5. P0-E 干扰能力矩阵

`r11_results/interference/matrix_r11.json`：4 个真实终场、38 个对手动作探针
（36 个有真实窗口）、75 个单响应分支全部合法命中，19 个双动作组合全部合法执行；
unexplained=2（对手动作序列第二动作在首个动作后不可用，已显式列出，不被隐藏）。
每条记录保存窗口 prompt、合法选项标签/卡号、执行后状态 diff、资源变化、步骤数与上限。

## 6. P0-F/I 反事实抑制与上下界

`r11_results/suppression/suppression.{json,csv}`（11 个终场 × 两个对手目标，分开）：

| 对手/目标 | 样本 | A可验证/unknown | 预算0 | 预算1 | 预算2 | 预算3 |
|---|---:|---|---:|---:|---:|---:|
| 耀圣 hana | 11 | 9 / 2 | 9/9 | 7/9 | 6/9 | 6/9 |
| 斩机 math_laplace | 11 | 5 / 4 (+2失败) | 5/5 | 5/5 | 4/5 | 4/5 |

（表内为可回放样本的引擎验证成功数；整体上下界与 paired 值见 JSON/CSV：
hana 预算2 suppression point 0.1515，lower 0.0909，upper 0.4545；
math_laplace 预算2 point −0.3455，lower −0.2727，upper 0.4545——包含 A 的 unknown，
因此点估计可为负，不能把 unknown 当失败或成功。）

## 7. P0-H 合法信息策略

`r11_results/policies/policy_validation.json`：公开状态不含对手隐藏手牌编码/牌序；
对同一真实窗口在两个隐藏状态被改写的快照上策略决策与日志完全一致
（`hidden_mutation_consistent=true`，`no_future_info_check=true`）。
策略实现固定 first-legal、等待（对手公开场上出现牌后才行动）、perfect-info 压力测试；
`perfect_info` 仅作诊断，不进入正式公开策略统计。

## 8. P0-G/J/K/L 对手战术、终场价值与卡组评价

- `r11_results/opponent_tactics/opponent_tactics.json`：6 个真实终场 ×3 目标
  （耀圣 hana/pair、斩机 math_laplace）空场战术发现与板上重放；hana 5 个空场验证中
  板上无干扰 5/5、预算1 3/5；pair 3 个验证、板上无干扰 2/3、预算1 1/3；unknown 单独列。
- 终场定向与卡组评价见顶部第 4、6、9 问。
- `r11_results/deck_eval/deck_eval.{json,csv}`：12 个 holdout 种子 full goal 引擎验证
  率（见第 9 问），多维输出，无统一标量。

## 9. P0-M 性能与缓存

`r11_results/performance/performance.json`：单终场前缀重放 0.036s；单动作干扰探针
0.084s；facts 首次加载 0.071s，缓存命中 0.000011s（缓存命中率在复用同一 scope 时接近
100%，键为排序后的语义卡号集合）；空场对手求解 0.83s；单/双干扰策略执行 0.06s；
yushen 711 样本 420s（1.69 样本/s，预算耗尽 27.3%）；交叉引擎 750 样本 172s
（4.35 样本/s）；抑制 11×2 约 40s；干扰矩阵 38 探针 4.0s；RSS 起止 52.8→85.7MB。

## 10. 复现命令

```bash
# 交叉数学 + 150 种子引擎配对 + holdout
python -m experiments.circular_v2.r11.cross_math
python -m experiments.circular_v2.r11.cross_engine --label r10_150 --seeds r10 --decks ABCDE
python -m experiments.circular_v2.r11.cross_engine --label holdout_100 --seeds holdout --decks ABCD
# 灵摆语义 + 狱神矩阵
python -m experiments.circular_v2.r11.yushen
# 真实终场 DB / 定向终场
python -m experiments.circular_v2.r11.endboards --seeds 900000-900011 --prefix E
python -m experiments.circular_v2.r11.targeted_endboards
# 干扰矩阵 / 抑制 / 对手战术 / 环境 / 卡组
python -m experiments.circular_v2.r11.run_interference
python -m experiments.circular_v2.r11.run_suppression
python -m experiments.circular_v2.r11.opponent_tactics
python -m experiments.circular_v2.r11.env_hand
python -m experiments.circular_v2.r11.env_second
python -m experiments.circular_v2.r11.deck_eval
python -m experiments.circular_v2.r11.performance
python -m experiments.circular_v2.r11.policy_validation
# 回归
python -m pytest experiments/circular_v2/tests -q
```

## 11. 交付物清单

- 源码：`experiments/circular_v2/r11/*.py`
- 测试：`experiments/circular_v2/tests/test_r11_{pendulum,interference,endboard_restore}.py`
- 报告：`ROUND11_REPORT.md`、`ROUND11_CROSS_REPORT.md`
- 候选卡组：`experiments/circular_v2/r11_results/decks/yaosheng_r11_candidate.ydk`
  （expanded_full 主卡 + 15 额外，deck_eval 11/12）与
  `yaosheng_r11_candidate_alt975.ydk`（24092792×3→×2 + 97556336×1，10/12）
- 结构化结果：`experiments/circular_v2/r11_results/**`（cross/、yushen/、endboards/、
  interference/、suppression/、environments/、opponent_tactics/、deck_eval/、
  performance/、policies/）
- 回归：149 passed（原 138 + R11 11 项）。
