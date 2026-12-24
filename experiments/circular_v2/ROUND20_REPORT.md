# ROUND20 报告：战术数据库可信度、跨卡组转移、主动发现与评估修正

## 顶部 20 问

1. **R19 冻结清单是否可复现？** manifest all_ok=True, 缺失=[]。
2. **R19 策略数、路线、验证输入、手牌与预算审计结论？** tactics=21, unique_routes=21, clusters=19, validation=312 行/299 唯一; cluster_id 非确定性=True; 提取受影响=2; 预算最大扩展=74 (<400，5s 绑定)。
3. **V_i(k) 在 R19 中实际测量什么？** R19 v_table 的 V_i(k)/total 是固定卡组胜手条件分布；不是 max_{D in F(i,k)} P(D)。R20 在 v_contribution.json 定义局部可行域最大并注明非全局证明。
4. **98.08% 约束验证准确率衡量什么？FP/TN 真相？** 衡量 DNF 静态条件与历史路线 semantic replay 的一致率；6 个 FP 重建后均为胜手（计划 T1 6/6 胜，H1 3/6 胜）；子集 TN 中至少 6 个可完整重规划获胜；13 行重复输入。
5. **修正提取后静态覆盖率如何变化？** - yaosheng:base: 旧DB静态=81.85%, 修正静态=23.67%, R19胜=8, 审计胜=24 (命中胜=20, 未命中胜=4), 确认无胜=2, 未定=74, 分类={'D': 20, 'H': 4, 'I': 2, 'J': 74}
- yaosheng:free: 旧DB静态=91.56%, 修正静态=26.72%, R19胜=17, 审计胜=43 (命中胜=33, 未命中胜=10), 确认无胜=0, 未定=57, 分类={'B': 2, 'D': 31, 'H': 10, 'J': 57}
- zhanji:base: 旧DB静态=2.87%, 修正静态=2.87%, R19胜=0, 审计胜=2 (命中胜=1, 未命中胜=1), 确认无胜=0, 未定=98, 分类={'D': 1, 'H': 1, 'J': 98}
- zhanji:free: 旧DB静态=4.25%, 修正静态=4.25%, R19胜=0, 审计胜=3 (命中胜=3, 未命中胜=0), 确认无胜=0, 未定=97, 分类={'D': 3, 'J': 97}
- yaosheng:cap2: 旧DB静态=58.00%, 修正静态=15.97%, R19胜=16, 审计胜=24 (命中胜=17, 未命中胜=7), 确认无胜=2, 未定=74, 分类={'D': 17, 'H': 7, 'I': 2, 'J': 74}
- yaosheng:singleton: 旧DB静态=1.65%, 修正静态=1.65%, R19胜=4, 审计胜=7 (命中胜=2, 未命中胜=5), 确认无胜=4, 未定=89, 分类={'D': 2, 'H': 5, 'I': 4, 'J': 89}
- zhanji:cap2: 旧DB静态=1.28%, 修正静态=1.28%, R19胜=0, 审计胜=0 (命中胜=0, 未命中胜=0), 确认无胜=0, 未定=100, 分类={'J': 100}
- zhanji:singleton: 旧DB静态=0.00%, 修正静态=0.00%, R19胜=0, 审计胜=0 (命中胜=0, 未命中胜=0), 确认无胜=0, 未定=100, 分类={'J': 100}
6. **每样本配对审计 A-M 分布与关键比例？** 总体 n=800, 分类={'B': 2, 'D': 74, 'H': 27, 'I': 8, 'J': 689}, 分解={'B_matched_semantic_win': 2, 'D_matched_other_route_win': 74, 'H_unmatched_search_win': 27, 'I_unmatched_proven_no_win': 8, 'J_unmatched_unresolved': 689}
- constraint_hit: 76/800 = 9.50% (95% CI 7.7%-11.7%)
- win_confirmed: 103/800 = 12.88% (95% CI 10.7%-15.4%)
- direct_over_matched: 0/76 = 0.00% (95% CI 0.0%-4.8%)
- semantic_over_matched: 2/76 = 2.63% (95% CI 0.7%-9.1%)
- local_over_matched: 0/76 = 0.00% (95% CI 0.0%-4.8%)
- plan_over_matched: 76/76 = 100.00% (95% CI 95.2%-100.0%)
- search_over_unmatched: 27/724 = 3.73% (95% CI 2.6%-5.4%)
- confirmed_constraint_error: 0/76 = 0.00% (95% CI 0.0%-4.8%)
- confirmed_miss: 27/724 = 3.73% (95% CI 2.6%-5.4%)
- undetermined: 689/800 = 86.12% (95% CI 83.6%-88.3%)
- proven_no_win: 8/800 = 1.00% (95% CI 0.5%-2.0%)
分变体：
- yaosheng:base: n=100, 修正命中=20, R19命中=83, 胜=24, 计划胜/命中=20/20, 直接=0, 语义=0, 局部=0, 分类={'D': 20, 'H': 4, 'I': 2, 'J': 74}
- yaosheng:free: n=100, 修正命中=33, R19命中=94, 胜=43, 计划胜/命中=33/33, 直接=0, 语义=2, 局部=0, 分类={'B': 2, 'D': 31, 'H': 10, 'J': 57}
- zhanji:base: n=100, 修正命中=1, R19命中=1, 胜=2, 计划胜/命中=1/1, 直接=0, 语义=0, 局部=0, 分类={'D': 1, 'H': 1, 'J': 98}
- zhanji:free: n=100, 修正命中=3, R19命中=3, 胜=3, 计划胜/命中=3/3, 直接=0, 语义=0, 局部=0, 分类={'D': 3, 'J': 97}
- yaosheng:cap2: n=100, 修正命中=17, R19命中=60, 胜=24, 计划胜/命中=17/17, 直接=0, 语义=0, 局部=0, 分类={'D': 17, 'H': 7, 'I': 2, 'J': 74}
- yaosheng:singleton: n=100, 修正命中=2, R19命中=2, 胜=7, 计划胜/命中=2/2, 直接=0, 语义=0, 局部=0, 分类={'D': 2, 'H': 5, 'I': 4, 'J': 89}
- zhanji:cap2: n=100, 修正命中=0, R19命中=0, 胜=0, 计划胜/命中=0/0, 直接=0, 语义=0, 局部=0, 分类={'J': 100}
- zhanji:singleton: n=100, 修正命中=0, R19命中=0, 胜=0, 计划胜/命中=0/0, 直接=0, 语义=0, 局部=0, 分类={'J': 100}
7. **约束命中样本是否真能赢？P_static vs P_found 差距如何分解？** 命中=76/800, 确认胜=103/800; 命中胜=76, 未命中胜=27; 确认约束错误=0; 分解={'B_matched_semantic_win': 2, 'D_matched_other_route_win': 74, 'H_unmatched_search_win': 27, 'I_unmatched_proven_no_win': 8, 'J_unmatched_unresolved': 689}。
8. **6 个跨构筑失败案例的根因与修复？** raw_fail=6/6, 与 R19 吻合=6/6; root_T1/T2/T3=6/6/6; 实例重映射=6/6; owner={'viewer_plan': 4, 'opponent_prefix': 2}; 无卡号特判。
9. **参数化战术表示包含什么？** 21 个 plans；op 含 op_id/route_index/prompt/type/refs(var/role/hand_min_required)/effect/place/position/preconditions/zone/expected_events/produces_codes/allowed_interrupt/provenance，plan 含 variables/milestones/plan_sha256/route_digest；prompt_hash 置空，不固化手牌/卡组/合法项/连锁索引/对象地址。
10. **execute_tactic 与局部修复预算结果？** repair budgets={"10": {"budget": 10, "time_limit": 0.5, "n": 6, "repair_attempted": 3, "wins_via_repair": 0, "any_win": 3, "verified_ok": 3, "mean_repair_sec": 0.26, "statuses": {"WIN_CONFIRMED": 3, "DIVERGED": 3}}, "30": {"budget": 30, "time_limit": 1.0, "n": 6, "repair_attempted": 3, "wins_via_repair": 0, "any_win": 3, "verified_ok": 3, "mean_repair_sec": 0.527, "statuses": {"WIN_CONFIRMED": 3, "DIVERGED": 3}}, "100": {"budget": 100, "time_limit": 2.0, "n": 6, "repair_attempted": 3, "wins_via_repair": 0, "any_win": 3, "verified_ok": 3, "mean_repair_sec": 1.051, "statuses": {"WIN_CONFIRMED": 3, "DIVERGED": 3}}, "400": {"budget": 400, "time_limit": 5.0, "n": 6, "repair_attempted": 3, "wins_via_repair": 0, "any_win": 3, "verified_ok": 3, "mean_repair_sec": 2.511, "statuses": {"WIN_CONFIRMED": 3, "DIVERGED": 3}}, "1500": {"budget": 1500, "time_limit": 15.0, "n": 6, "repair_attempted": 3, "wins_via_repair": 0, "any_win": 3, "verified_ok": 3, "mean_repair_sec": 7.511, "statuses": {"WIN_CONFIRMED": 3, "DIVERGED": 3}}}; R17 arena save/restore/pop，T2/T3 替代实例/角色、重排、跳过，修复为最深前缀 H1；审计中 2 个配对 REPAIR 均验证胜。
11. **分层证据与概率量定义、toy 验证？** evidence 状态={'verified_transfer': 8, 'verified_instance': 3, 'proven_domain': 2, 'empirical_generalization': 6, 'verified_substitution': 2}，无综合分数；toy union_ok=True, p_static=0.785714, policy={'n': 28, 'wins': 21, 'rate': 0.75, 'mean_attempts': 2.1071, 'order': ['T1', 'T2', 'T3']}, fp=1, fn=1; 四种 P 分开报告。
12. **主动战术发现策略、新战术与独立覆盖？** pool={'B': 224, 'A': 76}; 策略=[('uniform', 9, 9), ('opening_prob', 8, 8), ('uncovered_mass', 6, 6), ('uncertainty', 10, 10), ('new_cards_roles', 9, 9), ('structural_diversity', 9, 9), ('deck_eval_impact', 7, 7)]; 唯一种子=35, 提取=15, 保留={'extracted': 15, 'kept': 7, 'dropped_zero_contribution_or_duplicate': 8, 'rule': 'drop tactics whose hand_min already matched by DB and with zero new pool hands; drop duplicate signatures'}, 覆盖={'fixed_static_percent_pool': 26.724191, 'with_new_static_percent_pool': 30.058202, 'pool_hands_matched_fixed': 73, 'pool_hands_matched_with_new': 90, 'independent_new_pool_hands': 17, 'acceptance_yaosheng_free_matched_fixed': 33, 'acceptance_yaosheng_free_matched_with_new': 36}。
13. **zhanji 0/100 诊断？** {'r19_wins_all_variants': 0, 'audit_wins_all_variants': 5, 'matched_samples': 4, 'matched_wins': 4, 'unmatched_wins': 1, 'note': 'zhanji R19 0/100 came from the old DB matching almost no zhanji hands (r19_matched tiny) and H1 400/5s finding none; corrected DB matches few hands but plan T1 wins them; unmatched zhanji hands remain unresolved at 400/5s'}; 修正后 base/free 少量命中由计划胜，cap2/singleton 仍 0。
14. **yaosheng 93.22%/17%、60.97%/16%、0.44%/4% 与 singleton 诊断？** - yaosheng:base: 旧DB静态=81.85%, 修正静态=23.67%, R19胜=8, 审计胜=24 (命中胜=20, 未命中胜=4), 确认无胜=2, 未定=74, 分类={'D': 20, 'H': 4, 'I': 2, 'J': 74}
- yaosheng:free: 旧DB静态=91.56%, 修正静态=26.72%, R19胜=17, 审计胜=43 (命中胜=33, 未命中胜=10), 确认无胜=0, 未定=57, 分类={'B': 2, 'D': 31, 'H': 10, 'J': 57}
- zhanji:base: 旧DB静态=2.87%, 修正静态=2.87%, R19胜=0, 审计胜=2 (命中胜=1, 未命中胜=1), 确认无胜=0, 未定=98, 分类={'D': 1, 'H': 1, 'J': 98}
- zhanji:free: 旧DB静态=4.25%, 修正静态=4.25%, R19胜=0, 审计胜=3 (命中胜=3, 未命中胜=0), 确认无胜=0, 未定=97, 分类={'D': 3, 'J': 97}
- yaosheng:cap2: 旧DB静态=58.00%, 修正静态=15.97%, R19胜=16, 审计胜=24 (命中胜=17, 未命中胜=7), 确认无胜=2, 未定=74, 分类={'D': 17, 'H': 7, 'I': 2, 'J': 74}
- yaosheng:singleton: 旧DB静态=1.65%, 修正静态=1.65%, R19胜=4, 审计胜=7 (命中胜=2, 未命中胜=5), 确认无胜=4, 未定=89, 分类={'D': 2, 'H': 5, 'I': 4, 'J': 89}
- zhanji:cap2: 旧DB静态=1.28%, 修正静态=1.28%, R19胜=0, 审计胜=0 (命中胜=0, 未命中胜=0), 确认无胜=0, 未定=100, 分类={'J': 100}
- zhanji:singleton: 旧DB静态=0.00%, 修正静态=0.00%, R19胜=0, 审计胜=0 (命中胜=0, 未命中胜=0), 确认无胜=0, 未定=100, 分类={'J': 100}
 singleton={'r19_win_seeds': [5005, 5032, 5033, 5074], 'r19_proven_no_win_seeds': [5001, 5036, 5054, 5097], 'matched_seeds': [5020, 5055], 'matched_details': [{'seed': 5020, 'hand': [56897896, 9742784, 25661743, 59581480, 71971554, 20932152], 'tactics': ['T_8767380d4f0f8f9f'], 'wins': ['F_plan:T_8767380d4f0f8f9f'], 'taxonomy': 'D'}, {'seed': 5055, 'hand': [40348946, 97268402, 59581480, 9742784, 94145021, 10266279], 'tactics': ['T_8767380d4f0f8f9f'], 'wins': ['F_plan:T_8767380d4f0f8f9f'], 'taxonomy': 'D'}], 'unmatched_win_details': [{'seed': 5002, 'hand': [62125438, 83295594, 64491754, 60283232, 87126721, 70488851], 'wins': ['G_higher_budget:5000']}, {'seed': 5005, 'hand': [25652655, 9742784, 56651978, 48421595, 24092792, 60283232], 'wins': ['B_search']}, {'seed': 5032, 'hand': [20932152, 25661743, 94145021, 59581480, 67270095, 36643046], 'wins': ['B_search']}, {'seed': 5033, 'hand': [50590801, 59581480, 59438930, 57458399, 25652655, 70488851], 'wins': ['B_search']}, {'seed': 5074, 'hand': [97268402, 52840598, 64491754, 9742784, 15310033, 24092792], 'wins': ['B_search']}]}
