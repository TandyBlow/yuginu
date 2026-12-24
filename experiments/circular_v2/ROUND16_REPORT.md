# ROUND16_REPORT —— 真实 ocgcore 战斗协议、有限回合胜负求解与无人工赋分的真实卡组比较

基线：`experiment/circular-v2-solver` / R15 提交 `cbe2c63`。
工作内容：`experiments/circular_v2/r16/`、`experiments/circular_v2/r16_results/`、`experiments/circular_v2/tests/test_r16_*.py`。
未修改 MDPro3 安装目录；未合并 `master`；所有实验使用真实本地 ocgcore DLL（SHA256 `8d101622f13e1e7117eb74bcba122630a37594c0741d28c8045a014adcf6ee29`，PE x86-64，2026-02-12）。

## 十六个问题的直接回答

1. **之前为什么进不了战斗阶段？**
   旧 `choice_filter.p0_legal_choices` 的 `allow_battle` 默认是 `False`（`head` 版本第 56 行），会把 `to_bp`、`to_m2`、`attack:*` 全部过滤掉；旧 `native_choices` 的 `MSG_SELECT_BATTLECMD` 攻击项没有 `direct/sequence/code` 信息；旧 `events.py` 不解析 `MSG_ATTACK(110)`、`MSG_BATTLE(111)`、伤害、LP 变化和 `MSG_WIN(5)`；旧 `SELECT_CHAIN(16)` 长度与字段偏移也不对。R16 把 `normalize_spec` 默认设为 `allow_battle=True`，同时补齐事件、选择与快照解析后，真实引擎的战斗阶段、攻击宣言、伤害步骤、回放、LP/胜利事件才全部打通。

2. **现在真实战斗协议支持哪些操作？**
   支持进入 BP、攻击宣言、直接/对怪/多段攻击、取消攻击、目标消失后的 replay（`SELECT_YESNO desc=30`）、伤害步骤连锁、攻击/表示形式变化、战斗破坏与遗言触发、穿刺、战斗阶段陷阱/效果连锁、MP2、EP、换边、真实抽卡、LP 变化、战斗伤害/效果伤害/特殊胜利/卡组抽空/平局胜利事件解析。25 个定向真实场景全部 replay 一致、无 Lua 回退；9 个脚本相关场景 Lua 与 V2 差分完全一致。已观察到的原始消息类型见 `r16_results/battle_regression.json`；`SELECT_OPTION(14)`、`SELECT_UNSELECT_CARD(26)` 在真实卡组 rollout seed10 探针中出现；`FIELD_DISABLED(56)` 仅完成事件解析，尚无定向场景触发。

3. **能否自动发现真实引擎确认的斩杀路线？**
   能。`find_lethal` 用真实引擎枚举合法动作，返回 `FOUND_LETHAL / PROVEN_NO_LETHAL / BUDGET_EXHAUSTED / PROTOCOL_UNSUPPORTED / ENGINE_ERROR / REPLAY_MISMATCH`；找到的路线由真实引擎从初始状态重放确认。例：3 张青眼白龙直达 8000 LP 斩杀 4 个决策扩展、0.29s、replay OK；诚实攻击步骤、穿刺、二连击、效果伤害场景均找到并重放确认。真实 40 张初始卡组在 budget=3 时为 `BUDGET_EXHAUSTED`，没有把它冒充为“无解”或“无路线”。

4. **不给理想终场，能否找到获胜操作？**
   在字段可判定的状态可以：求解器只拿真实初始状态、合法动作、已观察伤害/LP/攻击次数等，不预设固定连招或终场。1 张青眼预算 1 为 `BUDGET_EXHAUSTED`；2 张青眼对 8000 LP 穷举得到 `PROVEN_NO_LETHAL`（23 次扩展、205 步）。完整 40 张起手（原神 vs 耀圣，seed=7）当前预算下为 `BUDGET_EXHAUSTED`，未声称找到完整自动连招。

5. **能否自动选择攻击顺序/目标？**
   能。求解器按引擎报告的攻击/目标/效果选项自动展开，且顺序只用于排序、不剪枝。3 青眼：有序搜索 4 次扩展/0.29s，按引擎原始顺序 73 次扩展/14.7s，状态同为 `FOUND_LETHAL`；先清前场再直击的场景有序 4 次扩展/0.36s，原始顺序 18 次/2.94s；两种顺序结果一致。真实引擎给出的“不能直击/自约束”也直接成为合法动作约束（Zombyra、酸素魔像场景验证）。

