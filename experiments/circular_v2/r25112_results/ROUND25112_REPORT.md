# R25.11.2 刻魔四组件投入数量精确求解与真实终场验证报告

## 0. 先直接回答 Q1–Q24

**Q1. 震怒之日与赫赫君王的身份错误是否已全部修正？**
是。`identity_audit.json` 的 `all_ok=true`：`82135803`（震怒之日，`CATEGORY_DISABLE`/`GetEquipGroup`/`IsLinkAbove(1)`）与 `11464648`（赫赫君王，`EFFECT_IMMUNE_EFFECT`/`CATEGORY_TOGRAVE`/`IsFusionSetCard(0x1b0)`）在本地 `cards.cdb`、`script.zip` Lua 和代码中均分离；`constants.py` 的 `EXTRA_BASE` 同时包含两者，`capabilities.py` 分别给出 `desirae_*` 与 `rextremende_*` 判定。修正清单见 `R25111_CORRECTIONS.md`。

**Q2. 锻冶师单卡可以形成哪些真实终场？**
起手 `[1,0,0,0]`：允许通召与禁止通召两种情况下，真实引擎路线都能到达（strict，`p0_single_starts.json`）：
- 凯撒两素材/两次独立无效：`r25102-98257fb5ab17`；
- 震怒之日 + 大圣棺装备，一次发动可无效两张表侧卡：`r25102-25113c4cdb86`；
- 赫赫君王 + 连接怪兽装备，取对象/非取对象抗性：`r25102-34c776a66c08`；
- 双 6 星恶魔与 expand 路线也成立。因此锻冶师单卡可出三条有效终场方向，且不依赖通召。

**Q3. 咏圣单卡可以形成哪些真实终场？**
起手 `[0,1,0,0]`：允许/禁止通召都到达凯撒两素材（`r25102-c13d21274d1c`）、震怒之日+大圣棺（`r25102-c590adacc2f9`）、赫赫君王抗性（`r25102-306573ba0b9c`）以及双 6 星/expand。唯一注意点是 `B_yongsheng|cost_only` 的允许通召缓存状态为 `BUDGET_EXHAUSTED`、`rextremende_immune` present 为 false；禁止通召及严格模式均已验证，故不把该缓存状态解释为规则上不可达。

**Q4. 路里单卡可以形成哪些真实终场？**
起手 `[0,0,1,0]`：允许通召时可达凯撒两素材、震怒之日+大圣棺（`r25102-e67cfe67e9c8`）与双 6 星；`rextremende_immune=false`。禁止通召时状态为 `EXHAUSTED_COMPLETE`，所有目标 false（路里不能从手牌自跳，必须先通召或进墓）。

**Q5. 红泪单卡可以形成哪些真实终场？**
起手 `[0,0,0,1]`：允许通召时可达凯撒两素材（`r25102-02e2ab43eb1d`）、震怒之日+大圣棺（`r25102-9548dd80793c`）与双 6 星；`rextremende_immune=false`。禁止通召时 `EXHAUSTED_COMPLETE`，所有目标 false（红泪①的通召触发是启动入口）。

**Q6. 哪些终场可以保留通常召唤权？**
三条有效终场类别（凯撒两素材、震怒之日装备/同时无效两张、赫赫君王免疫）都可以在 `normal_used=false` 下达成：P0 中锻冶师/咏圣禁止通召时上述三项目标均 true。模型平均 `effective_terminal_normal_preserved=0.178794`，最大 `0.577124`（`[3,3,1,2]` 等向量，strict loose）；保留通召需要走锻冶师/咏圣的墓地/牌组资源线，不能只靠路里/红泪通召启动。

**Q7. 震怒之日能否真实同时无效两张表侧卡？**
能，但有条件，不是无条件：`probe_desirae.json` 中，装备连接值 2 的大圣棺（`sequence_link2`）时，发动被提供，合并目标选择 `select:c14558127@p1:4:0,c23434538@p1:4:1`，两张对手表侧怪兽均被无效，震怒之日自身未被无效；同一回合第二次发动不再被提供。装备连接值 1 的镇魂棺（`requiem_link1`）时只出现单目标选择、只能无效 1 张；无装备或装备被 MST 去除后不提供发动。墓地②效果在资源不足时不提供，资源足够时成功发动。

