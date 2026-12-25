# R24 使用手册（中文）：运行、代表手牌、依赖图、故障与后续

工作目录：`D:\others\yuginu\build\circular-v2-solver`（worktree，分支 `experiment/circular-v2-solver`）。

## 1. 运行方式

```bash
# 完整流水线（11 步，约 41s，写 r24_results/*.json 与汇总）
python -m experiments.circular_v2.r24.run_r24

# 只跑某几步（跳过指定步骤名）
python -m experiments.circular_v2.r24.run_r24 perf frozen

# 命令行分析一手牌（不给 --hand 则按 --seed 随机抽 5 张）
python -m experiments.circular_v2.r24.cli analyze --deck zhanji --seed 7
python -m experiments.circular_v2.r24.cli analyze --deck yaosheng --hand 13597785,10266279,23434538,25661743,59438930
python -m experiments.circular_v2.r24.cli conflicts --deck zhanji --hand 36521307,14558127,23434538,14025912,30118811
python -m experiments.circular_v2.r24.cli replace --deck zhanji --hand 36521307,14558127,23434538,14025912,30118811 --index 0 --new-cid 17946349
python -m experiments.circular_v2.r24.cli disable --deck zhanji --hand 36521307,14558127,23434538,14025912,30118811 --cid 36521307 --eid e1
python -m experiments.circular_v2.r24.cli analyze --ydk path/to/deck.ydk --seed 1

# 交互工具（本地 127.0.0.1:8766，浏览器打开）
python -m experiments.circular_v2.r24.visual_r24 8766

# 真实无头 Edge 交互测试（写 visual_browser_test.json 与截图）
python -m experiments.circular_v2.r24.browser_test

# 测试（新增 15 项 1–2s；全套回归 ~2.5min）
python -m pytest experiments/circular_v2/tests/test_r24_core.py experiments/circular_v2/tests/test_r24_engine.py -q
python -m pytest experiments/circular_v2/tests -q
```

交互工具能力：加载 22 套内置 YDK 或粘贴 YDK 文本；显示主/额外卡组列表；随机抽 5（可填 seed）；点击卡名手动加入手牌；查看重复实体提示；分析后显示中文结论、逐步骤资源变化、冲突、每张初始卡用途、引擎证据、未知项；选中手牌槽后可“替换选中卡”或“禁用某效果 eid”做对比。中文结论由 `explain_zh.py` 从结构化结果模板化生成，不调用 LLM、不读网络，不会生成未经验证的路线。

## 2. 代表手牌逐步中文分析

### 2.1 斩机：屋敷童、欢聚友伴·茸茸长尾山雀、相连相系-协“艾”-、斩机 圆武、防火防守者

```
手牌：屋敷童、欢聚友伴·茸茸长尾山雀、相连相系-协“艾”-、斩机 圆武、防火防守者

最佳可执行方案：
  1. 发动效果斩机 圆武 的 e1（手牌→主怪兽区；卡组-1×斩机 减武；自肃:cannot_attack；HOPT:g:36521307）
  2. 通常召唤 防火防守者（手牌→主怪兽区；通常召唤权-1）
结果摘要：可执行=True，能力数=11，干扰=False，场面怪兽=2，结果数=84

资源冲突：
- 额外卡组自肃冲突；可重排规避=True；真实不兼容=True
- 发动顺序冲突：A→B 合法但 B→A 不合法（×2）；可重排规避=True；真实不兼容=False

每张初始卡用途：
- 屋敷童：被冲突阻塞
- 欢聚友伴·茸茸长尾山雀：被冲突阻塞
- 相连相系-协“艾”-：提供场上怪兽、检索、墓地资源、提供终端干扰、后续可用、带来限制
- 斩机 圆武：独立初动、带来限制
- 防火防守者：提供场上怪兽

真实引擎证据：
- zhanji：V5 级，V5 命中=['activate:c27182739']，分歧=None

未知/未建模：屋敷童 语义状态=partial；防火防守者 语义状态=partial；搜索预算耗尽，未找到不等于不存在；搜索深度耗尽（depth=3）
```

