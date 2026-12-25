# R25.2 报告：真实卡片多层反向资源求解器

分支 `experiment/circular-v2-solver`，worktree `build/circular-v2-solver`。基线为 R25.1 提交 `1fc4177`。本轮代码、测试与结果提交：`8fb94fe`（本报告随后单独提交）。未合并 `master`，未改动 R25.1 冻结结果、原始 YDK/MDPro3/稳定 scorer。

- 回归测试：`python -m pytest experiments/circular_v2/tests -q` → **345 passed in 161.57s**（原有 337 项 + 新增 `test_r252_core.py` 8 项）。
- 新测试单独运行：`python -m pytest experiments/circular_v2/tests/test_r252_core.py -q` → **8 passed in 17.04s**。
- 本轮所有 `.py` 文件均 ≤200 行（含新增 `perf.py` 与测试文件）；隔离审计见第 14 问。
- 复现命令：

```bash
cd D:/others/yuginu/build/circular-v2-solver
python -m experiments.circular_v2.r252.runner       # L1-L7 + trace_L4.json + results_l5.json
python -m experiments.circular_v2.r252.heldout      # 留出 No.39 希望皇 霍普
python -m experiments.circular_v2.r252.perf         # 反向 vs 纯正向 + 预算敏感度
python -m experiments.circular_v2.r252.negatives    # G3 正负控制
python -m experiments.circular_v2.r252.repair       # 反例驱动通用规则修复
python -m experiments.circular_v2.r252.audit        # 隔离与冻结审计
python -m experiments.circular_v2.r252.cli --deck experiments/circular_v2/r25_results/decks/zhanji_r25_40_15.ydk --target 88021907 --granted-by 17946349 --hand 36521307,17946349 --max-hand 2 --budget 30000 --json
```

本报告引用的数据文件都在 `experiments/circular_v2/r252_results/`：`results_core.json`、`results_l5.json`、`trace_L4.json`、`results_negatives.json`、`results_repair.json`、`results_heldout.json`、`results_perf.json`、`results_audit.json`。

---

## 一、15 个问题直接回答

1. **R25.1 具体不能做什么？首次失败位置在哪里？**
   R25.1 的反向求解只覆盖抽象资源场景：`r251/hypergraph.py`、`hypergraph_sets.py` 的节点是抽象 `init/consumed/groups/targets/forbids`，不是带实体身份和区域状态的 `World`。真实卡片方向只有：`r251/action_compile.py`/`actions.py` 产出的静态 action 字段、`r251/forward.py` 的固定初始状态前向 BFS、`r251/exp_zhanji.py` 与 `engine_lab.py` 的固定回放路线。它没有“从 G3 目标反推 `on_field`/`hand`/`grave` 需求 → 反向匹配 provider → 检查实体消耗/顺序/事件/次数 → 输出计划”的执行器；因此 R25.1 报告自己把“真实卡多层反向展开”列为未完成（`BACKWARD_PLANNING_REPORT.md` §2、`ROUND251_REPORT.md` 问题 11/29/30）。首次具体失败发生在把目标 G3 喂给 R25.1 真实卡路径时：`hypergraph.solve` 没有真实卡 `World` 适配，`forward.py` 又要求固定手牌，无法从“空场、空墓地、只有卡组”推导材料链或起手牌。

2. **Lua V2 / 原始 Lua 到反向求解器是否完整打通？**
   没有全量打通。已打通的是本轮斩机/留出卡所需链路：R25.1 的 V2/Lua action 编译结果经 `schema.py` 规范成 effect schema（来源区域、触发事件、requirement 组、cost、moves、search/revive/self_special、次数限制）；原始 Lua 由 `grant_rule.py` 读取 `IsSetCard` 与 `cap_cache` 中的 granted negate 能力；`executor.py`/`executor_effect.py` 在实体 `World` 上执行这些 schema；`providers.py`/`provider_effects.py` 反向展开 provider。未打通的是：任意外部效果的完整语义（程序效果、复杂 `if/cond`、未建模过滤函数、连锁/对手响应窗口、持续到回合结束的赋予与自特召额外卡组锁、跨回合 trap_ready、全池任意卡的多目标与费用建模）。本轮的 `unmodeled` 拒绝规则和 held-out 锁未建模就是直接证据。

3. **L1–L7 分别是什么状态？**
   - **L1 通过**：既有场地三素材自动选材 + Xyz，引擎 G1/G2/G3 全通过。
   - **L2 通过**：手牌径武 + 场地两只，自动发现“通常召唤径武”补第三素材，引擎 G1/G2/G3 通过。
   - **L3 通过**：场地圆武 + 手牌减武 + 墓地径武，自动发现多层链：通常召唤减武 → 圆武触发检索方程式 → 方程式复活墓地径武 → Xyz；引擎 G1/G2/G3 通过。
   - **L4 通过（主验收）**：空场空墓地、固定五张真实手牌，无顺序/素材提示；自动推导只用两张手牌 `{圆武, 径武}`，并自动用卡组减武作为圆武的送墓 cost；保存计划 hash（`0047b32e8a6a2647c6f407255600acff68185b93a9675ace847250f0b314da89`）后再引擎回放；五卡原手牌与两卡子集两种输入都通过引擎 G1/G2/G3。
   - **L5 通过但有限定（主验收）**：不指定手牌自动推导起手；k=1 穷举无解，k=2 穷举得到 5 种不同的两卡起手并全部引擎验证；k=3 找到并验证了两种新的最小三卡起手（非两卡超集）；k=4/5 搜索触发解上限，未穷举全部五张手牌，另做了显式五卡补全测试（两张填充卡全程留手、不参与计划）。不是穷举所有五卡手牌。
   - **L6 部分通过**：把卡池扩大到 41 张主卡组（多放一张合法 `80965043` 斩机 加武）+15 额外，求解器找到含新卡的两卡起手 `{80965043, 36521307}`，固定该手牌引擎 G1/G2/G3 通过；但无限手牌搜索在 150000 节点预算耗尽，只有 15 个解，不能声称穷举了扩池后的全部组合。
   - **L7 部分通过（目标泛化）**：调用 `goals.infer_goals(deck, "negate", "omni")`，不预设拉普拉斯/径武，自动从额外卡组与主卡组 grant 来源推出两个目标：`85692042`（块斩机 算子达朗贝尔）和 `88021907`（块斩机 算子拉普拉斯），均由 `17946349` 赋予 negate；两者都自动推起手并通过引擎 G3 探针。`85692042` 搜索 20487 节点未耗尽；`88021907` 搜索 80000 节点预算耗尽（找到 11 个解）。

