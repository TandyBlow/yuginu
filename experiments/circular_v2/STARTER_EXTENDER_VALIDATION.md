# R23 动点/补点识别与验证

## 1. 上下文定义（`contexts.py`）

| 上下文 | 构造 | 用途 |
|---|---|---|
| `S0_lone` | 手卡仅目标卡，空场空墓 | 直接动点判定；无路径写反例 |
| `S1_filler` | 目标卡 + 1 张虚拟填充卡 | 通用手牌成本（伪动点） |
| `S1_partner` | 目标卡 + 匹配其非通用手牌过滤器的伙伴 | 条件型伪动点 |
| `S2_field_body` | 目标卡 + 场上 1 只中立身板 | 前置补点 |
| `S3_grave_body` | 场上中立身板在墓地 | 墓地目标/复活类 |
| `S4_grave_self` | 目标卡在墓地 | 后置补点、墓地触发/主动效果 |
| `S5_trap_set` | 陷阱已盖放一回合/魔法已发动/怪兽已在场 + 身板 | 陷阱条件动点、场上效果 |
| `S6_five_hand` | 目标卡 + 4 张主卡组伙伴 | 五卡起手分析（可选） |
| `S_extra_field` | 额外卡组怪兽在额外怪兽区/场上（标记 `origin_extra`） | “从额外卡组特殊召唤的怪兽存在”条件 |
| `S_extra_removed` | 无额外卡组 | 额外依赖反例 |

## 2. 用户验收 A–N（冻结预期）

预期定义在 `r23_results/acceptance/user_cases.json`（与模型源码隔离）。共 14 组 21 张卡：

| 组 | 卡 | 主要预期角色 | 模型结果 |
|---|---|---|---|
| A | 陀螺 81275020 | `starter_direct`，非废件 | 通过：`starter_direct(confirmed)` + extender_post/material/normal/engine |
| B | 圆武 36521307 | `starter_direct`，非废件 | 通过：`starter_direct(confirmed)` |
| C | 照魔师 18319762 | `starter_pseudo`，非 direct | 通过；S0 false，S1 成功并记录反例 |
| D | 镜魔师 9396662 | `extender_pre`，非动点 | 通过；S0 false |
| E | 强欲之壶 55144522 | `plus_earner`，非动点/补点 | 通过：仅 `plus_earner` |
| F | 增援 32807846 | starter/search，非废件 | 通过：`starter_direct` + `search_access` |
| G | 愚蠢埋葬 81439173 | `starter_indirect`，非 direct | 通过 |
| H | 死者苏生 83764718 | `revive_utility`，非 direct | 通过；S0 反例 |
| I | 篝火 85106525 | `search_access`，非废件 | 通过；hero 无 4 星以下炎族目标→仅条件检索 |
| J | 重型电子人 92895501 / 蛟龙 9091064 | `extender_post`；`starter_pseudo`（需展示另一本家手牌） | 通过；空手牌不成立，伙伴展示条件成立 |
| K | 赞圣 35552985 / 镇魂棺 2463794 / 赫赫君王 11464648 | 赞圣 direct；镇魂棺非 direct；额外非 direct | 通过；赞圣完整链：token→link1 镇魂棺→特召锻冶师 |
| L | 狂时钟 2511 / 阿里安娜 1225009 / 拉比林斯 2347656 | utility / starter条件 / interaction | 通过 |
| M | 知更鸟 18940725 / 巨嘴鸟 17827173 | direct / 条件 extender+utility | 通过；部分语义（numeric_check）保留 |
| N | 圣女 60303688 / 天底使徒 1984618 | direct | 通过 |

汇总：**21/21 行匹配，42/42 断言通过，0 预期外角色**；其中 18/21 行存在条件或部分语义状态（`conditionally_valid/partial`），没有卡被永久判为无价值。预期文件不参与分析：`test_acceptance_isolation_and_match` 断言 `roles.py/explore.py/effect_parse.py/role_scan.py` 不含 `acceptance` 引用。

