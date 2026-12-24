# R23 真实卡组结构分析

## 1. 覆盖范围

共 10 副卡组（主 40 张 + 额外 9–15 张），332 张去重卡；每副输出 `r23_results/deck_<name>.json / .csv / .md`，逐卡包含身份摘要、角色（状态+条件）、上下文有效路径、未建模语义与未知触发。核心三副为斩机、耀圣、英雄；补充七副为征服斗魂、白银城、疾行机人、教导、刻魔光道珠泪、冰结界(本地构筑)、随风旅鸟(本地构筑)。

> 卡组快照来自本地 MDPro3/R22 构筑与自建 40 张构筑，未改动 MDPro3/历史冻结产物。卡组 YDK 位于 `experiments/circular_v2/r23/decks/`。

## 2. 总览表

| 卡组 | 主/额外 | 分析卡数 | 共享边 | 超边 | 冲突 | 5卡任一动点 | 动点+补点 | 精确vs抽样max差 | 语义 ok/partial/unindexed |
|---|---|---|---|---|---|---|---|---|---|
| 斩机 zhanji | 40/14 | 39 | 494 | 60 | 89 | 74.2% | 72.4% | 0.026 | 23/16/0 |
| 耀圣 yaosheng | 40/14 | 33 | 328 | 38 | 111 | 78.3% | 65.8% | 0.025 | 16/17/0 |
| 英雄 hero | 40/15 | 37 | 542 | 55 | 84 | 85.1% | 78.2% | 0.018 | 21/15/1 |
| 征服斗魂 vs | 40/15 | 38 | 516 | 79 | 46 | 78.3% | 78.2% | 0.041 | 17/18/3 |
| 白银城 labrynth | 40/15 | 28 | 396 | 44 | 40 | 50.7% | 50.0% | 0.018 | 13/15/0 |
| 疾行机人 speedroid | 40/15 | 32 | 243 | 44 | 73 | 57.7% | 57.7% | 0.015 | 17/15/0 |
| 教导 dogmatika | 40/15 | 30 | 268 | 39 | 63 | 91.9% | 76.2% | 0.022 | 23/7/0 |
| 刻魔光道珠泪 fiendsmith | 40/15 | 41 | 471 | 67 | 78 | 87.7% | 87.5% | 0.015 | 20/20/1 |
| 冰结界(本地) | 40/15 | 30 | 373 | 32 | 84 | 74.2% | 69.0% | 0.022 | 23/6/1 |
| 随风旅鸟(本地) | 40/15 | 24 | 240 | 36 | 45 | 74.2% | 73.9% | 0.037 | 11/13/0 |

## 3. 三副核心卡组角色概要

### 斩机（39 张）
- `starter_direct` 2 张（圆武等），`starter_pseudo` 2 张；`extender_pre` 9、`extender_post` 12；`plus_earner` 0（无纯抽牌卡）、`search_access` 8、`revive_utility` 9、`interaction` 19、`material_for_extra` 31、`engine_piece` 34、`brick_in_hand` 3。
- 圆武：`starter_direct(confirmed)` + `extender_post` + `search_access` + `material_for_extra` + `normal_summon_body` + `engine_piece`；S0 轨迹 `activate e1`，送 径武入墓、自身入场。
- 资源冲突以额外素材候选重叠（68 条）与同名/hopt（10 条）为主，说明斩机额外池高度共享主卡素材；`deck_target_overlap` 9 条提示检索目标重叠。

### 耀圣（33 张）
- `starter_direct` 4、`extender_post` 10、`search_access` 7、`plus_earner` 2、`interaction` 23、`material_for_extra` 15、`brick_in_hand` 3。
- 额外联动：移除 `调狱神 朱诺拉(5914858)` → 加入 `赫焉龙 大木偶剧场龙(24915933)`，重算 19 张主卡，观察到 `调和之天救龙` 新增 `material_for_extra` 与 `engine_piece`。