**Q8. 赫赫君王抗性与震怒之日的干扰能力是否正确区分？**
是。`probe_rex.json`：赫赫君王装备大圣棺时，对手 `Effect Veiler` 仍可发动（可选锻冶师为目标），但目标列表不含赫赫君王；MST 去除装备后目标列表出现赫赫君王。`Dark Hole` 不取对象时装备的赫赫君王存活，装备去除后死亡。刻魔 怜歌的墓地融合仍可使用赫赫君王+装备作为素材（`fiendsmith_uses_rex=true`），说明不是不受刻魔卡影响。代码将 `rextremende_immune` 计入保护（`protect_effect`），不计入 `disruption_any`；震怒之日/凯撒的无效才计入干扰；`probe_lacrima.json` 另验证了落泪之日的 -600 攻击力、烧 1200 与回收镇魂棺。

**Q9. 256 种投入向量是否全部计算完成？**
是。4 种配置（`strict/cost_only` × `base/loose` 额外卡组）× 256 向量全部完成；合法手牌多重集 106 种（1,4,10,20,31,40；暴力枚举与生成函数均为 106），权重和为 C(40,5)=658008。`FOUR_CARD_GRID.csv` 共 1024 行（2 模式 × 2 额外配置 × 256 向量），每行 48 列。

**Q10. 有多少构筑与合法起手组合得到真实验证？**
每个 `(mode, variant, filler)` 配置下 106 个合法手牌中 105 个有真实引擎成功路线（唯一例外是空手牌 `0000`，没有任何组件卡）；4 个配置共 420/424 手配置有 ok 路线。`caps_ok/caps_total`：strict base 2784/2977、strict loose 2630/2977、cost_only base 2751/2943、cost_only loose 2587/2943；filler A 与 B 的计数和模型/复验概率完全一致（最大差 0.0）。`effective_terminal_any` 在每个配置 105 ok / 0 fail。另有 6 个独立探针文件、P0 单卡验证和身份审计。

**Q11. 不同卡位预算下，程序分别推导出了哪些合理投入比例？**
精确预算（`≤B`，严格模式 `strict_loose`，模型有效终场最大向量；括号为 P_model）：
- B=0–2：全为 0（没有足够卡位）；
- B=3：`[1,0,0,2]` 0.2007（预算内已复验最高 10.0% 在 `[1,0,1,1]`）；
- B=4：`[1,1,1,1]` 0.3375（cost_only 的 ET 最大为 `[1,1,0,2]` 0.3375）；
- B=5：`[1,1,1,2]` 0.5066；
- B=6：`[1,1,1,3]` 0.5771；
- B=7：`[1,1,2,3]` 0.6393；
- B=8：`[1,1,3,3]` 0.6940；
- B=9：`[1,2,3,3]` 0.7418；
- B=10：`[1,3,3,3]` 0.7834；
- B=11：`[2,3,3,3]` 0.8195；
- B=12：`[3,3,3,3]` 0.8506。
各预算多目标代表（ET/保留通召/赫赫君王）及更多代表解见 `budget_sweep.json`、`FIENDSMITH_PLAYER_GUIDE_ZH.md`。

**Q12. 第二张锻冶师能够解锁哪些第一张无法实现的展开？**
不引入新的终场类别，但解决“两张锻冶师实体”的牌组/墓地资源冲突：红泪起手 `0001` + 上下文 `[2,1,1,1]` 经红泪①堆 A → 镇魂棺①拉第二张 A → A③自跳 → 两 A 叠两素材凯撒（`r25102-02e2ab43eb1d`）。64 个上下文中 59 个正增量，最大 `+0.1691`，边际手牌质量 `0.0925`；单红泪起手 `[1,1,1,1]→[2,1,1,1]` 是最大增益点。

**Q13. 第三张锻冶师新增哪些真实用途？**
仅覆盖冗余，无新终场类型。手牌 `2010`（两张 A+路里）在 `[3,1,1,0]` 上下文经 A①检索咏圣 → 通召路里连接镇魂棺 → 镇魂棺①拉第三张 A → A③回收路里自跳 → 两 A 叠凯撒（`r25102-c4bc96970ec4`，复验 cap `effective_terminal_no_extra_hand_cost`）。64 上下文中 60 个正增量，最大 `+0.1004`，边际质量仅 `0.0038`。

**Q14. 第二张及第三张咏圣改善了哪些具体起手？**
- B2：`[1,1,1,1]→[1,2,1,1]` 最大 `+0.0896`，边际质量 `0.0129`；样例手牌 `0200`：一张 B①检索路里并丢另一张 B，走镇魂棺→红泪→墓地 B②融合落泪之日→凯撒（`r25102-2a395f945387`）。改善的是“同名 B 上手后仍留一张 B 给牌组检索/墓地融合”的手牌。
- B3：`[1,2,1,1]→[1,3,1,1]` 最大 `+0.0796`，边际质量 `0.0010`；样例 `0300` 路线 `r25102-bcb458cf9ec2`。只补同名多上手的边缘覆盖，无新终端类型。