6. **能否计算一次干扰后的斩杀能力？**
   能，区分 A 对手全放弃、B 一次干扰、C 两次、D 三次、E 固定公开信息策略、F 穷举小场景全部对手响应；一次干扰定义为“对手在同时提供 pass/decline 的 SELECT_CHAIN / SELECT_EFFECTYN / SELECT_YESNO / SELECT_OPTION / SELECT_IDLECMD / SELECT_BATTLECMD 上做一次可选非放弃动作”，强制动作与已发动效果的目标/代价选择成本为 0。1 青眼 vs LP3000 + 盖放强制脱出装置：A=`FOUND_LETHAL`，B=`PROVEN_NO_LETHAL`（3 次扩展），replan 6 个干扰点 0 个仍可斩杀。3 青眼 vs LP6000 + 同陷阱：A 3 次扩展找到，B 62 次扩展仍 `FOUND_LETHAL`，8/8 个单干扰点 replan 成功。

7. **能否计算对手下回合斩杀威胁？**
   能。把当前状态经真实引擎推进到对手回合（EP、换边、抽卡、准备、主要、战斗），再以对手为攻击方求解；同时输出无防御路线、固定防御策略结果、最多 K 次干扰结果和单干扰 replan。1 青眼对手 vs LP3000 防守方：无防御 2 次扩展 `FOUND_LETHAL`；防守方盖放 `NEGATE_ATTACK` 并用 activate 策略时 `PROVEN_NO_LETHAL`（5 次扩展），K=1 也是 `PROVEN_NO_LETHAL`（6 次扩展），单干扰停止点 1 个（Negate Attack）。超阶乘/拉普拉斯/径武/协心代码语者/暗流体/鲜花女男爵/水晶翼脚本均存在且 V2 可加载，但其真实终场需要完整 combo 搜索，本轮未用人工预置终场冒充真实起手结果。

8. **能否识别真正阻止的无效化/破坏效果？**
   能识别本轮测试到的真实卡：强制脱出装置（回手）与攻击无效（Negate Attack）；`single_interference_replan` 会列出所有从无干扰路线中能打断的单干扰点及 replan 状态，只有重放确认的 `PROVEN_NO_LETHAL` 才计为“真正阻止”。不做跨卡组泛化声明，未测试的卡仍需实跑。

9. **原神和耀圣真实卡组结果？**
   原神：40 主卡/14 额外，25 种主卡，同卡名最大 3，主卡与额外全部有 Lua 与 V2 脚本；耀圣：40 主卡/14 额外，19 种主卡，最大 3，全部脚本可用。没有可靠本地禁卡表，实验明确使用“同名≤3”假设并单独保留 45 张原始版本。10 个配对样本的贪心真实 rollout 中，原神多为 TURN_LIMIT/少量负局，耀圣多为 TURN_LIMIT/少量胜局（见配对表）；`current_lethal / interference_one / next_turn_threat` 在 budget 3/2/2 下全部 `BUDGET_EXHAUSTED`，没有伪造 40 张卡的完整斩杀率。

10. **R10/R11 自动卡组的 combo 率优势是否转化为真实胜负优势？**
    本轮 10 个配对真实 rollout 未观察到可确认的胜负优势：G1 人类耀圣 vs R11 候选同为 2 胜/0 负/8 继续，G2 人类耀圣 vs R10 expanded_full 同样 2/0/8，观测差 0，未完成样本下界/上界均为 `[-0.9, 0.9]`。这既不能证明“有优势”，也不能证明“无优势”；还需要更大样本和更高搜索预算，不能把旧虚拟 combo 率直接当真实胜率。

11. **加启动点 vs 加手坑有什么区别？**
    在 10 配对样本里两者都只有有限信号：B1 少 1 张耀圣启动点（3→2）时，人类卡组 2 胜变为候选 1 胜（seed9 原本胜变成 TURN_LIMIT），差值区间 `[-0.9,0.9]`；B2（3→1）候选 0 胜，仍在区间内；A 系列（圆武 3→2/1/0）和 D/E（拆 combo 换手坑、拆手坑换 combo）都未出现可判定差异；F1（魔女的一击+炼装勇士·银鸟）候选多 1 胜但同时在 seed9 少 1 负，观测差仍为 0，区间 `[-0.9,0.9]`。当前结论：样本不足，不能断言启动点或手坑哪类更优。

12. **能否判断一次真实卡组替换是否有利？**
    目前能给出严格区间并拒绝过度结论，不能在小样本上判定“有利”。F1 替换：base 0 胜/2 负/8 继续，mod 1 胜/1 负/8 继续，但有 9 个配对样本一方未完成，观测差 0，界 `[-0.9,0.9]`；`observed` 只统计双方都已知胜负的配对，未知/继续保留在分母和上下界里。

