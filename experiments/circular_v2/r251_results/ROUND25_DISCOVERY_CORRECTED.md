# R25 无目标发现修正复核（P0-A/B/C/D/E）

数据来源：`experiments/circular_v2/r25_results/`（冻结旧结果）、`r25_audit.json`、`engine_counterexamples` 相关字段（见 `zhanji_r251.json`）、`r251/status.py`、`r251/forward.py`。旧 R25 代码未改动。

## A. `target_units=6` 耦合问题

旧 `discover_plan.discover()` 用同一个 `target_units` 同时决定：`demand_cards` 选几张候选、provider 评分里的 `+50+10*terminal` 加成、终止条件、返回计划长度，以及成功判定。`r25_audit.json` 的 target_units 消融（同一 hand，mode=C，budget=500）：

| 用例 | target=1 | 2 | 3 | 4 | 6 |
|---|---|---|---|---|---|
| zhanji_five_card_combo reached/nodes/steps/providers | True/2/1/1 | True/26/5/2 | True/66/8/3 | True/115/11/4 | True/488/14/6 |
| zhanji_yuuwu_single | True/45/3/1 | True/73/6/2 | True/131/9/3 | True/266/15/4 | False/500/16/6 |
| yaosheng_huashi_single | True/37/4/1 | True/37/4/1 | True/64/8/2 | True/64/8/2 | True/94/8/4 |

同一个 hand 在 target=1 时只做 1 步 `normal_summon` 就 `reached=True`；`target_units` 被当成目标本身，而不是战术目标/技术上限的分离字段。R25.1 把两者拆开：搜索/预算/深度/区域容量是技术参数；战术目标由独立的 `goal` 表达。模式定义在 `r251/status.py`：

- **M1**：指定卡/指定战术；
- **M2**：泛化能力目标（如“1 次非取对象除去”），目标只描述能力；
- **M3**：不指定卡、终端或数量，禁止默认 6/3，返回值是能力集合而非单个布尔。

## B. `reached` 判据反例

旧 mode C 判据（`r25/discover_plan.py`）：`ce["co_usable"] >= min(target_units, ce["independent_effect_units"])`。该 `min` 在 `independent_effect_units < target_units` 时降低了门槛。`r25/status.py:reached_old` 精确复现，`reached_new` 要求 `independent_effect_units >= target` 且 `co_usable >= target`：

| target | co_usable | independent | old_reached | new_reached |
|---|---|---|---|---|
| 6 | 2 | 2 | True | False |
| 6 | 0 | 0 | True | False |
| 6 | 6 | 4 | True | False |
| 6 | 8 | 6 | True | True |

`status_from_search()` 输出 8 个独立布尔：`goal_met / capabilities_identified / abstract_plan_found / legal_order_found / engine_verified / response_window_realized / budget_exhausted / search_complete`。M3 下 `goal_met=None`（不适用），其余布尔各自判定，不压成单一 `reached`。

旧 R25 五卡计划（`zhanji_five_card_combo` mode C，488 节点，14 步）实际步骤：`normal_summon 17946349 → set_trap 87804365 → extra_xyz_summon 87804365→88021907 → hand_self_summon 36521307 → generic_extra_summon 39138610 [88021907,36521307] → revive_gy ×2 → generic_extra_summon 64211118 → revive_gy → search_deck 36521307→10045474 → set_trap → hand_self_summon 74652966 → generic_extra_summon 64211118 → extra_link_summon 74652966→13203964`。其中至少 5 处是抽象层面非法：空墓地启动超阶乘、用 2 只怪兽做 Link-5、圆武检索非斩机卡 10045474、同回合盖放并发动陷阱、generic_extra_summon 无素材约束。真实引擎复现在 Z7（见 `ENGINE_COUNTEREXAMPLES.md`）：第 2 步（0-based）`extra_xyz_summon 87804365→88021907` 时，引擎 IDLECMD 可用标签为 `['spsummon:c60303245:64:5','spsummon:c30342076:64:7','spsummon:c24842059:64:8','activate:c36521307:2:0:d584340912','activate:c27182739:2:1:d0','to_ep','shuffle_hand']`，既没有 `activate:c87804365`（陷阱当回合盖放且墓地无斩机），也没有 `spsummon:c88021907`（场上仅 1 只怪兽）。

## C. `zhanji_constraints.py` 手写依赖

`zhanji_constraints.py` 的 12 个手写动作与 8 个变体仅保留为**独立验收/数学参考**；`r251/` 通用模块不 import 它（`isolation_audit_r251.json` 检查 `generic_imports_r25_handwritten`）。本轮的 Z1 对账在 `ZHANJI_REVERSE_DISCOVERY.md`：自动提取覆盖 R25 假设单元 6/7，唯一缺口 13203964 不在 V2 DB（只有 raw Lua overlay）。

## D. 启发式与顺序消融

旧代码硬编码：`provider_coverage*10 + field_impedance*5 + ready_impedance*2 - depth*0.05`；`_children` 排序后 `[:6]`；`access_actions limit=18`；`demand_cards` 按 units/access 选到 `total>=target_units`；`provider_score` 的 `+50` 只在“是 provider”时出现。R251 处理：

- 搜索启发式只影响出堆顺序（`forward._priority`），不进 `profile`/`goal_met`/`status`；
- 目标达成用状态能力档案 `caps_state.profile()` 独立判定；
- 顺序消融：将 `discover_plan._children` 返回列表反转（同样 budget=500，mode C，五卡）：

| 顺序 | reached | nodes | 14 步类型序列 |
|---|---|---|---|
| 原顺序 | True | 488 | normal → set_trap → extra_xyz → hand_self → generic_extra → revive → revive → generic_extra → revive → search → set_trap → hand_self → generic_extra → extra_link |
| 反转 | True | 179 | normal → set_trap → extra_xyz → hand_self → generic_extra → revive → revive → generic_extra → revive → hand_self → generic_extra → hand_self → search → extra_link → search → set_trap |

同为“reached”，节点数差 2.7 倍且计划不同；说明旧判据和排序对终端选择有系统性影响（旧排序还固定 `[:6]` 截断）。R251 搜索记录 `frontier_remaining` 并在 `search_complete=False` 时明确报告未穷尽，而不是把预算耗尽当成不可达或成功。

## E. 修正模型对 R25 原输入的对照

同五卡 hand，`forward.search(budget_nodes=80, max_depth=10)`：`states_explored=80`，`frontier_remaining=601`，`budget_exhausted=True`；找到 1 个阻抗终端（拉普拉斯：`removal=1, discard=1, impedance=1`，15 个终端 imp=1 / 25 个 imp=0），但没有 6 阻抗；8 布尔状态：`goal_met=False`、`capabilities_identified=True`、`abstract_plan_found=True`、`legal_order_found=True`、`engine_verified=False`、`response_window_realized=False`、`budget_exhausted=True`、`search_complete=False`。旧结果与新生结果均保留在 JSON，未修改任何旧冻结文件。
