# R25.7 数学模型：状态、事件、等价与四类评价域

本文是 `experiments/circular_v2/r257/` 中实现的数学定义。所有符号与代码函数一一对应。

## 1. 状态与观察

**定义 1（游戏状态）** 状态 `s` 是有限记录（schema `r257_state_v1`，`state.py`）：

```
s = (turn, phase, active, players[0..1], chain, constraints)
players[i] = (lp_i, hand_i, mzone_i, szone_i, grave_i, banished_i,
              banished_positions_i, extra_i, extra_faceup_i, deck_count_i,
              deck_order_known_i)
constraints = (normal_summon_activity, flags, restrictions, blocked_effects)
```

`mzone_i/szone_i` 的每个条目是 `(code, sequence, position, disabled, overlays)`。
`state.from_snapshot` 从真实 ocgcore `snapshot2()` 构造状态；`validate_state` 检查字段完整。

**定义 2（物理卡牌数）** 对玩家 `i`：
`P(s,i) = |hand_i| + |mzone_i| + |szone_i| + |grave_i| + |banished_i| + |extra_i| + |extra_faceup_i| + deck_count_i`。
这是区域内卡牌对象的计数，具有可加性（`state.physical_card_count`）。它**不是**牌效，也不是可用资源数。

**定义 3（观察）** 对观察者 `o ∈ {0,1,"public","omniscient"}`，`O_o(s)`（`observe.observe`）遮蔽：
- 非 `o` 的手牌内容（保留 `hand_count`）；
- 非 `o` 且里侧表示的场上卡（`position & 0x0A != 0`，保留槽位与里外状态）；
- 里侧除外的卡（保留数量）；
- 对手卡组顺序（仅 `deck_count`；`deck_order_known` 只在自己一方允许时使用）。

`observation_digest(O_o(s))` 是观察等价类的可哈希代表：摘要相同 ⇔ 观察者不能区分。

## 2. 动作、事件与转移

**定义 4（合法动作）** `A(s)` 是对局空闲提示（`SELECT_IDLECMD`）或连锁提示（`SELECT_CHAIN`）中引擎给出的标签集合，经 `actions.parse_label` 解析为
`Action(kind, actor, card, location, sequence, desc)`。`kind ∈ {summon, mset, sset, activate, spsummon, set, select, place, position, pass, other}`。
`legal_action_count` 只统计非 `pass` 的卡牌动作，不把 `to_ep/to_bp/shuffle_hand/no_chain` 当作资源。

**定义 5（状态转移与事件）** 一次动作 `a` 把 `s` 送到 `s'` 并产生事件序列 `E(s,a)`（`events.normalize`）：
`activate, resolve, negate_activation, negate_effect, chain_end, summon_attempt, summon, special_summon_attempt, special_summon, move, destroy, send_grave, banish, return_hand, return_deck, return_extra, draw, pay_lp, damage, recover, lp_update, attack_declared, battle, win, set, position_change, attack_disabled, field_disabled, new_turn, new_phase`。

由真实引擎标定的负向事件映射（D6 案例）：

| 引擎原始事件 | R25.7 语义 | 实例 |
|---|---|---|
| `chain_negated` | `negate_activation`（发动被无效） | 神之宣告/天罚/屋敷童 |
| `chain_disabled` | `negate_effect`（效果被无效） | 灰流丽/无限泡影/骷髅大王 |
| `summoning` 后无 `summoned`，且该卡 MZONE→GRAVE | `summon_negated`（启发式） | 神之宣告无效通常召唤 |

`classify_negations` 输出 `summon_negated / special_summon_negated / activation_negated / effect_negated / negator_codes / negated_codes`。召唤无效在引擎里不产生 `chain_*` 事件，这一启发式是本轮实测出的已知边界（见 §7 限制）。

## 3. 状态等价：行为双模拟