解读：圆武 e1 是抽象层认可的初动（代价：卡组减武送墓→自跳；自肃 `cannot_attack`）；第二步通常召唤防火防守者消耗通召名额。屋敷童/山雀被标为“被冲突阻塞”是因为在 depth=3 内没有找到用到它们且产生增量的轨迹，同时预算/深度耗尽，所以“未找到”不等于“不能用”（未知项里写明）。引擎探针（斩机 圆武）V5 证明抽象计划在真实引擎中可以走到资源再利用。

### 2.2 耀圣：耀圣之花诗 卢西娜、狱神影精-朱诺白化精、增殖的G、绝解的狱神门-忒耳弥努斯、幽鬼兔

```
手牌：耀圣之花诗 卢西娜、狱神影精-朱诺白化精、增殖的G、绝解的狱神门-忒耳弥努斯、幽鬼兔

最佳可执行方案：
  1. 发动效果耀圣之花诗 卢西娜 的 e1（手牌→主怪兽区；HOPT:g:13597785+EFFECT_COUNT_CODE_OATH）
  2. 通常召唤 幽鬼兔（手牌→主怪兽区；通常召唤权-1）
结果摘要：可执行=True，能力数=7，干扰=True，场面怪兽=2，结果数=65

资源冲突：
- 发动顺序冲突：A→B 合法但 B→A 不合法（×2）；可重排规避=True；真实不兼容=False

每张初始卡用途：
- 耀圣之花诗 卢西娜：独立初动、检索、后续可用
- 狱神影精-朱诺白化精：后续可用、未使用但有用、未找到合法用途
- 增殖的G：后续可用、未使用但有用、被冲突阻塞
- 绝解的狱神门-忒耳弥努斯：后续可用、未使用但有用、被冲突阻塞
- 幽鬼兔：提供场上怪兽、备用初动、后续可用
```

解读：卢西娜单卡初动并检索，幽鬼兔被当作通常召唤身板（同时也是保留手坑）；“干扰=True”来自保留的手坑/终端。引擎回放中该手牌先 `spsummon:c13597785` 再 NS 幽鬼兔，2/2 匹配抽象计划。

## 3. 资源依赖图（文本版，来自 `provenance.build_graph`）

斩机 圆武 + 相连相系 一手（抽象层 + 引擎探针 `zhanji` 的 `v0_plan`）：
```
[初始手牌 圆武 uid=4]
   └─(激活 e1：费用/效果: 卡组送墓 圆武 的 西格玛/减武)→ [卡组 减武 -1] → [墓地 减武]
   └─(自跳)→ [主怪兽区 圆武]
        ├─(e2 检索 斩机魔陷)→ [手牌 超阶乘…] → 后续终端干扰
        └─(自肃 cannot_attack)  (限制，不产出)
[初始手牌 相连相系 协"艾"]
   ├─(提供场上怪兽) → [主怪兽区 …]（可与圆武/防火防守者共同作为素材）
   ├─(检索) → [手牌 …]
   └─(墓地资源/终端干扰/后续) → [墓地 …] / 待后续
[初始手牌 防火防守者] ─(通常召唤 消耗通召名额)→ [主怪兽区 防火防守者]
[初始手牌 屋敷童/山雀] ─(对手回合窗口条件) 在本轮 depth/budget 内无被使用轨迹 → 标 blocked_by_conflict
```
图中每步的输入/输出由 `provenance._step_io` 生成节点，边来自动作 `provenance`（来源 uid/cid/eid/zone），`alternative_sources(records)` 汇总其它记录中的替代来源。完整图可在 `visual_r24` 分析结果中看逐步骤 diff。

## 4. 真实引擎回放文件

`experiments/circular_v2/r24_results/replays/`：11 个 JSON，每个含 `steps`（prompt、候选标签前 12、选中标签、事件）与 `final_zones`（手牌/主怪兽区/魔陷区/额外怪兽区/墓地/除外/额外）与 `final_deck_counts`。汇总在 `engine_replay_r24.json`。代表：`zhanji_natural_focus.json`（圆武手牌）、`yaosheng_deterministic_starter.json`（卢西娜手牌）、`yaosheng_multiple_starters.json`（蕾吉娜/朱诺）。

## 5. 性能数据

