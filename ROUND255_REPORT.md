# ROUND255 报告（R25.5 真实跨卡战术发现与验证）

分支：`experiment/circular-v2-solver`　基线：R25.4 `2e10431`　结果目录：`experiments/circular_v2/r255_results/`

本轮把 R25.4 的“候选关系清单”改成可执行闭环：语义动作 → 状态规划 → 合法 40 卡组编译 → 真实 ocgcore 回放 → checks → 反事实。所有得分/验证结论以 `experiments/circular_v2/r255/` 代码为准；不把未验证、预算耗尽或语义未支持当成失败。

## Q1–Q20 直接回答

**Q1. R25.4 的 3909 个池 200 候选里，有多少真正进入引擎？**
旧 R25.4：3909 中只有 25 个进入 `engine_verification`，全部是 `A_hyperedge_materials`，3884 个从未尝试；25 个均 `solver_ok=False`、`statuses=[]`、`n_compiled` 合计 0，verified 0。pool 50/100 分别是 0/9 次尝试（529/1056 候选），合计旧尝试 34。修正后 pool 200 对冻结卡池重生成 3916 个候选：3409 语义支持，按来源分层抽样 100 个规划，39 个生成计划并进入引擎，30 个 engine_verified（15 个反事实确认），9 个 engine_failed，3309 个因采样预算未尝试（不是失败）。pool 50 全量语义支持覆盖，376 个规划，80 个引擎尝试上限，56 个 engine_verified（25 个反事实确认），39 个预算耗尽。

**Q2. 旧的“statuses 非空即成功”判定有多大影响？**
R25.4 已尝试的 34 条记录 `statuses` 全为空，所以旧谓词 `if r.get("statuses")` 在这 3 个池上碰巧仍得到 0；危害是潜伏的：任何 `["engine_unverified"]`、`["model_infeasible"]`、`["witness_hand_missing"]` 或部分成功数组都会被误报成 verified。现在 `synthesize_parts.verified_evaluation()` 要求全部状态为 `engine_verified`、`target_realized`、`full_sequence`、`checks_all`、`unclosed_steps==0` 且无 error；`test_r254_status_predicate_and_corrected_verification` 覆盖空、全失败、模型不可行、缺证、部分成功、异常和真实成功共 11 组输入。

**Q3. 修正后找回了哪些原先被漏掉的组合？**
旧结果 0 条引擎验证；R25.5 合计产出：
- 模式 A 已知答案回放：Foolish 4 条、一对一 2 条（单独计，不混入 B/C/D）；
- 实验 A（指定起手 Foolish）：13 条 A1、2 条 A2 自动发现；
- 实验 B（Firefighter 组件）：30 次引擎尝试中 15 条 T5；
- 实验 C（无指定卡片、冻结池）：104 个验证事件 → 按（池、卡组、步骤）去重 61 条 → 跨池按完整计划签名去重 52 条；其中池 50 为 56 事件/30 唯一，池 100 为 18/10，池 200 为 30/21。
全部落盘到 `tactics_db.json`（87 条记录：A1 13、A2 2、B 15、mode A 5、C 52）。

**Q4. 是否存在非额外卡组的多步合成？**
有，但数量有限。实验 C 的 52 条全局唯一计划中 6 条（池内唯一条 12/61）有 ≥2 步，且全部 `required_extra={}`，例如：
- 兰卡之虫惑魔通召 → e2 检索卡祖拉之虫惑魔（2 步，T6 反事实确认）；
- 冰结界的霜精通召 → e3 从卡组送墓冰结界的镜魔师（2 步，T6）；
- 时间潜行者·表冠操作员通召 → e2 检索时间潜行者启动（2 步，T6）；
- 电子光虫-焊料织网蛛通召 → e1 从手卡特召脱壳蝉（2 步）；
- 龙咬虫通召 → e1 从手卡特召增殖的G（2 步）；
- 消防栓通召 → e5 检索涡轮湍流消防战车（2 步，实际只依赖 2 张必需卡，脉冲灭火员是冗余 auto-support，反事实移除仍通过）。
实验 A2 还有 3 步 Foolish→破械神 萨巴拉→检索并处理 54807656→破械唱导；实验 B 有 3–4 步 Firefighter→Turbulence→Fighter→盖陷阱路线。没有合成出 4 张以上且需要额外卡组的 C 类多资源链。