4. **L4 是否真的没有顺序提示？**
   是。L4 配置只有：卡组、目标 `88021907`、G3/赋予者 `17946349`、固定五张手牌 `[36521307,27182739,17946349,87804365,14025912]`、空场、空墓地；没有指定展开顺序、素材组合、中间卡或标签序列。求解器先得到计划，`runner_util.solve_verify` 在调用引擎前计算并保存 `plan_hash_pre_engine = 0047b32e...14da89`，该值与 `backward_setup._plan_hash(steps)` 一致；之后才由 `engine_exec.replay_plan` 连续回放。步骤顺序来自 `order.order_steps` 对依赖的排列搜索，而不是输入提示。

5. **L5 是否真的没有手牌输入？**
   是。`backward.solve(..., hand=None, max_hand=k)`；CLI 用 `--infer-hand`。求解器内部以 `infer_hand` 模式让“初始手牌需求”成为待满足资源，由 provider 反向推导。k=1 和 k=2 的搜索未触发预算耗尽或解上限，是穷举；k=3/4/5 触发 `max_solutions` 上限（400/200/200），不能当作穷举。程序没有穷举所有五张手牌：40 张主卡组（25 种不同卡）的五张多重集合数量为 **75830**，本轮没有枚举这个空间；只对 k=1/2 做完整搜索，对 k=3 找到部分最小候选，对 k=4/5 做抽样可约性检查，并额外做了一张已验证三卡手牌加两张填充卡的显式五卡完成测试。

6. **是否自动找到了不同起手？**
   是。k=2 穷举找到 5 种不同的两张起手（全部引擎 G1/G2/G3 通过）：
   `{16360142 减武, 36521307 圆武}`、`{17946349 径武, 36521307 圆武}`、`{17946349 径武, 57160136 电脑网挖矿}`、`{27182739 西格马, 36521307 圆武}`、`{27182739 西格马, 57160136 电脑网挖矿}`。
   k=3 另找到并验证两种不在任何两卡最小解里的三卡起手：`[3723262 男巫@火灵天星, 16360142 减武, 57160136 电脑网挖矿]`、`[3723262 男巫@火灵天星, 36521307 圆武, 57160136 电脑网挖矿]`（它们的三个二卡子集逐一删卡都无解）。L6 扩池后另得到 `{80965043 加武, 36521307 圆武}`。L7 的 `85692042` 得到 `{27182739 西格马, 17946349 径武}`。

7. **每个组合实际用几张卡？**
   按“计划记录的 `hand_req` + 计划中作为成本/检索消耗的卡组卡”算：
   - L1：3 张场地素材，0 手牌。
   - L2：1 张手牌径武 + 2 张场地素材。
   - L3：1 张手牌减武 + 1 张场地圆武 + 1 张墓地径武，另检索 1 张卡组方程式。
   - L4：2 张手牌（圆武、径武）+ 1 张卡组减武（圆武 cost 送墓）；五张给定手牌中 3 张留在手里未用。
   - L5：五种两卡起手各 2 张手牌；两种已验证三卡起手各 3 张手牌；五卡补全测试是 3 张最小手牌 + 2 张未使用填充卡。
   - L6：2 张手牌（加武、圆武），计划另用到卡组径武（圆武 cost）与检索方程式。
   - L7：达朗贝尔 2 张手牌（西格马、径武）；拉普拉斯 2 张手牌（圆武、径武）+ 卡组减武 cost。
   - 留出霍普：两场地素材；缺一素材时 1 张手牌 + 1 张场地；五卡手牌时 2 张实际使用（圆武、径武）+ 卡组减武 cost；推理手牌样例 2 张（电脑网挖矿、男巫）。

8. **是否比 R25.1 手写路线用更少资源？**
   L4 上明显更少：R25.1 成功回放路线使用五张指定的真实手牌；本轮从同一五张手牌中推导出的最小计划只用 `{圆武, 径武}` 两张，并自动从卡组送墓减武作为圆武 cost（`cards_saved_vs_r251 = 3`）。两卡子集单独作为输入时，引擎 replay 的 G1/G2/G3 仍全为真（`L4.subset_only_verification`）。L5 进一步证明存在五张不同的两卡起手；k=1 穷举无解。这里“更少”是手牌需求更少，卡组成本仍然存在且明确记录。

9. **径武赋予的无效是否真实获得并真正发动，而不是只有抽象能力标签？**
   是，本轮用真实 ocgcore 连续回放验证。`verify.py` 在达成后接受拉普拉斯自身诱发效果，令其取除一个超量素材；对手从手牌连锁 `59438930` 幽鬼兔；我方 `SELECT_CHAIN` 中出现目标可用的赋予效果并选择。引擎事件中出现 `chain_activate`（`code=88021907`, `controller=0`, **`desc_code=17946349`**），随后出现 `chain_disabled`，目标存活，探针 `offered=true / used=true / negated=true`。正负控制：
   - 不把径武作为素材：无该连锁可选项（`offered=false`），幽鬼兔效果把拉普拉斯破坏（`target_survived_probe=false`）。
   - 径武在场上但不作为素材：同样 `offered=false`、拉普拉斯被破坏，径武留在场上。
   - 先用径武的复活效果、再作为素材：赋予仍然成立（`g3=true`）。
   - Xyz 后先把径武取除再使用赋予：仍能使用赋予并无效幽鬼兔（`g3=true, target_survived=true`），说明赋予已登记在目标上。
   - 回合结束时探针：赋予效果不可用（`offered=false`），与 Lua 的 `RESET_PHASE+PHASE_END` 一致。
   注意：本轮没有把 R25.1 的“回合结束雷击探针”当作 G3 证据；它实际触发的是拉普拉斯自身破坏替代效果，因此改用同回合幽鬼兔连锁探针。

10. **真实引擎拒绝过哪些反向解？**
   两类：
   - `repair` 的候选 schema `unmodeled_30118811_e1`（30118811 备份员@火灵天星）：抽象旧策略把未建模的 `IsSummonLocation` 当作可满足，引擎回放得到 `plan_step_not_offered`；旧一致率 0.6667，新通用规则拒绝未知 unmodeled 谓词后一致率 1.0。
   - 留出 `84013237` No.39 希望皇 霍普：`field_one_missing_material` 先选到“发动 27182739 西格马自特召，再 Xyz 霍普”的抽象计划，引擎 `plan_step_not_offered`（缺失 Cyberse-only 额外卡组锁建模）；`full_five_card_hand` 先选的两个含西格马自特召计划也被引擎拒绝（`plan_step_not_offered`），换用不含该自特召的合法计划后通过。L1–L7 中被选中的主计划本身均通过引擎；没有发现其它被拒绝的主计划。

