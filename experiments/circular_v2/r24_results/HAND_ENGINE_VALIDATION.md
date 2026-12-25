# R24 真实引擎验证报告（V0–V5 + 回放）

实现：`probe_data.py`/`probe_a.py`/`probe_b.py`/`probe_neg.py`（17 探针 + 3 负对照）、`engine_drive.py`（只读 ocgcore 驱动，`r16.battle_cases` + `r12.verify_engine.Driver`，`snapshot2` 区域快照与事件）、`engine_grade.py`（V0–V5 分级）、`engine_lab_v2.py`（汇总与负对照）、`engine_replay.py`/`engine_replay_util.py`（抽象计划回放）。结果：`engine_validation_r24.json`、`engine_replay_r24.json`、`replays/*.json`。MDPro3 安装、cards.cdb、script.zip、用户 YDK 未修改；引擎只读复放。

## 1. V0–V5 等级定义

- **V0** 静态语义计划（无引擎）：`v0_plan` 非空。
- **V1** 真实引擎提示中包含绑定到探针卡/实体的合法动作（标签含 `expect_label`，如 `activate:c92895501`、`summon:c40044918`、`select:c74018812`）。
- **V2** 该动作被执行：发动类看选中标签为发动标签或事件 `chain_activate`/`card`；召唤类看选中标签 + `summoned`/`spsummoned` 事件。
- **V3** 效果/连锁结算：`require_event`（默认 `chain_solved`；灰流丽看 `chain_disabled`；无限泡影看 `chain_solved`）；召唤类要求 `chain_activate` + `chain_solved`。扫描范围 `_chain_span`：从选中步到该卡连锁的第一次 `chain_end`（最多 14 步）。
- **V4** 预期资源到达预期区域/目标：`zone_checks` 对选定步之后的快照逐项检查（存在/消失/手牌增长/disabled）。
- **V5** 该资源随后被另一个已执行合法动作再次使用：选中步之后的“选中标签”匹配 `v5_patterns`。

## 2. 17 条探针结果（全部目标达成 17/17）

| 探针 | 卡 | 名称 | 等级 | 目标 | V5 命中 | 旧 R23.1 verified | 分歧 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| speedroid | 81275020 | 疾行机人 贝陀螺集合体 | V5 | 5 | `spsummon:c53932291` | True | 无 |
| zhanji | 36521307 | 斩机 圆武 | V5 | 5 | `activate:c27182739` | True | 无 |
| ice_setter | 18319762 | 冰结界的照魔师 | V5 | 5 | `spsummon:c50321796` | True | 无 |
| ice_mirror | 9396662 | 冰结界的镜魔师 | V4 | 4 | — | True | 无 |
| draw2 | 55144522 | 强欲之壶 | V4 | 4 | — | True | 无 |
| reinforce | 32807846 | 增援 | V5 | 5 | `summon:c40044918` | True | 无 |
| burial | 81439173 | 愚蠢的埋葬 | V4 | 4 | — | True | 无 |
| reborn | 83764718 | 死者苏生 | V4 | 4 | — | True | 无 |
| bonfire | 85106525 | 篝火 | V5 | 5 | `summon:c90241276` | **False → 修正** | 无 |
| coffin | 2463794 | 刻魔的镇魂棺 | V5 | 5 | `activate:c2463794` | **False → 修正** | 无 |
| fiendsmith | 35552985 | 刻魔的赞圣 | V5 | 5 | `spsummon:c2463794`, `activate:c2463794` | True | 无 |
| clock_trap | 2511 | 白银之城的狂时钟 | V5 | 5 | `select:c74018812` | **False → 修正** | 无 |
| robin | 18940725 | 随风旅鸟×知更鸟 | V5 | 5 | `select:c17827173@p0:2` | True | 无 |
| nadir | 1984618 | 天底的使徒 | V5 | 5 | `summon:c60303688` | **False → 修正** | 无 |
| ash | 14558127 | 灰流丽 | V4 | 4 | — | None（未验证） | 无 |
| impermanence | 10045474 | 无限泡影 | V4 | 4 | — | None（未验证） | 无 |
| heavy | 92895501 | 征服斗魂 重型电子人 | V5 | 5 | `activate:c92895501` | 新增 | 无 |

统计：V5=11、V4=6；`targets_met=17`；旧 14 条中 10 条 verified=True（仅关键词弱证据，等价于 V1 级），4 条 False 全部修复到 V5。全部 17 探针耗时 2.84s（单个探针约 0.17s）。

### 4 条旧 unverified 的原因（均为情景搭建问题，不是引擎不支持）

- **bonfire 篝火**：旧 setup 的卡组目标是 18940725；改为炎族目标 90241276 后可召唤，V5（`summon:c90241276`）。
- **coffin 刻魔的镇魂棺**：旧 setup 把这张永续陷阱放在手卡；改为预先在魔陷区（`mzone`? 实为 szone 的魔法/陷阱区 setup 以 `szone` 传入）后 `activate:c2463794` 可发动到 V5。
- **clock_trap 狂时钟**：旧期望标签 `sset`，实际引擎在盖放后出现的是 `SELECT_CHAIN`（`chain:0:c2511`）；同时补上卡组目标 74018812，V5 命中 `select:c74018812`。
- **nadir 天底使徒**：旧 setup 缺额外卡组与卡组目标（额外 53493204、卡组 60303688）；补齐后 V5（`summon:c60303688`）。

### 3 条负对照（3/3 通过）

