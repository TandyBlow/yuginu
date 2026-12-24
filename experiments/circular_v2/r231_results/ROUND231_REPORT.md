# R23.1 卡片角色识别修正、上下文依赖与反事实验证报告

分支：`experiment/circular-v2-solver`。实现、实验、测试与报告均在本次提交中；未合并 `master`，未覆盖 `experiments/circular_v2/r23_results/` 历史冻结结果。

## 0. 对 20 个问题的直接回答

1. **R23 的 21/21 与用户定义匹配吗？** 历史报告和按原冻结文件复算都是 user 21/21、heldout 27/30，但这不能直接作为真实验收。把用户对 4 张冲突卡的修正纳入后，R23 严格验收是 **17/21**（宽限把“篝火原 hero 测试环境不足”单列后 **18/21**）。冲突卡是镜魔师 `9396662`、重型电子人 `92895501`、增援 `32807846`、篝火 `85106525`。R23.1 冻结用户期望下，模型通过 **30/31 entries、20/21 cards**，唯一未通过为天底 `1984618`（期望 `starter_direct`，模型 `starter_indirect`）。
2. **程序能自动发现镜魔师的独立动点路线吗？** 能。模型没有卡名/卡号特判；在 `d_icebarrier_link` 的 `S0_lone` 中通过上下文搜索找到轨迹：通常召唤 `9396662` → 额外召唤 Link-1 `60303245` → 墓地触发 `e2` 把 `17197110` 加入手卡，`gain=2`，因此输出 `starter_direct`。轨迹和 `capability` 保存在 `acceptance_r231_results.json` / 角色分析证据中。
3. **镜魔师的展开件能力能被独立识别吗？** 能。同一张卡在 `S2_field_body` 上下文得到 `improves=true、gain=3`，轨迹包含 `17197110` 的 `activate e1`；模型同时输出 `extender_pre`、`extender_post`、`extender_any`，与 `starter_direct` 分开由不同上下文证据支持，并不以“有 starter 字段”推定。
4. **重型电子人在什么条件下是辅助卡？** 它需要满足手牌/场上展示条件（解析出的 `e1` 要求手牌有 `征服斗魂` 机械族怪兽，`e2` 要求展示暗属性手牌，`e3` 要求展示地/炎属性手牌两张），在这些条件下它的效果是回手/抽卡/伤害等资源与辅助效果，不自行建立展开。在 `vs` 卡组中模型给出 `support`、`hand_brick`、`random_gain`、`material_for_extra`、`engine_piece`，没有 `starter_*` 或 `extender_*`。
5. **重型电子人是否存在真实反例成为补点？** 在本次穷举的上下文（`S0_lone`、`S1_filler`、`S2_field_body`、`S_post_starter`、`S_extra_field`、`S1_partner`、墓地和除外上下文）中没有观察到“使用该卡使可达能力相对基线增加”的轨迹；`S1_partner` 中有效但 `improves=false`。因此没有已验证的反例。语义中存在带展示条件的 `self_summon` 分支，若未来找到满足展示且产生净能力增益的手牌/场面，应能由同一模型识别；这是尚未解决的边界，不能据此硬编码为补点。
6. **增援和愚蠢埋葬能用统一的间接动点判据吗？** 能。统一判据在 `role_decide.starter_decision`：`S0_lone` 有自身动作轨迹且有效；若只有 `has_search`/`has_send`/`has_revive` 且没有 `self_summon`/`tokens`/`extra_normal`/`terminal`，则归为 `starter_indirect`（不是按卡名）。增援 `32807846` 在 `hero` 中轨迹为检索 `27780618` → 通常召唤 → 墓地触发检索，`starter_indirect`，并因后续独立展开得到 `extender_pre/any`；在无目标的 `d_plain` 中只输出 `hand_brick`。愚蠢埋葬 `81439173` 通过从卡组送墓 `50720316` 触发墓地路线，得到 `starter_indirect` 和 `starter_extender`。
7. **篝火能在合适卡组自动识别为动补一体吗？** 能。在 `d_snake_eye` 中 `85106525` 激活检索 `90241276`，后者触发自跳和检索 `89023486`，因此输出 `starter_indirect`、`starter_extender`、`extender_pre`、`extender_post`、`extender_any`。在 `hero` 中没有合法的炎族 4 星以下目标，只输出 `hand_brick`；原 R23 在 hero 环境否定篝火是测试环境不足，不是模型失败。R23.1 冻结期望保留“hero 环境”和“炎族环境”两种上下文。
8. **为什么强欲之壶不是确定性动点？** 解析结果是 `kind=draw`、`random=True`；`cap_common.EFFECTIVE_SUPPLY` 与 `TERMINAL_SUPPLY` 都不含 `draw`，`supplies_ops_summon._apply_draw` 只增加 `drawn` 计数，不生成确定的手卡实例；`static_decision` 只把 `has_draw` 输出为 `random_gain`。因此 `E_draw` 的角色是 `random_gain`、`engine_piece`、`hand_brick`，没有 starter/extender；A/B 反事实中 B 去掉效果后 `random_gain` 也消失。
9. **如何判断场上的价值能否被当前卡组使用？** `capability.capability(state)` 对每个可达状态重新枚举动作：`field_power` 只计非 token、正面、由特殊召唤产生且有有效果的怪兽，或攻击力≥2500 的效果/额外卡组怪兽；`actions` 只计 `_effective_action_supply` 的有效动作，`extra`/`material_for_extra` 通过卡组与额外卡组身份和素材需求计算。`starter_metrics.usable_field_value` 取 `S0_lone` 轨迹终态的 `field_power` 数量；没有被当前卡组合法动作/素材/检索目标接住的身板不计价值，也没有给攻击力等原始数值加权。
10. **如何避免把随机抽卡当成确定性展开？** 抽卡 supply 被排除在有效/终局 supply 集合之外，抽卡只改变 `state.drawn`，不创建可操作的手卡对象；`explore_v2._stochastic` 对非 draw 的 `random` supply 标记随机，draw 本身不进入 starter/extender 的有效性判断；只有 `static_decision` 的 `random_gain` 保留随机收益标记。因此“抽 1”不会被当作一卡动点或展开件。
11. **如何区分展开件和手牌废件？** 展开件必须有当前上下文中的有效动作轨迹和增益：`_best` 要求 `capability.effective` 且 `_uses_card` 为真，`starter_decision`/`extender_decision` 要求 `trace`、`improves` 和 `_trace_expands`；`hand_brick` 只在手中上下文没有 `improves` 且不属于前 8 个展开角色时输出，并附带 `no_use_in_hand`、`no_start_alone`、`needs_caller`、`needs_deck_target` 等状态。`hand_brick` 不是永久标签，可与 `support`、`engine_piece`、`material_for_extra` 并存（如重型电子人）；篝火在 hero 与 `d_snake_eye` 的不同结果就是上下文依赖的证据。
12. **如何区分泛用手牌代价与需要特定搭档？** `demand` 的 `filter` 决定代价/条件是否具体：`starter_metrics._hand_cost_kind` 用 `static_links._filt_specific` 区分 `generic`、`specific`、`self`；`role_partners._auto_partners` 只在 `have_zone`/`target_zone`/`consume_zone` 带有具体 filter 时，按卡组中卡片身份匹配候选搭档；对 `TO_GRAVE`/discard 相关效果还会反向搜索可作为 discarder 主动效果的卡。空 filter 的泛用弃手只有“有手牌可付”的成本，不自动生成特定搭档。
13. **同一效果改变身份会改变角色吗？** 会。虚拟 F 从 4 星变为 5 星后，`normal_summon_body` 消失、`requires_tribute` 变为 true；通常怪兽身份使其变成 `support`、`normal_summon_body`、`hand_brick`；光属性恶魔族身份与基础版相同。虚拟 H 在无合法陷阱目标、普通终局陷阱目标、白银城卡组三种身份/卡组下角色不同；虚拟 J 有无通常召唤目标和 `normal_used` 状态改变能力；虚拟 K 额外卡组存在时锁使额外动作从 2 降到 0。语义效果未改，变的是身份或状态。
14. **锁的真实效果能由可达动作变化计算吗？** 能。虚拟 K 的结果是：额外卡组存在时 `extra_actions_before_lock=2`、`extra_actions_after_lock=0`、`lock_changed_actions=true`；锁前 `pre_activation_extra_actions_before=1`、锁后 `pre_activation_extra_actions_after=0`；额外展开已经完成后没有可被锁的动作，`extra_actions=0`、`lock_effect=none`。`starter_metrics._lock_effect` 也以枚举动作数之差度量锁效果，不把锁当成固定文本惩罚。
15. **是否存在不依赖人工打分的角色判断方法？** 有。角色由 `scorer` 的 R23 解析语义（demands/supplies/locks/triggers）、`contexts_v2` 的状态上下文、`explore_v2` 的有界可达搜索和 `capability` 的有效动作计数决定，没有人工效果权重、没有给卡片设置强弱分数、没有按卡号/卡名/系列名分类特判（卡号只出现在验收数据、虚拟卡注册、引擎探针和审计夹具中）。人类定义只作为独立验收标签。当前仍有 30/248 个效果带未建模项（12.1%）、验收导出 `semantic_status` 字段为 null、`retained_expansion_after_interruption` 为缺失 null，因此方法不是完备的。
16. **4 张虚拟动点能在不同环境显示不同优势吗？** 能。`starter_quality_r231.json` 用 8 个环境 × 4 张虚拟动点、16 个维度输出，不做归一化或加权和；A、B 在 7/8 个环境支配 C，在 `no_normal_dependent` 中所有对都不可比；A/B/C/D 的维度差异保留（例如 A/B 的 `deterministic_followup_steps=2`，C=1，D=0；D 的 `hand_cost_kind=['self']`、`normal_summon_cost=false`、`searchable_targets=78`；B/D 有 `hopt_key_present=true` 且 B 的 `actions_disabled_by_locks=0`、A/C 为 0、D 为 3）。维度随环境变化记录在 `dimensions_changing_with_env`。
17. **有多少个抽象预测被引擎验证？** 引擎实验共 16 个 probe 行，其中 14 个有确定性期望关键字：**10 verified、4 unverified、0 error**；14 个序列驱动各 12 步；另有 2 个无确定性期望的 probe（灰流丽、无限泡影）不计入 verified/unverified。4 个未通过为篝火、刻魔棺材、时钟陷阱、天底，均保存了抽象计划、合法动作标签、分歧步骤与缺失语义。R17 arena 可用且有 3 个本地对照检查。
18. **新 heldout 表现如何？** R23.1 冻结 heldout 共 102 entries：非争议 67 entries 通过 66（98.5%），争议 35 entries 通过 30（85.7%）；R23.1 冻结 user 31 entries 通过 30（96.8%），21 张卡中 20 张全部通过。非争议角色指标多数 precision/recall 为 1.0；`starter_conditional` recall 为 0.9286（13/14），唯一失败 `53303460` 是仪式魔法缺失导致条件不成立；user 的 `starter_direct` recall 为 0.8571（唯一失败 `1984618`）。总节点数 5953，unknown（预算/深度耗尽）48/133 rows（36.1%）。
19. **还有哪些系统性误判？** 见第 4 节：天底“直接/间接”期望冲突、魔神仪-蜡烛人偶卡组缺仪式魔法、旧 heldout 中有 13/30 未通过（interaction/utility/extender_post/starter_any 等旧词汇或上下文未覆盖）、引擎 4 个未验证探针来自探针目标/提示链设置、30/248 个效果有未建模项、48/133 行搜索被预算/深度截断、部分静态文本规则仍是启发式、`retained_expansion_after_interruption` 未实现。没有用完整对局胜率作为角色证据。
20. **是否准备好进入 R24 五卡手牌分析？** 基本准备好，但需限定范围。已有 7 个手牌 API、6 个样例环境、10 个初步用例、结构化结果与中文解释，且没有手牌综合分；已有 hopt 重复、通常召唤冲突、卡组目标在手、五卡联合轨迹等初步观察。限制是：部分手牌搜索预算耗尽（如 h01 150 节点截断）、某些手牌互动/连锁/干扰未建模、`hand_brick`/目标可用性仍依赖当前简化状态；R24 应先扩大状态/连锁建模和预算，再评估更多组合。

