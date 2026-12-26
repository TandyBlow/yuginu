# R25.8 报告：真实对手展开、反事实干扰与环境适配评价

## 0. 22 个冻结问题的直接回答

1. **为什么 R25.6 无法区分怨念、影灵衣、灰流丽、增殖的 G？** R25.6 评价器只看卡组级聚合布尔/分档（`target`、`startup`、`handtrap`、`robust`、`routes`、`caps`、`extra_used`），不检查每张卡对真实事件的合法窗口与效果。冻结复现实验 `r258_results/r256_study.json` 中，原卡组和“怨念×3+影灵衣×1 → 灰流丽×3+增殖的 G×1”替换后的旧向量完全相同：`target=0.319806, startup=0.426861, handtrap=0.639311, robust=0.068985, routes=4.270237, caps=2.721961, extra_used=3.115635`。旧评价器没有“拿到手之后是否合法、是否生效、是否改变对手能力”的输入，所以把三类完全不同的手坑压成同一个聚合值。

2. **修正后的评价如何区分？** 先由真实 ocgcore 展开对手回合，记录每个 `SELECT_CHAIN`/`SELECT_IDLECARD` 窗口的合法标签与公开状态；再对每个候选手坑做反事实分支（同前缀 pass / 打出），用 16 个能力谓词 `Δ_G` 和资源差比较。修正结果：原卡组在怨念/影灵衣上 `P_legal_any=0`（yaosheng 0，zhanji 0）；替换后 `P_have_any=0.8506`，`P_legal_any` 从 yaosheng `0.125` 升到 `0.4959`，`P_impact_any` 从 `0.125` 升到 `0.4238`（zhanji `0.1335 → 0.4238/0.3396`）。同一张卡的单卡替换、条件身份、零收益身份、禁用效果对照也分别给出不同结果（见 §3）。

3. **每张卡在对手事件的哪里动作？** 全部 19 张验证卡的矩阵见 `r258_results/response_matrix.json`，关键类别：灰流丽/效果遮蒙者/无限泡影/屋敷童/骷髅大王/朔夜时雨 在对手连锁或效果发动窗口（`SELECT_CHAIN`）；增殖的 G/欢聚友伴系列 在对手特召事件后抽牌；D.D. 乌鸦/屋敷童/骷髅大王/幽鬼兔 在墓地/场上移动或效果发动后干扰；原始生命态 尼比鲁 在对手累计 5 次召唤后特召；救援 ACE 队 脉冲灭火员 在对手场上事件窗口破坏并检索/特召。怨念之邪恶灵、决战兵器之影灵衣、电脑网编解码、焰圣剑-咎瓦尤斯 在本次 100 条自然展开 + 指定路线中均无合法窗口（`P_legal_route=0`）。

4. **哪些卡 `P_have` 高但 `P_legal` 低？** 怨念 x3 `P_have=0.3376`、影灵衣 x1 `P_have=0.125`，但两者 `P_legal_route=0`；骷髅大王 x3 在 yaosheng `P_legal_route=0`（zhanji 0.04）；浮幽樱 yaosheng `P_have=0.3376` 左右时 `P_legal_route=0.68`，但 zhanji 0；电脑网编解码/焰圣剑/怨念/影灵衣为 0。修正卡组评价器把 `P_have` 精确整数概率与采样条件率 `P_legal_sampled = P_have × P_legal_route` 分开输出。

5. **哪些发动成功但没有阻挡收益？** 浮幽樱在 yaosheng：`P_legal_route=0.68`、`impact_rate=0`、`zero_benefit_rate=1.0`（12/12 分支同终点）；无限泡影/效果遮蒙者 zhanji：`legal≈0.98`、`impact=0.083`、`zero=0.917`（11/12 零收益）；长尾山雀 zhanji：`legal=1.0`、`impact=0`、`zero=1.0`；小丑与锁鸟 zhanji：`legal=0.6`、`impact=0.083`、`zero=0.917`；灰流丽 yaosheng `zero=0.25`（3/12）、zhanji `zero=0.167`（2/12）；小丑与锁鸟 yaosheng `zero=0.333`（4/12）。这些是“成功发动/结算”与“实际改变结果”分离的直接证据。

6. **原路线被中断后，重规划恢复多少？** 验收批次（12 个自然样本/环境，固定首张 38339996）在 yaosheng：12/12 有合法窗口、12/12 发动成功、12/12 效果结算，11/12 原路线被中断，9/12 在贪心重规划后恢复（`recovered_after_replan`）；zhanji：12 个样本中只有 1 个有合法窗口，该 1 个发动/结算/中断/恢复都为 1。`same_endboard=12/12`（yaosheng）说明“中断原路线”不等于“最终输出丢失”。

7. **时机差异如何表现？** yaosheng 第一组 100 条自然路线共 1644 个窗口（16.44 窗/路线，7 条截断），zhanji 880 个（8.8 窗/路线，1 条截断）；yaosheng 的灰流丽 `legal=0.96/impact=0.75`，zhanji `legal=0.67/impact=0.833`；尼比鲁 yaosheng `legal=0.32`、zhanji `0`；幽鬼兔 yaosheng `0.96/0.917`、zhanji `0.16/1.0`；增殖的 G `impact` 0.917 vs 0.417。相同手坑在相同对手事件上的窗口数量、合法率和收益均随环境改变。

8. **什么时候干扰产生意外帮助？** 分支对照 `observed_gained` 非空且无同等损失时归为 `unexpected_help`：灰流丽 zhanji 2/12，效果遮蒙者 yaosheng 1/12；对应 `gain_rate` 在灰流丽 yaosheng 0.333、zhanji 0.333，效果遮蒙者 yaosheng 0.333。`mechanism.json` 中记录了获得谓词（如 `has_field_effect_card`、`usable_negates_ge1`、`retained_starter`）。这说明“对手能力变化”不是单向扣分，必须保留正负两个方向。