11. **反例是否修复成通用规则，而不是按卡号特判？**
   已修的一例是通用的：`executor_effect.py` 与 `provider_state.py` 对 requirement filter 中的未知 `unmodeled` 谓词默认不可满足（仅放行已建模的 `GetSequence`）；规则作用于所有卡/所有 schema，没有卡号黑名单，修复记录在 `results_repair.json`（`constraint_scope = generic`）。留出中的额外卡组锁反例还没有修进抽象规则：当前 held-out runner 在引擎拒绝后按计划顺序尝试下一个抽象计划并选择引擎合法者，这属于验证-重规划回退，不是完整的锁传播求解器；这是本轮明确遗留的通用机制缺口。

12. **反向求解相对正向搜索的实际收益是什么？**
   小状态上纯正向 BFS 更快，必须如实说明：L1 正向 2 节点/6 动作（冷 0.895s），反向 245 节点（冷 3.819s，含首次 schema 加载）；L2 正向 5 节点/20 动作（0.001s），反向 642 节点（0.036s）；L4 两卡正向 24 节点/113 动作（0.007s），反向 3048 节点（0.195s）；L4 五卡正向 36 节点/169 动作（冷 0.140s，热 0.009s），反向 1679 节点（0.099s）。反向的真实收益是**目标导向的初始资源推导与最小化**：从五卡手牌自动缩到两卡；L5 在没有任何手牌输入时推导出 5 个两卡起手并证明单卡无解；而正向 BFS 必须先有固定初始手牌，若要做手牌推理就必须枚举组合（k=5 有 75830 个多重集合，本轮没有枚举）。此外反向计划带需求 trace、实体消耗记录和可复算 plan hash；L4 首解在节点 82，L5 k=2 首解在预算 50000 内完成、150000 节点穷举。结论：正反向在小固定输入上互补，反向在起手/资源推导上不可被当前纯正向替代。

13. **冻结后的留出 Xyz 测试结果如何？**
   冻结算法不做任何针对留出目标的修改，只把卡组额外区加入 `84013237`（No.39 希望皇 霍普，4 阶 ×2），主卡组 40、额外 15 合法。四个 case：
   - `field_two_materials`：478 节点，1 次引擎尝试通过；G1 合法，2 素材；计划 `xyz [27182739,36521307]`。
   - `field_one_missing_material`：992 节点，2 次尝试（1 次被引擎拒，缺失锁；之后通常召唤西格马再 Xyz 通过）。
   - `full_five_card_hand`：1781 节点，3 次尝试（2 次被拒，均为西格马自特召锁；之后 `圆武 → 通常召唤径武 → Xyz` 通过）。
   - `full_deck_infer_hand`：max_hand=2，16896 节点，27 种不同手牌；抽样 `{57160136 电脑网挖矿, 3723262 男巫@火灵天星}` 计划引擎通过。
   结论：目标无关的 Xyz 程序、素材、逆向 provider 与起手推导对霍普可复用；但抽象层未传播自特召的额外卡组类型锁，所以部分抽象解需靠真实引擎拒绝后再选下一个解。不能把“引擎筛选后通过”说成“抽象求解器已完全正确建模锁”。

14. **是否有卡片特判或信息泄漏？**
   冻结审计 `results_audit.json`：13 个通用求解模块（`backward.py`, `backward_setup.py`, `providers.py`, `provider_state.py`, `provider_effects.py`, `executor.py`, `executor_effect.py`, `world.py`, `order.py`, `schema.py`, `grant_rule.py`, `goals.py`, `prompt_match.py`）中，禁用卡号集合与卡名/字段/历史文件名/`engine_lab` 文本均 **0 命中**，`isolated=true`；冻结清单 SHA-256 为 `94bbde60...2f0795e`。通用求解器不读取 `engine_lab` 的成功序列，不引用历史回放；目标与赋予来源由卡组、数据库身份、Lua V2/raw Lua 和 `goals.infer_goals` 自动推出。需要说明边界：测试/runner 配置（`runner.py`, `heldout.py`, `negatives.py`, `perf.py`, `test_r252_core.py`）包含目标卡号与测试手牌，这是用户允许的“配置只指定目标/卡池/手牌/初始状态”；审计是静态字面与符号扫描，不构成形式化证明，但本轮没有发现求解器模块中的卡号/卡名/历史答案依赖。

15. **魔女的一击还缺什么机制？**
   当前 R25.2 还不能自动求解 `36458063` 魔女的一击类目标，缺的不是一处公式，而是四类通用能力：
   - **对手侧事件/响应窗口**：其 e1/e2/e3 触发条件是 `EVENT_SUMMON_NEGATED`、`EVENT_SPSUMMON_NEGATED`、`EVENT_CHAIN_NEGATED`，需要计划里包含“迫使或等待对手无效召唤/无效连锁”的对手行动与连锁响应模型；当前 `World`/反向 provider 主要规划己方动作，`opp_field` 只是初始状态，真实引擎探针只覆盖单个对手连锁测试，不是对手策略求解。
   - **跨回合与陷阱就绪状态**：魔女的一击是陷阱，需上回合盖放（`trap_ready`），当前求解器没有完整的回合推进、盖放时点、阶段结束触发/重置和跨回合计划。
   - **完整否定事件语义与 provider 联合可达性**：`CHAIN_NEGATED` 与 `CHAIN_DISABLED` 已区分，`actions` 能查到静态事件提供者，但还没把“某张卡能合法产生该事件且被对手使用”纳入反向资源链；也没有处理取对象/丢弃/除外上限的完整条件分支。
   - **最小起手/多解与引擎重放**：R25.1 也只做了事后对照；本轮未证明/发现少于四张的合法起手路线，也未在真实引擎连续重放跨回合路线。另需卡池/对手卡组与合法副本约束一起纳入，才能谈“魔女的一击起手组合”的通用求解。

---

## 二、架构与实现要点

### 2.1 实体状态与资源守恒

`r252/world.py` 把状态表示为实体 `World`：`DECK/HAND/MZONE/SZONE/GRAVE/REMOVED/EXTRA/FZONE`、实体 `eid`、`cid`、`normal_used`、`used` 次数映射、`events`/`last_events`、`granted`、`restrictions`、`steps`、`opp_field`。`sig()` 对区域、场上的超量素材数、事件窗口、使用次数与 granted `(target, source, cap)` 做状态摘要，供 memo 和顺序搜索去重。

求解器反向维护目标集合（`on_field`、`hand`、`grave`、`event_self`、`event_other`、`field_any`）与计划字段：`planned_field`（计划产出的实体）、`planned_claimed`（已被计划消费/占用的实体）、`grave_produced`、`deck_used`、`used_groups`、`hand_req`、`extra_used`。`provider_state.py` 提供 `clone_state/goal_key/_can_hand/_can_deck/_prio/_schema_limit/_req_possible/_source_pool/_event_match/_pending_on_field`；`provider_effects.py` 提供初始手牌、`self_special`、`revive`、`search` 等逆 provider；`providers.py` 负责通用展开。同一实体不会被重复计入初始手牌/场上/墓地资源；计划中通过 `costs` 消耗的卡（手牌丢弃、卡组送墓、解放、除外的自身 cost、超量取除）会改变对应区域并记录事件；`normal_used` 防止第二次通常召唤；`used` 次数组防止同一限制组重复使用。

