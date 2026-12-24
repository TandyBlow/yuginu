# TACTIC_CONSTRAINT_REPORT —— 战术数据库与约束验证

## 1. 自动战术数据库

- 来源：21 条 R18 验证路线提取成功 21 条，按约束签名聚类 19 类；random_required=1。
- 提取字段：initial/used/unused hand、search targets、deck/GY/banish/extra 资源、generic hand cost（need/候选/谓词）、copy counts、HOPT effect/group、normal summon count、zone/link、restrictions、delayed effects、attack order、damage sources、pay LP/recover、random events、opponent root/actions/chain、final board、chain length。
- 每条 tactic 含 `clauses`（DNF）、`provenance`、`hand_requirement_experiment`（惰性替身反事实）与 `plan.route`，约束可据此生成可执行路线。

| field | nonempty_tactics | total_items |
|---|---|---|
| search_targets | 14 | 24 |
| generic_costs | 13 | 15 |
| hopt_effects | 21 | 155 |
| restrictions_seen | 21 | 42 |
| delayed_effects | 0 | 0 |
| attack_order | 21 | 73 |
| damage_sources | 21 | 73 |
| opponent_actions | 21 | 1011 |

### 必要性层级（operated / order / tactic / victory）

- operated：`dependencies.operated_initial_hand` / `used_initial_hand` 来自真实事件 hand move 与 chain activation。
- indispensable_to_order：`hand_min` 由逐卡惰性替身反事实（`hand_requirement_experiment`）确定；本数据库 21 条中多数为 2–5 张手牌。
- indispensable_to_tactic / indispensable_to_victory：当前记录为 `None`，需全量重规划/穷举搜索才能证明；64 子集实验提供了部分证伪：D2 seed7 固定路线需要 {59581480,12375297}，但全量重规划在只保留 59581480 + 惰性替身时仍找到胜利路线，说明 12375297 是路线顺序依赖而非胜利必须；D1 seed7 只保留 {20455229,57160136,79015062,86605184} 时全量重规划仍胜利，说明 36521307 非胜利必须。
- 负结果：D2 seed7 在仅保留 5 张替身（无 59581480）的 60 个子集均 budget_exhausted，不能证明无胜利；不把预算耗尽当成不可能。

## 2. 64 子集实验

| case | route_len | fixed | semantic | local | full | full_budget_exhausted | minimal_semantic | minimal_full |
|---|---|---|---|---|---|---|---|---|
| D1_A_zhanji_vs_yaosheng_seed7 | 144 | 1 | 2 | 2 | 4 | 60 | mask61=[36521307, 20455229, 79015062, 86605184, 57160136] | mask60=[20455229, 79015062, 86605184, 57160136] |
| D2_B_yaosheng_vs_zhanji_seed7 | 125 | 1 | 16 | 26 | 20 | 44 | mask33=[59581480, 12375297] | mask1=[59581480] |

- 四种模式：fixed（精确 label+prompt hash）、semantic（canonical label + 手牌成本灵活匹配）、local（分叉点续搜120/3s）、full（根节点重搜 400/5s）。
- verified upper bound：semantic 最小可行子集已在真实引擎重放中验证。
- proven irreducible：在该固定路线的 semantic/fixed 重放语义下，所有更小子集均失败；这不是全局“没有其他胜利路线”的证明。
- not-found-within-budget：full 预算耗尽子集分别 D1=60、D2=44（共 128 个），按未知处理。
- 从 full 重规划胜利中提取了 3 条替代路线战术（`tactics_replanned.json`）；其中 D2 mask1 依赖惰性替身怪兽作为身材素材，说明替身代码需要进一步抽象为“任意怪兽”角色约束。

## 3. 功能等价/替代件发现

| case | required | candidate | similarity | relation |
|---|---|---|---|---|
| D1_A_zhanji_vs_yaosheng_seed7 | 20455229(防火防守者) | 57940938(防火幻影) | 4.877 | unknown_budget_exhausted |
| D1_A_zhanji_vs_yaosheng_seed7 | 20455229(防火防守者) | 3723262(男巫@火灵天星) | 4.6454 | unknown_budget_exhausted |
| D1_A_zhanji_vs_yaosheng_seed7 | 36521307(斩机 圆武) | 16360142(斩机 减武) | 6.1843 | unknown_budget_exhausted |
| D1_A_zhanji_vs_yaosheng_seed7 | 36521307(斩机 圆武) | 80965043(斩机 加武) | 6.1843 | unknown_budget_exhausted |
| D1_A_zhanji_vs_yaosheng_seed7 | 57160136(电脑网挖矿) | 60018643(电脑网编解码) | 5.2 | unknown_budget_exhausted |
| D1_A_zhanji_vs_yaosheng_seed7 | 57160136(电脑网挖矿) | 43839002(电脑网后门) | 4.8571 | unknown_budget_exhausted |
| D1_A_zhanji_vs_yaosheng_seed7 | 79015062(相连相系-协“艾”-) | 22933016(“艾”闲者苏生) | 5.8778 | unknown_budget_exhausted |
| D1_A_zhanji_vs_yaosheng_seed7 | 79015062(相连相系-协“艾”-) | 85327820(“艾”之仪式) | 4.9167 | unknown_budget_exhausted |
| D1_A_zhanji_vs_yaosheng_seed7 | 86605184(防火守护者) | 66192538(默默妖@火灵天星) | 4.2326 | unknown_budget_exhausted |
| D1_A_zhanji_vs_yaosheng_seed7 | 86605184(防火守护者) | 17946349(斩机 径武) | 4.0321 | substitute_after_local_replan |
| D2_B_yaosheng_vs_zhanji_seed7 | 12375297(耀圣诗之狱神精) | 9742784(喷气同调士) | 3.3659 | substitute_after_local_replan |
| D2_B_yaosheng_vs_zhanji_seed7 | 12375297(耀圣诗之狱神精) | 25652655(变更同调士) | 2.55 | substitute_after_local_replan |
| D2_B_yaosheng_vs_zhanji_seed7 | 59581480(耀圣之波诗 狄娜) | 85976588(耀圣之月诗 福尔图娜) | 7.6071 | unknown_budget_exhausted |
| D2_B_yaosheng_vs_zhanji_seed7 | 59581480(耀圣之波诗 狄娜) | 20932152(速攻同调士) | 3.0198 | unknown_budget_exhausted |