9. **增殖的 G 的真实资源收益是多少？** 真实分支中 yaosheng 12 个样本有 11 个抽牌，共 **33 张**（`draw_per_summon_event≈0.767`）；zhanji 12 个样本 5 个抽牌，共 **8 张**；定向 seed 50000 在 yaosheng 为 4 次召唤事件抽 3 张、zhanji 为 2 次事件抽 1 张。额外定向 `maxx_multi_summon_case`：对手一次效果同时特召 4 个衍生物（事件序列 4 个 `spsummoning`：73915052/53/54/55），增殖的 G 只抽 **1 张**（`draw_events=1`，抽到 89631139）；不是“抽 3 张就停”，而是每次特召事件结算一次、每次效果抽 1 张。抽到的新卡进入手牌成为后续干扰资源（replay 中记录 `draw_codes=[89631139,...]`）。

10. **双坑的联合干扰怎样工作？** 见 `r258_results/synergy.json`。yaosheng 主批 42 个窗口，其中 14 个同一窗口两张卡都合法：`overlap_or_substitute=5`、`complement_or_joint_breakthrough=3`、`resource_competition_or_substitute=5`、`overlap_no_extra_effect=1`；其余 28 个窗口只有一张卡合法（only_A=15、only_B=13）。zhanji 主批 36 个窗口仅 2 个同窗双合法（均 `resource_competition_or_substitute=2`），其余 only_A=18、only_B=16、not_offered=2。留出批（seed0=95000，2 seeds/pair）：yaosheng 8 个双合法窗口，complement=3、resource=3、overlap=1、overlap_no_extra=1；zhanji 5 个双合法窗口，complement=1、overlap=1、resource=1、overlap_no_extra=2。重复灰流丽对（14558127×2）在同窗双合法时走 `resource_competition_or_substitute`/`overlap`，`second_used` 记录第二张是否真正接上；若第二张未用则说明同窗只有一个响应点或资源竞争。

11. **重复拷贝的边际价值是多少？** 对 40 卡 5 张起手，单卡精确概率为：1 张 `P_have=0.125, P_hold_ge2=0`；2 张 `P_have=0.2372, P_hold_ge2=0.0128`；3 张 `P_have=0.3376, P_hold_ge2=0.0364`。第二张的 `P_have` 边际约 +0.1122，第三张约 +0.1004，且 `P_hold_ge2` 增加很慢（第三张仅 0.0364）。因此重复拷贝主要买“更稳地上手一张”，不是“更容易同时上手两张”；环境采样中同窗双合法窗口少（zhanji 双合法 2/36），与这个概率结构一致。最终卡组据此出现 3/2/1 分档：水母/救援/乌鸦多为 3，屋敷童/增殖的 G 等为 2 或 1。

12. **全知与公开信息选择差距多大？** `omniscient_gap.json` 在真实多选项窗口上扫描 8 个/环境：yaosheng `n_windows=8`，P0 固定公开规则与 P1 公开局部选择一致 6/8，P2 全知选择与两者不同 2/8；zhanji 同样 8 窗口，P0=P1 6/8，P2 不同 4/8。所有 8/8 窗口的公开摘要对照（只替换对手暗手、保持公开状态和手牌数）都 `digest_equal=8/8`，P0/P1 在替换暗手后选择一致 8/8；P2 的额外信息确实会改变选择。验收批 yaosheng 5/5 窗口 `digest_equal=5/5, p0_agree=5/5, p1_agree=5/5, p2_distinct=0/5`；zhanji 该批 5 个种子未出现合法窗口（Rescue 在该环境合法率 0.16）。

13. **yaosheng 与 zhanji 的手坑选择差多少？** 差异是真实且很大的：无限泡影/效果遮蒙者 yaosheng `impact≈0.917` vs zhanji `0.083`；增殖的 G `0.917` vs `0.417`；灰流丽 yaosheng `legal=0.96/impact=0.75` vs zhanji `0.67/0.833`；尼比鲁 `0.32/1.0` vs `0/无窗口`；幽鬼兔 `0.96/0.917` vs `0.16/1.0`；救援 ACE 脉冲灭火员 `legal=0.92/impact=1.0` vs `0.16/1.0`；D.D. 乌鸦 `0.92/1.0` vs `0.84/1.0`；长尾山雀 `0.75` vs `0.0`；水母两者都是 `1.0/1.0`（抽牌收益）。但当前两个环境的共同高分卡（救援、水母、D.D. 乌鸦）足够强，导致 40 卡局部搜索在 6 步内出现 C/D 只在“增殖的 G×1+乌鸦×2”vs“乌鸦×3”上分开，而 E 的 `min_success` 被 zhanji 瓶颈拉成与 D 相同（见 §7）。

14. **新评价是否改变从空卡组开始的 40 卡构筑？** 改变了。相同池、规则、种子（258）、130 次评估预算下：A（旧 R25.6 目标）保留骷髅大王×3、没有水母/乌鸦；B（通用语义，无环境）加入屋敷童×2、D.D. 乌鸦×1、骷髅大王×3；C（yaosheng）加入水母×3、D.D. 乌鸦×2、增殖的 G×1，移除骷髅大王；D（zhanji）加入水母×3、D.D. 乌鸦×3；E（双环境 min）与 D 相同。旧 R25.6 基线卡组的修正环境 `impact` 为 yaosheng 0.125、zhanji 0.1335；C/D/E 达到 0.7159/0.54 与 0.715/0.5671（见 §7 表）。

