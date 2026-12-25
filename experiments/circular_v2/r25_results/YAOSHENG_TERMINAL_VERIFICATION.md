# YAOSHENG_TERMINAL_VERIFICATION

## 玩家知识核对（仅验收层使用）

- 常见基础：鲜花女男爵 `84815190`、水晶翼同调龙 `50954680`、红阵/狂奏 `24092792`。
- 通用额外：方程式运动员 电光赛道名将 `33158448`、虹光之宣告者 `79606837`。
- 下级/轴：卢西娜 `13597785`、狄娜 `59581480`、蕾吉娜 `56651978`（小绿）、福尔图娜 `85976588`；狱神轴 `10266279/70488851/25661743/12375297/97556336/5914858`。
- **崇光之宣告者 `48546368` 不在卡组**（原/合法副本均不存在）；卡组含**虹光之宣告者 `79606837`**，二者不能等同。`48546368_absent=true`，`79606837_present=true`。
- 原 40 主 + 14 额外；候选仅额外多 `5559570`；合法副本 `yaosheng_r25_40_15.ydk` = 原主 40 + 候选额外 15，主卡完全未改，不超 15 张；原 YDK 未改。

## S1 静态（`yaosheng_static.json`）

21/21 检查 true：848 omni hard + once/duel + destroy removal；509 monster hard；24092792 erase + revive_gy + battle_target protection；331 spell_trap hard；796 omni hard；13597785 to_hand MZONE；85976588 to_hand ONFIELD；59581480 random temp banish 1 且**不**误判为 field removal；56651978 hand_self_summon + summon_deck + return_to_hand；70488851 grave_banish all + immune_effect；5914858 erase；12375297 extra_synchro；5559570 raw fallback + attack lock。

## S2 引擎逐项（`engine_samples_yaosheng.json`）

R6 探针全部通过（0.85 s）：baronne（spell negate once/duel）、crystal_wing（monster negate；对魔法不给康）、arc_light（无效 Raigeki 并 tribute to grave）、formula_athlete、june_pride（对手回合回额外 + 卡组/手/墓三组件）、rhapsodia_trap（cost 手怪送墓、复活耀圣、无效对手表侧）、huashi/boshi/tsukishi/fushi（对手回合换位/弹回/随机手牌除外/手牌自身特召），以及 `co_use_matrix`（四个不同来源可在同一 duel 各用一次）。

## S5 目标无关自动发现（`discovery_acceptance.json`）

- `huashi_single`（13597785 + 4 handtraps）：B/C reached=true，94 nodes；field imp 4，constraints 独立 6 / co 6 / temporal 6 / opponent 5 / resolved 5；终场包含 卢西娜 + 福尔图娜 + 忒耳弥努斯 + 鲜花 + 红阵（红阵后场）。
- `regina_single`（56651978 小绿）：B/C reached=true，62 nodes；field imp 7，constraints 7/7/7/5/5；终场 卢西娜 + 福尔图娜 + 鲜花 + 风飞马 + 红阵。
- `dina_single`（59581480）：47 nodes；field imp 6，constraints 7/7/7/6/6；含 虹光 + 鲜花 + 红阵 + 风飞马 + 狄娜。
- `fortuna_single`（85976588）：89 nodes；imp 4，constraints 6/6/6/5/5。
- `jail_yaosheng_joint`（10266279+13597785+56651978+25661743+23434538）：55 nodes；imp 7，constraints 7/7/7/5/5。
- `no_lower_diagnostic`：仍能通过 25661743 与通用 extra 抽象得到 imp 4/constraints 5，说明该诊断手不构成“无初动”对照；需在模型中区分可发动魔法/场地与真正空手初动。

## 玩家路线 vs 目标无关发现（事后比较）

- 玩家已知：部分耀圣单卡起手可做 鲜花+水晶翼+红阵，部分路线保留 小绿 在手上绕天救龙；狱神轴部分手可做 鲜花+水晶翼+红阵+方程式+小绿；下级在对手回合也会干扰。
- 目标无关发现（未读取路线）：
  - 卢西娜/蕾吉娜/狄娜/福尔图娜单卡抽象路线可形成 6–7 阻抗约束终场，但**最优抽象板未包含水晶翼 `50954680`**，而是 鲜花/风飞马/虹光/红阵/福尔图娜/忒耳弥努斯等；属于“不同终场、不同能力集合”，不能当作玩家路线的复现。
  - 蕾吉娜单卡发现路线中 小绿自身特召后检索/卡组特召 卢西娜与福尔图娜，再用红阵/鲜花；在抽象层可以保留其他手牌，但未验证手牌保留的精确数量/绕天救龙窗口。
  - 下级对手回合干扰已分别识别：卢西娜弹怪、福尔图娜弹场上卡、狄娜随机临时除外 1 手；均未被折算为阻抗。
  - 狱神+耀圣联合：发现器把 `70488851` 墓地 all-banish/免疫、`25661743` 检索/送墓、`5914858` 擦/素材封锁都作为候选，但实际 best 终场主要由 鲜花/虹光/红阵/风飞马/狱神/耀圣构成；联合轴与共享 GY/素材竞争是抽象约束，没有引擎整套确认。

## 未确认/限制

- 自动发现路线中的 `generic_extra_deck_summon` 未建模同调/超量/连接素材、等级与箭头；`search_deck` 未建模 filter（发现出现同卡号自检索，而真实 13597785 检索会排除自身），因此这些路线只算**抽象可行**，不能作为真实可执行路线。
- 完整终场未做引擎整套 replay；只有逐件 R6 探针。
- 妥协终场：同一卡/不同卡组的 A/B/C 与反事实重算见 `TERMINAL_COUNTERFACTUAL_REPORT.md`；没有统一终端强度分。
