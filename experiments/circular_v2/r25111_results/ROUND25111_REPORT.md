# R25.11.1 报告：评价正确性、独立验收与重新求解

本轮工作：冻结外部验收目录（哈希见 `r25111_acceptance/acceptance_manifest.json`），完成 P0 expand 判据审计、P1 185条件审计、P3 失败诊断；P4–P12 未完整实现，以下如实区分已完成与未完成，未把未验证项写成成功。

## 直接回答 Q1–Q30

- **Q1 展开率为何与抽到任意组件概率吻合？** 因为 `expand` 定义为任意模板 depth>0；单卡探测显示路里/魏丝/红泪/布幽在孤立牌组即可由 `normal_summon`（或随后 link_summon）产生模板，而锻冶师/咏圣/天国之乱在孤立牌组无目标时模板为空；在通用牌组中每张单卡都可产生至少一步 depth>0 状态。故 max expand 与 1-C(40-B,5)/C(40,5) 吻合并不代表有效展开。
- **Q2 原185条件多少属于真实终场收益？** 结构分类: {"A_process_state": 1, "B_intermediate_resource": 18, "C_realized_resource_dep": 60, "D_counted_metric": 73, "D_legal_now": 12, "E_conditional_ability": 12, "F_win_condition": 1, "G_uncertain_or_meta": 8}；死条件 42 个（全16384向量从未为真）；精确等价条件对 1121（含死条件彼此）。只有 legal_now 类12个属于当前可发动；其余大多数是 reach/metric 或资源中间态，不能自动当作真实终场收益。
- **Q3 哪些条件属于中间资源或重复统计？** B 类18个（normal_unused/hand_ge/field_ge/grave_lf_ge）、C 类60个（hand_ge_reach/legal）、D_counted 73个、E 条件12个；等价对及蕴含关系见 CAPABILITY_PREDICATE_AUDIT.md 与 capability_predicates.json。
- **Q4 落泪之日11条失败修复了多少？** 未修复；已定位为模型缺少同名1回合1次特殊召唤限制：2463794 已连接召唤一次后，46640168 e1 的 revive 分支实际不合法，引擎改走加入手卡分支把额外怪兽送回额外卡组；11条失败分组见 TERMINAL_ENGINE_PROBES.md。
- **Q5 锻冶师一卡能否自主发现两只六星恶魔族？** 本轮未完成；需要新终场模型与补全路线库，当前仅冻结验收案例。
- **Q6 能否自主发现两素材凯撒？** 未完成（P4/P5 范围）。
- **Q7 凯撒两次合法无效是否兑现？** 未完成（需要 ocgcore 事件验证）。
- **Q8 能否自主发现装备大圣棺的赫赫君王？** 未完成。
- **Q9 赫赫君王多目标/保护/装备丢失验证？** 未完成。
- **Q10 咏圣一卡可形成哪些真实终场？** 本轮仅冻结验收案例，未执行。
- **Q11 路里单卡通召真实终场？** 孤立探测只出现 `normal_summon_only` 与 `normal_summon_then_link`（连接镇魂棺）两条模板，尚无真实后续能力证明。
- **Q12 红泪单卡通召真实终场？** 未完成；孤立探测仅 normal_summon/normal_summon_then_link。
- **Q13 第二张锻冶师独立卡组保留价值？** R25.11 旧模型 others=1 上下文 k2 max_gain 见 COPY_CONTRIBUTION；修正后重算未执行。
- **Q14 能否自主发现刻魔进入破械？** 未完成（P6）。
- **Q15 大气吸收者其他验证送墓目标？** 未完成（P6）。
- **Q16 天国之乱与破械组件各自提供什么？** 未完成真实引擎验证。
- **Q17 修正后16384结果变化？** 新终场模型未接入，旧 R25.11 结果保留为 A 阶段基线（expand 已降级为调试统计，不能再作为优化依据）。
- **Q18 旧模型为何偏好魏丝/路里/布幽？** 旧模型 expand/条件覆盖对任何可单卡启动/通常召唤的卡给正收益，魏丝/路里/布幽孤立即可产生 depth>0 模板；已由 P0 审计解释。
- **Q19 修正后是否仍选择零锻冶师？** 需重算，本轮未执行。
- **Q20 不同额外卡组配置是否改变主卡比例？** 未执行（P5）。
- **Q21 两种真实宿主是否产生不同组件数量？** 未执行真实宿主实验（P10 未完成）。
- **Q22 通召竞争是否影响构筑？** 旧条件含 normal_unused/normal_reach 但未做独立禁通召真实重算。
- **Q23 数学概率与真实引擎误差？** R25.11 抽样 8 牌组×20 手，引擎路线复验 103/114 成功；失败集中在缺失同名特召限制的桥接路线；误差尚未按新模型重估。
- **Q24 rich/poor 是否被证明为可达概率上下界？** 否。仅验证了数值顺序 P_L<=P_U；未证明模板库完整覆盖真实可达路线，应改称 rich/poor 语境覆盖代理，不能称严格上下界。
- **Q25 哪些方案优势在干扰后消失？** 未执行干扰重规划实验（P11）。
- **Q26 哪些常规展开可被独立发现？** 本轮仅做单卡探测；锻冶师/咏圣孤立牌组无动作，路里/魏丝/红泪/布幽仅通常召唤或接续连接镇魂棺。
- **Q27 哪些常规展开未被发现，阻断层？** 单卡锻冶师/咏圣/天国之乱在孤立牌组被缺目标/缺素材阻断；历史路线库 717/735 手 BUDGET_EXHAUSTED；模型缺同名特召限制与真实终场能力验证。
- **Q28 是否发现验收案例之外的新有效路线？** 未完成开放搜索，暂无。
- **Q29 当前评价器适合更大规模自动构筑吗？** 不适合：expand 无效、185条件大量冗余/中间态、上下界未证明、引擎桥接有11例失败。应先修正终场模型与路线库。
- **Q30 下一轮优先级？** 基于本轮证据：先修终场评价与同名特召/分支语义和完整引擎验证，再做自主战术发现与500+真实宿主/干扰重算；不建议先扩规模。

## 产物索引

- `EXPAND_DEFINITION_AUDIT.md`, `expand_audit.json`
- `CAPABILITY_PREDICATE_AUDIT.md`, `capability_predicates.json`
- `TERMINAL_ENGINE_PROBES.md`, `engine_probe.json`
- `REAL_TERMINAL_MODEL.md`, `HUMAN_COMBO_ACCEPTANCE.md`
- `AUTONOMOUS_REDISCOVERY.md`, `CROSS_ARCHETYPE_DISCOVERY.md`
- `COUNT_REOPTIMIZATION.md`, `HOST_DEPENDENCY_REPORT.md`
- `ENGINE_ACCEPTANCE.md`, `PERFORMANCE_REPORT.md`
- `FIENDSMITH_PLAYER_REPORT_ZH.md`