15. **卡号顺序是否还在决定投入数？** 不在构筑搜索里。`builder_seed.py` 的槽位/并列选择、`builder_neighbors.py` 的接收者优先级和弃牌优先级都用 sha256 哈希 `_h(...)` 作 tie-break，没有 `int(cid)` 排序；`builder_search.py` 记录评估键 `K.canonical_key` 并做哈希平局。测试 `test_r258_builder.py::test_seed_is_legal_and_deterministic` 验证同种子可复现。注意报告用的 `build_report.copy_rationale` 仅解释概率，不参与搜索。最终卡组中 84192580、24508238、23434538 的数量差异来自环境目标，不是卡号顺序。

16. **自主构筑最终选了哪些数量和环境？** A：骷髅大王×3、脉冲灭火员×3、圆武×3、男巫×3 等，无环境手坑；B：骷髅大王×3、屋敷童×2、D.D. 乌鸦×1、脉冲×3；C：水母×3、脉冲×3、D.D. 乌鸦×2、增殖的 G×1、无骷髅大王；D/E：水母×3、脉冲×3、D.D. 乌鸦×3、无骷髅大王。主卡均 40，额外 9（A）/8（B-E），合法性 `legal=True`。完整中文卡表与 YDK 在 `r258_results/decks/r258_{A..E}_r258_pool.{txt,ydk}`；所有构筑均未固定手坑总数、未强制灰流丽、未排除主流卡。

17. **启动率变化如何？** 同一 R25.6 启动评价口径下：旧基线卡组 `startup=0.426861`；新 A `0.6214`、B `0.6196`、C/D/E `0.6217`（`prob_one_card=0`，`prob_pseudo_one≈0.1249`，`prob_two_card≈0.552-0.555`）。旧 `handtrap` 聚合值基线 `0.639311`，A `0.5771`、B/C/D/E `0.7418`；旧 `routes/caps/extra_used` 在新池上约为 4.0-4.2 / 1.35-1.36 / 2.43-2.48，基线为 4.27 / 2.72 / 3.12（池与目标不同，不能把 caps/extra 简单解释为退化；见 §7 注）。

18. **相对旧卡组哪些提升、哪些退步？** 修正环境评价下，旧基线：`P_have=0.8506`、yaosheng legal/impact `0.125/0.125`、zhanji `0.1335/0.1335`、`unknown_handtrap_fraction=0.4167`。C/D/E 把 `P_have` 提到 `0.9354`，环境 impact 提到 `0.7159/0.54`（C）或 `0.715/0.5671`（D/E），显著提升；B 提升到 `0.4456/0.1741`。A 的旧聚合 `handtrap=0.5771` 低于基线 `0.6393`，且 zhanji 修正 impact 降到 `0.0669`（低于基线 0.1335）——这是旧目标不区分环境的直接回归；B 修正了通用语义但无环境，zhanji 仍只有 0.1741。未知手坑比例 C/D/E 为 0.4375（比基线 0.4167 略高，因为水母/乌鸦等之外仍有未探测的 9742784/36521307/89743495 拷贝）。

19. **还剩哪些手坑语义缺口？** 怨念/影灵衣/电脑网编解码/焰圣剑在采样自然路线无合法窗口；骷髅大王 yaosheng 0 合法、zhanji 0.04；浮幽樱 yaosheng legal 0.68 但 impact 0；长尾山雀 zhanji impact 0；`9742784`、`36521307`、`89743495` 仍被通用提取器标为 handtrap_like 但无环境 probe（unknown copies 7/16 = 0.4375）；救援 ACE 被通用能力提取标为 `interference_effect=false, indirect_interference=true`，而真实环境 impact=1，说明通用“能力类别”还不能替代环境实测；Nibiru 衍生物 27204312 的 atk/def 在卡库元数据缺失；连续 lock 样本出现 `same_endboard` 但 `constraints` 改变，当前 outcome 分类对锁场约束的“同牌面不同资源”不够敏感；`unexpected_help` 样本偏少；unknown_predicates 观测为 0，三值区间路径尚未被真实样本触发。

20. **评价能否扩展到更多对手？** 可以。`paths.ENV_DECKS` 已包含 `labrynth`/`floowandereeze`/`vs` 等 YDK 路径；`opp_samples.natural_samples/specified_samples/discover` 和 `env_probe.probe_env` 都只依赖对手 YDK + 真实引擎，不依赖固定卡号列表；新增环境只需注册路径（或给 env 参数）并运行 probe，再重算 `env_table`。通用手坑能力由 Lua/V2/卡库字段提取，不写死卡号；验证样本中的卡号只出现在测试/验证配置。

21. **计算成本是否可行？** `perf.json`（20 核机器，最终构建后重测）：单次 quiet 展开 `0.2533s`（63 步）；带窗口枚举 `0.1508s`（19 窗）；单分支 `3.4836s`（峰值 74,086,414 bytes ≈ 74MB tracemalloc）；联合分支 `0.1471s`；版本缓存 `0.0004s`；probe 缓存命中 `0.0191s`；双环境 deck metrics `4.8115s`；`deck_eval` `0.0027s`；公开状态去重 19 个窗口仅 1 个重复（duplicate 5.26%）；搜索预算 150 vs 350 步在这两个样本上都无截断、终点场相同。5 个最终构建并行墙钟约 609s（A 596.65s/130 evals，B 546.0s/119，C 499.53s/120，D 497.1s/120，E 497.92s/120）。全套测试 424 项通过（最终一次测试 207.37s）。可行，但全池重解析与大规模 acceptance 仍需控制样本预算。

