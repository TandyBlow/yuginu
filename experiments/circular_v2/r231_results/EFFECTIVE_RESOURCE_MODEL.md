# 有效展开资源模型与 A/B/C 反事实（R23.1）

实现：`experiments/circular_v2/r231/counterfactual_v2.py`、`capability.py`、`explore_v2.py`、`canon.py`、`contexts_v2.py`、`starter_metrics.py`。

## 1. 定义：不把展开能力压成单一分数

对卡组 `D`、初始状态 `s`、卡牌 `c`，令 `Reach(D,s)` 为在深度 `depth`、节点预算 `budget`、分支上限 `choice_cap` 下由 `explore_v2.explore` 生成的可达状态集合；每个状态 `x` 的能力项为

```
Cap(x) = (terminal(x), extra(x), field_power(x), actions(x), extra_normal(x))
cap_count(x) = |terminal| + |extra| + |field_power| + |actions| + [extra_normal]
E(x) = (Cap(x).effective, cap_count(x))
```

`R_H(D,s,c)` 在本实现中不是单一浮点数，而是以下证据的集合/元组：

- 在含卡手牌 `s` 与移除 `c` 的基线 `s0` 上分别运行 `explore`；
- 记录 `c` 自身参与的合法动作轨迹 `trace`（`_uses_card` 过滤，排除只当其他卡素材的轨迹）；
- 对每条轨迹计算 `Cap` 差值：`new_items = |Cap(x) - Cap(s0)|`、`gain = cap_count(x) - max cap_count(s0)`、`effective = Cap.effective`；
- 没有权重、没有归一化、没有把不同能力项合并成“强度分”。`starter_quality` 同样只输出 16 维向量，不做加权和。

有效展开的操作判据是：存在一条非随机、`_uses_card` 为真、`Cap` 有效的轨迹，并且相对基线 `new_items > 0` 或 `gain > 0`（或基线无效而轨迹有效）。若搜索被预算/深度截断，结果带 `budget_exhausted`/`depth_exhausted`，报告为未知而不是“无展开”。

## 2. 反事实 A / B / C

- **A 正常可用（`A_allow_normal_use`）**：使用真实解析语义、当前卡组与上下文，`R.analyze_card(cid, deck, depth=4, budget=180)`。
- **B 保留身份、禁用效果（`B_identity_effects_disabled`）**：在内存中用相同 `cid` 的虚拟语义把 `effects` 置空，保留 `identity`，重新运行 `analyze_card`；不改数据库、不改变卡号身份。它隔离出“身份/身板/素材/通常召唤”贡献。
- **C 等量中性手卡（`C_equal_neutral_hand`）**：用 `contexts_v2._base` 构造只有一张中性填充手牌（与卡牌等量手牌数）的状态，`explore(depth=2, budget=60)`；`empty_hand` 为无手牌基线。它隔离出“手牌数量/中性占位”贡献。
- C 在 21 行中全部 `effective=false, max_cap=0, nodes=1`，说明测试卡组的展开贡献不能仅由“多一张中性手卡”产生；C 不等于完整手牌反事实，只是一个基线控制。

## 3. 贡献分解的字段

`counterfactual_v2._contrib` 对每张卡输出：

- `effect_contribution`：`A 角色集合 - B 角色集合`，即禁用效果后消失的角色，归因于效果语义。
- `identity_contribution`：`B 的角色集合`，即仅靠身份、通常召唤、素材、静态身板得到的角色。
- `hand_count_contribution`：`neutral_hand` 与 `empty_hand` 的 `effective/max_cap/nodes`。
- `cost_contribution`：`demand_kinds`（如 `free_mzone`、`consume_zone`、`have_zone`、`target_zone`、`cost_any`）以及轨迹中该卡的动作步 `card_steps`。
- `material_contribution`：`material_for_extra` 布尔值与 `extra_material_for` 卡号列表。
- `target_contribution`：`search_access`、`deck_target`、`called_by`（谁检索/召唤/送墓它）。

这些字段是集合/列表，不是“效果 0.4 + 身份 0.2”一类权重；A/B 的差集可复核。

## 4. 21 行结果与可复核例子

`counterfactual_r231.json` 有 21 行；A/B 角色数及 C 结果如下（A/B 是角色名列表长度，完整列表在 JSON）：