13. **配对和增量计算节省多少时间？**
    配对：单个无威胁配对样本约 2.45s，完整威胁估计约 3.44s；14 对×10 样本全部跑约 8 分钟（单对 10 样本约 35s）。增量：替换未使用卡时整条 route 直接按 prompt hash 重放成功（无需搜索节点）；替换一个攻击者同 ATK 卡时，局部 replan 1 次扩展、从头 4 次扩展（节省 3 个节点），但 45 步小路线时间反而 -0.05s（0.287s vs 0.236s，session 初始化占大头），说明节点节省已出现、墙面时间收益要等更大搜索。跨状态缓存不能只看 turn/LP 的朴素 key：2 青眼 `PROVEN_NO_LETHAL` 会被同 turn/LP 的 3 青眼 `FOUND_LETHAL` 错复用，必须包含场面/卡序摘要。

14. **程序能否自主提出有证据的真实卡组修改？**
    能提出并做了冻结验收，但当前证据不足以接受。程序从当前卡组/对手卡组/R11 卡池枚举 850 个单卡替换空间，按预算评估 12 个单卡和 2 个双卡组合；仅按真实贪心 rollout 结果选择，无人工 3 张/比例/单卡强度指定。选出 `single_01`：移除 1 张 `欢聚友伴·抖抖海月水母(84192580)`、加入 1 张 `无限泡影(10045474)`，候选 YDK 在 `r16_results/autodeck/single_01.ydk`。发现种子（11,12）为 2 胜/0 负、LP 差和 19400；独立冻结种子（101–108）base 0 胜/2 负/6 继续、候选 0 胜/2 负/6 继续，LP 差和从 -26800 变为 -20200（7 个种子 LP 差值有变化；例如 seed108 从 -300 变 +2200），胜负差观测 0、不完全配对 6、界 `[-0.75,0.75]`，verdict=`cannot_determine_with_frozen_samples`。保留该候选 YDK 与逐卡 diff，不宣称已证实提升。

15. **当前主要计算瓶颈是什么？**
    每次搜索子分支新建 `DuelSession` + 加载 Lua/V2 + 回放前缀：`runner_init_v2` 中位约 0.110s，核心初始化（含脚本加载）约 0.163s（V2）/0.087s（Lua），带 2 步前缀的 runner 初始化约 0.106s；单次引擎提示往返仅 0.041ms，合法动作枚举 5.53µs，状态摘要 55µs，snapshot2 缓存读取 0.76µs，3 青眼完整战斗 43 个提示约 1.3ms。穷举 2 青眼 `PROVEN_NO_LETHAL` 4.7s / 23 次扩展 / 205 步主要花在会话重建。多进程 1/2/3 worker 跑 6 个任务墙钟 1.762/0.981/0.717s（3.41/6.11/8.37 task/s），峰值内存约 46MB。结论：近期不需要 C++ 批量调用或更低开销解析，优先做持久引擎/快照恢复或独立 ocgcore 分支复用；状态缓存与增量前缀在搜索规模变大后才有明显时间收益。

16. **没有完整决斗 AI，能否继续自动推进卡组构筑？**
    能有限推进：当前已经能用真实引擎 rollout 加冻结配对界筛选候选替换、自动生成 `.ydk` 和 diff，并对未知保持保守区间；但完整的 40 张“起手→combo→战斗”自动求解仍受搜索预算和会话重建限制，目前不能宣称替代完整决斗 AI。下一阶段的可行路径是持久引擎/快照恢复 + 真实 40 张组合前缀搜索 + 更多独立配对样本，而不是继续堆虚拟卡组或把未知样本当失败。

## 1. 真实战斗协议审计与修复

本地 DLL：2,448,384 字节，SHA256 `8d101622f13e1e7117eb74bcba122630a37594c0741d28c8045a014adcf6ee29`，21 个导出，与 R15 语料基线一致。关键协议修复：

- `experiments/circular_v2/native_prompts.py`：`SELECT_CHAIN(16)` 按本地 DLL 实测布局解析 11 字节头 + 14 字节条目（count=0 时 11 字节），保留 `hint_timing` 与 `flag`。
- `experiments/circular_v2/native_lengths.py`：type 16 长度 `11 + 14*count`。
- `experiments/circular_v2/native_duel.py`：`set_responseb` 缓冲区 512 字节（`SIZE_RETURN_VALUE=512`）。
- `experiments/circular_v2/native_choices.py`：type 10 攻击选项带 `direct`、`sequence`、`code`，保留攻击目标信息。
- `experiments/circular_v2/events.py`：补 `attack(110)、battle(111)、damage(91)、recover(92)、lpupdate(94)、win(5)、attack_disabled(112)、damage_step_start(113)、damage_step_end(114)、field_disabled(56)、pos_change(53)`，抽卡事件带 `codes`，去掉重复 pay_lp 分支。
- `experiments/circular_v2/scenarios.py`：`Debug.SetPlayerInfo` 支持 `start_count/draw_count/opp_draw_count`，`Debug.AddCard` 支持 removed/fzone 等区域。
- `experiments/circular_v2/extended_snap2_lua.py` + `extended_state.py`：snapshot2 追加真实 atk/def/表示形式表（arr[29]），供排序和公开信息使用。
- `experiments/circular_v2/choice_filter.py`：修复 `SELECT_UNSELECT_CARD` 对称剪枝可能把全部选项剪空导致 `NO_LEGAL` 的 bug（真实卡组 seed10 复现到 `symmetry_pruned=2, legal_choices=0`；修复后 seed10 正常 186 步 TURN_LIMIT，并加回归测试）。
- `experiments/circular_v2/r16/duel.py`：`normalize_spec` 默认 `allow_battle=True`，Runner 处理 retry、WIN 事件、完整回放与重放校验。