**定义 6（强双模拟）** 设带标签转移系统 `(S, →, u)`，`u(s) ∈ {win, lose, draw, None}`。等价关系 `~` 是强双模拟当且仅当 `s ~ t` 蕴含：
1. `u(s) = u(t)`；
2. 对每个 `(a, e, s')` 满足 `s --(a,e)--> s'`，存在 `t'` 使 `t --(a,e)--> t'` 且 `s' ~ t'`；
3. 反向同理。机会节点按概率分布匹配。

`equivalence.partition_refinement` 从初始划分 `B_0(s) = u(s)` 出发迭代
`B_{k+1}(s) = ( u(s), multiset{(a, e, B_k(s')) : s --(a,e)--> s'} )`
直到划分稳定；稳定划分是**最粗**强双模拟，`bisimilar(s,t) ⇔ B(s)=B(t)`。
`outcome_equivalent` 是更弱的可达终局集合相等，不能替代双模拟作为合并条件。

**命题 1** 双模拟是等价关系；在任意概率公平博弈中，`s ~ t` ⇒ 对任意对手策略 `σ` 有 `V_σ(s) = V_σ(t)`（按双方动作/事件/终局标签归纳即可）。

**反例 1（同区域不同行为）** D6 中 `d6_activation_negated_spell` 与 `d6_effect_negated_no_witch` 的双方卡牌集合相同、仅无效类型不同：前者产生 `chain_negated`，魔女的一击在下一连锁可发动；后者产生 `chain_disabled`，魔女的一击完全不被提供。按区域卡牌判定等价会错误合并两个未来行为不同的状态。玩具反例 `E1` 同样：两状态同观察标签但动作后继终局不同，`partition_refinement` 将其分开。

## 4. 四类评价域

对有限概率博弈 `G`（状态节点为 chance / decision / terminal，`regimes.py`）：

### R0 无对手交互
对手无决策节点（或对手行为固定）。`solo(G,s)` 输出：
- 可达终局集合 `Out(s) = {u(t): t 从 s 可达}`；
- `win_prob(s) = max_π E[1{u=win}]`（π 为仅依赖观察信息的策略；路径成环记 0）；
- `guaranteed_win_prob(s) = max_π min_{chance分支} 1{u=win}`；
- `sure_win(s) ⇔ guaranteed_win_prob(s) = 1`。

无 chance 时退化为确定性结果（单个终局集合），有 deck 抽牌 chance 时为条件概率（给定已知卡组多重集上的均匀抽样）。

### R1 指定对手状态
对手在指定状态 `s_opp` 有决策。对手纯策略集合 `Σ_1` 是各观察信息集（`obs_key`，默认状态自身；有 `obs` 时同一键的决策共享动作）上合法动作的笛卡尔积（`pure_strategies` 上限 8192）。
对 `σ ∈ Σ_1`：`V_σ(s) = best_response(s, σ)`（我方知道 `s` 并最优回应，对手按 `σ` 行动）。
- 收益区间 `I(s) = [min_σ V_σ(s), max_σ V_σ(s)]`；
- 对抗价值 `minimax(s) = min_σ V_σ(s)`，`sure_win(s) ⇔ minimax(s)=1`；
- 支配：`s ⪰_R1 t ⇔ ∀σ V_σ(s) ≥ V_σ(t)`，严格版本至少一个 `σ` 严格大于。`dominates` 返回见证下标。

### R2 指定对手卡组
对手卡组给定但顺序未知：抽牌/送墓等为 chance 节点（从卡组多重集按比例），对手决策仍在各自信息集。`r2_game(deck)` 即此类：`V_σ(s)` 已对抽牌取期望，`I(s)`、`maximin`、支配定义同上。固定对手卡组后 `maximin(s)` 与 `maximin(t)` 可随卡组改变而翻转（玩具 `r2_fixed_deck`：combo_heavy 下 s 0.667 > t 0.333，attack_heavy 下 s 0.333 < t 0.667）。