### 2.2 素材程序、G1/G2/G3

`backward_setup.py` 通过 `experiments.circular_v2.r251.procedures.procedure(target)` 读取 Xyz/Link/同调/融合程序参数（`kind`、`level`、`count`、`filter`）；`_material_sets` 在卡组合法副本数内枚举等级/过滤匹配的素材多重集（可用 `material_filter`/`material_exclude` 或 G3 的 `material_card` 约束），并按“含赋予来源、目标 setcode 同族、可自特召、初始已存在”的启发式排序，但**不删除候选**，统计里保留 `material_candidates`/`material_sets`/`material_sets_truncated`。G1 由真实引擎的 `xyz_summon` 动作与引擎结果确认；G2 由计划素材满足 procedure/filter 且真实引擎快照的 `overlays` 包含赋予素材确认；G3 由真实引擎同回合连锁探针确认，并检查 `chain_activate.desc_code == 赋予来源卡号`。

### 2.3 顺序、执行与真实引擎回放

反向搜索得到一组无序步骤后，`order.order_steps` 用 `(remaining step keys, world.sig())` memo 做 DFS，把步骤按真实执行效果排列（通常召唤/特召/检索/复活/触发窗口/取除/超量召唤不能任意调换）；`executor.py`+`executor_effect.py` 在 `World.clone()` 上执行，含 `_pay_cost`、`_req_possible`、触发窗口 `_trigger_ok`、场上格子 `_mzone_space`、限制未知谓词守卫与 `_add_grants`。`engine_exec.py` 通过 `r6.continuation.Driver`（`script_source='lua'`、`make_controlled_spec`）驱动真实 ocgcore；`engine_prompts.py`/`prompt_match.py` 将计划步骤翻译为真实提示选择（`activate:cID`、`summon:cID`、`spsummon:cID`、`select:cID@p0:zone:seq`、`chain:`、`effectyn`、`place:`、`position:1` 等），而不是复制历史标签序列。计划 hash 在任何引擎调用之前生成并保存。

### 2.4 真实引擎 G3 探针

`verify.py` 默认在同一回合内执行探针：计划完成后，面对拉普拉斯自己的 Xyz 召唤诱发效果（`SELECT_EFFECTYN`）选择接受；令拉普拉斯取除一个超量素材（可选 `probe_detach_cid` 指定取除对象）；对手手牌有 `59438930` 幽鬼兔，在连锁窗口从手牌发动；我方在 `SELECT_CHAIN` 中选择被赋予的无效效果；引擎出现 `chain_activate`（目标卡、controller 0、`desc_code` 为赋予来源）和 `chain_disabled` 后，确认目标仍存活。`engine_summary.py` 只在 `chain_activate` 的 `desc_code` 匹配赋予来源后置 `g3_granted_negate`；负对照不包含赋予素材时 `SELECT_CHAIN` 不会出现该选项，幽鬼兔结算破坏目标。端回合同样支持旧的 `end_turn` 探针；本轮用幽鬼兔/月之书控制验证了持续期与正负控制。

---

## 三、L1–L7 案例详情

下面每案均列出：目标能力、输入条件、自动推导的初始/卡组资源、反向 trace（摘要）、合法步骤、逐步资源变化、抽象终场/引擎终场、验证级别、未验证条件。完整 trace 见 `results_core.json` 与 `trace_L4.json`。

### L1：既有三素材直接 Xyz

- **目标能力**：`88021907` 块斩机 算子拉普拉斯；G3 要求获得由 `17946349` 斩机 径武作为素材赋予的可响应怪兽/魔法/陷阱效果的无效能力。
- **输入条件**：场地 `36521307` 圆武、`27182739` 西格马、`17946349` 径武；空手牌、空墓地。
- **自动推导资源**：素材多重集由 9 个 Lv4 候选、31 个合法素材集合中选出 `[径武, 西格马, 圆武]`；初始手牌需求 `{}`；卡组消耗 `{}`；额外需求 `{88021907: 1}`。
- **反向 trace**：`on_field(圆武)`→`initial_field`；`on_field(西格马)`→`initial_field`；`on_field(径武)`→`initial_field`；unmet 清空→`order_ok`（order_nodes=2）。
- **合法步骤**：1 步 `xyz_summon(88021907, [17946349, 27182739, 36521307])`。
- **逐步资源**：第 1 步从场地取 3 个 Lv4 实体作为 Xyz 素材，生成拉普拉斯；无通常召唤；额外卡组消耗 1 张目标。
- **终场**：抽象终场 `MZONE:[88021907, mats=[径武,西格马,圆武]]`，`granted negate` 1 个；引擎探针终场为拉普拉斯 `overlays=[27182739,17946349]`（探针先取除了圆武，圆武在墓地），目标存活。
- **引擎验证级别**：`replay_plan` 连续回放 + 同回合 G3 连锁探针：`ok=true, g1_legal_xyz=true, g2_material_condition=true, g3_granted_negate=true, target_survived_probe=true`；`probe.offered/used/negated=true`；`g3_grant_chain_link.desc_code=17946349`。
- **未验证条件**：未测试同一回合多次使用赋予效果的限制；探针只用一个对手连锁（幽鬼兔）；未测试其它对手响应；未单独跑 L1 三素材的删卡子集搜索（但程序要求 3×Lv4，且无其它资源）。

### L2：缺素材时通常召唤径武补齐

- **目标能力**：同上 G3。
- **输入条件**：场地 `36521307`、`27182739`；手牌 `[17946349]`；空墓地。
- **自动推导资源**：需 3 个 Lv4，场地已有 2 个；反向 provider `normal_summon` 从手牌取 `17946349`；`hand_req={17946349:1}`，`deck_used={}`，无额外卡组以外的消耗。
- **反向 trace**：`on_field(圆武/西格马)`→`initial_field`；`on_field(径武)`→`normal_summon(径武)`；`hand(径武)`→`init_hand`，`hand_req={17946349:1}`；`order_ok`（order_nodes=3）。
- **合法步骤**：1) `normal_summon(17946349)`；2) `xyz_summon(88021907, [17946349,27182739,36521307])`。
- **逐步资源**：第 1 步手牌 -1、场地 +1、`normal_used=true`；第 2 步场地 3 素材 → Xyz，额外 -1。
- **终场**：抽象 `MZONE:[88021907, mats=[径武,西格马,圆武]]`，`normal_used_final=true`，无手牌。引擎探针终场拉普拉斯 `overlays=[17946349,27182739]`，圆武在墓地，目标存活。
- **引擎验证级别**：连续回放 + G3 探针：G1/G2/G3 全真，`probe` 全真，`desc_code=17946349`。
- **未验证条件**：未测试额外通常召唤权/其它通常召唤已用状态；未测试一次以上赋予使用；无对手干扰步骤模型。