## 2. 真实战斗回归测试（25 个定向场景）

结果文件：`experiments/circular_v2/r16_results/battle_regression.json`（含每个场景的初始状态、提示/合法动作、动作序列、原始引擎事件、最终状态与 replay 校验）。全部 25 个场景 `replay_consistency.ok=true`，`fallback_scripts=[]`。9 个场景（穿刺、诚实伤害步骤、战斗破坏遗言、攻击无效、目标消失 replay、LP 回复、酸素魔像、效果伤害、特殊胜利）Lua vs V2 差分为 `match=true`。

| 场景 | 结果 | 胜利/原因 | 攻击/战斗 | 伤害记录 | 关键点 |
|---|---|---|---|---|---|
| direct_3000 | STOPPED | - | 1/1 | 对手 3000 | 直接攻击 |
| three_blue_eyes_lethal | WIN_SELF | (1,1) | 3/3 | 对手 3000×3 | 真实斩杀 |
| attack_position_battle | STOPPED | - | 1/1 | 对手 500 | 青眼 3000 打 召唤骸骨 2500 |
| defense_position_attacked | STOPPED | - | 1/1 | 无 | 守备破坏 |
| piercing | STOPPED | - | 1/1 | 对手 900 | 1900 穿刺 1800/1000 |
| equal_atk_mutual_destruction | STOPPED | - | 1/1 | 无 | 同攻互破 |
| lower_atk_attacker_loses | STOPPED | - | 1/1 | 我方 500 | 2500 打 3000 |
| honest_damage_step | STOPPED | - | 1/1 | 对手 3000 | 伤害步骤攻击力 3000→6000 |
| target_removed_replay | STOPPED | - | 2/1 | 对手 3000 | 强制脱出后 replay，`yes:d30`，第二击直击 |
| attack_cancel | STOPPED | - | 0/0 | 无 | 取消攻击 |
| attack_negated | STOPPED | - | 1/0 | 无 | 攻击无效，无战斗 |
| battle_destruction_trigger | STOPPED | - | 1/1 | 我方 400 | 巨大老鼠被战斗破坏触发遗言特召 |
| multiple_attacks | STOPPED | - | 2/2 | 对手 1000×2 | 二连击 |
| cannot_direct_attack | STOPPED | - | 0/0 | 无 | Zombyra 不能直接攻击，提示中无 attack |
| acid_golem_no_attack | STOPPED | - | 0/0 | 我方 2000 | 无素材不能攻击 + 准备阶段扣 2000 |
| effect_damage_lethal | WIN_SELF | (0,1) | 0/0 | 对手 800→LP0 | 效果伤害斩杀 |
| lp_recovery_no_heal | WIN_OPP | (0,1) | 1/1 | 我方 3000→LP0 | 不回复会败 |
| lp_recovery_with_heal | STOPPED | - | 1/1 | 我方回复 600，再受 3000 | LP 600 存活 |
| deck_empty_overdraw | WIN_OPP | (0,2) | 0/0 | 无 | 卡组抽空败 |
| special_victory_exodia | WIN_SELF | (1,16) | 0/0 | 无 | 真实抽到艾克佐迪亚头，特殊胜利 |
| first_turn_no_battle | STOPPED | - | 0/0 | 无 | 先攻第一回合无 to_bp |
| turn2_battle_available | STOPPED | - | 0/0 | 无 | 第二回合有 to_bp |
| mp2_after_battle | STOPPED | - | 1/1 | 对手 3000 | 进入 MP2（新阶段 raw `0001`，phase=256） |
| opponent_turn_draw_actions | STOPPED | - | 1/1 | 我方 100 | 对手回合真实第 6 抽（11091375）、召唤、攻击 |
| two_full_turns_real_draw | TURN_LIMIT | - | 3/3 | 我方 100+1900+1900 | 双方换边、真实抽卡、双方攻击 |