22. **下一步实际工作是什么？** 补全未覆盖手坑的通用能力与资源需要（避免骷髅大王/怨念类被误当有通用价值）；把环境 probe 扩到更多对手/更多自然样本并增加同窗双合法窗口采样；把 `constraints`/连续锁加入能力谓词与 outcome 分类；补全所有窗口（不只首个合法窗）的 C/D/E 反事实矩阵与预算耗尽/不可能证明分类；对 acceptance replan 增加更多牌和环境样本；把 env metrics 的未知比例纳入优化目标（当前 unknown fraction 未进入 builder 主键）。

---

## 1. 交付物与复现

### 1.1 代码与结果路径

- 实验代码：`experiments/circular_v2/r258/`（所有 `.py` 均 ≤200 行）
- 结果目录：`experiments/circular_v2/r258_results/`
  - `state_audit.json`：12 个真实引擎状态/事件案例（XYZ 素材、控制权转移、token、灵摆额外、陷阱怪兽、临时除外、召唤/效果/发动无效等）
  - `handtrap_validation.json`：19 个通用手坑能力验证样本（提取器 19/19 通过，正向引擎窗口 12，负向样本引擎窗口 0）
  - `env_table.json`、`response_matrix.json`：两环境响应矩阵与精确手牌概率
  - `mechanism.json`、`mechanism_targeted.json`、`replays.json`：机制统计、定向案例、真实引擎回放
  - `r256_study.json`：冻结的 R25.6 手坑替换研究
  - `synergy.json`：双坑协同
  - `omniscient_gap.json`：公开/全知控制
  - `perf.json`：性能
  - `acceptance/frozen_questions.json`、`acceptance/acceptance.json`：冻结问题与验收数据
  - `builds/r258_{A..E}_r258_pool.json`、`evals/r258_{A..E}_r258_pool_eval.json`、`evals/r256_baseline_eval.json`
  - `decks/r258_{A..E}_r258_pool.ydk`、`decks/r258_{A..E}_r258_pool.txt`

### 1.2 复现命令

```powershell
# 真实对手环境 probe + 表 + 对照（已有缓存会直接命中；--force 可重算）
python -m experiments.circular_v2.r258.run_all --steps probe

# 五模式自主构筑 (A: R25.6 原目标; B: 通用语义; C: yaosheng; D: zhanji; E: 双环境 min)
python -m experiments.circular_v2.r258.run_all --steps build,eval --max-evals 130 --seed 258

# 机制 / 双坑 / 性能 / 回放 / 公开控制
python -m experiments.circular_v2.r258.run_all --steps analysis

# 独立验收：200 自然起手/卡组、12 replan 样本/卡组环境、公开控制、Scenario B
python -m experiments.circular_v2.r258.run_all --steps acceptance --replan-n 12 --n-hands 200

# 单卡组评价 CLI
python -m experiments.circular_v2.r258.evaluate --deck experiments/circular_v2/r258_results/decks/r258_C_r258_pool.ydk --opponent yaosheng --samples 100

# 单模式构筑 CLI
python -m experiments.circular_v2.r258.build --pool r258_pool --opponent both --main-size 40 --verify

# 测试
python -m pytest experiments/circular_v2/tests -q
```

### 1.3 测试状态

最终代码运行 `pytest experiments/circular_v2/tests -q`：**424 passed in 207.37s**（原 409 回归 + R25.8 新增 15 项；含状态/事件、手坑提取、构建器优先邻居、精确概率、R25.6 冻结向量等）。最终测试日志见 `_tmp_r258_pytest_final.log`（本地日志不提交）。

---

## 2. 实现要点（代码优先）

- **状态/事件模型**：`state_model.py`/`state_ext.py` 区分物理卡、规则对象（token）、XYZ 叠放素材、控制者/持有者、场上/墓地/除外/额外正面/灵摆额外、装备、陷阱怪兽、临时除外、重置，并把资源变化做成 action-relative（`NotDefinedError`）。`events_ext.py`/`events_summons.py` 将无效分为 activation_negated、effect_negated、summon_negated、resolved_with_changes、resolved_no_observable_change；修正了分支事件从对手连锁 link 已经发动之后才开始的问题（`execute_branch` 捕获 `prior_chain` 并前置合成 `chain_activate`，使 Ash link 2 正确对应对手 link 1）。
- **通用手坑能力提取**：`ht_lua.py`/`ht_core.py`/`handtrap.py` 从 Lua/V2/原始字段提取 `hand_activation`、`categories`、`interference_effect`、`indirect_interference`、`resolution`、`timing`、`costs`、`needed_other_hand`；不写死卡号。验证样本见 `handtrap_validation.json`（19 个正/负样本）。
- **对手样本与窗口**：`opp_samples.py` 生成自然随机起手（100/环境）和指定类别（one_card_starter、multiple_entries、resource_conflict、starter_extender、pseudo_one_or_two_card、gy_dependent）并保留 provenance/remainder/extra；`routes.py` 在真实引擎枚举 SELECT_CHAIN/SELECT_IDLECARD 等窗口、公开状态、合法标签、pass 选项、前缀长度、事件上下文、截断原因；公开策略只读 `INFO.public_observation`（不读对手暗手）。
- **反事实与无打分评价**：`capability_pred.py` 的 16 个谓词（同调、无效、保留 starter、≥2 可用无效、额外资源、终结场收缩等），`counterfactual.py` 输出三值/区间 `Δ_G`、资源差、outcome 分类（same_endboard、interrupted_alternate_route、interrupted_but_equivalent_output、compromise_endboard、lost_output、unexpected_help、partial_or_unknown、search_budget_exhausted）；`branch.py` 从真实窗口检查点继续固定路线或贪心重规划，不重置费用/通召/效果/资源。没有固定逐动作分数。
- **环境表与精确概率**：`env_table.py`/`env_filter.py` 用逐卡条件率计算 `P_legal_sampled=P_have×lr`、`P_resolve_sampled=P_have×lr×rr`、`P_impact_sampled=P_have×lr×ir`；卡组级 `P_legal_any_measured/P_resolve_any_measured/P_impact_any_measured` 用 `prob.union_items_prob` 做 5 张精确手牌枚举并按持有不同卡条件率求并集，同时输出 `P_*_given_have` 与 `unknown_handtrap_fraction`。
- **自主构筑**：`builder_seed.py` 从空卡组按策略槽位+哈希 tie-break 起手；`builder_neighbors.py` 按环境 probe 期望贡献排序接收者、优先多拷贝且非手坑的弃牌、每接收者多 donor；`builder_search.py` 分块（batch=20）爬山 6 步（130 evals 预算），无 top-k 截断、无卡号 tie-break；`sem_cache.py` 使用 r258 本地缓存，不修改旧 r256 冻结缓存。
- **公开策略**：`public_policy.py` 定义 P0 固定公开规则（只看公开事件类型与能力类别）、P1 公开局部选择、P2 全知诊断（可看对手暗手）；`public_control` 只替换对手暗手并保持公开状态和手牌数；`omniscient_gap.py` 在多选项真实窗口比较三者。