15. **三轮 DB↔卡组优化与 A-E 控制结果？** 总耗时=172.64s, 最终DB=experiments\circular_v2\r20_results\db_snapshots\db_final.json, sha=c45d506ccfcc96b5ae284a583d40bdf4f5f9f3ad1e400425352cf57e3df002c6
- 第1轮: db_start=5eedba07d4db, db_end=c45d506ccfcc, 新增=['T_disc_23521033100089c5', 'T_disc_203a37b67cf93fe3', 'T_disc_a2dd153c0d8ed8ae', 'T_disc_967eac6c027a9cae', 'T_disc_271019ef8242a553', 'T_disc_11ad6409a3496e04', 'T_disc_34a0368bf60915f3', 'T_iter_88cfa0e885b57c96'], 反例=2, 新战术=['T_iter_88cfa0e885b57c96'], 优化={'yaosheng_cap1': 0.44, 'yaosheng_cap2': 12.93, 'yaosheng_cap3': 28.91, 'zhanji_cap1': 0.0, 'zhanji_cap2': 1.28, 'zhanji_cap3': 4.34}, 耗时=42.82s
   yaosheng 控制: A=23.82%, B=28.29%, C=34.96%, D=27.96%, E=93.41%; C实测={'n': 12, 'matched': 6, 'plan_win': 6, 'search_win_unmatched': 1, 'any_win': 7, 'proven_no_win': 0}
   zhanji 控制: A=2.87%, B=4.25%, C=4.34%, D=0.17%, E=4.34%; C实测={'n': 12, 'matched': 1, 'plan_win': 0, 'search_win_unmatched': 0, 'any_win': 0, 'proven_no_win': 0}
