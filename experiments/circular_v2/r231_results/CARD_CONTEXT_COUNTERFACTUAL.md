# 卡牌上下文与反事实实验（R23.1）

实现：`contexts_v2.py`、`role_analyze.py`、`role_context.py`、`counterfactual_v2.py`、`virtual_env.py`、`virtual_cards.py`、`virtual_identity.py`。所有虚拟卡只在内存注册，不写入 `cards.cdb`/MDPro3。

## 1. 上下文集合与构造规则

`contexts_v2.make_context(name, cid, deck, partner)` 支持以下状态（`CONTEXTS` 是导出元组，实际按卡牌属性追加可选上下文）：

| 上下文 | 构造方式 | 用途 |
|---|---|---|
| `S0_lone` | 手牌只有该卡（额外卡组卡为空手） | 一卡动点/间接动点基线 |
| `S1_filler` | `S0_lone` + 一张中性填充手牌 | 伪一卡动点（需要一张普通手牌） |
| `S1_partner` | 手牌该卡 + 自动发现的搭档 | 条件动点/后手补点 |
| `S2_field_body` | 该卡在手 + 场上有搭档/中性怪兽 | 场上已有身板时的展开件 |
| `S2_field_body_partner_dark` | 手牌该卡 + 暗属性搭档 29280200 + 场上身板 | 特定暗属性搭档/展示条件 |
| `S3_grave_body` | 手牌该卡 + 墓地中性怪兽 | 墓地资源相关条件 |
| `S4_grave_self` | 该卡在墓地，手牌为空 | 墓地自身效果/复活 |
| `S5_trap_set` | 陷阱/魔法/怪兽按类型放入场地或盖放；必要时补身板 | 陷阱盖放/场地/永续 |
| `S6_five_hand` | 该卡 + 搭档 + 卡组前几张凑到 5 张 | 五卡手牌上下文 |
| `S_extra_field` | 手牌该卡 + 场上额外卡组怪兽 | 额外/额外素材/额外相关条件 |
| `S_extra_removed` | 额外卡组为空 | 额外资源缺失反事实 |
| `S_grave_target` | 手牌该卡 + 墓地目标 | 墓地取对象/复活 |
| `S_field_vs_reveal` | 场上有特定展示条件卡（默认 `29302858` 或搭档） | 展示/场上条件 |
| `S_field_hand_partner` | 手牌搭档 + 场上虚拟身板 | 手牌搭档特召 |
| `S_field_grave_partner` | 场上搭档 + 墓地搭档 | 场上/墓地双条件 |
| `S_removed_archetype` | 除外区有本家卡 | 除外本家条件 |
| `S_post_starter` | 场上有身板、`normal_used=1`、`flags.starter_used=true` | 动点完成后补点/后续 |
| `S_post_starter_same_archetype` | 同上，本家身板 | 本家重复使用 |
| `S_opp_only` / `S_opp_field` | 对方场上有怪兽/后场 | 对方条件交互 |
| `S_gy_target_l2` / `S_gy_target_archetype` | 墓地有指定/本家目标 | 墓地目标条件 |

`role_analyze._run_contexts` 根据静态信息选择运行子集：`S0_lone/S1_filler/S2_field_body/S_post_starter` 必跑；墓地可用/复活追加 `S4_grave_self/S_grave_target`；陷阱追加 `S5_trap_set`；额外或自带特召追加 `S_extra_field`；自动发现搭档后追加 `S1_partner`、`S_field_vs_reveal`、`S_gy_target_l2`、`S_gy_target_archetype`、`S_removed_archetype` 等。每次上下文都同时跑移除该卡的基线 `base`，用 `role_context._best` 比较能力差。搭档由 `role_partners._auto_partners` 从具体 filter 的 demand、召唤/自跳 supply 的 filter、以及可作为 discarder 的主动效果反向发现，最多 3 个；不是按卡名预设。

## 2. 虚拟卡 F–L：控制变量一次只改一个

定义在 `virtual_env.py`/`virtual_builders.py`，卡号 `910001001`–`910001007`，均只注册到内存；测试后 `cleanup()` 清除。

| 虚拟卡 | 效果 | 模型角色（虚拟专用卡组） | 观察 |
|---|---|---|---|
| F `910001001` | 手牌自由自跳 | `starter_direct,extender_pre,extender_post,extender_any,engine_piece,normal_summon_body` | 自由自跳即一卡动点；无额外资源消耗 |
| G `910001002` | F + 成功时抽 1（`random=True`） | F 角色 + `random_gain` | 随机抽卡单独标记，不增加确定性 starter/extender 能力 |
| H `910001003` | F + 成功时从卡组检索 1 张陷阱 | `starter_direct,starter_extender,extender_pre/post/any,search_access,engine_piece,terminal_resource,normal_summon_body` | 检索陷阱使终场资源/动补一体可识别；无合法陷阱目标时为 `hand_brick`/`support` |
| I `910001004` | 场上有『虚境』怪兽时自跳 + 检索『虚拟新星』 | `starter_conditional,extender_pre/post/any,search_access,engine_piece,normal_summon_body` | 条件动点；`have_zone` 具体要求 `setcards=[0x7777]` 且 `exclude_self` |
| J `910001005` | 仅提供一次额外通常召唤 | `support,hand_brick`（单独无 target 上下文）；有通常怪兽目标时 `S1_partner` 出现 `extra_normal=true、improves=true、gain=1` | 额外通常召唤本身不是展开，需当前手牌有可通常召唤怪兽；`normal_used` 不影响其额外通常能力 |
| K `910001006` | 通常召唤成功时从卡组特召本家；本回合不能从额外卡组特召 | `starter_direct,extender_pre/post/any,engine_piece,normal_summon_body` | 锁挂在效果上，按可枚举额外动作变化计算 |
| L `910001007` | 把手牌自身送墓，检索『虚拟新星』 | `starter_indirect,search_access,engine_piece,normal_summon_body`（带 `hopt`） | 自送墓代价 + 检索；`consume_self` 使其不被当成直接展开 |

