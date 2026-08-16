# 框架文档变更日志（CHANGELOG）

> 本文件由 ygo_card_scoring_framework.md 原 L1-502 迁出（Phase A，2026-08-01）。
> 版本序已按 P 号重排（最大在前）。缺失版本（P27/P35/P44/P59~P92）见各块下方注。

## 2026-08-16 · 效果语义角色模型 阶段A/B/C：文本序重排 + 触发三元组 + 嵌套全局效果

> 用户提出"效果 = 文本序语义角色序列"设计，分三阶段落地（2851205/213ab20/7af7b39）。
>
> - **阶段A**：`_role_order.py` 原子按 0频率→1条件→2时机→3代价→4选发→5入连锁→6动作→7派生 文本序稳定重排，seq 重标为全局文本序位置（原元数据/动作两段各自0起）。CHAIN 原子新增（spell_speed>0=入连锁）。MANDATORY 选发恒发（6 消费端全缺省 False，零漂移）。隔离实验证重排/CHAIN/选发全部零漂移。
> - **阶段B**：触发三元组——TriggerDecl 加 response_target_types/content_filters/player_side/condition_exclusions；ON_OTHER_CARD_ACTIVATE 提取（灰流丽=['SPELL','TRAP','MONSTER']×[检索/特召/送墓]×ANY）；content_filters 从 cdesc 恢复被 PSCT 附注过滤剥离的 ●子弹。SYN 触发概率接线：player_side=OPPONENT→0.3、content_filters→0.65（新 RESPONSIVE_CONTENT 档）。
> - **阶段C**：修 SEARCH 假阳性（"不能从卡组加手"是锁定行为，非自身检索，_atoms_ab 加"不能"守卫）。ADD_GLOBAL_EFFECT 语义原子（"这个回合...以下效果适用/不能X"→添加本回合全局效果）。LOCK 带 THIS_TURN duration。
> - **验证**：每阶段 refactor_equiv（A/B 基线重建吸收有意变更，C 样本零漂移）+ sync_check 6/6。阶段A 隔离实验证明重排/CHAIN/选发零漂移（5 处漂移全来自之前 CONDITION_CLASS 删除/Q9，基线吸收）。
> - **延后**：C2 嵌套 parent 标记；阶段D 消费端接线（CHAIN/ADD_GLOBAL_EFFECT 无高价值消费端，强接有回归风险）；框架文档角色顺序说明见 parser.md。

## 2026-08-16 · 灰流丽演示审计批次：parser 3 修复 + CONDITION_CLASS/SPELL_TRAP_REMOVAL 删除 + NEGATE 康/擦拆分

> 以灰流丽逐原子演示为起点，审计 14 项语义问题，落地 6 处行为变更（commit 4f4cfb7/d40dc33/f5e148e + Q6/Q11/Q13）。
>
> 1. **ACTIVATION_SOURCE 手卡漏判**（`_post_activation.py` 规则10 新增）：自弃手卡为发动代价的手坑（灰流丽"把这张卡从手卡丢弃才能发动"）由默认 FIELD 改为 HAND。验证：灰流丽/屋敷童/效果遮蒙者。
> 2. **OPPONENT_HAND_DISRUPTION 误判**：旧 `手卡.*丢弃` 把自弃手卡代价误判为手牌破坏（threat=1.0）。收紧为"对方手卡被丢弃/丢弃对方手卡"语义（`对方.{0,8}手卡.{0,10}(?:丢弃|选)` / `(?:随机)?丢弃.{0,8}对方.{0,8}手卡`）。
> 3. **ON_OTHER_CARD_ACTIVATE 约束窄化**：旧 elif 只取首个匹配类型且硬编码 OPPONENT_，灰流丽"魔法·陷阱·怪兽的效果发动时"（可无效自己·对方效果）被误判 OPPONENT_MONSTER → 触发 syn TI 的 OPPONENT_COOPERATION 折扣。改：复合类型不窄化；单类型仅"对方"主语才 OPPONENT_*。
> 4. **CONDITION_CLASS 原子整体删除**（用户裁决：六档+OTHER=-len/80 长度算分荒谬）：`_condition_class.py` 删除、`_apply_cond_timing_discount`（COND→timing 折扣）随之移除。CARD_CONDITION_CLASS（ACC 卡级）保留。
> 5. **SPELL_TRAP_REMOVAL 废弃 + mat 后场威胁按 scope**（用户裁决：无效≠去除、提及≠作用于魔陷）：`vul_phaseC2` 改读去除原子 scope（`_removal_atom_hits_spell_trap`），排除 NEGATE 无效/纯怪兽去除（CARD_TYPE:MONSTER）。原子孤儿化删除。
> 6. **NEGATE 康/擦语义拆分**（用户裁决：康=效果无效一次；擦=在场时它发动的所有效果无效）：NEGATE_EFFECT_ONLY→NEGATE_EFFECT_UNTIL_END（擦·时限）、NEGATE_EFFECT_PERMANENTLY→NEGATE_EFFECT（康·单次，灰流丽型）、新增 NEGATE_EFFECT_WHILE_FIELD（擦·持续）。基准值不变（2.5/3.0/3.0）。
> 7. **验证**：灰流丽/效果遮蒙者/屋敷童 逐原子核对；sync_check 6/6（§3.2.1 原子枚举 332→331 同步）；`_removal_atom_hits_spell_trap` 单测（纯怪兽 False / 泛用 True / 魔陷 True）。
> 8. **框架文档同步**：icp.md 原子表（删 CONDITION_CLASS/SPELL_TRAP_REMOVAL、NEGATE 三原子）、NEGATE 正文、decisions.md 裁决记录、mat.md §6.3 后场威胁注记、parser.md 补充19、enum_doc.py SKIP_HEADERS 移除 NEGATE_EFFECT。

## 2026-08-11 · 移除通常怪兽替代ICP路径，dynamic_body_baseline 挪入正常路径统一加

> **删除 §3.4.4 P37"通常怪兽替代ICP计算路径"（`normal_monster_icp_path` + `calculate_icp` 入口早退块）**，`dynamic_body_baseline` 成为所有怪兽的统一身板分量。
>
> 1. **根因**：白板通常怪兽走独立路径 `clamp(baseline + BATTLE_STAT_VALUE, 0, 10)`，正常路径是 `clamp(total × ICP_SCALE_FACTOR, 0, 10)`——两条路径互不一致，且 `TYPE_NORMAL` 带效果文本的卡在边界上既不取 baseline 又被 ×0.6 压缩（§3.4.4 隐性不对称）。
> 2. **删除项**：`_core.py` 早退块、`_body_stats.py` `normal_monster_icp_path`、`__init__.py` 导出；`TYPE_NORMAL` import 清理。
> 3. **新增**：正常路径 `TYPE_MONSTER` 分支叠加 `dynamic_body_baseline(card)`（§3.4.4 等级分档表）。白板怪仅因"无效果文本"自然落到纯身板评估。
> 4. **数值影响**：白板怪分值回落——青眼白龙 8.5→5.1、白骨 3.1→1.9；他妈西 deck_total 32.9→37.8（所有怪兽 +baseline×0.6）。属有意行为变更，refactor_equiv oracle 不适用。

## 2026-08-11 · 移除 "?" ATK/DEF 状态解析链路（P53-ARCH-7/P53-FIX-6）

> **删除 `Card.stat_resolution_path` 字段 + `StatResolution` 结构 + `_detect_stat_resolution_path` parser 扫描 + ICP 消费分支**，`"?"` 攻守不再解析（§9.7·edge-cases 一致化）。
>
> 1. **根因**：P53-ARCH-7 守卫 `card.catk is None` 与数据库 raw=`-2` 的 `"?"` 表示不匹配（框架伪代码假设的 `_normalize_atk` 从未实现），链路对 117 张 `"?"` 卡从未触发，是死代码；且框架自身矛盾三处（icp.md P53-ARCH-7"未知→0分" vs edge-cases §9.7"→1500" vs constants.md §5.1"None→0.0"）。
> 2. **删除项**：字段、`StatResolution` dataclass、`text_parser/_stat_resolution.py`、`_body_stats.py` resolution 分支与 quality 块解析引用、GUI 显示行。
> 3. **现行规则**：`"?"` 攻守不计入 ICP 身板（`lookup_norm` 对负值返回 0.0）。P53-FIX-3 身板替代范式保留（单效果同时含 ATK_BECOME+DEF_BECOME → 身板归零、效果原子计分）。
> 4. **验证**：全 14810 卡 `_calculate_battle_stat_icp` 新旧逻辑 0 mismatch（行为中性，属死代码移除）。

## 2026-08-10 · 移除 Card.requires_normal_summon 概念

> **删除 `Card.requires_normal_summon` 字段 + parser 计算 + 全部打分消费**（§2.4.1.7·§5.4·§7 一致化），通召权占用信号移出打分体系。
>
> 1. **根因**：parser 对每张卡无条件赋值 `requires_normal_summon = not (IGNITION_FROM_HAND or SS_SELF_FROM_HAND or is_pendulum)`，魔陷全部误标 True，`_calc_ns` 通召权冲突项对每张魔陷×怪兽对错误 +1.0，是 deck_total 噪声源。
> 2. **删除项**：字段、parser 计算块、`syn/_ns.py` 通召权冲突项（§5.4 剩自肃/资源冲突）、`syn/_to.py` removal-safety +0.5、`eff/_efficiency.py` 通召权占用 1.0 平加 + implicit_cost 通召分档 + stat_opportunity gate（对通常怪兽无行为变化，gate 冗余）、`card_inspector_gui.py` 显示行。
> 3. **P37 祭品成本改现场推导**（不新增 Card 字段）：判据 = 怪兽 ∧ 非仪式/融合/同调/超量/链接 ∧ Lv5+ ∧ 无自跳效果（IGNITION_FROM_HAND 触发 / SS_SELF_* 原子）。替代原 `requires_normal_summon` gate；灵摆怪兽不再被 P10/P15 一律免除祭品税（Lv5+ 无自跳灵摆将计入）。
> 4. **验证**：单卡级 import/parse/祭品税分支（自跳 0 / 无自跳 Lv8 2.0 / 魔陷 0 / 额外卡组·仪式 0）通过。属行为变更，未跑 refactor_equiv 等价性。

## 2026-08-10 · ActivationSource 冗余清理

> **删除 `Effect.source` 字段 + `ActivationSource` 三个非区域值（`MAIN_TEXT`/`PENDULUM_TEXT`/`SELF_LOCK_EXTRACTED`）+ `_segment_effect_text` 的 `src` 参数**（§2.3·§2.6 一致化）。
>
> 1. **根因**：P57-ARCH-1 为 `Effect.source` 文本区标签设计的三个值，全仓零消费——`source` 字段只有 set（`_core.py`）无任何 read；`MAIN_TEXT`/`PENDULUM_TEXT` 仅作 `_segment_effect_text` 的 `src` 管线模式参数；`SELF_LOCK_EXTRACTED` 连 set 都没有。
> 2. **真实区分已由既有机制承担**：灵摆效果的身份由 `pendulum_effects` 独立列表 + `activation_source=PENDULUM_ZONE`（真实区域值）标记；主文本/灵摆文本由 `segment_effects` 类型分派（`_extract_pendulum_text` 返回元组 + TYPE_PENDULUM/TYPE_NORMAL 位判定）区分。
> 3. **`src` 参数唯一消费点是旧通常怪兽守卫** `src == MAIN_TEXT → return []`；类型分派已将 TYPE_NORMAL 主文本置空，守卫冗余删除，`_segment_effect_text` 不再判类型。
> 4. **`activation_source` 默认值 `MAIN_TEXT` → `None`**（parser.md §2.3 本就声明 `Enum | None`）；未提取时（声明类 Effect）为 None，与旧 MAIN_TEXT 哨兵对全部下游消费端行为一致。
> 5. **等价性验证**：refactor_equiv 80 卡五维 + 36 探针 2772 调用零 drift；隔离测试确认该改动对打分零影响（drift 来自同窗 `_pendulum.py` 灵摆拆分重构，非本清理）。

## Phase B 收尾（2026-08-01）

> **Phase B 全量完成**：以代码为事实源完成框架-代码一致性对齐，全部裁决见 `framework/decisions.md`。
>
> 1. **枚举全量同步**：6 张枚举表对齐代码（sync_check 6/6 归零）；提取逻辑重写（顶层锚点+节边界扫描、SECTION_SKIP）。
> 2. **69 个代码发出原子类型补入 AtomType 枚举**（40+ LOCK_*、BANISH_SELF、LP 变体），§3.2.1 目录 182→251。
> 3. **7 项权威拷贝唯一化裁决**：timing_window（补充2 重生成）、QUALITY（LEVEL_EXACT/LEVEL_RANGE 代码反转已修）、ACC 权重（P39-7）、SYN sigmoid（mid=1.0）、cost 模型（availability 直接乘子）、补充17 vs 20、补充3 vs §8.3。
> 4. **P59~P92 回填**：设计条文入正文（ON_ADDED_TO_HAND/P63 等），实现修复记本 changelog。
> 5. **引用完整性修复**：§5.8→§5.6.1、节号错位修正、外部 OCG 引用去 §、verify 白名单 79→13。
> 6. **已知矛盾裁决**：mat stat_vul 覆盖、P50-FIX-2 重复块、DDA 位置。
> 7. **LP_DAMAGE 分段**：统一到代码 `LP_DAMAGE_THRESHOLDS`（含 ≥5000→1.2 档）。

## P59~P92（Phase B 回填·2026-08-01）

> **回填说明**：P59~P92 是代码层（`scorer/`）补丁号，绝大多数为 parser 实现级修复——使解析行为符合框架既有设计，不新增打分公式。Phase B 按「设计条文写正文、纯实现记 changelog」回填。

**设计条文（已写回正文）**：
- **P59（PLACE 放置方向乘数 `placement_face_down_multiplier`）**：盖放×0.80 / 表侧×1.0 / 未明确×0.90。已存在于 §3.2.1 E3（原标 P32/G3，代码 P59 为同一变更的重标签），无需重复。
- **P60-TI-ALIGN（检索/加入手卡触发对齐）**：(a) `ON_ADDED_TO_HAND` 触发（SEARCH 产出→加入手卡事件，timing=0.35）——§2.4 触发表已补行；(b) `source_probabilities` 非等权来源概率（PLACE_FROM_HAND_DECK_GY 三来源 HAND=0.25/DECK=0.40/GY=0.35）——已存在于 §3.2.1 E3；(c) `destroyed_card_type` 破坏卡类型过滤维度——已存在于 syn.md §5.2。
- **P63-FIX（素材消耗 cost 仅 cost 语境）**：召唤关键词在"才能发动"前才提取素材消耗 cost，之后是效果输出——§2.6 规则 12b 已补。
- **P66-FIX-2（BANISH_SELF 原子）** / **P86-FIX（LOCK_NO_NS_SS_THIS_TURN / LOCK_SS_LINK 原子）**：代码发出字符串原子类型但**不在 AtomType 枚举**中（`_enums_atom.py` 无裸 `BANISH_SELF`/`LOCK_NO_NS_SS_THIS_TURN`/`LOCK_SS_LINK`）——已列为待裁决项，见 decisions.md。

**纯实现修复（仅记一行）**：
- P59-FIX-1：频率前导句正则加「。」防跨句吞噬（水精鳞-深渊象鼻鱼兵 bug）。
- P61-FIX：素材-only 怪兽合成 SUMMON_RULE 效果（防 ANOMALY_NO_EFFECTS_PARSED）+ PASSIVE 素材值正则扩展。
- P62-FIX：触发条件自毁 + 硬币/骰子结果 bullet 不当作独立触发条件。
- P65-FIX：cost_text 无「才能发动」时回退匹配（旧卡文本）。
- P69/P70/P72-FIX：触发主语紧前消歧（"这个效果"/对方主语/宽 ATTRIBUTE 动态匹配）。
- P82-FIX：PASSIVE 限制句排除自身正面特召动作的卡（陷阱怪兽 机械王-B.C.3000）。
- P87-FIX：cost 动词后"才能特殊召唤"为召唤规则，不计 cost。
- P88-FIX：SS 提取跳过仅触发语境 + "可以不送去墓地直接盖放" SET_IN_SLOT。
- P89-FIX："不能特殊召唤"是限制非主动动作。
- P92-FIX：USE_RESTRICTION 子句前有触发模式时降级为修饰语。

## P58

> **最新更新 (P58)**：以「框架-代码一致性审计」驱动的一致性对齐与类型3留白定案——
>
> 本轮为框架-代码一致性审计（110 发现，详见项目 `docs/tasks/framework-code-consistency-audit.md`）的收尾：审计优先级 P0/P1/P2 已在前序补丁落地；本补丁把审计后仍开放的类型 1/2 对齐项全部补齐，并对类型 3 留白/矛盾逐一定案。
>
> **🟢 决策定案（类型3留白/矛盾，均已取得用户同意）**：
> ①**SYN 聚合最终 sigmoid 重标定文档化**（§5.7·P58-1·全局）——§5.7 权威公式为 `5 + TI_norm + TO_norm - NS_norm + role_score×0.3 + trait_synergy×2 + self_link_zone_synergy`，TI/TO 系数为 1.0，直接 clamp[0,10]。代码实现在此基础上附加变更日志已文档化的扩展项（cost_bonus/chain_bonus/combo_bonus/pendulum_scale_bonus/meta_synergy_bonus），并在聚合末尾套用**最终 sigmoid** `10/(1+exp(-0.5×(x-5)))` 作重标定。最终 sigmoid 框架正文无定义，属代码先行——现定案为文档化重标定（保留），同时明确 TI/TO 系数必须为 1.0（代码原 ×2.5 无框架依据，已删）。
> ②**Effect.trigger_condition 向后兼容 fallback 哨兵**（§2.3·P58-2·~500+卡）——框架 §2.3 规定：alt-trigger 效果非空时，`trigger_condition` 取「总窗口最大的子选项的枚举」作向后兼容 fallback。但代码/消费方（ACC 陷阱 ISD +1.0、combo_search allow-list、SYN role/trait 判断等 5 处）依赖 `ON_ANY` 作为「存在 alt-trigger」哨兵。定案：`trigger_condition` 保留 `ON_ANY` 哨兵语义不变；新增字段 `alt_largest_window_enum` 承载框架规定的最大窗口子选项枚举。消费方按哨兵语义继续工作，框架 fallback 值存入新字段。
> ③**ON_CHAIN 连锁窗口公式定案**（§3.3·§2.4·P58-3）——框架 §3.3 概率表「连锁X以上」= `0.7 - 0.1×(X-2)`（链2=0.7/链3=0.6/链4=0.5），与 §2.4 枚举表的 `1/(X+2)`（链2≈0.25）矛盾。定案：**§3.3 为权威**（专表，数值高），采用 `0.7 - 0.1×(X-2)` 并 clamp ≥0.05；§2.4 的 `1/(X+2)` 行作废。
> ④**§5.2「发动了效果/卡」表行标注为框架留白**（§5.2·P58-4）——表行 `发动了效果/卡 | ON_ACTIVATION, ON_OTHER_CARD_ACTIVATE` 是孤儿行：框架原子目录无任何「发动效果」产出型原子（NEGATE_* 是响应而非产出），事件全集亦无这两个事件。定案：维持现状不改代码（NEGATE 系列映射 [] 的注释正确），该行标注留白待补。
> ⑤**Legacy 回退解析器逐句分类文档化**（§2.7·P58-5·~500+卡）——框架 §2.7 规定首段-only cost 判定；代码实现扩展为全句扫描 + 4 个守卫（对手支付LP、攻击宣言、`才能特殊召唤`、COST_SELF_LP_HALF 非首句）。定案：保留代码行为（守卫解决真实旧卡文本，比首段-only 更准），逐句分类作为 §2.7 的扩展规则文档化。
> ⑥**IGNITION VUL 整分替换不落地（P1-5 一致性）**（§6.3·P58-6）——框架 P48「all-ignition 怪兽最终 VUL = gy_vul ≈ 1.3」与 P1-5 决策（VUL 保持 5.0 基底多阶段离散架构）冲突。定案：维持离散架构，`×0.20` 去除折扣（`vul_phaseD.py` 离散桶）为已对齐部分，整分替换不落地。
>
> **🟢 一致性对齐确认（类型1/2 已按框架修）**：
> ⑦**COST_DISCARD_WITH_* 五子类型接线**（§3.2.2）——枚举已有（`_enums_cost.py`），补惩罚表（SPECIFIC -3.0 / WITH_ATTRIBUTE -2.8 / WITH_RACE -2.8 / WITH_ARCHETYPE -2.9 / WITH_TYPE -2.7）+ 提取器丢弃分支限定符探测（「」卡名/属性/种族/字段/怪兽·魔法·陷阱词）。
> ⑧**PASSIVE 上下文不提取 NEGATE**（§补充19）——`_extract_negate` 加 `trigger_condition` 参数，PASSIVE/PASSIVE_SUBSTITUTE/PENDULUM_SCALE_PASSIVE 早退。
> ⑨**ON_DESTROYED_BY_OPPONENT 合并键 0.30 + OR 复合 0.513**（§2.4.0.3）——补合并键；文本同时列战斗+效果破坏路径时按 OR 复合 `1-(1-0.35)×(1-0.25)=0.513`。
> ⑩**「那之后」无「可以」拆分 + ×0.85**（§2.6 规则5b/c）——无「可以」的「那之后」后段同样拆分并赋 sequential_dependency_discount=0.85（前后段均必发）。
> ⑪**通常怪兽风味文本跳过 → 无条件 `return []`**（§2.6）——`monster_type==NORMAL` 且 `MONSTER_TEXT` 直接跳过 Effect 生成，不再关键词预扫描（原预扫描的 UNKNOWN Effect 无消费端，已废弃）。
> ⑫**ISD 等级档对齐 + Lv7+ 检索密度**（§4.1.1）——Lv1-4=10.0 / Lv5-6=7.0 / Lv7-9=4.0 / Lv10+=3.0；Lv7+ 自跳卡用 `min(10.0, 4.0 + 6.0×密度×3)` 检索密度公式。
> ⑬**XYZ_CHANGE 路径接入额外卡组 ISD_ED**（§4.1.2）——`ISD_ED = max(material_availability×10, ISD_XYZ_CHANGE=9.5)`。
> ⑭**COND 除外状态 -1.5 + 场上条件五档**（§4.3/4.3.1）——补「这张卡在除外状态…才能发动」表行；种族/属性/字段/XYZ·同调·融合/等级五档，按 D 密度 relief 减扣。
> ⑮**VUL 三项对齐**（§6.3）——高身板只计 DEFENSIVE_BURDEN（删 `vul_phaseA` 无依据正项）；GY 脆弱性通用路径系数 ×2.0（≈1.3）；co_link ×1.5（上限 0.84）。
> ⑯**retention 类型安全 + AlternativeTrigger 逐子选项 spell_speed**（§7·§2.4.3）——`constraint_type`/`TimingWord` 正确比较；各子选项独立判定 SS，Quick Effect 关键词→SS2。
>
> **补丁号对齐说明**：代码引用 P58~P92（P58 约束类型、P59 PLACE 方向乘数、P60-TI-ALIGN 触发对齐、P61~P92 等）超前于本框架形式化 changelog（至 P57）。自本补丁起框架与代码补丁号衔接；P59~P92 的具体超前实现另行同步，本补丁聚焦审计收尾定案。
>