| 行 | 卡号 | 卡组 | A 角色数 | B 角色数 | C max_cap | 关键贡献 |
|---|---|---|---|---|---|---|
| A_speedroid | 81275020 | speedroid | 5 | 4 | 0 | 效果贡献 `search_access,starter_direct`；代价 `field_empty,free_mzone`；有额外素材 |
| B_zhanji | 36521307 | zhanji | 9 | 4 | 0 | 效果贡献含 starter/extender/terminal；目标被 57160136、87804365、89558743 调用 |
| C_icebarrier | 18319762 | icebarrier_built | 7 | 4 | 0 | 效果贡献 extender/starter_pseudo；有 `cost_any` |
| D_mirror_link | 9396662 | d_icebarrier_link | 9 | 4 | 0 | 效果贡献 starter_direct + extender_* + search/terminal；可作额外素材 |
| E_draw | 55144522 | zhanji | 3 | 2 | 0 | 效果贡献仅 `random_gain`；无代价/无额外素材 |
| F_reinforce | 32807846 | hero | 6 | 1 | 0 | 效果贡献 `starter_indirect,search_access,terminal_resource,extender_*` |
| F_reinforce_empty | 32807846 | d_plain | 1 | 1 | 0 | 无合法目标，效果贡献为空（`hand_brick`） |
| G_burial | 81439173 | hero | 6 | 1 | 0 | 效果贡献 `starter_indirect,starter_extender,extender_*` |
| H_reborn | 83764718 | zhanji | 5 | 2 | 0 | 效果贡献 `starter_conditional,extender_*,revive_utility`；代价 `free_mzone,target_zone` |
| I_bonfire | 85106525 | d_snake_eye | 8 | 1 | 0 | 效果贡献 `starter_indirect,starter_extender,extender_*,search_access,terminal_resource` |
| J_heavy | 92895501 | vs | 5 | 3 | 0 | 效果贡献 `support,random_gain`；无 starter/extender；代价 `have_zone` |
| J_jiaolong | 9091064 | vs | 9 | 3 | 0 | 效果贡献 starter_conditional/extender/support/terminal；被多条卡调用 |
| K_zansheng | 35552985 | fiendsmith | 5 | 2 | 0 | 效果贡献 `interaction,starter_direct,support,terminal_resource` |
| K_coffin | 2463794 | fiendsmith | 8 | 3 | 0 | 效果贡献 `starter_conditional,starter_extender,extender_*,support` |
| L_clock | 2511 | labrynth | 6 | 4 | 0 | 效果贡献 `support,terminal_resource`；无 starter |
| L_ariana | 1225009 | labrynth | 11 | 4 | 0 | 效果贡献 starter_direct/full extender/random_gain/terminal；被 5380979 等调用 |
| L_lovely | 2347656 | labrynth | 7 | 3 | 0 | 效果贡献 interaction/random_gain/support/terminal |
| M_robin | 18940725 | floowandereeze_built | 9 | 4 | 0 | 效果贡献 starter_direct/extender/search/terminal/support |
| M_toucan | 17827173 | floowandereeze_built | 7 | 4 | 0 | 效果贡献 starter_conditional/extender/support；代价 `target_zone` |
| N_ecclesia | 60303688 | dogmatika | 7 | 4 | 0 | 效果贡献 starter_conditional/search/support/terminal；可被多张卡送墓 |
| N_nexus | 1984618 | dogmatika | 7 | 2 | 0 | 效果贡献 extender/search/terminal/starter_indirect；无额外素材 |

几个直接结论：

- **身份不等于效果**：A 与 B 的差集就是效果贡献。例如 E_draw 的 B 仍保留 `engine_piece,hand_brick`（身份/通常身板），A 只多出 `random_gain`；J_heavy 的 A/B 差集是 `support,random_gain`，没有把 self-summon 分支误算成补点。
- **卡组目标决定间接动点**：F_reinforce 在 hero 有 `starter_indirect`，在 d_plain 效果贡献为空且只有 `hand_brick`；同一张卡不同卡组结果不同。
- **代价可读**：`cost_contribution.demand_kinds` 区分 `free_mzone`、`consume_zone`、`have_zone`、`target_zone`、`cost_any`、`absent_zone` 等；代价不是统一扣分，而是探索中实际被消耗/满足的条件。
- **素材与目标分离**：`material_for_extra`/`extra_material_for` 与 `search_access`/`called_by` 分列，便于区分“自己作为素材”和“自己被别人检索/召唤”。

## 5. 偏序与支配压缩

- 角色层面：`A 支配 B` 仅在角色集合按集合包含/至少不差时成立；本报告不使用隐藏权重把不可比角色强排序。`starter_quality._cmp_vec` 对 16 维向量做逐维比较：有至少一维严格大于且没有严格小于才判 `a_dominates_b`，否则 `incomparable`。
- 状态层面：`canon.pareto_filter` 对可达状态做 Pareto 压缩；`counterfactual_v2._dominance` 记录 `raw`、`kept`、`ratio`。21 行 ratios 从 0.222（A_speedroid 9→2）到 1.0（无压缩）；代表值：B_zhanji 10→7（0.7）、G_burial 6→3（0.5）、N_nexus 9→7（0.778）、L_ariana 5→3（0.6）。压缩只去支配状态，不改变 `Cap` 定义。
- 未知/预算耗尽：`_dominance` 本身 `depth=2,budget=80`；主反事实 `depth=4,budget=180`；若轨迹截断会带 `budget_exhausted`，在 `acceptance_r231_results.json` 中合计 48/133 行。未把截断当作无效证明。

## 6. 局限

- B 使用内存虚拟语义禁用效果，保留身份，但不是完整“移除所有 card-specific 规则”的反事实；若某卡的锁在 R23 原始 V2 提取中独立于 effect，仍可能作为身份/效果边界残留，需要逐卡检查。
- C 只控制手牌数量与中性占位，不控制卡组中其他卡的全部差异；因此 C 只能作为“纯手牌数量”对照，不能替代完整手牌反事实。
- `R_H` 当前以集合/计数与轨迹表达，未定义全局实数值；若后续需要跨卡组优化，只能在保留这些证据集的前提下定义明确的偏序，不应回退到人工价值权重。