补充：`virtual_cards_r231.json` 的 `extra` 中 `J_with_target` 为 `S1_partner` 轨迹（激活 J 后 `extra_normal=true`、`cap_count=1`），`J_floo_partner` 用真实伙伴 `14558127` 观察 `improves=true、gain=0`；F 的 `hand_brick` 在无合法额外/无目标场景可随环境改变，证明“废件”是上下文判定。

## 3. 虚拟身份/状态反事实（同一效果，改变一个变量）

| 实验 | 变量 | 结果 |
|---|---|---|
| F 4 星 vs 5 星 | `level_raw` 4→5 | 4 星有 `normal_summon_body`，5 星移除并 `requires_tribute=true`；其他 starter/extender 角色保留 |
| F 效果怪兽 vs 通常怪兽 | `type` 去效果 | 变为 `support,normal_summon_body,hand_brick`；说明身份/通常身板改变角色 |
| F 光属性恶魔族 | `attr_id=16,race_id=8` | 与基础 F 角色相同，说明属性/种族不凭空产生角色 |
| F 对四阶/五阶额外素材 | 额外卡组换成 XYZ4/XYZ5 | 4 星 F 可作为四阶素材（`material_for_extra=true`），5 星对四阶 false，5 星对五阶 true；额外动作数各 1 |
| H 无陷阱/普通终局陷阱/白银城卡组 | 卡组环境/合法目标 | 无目标→`support,normal_summon_body,hand_brick`；有终局陷阱→完整 starter/extender/search/terminal；白银城环境额外得到 `material_for_extra` |
| J 通常未用 vs 已用 vs 无目标 | `normal_used` 与目标 | 未用/已用均可达 J 激活且 `extra_normal_capability=true`（节点 5 vs 2）；无目标时 `extra_normal_capability=false` |
| K 额外可用/额外已用完/锁前锁后 | 额外卡组与锁 | 额外存在时 `extra_actions_before_lock=2`、`after_lock=0`、`lock_changed_actions=true`；已完成后 `extra_actions=0、lock_effect=none`；锁前 `pre_activation_extra_actions_before=1`、锁后 `after=0`、`pre_lock_blocks_extra=true` |

锁按可达动作差异计算，详见 `virtual_identity_r231.json` 与 `starter_metrics._lock_effect`；没有对锁文本加固定分数。

## 4. 真实卡牌上下文观察（A–N）

- A 疾行机人贝陀螺集合体 `81275020`：speedroid 中 `starter_direct` + `search_access`；A/B 差集为 `search_access,starter_direct`。
- B 斩机圆武 `36521307`：zhanji 中 starter/extender/terminal 多角色；目标被 `57160136`、`87804365`、`89558743` 检索/召唤。
- C 冰结界照魔师 `18319762`：`starter_pseudo`（`S1_filler`）+ `extender_pre/post/any`，有 `cost_any` 多代价分支。
- D 冰结界镜魔师 `9396662`：`S0_lone` 轨迹通召→Link-1→送墓检索，`starter_direct`；`S2_field_body` 进一步动作，`extender_pre/post/any`。
- E 强欲之壶 `55144522`：仅 `random_gain`（draw 随机），无 starter/extender。
- F 增援 `32807846`：hero 中 `starter_indirect`；d_plain 无战士族目标时为 `hand_brick`。
- G 愚蠢埋葬 `81439173`：通过 deck→grave 送墓触发墓地路线，`starter_indirect` + `starter_extender`。
- H 死者苏生 `83764718`：`starter_conditional` + `extender_*` + `revive_utility`，代价 `free_mzone,target_zone`。
- I 篝火 `85106525`：d_snake_eye 中检索炎族链路→`starter_indirect` + `starter_extender`；hero 中无目标→`hand_brick`。
- J 征服斗魂重型电子人 `92895501`：有 `have_zone` 展示条件，`support`/`hand_brick`/`random_gain`，无 starter/extender；`J_jiaolong 9091064` 是 `vs` 中条件动点/展开件/支持/终场。
- K 刻魔 `35552985`、`2463794`：fiendsmith 中分别体现 `starter_direct` 与 `starter_conditional`/`starter_extender`/`support`。
- L 白银城 `2511`、`1225009`、`2347656`：`2511` 为 `support,terminal_resource`；`1225009` 为 starter/extender/terminal 多角色；`2347656` 为 interaction/support/terminal。
- M 随风旅鸟 `18940725`、`17827173`：`18940725` 为直接/展开/检索/终场，`17827173` 为条件动点/展开/支持。
- N 教导 `60303688`、`1984618`：`60303688` 为条件动点/search/support/terminal；`1984618` 为间接动点/extender/search/terminal（与冻结 `starter_direct` 冲突，未按验收反向改单卡）。

## 5. 局限

- 上下文是由静态信息选子集，不是所有可能场面；未覆盖完整对手连锁、手牌互动和伤害步骤。
- `_virtual_body_from_filter` 只对简单 mzone filter 构造虚拟身板；复杂 filter 会跳过，可能低估条件动点。
- 虚拟 F–L 的 `retained_expansion_after_interruption` 未实现，相关报告为 null；不把缺少中断模型当作“抗打断强/弱”证据。
- 所有虚拟结果不能直接当作真实卡池统计；真实卡仍以 DB/Lua/ocgcore 探针和验收用例为准。