## 3. 独立留出集（30 张）

留出卡包括 8 张手坑/指名者、2 张壶、5 张英雄支援、6 张斩机、2 张疾行机人、3 张冰结界、1 张教导、3 张旅鸟。结果 **27/30 匹配，71/76 断言通过**。

### 预期外/冲突（如实报告）

1. **金满而谦虚之壶 84211599**：模型 `starter_direct`，预期 `search_access/utility`。原因：效果是“从卡组上面翻开并选 1 张”，模型把翻牌检索视作确定性检索；未建模顶牌随机顺序。属于语义/随机模型缺口。
2. **命运英雄 魔性人 9411399**：模型同时给 `extender_post/material_for_extra/engine_piece` 与 `brick_in_hand`，预期不含 brick。两种定义都成立：在手牌无独立转换，在墓地可除外从卡组特召同名。当前 `brick_in_hand` 明确附带条件与其它角色，不建议把该标志解读为“无用”。
3. **假面变化 21143940**：模型只给 `engine_piece/brick_in_hand`，预期 `extender_post/utility`。原因：需“场上英雄 + 额外卡组同属性假面英雄 + 送去墓地”二段转换，当前解析未完整表达变化魔法的额外卡组目标条件。

### 手坑验证（真实引擎支持）

- 灰流丽、效果遮蒙者、屋敷童、小丑与锁鸟、增殖的G、墓穴/抹杀指名者均被归为 `interaction`（带 `needs_window` 条件），无直接动点。
- 真实引擎空闲状态探针：灰流丽仅 `summon`；无限泡影无对手怪兽时仅 `sset`；说明模型“不能从空场直接展开”的判断与引擎一致。

## 4. 真实 ocgcore 探针与序列（`engine_validation.json`）

- 16 条探针（只读 ocgcore）覆盖：陀螺、圆武、照魔师、镜魔师、强欲壶、增援、愚蠢埋葬、死者苏生、知更鸟、赞圣、镇魂棺、灰流丽、无限泡影。
- 5 条驱动序列：
  - 死者苏生（有墓地 16360142）：`activate → select 16360142 → 复活到 mzone`；
  - 强欲壶：`activate → 手牌增加 2 张填充牌，场上无怪兽`；
  - 镜魔师 + 场上身板：`summon → activate → 解放目标进墓地 → 产出 token 9396663`；
  - 照魔师 + 额外手牌 + 卡组调整 23950192：`summon → activate → 丢弃 12580477 → 特召 23950192`；
  - 陀螺：`spsummon` 合法且落地。
- 模型与引擎一致的关键点：死者苏生无墓地目标不可发动、有目标可发动；圆武手牌 `activate` 自跳；陀螺手牌空场 `spsummon`；照魔师/镜魔师需通召+手牌/场上条件；赞圣/镇魂棺手牌不能直接自跳（镇魂棺需先成为场上/额外资源）。

## 5. 兼容矩阵、超边与起手概率（验证数据）

- 三副优先卡组：斩机 494 边/60 超边/89 冲突；耀圣 328/38/111；英雄 542/55/84。
- 精确 5 张起手概率（与 1000 次蒙特卡洛最大差）：斩机 任一动点 74.2%、动点+补点 72.4%；耀圣 78.3% / 65.8%；英雄 85.1% / 78.2%；最大差分别 0.026/0.025/0.018。
- 补充 7 副卡组同样产出概率与兼容数据（见 `DECK_STRUCTURE_ANALYSIS.md`）。

## 6. 复现命令

```bash
python -m experiments.circular_v2.r23.run_r23 acceptance
python -m experiments.circular_v2.r23.analyze_card 36521307 --deck zhanji
python -m experiments.circular_v2.r23.analyze_hand --deck hero --cards 32807846 40044918
python -m experiments.circular_v2.r23.run_r23 engine
```