---

## 3. 冻结 R25.6 手坑复现与对照研究

`r258_results/r256_study.json`（每个 variant 均保留原 R25.6 向量与修正后两环境指标）：

| 变体 | 旧 R25.6 handtrap | yaosheng P_legal / P_impact | zhanji P_legal / P_impact |
|---|---:|---:|---:|
| base（怨念×3 + 影灵衣×1） | 0.639311 | 0.1250 / 0.1250 | 0.1335 / 0.1335 |
| replace_all（灰流丽×3 + 增殖G×1） | 0.639311 | 0.4959 / 0.4238 | 0.4238 / 0.3396 |
| 怨念×3 → 灰流丽×3 | 0.639311 | 0.4150 / 0.3425 | 0.3342 / 0.3008 |
| 影灵衣×1 → 增殖G×1 | 0.639311 | 0.2372 / 0.2278 | 0.2448 / 0.1799 |
| 怨念×1 → 灰流丽×1 | 0.639311 | 0.2327 / 0.2058 | 0.2081 / 0.1956 |
| 怨念×1 → 增殖G×1 | 0.639311 | 0.2372 / 0.2278 | 0.2448 / 0.1799 |
| conditional_identity（条件身份） | 0.639311 | 0.1609 / 0.1609 | 0.1475 / 0.1475 |
| zero_benefit_identity（零收益身份） | 0.639311 | 0.4132 / 0.1938 | 0.2003 / 0.1391 |
| disable_effect_control（禁用效果对照） | 0.639311 | 0.4959 / 0.1250 | 0.4238 / 0.1335 |

要点：旧 handtrap 列对所有替换完全相同；修正后合法率和影响率明显分开，且“禁用效果”只保留合法率（0.4959/0.4238）而影响率回落到 base（0.125/0.1335），证明修正评价确实测到了效果而不是仅测到“卡在手里”。`conditional_identity` 的旧 `startup` 等值有轻微变化（0.427016 vs 0.426861），是策略槽位匹配差异；`handtrap` 仍相同，作为对照备注保留。

---

## 4. 环境响应矩阵与机制

`response_matrix.json` 19 张验证卡摘要（单位：概率/比率；`-` 表示无分支样本）：

| 卡 | 类别 | ya osheng legal/impact/interrupt/zero | zhanji legal/impact/interrupt/zero |
|---|---|---|---|
| 灰流丽 14558127 | hand_activation_effect_negate | .96/.75/.17/.25 | .67/.83/.00/.17 |
| 增殖的G 23434538 | draw,resource_exchange | 1.0/.92/.00/.08 | 1.0/.42/.00/.58 |
| 无限泡影 10045474 | hand_activation_effect_negate,traps_from_hand | 1.0/.92/.33/.08 | .98/.08/.00/.92 |
| 效果遮蒙者 97268402 | hand_activation_effect_negate | 1.0/.92/.33/.08 | .98/.08/.00/.92 |
| 幽鬼兔 59438930 | destroy | .96/.92/.67/.08 | .16/1.0/.00/.00 |
| D.D.乌鸦 24508238 | banish,gy_disruption | .92/1.0/.08/.00 | .84/1.0/.00/.00 |
| 原始生命态 尼比鲁 27204311 | self_special_or_indirect | .32/1.0/.30/.00 | 0/-/-/- |
| 小丑与锁鸟 94145021 | continuous_lock | .92/.67/.17/.33 | .60/.08/.00/.92 |
| 浮幽樱 62015408 | banish | .68/.00/.00/1.0 | 0/-/-/- |
| 朔夜时雨 52038441 | hand_activation_effect_negate | .84/.92/.42/.08 | .40/.25/.00/.75 |
| 救援ACE队 脉冲灭火员 38339996 | resource_exchange,self_special_or_indirect | .92/1.0/.92/.00 | .16/1.0/1.0/.00 |
| 欢聚友伴·抖抖海月水母 84192580 | draw,resource_exchange | 1.0/1.0/.00/.00 | 1.0/1.0/.00/.00 |
| 欢聚友伴·茸茸长尾山雀 42141493 | draw,resource_exchange | 1.0/.75/.00/.25 | 1.0/.00/.00/1.0 |
| 屋敷童 73642296 | hand_activation_negate_activation,gy_disruption | .32/1.0/.00/.00 | .04/1.0/.00/.00 |
| 骷髅大王 67750322 | hand_activation_effect_negate,gy_disruption | 0/-/-/- | .04/1.0/.00/.00 |
| 怨念之邪恶灵 87988305 | resource_exchange,self_special_or_indirect | 0/-/-/- | 0/-/-/- |
| 决战兵器之影灵衣 88240999 | other_opponent_turn_hand_effect | 0/-/-/- | 0/-/-/- |
| 电脑网编解码 60018643 | continuous_lock | 0/-/-/- | 0/-/-/- |
| 『焰圣剑-咎瓦尤斯』90861137 | destroy,gy_disruption | 0/-/-/- | 0/-/-/- |