## P57

> **最新更新 (P57)**：以「雾动机龙·腕龙」全维度覆盖分析驱动的全面架构修复——
>
> **🔴 架构级修复 (4项)**：
> ①**灵摆效果文本解析管线（Pendulum Effect Text Pipeline）建立**（§2.6·P57-ARCH-1·~300+卡）——`segment_effects()`当前仅处理`card.effect_text`，完全未读取`card.pendulum_effect`。这是所有灵摆怪兽灵摆效果在解析管线中不可见的根因。新增独立解析分支：(a) `segment_effects()`增加对`card.pendulum_effect`的独立调用，与怪兽效果使用相同的分段/原子提取/scope解析管道，但输出Effect标记`activation_source=PENDULUM_ZONE`；(b) 频率限制与怪兽效果独立存储（P49-FIX-4的summon_frequency_restriction概念在此扩展——PendulumFrequencyRestriction独立于MonsterFrequencyRestriction和SummonFrequencyRestriction，三套体系树状分离）；(c) 灵摆效果的spell_speed推演遵循"魔法卡效果"规则（见P57-FIX-8），而非怪兽效果规则——灵摆区发动的灵摆效果是OCG规则书明确定义的魔法卡效果（完全规则书§5.3.2），响应型灵摆效果天然spell_speed=2；(d) 灵摆效果的ISD评估使用PENDULUM_PLACEMENT路径（§4.1.1·ISD=9.5），VUL评估中灵摆区卡片的脆弱性与怪兽区不同——灵摆区卡片可被S/T去除（宇宙旋风、摇晃的目光等）但不受怪兽战斗/效果影响→VUL_pendulum_zone独立于VUL_monster_zone。Card对象新增`pendulum_effects: List[Effect]`字段，Effect.source字段扩展枚举值`MONSTER_TEXT`/`PENDULUM_TEXT`/`SELF_LOCK_EXTRACTED`。此修复对所有~300+灵摆怪兽可见——灵摆效果的价值（如Dinmist腕龙的取对象反制保护）首次进入ICP/SYN/VUL各维度评估管线
> ②**观察者型触发条件（Observer-Type Trigger Conditions）建立**（§2.4·§2.3.1·§6.1·P57-ARCH-2·~50+卡）——框架当前的触发条件体系将卡片分为两类：(a)受害者角色——事件发生在卡片自身（ON_TARGETED=被取对象、ON_DESTROYED=被破坏等）；(b)响应者角色——响应对方的操作（ON_OTHER_CARD_ACTIVATE）。但缺少**观察者角色**——卡片在场上/手卡/墓地/灵摆区主动监视特定范围内的事件，当事件满足scope条件时触发。腕龙灵摆效果"可以把以这张卡以外的自己场上的「雾动机龙」卡为对象发动的效果无效"是典型观察者：(1)监视"任何卡的效果发动"事件；(2)检查"该效果是否以自己场上「雾动机龙」卡为对象"；(3)触发反制。新增触发条件枚举族`ON_EFFECT_TARGETING`：(a) `ON_EFFECT_TARGETING_ARCHETYPE`——任何效果以己方场上/墓地/除外区的字段卡为对象时触发，从文本提取scope约束（"以这张卡以外的自己场上的「XX」卡为对象"→scope=ARCHETYPE(XX)+SELF_FIELD+SELF_EXCLUDED）；(b) `ON_EFFECT_TARGETING_EXACT_NAME`——同上但指名特定卡名；(c) `ON_EFFECT_TARGETING_CARD_TYPE`——以特定卡片类型为对象的任意效果触发；(d) `ON_ANY_EFFECT_TARGETING`——最宽泛形式（未指定被保护对象的scope，如"以怪兽为对象的效果发动时"），quality×0.15（几乎任何卡组都可能触发）。与ON_TARGETED的本质区别表：
> ```
> | 维度 | ON_TARGETED（现有·受害者） | ON_EFFECT_TARGETING_ARCHETYPE（新增·观察者） |
> |------|--------------------------|---------------------------------------------|
> | 卡片角色 | 被动受害者 | 主动保护者（观察者） |
> | 触发主语 | "这张卡"（C自身） | 任意效果/卡（不定主语） |
> | spell_speed | 通常=1（被取对象是被动的） | SS2（响应型反制，因灵摆效果是魔法卡效果） |
> | scope条件 | 不适用（触发源=自身） | 需scope条件界定被保护卡范围→quality×0.35~0.55 |
> | timing_window | P(对方使用取对象效果)×P(取C为对象) | P(任意效果发动)×P(该效果取对象)×P(目标在scope内) |
> | 对手回合可用 | 否（SS1怪兽效果通常不能） | 是（SS2可连锁对方效果） |
> | DB维度贡献 | 低（被动→无阻抗价值） | 中高（主动反制→有阻抗价值，opponent_turn_surprise×1.10） |
> ```
> spell_speed推演：当trigger_condition∈ON_EFFECT_TARGETING族→自动spell_speed=2（观察者响应其他效果发动→本质是counter型效果→无论卡片类型如何，在OCG中均为SS2）。怪兽效果的ON_EFFECT_TARGETING在OCG中即诱发即时效果（Quick Effect），spell_speed=2不依赖"对方回合也能发动"声明——OCG规则中"以...为对象的效果发动时才能发动"隐含了SS2语义。此扩展同时修正TriggerSubjectClassifier（P56-ARCH-2）对"以...为对象发动的效果"主语的识别——该文本模式无显式主语，但事件触发源可来自双方→trigger_subject=SELF_OR_OPPONENT。DB维度is_responsive_removal正则扩展覆盖`以.{0,20}为对象.{0,10}发动`模式。影响范围~50+张使用取对象事件观察模式的卡片（含反击陷阱、手坑变体、灵摆保护效果）
> ③**场上统计比较条件（FIELD_STAT_COMPARISON）TriggerConstraint正式建立**（§2.4·§3.4.1·P57-ARCH-3·~40+卡）——框架现有的ScopeCondition和TriggerConstraint类型覆盖了静态属性过滤（RACE/ATTRIBUTE/LEVEL_EXACT/ATK_RANGE）和空间位置（LINKED_ZONE/SAME_COLUMN），但缺少场上跨卡比较型条件——这些条件不是对单张卡"是否满足某属性"的判定，而是需要遍历场上所有怪兽并做排序/极值计算的动态条件。腕龙怪兽效果条件"场上的攻击力最高的怪兽在对方场上存在的场合"即为此类。新增TriggerConstraint类型`FIELD_STAT_COMPARISON`，结构：
> ```
> {
>     comparison_metric: ATK / DEF / LEVEL / RANK / LINK_RATING
>     comparison_mode: HIGHEST / LOWEST
>     comparison_scope: ALL_MONSTERS / OPPONENT_MONSTERS / SELF_MONSTERS
>     target_condition: "在对方场上存在" / "在自己场上存在" / "不存在"
>     P_condition_met: ∈[0,1] 由L2_ENV_ESTIMATED估算
>     data_source_layer: L2_ENV_ESTIMATED（标记为ENV_ESTIMATED）
> }
> ```
> P(condition_met)估算涉及四个环境因素：(a)双方场上怪兽数量的期望（先攻T1 vs 后攻T2的典型场面）；(b)对方怪兽攻击力的期望分布（下级≈1600~2000，上级≈2500~3000，额外≈2200~3500）；(c)己方怪兽攻击力的期望分布；(d)平手概率（双方最高ATK相等→条件仍满足，因为"对方场上存在一只属于最高ATK档的怪兽"）。默认P默认值=0.55（中位保守估计——在"通常双方都有怪兽且对方可能有上级"的典型中盘场景下约55%概率满足）。公式：`P = P(opponent_has_monsters) × P(opponent_monster_is_highest_or_tied | opponent_has_monsters)`。后者可通过环境ATK分布的max stat函数近似。常见文本模式及映射：
> - `场上的攻击力最高的怪兽在对方场上存在的场合` → comparison_metric=ATK, comparison_mode=HIGHEST, comparison_scope=ALL_MONSTERS, target_condition=ON_OPPONENT_FIELD
> - `场上的攻击力最高的怪兽在自己场上存在的场合` → 同上但target_condition=ON_SELF_FIELD
> - `对方场上的攻击力最低的怪兽` → comparison_metric=ATK, comparison_mode=LOWEST, comparison_scope=OPPONENT_MONSTERS, target_condition=NONE（作为scope而非条件）
> - `自己场上的守备力最高的怪兽` → comparison_metric=DEF, comparison_mode=HIGHEST, comparison_scope=SELF_MONSTERS
> 此条件类型提取优先级：在_trigger_constraint()中，FIELD_STAT_COMPARISON检测在通用FIELD_CONDITION之前进行（避免被FIELD_CONDITION的"存在的场合"泛化捕获）。正则：`(?:场上|自己场上|对方场上).{0,10}(?:攻击力|守备力|等级|阶级|连接标记).{0,5}(?:最高|最低|最大|最小).{0,20}(?:怪兽|的怪兽)`。影响范围~40+卡（"攻击力最高的"、"守备力最低的"、"等级最高的"等比较型条件卡）
> ④**灵摆资源闭环检测增强（Pendulum Resource Closed-Loop Extension）**（§5.9·P57-ARCH-4·~200+卡）——P54-ARCH-2的closed_loop_detector在因果图构建时搜索怪兽→怪兽的TI/TO因果链（effect事件→trigger条件匹配），P56-FIX-3将其扩展至怪兽→魔法卡/陷阱卡。但灵摆怪兽拥有独特的跨区域资源路径——"从场上破坏/送墓→不去墓地而去额外卡组（表侧表示）→通过灵摆召唤返回场上→再次设置到灵摆区域"，这是一个不属于GY→FIELD路径的独立资源闭环。闭环检测器新增：(a)Extra Deck作为因果图的合法资源节点（与GY/FIELD/HAND/BANISH并列）；(b)pendulum_destruct_event→EXTRA_DECK边——灵摆怪兽从场上被破坏/送墓时产生DESTROYED_TO_EXTRA_DECK事件（区别于普通怪兽的DESTROYED_TO_GY）；(c)PENDULUM_SUMMON→FIELD边——灵摆召唤将额外卡组的灵摆怪兽送回场上；(d)PENDULUM_PLACEMENT→PENDULUM_ZONE边——灵摆怪兽从手卡/额外卡组被放置到灵摆区域作为刻度。环类型扩展：loop_edge新增TI_MONSTER→EXTRA_DECK、TI_EXTRA_DECK→MONSTER（灵摆召唤）、TI_MONSTER→PENDULUM_ZONE（设置刻度）、TI_PENDULUM_ZONE→EXTRA_DECK（自毁后去额外）。对于Dinmist腕龙：(1)怪兽效果从手卡特召→进入怪兽区；(2)被设置到灵摆区作为刻度；(3)灵摆效果保护队友→自毁；(4)自毁后表侧表示进入额外卡组（非墓地）；(5)通过另一张Dinmist灵摆刻度→灵摆召唤→从额外卡组返回怪兽区。环长=2卡（腕龙+另一Dinmist灵摆卡），cross_zone_loop_bonus=环路价值×0.20（跨区域环路的涌现价值高于同区域环路——区跨从怪兽区经过灵摆区、额外卡组再回怪兽区，路径更长但资源复用性更强）。pendulum_loop_stability评估：(a)另一刻度的可用性（D中灵摆卡密度）；(b)对手去除灵摆刻度的威胁；(c)EX区的可用性（仅1个EX怪兽区+额外怪兽区的链接怪兽可解锁更多）。此增强使~200+灵摆怪兽的体系内循环价值首次被正确建模
>
> **🟡 建模级修复 (7项)**：
> ⑤**SELF_IN_PENDULUM_ZONE位置约束与灵摆效果spell_speed规则**（§2.4.2·§2.3.1·P57-FIX-1·~50+卡）——两种紧密关联的灵摆基础设施修复合并：(a)新增SELF_IN_PENDULUM_ZONE TriggerConstraint——对称于P48-INFRA-2的SELF_IN_MONSTER_ZONE。检测正则`在灵摆(?:卡)?区域存在`→返回SELF_IN_PENDULUM_ZONE。此约束影响timing_window_multiplier（只有当卡在灵摆区时才能使用灵摆效果→有效窗口=卡在灵摆区的时长占比，默认0.60~0.75——PENDULUM_PLACEMENT ISD很高但灵摆卡也可能在怪兽区）、ISD（灵摆效果需要先通过PENDULUM_PLACEMENT将卡设置到灵摆区→ISD=9.5×timing_window折扣）、VUL（灵摆区卡片脆弱性vs怪兽区卡片脆弱性不同）；(b)灵摆效果spell_speed推演规则显式化——OCG规则书§5.3.2：灵摆区域的灵摆怪兽视为魔法卡，灵摆效果文本记载的是在灵摆区域适用的魔法卡的效果。spell_speed推演：(i)若灵摆效果的trigger_condition∈{PASSIVE, PASSIVE_META_GRANT}→非连锁效果，spell_speed=0，不参与chain；(ii)若灵摆效果为响应型（trigger_condition∈ON_EFFECT_TARGETING族、ON_OTHER_CARD_ACTIVATE等）→spell_speed=2（作为魔法卡的效果，可连锁其他效果发动，效仿速攻魔法的速度）；(iii)若灵摆效果为IGNITION型（在灵摆区的"自己的主要阶段才能发动"）→spell_speed=1（效仿通常魔法卡的速度）。此规则独立于怪兽的spell_speed推演（§2.3.1中的怪兽效果SS2判定依赖"对方"关键词→对灵摆效果不适用，因为灵摆效果的速度来自其"魔法卡效果"的身份而非文本关键词）。实现：在_spell_speed()中增加activation_source检查——若activation_source==PENDULUM_ZONE→使用灵摆专属spell_speed规则
> ⑥**效果副作用自毁（Post-Success Self-Destruct）建模**（§3.2.1·§3.4.1·P57-FIX-2·~30+卡）——框架将"自毁"建模在三个位置：(a)COST_DESTROY_SELF——作为cost的主动自毁（§3.2.2）；(b)PASSIVE_CONDITIONAL_SELF_DESTROY——状态条件不满足时的规则自毁（P50-ARCH-1如"没有场地魔法→破坏"）；(c)self_destruct_design_cost——ON_SUMMON时的设计性自毁（§3.4.1）。但缺失"效果成功结算后作为制衡机制的自毁"——"那之后，这张卡破坏"。这不是cost（发动前支付的），不是状态条件自毁（不满足条件→自毁），而是在效果成功结算后作为副作用发生的自毁。此模式在Dinmist系列中是系统性设计——全部Dinmist灵摆怪兽的灵摆效果都是"保护队友+自毁"。建模方案：(a)新增Atom类型`SELF_DESTRUCT_AS_CONSEQUENCE`（AA子类型），base_value=-1.5（失去场上存在+灵摆刻度的综合负面），标记`self_destruct_consequence=True`；(b)与主动DESTROY原子的区分——"那之后，这张卡破坏"不提取为DESTROY原子（不会产生"可主动破坏他者"的误判），而是提取为SELF_DESTRUCT_AS_CONSEQUENCE；(c)对于灵摆怪兽——自毁后表侧表示加入额外卡组→可被灵摆召唤回收→penalty乘以pendulum_recycle_discount=0.55（灵摆怪兽牺牲自身≈暂时移除而非永久损失，约45%价值可回收）；(d)对于非灵摆怪兽——base_value=-2.5（永久损失场上存在+墓地资源位置），无回收机制。提取检测：在_atom_extraction中，对effect_text（非cost_text）匹配`那之后，这张卡破坏`/`那之后，那些怪兽破坏`/`发动后这张卡破坏`模式→若匹配且主语为C自身→标记为SELF_DESTRUCT_AS_CONSEQUENCE而非通用DESTROY；(e)战术弹性建模——若C自身其他效果可再利用自毁后的状态（如墓地效果、除外区触发等），penalty×0.75（designed_synergy_discount，效仿P50-FIX-11的设计性负面折扣但方向相反——自毁创造资源转移机会）。此修复同时反向修改P50-FIX-1中NEGATIVE_AURA对"那之后自毁"的处理——原NEGATIVE_AURA将负面效果归入光环型负面，但在"保护队友后自毁"场景中自毁是主动利他行为的平衡性代价而非纯负面，应用pendulum_recycle_discount后净负面价值约为-0.8~-1.2（而非-1.5~-2.5），更准确地反映了Dinmist设计意图
> ⑦**META_COUNTER_PROTECTION元效果类型**（§2.3.2·§3.2.1·P57-FIX-3·~40+卡）——P54-ARCH-1的元效果子系统覆盖四种类型：META_SPELL_SPEED_UPGRADE（升级友方效果速度）、META_ACTIVATION_TIMING_EXPAND（扩展时间窗口）、META_PROTECTION_GRANT（赋予抗性/免疫）、META_ATK_DEF_AURA（光环ATK/DEF）。新增第五种类型`META_COUNTER_PROTECTION`——通过反制/无效来主动保护队友。与META_PROTECTION_GRANT的区别：(a)META_PROTECTION_GRANT是被动保护（"不会被效果破坏"——被保护卡始终免疫特定威胁）；(b)META_COUNTER_PROTECTION是主动反制（"以队友为对象的效果发动时可以无效"——在威胁发生时介入）。价值计算公式：`META_COUNTER_PROTECTION_VALUE = Σ(被scope覆盖的D中卡i的被取对象时预期价值损失 × counter_success_rate × reachability_i / D_size)`。counter_success_rate≈0.85（大多数反制效果可成功无效取对象效果，除非对方有ANTI_CHAIN免疫）。reachability_i=P(腕龙在灵摆区且未使用过效果时，D中卡i被取对象)。base_value=1.8~3.5（取决于scope宽度和保护强度——字段级保护base=1.8，全种族保护base=3.5）。与META_PROTECTION_GRANT的base_value差异：counter保护是"一次性消耗"（发动后腕龙自毁→保护消失），而grant保护是"持续适用"（只要卡在场上就一直有效）。因此counter保护的base_value低于grant（1.8~3.5 vs 1.5~3.5但grant可以持续）但counter保护的reachability更高（可在关键时刻精确介入而被保护卡不需要持续满足grant条件）。示例：腕龙在Dinmist卡组中保护~8张其他Dinmist怪兽→META_COUNTER_PROTECTION_VALUE≈8×0.35×0.85/20≈0.119→归一化后约1.2分→纳入腕龙ICP合计中
> ⑧**R22 SelfSacrificingProtector角色类型**（§5.5·P57-FIX-4·~30+卡）——新增角色"自毁型保护者"(Self-Sacrificing Protector)。定义：以自身离场（自毁/解放/回手/除外）为代价，保护或增益体系内其他卡的卡片。角色判定条件：(1)C的效果产出PROTECT/NEGATE/NEGATE_AND_DESTROY或META_COUNTER_PROTECTION原子，且scope含D中其他卡（非SELF_ONLY）；(2)C的同一效果或自动后果导致C自身离场（含SELF_DESTRUCT_AS_CONSEQUENCE、COST_DESTROY_SELF、COST_TRIBUTE_SELF）；(3)离场是保护效果的代价或后果而非独立目的。与R21 SacrificeOutlet（牺牲他者）和R20 GenericMaterialFodder（被动素材）的关键区别：SelfSacrificingProtector主动牺牲**自身**来保护**他者**（自我牺牲利他型），SacrificeOutlet牺牲**他者**来触发体系连锁（主动利用牺牲型），GenericMaterialFodder是**被动**被用作素材/祭品/费用的卡片。角色对SYN评分的贡献：(a)在D中作为SelfSacrificingProtector的卡获得synergy_role_protector_bonus=Σ(被保护卡i的VUL威胁值×保护成功率)×0.15——反映保护者降低体系脆弱性的系统价值；(b)对于灵摆SelfSacrificingProtector（如Dinmist腕龙）→额外pendulum_recycle_bonus=+0.2（自毁后进入额外卡组→可被灵摆召唤回收→保护者可复用）；(c)若D中无字段队友（如腕龙放入非Dinmist卡组）→被保护卡数为0→protector_bonus=0→R22退化为R0 Generic。角色自动检测：在角色分类阶段，扫描C的全部Effect后，若存在ON_EFFECT_TARGETING族触发+SELF_DESTRUCT_AS_CONSEQUENCE原子→自动标记R22。与R2 Protector（"不会被战斗·效果破坏"等自身免疫型保护）的关系：R2是自身防御型保护（"自己保护自己"），R22是牺牲型保护（"自己牺牲来保护他人"）——两个角色可共存（如腕龙同时有自身保护效果和牺牲型保护效果时同时标记R2和R22）
> ⑨**MAT维度灵摆体系对局特性建模**（§6·P57-FIX-5·~100+卡）——MAT维度当前根据卡片类型的通用对局特性评估，但灵摆卡有独特的对局面相：(a)灵摆区卡片脆弱性——灵摆区的灵摆卡不受怪兽战斗/效果影响，但可被魔法/陷阱去除（宇宙旋风、摇晃的目光、双龙卷等）。在MAT中，对手去除密度计算时将灵摆区卡片与怪兽区卡片分离→P(灵摆区卡片被去除) = opponent_S/T_removal_density × target_type_factor（S/T去除类=0.7，通用去除类=0.3）；(b)灵摆怪兽离场去额外卡组——当灵摆怪兽从场上离开时，不去墓地而去额外卡组（表侧表示）。此特性创造独特的对局面：灵摆怪兽对墓地除外/墓地封印（"墓穴的指名者"、"王家长眠之谷"等）完全免疫，但额外卡组是灵摆资源池→对手若使用"额外卡组破坏"策略（极少见但存在，如"额外之扉"）则影响被放大；(c)灵摆召唤的场面爆发——灵摆召唤可一次性铺场多只怪兽→对手若持有"增殖的G"，单次灵摆召唤可让对手抽3~5张→在MAT中对手有"增殖的G"或其他召唤响应型手坑时，灵摆卡的opponent_counter_threat额外增加+1.5~2.0（比普通特召卡组的+1.0更高）；(d)灵摆刻度被去除的连环影响——若一枚灵摆刻度被去除，整个灵摆召唤体系暂时瘫痪（需重新设置另一枚刻度）→对手若S/T去除密度高，灵摆刻度的expected_survival_duration缩短→所有灵摆卡的timing_window乘以刻度存活折扣。MAT新增pendulum_matchup_factor（∈[0.8~1.2]）作为灵摆卡对局相性的独立修正系数，由上述四个子因素综合计算
> ⑩**PER_ZONE_ENTRY_ONE_TIME_USE频率类型与灵摆刻度评分归属澄清**（§2.5·§3.4·§5·P57-FIX-6·~80+卡）——这是一个合并修复，解决两个独立的灵摆相关建模缺口：(a)新增频率限制枚举`PER_ZONE_ENTRY_ONE_TIME_USE`——"只在这张卡在灵摆区域存在才有1次" / "只在魔法与陷阱区域存在才有1次"等文本模式。语义：卡每次进入特定区域后仅能使用1次该区域的效果（离开后再次进入→可再次使用）。frequency_multiplier=×1.25（介于ONE_TIME_USE×1.0和SOFT_OPT×1.5之间，反映"可复用但前提是离场再入场"的中间状态）。与现有枚举的精确区分：ONE_TIME_USE=永远1次/每张copy；SOFT_OPT=每回合1次（无位置约束）；PER_ZONE_ENTRY_ONE_TIME_USE=每次进入区域后可1次（离开重入可刷新）。检测正则：`只在?这张卡在(灵摆|魔法与陷阱)区域存在才有\d次`→对"1次"提取为PER_ZONE_ENTRY_ONE_TIME_USE，对"N次"（N>1）→序列化(N)映射为紧凑型频率上限。当灵摆卡离开灵摆区（被破坏、回手、除外等）再通过PENDULUM_PLACEMENT重新设置→PER_ZONE_ENTRY_ONE_TIME_USE重置→频率乘数理论上可突破×1.25→但由于"离场再入场"需要额外的卡/操作成本，实际期望使用次数仍受限于D中灵摆卡的可用性和对手干扰概率，×1.25反映了期望使用次数的中位估计。(b)pendulum_scale_score的维度归属澄清——原文档§3.4（ICP维度）中提及pendulum_scale_score=(scale/13)×2.0+一致性bonus+极端性bonus。此值应从ICP迁移至SYN维度（或至少以SYN为主导交叉计算）。理由：灵摆刻度的价值是系统性/环境性的——单张刻度6的灵摆卡在等级4~5为主的Dinmist卡组中的价值高（恰好覆盖卡组等级分布），在等级分布差异大的卡组中价值低。独立于D评估刻度值毫无意义。修正方案：ICP中保留pendulum_scale_base_value=1.0（灵摆怪兽拥有刻度这一"能力标签"的固定贡献——相当于额外的一种出场方式），SYN中计算pendulum_scale_synergy_syn=f(scale, D中灵摆怪兽的等级分布, D中其他灵摆刻度的范围)→价值∈[0, 2.5]。对于Dinmist腕龙（刻度6）：D中Dinmist怪兽等级分布为4~5→刻度6覆盖全部→pendulum_scale_synergy_syn≈2.0（高协同）。若D为等级8为主的青眼卡组→刻度6无法覆盖→≈0。此修正遵循P56-ARCH-4的L1_D_COMPUTABLE标记（通过扫描D计算）
> ⑪**灵摆效果ISD两阶段出场评估**（§4.1.1·P57-FIX-7·~40+卡）——灵摆卡具有双重ISD路径：(1)通常召唤ISD（怪兽区）；(2)PENDULUM_PLACEMENT ISD（灵摆区）。两者取max得到卡的"出场"评分。但灵摆效果的可用性还需要隐式条件——卡必须在灵摆区才能使用灵摆效果（由SELF_IN_PENDULUM_ZONE约束）。这创造了一个两阶段ISD模型：(a)stage1——卡被放置到灵摆区（ISD=9.5×其他修正因子→极高）；(b)stage2——卡在灵摆区期间灵摆效果的可用性（window=timing_window_multiplier×PER_ZONE_ENTRY_ONE_TIME_USE的频率限制×灵摆区卡片的存活期望）。对于腕龙灵摆效果ISD_effective=ISD_stage1×P(effect_available | placed_in_pendulum_zone)。P(effect_available)≈0.75（对手S/T去除密度×灵摆区卡片存活期望）+0.60（PER_ZONE_ENTRY_ONE_TIME_USE的window）×max条件。此两阶段模型与P49-FIX-3的ACC两阶段出场路径（GY/BANISH来源→需先送墓）平行但方向相反——GY/BANISH来源是"上场→进墓→触发"的双阶段下沉路径，灵摆效果是"上场→设置刻度→灵摆效果可用"的双阶段功能性激活路径。两者共享ISD_two_stage框架但stage定义不同
>
> **🟢 精细化修复 (2项)**：
> ⑫**P57版本枚举值快速索引与导航锚点更新**——新增所有P57相关枚举值、函数、维度的索引条目，含PENDULUM_ZONE activation_source、ON_EFFECT_TARGETING族触发条件、FIELD_STAT_COMPARISON TriggerConstraint、pendulum_resource_loop、SELF_IN_PENDULUM_ZONE位置约束、pendulum_spell_speed_rule、SELF_DESTRUCT_AS_CONSEQUENCE原子类型、META_COUNTER_PROTECTION、R22 SelfSacrificingProtector、pendulum_matchup_factor、PER_ZONE_ENTRY_ONE_TIME_USE频率、pendulum_scale_synergy归属、pendulum_ISD_two_stage等
> ⑬**§2.3.1 spell_speed推演规则新增activation_source分支逻辑与OCG规则书概念澄清**——_spell_speed()函数新增activation_source参数歧义检查：(a)若activation_source==PENDULUM_ZONE→使用灵摆专属spell_speed规则（见P57-FIX-1）；(b)若activation_source∈{HAND,FIELD,GY,BANISH}→使用现有通用规则（怪兽/魔陷）。同时在§2.3.1末尾新增OCG规则书注释——"在灵摆区域发动的灵摆怪兽效果是魔法卡的效果，不是怪兽效果。其spell_speed推演应按魔法卡规则而非怪兽效果规则。响应型灵摆效果（以...为对象的效果发动时/对方把卡的效果发动时...）天然spell_speed=2，无需依赖'对方'关键词或Quick Effect声明。"同时更新〇设计原则第4条——补充"灵摆怪兽（含灵摆效果文本与怪兽效果文本的独立解析）在魔法卡规则下正确评估其灵摆效果的spell_speed"
>
> 新增导航锚点：§2.6 pendulum_effect_pipeline（P57-ARCH-1）、§2.4 ON_EFFECT_TARGETING trigger family（P57-ARCH-2）、§2.4 FIELD_STAT_COMPARISON TriggerConstraint（P57-ARCH-3）、§5.9 pendulum_resource_loop（P57-ARCH-4）、§2.4.2 SELF_IN_PENDULUM_ZONE（P57-FIX-1）、§2.3.1 pendulum_spell_speed（P57-FIX-1）、§3.2.1 SELF_DESTRUCT_AS_CONSEQUENCE /AA（P57-FIX-2）、§3.4.1 post_success_self_destruct（P57-FIX-2）、§2.3.2 META_COUNTER_PROTECTION（P57-FIX-3）、§3.2.1 EE META_COUNTER_PROTECTION（P57-FIX-3）、§5.5 R22 SelfSacrificingProtector（P57-FIX-4）、§6 pendulum_matchup_factor（P57-FIX-5）、§2.5 PER_ZONE_ENTRY_ONE_TIME_USE（P57-FIX-6）、§3.4 pendulum_scale_score归属澄清（P57-FIX-6）、§5 pendulum_scale_synergy（P57-FIX-6）、§4.1.1 pendulum_ISD_two_stage（P57-FIX-7）、§〇 design_principle_4 pendulum_clarification（P57-FIX-8）
>