### R3 任意合法对手行为
对手模型族 `𝓜`（所有合法对手卡组、状态与策略）。对 `s,t`：
`s ⪰_R3 t ⇔ ∀M ∈ 𝓜, ∀σ ∈ Σ_1(M): V^M_σ(s) ≥ V^M_σ(t)`。
`sure_win_R3(s) ⇔ ∀M,∀σ: V^M_σ(s)=1`。`family_compare(G_list,s,t)` 在有限模型族上实现；R3 是预序（自反、传递），未必全序（见反例 2）。

### 四域可得到的结论对比

| 域 | 给定信息 | 可得到的量 | 能否得到确定性结果 | 能否得到条件概率 | 能否得到收益区间 | 能否得到支配关系 | 能否得到对抗价值 |
|---|---|---|---|---|---|---|---|
| R0 | 无对手决策 | Out(s), win_prob, sure_win | 是（无 chance） | 是（有 chance） | 平凡 [v,v] | 集合包含/支配 | = win_prob（无对手） |
| R1 | 对手状态 | profile V_σ | 仅当无 chance | 是 | 是 [min,max] | 是（逐策略比较） | minimax(s) |
| R2 | 对手卡组 | profile V_σ（含抽牌期望） | 否（有抽牌 chance） | 是 | 是 | 是 | maximin(s) |
| R3 | 任意合法对手 | 模型族 profile | 否 | 不能（无分布） | 是（全局 min/max） | 是（族支配） | 保证值（sure_win） |

### 存在性、唯一性、可计算性与适用性（C13 修正后的区分）
1. **数学定义存在性**：四域均有明确定义；R1–R3 的 `V_σ`、`I(s)`、`⪰` 是有限博弈树上的集合论函数。甚至“统一标量”在存在性层面也总可定义（例如常函数，或在支配预序上取一个全序扩张）；因此不能声称“所有通用标量评价函数不存在”。
2. **唯一性**：不存在由规则唯一决定的全序标量。反例 2（翻转与不可比）：`s` 与 `t` 在 combo 模型 `s>t`；在 beatdown 模型 `t>s`；在 hybrid 模型中 `s,t` 不可比（profile `[0,1,1]` vs `[1,0,1]`）。任何标量若同时拟合 combo 与 beatdown 的两两比较会自相矛盾；若只要求保持支配关系，则不可比状态允许任意线性扩张，故不唯一。
3. **可计算性**：有限小游戏可精确求解（本轮玩具游戏全部精确）；完整游戏王状态空间（双方卡组顺序、隐藏信息、循环、连锁、数千种卡）本轮没有、也不声称已完成求解器。未证明判定问题不可判定，也未证明其复杂度下界；已观察到的障碍是状态空间规模与规则覆盖，而不是已证明的不可计算性。
4. **是否符合研究需求**：标量会丢失对手模型信息（对同一卡组在不同对手/不同局面给出相反顺序）；偏序 + profile/区间保留了可证伪的比较。若下游必须单值排序，需额外假设（对手模型/分布或偏好权），不在本轮引入。

## 5. 牌效与可加性

**定义 7（卡牌价值，非标量形式）** 给定基准卡组/状态 `D` 与卡 `c`，其价值是下列对象的集合（或差分向量）而不是单个数：
`Δ_c(D) = (V_σ(D ∪ {c}) - V_σ(D))_{σ ∈ Σ_1}`（R1/R2），或对应的支配关系变化与区间变化。

**命题 2（卡牌数量可加，卡牌价值一般不可加）** `P(s,i)` 对区域并是加性计数；但价值不满足
`Δ_{a+b}(D) = Δ_a(D) + Δ_b(D) + cross(a,b,D)`。
- 玩具 `duplicate_game(5,2,n)`：n=0..3 的胜率 0, 0.4, 0.7, 0.9，边际 0.4, 0.3, 0.2（递减；同卡在手中冗余）。
- 玩具 `synergy_game(6,2,nA=1,nB)`：A 的边际 0.0667→0.1333→0.2（随 B 增加而增加；组合依赖）。
- R25.6 实测：斩机方程式 0→3 张 target 边际 0.198, 0.0218, 0.0017；手坑概率每加一张 -0.0416/-0.0478/-0.0547（lexicographic 下牺牲）。
因此任何把卡牌价值写成逐卡常数的线性模型都不满足一般性；`cross` 项需要状态/组合信息。