- 第2轮: db_start=c45d506ccfcc, db_end=c45d506ccfcc, 新增=[], 反例=1, 新战术=[], 优化={'yaosheng_cap1': 0.88, 'yaosheng_cap2': 15.73, 'yaosheng_cap3': 36.55, 'zhanji_cap1': 0.0, 'zhanji_cap2': 1.28, 'zhanji_cap3': 4.37}, 耗时=64.52s
   yaosheng 控制: A=23.82%, B=28.29%, C=36.55%, D=30.37%, E=93.04%; C实测={'n': 12, 'matched': 6, 'plan_win': 6, 'search_win_unmatched': 0, 'any_win': 6, 'proven_no_win': 0}
   zhanji 控制: A=2.87%, B=4.25%, C=4.37%, D=0.18%, E=4.37%; C实测={'n': 12, 'matched': 1, 'plan_win': 1, 'search_win_unmatched': 0, 'any_win': 1, 'proven_no_win': 0}
- 第3轮: db_start=c45d506ccfcc, db_end=c45d506ccfcc, 新增=[], 反例=3, 新战术=[], 优化={'yaosheng_cap1': 0.88, 'yaosheng_cap2': 15.73, 'yaosheng_cap3': 37.12, 'zhanji_cap1': 0.0, 'zhanji_cap2': 1.28, 'zhanji_cap3': 4.38}, 耗时=64.95s
   yaosheng 控制: A=23.82%, B=28.29%, C=37.12%, D=30.94%, E=91.74%; C实测={'n': 12, 'matched': 5, 'plan_win': 5, 'search_win_unmatched': 0, 'any_win': 5, 'proven_no_win': 0}
   zhanji 控制: A=2.87%, B=4.25%, C=4.38%, D=0.18%, E=4.38%; C实测={'n': 12, 'matched': 1, 'plan_win': 0, 'search_win_unmatched': 0, 'any_win': 0, 'proven_no_win': 0}
