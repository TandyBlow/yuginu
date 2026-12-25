# ROUND25_REPORT

## 30 个问题直接回答（顶部）

1. **R24 修正覆盖了什么？** 未覆盖 R24 冻结文件；同一手牌/seed（20261225）/求解配置重跑，写 `r24_corrected.json`（14.74 s）。
2. **旧 `effective` 如何拆层？** 拆成 legal action / effect activation / resource conversion / follow-up / concrete terminal / hand interference / direct win / search incomplete / known route complete；初始手、产生、消耗、保留手、场、后场、墓地分别记录。Yaosheng 旧 effective 0.99 中 13/100 无 concrete terminal（修正 0.86）。
3. **概率界如何改名？** `any_starter_lower/upper` → 静态 starter 标签覆盖率（`static_starter_label_coverage` / `static_starter_or_conditional_coverage` / `static_two_starters`），注明只是标签覆盖，不是真实起手 inclusion 概率。
4. **引擎重放纠错结果？** 11 手均有抽象计划；original 6/11 完整（16 动作匹配、7 缺失）；alternative 8/11（20 匹配、3 缺失、4 处类型重映射）；保留了 offer/chosen、chain 激活/结算与两种策略文件 `replays_v2/`。
5. **A(S,T,C) 模型？** `model.Capability` 记录 kind/cards/effect/conditions/events/timing/costs/resolution/target/duration/uses/dependencies/followup/unmodeled/evidence；状态和证据级别独立枚举（详见 `TERMINAL_CAPABILITY_MODEL.md`）。
6. **阻抗如何计数？** 一独立阻抗行为=1；同一效果无效+破坏/除外=1；多目标/清全场=1（目标数另记）；`activation_group` 去重；虚拟 A–T 与独立穷举一致（A/B/C/D=3，E=1+削手+封锁）。
7. **去除/刨坟/擦/康细分？** 全池 644 negate（activate 387/effect 236/summon 87；omni 333/monster 237；hard 460/soft 250）、2,268 removal（destroy 1230/send_grave 173/banish 261/to_hand 246/to_deck 111）、213 erase、93 grave_banish。
8. **共享依赖/资源模型？** `constraints.py` 支持 independent/co_usable/temporal/opponent/resolved；字段含 grants/requires_resources/costs/event_options/targets_all/group/destroys/disables/prereq/must_be_first/success；虚拟 A–T 穷举通过。
9. **削手/封锁是否折算阻抗？** 否；单独计数，`discard` 分随机/选择/临时除外/送墓，`lock` 分发动/特召/攻击等；反事实 `Blocked(S,L)=Actions(S without L)-Actions(S with L)` 在模型/虚拟例 T 中验证。
10. **保护/抗性？** 提取为 target/battle_target/indestructible_*/immune_effect/replacements；辉光龙 光子爆龙 16643334（indestructible_effect+target）、到临者 11738489（immune_effect，但**可战斗破坏/可解放**）、驱动龙 13203964（immune+destroy_replace）、狂奏 24092792（battle_target）；辉光龙 赛弗特龙 15381421 是检索/回收，不是保护卡。全抗≠不能离场。
11. **回收/特殊胜利/机关傀儡？** recovery 5,547、direct_win 18、burn 754；No.88 `48995978`（counter 0x2b 满 3 特殊胜利 WIN_REASON_DESTINY_LEO；无 BP）、CNo.88 `6165656`（burn 1000；己方 End Phase 对手 LP≤2000 且无素材 WIN_REASON_DISASTER_LEO；不能成为效果对象，只能 RUM 特召）；机关傀儡 burn/removal 10 张静态脚本已列，未做 FTK 全引擎搜索。
12. **V2 提取器全池？** 13,227 卡/15.249 s；有 caps 10,127；阻抗 3,146；未识别 V2 3,100；helper traced 25.27%；branchy 93.93%（粗粒度标记）；raw fallback 3；修了 SPSUMMON_PROC、EFFECT_TYPE_ACTIVATE scope、either 目标、手牌-only removal、MoveToField、SendtoHand 等。
13. **发现 A/B/C 差异？** A 无需求前向；B 反向需求 provider 引导；C 联合 provider+约束 co_usable 目标；结果写入 `discover_accept` 与 `terminal_performance.json`。
14. **单卡/多卡诊断？** 斩机五卡 B/C reached=true（imp6，provider6/6，co/temporal 6，opp/res 5）；圆武单卡/圆武+径武 500 节点耗尽（cov 4/6、5/6）不能判定不可达；无 starter 0 动作正常停止。耀圣四张单卡/联合手均 reached=true（imp 4–7，约束 5–7，provider 4/4）。
15. **斩机六阻抗独立验收？** S1 静态 18/18 true；S2 R6 逐件引擎全 checks=true；S3/S4 约束 base 6/6/6/6/6（含时序序列）；S5 自动发现五卡 abstract 6 但构成不同；S6 反事实重算（superfact_negated 4、gy_target_banished 4、179 not material 5、746 unavailable 5、extra targets 5、material early 2、effect used 5、zone occupied 4）。
16. **圆武单卡自动发现六阻抗？** 未在 500 节点证明；B/C cov 4/6、field imp5、预算耗尽，约束 co6 但 opp/res4；是预算/抽象供给限制，不是规则矛盾。
17. **斩机反事实？** 见 `TERMINAL_COUNTERFACTUAL_REPORT.md`；均为重新求解而非减法。
18. **耀圣独立验收？** 崇光 48546368 不在卡组，虹光 79606837 在额外；S1 21/21 true；R6 引擎 baronne/crystal_wing/arc_light/formula/june_pride/rhapsodia/huashi/boshi/tsukishi/fushi/co_use 全通过；发现器从卢西娜/蕾吉娜/狄娜/福尔图娜/狱神联合手 reached=true。
19. **耀圣狱神+耀圣/小绿留手/对手回合？** 联合手发现 7 阻抗约束 7/7/7/5/5；小绿（56651978）自身特召+卡组特召；下级卢西娜弹怪、福尔图娜弹场上卡、狄娜随机临时除外 1 手均已静态/引擎识别；小绿留手绕天救龙未做引擎验证。
20. **妥协/部分终场与 Pareto？** 用多维向量（阻抗/康/去除/削手/封锁/保护/回收/direct_win）和严格偏序；无统一加权分；A/B/C 给出不同终场/资源假设，`compare_vectors` 只判断 dominates/dominated/incomparable。
21. **泛化？** 同一 V2 层重算了 Hero/Ice Barrier/Fiendsmith/Labrynth/Floowandereeze/Dogmatika/VS（R24 修正表）；目标无关发现尚未接入这些卡组，未加独立 held-out 卡组，不宣称完成泛化。
22. **A–T 虚拟例？** 20 个全过独立穷举；A/B/C/D=3，E=1 阻抗+discard+lock，K/L/M/N=0，O 独立/联合3、对手实现0，F/G/J/P/Q/R/S/T 按预期。
23. **性能？** 全池扫描 867.4 cards/s；200 卡冷提取 26.76 ms/卡；需求 8.56 ms/手；约束求解 90.77 ms；9 反事实 1.359 s；引擎探针 0.754 s；峰值内存 4.02 MB；斩机/耀圣自然 100 手 C budget100：6.54 s/12.00 s、节点吞吐 1475/525 nodes/s、cache hit 224,250/101,726。
24. **预算曲线与稳定性？** 100/500/2000/10000 下斩机 reached 0/2/2/2（6 runs），耀圣 4/4/4/4；斩机新终场 4/4/1/2、duplicates 93→23,332；耀圣新终场 4/2/0/0；顺序稳定性斩机 1/2、耀圣 2/2；没有因无新结果宣称穷尽。
25. **隔离与冻结？** `freeze_manifest.json` + `isolation_audit.json`：通用模块无验收卡号/卡名/系列名、无历史路线/结果读取、无 random、无 hidden opponent hand；通过。R24 correction/replay wrapper 记录为设计允许读 R24 同手牌。
26. **交互工具？** `python -m experiments.circular_v2.r25.visual_r25 8768`；任意 YDK 文本/内置卡组、手牌、随机、A/B/C、8 问、能力明细、禁用重算；真实 headless Edge 测试 passed=true（8 问、无 console error），截图/记录已生成。
27. **测试结果？** 新增 `experiments/circular_v2/tests/test_r25_core.py` 6 passed（虚拟 A–T、阻抗计数、提取器、斩机约束、发现 smoke+隔离、保护/封锁/削手与特殊胜利语义）；完整 `experiments/circular_v2/tests` 327 passed in 163.59 s（含新增 6 项，0 failed）。
28. **哪些引擎确认 vs 抽象？** R6 逐件探针确认 924 S/T 发动无效、591/协码 omni、Laplace/超阶乘、径武 granted effect negate、132 加速、689 counter negate、耀圣基础/下级；整套 6 阻抗共存、自动发现路线、generic extra 素材/检索过滤均为 abstract，不是 engine_confirmed。
29. **未完成/限制？** 无整套 6 阻抗 ocgcore 全流程；发现器 generic extra/search filter/素材规则未完整建模；耀圣/斩机单卡深预算/全池发现未穷尽；300 万+V2 未识别卡未逐张人工审计；泛化卡组未接入发现；UI 大预算同步阻塞。
30. **交付/复现/提交？** 12 个报告 + JSON/YDK/截图 + 代码在 `experiments/circular_v2/r25/`；复现命令见 `R25_MANUAL_ZH.md` 与各报告；已提交并推送 `origin/experiment/circular-v2-solver`（commit 见 git log），未合并 master。