机制细节：

- **Maxx C**：见 §0-9；`mechanism_targeted.json` 记录真实抽牌代码和事件序列。一次效果同时出 4 个衍生物只对应 4 个 `spsummoning` 事件、1 次抽牌，说明“per summon event”而非“per token 文本/每张卡”。
- **Nibiru**：yaosheng seed 50006 分支前对手场上 4 只怪兽 `[10266279,13597785,56651978,97556336]`，分支后对手变为 1 个 token（code 27204312，level 11，attribute 16，race 256），我方（player 1）场上 Nibiru 3000/600，对手墓地 +3、场上 −3，`outcome=lost_output`（对手输出丢失）；zhanji 无合法窗口。token 元数据 atk/def 在卡库缺失（未解析），保留为已知缺口。
- **连续锁**：小丑与锁鸟 yaosheng seed 50000 最终 `same_endboard=True`，但 `final_constraints.player_effects` 出现 `[1012,2058,0]` 等约束条目；说明仅比较牌面签名会把“锁场变化”漏成同终点，需在后续把约束加入谓词（当前 `mechanism_targeted` 已记录 constraints，`outcome` 仍可能为 same_endboard）。
- **Rescue-ACE**：yaosheng 分支 11/12 同终点但 11/12 原路线被中断（`interrupt_rate=.917`）；zhanji 4 个有窗口样本中 interrupt=1.0、impact=1.0，但 `same_endboard_rate=1.0` 反映重规划后输出等价。
- **真实回放**：`replays.json` 保存 16 个 `env_card` 用例的完整 `route_actions`、窗口公开状态、分支事件计数/links/draws/summons、最终简短牌面、outcome；其中 Ash yaosheng compromise_endboard、Maxx C same_endboard、Nibiru yaosheng lost_output、Rescue yaosheng same_endboard、D.D.Crow yaosheng compromise_endboard 等可直接重放核对。

---

## 5. 双坑协同（`synergy.json`）

| 环境/批次 | 窗口数 | 同窗双合法 | 分类计数 |
|---|---:|---:|---|
| yaosheng 主批 | 42 | 14 | overlap_or_substitute=5, complement=3, resource_competition=5, overlap_no_extra=1；only_A=15, only_B=13 |
| yaosheng 留出 | 28 | 8 | complement=3, overlap=1, resource=3, overlap_no_extra=1；only_A=10, only_B=10 |
| zhanji 主批 | 36 | 2 | resource_competition=2；only_A=18, only_B=16, not_offered=2 |
| zhanji 留出 | 27 | 5 | overlap=1, complement=1, resource=1, overlap_no_extra=2；only_A=14, only_B=8 |

结论：同窗双合法窗口本来就少（尤其 zhanji 的灰流丽/泡影/遮蒙者合法率不同导致很多窗口只有一张卡可动）；在真正同窗双合法时，yaosheng 出现 3 个“联合突破/互补”窗口（`I_AB_observed` 以 16 谓词差分记录），也有资源竞争（两张卡争同一响应点/第二张未被 `second_used`）；zhanji 主要是资源竞争/重叠。重复灰流丽的处理通过 `duplicate=True` 和 `second_used` 单独记录，不把第二张当作独立收益。

---

## 6. 公开信息 vs 全知控制

- `omniscient_gap.json`：yaosheng 8 个多选项窗口，P0=P1 6/8，P2 不同 2/8；zhanji 8 个窗口，P0=P1 6/8，P2 不同 4/8；两环境 `digest_equal=8/8`、`p0_agree_hidden=8/8`、`p1_agree_hidden=8/8`。
- `acceptance.json` 公开批：yaosheng 5/5 有窗口、`digest_equal=5/5`、`p0_agree=5/5`、`p1_agree=5/5`、`p2_distinct=0/5`；zhanji 该 5 个种子无窗口（`n_offered=0`，不把缺窗口当作一致）。
- 这证明 P0/P1 只依赖公开观察（替换对手暗手后公开摘要完全相同、选择一致），P2 作为上界诊断可以更常不同；未把对手暗手传给公开策略。

---

## 7. 自主构筑 A-E：同池、同规则、同预算

构建参数：`r258_pool`（81 main / 24 extra）、`seed=258`、`max_evals=130`、`max_iters=6`、`batch=20`、`donor_k=6`、`deep=(mode=="A")`；5 个进程并行，墙钟约 609s。所有构建 `legal=True`。

### 7.1 最终卡组与修正评价