### 英雄（37 张）
- `starter_direct` 4、`starter_pseudo` 1、`extender_post` 15、`search_access` 7、`plus_earner` 1、`interaction` 15、`material_for_extra` 25、`brick_in_hand` 6（含魔性人等墓地价值卡，非无价值）。
- 增援/愚蠢埋葬等魔法通过检索/送墓承接者判动点：增援 `starter_direct`（依赖卡组英雄目标），愚蠢埋葬 `starter_indirect`，符合“堆墓需要墓地触发卡承接”。
- 融合魔法/融合命运相关部分语义仍为 `partial`/`unmodeled`，是英雄卡组的主要语义缺口。

## 4. 补充卡组要点

- **征服斗魂 vs**：重型电子人 92895501 → `extender_post/plus_earner/material_for_extra/engine_piece`，S0 无路径（需本家场上/手牌展示）；蛟龙 9091064 需展示另一张本家手牌 → `starter_pseudo`（S0 反例、S1_partner 成功）。
- **白银城 labrynth**：狂时钟 2511 → `utility`（trap_same_turn）+ 条件型 `extender_pre/post`，S0 非动点；阿里安娜 1225009 → 条件 `starter_direct` + plus/revive/utility；拉比林斯 2347656 → `interaction` + `utility` 条件角色。起手任一动点仅 50.7%，与陷阱卡组需前置盖放/陷阱条件一致。
- **疾行机人 speedroid**：陀螺 81275020 直接动点；竹蜻蜓电子人 53932291、双球悠悠 53054833 需风属性场上/墓地目标；起手动点 57.7%，补点与动点同概率（补点也承担动点候选）。
- **教导 dogmatika**：圣女 60303688、天底使徒 1984618 直接动点；起手任一动点 91.9%，为 10 副最高之一；`brick_in_hand` 5 张多为依赖额外/墓地条件的支援。
- **刻魔光道珠泪 fiendsmith**：41 张、6 个直接动点；赞圣 35552985 一卡链（token→镇魂棺→锻冶师）；镇魂棺 2463794 非直接动点但 `extender_post/material_for_extra`。额外替换 `光道宰制者→赫焉龙` 重算 20 张，观察到 9 张主卡角色/状态变化（含 `灰流丽`、`墓穴的指名者` 的 `engine_piece` 失去，反映额外目标集合变化）。
- **冰结界(本地构筑)**：照魔师 `starter_pseudo`、镜魔师 `extender_pre`（需身板释放）；`brick_in_hand` 10 张为高条件卡；额外替换 `加速同调士→元素英雄 绝对零度侠` 重算 17 张，产生 13 条角色变化（如镜魔师新增 `material_for_extra`、照魔师新增 `extender_pre(confirmed)`），说明额外素材/转换链改变会显著改变主卡角色。
- **随风旅鸟(本地构筑)**：知更鸟、白头鹰直接动点；巨嘴鸟/鸵鸟/雪猫头鹰条件型；`partial` 13 张（`numeric_check` 等未建模），模型明确保留部分语义而非补造确定结论。

## 5. 额外联动摘要

- 10 副卡组均可解析额外素材文本，`support_main` 为真的额外卡数：斩机 13/14、耀圣 13/14、英雄 10/14、vs 9/14、白银城 5/9、疾行机人 10/11、教导 7/11、刻魔 13/14、冰结界 10/12、旅鸟 4/10。
- `extra_structure` 暴露素材候选重叠与主卡多额外共享覆盖；`extra_impact` 对每副选择一个高影响额外移除并加入候选替换，记录 `affected_main_cards / role_deltas / lost_material_links / gained_material_links`。
- 注意：额外替换重算只覆盖受影响子集并降低探索预算，结果用于比较方向，不是精确全局重优化。

## 6. 复现

```bash
python -m experiments.circular_v2.r23.run_r23 decks
python -m experiments.circular_v2.r23.analyze_deck --deck zhanji
python -m experiments.circular_v2.r23.analyze_deck --ydk path/to/your.ydk
```