**Q15. 第二张路里能否解锁新的真实展开机制？**
不能解锁新的终场类别。C2 最大 `+0.1003`（`[3,0,1,1]→[3,0,2,1]`，质量 `0.0128`），样例 `0020`：通召一张 C 连接镇魂棺 → 拉红泪 → 红泪堆 A → A③回收另一张 C 自跳 → 大圣棺①用 `[A,C,红泪]` 融合震怒之日并装备（`r25102-cab09a2ebf20`）。第二张 C 只是保证双 C 上手时仍有墓地融合/连接素材；C3 最大 `+0.0895`、质量 `0.0010`。

**Q16. 路里上手是否会导致原有展开失效？**
不导致模型中的有效终场概率下降：C 的 0→1/1→2/2→3 全部 `n_neg=0`（strict 与 cost_only 均如此），且 C 在墓地/牌组的自跳与检索线使 C 0→1 有 54 个上下文正增量。唯一失效条件是“只有路里在起手且禁止通常召唤”：`p0_single_starts.json` 中 `C_lurrie` 禁止通召为 `EXHAUSTED_COMPLETE`，没有任何动作；因为路里不能从手牌自跳，必须通召上场或先进入墓地。允许通召时单路里可达凯撒/震怒之日。

**Q17. 红泪不同投入数量有什么实际差异？**
- 0→1：最大 `+0.4245`（`[1,3,3,0]→[1,3,3,1]`，质量 `0.4450`）；牌组中的红泪是镇魂棺①的转换目标（如单 C 路线 `r25102-e67cfe67e9c8`），手中的红泪①是把牌组锻冶师送墓的通召入口。
- 1→2：最大 `+0.2126`（`[1,1,0,1]→[1,1,0,2]`，质量 `0.1937`，四张卡所有第二份中最高）；样例 `0001` 通召红泪堆 A → 镇魂棺①拉第二张红泪 → 大圣棺①用 `[A,D,D]` 融合震怒之日并装备（`r25102-9548dd80793c`）。第二张红泪补齐了“红泪送墓 A 后牌组仍需一张红泪作镇魂棺/融合素材”的缺口。
- 2→3：最大 `+0.1013`（`[2,0,0,2]→[2,0,0,3]`，质量 `0.0063`）；样例 `0003` 走 `r25102-6efdde6c6a6d`（通召红泪堆 A → 镇魂棺拉第二张 A → A③自跳 → 凯撒）。仅窄场景冗余，无新终场类别。

**Q18. 相同卡位预算下，不同卡片相互替换产生了什么机会成本？**
P8 对 256 向量构造全部有向单复制替换（`X' = X - e_j + e_i`，`X_j>0`、`X_i<3`），每配置 1728 条边、4 指标共 6912 行；配对恒等式 `Δ_total = (5/40)Δ_drawn + (35/40)Δ_remaining_deck` 独立验证 `identity_ok=true`，最大绝对误差 `1.22e-15`，概率律验证最大误差 `1.11e-15`。
- 严格模式：600 条正边、600 条负边、528 条零边；平均 Δ 约 `3e-18`，即总体上替换零和，但方向高度依赖起点。
- 最大收益边：`0313→1213`（加 A 换 B）`ΔET=+0.46099`，新增 24 个有效手牌、失去 4 个，`ΔNP=+0.21224`；获得震怒之日全组 cap（`desirae_equip_seq/desirae_field/desirae_negate_two/...`）。`0313→1312`（加 A 换 D）`ΔET=+0.46099`，`ΔNP=+0.30172`。
- cost_only 最大收益仍为 `0313→1213`，`ΔET=+0.53562`、`ΔNP=+0.29424`；正/负/零边为 599/599/530。
- 反向边（如 `1213→0313`）是最差边，机会成本对称。牌组目标短缺/额外卡组依赖体现在 `terminal_caps_gained/lost` 与 base/loose 的 `caesar_2mat` 差异（最大单向量 0.1876）；`replacement_summary.csv` 记录了每条边的有效手牌增减与 cap 集合变化。