## 1. 实验与实现内容

- 新模块位于 `experiments/circular_v2/r231/`，角色引擎通过 `role_v2.analyze_card` 暴露；`patches.py` 对 R23 解析/动作层做只读运行时补丁（虚拟语义、状态克隆事件、身份过滤、锁/素材/触发等），不修改 MDPro3 目录和数据库。
- 反事实与资源模型：`counterfactual_v2.py` 输出 21 行 A/B/C 反事实与贡献分解；`virtual_cards.py` 输出虚拟 F–L 7 行；`virtual_identity.py` 输出 F/H/J/K 身份反事实；`starter_quality.py` 输出 4×8 维度矩阵；`engine_lab.py` 输出原版 ocgcore/R17 arena 探针与序列；`hand_api.py` 输出 R24 API 与 10 个初步用例；`audit_r23.py` 完成 R23 验收审计。
- 工程整理：对 `r23` 超过 200 行的模块按职责拆分（`identity`、`materials`、`effect_parse`、`effect_req`、`effect_supply`、`supplies`、`v2_eval`、`roles`、`v2_extra_filters` 等），并确保 `r23` 与 `r231` 下所有 `.py` 文件不超过 200 行；拆分保持原接口与行为，`patches.py` 对 `supplies._cand_score`/`_apply_one` 的猴子补丁路径仍生效。