## P56

> **最新更新 (P56)**：以「后援魔投手 马格努姆」全维度覆盖分析驱动的全面架构修复——
> 
> **🔴 架构级修复 (4项)**：
> ①**SUMMON_ORIGIN素材约束条件类型正式建立**（§3.1·§4.1.2·P56-ARCH-1·~300+卡）——§3.1的ScopeCondition类型体系中正式新增SUMMON_ORIGIN类型（enum: SUMMON_ORIGIN），独立于静态的CARD_TYPE体系。"从额外卡组特殊召唤的怪兽"描述的是怪兽的召唤起源（summon origin）——一个历史/过程属性，而非静态卡片类型——同一张融合怪兽既可"从额外卡组融合召唤"（满足条件），也可"从墓地苏生"（不满足）。ScopeCondition新增type=SUMMON_ORIGIN，value∈{FROM_EXTRA_DECK, FROM_HAND, FROM_GY, FROM_BANISH, FROM_MAIN_DECK, RITUAL_SUMMONED}。(a) 当SUMMON_ORIGIN作为素材scope条件时：quality_multiplier取决于该起源的怪兽在场上出现的占比——FROM_EXTRA_DECK≈0.65（大多数额外卡组怪兽确实是正规出场的），FROM_GY≈0.25（苏生怪兽较罕见），FROM_HAND≈0.80；(b) 当SUMMON_ORIGIN作为效果生效前提时（如"这个方法特殊召唤的这张卡"→P53-ARCH-9已有部分覆盖），通过condition_satisfaction_probability判定；(c) 与CARD_TYPE的关系——SUMMON_ORIGIN和CARD_TYPE是正交条件（AND关系），"从额外卡组特殊召唤的怪兽" = SUMMON_ORIGIN:FROM_EXTRA_DECK AND CARD_TYPE:MONSTER，而非CARD_TYPE∈{FUSION,SYNCHRO,XYZ,LINK}（后者即使在苏生后仍是额外卡组类型的怪兽但不再是"从额外卡组特殊召唤"的）。此修复解决G1/I1——素材scope体系缺失的SUMMON_ORIGIN维度。影响范围：所有包含召唤起源约束的融合/仪式/链接素材行（如马格努姆"从额外卡组特殊召唤的怪兽＋手卡的怪兽"、部分链接怪兽的"从额外卡组特殊召唤的怪兽2只"等）
> ②**触发效果主语分类器（Trigger Subject Classifier）**建立（§2.3.1·§2.4·§6.1·P56-ARCH-2·~500+卡）——框架原有的spell_speed推演和响应型去除检测几乎全部围绕"对方"关键词展开，遗漏了OCG中关键的第三类文本模式："其他卡"（other card）作为中性主语。"其他卡的效果发动时才能发动"在OCG中与"对方把卡的效果发动时"+"自己把卡的效果发动时"的OR是等价的——事件天然可在双方回合发生，效果实质上是Quick Effect（spell_speed=2）。新增TriggerSubjectClassifier：(a) 在触发条件文本中检测主语类型——OPPONENT（"对方"）、SELF_OR_OPPONENT（"自己·对方"或"双方"）、OTHER（"其他卡"、"另外的"）、SELF_ONLY（"自己"或无标记者）；(b) OTHER主语自动推演spell_speed=2（因为"其他卡"包含对方但不限于对方，触发事件在双方回合均可发生）；(c) 响应型去除溢价（§6.1 is_responsive_removal）的正则从仅检测"对方"扩展为同时检测"其他卡"——`(?:对方|其他卡).{0,15}(?:怪兽|的效果|魔法|陷阱).{0,10}(?:发动|召唤).{0,10}才能发动.{0,10}(?:那只|那些)怪兽破坏`。DB维度中的主动干扰子维度同样扩展主语检测。此修复解决G2/I2——"其他卡"措辞在框架中的系统性盲区，影响~100+张使用"其他卡"作为触发主语的卡片。同时澄清：OTHER主语的timing_window比OPPONENT更宽（双方操作均可触发→+0.15溢价），因为包括自己连锁自己的效果这种对方回合无法触发的路径
> ③**指名卡依赖度评估模型（Named-Card Dependency Model）**建立（§3.2.2·§9.5·§3.4.6·P56-ARCH-3·~200+卡）——效果文本中用「卡名」精确指代了一张或多张其他卡片（如马格努姆依赖"融合"魔法卡），这类"指名卡依赖型引擎"（Named-Card-Dependent Engine）的建模之前分散于cost availability、deckbuilding constraint、scope quality三个维度且缺乏统一出口。新增集中评估函数named_card_dependency_score(C, D)：(a) 扫描C的全部效果文本，提取所有EXACT_NAME scope（含cost scope和effect scope）；(b) 对每个指名卡名，计算dependency_index = (cost路径的availability_factor + effect路径的quality_multiplier加权) / 2；(c) 计算D中该指名卡的存在概率——P(in_D) = min(1.0, count_in_D / 3)；P(in_required_location | in_D) = 基于位置的条件概率（如墓地≈0.4~0.7，场上≈0.6~0.9，手卡≈0.3~0.5）；(d) 输出条件ICP衰减曲线——给定P(in_required_location)=p时，C的ICP从完整值（p=1.0时的满分）衰减至p=0时的极低保底值（仅有BATTLE_STAT_VALUE等不依赖指名卡的基础贡献）。马格努姆示例：D含3张"融合"→P(in_GY | in_D)≈0.55→条件ICP=完整价值的55%；D含0张"融合"→条件ICP≈仅BATTLE_STAT_VALUE+融合素材ISD贡献→约28%完整价值。此模型使框架能够输出两种评分：(1) 独立价值（standalone ICP，p=0时）；(2) 条件价值（conditional ICP，给定D中的指名卡密度时的期望价值）。让玩家根据自身卡组选择是正确的
> ④**设计原则1适用范围边界显式化：文本提取→环境估算的透明度标记**（§〇设计原则·P56-ARCH-4·全局）——P54-ARCH-4将设计原则1从"一切变量均可从效果文本机械提取"修订为"一切变量可从效果文本提取，元效果/跨卡属性的价值通过D中受影响卡的可解析属性重新计算"。P56进一步精确化适用范围边界：将框架中的所有变量按数据来源分为三层——(a) L0_TEXT_EXTRACTABLE：直接从C的效果文本提取（如原子类型、scope条件、cost类型、频率限制等），标记为TEXT_SOURCE；(b) L1_D_COMPUTABLE：通过扫描D中卡片属性重新计算（如元效果价值、指名卡密度、字段密度、TI匹配概率等），标记为DE_COMPUTABLE；(c) L2_ENV_ESTIMATED：基于环境元知识的估算（如对方怪兽期望ATK、对手卡组类型分布、环境泛用卡出场率等），标记为ENV_ESTIMATED。每个参与ICP/EFF/SYN计算的变量必须显式标注其数据来源层级，确保评分的透明度——用户知道哪些值来自"机械提取"（高置信度），哪些来自"环境估算"（需根据环境调整）。此修订不是削弱设计原则1，而是使其适用范围更精确、更可审计。L2估算值均提供默认参数和环境调节接口，用户可根据当前环境覆盖默认值
>
> **🟡 建模级修复 (5项)**：
> ⑤**cost availability的deckbuilding维度与gameplay维度分层**（§3.2.2·P56-FIX-1·~150+卡）——CostAtom的availability_factor从原先的单一标量拆分为二维：(a) deckbuilding_availability——在DECKBUILDING阶段就已确定的可得性，∈{0.0, 0.33, 0.67, 1.0}，取决于D中是否投入了cost所需的指名卡及投入数量（0张→0.0，1张→0.33，2张→0.67，3张→1.0）；(b) gameplay_availability——在游戏中由于位置/状态条件引起的动态可得性，∈[0,1]，如"是否在墓地"、"是否表侧表示"等。两者是乘法关系：availability_factor = deckbuilding_availability × gameplay_availability。此分层解决了I3——对于马格努姆，若D中无"融合"→deckbuilding_availability=0→整个cost永远不可用→两个效果完全不可发动→ICP应几乎仅剩身板价值。而在此之前框架的availability_factor仅考虑gameplay维度（"墓地中是否有融合"），即使D中无"融合"也会被非零默认值高估。分层后：(1) 在deckbuilding数据不可得时（对局外评分），deckbuilding_availability使用保守默认值0.67（假设"通常会投入"）；(2) 在deckbuilding数据可得时（对D的针对性评分），使用精确值
> ⑥**RETURN_TO_DECK位置子类型（TOP/BOTTOM/RANDOM）**（§3.2.1 F·P56-FIX-2·~80+卡）——RETURN_TO_DECK原子类型新增return_position字段（Enum: TOP/BOTTOM/RANDOM），区分回卡组的不同物理位置。三种位置的战术语义差异：(a) TOP（回卡组最上方）——卡被放置到卡组物理最顶部，玩家知道其精确位置。资源价值×0.75（因为下次抽卡时必定抽到→等效于"延迟检索"，比直接检索弱但比随机回收强），但同时可被"从卡组最上方抽"效果利用；(b) BOTTOM（回卡组最下面）——卡被移至一个稳定不可立即获取的缓存区，除非卡组被大幅操作（检索/抽牌/送墓等洗牌），否则长期无法再使用。资源价值×0.45（"半永久回收但暂时不可用"），可被"从卡组最下面抽卡"或"卡组反转"效果利用；(c) RANDOM（随机洗回）——默认值，卡被洗入卡组后位置随机，下次抽到的时间不可预测。资源价值×0.60（回归可获取资源池但时机不确定）。提取正则：`回到卡组最上面`/`返回卡组最上方`/`在卡组最上面放置`→TOP；`回到卡组最下面`/`返回卡组最下方`→BOTTOM；无位置修饰→默认RANDOM。马格努姆效果①"回到卡组最下面"→BOTTOM→价值=0.80(base)×0.45(BOTTOM折扣)=0.36。影响范围：~100+张使用回卡组位置的卡片
> ⑦**跨卡片类型闭环检测增强（Cross-Card-Type Loop Detection）**（§5.9·P56-FIX-3·~60+卡）——P54-ARCH-2的闭环检测器（closed_loop_detector）在因果图构建时主要搜索怪兽→怪兽间的TI/TO因果链（effect事件→trigger条件匹配），对"怪兽→魔法卡→怪兽"这种跨卡片类型的资源闭环检测灵敏度不足。增强：(a) 在构建因果图时，将魔法卡（使用后进墓地的通常/速攻/仪式/永续/装备/场地魔法）和陷阱卡（使用后进墓地的通常/永续/反击陷阱）也纳入TI/TO节点——魔法/陷阱卡的使用与消耗同样产生事件（SPELL_ACTIVATED_IN_GY, TRAP_ACTIVATED_IN_GY），可作为D中怪兽的ON_*触发条件的目标；(b) 新增魔陷→怪兽的回收路径检测——若C的effect含RETURN_TO_DECK（source_location=GY, scope=EXACT_NAME+SPELL），则C能将指定魔法卡从墓地回收→形成"魔法卡进墓地→C回收魔法卡→再次使用魔法卡→魔法卡再进墓地"的跨类型闭环；(c) loop_edge类型从仅TI_MONSTER→MONSTER扩展为TI_MONSTER→MONSTER | TI_MONSTER→SPELL | TI_SPELL→MONSTER | TI_SPELL→SPELL四种类型，环长≥3张不同卡且含至少1种跨类型边时→赋予cross_type_loop_bonus=loop_base_value×0.10（跨类型环路的涌现价值略低但不可忽略，因为魔法卡通常是"消耗品"而非"可循环资源"）。马格努姆示例："融合"（魔法卡）→融合召唤→"融合"进墓地→马格努姆效果①回收"融合"→"融合"再次可被检索/抽到→形成怪兽↔魔法卡闭环。此环的跨类型bonus确保马格努姆作为"融合卡组的引擎核心"价值不被低估
> ⑧**因效果scope指名特定卡名产生的隐式卡组建设成本**（§9.5·P56-FIX-4·~100+卡）——deckbuilding_constraints体系（P50-ARCH-2）新增scope_driven_named_card_requirement约束类型——区别于SUMMON_RULE中的显式named_card_must_include（"必须用[方式]才能特殊召唤"），此类型覆盖因效果文本中用「卡名」指代了特定卡而在客观上向卡组施加的隐含投入要求。特征：(a) 效果本身是optional/可发动的（不是SUMMON_RULE那样的硬出场条件）；(b) 效果文本中用「卡名」精确指代了一张或多张其他卡片；(c) 若这些指名卡片不在D中或不在所需位置，该卡的价值急剧下降。量化模型：(1) 提取C的所有EXACT_NAME scope中涉及的卡名；(2) 对每个卡名，检查D中是否有投入→若count=0→named_card_absence_penalty=ICP×(1-deckbuilding_availability)≈ICP×1.0（效果贡献完全归零）；(3) 若count≥1但max=3→penalty递减；(4) 在EFF分母中增加named_card_slot_cost=Σ(投入的指名卡数量×0.5)（卡位机会成本）。马格努姆示例：卡组需投入"融合"→若未投入→马格努姆的两个效果完全不可用→ICP扣除约70%效果贡献。此约束与SUMMON_RULE的named_card_must_include的区别：后者是不可违反的硬约束（不投入→无法出场→ACC=0），前者是"不投入→效果不可用但卡仍可出场"的软约束。因此前者使用ACC=0而后者使用ICP折扣，两者作用于不同评分维度
> ⑨**cost availability对指名卡依赖的联动折扣（Named-Card Cost Dependency Discount）**（§3.2.2·§7·P56-FIX-5·~80+卡）——当cost的scope约束为EXACT_NAME类型（如"从自己墓地把1张「融合」魔法卡除外"），cost的availability因子必须同时反映：(a) 该指名卡是否在D中（deckbuilding层）；(b) 该指名卡是否在所需位置（gameplay层）；(c) 该指名卡在该位置上的数量（若仅1张且已被消耗→cost不可用）。新增named_card_cost_dependency函数：P(cost_available) = P(card_in_D) × P(card_in_location | card_in_D) × P(card_not_yet_consumed | card_in_D)。马格努姆效果②cost：P(cost_available) ≈ (3/3=1.0, D中3张"融合") × 0.55（至少1张已在墓地） × 0.80（该张未被消耗）≈ 0.44。此值远低于通用cost的availability_factor（如"丢弃1张手卡"≈0.90），正确反映了"指名卡特定位置cost"的极端窄化约束。此折扣同时联动EFF的conditional_cost_penalty（P52-FIX-5）和ACC的cost_precondition_detection（P52-FIX-7）
>
> **🟢 精细化修复 (3项)**：
> ⑩**P56版本枚举值快速索引与导航锚点更新**——新增所有P56相关枚举值、函数、维度的索引条目，含SUMMON_ORIGIN scope type、TriggerSubjectClassifier、named_card_dependency_score、RETURN_TO_DECK position subtypes、cross_type_loop_bonus、scope_driven_named_card_requirement、deckbuilding_availability/gameplay_availability分层、design_principle_1_l0_l1_l2_transparency等
> ⑪**§4.1.2 MaterialRequirement结构新增summon_origin_constraints字段**（P56-FIX-6·~30+卡）——MaterialRequirement新增summon_origin_constraints: List[ScopeCondition]字段，从素材行提取召唤起源约束（如"从额外卡组特殊召唤的怪兽"→SUMMON_ORIGIN:FROM_EXTRA_DECK）。与extra_constraints（字符串型兜底字段）的区别：summon_origin_constraints是结构化的ScopeCondition列表，可参与specificity计算和material_availability的定量估算。提取正则：`从额外卡组特殊召唤的怪兽`→SUMMON_ORIGIN:FROM_EXTRA_DECK；`从手卡特殊召唤的怪兽`→SUMMON_ORIGIN:FROM_HAND；`仪式召唤的怪兽`→SUMMON_ORIGIN:RITUAL_SUMMONED。素材specificity受SUMMON_ORIGIN约束的影响：FROM_EXTRA_DECK→quality×0.65（约65%的场上额外卡组怪兽是正规出场的），FROM_GY→quality×0.25
> ⑫**§2.4 ON_OTHER_CARD_ACTIVATE触发条件主语类型枚举扩展**（P56-FIX-7·~40+卡）——ON_OTHER_CARD_ACTIVATE触发条件的Condition结构中新增trigger_subject: TriggerSubject字段（OPPONENT/SELF_OR_OPPONENT/OTHER/SELF_ONLY）。TriggerSubject影响：(a) spell_speed推演——OTHER→SS2（与OPPONENT等价）；(b) timing_window——OTHER比OPPONENT宽（+0.15，因为可连锁自己效果→自己回合也可能触发），但比SELF_OR_OPPONENT（明确双主语）窄（-0.05，因为"其他卡"的字面约束排除了"自身"）；(c) DB维度中active_disruption子维度——OTHER主语的触发窗口包含自己回合→自己不能对自己产生"惊喜阻抗"→opponent_turn_surprise溢价从×1.10降为×1.05
>
> 新增导航锚点：§3.1 SUMMON_ORIGIN scope type（P56-ARCH-1）、§4.1.2 summon_origin_constraints（P56-FIX-6）、§2.3.1 TriggerSubjectClassifier OTHER detection（P56-ARCH-2）、§6.1 is_responsive_removal 其他卡 detection（P56-ARCH-2）、§2.4 trigger_subject field（P56-FIX-7）、§3.2.2 deckbuilding_availability vs gameplay_availability（P56-FIX-1）、§3.4.6 named_card_dependency_score（P56-ARCH-3）、§3.2.1 F RETURN_TO_DECK position subtypes（P56-FIX-2）、§5.9 cross_type_loop_detection（P56-FIX-3）、§9.5 scope_driven_named_card_requirement（P56-FIX-4）、§3.2.2 named_card_cost_dependency（P56-FIX-5）、§〇 design_principle_1_l0_l1_l2_transparency（P56-ARCH-4）
>