16. **真实 V(i,k) 代表卡结果、Δ1/Δ2/Δ3 与中文解释？** 代表卡=[(59581480, '耀圣之波诗 狄娜', 3, 28.91, 0.125, 0.25, -0.02, -16.39, 12.5), (97268402, '效果遮蒙者', 3, 28.91, 0.125, 0.25, -0.02, -16.39, 12.5), (42141493, '欢聚友伴·茸茸长尾山雀', 3, 28.91, 0.125, 0.25, -0.02, -16.39, 12.5), (23434538, '增殖的G', 3, 29.26, 0.125, 0.25, -0.02, -16.74, 12.5), (12375297, '耀圣诗之狱神精', 3, 28.91, 0.125, 0.25, -0.02, -16.39, 12.5), (9742784, '喷气同调士', 3, 30.25, 0.125, 0.25, -0.02, -17.73, 12.5)]; 中文解释见 v_contribution.json explanation_zh；N=8 小样本且局部可行域。
17. **独立冻结验收（新种子）结果？** 总样本=1000, 配对=['r20_free_vs_r19_free_yaosheng', 'r20_free_vs_human_yaosheng', 'r19_free_vs_human_yaosheng', 'r20_cap2_vs_r19_cap2_yaosheng', 'r20_cap2_vs_human_yaosheng', 'r19_cap2_vs_human_yaosheng']...
种子说明=all variants share the same fresh seed block from 6001; cap2/singleton use the first 50 for pairing；初版 cap2/singleton 用 6101-6150 与 human 不配对，已废弃并以 6001-6050 重跑，本表只引用配对版本。
- human_yaosheng: 23/100 = 23.00% (95%CI 15.8%-32.2%) 静态=23.67% 校准差=-0.67pp 分类={'budget_exhausted': 77, 'win_confirmed': 23}
- r19_free_yaosheng: 25/100 = 25.00% (95%CI 17.5%-34.3%) 静态=26.72% 校准差=-1.72pp 分类={'win_confirmed': 25, 'budget_exhausted': 74, 'proven_no_win': 1}
- r20_free_yaosheng: 14/100 = 14.00% (95%CI 8.5%-22.1%) 静态=39.97% 校准差=-25.97pp 分类={'budget_exhausted': 86, 'win_confirmed': 14}
- r19_cap2_yaosheng: 12/50 = 24.00% (95%CI 14.3%-37.4%) 静态=15.97% 校准差=+8.03pp 分类={'budget_exhausted': 38, 'win_confirmed': 12}
- r20_cap2_yaosheng: 9/50 = 18.00% (95%CI 9.8%-30.8%) 静态=19.26% 校准差=-1.26pp 分类={'budget_exhausted': 40, 'win_confirmed': 9, 'proven_no_win': 1}
- r19_singleton_yaosheng: 4/50 = 8.00% (95%CI 3.2%-18.8%) 静态=1.65% 校准差=+6.35pp 分类={'budget_exhausted': 45, 'win_confirmed': 4, 'proven_no_win': 1}
- r20_singleton_yaosheng: 4/50 = 8.00% (95%CI 3.2%-18.8%) 静态=2.26% 校准差=+5.74pp 分类={'budget_exhausted': 45, 'win_confirmed': 4, 'proven_no_win': 1}
- human_zhanji: 0/100 = 0.00% (95%CI 0.0%-3.7%) 静态=2.87% 校准差=-2.87pp 分类={'budget_exhausted': 100}
- r19_free_zhanji: 0/100 = 0.00% (95%CI 0.0%-3.7%) 静态=4.25% 校准差=-4.25pp 分类={'budget_exhausted': 100}
- r20_free_zhanji: 0/100 = 0.00% (95%CI 0.0%-3.7%) 静态=4.38% 校准差=-4.38pp 分类={'budget_exhausted': 100}
- r19_cap2_zhanji: 0/50 = 0.00% (95%CI 0.0%-7.1%) 静态=1.28% 校准差=-1.28pp 分类={'budget_exhausted': 50}
- r20_cap2_zhanji: 0/50 = 0.00% (95%CI 0.0%-7.1%) 静态=1.28% 校准差=-1.28pp 分类={'budget_exhausted': 50}
- r19_singleton_zhanji: 0/50 = 0.00% (95%CI 0.0%-7.1%) 静态=0.00% 校准差=+0.00pp 分类={'budget_exhausted': 50}
- r20_singleton_zhanji: 0/50 = 0.00% (95%CI 0.0%-7.1%) 静态=0.00% 校准差=+0.00pp 分类={'budget_exhausted': 50}
- 配对 r20_free_vs_r19_free_yaosheng: n=100, a=14, b=25, 差={'delta': -0.11, 'ci': [-0.217952, 0.00036], 'n': 100, 'a_only': 7, 'b_only': 18}, McNemar p=0.04329
- 配对 r20_free_vs_human_yaosheng: n=100, a=14, b=23, 差={'delta': -0.09, 'ci': [-0.196662, 0.018368], 'n': 100, 'a_only': 13, 'b_only': 22}, McNemar p=0.1755
- 配对 r19_free_vs_human_yaosheng: n=100, a=25, b=23, 差={'delta': 0.02, 'ci': [-0.09806, 0.137386], 'n': 100, 'a_only': 15, 'b_only': 13}, McNemar p=0.8506
- 配对 r20_cap2_vs_r19_cap2_yaosheng: n=50, a=9, b=12, 差={'delta': -0.06, 'ci': [-0.217365, 0.100589], 'n': 50, 'a_only': 2, 'b_only': 5}, McNemar p=0.4531
- 配对 r20_cap2_vs_human_yaosheng: n=50, a=9, b=10, 差={'delta': -0.02, 'ci': [-0.174177, 0.135055], 'n': 50, 'a_only': 6, 'b_only': 7}, McNemar p=1
- 配对 r19_cap2_vs_human_yaosheng: n=50, a=12, b=10, 差={'delta': 0.04, 'ci': [-0.122517, 0.200181], 'n': 50, 'a_only': 9, 'b_only': 7}, McNemar p=0.8036
- 配对 r20_singleton_vs_r19_singleton_yaosheng: n=50, a=4, b=4, 差={'delta': 0.0, 'ci': [-0.118722, 0.118722], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_singleton_vs_human_yaosheng: n=50, a=4, b=10, 差={'delta': -0.12, 'ci': [-0.259086, 0.019337], 'n': 50, 'a_only': 3, 'b_only': 9}, McNemar p=0.146
- 配对 r19_singleton_vs_human_yaosheng: n=50, a=4, b=10, 差={'delta': -0.12, 'ci': [-0.259086, 0.019337], 'n': 50, 'a_only': 3, 'b_only': 9}, McNemar p=0.146
- 配对 r20_free_vs_r19_free_zhanji: n=100, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.036995, 0.036995], 'n': 100, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_free_vs_human_zhanji: n=100, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.036995, 0.036995], 'n': 100, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r19_free_vs_human_zhanji: n=100, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.036995, 0.036995], 'n': 100, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_cap2_vs_r19_cap2_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_cap2_vs_human_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r19_cap2_vs_human_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_singleton_vs_r19_singleton_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_singleton_vs_human_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r19_singleton_vs_human_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
排名一致性={'yaosheng_free': {'keys': ['human_yaosheng', 'r19_free_yaosheng', 'r20_free_yaosheng'], 'static': [23.670559, 26.724191, 39.9703], 'empirical': [23.0, 25.0, 14.000000000000002], 'spearman': -0.5}, 'yaosheng_cap2': {'keys': ['human_yaosheng', 'r19_cap2_yaosheng', 'r20_cap2_yaosheng'], 'static': [23.670559, 15.970852, 19.264351], 'empirical': [23.0, 24.0, 18.0], 'spearman': -0.5}, 'yaosheng_singleton': {'keys': ['human_yaosheng', 'r19_singleton_yaosheng', 'r20_singleton_yaosheng'], 'static': [23.670559, 1.650097, 2.255561], 'empirical': [23.0, 8.0, 8.0], 'spearman': 0.866}, 'zhanji_free': {'keys': ['human_zhanji', 'r19_free_zhanji', 'r20_free_zhanji'], 'static': [2.869726, 4.24515, 4.3788], 'empirical': [0.0, 0.0, 0.0], 'spearman': None}, 'zhanji_cap2': {'keys': ['human_zhanji', 'r19_cap2_zhanji', 'r20_cap2_zhanji'], 'static': [2.869726, 1.27856, 1.27856], 'empirical': [0.0, 0.0, 0.0], 'spearman': None}, 'zhanji_singleton': {'keys': ['human_zhanji', 'r19_singleton_zhanji', 'r20_singleton_zhanji'], 'static': [2.869726, 0.0, 0.0], 'empirical': [0.0, 0.0, 0.0], 'spearman': None}}
预算敏感={'human_yaosheng': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}, 'r19_free_yaosheng': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}, 'r20_free_yaosheng': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}, 'human_zhanji': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}, 'r19_free_zhanji': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}, 'r20_free_zhanji': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}}
18. **干扰验证结果？** {"n_scenarios": 7, "n_triggered": 4, "triggered_scenarios": ["ash_blossom", "effect_veiler", "ghost_belle_grave", "infinite_impermanence"], "not_triggered_scenarios": ["called_by_grave_banish", "raigeki_destruction", "solemn_judgment_negate_summon"], "fixed_route_wins": 3, "parametric_wins": 3, "parametric_repair_wins": 4, "repair_only_wins": 1, "full_search_wins_optimistic": 7, "note": "full search uses H1 400/5s whose opponent policy is decline and does not activate injected interference; it is an optimistic passive-opponent baseline. Parametric repair searches from the post-interference deepest prefix."}
无干扰基线={fixed_route:win=True, parametric:win=True, full_search:win=True}
- ash_blossom(灰流丽): 触发=1, 固定=False, 参数=False, 参数+修复=False/False, 全搜索(乐观)=True
- called_by_grave_banish(墓穴的指名者): 触发=0, 固定=True, 参数=True, 参数+修复=True/None, 全搜索(乐观)=True
- effect_veiler(效果遮蒙者): 触发=1, 固定=False, 参数=False, 参数+修复=False/False, 全搜索(乐观)=True
- ghost_belle_grave(屋敷童): 触发=1, 固定=False, 参数=False, 参数+修复=False/True, 全搜索(乐观)=True
- infinite_impermanence(无限泡影): 触发=1, 固定=False, 参数=False, 参数+修复=False/False, 全搜索(乐观)=True
- raigeki_destruction(雷击): 触发=0, 固定=True, 参数=True, 参数+修复=True/None, 全搜索(乐观)=True
- solemn_judgment_negate_summon(神之宣告): 触发=0, 固定=True, 参数=True, 参数+修复=True/None, 全搜索(乐观)=True
19. **工程、CLI、缓存、测试？** experiments/circular_v2/r20/ + r20_results/；统一 CLI run_r20.py 支持全部子命令；audit cache_hits=400, misses=400; metrics={"deck": "D:\\others\\yuginu\\build\\circular-v2-solver\\experiments\\circular_v2\\r19_results\\decks\\yaosheng_r19_free.ydk", "seed": 5008, "tactic": "T_63a98ad8dbf15f48", "plan_run_sec": 0.208, "plan_ok": true, "plan_status": "WIN_CONFIRMED", "rss_before_mb": 19.8, "rss_after_mb": 76.7, "cache_bytes": 4774054, "cache_mb": 4.8, "workers_default": 14, "note": "RSS measured in a single worker after loading corpus/DB/plans"}; 测试 test_r20_core.py/test_r20_audit.py。
20. **剩余问题与未证实边界？** 未定样本多（预算不足不等于无胜）；迭代反例未自动修正；新战术部分转移失败；灰流丽/遮蒙者/泡影/屋敷童触发，局部修复仅救回屋敷童；神之宣告/雷击/墓穴指名者手牌不合法未触发；full_search 为被动对手乐观基线；V(i,k) 局部域、经验 P=N=8；旧 R19 数据未回滚，保留失败与未解释项。