### L3：多层链（召唤→检索→复活→Xyz）

- **目标能力**：同上 G3。
- **输入条件**：场地 `36521307` 圆武；手牌 `[16360142]` 减武；墓地 `[17946349]` 径武。
- **自动推导资源**：反向从 `on_field(径武)` 找到 `revive` provider `14025912:e1`（方程式）从墓地拉径武；从 `on_hand(方程式)` 找到 `search_trigger` provider `36521307:e2`（圆武触发检索）；`on_field(减武)` 由 `normal_summon(16360142)` 提供；`hand_req={16360142:1}`，`deck_used={14025912:1}`；`event_other` 为 `EVENT_SUMMON_SUCCESS` 且 `same_setcode` 为 `[306]`，来源 `36521307`。
- **反向 trace**：`on_field(圆武)`→`initial_field`；`on_field(减武)`→`normal_summon`→`init_hand(减武)`；`on_field(径武)`→`revive(14025912:e1)`；`hand(方程式)`→`search_trigger(36521307:e2)`；`event_other(EVENT_SUMMON_SUCCESS, same_setcode=[306], source=圆武)`→`event_matched`；`grave(径武)`→`initial_grave`；`order_ok`（order_nodes=5）。搜索统计 289 节点，2 个解，首解节点 10。
- **合法步骤**：1) `normal_summon(16360142)`；2) `trigger(36521307:e2, source_zone=MZONE, search=[14025912])`；3) `activate(14025912:e1, targets=[17946349])`；4) `xyz_summon(88021907, [17946349,16360142,36521307])`。
- **逐步资源**：1) 减武手牌→场地，通常召唤已用；2) 圆武触发，卡组方程式→手牌（圆武留场复用）；3) 方程式发动，径武墓地→场地（方程式自身进墓地）；4) 3 只场地怪兽→拉普拉斯，额外 -1。
- **终场**：抽象/引擎：拉普拉斯 `overlays=[16360142,17946349]`（探针取除圆武），墓地 `[14025912,36521307]`，目标存活，G3 granted negate。`normal_used_final=true`。
- **引擎验证级别**：连续回放 + G3 探针：G1/G2/G3 全真，`probe.offered/used/negated=true`，`desc_code=17946349`。
- **未验证条件**：未在计划中途加入对手干扰（如无效圆武触发或无效方程式）；未测试同回合多次赋予使用；第二解（自特召减武）未选为主计划，未逐个引擎验证所有解（结果中记录 2 个解，selected 为上述路线）。

### L4：固定五卡手牌、无提示、最小起手（主验收）

- **目标能力**：同上 G3。
- **输入条件**：空场、空墓地、空额外场地；固定五张真实手牌 `[36521307 圆武, 27182739 西格马, 17946349 径武, 87804365 超阶乘, 14025912 方程式]`；无顺序/素材/中间步骤提示。
- **自动推导资源**：`hand_req={36521307:1, 17946349:1}`（2 张），`deck_used={16360142:1}`（自动从卡组送墓的减武，作为圆武 e1 的 cost），`extra_used={88021907:1}`；其余三张手牌 `27182739/87804365/14025912` 留在手牌，不参与计划。`selected.metrics.specified_hand_count=2`、`remaining_hand={27182739:1,87804365:1,14025912:1}`，相对 R25.1 五卡路线 `cards_saved_vs_r251=3`。
- **反向 trace**：
  - `on_field(圆武)` ← `self_special(36521307:e1, source=HAND, cost=16360142)`，unmet 剩 `on_field(径武)/on_field(减武)/hand(圆武)`；
  - `hand(圆武)` ← `init_hand`，`hand_req={36521307:1}`；
  - `on_field(减武)` ← `revive(17946349:e1, source=径武, target=减武)`，unmet 加入 `grave(减武)`、`on_field(径武, reuse)`、`event_self(EVENT_SUMMON_SUCCESS, 径武)`；
  - `event_self(径武, EVENT_SUMMON_SUCCESS)` ← `defer_event`；
  - `on_field(径武, reuse)` ← `normal_summon(径武)`，unmet 加入 `hand(径武)`；
  - `hand(径武)` ← `init_hand`，`hand_req={36521307:1,17946349:1}`；
  - `grave(减武)` ← `planned_grave(16360142)`（由圆武 cost 产生）；
  - `on_field(径武)` ← `claim_planned`；`event_self` 由计划 event 满足；`order_ok`（order_nodes=35）。
  - 搜索统计：`material_candidates=9`，`material_sets=31`，`nodes=1679`，`leaves=6`，`solutions=3`，`first_solution_node=82`，`order_nodes=35`，`budget_exhausted=false`。
- **合法步骤**：
  1) `activate(36521307:e1, source_zone=HAND, costs=[{cid:16360142, zone:DECK}])`（圆武自特召，cost 将卡组减武送墓）；
  2) `normal_summon(17946349)`（径武通常召唤，占通召权）；
  3) `trigger(17946349:e1, source_zone=MZONE, targets=[16360142])`（径武触发复活墓地减武）；
  4) `xyz_summon(88021907, [17946349,16360142,36521307])`。
- **逐步资源**：
  | 步骤 | 操作 | 资源变化 |
  |---|---|---|
  | 1 | 发动圆武 e1 | 圆武手牌→场地；减武卡组→墓地；无需通常召唤 |
  | 2 | 通常召唤径武 | 径武手牌→场地；通常召唤权消耗 |
  | 3 | 径武 e1 触发 | 墓地减武→场地；径武留场复用 |
  | 4 | Xyz 拉普拉斯 | 场地径武/减武/圆武→素材，额外 -1；终场获得 negate |
- **终场**：抽象 `MZONE:[88021907, mats=[径武,减武,圆武]]`、`hand={西格马,超阶乘,方程式}`、`grave={}`；引擎探针取除圆武后终场 `MZONE:[88021907, overlays=[17946349,16360142]]`、手牌 `[27182739,87804365,14025912]`、墓地 `[36521307]`，目标存活。
- **引擎验证级别**：`plan_hash_pre_engine=0047b32e8a6a2647c6f407255600acff68185b93a9675ace847250f0b314da89` 在引擎前保存；完整五张手牌 `replay_plan` 连续回放 + G3 探针：`ok=true, g1=true, g2=true, g3=true, target_survived=true`，`probe.offered/used/negated=true`，`desc_code=17946349`；另外只用 `hand=[36521307,17946349]` 两卡子集再次引擎验证，`subset_only_verification={"ok": true, "g3": true}`。两条验证均使用真实引擎。
- **未验证条件**：未测试在抽卡阶段之外的其它时机；未测试对手在 setup 阶段响应（本轮只在终场探针连锁一次幽鬼兔）；未测试赋予效果同回合二次使用；三张剩余手牌被证明在计划中未使用（步骤/`hand_req`/metrics），但不排除它们在其它未选解中的作用；L4 的 3 个抽象解没有逐个引擎回放，只验证了选中计划和两卡子集。