## 6. 资源转换、生命值与伤害

**定义 8（资源转换）** 一次转换是状态转移 `s → s'`，其资源变化向量为
`Δres = (Δlp_0, Δlp_1, Δhand, Δmzone, Δszone, Δgrave, Δbanished, Δdeck, Δextra)`。
不存在固定兑换率；价值只在终局 `win/lose` 下定义。

**命题 3（生命值兑换依赖边界）** Heatsoul（D3）：支付 1000 LP → 抽 1 张（LP 8000→7000 合法且继续）；支付后 LP≤2000 → 可除外自身并从额外特召 Link≤3 电子界（LP 1500→500 执行了额外特召）；LP=1000 时支付到 0 立即产生 `win(player=1)`，后续抽卡/特召虽执行但已输。相同“1000 LP 换 1 抽”在三条状态上的值分别为正收益/带额外出口/立即死亡，说明不能用固定 LP-卡牌汇率。

**命题 4（伤害与攻击力总和非充分）** 3 张青眼白龙（D2）：
- 在场上、对手空场、LP 8000：3 次直击 9000 伤害 → `win(player 0)`，最终 LP -1000。
- 在手牌（无祭品）：无青眼动作可做（只提供 2 张通常怪兽的动作）；在墓地：无任何动作。
- 对手有 3000 DEF 怪兽、LP 8000：第一次攻击破坏阻挡者（0 伤害），余下 2 次直击 6000 → LP 2000，未获胜；LP 5500 时同样 6000 伤害 → LP -500，`win(player 0)`。
所以 ATK 总和 9000 不能决定结果；必须是“可达的合法攻击序列 × 阻挡规则 × 对手 LP 阈值”。

## 7. 触发条件、无效类型与信息

**命题 5（魔女的一击触发条件）** 由 D6 引擎验证：魔女的一击（36458063）只在“己方对手把召唤/特殊召唤无效”或“己方对手把魔法·陷阱·怪兽的效果发动无效”时被提供。
- 召唤被无效（神之宣告 41420027）：无 `chain_negated/disabled`，表现为 `summoning` 无 `summoned` + 怪兽 MZONE→GY；魔女被提供并发动，对方 5 张手牌全部送墓（手牌 5→0），发动者支付 4000 LP（LP 8000→4000）。
- 魔法发动被无效（神之宣告 vs 增援）：`chain_negated`；魔女被提供并发动；对方手牌 5→0。
- 怪兽效果发动被无效（天罚 49010598 vs 圆武）：`chain_negated`；对方丢 1 手牌为代价；魔女被提供并发动；对方手牌→0；圆武进墓。
- 效果被无效（灰流丽 14558127 vs 增援）：仅 `chain_disabled`；魔女在整条轨迹中从未被提供（脚本保留未用）。
- 发动被无效（屋敷童 73642296 vs 方程式 14025912）：`chain_negated`；魔女被提供并发动；对方手牌 5→0。
- 扫描器发现的另一张发动无效卡神之通告（40605147，支付 1500）：`chain_negated`；魔女被提供并发动。
- 扫描器发现的红色重启（23002292）可以无效魔女自身的发动：魔女发动后产生第二个 `chain_negated`（目标为魔女），魔女效果未处理，对方手牌保留 4 张（未被破坏）。

**未知对手行为下的收益范围**：若对手策略 `σ` 从不无效召唤/发动，魔女贡献为 0（profile 值 0）；若对手执行一次发动无效，魔女造成“对方手牌清空 + 自身进墓”。因此 `I(s)` 的上下界取决于对手策略集合，无对手分布时只能给出区间 [0, 1]（按是否含该对抗收益归一）或集合型结论，不能给出单一期望值。

