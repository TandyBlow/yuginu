# R25.4 对 R25.3 遗留问题的修正

数据：`experiments/circular_v2/r254_results/r253_corrections.json`

## 1. apply_xyz 重复卡号素材

- 文件：`experiments/circular_v2/r252/executor.py`
- 原逻辑：`if len(mats) != len(set(mats)): return None, "duplicate_material"`，把同名不同实体也判非法。
- 修改：按 MZONE 中实体 eid 逐个匹配，不再以 cid 去重拒绝；仍要求每个素材槽位找到不同实体。
- 验证：
  - 场上 3 只同名 `圆武(36521307)` → 召唤 `拉普拉斯(88021907)` 返回 `err=None`；
  - 只有 1 只圆武、请求 3 份同名素材 → `material_absent:36521307`；
  - 测试：`test_r254_core.py::test_xyz_same_name_distinct_entities_and_reuse`。

## 2. R25.3 径武投入比例文字矛盾

- 原文声称 “径武在 B=10..18 始终 1 张”。
- 重读 `r253_results/results_exp_b.json` 并独立重算 `r253.prob.evaluate`：

| B | x=[圆武,径武,减武,西格玛,挖矿] | 概率 | 并列数 | 独立重算概率 | 说明 |
|---|---|---|---|---|---|
| 5 | [1,2,0,0,2] | 0.0860 | 2 | 0.0860 匹配 | YDK 一致 |
| 8 | [2,3,0,0,3] | 0.2022 | 2 | 0.2022 匹配 | YDK 一致 |
| 10 | [3,1,1,1,3] | 0.2697 | 1 | 0.2697 匹配 | 新增战术 20 |
| 12 | [3,1,2,2,3] | 0.3459 | 3 | 0.3459 匹配 | 并列解含径武 2 |
| 15 | [3,2,3,3,3] | 0.4392 | 3 | 0.4392 匹配 | 直接反例：径武=2 |
| 16 | [3,3,3,3,3] | 0.4664 | 1 | — | **无 budget_le_16.ydk** |
| 20 | [3,3,3,3,3] | 0.4791 | 2 | 0.4791 匹配 | 并列 2 |

- 矛盾预算：`13,14,15,16,17,18`（另 B=12 并列解含径武 2，B=15 并列解含径武 3）。
- 正确摘要：径武 B=10..12 为 1；B=13..15 为 2；B=16..20 为 3（B=12/15 存在并列解）。
- B=16 缺少 YDK 文件，独立评估为 null，未伪造。

## 3. 覆盖差异

- 求解器范围：`r252.backward.solve` 仅接受 Xyz 目标；Link/Synchro/Fusion 目标返回 `not_xyz_procedure`。
- 斩机 Mode B：两个 Xyz 目标共编译 12 条 tactic，5 条 engine_verified（拉普拉斯 2 条、达朗贝尔 3 条），其余 7 条 `model_infeasible:*`。
- 语义缺口：VS 的 K9-17号 饭纲 e2 Lua 条件 `GetCustomActivityCount(id,1-tp,ACTIVITY_CHAIN)>0 and IsMainPhase()` 未被 R252 空对手假设覆盖，导致 `plan_step_not_offered`；已记录为条件建模缺口而非伪造验证。
- 已修复覆盖问题：
  - r23 `_rx_hint` NameError → 修复灰流丽/屋敷童/骷髅大王 effects 解析；
  - 异画 cid 回退主卡 id 语义/raw Lua；
  - 额外卡组锁改为通用解析（不再仅 Cyberse）。

## 4. 额外卡组类型锁

通用解析器 `r253/locks.py` 结果（`r253_corrections.json.extra_deck_type_locks`）：

- `16360142 减武` / `27182739 西格玛`：allowed race = CYBERSE，scope EXTRA。
- `47960073 K9-04 咒`：allowed setcard = 459，scope EXTRA。
- `64491754 回乡` / `42302563 鹤望兰` / `12375297 耀圣诗之狱神精`：allowed type = TYPE_SYNCHRO，scope EXTRA。
- `13685271`：未解析到锁（无效果）。

## 5. 历史冻结结果

- 未修改或覆盖 `r253_results/*`、`r12_results/*`、`r231_results/*` 中任何既有文件。
- 工作区原有未提交改动（`r12_results/engine_verification.json`、`r231_results/*.json`）保持原样，不纳入本次提交。
- 既有回归 `test_r252_core.py::test_l5_inferred_hands_and_five_card_completion` 原先期望 5 种手牌/11 个解；在允许同名不同实体后新增 `{圆武×2}` 手牌路线，更新为 6 种手牌/12 个解，并已重新通过。