### L5：无手牌输入自动推理最小起手（主验收，带限定）

- **目标能力**：同 G3。
- **输入条件**：仅卡组（40 主/15 额外合法），空场、空墓地，不指定手牌；`hand=None`，按最大手牌 k=1..5 搜索。
- **自动推导资源与结果**：
  - **k=1**：`nodes=19938`，`solutions=0`，`budget_exhausted=false`，穷举无解。
  - **k=2**：`nodes=115667`，`solutions=11`，`distinct_hands=5`，`budget_exhausted=false`，穷举。五种两卡手牌见第 6 问；每种的计划引擎 G3 均验证通过（`results_l5.json.pair_verified`：5/5 `verify_ok=true, g1=true, g2=true, g3=true, target_survived=true`）。单卡检查：`16360142`、`17946349`、`27182739`、`36521307`、`57160136` 五个单卡全部 `ok=false`（节点 664–2387，未耗尽预算），因此两卡解在建模范围内不可移除。
  - **k=3**：预算 120000、解上限 400 触发；400 个抽象解、98 种手牌（不是穷举）。过滤掉包含两卡最小解的手牌后找到 19 个三卡最小候选（候选来自截断搜索，不声称完整）；抽样引擎验证两种：`[3723262,16360142,57160136]` 与 `[3723262,36521307,57160136]`，均 G1/G2/G3 通过；逐一删掉其中任意一张得到的三组二卡子集全部抽象 `ok=false`（预算充足、未耗尽），是该建模范围内的不可移除证据。
  - **k=4**：预算 60000、解上限 200 触发，89 种手牌（截断）；抽样的两个四卡手牌（`[3723262,16360142,27182739,57160136]`、`[3723262,16360142,36521307,57160136]`）删去任意单卡后至少一个子集仍可解，标为 `reducible=true`。
  - **k=5**：同样 200 解上限返回较小 `hand_req`，没有从截断集合中直接得到五卡最小手牌；因此做了显式补全测试：取已验证的三卡手牌 `[3723262,16360142,57160136]`，加两张卡组填充 `[10045474 无限泡影, 14025912 斩机方程式]` 组成五张；填充卡不在 `hand_req`、不出现在任何步骤字符串中，计划运行后五张里的两张填充仍留在 `hand`（`fillers_remain_in_hand=true`）；三卡与五卡两种输入经引擎连续回放 + G3 探针均通过（`minimal_verify.g3=true`、`five_card_verify.g3=true`）。
- **反向 trace / 逐步资源**：两卡解例如 `{圆武, 减武}` 的 trace 与 L4/L3 类似（圆武自特召送墓卡组径武/减武 → 通常召唤/特召 → 检索/复活 → Xyz），完整 trace 在 `results_core.json` 各 `solutions_brief` 与 `results_l5.json`；三卡解 `[男巫@火灵天星, 减武, 电脑网挖矿]` 的步骤为：发动电脑网挖矿丢弃男巫检索径武 → 通常召唤径武 → 径武触发复活墓地男巫 → 发动减武自特召 → Xyz `[径武, 男巫, 减武]`；逐步资源满足实体守恒（手牌男巫由挖矿 cost 送墓，再由径武复活；减武从手牌自特召；径武通召）。
- **终场**：选中两卡/三卡计划均得到 `88021907` 拉普拉斯且 `granted` negate；引擎探针终场目标存活、墓地保留探针取除的圆武或径武等。
- **引擎验证级别**：五种两卡手牌全部连续回放 + G3 探针通过；两种三卡最小手牌通过；五卡补全的三卡/五卡对照通过。未运行引擎的仅有 k=4/5 截断搜索里的其余手牌。
- **未验证条件**：k=3/4/5 不是穷举；五卡补全测试是构造性的“已验证三卡 + 两张未用填充”，不是从 75830 个五卡多重集合中自动搜索五卡最小解；未测试未建模限制/锁、对手干扰和同回合二次赋予。L5 的“不可移除”只相对于本轮的 schema/provider 模型和预算设置，不是对所有真实规则的形式化最小性证明（例如未建模效果可能提供更短路线）。

### L6：扩池（合法多一张新卡）

- **目标能力**：同 G3。
- **输入条件**：原 40 主/15 额外卡组，加一张合法副本 `80965043` 斩机 加武 → 41 主/15 额外；无手牌，max_hand=2；目标是看新卡是否进入推导手牌。
- **自动推导资源**：求解器在扩池后发现新卡手牌 `{80965043:1, 36521307:1}`；固定该手牌再解得到计划：`activate(36521307:e1, cost=[{cid:17946349, zone:DECK}])` → `normal_summon(80965043)` → `trigger(36521307:e2, search=[14025912])` → `activate(14025912:e1, targets=[17946349])` → `xyz_summon(88021907,[17946349,36521307,80965043])`。资源变化：圆武手牌自特召并送墓卡组径武；加武通召；圆武检索方程式；方程式复活墓地径武；三只场地怪兽 Xyz。
- **终场**：G3 探针通过并记录取除对象为圆武（`detached=select:c36521307@p0:132:0`）、赋予链 `desc_code=17946349`；该简化验证记录未保存完整 final 快照，`results_core.json` 中计划素材为 `[17946349,36521307,80965043]`。
- **引擎验证级别**：固定手牌计划的真实引擎回放 G1/G2/G3 全真（`new_card_hand_verification.ok=true`）。
- **未验证条件**：无限手牌搜索 `nodes=150000`、`budget_exhausted=true`、15 个解，不是穷举；只加了一张卡，未测试其它卡池/多副本；新卡的合法副本数由 YDK 固定 1 张；未逐一引擎验证扩池的其它 14 个解。

### L7：目标无关的能力发现