**Q19. 哪些方案被其他方案严格支配？**
在六个指标 `[effective_terminal_any, effective_terminal_normal_preserved, two_terminal_types, protection_any, next_turn_resource, expand]` 上，四个配置中唯一非支配向量都是 `[3,3,3,3]`（`non_dominated_count=1`）；其余 255 个向量均被 `[3,3,3,3]` 严格支配（在至少一项上严格更高，且没有一项更低）。这是“卡位无限免费”的帕累托结论；预算受限时仍需使用上面的预算表和取舍表（`non_dominated.csv`、`budget_sweep.json`）。

**Q20. 哪些方案在不同终场之间存在合理取舍？**
固定预算下“有效终场最大”与“保留通召最大/赫赫君王最大”明显冲突：
- B3：ET `[1,0,0,2]`（0.2007）vs 保留通召/REX `[1,1,1,0]`（0.1240）；
- B4：ET `[1,1,1,1]`（0.3375）vs 保留通召 `[2,1,1,0]`（0.2470）；
- B5：ET `[1,1,1,2]`（0.5066）vs 保留通召 `[3,1,1,0]`（0.3474）vs REX `[1,2,1,1]`（0.3375）；
- B6：ET `[1,1,1,3]`（0.5771）vs 保留通召 `[3,1,1,1]`（0.4271）vs REX `[1,3,1,1]`（0.4271）；
- B7：ET `[1,1,2,3]`（0.6393）vs 保留通召 `[3,2,1,1]`（0.5066）vs REX `[2,3,1,1]`（0.4984）；
- B8：ET `[1,1,3,3]`（0.6940）vs 保留通召/REX `[3,3,1,1]`（保留 0.5771 / REX 0.5620）；
- B9：ET `[1,2,3,3]`（0.7418）vs 保留通召 `[3,3,1,2]`（0.5771）vs REX `[3,3,2,1]`（0.5983）；
- B10：ET `[1,3,3,3]`（0.7834）vs 保留通召 `[3,3,1,3]`（0.5771）vs REX `[3,3,2,2]`（0.6168）。
解释：ET 偏重咏圣/路里/红泪的检索与牌组转换（常为 `1,?,3,3`），保留通召和赫赫君王需要更多锻冶师/咏圣实体（`3,3,1,?` 或 `1,3,1,1`）。这是具体构筑目标取舍，不是支配关系。

**Q21. 原 expand 评价与真实终场评价产生了哪些不同结论？**
`expand` 平均模型概率 `0.521933`，明显高于 `effective_terminal_any` 的 `0.337234`（strict loose）。典型差异：
- `[0,0,0,3]`：expand 0.338 但有效终场 0；`[0,0,3,3]`：expand 0.577 但有效终场 0。旧 expand 把仅能展开资源、没有有效终端的路线算作高价值。
- B3 的 expand 最大向量是 `[0,0,0,3]`（0.338），而真实终场最大是 `[1,0,0,2]`（0.201）；仅按 expand 选比例会得到错误的三红泪方案。
- 满配 `[3,3,3,3]`：expand 0.8506，但三个分项并不等同：REX 免疫只有 0.6639；震怒之日/凯撒各 0.8506。expand 无法区分“能出终端”还是“能出哪种终端/是否保留通召”。

**Q22. STRICT 和 COST_ONLY 的投入比例是否不同？**
总体接近但不完全相同。两种模式语义：STRICT 将 filler 视为完全惰性（任何移动都禁止）；COST_ONLY 允许 filler 仅作为效果代价/丢弃（不得作为素材/目标/上场）。结果：
- 平均 `effective_terminal_any`：strict 0.337234，cost_only 0.348198（+0.01096）；平均 `P_verified`：strict 0.2585，cost_only 0.2607；平均 `expand` 两者同为 0.521933。
- 预算最优：B=3、5、6、7、8、9、10、11、12 的 ET 最大向量相同；B=4 strict 为 `[1,1,1,1]`、cost_only 为 `[1,1,0,2]`，两者最大值同为 0.3375。cost_only 的 B4 方案牺牲路里、增加红泪，因为 filler 可承担代价，减少了路里作为连接素材/资源的需求。
- 状态分布：strict `{EXHAUSTED_COMPLETE:1, DEPTH_BOUNDED:10, BUDGET_EXHAUSTED:95}`，cost_only `{1, 4, 101}`；即语义变化主要影响部分边界路线的搜索预算，而非大规模改变投入排序。