## 交付物与结构化证据

- 报告：`ROUND24_EVALUATION_CORRECTED.md`、`TERMINAL_CAPABILITY_MODEL.md`、`INTERRUPTION_ACCOUNTING.md`、`PROTECTION_AND_LOCK_REPORT.md`、`V2_TERMINAL_SEMANTICS_AUDIT.md`、`TERMINAL_DISCOVERY_REPORT.md`、`ZHANJI_TERMINAL_VERIFICATION.md`、`YAOSHENG_TERMINAL_VERIFICATION.md`、`TERMINAL_COUNTERFACTUAL_REPORT.md`、`TERMINAL_PERFORMANCE_REPORT.md`、`R25_MANUAL_ZH.md`、本文件。
- JSON：`r24_corrected.json`、`engine_replay_v2.json`（+ `replays_v2/`）、`engine_samples_zhanji.json`、`engine_samples_yaosheng.json`、`zhanji_static.json`、`yaosheng_static.json`、`discovery_acceptance.json`、`yaosheng_counterfactual.json`、`v2_scan_summary.json`、`semantic_audit.json`、`terminal_performance.json`、`visual_r25_browser_test.json`、`freeze_manifest.json`、`isolation_audit.json`。
- 合法对照 YDK：`decks/zhanji_r25_40_15.ydk`（40+15，原主 40+候选额外；13203964 额外）、`decks/yaosheng_r25_40_15.ydk`（40+15，原主 40+候选额外；5559570 额外）。
- 原始 YDK/DB/scripts/MDPro3 未改；R24 与 R6 冻结结果未覆盖。

## 测试与回归

- `python -m pytest experiments/circular_v2/tests/test_r25_core.py -q` → 6 passed（2.41 s）。
- `python -m pytest experiments/circular_v2/tests -q --disable-warnings --maxfail=5` → **327 passed in 163.59s (0:02:43)**，0 failed。
- 引擎测试：`test_r6_engine.py` 及 R25 `engine_samples` 复用 R6 探针；R25 未修改 R6 结果文件。

## 关键局限（不改写为成功）

- “自动发现 6 阻抗”是抽象计划 + 约束可共同使用，不是完整规则可执行/引擎确认；路线中出现同卡号检索与 generic extra 素材抽象，已在 `R25_MANUAL_ZH.md` 标出。
- 斩机五卡发现板与玩家假说板不是同一组卡；耀圣发现板不含水晶翼；这是不同终场/不同能力的如实差异，不是复现成功。
- `opponent_realized/resolved` 受通用对手事件假设（2 monster/1 spell/1 trap）影响；换假设需重算。
- 没有统一终端强度分，也没有把保护/封锁/削手折算成阻抗。