## P55

> **最新更新 (P55)**：以「自奏圣乐·管弦乐琴机械乐团」二次覆盖验证驱动的残留缺口全面架构修复——
>
> **🔴 架构级修复 (4项)**：
> ①**LINK_STATE卡片状态条件类型正式建立**（§3.1·§3.1.1·P55-ARCH-1·~500+卡）——§3.1的ScopeCondition类型体系中正式新增LINK_STATE类型（enum: LINK_STATE），与SPATIAL=LINKED_ZONE在概念上完全分离。LINKED_ZONE是空间性的区域属性（链接怪兽箭头指向的区域），LINK_STATE是卡自身的二元状态属性——某只链接怪兽要么处于连接状态，要么不处于。根据OCG完全规则书：(a) "リンク先"（链接端）= link怪兽的箭头所指向的区域；(b) "リンク状態"（连接状态）= 存在另一只link怪兽的箭头指向自己的区域，或自己的箭头指向另一只link怪兽的区域；(c) "相互リンク"（相互连接）= 两只link怪兽互相处于连接状态。三者是不同概念，框架原先将三者混为一个LINKED_ZONE scope类型，对需要区分三者的卡片（如管弦乐琴中"连接状态的这张卡不会被战斗·效果破坏"）造成类别错误——"连接状态"修饰的是保护效果的生效前提（condition_satisfaction_probability），而非scope条件（缩小目标候选池）。LINK_STATE类型定义：(a) type=LINK_STATE, value∈{LINKED, MUTUAL_LINKED, EXTRA_LINKED, NOT_LINKED}；(b) linked_state_condition_multiplier——当用作scope条件时=0.70（仅连接状态的候选，范围约70%链接怪兽处于连接状态），当用作效果生效前提时=不适用quality_multiplier而是condition_satisfaction_probability=P(linked)；(c) 与SPATIAL=LINKED_ZONE的关系——两者在文本中可能同时出现，"连接状态的这张卡所连接区的怪兽"=LINK_STATE:LINKED（卡自身状态）+ SPATIAL:LINKED_ZONE（目标空间位置），此时AND组内两者各自计为独立维度。提取正则：`连接状态` / `リンク状態` → LINK_STATE=LINKED；`互相连接状态` / `相互リンク状態` → LINK_STATE=MUTUAL_LINKED；`额外连接状态` / `エクストラリンク状態` → LINK_STATE=EXTRA_LINKED。此修复纠正了I1（LINKED_ZONE scope类型被错误用于建模"连接状态"的类别错误）并解决了G1（缺少LINK_STATE卡片状态条件类型）
> ②**ConditionalEffectAmplification效果子结构建立**（§2.3·§2.6·§3.4.1.1·P55-ARCH-2·~300+卡）——新增Effect子结构ConditionalEffectAmplification覆盖"效果总是可发动，但若满足某场上条件则效果增强"的文本模式。与现有条件结构的关键区分：(a) ConditionalAtomGroup（P20）→●bullet子项按数量阈值分支；(b) ConditionalEnhancement（GAP-2）→素材条件满足时"再"追加增强；(c) ConditionalEffectGrant（P35）→素材持续附着时解锁独立Effect；(d) ConditionalEffectAmplification（P55新增）→无条件发动+条件性效果增强。数据结构：base_atoms（总是生效的原子列表）+ amplification_condition（增强触发条件，含condition_text和condition_type枚举）+ amplified_atoms（条件满足时追加的原子列表）+ P_amplification_condition_met（条件满足概率，∈[0,1]，由CoLinkModel或环境矩阵估算）。ICP处理：(a) base_atoms原子价值按正常流程计算（不受条件折扣）；(b) amplified_atoms原子价值×P(amplification_condition_met)作为条件性加分。与ConditionalEnhancement的区别：(a) ConditionalEnhancement的enhanced_atoms是在召唤时一次性判定素材条件——若条件未满足则enhanced_atoms永久无效；(b) ConditionalEffectAmplification的amplified_atoms是在每次效果发动/结算时动态判定——即使本次未满足，下次发动时仍可再判定。管弦乐琴效果②的语义结构：`activation: 可以发动（无条件）→always: 那些怪兽回到卡组→if opponent_has_linked: 那些怪兽ATK/DEF→0，效果无效化`，完美匹配此结构。提取正则：在effect_text中检测"对方场上有[条件]存在的场合，那些怪兽[增强效果]"模式，识别为非●bullet、非"再"前缀、非素材条件→归类为ConditionalEffectAmplification
> ③**统一共链接概率模型（Unified CoLinkModel）建立**（§3.4.7·§6.3·P55-ARCH-3·~200+卡）——"连接状态"作为链接怪兽独有的运行时动态属性，横跨ICP、VUL、SYN、OBB四维度——每个维度此前独立估算P(linked)导致概念混淆和概率不一致。新增CoLinkModel集中输出统一的P(linked | C在场)和P(mutual_linked | C在场)：(a) P_linked = min(0.95, 0.15 + 0.25×link_arrow_count + 0.30×(D中链接怪兽密度) + 0.15×(EX区占有率期望))；(b) link_arrow_count∈{1,2,3,4}贡献0.25~1.0；(c) D中链接怪兽密度=count_link_monsters_in_D(D)/max(len(D),1)×2（密度翻倍反映"只要有一只共链接怪兽即可"的宽松条件）；(d) 若C的箭头包含↙↓↗↖等对角箭头→额外+0.10（对角箭头更易形成共链接）；(e) 若D中含"I:P伪装舞会莱娜"等对方回合链接召唤手段→P_linked额外+0.10。P_mutual_linked = P_linked × 0.60（互相链接需要双向满足）。各维度统一从此模型取值——ICP中用P(linked)作为condition_satisfaction_probability，VUL中用P(not_linked)=1-P(linked)估算失去保护的概率，OBB中用P(opponent_has_linked)估算压制触发概率，SYN中用P(mutual_linked)估算共链接协同。此修复解决了G4（缺少P(linked)估算模型）并消除了各维度独立估算的矛盾
> ④**ConditionalEffectAmplification在§2.6效果分段规则中的提取管线**（§2.6·P55-ARCH-4·~100+卡）——§2.6新增规则11：条件性效果增强提取。在效果文本分段后，对每个Effect的effect_text做后处理检测：(a) 扫描effect_text中是否存在"对方场上有[条件]存在的场合，那些怪兽[增强效果]"模式；(b) 检测"那些怪兽"的指代对象是否已在cost_text或condition_text中定义（通过P54-ARCH-3的resolve_anaphoric_reference验证）；(c) 提取base_effect_text（从"才能发动"后的非条件性内容到条件子句之前）和amplification_text（从条件子句到文本末尾）；(d) 构建ConditionalEffectAmplification结构，base_atoms=base_effect_text的原子解析结果，amplified_atoms=amplification_text的原子解析结果（含已解析的照应词scope）；(e) 将amplified_atoms从Effect.atoms主列表中移除，纳入conditional_amplification字段管理。提取优先级：先检测ConditionalEffectAmplification→若匹配，跳过ConditionalEnhancement（两者互斥——"再"前缀优先级更高）、ConditionalAtomGroup（●bullet优先级更高）的检测
>
> **🟡 建模级修复 (4项)**：
> ⑤**VUL新增共链接破坏间接威胁路径（Co-Link Disruption Threat）**（§6.3·P55-FIX-1·~100+卡）——对于有条件性"连接状态"保护的链接怪兽，对手可通过以下方式间接解除保护（而不需要直接对C使用去除卡）：(1)去除/弹回/除外与C共链接的链接怪兽→C不再处于连接状态→保护消失；(2)在C的链接端召唤怪兽→改变共链接状态；(3)翻转与C共链接的怪兽→共链接状态取决于箭头指向区域中是否有表侧表示链接怪兽。此威胁路径不同于现有的removal_threat（直接去除C）和indirect_removal_threat（P50-FIX-2，通过去除条件依赖物如场地魔法间接消灭C）——共链接破坏使C**失去保护但仍留在场上**。VUL新增co_link_disruption_threat = Σ(与C共链接的怪兽i的VUL × co_link_dependency权重)。co_link_dependency权重反映"要解除C的保护至少需要破坏多少只共链接怪兽"——若C仅与1只怪兽共链接→去除那一只即可解除保护→权重=0.8；若与2只以上共链接→需去除至少ceil(N/2)+1只（"连环共链接"结构分析）→权重=0.5。threat_value_co_link = opponent_removal_density × P(co_link_is_single_point_of_failure) × (1 - P(linked))。对于管弦乐琴：4箭头→平均与1.5~2只怪兽共链接→若仅1只共链接怪兽易被去除→co_link_disruption_threat≈1.2~1.8→VUL-1.5。此修复解决了G3（缺少"通过破坏共链接关系间接解除保护"的威胁路径）
> ⑥**照应词指代解析"逐次消费"语义显式化**（§2.6·P55-FIX-2·~30+卡）——P54-ARCH-3的resolve_anaphoric_reference()函数新增consumed_entities追踪列表：每次成功解析一个照应词后，将其解析依赖的antecedent实体标记为consumed=True，后续照应词回溯时跳过已消费实体。具体规则：(a) 在resolve_anaphoric_reference调用前初始化consumed_entities=[]；(b) 按照应词在effect_text中出现的先后顺序逐一解析；(c) 每次解析时，从condition_text/effect_text中向前回溯最近的可数实体描述，排除consumed_entities中已标记的实体；(d) 解析成功后将antecedent实体加入consumed_entities。管弦乐琴示例：第一个"那些怪兽"→匹配cost_text中"除外的3只自己的机械族怪兽"→consumed_entities[0]={source:cost_text, offset:0, entity_desc:"除外的3只自己的机械族怪兽"}；第二个"那些怪兽"→回溯时跳过consumed_entities[0]→匹配condition_text中"对方场上有连接状态的表侧表示怪兽"→consumed_entities[1]={...}。此显式模型确保"同词多指"的正确解析，消除P54-ARCH-3边界错误风险。同时澄清I2（condition_text/effect_text查找优先级）——搜索优先级：(1)当前effect_text（从照应词位置向前回溯）；(2)condition_text（从末尾向前回溯）；(3)cost_text（从末尾向前回溯）。三个字段的搜索均受consumed_entities状态管理约束
> ⑦**对方怪兽ATK_BECOME/DEF_BECOME未知变量估算模型**（§3.2.1 K·P55-FIX-3·~50+卡）——当ATK_BECOME/DEF_BECOME原子作用于对方怪兽时（scope含CONTROL:OPPONENT），原始ATK/DEF在解析时不可知，无法直接使用差值公式(最终值-原值)/500×0.4。新增opponent_ATK_estimation规则：(a) 基于环境元知识估计对方怪兽期望ATK：下级怪兽期望ATK≈1800，上级怪兽期望ATK≈2800，链接怪兽期望ATK≈2200（LINK-1~4的加权平均），超量怪兽期望ATK≈2500；(b) 若ATK_BECOME目标=0→ATK_BECOME_value_opponent = -(estimated_ATK/500×0.4)×0.6（×0.6折扣反映"效果不保证对方怪兽有高ATK"——即使归零0 ATK怪兽，效果价值也是0）；(c) 若scope指定对方场上特定类型（如"对方场上的连接状态的表侧表示怪兽"）→使用该类型的期望ATK（链接怪兽≈2200）；(d) DEF_BECOME使用对称逻辑，期望DEF≈1500（下级）~2500（上级）。管弦乐琴示例：ATK_BECOME(0) targeting opponent linked monsters→estimated_ATK=2200→value=-(2200/500×0.4)×0.6=-1.056→归一化后约-0.11（对于3000 ATK的自身身板而言是微小扣减）。此修复解决G6——明确了设计原则1的适用范围边界，标注此值来自"环境估算"而非"文本提取"，维护了原则1的透明度。同时新增ATK_BECOME opponent估算专用的opponent_atk_estimation_source字段，取值ENV_METAKNOWLEDGE或TEXT_EXTRACTABLE，用于透明度标记
> ⑧**LINK_STATE在保护效果scope体系中的condition_satisfaction_probability双路径**（§3.1·§3.4·P55-FIX-4·~60+卡）——澄清LINK_STATE作用于保护效果时的两种语义路径：(a) 当LINK_STATE修饰保护效果的**目标**时（如"互相连接状态的自己怪兽不会被战斗破坏"→scope=SELF_AND_OWN_MONSTERS+LINK_STATE:MUTUAL_LINKED）→作为scope条件参与quality_multiplier（quality=0.55，因为互相连接状态进一步缩小了候选池）；(b) 当LINK_STATE修饰保护效果的**生效前提**时（如"连接状态的这张卡不会被战斗·效果破坏"→LINK_STATE修饰"这张卡"自身）→不作为scope条件（scope=SELF_ONLY不变），而是在condition_satisfaction_probability中使用P(linked)。区分规则：若scope文本中LINK_STATE出现在"这张卡"之前或紧邻"这张卡"（"连接状态的这张卡"）→类型(b)，LINK_STATE不附着到scope；若LINK_STATE修饰其他怪兽（"互相连接状态的自己怪兽"）→类型(a)，作为scope条件附着。此修复确保管弦乐琴效果①的保护不会被错误地用quality_multiplier打折，而是用P(linked)作为condition_satisfaction_probability
>
> **🟢 精细化修复 (2项)**：
> ⑨**P55版本枚举值快速索引与导航锚点更新**——新增所有P55相关枚举值、函数、维度的索引条目，含LINK_STATE scope type、ConditionalEffectAmplification结构、CoLinkModel函数、co_link_disruption_threat、opponent_ATK_estimation等
> ⑩**§3.1 SPATIAL scope表新增OCG规则书概念澄清**——在SPATIAL scope表中为LINKED_ZONE新增OCG规则书注释："LINKED_ZONE（链接区/リンク先）≠ 连接状态（リンク状態）。链接区是区域属性（箭头指到哪里），连接状态是卡自身状态（是否有箭头指向或被指向）。两者在规则书上是不同概念，框架已通过P55-ARCH-1的LINK_STATE类型完成区分。"同时在LINK_ARROW_POINTS_TO条目下标注"此枚举为LINKED_ZONE的同义替代表述，非独立概念"
>
> 新增导航锚点：§3.1.1 LINK_STATE scope type（P55-ARCH-1）、§2.3 ConditionalEffectAmplification（P55-ARCH-2）、§2.6 Rule 11 conditional_amplification_extraction（P55-ARCH-4）、§3.4.1.1 ConditionalEffectAmplification ICP（P55-ARCH-2）、§3.4.7 CoLinkModel unified P(linked)（P55-ARCH-3）、§6.3 co_link_disruption_threat（P55-FIX-1）、§2.6 anaphoric_consumption_semantics（P55-FIX-2）、§3.2.1 K opponent_ATK_estimation（P55-FIX-3）、§3.1 LINK_STATE condition probability dual-path（P55-FIX-4）、§3.1 SPATIAL OCG rulebook clarification（P55-FIX-10）
>

## P54

