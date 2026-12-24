# ROUND19_REPORT —— 40 张全位置自动构筑与约束验证

本轮在 `experiment/circular-v2-solver` 上复用 R17 arena 回滚后端、R18 H1 搜索器与真实 ocgcore 验证引擎，完成 P0/P1 交付。

## 20 问直接回答

1. **R18 搜索器独立复核**：冻结源码/测试集后跑 21 案例（13 dev/8 holdout），H1+v2 排序 1500/15s 发现/真实引擎验证 21/21，400/5s 20/20，80/2s 3/21；默认 H1 1500/15s 21/21；raw DFS 5000/60s 0/21；无 V2 排序 0/21；engine 排序 1/21。详见 `R18_SEARCH_VALIDATION.md`。
2. **预算敏感性/算法差异**：H1 在 80→400 节点提升最大，1500 收敛到 21/21；H2/H3/H4/H5 400/5s 均 0/21；扩展 5000/60s 无新增。
3. **H1 硬编码审计**：AST 扫描 18 个搜索模块，无真实卡号/卡名常量分支（大整数为类型位掩码）；但存在人工阈值、位置偏好、线性 utility 等通用启发式，且在相同体系调过，留出集按案例序号非跨体系，泛化风险高。
4. **信息公平**：定义 A 固定顺序存在性、B 公开信息在线策略、C 确定性路线；严格视图掩蔽对手手牌/额外/里侧场卡及自己的牌序枚举；lockstep 21 案例、60 个不可见交换对，公开摘要相等 60，R18 搜索首动作变化 0、严格策略首动作变化 0；发现 R18 public_observation 会暴露对手里侧场卡 code、ordering 未拿到掩蔽 legal，且 2/60 交换对因 sm_digest 中 player_effects 列表顺序暴露牌序，严格视图已规范化后 60/60 相等；均已报告。
5. **自然随机起手基线**：真实 40 张洗牌/抽牌、LP8000、后手、对手先攻拒绝可选动作；搜索分类 win_confirmed/proven_no_win/budget/unsupported/error/mismatch/unknown，在线策略另报 TURN_CHANGED/PROMPT_LIMIT；模式 A 是固定牌序存在性，不作为在线胜率；初始 30/牌组，复用缓存扩展到 100/牌组，共 400 样本耗时 359.65s（12 workers）；A/B 的 100 成对验收见 acceptance；实测 A_user_zhanji: n=100 winRate=0.02 CI=[0.005502, 0.070013] 区间=[0.02, 1.0] B_greedy={'TURN_CHANGED': 15, 'PROMPT_LIMIT': 81, 'WIN_SELF': 4} B_belief={'NO_VOTE': 98, 'WIN_SELF': 1, 'PROMPT_LIMIT': 1} C_det_routes=1; B_user_yaosheng: n=100 winRate=0.12 CI=[0.069993, 0.198123] 区间=[0.12, 0.99] B_greedy={'TURN_CHANGED': 90, 'WIN_SELF': 10} B_belief={'NO_VOTE': 87, 'WIN_SELF': 10, 'TURN_CHANGED': 3} C_det_routes=12; C_r10_expanded: n=100 winRate=0.12 CI=[0.069993, 0.198123] 区间=[0.12, 1.0] B_greedy={'TURN_CHANGED': 83, 'WIN_SELF': 12, 'PROMPT_LIMIT': 5} B_belief={'NO_VOTE': 88, 'WIN_SELF': 12} C_det_routes=12; D_r11_candidate: n=100 winRate=0.12 CI=[0.069993, 0.198123] 区间=[0.12, 1.0] B_greedy={'TURN_CHANGED': 83, 'WIN_SELF': 12, 'PROMPT_LIMIT': 5} B_belief={'NO_VOTE': 88, 'WIN_SELF': 12} C_det_routes=12。结果见 `baseline.json/.csv/baseline_summary.json`。
6. **自动战术数据库**：21 条路线成功 21/21，19 个约束簇；恢复资源/费用/HOPT/召唤数/link/延迟/攻击顺序/伤害源/随机/对手信息，记录 operated 与 indispensable_to_order；tactic/victory 仅由 64 子集反例部分区分（D2 子集显示顺序依赖≠胜利依赖），未证明项不臆断。
7. **64 子集实验**：D1 fixed/semantic/local/full=1/2/2/4，最小 semantic={20455229,57160136,79015062,86605184}（5 张位）；D2=1/16/26/20，最小 semantic={59581480,12375297}，最小 full={59581480}；预算耗尽 D1=60、D2=44 列为 not-found-within-budget。
8. **替代件发现**：V2/provisions 特征相似度 + 真实 replay/local replan 验证，输出 2 个功能簇与 6 类关系（含 same_code/route/local-replan/unknown）。
9. **数学约束表示**：DNF（hand_min AND、deck_min 剩余卡组、extra_min、role eligible/any 组合分配、随机标记、provenance），每约束绑定 `plan.route` 可执行；NOT/互斥/共享资源冲突未作为独立原子，局限已列出。
10. **约束验证**：312 个输入（反事实移除+子集+独立尾牌交换），round1 TP=104 TN=202 FP=6 FN=0 UNKNOWN=0，accuracy=0.9808；6 个 FP 均为路线/顺序失败（非手牌失败）；跨构建 6/6 预测 True 但重放 route failure；2 轮迭代稳定，并保留一次振荡负结果。
11. **精确覆盖率**：C(40,6)=3,838,380 全枚举；union 去重 zhanji=110151 (2.869726%)，yaosheng union=3262011 vs sum=5911107；随机战术默认分离；采样 1k/10k/50k 与精确对比误差见 JSON；精确枚举时间随约束复杂度从 0.00008s(K=2) 到 0.093s(K=12)。强调覆盖率≠真实胜率。
12. **增量单卡替换**：D'=D-{a}+{b}，hand/deck 资源变化（deck_min 触发 full fallback）；zhanji error=0 speedup=0.68，yaosheng error=0 speedup=1.397，stale cache 异常=True，错误复用 diff=89406。
13. **40 张优化结果**：zhanji_cap3: 2.869726%→4.24515%; zhanji_cap2: 2.869726%→1.27856%; zhanji_cap1: 2.869726%→0.0%; yaosheng_cap3: 84.984056%→93.22386%; yaosheng_cap2: 84.984056%→60.969888%; yaosheng_cap1: 84.984056%→0.440186%。YDK：zhanji/yaosheng 的 free/cap2/singleton 共 6 个在 `r19_results/decks/`。
14. **起点与方法**：human、R10/R11（同体系）、random legal、spread、weak 多起点；单卡爬山+top-8 双卡+等价类并行精确评估；admissible 概率上界（hand_min+role union bound）+ 深度 2/预算 160 优先分支定界；无人工卡分、无固定起手数、无旧 GA/神经网络；CP-SAT 未运行（环境无 ortools），分支定界不保证全局最优。
15. **cap 与池实验**：cap3→cap2→cap1 覆盖 zhanji 4.24515→1.27856→0.0%，yaosheng 93.22386→60.969888→0.440186%；池 zhanji 73 / yaosheng 43 不同主卡，singleton 40 张不同卡均由 V2 setcode 池扩展，无随机填充。
16. **V_i(k) 表**：zhanji=24, yaosheng=17 张卡，每张卡各 k 的胜利手牌分子精确枚举，全部满足 Σ_k V_i(k)=total；见 `v_table.json`。
17. **DB 迭代与优化依赖**：约束验证 2 轮（收敛）；优化使用 refined DB 非随机战术；子集实验显示当前约束存在过强/过弱边缘，优化结果依赖该 DB，已在报告标注。
18. **冻结独立验收**：manifest 冻结 6 个 YDK+DB+优化结果，成对随机起手 100 个/牌组，预算 400/5.0s；zhanji/base=0/100(CI [0.0, 0.036995])；zhanji/free=0/100(CI [0.0, 0.036995])；zhanji/cap2=0/100(CI [0.0, 0.036995])；zhanji/singleton=0/100(CI [0.0, 0.036995])；zhanji/free_minus_base: Δ=0.0 CI=[-0.036995, 0.036995]；zhanji/cap2_minus_base: Δ=0.0 CI=[-0.036995, 0.036995]；zhanji/singleton_minus_base: Δ=0.0 CI=[-0.036995, 0.036995]；yaosheng/base=8/100(CI [0.041093, 0.149983])；yaosheng/free=17/100(CI [0.108935, 0.255482])；yaosheng/cap2=16/100(CI [0.100952, 0.244204])；yaosheng/singleton=4/100(CI [0.015663, 0.098372])；yaosheng/free_minus_base: Δ=0.09 CI=[-0.002879, 0.18392]；yaosheng/cap2_minus_base: Δ=0.08 CI=[-0.011566, 0.172758]；yaosheng/singleton_minus_base: Δ=-0.04 CI=[-0.114094, 0.03015]；80/2s 预算敏感性见 JSON；优化器未用验收种子。
19. **真实合法干扰**：灰流丽在手牌中合法连锁后路线分叉，固定路线失败；分叉点重规划 120/400/1200 均预算耗尽；Pareto 表给出预算-结果权衡，无人工干扰权重。
20. **工程/负结果**：模块 `experiments/circular_v2/r19/`，CLI `python -m experiments.circular_v2.r19.run_r19` 含 discover_tactics/extract_constraints/optimize_deck/validate_deck；231 旧测试 + 12 类新测试；保留负结果：增量对 zhanji 更慢、随机起手搜索几乎全预算耗尽、约束覆盖有 FP route failure、灰流丽干扰下未证明可赢、H1 泛化未跨体系。

## 交付文件

- `ROUND19_REPORT.md`、`R18_SEARCH_VALIDATION.md`、`TACTIC_CONSTRAINT_REPORT.md`、`DECK_OPTIMIZATION_REPORT.md`
- `r19_results/` 下全部 JSON/CSV、`decks/*.ydk`、`acceptance_frozen_manifest.json`
- 代码 `experiments/circular_v2/r19/` 与测试 `experiments/circular_v2/tests/test_r19.py`