## 2. 复现命令与环境

```bash
# Python 3.12.3 / Anaconda Python，工作目录：实验 worktree 根目录
python -m experiments.circular_v2.r231.run_r231
python -m pytest experiments/circular_v2/tests/test_r231.py -q
python -m pytest experiments/circular_v2/tests -q --disable-warnings
# 浏览器可视化（本地只读服务；不要修改 MDPro3）
python -m experiments.circular_v2.r231.visual_r231 8765
# 浏览器访问 http://127.0.0.1:8765/（已在 Chromium + Playwright 实测）
```

- 环境：Windows 11，Python 3.12.3，Node v22，Playwright/Chromium 本地已安装；数据库只读使用 `cards.cdb`、`strings.conf`、`script_model/_out/v2.sqlite3`、`experiments/circular_v2/r12_cache/index_v2.sqlite3` 与 MDPro3 的 `script.zip`。
- `run_r231` 本次全量耗时 **14.466 s**；分步骤：acceptance 4.191 s、audit 0.538 s、counterfactual 1.202 s、virtual_cards 0.030 s、virtual_identity 0.072 s、starter_quality 1.291 s、engine 4.983 s、hand_api 2.003 s。进程 RSS 从约 24.63 MB 到 202.95 MB（均为 `psutil` 观测值）。
- 缓存效果：acceptance 133 rows 对应 127 个 `(cid, deck)` 分析；`effect_parse._card_semantics_cached` 在首次评估后 `hits=407405 / misses=427`（命中率 99.9%），同一进程第二次评估 3.91 s，对比首次 4.34 s（约 9.9% 加速）。缓存不改变结果。
- 搜索深度与预算：acceptance `depth=4, budget=180`（133 rows）；audit/counterfactual 主分析 `depth=3~4, budget=120~180`；starter_quality `depth=3, budget=150`；hand_eval 默认 `depth=3, budget=150`；engine model reference `depth=2, budget=80`。
- 未知率：acceptance user 21/31（67.7%）、heldout non-disputed 18/67（26.9%）、disputed 9/35（25.7%）、合计 48/133（36.1%）为预算或深度耗尽；`semantic_status` 在验收导出中为 null，按解析层统计 119 张卡、248 个效果中 30 个效果有未建模项（12.1%，numeric_check 9、parse_error 8、event_reason 6、fusion_summon_materials_unmodeled 4、location_count 3）。