**Q23. 哪些未知状态仍然会影响构筑选择？**
- 手牌求解器状态质量（模型平均，strict loose）：`EXHAUSTED_COMPLETE` 0.4437（只有空手牌 `0000` 这一手牌类别，但它占空起手的概率）；`DEPTH_BOUNDED` 0.4336；`BUDGET_EXHAUSTED` 0.1226。cost_only：`EXHAUSTED_COMPLETE` 0.4437、`DEPTH_BOUNDED` 0.2039、`BUDGET_EXHAUSTED` 0.3524。
- 对 `effective_terminal_any`：`L=P_verified` 平均 0.2585、`P_model` 平均 0.3372、`D=P_dead` 平均 0.4437、`U=1-D` 平均 0.5563；`L..U` 宽度（未知）平均 0.2978，最大 `1-?` 实际 `max_unknown=0.7418` 出现在 `[0,3,3,3]`。分解为：已验证 .2585、模型仅未复验 .0788、已证不可达 .4437、未发现未知 .2190（cost_only：.2607/.0875/.4437/.2081）。
- 各分项：`rextremende_immune` 的未知最大（strict unknown 均值 .3871，`P_verified` .1692 vs `P_model` .2012；cost_only verified .0872 vs model .1957），因为 REX 路线需要额外装备条件，复验覆盖低。`desirae_negate_two` 未知 .2795，`caesar_2mat` 未知 .2978。
- 高红泪/高咏圣向量（如 `[0,3,3,3]`、`[0,3,3,2]` 附近）以及依赖 cost_only 边界的方案最受未知影响，可能被低估；此外 P10 的可选干扰扩展（Ash/Veiler/Imperm 等）未执行，干扰对终场概率的影响未纳入模型，属于扩展留白的未知项。未知不等于不可达，报告不把“未找到”写成“证明不可达”。

**Q24. 当前方法是否足以推广到其他四至七张卡的小型组件？**
方法本身可以推广：统一用 `(1)` 卡牌身份/额外池审计，`(2)` 每个手牌多重集的虚拟路线发现 + 路线模板化，`(3)` 无偏好能力谓词抽取终场/保留通召/代价，`(4)` 精确超几何 `P(H|X)=∏C(x_i,h_i)C(40-ΣX,5-Σh)/C(40,5)`（4 组件 256 向量 × 106 手牌；5 组件 1024 向量、7 组件 16384 向量，5 张手牌多重集数量约 C(n+5,5) 规模），`(5)` 真实引擎抽样/全量复验与 L/M/D/U 边界。需要按组件替换 `constants/handspace/templates/capabilities` 并增加模块文件；规模上 7 组件 × 多配置的路线发现和引擎复验成本会上升，可复用当前分片缓存/并行验证；求解器预算不足时仍需保留 `BUDGET_EXHAUSTED/DEPTH_BOUNDED` 与未知量，不能把模型当精确概率。结论：方法足够，但 7 组件需要更严格的缓存与并行管理，且未知状态会更多。

## 1. 方法、定义与冻结产物

### 1.1 组件与额外池

主卡：A=`60764609` 刻印群魔的刻魔锻冶师，B=`98567237` 刻魔的咏圣，C=`97651498` 魔轰神 路里，D=`28803166` 红泪之魔 落泪。额外池固定：`2463794` 镇魂棺，`49867899` 大圣棺，`46640168` 落泪之日，`82135803` 震怒之日，`11464648` 赫赫君王，`79559912` 凯撒。`base` 额外卡组每张 1 份，`loose` 每张 2 份。

### 1.2 概率模型

对每个向量 `X=(a,b,c,d)∈{0,1,2,3}^4` 和手牌多重集 `H=(hA,hB,hC,hD)`（`Σh≤5`、`h_i≤x_i`；共 106 个合法多重集），精确条件概率为 `P(H|X)=∏C(x_i,h_i)·C(40-ΣX,5-Σh)/C(40,5)`，`C(40,5)=658008`。每个 `(X,H)` 上路线模板库给出 `P_model`（虚拟可达）、`P_verified`（真实引擎复验通过的证据路线可行下界）、`P_dead`（仅对 `EXHAUSTED_COMPLETE` 且无路线模板的终场证明不可达部分）。P0 单卡与 P1 探针见 `ENGINE_VALIDATION.md`。

### 1.3 冻结数据与复现命令

结果目录：`experiments/circular_v2/r25112_results/`；代码目录：`experiments/circular_v2/r25112/`（每个文件 ≤200 行，按职责拆分）。