| 模式 | 主要环境卡/差异（中文） | extra | 旧 R25.6 startup | 旧 handtrap | 修正 yaosheng legal/impact | 修正 zhanji legal/impact | 旧 R25.6 routes/caps/extra |
|---|---|---:|---:|---:|---:|---:|---|
| A（旧目标） | 骷髅大王×3、脉冲×3、圆武×3、男巫×3；无水母/乌鸦 | 9 | 0.6214 | 0.5771 | 0.3105 / 0.3105 | 0.0669 / 0.0669 | 4.238 / 1.361 / 2.434 |
| B（通用语义） | 骷髅大王×3、屋敷童×2、D.D.乌鸦×1、脉冲×3 | 8 | 0.6196 | 0.7418 | 0.4456 / 0.4456 | 0.1741 / 0.1741 | 4.044 / 1.352 / 2.434 |
| C（yaosheng） | 水母×3、脉冲×3、D.D.乌鸦×2、增殖的G×1 | 8 | 0.6217 | 0.7418 | 0.7201 / 0.7159 | 0.5807 / 0.5400 | 4.027 / 1.359 / 2.482 |
| D（zhanji） | 水母×3、脉冲×3、D.D.乌鸦×3 | 8 | 0.6217 | 0.7418 | 0.7150 / 0.7150 | 0.5671 / 0.5671 | 4.027 / 1.359 / 2.482 |
| E（双环境 min） | 与 D 相同 | 8 | 0.6217 | 0.7418 | 0.7150 / 0.7150 | 0.5671 / 0.5671 | 4.027 / 1.359 / 2.482 |
| 旧基线 deck | R25.6 `exp_A_target_laplace` | 10 | 0.4269 | 0.6393 | 0.1250 / 0.1250 | 0.1335 / 0.1335 | 4.270 / 2.722 / 3.116 |

注：旧基线卡组来自旧池；A 是新池上复现 R25.6 目标，因此 routes/caps/extra 与旧基线不可直接等价比较；同一新池的 A vs B vs C/D/E 才构成严格对照。E 与 D 相同不是搜索 bug：`min_success` 的瓶颈是 zhanji（当前 D 卡组 yaosheng success=.8922、zhanji=.8362），所以 `min_*` 排序键在每一步都等价于 zhanji 目标；不人为加权或强行分化。

### 7.2 完整中文卡表（生成文件）

- A：`experiments/circular_v2/r258_results/decks/r258_A_r258_pool.txt` / `.ydk`
- B：`experiments/circular_v2/r258_results/decks/r258_B_r258_pool.txt` / `.ydk`
- C：`experiments/circular_v2/r258_results/decks/r258_C_r258_pool.txt` / `.ydk`
- D：`experiments/circular_v2/r258_results/decks/r258_D_r258_pool.txt` / `.ydk`
- E：`experiments/circular_v2/r258_results/decks/r258_E_r258_pool.txt` / `.ydk`

C 主卡（40）完整列表：男巫@火灵天星×3、斩机 径武×3、斩机 圆武×3、救援ACE队 脉冲灭火员×3、欢聚友伴·抖抖海月水母×3、喷气同调士×2、网格扫除机×2、D.D.乌鸦×2、救援ACE队 消防栓×2、梦魔镜的黑骑士-卢甫斯×2、电脑网后门×2、斩机 纳布拉×2、斩机 除武×2、电子界信标×2、转生炎兽 狼獾×1、斩机方程式×1、增殖的G×1、电脑网挖矿×1、星遗物的选托×1、电子界贤者×1、斩机超阶乘×1。额外 8：9608555、21065189、58720904、61399402、80796456、85692042、93777634、95169481。

D/E 主卡（40）完整列表：把 C 的 `D.D.乌鸦×2 + 增殖的G×1` 换成 `D.D.乌鸦×3`，其余相同；额外 8 与 C 相同。A/B 完整列表见上面的 `decks/*.txt`。

### 7.3 复制数解释（精确 40 卡起手概率）

单卡 1/2/3 张的 `P_have` 分别为 0.1250 / 0.2372 / 0.3376，`P_hold_ge2` 为 0 / 0.0128 / 0.0364。因此 C 选择水母×3、脉冲×3、D.D.乌鸦×2，D/E 选择水母×3、脉冲×3、D.D.乌鸦×3，都是优先保一张上手率；增殖的 G 只放 1 张是因为当前采样中 zhanji 影响率低且第一张的边际高于追加同名牌；C 与 D 的差异正是 yaosheng 更偏好增殖的 G（0.917）而 zhanji 更偏好第三张 D.D.乌鸦（1.0）在 6 步搜索中的直接体现。

---

## 8. 独立验收结果（`acceptance.json`）

### 8.1 自然起手（每模式 200 手，seed=91000）

| 模式 | startup (Wilson 95% CI) | 可用手坑率 | 两者都有 | 两者都无 |
|---|---:|---:|---:|---:|
| A | .685 [.618,.745] | .790 | .625 | .150 |
| B | .670 [.602,.731] | .840 | .620 | .110 |
| C | .640 [.571,.703] | .860 | .615 | .115 |
| D/E | .640 [.571,.703] | .860 | .615 | .115 |

（200/200 计入分母，未知/无窗口不剔除。）

### 8.2 重规划（每模式每环境 12 自然样本，固定首张 38339996）

- yaosheng（所有模式相同）：`no_window=0/12, engine_errors=0/12, offered=12/12, activation_succeeded=12/12, effect_resolved=12/12, original_route_interrupted=11/12, recovered_after_replan=9/12, outcome=same_endboard=12/12`；opp field/hand delta 均值 0；our draw 0；`search_unknown_ratio_mean=0`。
- zhanji：`no_window=11/12, offered=1/12, activation_succeeded=1/1, effect_resolved=1/1, interrupted=1/1, recovered=1/1, same_endboard=1`；没有把 11 个无窗口样本从分母删除。
- `windows_full`（每批前 2 个样本）记录完整窗口合法标签、公开状态、上下文、前缀长度；`replan` 记录每个样本 outcome/资源差/unknown ratio/engine error。

### 8.3 公开控制（每模式环境，5 样本）

- yaosheng：`n_offered=5/5, digest_equal=5/5, p0_agree=5/5, p1_agree=5/5, p2_distinct=0/5`。
- zhanji：`n_offered=0/5`（Rescue 合法率只有 0.16，这 5 个种子无窗口；不把无窗口算一致）；独立 `omniscient_gap` 的 zhanji 8 窗口已有 digest_equal=8/8、P0/P1 agree=8/8。