## 总体审计与关键实验

### 配对审计明细
总体 n=800, 分类={'B': 2, 'D': 74, 'H': 27, 'I': 8, 'J': 689}, 分解={'B_matched_semantic_win': 2, 'D_matched_other_route_win': 74, 'H_unmatched_search_win': 27, 'I_unmatched_proven_no_win': 8, 'J_unmatched_unresolved': 689}
- constraint_hit: 76/800 = 9.50% (95% CI 7.7%-11.7%)
- win_confirmed: 103/800 = 12.88% (95% CI 10.7%-15.4%)
- direct_over_matched: 0/76 = 0.00% (95% CI 0.0%-4.8%)
- semantic_over_matched: 2/76 = 2.63% (95% CI 0.7%-9.1%)
- local_over_matched: 0/76 = 0.00% (95% CI 0.0%-4.8%)
- plan_over_matched: 76/76 = 100.00% (95% CI 95.2%-100.0%)
- search_over_unmatched: 27/724 = 3.73% (95% CI 2.6%-5.4%)
- confirmed_constraint_error: 0/76 = 0.00% (95% CI 0.0%-4.8%)
- confirmed_miss: 27/724 = 3.73% (95% CI 2.6%-5.4%)
- undetermined: 689/800 = 86.12% (95% CI 83.6%-88.3%)
- proven_no_win: 8/800 = 1.00% (95% CI 0.5%-2.0%)
分变体：
- yaosheng:base: n=100, 修正命中=20, R19命中=83, 胜=24, 计划胜/命中=20/20, 直接=0, 语义=0, 局部=0, 分类={'D': 20, 'H': 4, 'I': 2, 'J': 74}
- yaosheng:free: n=100, 修正命中=33, R19命中=94, 胜=43, 计划胜/命中=33/33, 直接=0, 语义=2, 局部=0, 分类={'B': 2, 'D': 31, 'H': 10, 'J': 57}
- zhanji:base: n=100, 修正命中=1, R19命中=1, 胜=2, 计划胜/命中=1/1, 直接=0, 语义=0, 局部=0, 分类={'D': 1, 'H': 1, 'J': 98}
- zhanji:free: n=100, 修正命中=3, R19命中=3, 胜=3, 计划胜/命中=3/3, 直接=0, 语义=0, 局部=0, 分类={'D': 3, 'J': 97}
- yaosheng:cap2: n=100, 修正命中=17, R19命中=60, 胜=24, 计划胜/命中=17/17, 直接=0, 语义=0, 局部=0, 分类={'D': 17, 'H': 7, 'I': 2, 'J': 74}
- yaosheng:singleton: n=100, 修正命中=2, R19命中=2, 胜=7, 计划胜/命中=2/2, 直接=0, 语义=0, 局部=0, 分类={'D': 2, 'H': 5, 'I': 4, 'J': 89}
- zhanji:cap2: n=100, 修正命中=0, R19命中=0, 胜=0, 计划胜/命中=0/0, 直接=0, 语义=0, 局部=0, 分类={'J': 100}
- zhanji:singleton: n=100, 修正命中=0, R19命中=0, 胜=0, 计划胜/命中=0/0, 直接=0, 语义=0, 局部=0, 分类={'J': 100}