## 2.1 新留出数据与角色级指标

数据划分（均在冻结文件 `acceptance_r231/FROZEN.md` 与 `MANIFEST.sha256` 中固定，未与 R23 历史冻结混用）：

- 用户 21 卡：`user_cases_r231.json`，31 条环境/上下文预期；来源字段保留 R23 原预期、`basis`、`changed`、`note`。
- R23.1 新 heldout：`heldout_r231.json`，102 张/条真实卡，35 条 `disputed=true` 单独报告，67 条非争议计入确定性准确率；不包含 R23 开发/调试卡。
- R23 历史 heldout（30 卡）与 R23.1 新 heldout 分开存放；引擎探针卡单独在 `engine_validation_r231.json`，不并入准确率分母。
- 无“任意角色命中即通过”的宽泛匹配：验收逐断言检查 `present`/`absent`，`starter_any`/`extender_any` 也是按 starter/extender 家族聚合，不是任意角色。

R23.1 新 heldout 非争议 67 条（66 通过，unknown 18 条）角色级混淆：

| 角色 | tp | fp | fn | tn | n | precision | recall |
|---|---|---|---|---|---|---|---|
| engine_piece | 14 | 0 | 0 | 1 | 15 | 1.0 | 1.0 |
| extender_any | 3 | 0 | 0 | 12 | 15 | 1.0 | 1.0 |
| extender_post | 1 | 0 | 0 | 0 | 1 | 1.0 | 1.0 |
| extender_pre | 1 | 0 | 0 | 0 | 1 | 1.0 | 1.0 |
| hand_brick | 6 | 0 | 0 | 3 | 9 | 1.0 | 1.0 |
| interaction | 3 | 0 | 0 | 0 | 3 | 1.0 | 1.0 |
| material_for_extra | 10 | 0 | 0 | 0 | 10 | 1.0 | 1.0 |
| normal_summon_body | 4 | 0 | 0 | 0 | 4 | 1.0 | 1.0 |
| random_gain | 4 | 0 | 0 | 0 | 4 | 1.0 | 1.0 |
| search_access | 1 | 0 | 0 | 3 | 4 | 1.0 | 1.0 |
| starter_any | 0 | 0 | 0 | 36 | 36 | None | None |
| starter_conditional | 13 | 0 | 1 | 0 | 14 | 1.0 | 0.9286 |
| starter_direct | 3 | 0 | 0 | 28 | 31 | 1.0 | 1.0 |
| starter_indirect | 1 | 0 | 0 | 0 | 1 | 1.0 | 1.0 |
| starter_pseudo | 1 | 0 | 0 | 0 | 1 | 1.0 | 1.0 |
| support | 19 | 0 | 0 | 0 | 19 | 1.0 | 1.0 |
| terminal_resource | 7 | 0 | 0 | 0 | 7 | 1.0 | 1.0 |