**Q5. Foolish Burial 的墓地效果收益有哪些？**
`experiment_a.json -> a1`：按送墓筛选，卡池内可送 312、不可送 76（机制池成员 146，pool200 成员 172）；实际评估 60 个有墓地触发的目标，28 次引擎尝试，13 条 engine_verified。目标分类：47 个 `send_only_no_further_payoff`，11 个 `immediate_payoff_needs_extra_resource`，2 个 `immediate_payoff`。13 条验证覆盖：破械神 萨巴拉→破械唱导、超级量子战士 黑光层→炎磁大母舰、魔犀族战士→耀圣诗之狱神精、影雾女郎→命运英雄 魔性人、光道兽 沃尔夫（自身特召）、影依蜥蜴→影依兽、珠泪雷诺哈特→塞壬人鱼、悲剧之死狱乡演员→引导的圣女、噬腐复仇死者→续魂再结、机皇兵厂 助奏（自身触发）、电子暗黑嵌合体→电子暗黑龙骨、彼岸的恶鬼 卡尼亚佐→旅人之到彼岸、冰结界镜魔师→虎将神兵。合计输出操作计数：送去墓地 18、检索 5、自身特召 2、盖放魔陷 1。

**Q6. 从 Foolish 继续检索、特殊召唤、以及不给起始卡时能否发现？**
A1 的 13 条中均含第 2 步触发：5 条检索、2 条自身/关联特召（如 Wolf 自身特召、雷诺哈特对象塞壬）、其余为检索后仍有墓地收益/盖放。A2 把 Foolish 混入 51 张卡池、不指定目标：最初 `target_cap=2` 且只看第一个计划时得到 0 条 Foolish 验证（预算问题，不是无收益）；提高到 `target_cap=25, max_states=120, max_plans=4` 后，79 条发现中 3 条涉及 Foolish、2 条 engine_verified（Foolish→萨巴拉→破械唱导；Foolish→萨巴拉→54807656→破械唱导，3 步），另 1 条 3 步计划因第三步 `activation_not_offered` 失败。因此“从混合池自行发现 Foolish 用法”在当前通用规划器下可行，但依赖目标分支预算，不能宣称已稳定发现全部路线。

**Q7. Firefighter（脉冲灭火员/空中灭火机）的自动综合结果如何？**
`experiment_b.json -> discovery`：universe 51 张（2 组件 + vs.ydk 主卡组），30 次引擎尝试、15 条 T5 验证、15 条失败（11 条 `activation_not_offered`、4 条 `expected_payoff_missing`）。验证包含：
- 对方场上怪兽发效果时解放手卡脉冲灭火员 e2 → 从卡组特召涡轮湍流消防战车 → 空中灭火机 e1 从手卡特召/或从卡组上手 → 灭火机 e3 抽2丢1；
- 通召脉冲灭火员 → 灭火机 e1/e2 从手卡特召；
- 脉冲灭火员 e2 从卡组特召涡轮 → 涡轮 e2 检索/盖放陷阱 26372118（多步）；
- 通召脉冲灭火员 + 空手机 e1/e2/e3 组合（反事实确认移除组件失败）；
- 对方加入手卡（非抽卡）触发灭火机 e3。
15 条验证的 required_main 只出现 4 个身份：脉冲灭火员 15、空中灭火机 14、涡轮湍流 9、陷阱 26372118 5；没有额外卡组需求。FIRE 展示/手坑能力分析见 `hosts`/`copy_vectors`/`reveal`：16 个 (x,y) 组件向量全部枚举（0–3 份各自），未假定 3+1。

**Q8. 不同宿主上实际收益差异有多大？**
`experiment_b.json -> hosts`（host 卡组 `vs.ydk` 及替换变体）：
- 原 VS：C=0（已有组件共享槽），起手连锁概率 .3021，通常召唤自身特召概率 .0355，手牌有 FIRE .8506，reveal+FIRE .7515，FIRE 手坑 .7418；
- 去脉冲灭火员：C=1，连锁/通常特召概率都 0，FIRE .7418，reveal .6702，手坑 .5771；
- 去空中灭火机：C=1，连锁/通常 0，FIRE .8195，reveal .7278，手坑 .7418；
- 通用非 FIRE 宿主：C=2 才能加入两组件，加入后连锁 .1122、通常 .0128、FIRE 0、手坑 .7834；
- VS 中用 1 张空中灭火机替换 1 张灰流丽：C=0，连锁 .3021→.3347、通常 .0355→.0681，但手坑 .7418→.694（失去灰流丽）。
A5（Foolish→萨巴拉→破械唱导）：原料宿主 C=0 且起始概率 .1004；缺 Foolish 或目标时 C=1/2，概率为 0；替换为另一张卡组送墓卡银河百式 897409 时仍需 1 个新增槽，但 Fix 前目标组合不满足 Foolish 计划（概率字段按原 Foolish 计划计为 0）。