### 诊断
- yaosheng:base: 旧DB静态=81.85%, 修正静态=23.67%, R19胜=8, 审计胜=24 (命中胜=20, 未命中胜=4), 确认无胜=2, 未定=74, 分类={'D': 20, 'H': 4, 'I': 2, 'J': 74}
- yaosheng:free: 旧DB静态=91.56%, 修正静态=26.72%, R19胜=17, 审计胜=43 (命中胜=33, 未命中胜=10), 确认无胜=0, 未定=57, 分类={'B': 2, 'D': 31, 'H': 10, 'J': 57}
- zhanji:base: 旧DB静态=2.87%, 修正静态=2.87%, R19胜=0, 审计胜=2 (命中胜=1, 未命中胜=1), 确认无胜=0, 未定=98, 分类={'D': 1, 'H': 1, 'J': 98}
- zhanji:free: 旧DB静态=4.25%, 修正静态=4.25%, R19胜=0, 审计胜=3 (命中胜=3, 未命中胜=0), 确认无胜=0, 未定=97, 分类={'D': 3, 'J': 97}
- yaosheng:cap2: 旧DB静态=58.00%, 修正静态=15.97%, R19胜=16, 审计胜=24 (命中胜=17, 未命中胜=7), 确认无胜=2, 未定=74, 分类={'D': 17, 'H': 7, 'I': 2, 'J': 74}
- yaosheng:singleton: 旧DB静态=1.65%, 修正静态=1.65%, R19胜=4, 审计胜=7 (命中胜=2, 未命中胜=5), 确认无胜=4, 未定=89, 分类={'D': 2, 'H': 5, 'I': 4, 'J': 89}
- zhanji:cap2: 旧DB静态=1.28%, 修正静态=1.28%, R19胜=0, 审计胜=0 (命中胜=0, 未命中胜=0), 确认无胜=0, 未定=100, 分类={'J': 100}
- zhanji:singleton: 旧DB静态=0.00%, 修正静态=0.00%, R19胜=0, 审计胜=0 (命中胜=0, 未命中胜=0), 确认无胜=0, 未定=100, 分类={'J': 100}

### 跨构筑
{"n": 6, "raw_fail": 6, "raw_matches_r19": 6, "divergence_owner": {"viewer_plan": 4, "opponent_prefix": 2}, "root_T1_win": 6, "root_T2_win": 6, "root_T3_win": 6, "duel_start_T1_win": 0, "instance_remap_win": 6, "local_120_win": 0, "local_400_win": 0, "full_400_win": 0, "elapsed_sec": 69.92}

### 发现
{"coverage": {"fixed_static_percent_pool": 26.724191, "with_new_static_percent_pool": 30.058202, "pool_hands_matched_fixed": 73, "pool_hands_matched_with_new": 90, "independent_new_pool_hands": 17, "acceptance_yaosheng_free_matched_fixed": 33, "acceptance_yaosheng_free_matched_with_new": 36}, "compression": {"extracted": 15, "kept": 7, "dropped_zero_contribution_or_duplicate": 8, "rule": "drop tactics whose hand_min already matched by DB and with zero new pool hands; drop duplicate signatures"}, "search_results": {"n": 35, "wins": 15, "proven_no_lethal": 1, "elapsed": 155.423}}

### 迭代
总耗时=172.64s, 最终DB=experiments\circular_v2\r20_results\db_snapshots\db_final.json, sha=c45d506ccfcc96b5ae284a583d40bdf4f5f9f3ad1e400425352cf57e3df002c6
- 第1轮: db_start=5eedba07d4db, db_end=c45d506ccfcc, 新增=['T_disc_23521033100089c5', 'T_disc_203a37b67cf93fe3', 'T_disc_a2dd153c0d8ed8ae', 'T_disc_967eac6c027a9cae', 'T_disc_271019ef8242a553', 'T_disc_11ad6409a3496e04', 'T_disc_34a0368bf60915f3', 'T_iter_88cfa0e885b57c96'], 反例=2, 新战术=['T_iter_88cfa0e885b57c96'], 优化={'yaosheng_cap1': 0.44, 'yaosheng_cap2': 12.93, 'yaosheng_cap3': 28.91, 'zhanji_cap1': 0.0, 'zhanji_cap2': 1.28, 'zhanji_cap3': 4.34}, 耗时=42.82s
   yaosheng 控制: A=23.82%, B=28.29%, C=34.96%, D=27.96%, E=93.41%; C实测={'n': 12, 'matched': 6, 'plan_win': 6, 'search_win_unmatched': 1, 'any_win': 7, 'proven_no_win': 0}
   zhanji 控制: A=2.87%, B=4.25%, C=4.34%, D=0.17%, E=4.34%; C实测={'n': 12, 'matched': 1, 'plan_win': 0, 'search_win_unmatched': 0, 'any_win': 0, 'proven_no_win': 0}