用户冻结 31 条（30 通过，unknown 21 条）角色级混淆：

| 角色 | tp | fp | fn | tn | n | precision | recall |
|---|---|---|---|---|---|---|---|
| engine_piece | 1 | 0 | 0 | 0 | 1 | 1.0 | 1.0 |
| extender_any | 1 | 0 | 0 | 3 | 4 | 1.0 | 1.0 |
| extender_post | 1 | 0 | 0 | 0 | 1 | 1.0 | 1.0 |
| extender_pre | 3 | 0 | 0 | 0 | 3 | 1.0 | 1.0 |
| hand_brick | 4 | 0 | 0 | 8 | 12 | 1.0 | 1.0 |
| interaction | 1 | 0 | 0 | 0 | 1 | 1.0 | 1.0 |
| material_for_extra | 2 | 0 | 0 | 0 | 2 | 1.0 | 1.0 |
| random_gain | 2 | 0 | 0 | 0 | 2 | 1.0 | 1.0 |
| revive_utility | 1 | 0 | 0 | 1 | 2 | 1.0 | 1.0 |
| search_access | 3 | 0 | 0 | 2 | 5 | 1.0 | 1.0 |
| starter_any | 0 | 0 | 0 | 8 | 8 | None | None |
| starter_conditional | 2 | 0 | 0 | 0 | 2 | 1.0 | 1.0 |
| starter_direct | 6 | 0 | 1 | 14 | 21 | 1.0 | 0.8571 |
| starter_extender | 1 | 0 | 0 | 0 | 1 | 1.0 | 1.0 |
| starter_indirect | 3 | 0 | 0 | 0 | 3 | 1.0 | 1.0 |
| starter_pseudo | 1 | 0 | 0 | 2 | 3 | 1.0 | 1.0 |
| support | 5 | 0 | 0 | 0 | 5 | 1.0 | 1.0 |