### 8.4 Scenario B（我们先攻展开，对手回合剩余手坑；3 样本/模式环境，seed0=93000）

- A/B：watch 列表只含 38339996、67750322（A 没有 B 的乌鸦/屋敷童）；3/3 样本对手回合无窗口，A/B 的 67750322 常被用完或留场；无截断。
- C/D/E：watch [23434538,24508238,38339996,84192580]（C 多 23434538）；seed 93000 在对手回合出现 17 个窗口（yaosheng）/12 个窗口（zhanji），offered 24508238；seed 93001/93002 为 0 窗口；未截断。Scenario B 样本量有限，仅作受控验证，结论不外推胜率。

---

## 9. 性能（`perf.json`）

| 项 | 结果 |
|---|---:|
| quiet 对手展开 | 0.2533s / 63 步 |
| 窗口枚举展开 | 0.1508s / 19 窗口；0.3016 窗/步 |
| 单分支执行 | 3.4836s（ok=true；tracemalloc 峰值 74,086,414 B） |
| 联合双分支执行 | 0.1471s（ok=true） |
| 版本缓存 / probe 缓存命中 | 0.0004s / 0.0191s |
| 双环境 deck metrics | 4.8115s |
| deck_eval（无 R25.6 完整重算） | 0.0027s |
| 窗口公开状态去重 | 19 窗 / 18 唯一（重复率 5.26%） |
| max_steps 150 vs 350 | 两个样本均无截断，最终场一致 |
| 最终构建 | 497-597s/模式，119-130 evals；5 并行墙钟 609s |

---

## 10. 失败案例与尚未解决的问题

- **无合法窗口的卡**：怨念、影灵衣、电脑网编解码、焰圣剑 在 100 自然展开和指定路线中 legal=0；骷髅大王 yaosheng legal=0、zhanji 0.04；浮幽樱 zhanji legal=0。它们仍进入通用能力表（handtrap_like），说明“通用能力”必须与“环境合法率”联合使用，不能单看类别。
- **通用能力类别与环境实测不一致**：救援 ACE 脉冲灭火员被通用提取器标成 `interference_effect=false`，但真实分支影响率 1.0；当前通用 builder B 因此不会把它当成直接干扰，而 C/D/E 通过环境表才纳入。后续需修能力提取或把环境率接入通用层。
- **unknown handtrap copies**：C/D/E 的 `unknown_handtrap_fraction=0.4375`（9742784×2、36521307×3、89743495×2 等无 probe 条件率），A 为 0.5385；这些拷贝目前不计入环境效果，可能低估/高估构筑。未知项在概率分母中保留（不从分母删除），但尚未进入 builder 目标键。
- **连续锁与约束**：小丑与锁鸟部分样本 `same_endboard=True` 但 constraints 变化；当前 outcome 分类未把玩家约束变化视为 impact，需将 `restrictions/flags/player_effects` 纳入谓词。
- **同窗双合法窗口稀缺**：zhanji 主批 36 窗只有 2 个双合法，导致双坑协同分类中大量 only_A/only_B；需要针对两个手坑分别构造共同窗口的指定样本，或允许跨窗口顺序触发。
- **Nibiru token 元数据**：衍生物 27204312 的 atk/def 为 None（卡库缺项）；level/attribute/race 已从脚本事件获得。
- **三值与预算分类**：`unknown_predicates` 在现有样本均为 0（谓词均给 bool，unknown_ratio=0）；`search_budget_exhausted`、无 continuation、证明不可能 等类别虽有常量/逻辑，当前真实样本未触发。三值区间和 budget exhaustion 需要更难/更深的样本触发验证。
- **C/D/E 窗口覆盖**：replan 只对首选合法窗口执行分支；完整窗口枚举只保存前 2 个样本的 `windows_full`（合法标签/状态/上下文），尚未对每个窗口批量跑 4 种反事实（C 同卡另一窗/D 另一坑/E 两坑组合的完整矩阵）。
- **环境范围**：目前只实际 probe yaosheng/zhanji 两个环境；labrynth/floow/vs 已在 `ENV_DECKS` 中但未跑 probe/表/构筑。
- **旧聚合指标退化**：A 的旧 `handtrap` 低于基线且 zhanji 修正 impact 低于基线，说明旧目标仍会选出环境弱卡；B 的通用语义也不含环境，不能替代 C/D/E。E 因瓶颈退化与 D 相同；若要强制均衡，需要多目标 Pareto 或显式不同权重，但本轮刻意不引入人工权重。
- **报告/验收选择**：acceptance 每环境只 replan 一个有代表卡（38339996）；zhanji 无窗口样本占 11/12，统计功效很低；Scenario B 每模式环境仅 3 样本；这些在报告中均按全部分母报告，但没有当作胜率。

---

## 11. 结论

R25.8 已在真实 ocgcore 上完成了从状态/事件基础、通用手坑能力、自然/指定对手展开、合法窗口枚举、反事实分支与重规划，到公开/全知控制、环境概率表、双坑协同、自主 40 卡构筑和独立验收的闭环。最终 C（yaosheng）与 D（zhanji）给出可解释的环境差异卡组（C：水母3+乌鸦2+增殖G1；D：水母3+乌鸦3），E 因 zhanji 瓶颈与 D 一致；旧 A 卡组在修正 zhanji 评价上出现明显回归，B 在无环境下改善有限。最大的未解决项是通用能力与真实环境效果的错位、未探测手坑拷贝、锁场约束谓词与同窗双合法窗口覆盖。