原始消息类型观察：`[2, 5, 10, 11, 12, 13, 15, 16, 18, 31, 32, 33, 40, 41, 50, 53, 60, 61, 62, 63, 70, 71, 72, 73, 74, 83, 90, 91, 92, 110, 111, 112, 113, 114, 162]`。提示类型：`SELECT_BATTLECMD, SELECT_CARD, SELECT_CHAIN, SELECT_EFFECTYN, SELECT_IDLECMD, SELECT_PLACE, SELECT_YESNO`。3 青眼真实路线（中文）：`对方结束阶段 → 放弃连锁 → 我方进入战斗阶段 → 放弃连锁 → 我方宣言攻击 青眼白龙(0) → 连续放弃连锁 → 宣言攻击(1) → 连续放弃连锁 → 宣言攻击(2)`，每次直击伤害 3000，共 3 次，`WIN_SELF` 原因 1。

## 3. 单回合斩杀求解器

文件：`r16/lethal.py`、`search_core.py`、`search_branch.py`、`lethal_order.py`、`verify_route.py`、`format.py`。状态机：

- 只在引擎报告的合法动作上做 DFS；攻击方 OR，对手阻断 AND（universal 模式）；决策节点预算计数；同路径 `(prompt, prompt_hash, state_digest)` 防循环；不按分数剪枝。
- 找到路线后从初始状态由真实引擎重放，确认 WIN 事件与胜者；否则返回 `REPLAY_MISMATCH`。
- `PROVEN_NO_LETHAL` 仅在所有可达决策节点穷举完、无 unsupported/error/budget 时返回，并写入 `completeness_basis`。

演示结果（`r16_results/solver_demos.json`）：

| 场景 | 状态 | 决策扩展 | 引擎步数 | replay |
|---|---|---|---|---|
| three_be_lethal | FOUND_LETHAL | 4 | 43 | true |
| two_be_no_lethal | PROVEN_NO_LETHAL | 23 | 205 | - |
| one_be_budget1 | BUDGET_EXHAUSTED | 1 | 4 | - |
| honest_damage_step_lethal | FOUND_LETHAL | 4 | 17 | true |
| piercing_lethal | FOUND_LETHAL | 3 | 14 | true |
| multiple_attacks_lethal | FOUND_LETHAL | 5 | 39 | true |
| effect_damage_lethal | FOUND_LETHAL | 2 | 4 | true |
| real_40_card_initial_state | BUDGET_EXHAUSTED | 3 | 8 | - |

## 4. 有限干扰与下一回合威胁

结果：`r16_results/interference.json`、`r16_results/threat.json`。

干扰定义写在结果 JSON 中：对手在提供 pass/decline 的可选提示上做一次非放弃动作成本为 1；强制动作和已发动效果的目标/代价选择成本为 0。小场景全模式结果：

| 场景 | A 放弃 | B 一次 | C 两次 | D 三次 | E activate | F 穷举 | replan |
|---|---|---|---|---|---|---|---|
| 1 青眼 LP3000 + 强制脱出 | FOUND | PROVEN_NO(3) | PROVEN_NO(3) | PROVEN_NO(3) | PROVEN_NO(2) | PROVEN_NO(3) | 0/6 |
| 3 青眼 LP6000 + 强制脱出 | FOUND(3) | FOUND(62) | FOUND(62) | 未跑 | FOUND(3) | 未跑 | 8/8 |

下一回合威胁（真实 `Negate Attack`）：无防御 `FOUND_LETHAL`（2 扩展）；防守方 activate `PROVEN_NO_LETHAL`（5 扩展）；K=1 `PROVEN_NO_LETHAL`（6 扩展）；列出 1 个真正停止干扰（Negate Attack）。无防御场景本身在忽略防御时为 `FOUND_LETHAL`（2 扩展）。

## 5. 有限回合胜负数学

文件：`r16/horizon_math.py`、`horizon_ctx.py`、`horizon_core.py`、`horizon_api.py`、`interval_real.py`；结果 `r16_results/interval_results.json`。输出 `win_by_T/loss_by_T/draw_by_T/continue_at_T/search_unknown/future_win_interval`，区间 `[L,U]`，未完成为保守区间；区分“T 回合内事件未发生”与“未来整局胜率仍包含继续状态”。机会节点平均自检通过（完整分布 win0.25/loss0.50/continue0.25；部分区间 `[0.5,1.0]`、unknown_U 0.5）。

| 场景 | T=1 | T=2 | T=3 | T=4 |
|---|---|---|---|---|
| 3 青眼（budget 10） | complete win=1.0 | complete win=1.0 | complete win=1.0 | complete win=1.0 |
| 2 青眼（budget 24） | complete continue=1.0, win=0.0 | unknown win=[0,1], unknown=1.0 | unknown win=[0,1], unknown=1.0 | unknown win=[0,1], unknown=1.0 |