**Q9. 新发现了哪些跨系列/跨卡池组合？**
C 池池级唯一 61 条中 50 条 `cross_series=True`（全局 52 条中 47 条）；按卡组模板归为三组：通用一对一转换 35 条（池级唯一；全局 32）、塞壬人鱼手牌丢怪/自特召/堆3 9 条（全局 9）、其余具体组合 17 条（全局 11）。具体 11 条（中文名）：
1. 兰卡之虫惑魔 + 卡祖拉之虫惑魔（虫惑魔检索，2 步，T6）；
2. 冰结界的霜精 + 冰结界的镜魔师（通常召唤后送墓检索/堆墓，2 步，T6）；
3. 救援ACE队 消防栓 + 涡轮湍流消防战车 + 脉冲灭火员（2 步，检索，T6；脉冲为冗余 support）；
4. 电子光虫-焊料织网蛛 + 脱壳蝉（通常召唤后 hand 特召，2 步）；
5. 时间潜行者·表冠操作员 + 时间潜行者启动（通常召唤后检索，2 步，T6）；
6. 太阳交换 + 光道恶魔 魏丝（cost 丢弃魏丝抽卡/堆墓，2 卡）；
7. 龙咬虫 + 增殖的G（通召后从手卡特召，2 步，T6）；
8. 光之援军 + 光道兽 沃尔夫（检索，跨卡池 200，T6）；
9. 光之援军 + 光道战士 加洛斯（检索，T5）；
10. 救援ACE队 脉冲灭火员 + 涡轮湍流消防战车 + 文具电子人009（对方场上怪兽发效果触发，3 卡）；
11. 救援ACE队 脉冲灭火员 + 涡轮湍流消防战车（同前，2 卡）。
通用一对一 32–35 条覆盖不同 1 星目标/丢弃 cost（如一对一+朱光之宣告者+冰结界的霜精、绝对王 J 革命等），每条的 cost 与目标可替换，不应把它们当作 32 个不同的新机制。塞壬人鱼 9 条同理是泛用“手牌任意怪兽作丢弃对象”的同一模板。全部逐条字段在 `tactics_db.json` 与 `ROUND255_TACTICS_APPENDIX.md`。

**Q10. 2 卡、3 卡、4+ 卡的验证数量分别是多少？**
池级唯一 61 条：2 卡 29、3 卡 32、4+ 卡 0；引擎验证事件 104 条：2 卡 66、3 卡 38、4+ 0；跨池全局唯一 52 条：2 卡 24、3 卡 28、4+ 0。3 卡结果绝大多数是“一对一 + 任意 1 星 cost + 卡组任意 1 星目标”（或 2–3 卡触发链），不能全部称为 3 卡链。

**Q11. 身份依赖、独立性与负向控制如何区分？**
`negative_controls.json` 6/6 满足：同属性无需求（脉冲灭火员+灰流丽零关联）、cost 送墓不触发 by-effect（一对一+悲剧）、错误来源区域（Wolf 需卡组送墓）、无卡组目标移除组件失败、HOPT 阻止第二次使用、单链需要依赖（Foolish→刺猬）。C 的 104 个验证事件没有把互不相关卡牌、仅同属性、仅同种族、无输出摆怪、两张泛用手坑或独立先后发动计为完整 new tactic；每条进入引擎前都有规划器依赖步骤与真实 checks。

