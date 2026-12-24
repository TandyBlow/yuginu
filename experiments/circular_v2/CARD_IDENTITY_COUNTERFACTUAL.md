# R23 卡片身份反事实实验

## 1. 方法与安全边界

- 使用 `counterfactual.py` 的 `virtual_overlays`：在内存中通过 `identity.register_virtual(vid, base_cid, overlay)` 注册虚拟卡身份，虚拟卡号从 `990000001+` 递增，避免与真实卡号冲突。
- 效果语义复用基准卡的 R12 索引/V2 脚本解析（`effect_parse` 识别 `virtual_base`，解析时使用虚拟身份做过滤/素材/匹配），因此**只改变身份字段**，不改效果文本与效果逻辑；`effects_semantics_equal` 对全部 14 个实验均为 `True`。
- 不修改 `cards.cdb`、不修改 MDPro3 安装目录；实验结束清理虚拟注册并清 `card_semantics` 缓存。没有按卡号或卡名写死角色答案。

## 2. 边界案例 F–L（真实模板 + 独立虚拟身份）

| 案例 | 模板卡 / 卡组 | 身份变化 | 基线与虚拟角色差异 | 结论 |
|---|---|---|---|---|
| F | 陀螺 / speedroid | 等级 4→3、战士→恶魔、风→炎、去字段、加调整 | 保留 `starter_direct`；失去 `material_for_extra`、`engine_piece` | 动点由效果语义决定；素材/卡组联动随身份改变 |
| G | 照魔师 / icebarrier_built | 水→暗、魔法师→恶魔、等级 4、去字段 | 保留 `starter_pseudo` 与 S0 反例；失去 `engine_piece` | 伪动点语义稳定；卡组检索/伙伴联动变化 |
| H | 圆武 / zhanji | 等级 4→5、电子界→机械、光→地、去字段、去调整 | 保留 `starter_direct`；失去 `normal_summon_body` | 效果仍可自跳检索，但 5 星不再能通常召唤当身板 |
| I | 镜魔师 / icebarrier_built | 等级 3、魔法师→战士、水→光、加调整 | 角色集不变（`extender_pre` 保留） | 额外素材匹配数可变化，但当前卡组角色集合未变；调整开关未改变已选同调素材要求 |
| J | 镇魂棺 / fiendsmith | 恶魔·光→战士·地、去字段 | 保留 `extender_post`；失去 `material_for_extra` | 失去恶魔·光连接 1/融合素材资格 |
| K | 狂时钟 / labrynth | 等级 1、恶魔→战士、暗→地、去字段 | 保留 `utility` 与 `extender_*` 条件角色；失去 `engine_piece` | 陷阱效果角色稳定，卡组访问关系随字段改变 |
| L | 知更鸟 / floowandereeze_built | 等级 4、鸟兽→龙、风→暗、去字段 | 保留 `starter_direct`；失去 `engine_piece` | 通召检索动点稳定，卡组访问关系随身份改变 |

## 3. 身份变化矩阵（7 组单变量/组合）

| 实验键 | 变化 | 效果语义相等 | 角色变化 | 素材匹配数变化 |
|---|---|---|---|---|
| `level_4_to_5` | 圆武 等级 4→5 | True | 失去 `normal_summon_body` | 6→6 |
| `light_to_dark` | 圆武 光→暗 | True | 无 | 6→6 |
| `cyberse_to_fiend` | 圆武 电子界→恶魔 | True | 无 | 6→5 |
| `tuner_toggle_on` | 镜魔师 非调整→调整 | True | 无 | 0→0 |
| `tuner_toggle_off` | 陀螺 调整→非调整 | True | 无 | 5→5 |
| `archetype_removed` | 赞圣 字段→无字段 | True | 无 | 0→0 |
| `fiend_light_to_warrior_earth` | 镇魂棺 恶魔·光→战士·地且去字段 | True | 失去 `material_for_extra` | 4→0 |

解读：
- 只有与**身份约束直接相连**的角色会变化：等级边界改变通召身板，种族/属性/字段改变额外素材或检索访问。
- 效果语义相关的核心角色（动点/伪动点/补点/陷阱条件）在单变量身份变化下保持稳定，符合“效果语义决定动点，身份决定匹配关系”的设计目标。
- 素材匹配数在 `cyberse_to_fiend` 6→5 而角色仍 `material_for_extra=confirmed`，说明角色是存在性谓词，具体素材清单变化保存在 `base_materials / virtual_materials` 证据中；报告同时展示数量与角色，避免只看角色标签漏掉关系变化。
- 调整开关未改变镜魔师/陀螺的额外素材数字，是因为对应卡组额外素材部分已由种族/等级/泛用条件覆盖；若换入严格“调整+调整以外”的同调怪，该变化会在矩阵/素材清单中体现。

## 4. 复现

```bash
python -m experiments.circular_v2.r23.run_r23 counterfactual
python -m experiments.circular_v2.r23.compare_context 36521307 --deck zhanji --overlay '{"level_raw":5}'
```

结果写入 `experiments/circular_v2/r23_results/counterfactual.json`，并在 `CARD_IDENTITY_COUNTERFACTUAL.md` 中引用；模型测试 `test_counterfactual_identity_only` 验证虚拟注册清理与素材角色变化。