2 青眼的 T≥2 只是预算保守未知，不是“0 胜率”，也未调用无限求解器冒充低成本结果。

## 6. 真实 40 张初始状态与卡组清单

结果：`r16_results/deck_inventory.json`（25 个主卡 40 张的卡组，含 R5/R10/R11）。关键卡组：

- `原神.ydk`：主 40/额外 14，25 种，最大同名 3；含圆武×3、径武×1、西格玛×1、减武×1、超阶乘×1、方程式×1、灰流丽×3、锁鸟×2、幽鬼兔×2、欢聚友伴×2、小世界×2、无限泡影×2 等；主卡与额外全部 Lua/V2 可用。
- `耀圣.ydk`：主 40/额外 14，19 种，最大同名 3；含卢西娜×3、狄娜×3、蕾吉娜×3、绝解的狱神门×3、天救龙×3、效果遮蒙者×3、灰流丽×3、欢聚友伴×3、诗之狱神精×2、回乡平行体×2、无垢者×2、混绝狱神×2、锁鸟×2 等；全部 Lua/V2 可用。
- 无本地可靠禁卡表；统一声明“同名≤3 合法性假设”，45 张原始版本保留为单独控制，不混入正式 40 张实验。
- 实现随机洗牌（seed 派生主/额外顺序）、真实起手 5 张、先攻首回合不抽、后手真实第 6 抽、搜索后洗牌由引擎执行、区域/卡片实例跟踪、额外/GY/除外/灵摆区/计数器/atkdef 快照；`build_initial_state` 拒绝非 40 张卡组。

## 7. 配对真实卡组替换实验（14 对 × 10 配对种子）

数据：`r16_results/paired/paired_summary.{json,csv}` 与 `paired/samples/*.json`（逐样本保留双方起手、真实 draw、LP、rollout 动作数、replay、lethal/interference/threat 状态）。配置 `max_turns=4, lethal_budget=3, interference_budget=2, threat_budget=2, check_threat=true, mode=v2`，所有对共用种子 1–10 与对手卡组。差值 = mod - base；`observed` 只计双方 rollout 均已知胜负的配对，继续/未知计入分母和上下界。

| 对 | n | base 胜/负/继续/未知 | mod 胜/负/继续/未知 | observed | 下界/上界 | 变化数 |
|---|---|---|---|---|---|---|
| A1 圆武 3→2 | 10 | 0/2/8/0 | 0/1/9/0 | 0.0 | [-0.9, 0.9] | 1 |
| A2 圆武 3→1 | 10 | 0/2/8/0 | 0/0/10/0 | 0.0 | [-1.0, 1.0] | 2 |
| A3 圆武 3→0 | 10 | 0/2/8/0 | 0/0/10/0 | 0.0 | [-1.0, 1.0] | 2 |
| B1 卢西娜 3→2 | 10 | 2/0/8/0 | 1/0/9/0 | 0.0 | [-0.9, 0.9] | 1 |
| B2 卢西娜 3→1 | 10 | 2/0/8/0 | 0/0/10/0 | 0.0 | [-1.0, 1.0] | 2 |
| B3 卢西娜 3→0 | 10 | 2/0/8/0 | 2/0/8/0 | 0.0 | [-0.8, 0.8] | 0 |
| C1 狱神精换朱诺 | 10 | 2/0/8/0 | 1/0/9/0 | 0.0 | [-0.9, 0.9] | 1 |
| C2 朱诺换狱神精 | 10 | 2/0/8/0 | 1/0/9/0 | 0.0 | [-0.9, 0.9] | 1 |
| D1 拆超阶乘换手坑 | 10 | 0/2/8/0 | 0/1/9/0 | 0.0 | [-0.9, 0.9] | 1 |
| D2 拆径武换手坑 | 10 | 0/2/8/0 | 0/1/9/0 | 0.0 | [-0.9, 0.9] | 1 |
| E1 拆手坑换径武 | 10 | 0/2/8/0 | 0/1/9/0 | 0.0 | [-0.9, 0.9] | 1 |
| F1 魔女一击+银鸟 | 10 | 0/2/8/0 | 1/1/8/0 | 0.0 | [-0.9, 0.9] | 2 |
| G1 人类耀圣 vs R11 | 10 | 2/0/8/0 | 2/0/8/0 | 0.0 | [-0.9, 0.9] | 2 |
| G2 人类耀圣 vs R10 | 10 | 2/0/8/0 | 2/0/8/0 | 0.0 | [-0.9, 0.9] | 2 |