**Q12. 自动补全目标/额外需求做了多少？**
`tactics_db.json` 87 条中 required_extra 全部为空；没有任何合法额外卡组需求。C 唯一计划 support_log 涉及 8 个不同支援卡身份、34 次补全，主要例子：冰结界的霜精 25、涡轮湍流消防战车 3、卡祖拉之虫惑魔 1、脉冲灭火员 1（冗余）、镜魔师 1、脱壳蝉 1、时间潜行者启动 1、增殖的G 1。自动补全均由通用筛选器匹配结果填充，候选来源记录在 `support_log`；执行前会裁剪未被引用的 support 要求。额外卡组素材/融合/超量路线在 pool100/200 被语义层标为不支持（`extra_material_xys_solver_only`），这是当前缺口不是“无战术”。

**Q13. 各宿主上的增量槽位成本如何分布？**
对 `vs.ydk` 宿主逐条计算 87 条已验证记录（`incremental_experiments.json`）：C_total 分布为 0 槽 3 条、1 槽 11、2 槽 24、3 槽 46、4 槽 2、5 槽 1；87/87 的替换后宿主通过 40 张/≤3 张校验。A5 五种宿主增量为 0/1/2/3/1。B 的七个宿主变体增量从 0 到 2（见 Q8）。增量包含 required_main+required_extra 按同名折叠后的超出现有张数：`C_main=sum max(0,r_i-x_i)`，`C_extra` 同理；同时给出必须移除数、建议移除列表、共享已有槽数、额外溢出与替换后起手概率。

**Q14. 有没有“近零成本”组合？**
有：`vs.ydk` 中已有 3 张脉冲灭火员和 1 张空中灭火机时，组件核心追加槽为 0（B_firefighter_6/10/11 三条 C=0）；A5 all_components 宿主 C=0。原因是 required 身份已由宿主承担，不是“证明了其他手坑等价”；`vs_replace_1_ash_with_fighter` 显示手坑命中率 .7418→.694 的真实损失。另有 11 条 C=1 的记录（多为已共享 1 张核心组件的 B 组件路线）。

**Q15. 有没有共享槽但不可同回合执行的情况？**
联合分析 21 对 + 2 条自配对中，`C_lanka`/`C_clock`/`C_ff_turb` 的正常召唤竞争使 3 对 `joint_executable_same_turn=False`；`B_chain` 与自身配对显示 HOPT/同名消耗冲突（`hopt_competition`、`shared_physical_entity_consumed`），`C_lanka` 自配对也有正常召唤冲突。`B_chain × C_ff_turb` 有 1 个共享目标槽（S_build=1，共享 37495766）但当前模型仍判可同回合执行，说明“共享槽”本身未被当作硬冲突。该联合检查是静态资源/标记推断，未做联合引擎回放，报告将其作为限制而非已验证联合战术。

**Q16. 通用替换与压缩结果如何？**
反事实替换：C 三个池对验证行做了 55 次移除测试并全部确认（移除任一关键组件后失败或依赖缺失），可用替换共 51 次（pool 50 22、100 14、200 15）；例子：兰卡之虫惑魔检索链可替换为替代检索目标 28868394（引擎 checks 全真），一对一目标/丢弃 cost 可换（如 94145021 等）。压缩：对 Foolish 3 槽、Firefighter 4 卡计划、兰卡 2 卡、时间潜行者 2 卡共 4 条做目标 A（保输出减槽）和目标 B（保自然起手覆盖率减槽），14 次候选重规划重放中 0 条实现减槽：0 条输出保持且更少槽；失败原因多为 `output_changed` 或无更少槽的合法候选。A5 替代送墓卡银河百式 897409 只能保持 1 个新增槽，不能减少原 Foolish 计划槽数。故本轮“能替换、不能确认压缩减槽”。

**Q17. 丢失哪些能力？代价是什么？**
B 宿主对比给出具体能力损失：去脉冲灭火员，FIRE 手牌资源 .8506→.7418，手坑 .7418→.5771，连锁 0；去空中灭火机，FIRE .8506→.8195，连锁 0；用空中灭火机替换灰流丽，连锁和通常特召提高但手坑从 .7418 降到 .694；通用非 FIRE 宿主加组件后手坑保留 .7834，但 FIRE/reveal 仍为 0。A5 删除 Foolish/目标分别丢 3 个原计划必需槽并让计划起始概率归零。丢失/收益分开记录，未合成单一分数。