```bash
# 全流水线（使用现有缓存；加 --force 重新计算）
python -m experiments.circular_v2.r25112.run_all
# 只重算计数/枚举
python -m experiments.circular_v2.r25112.enumerate_counts
# 引擎验证（A/B filler 各一次）
python -m experiments.circular_v2.r25112.verify --filler A --workers 6
python -m experiments.circular_v2.r25112.verify --filler B --workers 6
# 单向量解释
python -m experiments.circular_v2.r25112.explain --counts 1,1,1,1
# 回归测试
PYTHONPATH=. python -m pytest -q experiments/circular_v2/tests/test_r25112.py
```

冻结清单：`FREEZE_MANIFEST.json`；流水线运行记录：`run_all_manifest.json`；主要 JSON：`count_enumeration_summary.json`、`engine_verified_routes.json`、`engine_verification_summary.json`、`probe_*.json`、`p0_single_starts.json`、`budget_sweep.json`、`copy_contribution.json`、`replacement_identity.json`、`replacement_summary.csv`、`bounds_mass.json`、`filler_consistency.json`。

## 2. 主要量化结果

### 2.1 计数与边界（strict/cost_only，loose）

- strict loose 256 向量平均：`effective_terminal_any=0.337234`，`caesar_2mat=0.329081`，`desirae_equip_seq/negate_two=0.319092`，`rextremende_immune=0.201218`，`normal_preserved=0.178794`，`no_extra_hand_cost=0.232308`，`two_terminal_types=0.328354`，`no_effective_terminal=0.662766`。
- cost_only loose 平均：`effective_terminal_any=0.348198`，`caesar_2mat=0.336659`，`desirae=0.332950`，`rextremende_immune=0.195679`，`normal_preserved=0.182314`，`no_extra_hand_cost=0.348131`。
- strict `P_verified` 平均 0.2585，`P_dead` 平均 0.4437，`U=1-P_dead` 平均 0.5563，未知带宽（U-L）平均 0.2978，`max_unknown=0.7418` 在 `[0,3,3,3]`。cost_only 对应 0.2607 / 0.4437 / 0.5563 / 0.2956 / 0.7418。
- 合法手牌 106 种，权重和 658008；所有 256 向量、1024 网格行完成。额外卡组 base vs loose 在 strict 下 `effective_terminal_any` 平均相同（0.337234），`caesar_2mat` 差值最大单向量 0.1876，说明部分凯撒路线要求额外重复副本。

### 2.2 预算与帕累托

精确 B=0..12 表与代表见 Q11；`budget_sweep.csv` 同时给出 exact 与 ≤ 两种口径、模型与复验最大向量及 dead 均值；`non_dominated.csv` 显示六指标下唯一非支配向量 `[3,3,3,3]`。预算受限实际选择见 Q11/Q20 表及 `FIENDSMITH_PLAYER_GUIDE_ZH.md`。

### 2.3 复验与中性 filler

A/B 两组中性 filler 在四个配置下 `P_model`、`P_verified`、`P_dead` 最大绝对差均为 0.0，`n_groups` 分别为 12403（strict）/13898（cost_only），状态分布一致。真实引擎复验 105/106 手配置有 ok 路线；`effective_terminal_any` 105 ok / 0 fail；具体失败项与探针结果见 `ENGINE_VALIDATION.md`。

## 3. 限制与未执行扩展

- P10 可选的干扰扩展（Ash/Veiler/Imperm 等）未执行，按任务允许标为扩展未做；P1 探针已确认 `Effect Veiler`/`Dark Hole`/MST/Twin Twisters/Enemy Controller 与三终端的交互，但未纳入 256 向量的概率模型。
- 单卡 P0 结果中 `single_starts.py` 使用固定 40 张测试牌组（四组件各 3 张 + 28 张中性 filler，额外卡组 loose）；它验证单卡起点与路线可达性，不等同于某个具体投入向量的概率。
- 虚拟求解器仍有 `BUDGET_EXHAUSTED` 95/101 手和 `DEPTH_BOUNDED` 10/4 手；只有空手牌 `0000` 为 `EXHAUSTED_COMPLETE`。因此 `P_model` 不是对真实规则完备性的证明；`P_verified` 是可复验下界，`P_dead` 仅证明有限部分，未知量按 Q23 展示。
- `two_terminal_types` 采用同一 `(X,H)` 可行路线集合中的终场类别并集定义；它不是同一时点同时站两个额外终端的断言。
- `desirae_*` 的 3 个复验失败手牌（`0122`、`0131`、`1013`）以及 REX 较低的复验覆盖已在报告与数据中保留，不把模型值冒充已复验值。