说明：`starter_any` 在非争议/用户中只有负例（precision/recall 为 null），不把它当作有正例的准确率；`starter_conditional` 在非争议中 tp=13, fn=1（漏 53303460），`starter_direct` 在用户中 tp=6, fn=1（漏 1984618）。`unknown` 统计包含 `budget_exhausted` 或 `depth_exhausted` 的行，按上面逐行结果单独报告。

## 3. 历史回归与负面结果

- `pytest experiments/circular_v2/tests/test_r231.py -q`：**9 passed**。
- `pytest experiments/circular_v2/tests -q --disable-warnings`：**307 passed**（修复拆分后的 `identity_filter` re-export 缺失前为 306 passed, 1 failed；修复后全量通过，最终结果见交付信息）。
- 保留的负面结果：R23 heldout 用 R23.1 模型回测 17/30；R23.1 非争议 heldout 唯一失败 `53303460`；R23.1 user 唯一失败 `1984618`；引擎 4 个 unverified；4 个虚拟/身份实验中有 `retained_expansion_after_interruption=null`；可视化早期 ThreadingHTTPServer 跨线程复用 SQLite 导致上传分析 400，已改为单线程 `HTTPServer` 并通过浏览器实测（页面无 pageerror、无 4xx/5xx，上传 YDK 与反事实按钮均成功）。

## 4. 交付文件

- 代码：`experiments/circular_v2/r231/`、`experiments/circular_v2/r23/`（拆分与接口保持）、`experiments/circular_v2/tests/test_r231.py`。
- 结果 JSON：`experiments/circular_v2/r231_results/` 下 `acceptance_r231_results.json`、`r23_acceptance_audit.json`、`counterfactual_r231.json`、`virtual_cards_r231.json`、`virtual_identity_r231.json`、`starter_quality_r231.json`、`engine_validation_r231.json`、`hand_analysis_r231.json`、`r231_summary.json`。
- 中文报告：本文件以及 `ROUND23_ACCEPTANCE_AUDIT.md`、`CARD_ROLE_DEFINITION_V2.md`、`EFFECTIVE_RESOURCE_MODEL.md`、`CARD_ROLE_ENGINE_VALIDATION.md`、`CARD_CONTEXT_COUNTERFACTUAL.md`、`HAND_ANALYSIS_PREPARATION.md`。
- 历史冻结：`experiments/circular_v2/r231_results/acceptance_r231/` 为算法改动前冻结（commit `e371f82`）；`experiments/circular_v2/r23_results/` 未修改。