> **最新更新 (P54)**：以「自奏圣乐·管弦乐琴机械乐团」全维度覆盖分析驱动的全面架构修复——
>
> **🔴 架构级修复 (4项)**：
> ①**元效果子系统（Meta-Effect Subsystem）**建立（§2.3.2·§2.3.3·§3.2.1·§5.10·P54-ARCH-1·~500+卡）——效果不再仅从自身文本中提取静态属性。新增MetaEffectGrant原子类型（EE）覆盖"改变其他卡效果属性"的效果——典型如通天塔（Babel）的"自己场上的连接怪兽以及自己墓地的怪兽发动的效果变成对方回合也能发动"：此效果修改了其他卡效果的spell_speed属性。Meta-Effect子系统包含：(a) META_SPELL_SPEED_UPGRADE——将其他卡效果的spell_speed从SS1升级为SS2（base=3.0~5.0，取决于被升级卡的数量与价值）；(b) META_ACTIVATION_TIMING_EXPAND——扩展其他效果的可用时间窗口；(c) META_PROTECTION_GRANT——赋予其他卡免疫/抗性（与H2自免疫区分——此维度建模"赋予他者抗性"而非"自身抗性"）；(d) META_ATK_DEF_AURA——光环型ATK/DEF修改（原PASSIVE ATK_GAIN的通用化升级）。元效果的价值 = Σ(被影响卡i的受影响维度价值增量 × reachability_i / D_size)。此子系统使框架从"一切变量均可从效果文本机械提取"升级为"一切变量可从效果文本提取，元效果通过D中受影响卡的属性重新计算"——不违背设计原则1，因为元效果的价值仍从被影响卡的可解析属性导出。
> ②**资源循环闭合环检测（Closed-Loop Engine Detection）**建立（§5.9·P54-ARCH-2·~300+卡）——框架的SYN维度（§5）原仅建模成对（pairwise）协同关系（TI/TO），对于自奏圣乐类"墓地除外→特召→链接召唤→回收除外区→再送墓→再除外"的3+卡闭合循环会造成系统性低估。新增closed_loop_detector()在SYN因果图中搜索有向闭环：A产出事件E₁→触发B→B产出事件E₂→触发C→C产出事件E₃→触发A（或让A的资源回到可再次被使用的位置）。检测到闭环后：(a) 环路中的每张卡获得loop_position_bonus=环路总价值/环路长度×0.3（反映每张卡在循环中的位置溢价）；(b) 环路整体获得loop_closure_bonus=环路总价值×0.15（反映闭合带来的"无限资源"涌现价值）；(c) loop_stability评估：环路对中断的鲁棒性（对手可干扰环路的哪些节点？→环路的VUL加权平均）。loop_bonus在SYN聚合公式中作为独立项loop_bonus加入。闭环满足条件：环长≥3张不同卡，环中每步的TI匹配概率>0，环路的"资源守恒性"≥0.5（产出≥消耗）。
> ③**效果文本照应词指代链解析（Anaphoric Reference Resolution）**建立（§2.6·§3.1·P54-ARCH-3·~80+卡）——部分效果文本使用"那些怪兽"等照应词回指条件子句中的实体，导致scope提取丢失目标。典型如管弦乐琴机械乐团效果②："对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0，效果无效化"——"那些怪兽"指代的是条件中"对方场上连接状态的表侧表示怪兽"，而非一个新独立的scope约束。新增resolve_anaphoric_reference()函数：(a) 在效果文本中检测"那些"+实体词（"那些怪兽"、"那些卡"、"那个怪兽"等）；(b) 回溯condition_text/effect_text中最近的可数实体描述；(c) 将照应词替换为原实体的scope条件（含LINKED_STATE、CONTROL:OPPONENT、BATTLE_POSITION:FACEUP）。此修复同时解决"那之后，那些怪兽..."等异段照应。
> ④**设计原则1修订：静态解析→上下文感知解析（§〇设计原则·P54-ARCH-4·全局）**——原设计原则1"一切变量均可从效果文本机械提取"修订为"一切变量均可从效果文本提取，元效果/跨卡属性的价值通过D中受影响卡的可解析属性重新计算"。此修订保留"机械提取"的核心理念（不依赖主观判断），但承认部分卡的价值无法仅从自身文本评估——如通天塔的价值来自被它升级了spell_speed的那些自奏怪兽的DB增量。这不是违背设计原则1，而是对其适用范围的精确化：单卡的基础价值（base ICP）=仅从自身文本提取；单卡的总价值（final ICP）=基础价值 + D中其他卡赋予的元效果价值 + 赋予D中其他卡的元效果价值。
>
> **🟡 建模级修复 (7项)**：
> ⑤**自肃构筑机会成本（Self-Lock Deckbuilding Opportunity Cost）**建立（§4.3·§9.5·P54-FIX-1·~500+卡）——自肃惩罚从仅计算D内冲突（conflict_ratio）扩展为二维模型：lock_penalty = conflict_ratio × 2.0 + opportunity_cost。opportunity_cost反映"因自肃而无法投入的泛用卡的平均价值"——即使D中所有卡都满足自肃（conflict_ratio=0），自肃仍排除了D外的高价值泛用卡（如灰流丽、增殖的G等）。opportunity_cost = Σ(被排除的泛用卡i的环境出场率 × i的ICP中位数) × archetype_purity_discount。archetype_purity_discount反映"纯字段卡组本来就不投入多少泛用卡"→纯字段折扣×0.3~×0.5；混字段/均卡卡组→折扣×0.8~×1.0。对于自奏圣乐的暗属性自肃：conflict_ratio=0（纯暗属性卡组），但被排除的泛用卡（灰流丽·炎、增殖的G·地、原始生命态尼比鲁·光等）的环境出场率高→opportunity_cost≈1.0~1.5→正确反映"暗属性自肃即使不冲突D中卡，仍付出了排斥强力手坑的代价"。
> ⑥**Cost TI主动利用桥接（Cost TI Active Utilization Bridge）**建立（§5.2·P54-FIX-2·~120+卡）——扩展cost TI桥接层（P52-ARCH-2）从仅覆盖"被动触发"（cost事件→D中ON_*触发）到同时覆盖"主动利用"（cost动作→使卡移动到D中其他卡可主动操作的位置）。对于COST_BANISH_SELF_FROM_GY：原cost TI仅检测D中是否有ON_BANISHED触发器（被动→被动）。新增active_utilization_path：若C的cost将卡移动到某位置，且D中存在IGNITION/CONDITIONAL_IGNITION_FROM_*效果以该位置为source_location，则C在客观上为D中其他卡"创造了可利用目标"：(a) 搜索D中所有activation_source=该位置的效果（如除外区回收效果IGNITION with target_in_banish）；(b) 计算"若C未做此cost，该效果的可利用目标池少了一个→C的贡献=该效果价值的1/N（N=该效果潜在目标总数）"。对于自奏圣乐：下级怪兽COST_BANISH_SELF_FROM_GY→将自身从墓地移至除外区→为伽拉忒亚的"以除外区机械族为对象回卡组"效果增加了一个可利用目标→产生active_utilization_synergy。active_utilization_bonus = Σ(受益效果的ICP × 1/N_expected_targets)。
> ⑦**SS_TOKEN对手获益建模（SS_TOKEN target_owner Field）**（§3.2.1·P54-FIX-3·~60+卡）——SS_TOKEN原子新增target_owner字段（SELF/OPPONENT/BOTH）。当token被召唤到对方场上时（如吉尔苏效果②"在双方场上把「星遗物衍生物」各1只守备表示特殊召唤"）：(a) SELF token→value=1.3（正收益，为己方提供素材/祭品）；(b) OPPONENT token→value=-0.5×opponent_util_factor（负收益，为对方提供链接/同调/超量素材）。opponent_util_factor基于对手卡组类型：对手为链接卡组→×2.0（尤其危险，等于送Link-1），对手为融合/仪式卡组→×0.5（利用Token能力弱）。默认opponent_util_factor取0.8（中等威胁）。SELF+OPPONENT(BOTH)→value=1.3 + (-0.5×0.8)=0.9（净收益，反映给对方Token的负面抵消了部分自身Token价值）。
> ⑧**USE_RESTRICTION与XYZ_CHANGE_PATH交互澄清**（§4.1.2·P54-FIX-4·~20+卡）——澄清USE_RESTRICTION（"不能作为超量素材"）不阻止XYZ_CHANGE_PATH（叠放召唤/stack summon）：OCG规则中，"在上面重叠来超量召唤"不经过标准超量召唤流程（宣言XYZ召唤→选择素材→送墓素材→叠放XYZ怪兽），因此"不能作为超量召唤的素材"不适用。在USE_RESTRICTION的penalty计算中新增xyz_change_path_exemption标记：当C有XYZ_CHANGE_PATH且use_restriction类型为"不能作为XYZ素材"时→use_restriction_penalty不影响XYZ_CHANGE_PATH的ISD计算（ISD_XYZ_CHANGE保留9.5高分），仅影响标准XYZ素材路径（ISD_material）。实现：在ISD计算前检查所有USE_RESTRICTION项，若restriction_type=XYZ_MATERIAL且存在XYZ_CHANGE_PATH→该restriction的scope中exclude XYZ_CHANGE_PATH=True。
> ⑨**共享OPT多效果ICP聚合max规则显式化**（§2.5·§3.4.3·P54-FIX-5·~50+卡）——当频率声明为"这个卡名的①②的效果1回合只能有1次使用其中任意1个"（HARD_OPT_PER_EFFECT_VARIANT3共享OPT）时，框架原可能默认对两个效果的ICP求和→造成约2倍高估。新增shared_opt_aggregation规则：对于shared_opt标记为True的效果组，ICP聚合 = max(各效果的ICP) + flexibility_bonus(+0.3~0.5，因可以选择更优项)。在§3.4.3跨效果约束传播层中新增shared_opt_detected标记，聚合时自动切换为max模式。与CHOOSE_ONE_PER_TURN的区别：(a) CHOOSE_ONE是同一效果的多个选项（●bullet）；(b) shared_opt是多个独立编号效果之间的共享频率限制。两者均使用max+flexibility_bonus聚合，但flexibility_bonus计算方式不同——shared_opt因各效果独立触发条件不同，flexibility_bonus=+0.5（比CHOOSE_ONE的+0.3更高，因为可选池更宽）。
> ⑩**"这个效果的发动后"后置自肃提取鲁棒性强化**（§2.6·§4.3·P54-FIX-6·~100+卡）——自肃正则扩展覆盖"这个效果的发动后，直到回合结束时[自肃内容]"模板：(a) 自肃前置引导词："这个效果的发动后"→POST_ACTIVATION timing；(b) 自肃时间窗："直到回合结束时"→TURN_END duration；(c) 自肃内容："不是暗属性怪兽不能特殊召唤"→LOCK_SS_ONLY_ATTRIBUTE(暗)；(d) 自肃位置检测：此模板始终位于效果文本的effect_text末尾，在effect_text被分句时作为独立句子提取→正确关联到所属Effect而非下一个Effect。修复：(1) 在§2.6效果分段规则中新增后置自肃剥离规则——若effect_text以"这个效果的发动后"开头→从effect_text末尾剥离为self_lock_raw；(2) 在§4.3自肃提取中为"这个效果的发动后"模式分配独立正则（优先级高于通用自肃正则）；(3) 上例完整正则：`这个效果的发动后[,，]直到回合结束时(?:自己)?不是(.+?)怪兽不能特殊召唤`→LOCK_SS_ONLY_ATTRIBUTE(attr)+POST_ACTIVATION+TURN_END。
> ⑪**PASSIVE效果隐式赋予他者属性的检测扩展**（§2.3.2·P54-FIX-7·~40+卡）——原PASSIVE效果检测仅覆盖"这张卡的[属性]变成[值]"（自身属性修改），未覆盖"自己场上的[scope]怪兽发动的效果变成[属性]"（赋予他者属性）。新增PASSIVE_GRANT_DETECTION：(a) 检测effect_text中的赋予他者模式："自己场上的[scope]怪兽发动的效果变成[属性]" / "自己墓地的[scope]怪兽发动的效果变成[属性]"；(b) 提取被赋予的scope（LINKED_MONSTER/MONSTER_IN_GY等）和属性类型（可在对方回合发动/不会被无效化/ATK上升等）；(c) 标记trigger_condition=PASSIVE_META_GRANT（PASSIVE的子类型），关联Meta-Effect子系统（P54-ARCH-1）计算价值。示例：通天塔"自己场上的连接怪兽以及自己墓地的怪兽发动的效果变成对方回合也能发动"→PASSIVE_META_GRANT(spell_speed_upgrade, scope=[FIELD_LINKED_MONSTER, GY_OWN_MONSTER])。
>
> **🟢 精细化修复 (3项)**：
> ⑫**自肃冲突检测中"对方"主语的自肃豁免**（§4.3·P54-FIX-8·~15+卡）——部分LOCK文本使用"对方不能特殊召唤"主语（限制对方行为→这是封锁/压制，非自肃）。自肃提取时若LOCK文本的主语为"对方"→不归类为self_lock（自肃），而是归类为LOCK_SCOPE(OPPONENT)正面原子（封锁对方行为的正面效果）。现有自肃正则可能将"对方不能特殊召唤"误提取为"不能特殊召唤"自肃→造成正面封锁被当作负面自肃扣分。修复：在自肃提取前增加主语检测——若LOCK文本含"对方"且非"自己不是...对方..."等复合主语→标记为scope=OPPONENT的LOCK正面原子。
> ⑬**P54版本枚举值快速索引与导航锚点更新**——新增所有P54相关枚举值、函数、维度的索引条目。
> ⑭**TIMING_WORD "之际"对POST_ACTIVATION自肃的豁免**（§3.3·P54-FIX-9·~10+卡）——"之际"（AT_THE_MOMENT_OF）timing_word在自肃上下文中无实际影响——后置自肃是对玩家后续行为的时间窗约束，timing_word仅影响效果自身的发动时机（能否连锁/错过时点），对自肃的时间窗无影响。若LOCK的timing=POST_ACTIVATION→自肃惩罚不受Effect.timing_word影响。
>
> 新增导航锚点：§2.3.2 MetaEffectGrant（P54-ARCH-1）、§2.3.3 PASSIVE_META_GRANT（P54-FIX-7）、§3.2.1 EE META_SPELL_SPEED_UPGRADE（P54-ARCH-1）、§3.2.1 SS_TOKEN target_owner（P54-FIX-3）、§4.3 self_lock_opportunity_cost（P54-FIX-1）、§4.3 post_activation_lock_extraction（P54-FIX-6）、§4.1.2 XYZ_CHANGE_PATH USE_RESTRICTION exemption（P54-FIX-4）、§5.2 active_utilization_bridge（P54-FIX-2）、§5.9 closed_loop_engine_detection（P54-ARCH-2）、§5.10 meta_effect_synergy（P54-ARCH-1）、§2.6 anaphoric_reference_resolution（P54-ARCH-3）、§2.5 shared_opt_max_aggregation（P54-FIX-5）、§3.4.3 shared_opt_aggregation（P54-FIX-5）、§9.5 deckbuilding_opportunity_cost（P54-FIX-1）、§〇 design_principle_1_revision（P54-ARCH-4）、§3.3 post_activation_timing_word_exemption（P54-FIX-9）、§4.3 lock_opponent_subject_exemption（P54-FIX-8）
>

## P53

> **最新更新 (P53)**：以「万物创世龙」全维度覆盖分析驱动的全面架构修复——
>
> **🔴 架构级修复 (4项)**：
> ①**成本阈值收敛模型（Threshold-Convergent Cost Model）**建立（§3.2.2·§3.4.5·§7·P53-ARCH-6·~80+卡）——成本体系从`COST × quantity`的离散算术扩展为`COST × converge_to(threshold, stat_function, stat_pool)`的阈值收敛模型。新增COST_TRIBUTE_THRESHOLD成本类型覆盖"解放怪兽直到ATK+DEF合计≥N为止"等阈值型解放成本。estimate_tributes_for_threshold()估算函数：N_expected = ceil(threshold / avg_stat_in_pool)，默认D中怪兽ATK+DEF期望≈3000→10000阈值约需4只解放。threshold_converge_info结构（threshold_type: ATK_DEF_SUM/LEVEL_SUM/DEF_SUM/ATK_SUM, threshold_value, stat_function, stat_pool_info）。SUMMON_RULE中的非固定数量泛用解放费用通过此模型纳入cost_atom计分和EFF分母计算。修复万物创世龙出场成本从"完全无模型"到"可量化评估≈-8.0~-12.0"
> ②**"?"数值状态解析链路（Stat Resolution Chain）**建立（§2.2·§3.2.1 X·§3.2.1 K·P53-ARCH-7·~50+卡）——为原始ATK/DEF为"?"（数据库raw=-2）的卡引入stat_resolution_path概念：扫描卡片所有效果，检测是否存在可确定ATK/DEF的原子（ATK_BECOME/DEF_BECOME等），若存在→该卡的"已解析状态"替代"未知状态"。Card新增stat_resolution_path字段（Optional[StatResolution]），含resolved_atk/resolved_def/resolution_effect_id/resolution_condition/resolution_probability。BATTLE_STAT_VALUE在计算时：若atk=None且stat_resolution存在→使用resolved_atk×P(condition_met)作为计算基础。ATK_BECOME公式新增"原ATK为None"分支：base_value=目标值/500×0.4（直接使用目标值而非差值）。修复万物创世龙ICP从"?→0分"到"正确评估10000 ATK/DEF身板价值"
> ③**数值效果超量级非线性建模（Nonlinear Extreme Outlier Modeling）**建立（§3.2.1 X·§6.2·§6.3·P53-ARCH-8·~200+卡）——ATK归一化表在3000处不再截断，扩展为分段非线性映射：ATK≥3000→3.0（基准上级）、ATK≥4000→3.8（可战破几乎所有下级+中上级）、ATK≥5000→4.5（OTK门槛·一次攻击过半LP）、ATK≥8000→6.0（致命一击·单次攻击可结束游戏）。DEF归一化表对称扩展：DEF≥3000→2.5、DEF≥4000→3.2、DEF≥5000→4.0。ATK_BECOME/DEF_BECOME的效果值使用相同非线性映射替代原线性公式`(最终值-原值)/500×0.4`（当最终值≥5000时自动切换到非线性映射）。OBB战斗压制路径中：ATK≥5000的怪兽获得"几乎无人能挡"溢价（×1.5），ATK≥8000获得"一击致命"溢价（×2.0）。VUL中高ATK/DEF带来的反向保护修正：ATK≥5000→对手只能用效果去除而非战斗→去除优先级折扣；DEF≥5000→"不可逾越之壁"→对手攻击路径被封锁
> ④**SUMMON_RULE自身规则特召路径枚举（SUMMON_RULE_SELF Summon Pathway）**建立（§2.2·§2.4·§4.1.1·P53-ARCH-9·~60+卡）——summon_origin_requirement枚举新增SPECIAL_SUMMONED_BY_OWN_RULE（通过自身的SUMMON_RULE文本特殊召唤），与RITUAL_SUMMONED/FUSION_SUMMONED等并列。PASSIVE/AUTO_APPLY效果的前置出场方式条件新增检测模式"这个方法特殊召唤的这张卡"→summon_origin_requirement=SPECIAL_SUMMONED_BY_OWN_RULE→效果价值×0.7（出场方式条件折扣）。ISD新增SUMMON_RULE_SELF出场路径分支——适用于"不能通常召唤。满足条件X才能特殊召唤"且非额外卡组怪兽（主卡组特殊召唤怪兽）的场景：ISD=3.0（基础值）+cost_difficulty（从SUMMON_RULE的cost估算）×2.0，与仪式召唤ISD（需仪式魔法+素材）平行但成本不同。此枚举补全了"无分类特殊召唤"（OCG规则书中分类のない特殊召喚）在框架中的空白
>
> **🟡 建模级修复 (4项)**：
> ⑤**SUMMON_RULE"解放的场合才能"文本模式识别**（§2.4.1.2·P53-FIX-1·~30+卡）——SUMMON_RULE判定正则从"必须用[方式]才能特殊召唤"扩展至同时识别"[动作]的场合才能特殊召唤"变体（如万物创世龙"解放的场合才能特殊召唤"）。新增正则：`把.{0,50}\]的场合才能特殊召唤`——匹配"的动作→解放"→才可特召"的常规SUMMON_RULE句式。"场合"在此上下文中不代表触发式效果（整句语义是"只有通过解放满足条件这一途径才能特殊召唤"），判定优先级：SUMMON_RULE检测中先检测"的场合才能特殊召唤"模式→若匹配且前面无"发动"关键词→归类为SUMMON_RULE而非ON_*触发式效果
> ⑥**PASSIVE效果隐式出场条件自动检测**（§2.3·§2.4·P53-FIX-2·~40+卡）——效果文本中"这个方法特殊召唤的这张卡的[属性]变成[值]"模式自动检测：提取"这个方法特殊召唤的"作为隐含的summon_origin_requirement=SPECIAL_SUMMONED_BY_OWN_RULE，效果自动标记为PASSIVE类（spell_speed=0，不进入连锁，持续适用）。此检测补齐了无"只要...存在"/"才能发动"/"时/场合"关键词但实际是永续效果的效果文本模式的判定空白。具体规则：当effect_text匹配"这个方法特殊召唤的这张卡"+数值变化动词（"变成"/"变为"）→trigger_condition=PASSIVE, summon_origin_requirement=SPECIAL_SUMMONED_BY_OWN_RULE, spell_speed=0, timing_window=1.0（持续适用，但×出场条件折扣0.7）, is_mandatory=True（自动适用，非玩家选择），不参与ON_*触发条件匹配
> ⑦**ATK+DEF同步设置的身板替代范式（Stat Replacement Paradigm）**（§3.2.1 K·§3.2.1 X·P53-FIX-3·~30+卡）——当同一Effect同时含ATK_BECOME和DEF_BECOME且两者目标值可提取时（如"攻击力·守备力变成10000"），此Effect不再作为两个独立原子分别计分，而是视为"身板替代型效果"：该效果本质上改写了卡的身板数据，应**替代**（而非叠加）BATTLE_STAT_VALUE的计算基础。处理方式：(1) 提取resolve_stat_atk和resolve_stat_def→计算stat_replacement_value=ATK_norm(resolved_atk)+DEF_norm(resolved_def)→此为"出场后的真实身板价值"；(2) BATTLE_STAT_VALUE在计算时检测stat_resolution_path→若存在→用stat_replacement_value替代原atk/def的归一化；(3) ATK_BECOME和DEF_BECOME原子不再独立贡献ICP（避免与BATTLE_STAT_VALUE的身板价值重复计算）。此范式防止万物创世龙ATK_BECOME×1+DEF_BECOME×1双重计值导致ICP溢出
> ⑧**ISD中SUMMON_RULE成本参与tribute_ease机会成本修正**（§4.1.1·P53-FIX-4·~30+卡）——tribute_ease公式扩展适用SUMMON_RULE场景：当C有SUMMON_RULE且成本为场上怪兽解放（COST_TRIBUTE_THRESHOLD或COST_TRIBUTE），tribute_ease公式中的"代替祭品"和"增加通召权"因子同样可用于降低SUMMON_RULE的实际解放成本。新增summon_rule_cost_ease = min(1.0, 0.15 + 0.3×(D中增加通召权卡数/40) + 0.6×(D中"可以作为N只解放"卡数/40) + 0.8×(D中能产生衍生物卡数/40))。与通常召唤的tribute_ease平行但基础值更低（0.15 vs 0.2），因为SUMMON_RULE的解放成本通常比上级召唤的祭品成本更重
>
> **🟢 精细化修复 (2项)**：
> ⑨**万物创世龙SUMMON_RULE成本精确估算**（§3.2.2·§4.1.1·P53-FIX-5·demo）——具体应用阈值收敛模型：threshold_type=ATK_DEF_SUM, threshold_value=10000, stat_pool=D中场上怪兽的ATK+DEF分布。N_expected=ceil(10000/3000)=4（默认D中怪兽ATK+DEF期望≈3000，覆盖下级~2800~3200）。若D中ATK+DEF中位数更高（如5000+）→N_expected降至2。cost_effective=-2.0×4=-8.0（基准），乘以availability_factor（解放目标需在场上→0.75）×condition_rarity_penalty（"ATK+DEF合计≥10000"→阈值型约束→+0.3修正）→最终≈-8.0×0.75×1.3=-7.8。此cost参与ICP的cost_atom计分和EFF分母计算，使万物创世龙的EFF能正确反映"极高成本→极低性价比"
> ⑩**BATTLE_STAT_VALUE对"?"ATK的推定值品质折扣**（§3.2.1 X·P53-FIX-6·~30+卡）——当使用stat_resolution_path推算"?"ATK卡的身板价值时，乘以resolution_probability反映"必须通过自身SUMMON_RULE成功出场才能获得该身板"的条件不确定性：P(resolution)=P(SUMMON_RULE条件可满足)×P(出场后在场上存活)。默认P(resolution)≈0.3~0.5（取决于成本难度）。stat_replacement_value最终乘以P(resolution)而非直接用满值，区别于"天生ATK=10000"的卡（无条件满ATK）。此折扣确保"条件性10000 ATK"（万物创世龙）与"无条件10000 ATK"（若存在）在身板价值上有本质区分
>
> 新增导航锚点：§3.2.2 COST_TRIBUTE_THRESHOLD（P53-ARCH-6）、§3.4.5 threshold_converge_cost（P53-ARCH-6）、§2.2 stat_resolution_path（P53-ARCH-7）、§3.2.1 X stat_resolution fallback（P53-ARCH-7）、§3.2.1 K ATK_BECOME None handling（P53-ARCH-7）、§3.2.1 X ATK非线性扩展（P53-ARCH-8）、§6.2 ATK extreme outlier OBB（P53-ARCH-8）、§6.3 ATK extreme outlier VUL（P53-ARCH-8）、§2.2 SPECIAL_SUMMONED_BY_OWN_RULE（P53-ARCH-9）、§2.4 SUMMON_RULE自身特召枚举（P53-ARCH-9）、§4.1.1 SUMMON_RULE_SELF ISD路径（P53-ARCH-9）、§2.4.1.2 SUMMON_RULE场合才能识别（P53-FIX-1）、§2.3 PASSIVE隐式出场条件检测（P53-FIX-2）、§3.2.1 K stat_replacement_paradigm（P53-FIX-3）、§3.2.1 X stat_replacement BATTLE_STAT（P53-FIX-3）、§4.1.1 summon_rule_cost_ease（P53-FIX-4）、§3.2.2万物创世龙阈值成本示例（P53-FIX-5）、§3.2.1 X resolution_probability折扣（P53-FIX-6）
>

