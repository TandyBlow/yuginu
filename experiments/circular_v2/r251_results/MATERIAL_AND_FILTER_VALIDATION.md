# 素材与检索/特殊召唤过滤验证（P0-III/IV/V）

数据：`filter_material_validation.json`（真实 ocgcore 差分，9 个场景全部一致 + 2 个过滤单测）、`r251/materials.py`、`r251/procedures.py`、`r251/filter_invoke.py`。

## 1. 真实引擎差分结果（9/9 一致，无 ours_only / engine_only）

用 `make_controlled_spec` 摆放场上怪兽，读取真实引擎初始 `SELECT_IDLECMD` 的 `spsummon:c<code>` 列表，与 `rule_summons.rule_summons()` 给出的额外卡组可召唤目标集合逐 code 比较：

| 用例 | 场上 | 目标 | 引擎/我们 | 结果 |
|---|---|---|---|---|
| xyz_3_lv4 | 圆武+西格玛+径武 | 拉普拉斯 88021907 | 均提供 | 一致 |
| xyz_2_lv4 | 圆武+西格玛 | 拉普拉斯 | 均不提供 | 一致 |
| xyz_mixed_level | 圆武+西格玛+卢西娜(非斩机) | 拉普拉斯 | 均不提供 | 一致 |
| link5_3_effects_lv4 | 3 只效果怪兽 | 协心代码语者 39138610 | 均不提供（需 3 只以上、Rating 5） | 一致 |
| link5_5_effects | 5 只效果怪兽 | 协心代码语者 | 均提供（5 只 Link 值各 1） | 一致 |
| link5_4_effects | 4 只效果怪兽 | 协心代码语者 | 均不提供 | 一致 |
| synchro_crystal_wing | 喷气同调士(调整 Lv1)+防火剑刃龙(同调 Lv7) | 水晶翼 50954680 | 均提供 | 一致 |
| synchro_no_tuner | 西格玛+防火剑刃龙(无调整) | 水晶翼 | 均不提供 | 一致 |
| link1_normal_monster | 通常怪兽 | — | 引擎/我们集合均为空 | 一致 |

过程中修掉的通用缺陷（均按代码/引擎事实修正）：

1. **setcode 误匹配**：旧写法 `(sc & s)` 让 434(0x1B2) 命中 306(0x132)；改为按 16-bit lane 精确相等比较（`filters.match`、`cards.in_setcode`）。
2. **阈值语义 off-by-one**：EDOPro `IsLevelBelow(n)` = ≤n、`IsLinkAbove(n)` = ≥n（用 24842059“4星以下”↔`IsLevelBelow(4)`、74652966“连接3以上”↔`IsLinkAbove(3)`、92422871“连接4以上”↔`IsLinkAbove(4)` 对照文本与引擎确认）；`filter_invoke` 由 `<`/`>` 改为 `<=`/`>=`。
3. **`_zones` 参数下标错误**：`IsExistingMatchingCard(f,tp,loc,loc,...)` 的 loc 在 args[2,3]；只有 `SelectTarget/SelectMatchingCard` 在 args[3,4]。
4. **否定存在条件**：`not Duel.IsExistingMatchingCard(...)` 之前被当成正向 exists；新增 `negated.py` 标记 `negated=True`（西格玛 e1 = 额外怪兽区无己方怪兽，`GetSequence` 以 `emz` 近似）。`bindings` 对否定存在按 0 匹配判定。
5. **synchro 调整/非调整过滤分离**：`non_tuner_filter` 只作用于非调整；原先把 50954680 的“调整以外的同调怪兽”同时压到调整上导致水晶翼判否。
6. **Link-5 最大素材数**：`AddLinkProcedure(c,f,min)` 缺省 max=Link Rating；修复后 5 只效果怪兽合法。
7. **融合素材 `insf`**：`AddFusionProcFun2` 第 4 参是 `insf`（不是“允许同素材”），素材用不同索引；融合/仪式标 `requires_spell`（引擎不直接提供，符合预期）。
8. **额外卡组满场**：场上 5 只怪兽时仍可进额外怪兽区，`rule_summons` 守卫由 `>=5` 改为 `>=6`。
9. **召唤类型过滤**：独角兔 `IsSummonType(SUMMON_TYPE_NORMAL)` 标 unmodeled；素材池 entry 无 `normal` 标记时判不匹配（否则假阳性）。

## 2. 尚未建模/风险

- `IsSummonType`、`IsLinkCode`、`IsCanBeLinkMaterial`、`IsHasEffect`、`IsImmuneToEffect`、`IsCanBeEffectTarget`、`GetSequence` 等以 unmodeled 记录；涉及它们的 filter 在严格模式下偏保守。
- EMZ/连接区/箭头位置未建模（`emz` 字段恒 False，`GetLinkedZone/GetLinkedGroup` 仅作 procedural_hint）；39138610 e1/e2 的“连接区”条件仍缺。
- 检索/特殊召唤的“状态相关动态条件”（例如怪兽效果无效、召唤限制、封锁）仅通过 P 中已提取的 `condition/count_limit/trap_ready` 表达，`unmodeled_condition` 在非乐观模式下直接判不满足。
- 同效果多状态测试目前覆盖 9 个差分场景；更多状态矩阵（如对手场/墓地、封锁/免疫组合）未跑。