- 输出功能聚类 2 个；关系类别：same_code / equivalent_in_route / substitute_after_local_replan / unknown_budget_exhausted / role_similar_replay_failed / unrelated。
- 关系验证使用真实引擎 semantic replay 与 local replan；预算耗尽单列为 unknown，不当作失败。

## 4. 约束表示、验证与迭代

- 表示：每条 tactic 为 DNF：`clauses` 之间 OR；clause 内 `hand_min`（同名张数 AND）、`hand_roles`/`generic_costs`（need 张来自 eligible 集合或 any；多角色匹配由覆盖引擎做组合分配）、`deck_min`（要求卡组剩余 D_c-H_c≥n，覆盖检索/堆墓资源）、`extra_min`、`static_false`、`random_required`、`provenance`。order/opponent 条件保存在 `plan.route` 与资源字段；NOT/互斥/共享资源冲突未作为独立 DNF 原子，需后续扩展。
| round | n | TP | TN | FP | FN | UNKNOWN | accuracy_known | fp_route | edits |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 312 | 104 | 202 | 6 | 0 | 0 | 0.9808 | 6 | 0 |
| 2 | 312 | 104 | 202 | 6 | 0 | 0 | 0.9808 | 6 | 0 |

- 输入：全部 21 条 tactic 的单卡/多卡移除反事实 + D1/D2 的 128 个子集输入 + 独立生成的“保留必需位置、尾牌交换非必需/必需位置”输入；共 312 个。
- 结果：round1 TP=104, TN=202, FP_route=6, FN=0, UNKNOWN=0；6 个 FP 全部是路线/顺序或 prompt 形态变化（如 SELECT_UNSELECT_CARD != SELECT_PLACE），不是手牌条件错误；round2 保持稳定。
- 更新迭代：曾尝试把 FP 中缺失的墓地选择卡加入 hand_min，导致 round2 FN=2 振荡；修正为仅手牌 location=2 的缺失动作可添加手牌条件后，两轮收敛、无编辑。该负结果保留。
- cross-build transfer：D2 seed7 约束在 D5/D6 构建上预测 True （目标卡组满足 hand_min/deck_min），但真实路线重放在第 4 步因 prompt 形态不同失败（route failure，非 hand failure）；6 个样本结果见 `cross_build_transfer.json`。
- 局限：移除反事实输入与 hand_min 构造同源（in-sample）；独立尾牌交换输入覆盖了额外组合；未做大范围跨卡组穷举。

## 5. 精确覆盖率与增量（详见 coverage_eval.json）

| deck | exact_pct | union | sum_clauses | overlap | exact_sec | sample_50k |
|---|---|---|---|---|---|---|
| zhanji | 2.869726 | 110151 | 110151 | 0 | 0.00539 | 2.918% (err 0.048274pp) |
| yaosheng | 84.984056 | 3262011 | 5911107 | 2649096 | 0.19097 | 85.388% (err 0.403944pp) |

- 精确枚举按约束引用的独立卡/角色等价桶分组，手牌 6 张全枚举；多 tactic 取并集去重（yaosheng 基础牌组 sum=5,911,107 vs union=3,262,011，重复 2,649,096 个手牌组合），从不直接求和概率。
- random_required 战术默认单独排除；`include_random=True` 可条件计入。
- 采样对比（1000/10000/50000 次）与耗时/峰值内存见 JSON；精确覆盖率是可执行胜利手牌集合上界，不等于真实对局胜率。
- 增量单卡替换 zhanji：12 次检验 error=0 mean_speedup=0.68 fallback=3 stale_cache_error=True；错误复用反例 diff={'stale_numerator_used': 70776, 'diff_vs_exact': 89406}。
- 增量单卡替换 yaosheng：10 次检验 error=0 mean_speedup=1.397 fallback=1 stale_cache_error=True；错误复用反例 diff={'stale_numerator_used': 3359126, 'diff_vs_exact': 201335}。

## 6. 文件

- `tactics_db.json/.csv`、`tactics_db_refined.json`、`tactics_replanned.json`、`subsets_*.json`、`substitutes.json`、`constraint_validation.json`、`coverage_eval.json`、`cross_build_transfer.json`