- **目标能力**：通用目标 “获得一个能响应怪兽/魔法/陷阱效果的无效效果（negate, scope=omni）”，不指定拉普拉斯/径武作为输入。
- **自动推导资源**：`G.infer_goals(deck, "negate", "omni")` 扫描额外卡组 Xyz 程序与主卡组 `grant_sources`，得到 `85692042` 块斩机 算子达朗贝尔和 `88021907` 块斩机 算子拉普拉斯，两者 `granted_by=17946349`（径武），`goal_level=G3`。
  - 对 `85692042`：max_hand=2 推理；选中手牌 `{27182739 西格马, 17946349 径武}`，步骤 `activate(27182739:e1, source HAND)`（西格马自特召）→ `normal_summon(17946349)` → `xyz_summon(85692042,[17946349,27182739])`。`nodes=20487`，20 解，`budget_exhausted=false`，1.333s。引擎探针 G1/G2/G3 全真，`probe.offered/used/negated=true`，`desc_code=17946349`；`overlay_selected="select:c87804365@p0:1:0"`，探针取除 `[27182739,17946349]` 后目标存活。
  - 对 `88021907`：max_hand=2 推理；选中手牌 `{36521307 圆武, 17946349 径武}`，步骤同 L4（卡组送墓减武）；`nodes=80000`，11 解，`budget_exhausted=true`，6.432s；引擎 G1/G2/G3 全真，`desc_code=17946349`。
- **终场**：两个目标各自站场并带 `granted` negate；引擎探针终场目标存活（达朗贝尔的探针取除素材后仍存活；拉普拉斯同 L4）。
- **引擎验证级别**：两个目标的选中计划均真实引擎连续回放 + G3 探针通过。
- **未验证条件**：目标发现只覆盖 Xyz 额外卡组目标 + `negate`/`omni` 范围；不覆盖融合/同调/连接目标、其它能力或 scope；`88021907` 搜索未穷举；两个目标的起手/中间步骤未逐一验证所有解。

---

## 四、引擎证据与正负控制（`results_negatives.json`）

| 控制 | 计划/输入 | 结果 |
|---|---|---|
| 正对照 `positive_same_turn` | 圆武 + 径武手牌，计划送墓减武→通召径武→复活减武→Xyz | G1/G2/G3=true，目标存活=true，`probe.offered/used/negated=true`，`grant_link.desc_code=17946349`，探针事件含 `chain_activate(88021907, desc_code=17946349)`、`chain_disabled` |
| `detach_diamond_then_use` | 同上，探针先取除径武 | G3=true，目标存活=true；说明赋予已登记在目标上，素材取除不撤销 |
| `no_diamond_material` | 不用径武做素材，用 `[西格马, 圆武, 减武]` Xyz | 引擎成功 Xyz（G1=true），但探针 `offered=false`、`negated=false`，幽鬼兔破坏拉普拉斯，终场双方场地空 |
| `diamond_on_field_not_material` | 场上额外有径武但不作为素材 | Xyz 成功，但 `offered=false`、拉普拉斯被破坏，径武留在场上 |
| `diamond_revive_then_grant` | 先用径武复活效果再作素材 | G1/G2/G3=true，目标存活=true，赋予链 `desc_code=17946349` |
| `end_turn_expired_probe` | 正对照计划后结束回合，对手月之书 `14087893` | `offered=false, used=false, negated=false` |
| `same_turn_use_count` | 同回合第二次使用赋予 | **未做真实引擎测试**；仅记录 raw Lua `e1:SetCountLimit(1)` 证据，报告不把它算作已验证结论 |

---

## 五、反例驱动通用修复（`results_repair.json`）

- 从卡组主卡中按 schema 自动生成带 `unmodeled` 要求的候选探针，再加两个已知有效探针；共有 3 个候选。
- `unmodeled_30118811_e1`：要求 filter 含未建模 `IsSummonLocation`；旧策略 `allow_unmodeled=True` 判抽象可执行，真实引擎回放 `plan_step_not_offered`；新规则拒绝未知 unmodeled 谓词，抽象 `requirement_failed`，与引擎一致。
- `valid_36521307`、`valid_27182739`：新旧策略均判可执行且引擎成功。
- 一致率：修复前 `0.6667` → 修复后 `1.0`；`engine_rejected=1`，`repaired_candidates=1`。约束作用域为全部卡/schema，不是卡号特判；`GetSequence` 作为已知近似保留放行。
- 仍未修复：留出测试暴露的额外卡组类型锁（held-out 中为西格马自特召后的 Cyberse-only 锁）尚未进入抽象 state/provider/executor 规则；目前 held-out 通过引擎拒绝后的重规划选择合法解，不把它算作“锁已建模”。

---

## 六、留出 Xyz 泛化（`results_heldout.json`）

- 目标：`84013237` No.39 希望皇 霍普，procedure `{kind: xyz, level: 4, count: 2}`；卡组 40 主 + 15 额外（含目标，合法范围内）；冻结算法不变，仅配置层换目标与额外卡组。
- `field_two_materials`：478 节点，1 次尝试通过；计划 `xyz [西格马, 圆武]`；引擎 G1 合法、2 素材。
- `field_one_missing_material`：992 节点；先选西格马自特召→Xyz 被引擎拒（`plan_step_not_offered`，Cyberse-only 额外卡组锁）；第二次通常召唤西格马→Xyz 通过（`attempts=2`，`rejected=1`）。
- `full_five_card_hand`：1781 节点；前两个含西格马自特召的抽象计划被引擎拒，第三个 `圆武（送墓卡组减武）→通常召唤径武→Xyz [径武,圆武]` 通过（`attempts=3`，`rejected=2`）。
- `full_deck_infer_hand`：max_hand=2，16896 节点、`budget_exhausted=false`；27 种不同手牌；验证样例 `{57160136 电脑网挖矿, 3723262 男巫@火灵天星}` 计划 `电脑网挖矿丢男巫检索径武 → 通召径武 → 径武复活男巫 → Xyz [男巫,径武]`，引擎 G1/G2 通过。
- 缺失通用机制：自特召对额外卡组特召的种族锁（本 held-out 中为西格马）未传播到 `World.restrictions`/executor/provider；另有多个解未全部引擎验证；本例未做 G3 探针（留出只测 Xyz 素材合法性）。

---

## 七、性能对比与预算敏感度（`results_perf.json`）

反向与纯正向使用同一 schema/executor，正向 BFS 预算 2000、max_depth 8：

| 场景 | 反向节点 | 反向耗时(s) | 正向节点/动作 | 正向冷耗时(s) | 正向热耗时(s) | 反向 vs 正向 |
|---|---:|---:|---:|---:|---:|---|
| L1 场地三素材 | 245 | 3.819 | 2 / 6 | 0.895 | 0.000 | 正向更快；反向含 schema 冷加载 |
| L2 场地2+手牌1 | 642 | 0.036 | 5 / 20 | 0.001 | 0.001 | 正向更快 |
| L4 两卡 | 3048 | 0.195 | 24 / 113 | 0.007 | 0.007 | 正向更快 |
| L4 五卡 | 1679 | 0.099 | 36 / 169 | 0.140 | 0.009 | 冷反向略快；热正向更快 |

两者选中计划均经真实引擎验证 G1/G2/G3 通过（L1/L2/L4；正向 `verification.engine_ok=true`）。