所有对的 `current_lethal/interference_one/next_turn_threat` 10/10 为 `BUDGET_EXHAUSTED`，因此这些列只说明“当前预算下未决”，不参与胜负声称。F1 变化：seed2 base TURN_LIMIT→mod WIN_SELF（双方未完成，计入上界），seed9 base WIN_OPP→mod TURN_LIMIT（也未完成）。B1 seed9 base WIN_SELF→mod TURN_LIMIT。G1/G2 seed6/seed10 各有胜负/继续交换。所有配对 rollout 的 `replay_ok=true`、无脚本回退；seed10 在修复 `SELECT_UNSELECT_CARD` 剪枝 bug 后重跑。

## 8. 增量计算、前缀转移与早期决策

结果：`r16_results/incremental.json`。

- 替换未使用卡：直接 hash 重放 `ok=true`（0.215s，12 条事件），语义重放命中，无回退匹配，避免新搜索节点。
- 替换一个攻击者为同 ATK 不同卡：直接重放于 prompt 2 分歧失败；语义重放于 `attack:c89631139:2` label 缺失失败；匹配前缀 34 步后局部 replan `FOUND_LETHAL` 1 次扩展（0.287s），从头 4 次扩展（0.236s）；节点节省 3，时间收益 -0.0509s（小路线下初始化主导）。
- 移除一个攻击者：直接/语义重放都失败，从头 `PROVEN_NO_LETHAL` 23 次扩展；朴素 `(turn, LP)` 缓存会把 3 青眼的 `FOUND_LETHAL` 错用到 2 青眼，记录为 wrong-state-reuse 反例。
- 早期决策覆盖（3 青眼参考 4 次扩展）：预算 100%/50%/20%/10%/5%/1% 对应 4/2/1/1/1/1，仅 100% `FOUND_LETHAL`，其余 `BUDGET_EXHAUSTED`，验证区间 [1,4]，未把低预算未知当成功。

## 9. 自动卡组修改尝试

结果：`r16_results/autodeck.json`，候选 YDK：`r16_results/autodeck/single_00..11.ydk`、`joint_00..01.ydk`。

- 候选发现：卡池来自原神、耀圣、R11 候选；移除池 34 种，加入池 25 种（受同名≤3），单卡空间 850；按预算评估 12 个单卡 + 2 个双卡；838 个单卡未评估（明确记录，不隐藏截断）。
- 选择：仅按发现种子 11/12 的真实贪心 rollout 胜场/LP 差排序，`single_01`（移除 84192580 欢聚友伴·抖抖海月水母，加入 10045474 无限泡影）与若干单卡并列 2 胜/0 负/LP 差和 19400，按名称取首个。
- 冻结验收：种子 101–108。base 0 胜/2 负/6 继续，LP 差和 -26800；候选 0 胜/2 负/6 继续，LP 差和 -20200；双方已知胜负配对 2，不完全配对 6，胜负差 0，界 [-0.75,0.75]，`cannot_determine_with_frozen_samples`。7 个种子 LP 差发生变化（seed102 -6700→-4300，seed108 -300→+2200 等），但不足以接受修改。
- 说明：程序未使用人工 3 张/比例/单卡强度偏好；未完成样本保留在界内；不把“LP 差和改善”当胜率提升。

## 10. 搜索效率专项

结果：`r16_results/search_study.json`。

| 场景 | 有序状态/扩展/步/时间 | 原始顺序状态/扩展/步/时间 | 同状态 |
|---|---|---|---|
| 3 青眼直击 | FOUND/4/43/0.2885s | FOUND/73/664/14.7236s | true |
| 2 青眼先清前场再直击 | FOUND/4/29/0.3576s | FOUND/18/125/2.9372s | true |
| 2 青眼无解穷举 | PROVEN_NO/23/205/4.7985s | PROVEN_NO/23/205/4.9202s | true |
| 3 青眼 vs 攻击无效 | FOUND/4/43/0.2312s | FOUND/73/664/15.2729s | true |

有序只改枚举顺序（直击/可斩 to_bp 优先、对手卡目标优先、放弃最后），不删除分支；循环剪枝只剪当前 DFS 路径重复状态；没有实现无证明的伤害上界剪枝、跨根失败前缀缓存或同卡攻击对称破缺（清单写入 JSON `not_implemented_as_sound_pruning`）。3 青眼 vs Negate Attack 的 universal 一次干扰在 budget 40 下为 `BUDGET_EXHAUSTED`，没有把穷举未完成当无解。

## 11. 性能测量

结果：`r16_results/performance.json`（本机 20 逻辑 CPU，RTX 4060 Laptop 环境不影响纯 CPU 引擎）。