**相关卡扫描（`related_cards.py`）**：来源 `cards.cdb`（14810 张）与 `script.zip`（13224 个卡名 Lua）。先按 Lua API token（`NegateSummon/NegateActivation/NegateEffect/NegateRelatedChain/NegateAttack/Disable/Immune`）分类，文本关键词仅作无脚本回退。计数：召唤无效 50、发动无效 381、效果无效 312（其中仅效果 308）、RelatedChain 202、仅攻击无效 116、仅 Disable/Immune 804、可无效陷阱发动（文本含陷阱+发动无效）234、文本含“无效”但脚本无 API 578、脚本含 “Negate” 词但无 API 79。筛选规则、排除理由与潜在漏检见 `related_cards.json:screening.potential_misses`（1589 张无自有卡名脚本的卡、共享 helper/其他脚本实现无效、文本改写、NegateRelatedChain 需人工复核）。

## 8. 性质与反例（E1–E9）

| 性质/反例 | 内容 | 证据 | 结论 |
|---|---|---|---|
| E1 顺序/事件差异 | 同区域卡牌可因连锁、无效类型不同而不同 | D6 对比案例；toy E1 | 双模拟不合并 |
| E2 重复记录 | 重复路径/自环不额外增值 | `loop_games.noop` win_prob=0；noop A 与 LOSE 非双模拟 | 成立（路径成环记 0） |
| E3 有效循环 | 合法积累资源的循环不被抹去 | gain G0→G1→G2 win_prob=1；G0 与 G1 非双模拟 | 区分无收益/有收益循环 |
| E4 重复操作 | 同名副本边际递减；组合边际递增 | duplicate 0.4/0.3/0.2；synergy 边际递增 | 价值不可加 |
| E5 必胜 vs 非必胜 | sure_win 与条件胜率不同 | burn 中 t 支配 s；R2 下翻转 | 成立 |
| E6/E8 信息不足/未知信息 | 观测策略不能使用隐藏信息 | hidden_info: observed_best=0.5, prophet=1.0；hybrid interval [0,1] | 成立 |
| E7 卡名无关性 | 重命名必须同步所有规则引用 | base=1, rename(rule+state)=1, rename(state only)=0 | 成立（见 `counterexamples.json`） |
| E9 单一标量失效 | 对手模型翻转与不可比 | combo s>t、beatdown t>s、hybrid 不可比；R2 两卡组翻转 | 否定“对所有测试对手模型一致的标量排序”，非否定一切函数存在性 |

`available_resource_count` 被有意实现为抛出 `NotDefinedError`：B8 要求的“可用资源数”不是状态字段；可定义的是 `|A(s)|`（合法动作数）与可达终局集合（状态/目标相关），二者与物理卡牌数并不一致（D1：5 张死卡 = 5 个 sset 动作 vs 5 张圆武 = 15 个卡牌动作）。

## 9. 适用条件与限制

- 数学结论（命题 1–5、双模拟、支配预序、不可加性）对有限概率博弈严格成立；真实游戏截取为有限子博弈时适用。
- 真实引擎部分依赖 ocgcore 行为：`snapshot2` 字段覆盖双方区域、LP、连锁、限制与 atkdef；`summon_negated` 是启发式（`summoning` 无 `summoned` 且 MZONE→GY）；引擎在 LP≤0 后仍继续发事件（D2/D3 中出现重复 `win`），终局判定需在模型层用 `win` 事件截断。
- 本轮没有构造全卡池求解器；R3 只在有限模型族上计算；R1/R2 的策略枚举上限 8192；观测只建模到区域/手牌/里侧粒度，未建模卡组顺序概率之外的随机洗牌。
- 未解决的开放项：无限循环/未截断状态空间、连锁与效果发动的完整规则化、对手混合策略与均衡选择、全卡池真实牌效计算。