- 第2轮: db_start=c45d506ccfcc, db_end=c45d506ccfcc, 新增=[], 反例=1, 新战术=[], 优化={'yaosheng_cap1': 0.88, 'yaosheng_cap2': 15.73, 'yaosheng_cap3': 36.55, 'zhanji_cap1': 0.0, 'zhanji_cap2': 1.28, 'zhanji_cap3': 4.37}, 耗时=64.52s
   yaosheng 控制: A=23.82%, B=28.29%, C=36.55%, D=30.37%, E=93.04%; C实测={'n': 12, 'matched': 6, 'plan_win': 6, 'search_win_unmatched': 0, 'any_win': 6, 'proven_no_win': 0}
   zhanji 控制: A=2.87%, B=4.25%, C=4.37%, D=0.18%, E=4.37%; C实测={'n': 12, 'matched': 1, 'plan_win': 1, 'search_win_unmatched': 0, 'any_win': 1, 'proven_no_win': 0}
- 第3轮: db_start=c45d506ccfcc, db_end=c45d506ccfcc, 新增=[], 反例=3, 新战术=[], 优化={'yaosheng_cap1': 0.88, 'yaosheng_cap2': 15.73, 'yaosheng_cap3': 37.12, 'zhanji_cap1': 0.0, 'zhanji_cap2': 1.28, 'zhanji_cap3': 4.38}, 耗时=64.95s
   yaosheng 控制: A=23.82%, B=28.29%, C=37.12%, D=30.94%, E=91.74%; C实测={'n': 12, 'matched': 5, 'plan_win': 5, 'search_win_unmatched': 0, 'any_win': 5, 'proven_no_win': 0}
   zhanji 控制: A=2.87%, B=4.25%, C=4.38%, D=0.18%, E=4.38%; C实测={'n': 12, 'matched': 1, 'plan_win': 0, 'search_win_unmatched': 0, 'any_win': 0, 'proven_no_win': 0}