- 预算敏感度 `L4_five_card`：500 节点已得到 3 解、首解节点 82、`budget_exhausted=true`；1000 同；5000 与 30000 节点 1679 完整结束、`budget_exhausted=false`（说明首解很早，但完整枚举需要 1679 节点）。
- 预算敏感度 `L5_infer_k2`：2000/10000 节点均 0 解且预算耗尽；50000 节点获得 11 解、5 种手牌并预算耗尽（3.173s）；150000 节点 115667 节点完整结束、`budget_exhausted=false`（7.584s）。
- 手牌组合空间：40 张主卡（25 种不同卡）的合法初始手牌多重集合数为 k=1:25、k=2:310、k=3:2545、k=4:15575、k=5:75830；本轮没有对 k=5 全空间枚举。
- 候选/拒绝比：L4 搜索 `provider_candidates=1648`、`expansions=1656`、`leaves=6`、`solutions=3`；L1 `material_candidates=9`/`material_sets=31`；held-out 1 个缺素材 case `attempts=2` 中 1 个被引擎拒、五卡 case `attempts=3` 中 2 个被拒不合法；repair 3 候选 1 个引擎拒绝。报告不把这些比例外推为全池合法率。
- 结论：小固定状态下纯正向 BFS 的节点更少；反向求解的优势在于手牌推理/最小化与计划依赖 trace（L4 从五卡推导两卡，L5 证明单卡无解并找出五种两卡起手），而不是在每个小状态上节省节点数。冷启动时间包含首次 schema/Lua 解析，热运行差异明显。

---

## 八、隔离与冻结审计（`results_audit.json`）

- 被扫描的 13 个通用求解模块：`backward.py`(158 行)、`backward_setup.py`(154)、`providers.py`(96)、`provider_state.py`(121)、`provider_effects.py`(199)、`executor.py`(126)、`executor_effect.py`(181)、`world.py`(170)、`order.py`(62)、`schema.py`(141)、`grant_rule.py`(22)、`goals.py`(42)、`prompt_match.py`(114)。
- 禁用卡号（拉普拉斯/径武/圆武/西格马/减武/加武/方程式/超阶乘/无限泡影/达朗贝尔/霍普/幽鬼兔/月之书等）与禁用文本（卡名、字段名、`engine_lab`、`ROUND251`、`LAPLACE_SCRIPT`、`ZHANJI_REVERSE`、`historical` 等）均为 **0 命中**；`isolated=true`。
- `freeze_manifest_sha256 = 94bbde60d94442a2ccfaaa264fa09bac0af7624bed9a4119bd2b23ea42f0795e`（13 个文件的 SHA-256 组合哈希）。
- 卡号/卡名只出现在测试 runner 配置与实验脚本（`runner.py`、`heldout.py`、`negatives.py`、`perf.py`、`test_r252_core.py`），属于用户允许的“目标/卡池/测试输入配置”；通用求解器读取的是 DB 身份、V2/raw Lua 和自动推导的约束。
- 没有读取 `engine_lab` 成功序列、没有从历史轨迹提取答案；引擎只做计划逐步回放/合法性和探针判定，不充当 DFS 来找路线。需要保留的限制：静态审计无法证明语义层面绝无间接泄漏；本轮未发现硬编码或成功轨迹引用。

---

## 九、P0 / P1 / P2 结论

- **P0（已达成）**：真实卡片多层反向资源求解器；L4 固定五卡手牌无提示推导出两卡最小计划并用真实引擎连续回放；L5 无手牌输入自动推导起手；ocgcore 连续回放；真实赋予效果取得并实际无效对手连锁。
- **P1（部分达成）**：更少资源替代路线（L4 两卡 vs 五卡；L5 五种两卡起手）；资源泛化（场/手/墓/卡组/检索/复活/自特召）；自动反例修复（未知 unmodeled 谓词已通用修复；额外卡组锁仅引擎重规划回退，未进入抽象模型）；冻结留出 Xyz（四 case 通过但两 case 依赖引擎过滤，且未建模锁）；性能对比（反向与纯正向均有数据，真实结论为互补）。
- **P2（部分）**：扩大卡池（L6 41 主 + 1 合法新卡，找到并验证新卡手牌，但搜索预算耗尽、非穷举）；目标无关能力发现（L7 自动推出两个 Xyz negate 目标并验证，但只覆盖 negate/omni + Xyz，范围有限）。
- 未以手写回放/只给资源需求/不可执行计划/人工挑中间步骤/前向穷举全部五张手牌冒充完成：L4 有预引擎哈希与引擎回放；L5 只对 k=1/2 穷举，明确 k=3/4/5 截断且未枚举 75830 个五卡多重集合。

---

## 十、未解决机制与后续

1. **额外卡组锁/限制传播**：需要把自特召产生的类型锁写入 `World.restrictions`，让 provider/顺序执行器在选择与执行计划时拒绝锁定的目标素材；当前 held-out 靠引擎重规划。
2. **持续效果/赋予的回合与次数语义**：G3 赋予的 `SetCountLimit(1)` 同回合二次使用和结束阶段失效仅部分验证（结束阶段已有负探针；同回合次数未引擎测试）；抽象 grant 尚未完整带持续时间/次数。
3. **对手侧与跨回合**：魔女的一击所需的对手召唤/连锁无效事件、`trap_ready`、盖放回合、跨回合规划、对手策略和响应窗口尚未建模。
4. **Lua/V2 全语义覆盖**：未建模过滤（`IsSummonLocation` 等）、多段程序效果、复杂条件、融合/同调/连接目标的完整反向 provider；L6/L7 搜索仍受预算/解上限。
5. **最小性证明范围**：L5 的不可移除只在当前 schema/预算下成立；k=5 显式补全不是全空间五卡搜索；未证明所有可能真实规则下的全局最小。
6. **全池规模**：本轮只在斩机卡组与留出霍普配置上验证，没有全池 14810 卡反向求解或全卡组性能基准；L6 只扩到 41 张主卡 + 1 张新卡。

---

## 十一、文件与证据索引

- 求解器与执行器：`experiments/circular_v2/r252/{world,providers,provider_state,provider_effects,backward,backward_setup,order,executor,executor_effect,schema,grant_rule,goals}.py`
- 真实引擎：`engine_exec.py`、`engine_prompts.py`、`engine_summary.py`、`prompt_match.py`、`verify.py`
- 实验与 CLI：`runner.py`、`l5_runner.py`、`negatives.py`、`repair.py`、`heldout.py`、`perf.py`、`audit.py`、`cli.py`、`solve.py`
- 结果：`experiments/circular_v2/r252_results/{results_core,results_l5,results_negatives,results_repair,results_heldout,results_perf,results_audit}.json`、`trace_L4.json`、本报告
- 测试：`experiments/circular_v2/tests/test_r252_core.py`（8 项）；全套 `345 passed`。