| 项目 | 数值 |
|---|---|
| runner 初始化（V2，中位） | 0.110s |
| runner 初始化（Lua，中位） | 0.091s |
| 核心 DuelSession 初始化/脚本加载 V2 | 0.163s |
| 核心初始化 Lua 原始脚本 | 0.087s |
| 40 张初始状态构建 | 0.0006s |
| 前缀重放 2 条 | 0.00018s |
| 带前缀 runner 初始化 | 0.106s |
| engine respond 往返平均 | 0.041ms（43 次探针） |
| 合法动作枚举平均 | 5.53µs |
| 状态摘要平均 | 55.0µs |
| snapshot2 缓存读取 | 0.76µs |
| 普通 snapshot | 0.137ms |
| 3 青眼完整战斗 | 1.3ms / 43 提示 |
| 斩杀搜索（3 青眼） | 0.291s，4 扩展 |
| 无解穷举（2 青眼） | 4.706s，23 扩展/205 步 |
| 10k 次摘要 / 缓存命中 | 0.406s / 0.0003s |
| 状态重建/初始化比 | 0.972 |
| 真实卡组贪心 rollout（max_turns=2） | 0.455s |
| 配对单样本无威胁 / 完整估计 | 2.455s / 3.44s |
| tracemalloc 峰值 | 45.99MB |
| 多进程 1/2/3 worker（6 任务） | 墙钟 1.762/0.981/0.717s；3.41/6.11/8.37 task/s |

结论：目前瓶颈是每个搜索子分支重新创建引擎会话与加载 V2 脚本，而不是消息解析或 ctypes 调用；优先做持久引擎/快照恢复、分支复用，而不是无测量地重写 C++ 接口。

## 12. 工程与测试

- 新增目录 `experiments/circular_v2/r16/`（44 个 Python 模块，全部单文件不超过 200 行，除共享 `choice_filter.py` 等原有文件外）。
- 独立 CLI：
  - `python -m experiments.circular_v2.r16.run_r16 suite --sections inventory,battle,solver,interference,threat,interval,incremental,search`
  - `python -m experiments.circular_v2.r16.find_lethal --scenario three_blue_eyes_lethal --budget 20`
  - `python -m experiments.circular_v2.r16.find_lethal --ydk 原神.ydk --opp-ydk 耀圣.ydk --seed 7 --advance-turn 1 --budget 5`
  - `python -m experiments.circular_v2.r16.compare_decks --base-deck 原神.ydk --mod-deck <path> --opp-deck 耀圣.ydk --samples 10 --seed 1 --budget 3 --out <dir> --resume`
  - `python -m experiments.circular_v2.r16.compare_decks --all-pairs --samples 10 --out experiments/circular_v2/r16_results/paired`
  - `python -m experiments.circular_v2.r16.run_r16 duel --self-deck 原神.ydk --opp-deck 耀圣.ydk --seeds 1-10 --turn-order second --max-turns 4 --workers 2 --lethal-budget 3 --resume --out <dir>`（输出 JSON/CSV、中文动作日志、完整事件与 replay 校验）
  - `python -m experiments.circular_v2.r16.autodeck`
  - `python -m experiments.circular_v2.r16.performance`
- 回归：`python -m pytest experiments/circular_v2/tests -q` -> **214 passed**（保留原有 192 个测试 + R16 新增 22 个）。
- 结果文件均在 `experiments/circular_v2/r16_results/`；未写入 MDPro3 目录；未改写冻结的 R15/R13 结果；未合并 master。

## 13. 已知问题、反例与未完成项

- 完整 40 张起手的自动 combo/斩杀搜索尚未完成：真实初始状态 budget 3 为 `BUDGET_EXHAUSTED`；配对中的 lethal/interference/threat 预算 3/2/2 也全部未决，这是计算瓶颈而非无解证明。
- 指定真实终场（超阶乘/拉普拉斯/径武/协心代码语者/暗流体；鲜花女男爵/水晶翼）脚本均可用 V2，但尚未由自动 combo 搜索构造；人工预置终场只能算人工初始状态，本轮未混入真实起手统计。
- `FIELD_DISABLED(56)` 只有事件解析，没有定向场景触发；平局胜利（WIN player=PLAYER_NONE）未构造定向场景；真实 deck seed10 曾触发 `SELECT_UNSELECT_CARD`，修复了会剪空合法选项的对称剪枝 bug 并重跑 seed10。
- `search_study` 的 universal 一次攻击无效在 budget 40 下 `BUDGET_EXHAUSTED`；没有把它写成“无解”。
- 配对 10 样本仍小，胜负差界很宽；自动修改候选的冻结验收为 `cannot_determine`，不能当正面结论。
- 增量局部 replan 节省搜索节点但小规模时间收益为负（会话初始化开销）；需要持久引擎/快照恢复才能把节点节省转成墙钟收益。
- 未实现真实 40 张卡组的“完整自动 combo 生成 + 对手响应 OR/AND + 下回合威胁”端到端闭环；下一轮优先解决持久引擎、快照恢复与搜索树复用，再扩大配对样本并重做指定终场测试。