| 负对照 | 卡 | 禁止标签 | 结果 |
| --- | --- | --- | --- |
| heavy_no_valid_target | 92895501（场上无合法目标） | `activate:c92895501` | 通过（未出现） |
| bonfire_no_pyro_target | 85106525（卡组无炎族） | `activate:c85106525` | 通过 |
| coffin_in_hand | 2463794（在手牌不在魔陷区） | `activate:c2463794` | 通过 |

## 3. 重型电子人 92895501 的抽象/引擎分歧

- 引擎（setup：手牌 [92895501, 29280200]，场上 29302858）：V1–V5 全通过；V4 检查 92895501 进主怪兽区、被返回的 29302858 进手牌；V5 再次选中 `activate:c92895501`。
- 抽象语义（`patches._semantics(92895501)`）：e1 的需求被解析为 `have_zone zones=['hand']`，filter 为 `race_groups=[RACE_MACHINE]`、`setcards=[405]`；即要求手牌有机械族+setcode 405。引擎实际接受的是“场上非机械族『征服斗魂』怪兽返回手牌”作为代价/目标。
- 后果：在 `vs` 卡组上 `build_state(deck, [92895501, 29280200], {"field": [29302858]})` 后，`enumerate_actions` 对 92895501 返回 **0 个动作**；抽象求解器看不到这条可执行线，而引擎 V5 能走通。这是本轮发现的真实抽象漏枚举（V0 解析错需求），已作为已知分歧记录，未在本轮修 parser。

## 4. 抽象正例的真实引擎回放（11 手，23 个计划动作）

方法：对 11 副真实手牌（斩机/耀圣指定起手 + 各自自然起手里含圆武/卢西娜的一手 + 英雄 2 手）先跑抽象求解器（depth=3、budget=120、choice_cap=2）得到最佳计划，再把计划动作转成引擎偏好前缀（`summon:c<cid>`/`spsummon:c<cid>`/`activate:c<cid>`/`chain:0|1:c<cid>`/`sset/mset`/`no_chain`，并附 `select:c<cid>`/`yes:c<cid>`），其余提示用通用回退；每手最多 24 步。回放文件在 `replays/<label>.json`（每步 prompt/候选标签/选中/事件 + 最终区域）。

| 回放 | 计划动作 | 匹配 | 缺失 |
| --- | --- | --- | --- |
| zhanji_deterministic_starter | NS 径武 | 1/1 | — |
| zhanji_multiple_starters | 发动西格玛、NS 径武 | 2/2 | — |
| zhanji_deck_targets_in_hand | NS 径武 | 1/1 | — |
| yaosheng_deterministic_starter | 发动卢西娜、NS 幽鬼兔 | 2/2 | — |
| yaosheng_multiple_starters | 发动蕾吉娜、触发蕾吉娜、发动朱诺 | 1/3 | 蕾吉娜(触发)、朱诺 |
| yaosheng_multiple_ns_starters | NS 米底乌斯、触发米底乌斯 | 2/2 | — |
| yaosheng_deck_targets_in_hand | 发动卢西娜、发动狄娜 | 1/2 | 狄娜 |
| zhanji_natural_focus | 发动圆武、NS 防火防守者 | 2/2 | — |
| yaosheng_natural_focus | 发动卢西娜、发动回乡平行体、发动喷气同调士 | 2/3 | 喷气同调士 |
| hero_natural_0 | 发动英雄到来、触发天空侠、NS 增量人 | 2/3 | 增量人 |
| hero_natural_1 | 发动英雄到来、NS 影雾女郎 | 2/2 | — |

汇总：`hands=11`，有抽象计划 11，全计划执行完成 7 手，计划动作 23 个匹配 18、缺 5、类型不匹配 0、回放错误 0（耗时 3.29s）。

缺失原因逐条核查（读 `replays/*.json` 的每步标签与事件）：
- **yaosheng_multiple_starters**：蕾吉娜的“触发”在引擎里与“发动”是同一次连锁激活（`chain:0:c56651978`），抽象计划列了两次同名动作但引擎只有一个激活；朱诺（10266279）在引擎后续空闲窗口未被提供可发动手牌效果（引擎改选了 `activate:c25661743` 绝解的狱神门），属于抽象/引擎在此时序的可发动集合分歧。
- **yaosheng_deck_targets_in_hand**：狄娜（59581480）在初始空闲窗口只以 `spsummon:c59581480` 出现；按计划先处理卢西娜后，狄娜的发动不再出现在空闲窗口。属于顺序/自锁导致的可发动差异，引擎给出了替代路线（先狄娜再卢西娜）。
- **yaosheng_natural_focus**：喷气同调士（97268402）从初始就在手牌且一直被提供 `summon:c97268402`，但计划写的是“发动喷气同调士”，前缀不匹配，后续回退策略优先 `activate:` 选择了回乡平行体；24 步内未走到喷气同调士——回放策略问题，不是引擎拒绝。
- **hero_natural_0**：天空侠（40044918）通过 `select:c40044918` 被特殊召唤并触发（V2 匹配），之后回退策略在空闲窗口优先 `activate:` 走了融合线（`activate:c24094653`），24 步内未再通常召唤增量人（22865492）——同样是回放策略问题。

## 5. 与 R23.1 的对照

- R23.1 的 `engine_validation` 只检查“提示或事件的标签里是否出现关键词”，10/14 verified 最多等价 V1；它无法区分是否真正发动、代价是否支付、效果是否结算、资源是否到达预期区域、后续是否再次使用。
- R24 的 V0–V5 给出逐级证据与 `zone_checks`；`v5_note` 保留个别只到 V4 的原因（如 ice_mirror：通常召唤名额已用尽，无后续再使用动作）。
- 旧 4 条 unverified 全部复核到 V5，说明“未验证”来自 setup 缺目标/位置，而非卡本身不支持。