**Q18. 这些结果能用于改进卡组吗？**
可以用于“有证据的候选比较”，不能替代完整构筑：VS 类卡组加入第 2 张空中灭火机置换灰流丽会牺牲手坑，但连锁起手 .3021→.3347、通常自身特召 .0355→.0681；通用非 FIRE 堆加脉冲+灭火机需 2 个主卡新槽，连锁只到 .1122，FIRE/reveal 仍为 0；Foolish→萨巴拉→破械唱导包需 3 个主卡新槽，在 VS 宿主互补组件下起手概率 0.1004（只算 Foolish 抽到且目标未全被抽走的精确组合概率）。结论基于精确 5 张起手事件概率与真实引擎 checks；不把未验证相关性或泛用手坑视为等价。

**Q19. 哪些环节阻碍了发现？**
语义层：pool 50/100/200 分别 153/217/507 个候选语义不支持；额外素材 hyperedge 全部不支持（extra_material_xys_solver_only）。规划层：分别 257/59/61 个候选生成计划失败；初始目标分支截断会漏掉 Foolish 目标（A2 `target_cap=2` 得 0，放宽到 25 才得 2 条 verified）。引擎层：pool 50 24、pool100 9、pool200 9 个 engine_failed，常见为 `activation_not_offered`、`expected_payoff_missing`。预算：pool 50 达到引擎上限 80 后 39 个候选预算耗尽；pool100/200 每来源分层 10 个，754/3309 个未尝试。单池 50 全语义覆盖耗时约 120 秒（其中重生成 48 秒）。结构缺口：无额外卡组 solver、无联合真实回放、无深度压缩搜索、无全量 40 卡自动构筑/GA 闭环。

**Q20. 距离完整自动构筑还缺什么？**
还缺：更完整的卡文→动作解析器（融合/同调/超量/连接、复杂 cost、条件 trigger、效果文本歧义）；资源/事件时间轴与多阶段模拟；额外卡组与素材 bundle 求解；联合多战术可执行性与 HOPT/共享消耗的真实回放；候选目标/支援卡优先级启发式；更深的压缩和反事实重规划；大池预算调度/缓存/并行；最终与构筑目标函数（自然起手覆盖、对局能力、宿主适配）耦合。当前交付是经验证的发现/验证内核，不是完整自动构筑器。

## 补充限制与实现错误区分

- A2 最初 0 条 Foolish 是目标分支预算过小，参数修正后 2 条验证成功，属于采样/预算问题而非无战术。
- engine `activation_not_offered` 多为多步计划后续步骤的发动条件/时机/位置未建模；`expected_payoff_missing` 为检查项与实际结算不一致，不能直接归为规则否定。
- 旧 R25.4 的 34 次失败由非法 40 卡验证环境与 hyperedge-only 入口造成；语义不支持/模型不可行（如额外素材）属于未建模，不算已验证失败。
- 结果不能称“世界第一”或严格最优：候选、目标、支援卡仍依赖当前通用规则与有限预算；52 条全局唯一中 41 条属于一对一/塞壬人鱼两个泛用模板；联合与压缩未实现突破。结论仅适用于当前冻结卡池、通用语义与真实引擎 checks。

## 实施与交付物

### 新增模块（`experiments/circular_v2/r255/`，全部 ≤200 行，除报告/测试外）

`paths.py`, `model.py`, `semantics.py` + `semantics_text.py`, `support_index.py`, `deckbuild.py`, `plan_state.py`, `plan_costs.py`, `plan_apply.py`, `plan_moves_util.py` + `plan_moves_rec.py` + `plan_moves.py`, `planner_actions.py` + `planner.py`, `compile_checks.py` + `compile_plan.py`, `engine_prompts.py` + `engine_verify.py`, `synthesize_parts.py` + `synthesize.py`, `counterfactual.py`, `incremental.py`, `probability.py`, `joint.py`, `compression.py`, `pool_stages.py`, `pool_validate_parts.py` + `pool_validate.py`, `negative_controls.py`, `freeze.py`, `experiments_a_parts.py` + `experiments_a.py`, `experiments_b_parts.py` + `experiments_b_vectors.py` + `experiments_b.py`, `experiments_c_parts.py` + `experiments_c.py`, `output.py`, `discover.py`, `marginal.py`, `deliverables_db.py` + `deliverables.py`, `performance_probe.py`, `run_all.py`。

另修改 `experiments/circular_v2/r251/filters.py` 的 setcode 低位匹配以兼容 `0x3008` 类 HERO setcode 与 Shaddoll/HERO 过滤；新增测试 `tests/test_r255_core.py`、`tests/test_r255_engine.py`。