## P52

> **最新更新 (P52)**：以「板块轰击者」全维度覆盖分析驱动的全面架构修复——
> 
> **🔴 架构级修复 (5项)**：
> ①**成本二维修正模型（Cost 2D Model）**建立（§3.2.2·§3.4.4·P52-ARCH-1·~1000+卡）——成本不再仅用`type×quantity×fixed_penalty`一维建模。新增availability_factor（成本载体可得性，∈[0,1]，基于cost_text中scope约束的条件概率）和synergy_potential（成本动作可触发D中其他卡的TI价值，∈[0,0.40]）。cost_effective = base_penalty × (1 + condition_rarity_penalty) × (1 - synergy_rebate)。CostAtom新增scope_constraints、availability_factor、synergy_rebate三个字段；新增cost_condition_rarity_penalty反映"需要场上恰好有特定类型卡"vs"手卡随时可支付"的本质差异
> ②**成本事件→TI匹配桥接层（Cost-to-TI Bridge）**建立（§5.2·§5.7·P52-ARCH-2·~200+卡）——cost动作注册为CostEvent纳入SYN/TI匹配系统：`C.costs[i] → CostEvent(type, target_scope) → D中其他卡的ON_*触发条件匹配`。板块轰击者的cost（送永续魔陷去墓地）→产生SEND_TO_GY事件→触发D中真龙永续魔陷的ON_SENT_TO_GY遗言。新增cost_event_to_trigger_map映射表，cost_synergy_bonus从仅计算"D中卡想做C的cost行为"扩展为完整的cost→TI事件链。CostAtom新增triggers_ti_events: List[TriggerEvent]字段
> ③**旧卡文本回退解析器（Legacy Text Fallback Parser）**建立（§2.6·P52-ARCH-3·~500+卡）——新增LegacyCostEffectParser在"才能发动"关键字缺失时，基于句号分隔+主语追踪+已知cost动词模式库（"送去墓地"、"解放"、"丢弃"、"除外"等）重建cost/effect边界。解析流程：主解析器（PSCT模式）→若cost_text为空且effect_text含已知cost动词→触发回退解析器→基于规则重建cost_text和effect_text。CostVerbPattern表收录12种常见cost动词及其默认cost类型映射
> ④**"成本即价值"型卡片正交建模（Cost-as-Effect Paradigm）**建立（§3.4.4·P52-ARCH-4·~100+卡）——引入cost_as_effect_flag标记"价值通过cost动作（而非effect产出）实现"的卡片。板块轰击者：effect(LP_DAMAGE 0.15~0.25)≈0价值，真正价值= cost(送永续魔陷→触发墓地遗言)。标记后：(1)cost_atom的synergy_rebate=0.8~1.0(cost=主要战略产出)；(2)TI匹配时cost权重≥effect权重；(3)角色分类从默认R0(Generic)变更为R21(SacrificeOutlet)。检测规则：effect产出价值<0.5 且 cost动作可通过TI桥接触发≥2个D中卡
> ⑤**文档←代码单向同步管线（Doc-Code Sync Pipeline）**建立（§2.0.1·P52-ARCH-5·全局）——定义框架文档中的枚举表（频率限制§2.5、触发条件§2.4、原子类型§3.2.1、cost类型§3.2.2、scope条件§3.1、角色类型§5.5）为Single Source of Truth。sync_check.py解析文档中各节枚举表的第一列（枚举值）作为隐式code_gen_ident，与代码中对应Enum成员名自动比对，输出缺失/冗余报告（sync_report.json）。支持三级(###)和四级(####)Markdown标题的自动定位，通过正则提取全大写枚举标识符跳过表头和假阳性行
>
> **🟡 建模级修复 (5项)**：
> ⑥**COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY成本类型**（§3.2.2·P52-FIX-1·~80+卡）——新增成本原子覆盖"把自己场上表侧表示的永续魔法/永续陷阱卡送去墓地"。base_cost=-2.0（介于COST_DESTROY_OWN(-1.2，破坏自己怪兽)和COST_SEND_SELF_TO_GY(-2.5，送自身)之间，反映牺牲持续价值流的永续卡比单次怪兽损失更重）。cost经济模型 = card_acquisition_cost(-1.0手卡) + activation_cost(-0.3占魔陷区) + foregone_future_value(-1.0×期望持续回合数)。若cost目标含"表侧表示"限定→额外×1.15（里侧卡不可用，可选池进一步缩小）。若含"永续魔法或者永续陷阱"限定→额外×1.12（仅永续类型，非全部魔陷）
> ⑦**LP_DAMAGE基准值按damage_amount缩放**（§3.2.1 P·P52-FIX-2·~300+卡）——LP_DAMAGE的base_value从固定0.5改为分段函数：damage≤500→0.18（500/8000=6.25%，微小影响），damage 500~1000→0.30，damage 1000~2000→0.50，damage 2000~4000→0.80，damage≥4000→1.0。修复LP_DAMAGE(500)=0.5系统性高估约177%的问题（0.5 vs 0.18）。考虑到板块轰击者最多2次×500=1000→取1000档位0.30。ATOM_BASE_VALUES表新增damage_amount_factor列。**（Phase B 裁决 2026-08-01：边界含混（`≤500` 与 `500~1000` 都含 500），以代码 `LP_DAMAGE_THRESHOLDS`（`probability_tables/threshold_estimates.py`）为准——500→0.30 档（500~999），并补 ≥5000→1.2 致命档。正文 §3.2.1 已按代码修正）**
> ⑧**成本目标scope约束纳入成本修正**（§3.2.2·P52-FIX-3·~200+卡）——CostAtom新增scope_constraints: List[ScopeCondition]字段，从cost_text中提取目标约束（如"表侧表示的永续魔法或者永续陷阱卡"→{CARD_TYPE: {CONTINUOUS_SPELL, CONTINUOUS_TRAP}, BATTLE_POSITION: FACEUP, CONTROL: OWN}）。cost_target_availability = product(各scope条件的候选池占比)。scope_constraints越窄→availability_factor越低→cost_condition_rarity_penalty越高
> ⑨**IGNITION效果"出场即用"VUL豁免**（§6.3·P52-FIX-4·~500+卡）——增加显式守卫逻辑：当Card的所有效果trigger_condition∈{IGNITION, CONDITIONAL_IGNITION_FROM_*}且无CompoundTrigger（无需存活到特定阶段），VUL中不再应用"场上生存性"维度的惩罚——怪兽被召唤后可立即发动效果兑现全部价值，对手即使战破它也无法阻止。VUL = gy_vul（仅墓地脆弱性，通用0.65×2.0≈1.3的基础威胁）。场上stat_vul_penalty=0，floodgate_flip_vul_penalty=0，对手去除威胁值×0.20（仅反制"召唤被无效"可影响IGNITION效果）。此修正同时防止VUL通过CompoundTrigger的survival链路错误影响IGNITION效果
> ⑩**EFF分母纳入成本可实现性折扣**（§7·P52-FIX-5·全局）——EFF公式扩展：raw_cost中新增conditional_cost_penalty项。conditional_cost_penalty = Σ(cost_effective × (1 - availability_factor))，反映"成本不是随时可支付"的经济代价。板块轰击者：cost(送永续魔陷)的availability_factor≈0.6（需要场上恰好有且愿意牺牲）→conditional_cost_penalty = -2.0 × (1-0.6) = -0.8。此项确保EFF正确反映"需前置条件的成本比无前置条件的成本更昂贵"
>
> **🟢 精细化修复 (5项)**：
> ⑪**R21 SacrificeOutlet角色类型**（§5.5·P52-FIX-6·~30+卡）——新增角色"永续魔陷牺牲引擎"(Continuous S/T Sacrifice Engine)。定义：以牺牲己方特定卡片类型/位置的卡为cost，通过cost事件触发D中其他卡正面效果的引擎件。角色判定条件：(1)cost动作产生特定TI事件（SEND_TO_GY/DESTROY/TRIBUTE等）；(2)C自身effect产出价值<1.0；(3)D中存在≥2张卡可被cost事件触发。与R1 Starter（自身展开起点）、R20 GenericMaterialFodder（被动素材件）的关键区别：SacrificeOutlet是主动牺牲他者来触发体系内连锁的引擎，价值=触发链条的传导效率
> ⑫**ACC条件维度纳入cost隐式前置条件**（§4.1·P52-FIX-7·~150+卡）——Conditions子维度新增cost_precondition_detection：扫描所有cost原子，提取其scope_constraints中"需场上存在特定卡"的隐式前提。若cost要求场上存在永续魔陷而D中永续魔陷密度<2→conditions折扣×0.70（条件难以满足）；密度2~5→×0.85；密度≥6→×0.95（几乎总是满足）。检测范围：COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY、COST_TRIBUTE（含scope）、COST_DESTROY_OWN（含scope）等所有要求场上目标的cost类型
> ⑬**TWICE_PER_TURN频率乘数显式化**（§2.5·P52-FIX-8·~150+卡）——TWICE_PER_TURN在§2.5频率枚举表中补充frequency_multiplier=×1.7。推理：介于ONE_TIME_USE(×1.0，每copy仅1次)和NO_RESTRICTION(×2.0，无限制)之间。公式=(1.0+1.7)/(2)=1.35→取1.7（偏向SOFT_OPT的×1.5加上"每copy可使用2次"的+0.2溢价）。同时补充OPT_OPPONENT_TURN乘数×1.35、SOFT_OPT_PER_EFFECT乘数×1.5、OR_OUTPUT_ONE_PER_TURN乘数×1.3。所有频率枚举在表中显式标注其乘数值
> ⑭**旧卡文本is_mandatory判定修正**（§2.6·P52-FIX-9·~500+卡）——在LegacyFallbackParser中，对无"可以"关键词的旧卡文本IGNITION效果，默认is_mandatory=False（可选发动）而非True。规则依据：OCG起动效果本质上是玩家选择是否发动的，旧卡文本使用陈述句（"给与对方500分伤害"）是措辞惯例而非必发约束。仅当触发条件为ON_*（被动触发）且无"可以"时默认is_mandatory=True。此修正消除旧卡~2%的mandatory_mult高估（×1.1→×1.0）
> ⑮**CostAtom.scope_constraints字段**（§3.2.2·P52-FIX-10·~200+卡）——CostAtom数据结构新增scope_constraints: List[ScopeCondition]，用于存储cost动作的目标筛选条件。与Effect的atom scope（效果目标范围）平行但语义不同：(1)atom scope影响"效果能给谁用"→影响quality_multiplier；(2)cost scope影响"费用能否支付"→影响availability_factor和cost_condition_rarity_penalty。提取流程复用§3.1的scope解析器，但额外标记source_location（cost目标必须在场上/手卡/墓地等）和quantity（需要多少张符合条件的目标）
>
> 新增导航锚点：§2.0.1 doc_code_sync（P52-ARCH-5）、§2.6 LegacyFallbackParser（P52-ARCH-3）、§3.2.2 COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY（P52-FIX-1）、§3.2.2 CostScopeConstraint（P52-FIX-3/10）、§3.2.1 LP_DAMAGE damage_amount scaling（P52-FIX-2）、§3.4.4 cost_as_effect_paradigm（P52-ARCH-4）、§3.4.4 cost_2d_model（P52-ARCH-1）、§4.1 cost_precondition_detection（P52-FIX-7）、§5.2 cost_event_TI_bridge（P52-ARCH-2）、§5.5 R21 SacrificeOutlet（P52-FIX-6）、§5.7 cost_synergy_chain（P52-ARCH-2）、§6.3 IGNITION VUL豁免（P52-FIX-4）、§7 conditional_cost_penalty（P52-FIX-5）、§2.5 TWICE_PER_TURN乘数（P52-FIX-8）、§2.6 旧卡is_mandatory修正（P52-FIX-9）
>

## P51

> **最新更新 (P51)**：以「娱乐伙伴 槌子巨象」全维度覆盖分析驱动的全面架构修复——
> 
> **🔴 架构级修复 (5项)**：
> ①**条件性通常召唤规则变更（CONDITIONAL_NORMAL_SUMMON_MODIFICATION）**建立（§2.4·§3.2.1·§4.1.1·P51-ARCH-1·~50+卡）——新增trigger_condition枚举覆盖"自己场上有「XX」卡2张以上存在的场合，这张卡可以不用解放作召唤"等条件性通常召唤手续变更；新增NORMAL_SUMMON_COST_REDUCTION原子类型（Z·base=1.8~2.5）建模自身祭品减免价值；ISD新增conditional_tribute_bypass因子——ISD不再纯静态，条件满足时从基础值跃升（如Lv6从7.0→10.0）乘以条件满足概率
> ②**条件性自身行为限制（PASSIVE_CONDITIONAL_SELF_RESTRICTION）**建立（§2.4·§3.2.1·§3.4.1·P51-ARCH-2·~120+卡）——新增PASSIVE子类型覆盖"自己场上没有其他的「XX」卡存在的场合，这张卡不能攻击"等条件性负面PASSIVE模式；新增SELF_BEHAVIOR_RESTRICTION原子类型（AA·子类型SELF_CANNOT_ATTACK/SELF_CANNOT_ACTIVATE/SELF_CANNOT_BE_USED_AS_MATERIAL）建模"通过满足正向条件来解除"的行为限制；VUL引入conditionally_passive_behavior_modifier——当C不能攻击时对手应对策略改变（可安全忽视→反而降低去除优先级→VUL反向修正）
> ③**跨效果约束传播层（Cross-Effect Constraint Propagation）**建立（§3.4.3·P51-ARCH-3·~300+卡）——新增cross_effect_constraint_layer在ICP聚合中扫描Card所有Effect，检测Effect[i]的限制产出→封锁Effect[j]触发条件的因果链；受约束Effect[j]的timing_window乘以constraint_satisfaction_discount（×0.0~×0.85）；detect_cross_effect_constraints()自动识别"攻击限制→攻击宣言触发失效"、"不能发动效果→ON_*触发失效"、"召唤限制→召唤触发失效"三类约束传播模式
> ④**ISD条件性出场成本因子（ISD Conditional Cost Factor）**建立（§4.1.1·P51-ARCH-4·~80+卡）——ISD公式从纯静态扩展为动态：ISD_effective = max(base_ISD, reduced_ISD × P(condition_met | D))，其中P(condition_met | D)基于D中字段卡密度、检索能力估算；与tribute_ease（D中他者支援）正交区分——conditional_cost_factor是"此卡自己帮自己"的维度
> ⑤**字段协同不对称性（Synergy Asymmetry）**建模（§5.6·P51-ARCH-5·~5000+卡）——trait_synergy不再对称计算"A与B同字段→互相加分"；新增passive_dependency_factor区分"需要字段队友才能发挥功能"的被动依赖型（×0.55~×0.80折扣，高风险依赖）与"为字段队友提供支援"的主动贡献型（×1.15~×1.30溢价，引擎价值）；引入causal_role_detection从效果文本自动判定卡在字段体系中的功能角色
>
> **🟡 建模级修复 (3项)**：
> ⑥**BOUNCE_MASS按目标卡片类型区分默认quantity**（§3.2.1 F·P51-FIX-1·~100+卡）——S/T-only→quantity=2.5（比怪兽-only的3.0更低，因S/T卡常里侧不可见且可重新盖放）；S/T+Monster→quantity=5.0；PENDULUM opponent→quantity自动+2（灵摆刻度永远在场）；里侧S/T被弹回→战略价值折扣×0.7（对方可重新盖放立即使用）
> ⑦**攻击宣言时"时"（WHEN）语境豁免**（§3.3·P51-FIX-2·~80+卡）——ON_ATTACK_DECLARED+timing_word=WHEN时，timing_word_multiplier从×0.9修正为×1.0。OCG规则下攻击宣言是一个不可分割的单一事件时点，"攻击宣言时"在此上下文中不会错过时点，WHEN惩罚（×0.9折扣）在此场景是过度惩罚
> ⑧**攻击宣言触发的物理频率上限**（§2.5·P51-FIX-3·~150+卡）——ON_ATTACK_DECLARED触发且无多攻能力的卡，默认每回合最多攻击1次→频率乘数自动修正为×1.2（上限1次/回合而非NO_RESTRICTION的×2.0）。仅当C有多次攻击能力（如"这张卡在同1次战斗阶段中可以作2次攻击"）时保留NO_RESTRICTION×2.0
>
> 新增导航锚点：§2.4 CONDITIONAL_NORMAL_SUMMON_MODIFICATION（P51-ARCH-1）、§2.4 PASSIVE_CONDITIONAL_SELF_RESTRICTION（P51-ARCH-2）、§3.2.1 NORMAL_SUMMON_COST_REDUCTION/Z（P51-ARCH-1）、§3.2.1 SELF_BEHAVIOR_RESTRICTION/AA（P51-ARCH-2）、§3.4.3 cross_effect_constraint_propagation（P51-ARCH-3）、§4.1.1 ISD conditional_cost_factor（P51-ARCH-4）、§5.6 synergy_asymmetry（P51-ARCH-5）、§2.5 ON_ATTACK_DECLARED物理频率（P51-FIX-3）、§3.3 WHEN攻击宣言语境豁免（P51-FIX-2）、§3.2.1 BOUNCE_MASS S/T quantity区分（P51-FIX-1）
>

## P50

> **上版更新 (P50)**：以「罪 虹龙」全维度覆盖分析驱动的状态约束架构修复——
> 
> **🔴 架构级修复 (6项)**：
> ①**状态约束层（State Constraint Layer）**建立（§2.4·§4.3·P50-ARCH-1·~400+卡）——新增FIELD_ARCHETYPE_LIMIT（字段级场上数量锁，如"「罪」怪兽在场上只能有1只"）和FIELD_STATE_CONSTRAINT类型体系，区分场域状态约束与玩家行为自肃；PASSIVE_CONDITIONAL_SELF_DESTROY（状态条件自毁，如"没有场地魔法→破坏"）作为一等公民建模；RULE_DESTROY子类型区分规则破坏与效果破坏
> ②**卡组建设层（Deckbuilding Layer）**建立（§9.5·P50-ARCH-2·~200+卡）——新增deckbuilding_constraint体系，建模"必须投入特定卡名到卡组"的成本（named_card_must_include）、卡位机会成本（slot_opportunity_cost）、同名卡投入上限；SUMMON_RULE中的指定卡名费用通过named_card_summon_cost参与ICP和EFF计算
> ③**NEGATIVE_AURA原子类型**（§3.2.1·P50-FIX-1·~80+卡）——覆盖"只要这张卡在怪兽区域存在，其他的自己怪兽不能攻击宣言"等光环型负面PASSIVE，含scope_factor（SELF_OTHER_MONSTERS/ALL_OTHER_MONSTERS）、duration_factor（WHILE_ON_FIELD）、strategic_mitigation（可主动解除折扣）三维建模
> ④**间接威胁路径（Indirect Threat Vector）**建模（§6.3·P50-FIX-2·~100+卡）——PASSIVE_CONDITIONAL_SELF_DESTROY的卡为对手创造额外去除路径（对手去除场地→C自毁），VUL新增indirect_removal_threat维度
> ⑤**字段互斥对trait_synergy的负向修正**（§5.6·P50-FIX-3·~50+卡）——当字段内存在"只能有N只表侧表示"约束时，同字段卡之间的overlap乘以field_slot_conflict_discount（×0.4~×0.7），反映共字段怪兽彼此竞争同一出场槽位的负协同
> ⑥**SUMMON_RULE成本参与EFF/ICP计算**（§3.4·§7·P50-FIX-4·~150+卡）——SUMMON_RULE不再被完全排除在ICP外，其资源成本通过named_card_summon_cost参与cost_atom计分和EFF分母计算
>
> **🟡 建模级修复 (4项)**：
> ⑦**conditional_negative_removability**弹性建模（§3.4.1·P50-FIX-5·~60+卡）——负面PASSIVE若可通过C自身其他效果主动解除（如效果③场地消失→C自毁→解除效果②攻击限制），获得战术弹性折扣（×0.7~×0.85），奖励嵌套设计
> ⑧**ATK价值的上下文折扣**（§3.4·§6.2·P50-FIX-6·~50+卡）——当C有NEGATIVE_AURA限制其他怪兽攻击时，ATK在OBB/SYN中的"多怪兽压制"价值乘以lone_attacker_discount（×0.65~×0.80），反映C从"额外打点"变为"唯一打点"的语义转变
> ⑨**ISD中同字段出场冲突修正**（§4.1.1·P50-FIX-7·~30+卡）——若场上已有同字段怪兽且字段含数量锁约束，第二只同字段怪兽的ISD乘以same_archetype_field_conflict_penalty（×0.0~×0.4）
> ⑩**COST_BANISH_FROM_DECK_NAMED**从卡组除外指定卡名的成本建模（§3.2.2·P50-FIX-8·~30+卡）——区别于COST_BANISH_DECK_TOP（里侧随机除外），指定卡名的表侧除外是确定性损失（若D中仅1张→永久损失），base_cost=-3.5（比COST_BANISH_DECK_TOP的-1.5更重）
>
> **🟢 精细化修复 (3项)**：
> ⑪PASSIVE负面效果的condition_satisfaction_probability（§3.4.1·P50-FIX-9·~40+卡）——"没有场地魔法→破坏"的条件满足概率影响ICP中负面价值扣减，不再当作无条件全场适用
> ⑫named_card_requirement_ISD_penalty（§4.1.1·P50-FIX-10·~30+卡）——SUMMON_RULE中需要指定卡名作为出场条件时，ISD折扣基于D中目标卡数量（0张→ISD=0，1张→×0.4，3张→×0.8）
> ⑬设计性负面区分"纯负面"和"可被自身体系利用的负面"（§3.4.1·P50-FIX-11·~30+卡）——负面效果若与C自身其他效果形成因果链（如自毁→触发墓地效果），design_cost×0.6折扣
>
> 新增导航锚点：§2.4 PASSIVE_CONDITIONAL_SELF_DESTROY（P50-ARCH-1）、§2.4 FIELD_ARCHETYPE_LIMIT（P50-ARCH-1）、§3.2.1 NEGATIVE_AURA（P50-FIX-1）、§3.2.2 COST_BANISH_FROM_DECK_NAMED（P50-FIX-8）、§3.4.1 conditional_negative_removability（P50-FIX-5/9/11）、§4.1.1 named_card_requirement_ISD_penalty（P50-FIX-10）、§4.1.1 same_archetype_field_conflict（P50-FIX-7）、§4.3 FIELD_STATE_CONSTRAINT（P50-ARCH-1）、§5.6 field_slot_conflict_discount（P50-FIX-3）、§6.3 indirect_removal_threat（P50-FIX-2）、§6.3 conditional_self_destruct_vul（P50-FIX-2）、§6.2 lone_attacker_discount（P50-FIX-6）、§7 summon_rule_cost（P50-FIX-4）、§9.5 deckbuilding_constraints（P50-ARCH-2）
>

## P49

> **上版更新 (P49)**：以淘气仙星·科尔奇卡全维度覆盖分析驱动的全面架构修复——
> 
> **🔴 架构级修复 (4项)**：
> ①效果发动源位置(activation_source)建模（§2.3·P49-FIX-1·~250+卡）——Effect新增activation_source字段（HAND/FIELD/GY/BANISH/EXTRA_DECK/PENDULUM_ZONE），从条件子句自动提取"这张卡在墓地存在的状态"→GY、"这张卡在除外状态"→BANISH等位置声明，影响VUL(墓地脆弱性替代场上脆弱性)、ISD(需先送墓路径)、DB(墓地反制窗口)
> ②非自身主语战斗破坏触发条件扩展（§2.4·P49-FIX-2·~150+卡）——新增ON_BATTLE_DESTROYED_MONSTER_ALL（"怪兽的战斗让怪兽被破坏时"/"怪兽战斗破坏怪兽时"）和ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER（"自己的「XX」怪兽的战斗让怪兽被破坏时"）两种非自身主语触发枚举，覆盖第12期OCG使役式措辞和字段约束scope变体
> ③ACC两段式出场路径建模（§4.1·P49-FIX-3·~80+卡）——activation_source∈{GY,BANISH}的卡需ISD_two_stage = ISD_stage1(上场) × gy_path_reachability(送墓路径可达性)，反映"上场→进墓→触发"的双阶段可达性要求
> ④召唤频率限制与效果频率限制分离（§2.5·P49-FIX-4·~40+卡）——Card新增summon_frequency_restriction字段，独立建模"1回合只能有1次特殊召唤"等召唤层面频率限制，与Effect.frequency_restriction分立；ISD计算中第二张同名卡的出场概率受此约束
> 
> **🟡 建模级修复 (4项)**：
> ⑤"那个效果"频率声明变体识别（§2.0/§2.5·P49-FIX-5·~25+卡）——新增FREQ_PER_EFFECT_THAT模板匹配"那个效果1回合只能使用1次"，等价于HARD_OPT_PER_EFFECT_SINGLE，指向单个编号效果的频率限制
> ⑥COST_BANISH_SELF按来源位置区分（§3.2.2·P49-FIX-6·~120+卡）——COST_BANISH_SELF_FROM_FIELD(-3.0) vs COST_BANISH_SELF_FROM_GY(-1.5)，反映从场上除外（活跃资源损失）vs从墓地除外（死资源，机会成本更低）的本质差异；新增"位置转移价值"建模——若GY→除外区可直接触发ON_BANISHED或配合除外区回收卡→额外修正+0.3~0.5
> ⑦designed_floater判定条件扩展（§6.3·P49-FIX-7·~40+卡）——原仅覆盖"自身被破坏→触发"模式，新增"低ATK→快速进墓→在墓地监视他人事件触发"模式（GY-watcher），判定条件从trigger∈被破坏类扩展至含SELF_IN_GY+非自身主语触发+低ATK<1500+正面产出
> ⑧LP_DAMAGE→ON_EFFECT_DAMAGE的TI映射补充（§5.2·P49-FIX-8·~60+卡）——atom_matches_trigger表新增LP_DAMAGE→ON_EFFECT_DAMAGE行，使烧血效果可触发D中监听"效果伤害"的卡
> 
> **🟢 精细化修复 (3项)**：
> ⑨BATTLE_REFERENCE scope识别明确化（§3.1·P49-FIX-9·~35+卡）——"以那1只破坏的怪兽为对象"等战斗上下文指代明确映射为BATTLE_REFERENCE ScopeCondition（quality=0.95），不尝试匹配CARD_TYPE/RACE等常规scope
> ⑩触发源字段scope约束quality_multiplier建模（§2.4.2·P49-FIX-10·~50+卡）——"自己的「淘气仙星」怪兽"在触发源约束中解析为ARCHETYPE scope（×0.65），区别于效果目标scope
> ⑪"怪兽的战斗让怪兽被破坏"OCG第12期标准措辞正则补充（§2.4·P49-FIX-11·~50+卡）——在ON_BATTLE_DESTROYED_MONSTER_ALL正则中同时覆盖直陈式"战斗破坏"和使役式"的战斗让...被破坏"两种句式
> 
> 新增导航锚点：§2.3 activation_source（P49-FIX-1）、§2.4 ON_BATTLE_DESTROYED_MONSTER_ALL/ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER（P49-FIX-2/11）、§2.5 FREQ_PER_EFFECT_THAT/SUMMON_FREQ（P49-FIX-4/5）、§3.2.2 COST_BANISH_SELF_FROM_FIELD/FROM_GY（P49-FIX-6）、§4.1 ISD_two_stage（P49-FIX-3）、§5.2 LP_DAMAGE→ON_EFFECT_DAMAGE（P49-FIX-8）、§6.3 GY-watcher designed_floater（P49-FIX-7）、§3.1 BATTLE_REFERENCE（P49-FIX-9）、§2.4.2 trigger_source_archetype_scope（P49-FIX-10）
>

## P48

> **上版更新 (P48)**：以薰风松鼠全维度覆盖分析驱动的系统性架构修复——
> 
> **🔴 架构级修复 (3项)**：
> ①被效果破坏触发条件正则句法泛化（§2.4·P48-FIX-1·~100+卡）——`被(?:对方)?的?效果破坏`→`被.{0,8}的?效果破坏`，覆盖"被卡的效果破坏"/"被怪兽的效果破坏"/"被魔法卡的效果破坏"等全部施动者名词变体
> ②不可逆离场触发物理一次性频率约束（§2.5·P48-FIX-3·~300+卡）——触发∈{ON_DESTROYED, ON_EFFECT_DESTROYED, ON_BATTLE_DESTROYED, ON_SENT_TO_GY, ON_BANISHED, ON_TRIBUTED, ON_USED_AS_MATERIAL}且效果不回收自身→frequency_multiplier自动降为×1.0
> ③ON_EFFECT_DESTROYED主动触发修正（§3.3·P48-FIX-5）——被效果破坏可通过己方效果主动触发（自毁→浮游链），PROACTIVE_TRIGGERS新增ON_EFFECT_DESTROYED×1.5、ON_DESTROYED×1.35
> 
> **🟡 建模级修复 (3项)**：
> ④设计性脆弱(designed_floater)建模（§6.3·P48-FIX-4·~200+卡）——触发=被破坏/送墓/除外+产出正面价值(特召/检索等)+低ATK→VUL不再过度惩罚，脆弱=设计意图非纯负面
> ⑤被动被破坏不提取DESTROY原子（§3.2.1 F·P48-FIX-6）——"被...破坏"为被动语态，非C对目标的主动去除动作，防止浮游卡被高估
> ⑥字段引用scope去重（§3.1·P48-FIX-8）——"名字带有「XX」"中「XX」仅标记为ARCHETYPE，不再重复添加EXACT_NAME（质量×0.90→×0.65，修正常见~20%高估）
> 
> **🟢 精细化修复 (2项)**：
> ⑦scope LEVEL"X星"格式支持（§3.1·P48-FIX-2·~50+卡）——覆盖"5星以上"/"4星以下"等数字前置+星+可选范围后缀的简短表达
> ⑧SELF_ONLY触发主语抑制（§3.1·P48-FIX-7）——"这张卡被破坏时从卡组特召XXX"中"这张卡"是触发主语，非特召目标，不再附着SELF_ONLY scope
> 
> 新增导航锚点：§2.4 P48-FIX-1（被效果破坏句法泛化）、§2.5 P48-FIX-3（不可逆离场频率）、§3.1 P48-FIX-2（LEVEL星格式）、§3.1 P48-FIX-7/8（SELF_ONLY/字段去重）、§3.2.1 F P48-FIX-6（被动破坏过滤）、§3.3 P48-FIX-5（主动触发修正）、§6.3 P48-FIX-4（designed_floater）
>

## P47

> **上版更新 (P47)**：巳剑之尊麁正全维度覆盖分析驱动的7项系统性修复——
> 
> **🔴 架构级修复 (3项)**：
> ①AlternativeTrigger双事件OR触发结构（§2.4.3·P47-GAP-1·~200+卡）——替代单枚举trigger_condition，支持"召唤·特殊召唤的场合或者被解放的场合"等双事件OR模式
> ②PASSIVE_SUBSTITUTE触发条件枚举（§2.3·P47-FIX-2·~80+卡）——代破效果专用枚举，区分于ON_DESTROYED触发式枚举
> ③代破"解放"关键词正则补充（§3.2.1 S·P47-FIX-3）——覆盖"可以作为代替把场上的这张卡解放"等解放型代破文本
> 
> **🟡 建模级修复 (3项)**：
> ④代破scope四层复合建模：RACE + OWN + self_excluded + CARD_TYPE:MONSTER（§3.2.1 S·P47-FIX-4）
> ⑤VUL自愿牺牲修正因子（§6.3·P47-FIX-5）——代破导致主动离场→VUL反向修正+0.3~0.5
> ⑥RESOURCE_BOUNDED与HARD_OPT频率min规则（§2.5·P47-FIX-6）——代破独立路径的频率乘数受HARD_OPT_PER_EFFECT约束
> 
> **🟢 精细化修复 (1项)**：
> ⑦resolve_mid_dot触发条件上下文保护（§3.3.1·P47-FIX-7）——防止"召唤·特殊召唤"被错误拆分为两个独立trigger
> 
> 新增导航锚点：§2.4.3 AlternativeTrigger（P47-GAP-1）、§2.3 PASSIVE_SUBSTITUTE（P47-FIX-2）、§3.2.1 S 解放代破/四层scope（P47-FIX-3/4）、§6.3 self_sacrifice_vul_modifier（P47-FIX-5）
>

## P46

> **上版更新 (P46)**：巳剑劝请二次覆盖验证驱动的8项文本解析层修复 + §2.0 OCG标准措辞模板表（架构性改造）——
> 
> **🔴 高优先级修复 (3项)**：
> ①频率声明自指格式剥离支持（P46-GAP-1·~50+卡）
> ②CHOOSE_ONE关键词"选1个适用"变体识别（P46-GAP-2·~20+卡）
> ③条件性CHOOSE_ONE升级"选两方适用"建模（P46-GAP-3·ConditionalChoiceUpgrade）
> 
> **🟡 中优先级修复 (3项)**：
> ④自我LP伤害SELF_LP_DAMAGE原子类型（P46-GAP-4·~30+卡）
> ⑤"不能直接攻击"vs"不能攻击"语义区分（P46-GAP-5·RIDER_CANNOT_DIRECT_ATTACK）
> ⑥可选替代激活费用建模（P46-GAP-6·OptionalAlternativeActivationCost）
> 
> **🟢 精细化修复 (2项)**：
> ⑦RIDER_CANNOT_ATTACK贪婪匹配修复（P46-ISSUE-1）
> ⑧HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF频率扩展（P46-ISSUE-3）
> 
> **🏗️ 架构性改造**：
> §2.0 OCG标准措辞模板表（P46-ARCH-1·集中化正则管理）
> 

## P45

> **上版更新 (P45)**：系统性全维度修复——基于全卡池审计+深度分层抽样+巳剑之勾玉卡片验证的39项综合修复轮：
> 
> **🔴 高优先级GAP修复 (10项)**：
> ①RITUAL_SUMMON独立原子类型（§3.2.1 E4·base=1.8~2.0，~180卡，80%估值偏差修复）
> ②●bullet子项CHOOSE_ONE解析规则（§2.6规则9·~400+卡，防止双倍计值）
> ③ON_DESTROYED/ON_SENT_TO_GY owner细分（§2.4.0.3·~200卡，对方/己方语义区分）
> ④二重怪兽双态建模（§3.2.1 X2 Gemini·~80卡，ISD/ICP/VUL双态切换）
> ⑤同盟怪兽装备双重身份（§3.2.1 H4 Union·~88卡，装备态留场/代破）
> ⑥陷阱怪兽双重卡片类型（§2.2 card_type扩展·~50卡，陷阱+怪兽双身份）
> ⑦NEGATE发动位置区分（§3.2.1 G negate_source_location·~100卡，手卡/场上/墓地不同窗口）
> ⑧可变数量费用期望值估算（§3.2.2 COST_TRIBUTE_VARIABLE·~150卡）
> ⑨软费用机制→SYN迁移（§3.2.2·§5.2 cost_synergy_bonus·~500卡，消除双重计数）
> ⑩CHOOSE_ONE各选项可用概率建模（§3.3 P(option_usable)·~400卡）
> 
> **🟡 中优先级GAP修复 (10项)**：
> ⑪ANTI_CHAIN反制免疫原子类型（§3.2.1 Y·~15卡，base=3.0~4.0）
> ⑫TRIBUTE_IMMUNE保护子类型（§3.2.1 H·~20卡，解放免疫base=1.5）
> ⑬"才能发动。选"非取对象判定扩展（§3.2.1 F·~30卡）
> ⑭"那之后，可以"可选后续拆分（§2.6规则5a扩展·~50卡）
> ⑮超量叠放召唤替代ISD路径（§4.1.2 XYZ_CHANGE_PATH·~40卡）
> ⑯Toon怪兽ISD/OBB机制（§4.1.1 Toon·~40卡）
> ⑰cost/effect边界无"才能发动"歧义（§2.6规则10·~30卡）
> ⑱指示物驱动动态ATK/DEF估算（§3.2.1 K3 CounterATK·~150卡）
> ⑲SEARCH_ACC卡片类型scope精确匹配（§4.2 CARD_TYPE_filter·~500卡）
> ⑳仪式素材来源受限ISD修正（§4.1.1 ritual_source_restriction·~100卡）
> 
> **🟢 精细化修复 (6项)**：
> ㉑is_targeting在bullet子项上的附着粒度（§3.2.1 F·§3.3）
> ㉒模态灵活性溢价flexibility_bonus（§3.3 CHOOSE_ONE_flex·+0.3~0.5）
> ㉓对方回合惊喜/干扰溢价opponent_turn_surprise（§3.3·§6.1 DB·×1.10~1.15）
> ㉔双方主要阶段timing_window精细化（§3.3·§2.4 双方MP窗口）
> ㉕频率限制聚合min规则澄清（§2.5·HARD_OPT+ONE_TIME_USE取min）
> ㉖PASSIVE区域失效场景补充（§2.4 PASSIVE·DIV-5）
> 
> **新增导航锚点（P45）**：
> §3.2.1 E4 RITUAL_SUMMON（P45-GAP-RITUAL）、§2.6规则9 ●bullet CHOOSE_ONE解析（P45-GAP-BULLET）、
> §2.4.0.3 ON_DESTROYED owner细分（P45-GAP-OWNER）、§3.2.1 X2 Gemini双态（P45-GAP-GEMINI）、
> §3.2.1 H4 Union装备态（P45-GAP-UNION）、§2.2 TrapMonster双重类型（P45-GAP-TRAPMON）、
> §3.2.1 G negate_source_location（P45-GAP-NEGLOC）、§3.2.2 COST_TRIBUTE_VARIABLE（P45-GAP-VARCOST）、
> §3.2.2 cost_synergy_migration（P45-DIV-SOFTCOST）、§3.3 P(option_usable)（P45-GAP-CHOOSE）、
> §3.2.1 Y ANTI_CHAIN（P45-GAP-ANTICHAIN）、§3.2.1 H TRIBUTE_IMMUNE（P45-GAP-TRIBUTEIMM）、
> §4.1.2 XYZ_CHANGE_PATH（P45-GAP-XYZCHANGE）、§4.1.1 Toon/ritual_source（P45-GAP-TOON/RITUALSRC）、
> §3.2.1 K3 CounterATK（P45-GAP-COUNTERATK）、§4.2 SEARCH_ACC card_type_filter（P45-GAP-SEARCHCARD）、
> §3.3 CHOOSE_ONE flex_bonus（P45-DIV-FLEX）、§3.3 opponent_turn_surprise（P45-GAP-SURPRISE）、§2.5 freq_agg_min（P45-DIV-FREQ）
>

## P43

> **上版更新 (P43)**：以灵魂鸟-巫鹤二次覆盖验证驱动的闭环修复——
> GAP修复 (2项)：TRIGGER_SOURCE_SCOPE触发源约束类型新增——按触发源怪兽的能力标签/种族/属性过滤触发事件（§2.4.2·GAP-1）、Spirit怪兽ISD循环出场成本折扣×0.80（§4.1.1·GAP-2）
> DIV修复 (1项)：self_excluded在触发层面的语义澄清——区分触发源排除与原子目标排除的附着位置与乘数差异（§2.4.2·§3.1·DIV-1）
> 澄清 (1项)：CompoundTrigger survival_VUL联动与timing_window_multiplier交互规则显式化（§2.4.1·ISSUE-1）
>

## P42

> **上版更新 (P42)**：以灵魂鸟-巫鹤全维度覆盖分析驱动 + OCG规则书合规审计驱动的系统性修复——
> GAP修复 (5项)：CompoundTrigger"自身召唤·反转+结束阶段"复合模式映射补全（§2.4.1）、"不能特殊召唤"前导剥离规则扩展（§2.6）、SELF_IN_MONSTER_ZONE TriggerConstraint新增（§2.4.2）、SELF_EXCLUDED scope通用排除修饰器（§3.1）、Spirit回手物理频率约束自动修正（§2.5·Spirit专属）
> DIV修复 (2项)：Spirit机制性回手语境豁免折扣（§3.4.1）、低ATK自发离场怪兽VUL wait_strategy反向修正（§6.3）
> CR修复 (2项·合规审计)：spell_speed白名单系统性错误修正——怪兽诱发效果恢复为SS1默认（§2.3.1·CR-1）、之际timing_word双重惩罚修正→×1.0（§3.3·CR-2）
> 基础设施 (1项)：Card对象cannot_be_special_summoned标记位（§2.2·§9.4）
>

## P41

> **上版更新 (P41)**：以灵魂鸟神-彦孔雀全维度覆盖分析驱动的11项系统性缺口修复——效果文本推断is_spirit规则（P41-2·ABILITY scope补全·§2.2）、"选...回到手卡"非取对象BOUNCE判定修复（P41-3·§3.2.1 F）、SELF_RETURN_TO_HAND原子类型负收益建模（P41-4·§3.2.1新增）、仪式ISD双通道解放资源路径（P41-5·墓地除外替代·§4.1.1）、VUL自发离场时间脆弱性（P41-6·§6.3）、"最多N"上下界天花板评分机制（P41-7·§3.2.1 C/F）、RIDER_IGNORE_SUMMON_COND冗余检测（P41-8·§3.2.1）、CompoundTrigger存活概率与VUL联动（P41-9·§2.4.1）、Token→仪式解放闭环SYN/TO建模（P41-10·§5.5）、仪式召唤出场前干扰窗口DB建模（P41-11·§6.1）、能力标签矛盾检测规则扩展（P41-12·§5.6）。
> 新增导航锚点（P43）：§2.4.2 TRIGGER_SOURCE_SCOPE（P43-GAP-1）、§2.4.2 trigger_source_self_excluded（P43-DIV-1）、§3.1 self_excluded触发vs原子层面（P43-DIV-1）、§4.1.1 Spirit怪兽ISD折扣（P43-GAP-2）、§2.4.1 CompoundTrigger timing_window交互（P43-ISSUE-1）
>
> 新增导航锚点（P41）：§2.2 效果文本is_spirit推断（P41-2）、§3.2.1 F 非取对象选回判定（P41-3）、§3.2.1 SELF_RETURN_TO_HAND（P41-4）、§4.1.1 仪式双通道解放（P41-5）、§6.3 自发离场脆弱性（P41-6）、§3.2.1 上下界评分（P41-7）、§3.2.1 IGNORE_SUMMON_COND冗余检测（P41-8）、§2.4.1 survival_VUL联动（P41-9）、§5.5 Token仪式闭环（P41-10）、§6.1 仪式出场前干扰（P41-11）、§5.6 能力标签矛盾扩展（P41-12）
> 注：原覆盖分析中识别的"setcode=0导致字段失效"不是框架缺口——框架设计原则规定字段只从setcode查，查不到即无字段。灵魂鸟系列setcode全为0是数据库数据问题，不应在框架内做启发式推断。
>

## P40

> **上版更新 (P40)**：以杀人蜂二次覆盖验证驱动的3项缺口修复——ATK归一化表1300边界阶梯跃迁平滑化（P40-1·1.8×→1.40×）、EFF维度Lv1~4通常怪兽性价比区分度修复（P40-2·stat_opportunity_cost因子）、R20 TI/TO因果匹配补充建模（P40-3·双向协同路径）。
> 新增导航锚点：§3.2.1 X ATK细粒度（P40-1）、§7 EFF性价比区分度（P40-2）、§5.5 R20 TI/TO补充（P40-3）
>

## P39

> **上版更新 (P39)**：完整缺口修复轮——基于钢铁巨神像全维度覆盖分析的9项系统性修复（详见 normal_monster_coverage_analysis.md），含VUL最优表示形式策略模型（P39-1）、SEARCH_ACC MONSTER_CARD_TYPE枚举映射修复（P39-2）、ATK归一化表中值区细粒度拆分（P39-3）、ISD tribute_ease机会成本因子（P39-4）、level_tribute_penalty ICP→EFF迁移消除双重扣分（P39-5）、DB零自肃概率期望阈值（P39-6）、ACC需求驱动可达性维度（P39-7）、墓地脆弱性全怪兽扩展（P39-8）、祭品/解放术语映射表（P39-9）。
> 新增导航锚点：§3.2.1 X ATK细粒度（P39-3）、§4.2 MONSTER_CARD_TYPE枚举映射（P39-2）、§4.2 demand_driven_accessibility（P39-7）、§4.1.1 tribute_ease机会成本（P39-4）、§6.3 最优表示形式（P39-1）、§6.3 墓地脆弱性全怪兽扩展（P39-8）、§6.4 概率期望阈值（P39-6）、§2.1 术语映射表（P39-9）
>

## P38

> **上版更新 (P38)**：通常怪兽评分语义重构——ICP基线从硬编码5改为dynamic_body_baseline(C)按等级分档（I1修复），
> ATK/DEF归一化表在低值区增加细粒度子档（G1修复·500~999和<500两档拆分），
> LEVEL归一化表拆分Lv1(0.5)和Lv2(0.3)以区分Lv1的专属支援路径（G2修复），
> quality_multiplier新增DEF偏离度维度与ATK偏离加权综合（I5修复），
> archetype_belonging_bonus和trait_icp_bonus从ICP移至SYN trait_synergy（G6/I3修复），
> zero_self_restriction_bonus从ICP移除→DB改为not_applicable中性标记→MAT新增环境修正因子（I2/I4修复），
> R20 GenericMaterialFodder新增分层通常怪兽专用支援卡价值+不可替代专用目标溢价（G3/G4修复），
> G5再分析·Lv1专属路径不需要特殊处理——SEARCH_ACC的通用范围匹配已自然覆盖LEVEL_EXACT scope（逐条分析：§4.1.1 ISD澄清、§4.2 SEARCH_ACC显式LEVEL_EXACT示例）；
> 导航锚点：§3.2.1 X BATTLE_STAT_VALUE（G1/G2/I5）、§3.4.3 NORMAL_MONSTER_ICP（I1/I3/G6）、
> §4.1.1 ISD G5澄清、§4.2 SEARCH_ACC LEVEL_EXACT示例（G5）、§5.5 R20 GenericMaterialFodder（G3/G4）、
> §5.6 trait_synergy（I3/G6移动项）、§6.1 DB（I2）、§6.4 MAT环境修正因子（I4）
>

## P37

> **上版更新 (P37)**：通常怪兽系统性覆盖修复——新增 BATTLE_STAT_VALUE 原子类型（X）为所有怪兽的 ATK/DEF/等级提供 ICP 贡献；
> 新增 NORMAL_MONSTER_ICP 替代计算路径——当 monster_type==NORMAL 时基于 stat 统计基线自动启用；
> OBB 新增战斗去除路径——若 C.ATK ≥ O_j.ATK 且 O_j 无战破免疫则计入压制得分；
> EFF 分母新增显式祭品成本 COST_TRIBUTE_FOR_NORMAL_SUMMON；
> ISD 新增"出场后最小预期收益"修正——ICP≈0 的卡 tribute_ease 下调；
> DB 新增通常怪兽"天生免疫效果无效化"隐式评估；
> VUL 新增 DEFENSIVE_BURDEN 对称维度——高 ATK 带来的防御负担建模；
> SYN 角色体系新增 R20 GenericMaterialFodder（泛用素材件）；
> ICP 聚合新增 ZERO_SELF_RESTRICTION 天然无自肃加分；
> 触发条件枚举新增 UNKNOWN/NONE 回退类型——风味文本等不可解析效果的正确 fallback；
> 效果分段新增通常怪兽风味文本跳过规则——monster_type==NORMAL 且处理怪兽效果文本时直接跳过 Effect 生成（无条件 return []，不依赖关键词预扫描）；
> 框架可观赏性：新增导航锚点 §3.2.1 X BATTLE_STAT_VALUE、§3.4.3 NORMAL_MONSTER_ICP、§5.5 R20 GenericMaterialFodder、§6.3 DEFENSIVE_BURDEN
>

## P36

> **上版更新 (P36)**：系统性缺口修复——覆盖"自毁→墓地触发"设计的完整建模路径（基于废铁金刚抽检分析）；
> 物理一次性修正白名单扩展至 ON_SUMMON / ON_NORMAL_SUMMON（GAP-MEDIUM扩展）；
> 新增 DESTROYED_BY_ARCHETYPE_EFFECT TriggerConstraint——"被名字带有「XX」的卡的效果破坏"约束的专用建模（GAP-CRITICAL）；
> 新增 EXCLUDE_EXACT_NAME scope 修饰器——"除了「XX」以外"的排除语义建模；
> 墓地触发回收效果的物理频率约束——NO_RESTRICTION 自动降级为 ×1.5（SOFT_OPT等效）；
> ISD 出场即自毁折扣建模——自毁型怪兽的"在场价值=0"修正（×0.65~×0.80）；
> VUL 出场即自毁豁免 + 墓地状态脆弱性子系统——自毁怪兽跳过场上脆弱性，转入墓地脆弱性维度；
> 跨效果因果链扩展——自毁→墓地触发因果链 bonus（+0.35~+0.50，含精密字段约束溢价）；
> 设计性负面效果净收益建模（§3.4.1）——统一量化"为正面效果付出的设计成本"；
> 资源转换效率模型（§3.4.2）——"付出→收益"链条的投入产出比度量；
> ICP 聚合公式新增 self_destruct_design_cost 和 resource_conversion_bonus 位；
> 框架可观赏性：新增导航锚点 §2.4.2 DESTROYED_BY_ARCHETYPE_EFFECT、§3.4.1~§3.4.2、§4.1.1 自毁 ISD 折扣、§6.3 墓地脆弱性
>

## P34

> **上版更新 (P34)**：LOCK_ACTIVATE 原子粒度拆分——LOCK_ACTIVATE_SPELL / LOCK_ACTIVATE_TRAP / LOCK_ACTIVATE_SPELL_TRAP 三态建模，修复「宣言单一卡种类封锁」被高估为「魔法·陷阱全封」的粒度问题（GAP-1）；
> LOCK 新增 activation_window 字段——区分「全回合无条件封锁」与「仅在自己怪兽攻击时生效」的条件性LOCK窗口，防止 2~3 倍高估（GAP-2）；
> 新增「宣言选择（DECLARATION_CHOICE）」机制——对「宣言卡的种类（怪兽·魔法·陷阱）」等运行时三选一模式建模，LOCK 价值取 max(各选项) 而非求和，配合 CHOOSE_ONE_PER_TURN 频率限制形成完整的选择计量体系（GAP-3）；
> 新增 NAME_CHANGE 原子类型（W）——覆盖卡名变更效果（含持续时间、scope 限定、字段内协同等维度的完整建模），填补效果②完全无法计分的严重缺口（GAP-4·CRITICAL）；
> NAME_CHANGE 与 HARD_OPT 绕过联动——变名后可规避 HARD_OPT 限制的战略价值纳入 SYN 协同路径（GAP-5）；
> 框架可观赏性全面提升：新导航锚点、原子类型字母序列 W 补全、LOCK 枚举值快速索引更新
>

## P33

> **上版更新 (P33)**：NEGATE_EFFECT 新增 duration 自动推断规则（OCG规则书 §3.2.3/§3.2.5 依据）——
> 诱发效果（trigger_condition∈{ON_*, CONDITIONAL_IGNITION_*}）产生的无持续时间关键词「无效」→ 自动推断为永久无效 NEGATE_EFFECT_PERMANENTLY (base=3.0)；
> 此前 G6 标记的"duration推断缺失"从低严重度可接受 → 实际是高估了风险——规则书澄清后永久无效才是正确解读，修复后base_value从2.5修正为3.0
>

## P32

> **上版更新 (P32)**：spell_speed 推演规则1关键词检测从"回合"扩展为"回合/阶段/步骤"通配模式——
> 覆盖「自己·对方的主要阶段才能发动」等非回合关键词的 Quick Effect 检测（G1·P1）；
> ON_USED_AS_MATERIAL timing_window_multiplier 在 §3.3 时机窗口表显式补全——0.45，含可主动触发修正规则与 SUMMON_TYPE_FILTER 联动（G2·P2）；
> PLACE_CARD_TO_FIELD 新增 placement_face_down_multiplier——区分「盖放」与「表侧表示放置」的延迟使用机会成本（G3）；
> SUMMON_TYPE_FILTER TriggerConstraint 扩展覆盖 ON_USED_AS_MATERIAL——素材触发+召唤方式双重过滤的复合 timing_window 建模（P3）
>

## P31

> **上版更新 (P31)**：新增 LOCK_DECK_TO_GY 原子类型——「卡组送墓封锁（Mill Lock）」，含提取正则与范围修饰符（GAP-1·GAP-2）；
> MILL 提取增加否定词前置检测——防止"不能从卡组把卡送去墓地"被误匹配为正向 MILL（RISK-1）；
> VUL 增加 Floodgate-PASSIVE 怪兽翻转连锁脆弱性建模——低 DEF + PASSIVE 封锁卡被翻转→失效→战破的复合风险（DISC-1）；
> LOCK 枚举值快速索引追加 LOCK_DECK_TO_GY
>

## P30

> **上版更新 (P30)**：PASSIVE 永续效果 frequency_multiplier 显式拦截为 ×1.0（GAP-1）；
> ON_DAMAGE_STEP 子类型 spell_speed 继承链澄清（GAP-2）；
> COST_DETACH_XYZ_MATERIAL_MULTI「任意数量」期望策略估值模型（GAP-3）；
> BATTLE_REFERENCE 战斗上下文指代 ScopeCondition 类型（GAP-4）；
> SELF_MONSTER_IN_BATTLE / EXCLUDES_SELF_AS_PARTICIPANT TriggerConstraint（GAP-5）；
> RESOURCE_BOUNDED 自检范围扩展至全部素材/指示物消耗效果（GAP-6）；
> 效果间共享资源池竞争 ICP 聚合折扣建模（ISSUE-1）；
> VUL 计算纳入 PASSIVE ATK 增益有效 ATK（ISSUE-2）；
> ISD specificity 固定等级密度分化修正——低等级（Lv1-2）额外折扣（ISSUE-3）；
> timing_word IGNITION 语义显式澄清为 ×1.0（ISSUE-4）；
> 框架可观赏性全面提升：新导航锚点、枚举值快速索引更新、视觉分隔线统一
>

## P29

> **上版更新 (P29)**：「此外」连接词语义分段——无编号效果文本按「此外」拆分为多个独立 Effect（缺口1）；
> EQUIP_FROM_FIELD_TO_SELF / EQUIP_TRANSFER 装备卡转移原子类型（缺口2）；
> UNAFFECTED_BY_SPECIFIC_CARD 卡名级针对性效果免疫抗性类型（缺口3）；
> VUL 条件性保护动态脆弱性折扣建模（缺口4）；
> 规则性装备上限声明预处理剥离（缺口5）；
> FIELD_HAS_SPECIFIC_CARD 场上存在特定卡名约束类型（缺口6）
>

## P28

> **上版更新 (P28)**：四种额外卡组素材行正则全覆盖——链接/融合/同调/超量素材行前缀（种族/属性/字段/排除词）盲区修复（GAP-1·系统性缺口）、
> ON_DESTROYED / ON_SENT_TO_GY / ON_LEAVE_FIELD timing_window_multiplier 补全（GAP-2）、
> 纯种族约束 specificity 枚举值补全（GAP-3）、USE_RESTRICTION 时效维度 duration 字段（ISSUE-1）、
> LINKED_ZONE quality 空间约束 vs 目标约束惩罚分化（ISSUE-2）、
> LEVEL_EXACT 精确等级 scope 质量乘数分化（ISSUE-3）、
> DB 死后拉怪补偿威慑 on_destruction_compensation 建模（ISSUE-4）、
> SYN 链接箭头自我利用自协同 bonus（ISSUE-5）、
> 框架可观赏性强化：视觉分隔线统一、新章节导航锚点、枚举值快速索引
>

## P26

> **上版更新 (P26)**：ON_FLIP 经典反转加触发条件（G2修复）、ON_FLIP_SUMMON / ON_FLIP 的 timing_window_multiplier 补全（G3修复）、
> ATTACK_LOCK_TARGET 单点攻击封锁原子类型（G1修复）、FLIP→PASSIVE 复合模式 triggered_passive 字段（I1修复）、
> FLIP 怪兽 frequency_multiplier 自动修正 ×1.5（I2修复）、FLIP 怪兽 ISD ×0.75 修正（I3修复）、
> "永续"关键词 duration 提取覆盖（I4修复）、FLIP 格式 timing_word 硬编码为 IF 语义（I5修复）
>

## P25

> **上版更新 (P25)**：SS_SELF_FROM_BANISH 原子类型新增（GAP-4）、代破正则扩展含来源位置（GAP-1）、
> 代破 source_locations 字段与手牌惊喜溢价（GAP-2/ISSUE-1/ISSUE-5）、代破 scope 联动解析（GAP-3/ISSUE-2）、
> ON_BANISHED 子类型拆分 FROM_HAND/FROM_GY/FROM_HAND_GY/FROM_FIELD/FROM_DECK（GAP-5）、
> 自设置链条代破→除外触发检测（ISSUE-4）、ISD 多步出场路径建模（ISSUE-3）、
> LEVEL_CHANGE 同调等级对齐 SYN 协同（ISSUE-6）、代破 scope 保护范围解析联动
>

## P24

> **上版更新 (P24)**：CONDITIONAL_SS_FROM_HAND 扩展正则覆盖无"在手卡存在"模式（G10·P4扩展）、
> TRIBUTE_SUBSTITUTE_DOUBLE 原子类型与 USE_FACILITATION 触发条件（G11·M1·M2）、
> named_references 字段名/卡名消歧机制（G12·M3）、SS_SELF 隐式频率折扣（G13·P7）、
> tribute_ease 正则扩展捕获"作为N只解放"模式（G14·P9）、
> COND→timing_window 条件联动折扣（G15·M5）、R19 TributeFodder 祭品提供件角色（G16·M4）、
> 框架可观赏性全面提升：表格对齐、分节视觉分隔、枚举值系统化标注
>

## P23

> **上版更新 (P23)**：PLACE_CARD_TO_FIELD 原子类型（G1）、SELF_SPECIAL_SUMMONS_EXACT_NAME 触发条件（G2）、
> TriggerConstraint SELF_IN_GY/SELF_IN_BANISH（G3）、ON_TARGETED 子类型拆分（G4）、
> EXACT_NAME scope 在 SS 中的 quality_multiplier（G5）、指名关联参考图机制（G6）、
> cost 复用效率建模（G7）、TUNER ISD 加成（G8）、前导句剥离正则补全（G9）、
> 复合来源 cost min 逻辑澄清（P1）、统一 "·" 消歧函数 resolve_mid_dot()（P2）、
> WHEN 惩罚按 sub_type 拆分（P3）、IGNITION vs CONDITIONAL_IGNITION_FROM_HAND 边界澄清（P4）、
> 隐式自设置链条 bonus（P5）
>

## P22

> **上版更新 (P22)**：链接怪兽素材行剥离正则（GAP-1扩展）、RELATION_DIFFERENT_NAME 关系性约束（GAP-1扩展）、
> "再"发动时状态条件消歧（ISSUE-1扩展）、P(互相连接)默认估算模型（ISSUE-1扩展）、
> CARD_TYPE 子类型质量乘数分化、独立模式战斗保护 base_value=2.5、
> R18 LinkClimber 链接攀爬中转件角色、TO 间接链接素材供给协同、
> VUL 链接状态动态修正、额外卡组泛用性分化卡位成本（Issue 13）
>

## P21

> **上版更新 (P21)**：融合素材行剥离（GAP-1）、素材条件增强 ConditionalEnhancement 建模（GAP-2）、
> ON_EFFECT_DAMAGE 触发枚举（GAP-3）、"再"语义消歧（ISSUE-1）、MONSTER 约束质量乘数（ISSUE-2）、
> LP_DAMAGE 动态值估算（ISSUE-5）、COND 素材条件扣分（ISSUE-7）、R17 FusionPayout 角色（ISSUE-8）、
> 隐式时序依赖检测（REMOVAL→LP_DAMAGE_EQUAL_TO_ATK）、单素材多约束 composite specificity 公式
>

## P20

> **上版更新 (P20)**：条件分支 ● 子项解析（ConditionalAtomGroup）、SEARCH_BY_MONSTER_CARD_TYPE 子类型、
> 自我检索闭环检测与 TO 加分、DESTROY owner 维度（双方/己方/对方破坏区分）、
> 灵摆区域作为目标 scope 的 ZONE 枚举、角色溢出质量保底机制（10% 最低贡献）、
> SEARCH quality_multiplier 语义冲突修复、隐式区域发动条件检测与 ISD 折扣


## 总结：修复项清单（Phase A 迁入）

## 总结：修复项清单

| 编号 | 类型 | 内容 | 对应原文缺失 |
|------|------|------|------------|
| 补充1 | GAP | cards.cdb SQLite schema + 位掩码解码 | 无数据库schema文档 |
| 补充2 | SCATTER | §3.3 timing_window_multiplier完整汇总表 | 零散分布在§2.4各处 |
| 补充3 | IMPL | §8 Combo发现BFS完整实现（状态转移/合法移动/路径评分） | 仅有框架伪代码 |
| 补充4 | AMBIG | 跨维度迭代收敛方案（定点迭代） | 未规定依赖处理顺序 |
| 补充5 | SCATTER | ATK/DEF/LEVEL归一化完整代码 | 表格分散 |
| 补充6 | SCATTER | 自肃体系完整扣分表(§4.3) | 分散在§4.3+§2.6 |
| 补充7 | IMPL | cost_synergy_bonus从ICP→SYN迁移实现 | 仅有文字描述(P45) |
| 补充8 | AMBIG | spell_speed推演OCG合规修正 | P42修正分散 |
| 补充9 | AMBIG | 频率限制≥3约束聚合规则 | 仅描述了min(2) |
| 补充10 | IMPL | 模板表驱动正则生成器(P46-ARCH-1) | 仅有模板表无代码 |
| 补充11 | IMPL | 共享资源池竞争检测(P30-ISSUE-1) | 仅有公式无检测代码 |
| 补充12 | AMBIG | 复合coverage折扣统一规则 | "第三个0.90"未说明通用性 |
| 补充13 | AMBIG | self_excluded乘数常量管理 | 两处×0.92未说明是否应保持同步 |
| 补充14 | SCATTER | probability_tables.py完整概率常量 | 各处数值分散 |
| 补充15 | IMPL | 完整算法流程（含迭代收敛+所有补充） | 仅有§10框架伪代码 |
| 补充16 | GAP | ISD计算子函数 | 仅有概念描述 |
| 补充17 | GAP | 魔法·陷阱卡的触发条件分类体系 | §2.4仅定义怪兽触发条件，魔陷卡触发分类缺失 |
| 补充18 | GAP | 原子提取简化措辞模式（bare destruction/search/SS） | §3.2仅定义完整措辞模式 |
| 补充19 | GAP | PASSIVE上下文下NEGATE原子提取排除规则 | §3.2.1 G未区分"不能"的永续阻止vs主动无效 |
| 补充20 | GAP | ON_ACTIVATION_CONDITIONAL扩展——非场上条件的魔陷发动 | §2.4仅定义"场上条件" |
| 补充21 | GAP | `is_negate`判定规则细化——独立去除句不应被误判 | §3.2.1 is_negate过杀~800个效果 |
| 补充22 | GAP | 旧卡非PSCT文本的触发条件回退规则 | §2.4 IGNITION判定仅覆盖"才能发动" |
| 补充23 | GAP | SUMMON_RULE召唤规则变体覆盖 | §2.4.1.2正则仅覆盖标准PSCT |
| 补充24 | GAP | 缺失原子类型定义：LEVEL_CHANGE / SET_FACEDOWN / COUNTER_PLACE等8种 | §3.2.1原子枚举不完整 |
| 补充25 | GAP | 已有原子类型的提取正则扩展：ATK/DEF临时变化、BOUNCE简化、LP_DAMAGE变体 | §3.2.1正则覆盖面不足 |

---