### 验收
总样本=1000, 配对=['r20_free_vs_r19_free_yaosheng', 'r20_free_vs_human_yaosheng', 'r19_free_vs_human_yaosheng', 'r20_cap2_vs_r19_cap2_yaosheng', 'r20_cap2_vs_human_yaosheng', 'r19_cap2_vs_human_yaosheng']...
种子说明=all variants share the same fresh seed block from 6001; cap2/singleton use the first 50 for pairing；初版 cap2/singleton 用 6101-6150 与 human 不配对，已废弃并以 6001-6050 重跑，本表只引用配对版本。
- human_yaosheng: 23/100 = 23.00% (95%CI 15.8%-32.2%) 静态=23.67% 校准差=-0.67pp 分类={'budget_exhausted': 77, 'win_confirmed': 23}
- r19_free_yaosheng: 25/100 = 25.00% (95%CI 17.5%-34.3%) 静态=26.72% 校准差=-1.72pp 分类={'win_confirmed': 25, 'budget_exhausted': 74, 'proven_no_win': 1}
- r20_free_yaosheng: 14/100 = 14.00% (95%CI 8.5%-22.1%) 静态=39.97% 校准差=-25.97pp 分类={'budget_exhausted': 86, 'win_confirmed': 14}
- r19_cap2_yaosheng: 12/50 = 24.00% (95%CI 14.3%-37.4%) 静态=15.97% 校准差=+8.03pp 分类={'budget_exhausted': 38, 'win_confirmed': 12}
- r20_cap2_yaosheng: 9/50 = 18.00% (95%CI 9.8%-30.8%) 静态=19.26% 校准差=-1.26pp 分类={'budget_exhausted': 40, 'win_confirmed': 9, 'proven_no_win': 1}
- r19_singleton_yaosheng: 4/50 = 8.00% (95%CI 3.2%-18.8%) 静态=1.65% 校准差=+6.35pp 分类={'budget_exhausted': 45, 'win_confirmed': 4, 'proven_no_win': 1}
- r20_singleton_yaosheng: 4/50 = 8.00% (95%CI 3.2%-18.8%) 静态=2.26% 校准差=+5.74pp 分类={'budget_exhausted': 45, 'win_confirmed': 4, 'proven_no_win': 1}
- human_zhanji: 0/100 = 0.00% (95%CI 0.0%-3.7%) 静态=2.87% 校准差=-2.87pp 分类={'budget_exhausted': 100}
- r19_free_zhanji: 0/100 = 0.00% (95%CI 0.0%-3.7%) 静态=4.25% 校准差=-4.25pp 分类={'budget_exhausted': 100}
- r20_free_zhanji: 0/100 = 0.00% (95%CI 0.0%-3.7%) 静态=4.38% 校准差=-4.38pp 分类={'budget_exhausted': 100}
- r19_cap2_zhanji: 0/50 = 0.00% (95%CI 0.0%-7.1%) 静态=1.28% 校准差=-1.28pp 分类={'budget_exhausted': 50}
- r20_cap2_zhanji: 0/50 = 0.00% (95%CI 0.0%-7.1%) 静态=1.28% 校准差=-1.28pp 分类={'budget_exhausted': 50}
- r19_singleton_zhanji: 0/50 = 0.00% (95%CI 0.0%-7.1%) 静态=0.00% 校准差=+0.00pp 分类={'budget_exhausted': 50}
- r20_singleton_zhanji: 0/50 = 0.00% (95%CI 0.0%-7.1%) 静态=0.00% 校准差=+0.00pp 分类={'budget_exhausted': 50}
- 配对 r20_free_vs_r19_free_yaosheng: n=100, a=14, b=25, 差={'delta': -0.11, 'ci': [-0.217952, 0.00036], 'n': 100, 'a_only': 7, 'b_only': 18}, McNemar p=0.04329
- 配对 r20_free_vs_human_yaosheng: n=100, a=14, b=23, 差={'delta': -0.09, 'ci': [-0.196662, 0.018368], 'n': 100, 'a_only': 13, 'b_only': 22}, McNemar p=0.1755
- 配对 r19_free_vs_human_yaosheng: n=100, a=25, b=23, 差={'delta': 0.02, 'ci': [-0.09806, 0.137386], 'n': 100, 'a_only': 15, 'b_only': 13}, McNemar p=0.8506
- 配对 r20_cap2_vs_r19_cap2_yaosheng: n=50, a=9, b=12, 差={'delta': -0.06, 'ci': [-0.217365, 0.100589], 'n': 50, 'a_only': 2, 'b_only': 5}, McNemar p=0.4531
- 配对 r20_cap2_vs_human_yaosheng: n=50, a=9, b=10, 差={'delta': -0.02, 'ci': [-0.174177, 0.135055], 'n': 50, 'a_only': 6, 'b_only': 7}, McNemar p=1
- 配对 r19_cap2_vs_human_yaosheng: n=50, a=12, b=10, 差={'delta': 0.04, 'ci': [-0.122517, 0.200181], 'n': 50, 'a_only': 9, 'b_only': 7}, McNemar p=0.8036
- 配对 r20_singleton_vs_r19_singleton_yaosheng: n=50, a=4, b=4, 差={'delta': 0.0, 'ci': [-0.118722, 0.118722], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_singleton_vs_human_yaosheng: n=50, a=4, b=10, 差={'delta': -0.12, 'ci': [-0.259086, 0.019337], 'n': 50, 'a_only': 3, 'b_only': 9}, McNemar p=0.146
- 配对 r19_singleton_vs_human_yaosheng: n=50, a=4, b=10, 差={'delta': -0.12, 'ci': [-0.259086, 0.019337], 'n': 50, 'a_only': 3, 'b_only': 9}, McNemar p=0.146
- 配对 r20_free_vs_r19_free_zhanji: n=100, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.036995, 0.036995], 'n': 100, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_free_vs_human_zhanji: n=100, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.036995, 0.036995], 'n': 100, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r19_free_vs_human_zhanji: n=100, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.036995, 0.036995], 'n': 100, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_cap2_vs_r19_cap2_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_cap2_vs_human_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r19_cap2_vs_human_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_singleton_vs_r19_singleton_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r20_singleton_vs_human_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
- 配对 r19_singleton_vs_human_zhanji: n=50, a=0, b=0, 差={'delta': 0.0, 'ci': [-0.07135, 0.07135], 'n': 50, 'a_only': 0, 'b_only': 0}, McNemar p=1
排名一致性={'yaosheng_free': {'keys': ['human_yaosheng', 'r19_free_yaosheng', 'r20_free_yaosheng'], 'static': [23.670559, 26.724191, 39.9703], 'empirical': [23.0, 25.0, 14.000000000000002], 'spearman': -0.5}, 'yaosheng_cap2': {'keys': ['human_yaosheng', 'r19_cap2_yaosheng', 'r20_cap2_yaosheng'], 'static': [23.670559, 15.970852, 19.264351], 'empirical': [23.0, 24.0, 18.0], 'spearman': -0.5}, 'yaosheng_singleton': {'keys': ['human_yaosheng', 'r19_singleton_yaosheng', 'r20_singleton_yaosheng'], 'static': [23.670559, 1.650097, 2.255561], 'empirical': [23.0, 8.0, 8.0], 'spearman': 0.866}, 'zhanji_free': {'keys': ['human_zhanji', 'r19_free_zhanji', 'r20_free_zhanji'], 'static': [2.869726, 4.24515, 4.3788], 'empirical': [0.0, 0.0, 0.0], 'spearman': None}, 'zhanji_cap2': {'keys': ['human_zhanji', 'r19_cap2_zhanji', 'r20_cap2_zhanji'], 'static': [2.869726, 1.27856, 1.27856], 'empirical': [0.0, 0.0, 0.0], 'spearman': None}, 'zhanji_singleton': {'keys': ['human_zhanji', 'r19_singleton_zhanji', 'r20_singleton_zhanji'], 'static': [2.869726, 0.0, 0.0], 'empirical': [0.0, 0.0, 0.0], 'spearman': None}}
预算敏感={'human_yaosheng': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}, 'r19_free_yaosheng': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}, 'r20_free_yaosheng': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}, 'human_zhanji': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}, 'r19_free_zhanji': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}, 'r20_free_zhanji': {'budget': 80, 'time_limit': 2.0, 'n': 20, 'wins': 0, 'win_rate': 0.0}}

### 干扰
{"n_scenarios": 7, "n_triggered": 4, "triggered_scenarios": ["ash_blossom", "effect_veiler", "ghost_belle_grave", "infinite_impermanence"], "not_triggered_scenarios": ["called_by_grave_banish", "raigeki_destruction", "solemn_judgment_negate_summon"], "fixed_route_wins": 3, "parametric_wins": 3, "parametric_repair_wins": 4, "repair_only_wins": 1, "full_search_wins_optimistic": 7, "note": "full search uses H1 400/5s whose opponent policy is decline and does not activate injected interference; it is an optimistic passive-opponent baseline. Parametric repair searches from the post-interference deepest prefix."}
无干扰基线={fixed_route:win=True, parametric:win=True, full_search:win=True}
- ash_blossom(灰流丽): 触发=1, 固定=False, 参数=False, 参数+修复=False/False, 全搜索(乐观)=True
- called_by_grave_banish(墓穴的指名者): 触发=0, 固定=True, 参数=True, 参数+修复=True/None, 全搜索(乐观)=True
- effect_veiler(效果遮蒙者): 触发=1, 固定=False, 参数=False, 参数+修复=False/False, 全搜索(乐观)=True
- ghost_belle_grave(屋敷童): 触发=1, 固定=False, 参数=False, 参数+修复=False/True, 全搜索(乐观)=True
- infinite_impermanence(无限泡影): 触发=1, 固定=False, 参数=False, 参数+修复=False/False, 全搜索(乐观)=True
- raigeki_destruction(雷击): 触发=0, 固定=True, 参数=True, 参数+修复=True/None, 全搜索(乐观)=True
- solemn_judgment_negate_summon(神之宣告): 触发=0, 固定=True, 参数=True, 参数+修复=True/None, 全搜索(乐观)=True

### 产物路径
源: experiments/circular_v2/r20/; 结果: experiments/circular_v2/r20_results/; CLI: python -m experiments.circular_v2.r20.run_r20 <cmd>; 同目录另见 PREDICTION_ERROR_AUDIT.md / TACTIC_TRANSFER_REPORT.md / ACTIVE_DISCOVERY_REPORT.md / DECK_COMPARISON_REPORT.md。