### 结果 JSON（`experiments/circular_v2/r255_results/`）

`experiment_a.json`（A1/A2/A5）、`experiment_b.json`（发现/16 复制向量/宿主/Reveal）、`experiment_c.json`（模式 A/负向控制/三池统计/分类）、`pool_validation_{50,100,200}.json`（按来源完整候选统计与 verified_tactics 明细）、`candidate_processing_by_source.md`、`mode_a_known_replay.json`、`negative_controls.json`、`pool_provenance.json`、`mechanism_pool.json`、`freeze_manifest.json`、`tactics_db.json`、`engine_replays.json`、`incremental_experiments.json`、`joint_compression.json`、`performance.json`。

### 复现命令

```powershell
cd D:\others\yuginu\build\circular-v2-solver
# 新测试
python -m pytest experiments/circular_v2/tests/test_r255_core.py experiments/circular_v2/tests/test_r255_engine.py -q
# 单项实验（已有结果可复用；完整重跑约 430 秒 C + 110 秒 A + 47 秒 B）
python -m experiments.circular_v2.r255.run_all
# 命令行发现（指定起手卡/池/验证/反事实/导出）
python -m experiments.circular_v2.r255.discover --pool experiments/circular_v2/r254_results/cross_archetype_pools.json --start-card 81439173 --verify --counterfactual --max-plans 4 --export out.json
# 命令行边际/宿主
python -m experiments.circular_v2.r255.marginal --deck experiments/circular_v2/r23/decks/vs.ydk --tactic out.json --export marginal.json
```

已验证 CLI smoke（写入 `_out/` 未跟踪）：Foolish→影依刺猬 1 条 T5+反事实通过；`marginal` 输出增量 3、建议移除 3 张、起手概率 0.100371。

### 测试与回归结果

- 新增测试：`python -m pytest experiments/circular_v2/tests/test_r255_core.py experiments/circular_v2/tests/test_r255_engine.py -q` → **9 passed**（状态谓词 11 类输入、合法 40 卡/复制限制、Foolish/救援组件语义、精确概率、增量替换、来源分类、Foolish 与 Firefighter 真实引擎回放及反事实、失败分类）。
- 全量回归：`python -m pytest experiments/circular_v2/tests -q` → **377 passed, 0 failed**（最终复跑 304.93s；此前同代码状态复跑 264.98s；含新测试 9 条与既有 368 条）。
- `run_all` 完整交付物组装耗时约 32.8 秒（复用已完成的 A/B/C 结果；全新跑三项实验约 C 431s + A 121s + B 47s）。
- 旧 R25.4 提交结果未触碰；冻结清单覆盖 45 个 `r255/*.py` 文件哈希、种子 255、卡池/卡库/机制池哈希与验证规则，见 `freeze_manifest.json`。

## 逐条证据附录

完整的 87 条战术记录（卡名/张数要求/起手条件/卡组目标/额外需求/合法步骤/收益/对方依赖/可替换组件/增量成本/引擎 checks/反事实）见 `ROUND255_TACTICS_APPENDIX.md`（由 `tactics_db.json` 自动生成）；原始回放证据见 `engine_replays.json` 与 `tactics_db.json -> entry.tactic.engine`（含 plan、hand_sent、deck_snapshot、events、final zones、trace、checks）。

## 限制与下一步

1. 额外卡组链路（融合/超量/连接）当前只做了语义识别不支持，下一步优先补一套通用素材 solver 和额外卡组合法编译。
2. 联合资源与压缩目前是单状态静态分析、无联合真实引擎回放；下一步把 `joint.py` 接到同一引擎进行多计划组合回放，再判定共享资源。
3. 目标/支援卡选择采用通用筛选器与有限分支，导致 A2 初次漏发现；下一步加入基于动作类型的候选排序与缓存，再对 pool 100/200 提升分层覆盖。
4. 事件/阶段模型尚有 `expected_payoff_missing` / `activation_not_offered` 失败；下一步按失败分类逐类补规则测试并保留修复前后对照。
5. 泛用模板（一对一/塞壬人鱼）已在报告中单列；下一步在发现层按模板去重或输出聚类摘要，避免把替换目标误当新战术数量。
