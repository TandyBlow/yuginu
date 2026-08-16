# 矛盾裁决记录（decisions）

> Phase B 使用。每条裁决记录：冲突位置 / 各方值 / 代码证据（文件:行）/ 为何选它。
>
> 现状：**Phase B 已完成（2026-08-01）**。裁决基准 = 代码实现 + 最新定案补丁。下辖各节均已裁决并落地。

## Phase A 已定案（2026-08-01）

- **规范真源**：`framework/*.md` 为唯一规范真源；根 `ygo_card_scoring_framework.md` 缩为入口指针（commit 3578a9b）。Phase B 只改 framework/*.md，根文件不再承载正文。
- **编号裁决**（Phase A 完成）：`3.4.5` 合并为父 `3.4.5 成本模型` + 子 `3.4.5.1/3.4.5.2`；卡组建设约束 §9.5 改号 §4.6（ACC 延伸）；同调素材小节改回 §9.5（恢复原始编号，代码 L4756 注释跟随）；补 `### 2.4` 父标题与 `### 5.8` 占位。
- **verify 工具规则**：标题编号正则排除列表项（`# 1.`）与字母子变体（`2.4.1.5b`）；CHANGELOG.md 不参与引用完整性扫描；预存在悬空引用列入 `KNOWN_DANGLING` 白名单（Phase B 修）。

## Phase B 裁决记录（2026-08-01 更新）

> 「✓ 已裁决」= 已按代码落地到对应 framework 文件；「待复核」= 代码值与文档设计理由冲突，标为代码侧待审，文档暂随代码。

### 1. 多份权威拷贝唯一化（✓ 7 项已落地；QUALITY 4 值待复核）

- **timing_window**（✓）：补充2 表曾用 0.70 系（ON_LEAVE_FIELD=0.70，阶段触发混用 PHASE_SURVIVAL 值），代码 `probability_tables/timing.py` 的 `TIMING_WINDOW` 实际是 0.40 系（与 icp.md §3.3 主干一致）。**原清单「代码跟随补充2」判断错误**——代码实际跟随主干。已用代码 `TIMING_WINDOW` 重生成 constants.md 补充2 表并加注。
- **QUALITY 乘数**（✓ 已裁决）：主干 §3.1 表 EXACT_NAME=1.0/ARCHETYPE=0.9 等陈旧，补充14（0.90/0.65）与代码 `probability_tables/frequency_quality.py` 一致。已修 EXACT_NAME→0.90、ARCHETYPE→0.65、ARCHETYPE_CARD→0.60、ARCHETYPE_MONSTER→0.55、ATK_RANGE→0.72。**调查结论（2026-08-01）**：(a) LEVEL_EXACT/LEVEL_RANGE 代码反转（0.75/0.70 vs 框架 P28 0.70/0.75）——精确等级目标池仅该等级、范围含以上/以下，精确应更低，代码为 bug，已修 `frequency_quality.py` + 补充14 为 0.70/0.75；(b) BATTLE_POSITION_FACEUP_ATTACK/ANY_DEFENSE 代码值（1.0/0.70）经调查判断更合理（攻击表示是场上默认/多数状态、守备表示占比有限），文档 §3.1 已跟代码并注明。
- **ACC 权重**（✓）：代码 `scoring/acc/_core.py:21` 用 P39-7（0.30×ISD + 0.30×SEARCH + 0.20×COND + 0.20×DDA）；P52 补丁引用的 0.35/0.35/0.30 是旧公式。已修 acc.md P52 上下文为指向 §4.4。
- **SYN 聚合**（✓）：代码 `scoring/syn/_orchestrator.py` `_sigmoid_scale` mid=1.0、raw 不含 +5 基线（实测 p50≈0.97）；文档 P58-1 公式 `raw_syn-5` 不符。已修为 `raw_syn-1.0`（未加 +5 的聚合和）+ 说明 §5.7 的 +5 是设计基线、代码以 mid=1.0 重标定复现。
- **cost 模型**（✓）：代码为「P53 阈值收敛 availability 乘子（ICP 路径 `scoring/icp/_cost.py:82` 直接乘）」+「P52-FIX-5 EFF conditional_cost_penalty 独立路径」混合；availability_factor = deckbuilding × gameplay（P56-FIX-1 分层）。已修 icp.md §3.4.5 表行/公式/实例 + `_cost.py` 过期注释。
- **补充17 vs 补充20**（✓）：代码落地补充17（非场上条件→IGNITION，仅场上条件→ON_ACTIVATION_CONDITIONAL）；补充20 的「重分类为 ON_ACTIVATION_CONDITIONAL」未实现，落地的是 TriggerConstraint 映射表。已修 parser.md 补充20 §20.1-20.4 + acc.md 八云断巳剑示例。
- **补充3 vs §8.3**（✓）：终场质量 = clamp(Σ_{field∪魔陷区}(完整ICP×0.3), 0, 10)；「阻抗值」不进入质量公式，仅作 is_end_board ≥2 有效阻抗闸门。已修 combo.md §8.3 + 补充3 §3.3 docstring + Phase A 记录改定案。

### 2. P58~P92 回填（WP-3，✓ 已完成）

以代码为事实源提炼条文写回对应章节。结论：P59~P92 绝大多数是 parser 实现级修复（解析行为对齐既有设计），非新打分公式。设计条文处置：
- **P59（PLACE 放置方向乘数）**：已存在于 §3.2.1 E3（原标 P32/G3，代码 P59 为同一变更重标签），无需重复。
- **P60-TI-ALIGN**：`ON_ADDED_TO_HAND` 触发已补 §2.4 触发行；`source_probabilities` 已存在于 E3；`destroyed_card_type` 已存在于 syn.md。
- **P63-FIX（素材消耗 cost 仅 cost 语境）**：已补 §2.6 规则 12b。
- **P66-FIX-2（BANISH_SELF）/ P86-FIX（LOCK_NO_NS_SS_THIS_TURN / LOCK_SS_LINK）**：✓ 已裁决——补入 AtomType 枚举（commit 8729c69）。实际发现共 **69 个**代码发出的原子类型不在枚举（40+ LOCK_*、BANISH_SELF、LP_DAMAGE 变体等），已全部补入并重生成 §3.2.1 目录（182→251），sync_check 6/6。
- 其余（P59-FIX-1/P61/P62/P65/P69/P70/P72/P82/P87/P88/P89/P92）为纯实现修复，已记入 CHANGELOG 一行。

### 3. 语义级引用错位（WP-5，✓ 已解决）

parser.md 的 `§5.8` 引用实指指名关联参考图（现 §5.6.1）。已改 parser.md 全部 5 处 `§5.8` → `§5.6.1`。

### 4. 预存在悬空引用（WP-5，✓ 大部分解决）

白名单从 79 处收窄至仅剩：章号类（§1~§10，中文标题无阿拉伯编号、语义正确仅扫描器不可解析）+ 代码内 `2.4.1.11`/`5.6.2`/`7.1`。已修：
- §2.0.1→§2.0、§3.1.1→§3.1、§6.2.3→§4.3（自肃）、§2.4.0→§2.4、§4.1.3.1/§4.1.3.2→§4.1.3、§3.6（历史注释删除）。
- 外部 OCG 规则书引用（§3.2.3/§3.2.5/§4.2.3.1）改为无 `§` 记法，不再被误判为框架节号。
- 代码注释同步：`_enums_trigger.py` §2.4.0→§2.4、acc 四文件 §4.1.3.1/2→§4.1.3、`vul_phaseC.py` OCG §4.2.3.1 去 §。

### 5. sync_check 6 处 MISMATCH（✓ 已解决）

WP-1 完成：6 张枚举表全量对齐代码 + 提取逻辑重写（顶层锚点 + 节边界扫描、SECTION_SKIP 按节去重、enum_code 过滤节分隔注释）。6/6 归零。

### 6. 已知矛盾标注（WP-4，✓ 已解决）

- **mat.md stat_vul ×0.85 覆盖**（✓）：代码 `vul_phaseC.py:40-41` 仅 `if optimal_is_defense: stat_vul_penalty *= 0.85`，无 `= 0.3` 覆盖、无 `else = 0.0` 覆盖。文档两行覆盖已删。
- **P50-FIX-2 重复块 elif→else**（✓）：代码 `vul_helpers.py:95-121` 用 `else` 兜底 + if 前初始化 `indirect_removal_vul_penalty=0.0`。文档保留 `else` 版本、删 `elif FIELD_SPECIFIC_CARD_ABSENT` 旧块。
- **DDA 位置（§4.4 vs 补充15）**（✓）：补充15 的 ACC 聚合用旧权重 0.35/0.35/0.30（无 DDA），与代码/§4.4 的 P39-7（0.30/0.30/0.20/0.20+DDA）不符。已改补充15 两处 ACC 公式为 P39-7 并加 `dda = calculate_dda(...)`。

### 7. LP_DAMAGE 分段源文档自相矛盾（WP-6，✓ 已解决）

changelog `500~1000` vs 正文 §3.2.1 `501~1000`（边界含混：都含 500）。**裁决**：以代码 `LP_DAMAGE_THRESHOLDS`（`probability_tables/threshold_estimates.py`）为准——0~499→0.18 / 500~999→0.30 / 1000~1999→0.50 / 2000~3999→0.80 / 4000~4999→1.0 / ≥5000→1.2。正文 §3.2.1 已按代码修正，changelog 加校正注。

## ceffects 2D 化 decl-exclusion 裁决（2026-08-11）

- **背景**：`Card.ceffects` 从 `list[Effect]` 改二维 `list[list[Effect]]`（行0=效果外声明原子 / 行1=主要效果 / 行2=灵摆效果），`pendulum_effects` 独立字段删除（并入行2）。泛用效果循环改为只遍历 `ceffects[ROW_MAIN]`。
- **行为变化（decl-exclusion）**：扁平时代声明 Effect（id=0，trigger=RITUAL_CONDITION，含 CANNOT_NORMAL_SUMMON / RITUAL_SPELL_REQUIRED / NAME_REFERENCE / FIELD_REFERENCE 等声明原子）混在扁平 `ceffects` 里，被所有泛用效果循环当效果消费；2D 后行0单独隔离，泛用循环不再消费声明原子。
- **裁决**：用户确认接受 decl-exclusion 为设计行为——声明原子是卡级声明（经 `model/card/_declaration_access.py` 专门接口读取），不是效果。等价性门 34 处漂移（声明卡 syn/eff/roles 变化，如法理守护者获 GenericMaterialFodder）纳入新基线，不视为回归。
- **已知边界**：`demand_driven_accessibility_bonus`（ACC 仪式魔法需求）曾靠泛用循环匹配 `RITUAL_SPELL_REQUIRED` 声明的 EXACT_NAME scope（+0.3），decl-exclusion 后该信号丢失。用户裁决"不处理"；如需仪式需求信号，应经 `_declaration_access` 显式接入（未实施，留待）。

## SUMMON_RULE / USE_RESTRICTION 迁为声明原子（2026-08-13）

- **背景**：SUMMON_RULE（Type 1 纯限制）与 USE_RESTRICTION 作为 row1 Effect 存在，靠 ICP 排除列表 / score_card 原子擦除兜底（score_card 擦空其 atoms → 触发丢失）。框架 parser.md:940/4054 已定义 SUMMON_RULE Type 1 → `CANNOT_SPECIAL_SUMMON_EXCEPT_OWN_METHOD` 声明原子（ceffects[0]），但代码仍生成 row1 效果（全池 175 个）；USE_RESTRICTION 的声明原子模型未定义（框架留白）。
- **用户裁决**：SUMMON_RULE 与 USE_RESTRICTION 即声明原子（ceffects[0]），以此排查所有违规设计（消费方从 row1 读取、防御擦除、排除列表）。
- **迁移内容**：
  1. `_declaration.py` 新增 `USE_RESTRICTION` 声明原子提取（逐句复用 `detect_trigger`，payload=`UseRestriction{text, duration}`，text 剥离前导条件从句）；扩展 SUMMON_RULE Type 1 正则至全部变体（含 不能从X特殊召唤 / 使用「卡名」 / 召唤不在X不能进行）。
  2. parser 不再生成 row1 SUMMON_RULE / USE_RESTRICTION 效果（`segment_card` 分区剔除）。
  3. 动作句召唤规则（解放/除外/送墓/祭品/重叠）全部归 **INHERENT_SUMMON**（Type 2，保留 row1 计分），消除 SUMMON_RULE 吞噬真效果。
  4. 消费方迁移：acc `_use_restriction_penalty` / syn TO×0.7 读声明原子；eff `extract_summon_rule_text` / ISD `is_summon_rule_self` 只认 INHERENT_SUMMON；`_efficiency` gate 修 SUMMON_RULE-only 漏判 bug。
  5. 删除防御代码：score_card/iterative 原子擦除、icp 排除列表、各 skip 列表。
- **行为变化（纳入新基线）**：①动作句召唤规则由 ICP=0 改为 INHERENT_SUMMON 计分（框架对齐，type 2 本就该计）；②`_efficiency` EFF 分母开始计入 INHERENT_SUMMON 召唤成本（原 gate 漏判）；③USE_RESTRICTION 声明原子文本经条件从句剥离，避免素材关键词二次计数（比旧 row1 更准）。

## 灵摆自肃/频率/LOCK 修复（2026-08-14）

- **背景**：灵摆卡三段式（灵摆段/怪兽段）下，灵摆段自肃被前导剥离正则误删、自肃被朴素子串匹配误提为 CANNOT_SPECIAL_SUMMON、灵摆频率句被 `_filter_psct_notes` 整句剥离丢失、灵摆自肃 LOCK 类型误判（字段→ATTRIBUTE）。全量扫描 398 张灵摆卡定位。
- **裁决**：
  1. **自肃句=永续效果**（28 张）：灵摆段 `①：自己不是「XX」怪兽不能(灵摆|特殊)召唤。这个效果不会被无效化。` 是 PENDULUM_SCALE_PASSIVE / PASSIVE_CONDITIONAL_SELF_RESTRICTION 效果（§2.4.1.4 / P51-ARCH-2），非前导剥离对象。删除 `_patterns_data_a.py` 两条 `自己...不能(灵摆|特殊)召唤` 前导剥离正则（全库仅命中 28 张灵摆卡，非灵摆 0）。parser.md:1641 P48 记录的"灵摆自肃前导剥离"已删。
  2. **CANNOT_SPECIAL_SUMMON 排除自肃**（25 张）：`cannot_be_ss` 朴素子串 `"不能特殊召唤" in desc`（2026-08-13 后扫主+灵摆全文）把玩家自肃（"自己不是「XX」怪兽不能特殊召唤" / "这个效果的发动后…不能特殊召唤"）误当"这张卡不能特殊召唤"。排除 `(?:自己不是|这个效果的发动后).{0,40}不能(?:灵摆|特殊)召唤`。框架 parser.md:278 `cannot_be_special_summoned`="这张卡不能特殊召唤"为界。17 张灵摆段 + 8 张主文本自肃不再误挂声明；自肃经裁决 1 恢复为效果 + self_lock 计分。
  3. **频率句提取**（灵摆 129 张 + 主行 zone-wide 519 张 + 主行编号怪兽 106 张）：分区级卡名频率"这个卡名的/「XX」的[怪兽|灵摆]效果1回合只能使用1次"（HARD_OPT_CARDNAME，key 0 应用于该区域全部效果）+ 编号变体（"②的怪兽/灵摆效果"→HARD_OPT_PER_EFFECT_SELECTIVE / 各能→PER_EFFECT）。框架 §2.4 分区频率在主/灵摆两侧落地；主行卡名频率原被 `_filter_psct_notes` 整句剥离丢失（~519 张），现正确应用。`frequency()` 补 [怪兽|灵摆] 变体（嵌入文本时不再误判 SOFT_OPT）。
  4. **灵摆自肃 LOCK 类型**：`lock_extractor` 灵摆召唤自肃模式加特化→通用排序，"不是「XX」怪兽不能灵摆召唤"→LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE（-1.0）而非 ATTRIBUTE（-0.8）。多字段（"「影灵衣」怪兽以及「神数」"）仍落通用 ATTRIBUTE（保持既有）。
- **已知留白（未处理）**：框架 §2.4 `frequency_restrictions: Dict[EffectSourceZone, FrequencyRestriction]` 结构未实现（现以 key 0 区域级 + per-effect 原子近似）。主行"这个卡名的效果1回合只能使用1次"对灵摆卡的灵摆效果是否同样约束（整卡级 vs 分区级）未建模——现按分区各自应用。

## trigger 触发族 → 每枚举一个原子类型（2026-08-11）

- **决策**：`Effect.trigger_condition`（及触发家族 compound_trigger / alternative_trigger / alt_largest_window_enum / trigger_constraint / trigger_subject / on_targeted_sub_type）迁移为 `Effect.atoms` 里的一个 `TRIGGER_<NAME>` 原子。目标：统一表示、消灭「字段 vs 原子」双轨。用户裁定「统一表示·消灭双轨」+「每枚举一个原子类型」+「折整个触发族」。
- **表示**：原子类型 = `"TRIGGER_" + TriggerCondition.name`（普通字符串，不进 `AtomType` 枚举——该枚举全库无引用、非权威）。98 条 `AtomSpec(base=0, category="trigger", produces_events=[])` 入 `registry/atom_catalog/_data_d.py`（必须进 catalog：`icp/_effect_icp_atoms.py:30` 直接索引 `ATOM_BASE_VALUES[atom.type]`）。
- **payload**：`TriggerDecl`（compound_trigger / alternative_trigger / alt_largest_window_enum / trigger_constraint / trigger_subject / on_targeted_sub_type）。主枚举编码在原子类型名（单真源），不进 payload。
- **UNKNOWN → 不建原子**：强欲之壶(55144522) 实测 trigger=`IGNITION`（普通魔法发动归 IGNITION 型，非 UNKNOWN）；UNKNOWN 只留给真正无触发机制的效果（永续/状态类）。`get_trigger_condition(eff)` 无原子返回 UNKNOWN 兜底。
- **分类标签**：`AtomEffect.category`（trigger/frequency/declaration/动作细类）+ `AtomEffect.is_meta`（元数据原子标记，所有 base_value 求和站点跳过）。修复了 `_declaration.py`「docstring 宣称 category=declaration 但代码未设置」的漂移。
- **读入口**：`model/card/_trigger_access.py`（get_trigger_condition / get_trigger_decl 空安全返回空 TriggerDecl / has_trigger / get_trigger_atom）。下游表（TIMING_WINDOW_MULTIPLIER / TI_TRIGGER_PROBABILITY / _ATOM_TO_TRIGGER_MAP / event_dependency_map）仍按枚举名 key，零改动。
- **迁移路径**：三阶段。Phase A 模型建原子双轨并行等值校验（TRIGGER 原子 == 公共字段，全池 0 mismatch）；Phase B 消费方 349+131 处改读 helper（refactor_equiv 零漂移）；Phase C 删公共字段、解析路径改解析期私有槽 `_trigger_decl`（freq 模板）、框架文档同步（parser.md §2.4 / syn.md §5.2 / icp.md / acc.md / constants.md / mat.md）。
- **消费方已知语义点**：`opt.trigger_condition`（TriggerOption 字符串字段）不迁移；`hasattr(effect, 'trigger_constraint'/'on_targeted_sub_type')` 守卫在 Phase C 删字段后失效需清。`text_parser.py.bak`（49 处死引用）已删（git 可恢复）。

## cost 归属重迁移（2026-08-12，P56 后续）

- **背景**：cost 的四维分家被混淆。旧态：base cost 扣在 ICP（§3.4.5 `_calculate_cost_penalty`，含 availability 因子）；EFF 分子把 ICP 已扣的 cost 加回（`icp_cost_total`），分母再加 `conditional_cost_penalty = base×(1−availability)`（P52-FIX-5）；ACC 的 `detect_cost_precondition`（P52-FIX-7）只对 4 种 cost（TRIBUTE/DESTROY_OWN/SEND_CONTINUOUS_ST/TRIBUTE_THRESHOLD）用手拍密度分档。同一"供不供得起"信号被 ICP/ACC/EFF 三处各算一遍。
- **裁决（用户拍板）**：① cost 卡差进 EFF 分子（有符号，正收益 cost 待定）；② availability 统一进 ACC（deck-derived count 替代手写分档）；③ 权重不动；④ 正收益 cost 之后再说。
- **落地（commit f3afe4d / 3d0cfb2 / f999839）**：
  - ICP 不再扣 cost：`_effect_icp_core.py` 删 `_accumulate_costs_icp`；`_core.py` 删 `icp_cost_total`；删 `_dataclass_card.icp_cost_total`。
  - EFF 分子 = ICP_raw（纯动作价值）+ Σ `_cost_card_advantage`（=`_calculate_cost_penalty` 去 availability 因子，有符号负值）；分母删 `conditional_cost_penalty`（availability 归 ACC）；删 `_cost_availability.py`/`_common.py` 死链路。
  - ACC `detect_cost_precondition` 统一分支：`penalty = Σ |base| × (1 − availability)`，`availability = deckbuilding × gameplay`；`recompute_deckbuilding_availability_from_deck` 扩到 scope 型 cost（`min(1, count/3)`）。删 4 个 per-type 特化分支。
- **量化影响**（全池 14810 + 7 deck）：ICP 排序 Spearman 0.996、EFF 0.98；7 deck deck_total 排序 base vs A 完全一致；能玩-垃圾 gap +3.3 保留。权重稀释：availability 进 ACC（COND 权重 0.20）后其在 deck_total 的影响力约为旧 ICP 路径的 1/8——用户接受（权重不动）。
- **已知边界**：正收益 cost 无数据源（`_COST_PENALTIES` 全负，synergy_rebate 只能打折不翻正）；`scope_driven_named_card_requirement`（P56-FIX-4，效果指名卡依赖）独立存活，与 cost availability 有潜在重叠未并。

## cost 归属重迁移·修订：availability 退出 ACC（2026-08-14）

- **背景**：08-12 裁决「② availability 统一进 ACC」（`detect_cost_precondition` 对 COND 做 `penalty = Σ|base|×(1−availability)` 折扣）。用户复审（08-14）判定该模型错误：**付不起 ≠ 成本更大，付不起 = 效果发不出来 = 价值归零**。且 availability 进 ACC（COND 权重 0.20）后影响力被稀释到 ~1/8（08-12 已知边界），语义上也把"cost 质量"错标成"卡片可出性"。
- **裁决（用户拍板）**：cost 供不起 → EFF 效果归零（`_has_unpayable_cost` 收益闸门），不做成本折扣/加罚。ACC 彻底退出 cost 的事。
- **落地**：删 `acc/_cond_detect.py:detect_cost_precondition` + `_cond_main` 调用 + `icp/_cost.py:_base_cost_magnitude`；`eff/_efficiency.py` 分子加 `if _has_unpayable_cost(card): raw_benefit_base = 0.0`；`icp/_cost.py` 新增 `_has_unpayable_cost`（deckbuilding_availability == 0 → True）。
- **语义**：付得起的 cost 照常扣卡差（EFF 分子）；付不起的 cost 使其效果价值归零（EFF=0）；中间态（0.33/0.67）不在此闸门内，留待后续精细化。

## SYN 瘦身：combo/chain 退出打分（2026-08-14）

- **背景**：`score_deck` 热路径跑 `search_combos`（BFS 状态空间 max_depth=8/max_states=8000），`combo_bonus_for_card` + `calculate_chain_bonus`（闭环检测）加进逐卡 SYN。用户判定：combo 路径搜索是 TI/TO/trait 成对协同的传递闭包重导出，冗余；高协调卡组不需要显式寻 combo。
- **裁决（用户拍板）**：combo_bonus 与 chain_bonus 一并退出打分流程（`calculate_syn` 不再含这两项、去 `combo_paths` 参数）；`search_combos`/`combo_bonus_for_card`/`calculate_chain_bonus` 保留为死码（离线分析工具）。
- **落地**：`syn/_orchestrator.py` 删 combo_bonus/chain_bonus 计算与聚合项、`calculate_syn` 去 `combo_paths`；`score_card.py` 去 `combo_search_result` 参数；`score_deck.py` 去 search_combos/combo_summary/_extract_top_actions；各脚本 `enable_combo_search=False` 调用点清理。
- **语义**：SYN 瘦身为 TI + TO − NS + role×0.3 + trait×2 + cost_bonus + pendulum + meta + self_link，combo/chain 不再贡献。

## SYN 瘦身·补：role 补位退出逐卡 SYN（2026-08-14）

- **背景**：`_score_core_roles`（count-based 补位：`D 里 0 个 Starter → C 补位 +3.0`）是卡组级评价，却乘入逐卡 `role_score × 0.3`，把"卡组缺哪个岗位"错标成"这张卡质量高"。
- **裁决（用户拍板，D1=C）**：补位只算不乘——保留 `_score_core_roles` 计算供诊断（deck 级 `role_distribution`），不再进逐卡 SYN。卡质量子分（EndBoard 覆盖面、检索件/解场件质量、素材/祭品角色等）仍在 SYN。
- **落地**：`_role_score_core.py` `_calc_role_score` 删 `base = _score_core_roles(...)` 一行；`_score_core_roles` 函数保留（诊断用）。
- **语义**：`role_score × 0.3` 现仅含卡质量（R9~R22 质量子分），补位归 deck 级诊断。

## CHOOSE_ONE 与 SHARED_OPT 统一为互斥组（2026-08-12，commit 7fa2e29）

- **背景**：CHOOSE_ONE（"从以下效果选择1个发动"，●bullet 拆分）与 SHARED_OPT（"①②效果1回合只能有1次使用其中任意1个"）语义同为"一组效果里每次只能用1个（互斥）"，但实现为两套机制：CHOOSE_ONE 靠 `choose_one_group_id` 临时槽（内存地址 id）+ `max+flexibility_bonus(0.3)`；SHARED_OPT 靠 `_shared_opt_group_id` + `shared_effect_ids` + 独立 `_shared_opt_adjustment`（max+0.5）。两套在同一张卡上叠加时不自洽（女主角之光实测合成为 `2max−A−B+②+0.8` 而非 `max(A,B,②)`）。
- **实证发现（全池核实）**：① `AtomType.CHOOSE_ONE` 值原子（0.8/1.0）**0 命中**——bullet 只用自己的文本解析不含前导语，两条 atom_missing 规则全死；② 108/780 个 bullet 的 `CHOOSE_ONE_PER_TURN` 频率原子被选择性声明覆盖（HARD_OPT/SHARED_OPT，全×1.0）；③ 女主角之光/六武式袭双阵的 SHARED_OPT 共享组 `shared_ids=[1,2]` **漏了②（id3）**——编号声明"①②"被映射到 bullet 拆分的 id 而非编号效果自身。
- **裁决（用户拍板）**：合并为同一原子（`FREQUENCY_RESTRICTION` 的 `shared_effect_ids`）的**两种检测模式**；打分公式改为 **`组内 sum×1/√n`**（n=组内 effect 数，n=1 不打折），替换原 max+flexibility_bonus。
- **落地**：`_segment_text` 返回 `numbered_effect_ids`（编号效果→effect id 映射，含 bullet 展开）；`_apply_selective_hard_opt` 按编号展开声明（"①②"→①全部 bullet+②自身，`shared_ids [1,2]→[1,2,3]`）；`_choose_one` 模式A盖统一互斥组临时槽（负 key，避免与 SHARED_OPT 正 key 哈希碰撞）；sync 统一写 `shared_effect_ids`；打分 `_core.py::_mutual_exclusive_gid` 统一分组 `sum×1/√n`；删 `choose_one_group_id` 字段与 `_shared_opt_adjustment` 调用；删死原子 `AtomType.CHOOSE_ONE` 及其两条 atom_missing 规则。
- **验证**：360/360 卡分组结构等价（纯模式A 353 卡新 shared_effect_ids 分组 == 旧 choose_one 分组；SHARED_OPT 7 卡 ② 归组）；`calculate_icp` 全量 0 错误；sync_check 6/6。
- **已知边界**：~~圣魔裁决之雷写"各能选择1次"（选项不互斥、可都用），sum×1/√2 比旧 max 更接近全加但未根治——该措辞变体未单独建模（parser 缺口，留待）。~~
- **后续裁决（2026-08-12）·各能选择1次拆独立效果**：用户拍板"各能选择1次"的选项应拆成**条件相同、动作不同的独立效果**（不互斥）。`_parse_choose_one` 检测 `的?以下效果1回合各能(?:选择|适用|发动|使用)1次` → bullet 不进互斥组、频率=HARD_OPT_PER_EFFECT(×1.0)、正常求和。实测39张候选卡拆分（圣魔裁决之雷/电子暗黑侵略/钢弦祭他手/魔女术代理师傅等），圣魔裁决之雷组贡献 2.33→3.298。该正则不匹配"①②各能使用1次"（编号声明语境，仍走 §2.5 HARD_OPT_PER_EFFECT）。

## cost availability recompute 归位 + 死代码清理（2026-08-14）

- **背景**：P56-FIX-1 的两个 recompute（`recompute_deckbuilding_availability_from_deck` / `recompute_gameplay_availability_for_named_costs`）一直放在 `score_card` 前奏显式调用（分维度前）。08-14「availability 退出 ACC」后，`deckbuilding_availability` 唯一消费者变为 EFF 的 `_has_unpayable_cost` 闸门（读 `<= 0` 判死卡）；`gameplay_availability` 半边自彼时起零消费方。
- **问题**：① recompute 是 EFF 闸门的**隐式前置条件**却放在聚合入口，导致第二聚合路径 `score_all_cards_iteratively`（`iterative.py` 直接调 `calculate_efficiency`）漏调，死卡闸门在该路径静默失效；② gameplay 半边（函数 + `NAMED_CARD_LOCATION_PROB` 表）为死代码。
- **裁决**：`recompute_deckbuilding_availability_from_deck` 调用内聚进 `calculate_efficiency` 开头（消费方所在，`deck` 已具备）；删 `recompute_gameplay_availability_for_named_costs` + `NAMED_CARD_LOCATION_PROB`；`score_card` 不再显式调 recompute。
- **验证**：recompute 幂等 + `deckbuilding_availability` 唯一写入者（recompute）/唯一读取者（`_has_unpayable_cost`）→ 放置无关（A/B 149 卡 0 漂移）；`gameplay_availability` 无消费方 → 删除零影响；refactor_equiv 重建基线 PASS。
- **残留**：`gameplay_availability` 字段与 parse 期赋值（`parser/cost_extractor/_scope.py` 等）、`availability_factor` 字段仍由 parser 填充但无打分消费方（自 08-14 起），未删（parser 手术留待）；`framework/icp.md` 的 availability §描述仍为 08-12 旧版（"归 ACC"），需后续文档同步。

## EffectMeta → EFFECT_HEAD 原子化（2026-08-15）

- **背景**：效果级字段（id/文本/强制/自肃/costs/条件修饰/触发去归一化）以 `EffectMeta` 并行存储于 `card.effect_meta`，与 `ceffects` 原子行是两套数据；`atomize_effect` 返回 `(声明原子, 效果列表)` 元组，消费方需先组配再读。
- **裁决（用户拍板）**：效果级字段全部原子化——每效果组一个 `EFFECT_HEAD` 原子（`is_meta=True` 不进动作聚合），`declaration_payload` 装效果级字段结构体（字段名不变）；`atomize_effect` 返回单一平铺原子列表（声明原子 effect_id=0 排最前，其后每效果组 = `EFFECT_HEAD` + 粒度原子）；`card.effect_meta` 字段删除，消费方经 `effect_heads(card,row)` 读组元数据。
- **落地**：`parser/text_parser/_core.py`（fold 改 + `_head_atom.py`/`_freq_decl.py` 拆分，§5 200行内）；`model/card/_effect_access.py`（`iter_effect_groups` 改扫 EFFECT_HEAD 切组，签名不变）；62 消费文件 `card.effect_meta[ROW_MAIN]` → `effect_heads(card,ROW_MAIN)`；删 `_dataclass_card.py` 的 `effect_meta` 字段。
- **验证**：refactor_equiv check 零漂移（80卡/36探针/2772调用）；150 卡结构不变量 0 异常（行首 head/无孤儿原子/id 对齐/trigger 去归一化一致/SUMMON_RULE 整组剔除）；40 卡五维打分 0 崩；sync_check 6/6。
- **演进（2026-08-16 阶段5 切片4）**：EFFECT_HEAD 原子完全删除——`atomize_effect` 返回 `(flat, effects)` 元组（effects 供声明过滤/cond_table 取 condition_text）；`_filter_decl` 改按 `TRIGGER_<NAME>` 原子判 SUMMON_RULE/USE_RESTRICTION；效果级字段全由语义原子承载（`_metadata_atoms` 折叠）；`iter_effect_groups_full` 按 effect_id 切组（meta 位恒 None 保留 3 元组签名）；`audit_parser` 迁原子读。同时 `INHERENT_SUMMON_COST_TEXT` 原文过渡原子语义化为 `INHERENT_SUMMON_COST`（结构化 payload：banish_deck_named/send_to_gy_from_hand/banish_own_gy/tribute）。验证：refactor_equiv 逐批 PASS 零漂移。

## 小样本审计补设计（2026-08-15）

> 用户对原子化产出逐卡审计，发现 4 类疑点。经框架分类：2 真 bug（Type 2）+ 2 框架留白（Type 3，用户批准补设计）+ 1 误判撤回。

- **cost 提取缺口（Type 2，已修）**：框架 §3.2.2 定义 COST_TRIBUTE/DISCARD/SEND_TO_GY（parser.md:176-189 句式），但 `cost_extractor/_core.py` pattern 不覆盖宾语前置（"把这张卡以外的...1只「恶魔」怪兽解放"）、自指无数量（"把这张卡从手卡丢弃"）、混合源（"手卡·场上"）；且 `_patterns_data_a.py:50` preamble 越权剥离真实 cost（增殖的G 整句被删）。修：`_core.py` 加 3 个 pattern + 删 preamble。600 卡样本零双计（熔岩魔神 INHERENT_SUMMON 路径未误加 COST_TRIBUTE）。
- **is_mandatory 补设计（Type 3，已批）**：P52-FIX-9 只认"可以"为选发标记，OCG 标准选发措辞"才能发动"被漏→大量"...才能发动"触发效果误判必发（×1.1 高估）。补设计：`is_mandatory`/`legacy_is_mandatory` 把"才能发动"加入选发标记。
- **召唤之际补设计（Type 3，已批）+ 守卫误用（Type 2）**：框架附录A 只定义"特殊召唤之际"→ON_SPECIAL_SUMMON_ATTEMPT；泛用"召唤·反转召唤·特殊召唤之际"（神之宣告 bullet② 家族）无枚举→落 IGNITION。补设计：新增 `ON_SUMMON_ATTEMPT`（全三态，timing_window=0.15，ss=2）。伴生 Type 2：`rules_event_a.py:112` 的 `'才能发动' not in text` 守卫挡掉"之际才能发动"标准反击措辞（23 卡）→ 移除守卫。
- **反击陷阱频率补设计（Type 3，已批）**：`frequency.py` 注释称"反击陷阱发动后留在场上"——OCG 错误（反击陷阱与通常陷阱一样送墓）→ 无频率句反击陷阱落 NO_RESTRICTION ×2.0 高估。补设计：反击陷阱归 ONE_TIME_USE ×1.0。
- **撤回**：强欲之壶/死者苏生 无频率句却得 ONE_TIME_USE ×1.0 —— 框架 icp.md:5262 明文"魔陷天然一次性"，非 bug，撤回误判。
- **文档**：parser.md §2.4/附录A/P52-FIX-9、icp.md §3.3/§2.5/is_mandatory 注释 全部同步；sync_check 需重跑确认 6/6。

## 4b 语义原子化决策（2026-08-15 会话4）

- **裁决默认（用户拍板）**：4b 剩余 ~20 项"需裁决"（三处手卡发动启发式矛盾 / mat 6 个对手画像启发式 / 仪式 GY 除外 canonical / obb MENTIONS_CARD_NAME 扩展 等）一律**忠实原子化**——parser 发原子但逐站点保现状（各启发式语义不变，矛盾原样保留），`refactor_equiv` 零漂移，矛盾待阶段5 统一裁决。
- **已按此落地**：`FROM_HAND_ACTIVATION`（mat/_common:23 + db_phase1:63 的 `手卡+SS≥2`、mat/_api:91 的 `从手卡/前50字符`、eff/_retention:90 的 `可以从手卡` 三语义并存，payload 3 标志）。
- **跨效果假阳性（_cond_table combined_text）**：旧 `_calculate_cond_table_penalty` 扫 `cdesc + ROW_MAIN条件句`，`re.search` 的 `.*?` 可跨效果配对——18548966 的 GY 模式把效果③"墓地存在"与效果①"场上有战士族2只"配对命中，cdesc 单独扫不出。→ COND 系原子**不能在 `_declaration.py`（声明提取先于效果分段）发射**，须在效果解析+声明过滤后按同一 combined_text 扫描（新模块 `parser/text_parser/_cond_atoms.py`，`_core.py` 挂载）。
- **已按此落地**：`FIELD_PRESENCE_REQUIREMENT`（§4.3/§4.3.1 场上条件 16 站点，payload kind/scope/quantity/level/summon_type/region_prefixed 分派惩罚公式）。全库 119 命中卡 + 60 随机卡 0 漂移；区域前缀排除在发射端标注（密度型跳过，区域型由 HAND/GY/HAND_GY/PENDULUM 单独发）。

## 4b 批2：_cond_table 余下 COND 扣分项原子化（2026-08-15 会话4）

- **裁决默认延续**：`_cond_table` 余下 12 处原文扫描（GY/除外/全资源/阶段/仪式素材/手卡与LP条件）按忠实原子化落地——`_cond_atoms.py` 同 combined_text 扫描发卡级原子，消费端 dispatch，`refactor_equiv` 零漂移。
- **CARD_CONDITION_CLASS 独立类型名（对抗审查修正）**：原计划复用 `CONDITION_CLASS` 类型名发卡级原子（LP_LOWER_THAN_OPPONENT 新 kind）——但 `CONDITION_CLASS` 已是逐效果元数据原子（ICP timing 折扣，payload 含 penalty），复用会造成同类型名下两套 payload schema + HAND_EMPTY/LP_LOW 同名 kind 碰撞，且 `CONDITION_CLASS ∈ _METADATA_TYPES` 会污染行0 的 iter_effect_groups 视图。改为独立类型名 `CARD_CONDITION_CLASS`（不进 _METADATA_TYPES）。**不动逐效果 classify_condition_class**（给 LP_LOWER_THAN_OPPONENT 加 per-effect kind 会改 ICP timing 折扣 ~0.9825→0.70，不忠实）。**（2026-08-16 用户裁决：逐效果 CONDITION_CLASS 原子整体删除——六档+OTHER=-len/80 长度算分荒谬；CARD_CONDITION_CLASS 保留）**
- **empirical 死分支（全库实证，忠实复刻 0→0）**：`BANISH_STATE_REQUIREMENT` 两 kind 全库 0 命中（"这张卡在除外状态"零 cdesc）；`ALL_RESOURCE` TRIBUTE_ALL_MONSTERS 0 命中；`RITUAL_MATERIAL` NORMAL_ONLY 0 命中（70551291 缺"只"字）；`GY_CONTENT` ANY 与守卫 `GY_CONTENT_MENTION` 0 命中（仅 P2 ARCHETYPE 3 卡存活）。死分支照搬发射+消费，保留未来文本命中时原子可用，不删原文语义。
- **首匹配单发约束**：旧消费端每模式 `re.search` 首匹配单次惩罚；发射端必须每卡每模式最多发 1 原子（PHASE 全库 283 卡中 2 卡文本含两处"准备/结束阶段"——findall 会双计致 +4.0）。`_cond_atoms.py` 模块注释固化此约束。
- **GY 目标守卫**：`_cond_table` TARGETS_HOW 循环的 `continue` 守卫（效果条件/cdesc 含"墓地有卡"则跳过 GY 目标惩罚）由新 per-effect 元数据原子 `GY_CONTENT_MENTION` 承接——`build_metadata_atoms` 内 `' '.join(filter(None,[condition_text, cdesc]))` 与消费端逐字一致，防双计。死路径（全库 0 命中）仍保留原子以完成禁读原文。
- **验证**：4 并行对抗 agent 全 CONFIRM（含发射端/消费端 combined_text 逐字同构实证）；443 候选卡（全模式 cdesc 命中 + 27 workflow 样本）迁移前后 `_calculate_cond_table_penalty` 0 漂移（空 deck + 候选 deck 双套）；`_cond_table` 残留原文扫描仅 L158（不能通常召唤除外特召）与 L186（灵摆区特召）两条，属预期渐进迁移。

## 4b 批3：syn 批原子化（2026-08-15 会话4）

- **FROM_HAND_MENTION（4b-14）**：syn handtrap 角色（`_roles_core` R5）"从手卡" in condition+cost → 新 per-effect 原子。**勿用 `FROM_HAND_ACTIVATION.from_hand_any`**（superset：含 effect+[:50]，实测 997 from_hand_any vs 223 handtrap，GAP=774，误用会虚增 Handtrap 角色）。注册 _METADATA_TYPES 是硬要求（仅 enum 会让原子泄漏进 all_atoms 动作视图被当粒度原子计分）。
- **SELF_REFERENCE +in_cond_or_effect（4b-15）**：`_has_self_constraint_trigger`（`_role_score_fusion` 两调用方）"这张卡" in cond **各自** eff → 新增独立 OR 标志（勿复用 in_cond_effect 拼接——解析器分隔符≥2 字符使跨边界实为 0，但标志承载消费端精确谓词）。消费端 `(meta_value(...) or {}).get('in_cond_or_effect', False)`；保留 alternative_trigger.has_self_constraint 分支（既存死分支，原样保现状）。
- **OPPONENT_TURN_MENTION + get_trigger_probability full 参（4b-16）**：`_ti_matching` OPPONENT_TURN 分支文本读 → 新 per-effect 原子。**必须保留 spell_speed>=2 门控**（丢弃会致 SPEED-1 效果从 OPTIONAL_CONDITIONAL/OPPONENT_COOPERATION 漂到 OPPONENT_TURN，实测 8 组真漂移）：分支读 `meta_value(full,'SPELL_SPEED',1)>=2`（SPELL_SPEED 原子仅 !=1 发射、缺省回退 1，天然等效旧逻辑）。`get_trigger_probability` 加 `full` 参，2 调用方（`_ti:78`/`_cost_ti_score:113`）改 iter_effect_groups_full 传 full，动作原子列表恒等。
- **FUSION_SPELL（4b-17）**：coherence/checks 融合魔法判定 → 卡级声明原子，`_declaration.py` 发射。**必须直切 `card.cdesc[:50]`**（`desc=cdesc+'\n'+cpend` 的 '\n' 移动 [:50] 边界致 8 卡漂移）。保留旧 [:50] 窗口启发式（蒂迈欧之眼/法之圣典等 融合 在 50 后仍不计——忠实复刻旧语义）。仅替换 coherence/checks:40，勿用于 acc/_isd_ed（不同谓词）。

## 4b 批4：isd 批原子化（2026-08-15 会话4）

- **SELF_EQUIP_ABILITY（4b-18）**：`dual_state.union_equip_state_vul` union 装备态检测 → 新 per-effect 原子，正则逐字复刻 `(?:当作装备卡|给.*装备|可以装备)`（过匹配属旧语义保留）；TYPE_UNION 门控留消费端（不随原子）。_METADATA_TYPES 注册硬要求（`_action_only` 按类型成员过滤非 is_meta 标志）。非 UNION 卡也发射（~数百张）无害。
- **COUNTER_ATK_SCALING（4b-19）**：`xyz_change.counter_atk_estimate` 指示物 ATK 检测 → 新 per-effect 原子 `攻击力.*指示物`。与 ATK_GAIN（_group3:158）既有语义重叠（25 效果双命中）为旧行为保留零漂移。消费端清理 effect_heads/re 死 import + 加 meta_value。
- **NORMAL_SUMMON_COST_REDUCTION +waiver_degree（4b-20）**：`conditional_isd` Lv7+ 分支的 '不用解放' 减免程度 → 扩展已有粒度原子 payload（`{'waiver_degree': 'full'/'partial'}`），8 个发射点（_group1 5 + _group3 3）用 `_waiver_degree(text)` 统一计算（全组同 text → 同 degree，meta_value 首匹配安全）。**消费端必须保留 CONDITIONAL_NORMAL_SUMMON_MODIFICATION 触发门 + level 门 + 同组读**（NSM 粒度原子是超集——元素英雄 死灵暗侠有原子无 CONDITIONAL_NSM 头，若按原子存在门控会误入 conditional-ISD 路径）；实测 55/55 CONDITIONAL_NSM 组含 NSM 原子（100% 覆盖）。lv5-6 恒 10.0 忽略 waiver（40160226 机海龙 蛇颈龙 partial 仍 10.0）。冻结 base_value 不改（ICP 求和依赖）。

## 4b 批5：closed=false 需裁决项原子化（2026-08-15 会话4）

- **mat 7 原子（忠实原子化）**：`GY_HATE`（墓地 in eff+cond AND 除外/不能 in eff，双字段拆分保留）；`DRAW_ON_SS_HANDTRAP`（抽+特召 in eff+cond，SS>=2 门控留消费端）；`TARGETS_OPPONENT`（对方/其他卡/另外的 in cond+eff）；`GY_INVOLVED`（墓地 in cond+eff）；`LINK_CONDITIONED_PROTECTION`（payload link_state_immune+link_mention，P1 正则立即相邻勿"修复"——'不会被战斗·效果破坏' 不命中是旧语义）；`CONDITIONAL_PROTECTION`（fragility pat1-4 elif 优先级，pat5 trigger_constraint 留消费端）；`RITUAL_BANISH_ALTERNATIVE`（卡级声明，仪式魔法 cdesc 正则(1) 命中才取 scope，3 回退正则 parser 内逐字复刻）。消费端保留所有语义门控（触发/PASSIVE/去除原子集合/prot_icp_est）。
- **acc 3 新原子 + 消费端**：`FUSION_ENABLER`（per-effect 融合 in eff+cond）；`FUSION_SPELL_PRESENCE`（卡级，全文 cdesc/cname，**勿用 cdesc[:50] 的 FUSION_SPELL**——79 卡融合在 50 后）；`RITUAL_SEARCH_SUPPORT`（卡级宽松正则，忠实保留 GY 回收/目标提及误配）；`ADDITIONAL_NORMAL_SUMMON_GRANT` 消费端 swap（74/74 覆盖实证）。**TRIBUTE_SUBSTITUTE_DOUBLE 消费端延后**（现有原子 _group4 对'作为N只数量的超量素材'也发射=超集，直接 swap 会新计 XYZ 素材卡）。
- **isd 4 新原子 + 死码**：`HAND_DISCARD_EFFECT`/`EVENT_KEYWORD_PRODUCER`/`TUNER_RECRUITER`（卡级，**直切 card.cdesc**——desc=cdesc+'\n'+cpend 会误发灵摆段提及，10266279 实证）；`CONDITIONAL_NSM`（per-effect，**与 FIELD_STATE_CONDITION 合并**——同一 condition_text 块；分支序 场上有+以上→对方场上有→自己场上没有怪兽→else；FIELD_COUNT 的 '对方场上有...2只以上' 走 FIELD_COUNT 非 0.85，18842395 实证）。**SELF_FUSION 死分支删除**（'视为融合召唤' 全库 0 命中 + SS_SELF_FROM_EXTRA_DECK 无发射，FUSION availability 恒 0.0）。
- **syn_obb 3**：`NORMAL_MONSTER_SUPPORT`（新 _support_atoms.py，5 上下文 elif 链，DISCARD_DRAW/OBJECT_ONLY/dedicated 全库 0 命中仍发射）；`TRIBUTE_SUBSTITUTE`（cdesc+cname 三词共现，52 卡跨句误配忠实保留；与 acc TRIBUTE_SUBSTITUTE_DOUBLE 原子**实证不相交**勿合并）；`MENTIONS_CARD_NAME`+cond_effect_text（**原始文本入 payload 例外**——obb 子串目标 deck 依赖不可解析期知；'融合'/'海' 子串误配只有原文能复刻）。
- **延后**：`INHERENT_SUMMON_NAMED_COST`（cost_extractor 对 INHERENT_SUMMON 不发射 COSTS，需先修 cost_extractor）；`COSTS` 除外（_lock_deck:70-80 死分支，INHERENT_SUMMON cost_text 恒空）；`_cond_table:166`（死正则 0 命中）。

## 阶段5 切片1：calculate_effect_icp 管线 meta 字段读 → 原子（2026-08-15 会话4）

- **迁移 7 处 EffectMeta 字段读**（4b 收尾第一刀，零漂移）：`_effect_icp_post` conditional_amplification→CONDITIONAL_AMPLIFICATION、is_negation_immune→NEGATION_IMMUNE、conditional_effect_grant→CONDITIONAL_EFFECT_GRANT、optional_alt_cost→OPTIONAL_ALT_COST、conditional_choice_upgrade→CONDITIONAL_CHOICE_UPGRADE；`_effect_icp_group` conditional_groups→CONDITIONAL_GROUPS；`_effect_icp_core` conditional_groups 门 → CONDITIONAL_GROUPS 原子。`_apply_effect_level_finalizers` 已去 meta 参。
- **meta 参数暂留**：`_calculate_quality`(:72 spell_speed) / `_frequency`(:132 triggered_passive) / `_timing`(:66 timing_word) 仍穿 meta —— 完整移除需级联迁移这些 + `_meta_synergy.parse_meta_effect_grant`(读 meta.effect_text 原文) + 修坏调用点（`_raw.py:17`/`_shared_opt.py:77` 4a 加 full 参后未更新签名、传参错位靠 try/except 兜底）→ 下一会话续。

## 阶段5 切片2：calculate_effect_icp 管线去 meta + meta_synergy 级联 + 坏调用点（2026-08-15 会话5）

- **ICP 管线去 meta 参（81e7a64）**：`calculate_effect_icp` 签名 `(meta, full, atoms, card, deck)` → `(full, atoms, card, deck)`，`meta` 参数整链移除。`_calculate_quality` 的 spell_speed 读 → `meta_value(full,'SPELL_SPEED',1)>=1`（SPELL_SPEED 原子仅 !=1 发射、缺省回退 1，等价旧 `meta.spell_speed>=1`）；`_aggregate_frequency` 的 triggered_passive → `meta_value(full,'TRIGGERED_PASSIVE',False)`（原子仅 True 发射）；`_get_timing_window` 的 timing_word → `meta_value(full,'TIMING_WORD',None)`（缺省 None → `hasattr(None,'name')` False → ''，等价旧）。`get_trigger_condition/get_trigger_decl(meta)` → `(full)` 原子列表读（TRIGGER_<NAME> 原子与 head payload 折叠值恒等）。
- **修坏调用点（81e7a64）**：`_raw.py:17` `get_effect_icp_raw(meta,atoms,card)` 收 full 参；`_shared_opt.py:77` 的 try/except 兜底删除（原调用 `calculate_effect_icp(m,atoms,card,deck)` 传参错位必抛、实际恒走 `sum*0.5` fallback——函数本身死代码，修复无语义影响）；`_shared_resource.apply_shared_resource_penalty`（死代码）同修。**实证：`_shared_opt_adjustment`/`apply_shared_resource_penalty`/`calculate_meta_effect_synergy` 三者均无调用方（死代码），坏调用点修复零漂移。**
- **meta_synergy 级联（823961c）**：`parse_meta_effect_grant` 删 `meta.effect_text` 读（source_text 字段）+ 去 meta 参；`estimate_combat_value_gain(C,X,meta)` 改读 `declaration_payload(C,'META_ATK_AURA_VALUE')` 声明原子（旧从 effect_text 正则 `攻击力.{0,5}(?:上升|下降)(\d+)` 解析，与原子同正则同 cdesc——仅 dead 路径）；`_meta_value.py:55,64,73`/`_cost.py:145`/`_meta_reachability.py:57` 的 `m.spell_speed` 读 → `meta_value(full,'SPELL_SPEED',1)`（`effect_can_be_useful_in_opponent_turn` 收 full，循环改 `iter_effect_groups_full`）。
- **sync_check 6/6 恢复**：§3.2.1 原子枚举补齐 68 原子（Step A+4b 批次遗留文档债）——分三组：17 卡级声明（不入 ICP）+ 24 效果级元数据（is_meta）+ 27 语义原子。330=330。
- **parser.md P22 伪代码字段名**：`has_activation_state_condition` → `effect.activation_state_class`（现行 EffectMeta 字段名）。
- **验证**：refactor_equiv check 零漂移（80卡/36探针/2772调用）；sync_check 6/6。
- **遗留（跨会话）**：全库 ~45 文件 EffectMeta 移除（`m.trigger_condition` 23 处 + `condition_text` 6 + `effect_text` 5）；`_frequency_helpers.py` 5 死函数保留；`_cond_table` L158/L186 原文扫描；TRIBUTE_SUBSTITUTE_DOUBLE 消费端；INHERENT_SUMMON_NAMED_COST（cost_extractor 缺口）。

## 声明行去 EffectMeta 载体（2026-08-16）

- **背景**：`segment_card` 把卡级声明原子合成一个临时 `EffectMeta(id=0, atoms=decl_atoms)`，设 `_trigger_condition=RITUAL_CONDITION` 后经 `_build_trigger_atom` 补一个 `TRIGGER_RITUAL_CONDITION` 原子，再取 `.atoms` 进 `ceffects[0]`。该 EffectMeta 纯为喂 `_build_trigger_atom` 而生（该函数只认 EffectMeta 私有触发槽折叠 TriggerDecl payload），EffectMeta 本身不入存储。
- **实证（全库 grep）**：`ROW_DECLARATION` 消费方仅 `_declaration_access.py`（按声明类型过滤读原始原子）；无任何代码对声明行跑 `iter_effect_groups_full`/`get_trigger_condition`（`main.py`/`audit_parser.py` 只迭代 ROW_MAIN/ROW_PENDULUM）。`TRIGGER_RITUAL_CONDITION` 仅注册于 atom_catalog `_data_d.py:82`，无消费方 = 死原子。
- **裁决（用户拍板）**：声明行不合成 EffectMeta/触发原子，直接平铺声明原子进 `ceffects[0]`（effect_id=0，seq 归一）。`_core.py` 删 `_build_trigger_atom`/`_replace_effect` import；`_head_atom.py` 两 helper 保留（`_freq_decl.py` 仍在用）。
- **验证**：全池 14810 卡 0 崩溃，声明行 0 `TRIGGER_*` 原子，effect_id/seq 归一不变。

## 灰流丽演示审计批次（2026-08-16）

- **ACTIVATION_SOURCE 手卡漏判（4f4cfb7）**：10 条启发式规则漏判自弃手卡为发动代价的手坑（灰流丽"把这张卡从手卡丢弃才能发动"落默认 FIELD）。新增规则10：`把这张卡从手卡|从手卡把这张卡(?!以外的)...丢弃|送去墓地|除外|回到卡组`→HAND。验证：灰流丽/屋敷童/效果遮蒙者 FIELD→HAND。
- **OPPONENT_HAND_DISRUPTION 误判（d40dc33）**：旧 `手卡.*丢弃` 把自弃手卡代价（灰流丽）误判为手牌破坏 threat=1.0。收紧为"对方手卡被丢弃/丢弃对方手卡"语义（`对方.{0,8}手卡.{0,10}(?:丢弃|选)` / `(?:随机)?丢弃.{0,8}对方.{0,8}手卡`）。
- **ON_OTHER_CARD_ACTIVATE 约束窄化（f5e148e）**：旧 elif 只取首个匹配类型且硬编码 OPPONENT_，灰流丽"魔法·陷阱·怪兽的效果发动时"（可无效自己·对方效果）被误判 OPPONENT_MONSTER，触发 syn TI 的 OPPONENT_COOPERATION 折扣。改：复合类型不窄化；单类型仅"对方"主语才 OPPONENT_*。
- **CONDITION_CLASS 删除（用户裁决）**：六档 + OTHER=-len/80 长度算分荒谬，整个逐效果 CONDITION_CLASS 原子删除（含 _apply_cond_timing_discount 消费端）。CARD_CONDITION_CLASS（ACC 卡级）保留。
- **SPELL_TRAP_REMOVAL 废弃（用户裁决）**：后场威胁改按去除原子 scope 精确判断（排除 NEGATE 无效/纯怪兽去除），提及门控废弃，原子孤儿化删除。
- **NEGATE 康/擦拆分（用户裁决）**：NEGATE_EFFECT_ONLY→NEGATE_EFFECT_UNTIL_END（擦·时限）、NEGATE_EFFECT_PERMANENTLY→NEGATE_EFFECT（康·单次，灰流丽型）、新增 NEGATE_EFFECT_WHILE_FIELD（擦·持续）。用户语义：康=效果无效一次；擦=在场时它发动的所有效果无效。

## Q9 手坑角色误判修复（2026-08-16）

- **问题**：Handtrap 角色 R5 用 `FROM_HAND_MENTION`（'从手卡' in cond+cost）作信号，只判"提及从手卡"——场上卡带手卡丢弃代价（新炎狱女郎"从手卡把1只炎属性怪兽送去墓地...才能发动" SS2+去除）被误判手坑。用户："不应该从手卡发动的才是手坑吗？"
- **修复**：R5 改"从手卡发动"精确信号 = `ACTIVATION_SOURCE==HAND`（自弃手卡为代价发动，灰流丽型，规则10 发射）或 `FROM_HAND_ACTIVATION.can_activate_from_hand`（"可以从手卡发动"）。
- **FROM_HAND_MENTION 删除**：仅 R5 一个消费端，孤儿化（semantic_atoms 发射 + _METADATA_TYPES + AtomType 枚举）。
- **验证**：灰流丽/屋敷童/效果遮蒙者仍 Handtrap；新炎狱女郎/召唤僧不再误判。

## 效果语义角色模型 阶段 A/B/C（2026-08-16）

**设计方向（用户提出，未全落地）**：效果 = 文本序语义角色序列 `[频率][条件][时机][代价][选发/必发][入连锁][动作*][派生属性*]`。每个原子对应原文一个语法语义片段，按阅读顺序。用户以增殖的G/小丑与锁鸟演示**嵌套全局效果**（"这个回合中以下效果适用"=ADD_GLOBAL_EFFECT 动作，bullet=被添加的子效果，有完整角色分解）；触发条件表达**三元组**（响应对象卡类型×内容scope×玩家侧）。

- **阶段A（2851205）**：`_role_order.py` 文本序稳定重排 + seq 重标（原元数据/动作两段各自0起→全局文本序）。CHAIN 原子（spell_speed>0=入连锁）。MANDATORY 选发恒发（6 消费端全缺省 False 零漂移）。隔离实验证零漂移。
- **阶段B（213ab20）**：TriggerDecl/EffectMeta 加 response_target_types/content_filters/player_side/condition_exclusions。`_effect_enhance` 对 ON_OTHER_CARD_ACTIVATE 提取三元组；content_filters 从 card.cdesc 恢复被 _filter_psct_notes 剥离的 ●子弹。SYN 触发概率接线：player_side=OPPONENT→0.3（补旧 constraint 漏判"对方把怪兽特殊召唤"类）、content_filters→0.65（RESPONSIVE_CONTENT 新档）。灰流丽 constraint 从 None→完整三元组（SPELL/TRAP/MONSTER×检索/特召/送墓×ANY）。
- **阶段C（7af7b39）**：修 SEARCH 假阳性（"不能从卡组加手"是锁定行为非自身检索，_atoms_ab 加"不能"守卫）。ADD_GLOBAL_EFFECT 语义原子（"这个回合...以下效果适用/不能X"→添加本回合全局效果，payload duration+player_scope 双方>自己>对方）。LOCK 带 THIS_TURN duration。**C2 嵌套 parent 标记延后**（ADD_GLOBAL_EFFECT 标记+子效果同组已表达结构）。
- **坑**：_atoms_ab 守卫必须加第二道 `if _search_re`（单 if 内设 None 不阻止后续体）；player_scope 优先级 双方>自己>对方（增殖的G 不能从子句"对方把怪兽特殊召唤"误判）；_core.py 用户并行四段拆分重构（5aa0104）与阶段A钩子同文件，确认 _region_decl/parser.md/_dataclass_card/_declaration_access 同一单元后一起 commit。

## EFF 从卡组送墓/除外 cost ±1 卡差规则（2026-08-17）

- **用户模型**：EFF 应描述"赚卡差的能力"。从卡组送墓/除外作为 cost 时值多少，取决于卡组里能被作为 cost 的卡中是否有带"在墓地/除外发动"效果的卡——有则 +1，没有则 -1。
- **落地**：
  - parser `cost_extractor/_core.py`：泛用"送去墓地/除外"cost 检测"从卡组"→ 填 `source_location='DECK'`（此前字段从没被赋值，恒 'FIELD'）。
  - parser `cost_extractor/_scope.py`：修"「斩机 圆武」以外的1只「斩机」怪兽"误抓 ARCHETYPE='斩机 圆武'（"以外的"子句卡名被当字段）→ 优先取紧邻目标名词的括号（=斩机），回退旧行为。
  - `scoring/icp/_deck_cost_earn.py`（新）：候选卡 = 卡组中匹配 cost scope 的卡（identity 约束 AND 语义，排除自身同名，跳过 BATTLE_POSITION/CONTROL）；墓地/除外效果判据 = 触发条件族 CONDITIONAL_IGNITION_FROM_{GY,HAND_GY,BANISH}/ON_SENT_TO_GY/ON_BANISHED/ON_DESTROYED 等遗言浮游；`cost_deck_earn_value` → ±1。
  - `_cost.py` `_calculate_cost_penalty(cost, card, deck)`：从卡组类 cost 走 ±1（跳过原 base×modifier 链）；`_sum_cost_card_advantage(card, deck)` 接 deck。
  - `_named_recompute.py`：从卡组类 cost 的 availability 改候选卡判定（无候选→0=死卡，替代原 OR 语义 deck 供给计数）。
- **裁决**：
  - `COST_BANISH_FROM_DECK_NAMED` 的 -3.5（P50-FIX-8"确定性永久损失"）被 ±1 规则覆盖（从卡组除外同样赚卡差——用户明示）。差值约 4.5 分，属设计值反转。
  - "无候选卡→死卡"（availability 0）与"有候选但无墓地效果→-1"分开。
  - 手卡/场上来源 cost 不套规则（手牌内容打分时不可知），维持原负值。
  - 已知简化：径武型"作为素材给同调怪加康"的非墓地价值不在此规则内（只认墓地/除外发动）。
- **验证**：斩机圆武（斩机卡组）cost +1 / EFF 0→1.4；非斩机卡组死卡；纯白板斩机卡组 -1；神眼幻龙（灵摆自送墓 FIELD）回归不变；随机 10 卡无崩溃；sync_check 全过。commit 547f6a7/5509477/629b44f/bbd9157。