见 `HAND_PERFORMANCE_REPORT.md` 与 `hand_performance_r24.json`。关键数字：单卡 2.65ms、单副 5 卡 45.1ms、32 子集冷 0.406s/热 0.266s、局部删 1 张 15.0ms、候选生成 121–167µs、单次转移 0.04ms、内存峰值 1.14MB（32 子集）、40 卡全多重集 57min / 32 子集 8.6h。

## 6. 失败与未解决问题

1. **随机抽牌**：求解器只把 `draw` 记为 `drawn+=1`，不区分抽到的卡；H3 的玩具 oracle 有 18 个结果，求解器只有 4 个签名；`transition.stochastic` 目前对 `kind=="draw"` 一律不标随机（含真实强欲之壶等）。这是已知抽象限制。
2. **碰撞修复**：`r23/v2_extra.py` 的 `eval_lock_allowed` 区域位映射原来缺 `emz`，导致干扰分析里 3 副真实手牌 `KeyError('emz')`；已补 `"emz": 0x04` 并重跑干扰（9/9 无错误）。其它 zone 键（如 `fzone/pzone`）未映射，若后续出现可能同类报错。
3. **求解器方法 B/C 未实现**：需求-供给候选生成、分配后定时；目前是全量枚举 DFS/BFS。在真实复杂卡组更深搜索时可能遇到枚举瓶颈。
4. **抽象漏枚举**：重型电子人 92895501 的需求被解析成手牌机械族，而引擎接受场上非机械斗魂怪；抽象枚举 0 动作而引擎 V5。尚未系统统计全部卡片的抽象漏枚举率。
5. **回放 5 个缺失动作**：蕾吉娜第二触发（同一次连锁激活被计两次）、朱诺（引擎此时序不提供其手牌发动）、狄娜（卢西娜处理后不再提供发动）、喷气同调士/增量人（通用回放策略 24 步内走了别的动作）。前两类是抽象/引擎可发动集合差异，后两类是回放策略问题。
6. **手牌顺序影响签名串**：`canon_sig` 的 pending/tracked 含 `inst_uid`，打乱手牌顺序后签名集合 10 次仅 2 次相同（语义特征 10/10 相同）；不影响能力与冲突，但影响缓存/去重键的跨顺序复用。
7. **冲突类型未触发**：6/16 类在虚拟和 340 真手牌自然样本中均未出现（墓地目标竞争、额外同名竞争、同一实体重复素材、属性/种族锁、手牌代价不足、特定身份代价不足）；代码存在但缺正面测试数据。
8. **反事实截断**：真实手牌 `analyze_hand` 用 depth=2/budget=40/choice_cap=1，`minimal_winning` 是搜索边界内的最小集；`no_starter_but_combo` 类别在斩机/耀圣均未找到。
9. **干扰非单调**：禁首怪兽效果后斩机手牌 0 能力数 12→23 是重新求解另一条路线的产物，不是同线伤害；干扰接口还需条件化到固定路线。
10. **需求缓存/R17 语料缓存**：未实现；共享求解器跨手牌缓存命中 0。

## 7. 下一步建议

1. 系统审计抽象语义与真实引擎的“可发动集合”差异（从 17 探针扩到全池抽样，按 `enumerate_actions` 为空但引擎 `SELECT_IDLECMD/SELECT_CHAIN` 提供该卡的案例计数）。
2. 实现方法 B（需求-供给候选生成）与方法 C（先分配资源再定时），与 DFS 在 depth=3/4 下对比节点数、耗时可执行判定差异。
3. 在 `canon_sig` 中对 pending `inst_uid` 做局部序号规范化，使手牌顺序完全不影响签名集合，再测跨手牌缓存复用。
4. 为 6 类未触发冲突出针对性虚拟卡/场景（尤其墓地目标竞争、同一实体重复素材、属性/种族锁）。
5. 把随机抽牌建模为带身份的分布（抽到卡 cid 的集合），与玩具 oracle 对齐 H3。
6. 干扰接口改为“固定线路后施加干预”的同线伤害，并保留重新求解结果作为“是否有替代路线”的第二指标。
7. 视觉工具加入“替换卡”与“禁用效果”对完整能力集差异（当前 `_quick` 是 depth=2/budget=60 摘要），并展示 provenance 图。
