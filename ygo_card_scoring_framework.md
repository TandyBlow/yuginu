# 游戏王卡片量化评分框架（完整可编程版）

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
> ⑦**LP_DAMAGE基准值按damage_amount缩放**（§3.2.1 P·P52-FIX-2·~300+卡）——LP_DAMAGE的base_value从固定0.5改为分段函数：damage≤500→0.18（500/8000=6.25%，微小影响），damage 500~1000→0.30，damage 1000~2000→0.50，damage 2000~4000→0.80，damage≥4000→1.0。修复LP_DAMAGE(500)=0.5系统性高估约177%的问题（0.5 vs 0.18）。考虑到板块轰击者最多2次×500=1000→取1000档位0.30。ATOM_BASE_VALUES表新增damage_amount_factor列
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
> ⑪**通常怪兽风味文本关键词预扫描 → UNKNOWN effect**（§2.6）——预扫描命中关键词时创建 `trigger_condition=UNKNOWN` 的 Effect 保留审查机会，仅 0 命中时 `return []`。
> ⑫**ISD 等级档对齐 + Lv7+ 检索密度**（§4.1.1）——Lv1-4=10.0 / Lv5-6=7.0 / Lv7-9=4.0 / Lv10+=3.0；Lv7+ 自跳卡用 `min(10.0, 4.0 + 6.0×密度×3)` 检索密度公式。
> ⑬**XYZ_CHANGE 路径接入额外卡组 ISD_ED**（§4.1.2）——`ISD_ED = max(material_availability×10, ISD_XYZ_CHANGE=9.5)`。
> ⑭**COND 除外状态 -1.5 + 场上条件五档**（§4.3/4.3.1）——补「这张卡在除外状态…才能发动」表行；种族/属性/字段/XYZ·同调·融合/等级五档，按 D 密度 relief 减扣。
> ⑮**VUL 三项对齐**（§6.3）——高身板只计 DEFENSIVE_BURDEN（删 `vul_phaseA` 无依据正项）；GY 脆弱性通用路径系数 ×2.0（≈1.3）；co_link ×1.5（上限 0.84）。
> ⑯**retention 类型安全 + AlternativeTrigger 逐子选项 spell_speed**（§7·§2.4.3）——`constraint_type`/`TimingWord` 正确比较；各子选项独立判定 SS，Quick Effect 关键词→SS2。
>
> **补丁号对齐说明**：代码引用 P58~P92（P58 约束类型、P59 PLACE 方向乘数、P60-TI-ALIGN 触发对齐、P61~P92 等）超前于本框架形式化 changelog（至 P57）。自本补丁起框架与代码补丁号衔接；P59~P92 的具体超前实现另行同步，本补丁聚焦审计收尾定案。
>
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
> **上版更新 (P43)**：以灵魂鸟-巫鹤二次覆盖验证驱动的闭环修复——
> GAP修复 (2项)：TRIGGER_SOURCE_SCOPE触发源约束类型新增——按触发源怪兽的能力标签/种族/属性过滤触发事件（§2.4.2·GAP-1）、Spirit怪兽ISD循环出场成本折扣×0.80（§4.1.1·GAP-2）
> DIV修复 (1项)：self_excluded在触发层面的语义澄清——区分触发源排除与原子目标排除的附着位置与乘数差异（§2.4.2·§3.1·DIV-1）
> 澄清 (1项)：CompoundTrigger survival_VUL联动与timing_window_multiplier交互规则显式化（§2.4.1·ISSUE-1）
>
> **上版更新 (P42)**：以灵魂鸟-巫鹤全维度覆盖分析驱动 + OCG规则书合规审计驱动的系统性修复——
> GAP修复 (5项)：CompoundTrigger"自身召唤·反转+结束阶段"复合模式映射补全（§2.4.1）、"不能特殊召唤"前导剥离规则扩展（§2.6）、SELF_IN_MONSTER_ZONE TriggerConstraint新增（§2.4.2）、SELF_EXCLUDED scope通用排除修饰器（§3.1）、Spirit回手物理频率约束自动修正（§2.5·Spirit专属）
> DIV修复 (2项)：Spirit机制性回手语境豁免折扣（§3.4.1）、低ATK自发离场怪兽VUL wait_strategy反向修正（§6.3）
> CR修复 (2项·合规审计)：spell_speed白名单系统性错误修正——怪兽诱发效果恢复为SS1默认（§2.3.1·CR-1）、之际timing_word双重惩罚修正→×1.0（§3.3·CR-2）
> 基础设施 (1项)：Card对象cannot_be_special_summoned标记位（§2.2·§9.4）
>
> **上版更新 (P41)**：以灵魂鸟神-彦孔雀全维度覆盖分析驱动的11项系统性缺口修复——效果文本推断is_spirit规则（P41-2·ABILITY scope补全·§2.2）、"选...回到手卡"非取对象BOUNCE判定修复（P41-3·§3.2.1 F）、SELF_RETURN_TO_HAND原子类型负收益建模（P41-4·§3.2.1新增）、仪式ISD双通道解放资源路径（P41-5·墓地除外替代·§4.1.1）、VUL自发离场时间脆弱性（P41-6·§6.3）、"最多N"上下界天花板评分机制（P41-7·§3.2.1 C/F）、RIDER_IGNORE_SUMMON_COND冗余检测（P41-8·§3.2.1）、CompoundTrigger存活概率与VUL联动（P41-9·§2.4.1）、Token→仪式解放闭环SYN/TO建模（P41-10·§5.5）、仪式召唤出场前干扰窗口DB建模（P41-11·§6.1）、能力标签矛盾检测规则扩展（P41-12·§5.6）。
> 新增导航锚点（P43）：§2.4.2 TRIGGER_SOURCE_SCOPE（P43-GAP-1）、§2.4.2 trigger_source_self_excluded（P43-DIV-1）、§3.1 self_excluded触发vs原子层面（P43-DIV-1）、§4.1.1 Spirit怪兽ISD折扣（P43-GAP-2）、§2.4.1 CompoundTrigger timing_window交互（P43-ISSUE-1）
>
> 新增导航锚点（P41）：§2.2 效果文本is_spirit推断（P41-2）、§3.2.1 F 非取对象选回判定（P41-3）、§3.2.1 SELF_RETURN_TO_HAND（P41-4）、§4.1.1 仪式双通道解放（P41-5）、§6.3 自发离场脆弱性（P41-6）、§3.2.1 上下界评分（P41-7）、§3.2.1 IGNORE_SUMMON_COND冗余检测（P41-8）、§2.4.1 survival_VUL联动（P41-9）、§5.5 Token仪式闭环（P41-10）、§6.1 仪式出场前干扰（P41-11）、§5.6 能力标签矛盾扩展（P41-12）
> 注：原覆盖分析中识别的"setcode=0导致字段失效"不是框架缺口——框架设计原则规定字段只从setcode查，查不到即无字段。灵魂鸟系列setcode全为0是数据库数据问题，不应在框架内做启发式推断。
>
> **上版更新 (P40)**：以杀人蜂二次覆盖验证驱动的3项缺口修复——ATK归一化表1300边界阶梯跃迁平滑化（P40-1·1.8×→1.40×）、EFF维度Lv1~4通常怪兽性价比区分度修复（P40-2·stat_opportunity_cost因子）、R20 TI/TO因果匹配补充建模（P40-3·双向协同路径）。
> 新增导航锚点：§3.2.1 X ATK细粒度（P40-1）、§7 EFF性价比区分度（P40-2）、§5.5 R20 TI/TO补充（P40-3）
>
> **上版更新 (P39)**：完整缺口修复轮——基于钢铁巨神像全维度覆盖分析的9项系统性修复（详见 normal_monster_coverage_analysis.md），含VUL最优表示形式策略模型（P39-1）、SEARCH_ACC MONSTER_CARD_TYPE枚举映射修复（P39-2）、ATK归一化表中值区细粒度拆分（P39-3）、ISD tribute_ease机会成本因子（P39-4）、level_tribute_penalty ICP→EFF迁移消除双重扣分（P39-5）、DB零自肃概率期望阈值（P39-6）、ACC需求驱动可达性维度（P39-7）、墓地脆弱性全怪兽扩展（P39-8）、祭品/解放术语映射表（P39-9）。
> 新增导航锚点：§3.2.1 X ATK细粒度（P39-3）、§4.2 MONSTER_CARD_TYPE枚举映射（P39-2）、§4.2 demand_driven_accessibility（P39-7）、§4.1.1 tribute_ease机会成本（P39-4）、§6.3 最优表示形式（P39-1）、§6.3 墓地脆弱性全怪兽扩展（P39-8）、§6.4 概率期望阈值（P39-6）、§2.1 术语映射表（P39-9）
>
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
> 效果分段新增通常怪兽风味文本跳过规则——monster_type==NORMAL 且文本无效果关键词时跳过 Effect 生成；
> 框架可观赏性：新增导航锚点 §3.2.1 X BATTLE_STAT_VALUE、§3.4.3 NORMAL_MONSTER_ICP、§5.5 R20 GenericMaterialFodder、§6.3 DEFENSIVE_BURDEN
>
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
> **上版更新 (P34)**：LOCK_ACTIVATE 原子粒度拆分——LOCK_ACTIVATE_SPELL / LOCK_ACTIVATE_TRAP / LOCK_ACTIVATE_SPELL_TRAP 三态建模，修复「宣言单一卡种类封锁」被高估为「魔法·陷阱全封」的粒度问题（GAP-1）；
> LOCK 新增 activation_window 字段——区分「全回合无条件封锁」与「仅在自己怪兽攻击时生效」的条件性LOCK窗口，防止 2~3 倍高估（GAP-2）；
> 新增「宣言选择（DECLARATION_CHOICE）」机制——对「宣言卡的种类（怪兽·魔法·陷阱）」等运行时三选一模式建模，LOCK 价值取 max(各选项) 而非求和，配合 CHOOSE_ONE_PER_TURN 频率限制形成完整的选择计量体系（GAP-3）；
> 新增 NAME_CHANGE 原子类型（W）——覆盖卡名变更效果（含持续时间、scope 限定、字段内协同等维度的完整建模），填补效果②完全无法计分的严重缺口（GAP-4·CRITICAL）；
> NAME_CHANGE 与 HARD_OPT 绕过联动——变名后可规避 HARD_OPT 限制的战略价值纳入 SYN 协同路径（GAP-5）；
> 框架可观赏性全面提升：新导航锚点、原子类型字母序列 W 补全、LOCK 枚举值快速索引更新
>
> **上版更新 (P33)**：NEGATE_EFFECT 新增 duration 自动推断规则（OCG规则书 §3.2.3/§3.2.5 依据）——
> 诱发效果（trigger_condition∈{ON_*, CONDITIONAL_IGNITION_*}）产生的无持续时间关键词「无效」→ 自动推断为永久无效 NEGATE_EFFECT_PERMANENTLY (base=3.0)；
> 此前 G6 标记的"duration推断缺失"从低严重度可接受 → 实际是高估了风险——规则书澄清后永久无效才是正确解读，修复后base_value从2.5修正为3.0
>
> **上版更新 (P32)**：spell_speed 推演规则1关键词检测从"回合"扩展为"回合/阶段/步骤"通配模式——
> 覆盖「自己·对方的主要阶段才能发动」等非回合关键词的 Quick Effect 检测（G1·P1）；
> ON_USED_AS_MATERIAL timing_window_multiplier 在 §3.3 时机窗口表显式补全——0.45，含可主动触发修正规则与 SUMMON_TYPE_FILTER 联动（G2·P2）；
> PLACE_CARD_TO_FIELD 新增 placement_face_down_multiplier——区分「盖放」与「表侧表示放置」的延迟使用机会成本（G3）；
> SUMMON_TYPE_FILTER TriggerConstraint 扩展覆盖 ON_USED_AS_MATERIAL——素材触发+召唤方式双重过滤的复合 timing_window 建模（P3）
>
> **上版更新 (P31)**：新增 LOCK_DECK_TO_GY 原子类型——「卡组送墓封锁（Mill Lock）」，含提取正则与范围修饰符（GAP-1·GAP-2）；
> MILL 提取增加否定词前置检测——防止"不能从卡组把卡送去墓地"被误匹配为正向 MILL（RISK-1）；
> VUL 增加 Floodgate-PASSIVE 怪兽翻转连锁脆弱性建模——低 DEF + PASSIVE 封锁卡被翻转→失效→战破的复合风险（DISC-1）；
> LOCK 枚举值快速索引追加 LOCK_DECK_TO_GY
>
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
> **上版更新 (P29)**：「此外」连接词语义分段——无编号效果文本按「此外」拆分为多个独立 Effect（缺口1）；
> EQUIP_FROM_FIELD_TO_SELF / EQUIP_TRANSFER 装备卡转移原子类型（缺口2）；
> UNAFFECTED_BY_SPECIFIC_CARD 卡名级针对性效果免疫抗性类型（缺口3）；
> VUL 条件性保护动态脆弱性折扣建模（缺口4）；
> 规则性装备上限声明预处理剥离（缺口5）；
> FIELD_HAS_SPECIFIC_CARD 场上存在特定卡名约束类型（缺口6）
>
> **上版更新 (P28)**：四种额外卡组素材行正则全覆盖——链接/融合/同调/超量素材行前缀（种族/属性/字段/排除词）盲区修复（GAP-1·系统性缺口）、
> ON_DESTROYED / ON_SENT_TO_GY / ON_LEAVE_FIELD timing_window_multiplier 补全（GAP-2）、
> 纯种族约束 specificity 枚举值补全（GAP-3）、USE_RESTRICTION 时效维度 duration 字段（ISSUE-1）、
> LINKED_ZONE quality 空间约束 vs 目标约束惩罚分化（ISSUE-2）、
> LEVEL_EXACT 精确等级 scope 质量乘数分化（ISSUE-3）、
> DB 死后拉怪补偿威慑 on_destruction_compensation 建模（ISSUE-4）、
> SYN 链接箭头自我利用自协同 bonus（ISSUE-5）、
> 框架可观赏性强化：视觉分隔线统一、新章节导航锚点、枚举值快速索引
>
> **上版更新 (P26)**：ON_FLIP 经典反转加触发条件（G2修复）、ON_FLIP_SUMMON / ON_FLIP 的 timing_window_multiplier 补全（G3修复）、
> ATTACK_LOCK_TARGET 单点攻击封锁原子类型（G1修复）、FLIP→PASSIVE 复合模式 triggered_passive 字段（I1修复）、
> FLIP 怪兽 frequency_multiplier 自动修正 ×1.5（I2修复）、FLIP 怪兽 ISD ×0.75 修正（I3修复）、
> "永续"关键词 duration 提取覆盖（I4修复）、FLIP 格式 timing_word 硬编码为 IF 语义（I5修复）
>
> **上版更新 (P25)**：SS_SELF_FROM_BANISH 原子类型新增（GAP-4）、代破正则扩展含来源位置（GAP-1）、
> 代破 source_locations 字段与手牌惊喜溢价（GAP-2/ISSUE-1/ISSUE-5）、代破 scope 联动解析（GAP-3/ISSUE-2）、
> ON_BANISHED 子类型拆分 FROM_HAND/FROM_GY/FROM_HAND_GY/FROM_FIELD/FROM_DECK（GAP-5）、
> 自设置链条代破→除外触发检测（ISSUE-4）、ISD 多步出场路径建模（ISSUE-3）、
> LEVEL_CHANGE 同调等级对齐 SYN 协同（ISSUE-6）、代破 scope 保护范围解析联动
>
> **上版更新 (P24)**：CONDITIONAL_SS_FROM_HAND 扩展正则覆盖无"在手卡存在"模式（G10·P4扩展）、
> TRIBUTE_SUBSTITUTE_DOUBLE 原子类型与 USE_FACILITATION 触发条件（G11·M1·M2）、
> named_references 字段名/卡名消歧机制（G12·M3）、SS_SELF 隐式频率折扣（G13·P7）、
> tribute_ease 正则扩展捕获"作为N只解放"模式（G14·P9）、
> COND→timing_window 条件联动折扣（G15·M5）、R19 TributeFodder 祭品提供件角色（G16·M4）、
> 框架可观赏性全面提升：表格对齐、分节视觉分隔、枚举值系统化标注
>
> **上版更新 (P23)**：PLACE_CARD_TO_FIELD 原子类型（G1）、SELF_SPECIAL_SUMMONS_EXACT_NAME 触发条件（G2）、
> TriggerConstraint SELF_IN_GY/SELF_IN_BANISH（G3）、ON_TARGETED 子类型拆分（G4）、
> EXACT_NAME scope 在 SS 中的 quality_multiplier（G5）、指名关联参考图机制（G6）、
> cost 复用效率建模（G7）、TUNER ISD 加成（G8）、前导句剥离正则补全（G9）、
> 复合来源 cost min 逻辑澄清（P1）、统一 "·" 消歧函数 resolve_mid_dot()（P2）、
> WHEN 惩罚按 sub_type 拆分（P3）、IGNITION vs CONDITIONAL_IGNITION_FROM_HAND 边界澄清（P4）、
> 隐式自设置链条 bonus（P5）
>
> **上版更新 (P22)**：链接怪兽素材行剥离正则（GAP-1扩展）、RELATION_DIFFERENT_NAME 关系性约束（GAP-1扩展）、
> "再"发动时状态条件消歧（ISSUE-1扩展）、P(互相连接)默认估算模型（ISSUE-1扩展）、
> CARD_TYPE 子类型质量乘数分化、独立模式战斗保护 base_value=2.5、
> R18 LinkClimber 链接攀爬中转件角色、TO 间接链接素材供给协同、
> VUL 链接状态动态修正、额外卡组泛用性分化卡位成本（Issue 13）
>
> **上版更新 (P21)**：融合素材行剥离（GAP-1）、素材条件增强 ConditionalEnhancement 建模（GAP-2）、
> ON_EFFECT_DAMAGE 触发枚举（GAP-3）、"再"语义消歧（ISSUE-1）、MONSTER 约束质量乘数（ISSUE-2）、
> LP_DAMAGE 动态值估算（ISSUE-5）、COND 素材条件扣分（ISSUE-7）、R17 FusionPayout 角色（ISSUE-8）、
> 隐式时序依赖检测（REMOVAL→LP_DAMAGE_EQUAL_TO_ATK）、单素材多约束 composite specificity 公式
>
> **上版更新 (P20)**：条件分支 ● 子项解析（ConditionalAtomGroup）、SEARCH_BY_MONSTER_CARD_TYPE 子类型、
> 自我检索闭环检测与 TO 加分、DESTROY owner 维度（双方/己方/对方破坏区分）、
> 灵摆区域作为目标 scope 的 ZONE 枚举、角色溢出质量保底机制（10% 最低贡献）、
> SEARCH quality_multiplier 语义冲突修复、隐式区域发动条件检测与 ISD 折扣

## 〇、设计原则

1. **一切变量均可从效果文本机械提取**：不依赖主观判断，不依赖"环境常识"，不依赖 combo 先验知识。
2. **一切判定边界必须穷举**：任何概念的边界（如"离场"包含哪些具体情况）必须在本文档中以穷举方式列出。
3. **一切公式必须可计算**：变量名、运算规则、归一化方式必须明确，可直接转为程序代码。
4. **覆盖所有卡片类型**：主卡组怪兽、额外卡组怪兽（融合/同调/超量/链接）、魔法卡（通常/速攻/永续/装备/场地/仪式）、陷阱卡（通常/永续/反击）、灵摆怪兽（含灵摆效果文本）。
5. **不依赖 combo 先验知识**：Combo 必须通过因果图搜索自行发现（见第八节），而非预设"某卡组的典型展开路线"。
6. **（P54-ARCH-4修订）上下文感知解析**：一切变量均可从效果文本提取，但元效果/跨卡属性的价值通过D中受影响卡的可解析属性重新计算。此修订保留"机械提取"的核心理念（不依赖主观判断），但承认部分卡的价值无法仅从自身文本评估——如通天塔的价值来自被它升级了spell_speed的那些自奏怪兽的DB增量。单卡的基础价值（base ICP）=仅从自身文本提取；单卡的总价值（final ICP）=基础价值 + D中其他卡赋予的元效果价值 + 赋予D中其他卡的元效果价值。元效果子系统（§2.3.2）提供了这一计算框架。
7. **（P56-ARCH-4新增）数据来源三层透明度标记**：框架中的所有变量按数据来源分为三层，每一层显式标注以确保评分透明度：(a) L0_TEXT_EXTRACTABLE——直接从C的效果文本机械提取（如原子类型、scope条件、cost类型、频率限制等），标记为`TEXT_SOURCE`，置信度最高；(b) L1_D_COMPUTABLE——通过扫描D中卡片属性重新计算（如元效果价值、指名卡密度、字段密度、TI匹配概率、P(linked)等），标记为`DE_COMPUTABLE`，置信度中等（依赖于D的准确性）；(c) L2_ENV_ESTIMATED——基于环境元知识的估算（如对方怪兽期望ATK、对手卡组类型分布、环境泛用卡出场率等），标记为`ENV_ESTIMATED`，置信度最低（需根据当前环境调整）。每个参与ICP/EFF/SYN计算的变量必须显式标注其L层级（如ATK_BECOME作用于对方怪兽时的opponent_atk_estimation_source=ENV_METAKNOWLEDGE标记为L2）。此修订不是削弱设计原则1，而是使其适用范围更精确、更可审计——L2值均提供默认参数和环境调节接口，用户可根据当前环境覆盖默认值。此分层同时澄清了马格努姆分析中"框架可评估给定条件下的价值但无法替代deckbuilding选择"这一根本张力——deckbuilding选择属于L2层（玩家行为估算），框架在L1层输出条件价值曲线供玩家参考，但不做L2层的deckbuilding决策。

---

## 一、总评分公式

```
S = w₁ × D₁ + w₂ × D₂ + w₃ × D₃ + w₄ × D₄ + w₅ × D₅
```

| 维度 | 符号 | 名称 | 权重 w | 说明 |
|------|------|------|--------|------|
| D₁ | ICP | 单卡强度 | 20% | 假设效果必定成功结算时的自身价值 |
| D₂ | ACC | 可出性 | 25% | 该卡在己方卡组中被成功打出/召唤/发动的容易程度 |
| D₃ | SYN | 本家协同 | 30% | 该卡与己方卡组中其他卡的正向与负向相互作用 |
| D₄ | MAT | 对局相性 | 15% | 该卡对已知对手卡组的克制与被克制程度 |
| D₅ | EFF | 性价比 | 10% | 该卡收益与成本的比值，衡量"值不值得带" |

每个 Dᵢ 先单独算出 0~10 的原始分，加权求和后 ×10 映射到 0~100。

若对手卡组未知，则 w₄ = 0，其余权重等比例缩放。

> **📎 补充附录导航**：本文档末尾「补充附录：编码实现细节与系统性修复补丁」提供了25项编码实现所需的完整代码与常量表，含：
> - [补充1](#补充-1cardscdb-数据库-schema-与加载-gap)：cards.cdb 数据库Schema与位掩码解码
> - [补充4](#补充-4跨维度迭代收敛方案-ambig)：跨维度定点迭代收敛方案
> - [补充15](#补充-15完整算法流程修正版含迭代收敛-impl)：完整算法流程（含所有补充项整合）
> - 其他补充分别对应各维度实现细节（见对应§引用）

---

## 二、效果文本解析系统

### 2.0 OCG标准措辞模板表（P46新增·ARCH-1修复）

> **设计目的**：将框架中零散分布于各处的文本模式正则集中到一张统一的模板表中。所有效果文本解析的关键正则从此模板表**生成**（而非手写），新增文本变体只需在表中加一行。此改造解决"30个版本累计344次修补、每次修的都是同类问题"的根本架构缺陷。

**模板表结构**：

| 语义类别 | 模板ID | 标准措辞模板 | 已知变体 | 解析目标 | 优先级 |
|---------|--------|------------|---------|---------|--------|
| 频率-魔陷发动 | FREQ_LAUNCH_001 | `「{NAME}」在1回合只能发动1张` | — | → `HARD_OPT_CARDNAME_VARIANT_LAUNCH` | 高 |
| 频率-魔陷自指 | FREQ_LAUNCH_002 | `这个卡名的卡在1回合只能发动1张` | `这张卡名的卡1回合只能发动1张` | → `HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF` | 高 |
| 频率-怪兽效果 | FREQ_CARDNAME_001 | `这个卡名的效果1回合只能使用1次` | — | → `HARD_OPT_CARDNAME` | 高 |
| 频率-各效果独立 | FREQ_PER_EFFECT_001 | `这个卡名的{①②③}效果1回合各能使用1次` | `1回合可以各使用1次` | → `HARD_OPT_PER_EFFECT` | 高 |
| **频率-"那个效果"** | **FREQ_PER_EFFECT_THAT_001** | **`那个效果1回合只能使用1次`** | **`那些效果各自1回合1次`** | **→ `HARD_OPT_PER_EFFECT_SINGLE`·P49-FIX-5** | **高** |
| 频率-多选一 | FREQ_CHOOSE_001 | `1回合1次，从以下效果{选择|选}{N}个{发动|适用}` | 无"1回合1次"时文本兜底 | → `CHOOSE_ONE_PER_TURN` | 高 |
| 频率-召唤限制 | **FREQ_SUMMON_001** | **`「{NAME}」1回合只能有1次特殊召唤`** | **`自己对「{NAME}」1回合只能有1次特殊召唤`** | **→ `SUMMON_FREQ_HARD_OPT_PER_TURN`·P49-FIX-4** | **高** |
| 触发-非自身战破 | **TRIG_BATTLE_DESTROYED_OTHER_001** | **`{scope}怪兽的战斗让怪兽被破坏时/场合`** | **`{scope}怪兽战斗破坏怪兽时/场合`** | **→ `ON_BATTLE_DESTROYED_MONSTER_ALL`·P49-FIX-2** | **高** |
| 触发-字段战破 | **TRIG_BATTLE_DESTROYED_ARCH_001** | **`自己的「{ARCHETYPE}」怪兽的战斗让怪兽被破坏时/场合`** | **`自己的「{ARCHETYPE}」怪兽战斗破坏怪兽时/场合`** | **→ `ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER`·P49-FIX-2** | **高** |
| CHOOSE_ONE声明 | CHOOSE_001 | `从以下效果{选择|选}{N}个{发动|适用}` | — | → CHOOSE_ONE关系标记 | 高 |
| CHOOSE_ONE升级 | CHOOSE_UPGRADE_001 | `{cost描述}来发动的场合，可以选{两方|N方}适用` | — | → `ConditionalChoiceUpgrade` | 中 |
| 可选替代费用 | OPT_COST_001 | `这张卡也能{把自己...}{解放|送去墓地|除外}来发动` | `也能通过...来发动` | → `OptionalAlternativeActivationCost` | 中 |
| 自我伤害 | SELF_DAMAGE_001 | `自己受到{N}伤害` | `自己受到{N}点伤害` | → `SELF_LP_DAMAGE` 原子 | 中 |
| 不能直接攻击 | RIDER_DIRECT_001 | `{这个|此}效果特殊召唤的怪兽不能直接攻击` | — | → `RIDER_CANNOT_DIRECT_ATTACK` | 中 |
| 不能攻击 | RIDER_ATTACK_001 | `{这个|此}效果特殊召唤的怪兽不能攻击` | 不含"直接" | → `RIDER_CANNOT_ATTACK` | 中 |
| ●bullet CHOOSE_ONE | BULLET_CHOOSE_001 | `●{子项1}\n●{子项2}` + CHOOSE_ONE | `*` / `·` 等变体 | → 子Effect解析 | 高 |
| ●bullet 条件分支 | BULLET_COND_001 | `●{N}张以上：{效果}` | — | → ConditionalAtomGroup | 高 |

**模板表使用规则**：

1. **正则生成优先顺序**：先查模板表 → 生成正则 → 若模板表中无匹配 → 回退到手工正则
2. **变体添加流程**：发现新文本变体 → 在模板表中添加一行 → 正则自动生成
3. **单卡例外**：极少数不遵循任何模板的卡使用手工覆写文件
4. **模板生成函数**：`generate_regex(template_id)` 从模板ID自动生成正则，替换 {NAME}/{N}/{选择|选} 等占位符
5. **P49-FIX-5·FREQ_PER_EFFECT_THAT**："那个效果"指向单效果频率限制——当文本如"那个效果1回合只能使用1次"时（常见于单编号效果卡），此模板匹配后→HARD_OPT_PER_EFFECT_SINGLE（仅约束当前编号效果）。与FREQ_PER_EFFECT_001（各效果独立1次）的区别：前者仅单个效果受限制，后者所有编号效果均受限制；与HARD_OPT_CARDNAME（全卡hard OPT）的区别：前者按效果编号约束，后者按卡名约束
6. **P49-FIX-4·FREQ_SUMMON_001**：召唤频率限制独立于效果频率——"1回合只能有1次特殊召唤"是卡片的出场层面约束（影响ISD中第二张同名卡能否出场），而非效果发动层面约束（不影响已出场卡的效果使用次数）。两套频率体系分离存储

**P52新增·旧卡cost/effect边界模板（P52-ARCH-3）**：
以下模板覆盖PSCT标准化前旧卡文本中不使用"才能发动"关键字分隔cost和effect的模式：

| 语义类别 | 模板ID | 标准措辞模板 | 已知变体 | 解析目标 | 优先级 |
|---------|--------|------------|---------|---------|--------|
| cost句号分隔 | LEGACY_COST_001 | `{cost动作}。{effect结果}。{频率声明}` | `{cost动作}，{effect结果}` | → cost_text="{cost动作}"，effect_text="{effect结果}" | 高 |
| cost动词识别 | LEGACY_COST_VERB_001 | `把自己场上存在的{数量}张{scope}送去墓地` | `把自己{scope}解放`、`丢弃{数量}张手卡`、`把自己{scope}除外` | → cost_type从CostVerbPattern表映射 | 高 |
| 句号+频率 | LEGACY_FREQ_END_001 | `这个效果1回合可以使用最多{N}次` | `这个效果1回合只能使用1次`、`这个效果1回合1次` | → frequency_restriction提取，从effect_text末尾剥离 | 中 |

**CostVerbPattern表（P52新增·ARCH-3补充）**：

| 动词模式 | 匹配正则 | cost_type | base_cost | scope提取 |
|---------|---------|----------|-----------|----------|
| 送去墓地 | `把自己场上存在的.{0,20}送去墓地` | COST_SEND_TO_GY或COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY | -1.0/-2.0 | 从"表侧表示的永续魔法或者永续陷阱卡"等scope段提取 |
| 解放 | `把自己场上.{0,10}解放` | COST_TRIBUTE | -2.0 | 从"怪兽"等scope段提取 |
| 丢弃 | `丢弃.{0,10}手卡` | COST_DISCARD | -2.5 | 从"1张手卡"等数量段提取 |
| 除外（自己）| `把自己.{0,10}除外` | COST_BANISH_SELF_FROM_FIELD或COST_BANISH_SELF_FROM_GY | -3.0/-1.5 | 从"场上的这张卡"或"墓地的这张卡"判定来源位置 |
| 破坏（自己）| `把自己场上.{0,10}破坏` | COST_DESTROY_SELF | -3.0 | 从"1张卡"等scope提取 |
| 回手（自己）| `让自己场上.{0,10}回到手卡` | COST_RETURN_TO_HAND | -1.2 | 从"1只怪兽"等scope提取 |
| 取除素材 | `把这张卡.{0,5}超量素材取除` | COST_DETACH_XYZ_MATERIAL | -0.8 | 从"1个"等数量段提取 |
| 送墓（手卡）| `把手卡的这张卡送去墓地` | COST_SEND_SELF_TO_GY_FROM_HAND | -2.0 | compact模式 |
| 送墓（场上）| `把场上的这张卡送去墓地` | COST_SEND_SELF_TO_GY | -2.5 | compact模式 |
| 支付LP | `支付.{0,10}基本分` | COST_LP | -0.5/1000 | 从数值提取 |
| LP减半 | `基本分变成一半` | COST_SELF_LP_HALF | -4.0 | compact模式 |
| 回到卡组 | `让自己.{0,10}回到卡组` | COST_RETURN_TO_DECK | -1.5 | 从scope提取 |

**P52新增·文档代码同步管线（§2.0.1·P52-ARCH-5）**：

框架文档中的以下枚举表为**Single Source of Truth**（唯一真源）：
- §2.4 触发条件枚举表 → 代码枚举 `TriggerCondition`
- §2.5 频率限制枚举表 → 代码枚举 `FrequencyRestriction`
- §3.2.1 原子类型枚举表 → 代码枚举 `AtomType`
- §3.2.2 费用类型枚举表 → 代码枚举 `CostType`
- §3.1 scope条件类型 → 代码枚举 `ScopeConditionType`
- §5.5 角色类型枚举表 → 代码枚举 `RoleType`

**sync_check.py 工作原理**：
1. 解析`ygo_card_scoring_framework.md`中每个枚举表，提取`枚举值`列和`code_gen_ident`列
2. 提取每个枚举值的`base_value`/`frequency_multiplier`/`quality_multiplier`等数值列
3. 与代码中对应Python Enum类比对，输出：
   - `MISSING_IN_CODE`：文档有但代码Enum无的条目
   - `MISSING_IN_DOC`：代码Enum有但文档无的条目
   - `VALUE_MISMATCH`：文档数值与代码常量表不一致的条目
4. 生成`sync_report.json`供人工审查，CI中可配置为阻断合并

**枚举表扩展列规范**（P52新增）：每个被sync_check监控的枚举表必须包含以下扩展列：
- `code_gen_ident`：代码中Enum成员的标识符字符串
- `base_value`（如适用）：原子/cost类型的基准分值
- `frequency_multiplier`（如适用）：频率限制类型的乘数值
- `quality_multiplier`（如适用）：scope条件的质量乘数值
- `timing_window_multiplier`（如适用）：触发条件的时机窗口乘数

---

### 2.1 多语言支持与术语映射

本框架以**简体中文**为主要解析语言（因使用者在中文环境）。英文（TCG PSCT）和日文（OCG）作为备选。所有模式匹配规则同时提供三种语言的对应正则。

**P39新增·术语映射表（P39-9修复）**：

OCG在2020年大师规则修订中将部分术语标准化。框架为兼容新旧两套卡池文本，同时使用两套术语，但统一以现行OCG术语为规范名称，旧术语保留为别名。以下为关键的术语映射：

| 现行OCG术语 | 旧术语（大师规则3前） | 框架变量命名 | 说明 |
|------------|-------------------|-------------|------|
| 解放（Release） | 祭品（Tribute） | `tribute_*` 系列（保留旧名以兼容老卡文本） | 将场上怪兽送去墓地作为召唤手续。两术语在游戏机制上完全等价，框架同时捕获两者文本 |
| 特殊召唤 | 特殊召唤（未变） | `SS_*` | |
| 除外 | 除外（旧称"ゲームから除外する"已统一） | `BANISH_*` | |
| 连结召唤 | 链接召唤 | `LINK_*` | 简中官方定名"链接召唤"，部分日文→中文翻译用"连结"，框架统一使用"链接" |

> **P39-9设计说明**：框架变量名称使用 `tribute_*` 而非 `release_*` 的主要原因：(1) 老卡池中有大量使用"祭品"的文本需要匹配；(2) `tribute_ease` 等公式名称已是P24~P38多版本累积的稳定标识符。现行OCG术语"解放"在正则中同步捕获（如 `可以作为(\d)只的(数量解放|解放|祭品)`）。在代码注释和文档中统一标注两套术语的映射关系，确保可维护性。

### 2.2 卡片数据结构

每张卡片解析为以下结构化数据：

```
Card {
    name: str                    # 卡名
    card_type: Enum              # MONSTER / SPELL / TRAP
    monster_type: Enum | None    # NORMAL / EFFECT / FUSION / SYNCHRO / XYZ / LINK / RITUAL / PENDULUM
    attribute: Enum | None       # 光/暗/地/水/炎/风/神
    race: str                    # 种族
    level: int | None            # 等级（超量卡为阶级，链接卡为 None）
    rank: int | None             # 阶级（仅超量卡有值）
    link_rating: int | None      # 链接值（仅链接卡有值）
    link_arrows: Set[Enum] | None
    link_arrow_count: int        # 链接箭头数量（仅链接怪兽，从 def 位掩码 popcount 计算）
    pendulum_scale: int | None   # 灵摆刻度（仅灵摆卡有值）
    atk: int | None              # 攻击力（"?" 记为 -1）
    def: int | None              # 守备力（"?" 记为 -1）；链接怪兽此字段为链接箭头位掩码（非守备力），VUL 计算时跳过
    spell_type: Enum | None      # NORMAL / QUICKPLAY / CONTINUOUS / EQUIP / FIELD / RITUAL
    trap_type: Enum | None       # NORMAL / CONTINUOUS / COUNTER
    effect_text: str             # 完整效果文本（含多个编号效果）
    pendulum_effect: str | None  # 灵摆效果文本（仅灵摆卡）
    effects: List[Effect]        # 解析后的结构化效果列表
    archetypes: Set[str]         # 所属字段集合（仅从 strings.conf !setname 映射 + NAME_TREATED_AS_ARCHETYPE 规则声明获取）
    named_references: Set[str]    # 效果文本中出现的所有精确卡名（EXACT_NAME），用于构建指名关联参考图（见 §5.8）
    # P23新增：指名关联参考图的节点数据，由 §5.8 reference_graph 构建后填充
    reference_graph_edges: List[ReferenceEdge]  # 该卡通过效果文本引用其他卡名的边列表
    is_tuner: bool               # 是否调整怪兽
    is_gemini: bool              # 是否二重怪兽
    is_spirit: bool              # 是否灵魂怪兽（来源：type bitmask中的0x100 SPIRIT标志位）
    inferred_spirit: bool        # **P41-2新增**：从效果文本推断的灵魂怪兽行为（当type bitmask中无SPIRIT标志但效果文本含Spirit特征时）
    is_flip: bool                # 是否反转怪兽
    is_toon: bool                # 是否卡通怪兽
    is_union: bool               # 是否同盟怪兽
    ritual_spell_required: str | None  # 所需仪式魔法卡名（如"世界不灭"），从"「XX」降临"模式提取
    treated_as_name: str | None   # 卡名替代目标（如"破灭之女神 露茵"），从"卡名当作「XX」使用"提取
    equipment_cap: Dict[str, int]  # （P29新增·缺口5补充）装备上限限制，如 {"打火石": 1} 表示最多装备1张打火石。从规则性装备上限声明中提取。空字典表示无限制
    summon_origin_requirement: Enum | None  # PASSIVE/AUTO_APPLY效果的前置出场方式条件
        # RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED / LINK_SUMMONED /
        # SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY_SUMMONED / SPECIAL_SUMMONED_BY_OWN_RULE
        # P53-ARCH-9新增：SPECIAL_SUMMONED_BY_OWN_RULE——通过自身的SUMMON_RULE文本特殊召唤（"这个方法特殊召唤的这张卡"）
    cannot_be_special_summoned: bool  # P42新增：是否含有"这张卡不能特殊召唤"限制声明（从效果文本前导剥离提取，见§2.6规则2扩展）
    cannot_be_normal_summoned: bool   # 是否含有"这张卡不能通常召唤"限制声明（从效果文本前导剥离提取）
    # === P53-ARCH-7·stat_resolution_path："?"数值的状态解析链路 ===
    stat_resolution_path: StatResolution | None  # P53新增：当ATK/DEF为"?"时，扫描效果文本确定真实数值的链路
    # --- StatResolution 结构 ---
    # StatResolution {
    #     resolved_atk: int | None           # 若效果文本可确定ATK→填入目标值（如10000）
    #     resolved_def: int | None           # 若效果文本可确定DEF→填入目标值
    #     resolution_effect_id: int          # 确定此值的Effect编号（如效果①）
    #     resolution_condition: str          # 前提条件文本（如"这个方法特殊召唤的"）
    #     resolution_probability: float      # 条件满足概率（∈[0,1]，考虑出场难度和存活概率）
    #     is_stat_replacement: bool          # True=此效果是"身板替代型"（改写ATK/DEF而非增益），应替代BATTLE_STAT_VALUE的计算基础而非叠加
    # }
    # 检测规则：扫描C的所有Effect，若atk/def为None且存在ATK_BECOME/DEF_BECOME/ATK_SET等可确定数值的原子→填充stat_resolution_path
    # 影响维度：ICP（BATTLE_STAT_VALUE使用resolved值）、EFF（resolved身板作为收益被正确量化）
    # === P50-ARCH-1·状态约束层字段 ===
    field_slot_limits: Dict[str, int]  # P50新增：字段级场上数量锁。如{"罪": 1}表示"「罪」怪兽在场上只能有1只表侧表示存在"。从FIELD_ARCHETYPE_LIMIT文本提取，空字典表示无限制
    conditional_self_destruct: ConditionalSelfDestruct | None  # P50新增：状态条件自毁。如"没有场地魔法卡表侧表示存在的场合这张卡破坏"。None=无自毁条件
    # --- ConditionalSelfDestruct 结构 ---
    # ConditionalSelfDestruct {
    #     condition_desc: str           # 条件文本（如"没有场地魔法卡表侧表示存在"）
    #     required_state_type: Enum     # FIELD_SPELL_ABSENT / FIELD_SPECIFIC_CARD_ABSENT / LP_BELOW / ...
    #     is_rule_destroy: bool         # True=规则破坏（不进入连锁，不可代破），False=效果破坏
    #     is_self_triggered: bool       # True="这张卡破坏"（自身），False=可能指他者
    #     can_be_prevented_by_player: bool  # True=玩家可主动维持条件（如放置场地魔法等），False=被动受制
    # }
    # === P49-FIX-4·召唤频率限制与效果频率限制分离 ===
    summon_frequency_restriction: Enum | None  # 召唤层面的频率限制（独立于Effect.frequency_restriction）
        # 枚举值：
        #   SUMMON_FREQ_NONE（默认，无召唤频率限制）
        #   SUMMON_FREQ_HARD_OPT_PER_TURN（"1回合只能有1次特殊召唤"→同名卡每回合最多出场1次）
        #   SUMMON_FREQ_HARD_OPT_DUEL（"决斗中只能有1次特殊召唤"→同名卡整场决斗最多出场1次）
        # 提取正则：
        #   自己对「XX」1回合只能有1次特殊召唤 → SUMMON_FREQ_HARD_OPT_PER_TURN
        #   「XX」1回合只能有1次特殊召唤 → SUMMON_FREQ_HARD_OPT_PER_TURN
        # 影响维度：ISD（§4.1）——第二张同名卡出场概率受此约束（ISD_two_stage若已有同名在场上→第二张出场ISD×0）
        # 与Effect.frequency_restriction的区别：
        #   - summon_frequency_restriction限制的是"这张卡作为实体被召唤到场上"的频次
        #   - frequency_restriction限制的是"这张卡的效果被发动/适用"的频次
        #   - 两者独立存储，不互相替代。科尔奇卡同时有两者：召唤限制（SUMMON_FREQ_HARD_OPT_PER_TURN）+效果频率（HARD_OPT_PER_EFFECT_SINGLE）
    # === P45新增·特殊怪兽类型状态追踪 ===
    is_gemini: bool                   # 是否二重怪兽（type bitmask 0x80）
    gemini_state: Enum | None         # 二重怪兽当前状态：NORMAL_STATE（视为通常怪兽）/ EFFECT_STATE（再度召唤后获得效果）
                                      # 框架默认所有二重怪兽为 NORMAL_STATE，再度召唤是额外出场路径（见§4.1.1 ISD Gemini双路径）
    is_union: bool                    # 是否同盟怪兽（type bitmask 0x10）
    union_equipped_to: str | None     # 同盟怪兽当前装备目标卡名（None=未装备/在怪兽区）
    is_toon: bool                     # 是否卡通怪兽（type bitmask 0x2000）
    is_trap_monster: bool             # P45新增：是否为陷阱怪兽（既是陷阱卡也是怪兽卡）。从效果文本检测"发动后变成怪兽卡"模式自动推断
    trap_monster_atk: int | None      # 陷阱怪兽形态的ATK（从文本提取）
    trap_monster_def: int | None      # 陷阱怪兽形态的DEF
    trap_monster_level: int | None    # 陷阱怪兽形态的等级
}
```

**archetypes 提取规则**：

字段归属**一律从 `strings.conf` 的 `!setname` 映射表查询**，不通过卡名推断、正则匹配等任何启发式方法猜测。

| 来源 | 方法 | 置信度 | 说明 |
|------|------|--------|------|
| setcode 映射 | 从 `datas.setcode` 取值，查 `strings.conf` 中 `!setname 0xXX` 行获取字段名 | 1.0 | 唯一权威来源。查不到即视为无字段 |
| 规则声明 | 从效果文本中提取"规则上也当作「XX」卡使用"（NAME_TREATED_AS_ARCHETYPE），追加到 archetypes 集合 | 1.0 | 非效果性规则覆盖，与 setcode 映射结果并列 |

> **禁止**：不再从卡名正则、效果文本推断、编号前缀、后缀模式等任何启发式方法提取字段。字段只从 setcode 查，查不到就没有。

**named_references 提取规则（P23新增·P24强化·G12·P44-GAP-4确认）**：
- 扫描该卡完整效果文本（含**条件文本(condition_text)、费用文本(cost_text)、效果本体(effect_text)**）中出现的所有 `「([^」]+)」` 包围的名称
- **P44-GAP-4确认**：提取范围**必须包含 cost_text 中的卡名引用**——如"把原本卡名是「天丛云之巳剑」「布都御魂之巳剑」「天羽羽斩之巳剑」的自己场上的怪兽各1只解放"中的三个卡名。费用中的卡名引用与效果本体中的卡名引用同等重要——它们同样指示了该卡与特定卡名的关联，在§5.8指名关联参考图中构成有向边。实现中若仅扫描 effect_text 而遗漏 cost_text 中的「」名称 → 会导致指名关联图中缺少关键边（如"八云断巳剑 → 天丛云之巳剑"等），TYPE_MATCH匹配概率降低
- 排除自身卡名（`C.name`）→ 仅保留对其他卡名/字段名的引用
- 排除仪式召唤条件中的仪式魔法卡名（如"「XX」降临"中的 XX，已存入 ritual_spell_required）
- **P24强化·字段名/卡名消歧（G12·M3）**：对每个提取的 `「名称」` 做消歧判断：
  1. 查询 `strings.conf` 中 `!setname` 映射表——若该名称对应一个已知字段（setcode 非 0）→ 标记为 `archetype_reference`（字段引用），**不存入** `named_references`，而是存入新增的 `field_references: Set[str]` 集合
  2. 若对应一个已知的精确卡名（cards.cdb 中存在）→ 标记为 `card_reference`（卡名引用），存入 `named_references`
  3. 若既非已知字段也非已知卡名（罕见情况）→ 默认存入 `named_references`（保守处理为卡名引用），同时记录 warning
- 此消歧防止 `「娱乐伙伴」` 等字段名被误当作精确卡名存入 named_references，从而避免在 §5.8 指名关联参考图中产生一条从不存在的"卡名（实为字段名）"出发的无效有向边
- `named_references` 仅含确切的卡名引用，用于 §5.8 指名关联参考图构建
- `field_references` 含字段名引用，用于 SYN 维度中字段协同的额外路径发现
```

### 2.3 效果文本结构化：Effect 对象

```
Effect {
    id: int                      # 效果编号（①②③... 无编号则为 -1）
    condition_text: str          # 条件子句
    cost_text: str               # 费用子句
    effect_text: str             # 效果本体
    is_mandatory: bool           # 是否强制发动
    is_quick_effect: bool        # 是否诱发即时效果
    spell_speed: int             # 1=通常, 2=速攻/陷阱/诱发即时, 3=反击, 0=不进入连锁
    trigger_condition: Enum      # 触发条件类型（见 §2.4）。若alternative_trigger非空，此字段取alternative_trigger中总窗口最大的子选项的枚举（用于向后兼容的fallback）
    # ===== P58-2（定案）：向后兼容 fallback 哨兵 =====
    # 代码中 trigger_condition 保留 ON_ANY 作为「存在 alt-trigger」的哨兵（5 处消费方依赖：ACC 陷阱 ISD +1.0、
    # combo_search allow-list、SYN role/trait 判断等）；框架规定的「最大窗口子选项枚举」存入新增字段
    # alt_largest_window_enum（见下）。两值可不同——消费方按哨兵语义工作，框架 fallback 值单独存储。
    alt_largest_window_enum: Enum | None  # P58-2新增：alt-trigger 非空时，alternative_trigger 中总窗口最大的子选项的枚举（框架 §2.3 fallback 语义的实际载体）
    compound_trigger: CompoundTrigger | None      # 复合触发（见 §2.4.1）
    alternative_trigger: AlternativeTrigger | None  # P47新增·双事件OR触发（见 §2.4.3·P47-GAP-1修复）。若为None→传统单枚举触发模式。若非空→包含≥2个独立触发选项的OR组合
    trigger_constraint: TriggerConstraint | None  # 触发附加约束（见 §2.4.2）
    # === P56新增（ARCH-2/FIX-7） ===
    trigger_subject: Enum | None   # P56-ARCH-2/FIX-7：触发效果主语类型（OPPONENT/SELF_OR_OPPONENT/OTHER/SELF_ONLY）。从condition_text中提取触发事件的主语——"对方"→OPPONENT；"自己·对方"→SELF_OR_OPPONENT；"其他卡"→OTHER；"自己"或无标记者→SELF_ONLY。TriggerSubject影响：(a) spell_speed推演——OTHER→SS2（等价于OPPONENT，因事件天然可在双方回合发生）；(b) timing_window——OTHER比OPPONENT宽（+0.15，可连锁自己效果），但比SELF_OR_OPPONENT窄（-0.05，"其他卡"的字面约束排除了"自身"）；(c) DB维度opponent_turn_surprise溢价——OTHER主语×1.05（vs OPPONENT的×1.10）；(d) is_responsive_removal检测正则接受OTHER主语。若condition_text不含任何明确的触发主语句→根据trigger_condition推断默认值（ON_OTHER_CARD_ACTIVATE→默认OPPONENT，ON_SELF_*→默认SELF_ONLY等）。P56新增
    is_negation_immune: bool     # "不会被无效化"元属性（见 §3.2.1 H2）
    timing_word: Enum            # IF（"场合"）/ WHEN（"时"）/ AT_THE_MOMENT_OF（"之际"）
    targets_how: Enum            # OBJECT / NON_OBJECT / NOT_APPLICABLE
    frequency_restriction: Enum  # 频率限制（见 §2.5）
    is_one_time_use: bool        # 天然一次性（魔陷自动判定）
    # === P49-FIX-1·activation_source：效果发动源位置 ===
    activation_source: Enum | None  # 效果从哪个区域发动/触发（HAND / FIELD / GY / BANISH / EXTRA_DECK / PENDULUM_ZONE）
        # 提取规则（按优先级）：
        # 1. 条件子句含"这张卡在墓地存在的状态" → activation_source=GY
        # 2. 条件子句含"这张卡在除外状态" → activation_source=BANISH
        # 3. 条件子句含"这张卡在手卡存在" → activation_source=HAND
        # 4. 条件子句含"这张卡在怪兽区域存在" → activation_source=FIELD
        # 5. trigger_condition ∈ {CONDITIONAL_IGNITION_FROM_GY} → activation_source=GY
        # 6. trigger_condition ∈ {CONDITIONAL_IGNITION_FROM_BANISH} → activation_source=BANISH
        # 7. trigger_condition ∈ {CONDITIONAL_IGNITION_FROM_HAND, IGNITION_FROM_HAND} → activation_source=HAND
        # 8. trigger_condition ∈ {IGNITION_FROM_PENDULUM_ZONE, CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE} → activation_source=PENDULUM_ZONE
        # 9. trigger_condition ∈ {ON_SYNCHRO_SUMMON, ON_FUSION_SUMMON, ON_XYZ_SUMMON, ON_LINK_SUMMON}且effect含自身约束 → activation_source=EXTRA_DECK（从额外卡组出场后立即在场上触发，但源出自额外卡组）
        # 10. 默认回退 → activation_source=FIELD（大多数怪兽效果在场上发动）
        # 影响维度：
        #   - VUL（§6.3）：GY/BANISH→VUL移至墓地/除外区脆弱性子系统，场上脆弱性不适用
        #   - ISD（§4.1）：GY/BANISH→需两段式出场路径（上场→送墓/除外），见P49-FIX-3
        #   - DB（§6.1）：GY/BANISH→对手干扰窗口从"召唤时反制"变为"墓地/除外区反制"
        #   - COST价值（§3.2.2）：COST_BANISH_SELF从GY发动→使用GY折扣(-1.5)非FIELD折扣(-3.0)，见P49-FIX-6
    triggered_passive: bool      # P26新增·I1修复：标记"由一次性触发开启的持续效果"模式（如FLIP→WHILE_ON_FIELD持续）。当True时：(1) timing_window_multiplier按触发源（如ON_FLIP）计算；(2) duration_multiplier按持续类型（如WHILE_ON_FIELD）计算；(3) 两者均适用而非互斥。默认False（传统模式：触发和持续二选一）
    self_lock: List[Lock]        # 自肃列表（见 §6.2.3）
    summon_origin_requirement: Enum | None  # PASSIVE/AUTO_APPLY 效果的前置出场方式条件
        # RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED /
        # LINK_SUMMONED / SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY / SPECIAL_SUMMONED_BY_OWN_RULE
        # P53-ARCH-9新增：SPECIAL_SUMMONED_BY_OWN_RULE——通过自身的SUMMON_RULE文本特殊召唤
        # 若非 ANY → 该效果仅在卡以指定方式出场后适用，保护/增益价值 × sumon_origin_discount
        # P53-FIX-2："这个方法特殊召唤的这张卡"→自动检测为SPECIAL_SUMMONED_BY_OWN_RULE
    summon_material_condition: SummonMaterialCondition | None  
        # 召唤时的素材条件限制（如"只使用仪式怪兽作仪式召唤的这张卡"）
        # 此条件比 summon_origin_requirement 更苛刻——不仅要求"仪式召唤"，还要求
        # "全部素材都是仪式怪兽"。若存在 → 该 PASSIVE 效果的价值额外 ×0.6（极苛刻条件折扣）
    atoms: List[AtomEffect]      # 原子效果列表（见 §3.1）
    costs: List[CostAtom]        # 费用原子列表（见 §3.5）
    conditional_effect_grant: ConditionalEffectGrant | None  # P35新增·GAP-CRITICAL修复：条件性效果获得（见 §2.6 规则8）
        # 若为 None → 无素材条件解锁效果
        # 若非空 → 该效果实际仅在素材条件满足时才可获得（如"这张卡有「XX」在作为超量素材的场合，得到以下效果"）
    conditional_amplification: ConditionalEffectAmplification | None  # P55新增·ARCH-2：条件性效果增强（见 §2.6 规则11·§3.4.1.1）
        # 若为 None → 无条件性增强
        # 若非空 → 效果总是可发动，但若满足场上条件时效果增强/追加额外效果
}

> **分区域频率限制**（灵摆怪兽）：灵摆卡有两套独立频率限制（灵摆效果 vs 怪兽效果），
> 以 `frequency_restrictions: Dict[EffectSourceZone, FrequencyRestriction]` 分区存储：
> `PENDULUM_ZONE → 灵摆效果的频率限制`，`MONSTER_ZONE → 怪兽效果的频率限制`。
> 非灵摆怪兽使用单个 `frequency_restriction` 字段（向后兼容）。

#### 2.3.1 spell_speed 自动推演规则

部分触发效果未显式声明"对方回合也能发动"，但触发条件可在任意玩家回合满足，应自动推演为 spell_speed=2。

**排除项**（以下不适用自动推演，spell_speed 自定义处理）：
- `AUTO_APPLY_ON_SUMMON` → spell_speed=0（不进入连锁）
- `AUTO_APPLY_FLAG_THEN_TRIGGER` → 待 primary_trigger 判定（见 §2.4.1）
- `SUMMON_RULE` → spell_speed=0（不进入连锁）
- `NAME_TREATED_AS_ARCHETYPE` → spell_speed=0（不进入连锁，非效果性规则声明）
- `NAME_TREATED_AS_SPECIFIC_CARD` → spell_speed=0（不进入连锁，非效果性卡名规则声明）

**推演步骤**：

1. **文本关键词优先**：若文本含以下任一模式 → spell_speed ≥ 2：
   - "对方回合也能发动"（最标准格式）
   - "自己·对方回合才能发动"（中点分隔缩写格式）
   - "双方回合也能发动" / "双方回合才能发动"
   - "任一方的回合也能发动"
   - "在自己或对方回合才能发动"
   - **（P32新增·G1/P1修复）回合/阶段/步骤通配扩展**：`自己·对方的(?:回合|主要阶段|战斗阶段|伤害步骤|结束阶段|准备阶段|抽卡阶段)(?:也)?(?:才)?能发动`
     - 覆盖「自己·对方的主要阶段才能发动」（如星辰龙 天蝎龙效果①的 Quick Effect 语义）
     - 覆盖「自己·对方的战斗阶段才能发动」（如手坑类在双方战阶均可发动）
     - 判定逻辑：中点分隔"自己·对方"明确表达OR语义（任意玩家均可），后接任意游戏时间窗口（回合/阶段/步骤）→ 该效果天然可在对方回合发动 → spell_speed ≥ 2
     - 此前仅匹配"回合"关键词导致对"主要阶段"/"战斗阶段"等变体漏判，造成 speed_multiplier 从1.3（SS2）错降为1.0（SS1），ICP低估约23%

2. **卡片类型自动推演**（P42修正·CR-1）：
   根据OCG规则书，怪兽的诱发效果（トリガー効果）**始终是 spell_speed=1**，无论触发事件发生在谁的回合。Spell Speed 2 仅由以下来源赋予：
   - **卡片类型天然SS2**：速攻魔法（QUICKPLAY）、通常陷阱（NORMAL TRAP）、永续陷阱（CONTINUOUS TRAP）→ 自动 spell_speed=2
   - **卡片类型天然SS3**：反击陷阱（COUNTER TRAP）→ 自动 spell_speed=3
   - **文本关键词SS2**：怪兽效果文本含"对方回合也能发动"、"自己·对方回合"、"双方回合"等明确声明→ spell_speed=2（Quick Effect）
   - **"对方"关键词检测**（§2.3.1 规则P16）：触发条件含"对方"且事件天然发生在对方回合→ spell_speed=2
   - **ON_SPECIAL_SUMMON_ATTEMPT**：召唤无效窗口效果 → 始终 spell_speed≥2（OCG规则要求）
   - **ON_OTHER_CARD_ACTIVATE**：对方发动卡/效果时响应（如手坑）→ 需检测文本含"对方"且无"自己回合"限定 → spell_speed=2
   - **（P56新增·ARCH-2）"其他卡"主语等价检测**：当触发条件文本以"其他卡"（other card）为主语时（如"其他卡的效果发动时才能发动"、"其他卡的效果发动时，...才能发动"），此表述在OCG中与"对方把卡的效果发动时"和"自己把卡的效果发动时"的OR是等价的——事件天然可在双方回合发生，效果实质上是Quick Effect。新增检测规则：(a) 在trigger_condition判定为ON_OTHER_CARD_ACTIVATE后，提取condition_text中的触发主语；(b) 若主语为"其他卡"（而非仅"对方"）→ 自动推演spell_speed=2，不要求"自己回合"豁免检查（因为"其他卡"自身不排除对方，天然包含对方回合事件）；(c) 触发主语分类使用TriggerSubjectClassifier（P56-ARCH-2}）：OPPONENT（"对方"）→ spell_speed=2（对方回合事件天然存在于对方的回合操作中）；OTHER（"其他卡"）→ spell_speed=2（事件在双方回合均可发生）；SELF_OR_OPPONENT（"自己·对方"）→ spell_speed=2；SELF_ONLY→ spell_speed=1。区分规则：扫描condition_text中"其他卡"+"发动"+"时/场合"→若"其他卡"出现在触发事件主语位置→TriggerSubject=OTHER；(d) 此规则同时影响DB维度的响应型去除检测正则（见§6.1/§3.2.1 F is_responsive_removal的正则扩展）——从仅检测"对方"扩展为同时检测"其他卡"。影响范围：~100+张使用"其他卡"作为触发主语的Quick Effect怪兽（如马格努姆效果②、DDD怒涛大王凯撒等）。timing_window修正：OTHER主语比OPPONENT更宽（可连锁自己效果→+0.15 timing_window溢价），但比SELF_OR_OPPONENT窄（明确双主语的OR逻辑正式声明了双方均可→OTHER的隐含等价性比显式声明略保守，-0.05）

   > **P42修正说明**：旧版白名单（§2.3.1 规则2）将大量触发条件（ON_DESTROYED, ON_SENT_TO_GY, ON_BANISHED, ON_DAMAGE_STEP等）自动推演为spell_speed=2，理由是"触发事件在双方回合均可发生"。这与OCG规则书**直接矛盾**——怪兽的诱发效果始终是SS1，"触发事件可发生在对方回合"≠"该效果是Quick Effect"。此修正确保怪兽诱发效果不再被系统性高估30%（speed_multiplier从1.3恢复为1.0）。

   **⚠️ 代破效果（DESTROY_SUBSTITUTE）的 spell_speed 覆盖规则**：若效果文本匹配代破模式（含"作为代替"+"取除"/"送去墓地"等），**必须强制改写为 spell_speed=0**（不进入连锁）。代破是自动适用的永续类效果。

   **⚠️ ON_DAMAGE_STEP 子类型继承链澄清（P42修正）**：伤害步骤中触发的怪兽诱发效果（如"被战斗破坏时发动"）是 spell_speed=1（怪兽诱发效果默认）。伤害步骤可以在双方回合发生，但这只影响 timing_window_multiplier 的取值（取双方回合的OR概率），不影响 spell_speed。若文本明确声明"对方回合也能发动"等Quick Effect关键词→spell_speed=2。若怪兽效果在伤害步骤的触发窗口要求己方怪兽必须为参战方（如"这张卡以外的自己怪兽进行战斗"），则即使对方攻击己方怪兽时也会进入伤害步骤，spell_speed 仍为SS1但可触发——这是事件自身属性，非Quick Effect标识。

3. **排除名单**（以下触发条件天然 spell_speed=1，不适用任何SS2推演）：
   `ON_MAIN_PHASE`, `ON_BATTLE_PHASE`, `ON_END_PHASE`, `ON_STANDBY_PHASE`,
   `IGNITION`, `PASSIVE`, `ON_SUMMON`, `ON_PENDULUM_SUMMON`,
   `ON_SYNCHRO_SUMMON`, `ON_FUSION_SUMMON`, `ON_XYZ_SUMMON`, `ON_LINK_SUMMON`, `ON_RITUAL_SUMMON`,
   `ON_FLIP_SUMMON`, `ON_FLIP`,
   `CONDITIONAL_IGNITION_FROM_*`, `IGNITION_FROM_HAND`, `IGNITION_FROM_PENDULUM_ZONE`
   > 怪兽效果默认 spell_speed=1。仅当文本含Quick Effect关键词（"对方回合也能发动"等）或卡片为陷阱/速攻魔法时才为SS2/SS3。

3.1 **ON_BATTLE_DESTROYED_OPPONENT_MONSTER**：
   此触发条件表示"自己战斗破坏对方怪兽"——主动触发，仅在己方回合攻击时发生。默认 spell_speed=1。若效果文本含"对方回合也能发动" → spell_speed=2。

4. **ON_SPECIAL_SUMMON / ON_SPECIAL_SUMMON_ATTEMPT**：
   - ON_SPECIAL_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合特召的卡 → spell_speed=2
   - ON_SPECIAL_SUMMON_ATTEMPT: **始终 spell_speed=2**（召唤之际的窗口仅在召唤行为进行中可用，且触发条件含"对方"→天然指定对方回合事件）

4.1 **ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON / ON_XYZ_SUMMON / ON_LINK_SUMMON / ON_RITUAL_SUMMON / ON_PENDULUM_SUMMON（P17修复）**：
   - 默认 spell_speed=1（怪兽诱发效果），若文本含Quick Effect关键词 → spell_speed=2
   - ON_RITUAL_SUMMON: 默认 spell_speed=1（仪式召唤始终在己方回合）
   - ON_PENDULUM_SUMMON: 默认 spell_speed=1（灵摆召唤仅在己方主要阶段）
   - **"对方"关键词检测规则**（P16修复·P48增强·EMP-3）**：若触发条件文本中含有"对方"（如"对方特殊召唤之际"、"对方怪兽召唤时"等），且该事件天然发生在对方回合（如召唤、攻击宣言、效果发动等对方主动操作），则**直接推演 spell_speed≥2**。判定方式：(1) 提取 condition_text 中是否含"对方"；(2) 判断该触发事件是否由对方主动行为引发；(3) 若是 → spell_speed = 2（或3，若文本含"才能发动"且卡为反击陷阱）。**P48增强（EMP-3）**：正则从 `对方(?:特殊召唤|召唤|把怪兽|把卡|发动|进行)` 放宽为 `对方.{0,15}(?:特殊召唤|召唤|把怪兽|把卡|发动|进行)`——允许"对方"与动作词之间最多15个字符的中间修饰文本，覆盖"对方场上的怪兽的效果发动时"等语序（"场上"位于"对方"和"发动"之间）。影响~50+张使用复杂状语修饰的Quick Effect卡片 |

| 枚举值 | 中文文本模式 | 说明 |
|--------|-------------|------|
| ON_SUMMON | "召唤成功时/场合" | 含通常召唤、反转召唤、特殊召唤 |
| ON_NORMAL_SUMMON | "通常召唤成功时/场合" | 仅通常召唤（表格中未列全，完整匹配见附录A） |
| ON_SPECIAL_SUMMON | "特殊召唤成功时/场合" | |
| ON_PENDULUM_SUMMON | "灵摆召唤成功时/场合" | 灵摆召唤是特殊召唤的子集，但触发概率显著低于普通特召（需凑齐两个刻度+手中有对应等级怪兽）。在 §2.4 触发概率推演中，ON_PENDULUM_SUMMON 的触发概率 = ON_SPECIAL_SUMMON 概率 × 0.35（灵摆召唤的额外门槛）。spell_speed=1（灵摆召唤仅在己方主要阶段可执行） |
| ON_FLIP_SUMMON | "反转召唤成功时/场合" | 仅主动反转召唤操作时触发（玩家主动操作）。区别于 ON_FLIP（经典反转触发，覆盖反转召唤+被战斗翻开+被效果翻开）。spell_speed=1（反转召唤仅在己方主要阶段可主动执行） |
| ON_FLIP | "反转[：:]"（文本以"反转："开头） | **经典FLIP触发（P26新增·G2修复）**：卡从里侧变为表侧的任何情形——含反转召唤、被战斗翻开、被效果翻开。这是FLIP效果怪兽的标准格式，比 ON_FLIP_SUMMON（仅反转召唤）的触发范围更广。触发概率 = 反转召唤概率(0.20) OR 被战斗翻开概率(0.30) OR 被效果翻开概率(0.15) = 1-(1-0.20)×(1-0.30)×(1-0.15) ≈ 0.524，保守取 0.42。spell_speed=1（FLIP效果是诱发效果，非诱发即时效果，仅在满足时机时可发动）。**可主动触发修正**：盖放是主动的（玩家选择里侧守备表示通常召唤/盖放），但"翻开"需要等待下回合或对方攻击——不完全可控。可主动触发修正 = ×1.2。**timing_word处理**：FLIP效果的"反转："无"时"或"场合"关键字，应硬编码为 IF 语义（OCG规则中FLIP效果在反转后必然发动，不miss timing），timing_word_multiplier=1.0。**frequency物理限制**：FLIP怪兽一旦表侧表示在场，无法再次反转（除非通过卡的效果再次变为里侧再翻开），这是物理限制而非文本限制。对 is_flip=True 且 frequency_restriction==NO_RESTRICTION 的怪兽，frequency_multiplier 自动修正为 ×1.5（见§3.5） |
| ON_SYNCHRO_SUMMON | "同调召唤成功时/场合" | **同调召唤作为触发条件**（P17修复）：同调召唤是特殊召唤的子集，但触发窗口比泛用特召窄。同调召唤仅在己方主要阶段可执行（除非有"对方回合同调召唤"类效果），需要场上存在调整怪兽+非调整怪兽（等级合计=目标等级），且不消耗通召权。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.40（同调召唤的额外门槛：需调整+非调整同时在场+等级匹配）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合同调召唤的卡（如"紧急同调"）→ spell_speed=2。详见 §3.3 时机窗口乘数表。**自身上场触发 vs 任意触发区分（P18修复）**：若文本明确为"这张卡同调召唤成功时"（自身）而非"怪兽同调召唤成功时"（任意），则 timing_window_multiplier 额外 ×0.65（自身约束使窗口更窄——必须此卡自身被同调召唤，而非任意同调召唤）。区分正则：含"这张卡"+"同调召唤成功"= 自身约束；不含"这张卡"= 泛用触发 |
| ON_FUSION_SUMMON | "融合召唤成功时/场合" | **融合召唤作为触发条件**（P17修复）：融合召唤需要融合魔法/效果+素材，触发概率 = ON_SPECIAL_SUMMON 概率 × 0.38（融合的额外门槛：需特定魔法/效果+素材在手/场上）。spell_speed=1（默认仅在己方回合触发）。**自身约束区分（P18修复）**：同 ON_SYNCHRO_SUMMON 规则 |
| ON_XYZ_SUMMON | "超量召唤成功时/场合" | **超量召唤作为触发条件**（P17修复）：超量召唤需要同等级怪兽2只以上在场，触发概率 = ON_SPECIAL_SUMMON 概率 × 0.45（超量门槛略低于同调/融合，因不需调整/魔法卡）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合超量召唤的卡（如"超量叠光延迟"类效果）→ spell_speed=2。**自身约束区分（P18修复）**：同 ON_SYNCHRO_SUMMON 规则 |
| ON_LINK_SUMMON | "链接召唤成功时/场合" | **链接召唤作为触发条件**（P17修复）：链接召唤需要任意怪兽凑齐LINK值，门槛最低。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.55（链接召唤门槛最低：不需调整/魔法/同等级）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合链接召唤的卡（如"I:P伪装舞会莱娜"类效果）→ spell_speed=2。**自身约束区分（P18修复）**：若文本为"这张卡连接召唤的场合"（自身召唤触发），timing_window_multiplier 额外 ×0.65（必须此卡自身被链接召唤，而非场上任意链接召唤）。泛用链接触发（如"怪兽链接召唤成功时"）不适用此折扣。区分正则：含"这张卡"+"链接/连接召唤"= 自身约束；不含= 泛用触发 |
| ON_RITUAL_SUMMON | "仪式召唤成功时/场合" | **仪式召唤作为触发条件**（P17修复）：仪式召唤需要仪式魔法+素材。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.30（仪式召唤额外门槛最高：需特定仪式魔法+凑齐素材等级）。spell_speed=1（默认仅在己方回合触发）。**自身约束区分（P18修复）**：同 ON_SYNCHRO_SUMMON 规则 |
| ON_SPECIAL_SUMMON_ATTEMPT | "对方只把怪兽1只特殊召唤之际" / "对方特殊召唤之际" / "怪兽特殊召唤之际" | **召唤之际（召唤无效窗口）**：比 ON_SPECIAL_SUMMON（召唤成功时）更窄的窗口，在召唤行为正在发生但尚未成功时发动。类似于反击陷阱的"发动之际"窗口。timing_window_multiplier = 0.10（极窄窗口，仅次于伤害计算时的 0.15）。默认 spell_speed=2（只能在召唤发生过程中响应，通常发生在对方回合）。详见 §3.3 时机窗口乘数表 |
| ON_SENT_TO_GY | "被送去墓地时/场合" | 从场上 |
| ON_DESTROYED | "被破坏时/场合" | 区分战斗破坏和效果破坏 |
| ON_BATTLE_DESTROYED | "被战斗破坏时/场合" | |
| ON_EFFECT_DESTROYED | "被效果破坏时/场合" | **P48-FIX-1·正则句法泛化**："被效果破坏"的文本模式包含多种施动者名词变体，框架使用泛化正则 `被.{0,8}的?效果破坏` 覆盖全部变体：(a) `被效果破坏`（无施动者）；(b) `被对方的效果破坏`（对方施动）；(c) `被卡的效果破坏`（泛指名词"卡"施动，如薰风松鼠全系列）；(d) `被怪兽的效果破坏`（泛指"怪兽"施动）；(e) `被魔法卡的效果破坏`； (f) `被陷阱卡的效果破坏`。泛化后.{0,8}接受任意0~8字符的施动者名词嵌入，确保早期OCG非PSCT格式卡片不被错误回退为IGNITION。影响范围：~100+张。**P48-FIX-5·主动触发修正**：ON_EFFECT_DESTROYED添加可主动触发修正×1.5——玩家可通过使用己方卡的效果主动破坏C来触发（自毁→浮游链），不依赖对手的去除行为。此修正与timing_window基础值（0.35）相乘→0.525。若同时考虑对手效果破坏的被动路径（对方去除C），综合触发概率=1-(1-0.525)×(1-0.35)=0.691。详见§3.3时机窗口的PROACTIVE_TRIGGERS表 |
| ON_BATTLE_DESTROYED_OPPONENT_MONSTER | "这张卡战斗破坏对方怪兽时/场合" / "战斗破坏对方怪兽时" | **主动触发**：自己战斗破坏对方怪兽（非被动被战破）。玩家可选择攻击目标，故有主动性。spell_speed=1（默认在己方回合攻击时触发，若文本含"对方回合也能发动"则为2）。timing_window_multiplier=0.35（战斗破坏窗口）。可主动触发修正 ×1.5。区别于 ON_BATTLE_DESTROYED（被动被战斗破坏）和 ON_DAMAGE_STEP_AFTER（伤害计算后，窗口类似但触发条件完全不同）。正则：`这张卡战斗破坏(对方)?怪兽时/场合` / `(自己的)?怪兽战斗破坏对方怪兽时/场合` |
| **ON_BATTLE_DESTROYED_MONSTER_ALL** | **"怪兽的战斗让怪兽被破坏时/场合" / "怪兽战斗破坏怪兽时/场合"** | **P49-FIX-2·非自身主语战破触发——泛用版**：触发事件的主体不是"这张卡"，而是"任意（或满足scope的）怪兽"。覆盖第12期OCG使役式措辞"X的战斗让Y被破坏"和直陈式"X战斗破坏Y"两种句式。此枚举的核心区别：(1) 触发主语非C自身——C仅为监视者；(2) 被破坏对象不限owner——可以是对方怪兽也可以是己方怪兽；(3) 须配合TriggerConstraint/scope进一步限缩触发源（如字段、种族等）。timing_window_multiplier=0.30（任意怪兽战破的窗口，比自身作为参战方的ON_BATTLE_DESTROYED_OPPONENT_MONSTER的0.35略低，因为触发更被动——依赖他人行动）。可主动触发修正×1.35（玩家可通过己方怪兽选择攻击目标来创造此事件）。提取正则：
> - 使役式（第12期）：`(\S+?)的战斗让怪兽被破坏(?:送去墓地)?的?时/?(?:场合)` / `(\S+?)怪兽的战斗让(?:对方)?怪兽被破坏(?:的)?场合`
> - 直陈式（通用）：`(\S+?)怪兽战斗破坏(?:对方)?怪兽时/场合`
> - 提取scope规则：若触发源主语前有字段「XX」→ 结合ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER；若触发源主语前有种族名→结合TRIGGER_SOURCE_SCOPE(RACE)；若有"自己的"→附加OWN_MONSTER TriggerConstraint（timing_window额外×0.85，仅己方怪兽战破才触发）。详见P49-FIX-11 |
| **ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER** | **"自己的「XX」怪兽的战斗让怪兽被破坏时/场合" / "自己的「XX」怪兽战斗破坏怪兽时/场合"** | **P49-FIX-2·字段约束版**：ON_BATTLE_DESTROYED_MONSTER_ALL的子类型——触发源被限定为特定字段的己方怪兽。timing_window = 0.30 × ARCHETYPE scope quality(×0.65) × OWN_MONSTER(×0.85) ≈ 0.166。可主动触发修正×1.35→约0.224。此枚举用于精确匹配"自己的「淘气仙星」怪兽的战斗让怪兽被破坏时"等字段约束战破触发。提取正则：`自己的「([^」]+)」怪兽的战斗让怪兽被破坏(?:的)?时/?(?:场合)` / `自己的「([^」]+)」怪兽战斗破坏(?:对方)?怪兽时/场合`。scope部分存入trigger_source_scope（ARCHETYPE,"淘气仙星"），quality_multiplier=×0.65（见P49-FIX-10） |
| ON_DESTROYED_BY_OPPONENT_EFFECT | "被对方的效果破坏时/场合" | 仅对方效果破坏 |
| ON_DESTROYED_BY_OPPONENT_BATTLE | "被对方战斗破坏时/场合" | 仅对方战斗破坏 |
| ON_LEFT_FIELD_BY_OPPONENT | "因对方从场上离开时/场合" | 因对方行为离场 |
| ON_BANISHED | "被除外时/场合" | **P25修复·GAP-5·P42修正**：新增 sub_type 拆分以区分"从何处除外"的触发约束。默认 spell_speed=1（怪兽诱发效果）。sub_type 枚举： |
| ON_BANISHED_FROM_HAND | "从手卡被除外时/场合" | 仅当卡从手卡被除外时触发（如对方发动"墓穴的指名者"、自身作为代破代价从手卡除外等）。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.22（手卡除外事件较场上除外更罕见）。提取正则：`从手卡除外的场合` / `从手卡被除外的场合` |
| ON_BANISHED_FROM_GY | "从墓地除外的场合" | 仅当卡从墓地除外的场合触发。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.28（墓地除外比手卡除外略常见，因 D.D.乌鸦类手坑在环境中的使用频率）。提取正则：`从墓地除外的场合` / `从墓地·手卡除外的场合`（复合来源详见下一行） |
| ON_BANISHED_FROM_HAND_GY | "从手卡·墓地除外的场合" | 复合来源除外触发。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.25（手卡+墓地复合来源，取两者概率加权：0.4×0.22 + 0.6×0.28 = 0.256）。提取正则：`从手卡·墓地除外的场合` / `从手卡·墓地(被)?除外的场合` |
| ON_BANISHED_FROM_FIELD | "从场上除外的场合" | 仅当卡从场上除外的场合触发。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.35（场上除外最常见，因"大逮捕"类、墓穴类、除外系去除等）。提取正则：`从场上除外的场合` / `从自己场上除外的场合` |
| ON_BANISHED_FROM_DECK | "从卡组除外的场合" | 极罕见触发条件（如被"强欲而贪欲之壶"里侧除外）。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.10（极窄窗口）。提取正则：`从卡组除外的场合` / `从卡组(被)?里侧除外的场合` |
| ON_BANISHED | "被除外时/场合"（无来源限定） | 默认泛用匹配，覆盖所有除外事件。spell_speed=1（怪兽诱发效果）。若文本含"对方"→ spell_speed=2。timing_window_multiplier = 0.30（泛用除外触发）。若文本含"从手卡·墓地除外的场合"等来源限定 → 自动匹配更具体的 sub_type；若无来源限定 → 使用泛用 ON_BANISHED。判定优先级：来源限定模式 > 泛用 ON_BANISHED 模式 |

#### 2.3.2 元效果子系统（Meta-Effect Subsystem·P54新增·ARCH-1）

> **设计目的**：框架的spell_speed推演规则（§2.3.1）将spell_speed建模为每张卡独立、解析时静态确定的属性。但部分效果（如自奏圣乐·通天塔的"自己场上的连接怪兽以及自己墓地的怪兽发动的效果变成对方回合也能发动"）在运行时修改其他卡效果的属性。此类"元效果"（Meta-Effect）——即"效果的效果"——需要对框架的spell_speed模型进行根本性扩展，使其从静态属性变为可被运行时修改的属性。

##### 2.3.2.1 元效果类型枚举

| 元效果类型 | 枚举值 | 说明 | base_value |
|-----------|--------|------|-----------|
| **spell_speed升级** | `META_SPELL_SPEED_UPGRADE` | 将其他卡效果从SS1升级为SS2（"变成对方回合也能发动"）。这是自奏圣乐通天塔的典范元效果。 | 3.0~5.0（取决于被升级卡的数量与价值） |
| **spell_speed降级** | `META_SPELL_SPEED_DOWNGRADE` | 将其他卡效果从SS2降为SS1（"不能对应这张卡的效果发动把效果发动"等反制类）。 | 2.0~3.0 |
| **激活时机扩展** | `META_ACTIVATION_TIMING_EXPAND` | 扩展其他效果的可用时间窗口（如在对方回合、战斗阶段等也可发动）。与spell_speed升级有重叠但更广义——可影响"仅在自己主要阶段"→"双方主要阶段"等。 | 2.0~4.0 |
| **保护/免疫赋予** | `META_PROTECTION_GRANT` | 赋予其他卡免疫/抗性/不可被取对象等保护属性（区别于H2自免疫——此维度建模"赋予他者抗性"而非"自身抗性"）。如"只要这张卡在场上存在，自己场上的XX怪兽不会成为对方效果的对象"。 | 1.5~3.5 |
| **ATK/DEF光环** | `META_ATK_DEF_AURA` | 光环型ATK/DEF修改——影响场上满足scope的其他怪兽的ATK/DEF。原PASSIVE ATK_GAIN的通用化升级。如"自己场上的暗属性怪兽攻击力上升500"。 | 0.5~2.0 |
| **效果无效化免疫赋予** | `META_NEGATION_IMMUNITY_GRANT` | 赋予其他卡"效果不会被无效化"的属性。与META_PROTECTION_GRANT的子类型。 | 2.0~3.0 |

##### 2.3.2.2 元效果价值计算

元效果的价值**不由自身文本决定**，而由**被影响的卡片集合的价值增量**决定。计算流程：

```python
def calculate_meta_effect_value(C, D, meta_type, affected_scope):
    """
    计算C的元效果对D中其他卡产生的总价值。

    参数:
        C: 持有元效果的卡片
        D: 己方卡组
        meta_type: 元效果类型（如META_SPELL_SPEED_UPGRADE）
        affected_scope: 被影响卡的范围描述（如"自己场上的连接怪兽"+"自己墓地的自奏怪兽"）

    返回: 元效果的总ICP贡献
    """
    total_value = 0.0
    affected_cards = []

    # 1. 确定受影响卡集合
    for each card X in D (X != C):
        if scope_matches(X, affected_scope):
            affected_cards.append(X)

    # 2. 计算每张受影响卡的价值增量
    for each X in affected_cards:
        if meta_type == META_SPELL_SPEED_UPGRADE:
            # spell_speed升级：X的每个SS1效果→临时变为SS2
            for each effect in X.effects:
                if effect.spell_speed == 1:
                    # SS1→SS2：speed_multiplier从1.0→1.3，增量=0.3
                    # 但实际中并非所有效果都受益——仅对方回合有意义的受惠
                    if effect_can_be_useful_in_opponent_turn(effect):
                        value_delta = effect.ICP_before_speed_mult * 0.3
                        # 乘以可达性：X被C的元效果覆盖到的概率
                        reachability = calculate_reachability(C, X, affected_scope)
                        total_value += value_delta * reachability

        elif meta_type == META_PROTECTION_GRANT:
            # 保护赋予：X获得额外保护→X的VUL降低
            vul_delta = calculate_vul_improvement(X, meta_type)
            # VUL提升→ICP间接提升（VUL每降低1点≈ICP提升0.3）
            total_value += vul_delta * 0.3 * reachability

        elif meta_type == META_ATK_DEF_AURA:
            # ATK/DEF光环：直接影响OBB和MAT维度
            combat_value_added = calculate_aura_combat_value(X, C)
            total_value += combat_value_added * reachability

    # 3. 衰减因子：元效果依赖C在场上存活
    persistence_factor = calculate_persistence_factor(C)  # 基于C的VUL
    total_value *= persistence_factor

    # 4. 归一化到大卡组
    total_value /= max(len(D), 1)

    return total_value

def calculate_reachability(C, X, affected_scope):
    """
    计算卡X被C的元效果覆盖到的概率：
    - 若affected_scope=FIELD_LINKED_MONSTER→需要X在场上且是链接怪兽
    - 若affected_scope=GY_MONSTER→需要X在墓地
    - 考虑X的ISD（能否实际出场/进墓）
    """
    if affected_scope.location == FIELD:
        return X.ISD / 10.0  # ISD越高，X越容易在场上
    elif affected_scope.location == GY:
        return X.gy_path_reachability  # 进入墓地的概率
    else:
        return 0.5  # 默认

def effect_can_be_useful_in_opponent_turn(effect):
    """
    判断效果在对方回合是否有用：
    - 触发效果(ON_*)→在对方回合触发时天然有用（阻抗/干扰）
    - IGNITION效果→对方回合无用（只能在己方主要阶段发动）
    - CONDITIONAL_IGNITION_FROM_GY→升级SS2后在对方回合极其有用（墓地阻抗）
    """
    if effect.trigger_condition in [
        'CONDITIONAL_IGNITION_FROM_GY', 'CONDITIONAL_IGNITION_FROM_BANISH',
        'CONDITIONAL_IGNITION_FROM_HAND', 'IGNITION_FROM_HAND'
    ]:
        return True  # 起动效果→SS2后成为Quick Effect阻抗
    elif effect.trigger_condition and effect.trigger_condition.startswith('ON_'):
        return True  # 触发效果在对方回合发动也是阻抗
    else:
        return False
```

##### 2.3.2.3 通天塔（Babel）实例计算

以自奏圣乐·通天塔为典范示例：

```
C = 通天塔（场地魔法）
affected_scope = {
    scope_1: FIELD_LINKED_MONSTER（自己场上的连接怪兽）,
    scope_2: GY_MONSTER_WITH_ARCHETYPE（自己墓地的自奏圣乐怪兽）
}
meta_type = META_SPELL_SPEED_UPGRADE

# 假设D中有以下被影响卡：
# - 伽拉忒亚(Link-2, 场上) → 效果①:SS2已有(I:P在场时)→不受益
#                                      效果②:SS1→升级到SS2→DB增量=
# - 嬉游曲恶魔(墓地) → CONDITIONAL_IGNITION_FROM_GY→SS1→升级到SS2
#   → speed_multiplier: 1.0→1.3, DB维度从≈0（仅己方回合可用）→≈3.0（对方回合阻抗）
# - 卡农曲大炮(墓地) → 同上
# - 谐谑曲骷髅(墓地) → 同上

# 总价值计算：
total_value = sum([
    X.delta_DB × reachability for X in affected_cards
]) × persistence_factor
# ≈ (3.0×0.7 + 3.0×0.65 + 3.0×0.65 + 3.0×0.65) × 0.85 / len(D)
# ≈ 7.95 × 0.85 / 20 ≈ 0.338

# 此价值纳入通天塔的ICP：通天塔自身effect原子≈0（PASSIVE无正收益原子），
# 但MetaEffectGrant贡献≈3.5（归一化后），使其ICP从"近乎0"变为"合理高分"
```

##### 2.3.2.4 MetaEffectGrant 原子类型

在§3.2.1原子类型枚举中新增EE类型——MetaEffectGrant：

```
MetaEffectGrant {
    atom_type: EE
    meta_type: Enum  # META_SPELL_SPEED_UPGRADE / META_ACTIVATION_TIMING_EXPAND / META_PROTECTION_GRANT / META_ATK_DEF_AURA / META_NEGATION_IMMUNITY_GRANT
    affected_scope: List[ScopeCondition]  # 被影响卡的范围条件
    grant_value: float  # 赋予的每张受影响卡的平均价值增量（从计算流程得出）
    persistence_factor: float  # 元效果持续期间C的存活概率（基于C的VUL）
    is_passive: bool  # True=永续型(PASSIVE_META_GRANT)，False=一次性赋予
    spell_speed: int  # 0（不进入连锁，永续适用）
}

base_value = grant_value × num_affected_cards_expected × persistence_factor
# 归一化：除以D大小以反映"在大卡组中的相对价值"
# META_SPELL_SPEED_UPGRADE的典型base_value: 3.0~5.0
# META_PROTECTION_GRANT的典型base_value: 1.5~3.5
# META_ATK_DEF_AURA的典型base_value: 0.5~2.0
```

##### 2.3.2.5 元效果与SYN/DB维度的联动

元效果的价值在ICP中直接体现（作为MetaEffectGrant原子的ICP贡献），同时联动以下维度：

- **SYN维度（§5.10）**：新增meta_effect_synergy——C的元效果赋予X属性→X的价值提升反映为C→X的TO（触发出）贡献。元效果是"赋能型"TO——C不是直接触发X的效果，而是让X的效果变得更有价值。
- **DB维度（§6.1）**：META_SPELL_SPEED_UPGRADE直接影响被升级卡的DB值——SS1→SS2使原本"仅己方回合可用"的效果变为"对方回合阻抗"，DB值从几乎0跃升到可观的干扰值。这是通天塔在DB维度上最重要的贡献。
- **MAT维度（§6.4）**：元效果在对手卡组已知时，评估对手是否有应对C的手段（如去除场地魔法→通天塔失效→所有升级全部回退）。

#### 2.3.3 PASSIVE_META_GRANT 触发条件（P54新增·FIX-7）

> PASSIVE_META_GRANT是PASSIVE的子类型——元效果以永续方式持续赋予其他卡属性，不进入连锁。

**检测规则**：

```python
def detect_passive_meta_grant(effect_text):
    """
    检测效果文本中的"赋予他者属性"模式（区别于"自身属性修改"的PASSIVE）
    """
    patterns = [
        # 模式1：自己场上/墓地的[scope]怪兽发动的效果变成[属性]
        (r'自己场上的(.+?)怪兽发动的效果变[成为](.+?)[。．.]', 'FIELD'),
        (r'自己墓地的(.+?)怪兽发动的效果变[成为](.+?)[。．.]', 'GY'),
        # 模式2：只要这张卡在[区域]存在，自己场上的[scope]怪兽[获得属性]
        (r'自己场上的(.+?)怪兽(?:不?会?)(?:成为|被)(.+?)[。．.]', 'FIELD'),
        # 模式3：自己场上的[scope]怪兽的攻击力·守备力上升[数值]
        (r'自己场上的(.+?)怪兽的攻击力(?:·守备力)?上升(\d+)', 'FIELD_ATK_AURA'),
    ]

    for pattern, location_hint in patterns:
        match = re.search(pattern, effect_text)
        if match:
            scope_desc = match.group(1)
            property_desc = match.group(2) if len(match.groups()) >= 2 else match.group(0)
            # 解析property_desc确定meta_type
            if '对方回合也能发动' in property_desc or '变成.*回合.*发动' in property_desc:
                meta_type = META_SPELL_SPEED_UPGRADE
            elif '不会成为' in property_desc or '不能成为' in property_desc:
                meta_type = META_PROTECTION_GRANT
            elif '不会被无效' in property_desc:
                meta_type = META_NEGATION_IMMUNITY_GRANT
            elif '上升' in property_desc or '下降' in property_desc:
                meta_type = META_ATK_DEF_AURA
            else:
                meta_type = META_ACTIVATION_TIMING_EXPAND  # 默认

            return PASSIVE_META_GRANT(meta_type, scope_desc, location_hint)

    return None  # 非元效果
```

PASSIVE_META_GRANT的spell_speed=0（不进入连锁），timing_window=1.0（持续适用，但受C自身VUL折扣）。

---

### 2.4.0.3 ON_DESTROYED / ON_SENT_TO_GY / ON_BANISHED owner 细分（P45新增·GAP-7修复）

**盲区描述**：当前 ON_DESTROYED / ON_SENT_TO_GY / ON_BANISHED 不考虑破坏/送墓/除外的来源所有者（对方vs己方）。大量卡片需要区分"被对方破坏"（提供补偿）和"被己方破坏"（通常无补偿或触发自毁链）。

**owner 子类型枚举**：

| 枚举值 | 中文文本模式 | timing_window_multiplier | 说明 |
|--------|-------------|------------------------|------|
| ON_DESTROYED_BY_OPPONENT | "被对方破坏时/场合" / "被对方的效果破坏时/场合" | 0.30 | 仅被对方破坏时触发（对方需主动使用去除/战破）。spell_speed=1（怪兽诱发效果），若文本含Quick Effect关键词→spell_speed=2 |
| ON_DESTROYED_BY_OWN | "被自己的效果破坏时/场合" | 0.40 | 仅被己方效果破坏时触发（自毁链/代破触发）。可主动触发修正×1.5（玩家主动选择破坏） |
| ON_DESTROYED_BY_OPPONENT_BATTLE | "被对方战斗破坏时/场合" | 0.35 | 仅被对方怪兽战破时触发。区别于 ON_BATTLE_DESTROYED（不限对方/己方） |
| ON_DESTROYED_BY_OPPONENT_EFFECT | "被对方的效果破坏时/场合" | 0.25 | 仅被对方效果破坏时触发 |
| ON_SENT_TO_GY_BY_OPPONENT | "被对方送去墓地时/场合" / "因对方的效果送去墓地时/场合" | 0.28 | 仅被对方送墓时触发 |
| ON_SENT_TO_GY_BY_OWN | "被自己的效果送去墓地时/场合" | 0.35 | 仅被己方效果送墓时触发 |
| ON_BANISHED_BY_OPPONENT | "被对方除外时/场合" | 0.22 | 仅被对方除外时触发 |
| ON_LEFT_FIELD_BY_OPPONENT | "因对方从场上离开时/场合" | 0.30 | 含破坏/除外/弹回/解放等所有因对方导致的离场方式 |

**OR复合触发检测**：当文本为"被对方怪兽的攻击或者对方的效果破坏送去墓地的场合"时，检测到OR模态：
1. 触发条件为 ON_DESTROYED_BY_OPPONENT（合并ON_DESTROYED_BY_OPPONENT_BATTLE + ON_DESTROYED_BY_OPPONENT_EFFECT）
2. timing_window = 1-(1-0.35)×(1-0.25) = 0.513（两个owner子类型取OR概率）
3. 送墓是破坏后的必然结果（AND关系），不额外乘窗口折扣

**提取正则**：
```python
# ON_DESTROYED owner检测
(?:被|因)对方(?:怪兽的攻击|的效果)(?:破坏) → ON_DESTROYED_BY_OPPONENT
(?:被|因)对方(?:的效果)(?:破坏) → ON_DESTROYED_BY_OPPONENT_EFFECT
(?:被|因)对方(?:怪兽)(?:战斗破坏) → ON_DESTROYED_BY_OPPONENT_BATTLE
(?:被|因)(?:自己|己方)(?:的效果)(?:破坏) → ON_DESTROYED_BY_OWN
# ON_SENT_TO_GY owner检测
(?:被|因)对方.{0,10}(?:送去墓地|送入墓地) → ON_SENT_TO_GY_BY_OPPONENT
(?:被|因)(?:自己|己方).{0,10}(?:送去墓地|送入墓地) → ON_SENT_TO_GY_BY_OWN
# ON_BANISHED owner检测
(?:被|因)对方.{0,10}(?:除外) → ON_BANISHED_BY_OPPONENT
# ON_LEFT_FIELD_BY_OPPONENT检测
因对方从场上离开 → ON_LEFT_FIELD_BY_OPPONENT
```

**判定优先级**：owner细分模式 > 泛用模式。先检测owner限定词，若匹配→使用细分枚举；若无owner限定→回退到泛用ON_DESTROYED/ON_SENT_TO_GY/ON_BANISHED。
| ON_RETURNED_TO_HAND | "回到手卡时/场合" | |
| ON_RETURNED_TO_DECK | "回到卡组时/场合" | |
| ON_TRIBUTED | "被解放时/场合" | **P47补充·timing_window**：被解放触发（被动离场事件）。通常发生在：(a) 上级召唤时被作为素材解放（对手不可选，己方主动操作—可触发修正×1.5）；(b) 被效果解放cost（对方控制，不可主动触发）；(c) 代破解放自身（己方主动选择，可触发修正×1.5）。综合概率：0.25（基础窗口）× 自身约束修正(1.5，若限定自身) → 0.375（自身被解放）。若为泛用"被解放的场合"（不限自身）→ 0.20。spell_speed=1（怪兽诱发效果） |
| ON_USED_AS_MATERIAL | "作为素材送去墓地时/场合" | 同调/融合/Link 召唤用 |
| ON_EQUIPPED | "卡被装备时/场合" / "怪兽被装备卡装备的场合"（P29新增·缺口2补充·P42修正） | **装备事件触发**：场上怪兽被装备卡装备时触发。可在任意玩家的回合发生（对方发动的装备卡、我方在对方回合装备等）。spell_speed=1（怪兽诱发效果）。若文本含"对方回合也能发动"等Quick Effect关键词→ spell_speed=2。timing_window_multiplier = 0.28（装备事件比破坏/送墓更罕见）。此触发条件用于 TO 匹配——当 D 中有卡能在卡被装备时响应（如被 EQUIP_FROM_FIELD_TO_SELF 或 EQUIP_TRANSFER 装备时触发），产生协同。提取正则：`怪兽被装备卡装备的场合` / `卡被装备的场合` / `这张卡被装备卡装备时/场合` / `这张卡被「XX」装备时/场合`（若含指定卡名→ sub_type=EXACT_CARD_EQUIP，额外 ×0.60 卡名约束折扣） |
| ON_LEAVE_FIELD | "从场上离开时/场合" | 穷举见 9.1 |
| ON_ACTIVATION | "发动时/场合" | 该效果本身的发动 |
| ON_OTHER_CARD_ACTIVATE | "对方/自己把卡/效果发动时/场合" | 默认覆盖全部卡/效果类型。若触发文本含"魔法卡"→ 自动设置 sub_type=SPELL_ONLY；含"陷阱卡"→ sub_type=TRAP_ONLY；含"怪兽效果"→ sub_type=MONSTER_EFFECT_ONLY；含"怪兽的效果"→ sub_type=MONSTER_EFFECT_ONLY（日式语序变体）；含"魔法·陷阱卡"→ sub_type=SPELL_TRAP_ONLY；不含上述限定 → sub_type=ALL_CARD_TYPES。sub_type 用于：(1) 窄化 timing_window（见§3.3）：SPELL_ONLY ×0.55，TRAP_ONLY ×0.40，MONSTER_EFFECT_ONLY ×0.85，SPELL_TRAP_ONLY ×0.65，ALL_CARD_TYPES ×1.0；(2) 过滤 TI/TO 匹配（仅匹配对应卡片类型的事件） |
| ON_ATTACK_DECLARED | "攻击宣言时/场合" | |
| ON_BATTLE_DAMAGE | "给予战斗伤害时/场合" | |
| ON_DRAW | "抽卡时/场合" | |
| ON_DISCARD | "被丢弃时/场合" | |
| ON_END_PHASE | "结束阶段" | |
| ON_STANDBY_PHASE | "准备阶段" | |
| ON_MAIN_PHASE | "主要阶段" | |
| ON_BATTLE_PHASE | "战斗阶段" | |
| ON_DAMAGE_STEP | "伤害步骤" | 含子步骤 |
| ON_DAMAGE_STEP_START | "伤害步骤开始时" | 子阶段① |
| ON_DAMAGE_STEP_CALC | "伤害计算时" | 子阶段③，极窄窗口 |
| ON_DAMAGE_STEP_AFTER | "伤害计算后" | 子阶段④ |
| ON_DAMAGE_STEP_END | "伤害步骤结束时" | 子阶段⑤ |
| ON_TARGETED | "被选择为对象时/场合" | **P23修复·子类型拆分**：ON_TARGETED 按取对象来源细分为 ATTACK_TARGET（攻击对象）和 EFFECT_TARGET（效果对象）。文本含"成为攻击·效果的对象时"→ sub_type=BOTH，分别计算 timing_window 后取 max。详见下文 §2.4.0.2 |
| ON_DAMAGE_STEP_START | "伤害步骤开始时" | **P30澄清·GAP-2补充·P42修正**：此触发窗口在双方回合均存在（己方攻击→己方回合伤害步骤；对方攻击→对方回合伤害步骤）。怪兽诱发效果默认 spell_speed=1。若文本含Quick Effect关键词（"对方回合也能发动"等）→ spell_speed=2。timing_window_multiplier = 0.25。若触发文本含"这张卡以外的自己怪兽进行战斗"的前导约束 → 此约束仅限参战方必须是己方怪兽，但不限定回合——对方攻击己方其他怪兽时对方回合也进入伤害步骤。可主动触发修正 ×1.5——玩家通过选择攻击/用其他怪兽主动进入战斗来触发。参见 TriggerConstraint §2.4.2 中的 SELF_MONSTER_IN_BATTLE / EXCLUDES_SELF_AS_PARTICIPANT 建模 |
| ON_LP_CHANGE | "基本分变化时/场合" | |
| ON_EFFECT_DAMAGE | "受到效果伤害时/场合" / "对方受到效果伤害时/场合" | **效果伤害触发（GAP-3修复·新增）**：区别于 ON_BATTLE_DAMAGE（仅战斗伤害）和 ON_LP_CHANGE（任意LP变化）。当卡的产出是 LP_DAMAGE 类型（效果伤害）时，可触发 D 中监听"效果伤害"的卡。timing_window_multiplier = 0.35（效果伤害的窗口）。spell_speed：默认 spell_speed=1，若文本含"对方回合也能发动"→ spell_speed=2。正则：`受到(对方)?效果伤害时/场合` / `对方受到(自己的)?效果伤害时/场合` |
| ON_CHAIN | "连锁X以上" / "连锁卡的效果的发动让...发动时"（P27扩展·GAP-3·P42修正） | **连锁触发条件**（P27重构·GAP-3修复）：ON_CHAIN 拆分为两个子类型以覆盖丰富的链式触发语义。sub_type 枚举：(1) **CHAIN_LINK_N_PLUS**（数值型，如"连锁3以上"）→ timing_window_multiplier = 1/(X+2)（连锁越长越罕见，"连锁2以上"≈0.35，"连锁3以上"≈0.20，"连锁4以上"≈0.10）；(2) **WHEN_CHAINING_TO_CARD_EFFECT**（描述型·P27新增，如"连锁卡的效果的发动让魔法·陷阱·怪兽的效果发动时"）→ 触发窗口：在对方发动卡/效果时连锁发动，chain link ≥ 2（不能在 chain link 1 发动），总是响应对方（而非己方）。基础窗口 = ON_OTHER_CARD_ACTIVATE 窗口(0.40) × 必须在连锁上的概率(0.65，因为 chain link 1 不能发动) × 响应"对方"的折扣(0.90) ≈ 0.234。提取正则：(1) `连锁(\d+)以上`；(2) `连锁.{0,10}(发动|让.{0,10}发动)` / `连锁.{0,15}(才能发动|的场合)`。spell_speed 自动推演 ≥ 2（响应对方发动，且文本含"对方"或"连锁"关键词确认对方回合触发） |
| PASSIVE | "只要这张卡在场上/墓地存在" / "只要这张卡在怪兽区域存在" / "这个方法特殊召唤的这张卡的[属性]变成[值]"（P53-FIX-2新增） | 永续类效果，不触发。若限定为"怪兽区域"（而非泛指"场上"），则效果在卡被移动到魔陷区（如被当作装备卡）后失效。框架默认 PASSIVE 效果域为"场上"，若文本明确写"怪兽区域"→ 在Effect对象中添加 `passive_zone: Enum = MONSTER_ZONE`（枚举: FIELD / MONSTER_ZONE / SPELL_TRAP_ZONE），在 timing 和 vulnerability 中分别评分。"场上"包含怪兽区+魔陷区+场地区；"怪兽区域"仅怪兽区。对大多数卡而言影响微小（仅在被移动到非怪兽区时产生差异），但在精确计分中需保留此区分。\n\n**P53-FIX-2·PASSIVE效果隐式出场条件自动检测**（"这个方法特殊召唤的这张卡"模式）：当effect_text匹配"这个方法特殊召唤的这张卡的[属性]变成[值]"且不含"发动""时/场合""只要...存在"等关键词→自动检测为PASSIVE效果：(1) trigger_condition=PASSIVE；(2) spell_speed=0（不进入连锁，持续适用）；(3) summon_origin_requirement=SPECIAL_SUMMONED_BY_OWN_RULE（出场方式条件折扣×0.7）；(4) timing_window=1.0（持续适用，但受出场条件约束）；(5) is_mandatory=True（自动适用，非玩家选择）。检测正则：`这个方法特殊召唤的这张卡的(攻击力|守备力|攻击力·守备力)变[成位]\d+`。此检测补齐了无传统PASSIVE关键词但实际是永续效果的效果文本模式的判定空白。\n\n**PASSIVE 效果的前置出场方式条件**（summon_origin_requirement）：部分 PASSIVE 效果带有隐含前提——该怪兽必须通过特定方式出场才适用。如"仪式召唤的这张卡在怪兽区域存在"中"仪式召唤的"条件。框架在 Effect 对象中添加 `summon_origin_requirement` 字段（取值: RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED / LINK_SUMMONED / SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY / SPECIAL_SUMMONED_BY_OWN_RULE），默认 ANY 表示无视出场方式。若为非 ANY 值 → 该 PASSIVE 效果的保护/增益价值 ×0.7（出场方式条件折扣），且在 ISD 中该条件增加了实际上场难度。详见 §3.2.1 H3\n\n**triggered_passive 复合模式（P26新增·I1修复）**：当效果结构为"一次性触发 → 持续生效"（如暗眼幻想师的"反转→永续不能攻击"、某些卡"被破坏送入墓地后→只要此卡在墓地存在就适用XX效果"），标记 `triggered_passive = True`：(1) `timing_window_multiplier` 按触发源（如 ON_FLIP×0.42）计算而非 PASSIVE 默认的 ×1.0；(2) `duration_multiplier` 按持续类型（如 WHILE_ON_FIELD×1.0）计算；(3) 两者同时适用。此字段防止将 FLIP→PASSIVE 复合效果误当作纯 PASSIVE（不计触发概率）或纯 ON_FLIP（计触发但不计持续性），漏掉一端的价值。详见 §3.2.1 G1 LOCK 的持续时间 → triggered_passive 联动 |

**P45新增·PASSIVE区域失效场景补充（DIV-5修复）**：
永续效果在"卡存在于指定区域时持续适用"。当怪兽被移动到非怪兽区（如被当作装备卡移到魔陷区、控制权变更等）时，永续效果失效。框架新增以下场景建模：
1. 怪兽被"当作装备卡"装备时→ passive_zone从MONSTER_ZONE变为SPELL_TRAP_ZONE→PASSIVE效果×0（失效）。除非效果文本声明"装备状态下也适用"（如某些同盟怪兽的装备态效果）。
2. 控制权转移后→ 若PASSIVE文本含"自己场上"→对方获得控制权后C在对方场上，"自己"的参照从原持有者变为新控制者→需重新判定PASSIVE作用域。
3. 灵摆怪兽在灵摆区（魔陷区）→被动passive_zone=SPELL_TRAP_ZONE，PENDULUM_SCALE_PASSIVE在此区域生效但怪兽态PASSIVE不生效。
| PASSIVE_SUBSTITUTE | 文本含"可以作为代替"但无"发动"关键词（如"「...的场合，可以作为代替...」"） | **P47新增·FIX-2**：代破效果专用触发条件枚举。代破效果在规则上是永续效果（spell_speed=0，不进入连锁），但其文本常使用触发效果语言（"的场合"）。PASSIVE_SUBSTITUTE 明确区分代破的"伪触发式文本 + 永续本质"——与 ON_DESTROYED（真正的触发式枚举）和 PASSIVE（传统永续枚举）相区别。判定流程：在触发条件判定中，代破检测（含"作为代替"关键词）必须在 ON_* 匹配之前执行；匹配到代破模式后，trigger_condition 设为 PASSIVE_SUBSTITUTE，而非 ON_DESTROYED。此枚举具有以下规则：(1) spell_speed强制=0；(2) timing_window=1.0（持续适用）；(3) frequency_restriction使用RESOURCE_BOUNDED或卡的频率声明（取min）；(4) timing_word=N/A；(5) 不参与§3.3的时机窗口乘数计算。提取正则：同代破原子提取正则（见 §3.2.1 S）。详见下文 §2.3 代破效果触发判定的优先级规则（P47补充） |
| **CONDITIONAL_NORMAL_SUMMON_MODIFICATION** | **"自己场上有「XX」卡N张以上存在的场合，这张卡可以不用解放作召唤" / "[条件]的场合，这张卡可以不用解放作召唤"** | **P51新增·ARCH-1**：条件性通常召唤规则变更。语义本质：在特定场上条件下，此卡的通常召唤手续被临时修改（祭品数减少）。此效果既不是效果发动（不进入连锁，spell_speed=0），也不是永续效果（仅在进行通常召唤时适用），更不是SUMMON_RULE（非硬约束）。判定优先级：在触发条件判定中，此枚举在PASSIVE/SUMMON_RULE检测之后、IGNITION/ON_*之前执行。提取正则：`(.+?)的场合[,，]这张卡可以不用解放作召唤` / `(.+?)存在的场合[,，]这张卡可以不用解放作召唤`。条件字段指定数量（如"2张以上"）→提取条件阈值存入condition_threshold字段。spell_speed=0（不进入连锁），timing_window=N/A（非触发式），frequency=N/A。对应原子类型：NORMAL_SUMMON_COST_REDUCTION（§3.2.1 Z）。ISD中的处理见§4.1.1 ISD conditional_cost_factor（P51-ARCH-4）。影响范围：~50+卡（「可变机兽 炮手龙」「神兽王 巴巴罗斯」「雾之王」「神禽王 亚力克特尔」等） |
| **PASSIVE_CONDITIONAL_SELF_RESTRICTION** | **"自己场上没有其他的「XX」卡存在的场合，这张卡不能攻击" / 「[否定条件]的场合，这张卡不能[行为]」** | **P51新增·ARCH-2**：条件性自身行为限制（PASSIVE子类型）。语义：当条件不满足时，C自身的行为能力被限制（不能攻击/不能发动效果/不能作为素材）。与PASSIVE_CONDITIONAL_SELF_DESTROY（P50-ARCH-1·条件不满足→自毁）的关键区别：此类型是"条件不满足→限制行为"，而非"条件不满足→消灭自身"。与NEGATIVE_AURA（P50-FIX-1·影响其他怪兽的光环型负面）的区别：此类型是对C自身施加的限制。判定流程：在触发条件判定中，先检测"没有...的场合，这张卡不能[攻击/发动/...]"模式→若匹配→trigger_condition=PASSIVE_CONDITIONAL_SELF_RESTRICTION。spell_speed=0（PASSIVE类，不进入连锁），timing_window=1.0（持续适用）。条件满足概率（P(condition_met)）通过condition_satisfaction_probability建模（见§3.4.1 P51扩展）。对应原子类型：SELF_BEHAVIOR_RESTRICTION（§3.2.1 AA）。提取正则：`(?:自己|己方)场上没有其他的?「([^」]+)」卡存在的场合[,，]这张卡不能(攻击|发动|作为.{0,10}素材)` / `没有(.+?)的场合[,，]这张卡不能(.+?)[。．.]`。影响范围：~120+卡（「护封剑之剑士」"不能直接攻击"、「机动要犀 铁犀三角龙」「光道猎犬 雷光」条件性不能攻击等）。详见VUL影响建模（§6.3 P51扩展：条件性行为限制的对手应对策略改变） |
| IGNITION | 无触发条件，主要阶段主动发动 | 起动效果 |
| ON_ANY | 无条件，随时可发动（如手坑的"丢弃发动"） | |
| ON_ACTIVATION_CONDITIONAL | "自己/对方场上有[条件]的场合才能发动" | 魔法/陷阱卡带场上条件才能发动（非怪兽自身存在区域的条件） |
| CONDITIONAL_IGNITION_FROM_HAND | "这张卡在手卡存在，[条件]的场合才能发动" / "[场上条件]，这张卡可以从手卡特殊召唤"（P24扩展·G10） | 需要满足场上条件的手卡起动效果。**P24扩展**：新增对「[条件]的场合，这张卡可以从手卡特殊召唤」模式的匹配。此模式的特征是：(1) 文本含条件子句（如"对方场上有怪兽存在，自己场上没有怪兽存在的场合"）；(2) 效果结果是从手卡自身特召；(3) 但不含显式的"这张卡在手卡存在"声明。提取正则：`(.+?)的场合.{0,5}这张卡可以从手卡特殊召唤`——优先检测条件+手卡特召模式，匹配后 trigger_condition 设为 CONDITIONAL_IGNITION_FROM_HAND（扩展版），且 timing_window_multiplier 额外 ×0.70（条件概率折扣，见 G15·M5）。与 IGNITION_FROM_HAND 的区别：后者无条件子句（无条件从手卡自跳），前者有场上条件约束 |
| CONDITIONAL_IGNITION_FROM_GY | "这张卡在墓地存在，[条件]的场合才能发动" | 需要满足场上条件的墓地起动效果 |
| CONDITIONAL_IGNITION_FROM_HAND_GY | "这张卡在手卡·墓地存在，[条件]的场合才能发动" | 需要满足场上条件的手卡/墓地双位置起动效果 |
| CONDITIONAL_IGNITION_FROM_BANISH | "这张卡在除外状态，[条件]的场合才能发动" | 需要满足场上条件的除外区起动效果 |
| CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE | "这张卡在灵摆区存在，[条件]的场合才能发动" | 从灵摆区发动的条件式起动效果（如灵摆区的自跳、检索、破坏等）。区别于 CONDITIONAL_IGNITION_FROM_HAND：灵摆区是场上区域（魔陷区），卡已在场上可见。触发概率：需先有刻度配合将此卡放置到灵摆区 → ISD_PATH = PENDULUM_PLACEMENT，在 §4.3 中为其分配独立的条件扣分规则 |
| IGNITION_FROM_HAND | 效果文本含"从手卡特殊召唤"，且 cost/condition 中无"把自己解放/把自己场上...送去墓地"，且无"时/场合"触发词 | 手发起动效果：不依赖场上存在，从手卡可直接发动自身特召（非手坑，spell_speed=1）。区别于手坑类（ON_ANY + spell_speed≥2）和 CONDITIONAL_IGNITION_FROM_HAND（文本含"这张卡在手卡存在"） |
| SELF_SPECIAL_SUMMONS_EXACT_NAME | "自己把「XX」特殊召唤的场合才能发动"（P23新增） | **自己特殊召唤特定卡名怪兽时触发**：与 ON_SPECIAL_SUMMON（泛用特召触发）不同——此触发条件限定为"玩家自己"主动特召了一只**特定卡名**的怪兽。窗口极窄：需要玩家先有手段特召指定卡名的怪兽（通常通过其他卡的效果或正规出场），且该卡名的匹配是精确的。timing_window_multiplier = ON_SPECIAL_SUMMON(0.45) × 精确卡名约束(0.60) × 自身特召约束(0.80) = 0.216（即仅在自己的特定卡名怪兽出场时才能触发）。spell_speed 默认=1（在自己回合特召青眼白龙等），若 D 中存在可在对方回合特召该卡名怪兽的卡 → spell_speed=2。提取正则：`自己把「([^」]+)」特殊召唤的场合` / `自己对「([^」]+)」的特殊召唤成功时`。区别于 ON_SPECIAL_SUMMON（不限定"自己"特召且不限定卡名） |
| IGNITION_FROM_PENDULUM_ZONE | 灵摆效果文本中含"这张卡特殊召唤"（自身从灵摆区特召），且无"时/场合"触发词和场上条件 | 从灵摆区发动的起动效果：该卡已在灵摆区（作为刻度卡），主动发动效果将自身从灵摆区特殊召唤到怪兽区。spell_speed=1。在 ISD 中不占用通召权。区别于 CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE（需额外场上条件） |
| PENDULUM_PLACEMENT | 灵摆怪兽可从手卡直接放置到灵摆区（不占通召权，不进入连锁） | **灵摆区放置**：灵摆怪兽的第二出场路径。ISD 计算中作为独立路径处理（9.5 → 类似魔法卡直接发动）。spell_speed = 0（不进入连锁）。不是效果触发的，而是规则动作。在 §4.1.1 ISD 中：灵摆怪兽 ISD = max(通常召唤 ISD, PENDULUM_PLACEMENT ISD=9.5) |
| ON_DETACHED_AS_XYZ_MATERIAL | "作为超量素材被取除的场合" / "超量素材的这张卡为让超量怪兽的效果发动而被取除的场合" | 超量素材取除触发（可发生在任意玩家的回合） |
| ON_ATTACHED_AS_XYZ_MATERIAL | "成为超量素材的场合" | 被叠放为素材时触发 |
| AUTO_APPLY_ON_SUMMON | "召唤时适用" / "特殊召唤时适用" / "召唤的回合适用" / "特殊召唤的回合适用" | 召唤瞬间自动生效、无需发动的半永久/临时效果。区别于 ON_SUMMON（需要发动），AUTO_APPLY 是"适用"而非"发动"。spell_speed 不适用（不进入连锁），但有时限（如"这个回合"）。详见 §3.2.1 H1 对自动适用保护效果的专用建模 |
| AUTO_APPLY_FLAG_THEN_TRIGGER | "被送去墓地的回合的结束阶段才能发动" / "被[事件X]的回合的[阶段Y]才能发动" | **复合/延迟触发**：一级事件（送墓）标记卡片状态，在当回合特定阶段延迟触发二级效果。需要两个条件同时满足：（1）一级事件已发生；（2）特定阶段已到达。实现为 CompoundTrigger（见下文） |
| PENDULUM_SCALE_PASSIVE | 灵摆效果文本中无"发动"关键词、无触发条件、且在灵摆区持续适用的效果（如"自己不是X属性怪兽不能灵摆召唤"） | **灵摆区持续规则效果**：只要该卡在灵摆区存在就持续适用的规则/自肃效果，不进入连锁、无需发动声明。区别于 PASSIVE（怪兽区），此效果的作用域是灵摆区。spell_speed = 0（不适用spell_speed体系），timing_word = N/A。在 §3.2.1 H1.1 中，此类型的自肃效果使用 penduum_scale_lock 模型单独计分 |
| UNKNOWN | 文本不含任何已知触发条件模式、无 PASSIVE、无 IGNITION、无 ON_* 模式匹配，且非 USE_RESTRICTION / SUMMON_RULE / NAME_TREATED_AS_* 等非效果性声明（P37新增） | **无法解析的回退类型**：此枚举作为 trigger_condition 的最保守回退。触发条件判定流程中，若所有已知模式均未命中，则 fallback 到此类型。触发场景包括：(1) 通常怪兽的风味文本（如"用神圣之力守护弱者..."不含任何触发词）→ 不创建无效 Effect；(2) 极罕见的OCG文本格式变体未被现有正则覆盖 → 标记为 UNKNOWN 保留人工审查；(3) 结构化解析失败的非效果性文本。在 ICP 计分中：若 monster_type==NORMAL → 跳过此 Effect（风味文本是正常现象，不需要纠正）；若 monster_type!=NORMAL → 该 Effect 的 ICP 贡献为 0（保守处理，避免虚构效果价值）。此枚举的引入修复了"风味文本被错误当作空 Effect 处理"的缺口——此前无回退枚举，trigger_condition 判定无明确输出，可能导致空 Effect 的 frequency_restriction 被错误传入其他子系统 |
| USE_RESTRICTION | "把这张卡作为同调素材的场合，不是[约束]的同调召唤不能使用" / "这张卡不能作为[同调/链接/超量/融合]素材" | **使用方式限制**：怪兽自身的素材使用约束，限制该卡能/不能参与哪种召唤、被用于什么用途。非触发条件、非自肃（不限制玩家整回合行为），而是该卡自身的使用规则。spell_speed = N/A（不进入连锁）。在 §4.3 自肃体系中使用专门的 use_restriction_penalty 建模 |
| USE_FACILITATION | "这张卡可以作为[数字]只的数量解放" / "这张卡可以当作[数字]只的祭品"（P24新增·G11） / "可以把这张卡当作调整以外的怪兽使用"（P27新增·GAP-2） | **使用方式增益**（P24新增·M2·P27扩展·GAP-2）：怪兽自身带有的被动召唤便利性。两种子类型：(1) **祭品倍化**：该卡被用作上级召唤/仪式召唤/融合召唤素材时，可以作为**多隻**的等效素材对待——映射为 TRIBUTE_SUBSTITUTE_DOUBLE 原子（base_value=1.2，见 §3.2.1 U）；(2) **素材角色翻转**（P27新增）：在同调召唤时，该卡可以临时放弃其 Tuner 身份，充当非调整素材使用——映射为 MATERIAL_ROLE_FLEX 原子（base_value=1.3，见 §3.2.1 V）。这是 USE_RESTRICTION 的镜像概念（正面增益 vs 负面限制）。spell_speed = 0（不进入连锁，自动适用），timing_word = N/A。提取正则：(1) `这张卡可以作为(\d+)只的(数量解放|解放|祭品)` / `这张卡可以当作(\d+)只(的)?(祭品|解放)`；(2) P27新增：`(可以)?把这张卡当作调整(以外)?的怪兽使用` / `(可以)?当作(调整|非调整)怪兽使用`。在 ICP 中分别映射为对应原子，在 ISD 中为 D 中其他同调/上级怪兽提供等效素材供给修正 |
| SUMMON_RULE | "这张卡用[方式]才能从额外卡组特殊召唤" / "这张卡不能通常召唤。必须用[方式]才能特殊召唤" / "[动作]的场合才能特殊召唤" | **召唤规则/正规出场手续**：不是效果，而是卡片自身的出场规则约束。不进入连锁、不需要发动声明。**P50-FIX-4更新**：SUMMON_RULE不再被完全排除在ICP外——若SUMMON_RULE包含资源成本（如"从手卡·卡组把1只「究极宝玉神 虹龙」除外"），该成本通过named_card_summon_cost参与ICP的cost_atom计分（见§3.2.2 COST_BANISH_FROM_DECK_NAMED）和EFF分母计算（见§7 summon_rule_cost）。**P53-FIX-1更新**：扩展判定正则覆盖"[动作]的场合才能特殊召唤"变体（如万物创世龙"解放的场合才能特殊召唤"）——当文本含"不能通常召唤"+"的场合才能特殊召唤"且不含"发动"时→SUMMON_RULE。"场合"在此上下文中不代表触发式效果（整句语义是"只有通过解放满足条件这一途径才能特殊召唤"）。ISD约束保留（见§4.1.2）。spell_speed = 0（不进入连锁）。判定方法：文本含"才能从额外卡组特殊召唤"或"不能通常召唤。必须用"或"不能通常召唤。"+"才能特殊召唤"或"的场合才能特殊召唤"等规则约束模式，且不含"发动""触发"关键词 → SUMMON_RULE |
| FIELD_ARCHETYPE_LIMIT | "「XX」怪兽在场上只能有N只表侧表示存在" / "「XX」怪兽在场上只能有1只表侧表示存在"（P50新增·ARCH-1） | **P50新增·字段级场上数量锁**：场域状态约束——限制"什么能同时在场"，非玩家行为自肃。与LOCK（限制玩家操作）本质不同。spell_speed=0（永续适用的场域规则，不进入连锁）。提取正则：`「([^」]+)」怪兽在场上只能有(\d+)只表侧表示存在`。存入Card.field_slot_limits。在§4.3 FIELD_STATE_CONSTRAINT、§5.6 field_slot_conflict_discount、§4.1.1 same_archetype_field_conflict中联动使用 |
| PASSIVE_CONDITIONAL_SELF_DESTROY | "没有[条件]的场合这张卡破坏" / "[条件]不存在的场合这张卡破坏"（P50新增·ARCH-1） | **P50新增·状态条件自毁**：环境依赖型持续脆弱性——只要特定游戏状态不满足，C就被规则破坏。区别于ON_DESTROYED（事件触发）：它是在"条件不满足"的持续状态下自动触发的规则破坏（不进入连锁，不可被代破，不可被"不会被效果破坏"免疫）。spell_speed=0（规则破坏，不进入连锁）。存入Card.conditional_self_destruct结构。提取正则：`没有(.+?)表侧表示存在的场合这张卡破坏`。在§6.3 conditional_self_destruct_vul、§3.4.1 conditional_negative_removability中联动使用 |
| NAME_TREATED_AS_ARCHETYPE | "在规则上也当作「XX」卡使用" | **非效果性规则声明**：该卡在规则上被视为另一个字段的成员。这不是效果，不能被无效化。实际影响：（1）在规则上属于目标字段 → 可被该字段的检索/支援卡触及；（2）可作为仅限该字段召唤的素材。在 ICP 计分中**不参与**原子效果计分；仅在 SYN 的 trait_synergy 中产生字段协同分，以及 SEARCH_ACC 中提升检索可达性。提取后将目标字段追加到 Card.archetypes。spell_speed = 0（不进入连锁）。提取正则：`规则上也当作「([^」]+)」卡使用` |
| NAME_TREATED_AS_SPECIFIC_CARD | "这张卡的卡名当作「XX」使用" / "这张卡的卡名只要在[区域]存在当作「XX」使用" | **非效果性卡名替代规则声明**：该卡在规则上被视为另一张**具体卡名**的卡。区别于 NAME_TREATED_AS_ARCHETYPE（字段级别），此声明是**卡名级别**的。不是效果、不进入连锁、不能被无效化。实际影响：（1）可被任何检索目标卡名的卡找到 → 提升 SEARCH_ACC；（2）可作为需要目标卡名作为指定素材的召唤素材；（3）可触发/被触发任何涉及目标卡名的效果。提取正则：`(这张卡的)?卡名(只要在[^存]*存在)?当作「([^」]+)」使用`。处理方式：提取目标卡名存入 `Card.treated_as_name`，在 SEARCH_ACC 中为该卡增加等效检索路径，在 trait_synergy 中向目标卡名的字段追加协同分。spell_speed = 0（不进入连锁）。详见 §2.4.1.10 |

### 2.4.1 复合触发条件（CompoundTrigger）

部分效果文本包含事件标记 + 阶段耦合的复合触发，框架使用 CompoundTrigger 结构建模：

```
CompoundTrigger {
    primary_trigger: Enum        # 一级触发事件（如 ON_SENT_TO_GY, ON_DESTROYED, ON_BANISHED, ON_SPECIAL_SUMMON ...）
    secondary_constraint: Enum   # 二级阶段约束（如 ON_END_PHASE, ON_STANDBY_PHASE, ON_BATTLE_PHASE, ON_MAIN_PHASE）
    temporal_relation: Enum      # SAME_TURN（当回合）/ SAME_PHASE（同一阶段）/ NEXT_TURN（下回合）/ SAME_PHASE_NEXT_TURN（下回合同一阶段）
}
```

常见复合触发模式及映射：

| 文本模式 | primary_trigger | secondary_constraint | temporal_relation |
|---------|----------------|---------------------|-------------------|
| "被送去墓地的回合的结束阶段才能发动" | ON_SENT_TO_GY | ON_END_PHASE | SAME_TURN |
| "被破坏的回合的结束阶段才能发动" | ON_DESTROYED | ON_END_PHASE | SAME_TURN |
| "被除外的回合的结束阶段才能发动" | ON_BANISHED | ON_END_PHASE | SAME_TURN |
| "特殊召唤的回合的结束阶段" | ON_SPECIAL_SUMMON | ON_END_PHASE | SAME_TURN |
| "同调召唤的回合的结束阶段"（P17修复） | ON_SYNCHRO_SUMMON | ON_END_PHASE | SAME_TURN |
| "融合召唤的回合的结束阶段"（P17修复） | ON_FUSION_SUMMON | ON_END_PHASE | SAME_TURN |
| "超量召唤的回合的结束阶段"（P17修复） | ON_XYZ_SUMMON | ON_END_PHASE | SAME_TURN |
| "链接召唤的回合的结束阶段"（P17修复） | ON_LINK_SUMMON | ON_END_PHASE | SAME_TURN |
| "被送去墓地的下个准备阶段" | ON_SENT_TO_GY | ON_STANDBY_PHASE | NEXT_TURN |
| **"这张卡召唤·反转的回合的结束阶段发动"**（P42新增·GAP-1） | ON_SELF_SUMMONED_OR_FLIPPED | ON_END_PHASE | SAME_TURN |
| **"这张卡召唤·特殊召唤的回合的结束阶段发动"**（P42新增·GAP-1） | ON_SELF_SUMMONED_OR_SS | ON_END_PHASE | SAME_TURN |
| **"这张卡召唤·反转召唤·特殊召唤的回合的结束阶段发动"**（P42新增·GAP-1） | ON_SELF_SUMMONED_OR_FLIP_SUMMONED_OR_SS | ON_END_PHASE | SAME_TURN |
| **"这张卡召唤的回合的结束阶段发动"**（P42新增·GAP-1） | ON_SELF_SUMMONED | ON_END_PHASE | SAME_TURN |

**P42-1新增·自身事件→阶段复合触发模式**：

以上四行新映射填补了CompoundTrigger对"自身事件（而非被动事件）+阶段"复合触发模式的覆盖盲区。此前CompoundTrigger仅通过正则 `(被[^的]+)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)才能发动` 匹配被动事件（"被送去墓地"、"被破坏"、"被除外"等），无法匹配主动事件（"这张卡召唤·反转"——自身出场行为）。新增的 primary_trigger 枚举如下：

| 枚举值 | 说明 | timing_window（自身事件必然发生） |
|--------|------|----------------------------------|
| ON_SELF_SUMMONED | 该卡自身被通常召唤（通召必然发生，窗口≈1.0，但需存活到结束阶段） | 1.0 |
| ON_SELF_SUMMONED_OR_FLIPPED | 该卡自身被通常召唤或反转（涵盖通召+反转召唤，Spirit标准模式） | 1.0 |
| ON_SELF_SUMMONED_OR_SS | 该卡自身被通常召唤或特殊召唤 | 1.0 |
| ON_SELF_SUMMONED_OR_FLIP_SUMMONED_OR_SS | 该卡自身被通常召唤·反转召唤·特殊召唤（三态全覆盖） | 1.0 |

这些枚举**仅用于 CompoundTrigger 的 primary_trigger**，不参与独立的 trigger_condition 判定（自身召唤事件不是被动监听，而是卡自身出场行为）。timing_window = 1.0（自身召唤是确定性事件，一旦卡出场即已发生），但需叠加 secondary 的存活概率（见下文 survival_VUL 联动）。

**CompoundTrigger 正则匹配扩展（P42-1）**：

原有正则仅匹配被动事件模式 `(被[^的]+)的回合的...`，新增以下主动事件匹配模式：

```python
# P42-1新增·主动自身事件→阶段复合触发
self_event_compound_patterns = [
    r'(?:这张卡|此卡)(?:召唤·反转)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)',  # 通召or反转
    r'(?:这张卡|此卡)(?:召唤·特殊召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)',  # 通召or特召
    r'(?:这张卡|此卡)(?:召唤·反转召唤·特殊召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)',  # 三态
    r'(?:这张卡|此卡)(?:召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)',  # 仅通召
]
# 匹配后解析中点分隔：
# "召唤·反转" → 取ON_SELF_SUMMONED_OR_FLIPPED（通召 OR 反转=两者任一发生）
# "召唤·特殊召唤" → 取ON_SELF_SUMMONED_OR_SS
# "召唤·反转召唤·特殊召唤" → 取ON_SELF_SUMMONED_OR_FLIP_SUMMONED_OR_SS
# "召唤" → 取ON_SELF_SUMMONED
```

对于 effect_text 中不含"才能发动"但含"发动"（必发性）的模式（如Spirit回手的"这张卡召唤·反转的回合的结束阶段发动"），此正则同样适用——只需检查 secondary 的存活概率（不与"才能发动"绑定）。

**CompoundTrigger 的触发概率** = primary 的触发概率 × secondary 的窗口存活概率：
- primary 触发概率沿用 §3.2.1 I 中的触发概率乘数表
- secondary 阶段到达存活概率（默认值）：
  - ON_END_PHASE: 0.70（结束阶段通常能到达，但可能被 OTK 跳过）
  - ON_STANDBY_PHASE: 0.85（准备阶段几乎总能到达）
  - ON_BATTLE_PHASE: 0.90（战斗阶段很少被跳过）
  - ON_MAIN_PHASE: 0.95
- 复合触发概率 = min(primary_prob, secondary_survival_prob)（取瓶颈）

**P43新增·ISSUE-1澄清：CompoundTrigger复合概率在ICP中与timing_window_multiplier的交互规则**：
CompoundTrigger的复合概率**直接作为**timing_window_multiplier的值代入ICP公式，而非作为独立因子与timing_window_multiplier再相乘。具体规则：
```
# CompoundTrigger的timing_window = primary_prob × secondary_survival_prob
# 此值直接填入Effect的timing_window_multiplier字段，替代该Effect在§3.3中的标准窗口值
compound_timing_window = min(primary_trigger_prob, secondary_survival_prob)
# 注意：使用min而非乘积，因为两个条件中较难满足的那个是瓶颈
# primary=1.0（自身召唤必然发生），secondary=0.553（存活到结束阶段概率）→ compound=0.553

# 此compound_timing_window在ICP公式中替代标准timing_window_multiplier：
ICP_contribution = base_value × quality × source_location × speed × compound_timing_window × timing_word × frequency × is_mandatory
# 不再额外乘以timing_window_multiplier（compound值已是最终窗口值）
```
此澄清防止将CompoundTrigger的复合概率与§3.3的时机窗口乘数重复相乘导致双重折扣。示例（灵魂鸟-巫鹤效果②，Spirit回手）：
- primary=ON_SELF_SUMMONED_OR_FLIPPED, timing=1.0（自身召唤事件确定发生）
- secondary=ON_END_PHASE, survival=0.70（默认）× (VUL/10.0) ≈ 0.70 × 0.79 = 0.553
- compound_timing_window = min(1.0, 0.553) = 0.553
- 此0.553直接作为Effect②的timing_window_multiplier代入ICP
- Effect②净ICP = -2.5(base) × 0.553(timing) × 1.0(freq) × 1.0(mandatory) = -1.383 + Spirit豁免(+1.25) = -0.133
- 若错误地再×§3.3的ON_END_PHASE窗口(0.75)→会变成-2.5×0.553×0.75= -1.037，造成重复折扣

**P41-9新增·secondary_survival_prob 与 VUL 联动**：

旧版 secondary_survival_prob 使用固定值（如ON_END_PHASE固定0.70），未考虑C的自身脆弱性差异。修复规则：secondary_survival_prob 与C的VUL维度联动——C越脆弱（VUL越低），存活到secondary阶段的概率越低：

```
# === P41-9 survival_VUL 联动 ===
# 调整后的阶段存活概率
adjusted_survival = secondary_survival_prob × (VUL / 10.0)
# VUL=10 → 完全存活（无脆弱性）→ adjusted = secondary_survival_prob × 1.0
# VUL=8 → adjusted = 0.70 × 0.8 = 0.56
# VUL=5 → adjusted = 0.70 × 0.5 = 0.35（极脆弱，容易被去除后无法到达阶段）

# 高ATK怪兽的例外修正
if C.atk and C.atk >= 2500 and C.monster_type != "LINK":
    # 高ATK使战斗破坏概率降低 → survival修正向上调整
    atk_survival_bonus = min(0.15, (C.atk - 2500) / 3000 × 0.15)
    adjusted_survival = min(1.0, adjusted_survival + atk_survival_bonus)
```

**示例（灵魂鸟神-彦孔雀，ATK=3000，VUL≈9.35）**：adjusted_survival = 0.70 × 0.935 + 0.025 ≈ 0.68（接近默认0.70，高VUL+高ATK使存活概率稳定）

**CompoundTrigger 的 spell_speed 推演**：
- 怪兽效果默认 spell_speed=1。仅当 text 含Quick Effect关键词（"对方回合也能发动"等）或卡片为陷阱/速攻魔法时→ spell_speed≥2
- 对 ON_SENT_TO_GY 等被动事件作为 primary_trigger → 怪兽诱发效果 spell_speed=1，若文本含对方关键词→ spell_speed=2
- 对 ON_SPECIAL_SUMMON（需结合上下文）→ 默认 spell_speed = 1，但若 D 中存在可在对方回合特召的卡 → spell_speed = 2

**时机窗口乘数**：CompoundTrigger 的 timing_window_multiplier（§3.3）取 primary 和 secondary 中更窄的窗口值，再额外 ×0.85（复合约束惩罚）。

**判定优先级**（从高到低，匹配后立即返回）：
0. RITUAL_CONDITION（仪式召唤条件「XX」降临）→ 预处理剥离，不生成Effect
1. AUTO_APPLY_FLAG_THEN_TRIGGER（复合延迟触发）
2. SUMMON_RULE（召唤规则）
3. AUTO_APPLY_ON_SUMMON（自动适用效果）
4. PENDULUM_SCALE_PASSIVE（灵摆区持续效果）
5. USE_FACILITATION（使用方式增益·P24新增）
6. USE_RESTRICTION（使用方式限制）
7. NAME_TREATED_AS_ARCHETYPE（规则上也当作「XX」卡使用）
8. NAME_TREATED_AS_SPECIFIC_CARD（卡名当作「XX」使用）
9. **PASSIVE_SUBSTITUTE（代破效果·P47新增）**→ 优先级高于所有CONDITIONAL_IGNITION/IGNITION/ON_*，先检测"可以作为代替"关键词（含"解放"变体），若匹配→直接设置为PASSIVE_SUBSTITUTE，spell_speed强制=0。详见§2.3 PASSIVE_SUBSTITUTE条目
10. CONDITIONAL_IGNITION_FROM_*（条件式起动效果）
11. IGNITION_FROM_HAND / IGNITION_FROM_PENDULUM_ZONE（手发/灵摆区起动）
12. ON_ACTIVATION_CONDITIONAL（魔陷带条件发动）
13. **AlternativeTrigger检测（双事件OR触发·P47新增）**→ 优先级高于ON_FLIP和ON_*，先检测文本是否含"或者"连接两个触发事件（如"召唤·特殊召唤的场合或者被解放的场合"），若匹配→创建AlternativeTrigger结构（见§2.4.3），不继续向下搜索。详见§2.4.3 AlternativeTrigger
14. ON_FLIP（经典FLIP触发·P26新增）→ 优先级高于 ON_FLIP_SUMMON，先检测 `^反转[：:]` 格式再回退至 ON_FLIP_SUMMON
15. ON_* 标准触发条件枚举匹配

> 各类型的详细判定逻辑见下方子章节。

#### 2.4.0.0 仪式召唤条件预处理（RITUAL_CONDITION）

在效果分段之前，从完整效果文本中识别并剥离仪式怪兽的前缀文本 `「仪式魔法卡名」降临`：
- 正则匹配：`「([^」]+)」降临`
- 提取结果存入 `Card.ritual_spell_required`（仪式魔法卡名）
- 此文本不是效果（不进入连锁、不需要发动声明），不生成 Effect 对象
- 仅在 ISD（§4.1.1 仪式怪兽 ISD）中使用，用于确定该卡需要哪张仪式魔法才能出场
- 若「」中包含的是字段名而非具体仪式魔法卡名（如「影灵衣」仪式魔法系列）→ ritual_spell_required 标记为 `ARCHETYPE:字段名`，表示需要该字段的任意仪式魔法
- 仪式怪兽在主卡组中，其召唤条件隐含在「XX」降临文本中，格式与 SUMMON_RULE（额外卡组怪兽）完全不同

#### 2.4.0.1 NAME_TREATED_AS_SPECIFIC_CARD 预处理

在效果分段之前，剥离卡名替代规则声明：
- 正则匹配：`(这张卡的)?卡名(只要在[^存]*存在)?当作「([^」]+)」使用`
- 提取目标卡名存入 `Card.treated_as_name`
- 不生成 Effect 对象（非效果性规则声明，spell_speed=0，不进入连锁）
- 在 SEARCH_ACC 中：若 D 中有卡能检索目标卡名，则该卡也能间接检索 C → searchability 额外 +1.5
- 在 SYN trait_synergy 中：若目标卡名有明确字段归属（查 strings.conf 中 setcode 对应字段），将目标卡名的字段追加到 C.archetypes
- 若目标卡名自身有 archetypes（如"破灭之女神 露茵"可能有"破灭"字段），则 C 间接获得该字段的检索和协同路径
- 提取的正则也匹配限定区域变体（如"只要在手卡·场上存在当作「XX」使用"），区域限定不影响处理（该卡在对应区域时卡名替代生效）

#### 2.4.1.1 AUTO_APPLY_FLAG_THEN_TRIGGER（复合延迟触发）

正则匹配 `(被[^的]+)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)才能发动`，提取 primary_trigger → ON_* 枚举、secondary_constraint → 阶段枚举、temporal_relation → SAME_TURN（默认）。将 Effect.trigger_condition 设为 AUTO_APPLY_FLAG_THEN_TRIGGER，附加 compound_trigger 结构体。

#### 2.4.1.2 SUMMON_RULE（召唤规则）

文本含"才能从额外卡组特殊召唤"或"不能通常召唤。必须用[方式]才能特殊召唤"或"[动作]的场合才能特殊召唤"（P53-FIX-1新增）。spell_speed=0，不进入连锁，atoms 强制为空。仅在 ISD（§4.1.2）中作为"禁止替代出场路径"约束使用。

**P53-FIX-1·"解放的场合才能"模式识别**：
当文本为"把[条件]的场合才能特殊召唤"时（如万物创世龙"把攻击力合计和守备力合计的总计直到10000以上的自己场上的怪兽解放的场合才能特殊召唤"）：
1. 先检测"不能通常召唤"前缀→确认这是SUMMON_RULE范畴
2. 提取"的场合才能特殊召唤"前的动作描述作为SUMMON_RULE的cost部分
3. "场合"在此上下文中不代表触发式效果——整句语义是"只有通过解放满足条件这一途径才能特殊召唤"，是出场条件声明，非效果触发声明
4. 判定优先级：SUMMON_RULE检测中先检测"的场合才能特殊召唤"模式→若匹配且前面无"发动"关键词→归类为SUMMON_RULE而非ON_*触发式效果
5. 提取的cost部分参与cost_atom计分（COST_TRIBUTE_THRESHOLD，见§3.2.2·P53-ARCH-6）

#### 2.4.1.3 AUTO_APPLY_ON_SUMMON（自动适用效果）

文本含"召唤时适用"/"特殊召唤时适用"。不需要"发动"声明，自动生效。spell_speed=0，timing_word_multiplier=1.0。保护/增益效果使用 parameterized 抗性模型（含 source_filter、duration 等维度），详见 §3.2.1 H1。

#### 2.4.1.4 PENDULUM_SCALE_PASSIVE（灵摆区持续规则效果）

条件：card_type==MONSTER 且 monster_type==PENDULUM 且效果位于 pendulum_effect，无"发动"关键词。spell_speed=0。自肃效果使用 penduum_scale_lock 模型（§4.3），范围仅限灵摆召唤。含 is_negation_immune 时在 §3.2.1 H2 中加分。

#### 2.4.1.5 USE_RESTRICTION（使用方式限制）

文本含"把这张卡作为[同调/融合/链接/超量]素材的场合...不能使用"或"这张卡不能作为[XX]素材"。spell_speed=N/A。在 §4.3 中以 use_restriction_penalty 处理。区别于自肃：只限制该卡自身的素材路径，不限制玩家全局行为。

**P28新增·时效维度 duration**：USE_RESTRICTION 可能有时效性——限制仅在特定时间段生效（如"在连接召唤的回合不能作为连接素材"只限制出场当回合）。为此在 USE_RESTRICTION 解析时新增 `restriction_duration` 字段：
- `PERMANENT`：永久性使用限制（如"这张卡不能作为同调素材"）→ use_restriction_penalty = 全额。判定：文本不含时间限定词（回合/阶段/直到...时），或含"只要...存在"等持续性条件
- `THIS_TURN`：仅当前回合生效（如"在[XX召唤]的回合不能作为[XX]素材"）→ use_restriction_penalty × 0.35（同 THIS_TURN duration 的折扣系数，临时限制仅持续1回合）。判定：文本含"在...的回合"、"这个回合"等时间限定
- `WHILE_ON_FIELD`：只在场上时受限（离场后可正常作为素材）→ use_restriction_penalty × 0.60（比永久性宽松）。判定：文本含"只要这张卡在场上存在"配合素材限制
- `WHILE_ON_FIELD_THIS_TURN`：场上+当回合双重限制 → ×0.25（最宽松，限制仅1回合且仅在场时）

**提取正则（P28新增）**：
- 时效检测：`在(.+?)的回合` / `这个回合` → duration=THIS_TURN
- 场上条件：`只要这张卡在场上存在` 且 文本含素材限制 → duration=WHILE_ON_FIELD

**对 TO 角色评分的间接修正（P28新增·ISSUE-1）**：若 C 有 USE_RESTRICTION 且限制类型恰好是链接/同调/超量/融合素材，在 TO 角色评分中该卡作为"素材供给中转件"的价值因限制而降低：TO 贡献 × 0.7（限制此卡即时作为后续展开跳板的价值）

#### 2.4.1.5b USE_FACILITATION（使用方式增益·P24新增·G11·P27扩展·GAP-2）

USE_FACILITATION 涵盖两类被动召唤增益（均不进入连锁、自动适用、spell_speed=0）：

**子类型A：祭品倍化（TRIBUTE_SUBSTITUTE）**：
文本含"这张卡可以作为[N]只的数量解放"或"这张卡可以当作[N]只的祭品"。该卡被用作上级召唤/仪式召唤素材时等效于提供 N 只祭品的价值。在 ICP 中通过 TRIBUTE_SUBSTITUTE_DOUBLE 原子贡献（见 §3.2.1 U），在 tribute_ease 中为 D 中上级怪兽提供等效祭品供给修正。提取正则：`这张卡可以作为(\d+)只的(数量解放|解放|祭品)` / `这张卡可以当作(\d+)只(的)?(祭品|解放)`。

**子类型B：素材角色翻转（MATERIAL_ROLE_FLEX·P27新增·GAP-2）**：
文本含"把自己场上的这张卡作为同调素材的场合，可以把这张卡当作调整以外的怪兽使用"或类似模式。该卡在同调召唤时可临时放弃 Tuner 身份，作为非调整素材使用。本质是**素材角色灵活性**增益——一个 Tuner 怪兽获得了"可当作非调整"的第二身份，大幅提升同调展开的连贯性（不因"缺非调整"而卡手）。在 ICP 中通过 MATERIAL_ROLE_FLEX 原子贡献（见 §3.2.1 V），在 ISD 的 find_synchro_combinations 中为 D 的同调怪兽提供"等效非调整素材供给"修正。提取正则：`(可以)?(把自己场上的)?(这张卡|此卡)(作为同调素材|在同调召唤)(的场合)?，(可以)?(把这张卡|此卡)?当作调整(以外)?的怪兽使用` / `(可以)?当作(调整|非调整)怪兽(使用|作为素材)`。

**触发条件歧义消解（ISSUE-1修复）**：
子类型B的文本常含"的场合"关键词，可能被误判为 ON_USED_AS_MATERIAL 或 PASSIVE 触发效果。判定流程：
1. 检查文本是否匹配素材角色翻转正则 → 若是，判定为 USE_FACILITATION（子类型B），spell_speed=0
2. 不进行 ON_USED_AS_MATERIAL 或 PASSIVE 的触发条件匹配（优先级覆盖）
3. 此判定防止素材角色翻转被错误地应用 timing_window_multiplier（ON_USED_AS_MATERIAL 的窗口=0.45，见 §3.3），或错误地当作纯 PASSIVE（不计触发概率但忽略了其仅在"作为同调素材时"适用的瞬时性）
4. MATERIAL_ROLE_FLEX 的 timing_window = 1.0（持续适用，但物理约束使其仅在同调召唤时生效——这不应用 timing_window_multiplier 折扣，因为玩家主动控制同调召唤的时机，近似可主动触发修正 ×1.5）

#### 2.4.1.6 CONDITIONAL_IGNITION 系列（条件式起动效果）

文本含"这张卡在（手卡/墓地/除外/灵摆区）存在"+"才能发动"。自身不处于常规可发动区域但仍可通过自身效果跳出来。在 §4.3 COND 中对场上条件单独扣分。

#### 2.4.1.7 IGNITION_FROM_HAND / IGNITION_FROM_PENDULUM_ZONE（手发/灵摆区起动）

IGNITION_FROM_HAND：文本含"从手卡特殊召唤"且无"时/场合"触发词和解放/送墓费用。ISD 基值 = 10.0（不占通召权）。

**IGNITION vs CONDITIONAL_IGNITION_FROM_HAND 边界澄清（P23新增·P4）**：

当效果文本为"把手卡·场上的这张卡送去墓地才能发动。从...把...放置/特殊召唤/..."时：
- 文本含"才能发动"且前段为 cost（送墓自身）+ 不含"这张卡在手卡存在/墓地存在"等显式位置声明
- 此类 effects 的 trigger_condition 判定为 IGNITION（主动发动）
- 但由于 cost 包含"手卡"来源（可从手卡直接发动），在 ISD 计算中应给予"可从手卡发动"的便利性修正：
  - ISD ≥ 9.5（若 base ISD < 9.5 则修正为 9.5）
  - requires_normal_summon = False
- 与 CONDITIONAL_IGNITION_FROM_HAND 的关键区别：后者有显式的场上条件要求（"自己场上有...的场合才能发动"），而前者无场上条件——其 cost 的复合来源只是为玩家提供灵活的位置选择
- 判定流程：
  1. 检查 effect_text 中是否有"这张卡在手卡存在"或"这张卡在墓地存在"等位置条件声明
  2. 若无（位置仅作为 cost 的一部分出现）→ 回退为 IGNITION，但标记 isd_modifier = "can_activate_from_hand"
  3. 若有 → 使用对应的 CONDITIONAL_IGNITION_FROM_* 类型
- 此规则防止"把手卡·场上的这张卡送去墓地才能发动"的卡被误判为 CONDITIONAL_IGNITION_FROM_HAND（后者需要场上条件，而此卡仅要求自身在手中或场上即可发动 cost，无额外场上约束）
触发词"时/场合"的匹配必须排除以下假阳性上下文，防止将事件触发型效果误判为起动效果：
- "[事件]成功时" → 这是事件触发（如"同调召唤成功时"），不是 IGNITION_FROM_HAND
- "[事件]时" / "[事件]的场合" → 事件触发词
- 判定流程：(1) 先检查文本是否含"从手卡特殊召唤"；(2) 检查文本中"特殊召唤"前是否有"可以"（可选）或直接陈述（必发）；(3) 若文本含"可以"且"特殊召唤"前有触发条件模式"[主语]的[事件]成功/召唤/发动时"→ 排除 IGNITION_FROM_HAND，回退到 ON_* 触发条件枚举匹配；(4) 若"从手卡特殊召唤"在文本末尾且不含"时/场合"（但需排除"成功时"）→ IGNITION_FROM_HAND
- 假阳性示例："自己对同调怪兽的同调召唤成功时，这张卡可以从手卡特殊召唤" → 含"时"触发词 → 判定为 ON_SYNCHRO_SUMMON（非 IGNITION_FROM_HAND）

IGNITION_FROM_PENDULUM_ZONE：灵摆效果文本中含自身特召且无触发词和场上条件，从灵摆区跳到怪兽区。

#### 2.4.1.8 ON_ACTIVATION_CONDITIONAL（魔陷带条件发动）

卡类型为 SPELL/TRAP，文本含"场上有[条件]的场合才能发动"（非"这张卡在[区域]存在"）。在 §4.3 COND 中对场上条件单独扣分。

#### 2.4.1.9 NAME_TREATED_AS_ARCHETYPE（规则上也当作「XX」卡使用）

正则匹配 `(在)?规则上也当作「([^」]+)」卡使用`。不是效果、不进入连锁、不能被无效化。spell_speed=0（不适用）。处理方式：
1. 提取「」中的字段名（如"元素英雄"），追加到 Card.archetypes，标注来源为 "RULE_OVERRIDE"
2. 在 Effect 列表中**不生成**对应 Effect 对象（非效果，不属于效果文本分段）
3. 在 SYN 维度 `trait_synergy` 中，此字段与卡的原生字段（如有）同等对待（均可产生协同分）
4. 在 SEARCH_ACC 中，该卡可通过此字段被检索
5. 此规则声明的语义是"被视为「XX」卡"，区别于"天生属于「XX」字段"——但在计分层面不做区分（两者对检索和协同的影响相同）

### 2.4.3 双事件OR触发（AlternativeTrigger·P47新增·GAP-1修复）

> **P47-GAP-1**：框架原先的`trigger_condition`使用单枚举，无法表达"事件A的场合或者事件B的场合"的双事件OR连接模式。此修复引入`AlternativeTrigger`结构，统一处理OR连接的多种触发事件。

**问题描述**：游戏王中大量卡片使用"【事件A】的场合或者【事件B】的场合"的复合触发格式（保守估计~200+卡片）。示例：
- 巳剑之尊系列：`召唤·特殊召唤的场合或者这张卡被解放的场合`
- 多种下级检索怪兽：`召唤成功时或者被效果送去墓地时`
- 多种场地魔法：`发动时或者被破坏时`

**AlternativeTrigger 结构**：

```
AlternativeTrigger {
    triggers: List[TriggerOption]  # 每个触发选项含自己的trigger_condition和timing_window
    relation: Enum  # OR（默认）/ AND
}

TriggerOption {
    trigger_condition: Enum       # 该子选项的触发条件枚举（如ON_SUMMON, ON_TRIBUTED）
    timing_window: float          # 该子选项各自的触发窗口概率
    spell_speed: int              # 该子选项的spell_speed（通常各子选项相同）
    has_self_constraint: bool     # 该子选项是否限定自身（如"这张卡被解放"仅C自身）
    trigger_constraints: List[TriggerConstraint] | None  # 该子选项的附加约束
}
```

**OR语义的总timing_window计算**：

```
# OR关系：总窗口 = 1 - Π(1 - p_i)（两路径互补，取并集概率）
total_timing_window = 1 - product(1 - option.timing_window for option in triggers)
# 不等式约束：max(p_i) ≤ total_timing_window ≤ min(1.0, sum(p_i))
# 当各option窗口均≤1.0时，total_timing_window自然≤1.0

# 示例（巳剑之尊麁正效果①）：
# Option A: ON_SUMMON (含自身约束) → timing_window = 1.0 × 自身召唤概率(1.0) × 可主动修正(1.5) → 上限1.0
# Option B: ON_TRIBUTED (自身被解放) → timing_window = 0.25 × 自身被解放概率修正(1.5) = 0.375
# 总窗口 = 1 - (1-1.0) × (1-0.375) = 1 - 0 = 1.0（OR中至少1个窗口必然发生）
```

**AlternativeTrigger 的 frequency_multiplier 处理**：
```
# 各子选项使用统一的 frequency_restriction（继承自Effect层）
# 不因OR多路径而产生额外的frequency bonus
# HARD_OPT_PER_EFFECT → 每回合只能从所有OR路径中选择1条触发1次
frequency_multiplier = Effect.frequency_restriction对应的乘数
```

**AlternativeTrigger 的 spell_speed 处理**：
```
# 各子选项独立判定 spell_speed，最终取 max(spell_speed_i)
# 场景：若Option A = SS1（怪兽诱发），Option B = SS2（含Quick Effect关键词）
# → 总spell_speed = max(1, 2) = 2 （可在对方回合通过B路径发动）
```

**AlternativeTrigger 的 ICP 聚合**：
```
# 各子选项的ICP贡献按触发概率加权求和
# 但若trigger_condition相同、仅触发路径不同（如ON_SUMMON + ON_TRIBUTED产出相同SEARCH），
# 原子的base_value不重复计算——仅timing_window取OR并集
AlternativeTrigger_ICP_contribution = atom_value × total_timing_window × speed × frequency × ...
# 而非 Σ(atom_value × option_i.timing_window × ...) / n_options（这会重复计算原子价值）
```

**AlternativeTrigger 的 TI/TO 匹配**：
在§5.2 TI-TO匹配中，各子选项的trigger_condition分别作为独立的事件入口——只要任一子选项的trigger_condition与D中其他卡的可触发事件匹配，该选项的timing_window就参与TI/TO的复合概率计算。

**提取正则（简体中文）**：

```python
# AlternativeTrigger 检测：在condition_text中寻找"或者"连接的触发模式
alternative_trigger_pattern = re.compile(
    r'(.+?)(的场合|成功时|时)(或者)(.+?)(的场合|成功时|时)'
)
# 匹配步骤：
# 1. 在effect_text中检测"的场合或者" / "时或者" / "成功时或者"关键词
# 2. 按"或者"分割为左右两个condition_text子段
# 3. 对每个子段分别调用trigger_condition判定（§2.3的ON_*枚举匹配）
# 4. 若两个子段均成功匹配到不同的trigger_condition枚举→创建AlternativeTrigger
# 5. 若仅一个子段匹配（另一子段因正则遗漏未命中）→回退为传统单枚举，记录warning
# 6. 若两个子段匹配到同一枚举（如"被战斗或者效果破坏"→同属ON_DESTROYED细分）→不创建AlternativeTrigger，使用trigger_constraint而非此结构

# 特殊处理："召唤·特殊召唤"中的"·"（见P47-FIX-7）
# 在检测"或者"之前，先保护"召唤·特殊召唤"不被resolve_mid_dot拆分——
# 此模式中"·"表示两种召唤类型的并列强调，非OR/AND逻辑运算符
```

**AlternativeTrigger 与 CompoundTrigger 的区分**：
- CompoundTrigger：事件→阶段的纵向耦合（"被送去墓地的回合的结束阶段"）
- AlternativeTrigger：事件A OR 事件B的横向选择（"召唤的场合或者被解放的场合"）
- 两者可共存：AlternativeTrigger的某子选项自身可以是CompoundTrigger（如"召唤的回合的结束阶段" OR "被解放的场合"）

**覆盖范围**：此结构一次性覆盖所有"或者"连接的触发事件模式，替代此前40+版本中对此类卡片的逐一补丁式修复。

**回退兼容**：若Effect无"或者"关键词或仅匹配到1个trigger_condition→AlternativeTrigger=None，使用传统单枚举trigger_condition（向后兼容）。

---

### 2.4.2 触发条件的附加约束（TriggerConstraint）

部分触发效果在基础触发条件之上还带有附加过滤条件（如"和特殊召唤的怪兽进行战斗时"= 战斗触发 + 对手怪兽是特殊召唤的）。使用 TriggerConstraint 结构建模：

```
TriggerConstraint {
    constraint_type: Enum       # 约束类型
    scope: ScopeCondition       # 约束的筛选条件（如 SUMMON_TYPE:"SPECIAL_SUMMONED"）
    relation: Enum              # 约束与触发条件的关系：AND（同时满足）/ IF（条件满足时才检查触发）
    # P43新增·DIV-1修复：触发源层面的自身排除标记
    trigger_source_self_excluded: bool  # 触发源中是否排除了C自身。如"这张卡以外的灵魂怪兽召唤·特殊召唤成功的场合"中的"这张卡以外的"修饰的是触发源（被召唤的怪兽），而非原子目标。与§3.1 ScopeCondition.self_excluded的区别：(1) ScopeCondition.self_excluded附着在原子目标的scope上，影响原子效果的quality_multiplier(×0.92)；(2) trigger_source_self_excluded附着在触发约束上，影响timing_window_multiplier(×0.92)。两者语义相同（排除自身）但作用于不同的计分维度。当条件子句中"这张卡以外的"出现在触发源主语之前（如"这张卡以外的灵魂怪兽"+"召唤"）→设置trigger_source_self_excluded=True；当出现在原子目标scope之前（如"选这张卡以外的1只怪兽"）→设置ScopeCondition.self_excluded=True。两者可同时存在但作用于不同层面。默认False
}

SummonMaterialCondition {
    material_filter_type: Enum  # 素材过滤类型
        # ALL_RITUAL_MONSTERS（全部素材必须是仪式怪兽）
        # ALL_NORMAL_MONSTERS（全部素材必须是通常怪兽）
        # ALL_EFFECT_MONSTERS（全部素材必须是效果怪兽）
        # ALL_ARCHETYPE（全部素材必须是某字段怪兽）
        # ALL_ATTRIBUTE（全部素材必须是某属性怪兽）
        # ALL_RACE（全部素材必须是某种族怪兽）
    filter_value: str | None    # 过滤值（如"仪式"/字段名/属性名等）
    applies_to: List[int] | None  # 仅适用于哪些 PASSIVE 效果的 id 列表（如效果②③适用但④不适用）
}
```

约束类型枚举：

| 约束类型 | 中文模式 | 说明 |
|---------|---------|------|
| OPPONENT_SPELL_ACTIVATION | "对方把魔法卡发动时/场合" | 仅对方发动**魔法卡**时触发（不含陷阱卡和怪兽效果）。触发范围约为 ON_OTHER_CARD_ACTIVATE 的 25~30%，timing_window_multiplier 额外 ×0.75 |
| OPPONENT_TRAP_ACTIVATION | "对方把陷阱卡发动时/场合" | 仅对方发动**陷阱卡**时触发。触发范围约为 ON_OTHER_CARD_ACTIVATE 的 15~20%，timing_window_multiplier 额外 ×0.65 |
| OPPONENT_MONSTER_EFFECT_ACTIVATION | "对方把怪兽效果发动时/场合" | 仅对方发动**怪兽效果**时触发。触发范围约为 ON_OTHER_CARD_ACTIVATE 的 50~55%，timing_window_multiplier 额外 ×0.85 |
| OPPONENT_MONSTER_IS_SPECIAL_SUMMONED | "和特殊召唤的怪兽进行战斗" | 战斗触发 + 对手是特召怪兽 |
| OPPONENT_SS_EXACTLY_ONE | "对方只把怪兽1只" / "只把怪兽1只特殊召唤" | 对手恰好特召1只怪兽时才能触发。当对方用灵摆召唤（一次特召多只）或连串SS时无法响应，极大收窄触发面。timing_window_multiplier 额外 ×0.75（约25%的特殊召唤是复数召唤） |
| SUMMON_TYPE_FILTER | "同调召唤成功时" / "融合召唤成功时" / "超量召唤成功时" / "链接召唤成功时" / "仪式召唤成功时" | **召唤方式过滤约束**（P17修复·P32扩展）：基础的 ON_SPECIAL_SUMMON 或 ON_USED_AS_MATERIAL 触发被进一步限制为仅特定召唤方式才能触发。此约束将触发窗口从"任意特殊召唤/任意素材消耗"收窄到"仅指定召唤方式的特殊召唤/素材消耗"，显著降低触发概率。value 取值: SYNCHRO / FUSION / XYZ / LINK / RITUAL / PENDULUM。timing_window_multiplier 额外 × 触发概率比率（见对应 ON_* 枚举的触发概率说明）。**P32扩展**：此约束同样适用于 ON_USED_AS_MATERIAL——当文本为「作为融合召唤的素材送去墓地的场合」时，(1) trigger_condition=ON_USED_AS_MATERIAL（timing_window=0.45）；(2) TriggerConstraint SUMMON_TYPE_FILTER(FUSION) → timing_window额外×0.38（融合比率折扣）；(3) 复合timing_window=0.45×0.38=0.171，再×可主动触发修正1.5→0.257（上限1.0）。若卡片的 trigger_condition 可直接匹配更精确的枚举（如 ON_FUSION_SUMMON），则不需要此约束；此约束用于回退情况 |
| SELF_LP_LOWER | "自己基本分比对方少的场合" | 需LP条件满足才触发 |
| FIELD_CONDITION | "自己场上有[X]只以上[Y]族怪兽的场合" | 场上条件约束。**P48增强（EMP-4/GAP-7）**：正则接受逗号/句号/分号结尾（不强制要求"的场合"或"时"），覆盖"自己场上有...存在，"等自然语序结尾。同时新增子类型 `FIELD_CONDITION_CARDTYPE_COUNT`——当场上条件同时包含卡片类型+数量约束时（如"融合怪兽2只以上"），使用更严厉的折扣×0.55（比通用FIELD_CONDITION×0.85更窄）。提取正则：`(?:自己|对方)场上有.{0,20}(?:存在的场合|时|存在[，,。；;]|存在$)` → 检测到类型+数量模式后→constraint_type=FIELD_CONDITION_CARDTYPE_COUNT，scope=MONSTER_CARD_TYPE_SINGLE(对应类型)，min_value=数量 |
**P48新增·PASSIVE zone限定提取（INFRA-2）**：PASSIVE效果若限定为"在怪兽区域存在"（而非泛指"场上"），则触发约束标记为SELF_IN_MONSTER_ZONE——当卡被移动到魔陷区/灵摆区时PASSIVE失效。提取正则：`在怪兽(?:卡)?区域存在`→在`_parse_single_effect`中设置TriggerConstraint(constraint_type="SELF_IN_MONSTER_ZONE") |
**P48新增·ON_OTHER_CARD_ACTIVATE sub_type推断（INFRA-4）**：当trigger_condition=ON_OTHER_CARD_ACTIVATE时，从文本自动推断响应对象子类型——"怪兽的效果"→OPPONENT_MONSTER_EFFECT_ACTIVATION，"魔法卡"→OPPONENT_SPELL_ACTIVATION，"陷阱卡"→OPPONENT_TRAP_ACTIVATION。子类型存储在TriggerConstraint中（若已有FIELD_CONDITION等约束则作为复合约束的scope）。此信息用于：(1)窄化timing_window折扣（MONSTER_EFFECT×0.85, SPELL×0.75, TRAP×0.65）；(2) TI/TO匹配中精确过滤事件类型 |
| FIELD_HAS_SPECIFIC_CARD | "场上有表侧表示的「XX」存在的场合"（P29新增·缺口6修复） | **场上存在特定卡名约束**：该效果的发动/适用以场上存在一张特定卡名的卡为前提。比通用 FIELD_CONDITION（数量+种族/属性筛选）更窄——制约条件限定为仅1张指定卡名。specificity 极高（卡池中仅1张），timing_window_multiplier 额外 ×0.60（比 FIELD_CONDITION 的 ×0.85 更严厉的折扣）。此约束与 FIELD_CONDITION 的区别：(1) FIELD_CONDITION 是数量+类型过滤（"有X只Y族怪兽"），范围宽泛 → ×0.85；(2) FIELD_HAS_SPECIFIC_CARD 是存在性检查（"有「打火石」存在"），仅1张指定卡名 → ×0.60；(3) 若场上需要同时满足两个条件（例如"有「A」存在 且 有2只以上X族怪兽"），则生成两个 TriggerConstraint（FIELD_HAS_SPECIFIC_CARD + FIELD_CONDITION），复合折扣取两者乘积 → ×0.60×0.85=×0.51。提取正则：`场上.{0,5}有表侧表示的「([^」]+)」存在的场合` / `(自己|对方)场上有「([^」]+)」存在的场合`。提取后：(1) constraint_type=FIELD_HAS_SPECIFIC_CARD；(2) scope=ScopeCondition(EXACT_NAME, 提取的卡名)；(3) relation=AND（默认）。此约束在 TI 匹配（§5.2）中也作为 AND 条件检查——需要 D 中有手段将该特定卡名放置在场上方可满足 |
| **GY_HAS_ARCHETYPE_CARDTYPE** | "自己墓地有「字段」仪式魔法卡存在的场合" / "自己墓地有「字段」[卡片类型]卡存在的场合"（P44新增·GAP-1修复） | **P44新增·墓地特定字段+卡片类型的条件约束**：该效果的发动前提是墓地中存在特定字段且特定卡片类型的卡。此约束是FIELD_CONDITION（场上条件）和SELF_IN_GY（自身位置）之外的第三种条件位置约束——不是"自身"在墓地，而是"另一张特定卡"在墓地。timing_window_multiplier 额外 ×0.65～0.75（字段+类型的双层过滤）。scope部分支持：(1) ARCHETYPE——字段约束（「巳剑」→ARCHETYPE:"巳剑"）；(2) CARD_TYPE或CARD_TYPE子类型——卡片类型约束（"仪式魔法卡"→子类型RITUAL_SPELL）。两项为AND复合——两者必须同时满足。复合折扣 = ARCHETYPE quality(×0.65) × CARD_TYPE 因子(×0.85) × AND_compact_penalty(0.95) ≈ 0.525。但实际中字段内相关卡的数量占比通常高于跨字段随机概率（字段卡组中字段卡密度高），故取保守值 ×0.70（介于纯字段折扣和全卡池概率之间）。提取正则：`自己墓地有「([^」]+)」([^卡的]+)(?:存在)?的场合` / `自己墓地有「([^」]+)」(.{0,15})卡存在的场合`。提取步骤：(a) 从condition_text中检测"自己墓地有"；(b) 提取「」中的字段名→ScopeCondition(ARCHETYPE,字段)；(c) 提取后续的卡片类型描述→ScopeCondition(CARD_TYPE或子类型,对应枚举)；(d) 设置constraint_type=GY_HAS_ARCHETYPE_CARDTYPE；(e) relation=AND。此约束在TI匹配（§5.2）中也作为AND条件检查——需要D中存在至少1张同时满足字段和卡片类型的卡，且该卡已被发动/送墓。若D中无满足条件的卡→timing_window=0（该效果在此卡组中永远无法发动）。示例（八云断巳剑）：条件"自己墓地有「巳剑」仪式魔法卡存在的场合"→ GY_HAS_ARCHETYPE_CARDTYPE(ARCHETYPE="巳剑", CARD_TYPE_SUB=RITUAL_SPELL)→timing_window ×0.70。详解见§4.3 COND扣分表中的对应条目 |
| NOT_SELF_ACTIVATED | "自己不是因自身效果特殊召唤的场合" | 排除自身触发 |
| AFTER_CHAIN_LINK | "连锁X以上" | 需要在指定连锁位置 |
| OPPONENT_TURN | "对方回合" | 仅在对方回合可发动（如陷阱卡或手坑的回合限制）|
| OWN_TURN | "自己回合" / "自己主要阶段" | 仅在自己回合可发动 |
| SELF_IN_GY | "这张卡在墓地存在的状态"（P23新增） | **自身在墓地作为触发前提状态**：该效果触发时此卡必须已在墓地。这不是"从墓地发动"（CONDITIONAL_IGNITION_FROM_GY），而是"事件发生时卡在墓地"的状态检查。常见于墓地诱发效果："这张卡在墓地存在的状态，当[事件X]发生的场合才能发动"。timing_window_multiplier 额外 ×0.85（附加状态约束）。此约束与触发条件搭配使用，不可单独存在。**P49-FIX-2扩展兼容触发条件列表**：SELF_IN_GY可与以下触发条件组合——(a) ON_BATTLE_DESTROYED_MONSTER_ALL / ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER（"墓地监视战破"模式，如科尔奇卡）；(b) ON_DESTROYED / ON_EFFECT_DESTROYED（自身已在墓地，监视其他卡被破坏）；(c) ON_SENT_TO_GY（自身已在墓地，监视其他卡送墓）；(d) ON_EFFECT_DAMAGE（自身已在墓地，监视效果伤害事件）；(e) ON_SPECIAL_SUMMON（监视场上特召事件）。当SELF_IN_GY与"非自身主语触发"组合时（如科尔奇卡），timing_window复合公式 = 基础窗口 × SELF_IN_GY(×0.85) × 触发源scope quality（如有）。见P49-FIX-7 GY-watcher模式 |
| SELF_IN_BANISH | "这张卡在除外状态"（P23新增） | **自身在除外区作为触发前提状态**：同 SELF_IN_GY 但位置为除外区。timing_window_multiplier 额外 ×0.80（除外区触发比墓地更罕见） |
| SELF_SPECIAL_SUMMONS_EXACT_NAME_CONSTRAINT | "自己把「XX」特殊召唤"（P23新增） | **自己特召特定卡名怪兽的过滤约束**：当 trigger_condition 回退为 ON_SPECIAL_SUMMON 但 condition_text 实际描述的是"自己把「XX」特殊召唤的场合"时，通过此 TriggerConstraint 收窄触发窗口。timing_window_multiplier 额外 ×0.60（精确卡名+自身操作双重约束） |
| BATTLE_OPPONENT_ATK_RANGE | "和攻击力X以上的怪兽进行战斗" | 战斗触发 + 对手攻击怪兽的ATK在指定范围内。提取 min_atk（如"攻击力2200以上"→ min=2200）和 max_atk（如"攻击力X以下"→ max=X，无上限则为None）。此约束直接影响：（1）timing_window_multiplier 额外 ×0.85；（2）在 TI 匹配时作为 AND 条件检查，D 中若对方无 ATK≥X 的怪兽则该效果的 MAT/DB=0；（3）在 MAT DB 计算中，若对手卡组 ATK 中位数 < min_atk，则该效果触发概率急剧下降 |
| SELF_MONSTER_IN_BATTLE | "自己怪兽进行战斗"（P30新增·GAP-5） | **己方怪兽参战约束**：战斗触发的前导条件——参战方必须是己方怪兽（而非对方怪兽）。此约束限定战斗方向：(1) 己方怪兽主动攻击（己方回合）→ 可触发；(2) 对方攻击己方怪兽（对方回合）→ 同样可触发（参战方仍为己方怪兽）。此约束不限定回合，仅限定"战场上谁的怪兽进入了战斗"。timing_window_multiplier 额外 ×0.90（相比"任意怪兽进行战斗"，约一半的战斗中己方怪兽是参战方）。提取正则：`自己怪兽进行战斗` / `自己的怪兽进行战斗` / `己方怪兽进行战斗`。此约束检测后自动与 trigger_condition（如 ON_DAMAGE_STEP_START）搭配，计算复合 timing_window |
| EXCLUDES_SELF_AS_PARTICIPANT | "这张卡以外的自己怪兽"（P30新增·GAP-5） | **排除自身参战约束**：战斗触发或效果适用的前导条件——自身（C）不能是战斗的参战方，必须由其他怪兽进入战斗。此约束在卡自身 ATK 极低（如本卡 ATK=0）时几乎总是满足（玩家不会让 ATK=0 的卡主动攻击），但在特定情况下有意义：(1) 若 C 有 PASSIVE ATK 增益（出场后 ATK ≠ 0 → C 变成潜在参战方），则此约束排除了 C 攻击或被攻击触发效果的路径；(2) 若 C 被对手效果强制攻击，此约束使效果不触发。timing_window_multiplier 额外 ×0.92（自身偶尔会参战，约8%概率）。提取正则：`这张卡以外的(自己)?怪兽` / `这张卡以外的己方怪兽`。此约束常与 SELF_MONSTER_IN_BATTLE 同时出现（如"这张卡以外的自己怪兽进行战斗的伤害步骤开始时"→ SELF_MONSTER_IN_BATTLE + EXCLUDES_SELF_AS_PARTICIPANT），复合折扣 = 0.90 × 0.92 × 0.90（组合折中）= 0.745。提取规则：在条件子句解析（§2.4.2 提取规则）中，检测"这张卡以外"→ EXCLUDES_SELF；检测"自己怪兽"+"战斗"→ SELF_MONSTER_IN_BATTLE。两者均为战斗相关 TriggerConstraint，relation=AND（必须同时满足） |
| **SELF_IN_MONSTER_ZONE** | "这张卡在怪兽区域存在"（P42新增·GAP-3） | **自身在怪兽区域作为发动条件**：该效果发动的前提是此卡自身已在怪兽区域存在（而非魔陷区、手卡、墓地等）。这是对效果发动时自身位置的约束——与此前 SELF_IN_GY（自身在墓地）和 SELF_IN_BANISH（自身在除外区）对称，但位置为怪兽区域。此约束对大多数主卡组怪兽而言"总是满足"（ISD路径已将卡放置到怪兽区，且效果①通常在该卡出场后使用），但仍需显式建模的原因：(1) 若此卡被卡的效果临时移动到魔陷区（如被当作装备卡或永续效果移动到后方），该效果不可发动；(2) 对灵摆怪兽，此约束区分"在怪兽区"和"在灵摆区"的不同发动条件；(3) 此约束意味着该效果不能在手卡/墓地从其他位置"遥控"发动。timing_window_multiplier 额外 ×0.92（绝大多数情况下满足，少量场景下例外）。提取正则：`这张卡在怪兽区域存在` / `此卡在怪兽区域存在` / `这张卡在怪兽卡区域存在`。判定规则：此约束需与 SELF_IN_GY、SELF_IN_BANISH 区分——检测文本含"怪兽区域"或"怪兽卡区域"（而非"墓地"或"除外状态"）→ SELF_IN_MONSTER_ZONE。若同时出现"这张卡在怪兽区域存在"和触发事件文本，则此约束为 relation=AND 的前置条件（必须先位置满足才能响应触发事件） |
| **DESTROYED_BY_ARCHETYPE_EFFECT** | "被名字带有「XX」的卡的效果破坏"（P36新增·GAP修复） | **P36新增**：被特定字段卡的效果破坏的约束。trigger_condition 基础为 ON_DESTROYED / ON_EFFECT_DESTROYED，但破坏来源被进一步限定为"卡名含有指定字段的卡的效果"。此约束将触发窗口从"任意效果破坏"收窄到"仅指定字段的卡的效果破坏"，显著降低触发概率：(1) 需在己方卡组D中存在该字段且能主动破坏己方卡的效果（通常只有本家卡才具备此能力）；(2) 对方极少使用该字段的卡且恰好破坏此卡。timing_window_multiplier 额外 ×0.40（保守估计触发概率约为泛用被破坏的40%，因依赖己方有+场上同时有可被破坏的此卡+有本家破坏效果可用）。提取正则：`被名字带有「([^」]+)」的卡的效果破坏` / `被「([^」]+)」卡的效果破坏`。提取后：(1) constraint_type=DESTROYED_BY_ARCHETYPE_EFFECT；(2) scope=ScopeCondition(ARCHETYPE, 提取的字段名)；(3) relation=AND。此约束在 TI 匹配（§5.2）中作为 AND 条件检查——需要 D 中存在可主动破坏己方卡且属于指定字段的卡。若 D 中无符合条件的破坏源 → timing_window = 0（此效果在己方卡组中无法触发）。同时触发条件可能从 ON_DESTROYED 细分：若文本仅写"被效果破坏"（不含战斗）→ trigger_condition 先细分为 ON_EFFECT_DESTROYED(0.35)，再叠加此约束(×0.40)=0.14。若文本写"被战斗·效果破坏"（含双路径）→ ON_DESTROYED(0.45)×0.40=0.18。注：若 D 中存在可以主动用自身效果破坏此卡的本家卡，则 `可主动触发修正 ×1.5` 也适用 → 最终窗口=0.14×1.5=0.21 或 0.18×1.5=0.27 |
| **TRIGGER_SOURCE_SCOPE** | "灵魂怪兽召唤·特殊召唤成功的场合" / "战士族怪兽被战斗破坏时" / "光属性怪兽特殊召唤成功时"等（P43新增·GAP-1修复） | **P43新增·触发源约束**：对触发事件源（被召唤/破坏/送墓/除外的怪兽本身）的属性进行过滤——只有当触发源怪兽满足scope条件时，触发条件才满足。此约束用于建模"当满足scope X的怪兽被召唤/破坏/送墓时触发"的语义，区别于：(1) SUMMON_TYPE_FILTER——按召唤方式过滤（同调/融合/超量等），而此约束按触发源怪兽的自有属性过滤；(2) scope体系（§3.1）——scope为原子效果的**目标**设计，而此约束过滤的是**触发事件源**。(3) OPPONENT_MONSTER_IS_SPECIAL_SUMMONED——仅按"是否特召"二元过滤，而此约束按scope条件（ABILITY/RACE/ATTRIBUTE/ARCHETYPE等）全维度过滤。scope部分支持：ABILITY（如"灵魂怪兽"→ABILITY:SPIRIT）、RACE（如"战士族怪兽"→RACE:"战士族"）、ATTRIBUTE（如"光属性怪兽"→ATTRIBUTE:"光"）、ARCHETYPE（如"字段名"怪兽→ARCHETYPE:"字段名"）、MONSTER_CARD_TYPE（如"仪式怪兽"→MONSTER_CARD_TYPE:"仪式"）以及它们的AND组合。timing_window_multiplier 额外 × scope对应的quality_multiplier（见§3.1质量乘数表——如ABILITY:SPIRIT=×0.70、单种族=×0.80、单属性=×0.80、单字段=×0.65），反映候选触发源池的收窄比例。提取正则：在触发条件子句中检测：`(\S+?)怪兽(召唤|特殊召唤|被战斗破坏|被效果破坏|被破坏|被送去墓地|被除外|回到手卡|反转){0,5}(成功)?的场合`。提取scope规则：(a) 若触发源修饰词为"灵魂"→映射为ScopeCondition(ABILITY,"SPIRIT")，quality_multiplier=×0.70；(b) 若为种族名（查种族映射表）→ScopeCondition(RACE,种族)，quality=×0.80；(c) 若为属性名→ScopeCondition(ATTRIBUTE,属性)，quality=×0.80；(d) 若为"XX族"→RACE映射；(e) 若为字段名「XX」→ScopeCondition(ARCHETYPE,字段)，quality=×0.65；(f) 若为"仪式/融合/同调/超量/链接/灵摆"等怪兽卡类型→ScopeCondition(MONSTER_CARD_TYPE,类型)，quality=对应值。若触发源修饰词中存在"这张卡以外的"（如效果①"这张卡以外的灵魂怪兽召唤·特殊召唤成功的场合"），则同时标记 self_excluded_at_trigger_source=True（另见DIV-1修复），timing_window额外×0.92。此约束在TI匹配（§5.2）中也作为AND条件——只有D中满足scope条件的怪兽产生对应事件时才算匹配。示例（灵魂鸟-巫鹤效果①）：ON_SUMMON(w=1.0) × ABILITY:SPIRIT(×0.70) × self_excluded(×0.92) × SELF_IN_MONSTER_ZONE(×0.92) = 0.59，正确反映仅灵魂怪兽召唤时的窄触发窗口 |

**BATTLE_OPPONENT_ATK_RANGE 对 timing_window 的双重惩罚**：
- 基础 timing_window（如 ON_ATTACK_DECLARED）= 0.5
- 自身必须是参战怪兽（非"任意攻击宣言"）→ 附加 0.9 折扣（仅战斗相关触发中，若 effect 自身为参战怪兽）
- trigger_constraint 惩罚 → ×0.85
- 即：0.5 × 0.9 × 0.85 × 主动触发加成1.5 = **0.574**（而非之前的 0.75）

**TriggerConstraint 对 ICP 的影响**：
- 有 trigger_constraint 的效果，其 timing_window_multiplier 额外 × 0.85（附加约束使触发时机更窄）
- **P36新增**：若约束为 DESTROYED_BY_ARCHETYPE_EFFECT → 使用专用乘数 ×0.40（不使用通用 0.85）。理由：此约束不仅要求"被破坏"（基础窗口已含），还要求破坏来源的卡属于特定字段——这显著收窄触发窗口（需要本家有破坏己方卡的效果+手中有该卡+场上同时有可被破坏目标，复合概率远低于 85%）。具体折扣逻辑：(1) 基础 ON_DESTROYED 窗口=0.45；(2) 本家卡破坏己方的概率（对手极少配合）→ 需D中有字段内主动破坏效果，查D中本字段卡的数量destruct_source_count；(3) 若destruct_source_count≥1且至少1张可主动发动破坏→×0.40（本家可主动破坏的复合概率）；若destruct_source_count=0（D中无本家破坏源）→×0.0（效果无法在己方卡组中触发，完全依赖对方，MAT/DB维度处理）；(4) 可主动触发修正仍适用×1.5（玩家可通过选择发动本家卡的效果破坏此卡来主动触发）；(5) 最终窗口=0.45×0.40×1.5=0.27（若D中有本家破坏源）。若D中无本家破坏源→该效果的ICP贡献≈0（仅在对方恰好使用该字段且有破坏效果时有极小概率触发，忽略不计）
- 若约束为 OPPONENT_TURN 或 OWN_TURN → 不适用上述 0.85 惩罚，而是直接应用对应的回合约束乘数（见 §3.3 时机窗口乘数表），并与基础 timing_window 乘数相乘
  - 如 ON_DAMAGE_STEP(0.2) + OPPONENT_TURN → adjusted = 0.2 × 0.7 = 0.14
  - 如 ON_ATTACK_DECLARED(0.5) + OWN_TURN → adjusted = 0.5 × 0.8 = 0.40
- **P30新增·GAP-5**：SELF_MONSTER_IN_BATTLE 和 EXCLUDES_SELF_AS_PARTICIPANT 使用专用乘数（分别为 ×0.90 和 ×0.92），不使用通用 0.85 惩罚。两者同时存在时复合折扣 = 0.90 × 0.92 × 0.90 = 0.745（第三个 0.90 为组合折中系数，反映两约束同时满足的额外门槛）
  - 如 ON_DAMAGE_STEP_START(0.25) + SELF_MONSTER_IN_BATTLE + EXCLUDES_SELF_AS_PARTICIPANT → adjusted = 0.25 × 0.745 × 可主动触发加成 1.5 = 0.279
- **P42新增·GAP-3**：SELF_IN_MONSTER_ZONE 使用专用乘数 ×0.92（绝大多数情况下满足）。此约束与 SELF_IN_GY(×0.85) 和 SELF_IN_BANISH(×0.80) 的位置约束体系对称——SELF_IN_MONSTER_ZONE 最易满足（卡已出场），故折扣最小（×0.92 vs ×0.85 vs ×0.80）。若同时存在 SELF_IN_MONSTER_ZONE 和 FIELD_CONDITION（场上条件），复合折扣 = 0.92 × 0.85 × 0.90 = 0.704（第三个 0.90 为组合折中系数）
- **P43新增·GAP-1**：TRIGGER_SOURCE_SCOPE 使用scope对应的quality_multiplier作为专用乘数（不使用通用×0.85惩罚）。不同scope类型的折扣不同：(1) ABILITY:SPIRIT→×0.70（灵魂怪兽约占总怪兽池的8~10%）；(2) 单种族RACE→×0.80（单一洲际如"战士族"约占怪兽池的15~20%）；(3) 单属性ATTRIBUTE→×0.80（单属性约占怪兽池的15~18%）；(4) 单字段ARCHETYPE→×0.65（单字段约占怪兽池的5~10%）；(5) MONSTER_CARD_TYPE（仪式/融合/同调/超量/链接/灵摆）分别对应各自比例的折扣。此约束的scope折扣已在各自的quality_multiplier中预定义（见§3.1），直接复用而非额外创建新折扣体系。若同时存在TRIGGER_SOURCE_SCOPE和SUMMON_TYPE_FILTER，复合折扣取两者乘积（如"灵魂怪兽融合召唤成功的场合"=ABILITY:SPIRIT×0.70 × FUSION比率×0.38 = 0.266）。若同时存在TRIGGER_SOURCE_SCOPE和trigger_source_self_excluded（见DIV-1修复），额外×0.92。最终复合公式：timing_window = 基础窗口 × scope_quality_multiplier × (0.92 若self_excluded) × (乘法码×若含其他约束)
- **P44新增·GAP-1**：GY_HAS_ARCHETYPE_CARDTYPE 使用专用乘数 ×0.70（不使用通用×0.85惩罚）。此值基于字段+卡片类型的AND复合折扣取保守值：(1) 字段约束 ARCHETYPE quality=×0.65（单字段约占怪兽池的5~10%）；(2) 卡片类型子类型约束 CARD_TYPE_SUB≈×0.85（"仪式魔法卡"在魔法卡中约占30~40%，在全部卡池中约占8~10%）；(3) AND复合 → 理论值 0.65×0.85×0.95(compact)=0.525。但实际中，字段内相关卡密度远高于全卡池随机概率——在己方巳剑卡组中，"巳剑"字段的仪式魔法卡（如巳剑降临）几乎必然存在且大概率已被送入墓地，因此实际条件满足概率远高于0.525。保守上调至0.70（反映字段内密度优势）。此约束的timing_window折扣直接作用于Effect的timing_window_multiplier（与TriggerConstraint的通用规则一致）。若同时存在GY_HAS_ARCHETYPE_CARDTYPE和FIELD_CONDITION（既有墓地条件又有场上条件），复合折扣取两者乘积。示例（八云断巳剑）：ON_ACTIVATION_CONDITIONAL timing_window=1.0（魔陷主动发出）→×GY_HAS_ARCHETYPE_CARDTYPE(×0.70)→最终窗口=0.70
- 若约束表达了过滤条件（如 OPPONENT_MONSTER_IS_SPECIAL_SUMMONED），该过滤在 §5.2 TI 匹配时也作为 AND 条件检查，降低误匹配概率
- 若 trigger_condition 本身未被细分（如 ON_DAMAGE_STEP），trigger_constraint 的存在能让评分更准确地反映触发频率

#### 2.4.0.2 ON_TARGETED 子类型拆分与 timing_window 细分（P23新增）

当 ON_TARGETED 的触发文本同时覆盖攻击对象和效果对象（如"成为攻击·效果的对象时"）：

```
ON_TARGETED_sub_type 枚举：
- ATTACK_TARGET: 仅攻击对象。timing_window = ON_ATTACK_DECLARED(0.50) × 主动触发加成(1.5) = 0.75
- EFFECT_TARGET: 仅效果取对象。timing_window = 0.30（对方不总使用取对象效果）
- BOTH: 两者均覆盖。synthetic_window = max(0.75, 0.30) = 0.75

# WHEN 惩罚按 sub_type 拆分（P23修复·P3）：
- ATTACK_TARGET 的 WHEN 乘数 = 0.95（攻击步骤不可跳过，miss timing 概率极低）
- EFFECT_TARGET 的 WHEN 乘数 = 0.85（效果对象可能因连锁处理而 miss timing）
- BOTH 的 WHEN 乘数 = max(0.95, 0.85) = 0.95（取最优触发窗口的 WHEN 惩罚）

# 提取正则：
ATTACK_TARGET: "成为攻击的对象时" / "被选择为攻击对象时"
EFFECT_TARGET: "成为效果的对象时" / "被选择为效果的对象时"
BOTH: "成为攻击·效果的对象时" / "成为攻击或效果的对象时"
```

**与 trigger_constraint 的关系**：若 ON_TARGETED 存在 sub_type，则 trigger_constraint 中 ATK_RANGE 约束（如"和攻击力X以上的怪兽进行战斗"）仅适用于 ATTACK_TARGET 子类型。

**提取规则**：
1. 在解析 Effect 的 trigger_condition 后，检查 condition_text 中是否有附加过滤
2. 匹配常见模式："[触发条件]时/场合，[附加条件]"
3. 若条件子句中出现"对方"+"特殊召唤"+"怪兽"+无"时/场合" → OPPONENT_MONSTER_IS_SPECIAL_SUMMONED
4. 若条件子句中出现"自己基本分比对方"+"少/多" → SELF_LP_LOWER
5. 若触发条件文本以"对方回合"开头（如"对方回合的战斗伤害计算时才能发动"）→ OPPONENT_TURN，提取后从 condition_text 中移除该前缀再匹配 trigger_condition
6. 若条件子句中出现"自己回合" / "自己主要阶段"（非"在主要阶段才能发动"这种已归入 trigger_condition 的）→ OWN_TURN
7. 若条件子句中出现"这张卡在墓地存在的状态" + 事件触发词（"场合/时"）→ SELF_IN_GY（P23新增）。此约束告知触发时自身位置必须在墓地。同时检查 condition_text 中是否还有"自己把「XX」特殊召唤的场合"等事件约束 → SELF_SPECIAL_SUMMONS_EXACT_NAME_CONSTRAINT（P23新增）
7b. （P42新增·GAP-3）若条件子句中出现"这张卡在怪兽区域存在" / "此卡在怪兽区域存在"（不含"墓地"或"除外"）→ SELF_IN_MONSTER_ZONE。此约束是效果发动的前置位置条件（自身必须在怪兽区域才能发动），timing_window_multiplier 额外 ×0.92。与 SELF_IN_GY（位置=墓地）和 SELF_IN_BANISH（位置=除外区）组成完整的位置约束三元组
8. 若条件子句中出现"攻击力"+"以上"+"怪兽"+"战斗"且 trigger_condition 为 ON_ATTACK_DECLARED 或 ON_DAMAGE_STEP_* → BATTLE_OPPONENT_ATK_RANGE。提取 min_atk = 紧跟"攻击力"后的数字（如"2200以上"→ 2200），max_atk = 若含"以下"则提取否则 None
9. （P29新增·缺口6修复）若条件子句中出现"场上有表侧表示的「XX」存在的场合" / "自己场上有「XX」存在的场合"等存在性卡名检查模式 → FIELD_HAS_SPECIFIC_CARD。提取「」中的卡名存入 scope=ScopeCondition(EXACT_NAME, 卡名)。判定优先于 FIELD_CONDITION——先检查是否为精确卡名存在性检查，若是则使用 FIELD_HAS_SPECIFIC_CARD（更窄的折扣 ×0.60），否则回退到 FIELD_CONDITION（数量+类型过滤，×0.85）。若同时存在 FIELD_CONDITION 和 FIELD_HAS_SPECIFIC_CARD（如"自己场上有「打火石」存在，且有2只以上机械族怪兽存在的场合"），两者均提取为独立的 TriggerConstraint，复合折扣取乘积
10. （P30新增·GAP-5）若条件子句中出现"这张卡以外的自己怪兽进行战斗" → 提取为两个 TriggerConstraint：(a) SELF_MONSTER_IN_BATTLE（"自己怪兽进行战斗"约束）；(b) EXCLUDES_SELF_AS_PARTICIPANT（"这张卡以外的"约束）。两个约束均为 relation=AND，复合折扣 = 0.90 × 0.92 × 0.90 = 0.745。检测先于通用"战斗"触发词匹配——若条件子句同时含"自己怪兽"和"战斗"且含"这张卡以外"→ 两约束同时提取
11. （P30新增·GAP-5）若条件子句中出现"自己怪兽进行战斗"但**不含**"这张卡以外" → 仅提取 SELF_MONSTER_IN_BATTLE（己方参战约束），不提取 EXCLUDES_SELF_AS_PARTICIPANT。此时 C 自身参战也可触发效果（如效果文本为"这张卡进行战斗的伤害步骤开始时"，但此情况下 trigger_condition 已通过 ON_ATTACK_DECLARED / ON_DAMAGE_STEP 等直接覆盖，SELF_MONSTER_IN_BATTLE 仅作为额外确认）
12. 提取的 constraint 存入 Effect.trigger_constraint
13. （P36新增·GAP修复）若条件子句中出现"被名字带有「XX」的卡的效果破坏" / "被「XX」卡的效果破坏" → DESTROYED_BY_ARCHETYPE_EFFECT。提取「」中的字段名存入 scope=ScopeCondition(ARCHETYPE, 字段名)。此约束的 timing_window 折扣(×0.40)不影响基础触发条件判定——先确定 trigger_condition（ON_DESTROYED/ON_EFFECT_DESTROYED），再叠加此约束的折扣。检测规则：(a) 条件子句含"被"+"破坏"；(b) 含"名字带有「XX」的卡的效果"模式；(c) 「」中的名称需在 strings.conf !setname 中存在（确认是字段而非精确卡名）→ 使用 DESTROYED_BY_ARCHETYPE_EFFECT。若「」中的名称对应精确卡名（cards.cdb中存在且setcode无对应字段）→ 则这是一个更窄的"被特定卡名的卡的效果破坏"约束，应使用 FIELD_HAS_SPECIFIC_CARD 或建立新的 DESTROYED_BY_EXACT_CARD_NAME EffectConstraint（更严厉的折扣 ×0.25）。判定优先级：此规则在通用"被破坏"触发匹配之后、FIELD_HAS_SPECIFIC_CARD 之前执行
14. （P43新增·GAP-1）若条件子句中出现触发源修饰词——触发事件的主语含有"灵魂怪兽"、"XX族怪兽"、"X属性怪兽"等对触发源怪兽属性的限定词 → TRIGGER_SOURCE_SCOPE。检测规则：(a) 条件子句含触发事件关键词（"召唤·特殊召唤成功" / "召唤成功" / "被战斗破坏" / "被效果破坏" / "被送去墓地" / "被除外" / "回到手卡"等）；(b) 事件主语（触发源怪兽）带有限定性修饰词（"灵魂"、种族名、属性名、字段名、怪兽卡类型等）；(c) 修饰词不在自身位置声明中（区分于"这张卡在怪兽区域存在"→SELF_IN_MONSTER_ZONE，"这张卡在墓地存在的状态"→SELF_IN_GY）。提取步骤：(i) 从condition_text中定位触发事件的主语部分；(ii) 检查主语中是否含ABLITY标签词（"灵魂"、"调整"、"二重"、"反转"、"卡通"、"同盟"）→ 映射为ScopeCondition(ABILITY,标签)，quality=对应值；(iii) 检查是否含种族名（查种族映射表）→ ScopeCondition(RACE,种族)，quality=×0.80；(iv) 检查是否含属性名→ ScopeCondition(ATTRIBUTE,属性)，quality=×0.80；(v) 检查是否含字段名「XX」→ ScopeCondition(ARCHETYPE,字段)，quality=×0.65；(vi) 检查是否含怪兽卡类型关键词（"仪式怪兽"等）→ ScopeCondition(MONSTER_CARD_TYPE,类型)，quality=对应值；(vii) 若主语前有"这张卡以外的"（如"这张卡以外的灵魂怪兽召唤·特殊召唤成功的场合"）→ 同时设置 trigger_source_self_excluded=True，timing_window额外×0.92（见DIV-1修复）；(viii) scope折扣取修饰词对应quality_multiplier（不使用通用×0.85惩罚）。此约束用于收窄触发事件的源候选池——如"灵魂怪兽召唤·特殊召唤成功的场合"的触发窗口 = 基础ON_SUMMON窗口(1.0) × ABILITY:SPIRIT(0.70) = 0.70（仅灵魂怪兽召唤时触发）。示例（灵魂鸟-巫鹤效果①）：ON_SUMMON(1.0) × ABILITY:SPIRIT(0.70) × self_excluded(0.92) × SELF_IN_MONSTER_ZONE(0.92) = 0.59。注意：此约束需与SUMMON_TYPE_FILTER区分——SUMMON_TYPE_FILTER过滤的是召唤方式（融合/同调等），TRIGGER_SOURCE_SCOPE过滤的是触发源怪兽的自身属性。两者可同时存在（如"灵魂怪兽融合召唤成功的场合"→SUMMON_TYPE_FILTER(FUSION) + TRIGGER_SOURCE_SCOPE(ABILITY:SPIRIT)），复合折扣取两者乘积
15. （P44新增·GAP-1）若条件子句中出现"自己墓地有「XX」[卡片类型]卡存在的场合"等墓地字段+卡片类型条件 → GY_HAS_ARCHETYPE_CARDTYPE。检测规则：(a) 条件子句含"自己墓地有"；(b) 含「」包围的字段名；(c) 含卡片类型描述（"仪式魔法卡"、"怪兽卡"、"魔法卡"、"陷阱卡"等）；(d) 不含"这张卡"自身位置声明。提取步骤：(i) 从condition_text提取「」中的字段名→scope1=ScopeCondition(ARCHETYPE,字段)；(ii) 提取后续卡片类型→scope2=ScopeCondition(CARD_TYPE_SUB,映射枚举)。卡片类型映射："仪式魔法卡"→RITUAL_SPELL（"仪式"+ "魔法卡"=魔法卡的仪式子类型）；"仪式怪兽"→MONSTER_CARD_TYPE="仪式"（见§3.1 MONSTER_CARD_TYPE表）；"魔法卡"→CARD_TYPE="魔法"; "陷阱卡"→CARD_TYPE="陷阱"; "怪兽卡"→CARD_TYPE="怪兽"；(iii) 设置constraint_type=GY_HAS_ARCHETYPE_CARDTYPE，scopes=[scope1, scope2]（AND关系），relation=AND；(iv) timing_window折扣=ARCHETYPE质量乘数(×0.65)×CARD_TYPE因子(×0.85)×AND_compact_penalty(0.95)≈0.525→取保守值×0.70（字段内同字段卡密度更高）。注意：此约束与FIELD_CONDITION（需场上条件）和SELF_IN_GY（自身在墓地）不同——GY_HAS_ARCHETYPE_CARDTYPE检测的是"墓地中有另一张特定卡"的状态。此约束在此后的TRIGGER_SOURCE_SCOPE检测之前执行（优先级更高——墓地条件先于触发源范围约束检查）。示例（八云断巳剑）：条件"自己墓地有「巳剑」仪式魔法卡存在的场合"→constraint_type=GY_HAS_ARCHETYPE_CARDTYPE，scope=(ARCHETYPE="巳剑", CARD_TYPE_SUB=RITUAL_SPELL)，timing_window ×0.70

### 2.5 频率限制类型枚举

| 枚举值 | 中文文本模式 | 说明 |
|--------|-------------|------|
| NO_RESTRICTION | 无限制文本 | 可无限次使用（受其他约束）。**P24修复·G13**：对包含 SS_SELF_FROM_HAND / SS_SELF_FROM_GY / SS_SELF_FROM_HAND_GY / SS_SELF_FROM_BANISH 原子的怪兽效果，若文本中无任何频率限制声明（即匹配到 NO_RESTRICTION），则这些 SS_SELF 原子的 frequency_multiplier 自动降级为 1.5（SOFT_OPT 等效），而非默认的 2.0。理由：现代游戏王中几乎所有"从手卡自身特召"的效果都有 Hard OPT 或 Soft OPT，"完全无限制从手卡特召"在现代卡中极为罕见（仅存在于极少数早期旧卡）。此默认折扣仅适用于怪兽卡的 SS_SELF 类原子（魔陷天然 ONE_TIME_USE 不受影响）。若 OCG 裁定确认该卡确实无频率限制（需外部数据，非文本推断），可手动覆盖为 2.0。\n**P35新增·GAP-MEDIUM修复**：物理一次性触发自动修正——对满足以下全部条件的NO_RESTRICTION效果，frequency_multiplier 自动修正为 1.0（等效ONE_TIME_USE，因为该效果物理上每copy只能触发一次，不因文本未声明频率限制而可复用）：(1) trigger_condition ∈ {ON_XYZ_SUMMON, ON_SYNCHRO_SUMMON, ON_FUSION_SUMMON, ON_LINK_SUMMON, ON_RITUAL_SUMMON}；(2) 文本含"这张卡"（自身约束——效果仅在自身被该方式召唤时触发，而非任意同调/超量等召唤事件）；(3) frequency_restriction == NO_RESTRICTION（文本无频率声明）。理由：一只怪兽在一次决斗中通常只能被特定方式召唤一次（除非被弹回额外卡组后重新召唤，但这需要额外手段+额外资源，正常对局中几乎不会发生），其ON_*_SUMMON触发效果物理上等价于ONE_TIME_USE。若OCG裁定确认该卡可被弹回后重新触发（需外部数据），可手动覆盖为 SOFT_OPT ×1.5。此修正与P24的G13修正不冲突——G13针对SS_SELF类主动效果，此修正针对ON_*_SUMMON被动触发效果——两者作用于不同的效果类型。
**P36扩展·GAP-MEDIUM扩展**：物理一次性触发修正白名单扩展——新增 trigger_condition ∈ {ON_SUMMON, ON_NORMAL_SUMMON} 进入白名单（原白名单仅含额外卡组特殊召唤触发）。扩展条件：除满足原规则(2)(3)外，额外要求效果文本含"这张卡破坏"（即效果本身导致自身离场，而非仅触发后留在场上）。理由：废铁金刚等怪兽在通常召唤成功时触发自身破坏——该怪兽召唤后立即离场，同一copy不可能再次触发召唤时效果（除非被回收后重新召唤，但这需要额外资源循环）。若效果文本含"那张卡破坏"或"那些怪兽破坏"但不含"这张卡"×"破坏"的组合（即破坏的是其他卡而非自身）→ 不适用此修正（破坏其他卡不导致自身离场，理论上可多次使用该copy召唤其他同名卡）。
**P36新增·GAP修复**：墓地触发回收效果的物理频率约束——对满足以下全部条件的NO_RESTRICTION RECOVER_* / SEARCH_* 原子，frequency_multiplier 自动降级为 ×1.5（SOFT_OPT等效）：(1) trigger_condition ∈ {ON_DESTROYED, ON_EFFECT_DESTROYED, ON_SENT_TO_GY, ON_BANISHED}（墓地/除外区触发的被动效果）；(2) 效果产出"加入手卡" / "在自己场上特殊召唤"（即回收/再生类原子，卡从墓地/除外区转移到手卡/场上后离开原触发位置）；(3) frequency_restriction == NO_RESTRICTION。理由：墓地触发→回收→卡离开墓地的效果，每次触发后卡已不在原位，要再次触发需要：(i) 卡再次从手卡/场上进入墓地；(ii) 再次满足触发条件。这个"在墓地→触发→离开墓地→再次回墓地→再次触发"的循环需要一个完整回合的周转，物理上无法连续触发。NO_RESTRICTION ×2.0 无视了这种隐式物理约束。此修正与上述物理一次性修正的区别：前者针对"出场即触发→效果后离场"模式（×1.0），此修正针对"在墓地触发→回收后离开墓地→可循环但需周转"模式（×1.5）。若OCG裁定确认该卡可在同一回合内完成循环（需外部数据），可手动覆盖回 ×2.0 |
**P48-FIX-3·不可逆离场触发物理一次性约束**：对满足以下全部条件的NO_RESTRICTION效果，frequency_multiplier 自动修正为 ×1.0（等效ONE_TIME_USE）：(1) trigger_condition ∈ {ON_DESTROYED, ON_EFFECT_DESTROYED, ON_BATTLE_DESTROYED, ON_SENT_TO_GY, ON_BANISHED, ON_TRIBUTED, ON_USED_AS_MATERIAL}（不可逆离场事件——卡从场上永久移走，同一copy不可能再次经历同类事件）；(2) 效果原子中不存在自我回收类型（SS_SELF_FROM_GY, SS_SELF_FROM_BANISH, SS_SELF_FROM_HAND_GY, RECOVER_TO_HAND, RECOVER_TO_FIELD, RECOVER_TO_DECK, SELF_RETURN_TO_HAND）——即触发后卡留在墓地/除外区，不会回到可再次被破坏的位置；(3) frequency_restriction == NO_RESTRICTION。理由：以薰风松鼠为例——"被卡的效果破坏送去墓地时，从卡组特召1只薰风怪兽"。触发后卡留在墓地，（a）不会自动返回场上；（b）没有"从墓地特召自身"的自我再生能力；（c）要再次触发需要完整的"苏生→再出场→再次被破坏→再次送墓"循环，这需要至少两张外部卡（苏生卡+破坏卡）配合。物理上每copy只能触发一次，不能复用。此修正区别于P36的墓地回收约束（×1.5）——P36针对"触发后卡离开墓地"的回收型效果（卡离开墓地后可能通过其他手段重新回墓地→再触发→有一定循环性），而此修正针对"触发后卡留在墓地"的非回收型效果（卡静止在墓地中，不可能再次经历被破坏事件）。影响范围：~300+张使用"被破坏时从卡组特召其他怪兽"、"被送去墓地时发动"等非自我回收的浮游/遗言效果卡片 |
**P42新增·GAP-5·Spirit专属**：Spirit怪兽回手效果的物理频率约束——对满足以下全部条件的NO_RESTRICTION SELF_RETURN_TO_HAND 原子，frequency_multiplier 自动修正为 ×1.0（等效ONE_TIME_USE）：(1) C.is_spirit == True 或 C.inferred_spirit == True（该卡为灵魂怪兽）；(2) 效果含 SELF_RETURN_TO_HAND 原子；(3) frequency_restriction == NO_RESTRICTION（文本无频率声明，如灵魂鸟-巫鹤的效果②）。理由：一只Spirit怪兽在一次出场期间只能经历一次"自身召唤的回合的结束阶段"——回合结束回手后卡已不在场上，同一copy不可能再次触发回手效果（除非被重新召唤→再存活一回合→再次到结束阶段，这需要额外通召权+额外回合，是完整循环而非重复触发）。此约束的物理本质是：Spirit回手是"一次出场→一次回手"的一对一关系，每copy每出场一次只发生一次回手，不存在同一copy反复触发的可能。若考虑"回手→下回合再通召→再回手"的循环，此循环速率远低于SOFT_OPT（每回合只能通召一次，Spirit的通召权是竞争性资源），故 ×1.0 是最保守的估计。若OCG裁定确认该Spirit怪兽可通过其他手段（如"二重召唤"）在同一回合重新出场并再次回手（需外部数据），可手动覆盖为 ×1.5。此修正与P35的物理一次性修正（触发条件白名单）和P36的墓地回收物理约束（墓地触发→回收→离开墓地）均不同——GAP-5是Spirit专属的机制性约束，作用于"自身召唤事件→结束阶段回手"的复合触发路径 |
**P51新增·FIX-3·攻击宣言触发的物理频率上限**：对满足以下全部条件的NO_RESTRICTION效果，frequency_multiplier 自动修正为 ×1.2（而非NO_RESTRICTION默认的×2.0）：(1) trigger_condition == ON_ATTACK_DECLARED（效果在攻击宣言时触发）；(2) 该卡不具备多次攻击能力（effect_text中不含"这张卡在同1次战斗阶段中可以作2次攻击"、"可以向对方怪兽全部各作1次攻击"等多攻声明）；(3) frequency_restriction == NO_RESTRICTION。理由：一只怪兽在没有多攻能力的情况下，每回合默认只能攻击1次→攻击宣言触发效果的最大物理上限=1次/回合。NO_RESTRICTION的×2.0假设了约2次/回合的可复用性，显著高于物理上限。×1.2修正反映"即使无频率声明，每回合最多使用1次"的现实——比ONE_TIME_USE(×1.0)略高（考虑到卡片可连续多回合使用），但远低于自由复用的×2.0。若C具备多攻能力（如装备了"恶魔之斧"类可多攻的卡）→ 保留NO_RESTRICTION×2.0（多攻使每回合可触发多次）。若文本含HARD_OPT声明→ 按min规则取更严格者（×1.0 < ×1.2 → 最终×1.0）。影响范围：~150+张使用ON_ATTACK_DECLARED触发且无频率声明/多攻能力的卡片（如槌子巨象效果③等） |
| ONE_TIME_USE | 天然一次性（魔法/陷阱卡发动后送墓） | 仅一次性使用，不可循环 |
| HARD_OPT_CARDNAME | "这个卡名的效果1回合只能使用1次" | 全卡 Hard OPT |
| HARD_OPT_CARDNAME_VARIANT_LAUNCH | "「XX」在1回合只能发动1张" | 卡名级发动次数限制（与HARD_OPT_CARDNAME同效，frequency_multiplier=1.0） |
| **HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF** | "这个卡名的卡在1回合只能发动1张"（P46新增·GAP-1修复） | **P46新增**：自指格式的卡名级发动次数限制——使用"这个卡名的卡"代替「XX」括号格式。语义与标牌格式完全相同（frequency_multiplier=1.0）。提取正则：`这个卡名的卡在1回合只能发动1张` / `这张卡名的卡1回合只能发动1张`。覆盖~50+张使用自指格式的魔法·陷阱卡。处理方式：(1) 频率限制标记为此枚举；(2) 在§2.6规则4中剥离；(3) 与ONE_TIME_USE聚合时取min |
| HARD_OPT_PER_EFFECT | "这个卡名的①②效果1回合各能使用1次" | 每个编号效果独立 Hard OPT |
| HARD_OPT_PER_EFFECT_SELECTIVE | "这个卡名的②的效果1回合只能使用1次"（P27新增·ISSUE-3修复） | **特定编号单向频率限制**：仅指定编号效果受 Hard OPT 限制，其余效果无限制。与 HARD_OPT_PER_EFFECT（全部编号效果均受限制）的关键区别：未提及的编号效果 frequency_multiplier = NO_RESTRICTION ×2.0。此模式常见于"被动增益+主动效果"混合卡（如本卡：效果①为被动增益无限制，效果②有 HARD OPT）。提取正则：`这个卡名的([①②③④⑤])的效果1回合只能使用1次`。frequency_multiplier：受限制编号效果 ×1.0，未提及编号效果 ×2.0（NO_RESTRICTION）。详见 §2.6 剥离规则 |
| **HARD_OPT_PER_EFFECT_SINGLE** | **"那个效果1回合只能使用1次"（P49-FIX-5）** | **P49新增·"那个效果"措辞变体**：使用"那个效果"（而非"这个卡名的X效果"）指代当前编号效果的频率限制。语法上"那个效果"=指定效果（仅指代当前效果），语义等价于 HARD_OPT_PER_EFFECT_SELECTIVE（单效果hard OPT）。但措辞形式不同——"那个效果"不必显式声明编号，因为文本中该声明紧挨着或被引用的就是当前效果。frequency_multiplier=×1.0。提取正则：`那个效果1回合只能使用1次` / `那个效果1回合只能有1次使用`。与HARD_OPT_CARDNAME（全卡hard OPT）的关键区别：此限制仅约束单个效果，卡的其他效果（如PASSIVE、无频率声明的其他编号效果）不受影响。常见于单效果怪兽（仅①效果且文本中只有这一个效果）——"那个效果"自然指代唯一的①效果。覆盖~25+张使用此措辞的卡（如淘气仙星·科尔奇卡） |
| **SUMMON_FREQ_HARD_OPT_PER_TURN** | **"自己对「XX」1回合只能有1次特殊召唤" / "「XX」1回合只能有1次特殊召唤"（P49-FIX-4）** | **P49新增·召唤频率限制（独立于效果频率）**：这是卡片的**出场层面**频率约束——限制该卡名每回合能被特殊召唤的次数（通常1次）。与Effect.frequency_restriction的区别：(1) 召唤限制→影响ISD（第二张同名卡出场概率）；(2) 效果限制→影响ICP（已出场情况下效果可发动次数）。一张卡可同时拥有两者（如科尔奇卡：召唤限制+效果频率限制）。提取正则：`自己对「([^」]+)」1回合只能有1次特殊召唤` / `「([^」]+)」1回合只能有1次特殊召唤`。存储为Card.summon_frequency_restriction。frequency_multiplier影响ISD而非ICP：第二张同名卡在已有第一张在场时的ISD出场概率×0（直接禁止），第一张卡本身的ISD不受影响。若"1回合只能有1次特殊召唤"声明后还紧跟效果频率声明（如"，那个效果1回合只能使用1次"）→两者独立提取，分别存储 |
| HARD_OPT_DUEL | "决斗中只能使用1次" | 一场决斗一次 |
| SOFT_OPT | "1回合1次"（不含"这个卡名"） | 每张同名 copy 均可使用 1 次 |
| SOFT_OPT_PER_EFFECT | "1回合1次，[效果描述]" | 每个此效果每 copy 各 1 次 |
| CHOOSE_ONE_PER_TURN | "1回合1次，从以下效果选择1个发动" | 多选一 |
| OR_OUTPUT_ONE_PER_TURN | "加入手卡或特殊召唤" / "A或B" / "A，或B" | 产出侧二选一（非标准"从以下效果选择"格式）。同一Effect内的多个产出是OR关系，玩家只能选择其一。详见§3.5 ICP聚合中的OR产出处理 |
| TWICE_PER_TURN | "1回合最多2次" | **P52-FIX-8**：frequency_multiplier=×1.7。介于ONE_TIME_USE(×1.0)和NO_RESTRICTION(×2.0)之间。推理：每copy每回合可最多使用2次=比SOFT_OPT(×1.5，每copy仅1次)多一次使用机会→+0.2溢价。公式=1.0+0.5(SOFT_OPT基础溢价)+0.2(第二次使用溢价)=1.7。若卡的频率声明为TWICE_PER_TURN且实际仅有1个cost可支付（availability_factor<0.5）→有效乘数=1.7×availability_factor |
| OPT_OPPONENT_TURN | "对方回合1次" | **P52-FIX-8**：frequency_multiplier=×1.35。仅在对方回合可用1次——窗口比SOFT_OPT(任何时机1次)窄但仍有复用价值。公式=1.0+0.35(对方回合专用溢价)=1.35。若卡同时可在己方回合使用（文本为"1回合1次，对方回合也能发动"）→使用SOFT_OPT的×1.5 |
| **RESOURCE_BOUNDED** | 无频率文本，但效果受隐式资源约束。可用次数 = floor(可用资源量/每次消耗量)。默认 max_uses = 2（超量怪兽代破/取除素材的典型值）。频率乘数 = 1.0 + 0.3×(max_uses - 1)，上限 ×2.0。**P30扩展·GAP-6**：自检范围从"仅代破效果"扩展至**任意消耗有限资源池的效果**——凡 effect 的 cost 或 atoms 中包含：(1) COST_DETACH_XYZ_MATERIAL / COST_DETACH_XYZ_MATERIAL_MULTI（取除超量素材）；(2) 消耗指示物类（"把X个指示物取除"）；(3) 消耗自身 ATK/素材值（"这张卡的攻击力每下降X", 且ATK为有限初始值），且 effect_text 中无任何频率限制声明，则自动标记为 RESOURCE_BOUNDED。max_uses = floor(资源池初始量 / 每次消耗量)。对超量素材：初始量 = Card 出场素材期望数（默认2），每次消耗=1（或 N_estimated），max_uses = 初始量 / 每次消耗。对指示物：需从 effect_text 提取指示物名称和初始放置量，若无法提取初始量 → 默认 max_uses = 2。提取优先级：代破 > 超量素材取除 > 指示物消耗。此扩展修复了效果③（"任意数量取除"无频率文本但受素材约束）被错误归入 NO_RESTRICTION(×2.0) 的高估问题 | 资源约束下的有限复用

**P45新增·频率限制聚合规则（DIV-2修复）**：

当一张卡同时满足多个频率限制条件时（如速攻魔法同时有 HARD_OPT_CARDNAME_VARIANT_LAUNCH 和 ONE_TIME_USE），取所有限制的**最小值**（最严格者），而非相乘：
```
frequency_multiplier = min(f1, f2, ..., fn)
# 例：HARD_OPT=1.0 且 ONE_TIME_USE=1.0 → min(1.0, 1.0) = 1.0（无冲突）
# 例：NO_RESTRICTION=2.0 且 ONE_TIME_USE=1.0 → min(2.0, 1.0) = 1.0（天然一次性覆盖）
# 例：HARD_OPT=1.0 且 RESOURCE_BOUNDED=1.3 → min(1.0, 1.3) = 1.0（HARD_OPT更严格）
```
此规则防止频率限制的乘法累积导致错误折扣（如未来若ONE_TIME_USE改为×0.9，min规则可保证正确行为）。

**P47新增·FIX-6·代破RESOURCE_BOUNDED与HARD_OPT_PER_EFFECT的min一致性**：

当卡片同时拥有频率声明（如HARD_OPT_PER_EFFECT）和代破效果时，代破独立计分路径（`destroy_substitute_score`, §3.2.1 S）中的`frequency_multiplier`必须受卡片频率声明约束，取min：
```
# === P47-FIX-6 代破频率一致性 ===
# 代破独立路径默认使用 RESOURCE_BOUNDED 频率模型（max_uses=2 → ×1.3）
# 但若卡的频率声明为 HARD_OPT_PER_EFFECT，效果②（代破）的实际可用次数为1次/回合
# frequency_multiplier = min(RESOURCE_BOUNDED默认乘数, HARD_OPT_PER_EFFECT乘数)
# 例：巳剑之尊麁正 → min(1.3, 1.0) = 1.0（正确：每回合最多用代破1次，而非2次）

if card.frequency_restriction in {HARD_OPT_PER_EFFECT, HARD_OPT_CARDNAME}:\n    # 全卡/全效果的频率限制要求每个效果每回合最多1次\n    # 代破也在限制范围内——OCG规则明确"这个卡名的①②的效果1回合各能使用1次"适用于所有编号效果\n    effect_frequency_multiplier = min(\n        resource_bounded_multiplier,  # RESOURCE_BOUNDED的乘数（默认1.3）\n        1.0  # HARD_OPT_PER_EFFECT的乘数\n    )\nelif card.frequency_restriction == NO_RESTRICTION:\n    # 无频率声明→代破独立路径使用RESOURCE_BOUNDED默认值\n    effect_frequency_multiplier = resource_bounded_multiplier\n```
此修复消除代破路径中 HARD_OPT_PER_EFFECT 和 RESOURCE_BOUNDED 的23%高估（1.3 → 1.0）。详见§3.2.1 S代破效果关键属性中的frequency_multiplier字段。

**ONE_TIME_USE 自动判定规则**：
以下卡片类型天然为一次性使用（发动后送入墓地，不经回收无法再次使用）：
- 魔法卡：spell_type ∈ {NORMAL, QUICKPLAY, RITUAL} → 自动标记为 ONE_TIME_USE
- 陷阱卡：trap_type == NORMAL → 自动标记为 ONE_TIME_USE
- 永续魔法（CONTINUOUS）、永续陷阱（CONTINUOUS）、场地魔法（FIELD）、装备魔法（EQUIP）、反击陷阱（COUNTER）发动后可留在场上或影响持续，不在此列
- 灵摆卡作为魔法卡在灵摆区发动后留在场上 → 不属于 ONE_TIME_USE（可同时作为灵摆刻度持续存在）

ONE_TIME_USE 的频率乘数固定为 ×1.0（与可复用效果的 NO_RESTRICTION ×2.0 区分）。

**提取规则（正则）**：
```python
# 简体中文优先匹配
patterns = {
    "HARD_OPT_CARDNAME": r"这个卡名的效果1回合只能使用1次",
    "HARD_OPT_CARDNAME_VARIANT": r"这个卡名的效果在决斗中只能使用1次",
    "HARD_OPT_PER_EFFECT": r"这个卡名的[①②③④⑤](\s*[②③④⑤])*效果1回合各能使用1次",
    "HARD_OPT_PER_EFFECT_VARIANT": r"这个卡名的[①②③④⑤](\s*[②③④⑤])*效果1回合可以各使用1次",
    "HARD_OPT_PER_EFFECT_VARIANT2": r"这个卡名的[①②③④⑤]的效果1回合各能使用1次",     # 如"这个卡名的①②的效果1回合各能使用1次"
    "HARD_OPT_PER_EFFECT_VARIANT3": r"这个卡名的[①②③④⑤]的效果1回合只能有1次使用其中任意1个",  # 选发HARD OPT
    "HARD_OPT_PER_EFFECT_SELECTIVE": r"这个卡名的([①②③④⑤])的效果1回合只能使用1次",  # P27新增·ISSUE-3修复：特定编号单向频率限制（如"这个卡名的②的效果1回合只能使用1次"）
    "HARD_OPT_PER_EFFECT_SINGLE": r"那个效果1回合只能使用1次",  # P49新增·FIX-5："那个效果"措辞变体——指代当前编号效果的单效果HARD OPT
    "SUMMON_FREQ_HARD_OPT_PER_TURN": r"(?:自己对)?「([^」]+)」1回合只能有1次特殊召唤",  # P49新增·FIX-4：召唤频率限制（独立于效果频率），提取卡名确认与自身卡名匹配
    "HARD_OPT_CARDNAME_VARIANT2": r"这个卡名的效果1回合只能有1次使用其中任意1个",          # 全卡选发HARD OPT
    "HARD_OPT_DUEL": r"(决斗中|在决斗中)只能使用1次",
    "SOFT_OPT_PER_EFFECT_VARIANT": r"这个效果1回合只能使用1次",
    "SOFT_OPT_PER_EFFECT_VARIANT_N": r"这个效果1回合只能使用(\d+)次",
    "SOFT_OPT_VARIANT": r"1回合只能使用1次",
    "SOFT_OPT": r"(?<!"这个卡名的效果")(?<!"这个卡名的)(?<!"这个效果的)(?<!"这个效果)1回合1次",
    "CHOOSE_ONE_PER_TURN": r"1回合1次.*从以下效果(?:选择|选)\d个(?:发动|适用)",  # P46扩展·GAP-2修复：新增"选"和"适用"关键词
    "HARD_OPT_CARDNAME_VARIANT_LAUNCH": r"「([^」]+)」在1回合只能发动1张",  # 卡名级发动次数限制：同义于HARD_OPT_CARDNAME但表述为"发动"而非"使用"（如贪欲之瓶）
    "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF": r"这个卡名的卡在1回合只能发动1张",  # P46新增·GAP-1修复：自指格式的卡名级发动次数限制（如巳剑劝请）
    "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF_V2": r"这张卡名的卡1回合只能发动1张",  # P46新增·旧式翻译变体
    "OR_OUTPUT_ONE_PER_TURN": r"(加入手卡或特殊召唤|[^从以].*?或.*?(特殊召唤|加入手卡|送去墓地|除外|回到))",  # 产出侧二选一：A或B模式（非经典CHOOSE_ONE格式），需二次确认不是scopes的"A或者B"
    "TWICE_PER_TURN": r"1回合最多2次",
    "OPT_OPPONENT_TURN": r"对方回合1次",
    # RESOURCE_BOUNDED 不由正则提取——由代破效果识别后自动设定
}
```

**P54新增·FIX-5·共享OPT（HARD_OPT_PER_EFFECT_VARIANT3）的ICP聚合max规则**：

> **问题**：HARD_OPT_PER_EFFECT_VARIANT3（"这个卡名的①②的效果1回合只能有1次使用其中任意1个"）是两个独立编号效果之间的**共享频率限制**——每回合只能选①或②之一发动，不能两者都发动。若框架的默认ICP聚合对两个效果求和→造成约2倍系统性高估。

**修复规则**：

```python
def apply_shared_opt_aggregation(C):
    """
    对共享OPT的效果组使用max聚合而非sum。

    共享OPT的特征：
    - 多个编号效果（如①和②）
    - 频率声明为HARD_OPT_PER_EFFECT_VARIANT3：
      "这个卡名的①②的效果1回合只能有1次使用其中任意1个"
    - 每回合玩家只能从{①,②}中选择1个发动
    """
    for card in D:
        # 检测共享OPT模式
        shared_opt_groups = detect_shared_opt_effects(card)
        # 返回如 [(eff_1, eff_2)] 列表

        for group in shared_opt_groups:
            # 计算各效果ICP
            individual_icps = [calculate_effect_icp(eff) for eff in group]

            # 共享OPT聚合 = max(各效果ICP) + flexibility_bonus
            max_icp = max(individual_icps)

            # flexibility_bonus：因可以选择更优项而产生的灵活性溢价
            # 各效果的trigger_condition不同→在不同对局状态下不同项更优
            # shared_opt的flexibility_bonus高于CHOOSE_ONE（+0.5 vs +0.3）
            # 因为各效果有独立触发条件，可选池更宽
            flexibility_bonus = 0.5

            # 各效果的unused价值不计入ICP（取max而非sum）
            group_aggregated_icp = max_icp + flexibility_bonus

            # 用此聚合值替代原位各效果的ICP之和
            card.effect_group_icp[group_id] = group_aggregated_icp

def detect_shared_opt_effects(card):
    """
    检测卡片的共享OPT效果组。
    例：自奏之阶（Crescendo）→ ①和②共享OPT
    """
    if card.frequency_restriction == 'HARD_OPT_PER_EFFECT_VARIANT3':
        # 从频率声明文本中提取受影响的编号
        # "这个卡名的①②的效果1回合只能有1次使用其中任意1个"
        # → affected_numbers = [1, 2]
        affected_numbers = extract_affected_effect_numbers(card)
        affected_effects = [card.effects[n-1] for n in affected_numbers]
        return [(affected_effects)]  # 一组共享OPT
    return []
```

**与CHOOSE_ONE_PER_TURN的区别**：

| 维度 | CHOOSE_ONE_PER_TURN | shared_opt (HARD_OPT_PER_EFFECT_VARIANT3) |
|------|--------------------|------------------------------------------|
| 作用层级 | 同一Effect内的多个●子项 | 多个独立Effect（不同编号）之间 |
| 聚合方式 | max(各●ICP) + flexibility_bonus(+0.3) | max(各Effect.ICP) + flexibility_bonus(+0.5) |
| flexibility_bonus差异 | +0.3（子项在同一触发时机下选择） | +0.5（各Effect有独立触发条件，选择空间更大） |
| 文本特征 | "从以下效果选择1个发动" | "①②的效果1回合只能有1次使用其中任意1个" |

**自奏之阶（Crescendo）实例**：
```
效果①: 对方效果发动时,除外墓地的此卡→无效并破坏（NEGATE+DESTROY）
       ICP≈2.8
效果②: 自己主要阶段,除外墓地的此卡→从手卡特召自奏怪兽（SS_FROM_HAND）
       ICP≈1.5

共享OPT聚合:
  max(2.8, 1.5) + 0.5 = 3.3
  而非错误求和: 2.8 + 1.5 = 4.3（≈23%高估）
```

---

### 2.6 效果文本分段

**P48新增·前导剥离规则精化（EMP-2/INFRA-1修复）**：`_strip_preamble`仅剥离**卡片级别**的规则声明与召唤条件，不处理编号效果内部文本。关键修正：(1) 移除对`1回合1次...发动`模式的剥离——此模式常出现在编号效果内部（如"②：1回合1次，自己主要阶段才能发动"），剥离会导致IGNITION触发词丢失，频率限制由`_frequency()`独立处理。影响~500+卡。(2) 新增融合素材行剥离正则——4种模式覆盖「指定卡名」＋怪兽×N、种族/属性怪兽×N、怪兽×N只等格式，剥离后素材行不参与效果段落解析。(3) 新增`●.{0,10}(?:再度召唤|二重召唤)`二重怪兽前导和`自己...不能(?:灵摆|特殊)召唤`灵摆自肃前导剥离。详见代码中`_strip_preamble`函数注释 |

将 effect_text 按以下规则拆分为多个 Effect：

1. **有编号的效果**：匹配 `①|②|③|④|⑤|⑥|⑦|⑧|⑨|⑩` 以及 `1.|2.|3.` 等编号。每个编号段 = 一个 Effect。
2. **无编号效果**：若无任何编号标记，整段文本为单个 Effect（id = -1）。
   **"不能通常召唤"前导声明的智能分段（P17修复）**：当无编号文本以"这张卡不能通常召唤。"开头时，此句是限制性声明（非效果），应剥离为独立的 SUMMON_RULE 或特殊标记。此句后的效果文本（如"自己对同调怪兽的同调召唤成功时..."）作为独立 Effect 解析。剥离正则：`^这张卡不能通常召唤。` → 提取为 cannot_normal_summon 标记，从 effect_text 中移除该前缀后再进行效果解析。此剥离防止限制性声明被误当作 cost_text / condition_text 的一部分。
   **"不能特殊召唤"前导声明的智能分段（P42新增·GAP-2）**：当无编号文本以"这张卡不能特殊召唤。"开头时（常见于Spirit怪兽、某些早期旧卡、特定系列下级怪兽），此句是特召限制声明（非效果），应剥离为独立的 SS_RESTRICTION 标记。剥离正则：`^这张卡不能特殊召唤。` → 提取为 `Card.cannot_be_special_summoned = True`，从 effect_text 中移除该前缀后再进行效果解析。此剥离与"不能通常召唤"剥离对等——两者都是对卡片出场方式的规则性限制，不属于任何编号效果。剥离后：(1) Card.cannot_be_special_summoned = True 标记在 ACC（§9.4）中影响特殊召唤路径 ISD=0；(2) 在 ISD 中该卡的特召路径全部关闭（仅保留通召路径）；(3) 在 DB 中此标记使对手无法从墓地/除外区特召此卡（免疫"死者苏生"类掠夺），产生微量被动保护加分（见 §9.4）。此剥离规则也适用于有编号效果文本中该句作为编号效果前的独立前导句（如灵魂鸟-巫鹤："这张卡不能特殊召唤。\r\n①：..."），前导句剥离后再按编号①/②进行标准分段
   **"此外"连接词语义分段（P29新增·缺口1修复）**：当无编号文本中含有"此外。"（简体中文）或"また、"（日文）或"Also，" / "also，"（英文）等语义并列连接词时，以该连接词为界将文本拆分为多个独立的 Effect（id 依次为 -1, -2, -3...）。每个拆分后的 Effect 段独立进行触发条件判定、原子效果提取和频率限制分配。"此外"在游戏王文本中的语义是**功能块并列**——前后文之间无时序依赖（非"那之后"或"再"）、无条件分支（非"的场合"），是多个独立功能的简单罗列。此拆分规则的应用条件：(1) 文本中无编号（①②③...），若有编号则以编号为准而非"此外"；(2) "此外"前后的段落都是完整的语义单元（含主语+谓语+宾语）；(3) 拆分后各 Effect 的频率限制从各段自身的文本中独立提取（段1含"这个效果1回合只能使用1次"仅约束段1，段2若无频率声明则按 NO_RESTRICTION 处理）。此修复解决了火石战机等"此外"连接的复合效果被错误合并为单个 Effect 导致频率限制错配、trigger_condition 错配的问题。
   **"通常怪兽风味文本跳过规则"（P37新增·通常怪兽覆盖修复）**：当 `monster_type == NORMAL` 且效果文本不含任何以下关键词时（效果编号、触发词"时/场合/之际"、"才能发动"、"特殊召唤"、"从卡组"、"无效"、"破坏"、"除外"、"送去墓地"、"加入手卡"、"抽"、"攻击力"、"守备力"、"封锁"、"不能"、PASSIVE 语句"只要...在...存在"、正收益/负收益原子正则全系列），跳过 Effect 对象的创建（`effects = []`，不生成 id=-1 的空 Effect）。此规则防止风味文本（如"用神圣之力守护弱者，给予逆转之力的女神。"）被当作"含有 0 个原子的合法 Effect"进入后续解析管线。判断逻辑：(1) 先检查 monster_type == NORMAL；(2) 对 effect_text 执行简化关键词预扫描（全原子正则库的浅匹配）；(3) 若预扫描为 0 命中 → 跳过 Effect 生成，effects 列表保持为空；(4) 若预扫描命中任意一个关键词（极罕见——如某些早期通常怪兽文本意外包含"破坏"等词作为比喻描述）→ 仍然创建 Effect 但标记 trigger_condition=UNKNOWN，交由后续原子提取决定（可能产出 atoms=[]，但至少保留了审查机会）。此规则对通常怪兽的风味文本处理完全正确——风味文本不应产生任何效果对象，也不应参与任何效果维度的计分（ICP/TI/TO 均为 0 或跳过）。
3. **灵摆怪兽**：灵摆效果文本（pendulum_effect）独立解析。怪兽效果文本独立解析。两部分 Effect 列表合并，但 source 标记不同（PENDULUM_ZONE vs MONSTER_ZONE）。

4. **非效果性规则声明的预处理**：在效果分段之前，先剥离以下非效果性文本：
   - `NAME_TREATED_AS_ARCHETYPE`
   - `SUMMON_RULE`
   - `USE_RESTRICTION`
   - `USE_FACILITATION`（P24新增·G11："可以作为N只的数量解放"等被动增益声明，非主动效果，不生成 Effect）
   - **`出场限制前导声明`**（P17修复·P42扩展·GAP-2）：在效果文本开头剥离召唤限制声明——
     - `^这张卡不能通常召唤。` → 提取为 `Card.cannot_be_normal_summoned = True`，从 effect_text 中移除该前缀
     - `^这张卡不能特殊召唤。` → 提取为 `Card.cannot_be_special_summoned = True`，从 effect_text 中移除该前缀（P42新增·GAP-2）
     此剥离适用于所有含编号或无编号的效果文本——只要效果文本以此类限制声明开头，都应在分段前剥离。限制声明不属于任何编号效果。剥离后 effect_text 再参与后续的编号匹配和效果分段。
   - **`卡名级发动次数限制前导句`**（P19修复·P46扩展·GAP-1修复）：匹配以下两种格式的频率声明，应在效果分段前剥离：
     - **格式A（标牌格式）**：`「([^」]+)」在1回合只能发动1张`。提取卡名存入 `frequency_restriction_source` 字段。
     - **格式B（自指格式·P46新增）**：`这个卡名的卡在1回合只能发动1张` / `这张卡名的卡1回合只能发动1张`。无「」括号，使用"这个卡名的卡"自指。频率限制标记为 `HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF`（见 §2.5）。
     剥离后：
     - 频率限制标记为对应的 HARD_OPT 枚举值
     - 剥离后的 effect_text 不再包含频率声明句，参与后续效果分段
     - 剥离正则（P46统一合并）：`(?:这个卡名的卡|这张卡名的卡|「[^」]+」)在1回合只能发动1张`
     - 判定优先级：先尝试格式A（标牌），若匹配失败→尝试格式B（自指）。两种格式语义等价，均产生 frequency_multiplier=1.0
     - 此剥离不仅适用于通常魔法，也适用于此类声明可能出现的陷阱卡和灵摆卡（如有）
   - **`编号效果频率限制前导句`**（P23新增·G9修复·P27扩展·ISSUE-3修复）：匹配频率限制声明的前导句（非效果文本的一部分），应在效果分段前剥离。剥离正则扩展为：
     - `这个卡名的[①②③④⑤]([②③④⑤])*效果1回合各能使用1次`
     - `这个卡名的[①②③④⑤]([②③④⑤])*的效果1回合各能使用1次`（如"这个卡名的①②③的效果1回合各能使用1次"）
     - `这个卡名的[①②③④⑤]的效果1回合只能使用1次`（P27新增·ISSUE-3修复）：**特定编号单向频率限制**。此模式中频率声明仅限制某个特定编号效果（如"这个卡名的②的效果1回合只能使用1次"），而非全部编号效果。提取规则：从声明文本中提取受限制的效果编号（如"②"→ effect_id=2），频率限制标记为 HARD_OPT_PER_EFFECT_SELECTIVE（见 §2.5），仅对指定编号效果生效，其他未提及编号效果 → frequency_restriction = NO_RESTRICTION（无限制）。若声明提及多个编号（如"这个卡名的①②的效果1回合只能使用1次"→ 效果①和效果②均受HARD OPT限制），按相同规则处理
     - 剥离后的 effect_text 不再包含频率声明，仅剩"①：...②：...③：..."等编号效果
     - 频率限制标记为 HARD_OPT_PER_EFFECT（见 §2.5），若匹配到 P27 新增的特定编号模式 → 使用 HARD_OPT_PER_EFFECT_SELECTIVE
     - 此剥离防止频率声明被误当作无编号效果的一部分参与效果分段
   - **`超量素材行`**（P28扩展·GAP-1修复）：匹配 `([修饰语]N星怪兽×M)` 格式，**跳过可选前缀（属性/种族/字段/通常）定位到核心关键词**。提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2），**不在 ICP 中生成 Effect**。剥离逻辑：
     - 正则匹配：`^(?:[\u4e00-\u9fff]+属性)?(?:[\u4e00-\u9fff]+族)?(\d+)星(?:「[^」]+」)?(?:通常)?怪兽×?(\d+)(以上)?\r?\n`
     - rank=第1捕获组（等级），min_monsters=第2捕获组，requires_same_level=True
     - 前缀提取（P28新增）：若含 `[\u4e00-\u9fff]+属性` → attribute_restriction；`[\u4e00-\u9fff]+族` → race_restriction
     - 中缀提取（P28新增·修正）：`「[^」]+」`（位于等级数字后、怪兽前）→ archetype_restriction；`通常`（位于等级数字后、怪兽前）→ extra_constraints:["必须是通常怪兽"]；注意字段和通常位于等级后而非开头前缀
     - 支持的格式变体（P28扩展）：
       - `4星怪兽×2`（无修饰）→ rank=4, min=2（原有格式）
       - `暗属性4星怪兽×2` → rank=4, min=2, attribute=暗
       - `魔法师族5星怪兽×2` → rank=5, min=2, race=魔法师族
       - `4星「六武众」怪兽×2` → rank=4, min=2, archetype=六武众
       - `8星通常怪兽×2` → rank=8, min=2, extra:["通常怪兽"]
     - specificity 计算（复合时）：若同时有属性+等级 → specificity = min(属性约束(0.80), 等级范围约束(0.75)) × 0.85¹；若同时有种族+等级 → specificity = min(种族约束(0.80), 等级范围约束(0.75)) × 0.85¹
     - 此剥离优先于效果编号匹配
   - **`融合素材行`**（GAP-1修复·P28扩展）：匹配融合怪兽的素材行格式。支持「XX」怪兽格式、无括号种族/属性格式、通常怪兽格式、`×N` 无加号格式。提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2），**不在 ICP 中生成 Effect**。剥离逻辑：
     - **正则匹配（双模式）**：
       - 模式A（「XX」怪兽开头）：`^「([^」]+)」怪兽[＋+×](.+)\r?\n` → 素材1=字段约束，素材2=复合约束
       - 模式B（种族/属性/通常怪兽开头·P28新增）：`^(?:[\u4e00-\u9fff]+族(?:·[\u4e00-\u9fff]+属性)?(?:怪兽)?|通常怪兽|效果怪兽)[＋+×](.+)\r?\n` → 素材1从前缀提取，素材2=剩余文本
     - 素材1约束提取：
       - 模式A：`「` 包围的字段名 → archetype_restriction
       - 模式B：`[\u4e00-\u9fff]+族` → race_restriction；`[\u4e00-\u9fff]+属性`（中点后）→ attribute_restriction；`通常怪兽` → extra_constraints:["必须是通常怪兽"]
     - 素材2（复合约束）：从"＋"或"×"后的文本中提取等级/属性/种族等约束
       - 等级约束提取：`(\d+)星(以上|以下)?(的)?` → level_min / level_max
       - 属性约束提取：`(暗|光|地|水|炎|风|神)属性` → attribute_restriction
       - 种族约束提取：`([\u4e00-\u9fff]+)族` → race_restriction
     - 支持的格式变体（P28扩展）：
       - `A＋B`（两素材融合）
       - `A＋B＋C`（三素材融合，如"「ABC」怪兽＋「XYZ」怪兽＋龙族怪兽"）→ 递归分割"＋"，每段独立提取约束
       - `「A」怪兽＋「B」怪兽`（双字段素材）→ 两段均为 archetype_restriction
       - `兽族怪兽＋恶魔族怪兽`（无括号种族·P28新增）→ race1=兽族, race2=恶魔族
       - `天使族·暗属性怪兽×3`（种族·属性无加号·P28新增）→ race=天使族, attribute=暗, min=3
       - `通常怪兽×2`（无括号通常·P28新增）→ extra:["通常怪兽"], min=2
     - material_specificities 数组：每段素材独立计算 specificity（字段约束=0.30，等级范围约束=0.85，属性约束=0.80，种族约束=0.80，AND复合取瓶颈×compact_penalty）
     - 复合 specificity = min(各素材specificity) × 0.95^(n-1)（n=素材数）
   - **`链接怪兽素材行`**（GAP-1扩展·P28修复）：匹配链接怪兽的素材行格式，**跳过可选前缀（种族/属性/字段/排除词/召唤方式/怪兽卡类型）定位到核心关键词「怪兽N只」**。提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2），**不在 ICP 中生成 Effect**。剥离逻辑：
     - 正则匹配：`^(?:[\u4e00-\u9fff]+族)?(?:[\u4e00-\u9fff]+属性)?(?:「[^」]+」)?(?:.{0,10}以外的)?(?:.{0,10}召唤的)?(?:卡名不同的)?(?:效果)?怪兽(\d+)只(以上)?\r?\n`
     - 前缀提取（P28新增·核心修复）：
       - 种族前缀：`[\u4e00-\u9fff]+族` → race_restriction
       - 属性前缀：`[\u4e00-\u9fff]+属性` → attribute_restriction
       - 字段前缀：`「[^」]+」` → archetype_restriction
       - 排除前缀：`.{0,10}以外的`（如"衍生物以外的"）→ extra_constraints追加排除条件
       - 召唤方式前缀：`.{0,10}召唤的`（如"链接召唤的"、"通常召唤的"）→ extra_constraints追加召唤方式限定
       - 怪兽卡类型前缀：若文本含"连接怪兽"、"灵摆怪兽"等怪兽卡类型关键词 → required_monster_card_type=对应枚举
     - 含"卡名不同" → relational_constraints=[RELATION_DIFFERENT_NAME]
     - 含"效果怪兽" → extra_constraints追加"必须是效果怪兽（不能是通常怪兽/TOKEN）"
     - 含"怪兽"且无修饰 → 仅 min_monsters=数字
     - "以上"修饰 → max_monsters=None（无上限）
     - 支持的格式变体（P28大幅扩展）：
       - `卡名不同的怪兽2只` → min=2, max=None, relational:[DIFFERENT_NAME]
       - `效果怪兽2只` → min=2, extra:["EFFECT_MONSTER_ONLY"]
       - `怪兽2只以上` → min=2, max=None
       - `机械族怪兽2只`（P28新增·种族前缀）→ min=2, race=机械族
       - `「秘旋谍」怪兽2只`（P28新增·字段前缀）→ min=2, archetype=秘旋谍
       - `炎属性怪兽2只以上`（P28新增·属性前缀）→ min=2, max=None, attribute=炎
       - `龙族·暗属性怪兽3只`（P28新增·种族+属性复合）→ min=3, race=龙族, attribute=暗
       - `昆虫族·植物族怪兽2只`（P28新增·种族OR种族）→ min=2, race_alternatives=[昆虫族, 植物族]
       - `衍生物以外的怪兽2只以上`（P28新增·排除前缀）→ min=2, max=None, extra:["不能使用衍生物"]
       - `连接怪兽以外的「英雄」怪兽1只`（P28新增·排除+字段复合）→ min=1, archetype=英雄, extra:["不能使用连接怪兽"]
       - `通常召唤的怪兽1只`（P28新增·召唤方式前缀）→ min=1, extra:["必须是通常召唤的怪兽"]
       - `电子界族连接怪兽1只`（P28新增·种族+怪兽卡类型复合）→ min=1, race=电子界族, required_monster_card_type=LINK
       - `包含「字段」怪兽的怪兽2只` → min=2, at_least_one_must_match=ARCHETYPE("字段")
       - `包含调整的效果怪兽2只以上` → min=2, max=None, at_least_one_must_match=ABILITY("TUNER") AND 效果怪兽
     - 对"包含...的怪兽"格式，at_least_one_must_match 独立提取（见 §4.1.2 at_least_one_must_match 的复合 specificity 计算规则）
     - 此剥离优先于效果编号匹配（与超量素材行、融合素材行同级）
     - **对 ISD specificity 的影响**：剥离后素材约束被正确建模到 MaterialRequirement 中，防止被误当作无编号效果或 PASSIVE 条件。P28修复后覆盖率从 40~50% 提升至 95%+
   - **`同调素材行`**（P27新增·P28扩展·GAP-1修复）：匹配同调怪兽的素材行格式，**跳过可选前缀（种族/属性/字段/怪兽类型）定位到核心关键词「调整」**。提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2），**不在 ICP 中生成 Effect**。剥离逻辑：
     - 正则匹配：`^(?:[\u4e00-\u9fff]+族)?(?:[\u4e00-\u9fff]+属性)?(?:「[^」]+」)?(?:[\u4e00-\u9fff]+怪兽)?调整[＋+](.+)\r?\n`
     - 前缀提取（P28新增）：
       - 种族前缀：`[\u4e00-\u9fff]+族` → race_restriction（如"龙族调整"→ tune 必须是龙族；"机械族调整"→ tune 必须是机械族）
       - 属性前缀：`[\u4e00-\u9fff]+属性` → attribute_restriction
       - 字段前缀：`「[^」]+」` → archetype_restriction（如"「DD」调整"→ tune 必须是 DD 字段）
       - 怪兽类型前缀（P28新增）：`[\u4e00-\u9fff]+怪兽` 且 该词为怪兽卡类型（同调怪兽/融合怪兽/超量怪兽/链接怪兽）→ requires_extra_deck_monster = True, required_monster_card_type = 对应枚举
     - 以 `＋` 或 `+` 分割素材段，逐段提取约束
     - 第1段含"调整" → requires_tuner = True
     - 后续各段提取约束：
       - 数值约束：`(\d+)只(以上)?` → min_monsters 从"调整以外"段提取（第1段"调整"默认=1只）。若第2段含"1只以上"→min=1,max=None；"2只以上"→min=2,max=None；"1只"（无"以上"）→min=1,max=1
       - 字段约束：`「([^」]+)」` → archetype_restriction
       - 类型约束：`同调怪兽` → requires_extra_deck_monster = True, required_monster_card_type = SYNCHRO；`融合怪兽`→FUSION；`超量怪兽`→XYZ；`链接怪兽`→LINK；`灵摆怪兽`→PENDULUM；`仪式怪兽`→RITUAL
       - 调整约束：`调整以外的怪兽` → requires_non_tuner = True；`调整怪兽`在第2段 → 需要2只都是调整（罕见，如某些双调整同调）
       - `包含调整的怪兽` → at_least_one_must_match = ABILITY("TUNER")
     - 支持的格式变体（P28扩展）：
       - `调整＋调整以外的怪兽1只以上` → tuner=1, non_tuner≥1, requires_non_tuner=True
       - `调整＋调整以外的怪兽2只以上` → tuner=1, non_tuner≥2, requires_non_tuner=True
       - `调整＋怪兽1只以上` → tuner=1, non_tuner≥1（任意怪兽，无额外约束）
       - `调整＋同调怪兽1只以上` → tuner=1, non_tuner≥1, requires_extra_deck_monster=True, required_monster_card_type=SYNCHRO
       - `「字段」调整＋调整以外的怪兽1只以上` → tuner=1（需字段内调整）, non_tuner≥1, archetype_restriction="字段"
       - `调整＋「字段」怪兽1只以上` → tuner=1, non_tuner≥1, archetype_restriction="字段"
       - `机械族调整＋调整以外的「超重武者」怪兽1只以上`（P28新增·种族前缀）→ tuner=1（需机械族调整）, non_tuner≥1, archetype=超重武者
       - `「DD」调整＋调整以外的怪兽1只以上`（P28新增·字段前缀）→ tuner=1（需DD调整）, non_tuner≥1
       - `地属性调整＋调整以外的地属性怪兽1只以上`（P28新增·属性前缀）→ tuner=1（需地属性调整）, non_tuner≥1, attribute=地
       - `同调怪兽调整＋调整以外的同调怪兽1只以上`（P28新增·怪兽类型前缀）→ tuner=1（需同调怪兽调整）, non_tuner≥1, 两段均为同调怪兽(阶跃要求)
       - `龙族调整＋调整以外的鸟兽族怪兽1只以上`（P28新增·种族+种族）→ tuner=1（龙族）, non_tuner≥1（鸟兽族）
       - `「共鸣者」调整＋调整以外的怪兽1只以上`（P28新增·字段卡名指定）→ tuner=1（需共鸣者字段调整）, non_tuner≥1
       - `鱼族调整＋调整以外的怪兽1只以上`（P28新增·种族前缀简短）→ tuner=1（鱼族）, non_tuner≥1
       - `包含调整的怪兽2只以上` → min=2, at_least_one_must_match=ABILITY("TUNER")
       - `调整＋调整以外的怪兽1只`（无"以上"）→ tuner=1, non_tuner=1（精确1只，无弹性）
     - **requires_extra_deck_monster 对 specificity 的影响**：当素材要求"同调怪兽"等额外卡组怪兽时，形成**阶跃式**素材要求——玩家必须先做一次额外卡组召唤才能凑齐素材。specificity 额外 ×0.50（阶跃惩罚），即从常规约束 specificity 砍半
     - **MaterialRequirement 新增字段**：`requires_extra_deck_monster: bool`（默认 False），`required_monster_card_type: Enum | None`（取值 SYNCHRO/FUSION/XYZ/LINK/PENDULUM/RITUAL），`requires_non_tuner: bool`（默认 False）。详见 §4.1.2
     - 此剥离优先于效果编号匹配（与超量素材行、融合素材行、链接怪兽素材行同级）
     - 剥离后将同调素材约束正确填充到 MaterialRequirement，防止素材行被误当作无编号效果的 condition/cost/effect 进行原子提取。P28扩展后覆盖率从 55~65% 提升至 95%+

5. **效果内部分段（"那之后"系列语义提取）**：
   **5a. "那之后，可以"——混合必发/选发语义**：
   - 若效果文本包含"那之后，可以" → 该 Effect 被拆分为两个逻辑段
   - 前段（"那之后"之前）：若不含"可以" → is_mandatory = True（必发）
   - 后段（"那之后，可以"之后）：is_mandatory = False（选发）
   - 两段各自的 atom 生成时，分别赋予对应的 is_mandatory 值
   - 此规则也适用于"那之后，...可以..."等变体（"可以"在后半段的任意位置）
   - 示例："那次战斗发生的对自己的战斗伤害变成0。那之后，可以把自己墓地存在的1只守备力1500以下的战士族调整加入手卡。"
     → 前段 atoms（LP_DAMAGE_NEGATE）→ is_mandatory = True
     → 后段 atoms（RECOVER）→ is_mandatory = False
   **5b. "那之后，"（无"可以"）——全必发语义（新增·P19修复）**：
   - 若效果文本包含"那之后，"但其后**不包含**"可以"关键词 → 前后两段均为必发（is_mandatory = True）
   - 正则判定：先检查是否存在"那之后，"，然后检查其后（直到下一个"。"或文本末尾）是否含"可以"
   - 若不含"可以" → 整个 Effect 保持 is_mandatory = True，但 atomic-level 的两段分别标记 is_mandatory = True
   - 若含"可以" → 回退到 5a 的混合语义处理
   - 示例："那5张卡加入卡组洗切。那之后，自己从卡组抽1张。"（无"可以"）
     → 前段 atoms（RECOVER_TO_DECK）→ is_mandatory = True
     → 后段 atoms（DRAW_PURE）→ is_mandatory = True
   **5c. 时序依赖（"那之后"的 AND 约束）**：
   - "那之后"表达的是**时序先后关系**：前段必须先成功结算，后段才能执行
   - 在 ICP 计分中，后段原子的价值 ×0.85（时序依赖折扣，反映"前段被无效则后段完全不发"的风险）
   - 前段原子的价值不受影响（前段是独立的，不依赖后段）
   - 此折扣仅适用于通过"那之后"连接的前后段效果，不适用于独立编号效果（如"①...②..."之间的独立触发）

   **5c-2. 隐式时序依赖检测（新增·P21修复）**：
   - 部分效果没有显式"那之后"标记，但后段原子**隐式依赖前段原子成功结算**。典型模式：
     - `REMOVAL(DESTROY/BANISH/BOUNCE/SEND_TO_GY) → LP_DAMAGE_EQUAL_TO_ATK`：伤害=被去除怪兽的ATK，若去除被无效则无"那只怪兽"可参照 → 后段 ×0.85
     - `DESTROY → LP_DAMAGE（固定值，但文本写"给与对方...伤害"紧接破坏之后）`：若破坏被无效，后续伤害可能不适用（取决于OCG裁定，保守处理 ×0.85）
     - `BOUNCE → LP_DAMAGE_EQUAL_TO_ATK`：弹回手卡后参照ATK→被弹回的怪兽已不在场上，伤害必然以弹回前状态结算，但弹回本身被无效则无对象
   - **检测规则**：在同一 Effect 的 atoms 列表中，若 atom[i].type ∈ REMOVAL 且 atom[i+1].type ∈ {LP_DAMAGE, LP_DAMAGE_EQUAL_TO_ATK} 且原子来自同一句子（以"。"或"再"分割），且后段文本含对前段目标的指代（"那只怪兽"/"那些卡"/"那张卡"）→ 后段 atom.sequential_dependency_discount = 0.85
   - **与显式"那之后"的关系**："那之后"检测优先。若已通过"那之后"匹配，则不再重复应用隐式检测（避免双重折扣）
   - **示例**："选对方场上1只怪兽破坏，给与对方那只怪兽的原本攻击力数值的伤害"
     - atom[0]: DESTROY → sequential_dependency_discount = 1.0
     - atom[1]: LP_DAMAGE_EQUAL_TO_ATK → 文本含"那只怪兽"指代前段目标 → sequential_dependency_discount = 0.85
   - 此折扣与 conditional_enhancement 的 P(素材条件满足) 是**乘数叠加关系**：
     - enhanced_atom 最终价值 = base_value × P(素材条件满足) × 0.85（若适用隐式依赖）

   **5d. "再"的语义消歧（ISSUE-1修复·P22扩展）**：
   - 游戏王文本中"再"有三种截然不同的语义，必须区分：
     - **时序依赖（"那之后，再"）**：前段必须成功→后段才能执行。等同 §2.6 5c 的"那之后"处理，后段 atoms ×0.85。
       - 中文模式：`那之后，再` / `那之后，可以再`
     - **素材条件附加（"用X为素材的场合，再"）**："再"引导的后段是前段满足某一素材条件时的**额外并行效果**，与前段无时序依赖。后段 atoms 不应受 ×0.85 折扣。
       - 中文模式：`用(.*?)为素材(作融合召唤)?的场合，再(.*?)`
     - **发动时状态条件附加（"[状态条件]的场合，再"，P22新增）**："再"引导的后段是效果发动时满足某一**场上状态条件**（如"互相连接状态"、"场上有X属性怪兽"等）时的追加效果。与前段无时序依赖——条件判断在发动时刻（而非结算后），与"素材条件"属于不同的条件维度。后段 atoms 不应受 ×0.85 折扣。
       - 中文模式：`这个效果的发动时(.*?)的场合，再(.*?)` / `(这张卡|自己).*?(场合|存在的场合)，再(.*?)`
   - **消歧检测规则**：
     1. 先检查"再"之前的文本是否含"用...为素材" / "用...作"等素材条件模式
     2. 若含素材条件 → "再" = 素材条件附加（GAP-2建模），不适用 ×0.85 时序折扣
     3. 若不含素材条件，但含"这个效果的发动时"+"场合"等发动时状态条件模式 → "再" = 发动时状态条件附加（P22新增），不适用 ×0.85 时序折扣
     4. 若不含素材条件，但前文含"那之后" → "再" = 时序依赖加强，后段 atoms ×0.85
     5. 若都不含 → 默认"再" = 追加效果（类似独立的"此外"语义），不适用折扣
   - **"再"后接"可以"的 is_mandatory 处理（P22新增）**：
     - "再"后面的文本若含"可以"（如"再让自己可以抽1张"）→ 后段原子 is_mandatory = False（选发）
     - 若"再"后面不含"可以" → 后段原子 is_mandatory 继承父 Effect 的 is_mandatory
   - **示例1**："给与对方为场上的卡数量×200伤害。这张卡用灵摆怪兽为素材作融合召唤的场合，再选对方场上1只怪兽破坏..."
     - "再"前文含"用灵摆怪兽为素材" → 素材条件附加语义
     - 前段 LP_DAMAGE 与后段 DESTROY 是并行独立效果
   - **示例2（Knightmare Phoenix）**："这张卡连接召唤的场合，...那张卡破坏。这个效果的发动时这张卡是互相连接状态的场合，再让自己可以抽1张。"
     - "再"前文含"这个效果的发动时"+"互相连接状态的场合" → 发动时状态条件附加（规则3）
     - 后段 DRAW 不依赖前段 DESTROY 是否成功——只要发动时判定"互相连接状态"满足即可
     - 后段"再"+"可以" → is_mandatory = False（选发）

6. **素材条件增强（ConditionalEnhancement）解析（GAP-2修复·新增）**：
   当 Effect 的 effect_text 包含"用X为素材作融合召唤的场合，再Y"或"用X为素材（作XX召唤）的场合，Y"的素材条件附加模式时，解析为 ConditionalEnhancement 结构：

   ```
   ConditionalEnhancement {
       material_condition: ScopeCondition  # 触发增强效果的素材条件（如含"灵摆怪兽"）
       enhanced_atoms: List[AtomEffect]     # 满足素材条件时才生效的额外原子效果列表
       base_atoms: List[AtomEffect]         # 总是生效的基础原子效果列表（无条件）
   }
   ```

   **解析步骤**：
   a. 检测 effect_text 是否匹配素材条件增强模式：`用(.*?)为素材(作(融合|同调|链接|超量|仪式)召唤)?的场合，再?(.*)`
   b. 提取 material_condition：从"用...为素材"中提取素材的约束条件
      - 含"灵摆怪兽" → ScopeCondition(MONSTER_CARD_TYPE, "PENDULUM")
      - 含字段名「XX」→ ScopeCondition(ARCHETYPE, "XX")
      - 含属性名 → ScopeCondition(ATTRIBUTE, "XX")
      - 含种族名 → ScopeCondition(RACE, "XX")
      - 含等级/ATK范围 → 对应 ScopeCondition
   c. 分割效果文本："再"之前的主体效果 → base_atoms，"再"之后的增强效果 → enhanced_atoms
   d. base_atoms 的 atoms 总是生效，不受条件约束
   e. enhanced_atoms 的 atoms 仅在素材条件满足时生效

   **ICP 聚合时的处理**：
   ```
   if effect.conditional_enhancement is not None:
       base_icp = Σ(base_atoms 的标准 ICP)
       enhanced_icp = Σ(enhanced_atoms 的标准 ICP)
       # P(素材条件满足) 的默认估计值
       if D 可用:
           P_material = D 中满足 material_condition 的怪兽密度
       else:
           P_material = 0.30  # 默认保守估计

   **发动时状态条件概率 P(co-linked) 的默认估算模型（P22新增）**：
   当效果包含发动时状态条件附加（如"互相连接状态"），需估算该状态在发动时刻成立的概率：
   
   ```
   # 常见发动时状态条件的 P(state) 默认值
   if condition_text 含 "互相连接状态":
       # 互相连接状态 = 该链接怪兽与另一只链接怪兽的箭头互相指向
       # 需要场上至少有2只链接怪兽且它们的箭头双向对齐
       link_count_in_D = D 中链接怪兽数量
       if link_count_in_D >= 5:
           P_co_linked = 0.55  # 链接密度高，互相连接概率提高
       elif link_count_in_D >= 3:
           P_co_linked = 0.40  # 中等链接密度
       elif link_count_in_D >= 1:
           P_co_linked = 0.25  # 低链接密度，难以凑齐2只链接怪兽
       else:
           P_co_linked = 0.15  # D中无其他链接怪兽，几乎不可能互相连接
       P_state = P_co_linked
   elif condition_text 含 "额外连接状态":
       P_state = 0.10  # 额外连接状态极罕见（需3只以上链接怪兽的特定排列）
   elif condition_text 含 "场上有.*属性怪兽存在的场合":
       # 属性条件：估算 D 中该属性怪兽的密度
       arch_density = count_attribute_in_D(D, 属性) / len(D)
       P_state = 0.30 + 0.40 × min(arch_density, 1.0)  # 范围 0.30~0.70
   else:
       P_state = 0.35  # 通用默认值
   
   if effect.conditional_enhancement is not None and has_activation_state_condition:
       enhanced_icp = Σ(enhanced_atoms 的标准 ICP)
       effect_icp = base_icp + enhanced_icp × P_state
   ```
   
   此模型与素材条件的 P(素材条件满足) 是独立的：若一个效果同时有素材条件和发动时状态条件，两者概率相乘。
       effect_icp = base_icp + enhanced_icp × P_material
   else:
       effect_icp = standard ICP for effect.atoms
   ```

   **与 ConditionalAtomGroup（●分支）的区别**：
   - ConditionalAtomGroup：运行时变量（如破坏数量）决定触发哪个分支
   - ConditionalEnhancement：素材条件决定是否启用增强效果，增强效果与基础效果是累加关系（非互斥）

7. **● 子项目条件分支解析（P20修复·新增）**：
   当 Effect 的 effect_text 包含 ● 子弹符号（如"●1张以上：给与对方500伤害。●2张以上：可以从卡组把1只灵摆怪兽加入手卡。●3张以上：可以选场上1张卡除外。●4张：可以从卡组把1张「摇晃的目光」加入手卡。"），解析为 ConditionalAtomGroup 列表：

   **解析步骤**：
   a. 检测 effect_text 是否包含 ● 符号（U+25CF）或等效的 ASCII '*'/'·' 替代
   b. 正则分割：`●(\d+)张以上[：:](.+?)(?=●|$)` 或 `●(\d+)张[：:](.+?)(?=●|$)`
   c. 每个 ● 子项的阈值数字提取：
      - "●1张以上" → threshold=1
      - "●2张以上" → threshold=2
      - "●3张以上" → threshold=3
      - "●4张" → threshold=4（当省略"以上"时，等同"●4张以上"，因为该条件仅在≥4时可达）
   d. 每个 ● 子项的效果描述独立进行原子效果提取（同完整 Effect 的提取规则）
   e. 可选性标记：若描述含"可以"→ has_optional=True，否则 False
   f. 阈值来源推断：
      - 检查前段文本（"那之后"之前）是否含"破坏"→ threshold_source=PRECEDING_DESTROY_COUNT
      - 含"特殊召唤"→ threshold_source=PRECEDING_SPECIAL_SUMMON_COUNT
      - 含"送去墓地"→ threshold_source=PRECEDING_SENT_TO_GY_COUNT
      - 默认 → PRECEDING_COUNT
   g. 将解析结果存入 Effect.conditional_groups
   h. Effect.atoms 此时为空（所有原子效果移至 conditional_groups 中）

   **ICP 聚合时的处理**：
   ```
   if effect.conditional_groups is not None:
       # 多阈值条件分支模式
       for each group in effect.conditional_groups:
           group_icp = calculate standard ICP for group.atoms
           prob = P(threshold >= group.threshold)  # 基于前段期望产出量
           conditional_icp += group_icp × prob
       effect_icp = conditional_icp
   else:
       effect_icp = standard ICP for effect.atoms  # 传统全加模式
   ```

   **前段期望产出量估算**：
   - 当 threshold_source=PRECEDING_DESTROY_COUNT 时，期望破坏数量 = 估算的目标区域卡数中位数
     - 目标区域为"双方灵摆区域"→ 期望 2 张（双方各1张）
     - 目标区域为"对方场上全部怪兽"→ 期望 2~3 只
     - 目标区域含"自己场上"额外 + 己方期望数量
   - P(≥k) = max(0, min(1, (期望数量 - k + 1) / 期望数量))
   - 若期望=2: P(≥1)=1.0, P(≥2)=1.0, P(≥3)=0.5, P(≥4)=0.25
   - 若期望=3: P(≥1)=1.0, P(≥2)=1.0, P(≥3)=1.0, P(≥4)=0.667

   **示例（摇晃的目光）**：
   - 前段：破坏双方灵摆区域的卡全部 → 期望破坏数量=2
   - ●1张以上(LP_DAMAGE)：P(≥1)=1.0 → 0.15 × 1.0 = 0.15
   - ●2张以上(SEARCH_PENDULUM)：P(≥2)=1.0 → 1.55 × 1.0 = 1.55
   - ●3张以上(BANISH)：P(≥3)=0.5 → 2.5 × 0.5 = 1.25
   - ●4张(SEARCH_EXACT_NAME·自指)：P(≥4)=0.25 → 1.5 × 1.3(自指溢价) × 0.25 = 0.488
   - 条件分支ICP = 0.15 + 1.55 + 1.25 + 0.488 = 3.438
   - 对比旧版全加(6.65) → 修复后降低 48%，符合实际对局中不总达到4张的现实

9. **●bullet 子项 CHOOSE_ONE 解析（P45新增·GAP-1修复）**：
   当效果文本包含 ● 子项符号且 Effect 的 frequency_restriction 为 CHOOSE_ONE_PER_TURN 时（非条件分支模式，即●前无"的场合"等条件词），每个 ● 子项被视为一个独立的**子Effect**，关系为`CHOOSE_ONE`（多选一，取max而非求和）。

   **解析步骤**：
   a. 检测 Effect 的 frequency_restriction 是否为 CHOOSE_ONE_PER_TURN 或文本含CHOOSE_ONE声明关键词。关键词检测正则（P46扩展·GAP-2修复）：`从以下效果(?:选择|选)(\d+)个(?:发动|适用)`——覆盖以下文本变体：
      - `从以下效果选择1个发动`（标准格式）
      - `从以下效果选1个适用`（P46新增·如巳剑劝请"选1个适用"）
      - `从以下效果选择1个适用`（第12期文本风格）
      - `从以下效果中选1个适用`（含"中"插入语）
      > 此前仅匹配"选择...发动"导致"选...适用"变体被完全漏判。若CHOOSE_ONE_PER_TURN频率限制未被匹配（如卡无"1回合1次"前缀），通过此文本关键词检测兜底
   b. 按 ● 符号分割为子段（兼容 `●` 和 `*` 等表示形式）
   c. 每段独立提取 cost_text（"才能发动"前的部分）和 effect_text
   d. 每段独立进行原子效果提取（§3.1）和费用原子提取（§3.2.2）
   e. 各子项的 is_targeting / is_mandatory / scope 等标志位**独立**附着（§3.3 DIV-3修复）
   f. 标记子项关系为 CHOOSE_ONE，在 ICP 聚合中取 max(各子项ICP) 而非求和（防止double-counting）

   **与条件分支●子项（规则7）的关键区别**：
   | 维度 | 条件分支●（规则7） | CHOOSE_ONE●（P45新增·规则9） |
   |------|-------------------|---------------------------|
   | 关系 | 累加（各阈值均可能触发） | 多选一（每次发动选1个执行） |
   | ICP聚合 | Σ(group_icp × P(threshold_met)) | max(各子项ICP) |
   | 判定关键词 | "●N张以上：" | "从以下效果(选择|选)N个(发动|适用)"（P46扩展） |
   | 示例 | 摇晃的目光 | 巳剑之勾玉、三战之才 |

   **CHOOSE_ONE子项的ICP聚合**：
   ```
   # 对巳剑之勾玉：
   # bullet1 ICP = DESTROY(2.0) × quality × timing × freq - COST_TRIBUTE(-2.0→软费用修正后-1.0)
   # bullet2 ICP = RITUAL_SUMMON(1.8) × quality × timing × freq - COST_TRIBUTE_VARIABLE(-4.0)
   # 最终Effect ICP = max(bullet1_ICP, bullet2_ICP) + flexibility_bonus(见§3.3)
   # 若误用求和 → bullet1+bulllet2 = 严重高估
   ```

10. **"那之后，可以"可选后续拆分（P45扩展·GAP-11修复）**：
   当效果文本含"那之后，可以"时，后段是**可选后续**（非必发）。ICP计分时后段原子的价值 ×0.5（可选性折扣——玩家在50%场景中会选择执行此后续）。同时，若后段文本含"可以" → is_mandatory=False（选发）。
    正则：`那之后，可以(.+?)(?:。|$)` → 拆分前段（is_mandatory=继承原值）和后段（is_mandatory=False, value×0.5）。

11. **cost/effect 边界无"才能发动"歧义处理（P45新增·GAP-18修复）**：
   当效果文本省略"才能发动"时（如某些必发效果或不标准格式），cost/effect 边界模糊。处理规则：
   - 若文本含"丢弃N张手卡，那之后..."且无"才能发动" → "丢弃"是effect的一部分，不计为cost
   - 若文本含"丢弃N张手卡才能发动" → "丢弃"是cost，计入COST_DISCARD
   - 判定流程：先检测"才能发动"定位cost/effect边界 → 若无"才能发动" → 整段视为effect；若有"丢弃"+"那之后/再"+"可以"→检测"可以"前的"才能发动"→若无→整段effect

12. **可选替代激活费用（OptionalAlternativeActivationCost）解析（P46新增·GAP-6修复）**：
   当效果文本含"这张卡也能{把自己的...}{解放|送去墓地|除外}来发动"时，该卡存在**两种发动模式**：(A) 免费发动（baseline效果）；(B) 支付追加cost发动（enhanced效果）。框架需分别计算两条路径的ICP，最终取max。

   **解析步骤**：
   a. 预处理阶段：在效果分段前检测文本是否含 `这张卡也能.{0,30}(?:解放|送去墓地|除外)来发动` 或 `也能通过.{0,20}来发动`
   b. 若匹配 → 提取为 `OptionalAlternativeActivationCost` 结构体：
      - cost_text: 追加cost的文本（如"把自己的手卡·场上1只爬虫类族怪兽解放"）
      - cost_atoms: 解析后的费用原子（如COST_TRIBUTE）
      - enhancement_effect_id: 解锁的增强效果编号（如①）
      - enhancement_type: CHOOSE_ONE_UPGRADE / EFFECT_BOOST / UNLOCK_ADDITIONAL_EFFECT
   c. baseline路径：按不支付追加cost的情况计算ICP（如①效果仅选1个bullet适用）
   d. enhanced路径：按支付cost后的增强效果计算ICP（如①效果选两方都适用）
   e. 最终ICP = max(baseline_icp, enhanced_icp - cost_penalty)（玩家会选择净收益更高的路径）
   f. 若enhanced路径净收益 > baseline → 增强路径为默认策略
   g. 在ISD中：此卡仍保持原有的ISD值（免费路径），增强路径需额外满足cost条件→cost_ease额外计分

   **示例（巳剑劝请）**：
   - 免费路径：①效果选1个bullet → ICP ≈ max(SEARCH=2.16, SS=0.44) + flex(0.4) = 2.56
   - 增强路径：支付COST_TRIBUTE(-2.0)，①效果选两方都适用 → ICP ≈ SEARCH(2.16) + SS(0.44) - 2.0 + flex(0.5) = 1.10
   - 最终 = max(2.56, 1.10) = 2.56（免费路径更优——正常发动已够用，增强路径是额外灵活性选项）

13. **条件性CHOOSE_ONE升级（ConditionalChoiceUpgrade）解析（P46新增·GAP-3修复）**：
   当效果文本含"把怪兽解放来把这张卡发动的场合，可以选两方适用"时，CHOOSE_ONE的选择数可在满足条件时升级（从"选1个"→"选两方"/"选全部"）。

   **解析步骤**：
   a. 检测CHOOSE_ONE效果文本中是否含升级条件：`(?:把.{0,20}(?:解放|送去墓地|除外)来|支付.{0,20}来).{0,20}(?:发动|把这张卡发动)的场合.{0,10}可以选(两方|双方|全部|\d+方)(?:适用|发动)`
   b. 提取 ConditionalChoiceUpgrade 结构体：
      - condition: 升级条件（如"把怪兽解放来把这张卡发动"）
      - condition_cost: 条件对应的cost（如COST_TRIBUTE）
      - upgraded_count: 升级后的可选数量（如2="选两方"）
      - baseline_count: 基础可选数量（如1="选1个"）
   c. 升级条件作为CHOOSE_ONE的附加维度，不改变CHOOSE_ONE的基本解析——baseline仍为max(各bullet ICP)
   d. 增强路径中：各bullet无需取max，可直接求和（全部可选），减去condition_cost
   e. 增强路径 ICP = Σ(各bullet ICP) - condition_cost + enhanced_flexibility_bonus(+0.5而非+0.4)

   > **与OptionalAlternativeActivationCost的关系**：ConditionalChoiceUpgrade是OptionalAlternativeActivationCost的子类型。当检测到CHOOSE_ONE + 可选cost + 升级条件时，两种结构同时创建并在ICP聚合中协调。

14. **"这个卡名的卡在1回合只能发动1张"自指格式剥离补充（P46新增·GAP-1修复）**：
   此规则是对规则4的补充：在效果分段前，除剥离标牌格式外，也要剥离自指格式。
   - 剥离正则（统一合并）：`(?:这个卡名的卡|这张卡名的卡|「[^」]+」)在1回合只能发动1张`
   - 格式B（自指）判定：若文本不含「」括号 → 频率限制标记为 `HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF`
   - 所有处理规则（frequency_multiplier=1.0、与ONE_TIME_USE取min聚合）与标牌格式完全相同
   - 剥离后的effect_text不再包含此句，参与后续效果分段

8. **条件性效果获得（ConditionalEffectGrant）解析（P35新增·GAP-CRITICAL修复）**：
   当效果文本包含"这张卡有「XX」在作为超量素材的场合，得到以下效果"或类似模式时，该效果并非无条件存在——必须先满足素材条件（特定卡名作为素材持续附着在此卡下），效果才被"解锁"。解析为 ConditionalEffectGrant 结构：

   **解析步骤**：
   a. 检测 effect_text 是否匹配素材条件解锁模式：`这张卡有「([^」]+)」在作为超量素材的场合，得到以下效果[。．.](.*)`
   b. 日文模式：`このカードが「([^」]+)」を(?:Ｘ|エクシーズ)素材としている場合、以下の効果を得る[。](.*)`
   c. 英文模式：`If this card has "([^"]+)" as (?:Xyz )?material, it gains the following effect\. (.*)`
   d. 提取 material_condition：(1) card_name=捕获的卡名；(2) location=ATTACHED_AS_XYZ_MATERIAL；(3) is_continuous_check=True（素材必须持续附着，素材离场则效果丢失）
   e. 将"得到以下效果"之后的文本拆分为独立Effect（该Effect的id独立编号），其 conditional_effect_grant 设置为提取的 ConditionalEffectGrant
   f. 若后续文本含 ● 子项目符号 → 按 §2.6 规则7 进一步解析为 ConditionalAtomGroup（两种条件结构可嵌套：外层=ConditionalEffectGrant控制效果是否可用，内层=ConditionalAtomGroup控制运行时阈值分支）

   **P(素材条件满足) 的默认估计值**：
   ```
   if D 可用:
       # 检查D中是否有手段将该指定素材卡用作超量召唤的素材
       material_card_in_D = D中存在该卡名的卡
       if material_card_in_D:
           # 该指定素材卡在D中 → 可用作素材的概率取决于它是否适合作为此XYZ怪兽的素材
           # 素材等级匹配（如指定素材卡等级是否等于此XYZ怪兽的rank所需等级）
           P_material = 0.50  # 默认中等概率（卡在D中，但需要场上同时有它+凑齐其他同等级素材）
           if D中该指定素材卡有自身特召能力:
               P_material = 0.65  # 自身特召能力降低了凑素材的门槛
       else:
           P_material = 0.05  # 极低概率（D中没有该指定素材卡，除非通过"卡名当作XX使用"等替代手段）
   else:
       P_material = 0.30  # 默认保守估计（全卡池中指定卡名用于素材的概率）
   ```

   **ICP 聚合时的处理**：
   ```
   if effect.conditional_effect_grant is not None:
       # 该Effect是"条件性解锁"的——仅在素材条件满足时才可获得
       raw_icp = calculate standard ICP for effect.atoms
       # timing_window_multiplier 叠加 P(素材条件满足) 折扣
       # 不与自身已有的 timing_window 冲突——这是外层条件的额外概率因子
       effect_icp = raw_icp × P_material_satisfied
   else:
       effect_icp = standard ICP for effect.atoms
   ```

   **与 ConditionalEnhancement 的区别**：
   - ConditionalEnhancement（§2.6 规则6）：召唤时一次性判定素材条件，满足则"再"获得额外增强（增强是附加在基础效果之上的并行效果，素材离场后增强不丢失）
   - ConditionalEffectGrant（§2.6 规则8）：素材条件是持续性的前提（素材必须在卡下面持续附着），满足时"解锁"一个完全独立的Effect（素材离场后效果丢失，该Effect整体不可用）
   - 关键区别：(1) 持续性——Enhancement是一次性判定，Grant是持续检查；(2) 效果归属——Enhancement的增强原子是额外append到基础Effect的，Grant解锁的是整个独立Effect

   **常见变体及覆盖范围**：
   | 文本模式 | 卡类型 | 说明 |
   |---------|--------|------|
   | "这张卡有「XX」在作为超量素材的场合，得到以下效果" | XYZ怪兽 | 标准XYZ素材条件解锁（最常见，如No.39 希望皇 霍普系列） |
   | "这张卡有「XX」在作为超量素材的场合，●..." | XYZ怪兽 | 带有●子弹符号的条件解锁效果（含嵌套ConditionalAtomGroup） |
   | "持有「XX」作为超量素材的这张卡得到以下效果" | XYZ怪兽 | 被动语态变体（效果归属同标准模式） |
   | "这张卡有「XX」在作为融合素材的场合" | 融合怪兽 | 融合素材条件解锁（较罕见，因融合素材通常离场后不保留） |

**is_mandatory 对 ICP 的影响**：
- is_mandatory = True → 效果必然发动，触发概率 = 1.0，不受 timing_word 惩罚
- is_mandatory = False → 效果可选发动，触发概率 = 0.9（默认玩家会在有利时发动），受 timing_word 惩罚（WHEN × 0.85）
- 在 TI 匹配（§5.2）中，is_mandatory = True 的原子触发概率 = 1.0；False 的原子 = 0.8

**P52-FIX-9·旧卡文本is_mandatory判定修正**：对于通过LegacyFallbackParser（见下方）解析的旧卡文本IGNITION效果，默认`is_mandatory=False`（可选发动）。规则依据：OCG起动效果本质上是玩家选择是否发动的——旧卡文本使用陈述句（"给与对方500分伤害"而非"可以给与"）是措辞惯例，不代表该效果必发。仅当触发条件为ON_*（被动触发事件）且文本无"可以"时默认`is_mandatory=True`。判定流程：(1) 若文本含"可以"→is_mandatory=False；(2) 若文本不含"可以"且trigger_condition∈{IGNITION, CONDITIONAL_IGNITION_*}→is_mandatory=False（P52修正）；(3) 若文本不含"可以"且trigger_condition∈{ON_*}→is_mandatory=True（被动触发无"可以"关键词=必发）。此修正消除旧卡~2%的mandatory_mult高估

#### 2.6.1 效果文本照应词指代链解析（Anaphoric Reference Resolution·P54新增·ARCH-3）

> **设计目的**：部分效果文本使用"那些怪兽"、"那只怪兽"、"那些卡"等照应词（anaphora）回指条件子句或前文中描述的实体。若scope提取器不能解析此类照应指代，会导致效果目标丢失——如管弦乐琴机械乐团效果②的"那些怪兽攻击力·守备力变成0，效果无效化"中的"那些怪兽"无法被解析为"对方场上连接状态的表侧表示怪兽"，导致ATK_BECOME/DEF_BECOME/NEGATE_EFFECT原子的scope条件丢失。

**照应词类型表**：

| 照应词 | 指代范围 | 示例 | 解析方法 |
|--------|---------|------|---------|
| "那些怪兽" | 条件子句中最近一次提到的怪兽集合 | 管弦乐琴:"对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0" | 回溯condition_text，提取最近可数怪兽实体→替换照应词 |
| "那只怪兽" | 条件子句中最近一次提到的单只怪兽 | "对方召唤怪兽时，那只怪兽破坏" | 同上，单数版本 |
| "那些卡" | 条件子句中最近一次提到的卡集合 | "对方把卡盖放时，那些卡破坏" | 回溯condition_text，提取最近可数卡实体 |
| "那个怪兽" | 条件子句中最近一次提到的单只怪兽（日式措辞） | "对方场上有怪兽召唤时，那个怪兽破坏" | 同"那只怪兽" |
| "那之后" | 前一个效果结算完成后的时序连接词 | 非照应词——这是时序连接词，不需要scope解析 | N/A（已在§2.6效果分段中处理） |

**解析算法**：

```python
def resolve_anaphoric_references(effect_text, condition_text):
    """
    解析效果文本中的照应词指代链。

    算法：
    1. 扫描effect_text中的照应词
    2. 回溯condition_text（或effect_text前半段）找最近的可数实体描述
    3. 将照应词替换为原实体的scope条件
    """
    # 照应词正则（按优先级）
    anaphora_patterns = [
        (r'那些怪兽', 'MONSTER_PLURAL'),
        (r'那只怪兽', 'MONSTER_SINGULAR'),
        (r'那个怪兽', 'MONSTER_SINGULAR'),
        (r'那些卡', 'CARD_PLURAL'),
        (r'那张卡', 'CARD_SINGULAR'),
        (r'那个效果', 'EFFECT_SINGULAR'),  # "那个效果无效" → 指代前文提到的卡的效果
    ]

    for pattern, anaphora_type in anaphora_patterns:
        match = re.search(pattern, effect_text)
        if match:
            # 1. 确定回溯搜索域
            search_domain = condition_text + ' ' + effect_text[:match.start()]

            # 2. 在搜索域中找最近的可数实体描述
            antecedent = find_nearest_entity_description(search_domain, anaphora_type)

            if antecedent:
                # 3. 构建scope条件
                scope_conditions = build_scope_from_description(antecedent)
                # 示例："对方场上连接状态的表侧表示怪兽"
                # → [CONTROL:OPPONENT, LOCATION:FIELD, LINK_STATE:LINKED, BATTLE_POSITION:FACEUP, CARD_TYPE:MONSTER]

                # 4. 替换——将照应词替换为空字符串，scope条件设为原子目标的scope
                return {
                    'resolved_scope': scope_conditions,
                    'apply_to_atoms_after_position': match.start(),
                    # 照应词后的所有原子都受此scope约束
                }

    return None  # 无照应词


def find_nearest_entity_description(text, anaphora_type):
    """
    在文本中找最近的可数实体描述。

    可数实体描述的特征：
    - "[条件]的[类型]怪兽" (如"连接状态的表侧表示怪兽")
    - "[数量]只[类型]怪兽"
    - "[scope]的[类型]卡"
    """
    # 从右向左扫描（取最近的）
    if anaphora_type in ('MONSTER_PLURAL', 'MONSTER_SINGULAR'):
        # 怪兽实体模式："[修饰词]+怪兽"
        entity_pattern = r'((?:.{0,30}?的)?(?:.{0,20}?)(?:怪兽))'
    elif anaphora_type in ('CARD_PLURAL', 'CARD_SINGULAR'):
        entity_pattern = r'((?:.{0,30}?的)?(?:.{0,20}?)(?:卡))'
    else:
        return None

    matches = list(re.finditer(entity_pattern, text))
    if matches:
        # 返回最后一个（最近的）匹配
        last_match = matches[-1]
        return last_match.group(1)
    return None


def build_scope_from_description(description):
    """
    从实体描述文本构建ScopeCondition列表。

    示例：
    "对方场上连接状态的表侧表示怪兽" →
      [ScopeCondition(CONTROL, OPPONENT),
       ScopeCondition(LOCATION, FIELD),
       ScopeCondition(LINK_STATE, LINKED),
       ScopeCondition(BATTLE_POSITION, FACEUP),
       ScopeCondition(CARD_TYPE, MONSTER)]
    """
    scopes = []

    if '对方' in description:
        scopes.append(ScopeCondition(CONTROL, OPPONENT))
    elif '自己' in description:
        scopes.append(ScopeCondition(CONTROL, OWN))

    if '场上' in description:
        scopes.append(ScopeCondition(LOCATION, FIELD))
    elif '墓地' in description:
        scopes.append(ScopeCondition(LOCATION, GY))

    if '连接状态' in description:
        scopes.append(ScopeCondition(LINK_STATE, LINKED))

    if '表侧表示' in description:
        scopes.append(ScopeCondition(BATTLE_POSITION, FACEUP))
    elif '里侧表示' in description:
        scopes.append(ScopeCondition(BATTLE_POSITION, FACEDOWN))

    if '怪兽' in description:
        scopes.append(ScopeCondition(CARD_TYPE, MONSTER))
    elif '魔法' in description:
        scopes.append(ScopeCondition(CARD_TYPE, SPELL))
    elif '陷阱' in description:
        scopes.append(ScopeCondition(CARD_TYPE, TRAP))

    return scopes
```

**管弦乐琴机械乐团实例**：

```
condition_text: "对方场上有连接状态的表侧表示怪兽存在的场合"
effect_text: "那些怪兽攻击力·守备力变成0，效果无效化"

解析步骤：
1. 检测照应词"那些怪兽"→ anaphora_type=MONSTER_PLURAL
2. 回溯condition_text找"连接状态的表侧表示怪兽"→ antecedent
3. 构建scope: [CONTROL:OPPONENT, LOCATION:FIELD, LINK_STATE:LINKED, BATTLE_POSITION:FACEUP, CARD_TYPE:MONSTER]
4. 将scope应用到ATK_BECOME(0), DEF_BECOME(0), NEGATE_EFFECT三个原子
5. 结果：这三个原子的目标正确解析为"对方场上连接状态的表侧表示怪兽"
```

**注意事项**：
- 照应词不覆盖cost_text中的实体——cost中的"把自己场上1只怪兽解放"的"怪兽"是cost目标，不通过照应词索引
- 同一效果中可出现多次照应词（如"那之后，那些怪兽..."→按时间顺序依次解析前一个照应词的替换可能改变第二个照应词的搜索域）
- 若搜索域中找不到可数实体→记录warning，照应词无法解析→该原子的scope为GENERIC_ALL（最宽的默认scope）

**P55-FIX-2·照应词指代解析"逐次消费"（Consumption）语义显式化**：

> **设计目的**：P54-ARCH-3的resolve_anaphoric_reference()在逻辑上能处理管弦乐琴中"同一照应词'那些怪兽'先后指向不同实体"的边缘情况，但依赖于一个未显式声明的假设——照应词解析应该是**按出现顺序逐次消费**候选实体。若此"消费"语义缺失，第二个"那些怪兽"可能错误地再次匹配到第一个antecedent。此修复显式建模consumed_entities追踪列表，消除边界错误风险。

**逐次消费规则**：

```python
def resolve_anaphoric_references_consuming(effect_text, condition_text, cost_text):
    """
    P55-FIX-2升级版解析算法：显式追踪已消费的antecedent实体。
    """
    # 初始化已消费实体列表
    consumed_entities = []  # List[{source, offset, entity_text, entity_scopes}]
    
    # 按照应词在effect_text中出现的先后顺序逐一解析
    anaphora_occurrences = find_all_anaphora_in_order(effect_text)
    # 示例：[(anaphora="那些怪兽", position=15), (anaphora="那些怪兽", position=68)]
    
    for each anaphora in anaphora_occurrences:
        # === 搜索优先级（P55-FIX-2显式定义）===
        # 优先级1：当前effect_text中照应词位置之前的部分（前向搜索）
        # 优先级2：condition_text中从末尾向前搜索
        # 优先级3：cost_text中从末尾向前搜索
        # 三个字段的搜索均受consumed_entities约束——跳过已消费实体
        
        antecedent = None
        
        # 优先级1：effect_text中前向搜索
        text_before_anaphora = effect_text[:anaphora.position]
        candidate = find_recent_countable_entity(text_before_anaphora, exclude=consumed_entities)
        if candidate:
            antecedent = candidate
        
        # 优先级2：condition_text中后向搜索
        if not antecedent and condition_text:
            candidate = find_recent_countable_entity(condition_text, search_from_end=True, exclude=consumed_entities)
            if candidate:
                antecedent = candidate
        
        # 优先级3：cost_text中后向搜索
        if not antecedent and cost_text:
            candidate = find_recent_countable_entity(cost_text, search_from_end=True, exclude=consumed_entities)
            if candidate:
                antecedent = candidate
        
        if antecedent:
            # 解析成功→标记为已消费
            consumed_entities.append({
                'source': antecedent.source_field,  # 'effect_text' | 'condition_text' | 'cost_text'
                'offset': antecedent.offset,
                'entity_text': antecedent.text,
                'entity_scopes': antecedent.scopes
            })
            # 替换照应词为原实体的scope条件
            replace_anaphora_with_scopes(anaphora, antecedent.scopes)
        else:
            # 无可用antecedent→warning→使用GENERIC_ALL
            log_warning(f"Unresolved anaphora '{anaphora.text}' at position {anaphora.position}")
            replace_anaphora_with_scopes(anaphora, DEFAULT_SCOPE_GENERIC_ALL)
    
    return consumed_entities

def find_recent_countable_entity(text, search_from_end=False, exclude=None):
    """
    从文本中搜索最近的可数实体描述，排除已消费实体。
    """
    # 可数实体描述模式：
    # - "[数量]只[scope]怪兽" (如"3只自己的机械族怪兽")
    # - "[数量]张[scope]卡" (如"1张对方场上的魔法卡")
    # - "[条件]的[类型]怪兽" (如"连接状态的表侧表示怪兽")
    
    pattern = r'(?:\d+只)?(?:.{0,30}?)(?:怪兽|卡)(?:之[中内])?'
    
    if search_from_end:
        # 从末尾反向搜索（condition_text和cost_text场景）
        matches = list(re.finditer(pattern, text))
        # 从后向前遍历，跳过已消费
        for m in reversed(matches):
            entity_info = {'text': m.group(), 'offset': m.start(), 'source_field': '...'}
            if not is_consumed(entity_info, exclude):
                return entity_info
    else:
        # 前向搜索（effect_text场景）
        matches = list(re.finditer(pattern, text))
        # 从后向前遍历（找"最近"的）
        for m in reversed(matches):
            entity_info = {'text': m.group(), 'offset': m.start(), 'source_field': '...'}
            if not is_consumed(entity_info, exclude):
                return entity_info
    
    return None

def is_consumed(entity_info, consumed_entities):
    """
    检查实体是否已被之前解析的照应词消费。
    """
    for consumed in (consumed_entities or []):
        # 同一source_field且offset匹配→已消费
        if (consumed['source'] == entity_info['source_field'] and
            abs(consumed['offset'] - entity_info['offset']) < 5):  # 5字符容差
            return True
    return False
```

**管弦乐琴逐次消费示例**：
```
condition_text: "对方场上有连接状态的表侧表示怪兽存在的场合"
cost_text: "以除外的3只自己的机械族怪兽为对象"
effect_text: "那些怪兽回到卡组。对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0，效果无效化"

anaphora_occurrences = [
    ("那些怪兽", position=0, in="那些怪兽回到卡组"),      # 第一个照应词
    ("那些怪兽", position=45, in="那些怪兽攻击力·守备力变成0")  # 第二个照应词
]

# 第1轮解析：第一个"那些怪兽"
# 优先级1 effect_text前向搜索→text_before=""(空)→无匹配
# 优先级2 condition_text→"连接状态的表侧表示怪兽"→not consumed→匹配！
# 但等等——这个condition_text描述的是对方怪兽，而cost_text描述的是己方"除外的3只..."
# 根据"最近的可数实体"规则——
# condition_text在文本顺序上出现在cost_text之后？
# 实际文本结构：条件子句(condition_text) → cost_text → effect_text
# 第一个"那些怪兽"出现在effect_text的最开头→
# 回溯：cost_text("以除外的3只自己的机械族怪兽为对象") ← 最近的可数实体
# → antecedent_1 = cost_text中的"除外的3只自己的机械族怪兽"
# → consumed_entities[0] = {source:'cost_text', offset: 3, entity:'3只自己的机械族怪兽'}

# 第2轮解析：第二个"那些怪兽"
# 优先级1 effect_text前向搜索→搜索"那些怪兽回到卡组"→无新实体
# 优先级2 condition_text→"连接状态的表侧表示怪兽"→not consumed！
# 因为consumed_entities[0]是cost_text中的实体，非condition_text中的实体
# → antecedent_2 = condition_text中的"连接状态的表侧表示怪兽"
# → consumed_entities[1] = {source:'condition_text', offset: 8, entity:'连接状态的表侧表示怪兽'}

# 最终结果：
# - 原子1（RETURN_TO_DECK）的scope: 除外的3只自己的机械族怪兽
# - 原子2-4（ATK_BECOME/DEF_BECOME/NEGATE）的scope: 对方场上连接状态的表侧表示怪兽
# ✓ 正确！
```

**与P54-ARCH-3原始算法的区别**：
- P54-ARCH-3：顺序回溯算法（"回溯condition_text/effect_text中最近的可数实体描述"）——逻辑上能处理同词多指，但缺少consumed_entities显式追踪
- P55-FIX-2：在P54-ARCH-3基础上新增consumed_entities显式追踪，并明确定义了三个字段的搜索优先级和已消费实体的状态管理。此修复同时澄清了I2（condition_text与effect_text的查找优先级）

---

## 2.6.2 条件性效果增强提取规则（ConditionalEffectAmplification Extraction·P55新增·ARCH-4·规则11）

> **设计目的**：在效果文本分段后，对每个Effect的effect_text做后处理检测，识别"无条件发动 + 条件性效果增强"模式并构建ConditionalEffectAmplification结构（见§2.3 P55-ARCH-2）。

**规则11：条件性效果增强提取**

**提取时机**：在效果文本分段（规则1~5）和CHOOSE_ONE/ConditionalAtomGroup/ConditionalEnhancement/ConditionalEffectGrant提取（规则6~10）之后——作为最后一道条件解析。

**提取优先级**（互斥检测顺序）：
1. 先检测●bullet子项 → 优先ConditionalAtomGroup（规则7）
2. 再检测"再"前缀 → 优先ConditionalEnhancement（规则6）
3. 再检测"得到以下效果" → 优先ConditionalEffectGrant（规则8）
4. 最后检测"对方场上/自己墓地有X存在的场合，那些Y"模式 → ConditionalEffectAmplification（规则11·本规则）

此优先级确保条件分支语义正确——同一条效果文本不会同时被多个条件结构解析。

**检测正则**：

```python
# 模式1（对方条件增强）
PATTERN_OPPONENT_AMPLIFICATION = re.compile(
    r'对方场上.{0,30}存在的场合[,，](?:那些怪兽|那只怪兽|那些卡|它的)'
    r'(.+?)(?:[。．]|$)'
)
# 匹配："对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0，效果无效化"
# → base_effect部分 = 从"才能发动"后到条件子句之前的文本
# → amplification_effect部分 = 条件子句后的增强效果文本

# 模式2（自身墓地条件增强）
PATTERN_SELF_GY_AMPLIFICATION = re.compile(
    r'自己墓地.{0,30}存在的场合[,，]这个效果变成'
    r'(.+?)(?:[。．]|$)'
)
# 匹配："自己墓地有「闪刀姬」怪兽存在的场合，这个效果变成..."
# → base_effect部分 = 默认版本的原始效果
# → amplification_effect部分 = 增强版本的效果（替代base而非追加）

# 模式3（LP条件追加）
PATTERN_LP_AMPLIFICATION = re.compile(
    r'自己基本分比对方少的场合[,，](?:可以)?(?:再)?(.+?)(?:[。．]|$)'
)
# 匹配："自己基本分比对方少的场合，可以再选场上1张卡破坏"
# → base_effect部分 = LP条件出现之前的效果
# → amplification_effect部分 = "可以再"之后的追加效果
```

**构建流程**：

```python
def extract_conditional_amplification(effect):
    """
    对已分段的Effect做ConditionalEffectAmplification检测。
    若匹配→构建ConditionalEffectAmplification结构并更新Effect。
    """
    # 仅当effect未匹配其他条件结构时触发
    if effect.conditional_groups or effect.conditional_enhancement or effect.conditional_effect_grant:
        return  # 已匹配更高优先级的条件结构
    
    for pattern, amp_type in [(PATTERN_OPPONENT_AMPLIFICATION, 'OPPONENT_CONDITION'),
                                (PATTERN_SELF_GY_AMPLIFICATION, 'SELF_GY_CONDITION'),
                                (PATTERN_LP_AMPLIFICATION, 'LP_CONDITION')]:
        m = pattern.search(effect.effect_text)
        if m:
            # === 分割base和amplification文本 ===
            split_pos = m.start()  # 条件子句的起始位置
            base_text = effect.effect_text[:split_pos].rstrip('，。')
            amplification_text = effect.effect_text[split_pos:]
            
            # === 提取amplification条件 ===
            amp_condition = extract_amplification_condition(amplification_text)
            # condition_type: OPPONENT_HAS_LINKED_MONSTER / SELF_GY_HAS_ARCHETYPE / LP_COMPARE 等
            # P_condition_met: 从CoLinkModel或环境矩阵估算
            
            # === 原子解析 ===
            base_atoms = parse_atoms(base_text)
            amplification_atoms = parse_atoms(amplification_text)
            
            # === P54-ARCH-3联动：解析amplification中的照应词 ===
            # 如"那些怪兽"→照应回condition_text中的antecedent
            if '那些怪兽' in amplification_text or '那些卡' in amplification_text:
                amplification_atoms = resolve_anaphoric_references_in_atoms(
                    amplification_atoms, effect.condition_text, effect.cost_text
                )
            
            # === 构建ConditionalEffectAmplification ===
            effect.conditional_amplification = ConditionalEffectAmplification(
                amplification_condition=amp_condition,
                base_atoms=base_atoms,
                amplified_atoms=amplification_atoms,
                P_amplification_condition_met=amp_condition.P_condition_met,
                is_pre_condition_not_post=True  # "的场合"=发动时判定（默认）
            )
            
            # === 从Effect.atoms主列表中移除amplified_atoms ===
            # 避免在ICP聚合时重复计值——amplified_atoms通过conditional_amplification管理
            effect.atoms = [a for a in effect.atoms if a not in amplification_atoms]
            
            return  # 匹配成功后退出
```

**管弦乐琴效果②提取示例**：
```
Effect ② (after parsing):
  condition_text: ""
  cost_text: "以除外的3只自己的机械族怪兽为对象才能发动"
  effect_text: "那些怪兽回到卡组。对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0，效果无效化"

Rule 11 detection:
  1. 无●bullet→跳过ConditionalAtomGroup
  2. 无"再"前缀→跳过ConditionalEnhancement
  3. 无"得到以下效果"→跳过ConditionalEffectGrant
  4. PATTERN_OPPONENT_AMPLIFICATION匹配成功！
     split_pos = "对方场上有..."的起始位置
     base_text = "那些怪兽回到卡组"
     amplification_text = "对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0，效果无效化"
     
     → amp_condition = AmplificationCondition(
         condition_text="对方场上有连接状态的表侧表示怪兽存在的场合",
         condition_type=OPPONENT_HAS_LINKED_MONSTER,
         P_condition_met=0.65  # 从CoLinkModel估算
       )
     → base_atoms = [RETURN_TO_DECK(scope=cost_targets)]
     → amplification_atoms = [ATK_BECOME(0), DEF_BECOME(0), NEGATE_EFFECT]
         (照应词"那些怪兽"已解析为condition_text中的"对方场上连接状态的表侧表示怪兽")
     
  5. Effect.atoms = [RETURN_TO_DECK]  # amplified_atoms从主列表移除
  6. Effect.conditional_amplification = ConditionalEffectAmplification(...)
  
ICP处理（§3.4.1.1 P55-ARCH-2）：
  ICP_effect_② = RETURN_TO_DECK(3 cards) × 1.0
                + (ATK_BECOME(0) + DEF_BECOME(0) + NEGATE_EFFECT) × P(0.65)
  # base_atoms总是全额计分；amplified_atoms乘以条件概率折扣
```

---

### 2.7 旧卡文本回退解析器（Legacy Fallback Parser·P52新增·ARCH-3）

> **设计目的**：所有2008年PSCT标准化之前的OCG卡片（约占卡池15~20%）不使用"才能发动"关键字分隔cost和effect。这些旧卡使用句号(`。`)或逗号(`,`)分隔cost动作与effect结果。主解析器在"才能发动"缺失时无法分割cost_text和effect_text，需回退到此解析器。

**触发条件**：主解析器`_parse_parts()`执行后，若`cost_text == ""`（未找到"才能发动"关键字）且触发条件判定为`IGNITION`（主动起动效果）——触发LegacyFallbackParser。

**解析流程**：

```python
def legacy_fallback_parse(effect_text, C):
    """
    PSCT前旧卡文本的cost/effect边界重建。
    输入：完整的效果文本（不含编号、前导声明已剥离）
    输出：cost_text、effect_text、frequency_restriction
    """
    # Step 1：检测频率声明（通常在末尾）
    freq_match = re.search(
        r'(?:这个效果|此效果)1回合(?:最多|只能使用|可以)(?:使用)?(\\d+)次。?|'
        r'(?:这个效果|此效果)1回合1次。?|'
        r'1回合最多(\\d+)次。?',
        effect_text
    )
    freq_text = freq_match.group(0) if freq_match else ""
    if freq_match:
        effect_text = effect_text[:freq_match.start()].rstrip('。')
    
    # Step 2：以句号分割段落
    segments = [s.strip() for s in effect_text.split('。') if s.strip()]
    
    if len(segments) < 2:
        # 无法拆分 → 整段当作effect
        return {"cost_text": "", "effect_text": effect_text, "frequency": None}
    
    # Step 3：用CostVerbPattern表检测第一段是否为cost
    cost_patterns = [
        (r'把自己场上(?:存在)?的.{0,30}(?:送去墓地|送入墓地)', 'COST_SEND_TO_GY'),
        (r'把自己场上.{0,10}(?:解放|作为祭品)', 'COST_TRIBUTE'),
        (r'丢弃.{0,10}手卡', 'COST_DISCARD'),
        (r'把自己(?:场上|墓地).{0,10}除外', 'COST_BANISH_SELF'),
        (r'把自己场上.{0,10}破坏', 'COST_DESTROY_SELF'),
        (r'支付.{0,10}(?:基本分|生命值)', 'COST_LP'),
        (r'基本分变成一半', 'COST_SELF_LP_HALF'),
        (r'让自己(?:场上|手卡).{0,10}回到(?:手卡|卡组)', 'COST_RETURN'),
        (r'把这张卡.{0,10}(?:超量|XYZ)素材取除', 'COST_DETACH_XYZ_MATERIAL'),
        (r'把自己场上表侧表示的永续魔法或者永续陷阱卡送去墓地', 'COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY'),
        (r'把手卡(?:·|的)这张卡送去墓地', 'COST_SEND_SELF_TO_GY_FROM_HAND'),
        (r'把场上的这张卡送去墓地', 'COST_SEND_SELF_TO_GY'),
    ]
    
    is_cost_segment = False
    cost_type = None
    for pattern, ctype in cost_patterns:
        if re.search(pattern, segments[0]):
            is_cost_segment = True
            cost_type = ctype
            break
    
    if is_cost_segment:
        cost_text = segments[0] + '。'
        effect_text = '。'.join(segments[1:]) + '。'
    else:
        # 第一段不是已知cost动词→整段当作effect
        cost_text = ""
        effect_text = '。'.join(segments) + '。'
    # ===== P58-5（定案）：逐句分类扩展 =====
    # 代码实现（legacy_parser/parse_apply.py）将上述「首段-only」规则扩展为全句扫描：对每句独立用
    # COST_VERB_PATTERNS 分类，并带 4 个守卫：(1) 对手支付LP/攻击宣言的保护；(2) 「才能特殊召唤」规则句保护；
    # (3) COST_SELF_LP_HALF 非首句不算 cost；(4) 效果动词优先于后置 cost 动词。此扩展解决真实旧卡多句文本
    # 的 cost/effect 边界（比首段-only 更准），作为本规则的扩展层保留。
    
    # Step 4：判定is_mandatory（P52-FIX-9）
    # 旧卡IGNITION效果→默认可选（非必发）
    if trigger_condition in {IGNITION, CONDITIONAL_IGNITION_FROM_HAND}:
        is_mandatory = '可以' in effect_text  # 仅文本含"可以"时标记为可选
        # 但实际上OCG中IGNITION总是可选——陈述句只是措辞惯例
        is_mandatory = False  # P52修正：旧卡IGNITION统一为可选
    
    return {
        "cost_text": cost_text,
        "effect_text": effect_text,
        "frequency_restriction": freq_restriction,
        "is_mandatory": is_mandatory,
        "cost_type": cost_type
    }
```

**cost scope约束提取（P52-FIX-3联动）**：在LegacyFallbackParser识别出cost_text后，进一步从cost_text中提取目标scope条件（如"表侧表示的永续魔法或者永续陷阱卡"），存入`CostAtom.scope_constraints`用于后续availability_factor计算（见§3.2.2 P52-FIX-3/10）。

**适用范围限制**：
- 仅当卡片无编号效果（无①②③...）时触发——有编号的效果通常已具备PSCT格式
- 仅当trigger_condition最终判定为IGNITION/IGNITION_FROM_HAND等主动效果时触发——被动触发的ON_*效果天然使用condition/cost/effect三段式
- 对于既有句号分隔又有部分PSCT特征的混合文本，主解析器优先（"才能发动"关键字存在时LegacyFallbackParser不触发）

**影响范围**：~500+张PSCT标准化前旧卡。板块轰击者（ID=114932）是此解析器的典型受益者——"把自己场上存在的1张表侧表示的永续魔法或者永续陷阱卡送去墓地。给与对方基本分500分伤害。这个效果1回合可以使用最多2次。"将被正确解析为cost_text="把自己场上存在的1张表侧表示的永续魔法或者永续陷阱卡送去墓地。"和effect_text="给与对方基本分500分伤害。"及frequency_restriction=TWICE_PER_TURN。

---

## 三、D₁：单卡强度（Individual Card Power, ICP）

**假设**：该卡的效果必定成功结算（不被无效、不被去除、条件满足）。

### 3.1 原子效果提取

每个 Effect 的 effect_text 和 cost_text 被拆解为若干原子效果（AtomEffect）。

```
ScopeCondition {
    type: Enum                  # ARCHETYPE / RACE / ATTRIBUTE / LEVEL / ATK_RANGE / DEF_RANGE / CARD_TYPE / MONSTER_CARD_TYPE / SUMMON_TYPE / BATTLE_POSITION / CONTROL / ANY_MONSTER / ANY_CARD / EXACT_NAME / ABILITY / SPATIAL / CHAIN_REFERENCE / ZONE / BATTLE_REFERENCE / LINK_STATE / SUMMON_ORIGIN / ...
    value: str                  # 具体值（如"雷族"、"光"、"4"、"SPELL"、"FUSION"、"SPECIAL_SUMMONED"、"FACEUP_ATTACK"、"OWN"、"TUNER"、"LINKED_ZONE"、"SAME_COLUMN"、"ADJACENT_ZONE"、"TRIGGERING_CARD"、"MAIN_MONSTER_ZONE"、"EXTRA_MONSTER_ZONE"、"LINKED"、"MUTUAL_LINKED"、"EXTRA_LINKED"、"FROM_EXTRA_DECK"、"FROM_HAND"、"FROM_GY"、"FROM_BANISH"、"FROM_MAIN_DECK"、"RITUAL_SUMMONED"）。CHAIN_REFERENCE的value取值："TRIGGERING_EFFECT"（触发源效果，即"那个效果"）/ "PREVIOUS_CHAIN_LINK"（前一链块，即"那个效果连锁的卡的效果"·P27新增·GAP-4）。BATTLE_REFERENCE的value取值："BATTLE_PARTICIPANT"（战斗参战怪兽，即触发此效果的那场战斗中的己方参战怪兽，文本模式："那只自己怪兽" / "那只怪兽" 在战斗触发上下文中）。P30新增·GAP-4。LINK_STATE的value取值："LINKED"（连接状态·存在另一只link怪兽的箭头指向自己的区域或自己的箭头指向另一只link怪兽的区域）/ "MUTUAL_LINKED"（互相连接状态·两只link怪兽互相处于连接状态）/ "EXTRA_LINKED"（额外连接状态·3只以上link怪兽的连续连接链覆盖两个EX区）。P55新增·ARCH-1。SUMMON_ORIGIN的value取值："FROM_EXTRA_DECK"（从额外卡组特殊召唤的怪兽·P56新增·ARCH-1）/ "FROM_HAND"（从手卡特殊召唤的怪兽）/ "FROM_GY"（从墓地特殊召唤的怪兽）/ "FROM_BANISH"（从除外区特殊召唤的怪兽）/ "FROM_MAIN_DECK"（从主卡组特殊召唤的怪兽）/ "RITUAL_SUMMONED"（仪式召唤的怪兽）。SUMMON_ORIGIN描述的是怪兽当前在场上的"来源历史"（如何来到场上），是独立于静态CARD_TYPE的过程/历史属性——同一张融合怪兽既可"从额外卡组融合召唤"（满足FROM_EXTRA_DECK），也可"从墓地苏生"（不满足FROM_EXTRA_DECK但可能是FROM_GY）。当SUMMON_ORIGIN作为素材scope条件时：quality_multiplier取决于该起源的怪兽在场上出现的占比——FROM_EXTRA_DECK≈0.65（大多数额外卡组怪兽确实是正规出场的），FROM_GY≈0.25（苏生怪兽较罕见）；当SUMMON_ORIGIN作为效果生效前提时通过condition_satisfaction_probability判定（P55-FIX-4双路径模型）。P56新增·ARCH-1
    operator: Enum              # EQ / NEQ / GT / LT / GTE / LTE（默认 EQ）
    # P36新增：作用域排除修饰器
    exclude_exact_name: str | None  # 排除指定卡名（如"除了「废铁金刚」以外"→ exclude_exact_name="废铁金刚"）。此修饰器并非独立的ScopeCondition type，而是附着在现有scope上的排除声明——先按正常scope条件筛选，再排除匹配该卡名的实例
    # P42新增：自身排除修饰器
    self_excluded: bool  # 排除自身（C自身）。如"这张卡以外的灵魂怪兽"→ self_excluded=True 附着在 ABILITY:SPIRIT scope上。此修饰器对scope做减法——先按scope条件匹配候选池，然后从候选池中移除C自身。与exclude_exact_name的区别：exclude_exact_name按精确卡名排除指定卡，self_excluded按"自身"排除当前卡（通用语义，不限卡名）。提取正则：`这张卡以外的` / `此卡以外的`（在scope文本中检测"这张卡以外"前缀，检测到则标记 self_excluded=True）。在quality_multiplier中，self_excluded对scope施加微折扣（×0.92，排除1个候选项的影响）。此修饰器是整个游戏王文本中最高频的排除模式之一，缺失会导致TI/TO匹配中C自身被误计入候选触发源/触发目标
    # P43新增·DIV-1修复：触发源层面 vs 原子目标层面的排除澄清
    # self_excluded在此作用于原子目标的scope。当"这张卡以外的"修饰触发源（如"这张卡以外的灵魂怪兽召唤·特殊召唤成功的场合"）时，self_excluded在原子scope层面不适用（DRAW_PURE无scope），而是在触发约束层面通过TriggerConstraint.trigger_source_self_excluded应用。
    # 区分规则：(1) "这张卡以外的" + scope条件 + 触发事件动词（召唤/破坏/送墓等）→ 修饰触发源→trigger_source_self_excluded=True（§2.4.2）；(2) "这张卡以外的" + scope条件 + 原子操作动词（选/破坏/除外/回到手卡等）→ 修饰原子目标→ScopeCondition.self_excluded=True（§3.1）。
    # 数值影响：trigger_source_self_excluded → timing_window ×0.92；ScopeCondition.self_excluded → quality_multiplier ×0.92。语义等价但附着位置不同——代码实现时需根据修饰位置分别设置对应字段
}

AtomEffect {
    type: AtomType              # 原子类型枚举
    value: float                # 数值（如数量、ATK变化量）
    source_locations: Set[Enum] # 来源位置集合（DECK/GY/HAND/BANISH/FIELD/EXTRA_DECK/OPPONENT_FIELD/PENDULUM_ZONE/NONE）
                                # 支持复合来源，如 {HAND, GY} 表示"从手卡或墓地"
                                # PENDULUM_ZONE：从灵摆区（魔陷区中的灵摆区域）发动/特召
    target_location: Enum       # 目标位置
    scopes_groups: List[ScopeGroup] # 目标范围条件组列表，组间为 OR 关系，组内为 AND 关系
                                    # 单条件: [ScopeGroup([ScopeCondition(RACE, "雷族")])]
                                    # AND 复合: [ScopeGroup([ScopeCondition(RACE, "雷族"), ScopeCondition(ATTRIBUTE, "光")])]
                                    # OR 选择: [ScopeGroup([ScopeCondition(EXACT_NAME, "A")]), ScopeGroup([ScopeCondition(EXACT_NAME, "B")])]
    is_targeting: bool          # 是否取对象
    is_self: bool               # 是否作用于自身
    is_mandatory: bool          # 是否强制发动（按原子粒度，默认继承 Effect.is_mandatory）
                                # 用于表达"前半必发 + 后半选发"的混合模式（如"那之后，可以..."）
    is_token: bool              # 是否涉及衍生物
    restriction: str | None     # 额外限制描述
    rider: Enum | None          # 附加修饰器（如 RIDER_BANISH_ON_LEAVE / RIDER_DESTROY_ON_LEAVE / RIDER_IGNORE_SUMMON_COND 等）
    quality_multiplier: float   # 质量乘数（由 target scopes_groups 决定）
    battle_position: Enum | None  # 特殊召唤时的初始表示形式（FACEUP_ATTACK / FACEUP_DEFENSE / FACEDOWN_DEFENSE），None=默认攻击表示。仅 SPECIAL_SUMMON / SS_SELF_* 原子有效
    source_locations_and: bool  # 多个 source_locations 之间是 AND 关系（如"手卡·卡组·墓地各把1只"）还是 OR 关系（默认=False=OR）
                                # AND 模式下不适用概率加权和，改用"最窄来源的乘数 × 复合惩罚0.75"
    sequential_dependency_discount: float  # 时序依赖折扣（默认=1.0）。当原子位于"那之后"连接的后段时，×0.85（前段失败则后段不发）。仅后段原子受此折扣，前段原子维持1.0
}

# === 效果内条件分支结构（P20修复）===
# 部分效果的内部使用 ● 子项目符号表达层级条件分支（如"●1张以上:...●2张以上:...●3张以上:...●4张:..."）
# 这些 ● 子项之间是数量条件分支——根据运行时变量（如破坏数量）决定哪些子组原子生效
ConditionalAtomGroup {
    threshold: int              # 触发此组的数量阈值（如1、2、3、4）
    threshold_source: Enum      # 阈值来源：PRECEDING_DESTROY_COUNT（前段破坏数量）/ SENT_TO_GY_COUNT / SPECIAL_SUMMON_COUNT / 等
    atoms: List[AtomEffect]     # 当阈值满足时生效的原子效果列表
    has_optional: bool          # 此组中是否包含"可以"选发词（如"●3张以上：可以选场上1张卡除外"）
}

# ConditionalAtomGroup 列表存储在父 Effect 中
# Effect 新增字段：conditional_groups: List[ConditionalAtomGroup] | None
# 若为 None → 无条件分支，所有 atoms 总是全部生效（传统行为）
# 若非空 → atoms 按组条件分别生效，ICP 聚合时按阈值概率加权求和
# Effect 新增字段：conditional_enhancement: ConditionalEnhancement | None（GAP-2修复）
# 若为 None → 无素材条件增强
# 若非空 → 效果包含"用X为素材时再Y"的素材条件附加模式，base_atoms 总是生效，enhanced_atoms 仅在素材条件满足时生效
# Effect 新增字段：conditional_effect_grant: ConditionalEffectGrant | None（P35新增·GAP-CRITICAL修复）
# 若为 None → 无素材条件解锁效果
# 若非空 → 该效果仅在满足素材条件时才可获得（如"这张卡有「XX」在作为超量素材的场合，得到以下效果"）
# ConditionalEffectGrant 与 ConditionalEnhancement 的区别：
#   - ConditionalEnhancement：召唤时一次性判定素材条件，满足则"再"并行获得额外增强（增强是附加在基础效果之上的）
#   - ConditionalEffectGrant：素材条件是持续性的前提（素材必须在卡下面持续存在），满足时"解锁"一个完全独立的Effect；素材离场后效果丢失
#   - ConditionalEffectGrant 在提取时表现为：该Effect是否"实际存在"依赖于material_condition的满足
# Effect 新增字段：conditional_amplification: ConditionalEffectAmplification | None（P55新增·ARCH-2）
# 若为 None → 无条件性效果增强
# 若非空 → 效果总是可发动，但若满足场上条件时效果增强/追加额外效果
# ConditionalEffectAmplification 与上述三种条件结构的区别：
#   - ConditionalAtomGroup：●bullet子项按数量阈值分支——条件决定"哪组原子生效"（互斥选择）
#   - ConditionalEnhancement：素材条件满足时"再"追加增强——召唤时一次性判定
#   - ConditionalEffectGrant：素材持续附着时解锁独立Effect——素材条件持续存在才有效果
#   - ConditionalEffectAmplification：无条件发动 + 运行时条件增强——
#     条件在每次发动/结算时动态判定，不影响发动资格（base_atoms总是可用）

# === ConditionalEffectGrant 结构（P35新增·GAP-CRITICAL修复）===
# 当效果文本包含"这张卡有「XX」在作为超量素材的场合，得到以下效果"或类似模式时，
# 该Effect并非无条件存在——必须在素材条件（特定卡作为素材持续附着）满足时，效果才"解锁"。
ConditionalEffectGrant {
    material_condition: MaterialCondition  # 素材持续存在条件
        # type: HAS_SPECIFIC_MATERIAL（有特定卡作为素材）
        # card_name: str（指定素材的卡名，如"机装天使 引擎天兵"）
        # location: ATTACHED_AS_XYZ_MATERIAL（作为超量素材附着）
        # is_continuous_check: bool（True=持续检查素材是否存在；False=仅召唤时判定一次）
    granted_effect_ref: int | None  # 被grant的Effect的id引用（在Effect分段后关联），若为None则此Effect自身即为被grant的效果
    P_material_satisfied: float     # P(素材条件满足)的默认估计值（≈0.30~0.50，取决于D中是否有手段用指定卡作素材）
}
# ConditionalEffectGrant 的提取时机在§2.6中作为独立的预处理步骤（规则8），先于编号效果分段。
# 提取正则：`这张卡有「([^」]+)」在作为超量素材的场合，得到以下效果[。．.](.*)`
# 日文模式：`このカードが「([^」]+)」をＸ素材としている場合、以下の効果を得る[。](.*)`
# 英文模式：`If this card has "([^"]+)" as (Xyz )?material, it gains the following effect\. (.*)`
# 提取后：(1) 将"得到以下效果"之后的文本（通常为●子项或无编号效果文本）拆分为独立Effect；
# (2) 将该Effect的 conditional_effect_grant 设置为对应的 ConditionalEffectGrant 结构；
# (3) 该Effect的timing_window_multiplier叠加P(material_satisfied)折扣（即最终窗口=input_window × P_material_satisfied）

# ● 子项目提取正则（简体中文）：
# ●(\d+)张以上[：:](.{0,60}?)(?=●|$)
# 模式捕获：(1) 阈值数字 (2) 该子项的完整效果描述

# 阈值来源确定规则：
# 1. 检查 Effect 的前段效果——若前段是 DESTROY/REMOVAL → threshold_source = PRECEDING_DESTROY_COUNT
# 2. 检查前段是否有数量描述（如"这个效果破坏的卡数量的以下效果适用"）→ 从描述中推断
# 3. 默认：threshold_source = PRECEDING_COUNT（通用前段操作数量）

# ICP 聚合时条件分支处理：
# - 为每个 ConditionalAtomGroup 计算其 atoms 的 ICP 贡献
# - 每组价值 × P(达到该阈值)（基于前段效果的期望产出量）
# - 最终价值 = Σ(group_icp × P(threshold_met))
# - P(threshold_met) 计算：假设前段破坏数量为 X，X 的期望值 = 中位数估计（如双方灵摆区合计 2 张）
#   P(≥1) = 1.0, P(≥2) = P(X≥2), P(≥3) = P(X≥3), P(≥4) = P(X≥4)
#   基于期望值 X_exp 的几何分布估计：P(X≥k) = max(0, min(1, (X_exp - k + 1) / X_exp))
#   例：X_exp=2（双方灵摆区期望卡数）→ P(≥1)=1.0, P(≥2)=1.0, P(≥3)=0.5, P(≥4)=0.25
}

# === ConditionalEffectAmplification 结构（P55新增·ARCH-2）===
# 当效果文本呈现"无条件发动 + 条件性效果增强"模式时——
# 效果总是可发动/结算（只要cost能支付），但若满足某场上条件则效果增强/追加额外效果——
# 解析为此结构。与现有三种条件结构的关键语义区分：
#   - ConditionalAtomGroup（P20）：●bullet子项按数量阈值分支——条件决定"哪组原子生效"（互斥选择）
#   - ConditionalEnhancement（GAP-2）：素材条件满足时"再"追加增强——条件在召唤时一次性判定
#   - ConditionalEffectGrant（P35）：素材持续附着时解锁独立Effect——条件持续存在才有效果
#   - ConditionalEffectAmplification（P55新增）：无条件发动 + 运行时条件增强——条件在每次发动/结算时动态判定，不影响发动资格
ConditionalEffectAmplification {
    amplification_condition: AmplificationCondition  # 增强触发条件
        # condition_text: str           # 条件文本（如"对方场上有连接状态的表侧表示怪兽存在的场合"）
        # condition_type: Enum          # OPPONENT_HAS_LINKED_MONSTER / SELF_HAS_LINKED_MONSTER /
        #                               # FIELD_HAS_SPECIFIC_CARD / GY_HAS_ARCHETYPE / 等
        # P_condition_met: float        # 条件满足概率（∈[0,1]，由CoLinkModel或环境矩阵估算·P55-ARCH-3）
        # is_per_activation: bool       # True=每次发动时重新判定（默认）；False=仅首次判定
    base_atoms: List[AtomEffect]       # 总是生效的原子列表（无条件部分）
        # 管弦乐琴效果②：base_atoms=[RETURN_TO_DECK(source=BANISH, target=DECK, scope=RACE+CONTROL)]
    amplified_atoms: List[AtomEffect]  # 条件满足时追加的原子列表
        # 管弦乐琴效果②：amplified_atoms=[ATK_BECOME(0), DEF_BECOME(0), NEGATE_EFFECT]
        # 这些原子的scope通过P54-ARCH-3照应词解析已正确映射（如"那些怪兽"→对方场上连接状态的表侧表示怪兽）
    P_amplification_condition_met: float  # 条件满足概率（直接从amplification_condition.P_condition_met引用）
    is_pre_condition_not_post: bool    # True=条件在发动时判定（"的场合"在发动前）；False=在结算时判定（"的场合"在效果处理中·罕见）
}
# Extraction rule: 在effect_text中检测以下模式→
# 模式1（对方条件）："对方场上有[条件]存在的场合，那些怪兽[增强效果]"
#   例："对方场上有连接状态的表侧表示怪兽存在的场合，那些怪兽攻击力·守备力变成0，效果无效化"
#   → base_atoms: [前段效果（从"才能发动"后到条件子句之前的部分）]
#   → amplified_atoms: [条件子句后的增强效果原子，scope已通过照应词解析替换]
# 模式2（自身条件）："自己墓地有[字段]怪兽存在的场合，这个效果变成[增强后的完整效果描述]"
#   例："自己墓地有「闪刀姬」怪兽存在的场合，这个效果变成..."
#   → base_atoms: [默认版本的效果原子]
#   → amplified_atoms: [增强版本的效果原子（替代base而非追加）]
# 模式3（数值增强）："自己基本分比对方少的场合，[基础效果]。那之后，[追加效果]"
#   → 此时追加效果在"那之后"连接——若仅当条件满足时才执行"那之后"部分，归类为此
# 提取优先级（在§2.6规则11中定义）：
#   (1) 先检测●bullet子项 → 优先ConditionalAtomGroup
#   (2) 再检测"再"前缀 → 优先ConditionalEnhancement
#   (3) 再检测"得到以下效果" → 优先ConditionalEffectGrant
#   (4) 最后检测"对方场上/自己墓地有X存在的场合，那些Y"模式 → ConditionalEffectAmplification
#   此优先级确保条件分支语义正确——同一条效果文本不会同时被多个条件结构解析
# ICP处理（见§3.4.1.1 P55-ARCH-2）：
#   ICP_contribution = Σ(base_atom_i.value) + Σ(amplified_atom_j.value × P_amplification_condition_met)
#   区别于 ConditionalEnhancement（enhanced_atoms也在ICP求和后×P_material_satisfied——一次性判定）
#   ConditionalEffectAmplification的amplified_atoms在每次使用效果时动态判定→
#   在频率乘数（frequency_multiplier）计算时：若amplified_atoms依赖条件且条件不总是满足→
#   effective_frequency = frequency_multiplier × P_amplification_condition_met（保守估计）

**source_locations 复合来源取值规则**：
- 若效果明确从单一位置（如"从手卡"）→ `source_locations = {HAND}`
- 若效果包含多个候选位置（如"在手卡·墓地存在"）→ `source_locations = {HAND, GY}`
- **OR 复合来源（默认）**：多来源的价值按**概率加权和**计算（替代旧版 max 取法，因为多个位置的可用性互相补充而非简单取最优）：
  `source_location_multiplier = Σ( P(source_i) × value(source_i) )`
  其中 P(source_i) 默认为 1/n（等权），有 D 数据时动态估算（如 P(GY)=D中能从墓地触发该卡的卡密度）
- **AND 复合来源（新增·"各"语义）**：若来源文本包含"各"（"从手卡·卡组·墓地各把1只"），则 source_locations_and=True，来源为 AND 关系——所有来源都必须有合法目标，缺一不可。此时：
  - `source_location_multiplier = min(各来源位置的乘数) × 0.75`（取最窄来源 × 复合惩罚，反映"必须全部满足"的额外约束）
  - 不适用概率加权和（AND 关系下，任一来源不可用即整体不可用）
  - AND 模式下各来源产生的原子效果强制绑定——要么全部生效，要么完全不发
- "各"提取正则：`从.{0,30}各.{0,5}(把|将)` / `各把1只` / `各把(\d+)只`
- 在计分时，此加权和已在 §3.4 的 source_location_multiplier 计算中统一应用

**P44新增·GAP-3C修复 — 多区域OR选择时对手优化策略建模**：

当效果允许对方从多个区域中选择要除外的卡时（如"对方必须从自身的手卡·额外卡组·场上·墓地把合计8张卡除外"），对方会按"损失最小化"策略选择区域——优先从"最不痛"的区域选卡。此优化策略改变了各区域被选中的实际概率权重，从而影响source_location_multiplier的计算。

```
# === P44-GAP-3C 多区域OR选择时的对手优化策略 ===
# 当去除的执行方是对手且涉及多区域时：
# 对手按区域"损失价值"从低到高排序选择
# 
# 区域损失价值排序（对方视角，价值越低越先被选）：
# 1. 额外卡组（最不痛）：多余的额外卡组资源~0.3×价值
# 2. 场上（较不痛）：已用完的永续魔陷、场地~0.5×价值
# 3. 手卡（较痛）：未使用的资源~0.7×价值
# 4. 墓地（最痛）：可回收的资源~0.8×价值
#（注意：此排序仅在"对方可选择区域"的语义下有效，与通常的去除价值排序不同）

opponent_zone_preference = {
    OPPONENT_EXTRA_DECK: 0.30,  # 最优先牺牲
    OPPONENT_FIELD: 0.50,       # 其次牺牲场上（尤其是已用完的）
    OPPONENT_HAND: 0.70,        # 第三牺牲手卡
    OPPONENT_GY: 0.80,          # 最后牺牲墓地
}

# 加权source_location_multiplier计算：
# 不是各区域等权，而是按对手偏好重新加权
# 对手会优先填满低价值区域，剩余数量再挤占高价值区域
# 
# 示例（八云断巳剑，N=8，4区域）：
# 假设每个区域至少有2张可除外的卡
# 对手优先从额外卡组选2张→再从场上选2张→再从手卡选2张→最后从墓地选2张
# 加权后每张卡的平均损失 = (2×0.30+2×0.50+2×0.70+2×0.80) / 8 = 4.6/8 = 0.575
# 即有效source_location_multiplier = 0.575（远低于各区域等权平均）
# 此值与opponent_self_select_discount(0.55)方向一致、量级相近，
# 但独立建模——它反映的是区域选择权重，而非选择权归属
```

此优化策略模型的数值适用范围：(1) N≥4时，对手有足够空间在不同区域间优化；(2) N<4时，对手可能仅需牺牲1~2个区域，此时最优先区域（额外卡组+场上）即可满足需求，实际损失更接近0.40~0.50；(3) 若某区域没有足够卡（如额外卡组为空），对手被迫挤占更高价值区域，损失增加。实际计算中需从D中估算对方各区域的可选卡数

**SPATIAL ScopeCondition（链接区域/空间关系·新增）**：

链接怪兽特有空间概念——"所连接区"（リンク先 / points to）、"相同纵列"、"相邻区域"等——在 scope 体系中以 SPATIAL 类型表达：

| SPATIAL value | 中文模式 | 说明 |
|--------------|---------|------|
| LINKED_ZONE | "作为这张卡所连接区的自己场上" / "这张卡的连接端" / "这张卡所连接区" | 链接怪兽的箭头指向的怪兽区域（通常3个箭头→3个区域）。对链接怪兽而言，所连接区数量 = link_arrow_count |
| SAME_COLUMN | "和这张卡相同纵列" | 同一纵列的魔陷区+怪兽区 |
| ADJACENT_ZONE | "相邻区域" | 相邻的怪兽区域（链式相邻） |
| LINK_ARROW_POINTS_TO | "这张卡的连接端" | 替代表述，等同 LINKED_ZONE |

**ZONE ScopeCondition（特定怪兽区域·新增）**：

| ZONE value | 中文模式 | 说明 |
|-----------|---------|------|
| MAIN_MONSTER_ZONE | "主要怪兽区域" / "主怪兽区" | 5个主怪兽区之一 |
| EXTRA_MONSTER_ZONE | "额外怪兽区域" / "额外怪兽区" | 2个额外怪兽区（EX区） |
| PENDULUM_ZONE | "灵摆区域" / "灵摆区" | 左右2个灵摆区域（魔陷区最左/最右） |

SPATIAL/ZONE 的 quality_multiplier：
- SPATIAL=LINKED_ZONE → 0.65（限定在链接端区域，大幅缩小可选位置，约3/6的怪兽区）
- SPATIAL=SAME_COLUMN → 0.55（限定在同一纵列，约3个区域）
- SPATIAL=ADJACENT_ZONE → 0.70
- ZONE=MAIN_MONSTER_ZONE → 0.95（仅排除额外怪兽区，影响较小）
- ZONE=EXTRA_MONSTER_ZONE → 0.50（仅2个区域，极窄）
- ZONE=PENDULUM_ZONE → 0.60（仅2个灵摆区域，且仅灵摆卡组使用）

**P28新增·ISSUE-2修复：SPATIAL/ZONE 约束惩罚分化**——区分"目标可选性约束"和"空间位置约束"的惩罚权重：
- 对于 SS_FROM_HAND / SS_FROM_GY / SS_SELF_FROM_HAND 等 source_locations 含 HAND 的原子：SPATIAL/ZONE 的空间位置约束实际惩罚应比"属性/种族/等级"等目标池过滤约束**轻**（因为从手中特召时，SPATIAL 只影响放置位置不影响"能否找到目标"）。对此类情况，SPATIAL/ZONE scope 的 quality_multiplier 乘以 **×1.25 宽松修正**（即 LINKED_ZONE 从 0.65 → 0.8125，更合理反映"从手卡到指定位置的难度"）
- 对于 SS_FROM_DECK / SEARCH 等 source_locations 含 DECK 的原子：SPATIAL/ZONE 约束保持不变（0.65等原值），因为从卡组中检索/特召时空间约束叠加在目标池约束之上，两者均为有效限制
- 对于 IGNITION / QUICK 类主动效果（spell_speed≥1 且 trigger_condition 非离场触发）：发动前提（该卡需已在场上）已通过 ISD（出场成本）间接惩罚，SPATIAL scope 在此之上进一步限制放置位置——此惩罚不应重复叠加。对于此情况，SPATIAL/ZONE quality 乘以 **×1.15 修正**（反映发动前提已被 ISD 惩罚过的折扣回补）

提取正则：
```
中文: (作为)?这张卡所连接区(的(自己|对方)场上)? → SPATIAL=LINKED_ZONE
中文: 这张卡的连接端 → SPATIAL=LINK_ARROW_POINTS_TO
中文: (和|与)这张卡相同纵列 → SPATIAL=SAME_COLUMN
中文: 相邻(的)?区域 → SPATIAL=ADJACENT_ZONE
中文: (主要|主)怪兽(卡)?区域 → ZONE=MAIN_MONSTER_ZONE
中文: 额外怪兽(卡)?区域 → ZONE=EXTRA_MONSTER_ZONE
中文: 灵摆(卡)?区域 → ZONE=PENDULUM_ZONE
```

**P55新增·ARCH-1：LINK_STATE ScopeCondition 类型（P55-ARCH-1）**：

> **设计目的**：将"连接状态"（リンク状態）从SPATIAL=LINKED_ZONE（链接区/リンク先）中分离为一等公民的卡片状态条件类型。根据OCG完全规则书：(a) "リンク先"（链接端）= link怪兽的箭头所指向的怪兽区域——这是**区域属性**（zone property）；(b) "リンク状態"（连接状态）= link怪兽处于"有其他link怪兽的箭头指向自己所在的区域"或者"自己的箭头指向其他link怪兽所在的区域"的状态——这是**卡自身状态**（card state property）；(c) "相互リンク"（相互连接）= 两只link怪兽互相处于连接状态——这是**双向连接状态**。P54-ARCH-3在使用照应词解析时已引用LINK_STATE，但未在§3.1中将其形式化定义。本修复将其正式纳入ScopeCondition类型体系。

**LINK_STATE 类型定义**：

| LINK_STATE value | 中文模式 | OCG概念 | 说明 |
|-----------------|---------|---------|------|
| LINKED | "连接状态" / "リンク状態" | リンク状態（自连接） | 该link怪兽与至少1只其他link怪兽之间存在连接关系（箭头指向对方或被对方指向）。这是最宽松的连接状态——只要不是孤立无连接，即视为LINKED |
| MUTUAL_LINKED | "互相连接状态" / "相互リンク状態" / "相互リンク" | 相互リンク | 该link怪兽与另一只link怪兽的箭头互相指向对方。比LINKED更严格的子集——所有MUTUAL_LINKED怪兽必然是LINKED，反之不一定 |
| EXTRA_LINKED | "额外连接状态" / "エクストラリンク状態" | エクストラリンク | 3只以上link怪兽的连续连接链覆盖两个EX区，两个EX区之间的全部5个主怪兽区被链接怪兽占据。极其罕见的战略状态 |

**LINK_STATE 的 quality_multiplier**：
- LINK_STATE=LINKED → 0.70（仅连接状态的候选，约70%的链接怪兽在场上至少与一只其他link怪兽有连接关系）
- LINK_STATE=MUTUAL_LINKED → 0.55（互相连接状态更狭窄——需要箭头互相指向，约40%的连接状态怪兽满足）
- LINK_STATE=EXTRA_LINKED → 0.20（极罕见，仅在特定展开构筑中可达）
- LINK_STATE在scope中的语义：当作为scope条件（修饰效果目标）时应用quality_multiplier；当作为效果生效前提（修饰"这张卡"自身）时→不适用quality_multiplier，而是在§3.4的condition_satisfaction_probability中使用P(linked)（见§3.4.7 CoLinkModel·P55-ARCH-3）

**P55-FIX-4：LINK_STATE在保护效果scope中的双路径语义**：
- **路径A（修饰目标→scope条件）**："互相连接状态的自己怪兽不会被战斗破坏"→LINK_STATE:MUTUAL_LINKED附着在SELF_AND_OWN_MONSTERS的scope上→AND组内 min(scope_multiplier=1.3, LINK_STATE_quality=0.55) × 0.85^(1) = 0.468反映"仅在保护互相连接的己方怪兽"
- **路径B（修饰自身→生效前提）**："连接状态的这张卡不会被战斗·效果破坏"→LINK_STATE修饰"这张卡"自身→scope=SELF_ONLY不变（scope_multiplier=1.0）→保护价值的生效概率=condition_satisfaction_probability=P(linked)（从CoLinkModel取值）→保护原子价值×P(linked)。此路径不缩小目标候选池（目标只有C自己），而是决定"保护是否在运行时生效"
- **区分规则**：若LINK_STATE文本出现在"这张卡"/"此卡"之前或紧邻→路径B（自身条件）；若修饰其他怪兽集合（如"自己场上的连接状态的怪兽"、"互相连接状态的自己怪兽"）→路径A（scope条件）。若两者同时出现（如"连接状态的这张卡所连接区的怪兽"）→LINK_STATE同时走两条路径：LINK_STATE:LINKED→路径B（自身条件，P(linked)折扣），SPATIAL:LINKED_ZONE→路径A（scope条件，quality_multiplier折扣）

**LINK_STATE 与 SPATIAL=LINKED_ZONE 的关系**：
- 两者是**互补但独立**的概念——LINK_STATE描述"卡自身是否处于连接状态"，LINKED_ZONE描述"卡所连接的区域位置"
- 在文本中可能同时出现："连接状态的这张卡所连接区的怪兽"→LINK_STATE:LINKED（自身条件，用P(linked)折扣）+ SPATIAL:LINKED_ZONE（目标位置，用quality_multiplier=0.65折扣）+ SELF_ONLY（目标池，scope_multiplier=1.0）
- LINK_ARROW_POINTS_TO 是 LINKED_ZONE 的同义替代表述（非独立概念），P55-FIX-10已更新SPATIAL表标注

**提取正则**：
```
中文: 连接状态 → LINK_STATE=LINKED
中文: 互相连接状态 → LINK_STATE=MUTUAL_LINKED
中文: 相互リンク状態|相互リンク → LINK_STATE=MUTUAL_LINKED
中文: 额外连接状态 → LINK_STATE=EXTRA_LINKED
日文: リンク状態 → LINK_STATE=LINKED
日文: 相互リンク → LINK_STATE=MUTUAL_LINKED
英文: linked state → LINK_STATE=LINKED
英文: co-linked → LINK_STATE=MUTUAL_LINKED
```

**LINK_STATE 在 OCG 规则书中的权威引证**：
- リンク先（linked zone）：link怪兽的箭头所指向的怪兽区域（空間的属性）
- リンク状態（linked state）：link怪兽处于与其他link怪兽有箭头连接的状态（カード自身の状態）
- 相互リンク（mutual link）：两只link怪兽互相处于连接状态
- エクストラリンク（extra link）：连续连接链覆盖两个EX区
以上四个概念在OCG完全规则书第2章"リンクモンスター"节中有明确定义。框架过去将前三者混为一个LINKED_ZONE scope类型，属于**规则书层面的概念分歧**。P55-ARCH-1和P55-FIX-4完成了此分歧的修复。

**scopes_groups 复合筛选取值规则**：
- 顶层 scopes_groups 列表为 **OR 关系**：任一 ScopeGroup 中的全部条件满足 → 整体满足
  - 例如 "「A」或者「B」" → 两个 ScopeGroup，各含一个 EXACT_NAME，分别计算后取最大乘数
- 每个 ScopeGroup 内部 scopes 列表为 **AND 关系**：所有条件必须同时满足
  - 例如 "雷族·光属性·4星怪兽" → 一个 ScopeGroup 含三项 ScopeCondition
  - 例如 "战士族调整" → 一个 ScopeGroup 含 RACE:"战士族" + ABILITY:"TUNER"（AND 关系）
- **OR 组的质量乘数**：对每个 ScopeGroup 分别计算质量乘数，取最大值（代表最优选择）
  - `quality_multiplier = max(quality_of(g) for g in scopes_groups)`
- **AND 组内质量乘数**（每个 ScopeGroup 内部）：由最窄的交集决定
  - `quality_of(group) = min(各scope类型乘数) × 0.85^(n-1)`（n 为 group 内 scope 条件数）
  - 例如 RACE(0.8) × ATTRIBUTE(0.8) × LEVEL_RANGE(0.75) → 取 min = 0.75 × 0.85^(2) = 0.542
  - 例如 RACE(0.8) × ABILITY:TUNER(0.7) → 取 min = 0.7 × 0.85^(1) = 0.595
- 若 scopes_groups 为空（无范围限制）→ quality_multiplier = 1.0（默认）
- **OR 语义提取**：游戏王文本中"A或者B"表示 OR 选择，正则匹配 `(.+?)或者(.+?)` 分割为两个独立范围，各自生成一个 ScopeGroup

**ABILITY（怪兽能力标签）ScopeCondition 类型**：

怪兽的能力标签是独立于种族、属性、卡片类型的标识，描述怪兽自身的特殊能力类别。所有能力标签共享统一的 ABILITY ScopeCondition，value 为具体能力名称：

| 能力标签 | 中文模式 | 英文模式 | ABILITY value |
|---------|---------|---------|---------------|
| 调整 | "调整" | "Tuner" | TUNER |
| 二重 | "二重" | "Gemini" | GEMINI |
| 灵魂 | "灵魂" | "Spirit" | SPIRIT |
| 反转 | "反转" | "Flip" | FLIP |
| 卡通 | "卡通" | "Toon" | TOON |
| 同盟 | "同盟" | "Union" | UNION |

提取规则：正则匹配 `(调整|二重|灵魂|反转|卡通|同盟)`，若匹配到的词不在种族名中（如"调整"不是"魔法师族"/"龙族"等种族关键词的后缀）→ 提取为 ABILITY ScopeCondition。

ABILITY 的质量乘数 = 0.70（调整/二重/灵魂等标签缩小了约30%的候选池）。

在 §4.2 的 match_single_scope 中，ABILITY 匹配规则：检查卡片的对应能力属性（如 `card.is_tuner` 对应 TUNER，`card.is_gemini` 对应 GEMINI 等）。

**P41-2新增·效果文本推断is_spirit规则**：

部分现代灵魂系列怪兽（如"灵魂鸟神-彦孔雀"）在数据库type bitmask中不含SPIRIT标志位（0x100），但其效果文本完全符合Spirit特征——在召唤/反转/特殊召唤的回合结束阶段自动回到持有者手卡。这些卡在OCG实际规则中**可以被检索"灵魂怪兽"的效果找到**（因为OCG以卡名/效果文本中的"灵魂"标签为准，而非数据库type标志）。

框架新增 `Card.inferred_spirit` 字段（默认False），通过效果文本模式检测自动推断：

```
# === P41-2 效果文本推断 is_spirit ===
def infer_spirit_from_effect_text(C):
    """
    当 C.is_spirit == False 但效果文本含Spirit特征模式时，
    将 C.inferred_spirit 设为 True。
    """
    if C.is_spirit == True:
        C.inferred_spirit = False  # 已有标志位，无需推断
        return
    
    spirit_patterns = [
        # 模式1：结束阶段回手 + 自身（经典Spirit模式）
        r'(?:这张卡|此卡).{0,20}(?:召唤|反转|特殊召唤)的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
        # 模式2：特殊召唤的回合结束阶段回手（仪式Spirit怪兽②效果）
        r'(?:这张卡|此卡)特殊召唤的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
        # 模式3：召唤·反转的回合结束阶段回手（下级灵魂怪兽标准模式）
        r'(?:这张卡|此卡)召唤·反转的回合的结束阶段发动.*(?:这张卡|此卡)回到持有者手卡',
        # 模式4："不能特殊召唤" + 结束阶段回手（早期灵魂怪兽双特征）
        r'这张卡不能特殊召唤.*?(?:这张卡|此卡).{0,10}(?:召唤|反转)的回合的结束阶段发动.*回到持有者手卡',
    ]
    
    C.inferred_spirit = any(re.search(pat, C.effect_text) for pat in spirit_patterns)
    
    # 排除误判：若卡名中含"灵魂鸟"但type bitmask无SPIRIT标志，
    # 且效果文本匹配Spirit模式 → 这是现代灵魂系列仪式怪兽 → 应推断为Spirit
    # 若卡名中含"灵魂"但effect_text不含回手模式（如仅作为字段名出现）→ 不推断
    return C.inferred_spirit
```

**"灵魂"关键词的消歧规则（P41-2补充）**：

ABILITY scope提取的正则 `(调整|二重|灵魂|反转|卡通|同盟)` 在扫描"灵魂鸟衍生物"等文本时会匹配"灵魂"。需消歧：

1. 检查匹配到的"灵魂"所在的完整词组是否为已知卡名/字段名（如"灵魂鸟"、"灵魂鸟衍生物"、"灵魂的降神"）→ 若是，此"灵魂"不作为ABILITY标签提取（它是卡名/字段名的一部分，不是能力标签）
2. 检查后续文字是否为"怪兽"（如"灵魂怪兽"）→ 若是，提取为ABILITY:SPIRIT（明确指代能力标签）
3. 检查后续文字是否为"鸟"（如"灵魂鸟"）→ 不是ABILITY标签（是字段名）
4. 通用规则：若匹配到的"灵魂"词紧接的字符不是"怪兽"、"调整"、"反转"等已知能力标签上下文 → 重新评估是否为字段名的组成部分

**inferred_spirit 对trait_synergy的影响**：
- `is_spirit`和`inferred_spirit`均在ABILITY scope匹配中同等权重（均可触发ABILITY:SPIRIT scope匹配和SEARCH_ACC）
- 在trait_synergy的Spirit矛盾检测中（§5.6），两者均需检测——inferred_spirit标志同样触发"高出场成本+回合结束回手"的矛盾检查（P41-12）

**rider 修饰器**：
- 附着在父原子效果上的条件性负面标签（非独立原子）
- 该修饰器在父原子结算时生效，降低父原子的净价值
- 当父原子结算后满足 rider 的触发条件时，追加对应的负面状态

### 3.2 原子类型枚举（AtomType）及提取规则

#### 3.2.1 正收益原子

**A. DRAW（抽卡）**

判定边界：从**卡组**将卡**不经过指定**地加入手卡。区别于"检索"（指定范围）、"翻看后加入"（先翻看再选择）。

提取模式（简体中文）：
```regex
(从卡组|从自己卡组)(抽|抽出|抽取)(\d+)张
```

| 子类型 | 模式 | $V_{draw}$（每张） |
|--------|------|------|
| DRAW_PURE | 纯抽卡，无后续丢弃 | 2.0 |
| DRAW_THEN_DISCARD | 抽卡后丢弃（如暗之诱惑） | 1.2 |
| DRAW_THEN_RETURN | 抽卡后回卡组（如强欲而谦虚之壶） | 0.8 |
| DRAW_THEN_BANISH | 抽卡后除外（如金满之壶） | 0.9 |
| DRAW_THEN_REVEAL | 抽卡后展示并决定 | 1.5 |
| DRAW_PER_TURN | 每回合持续抽卡（如"每次准备阶段抽1张"） | 1.8×持续回合期望 |

"翻看后加入"不计入 DRAW，归入 SEARCH（见 B）。

区分 DRAW 与"翻看后加入"的方法：
- 文本含 "翻看" + "从中选" + "加入手卡" → SEARCH（不是 DRAW）
- 文本含 "抽" + 无 "从中选" → DRAW
- 文本含 "翻开" + "加入手卡" → SEARCH

**抽卡数量提取**：
```regex
(抽|抽出|抽取)(\d+)张  →  数量 = 第2捕获组
最多(\d+)张            →  数量 = floor(第1捕获组 / 2)  # 取中位值
直到手卡变成(\d+)张     →  数量 = max(目标数 - 当前手卡估计, 0)
```

"当前手卡估计"：假设起手5张，每回合抽1张，期望手卡数 ≈ 4（经过消耗）。实际程序中可设 assume_hand_size = 4。

**B. SEARCH（检索）**

判定边界：从**卡组**中**指定范围**（卡名/字段/种族/属性/等级/攻击力等）将卡加入手卡。与 DRAW 的本质区别是**确定性**——DRAW 是随机，SEARCH 是定向。

提取模式：
```regex
(从卡组|从自己卡组).{0,15}(加入手卡|加手|加入手牌|加入手中)
```

若无 "抽" 字出现，或出现 "把.*加入"（非"抽"动作）→ SEARCH。

子类型及价值乘数：

| 子类型 | 范围描述模板 | 确定性乘数 | 说明 |
|--------|-------------|-----------|------|
| SEARCH_EXACT_NAME | "把1只「特定卡名」加入手卡" | 1.5 | 精确指定卡名。范围最窄（仅1张卡）、灵活性最低，但确定性最高（必定拿到目标）。乘数 1.5 低于 SEARCH_ARCHETYPE(1.8) 反映其适用场景更少的现实 |
| SEARCH_ARCHETYPE | "把1张「字段」卡/怪兽加入手卡" | 1.8 | 字段内任选，范围较大且仍在系列内，灵活性高于精确卡名检索 |
| SEARCH_RACE | "把1只[种族]族怪兽加入手卡" | 1.3 | 种族范围 |
| SEARCH_ATTRIBUTE | "把1只[属性]属性怪兽加入手卡" | 1.3 | 属性范围 |
| SEARCH_LEVEL | "把1只等级N的怪兽加入手卡" | 1.2 | 等级范围 |
| SEARCH_ATK_DEF | "把1只攻击力/守备力X的怪兽加入手卡" | 1.0 | 能力值范围 |
| SEARCH_ANY_MONSTER | "把1只怪兽加入手卡" | 1.5 | 任意怪兽 |
| SEARCH_BY_MONSTER_CARD_TYPE | "把1只[灵摆/融合/同调/超量/链接/仪式]怪兽加入手卡" | 1.55 | 按怪兽卡类型检索（灵摆/融合/同调/超量/链接/仪式）。范围比 SEARCH_ANY_MONSTER (1.5) 窄（仅限特定卡类型的怪兽），但比 SEARCH_ARCHETYPE (1.8) 宽（不限定字段）。位于两者之间，确定性乘数 1.55。正确匹配此子类型可避免将"灵摆怪兽"误归为 SEARCH_ANY_MONSTER+scope 约束，消除 quality_multiplier 与 SEARCH 确定性乘数的语义冲突 |
| SEARCH_ANY_CARD | "把1张卡加入手卡" | 1.6 | 任意卡（含魔陷） |
| SEARCH_MULTI | "把最多N张...加入手卡" | 乘数 × min(N, 2) | 多张检索 |

**自我检索/自指循环检测（P20修复）**：
当 SEARCH_EXACT_NAME 原子的检索目标卡名 == C.name（即C检索自身同名卡）时，触发自指检索检测：

1. **循环价值加成**：自指检索形成"手卡→发动→检索同名卡→下一回合再发动"的自我维持链条。
   在 SEARCH 价值基础上额外 ×1.3（自维持溢价），反映"只要卡组中还有剩余 copy，此卡可持续使用"的特性。
2. **闭环检测**：在 TO 体系中（§5.3），自指检索产生的闭环价值单独计分：
   - 若 D 中有 N 张同名 C → 有效循环次数 = N - 1（首张发动后剩余可被检索的张数）
   - 闭环价值 = SEARCH_EXACT_NAME基准价值 × (N - 1) × 0.15（每次循环的累计折扣），上限 ×1.0
   - 例：投入3张 → 可循环2次，闭环价值 = 1.5 × 2 × 0.15 = 0.45
3. **同名卡密度修正**：若 C 在 D 中仅投入1张 → 自指检索无法触发（无剩余 copy 可检索），自指溢价 ×0（不适用）。投入2~3张时完全适用。
4. **提取规则**：在解析 SEARCH_EXACT_NAME 时，比较检索目标卡名 == C.name → 若相等则标记 atom.is_self_search = True

SEARCH 基准价值 = 同数量 DRAW_PURE × 1.5（确定性溢价）。

**SEARCH 子类型与 quality_multiplier 的语义协调规则（P20修复）**：
SEARCH 的 scope quality_multiplier（§3.3）设计为"越窄→乘数越低"（窄范围 = 更少目标，对 SS/REMOVAL 是合理的），但 SEARCH 的确定性乘数是"越精准→乘数越高"（精准检索优于模糊检索）。当 SEARCH 原子的 scope 同时经过 quality_multiplier 和 SEARCH 子类型乘数时，存在方向性矛盾。

修复规则：
1. 当 SEARCH 原子通过 scopes_groups 限定了目标范围时，quality_multiplier **不应用于** SEARCH 原子（SEARCH 的确定性子类型乘数已涵盖范围精准度的价值）
2. 替代方案：SEARCH 原子使用 `search_precision_multiplier` 替代 `quality_multiplier`：
   - search_precision_multiplier = 取 SEARCH 子类型乘数 / 基准(1.5)
   - 例：SEARCH_ARCHETYPE → 1.8/1.5 = 1.2；SEARCH_RACE → 1.3/1.5 = 0.867；SEARCH_ANY_MONSTER → 1.5/1.5 = 1.0
3. 此协调规则确保 SEARCH 的价值随精准度上升而非下降，消除矛盾

检索数量提取：同"抽卡次数"规则，匹配 "1张/N张/最多N张"。

**P41-7新增·"最多N"上下界天花板评分机制**：

框架对"最多N只/张"的默认取值使用 `floor(N/2)` 中位数估计（如"最多3只"→估计弹回1~2只）。但这会低估卡的"天花板价值"。修复引入上下界评分：

```
# === P41-7 上下界评分 ===
# 对"选对方场上最多N只怪兽回到持有者手卡"等可变数量去除：
# (1) 下界估计（保守）：floor(N/2) — 反映"大多数对局中的实际表现"
# (2) 上界估计（天花板）：N — 反映"最佳情况下的最大价值"
# (3) 中位评分 = 0.7 × 下界 + 0.3 × 上界 — 加权反映天花板潜力

# 示例："最多3只" BOUNCE
# 下界(cautious) = floor(3/2) = 1只 → 1 × 1.5 × 1.3(非取对象) = 1.95
# 上界(ceil) = 3只 → 3 × 1.5 × 1.3(非取对象) = 5.85
# 中位评分 = 0.7 × 1.95 + 0.3 × 5.85 = 1.365 + 1.755 = 3.12
# vs 旧版 floor(3/2)=1只 → 1.5×1.3=1.95 → 修复后提升60%

# 对"最多N"的取值策略（替代简单floor(N/2)）：
if "最多" in effect_text:
    N = extract_max_value(effect_text)
    cautious_estimate = max(1, floor(N / 2))
    ceil_estimate = N
    # 上下界加权
    atom_quantity_estimate = 0.7 × cautious_estimate + 0.3 × ceil_estimate
    # 记录上下界供ICP聚合使用
    atom.quantity_lower_bound = cautious_estimate
    atom.quantity_upper_bound = ceil_estimate
    atom.quantity_estimate = atom_quantity_estimate  # 用于默认ICP计算
```

**天花板评分的边际递减**：对于N≥4的"最多N"，上界权重从0.30递减（N越大，同时弹回全部N只的概率越低）：N=4→0.25, N=5→0.20, N≥6→0.15。

**与§3.4.1设计性负面效果模型的联动**：当同一效果中包含"最多N"的正收益原子和SELF_RETURN_TO_HAND负收益原子时，上下界评分分别对应正收益原子的不同取值——下界（cautious）对应存量价值，上界（ceil）对应天花板潜力，负收益原子取固定值不随N变化。

**C. MILL（堆墓）**

判定边界：从**卡组**或**手卡**将卡**送去墓地**，不含"破坏"语义。

**⚠️ 否定词前置检测（P31新增·RISK-1）**：在执行 MILL 正则匹配之前，必须先检查文本是否包含否定词（"不能"/"无法"/"不可"）。若含否定词 → 跳过 MILL 提取（此文本描述的是`封锁`堆墓行为，而非正向堆墓操作）。此检测防止"双方不能从卡组把卡送去墓地"等封锁句式被`(从卡组|从自己卡组).{0,20}(送去墓地|送入墓地|送墓)`误匹配为正向 MILL 原子，造成语义倒置（封锁→被误判为主动堆墓）。否定检测的执行优先级高于所有 MILL 子类型正则匹配。

提取：
```regex
(从卡组|从自己卡组).{0,20}(送去墓地|送入墓地|送墓)
```

不包含 "破坏"。

子类型：

| 子类型 | 源 | 价值（每张） | 说明 |
|--------|-----|------------|------|
| MILL_DECK_EXACT | 卡组，指定卡 | 1.5 | 精确堆墓（如"从卡组把1只「字段」送去墓地"）。若范围为"字段卡"而非"字段怪兽"→ 使用 ARCHETYPE_CARD(1.0) 替代 ARCHETYPE_MONSTER(0.9) |
| MILL_DECK_RANGE | 卡组，范围选择 | 1.2 | 范围堆墓（如"从卡组把1只龙族送去墓地"）。若范围为字段的"卡"（含魔陷，如"1张「影依」卡"）→ 使用 ARCHETYPE_CARD(1.0)，范围更广、可选性更高 |
| MILL_DECK_TOP | 卡组最上方 | 0.6 | 盲堆（如"从卡组上面把3张卡送去墓地"） |
| MILL_HAND | 手卡 | 0.3 | 从手卡堆墓（通常是 cost 或自肃） |
| MILL_OPPONENT_DECK | 对方卡组 | 1.8 | 削卡组战术 |

**D. RECOVER（回收）**

从**墓地**或**除外区**取回资源。

提取：
```regex
(从(自己)?墓地|从除外(状态)?).{0,20}(加入手卡|回到手卡|特殊召唤|回到卡组|返回卡组)
```

目的地价值乘数：

| 目标位置 | 乘数 | 理由 |
|---------|------|------|
| RECOVER_TO_HAND | 1.5 | 回手可直接使用 |
| RECOVER_TO_FIELD | 2.0 | 直接上场，价值最高 |
| RECOVER_TO_DECK | 0.8 | 回卡组需再检索/抽到 |
| RECOVER_TO_EXTRA | 1.0 | 回额外（部分卡组有收益） |
| RECOVER_BANISH_TO_GY | 1.2 | 从除外到墓地（中间态，需配合） |

**RECOVER 多张回收的边际递减模型（新增·P19修复）**：

当 RECOVER 回收多张卡（≥2张）时，适用边际递减模型，防止线性累乘导致价值虚高。回收多张卡的实际价值不是单张价值的简单 ×N，而是受边际效用递减约束。**不同目标位置的边际递减曲线不同**：回手/回场的卡可直接使用（边际效用递减较慢），回卡组的卡需再检索/抽到（边际效用递减更快）。

```
# 多张回收的聚合价值（基准函数）
def marginal_factor(N, target_location):
    if target_location in (RECOVER_TO_HAND, RECOVER_TO_FIELD):
        # 回手/回场：每张都可直接利用，边际递减较慢
        if N <= 3:
            return N
        elif N <= 6:
            return 3 + (N - 3) × 0.7
        else:
            return 3 + 3 × 0.7 + (N - 6) × 0.5
    elif target_location == RECOVER_TO_DECK:
        # 回卡组：需再检索/抽到，边际递减较快
        if N <= 2:
            return N
        elif N <= 5:
            return 2 + (N - 2) × 0.6
        else:
            return 2 + 3 × 0.6 + (N - 5) × 0.35
    elif target_location == RECOVER_TO_EXTRA:
        # 回额外：介于回卡组和回手之间
        if N <= 2:
            return N
        elif N <= 5:
            return 2 + (N - 2) × 0.65
        else:
            return 2 + 3 × 0.65 + (N - 5) × 0.40
    else:  # RECOVER_BANISH_TO_GY 等
        return N  # 中间态回收暂不应用递减

# 对于 RECOVER_TO_DECK × 5:
# aggregated = 0.8 × (2 + 3×0.6) = 0.8 × 3.8 = 3.04（而非 0.8×5=4.0）

# 对于 RECOVER_TO_HAND × 5:
# aggregated = 1.5 × (3 + 2×0.7) = 1.5 × 4.4 = 6.60（而非 1.5×5=7.5）
```

**各目标位置的边际递减因子**：

**RECOVER_TO_DECK（回卡组）**：

| N（回收张数） | marginal_factor | 聚合价值（0.8/张） |
|--------------|-----------------|-------------------|
| 1 | 1.00 | 0.80 |
| 2 | 2.00 | 1.60 |
| 3 | 2.60 | 2.08 |
| 4 | 3.20 | 2.56 |
| 5 | 3.80 | 3.04 |
| 6 | 4.15 | 3.32 |
| 7 | 4.50 | 3.60 |

**RECOVER_TO_HAND / RECOVER_TO_FIELD（回手/回场）**：

| N（回收张数） | marginal_factor | 聚合价值（1.5/张，回手） |
|--------------|-----------------|-------------------------|
| 1 | 1.00 | 1.50 |
| 2 | 2.00 | 3.00 |
| 3 | 3.00 | 4.50 |
| 4 | 3.70 | 5.55 |
| 5 | 4.40 | 6.60 |
| 6 | 5.10 | 7.65 |

此模型与 SEARCH 的 `×min(N,2)` 多张检索限制保持一致的设计哲学（多张操作的额外价值打折），但对回手/回场给予更宽松的递减（因为回手的卡可直接使用，每张都有独立价值）。

**E. SPECIAL_SUMMON（特殊召唤）**

判定：文本含"特殊召唤"。

来源位置（source_locations，支持复合来源）决定价值：

| 来源 | 价值（每只） | 说明 |
|------|------------|------|
| SS_FROM_DECK | 2.5 | 从卡组直接拉怪，压缩卡组+赚场面 |
| SS_FROM_GY | 2.0 | 从墓地苏生 |
| SS_FROM_BANISH | 1.8 | 从除外区回收上场 |
| SS_FROM_HAND | 1.0 | 从手卡特召（消耗手卡资源） |
| SS_FROM_EXTRA_DECK | 2.2 | 从额外卡组拉（绕过正规召唤） |
| SS_SELF_FROM_HAND | 0.8 | 自身从手卡特召（不占通召） |
| SS_SELF_FROM_GY | 1.5 | 自身从墓地特召 |
| SS_SELF_FROM_HAND_GY | 1.5 | 自身从手卡或墓地特召（取最优区域，即 GY 价值 1.5） |
| SS_SELF_FROM_BANISH | 1.8 | 自身从除外区特召。**P25新增·GAP-4修复**：除外区是比墓地更"远"的资源区——卡被除外后通常更难回收，从除外区自行返回场上的能力价值更高。base_value = 1.8（介于 SS_SELF_FROM_GY 1.5 和 SS_FROM_BANISH 通用回收 1.8 之间，但自身回收比他人回收更具自足性，取等同值）。若此特召同时从手卡·墓地除外触发（如"这张卡从手卡·墓地除外的场合才能发动。这张卡守备表示特殊召唤"），则额外判定为 ON_BANISHED_FROM_HAND_GY 触发条件，且 ISD 可使用多步路径（见 §4.1.1 ISD 多步出场路径） |
| SS_SELF_FROM_PENDULUM_ZONE | 1.1 | 自身从灵摆区特召到怪兽区。价值介于 SS_SELF_FROM_HAND(0.8) 和 SS_SELF_FROM_GY(1.5) 之间：前提是此卡已被放置到灵摆区（消耗一次灵摆放置机会），但召唤出的怪兽本身不消耗通召权 |
| SS_TOKEN | 1.3（SELF）/ 0.9（BOTH）/ -0.4（OPPONENT） | 生成衍生物。**P54新增·FIX-3·target_owner字段**：SS_TOKEN原子新增target_owner维度区分token被放置到谁的场上：(a) **target_owner=SELF**→token放置到己方场上，value=1.3（正收益，为己方提供链接/同调/超量素材或祭品）；(b) **target_owner=OPPONENT**→token放置到对方场上，value=-0.5×opponent_util_factor（负收益，为对方提供免费素材）。opponent_util_factor基于对手卡组类型：对手为链接卡组→×2.0（token=免费Link-1，极其危险）；对手为同调/超量卡组→×1.0；对手为融合/仪式卡组→×0.5（利用token能力弱）。默认opponent_util_factor=0.8。value示例：opponent_util_factor=0.8→SS_TOKEN(OPPONENT)=-0.4；(c) **target_owner=BOTH**→token同时在双方场上生成（如吉尔苏效果②）。此时复合value = SS_TOKEN(SELF) + SS_TOKEN(OPPONENT) = 1.3 + (-0.4) = 0.9（净收益≈0.9，反映给对方token的负面抵消了部分价值）。在SYN维度中，给己方token的value纳入正TI（产生token可触发D中的ON_SPECIAL_SUMMON），给对方的token在MAT维度中产生负面OBB修正（为对手提供了额外的链接素材路径）。提取规则：从effect_text中检测token的放置位置——含"在双方场上"→target_owner=BOTH；含"在对方场上"→target_owner=OPPONENT；默认→target_owner=SELF。在scope解析中，SS_TOKEN原子的source_locations从"从手卡/卡组/墓地/除外区"特召到"场上(token zone)"→source_location_discount=1.0（token不以手卡/墓地等常规区域为源）。 |

**特殊召唤时的初始表示形式（battle_position·新增）**：
若效果文本指定了特殊召唤的表示形式（如"守备表示特殊召唤"、"里侧守备表示特殊召唤"），在对应的 SPECIAL_SUMMON 原子中设置 `battle_position` 字段：
- "守备表示特殊召唤" → battle_position = FACEUP_DEFENSE
- "里侧守备表示特殊召唤" → battle_position = FACEDOWN_DEFENSE
- "攻击表示特殊召唤" → battle_position = FACEUP_ATTACK（默认）
- 无指定 → battle_position = None（默认攻击表示）

battle_position 对 ICP 的影响：
- FACEUP_DEFENSE → value ×0.95（守备表示不能直接攻击，战略灵活性略降）
- FACEDOWN_DEFENSE → value ×0.90（里侧表示信息隐藏有战术价值，但不能立即使用效果）
- 在 TI 匹配和 trait_synergy 中，battle_position 可作为匹配条件（如"以守备表示特殊召唤时触发"的效果）

提取正则：`守备表示特殊召唤` / `里侧守备表示特殊召唤` / `攻击表示特殊召唤`

**"无视召唤条件"修饰器**：
若效果文本含"无视召唤条件"（如"从卡组把1只「XX」无视召唤条件特殊召唤"），该 SPECIAL_SUMMON 原子的 value 额外 × 1.5（绕过常规出场手续的价值加成）。
该修饰器对应的 rider 枚举值为 `RIDER_IGNORE_SUMMON_COND`，在 ICP 聚合时作为额外乘数应用，而非负向扣分。
常见场合：从卡组/墓地直接拖出需要仪式召唤、融合召唤、同调召唤等正规手续的怪兽。
提取正则：`无视召唤条件`。

**P41-8新增·RIDER_IGNORE_SUMMON_COND 冗余检测**：

部分场景中，"无视召唤条件"修饰器的 ×1.5 加成可能是虚高的——当目标怪兽本就可以正常特召（无召唤条件限制）时，"无视召唤条件"是冗余的。如灵魂鸟神-彦孔雀的效果①"从手卡把1只4星以下的灵魂怪兽无视召唤条件特殊召唤"——若目标灵魂怪兽本身没有"不能特殊召唤"限制，则×1.5加成无实质意义。

```
# === P41-8 RIDER_IGNORE_SUMMON_COND 冗余检测 ===
def adjust_ignore_summon_cond_bonus(atom, D):
    """检测RIDER_IGNORE_SUMMON_COND的实际必要性。
    若scope内的所有目标怪兽均无召唤条件限制，则将加成降级。"""
    if atom.rider != RIDER_IGNORE_SUMMON_COND:
        return atom.value
    
    target_cards = resolve_scope_to_cards(atom.scopes_groups, D)
    if not target_cards:
        return atom.value
    
    num_with_restriction = 0
    for target in target_cards:
        has_restriction = (
            target.monster_type in ["RITUAL", "FUSION", "SYNCHRO", "XYZ", "LINK"]
            or getattr(target, 'cannot_be_special_summoned', False)  # P42更新：使用Card对象标记位替代字符串匹配
            or getattr(target, 'cannot_be_normal_summoned', False)
            or "才能从额外卡组特殊召唤" in target.effect_text
            or "必须用.{0,10}才能特殊召唤" in target.effect_text
        )
        if has_restriction:
            num_with_restriction += 1
    
    ratio_restricted = num_with_restriction / len(target_cards)
    
    # 根据受限比例调整加成
    if ratio_restricted >= 0.8:
        return atom.value  # 保留×1.5
    elif ratio_restricted >= 0.5:
        atom.value *= (1.35 / 1.5)  # 等效×1.35
    elif ratio_restricted >= 0.2:
        atom.value *= (1.15 / 1.5)  # 等效×1.15
    else:
        atom.value *= (1.05 / 1.5)  # 等效×1.05
    return atom.value
```

**示例（灵魂鸟神-彦孔雀效果①后段）**：scope="4星以下的灵魂怪兽"（ABILITY:SPIRIT）。D中下级灵魂怪兽（巫鹤/忍鸦/传鸠）均有"不能特殊召唤"限制→100%受限→保留×1.5。若scope为泛用"4星以下怪兽"且D中无限制怪兽占多数→加成降级。

**复合来源处理**：若效果从多个位置均可特召（如"从手卡·墓地"），使用概率加权和计算来源价值（而非简单取 max，见 §3.1 复合来源取值规则）。SS_SELF_FROM_HAND_GY 的 value = 0.4×SS_SELF_FROM_HAND + 0.6×SS_SELF_FROM_GY = 0.4×0.8 + 0.6×1.5 = 1.22（以卡在墓地概率 0.6 加权，体现互补性）。注：旧版使用 max 取值 1.5 高估了复合来源的便利性，新版使用概率加权更准确。在无 D 数据时，默认复合来源中各位置等权取平均值。

区分"自身特召"和"他者特召"的方法：
- 效果文本中出现 "这张卡可以...特殊召唤" → SS_SELF
- 效果文本中出现 "特殊召唤1只「非自身」..." → SS_OTHER
- 若"特殊召唤"的主语是自身卡名 → SS_OTHER（召唤别的卡）
- 若主语是"这张卡" + 特殊召唤 = 指向自身 → SS_SELF

数量提取：匹配 "(\d+)只" 或 "最多(\d+)只"。

**E2. 正规召唤（FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON）**

判定边界：效果文本中含"融合召唤"/"同调召唤"/"超量召唤"/"链接召唤"，且该召唤是**正规召唤手续**（与"无视召唤条件从额外卡组特殊召唤"根本不同）。

区别于普通 SPECIAL_SUMMON：
- 普通 SS_FROM_EXTRA_DECK 价值 2.2 的前提假设是"绕过正规召唤手续"
- 正规融合/同调/超量/链接召唤**不绕过任何手续**——召唤的怪兽正规出场，素材从指定来源消耗
- 素材消耗是资源转化而非纯消耗——素材送去墓地/除外后仍可触发墓地/除外效果

| 子类型 | 基准价值 | 说明 |
|--------|---------|------|
| FUSION_SUMMON | 1.8 | 融合召唤：效果文本含"融合召唤"且不含"无视召唤条件"。自身作为"融合魔法"使用，从手卡·场上（或其他指定来源）消耗素材，把1只融合怪兽正规出场。价值低于普通 SS_FROM_EXTRA_DECK(2.2)，因为（1）不绕过正规手续；（2）素材从手卡·场上消耗是实实在在的资源转化 |
| SYNCHRO_SUMMON | 1.8 | 同调召唤：类似融合，素材消耗 + 需要调整怪兽配合 |
| XYZ_SUMMON | 2.0 | 超量召唤：素材不送墓而是叠在下方（可作为弹药再利用），价值略高 |
| LINK_SUMMON | 1.8 | 链接召唤：素材直接送墓，价值同融合/同调 |

**素材消耗建模**（COST_FUSION_MATERIAL / COST_SYNCHRO_MATERIAL 等）：
- 详见 §3.2.2 费用原子新增条目
- 每消耗1只场上怪兽作为融合/同调/链接素材 → -1.5（介于解放 -2.0 和送墓 -1.0 之间）
- 每消耗1只手上怪兽作为融合素材 → -2.0（类似丢弃，但融合作战是资源转化非纯亏）
- 超量素材消耗 → -1.0（素材叠在下方可再利用，代价更小）
- 若素材从卡组取（如"从卡组把融合素材怪兽送去墓地"）→ 素材消耗扣分减半（素材来源成本更低）
- 素材消耗的数量从效果文本提取（如"自己的手卡·场上的怪兽作为融合素材"→ 默认2只，若文本含"1只"则对应修正）

**source_location_multiplier**：
- 正规召唤统一使用 `EXTRA_DECK_FORMAL = 1.2`（SS 专用表中 EXTRA_DECK 1.6 × 0.75，去除绕过手续的溢价）

**提取优先级**：
- 若效果文本含"融合召唤"且不含"无视召唤条件" → FUSION_SUMMON，source_locations = {EXTRA_DECK}（使用 EXTRA_DECK_FORMAL 乘数），同时从文本中提取素材来源范围
- 若含"同调召唤"且不含"无视召唤条件" → SYNCHRO_SUMMON，同理
- 若含"超量召唤"且不含"无视召唤条件" → XYZ_SUMMON，同理
- 若含"链接召唤"且不含"无视召唤条件" → LINK_SUMMON，同理
- 若含"无视召唤条件"且含以上关键词 → 视为普通 SS_FROM_EXTRA_DECK + RIDER_IGNORE_SUMMON_COND
- 判定优先于普通 SPECIAL_SUMMON：先检查是否满足正规召唤条件，再回退到 SS_FROM_* 分类

**FUSION_SUMMON 的 ICP 计分示例（至爱英雄 火焰翼侠 效果②）**：
```
FUSION_SUMMON基准价值 = 1.8
source_location_multiplier = EXTRA_DECK_FORMAL = 1.2
质量乘数 = MONSTER_CARD_TYPE("融合怪兽") = 0.75
素材消耗（默认2只场上怪兽） = (-1.5) × 2 = -3.0
speed_multiplier = spell_speed=2 → 1.3
timing_window = ON_BATTLE_DESTROYED → 0.35 × 1.5(主动触发) = 0.525
timing_word = WHEN(破坏时) → 0.85
frequency = HARD_OPT_PER_EFFECT → 1.0

atom价值 = 1.8 × 1.2 × 0.75 × 1.3 × 0.525 × 0.85 × 1.0 = 约 0.74
加上素材消耗 -3.0 → 净贡献 = 0.74 - 3.0 = -2.26

对比旧版（SS_FROM_EXTRA_DECK=2.2, EXTRA_DECK=1.6, 无素材cost）：
= 2.2 × 1.6 × 0.75 × 1.3 × 0.525 × 0.85 × 1.0 = 约 1.08（高估了约 4.3 倍，且忽略了素材消耗）
```

---

**E3. PLACE_CARD_TO_FIELD（将卡放置到场上·P23新增·G1）**

判定边界：将一张魔法/陷阱卡从手卡/卡组/墓地**直接放置**到魔法与陷阱区域（表侧表示或里侧盖放）。
- 区别于 SEARCH（将卡加入手卡——加入手卡不等同上场）
- 区别于 SPECIAL_SUMMON（将怪兽特殊召唤到怪兽区——怪兽上场）
- 区别于"发动"（ACTIVATE）——"放置"不进入连锁，不视为"发动"，不会被 ON_OTHER_CARD_ACTIVATE 响应
- "表侧表示放置"（face-up place）：卡正面朝上放置在魔陷区，其永续效果立即适用，不进入连锁
- "盖放"（set）：卡里侧放置在魔陷区，效果不适用，直到被翻开/发动

**子类型及基准价值**：

| 子类型 | 价值（每张） | 说明 |
|--------|------------|------|
| PLACE_FROM_DECK | 2.2 | 从卡组直接放置到场上（压缩卡组+直接上场，价值高于 SEARCH_FROM_DECK 的 1.5×1.3≈1.95） |
| PLACE_FROM_GY | 2.0 | 从墓地放置到场上（回收+直接上场，类似 RECOVER_TO_FIELD） |
| PLACE_FROM_HAND | 1.5 | 从手卡放置到场上（消耗手卡资源但直接上场） |
| PLACE_FROM_DECK_GY | 2.0 | 从卡组或墓地放置（复合来源，取概率加权和） |
| PLACE_FROM_HAND_DECK_GY | 1.9 | 从手卡·卡组·墓地三来源放置（取加权和，P(HAND)=0.25/P(DECK)=0.40/P(GY)=0.35，默认 ≈ 2.0×0.4 + 1.5×0.25 + 2.0×0.35 = 1.725） |

**placement_face_down_multiplier（P32新增·G3修复）**：
- PLACE 的最终 base_value 还需乘以放置方向折扣：
  - **"表侧表示放置"（face-up place）→ ×1.0**：永续效果立即适用，可当回合利用，无延迟
  - **"盖放"（set face-down）→ ×0.80**：卡里侧，当回合通常不能发动（除非有「当回合也能发动」类效果突破），需等待至下回合或通过特定效果翻转才可利用。此折扣反映延迟使用的机会成本（约20%折扣）
  - **"放置"（未指定表侧还是里侧）→ 从前后文推断若含"盖放"关键词→×0.80；若含"表侧表示"→×1.0；若无明确关键词→默认×0.90（保守折中）**
- 此折扣在 source_location_multiplier 之后、quality_multiplier 之前应用
- 示例：「星辰龙 天蝎龙」效果②「从卡组把1张「星辰」魔法·陷阱卡在自己场上盖放」→ base_value=2.2 × 0.80 = 1.76（反映盖放的延迟使用成本）

**source_location_multiplier**：
- 使用通用乘数表（同 SEARCH）：DECK=1.6, GY=1.5, HAND=0.8
- 复合来源使用概率加权和

**quality_multiplier**：
- PLACE 的目标是施放者自身的魔陷区（非去除），默认 quality=1.0（无范围不确定性——\"放置1张「XX」\"是确定目标）
- 若 PLACE 具有 scopes 约束（如 "从卡组把1张「字段」永续魔法表侧表示放置"）→ 使用对应 scope 的 quality_multiplier

**与 SEARCH 的语义差异（关键区分）**：
- SEARCH：卡加入手卡 → 需额外消耗通召/发动机会才能上场 → value_base ≈ 1.5
- PLACE：卡直接放置到场上 → 跳过"上手→再上场"的中间步骤 → value_base ≈ SEARCH × 1.3
- "直接上场"的便利性溢价反映在更高的 base_value 中
- SEARCH 的 search_precision_multiplier 不适用于 PLACE（PLACE 使用普通的 quality_multiplier 体系）

**提取正则（简体中文）**：
```regex
(从|在).{0,30}(表侧表示放置|里侧表示盖放|盖放|放置)
(自己的魔法与陷阱区域|自己的魔陷区|魔法与陷阱区域|场上)
```

**"表侧表示放置" vs "发动"的语义区分**：
- 文本含"表侧表示放置" → PLACE（不进入连锁，不视为发动）
- 文本含"发动"（activate）→ 不是 PLACE，而是通常的魔法/陷阱卡发动
- 放置后的卡"已经"在场上（永续效果立即适用），但"发动"是连锁上的一次操作

**示例（白色少女 效果①）**：
- "从自己的手卡·卡组·墓地把1张「真正之光」在自己的魔法与陷阱区域表侧表示放置"
- atom_type = PLACE_FROM_HAND_DECK_GY
- source_locations = {HAND, DECK, GY}
- base_value = 1.9（三来源加权）
- quality_multiplier = EXACT_NAME → (SEARCH语境) 0.90 / (SS语境) 0.85 → PLACE 采用 0.90（PLACE 的语义比 SS 更接近 SEARCH）
- source_location_multiplier = 0.25×0.8 + 0.40×1.6 + 0.35×1.5 = 0.20 + 0.64 + 0.525 = 1.365
- 贡献 ≈ 1.9 × 0.90 × 1.365 × 1.0(spell_speed=1) × 1.0(timing_window=1.0) × 1.0(frequency) = 2.335

---

**E4. RITUAL_SUMMON（仪式召唤·P45新增·GAP-2/DIV-1修复）**

判定边界：效果文本含"仪式召唤"。仪式召唤是一次**正规召唤手续**——怪兽被视为"正规出场"，之后可从墓地/除外区再次特殊召唤。此机制价值显著高于普通 SS_FROM_HAND（非正规出场）。

**基准价值（base_value）**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| SS_RITUAL_FROM_HAND | 1.8 | 从手卡仪式召唤。介于 SS_FROM_HAND(1.0) 和 SS_FROM_DECK(2.5) 之间——正规出场赋予可循环性（离场后可苏生），但不消耗卡组资源。仪式怪兽Lv8的出场通常需消耗场上2只Lv4下级（等价于-2 card advantage），仪式魔法本身提供+1场面（仪式怪兽出场），净CA≈-1 |
| SS_RITUAL_FROM_HAND_NO_SPELL | 2.0 | 从手卡仪式召唤且无需发动仪式魔法卡（如自身效果直接仪式召唤）。如巳剑之勾玉bullet2——自己充当仪式魔法，跳过"需要特定仪式魔法在场/在手"的限制。额外溢价+0.2（绕过仪式魔法的卡位成本和检索约束） |
| SS_RITUAL_FROM_DECK | 2.2 | 从卡组仪式召唤（如"仪式之准备"类效果）。价值接近 SS_FROM_DECK(2.5)——从卡组直接拉怪+正规出场 |

**source_location_multiplier**：
- SS_RITUAL_FROM_HAND → HAND=0.8
- SS_RITUAL_FROM_HAND_NO_SPELL → HAND × 1.10 = 0.88（绕过仪式魔法限制的额外便利性）
- SS_RITUAL_FROM_DECK → DECK=1.6

**仪式素材来源限制修正（P45新增·DIV-4修复）**：
当仪式召唤的素材来源被限定为"仅场上"（而非标准"手卡·场上"）时，ISD额外×0.85（需场上先有怪 vs 手卡+场上双来源的标准仪式路径）。此修正在 ISD 计算中应用（见§4.1.1 ritual_source_restriction），而非在ICP的base_value中——素材来源限制影响的是"出场难度"而非"出场后的价值"。

**质量乘数（quality_multiplier）**：
使用 scope 体系——若仪式召唤限定特定字段/卡片类型（如"「巳剑」仪式怪兽"），则 scope=[ARCHETYPE="巳剑", MONSTER_CARD_TYPE="仪式"]。quality = ARCHETYPE(0.65) × MONSTER_CARD_TYPE(0.75) × AND_compact_penalty(0.95) = 0.463。

**提取优先级**：
- 先检测文本是否含"仪式召唤"且不含"无视召唤条件" → RITUAL_SUMMON
- 若含"仪式召唤"+"从手卡"且该卡自身是速攻魔法/通常魔法（自身充当仪式魔法）→ SS_RITUAL_FROM_HAND_NO_SPELL
- 若含"仪式召唤"+"从卡组" → SS_RITUAL_FROM_DECK
- 判定优先于普通 SPECIAL_SUMMON：先检查是否满足仪式召唤条件，再回退到 SS_FROM_* 分类

**与 SPECIAL_SUMMON 的消歧**：
| 维度 | RITUAL_SUMMON（新增） | SPECIAL_SUMMON sub_type=SS_FROM_HAND（旧） |
|------|---------------------|------------------------------------------|
| base_value | 1.8~2.0 | 1.0 |
| 正规出场 | ✓（可循环苏生） | ✗ |
| 可循环性建模 | 离场后ISD提升（可被苏生） | 无 |
| 估值偏差 | 基准值 | 低估约80% |

---

**F. 去除（REMOVAL）**

判定：将对方场上的卡从场上移除。

子类型及基准价值：

| 子类型 | 价值（每张） | 说明 |
|--------|------------|------|
| DESTROY | 2.0 | 破坏（触发遗言，可被代破） |
| **RULE_DESTROY** | **2.5** | **（P50新增·ARCH-1）规则破坏**：由游戏规则而非效果触发的破坏（如"没有场地魔法→这张卡破坏"）。不进入连锁，不可被代破（DESTROY_SUBSTITUTE），不可被"不会被效果破坏"免疫。base_value=2.5高于普通DESTROY(2.0)因为规则破坏更难防御，但不适用于"被XX破坏时"的遗言触发——产生此破坏的不是任何"效果"或"战斗"。提取条件：文本含PASSIVE_CONDITIONAL_SELF_DESTROY触发条件且is_rule_destroy=True。若C是自身→target_owner=OWN（己方损失），价值应用§3.4.1的设计性负面扣分模型 |
| BANISH | 2.5 | 表侧除外（绕过破坏抗性，不触发破弃遗言，可被除外回收触及） |
| BANISH_FACEDOWN | 3.2 | 里侧表示除外（无法被绝大多数回收卡触及，实质永久移除） |
| BOUNCE | 1.5 | 弹回手卡（不消灭，对方可再出） |
| SELF_RETURN_TO_HAND | -2.5 | **（P41-4新增）**自身因效果回到持有者手卡——非cost/惩罚，而是效果结算导致的自身位置变更。此原子类型建模的语义是：效果中包含"这张卡回到持有者手卡"的负收益组件，与同一效果中的正面产出（如SS_TOKEN）构成净收益计算。base_value=-2.5 的推理：(1) 失去场面存在——场上ATK/DEF战力消失；(2) 对手获得信息——卡回到手卡后对方可见；(3) 再出场成本——需要重新支付召唤条件/费用。此值介于SELF_BOUNCE(-2.0，作为cost)和SELF_BANISH(-3.5)之间——回手比直接被除外温和（可重新出场，且对手无法除外的保护），但比作为cost的暂时回手严重（cost回手有直接回报，而效果回手是"被动损失"）。提取正则：`(?:这张卡|此卡)(?:回到持有者手卡|返回手卡|回到手卡)` 且 不含cost关键词（"发动"+"才能"的cost句式）。与SELF_BOUNCE（P节·自我空场惩罚）的区别：SELF_BOUNCE是支付代价（"把自己场上1张卡回到手卡才能发动"）→ 计入cost扣除；SELF_RETURN_TO_HAND是效果本身导致的自身回手（"这张卡回到持有者手卡，那之后..."）→ 作为负收益原子计入ICP净收益模型。在§3.4.1设计性负面效果净收益建模中，SELF_RETURN_TO_HAND与SS_TOKEN等正收益原子形成"付出→回报"的资源转换链条。在TI匹配中，自身回手触发ON_RETURNED_TO_HAND事件供D中其他卡响应（如"灵魂的圆环"等监听回手事件的卡）。OCG规则确认：卡面文本含"发动"的灵魂怪兽回手效果是**进入连锁的诱发效果**（非规则处理），应正常触发ON_RETURNED_TO_HAND |
| SPIN | 1.8 | 弹回卡组（比回手更狠，需再检索） |
| SPIN_TO_BOTTOM | 1.9 | 弹回卡组最下方（比随机弹回可控性略高） |
| SEND_TO_GY | 2.0 | 送墓（非破坏，不触发"被破坏时"遗言） |
| TRIBUTE | 2.5 | 解放（不受效果影响也挡不住） |
| TAKE_CONTROL_FROM_OPPONENT | 2.5 | 从对方夺取怪兽控制权（去除+自己得一只） |
| GIVE_CONTROL_TO_OPPONENT | -0.5 | 将自己场上怪兽控制权转移给对方（战术性负面/交换效果，可配合回收卡转正） |
| EQUIP_OPPONENT | 1.5 | 当装备卡吸收（软去除） |
| EQUIP_FROM_FIELD_TO_SELF | 1.0 | **（P29新增·缺口2修复）**将场上已存在的特定装备魔法卡装备到自身。非"从手卡/卡组/墓地获取新装备"，而是将已经存在于场上的装备卡转移到自身作为装备卡。本质上是从场上获取一张已发动的装备卡的控制/附着权。战术价值：(1) 将自身指定装备卡从其他怪兽处夺来（集中资源）；(2) 若该装备卡对大多数怪兽是负面的（如"打火石"令装备怪兽不能攻击+ATK-300），则此操作的净价值取决于自身是否能免疫/转化该负面效果 → 参见 §3.2.1 H 中 UNAFFECTED_BY_SPECIFIC_CARD 的联动加分。提取正则：`可以给这张卡装备`（简化模式，指代将已存在于场上的装备卡重新装备到自身）。若文本含"从手卡/卡组/墓地"+"装备"→ 不是此类型（那是 SPECIAL_SUMMON 或 SEARCH 的变体）。区别于 PLACE_CARD_TO_FIELD（将卡从手卡/卡组/墓地首次放置到魔陷区）和 EQUIP_OPPONENT（将对方怪兽作为装备卡软去除） |
| EQUIP_TRANSFER | 1.5 | **（P29新增·缺口2修复）**将本卡已装备的装备卡重新装备/转移到场上另一只怪兽。这是一个**战术性操作**——可主动将装备卡在怪兽间移动。根据目标怪兽的归属不同，价值分化：**给己方怪兽**→ 传递装备增益（如战斗破坏免疫），价值 ≈ 1.2（传递正收益需双方均有利用能力）；**给对方怪兽**→ 施加负面装备（如打火石的不能攻击+ATK-300），等价于 ATTACK_LOCK_TARGET(1.2)+ATK削弱(0.3) = 1.5。框架通过 target_owner 字段区分：target_owner=OWN（给己方）→ value=1.2；target_owner=OPPONENT（给对方）→ value=1.5。默认 target_owner 从文本推断——若文本仅写"给场上存在的1只表侧表示怪兽"（无归属限定）→ target_owner=ANY_MONSTER，value=max(1.2, 1.5)=1.5（取最优方向）。提取正则：`可以把这张卡装备的(\d+)张「([^」]+)」给场上存在的(\d+)只表侧表示怪兽装备`。此操作同时有双重效果：(1) 解除本卡的装备状态（保护可能随之消失，见 §6.3 VUL 条件性保护建模）；(2) 为另一只怪兽施加装备卡的全部效果（正面或负面）。在 TO 匹配（§5.3）中，EQUIP_TRANSFER 触发 ON_EQUIPPED 事件（框架新增的事件类型） |
| SET_IN_SLOT | 1.2 | 里侧表示放置（不是真正去除） |

**P44新增·GAP-3A修复 — opponent_self_select_discount（对方自选减值模型）**：

当去除效果的执行方是对方（如"对方必须从自身的手卡·额外卡组·场上·墓地把合计8张卡除外"），即去除目标由对方选择而非发动方选择时，实际战术价值显著低于"由发动方选择"的等价去除。对方会优先选择对自己最不重要的卡（多余的场地、已用完的永续魔陷、手卡中的废件等），实际造成的战术损害远低于最优选择。

```
# === P44-GAP-3A opponent_self_select_discount ===
# 对"对方选择/对方自身/对方必须从自身"等对方自选语义建模

opponent_self_select_patterns = [
    r'对方(必须)?从(自身|自己)的',   # "对方必须从自身的手卡·额外卡组·场上·墓地"
    r'对方(必须)?选',               # "对方选X张卡除外"
    r'由对方(选择|挑选)',            # "由对方选择X张卡除外"
    r'对方(把|将).{0,10}自身选',     # 变体
]

# 折扣值：根据去除数量、涉及区域数和是否强制分档
# 基础折扣：对方自选 ≈ 由发动方选择的 55%~70% 价值
# - 区域越浅（场上>手卡>额外>墓地），对方越容易弃置不重要的卡 → 折扣更重
# - 涉及区域数越多，对方可选择"最不痛"区域的空间越大 → 折扣更重

def compute_self_select_discount(N_cards, zones, is_mandatory):
    # N_cards: 需去除的卡数量
    # zones: 涉及的区域集合 {HAND, EXTRA_DECK, FIELD, GY}
    # is_mandatory: 是否强制（"必须"=True, "可以"=False）
    
    base_discount = 0.65  # 基础：对方自选 ≈ 65% 价值
    
    # 区域数修正：区域越多，对方选择空间越大
    zone_penalty = min(0.15, (len(zones) - 1) * 0.05)
    # 1区域→0, 2区域→-0.05, 3区域→-0.10, 4区域→-0.15
    base_discount -= zone_penalty
    
    # 强制修正："必须"使折扣更轻（对方无法完全规避），"可以"使折扣更重
    if is_mandatory:
        base_discount += 0.05  # 强制→对方必须选够数量，无法完全避免
    else:
        base_discount -= 0.05  # 可选→对方可少选或不选
    
    base_discount = max(0.40, min(0.75, base_discount))
    return base_discount

# 示例（八云断巳剑）：N=8, zones={HAND,EXTRA_DECK,FIELD,GY}=4, is_mandatory=True
# base_discount = 0.65 - 0.15 + 0.05 = 0.55
# opponent_self_select_discount = 0.55
```

**opponent_self_select_discount 的应用时机**：在计算去除原子的ICP贡献时，先计算标准价值（base_value × N × quality × timing × freq × 非取对象加成等全部标准乘数），再额外乘以 opponent_self_select_discount。此折扣在标准质量乘数体系（§3.3）的**外部**——它反映的是"选择权在对方"导致的决策层价值折损，而非目标池收窄。

**与取对象/非取对象的交互**：对方自选的BANISH通常是不取对象的（对方在效果处理时选择），但由于选择权在对方，非取对象的常规优势（×1.3）被大幅削弱——对方本来就不需要保护特定卡。建议对对方自选效果：若判定为非取对象→非取对象加成从×1.3降为×1.05（仅微量加成，反映"对方无法通过改变目标卡的位置规避"这一微弱优势）。

**与大规模去除边际递减的交互**（见下条）：opponent_self_select_discount与removal_diminishing_factor是乘法关系——先计算边际递减后的有效价值，再乘以对方自选折扣。复合总折扣 = removal_diminishing_factor × opponent_self_select_discount。

| 来源 | N | 区域数 | 强制 | self_select_discount |
|------|---|--------|------|---------------------|
| 八云断巳剑 | 8 | 4 | ✓ | 0.55 |
| 对手选择单张 | 1 | 3 | ✓ | 0.65（保守） |
| 对手选择2张 | 2 | 2 | ✗ | 0.55 |

**P44新增·GAP-3B/DIV-3修复 — removal_diminishing_factor（大规模去除边际递减模型）**：

当去除数量N≥4时，线性加和（N × base_value）严重高估实际价值。前几张（1-3张）去除关键卡价值最高，后续卡（4-8张及更多）去除的是废件/已使用资源，边际价值递减。

```
# === P44-GAP-3B removal_diminishing_factor ===
# 适用于所有REMOVAL子类型（DESTROY/BANISH/BOUNCE/SPIN/SEND_TO_GY等）
# 当单次效果去除N张卡时，总价值不是N×base_value，而是：
# effective_value = Σ_{i=1}^{N} base_value × diminishing_factor(i)

def diminishing_factor(i, removal_type='BANISH'):
    """
    第i张卡的边际价值保留率。
    前3张（i≤3）：全价——去除对方核心卡的边际价值最高
    第4-6张：逐渐递减——对方场上剩余的重要性下降
    第7+张：大幅递减——对方只剩废件
    """
    if i <= 3:
        return 1.0  # 全价
    elif i <= 6:
        return max(0.3, 1.0 - 0.15 * (i - 3))
        # i=4: 0.85, i=5: 0.70, i=6: 0.55
    else:
        return max(0.15, 1.0 - 0.15 * 3 - 0.20 * (i - 6))
        # i=7: 0.35, i=8: 0.15（接近废件价值）

# 简化等效乘数（可直接应用而非逐张累加）：
# N=1: 1.0, N=2: 1.0, N=3: 1.0, N=4: 0.962, N=5: 0.91, N=6: 0.85, 
# N=7: 0.78, N=8: 0.70, N=10: 0.60

# 对八云断巳剑（N=8, BANISH）：
# effective_N = 1.0+1.0+1.0+0.85+0.70+0.55+0.35+0.15 = 5.60（等效果8张）
# removal_diminishing_factor = 5.60 / 8 = 0.70
# 即 8×base_value × 0.70 而非 8×base_value
```

**边际递减的去除类型差异化**：不同去除类型的递减曲线略有不同：
- BANISH/DESTROY（不可逆去除）：递减曲线如上——目标卡确实被移除
- BOUNCE（弹回手卡）：递减更慢——对方可重新使用弹回的卡，前张和后张的价值差更小。diminishing_factor(i) 从i=5开始递减（而非i=4），下降斜率减半
- SEND_TO_GY（送墓）：同BANISH（送墓同样不可逆，但墓地可回收→曲线与BANISH近似）

**与opponent_self_select_discount的复合**：
```
# 八云断巳剑的BANISH价值计算：
# 标准：8 × 2.5 = 20.0（线性高估）
# 修正后：8 × 2.5 × removal_diminishing_factor(0.70) × opponent_self_select_discount(0.55)
#        = 20.0 × 0.70 × 0.55 = 7.70
# 再乘以其他标准乘数（quality, timing, freq等）得到最终ICP贡献
```

**与§3.4.1设计性负面效果净收益模型的联动**：当同一效果中大规模去除是"正收益"组件时，设计性负面效果（如八云断巳剑的极端费用）是"付出"组件。两者的净收益比值（EFF维度）因removal_diminishing_factor的修正而更准确地反映"极端高成本-高产出卡"的实际性价比——修正后BANISH价值从20.0降至7.70，EFF比值从20.0/6.0=3.33降至7.70/10.4=0.74，从"高性价比终端"变为"资源严重亏损的赌博性卡"，符合OCG实际对局体验

**DESTROY 的 owner 维度（P20修复）**：
DESTROY 原子新增 `target_owner: Enum` 字段，区分破坏对象的所有者：
- `OPPONENT`：仅破坏对方卡 → 价值 ×1.0（纯正收益，默认）
- `OWN`：仅破坏自己卡 → 价值 ×0.0（己方破坏实为资源消耗，不计为正收益；除非 D 中有可被破坏触发的正面遗言效果，则价值 ×0.3 作为"可控遗言触发"补偿）
- `BOTH`：双方对称破坏（如"双方的灵摆区域的卡全部破坏"）→ 价值 = 对方破坏收益 + 己方破坏代价
  - 对方破坏：同 OPPONENT 的正常 DESTROY 收益
  - 己方破坏：默认 value=0（若无遗言补偿则为净损失），若己方被破坏的卡有正面遗言 → value=0.3×张数
  - 对称惩罚已在 symmetry_multiplier (§3.4, ×0.80) 中应用
  - 提取规则：效果文本含"双方"且 DESTROY 作用的 scope 涵盖双方 → target_owner=BOTH
  - 提取正则：`双方.{0,10}(全部|所有|破坏)` → BOTH；`自己场上.{0,10}破坏` → OWN；默认 → OPPONENT

**P48新增·DESTROY_MASS/BOUNCE_MASS全体去除原子类型（INFRA-5/GAP-4修复）**：当效果文本含"全部"关键词时（如"对方场上的怪兽全部破坏"），去除作用域覆盖对方场上全体怪兽，不再使用quantity=99的legacy回退。分别映射为独立原子类型：
- `DESTROY_MASS`：base_value=3.5（单张去除×1.75，反映全体破坏的战略价值高于单张），使用期望值模型 quantity=3（一般对方面场上2~4只怪兽，取中位3）
- `BOUNCE_MASS`：base_value=3.2（全体弹回），quantity=3，target_owner="OPPONENT"
  - **P51-FIX-1·BOUNCE_MASS按目标卡片类型区分默认quantity**：全体弹回的默认quantity应按目标的卡片类型动态调整，而非固定为3（原值基于"对方场上怪兽期望数"假设）：
    - 目标为**S/T-only**（如"对方场上的魔法·陷阱卡全部回到持有者手卡"）→ quantity=2.5。比怪兽-only更低，因：(1) S/T卡常以里侧形式存在于场上，实际可见/可确认的S/T期望数低于怪兽；(2) 里侧S/T被弹回后对方可立即重新盖放（战略价值折扣×0.7，对方"免费重置使用时机"）
    - 目标为**Monster-only**（如"对方场上的怪兽全部回到持有者手卡"）→ quantity=3.0（默认值，与原值一致）
    - 目标为**S/T+Monster**（如"对方场上的卡全部回到持有者手卡"）→ quantity=5.0（怪兽+S/T期望总数）
    - 目标含**灵摆区**（对方灵摆卡组）→ quantity自动+2（双刻度永远在场，额外增加2张弹回期望）
    - **里侧S/T弹回折扣**：若scope中包含SPELL/TRAP且不含"表侧表示"限定→弹回quantity中含里侧S/T部分→该部分quantity×0.7折扣（对方可重新盖放立即使用，战略价值下降30%）
  - 适用范围：~100+张使用"全部回到手卡"/全体弹回效果的卡片。详见§3.3 removal_diminishing_factor中S/T vs Monster的区分处理 |（合并处理）：当"全部"+"除外"→BANISH原子×quantity=3
与DESTROY/BANISH/BOUNCE的区别：单张去除使用固定quantity=1，全体去除使用期望quantity=3并通过独立base_value反映战略溢价。两个维度共同作用：(1) base_value更高（3.5 vs 2.0，+75%战略溢价）；(2) quantity从1变为3（覆盖更多目标）。净价值 ≈ 3.5×3×quality × timing × freq ≈ 比单张去除高约5倍，合理反映全体去除的场面影响力

**P48新增·响应型去除检测 is_responsive_removal（GAP-8修复·P56扩展）**：当去除效果在对方发动卡/效果时作为响应发动（如"对方把怪兽的效果发动时，以那只怪兽为对象才能发动。那只怪兽破坏"），标记is_responsive_removal=True。此标记触发：(1) base_value×1.25溢价——响应型去除具有打断对方展开的战略价值；(2) timing_window受ON_OTHER_CARD_ACTIVATE约束（0.40×sub_type折扣）。检测正则：`(?:对方|其他卡).{0,15}(?:怪兽|的效果|魔法|陷阱).{0,10}(?:发动|召唤).{0,10}才能发动.{0,10}(?:那只|那些)怪兽破坏`。**P56扩展（ARCH-2）**：正则从仅检测"对方"扩展为同时检测"其他卡"——当去除效果的触发主语为"其他卡"（如马格努姆效果②"其他卡的效果发动时，从自己墓地把1张「融合」魔法卡除外，以场上1张卡为对象才能发动。那张卡破坏"），"其他卡"包含对方但不限于对方，该效果同样可在对方回合作为响应型去除使用→应获得is_responsive_removal溢价。与TriggerSubjectClassifier（P56-ARCH-2）的一致性：OTHER主语→spell_speed=2（可在对方回合发动）→DB维度中is_responsive_removal=True。影响范围：~30+张使用"其他卡"作为触发主语并含去除原子的Quick Effect怪兽 |

**P48-FIX-6·被动被破坏不应提取为主动DESTROY原子**：当效果文本中的"破坏"出现在被动语态"被...破坏"中时（如"这张卡被卡的效果破坏送去墓地时"），此"破坏"描述的是C自身被破坏的事件，而非C对目标的主动去除动作。DESTROY原子提取应跳过纯被动破坏上下文，防止浮游/遗言类卡片被虚假高估。检测规则：(1) 若文本匹配 `被.{0,10}破坏` 模式→识别为被动破坏；(2) 检查是否同时存在主动去除指示词（`(?<!被)(?:选|选择|把|将|那些|那张|对方场上|自己场上).{0,10}破坏`）；(3) 若仅有被动破坏而无主动去除指示词→跳过DESTROY原子提取。若同时既有被动被破坏又有主动去除（如"这张卡被破坏时，选对方场上1张卡破坏"）→保留主动DESTROY原子。此修正确保薰风松鼠等仅含被动措辞的浮游卡不被错误附加base_value=2.0的DESTROY原子 |

**GIVE_CONTROL_TO_OPPONENT 提取规则**：
- 中文模式：`控制权移给对方` / `控制权交给对方` / `得到...的控制权`（主语为自己怪兽转移给对方时）→ GIVE_CONTROL_TO_OPPONENT
- 区分方法：检查主语——若"自己场上"的怪兽控制权"移给对方" → GIVE_CONTROL；若"对方场上"怪兽"得到控制权" → TAKE_CONTROL_FROM_OPPONENT
- 战术价值：配合"洗脑解除"等回收卡、将负面怪兽（如熔岩魔神）送对方、触发离场/转移效果。默认价值 -0.5（纯"送出"无回报时为负），但在特定卡组中可转为正收益

**BANISH_FACEDOWN 提取规则**：
文本含"里侧表示除外" → BANISH_FACEDOWN
文本含"除外"但不含"里侧表示" → BANISH（表侧除外，默认）

**SPIN_TO_BOTTOM 提取规则**：
文本含"回到卡组最下面" / "返回卡组最下方" → SPIN_TO_BOTTOM

**P56新增·FIX-2·RETURN_TO_DECK位置子类型（TOP/BOTTOM/RANDOM）**：
RETURN_TO_DECK原子类型新增`return_position: Enum`字段（TOP/BOTTOM/RANDOM），区分回卡组的不同物理位置。三种位置的战术语义差异：
- `TOP`（回卡组最上方）：卡被放置到卡组物理最顶部，玩家知道其精确位置。资源价值×0.75（下次抽卡时必定抽到→等效于"延迟检索"）。提取正则：`回到卡组最上面`/`返回卡组最上方`/`在卡组最上面放置`。
- `BOTTOM`（回卡组最下面）：卡被移至一个稳定不可立即获取的缓存区，除非卡组被大幅操作（检索/抽牌/送墓等洗牌），否则长期无法再使用。资源价值×0.45（"半永久回收但暂时不可用"）。可被"从卡组最下面抽卡"或"卡组反转"效果利用。提取正则：`回到卡组最下面`/`返回卡组最下方`。
- `RANDOM`（随机洗回/默认值）：卡被洗入卡组后位置随机。资源价值×0.60（回归可获取资源池但时机不确定）。

影响范围：~100+张使用回卡组位置的卡片。马格努姆效果①"回到卡组最下面"→BOTTOM→回收价值=0.80(base)×0.45(BOTTOM折扣)=0.36。注意：SPIN_TO_BOTTOM（§3.2.1 F去除表）是独立的去除原子类型（适用于将对方卡弹回卡组最下方），与RETURN_TO_DECK的BOTTOM位置子类型（适用于己方回收卡片）是两个不同原子——前者是去除行为的精细化，后者是回收行为的精细化。

若去除为**非取对象**（文本中无"以...为对象"），× 1.3。

若去除为**不取对象**但非"选"（如"对方场上的怪兽全部破坏"），× 1.5（整场去除加成）。

"取对象"判断：
- 含 "以...为对象" / "选择...为对象" / "target" → 取对象
- 含 "选" 但不含 "为对象" → 需看 OCG 裁定。简化处理：若"选"出现在效果文本（非费用文本）中且后续是单张/单只 → 取对象。若"选"之后是"全部"→ 不取对象。若"选X张"且无"为对象" → 默认为取对象（保守估计）。
- **（P41-3新增·非取对象"选...回"模式修复）**："选...回到手卡" / "选...回到卡组" / "选...回到持有者手卡" / "选...回到持有者卡组"——这些模式在OCG裁定中通常是**不取对象**效果。玩家在效果处理时才选择目标（不进入取对象声明环节），与"以...为对象"的预处理选择不同。修复规则：当效果文本匹配 `选.{0,20}(回到手卡|回到卡组|回到持有者手卡|回到持有者卡组)` 且不含"以...为对象"关键词时，判定为不取对象 → `is_targeting = False`，应用 ×1.3 非取对象加成。此修复将之前保守估计（误判为取对象）修正为正确的OCG裁定，约提升ICP去除可靠性23%。注意：(1) 此模式**仅适用于**"选...回到"（弹回类去除），不适用于"选...破坏"（破坏通常取对象）；(2) "选...破坏"仍保持保守取对象判定；(3) 若效果文本同时含"以...为对象"和"选"→ "以...为对象"优先（取对象）。具体提取正则：`选.{0,20}(回到手卡|回到卡组|回到持有者手卡|回到持有者卡组)` 且 不含 `以.{0,10}为对象` → is_targeting=False
- **（P45新增·"才能发动。选"非取对象扩展）**：当"选"紧跟在"才能发动。"之后（如"才能发动。选那之内的攻击力2000以上的1只怪兽，那个效果无效并破坏"），此"选"是效果处理的一部分（不取对象），而非发动前的对象声明。扩展P41-3修复的范围：正则 `才能发动[。．.]选.{0,30}(怪兽|卡)` 且不含"以...为对象"→ is_targeting=False。注意区分"才能发动。以...为对象"（取对象，"以"是对象声明标志）和"才能发动。选..."（不取对象，"选"是效果处理中的选择）。约30张卡片受此修复影响
- **战斗对象指代（特殊规则）**：若效果在战斗相关触发（ON_DAMAGE_STEP / ON_BATTLE_DAMAGE / ON_ATTACK_DECLARED）中，文本含"那只怪兽"→ 这是指代已确定的战斗对象，**不取对象**。战斗已经确定了攻击对象和攻击目标，战斗破坏效果不以"选择对象"的方式运作（OCG规则：战斗破坏效果不取对象）。此规则防止误将战斗破坏判定为取对象。
- **（P35新增·ISSUE修复）取对象"可选择性"溢价与scope窄化的交互折扣**：取对象效果的价值部分来自其可选择性（在场上所有可选目标中挑最优），但当scope含BATTLE_POSITION约束（如"场上守备表示存在的1只怪兽"）时，可选目标池显著缩小（守备表示约减半）。此时取对象的非取对象加成（×1.3）应部分折扣：(1) 若scope含BATTLE_POSITION且quality_multiplier ≤ 0.80 → 取对象非取对象加成从×1.3降为×1.15（折扣约12%，对应目标池约减半的可选择性损失）；(2) 若scope含BATTLE_POSITION_FACEDOWN_DEFENSE（最窄，×0.65）→ 加成降为×1.05（极窄目标池，几乎无选择性溢价）。此折扣与BATTLE_POSITION scope自身的quality_multiplier是乘数叠加关系——quality_multiplier反映"能找到目标的概率"，此折扣反映"在有限池中选择最优目标的空间"。判定流程：在atom.is_targeting=True且scope含BATTLE_POSITION时，自动查询scope的quality_multiplier，若≤0.80则应用对应的取对象加成折扣

**G. 无效（NEGATION）**

子类型：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| NEGATE_ACTIVATION | 3.0 | 无效发动（卡被无效后送墓，不计算为场上发动） |
| NEGATE_ACTIVATION_AND_DESTROY | 3.5 | 无效并破坏 |
| NEGATE_SUMMON | 3.5 | 无效特殊召唤（如"那次特殊召唤无效，那只怪兽破坏"）。**区别于 NEGATE_ACTIVATION（无效卡的发动）**：召唤本身不是"发动"行为，而是召唤行为。NEGATE_SUMMON 反制的是"召唤"这一动作，而非"卡的发动"。在 OCG 规则中两者窗口不同（召唤之际 vs 卡发动之际），但战术价值相近。提取：文本含"那次特殊召唤无效"+"破坏"→ NEGATE_SUMMON。NEGATE_SUMMON 的基础价值与 NEGATE_ACTIVATION_AND_DESTROY 相同（3.5），因为无效+破坏的组合价值等价。若仅含"无效"不含"破坏"→ 价值降至 2.5（相当于 NEGATE_EFFECT 等级） |
| NEGATE_EFFECT | 2.5 | 仅无效效果（卡仍留在场上）——**默认值**，适用于含持续时间关键词（如"直到回合结束时"）的临时无效 |
| NEGATE_EFFECT_PERMANENTLY | 3.0 | 永久无效——**直接匹配**文本含"永久无效"等关键词，**或**由 duration 推断规则自动提升（见下方⚠️规则） |
| NEGATE_ALL_ON_FIELD | 4.0 | 全场无效 |

**P45新增·GAP-17修复 — NEGATE 发动位置差异化（negate_source_location）**：

框架新增 `negate_source_location: Enum` 字段，区分无效效果的发动位置对VUL/DB的影响：

| source_location | 说明 | VUL修正 | DB修正 |
|----------------|------|---------|--------|
| NEGATE_FROM_HAND | 从手卡发动的无效（如"效果遮蒙者"、"灰流丽"） | 极低脆弱性（手卡不可被去除）→ threat_from_opponent ×0.3 | 对手不可预判→surprise_bonus +0.3 |
| NEGATE_FROM_FIELD | 从场上发动的无效（如"神之宣告"、"水晶翼同调龙"） | 标准脆弱性（场上可被去除）→ 无修正 | 可见威胁→无惊喜溢价 |
| NEGATE_FROM_GY | 从墓地发动的无效（如"墓穴的指名者"类卡在墓地除外→无效） | 墓地脆弱性（可被墓穴指名、D.D.乌鸦等反制）→ threat ×0.6 | 对手可能忽略→微量surprise +0.1 |
| NEGATE_FROM_BANISH | 从除外区发动的无效（极罕见） | 极低脆弱性（除外区最难被反制）→ threat ×0.2 | |

提取规则：从 Effect 的 source_locations 或触发位置推断。手坑类（ON_ANY+从手卡丢弃）→ NEGATE_FROM_HAND；场上PASSIVE/触发类→ NEGATE_FROM_FIELD；墓地触发类→ NEGATE_FROM_GY。

提取：
```regex
无效(?!.*已经).{0,20}(发动|效果)
```

区分 NEGATE_ACTIVATION 与 NEGATE_EFFECT：
- 含 "发动无效" → NEGATE_ACTIVATION
- 含 "效果无效" 且不含 "发动无效" → NEGATE_EFFECT

**⚠️ duration 自动推断规则（P33新增·G6修复·OCG规则书§3.2.3/§3.2.5依据）**：

当 NEGATE_EFFECT 匹配成功（初步atom_type=NEGATE_EFFECT, base=2.5）后，在以下条件**全部满足**时，自动将 atom_type 提升为 NEGATE_EFFECT_PERMANENTLY（base=3.0）：

1. **无持续时间关键词**：文本不含 `直到回合结束时` / `这个回合中` / `直到结束阶段` / `只要.{0,10}(存在|在场)` / `在.{0,10}期间` / `暂时` 等任何临时性/条件性持续时间标记
2. **效果来源是诱发类型**：Effect.trigger_condition ∈ {所有 ON_* 触发条件} ∪ {CONDITIONAL_IGNITION_FROM_*} ——即效果是一次性结算的（非 PASSIVE 永续、非 AUTO_APPLY）
3. **OCG规则依据**：诱发效果（§3.2.3）是"在特定时点发动→结算完成后即结束"的一次性效果。其施加的"无效"在结算后没有天然的解除机制→永久有效。这与永续效果（§3.2.5，"只要XX在场上存在"驱动）不同——永续效果的效果状态本身随卡片离场而消失；但诱发效果施加的状态是"结算后留下的持续性标记"，不绑定任何持续条件→不会自动解除

**推断逻辑伪代码**：
```python
def infer_negate_duration(atom, effect):
    if atom.type != "NEGATE_EFFECT":
        return atom  # 不是无效类效果，不干预
    
    # 检查1：无持续时间关键词
    DURATION_KEYWORDS = [
        "直到回合结束时", "这个回合中", "直到结束阶段", "直到回合结束",
        "只要.{0,10}(存在|在场)", "在.{0,10}期间", "暂时",
        "这个回合", "直到下个回合", "直到战斗阶段结束时"
    ]
    has_duration = any(re.search(kw, effect.effect_text) for kw in DURATION_KEYWORDS)
    if has_duration:
        return atom  # 有显式持续时间 → 保持 NEGATE_EFFECT (base=2.5)
    
    # 检查2：是诱发类型（一次性结算）
    tc = effect.trigger_condition
    is_trigger_type = (
        tc is not None 
        and tc.name.startswith("ON_")  # ON_DESTROYED, ON_SENT_TO_GY, ON_USED_AS_MATERIAL, etc.
        or tc in ["CONDITIONAL_IGNITION_FROM_HAND", "CONDITIONAL_IGNITION_FROM_GY",
                  "CONDITIONAL_IGNITION_FROM_HAND_GY", "CONDITIONAL_IGNITION_FROM_BANISH",
                  "CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE"]
    )
    if not is_trigger_type:
        return atom  # PASSIVE/AUTO_APPLY/IGNITION → 不自动推断，保持 NEGATE_EFFECT
    
    # 通过 → 提升为永久无效
    atom.type = "NEGATE_EFFECT_PERMANENTLY"
    atom.base_value = 3.0
    return atom
```

**适用示例**：
- ✅ 星辰龙天蝎龙效果②「可以把对方场上1只表侧表示怪兽的效果无效」→ 无duration关键词 + 诱发效果(ON_USED_AS_MATERIAL) → 自动提升为 NEGATE_EFFECT_PERMANENTLY (3.0)
- ❌ 效果遮蒙者「直到回合结束时无效」→ 含duration关键词 → 保持 NEGATE_EFFECT (2.5)
- ❌ 血魔D「只要这张卡在场上表侧表示存在，对方场上的怪兽的效果无效化」→ PASSIVE永续，非诱发类型 → 走LOCK路径，不适用此推断
- ✅ 「这张卡被战斗破坏送去墓地时，以场上1只怪兽为对象才能发动。那只怪兽的效果无效。」→ 无duration + ON_BATTLE_DESTROYED诱发 → 自动提升为 NEGATE_EFFECT_PERMANENTLY (3.0)

### G0. 链式隐式无效检测（Implicit Chain Negation）

**判定边界**：当 DESTROY 原子的父效果的触发条件是响应对方卡/效果的发动（`ON_OTHER_CARD_ACTIVATE`），且破坏对象是触发该效果的"那张卡"（链式参照，即正在发动的卡）时，该效果在OCG规则下实际等价于"无效发动并破坏"。

**OCG规则依据**：
- 对通常/速攻魔法卡：发动后卡在场上，若被连锁破坏则卡离场，效果处理时卡不在场上 → 效果不适用，**隐式无效**
- 对永续/场地/装备魔法卡：这些卡必须表侧表示在场才能适用效果，被连锁破坏后离场 → 效果不适用，**隐式无效**
- 对通常陷阱卡：同理，被连锁破坏后离场 → 效果不适用
- 对怪兽效果：怪兽被连锁破坏后离场，若效果须"这张卡在场上表侧表示存在"才能处理 → 效果不适用

**检测规则**：
```
for each atom in parsed_C.effects[*].atoms:
    if atom.type == DESTROY:
        parent_effect = get_parent_effect(atom)
        # 条件1：触发条件是响应对方卡/效果发动
        if parent_effect.trigger_condition == ON_OTHER_CARD_ACTIVATE:
            # 条件2：破坏对象是"那张卡"（链式参照，指代触发此效果的卡）
            if atom.scopes_groups 包含 CHAIN_REFERENCE 或 文本含"那张":
                # 条件3：进一步检查被破坏对象是否为发动的卡
                if condition_text 含"对方把[魔法/陷阱/怪兽效果]发动时":
                    # 隐式无效成立
                    if 仅魔法卡 → implicit_negation_value = 3.5 × 0.85
                    elif 仅陷阱卡 → implicit_negation_value = 3.5 × 0.80
                    elif 魔法·陷阱卡 → implicit_negation_value = 3.5 × 0.90
                    elif 卡/效果（全类型）→ implicit_negation_value = 3.5
                atom.value = min(atom.value + implicit_negation_value, 3.5)
                atom.implicit_negation_detected = True
```

**链式参照（CHAIN_REFERENCE）scope 处理（P27扩展·GAP-4修复）**：
- 当效果文本中出现"那张卡"、"那些卡"、"那张魔法卡"等指代触发源的代词时，这些词不是常规范围描述
- 在 scope 提取中，链式参照被识别为特殊 ScopeCondition，value 字段区分参照目标：
  - `ScopeCondition(type=CHAIN_REFERENCE, value="TRIGGERING_EFFECT")`（P27新增细分）：指代触发此效果的那个效果本身（chain link[n]——即刚被激活、正在处理的对方的卡/效果）。文本模式："那个效果"、"那个发动"、"那张卡"（当"那张卡"指代刚发动的卡时）
  - `ScopeCondition(type=CHAIN_REFERENCE, value="PREVIOUS_CHAIN_LINK")`（P27新增·GAP-4修复）：指代触发此效果的效果所**连锁**的那个效果（chain link[n-1]——链上更早的效果，即"那个效果连锁的卡的效果"）。文本模式："那个效果连锁的卡的效果"、"那个效果连锁的那张卡"、"连锁那个发动的效果"
- quality_multiplier 对 CHAIN_REFERENCE 的两种 value：
  - TRIGGERING_EFFECT → 0.95（几乎总是有目标——触发此效果时该效果必然在链上。仅在链块因其他效果而离场的极端情况下不可用）
  - PREVIOUS_CHAIN_LINK → 0.85（需要链长度≥2，且 chain link[n-1] 未被无效/离场。约15%的概率目标不可用）
- 在 TI 匹配中，CHAIN_REFERENCE 作用对象不触发"任意卡被破坏"类效果（因为破坏对象是正在发动的卡，而非场上任意选择的卡）
- 当 CHOOSE_ONE 同时有 TRIGGERING_EFFECT 和 PREVIOUS_CHAIN_LINK 两个选项时（如本卡效果②的两个●），分别计算各自的 P(option_usable) 后取 max（见 ISSUE-4 修复）
- 提取正则：`那个效果` → TRIGGERING_EFFECT；`那个效果连锁的卡的效果` / `那个效果连锁的那张卡` → PREVIOUS_CHAIN_LINK；`那张(魔法卡|陷阱卡|怪兽|卡)` → 根据上下文消歧（若前文有"连锁...发动"则可能为 PREVIOUS_CHAIN_LINK，否则默认 TRIGGERING_EFFECT）

**隐式无效在 MAT 中的影响**：
- DB：若无其他 bypass，此卡的隐式无效可用于贯穿对手的发动 → bypass_value = 1.5（等效无效发动）
- OBB：若对手核心卡的发动可被此卡响应 → OBB 计算中计入 NEGATE_ACTIVATION 价值

**战斗上下文参照（BATTLE_REFERENCE）scope 处理（P30新增·GAP-4）**：
- 当效果的作用目标是触发该效果的那场战斗中的参战怪兽时（如效果③的"那只自己怪兽"），这不是常规的 CARD_TYPE/RACE/ARCHETYPE 范围筛选，而是一种**上下文指代**——被指代的怪兽是触发此效果的战斗事件中的己方参战方
- 在 scope 提取中，战斗上下文参照被识别为特殊 ScopeCondition：
  `ScopeCondition(type=BATTLE_REFERENCE, value="BATTLE_PARTICIPANT")` ——指代"正在战斗的己方怪兽"（即触发条件"这张卡以外的自己怪兽进行战斗"中的那个"自己怪兽"）。文本模式："那只自己怪兽"、"那只怪兽"（当位于战斗触发效果的描述中时）、"进行战斗的那只怪兽"
- quality_multiplier = 0.95（几乎总能找到目标——只要效果触发，参战怪兽必然存在。仅在参战怪兽因其他效果在伤害步骤前离场的极端情况下不可用）
- BATTLE_REFERENCE 与 CHAIN_REFERENCE 的区别：
  - CHAIN_REFERENCE 指代链式处理中的卡/效果（响应式交互）
  - BATTLE_REFERENCE 指代战斗事件中的参战怪兽（战斗式交互）
  - 两者均为"上下文指代"而非"池筛选"，故 quality_multiplier 都接近 1.0（高可达性，但范围严格限定）
- 提取正则：在战斗触发（ON_DAMAGE_STEP / ON_DAMAGE_STEP_START / ON_ATTACK_DECLARED / ON_BATTLE_DESTROYED / ON_BATTLE_DESTROYED_MONSTER_ALL / ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER 等）的效果文本中，检测：`那只(自己)?怪兽` / `进行战斗的(那只|那体|此)怪兽` / `那只(自己|此)怪兽`（指代战斗参战方）。**P49-FIX-9扩展**：`那1只破坏的怪兽` / `那1只被破坏的怪兽`——当效果文本含此模式且trigger_condition为战破类（ON_BATTLE_DESTROYED_*序列），自动识别为BATTLE_REFERENCE，value="BATTLE_DESTROYED_TARGET"。quality_multiplier=0.95（战斗中刚被破坏的怪兽确定存在且可被指代——只要触发条件满足，被破坏的怪兽必然刚发生过破坏事件，成为明确的指代目标）
- 在 scopes_groups 中：BATTLE_REFERENCE 作为独立的 ScopeGroup（`[ScopeGroup([ScopeCondition(BATTLE_REFERENCE, "BATTLE_PARTICIPANT")])]` 或 `[ScopeGroup([ScopeCondition(BATTLE_REFERENCE, "BATTLE_DESTROYED_TARGET")])]`），OR 于其他可能的 scope 约束（如果存在的话）
- **P49-FIX-9·"那1只破坏的怪兽"识别规则**：(1) 先检查targets_how是否为OBJECT（取对象）→若is_targeting=True且对象为"那1只破坏的怪兽"→scope自动设为BATTLE_REFERENCE而非CARD_TYPE/RACE等池筛选；(2) 若is_targeting=False但文本含"选那1只破坏的怪兽"（非取对象选择）→同样使用BATTLE_REFERENCE。此规则防止框架错误地将"那1只破坏的怪兽"匹配为ANY_MONSTER(quality=1.1)而高估可达性——BATTLE_REFERENCE的0.95严格精确：目标确定存在（只要触发条件满足）
- 被隐式无效的卡在规则上"不视为在场上发动"→ 不被计算为"场上的卡被破坏"（对遗言类TI触发无贡献，但卡本身会因被破坏而触发"被破坏时"的遗言）

**H. 抗性（PROTECTION）**

抗性体系从离散枚举升级为**参数化模型**，以精确处理"有来源约束、有时限、有排除自身的条件性保护"。

**参数化保护模型**：
```
ParameterizedProtection {
    source_filter: Enum       # 免疫来源过滤
        # ALL / MONSTER / SPELL / TRAP / EXTRA_DECK_MONSTER / MAIN_DECK_MONSTER /
        # OPPONENT_MONSTER / OPPONENT_EXTRA_DECK_MONSTER / OPPONENT_ALL
    effect_type: Enum         # 免疫效果类型
        # ALL_EFFECTS / ACTIVATED_EFFECTS / CONTINUOUS_EFFECTS / MONSTER_ACTIVATED_EFFECTS /
        # UNAFFECTED_BY_SPECIFIC_CARD（P29新增·缺口3修复）
    specific_card_name: str | None  # （P29新增）当 effect_type=UNAFFECTED_BY_SPECIFIC_CARD 时，存储豁免的卡名（如"打火石"）。用于 VUL 中检测该卡是否在 O 中存在、以及 EQUIP_FROM_FIELD_TO_SELF 联动检测
    scope: Enum               # 保护覆盖对象
        # SELF_ONLY（仅自身）/ SELF_AND_OWN_MONSTERS（自身+自己场上）/ FIELD_ALL（全己方场上）
    scope_scopes_groups: List[ScopeGroup] | None  # （新增）精细保护范围：当 scope 不足以表达"仅科技属同调怪兽"等 AND 组合约束时，通过 scopes_groups 补充。若存在 → scope_multiplier 额外 ×0.7（子集折扣），同时 scope 层面的乘数取 min(scope_multiplier, 1.0)。此字段将保护效果与专门的 scopes_groups 体系联动
    duration: Enum            # 持续时间
        # PERMANENT（永久，只要在场上） / THIS_TURN（仅本回合） / WHILE_ON_FIELD（在场持续）/
        # UNTIL_END_PHASE（直到结束阶段） / UNTIL_LEAVES_FIELD（直到离场）
    excludes_self: bool       # 是否排除自身（如"其他怪兽发动的效果"中"其他"排除自身）
    extra_immunities: Set[Enum]  # 额外叠加的免疫类型（BATTLE_DESTROY / EFFECT_DESTROY / TARGET / BANISH / BOUNCE / TRIBUTE / CONTROL）
}

value = base_value × source_filter_multiplier × duration_multiplier × scope_multiplier

若 scope_scopes_groups 非空 → scope_multiplier 额外 ×0.7（子集折扣），再与 scope_scopes_groups 的质量乘数取 min。即：`effective_scope_mul = min(scope_multiplier × 0.7, scope_scopes_groups_quality)`

此设计使保护效果可精确表达"仅自己场上链接端上的科技属同调怪兽"等复杂空间+属性+类型的 AND 组合约束。
```

**基准价值（base_value）**：

| effect_type | 基准价值 | 说明 |
|------------|---------|------|
| ALL_EFFECTS | 8.0 | "不受效果影响" |
| ACTIVATED_EFFECTS | 6.0 | "不受发动的效果影响" |
| MONSTER_ACTIVATED_EFFECTS | 4.5 | "不受怪兽发动的效果影响" |
| CONTINUOUS_EFFECTS | 2.0 | 仅免疫永续类效果（少见） |
| UNAFFECTED_BY_SPECIFIC_CARD | 1.8 | **（P29新增·缺口3修复）**"不受「XX」的效果影响"——仅免疫特定卡名的卡的效果。这是最窄的免疫维度：仅针对卡池中1张指定卡名的卡的效果，通用性极低（打火石 vs 全场魔法卡放一起比较）。base_value=1.8 反映其"在特定 matchup 中极强、通用场景中近乎无价值"的特性。**与 EQUIP_FROM_FIELD_TO_SELF 的联动加分**：若 C 同时有 EQUIP_FROM_FIELD_TO_SELF 原子 且 UNAFFECTED_BY_SPECIFIC_CARD 的豁免卡名恰好是装备目标的卡名，说明 C 可将一张对大多数怪兽有害的装备卡转化为对自身的纯增益（免疫负面效果+获得正面保护）。此联动产生额外 bonus=+1.0（负面→正面转化价值）。提取正则：`不受「([^」]+)」的效果影响`。提取后：(1) effect_type=UNAFFECTED_BY_SPECIFIC_CARD；(2) source_filter 在 ParameterizedProtection 中新增 `specific_card_name: str` 字段存储豁免的卡名；(3) 此免疫不经过传统的 source_filter（MONSTER/SPELL/TRAP）分类——它的过滤维度是"卡名"而非"卡类型"——因此 source_filter_multiplier 在此 effect_type 下固定为 1.0（卡名过滤已由 base_value 的 1.8 体现其狭窄性）；(4) 在 VUL（§6.3）中，若对手 O 中包含该特定卡，则 C 对此类威胁的防御力大幅提升 |

**来源过滤乘数（source_filter_multiplier）**：

| source_filter | 乘数 | 说明 |
|--------------|------|------|
| ALL | 1.0 | 不受任何来源限制 |
| MONSTER | 0.7 | 仅免疫怪兽效果（排除魔陷） |
| SPELL | 0.6 | 仅免疫魔法效果 |
| TRAP | 0.6 | 仅免疫陷阱效果 |
| EXTRA_DECK_MONSTER | 0.4 | 仅免疫从额外卡组特殊召唤的怪兽效果（范围更窄） |
| MAIN_DECK_MONSTER | 0.5 | 仅免疫主卡组怪兽效果 |
| OPPONENT_MONSTER | 0.65 | 仅免疫对方怪兽效果 |
| OPPONENT_EXTRA_DECK_MONSTER | 0.35 | 仅免疫对方从额外卡组特召的怪兽效果（最窄） |
| OPPONENT_ALL | 0.85 | 仅免疫对方所有效果 |

**持续时间乘数（duration_multiplier）**：

| duration | 乘数 | 说明 |
|---------|------|------|
| PERMANENT | 1.0 | 永久抗性（如"不受其他卡的效果影响"） |
| WHILE_ON_FIELD | 1.0 | 在场持续（等价永久，可被去除解除） |
| THIS_TURN | 0.35 | 仅本回合有效（如融合召唤的回合保护） |
| UNTIL_END_PHASE | 0.4 | 直到结束阶段（略比 THIS_TURN 宽松） |
| UNTIL_LEAVES_FIELD | 0.9 | 离场即失效 |

**覆盖范围乘数（scope_multiplier）**：

| scope | 乘数 |
|-------|------|
| SELF_ONLY | 1.0 |
| SELF_AND_OWN_MONSTERS | 1.3 |
| FIELD_ALL | 1.5 |

**P48新增·protection_target授予型保护vs自身保护区分（INFRA-3/GAP-1修复）**：PASSIVE光环效果的保护目标分为三层语义——(a) SELF：仅保护施放者自身（如"这张卡不会被效果破坏"）；(b) SCOPE_OTHERS：仅保护scope内的其他卡，自身不受保护（如"只要这张卡在场上存在，自己场上的龙族怪兽不会被效果破坏"——其中施放者自身若不是龙族则不受保护）；(c) SCOPE_ALL：保护scope内全体卡含施放者自身（如"只要这张卡在场上存在，自己场上的怪兽不会被战斗破坏"且施放者自身是怪兽）。三层语义对保护价值的折算不同：
- SCOPE_ALL → base_value ×2.0（全体保护含自身，团队价值最高）
- SCOPE_OTHERS → base_value ×1.6（仅保护他人，自身暴露——对手可通过去除施放者来瓦解全队保护）
- SELF → base_value ×1.0（仅自身保护，默认）
- 判定规则：若PASSIVE效果文本含scope描述（"自己场上的XX怪兽"等）且scope不含"这张卡"→protection_target=SCOPE_OTHERS；若scope含"这张卡"→SCOPE_ALL；若仅有"这张卡"而无scope→SELF

**P48新增·授予型保护的per-beneficiary频率（GAP-2修复）**：部分光环保护效果限定每个受益者每回合只能享受固定次数保护，如"自己场上的怪兽各有1次不会被战斗·效果破坏"。per_beneficiary_frequency字段追踪此约束（-1=无约束，1=每受益者1次，2=每受益者2次...）。提取正则：`各有(\\d)次`。在ICP中：(1) per_beneficiary_frequency>0时base_value×0.85——非终身免疫，有单回合使用上限；(2) 在VUL中：per_beneficiary=1的保护在连续战破场景中仅第一次生效，后续战破不受保护→VUL折扣从全额降为×0.7 |

**保护范围的子集过滤（scope_filter）**：
当保护效果的覆盖对象有卡牌子集约束时（如"自己场上的仪式怪兽"而非"自己场上的全部怪兽"），使用 scope_filter 做二级过滤：

```
scope_filter: ScopeCondition | None
```

- 若 scope = SELF_AND_OWN_MONSTERS 且文本含"仪式怪兽"→ scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "仪式")
- 若 scope = SELF_AND_OWN_MONSTERS 且文本含"「字段」怪兽"→ scope_filter = ScopeCondition(ARCHETYPE_MONSTER, "字段")
- scope_filter 不为 None 时，scope_multiplier 额外 ×0.7（子集折扣，保护覆盖范围收窄约30%）
- 示例："自己场上的仪式怪兽不会被效果破坏" → scope=SELF_AND_OWN_MONSTERS(×1.3) × scope_filter折扣(×0.7) = 有效乘数 0.91（而非无过滤的 1.3，后者高估了保护价值42%）

**召唤方式条件折扣（summon_origin_multiplier）**：
当 PASSIVE 或 AUTO_APPLY 效果带有 summon_origin_requirement（非 ANY）时 → 保护/增益价值额外 × 折扣系数：

| summon_origin_requirement | 折扣 | 说明 |
|--------------------------|------|------|
| RITUAL_SUMMONED | ×0.65 | 必须通过仪式召唤出场，非正规出场（苏生等）后该效果不适用 |
| FUSION_SUMMONED | ×0.70 | 必须融合召唤出场 |
| SYNCHRO_SUMMONED | ×0.70 | 必须同调召唤出场 |
| XYZ_SUMMONED | ×0.75 | 必须超量召唤出场（超量素材可再利用，折扣较松） |
| LINK_SUMMONED | ×0.70 | 必须链接召唤出场 |
| SPECIAL_SUMMONED_FROM_EXTRA | ×0.80 | 必须从额外卡组特召出场 |
| NORMAL_SUMMONED | ×0.85 | 必须通常召唤出场 |
| ANY | ×1.00 | 无出场方式限制 |

**额外免疫叠加（extra_immunities）**：
当一张卡同时有参数化保护和传统离散免疫（如"不会被战斗破坏"）时，extra_immunities 中的每项独立加值 ×0.5（避免与参数化的主抗性造成双重高估）：

| 额外免疫 | 叠加价值 | 说明 |
|---------|---------|------|
| BATTLE_DESTROY_IMMUNE | 0.5（叠加模式） / **2.5（独立模式·P22新增）** | 当战斗破坏免疫作为**主抗性的附加**时（如"不受其他卡的效果影响，不会被战斗破坏"），使用叠加价值 0.5。当战斗破坏免疫是**该效果的唯一/主要保护功能**时（如"互相连接状态的自己怪兽不会被战斗破坏"——该 PASSIVE 效果仅提供 BATTLE_DESTROY 保护、无其他抗性维度），使用独立模式 base_value = 2.5，经 scope/duration 乘数缩放后参与保护计分。判定方法：（1）该 PASSIVE 效果中仅含 extra_immunities={BATTLE_DESTROY_IMMUNE}（不含其他免疫类型）；（2）该效果无 parameterized 主抗性（effect_type=None）。若满足 → 独立模式 value = 2.5；否则 → 叠加模式 value = 0.5。独立模式下的 scope 和 duration 规则同参数化保护（scope_multiplier、summon_origin_discount 等照常适用）。此修复解决 Knightmare Phoenix、防火墙龙等"以赋予僚机战斗破坏免疫为核心被动效果"的卡被严重低估的问题 |
| EFFECT_DESTROY_IMMUNE | 1.0 | |
| TARGET_IMMUNE | 1.5 | |
| TARGET_IMMUNE_CANNOT_BE_TARGETED | 1.6 |  **（新增·P18修复）**"对方不能把...作为效果的对象"——比"不会成为对象"更强：对方不能选择被保护怪兽为对象 → 取对象效果完全不能发动（发动前提不满足）。而"不会成为对象"允许发动但处理时不受影响。两者战术差异：前者阻止对方发动取对象效果（扩展型保护），后者仅在处理时无效（防御型保护）。默认 extra_immunities 取值：文本含"不能把...作为对象"→ TARGET_IMMUNE_CANNOT_BE_TARGETED(1.6)；含"不会成为对象"→ TARGET_IMMUNE(1.5)。提取正则：`不能把.{0,20}作为(效果)?的?对象` vs `不会成为(效果)?的?对象` |
| TARGET_IMMUNE | 1.5 | |
| BANISH_IMMUNE | 0.75 | |
| BOUNCE_IMMUNE | 0.5 | |
| TRIBUTE_IMMUNE | 1.5 | **（P45新增·GAP-10修复）**"不能解放"（解放免疫）——怪兽不能被解放（作为上级召唤/仪式/效果cost）。这是对特定去除手段的免疫，不同于战斗破坏免疫或效果破坏免疫。作为独立模式保护（非额外叠加），base_value=1.5，经PROTECTION缩放系数0.1后≈0.15。提取正则：`不能解放` / `不能为(上级召唤|仪式召唤|特殊召唤)而解放` / `不能作为(祭品|解放)`。在VUL中：对手通过"解放"去除此卡的威胁×0.3（大幅降低）。若text仅含"不能为上级召唤而解放"（仅限上级召唤场景，不包括仪式/效果cost解放）→ base=1.2（更窄的免疫）
| CONTROL_IMMUNE | 0.25 | |

**H4. 同盟怪兽装备态双重身份建模（UNION_EQUIP_STATE·P45新增·GAP-14修复）**

同盟怪兽作为装备卡存在时：(1)不再是怪兽（移入魔陷区）；(2)装备破坏时代破（DESTROY_SUBSTITUTE→代破后怪兽回到怪兽区）；(3)装备状态下被破坏→触发"从场上送去墓地"。

**框架处理**：
- 同盟怪兽的ICP计算时，ISD分为两态：
  1. 怪兽态ISD=通常ISD（通召/特召出场到怪兽区）
  2. 装备态ISD=同盟怪兽从怪兽区移到魔陷区的额外步骤（一次操作，不计ISD成本但增加战术灵活性）
- VUL计算：装备态下怪兽效果不适用（除非文本声明"装备状态下也适用"）→保护效果和增益效果在装备态下×0（失效）。但代破能力在装备态下正常适用→DESTROY_SUBSTITUTE的VUL修正保持。
- DB计算：同盟怪兽的"代破→回怪兽区"链条使对手需两次去除才能彻底清掉此卡（先破装备态→代破→回怪兽区→再破怪兽态），bypass_value+1.0。
- 装备态下触发"从场上送去墓地"事件时，来源是"魔陷区"而非"怪兽区"→TI匹配时需检查触发条件对来源区域的约束（如"从怪兽区送去墓地"则装备态送墓不触发）。

**独立模式战斗保护的价值计算**：
```
# 独立模式 BATTLE_DESTROY 保护 的 ICP 贡献
if is_standalone_battle_protection:
    base = 2.5  # 独立模式基准分（替代叠加模式的 0.5）
    # scope/duration/summon_origin 使用参数化保护体系（§3.2.1 H）的乘数
    effective_value = base × scope_multiplier × duration_multiplier × summon_origin_multiplier
    # 然后经 PROTECTION 缩放系数 0.1
    contribution = effective_value × 0.1
    # 示例（Knightmare Phoenix 效果②）：
    #   base=2.5, scope=SELF_AND_OWN_MONSTERS(×1.3), scope_scopes_groups=[SPATIAL:LINKED_ZONE](×0.7)
    #   duration=PERMANENT(×1.0), summon_origin=LINK_SUMMONED(×0.70)
    #   effective = 2.5 × 1.3 × 0.7 × 1.0 × 0.70 = 1.5925
    #   contribution = 1.5925 × 0.1 = 0.159
    # 对比旧版叠加模式：0.5 × 0.91 × 0.1 = 0.046（低估约 3.5 倍）
```

### H1. AUTO_APPLY_ON_SUMMON 保护效果的专用建模

对于 trigger_condition == AUTO_APPLY_ON_SUMMON 的保护效果（如"这张卡融合召唤时适用。这个回合，这张卡不受从额外卡组特殊召唤的其他怪兽发动的效果影响"）：

1. **自动提取参数化保护的各维度**：
   - source_filter：从文本提取。"从额外卡组特殊召唤的怪兽" → EXTRA_DECK_MONSTER
   - duration：从文本提取。"这个回合" → THIS_TURN
   - excludes_self：从文本提取。"其他怪兽" → True
   - effect_type：从文本提取。"发动的效果" → ACTIVATED_EFFECTS

2. **与离散枚举的兼容**：
   - 旧版离散枚举值（如 IMMUNE_MONSTER_EFFECTS = 5.0）保留作为**默认映射值**
   - 当解析器无法提取 parameterized 维度时，回退到离散枚举
   - 优先使用 parameterized 模型 → 若任一维度提取失败则回退离散枚举

3. **提取正则**（简体中文）：
```python
# source_filter 提取
source_filter_patterns = {
    EXTRA_DECK_MONSTER: r'从额外卡组特殊召唤的(其他)?怪兽',
    MAIN_DECK_MONSTER: r'从主卡组特殊召唤的(其他)?怪兽',
    OPPONENT_EXTRA_DECK_MONSTER: r'对方从额外卡组特殊召唤的(其他)?怪兽',
    OPPONENT_MONSTER: r'对方的(其他)?怪兽',
    MONSTER: r'(其他)?怪兽',
    SPELL: r'魔法卡',
    TRAP: r'陷阱卡',
}

# duration 提取
duration_patterns = {
    THIS_TURN: r'这个回合',
    UNTIL_END_PHASE: r'直到结束阶段|直到回合结束',
    PERMANENT: r'(只要|若)这张卡在场上(表侧表示)?存在',
    WHILE_ON_FIELD_PERMANENT: r'永续',  # P26新增·I4修复：「永续」关键词映射为WHILE_ON_FIELD（只要此卡在场就持续）。如"永续不能攻击"→duration=WHILE_ON_FIELD，不取默认THIS_TURN
}
```

**示例计算**：效果②"这张卡融合召唤时适用。这个回合，这张卡不受从额外卡组特殊召唤的其他怪兽发动的效果影响"
- effect_type = ACTIVATED_EFFECTS → base = 6.0
- source_filter = EXTRA_DECK_MONSTER → ×0.4
- duration = THIS_TURN → ×0.35
- scope = SELF_ONLY → ×1.0
- excludes_self = True → 无额外乘数（已体现在 source_filter 的"其他怪兽"中）
- value = 6.0 × 0.4 × 0.35 × 1.0 = **0.84**
- 对比：旧版离散枚举 IMMUNE_MONSTER_EFFECTS = 5.0（严重高估）

### G1. 封锁/封禁（LOCK / Floodgate）

判定边界：永续性地（PASSIVE）或持续性地（在场时）禁止双方或对方进行特定操作。区别于 NEGATION（点对点无效某次发动），LOCK 是持续的、不进入连锁的、自动适用的压制效果。

**子类型及基准价值**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| LOCK_SEARCH_DECK | 3.5 | 不能从卡组把卡加入手卡（检索封禁）。如雷王效果①。若为"双方"对称封禁→价值×0.8（对称惩罚） |
| LOCK_SS_FROM_DECK | 3.0 | 不能从卡组特殊召唤 |
| LOCK_SS_FROM_EXTRA | 2.5 | 不能从额外卡组特殊召唤（如"虚无空间"） |
| LOCK_SS_FROM_GY | 2.5 | 不能从墓地特殊召唤 |
| LOCK_SS_FROM_BANISH | 1.5 | 不能从除外区特殊召唤（较少见） |
| LOCK_SPECIFIC_ZONE | 2.0 | 不能使用特定区域（如"不能使用灵摆区"） |
| LOCK_ACTIVATE_SPELL | 2.0 | （P34新增·GAP-1）不能发动魔法卡。粒度比 LOCK_ACTIVATE_SPELL_TRAP 更细——仅封锁魔法卡的发动（含通常/速攻/永续/装备/场地/仪式魔法的发动），不含陷阱卡。常见于「宣言卡的种类：魔法」等三选一封锁场景。若为"双方"对称封禁→价值×0.8 |
| LOCK_ACTIVATE_TRAP | 1.5 | （P34新增·GAP-1）不能发动陷阱卡。粒度最细——仅封锁陷阱卡的发动（含通常/永续/反击陷阱的发动），不含魔法卡。陷阱发动频率低于魔法，base_value 低于 LOCK_ACTIVATE_SPELL。若为"双方"对称封禁→价值×0.8 |
| LOCK_ACTIVATE_SPELL_TRAP | 2.5 | 不能发动魔法·陷阱卡（合并封锁）。价值 = max(LOCK_ACTIVATE_SPELL, LOCK_ACTIVATE_TRAP) × 1.15（合并溢价——两类型同时封禁的战略协同价值，×1.15 而非求和 2.0+1.5=3.5，避免线性叠加的高估）。若效果文本明确写入"魔法·陷阱卡"（中点分隔）→ 使用此合并类型。若文本是"宣言卡的种类（怪兽·魔法·陷阱）"三选一 → 须通过 DECLARATION_CHOICE 机制建模，分别评估三个 LOCK 选项后取 max |
| LOCK_ACTIVATE_MONSTER_EFFECT | 3.0 | 不能发动怪兽效果（如"技能抽取"） |
| LOCK_SUMMON_TYPE | 2.0 | 不能进行特定类型的召唤（如"不能融合召唤"） |
| LOCK_SPECIFIC_ACTION_SEARCH | 3.5 | 封锁特定动作（如"不能用抽卡以外的方法从卡组把卡加入手卡"）。比 LOCK_SEARCH_DECK 范围略窄（抽卡仍可用），价值同上 |
| LOCK_GRAVEYARD_ACTIVATION | 2.0 | 不能发动墓地卡的效果 |
| LOCK_BANISH_ACTIVATION | 1.5 | 不能发动除外区卡的效果 |
| LOCK_DECK_TO_GY | 3.0 | （P31新增·GAP-1）不能从卡组把卡送去墓地（堆墓封锁 / Mill Lock）。如「次元要塞兵器」。堆墓封锁的博弈价值介于 LOCK_SS_FROM_DECK(3.0) 和 LOCK_SS_FROM_EXTRA(2.5) 之间——几乎所有卡组都有某种堆墓需求。若为"双方"对称封禁→价值×0.8（对称惩罚） |
| **NEGATIVE_AURA** | **-2.0~-4.0** | **（P50新增·FIX-1）光环型负面PASSIVE**：只要C在怪兽区存在，对**己方其他怪兽**施加负面约束。与LOCK（限制玩家操作）不同——NEGATIVE_AURA是"在场时向周围辐射的持续性负面"，仅影响C以外的己方怪兽，C自身不受限。典型文本："只要这张卡在怪兽区域存在，其他的自己怪兽不能攻击宣言"。三维建模：(1) **scope_factor**：SELF_OTHER_MONSTERS（×0.70，仅己方其他怪兽）vs ALL_OTHER_MONSTERS（×0.85，双方其他怪兽）vs SELF_ALL_MONSTERS（×0.55，含自身的全场）；(2) **aura_type**：CANNOT_ATTACK（base=-2.5） / CANNOT_ACTIVATE_EFFECT（base=-3.0） / ATK_DEF_REDUCE（base=-1.5） / CANNOT_BE_USED_AS_MATERIAL（base=-2.0）；(3) **duration_factor**：WHILE_ON_FIELD（×0.9，可被去除解除）vs WHILE_IN_MONSTER_ZONE（×0.85，更窄）vs UNCONDITIONAL_PERMANENT（×1.0）。**strategic_mitigation折扣**：若C自身有其他效果可主动解除NEGATIVE_AURA（如C有PASSIVE_CONDITIONAL_SELF_DESTROY→玩家通过去除场地魔法触发C自毁→解除光环），额外提供conditional_negative_removability折扣（×0.7~×0.85，见§3.4.1 P50-FIX-5）。在ICP中作为负值原子参与计分。提取正则：`只要这张卡在(?:怪兽[卡]?区域|场上)(?:表侧表示)?存在.{0,5}其他的自己怪兽不能(.{0,20})` / `只要这张卡在怪兽区域存在.{0,5}其他的自己怪兽不能攻击宣言` |
| **SELF_BEHAVIOR_RESTRICTION** | **-0.5~-2.5** | **（P51新增·ARCH-2·AA）条件性自身行为限制**：当条件不满足时，C自身的行为能力被限制。与NEGATIVE_AURA（影响其他怪兽的光环负面）的关键区别：(1) 此限制作用于**C自身**而非他者；(2) 此限制是**条件性**的——条件满足时自动解除。子类型：(a) **SELF_CANNOT_ATTACK**（base=-1.8）：条件不满足时此卡不能攻击宣言。核心惩罚：失去攻击能力的怪兽从"可攻可守"降级为"只能防守"——但2600ATK作为墙壁仍有价值。(b) **SELF_CANNOT_DIRECT_ATTACK**（base=-0.6）：仅不能直接攻击，仍可攻击怪兽。(c) **SELF_CANNOT_ACTIVATE**（base=-2.5）：不能发动效果——对效果怪兽而言这是最严厉的惩罚。(d) **SELF_CANNOT_BE_USED_AS_MATERIAL**（base=-1.2）：不能作为融合/同调/链接/超量素材。**condition_satisfaction_adjustment**：condition_satisfaction_probability（见§3.4.1 P51扩展）决定"实际有多少时间限制生效"。净扣分=base_value×(1-P(condition_met))。**VUL修正**：当C因不能攻击而成为被动防御墙时：(1) 对手可安全忽视→降低去除优先级→VUL反向修正+0.3（"不易被针对"）；(2) 但若DEF偏低（<2000）→仍易被战破→VUL-0.5（"被忽视≠安全"）。两者取加权。提取正则见PASSIVE_CONDITIONAL_SELF_RESTRICTION触发条件（§2.4 P51-ARCH-2）。在ICP中作为负值原子参与计分（通过§3.4.1设计性负面扩展路径）。影响范围：~120+卡 |

**LOCK 效果的范围修饰符**：

| 范围 | 乘数 | 说明 |
|------|------|------|
| 双方（BOTH） | ×0.80 | 对称封锁，自己也被限制（如雷王"双方不能用..."）→ 对称惩罚 0.80 |
| 仅对方（OPPONENT_ONLY） | ×1.0 | 单向封锁，不受惩罚 |
| 全场（FIELD_WIDE） | ×1.1 | 全场覆盖，无死角 |

**LOCK 效果的持续方式**：

| 持续方式 | 乘数 | 说明 |
|---------|------|------|
| PASSIVE（永续·只要在场） | ×1.0 | 只要卡在场上就持续封锁。可被去除解除 |
| ACTIVE（主动发动后持续） | ×0.85 | 发动后效果持续一段时间（如"直到回合结束"） |

**LOCK 的激活窗口（activation_window·P34新增·GAP-2）**：

部分 LOCK 效果并非"无条件持续封锁"，而是仅在特定时间窗口内生效。框架新增 `activation_window` 字段以区分不同窗口模式，防止将"仅在自己怪兽攻击时封锁"高估为"全回合封锁"：

| activation_window | 乘数 | 说明 |
|-------------------|------|------|
| UNCONDITIONAL | ×1.0 | 无条件全时段封锁（默认）。如"只要这张卡在场上存在，对方不能发动魔法卡"——封锁在回合内任何时点均生效 |
| ATTACK_WINDOW | ×0.35 | （P34新增）仅在自己怪兽攻击时→伤害步骤结束的窗口内封锁。如"自己怪兽攻击的场合，对方直到伤害步骤结束时不能发动XX"——封锁仅在攻击宣言→伤害步骤结束这段时间内有效，对方在主要阶段仍可正常发动。乘数 0.35 = THIS_TURN duration 折扣(0.35)，因为攻击窗口约占回合时长的 35% |
| OPPONENT_TURN_ONLY | ×0.70 | 仅在对方回合生效（如陷阱卡在对方回合发动的LOCK） |
| OWN_TURN_ONLY | ×0.70 | 仅在自己回合生效 |
| BATTLE_PHASE_ONLY | ×0.30 | 仅在战斗阶段生效（窄于 ATTACK_WINDOW，后者含攻击宣言前的准备） |
| MAIN_PHASE_ONLY | ×0.50 | 仅在主要阶段生效 |
| CHAIN_WINDOW | ×0.55 | 仅在连锁处理中生效（如"这个效果的发动时，对方不能发动XX"——仅覆盖当前连锁的处理窗口） |

**activation_window 提取规则**：
- 检测 LOCK 效果文本中是否含时间窗口限定词：
  - "自己怪兽攻击的场合" / "自己怪兽进行战斗的场合" + "直到伤害步骤结束时" → ATTACK_WINDOW
  - "对方回合中" / "只在对方回合" → OPPONENT_TURN_ONLY
  - "自己回合中" / "主要阶段内" → OWN_TURN_ONLY（若含"主要阶段"→ MAIN_PHASE_ONLY）
  - "战斗阶段中" → BATTLE_PHASE_ONLY
  - 无窗口限定词 → UNCONDITIONAL（默认）
- activation_window 与 duration 是两个独立维度：duration 控制封锁的总持续时长（THIS_TURN / WHILE_ON_FIELD / PERMANENT），activation_window 控制在该持续时长内封锁实际生效的时间窗口。两者相乘得到净封锁时长比例
- 例：LOCK_ACTIVATE_MONSTER_EFFECT × duration(THIS_TURN=0.35) × activation_window(ATTACK_WINDOW=0.35) = 3.0 × 0.35 × 0.35 = 0.3675（而非未经窗口修正的 3.0 × 0.35 = 1.05，后者高估约 2.9 倍）

**LOCK 的宣言选择机制（DECLARATION_CHOICE·P34新增·GAP-3）**：

部分 LOCK 效果的封锁对象不是固定的，而是由玩家在发动时"宣言卡的种类"从多个选项中选一个。这种运行时选择机制不能简单地将所有选项的 LOCK 价值求和（会导致严重高估），而应建模为 `max(各选项价值)`：

```
# 宣言选择建模
DECLARATION_CHOICE {
    options: List[(card_type, lock_atom)]  # 每个选项 = (宣言种类, 对应的LOCK原子)
    # 例：宣言"怪兽" → LOCK_ACTIVATE_MONSTER_EFFECT(3.0)
    #     宣言"魔法" → LOCK_ACTIVATE_SPELL(2.0)
    #     宣言"陷阱" → LOCK_ACTIVATE_TRAP(1.5)
    
    selected_value = max(options中每个lock_atom.value, key=lambda x: x)
    # 取最优选项，而非求和
    
    flexibility_bonus = 1.0 + 0.05 × (len(options) - 1)
    # 选项越多越灵活（玩家可根据对方卡组类型选择最优封锁），但加成有上限
    # 3选项 → ×1.10; 2选项 → ×1.05; 1选项 → ×1.0
}

# 本卡（古代的齿车机械）示例：
# 宣言"怪兽" → LOCK_ACTIVATE_MONSTER_EFFECT = 3.0 × activation_window(0.35) × duration(0.35) = 0.3675
# 宣言"魔法" → LOCK_ACTIVATE_SPELL = 2.0 × 0.35 × 0.35 = 0.245
# 宣言"陷阱" → LOCK_ACTIVATE_TRAP = 1.5 × 0.35 × 0.35 = 0.18375
# DECLARATION_CHOICE 最终值 = max(0.3675, 0.245, 0.18375) × flexibility_bonus(1.10) = 0.404
# 对比错误做法（求和）：(0.3675 + 0.245 + 0.18375) = 0.796 — 高估约 2 倍！
```

**宣言选择的正则提取**：
```regex
# 宣言卡的种类（怪兽·魔法·陷阱）
宣言(卡|牌)的种类\(怪兽[·\.]魔法[·\.]陷阱\)
宣言(卡|牌)的种类（怪兽·魔法·陷阱）

# 宣言属性（暗·光·地·水·炎·风）
宣言属性\([^\)]+\)
宣言属性（[^）]+）

# 宣言卡名
宣言1个(卡名|卡片名称)
```

**DECLARATION_CHOICE 与 CHOOSE_ONE_PER_TURN 的区别**：
- CHOOSE_ONE_PER_TURN：频率限制层面的多选一（"1回合1次，从以下效果选择1个发动"）——限制的是效果的发动次数
- DECLARATION_CHOICE：效果内容层面的运行时分支（"宣言卡的种类...宣言的种类的卡不能发动"）——不限制发动次数，但限制每次发动时封锁的实际范围
- 两者可同时存在：若效果同时含"宣言选择"和"1回合1次"频率限制，两者各自独立应用

**LOCK 的触发概率**：
- PASSIVE 类型：触发概率=1.0（只要在场就适用），timing_window_multiplier=1.0，timing_word=N/A
- 不进入连锁（spell_speed=0）→ speed_multiplier 不适用（LOCK 使用独立的持续方式乘数替代）

**LOCK 的费用扣分（对称性惩罚）**：
若 LOCK 为"双方"范围：
- 对 LOCK_SEARCH_DECK → 基础价值 3.5 × 0.80（对称惩罚）= 2.8
- 对 LOCK_SS_FROM_DECK → 基础价值 3.0 × 0.80 = 2.4
- 即对称性惩罚在 ICP 计分中通过范围修饰符的 ×0.80 体现

**LOCK 与 PASSIVE 的关联**：
- trigger_condition == PASSIVE 的效果若包含 LOCK 原子 → 正常计分（LOCK 原子参与 ICP 求和）
- spell_speed = 0（不进入连锁）→ LOCK 不适用 speed_multiplier
- timing_window = 1.0（持续适用，无窗口限制）
- frequency_multiplier 由频率限制决定（通常 NO_RESTRICTION ×2.0，因永续封锁只要卡在场就持续适用）

**LOCK 在 EndBoard 角色中的判定**：
- 若 C 有 LOCK 原子且 trigger_condition == PASSIVE → 自动匹配 R4 (EndBoard)
- LOCK 原子在 role_score 中贡献 +0.5 / 个（作为持续阻抗的量化价值）

**提取规则**（简体中文）：
```regex
# LOCK_SEARCH_DECK
中文: (不能|无法)(用|以).{0,5}(抽卡|抽牌)以外.{0,10}(从卡组|从自己卡组).{0,10}(加入手卡|加手|检索)
      → LOCK_SEARCH_DECK (封锁检索，但不封锁抽卡)
中文: 双方不能从卡组把卡加入手卡
      → LOCK_SEARCH_DECK（范围=双方）
中文: 不能从卡组把卡加入手卡
      → LOCK_SEARCH_DECK（需结合上下文判断"双方"或"仅对方"）

# LOCK_ACTIVATE_SPELL（P34新增·GAP-1：仅魔法封锁）
中文: 宣言魔法.*不能发动      → 先检测"宣言卡的种类"模式→若匹配→DECLARATION_CHOICE，其中魔法选项→LOCK_ACTIVATE_SPELL
中文: 不能发动魔法卡            → LOCK_ACTIVATE_SPELL（范围=OPPONENT_ONLY，若含"双方"→BOTH）
中文: 不能把魔法卡发动          → LOCK_ACTIVATE_SPELL（语义等价）
中文: 魔法卡不能发动            → LOCK_ACTIVATE_SPELL（被动语序变体）

# LOCK_ACTIVATE_TRAP（P34新增·GAP-1：仅陷阱封锁）
中文: 宣言陷阱.*不能发动      → 先检测"宣言卡的种类"模式→DECLARATION_CHOICE，其中陷阱选项→LOCK_ACTIVATE_TRAP
中文: 不能发动陷阱卡            → LOCK_ACTIVATE_TRAP（范围=OPPONENT_ONLY，若含"双方"→BOTH）
中文: 不能把陷阱卡发动          → LOCK_ACTIVATE_TRAP
中文: 陷阱卡不能发动            → LOCK_ACTIVATE_TRAP

# LOCK_ACTIVATE_SPELL_TRAP（魔法·陷阱合并封锁）
中文: 不能发动魔法·陷阱卡        → LOCK_ACTIVATE_SPELL_TRAP（中点分隔，确认为合并封锁）
中文: 不能发动魔法/陷阱卡        → LOCK_ACTIVATE_SPELL_TRAP
中文: 魔法陷阱卡不能发动          → LOCK_ACTIVATE_SPELL_TRAP
# ⚠️ 注意：若文本是"宣言卡的种类（怪兽·魔法·陷阱）"→非合并封锁！→通过DECLARATION_CHOICE机制处理

# LOCK_ACTIVATE_MONSTER_EFFECT（怪兽效果封锁）
中文: 宣言怪兽.*不能发动      → DECLARATION_CHOICE，其中怪兽选项→LOCK_ACTIVATE_MONSTER_EFFECT
中文: 不能发动怪兽效果          → LOCK_ACTIVATE_MONSTER_EFFECT
中文: 不能把怪兽的效果发动      → LOCK_ACTIVATE_MONSTER_EFFECT
中文: 怪兽不能发动              → LOCK_ACTIVATE_MONSTER_EFFECT（需区分"怪兽不能发动效果"vs"怪兽不能召唤"）

# LOCK_DECK_TO_GY（P31新增·GAP-1·GAP-2：卡组送墓封锁）
中文: (不能|无法).{0,30}(从卡组|从自己卡组).{0,20}(送去墓地|送入墓地|送墓|丢到墓地|堆到墓地)
      → LOCK_DECK_TO_GY
# 范围检测（优先于通用 LOCK 提取——先判定是否含"送去墓地/送墓"关键词，避免与 LOCK_SEARCH_DECK 混淆）
中文: 双方不能从卡组把卡送去墓地
      → LOCK_DECK_TO_GY（范围=双方，对称惩罚×0.80）
中文: 不能从卡组把卡送去墓地
      → LOCK_DECK_TO_GY（范围=双方，对称惩罚×0.80，默认 PASSIVE 封锁通常双方均受限）

# 范围检测
中文: 双方不能用      → scope = BOTH_PLAYERS，对称惩罚 ×0.80
中文: 对方不能用      → scope = OPPONENT_ONLY，无惩罚
中文: 不能用（无主语）→ 默认判断：若效果文本含"只要这张卡在"且为 PASSIVE → 通常是 BOTH_PLAYERS（对称封锁）；若为主动触发 → 可能是 OPPONENT_ONLY
```

**LOCK 在 ICP 聚合中的贡献（P34更新·含 activation_window 与 DECLARATION_CHOICE）**：
```
# 若 LOCK 效果含宣言选择（DECLARATION_CHOICE）：
lock_score = max(各选项的 lock_atom.value × scope_modifier × duration_modifier
                 × activation_window_modifier × frequency_multiplier
                 × timing_window_multiplier* × 0.6)
             × flexibility_bonus
# 若 LOCK 效果不含宣言选择（直接封锁）：
lock_score = Σ(lock_atom.value × scope_modifier × duration_modifier
                × activation_window_modifier × frequency_multiplier
                × timing_window_multiplier* × 0.6)
# 其中 lock_atom 涵盖 LOCK_*（全局封锁）和 ATTACK_LOCK_TARGET（单点攻击封锁·P26新增）两种子类型
# *timing_window_multiplier 默认=1.0（PASSIVE 模式持续适用无窗口限制）
#  若 triggered_passive=True（P26新增·I1修复）→ timing_window_multiplier 取触发源的窗口乘数（如 ON_FLIP=0.42）
#  此修正仅对 ATTACK_LOCK_TARGET 等"触发→持续"复合模式锁生效
# activation_window_modifier（P34新增·GAP-2）：UNCONDITIONAL=1.0; ATTACK_WINDOW=0.35; OPPONENT_TURN_ONLY=0.70; 等
# flexibility_bonus（P34新增·GAP-3）：1.0 + 0.05×(n_options - 1)，n_options 为宣言选择中的选项数
```
其中 0.6 为 LOCK 专用缩放系数（高于 PROTECTION 的 0.1 和 FLOATING 的 0.1，因为封锁/压制往往是卡片的核心功能而非辅助属性）。ATTACK_LOCK_TARGET 的贡献由此公式统一计算：单点锁 ×0.6 缩放后 ≈ 0.3~0.5 范围的自然贡献。

---

### G2. 单点攻击封锁（ATTACK_LOCK_TARGET·P26新增·G1修复）

判定边界：对对方场上的**单体怪兽**施加"不能攻击"的持续状态。区别于全局封锁（LOCK_NO_ATTACK，自肃层面限制双方全场攻击）、区别于 RIDER_CANNOT_ATTACK（附着在 SPECIAL_SUMMON 上的负面标记，限制自身召唤的怪兽）、区别于 NEGATE_EFFECT（无效怪兽效果但不封锁攻击）。ATTACK_LOCK_TARGET 是**对外单点压制**——指定对方1只怪兽使其不能攻击，但该怪兽仍可使用效果、可用作素材、可改变表示形式。

**子类型及基准价值**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| ATTACK_LOCK_TARGET | 1.2 | 对场上任意1只对方怪兽施加不能攻击的持续封锁。价值介于软去除 EQUIP_OPPONENT(1.5) 和全局锁 LOCK 之间。比完全去除(DESTROY=2.0)弱——封锁不消灭怪兽，对方仍可将其用作素材、发动效果、改变表示形式。比无效效果(NEGATE_EFFECT=2.5)弱——不封锁怪兽效果发动。比 EQUIP_OPPONENT(1.5)相当——都是"软压制"，压制维度不同（攻击 vs 全场功能） |
| ATTACK_LOCK_TARGET_CONDITIONAL | 0.85 | 攻击封锁附带额外条件（如"只要此卡在场上表侧表示存在"），一旦此卡离场封锁解除。此条件使对手可通过去除此卡来解除封锁，价值 ×0.85 |

**关键属性**：
- `is_targeting: bool`：是否取对象（文本含"指定的"/"作为对象"/"选择"→True）。取对象意味着可被对象抗性规避
- `duration: Enum`：持续时间。WHILE_ON_FIELD（此卡在场期间）→ duration_multiplier=1.0；THIS_TURN → 0.35；PERMANENT → 1.0
- `conditional_on_self_survival: bool`：封锁是否依赖自身在场。若 True → value ×0.85（对手可通过去除此卡解除封锁）
- `scope`：通常为 ANY_MONSTER（场上任意1只怪兽），quality_multiplier = 0.85 × MONSTER_SUB_CONSTRAINT(0.9) = 0.765
- `spell_speed`：取决于触发方式。FLIP触发→spell_speed=1；PASSIVE→spell_speed=0；IGNITION→spell_speed=1
- `source_locations`：{NONE}（无来源概念，效果源自自身在场状态）

**提取规则（简体中文）**：
```regex
# 持续型单体攻击封锁（PASSIVE触发）
中文: (只要|若)这张卡在场上(表侧表示)?存在.{0,20}指定的.{0,10}怪兽(永续)?不能攻击
      → ATTACK_LOCK_TARGET, duration=WHILE_ON_FIELD, conditional_on_self_survival=True
中文: (只要|若)这张卡在场上(表侧表示)?存在.{0,20}(选择|指定|选).{0,10}怪兽.{0,10}不能攻击
      → ATTACK_LOCK_TARGET, duration=WHILE_ON_FIELD, conditional_on_self_survival=True
中文: 这张卡场上存在的时候.{0,20}(指定|选择)的?\d只怪兽(永续)?不能攻击
      → ATTACK_LOCK_TARGET, duration=WHILE_ON_FIELD, conditional_on_self_survival=True  # P26扩展：匹配"这张卡场上存在的时候"语序变体（如暗眼幻想师）

# 反转触发→持续单体攻击封锁（FLIP触发）
中文: 反转[：:].{0,20}(指定|选择)的?\d只怪兽(永续)?不能攻击
      → ATTACK_LOCK_TARGET, trigger_condition=ON_FLIP, duration=WHILE_ON_FIELD, conditional_on_self_survival=True

# 开场即持续（PASSIVE）
中文: 这张卡在怪兽区域存在.{0,20}(对方|对手)场上.{0,20}怪兽不能攻击
      → ATTACK_LOCK_TARGET, trigger_condition=PASSIVE, duration=WHILE_ON_FIELD

# 装备/附着型（装备卡给装备怪兽附加不能攻击）
中文: (装备怪兽|那只怪兽)不能攻击
      → 检查是否为装备/吸收效果上下文 → 若是 → ATTACK_LOCK_TARGET
```

**与 RIDER_CANNOT_ATTACK 的区分（关键）**：

| 维度 | RIDER_CANNOT_ATTACK | ATTACK_LOCK_TARGET（新增） |
|------|---------------------|------------------------------|
| 附着对象 | SPECIAL_SUMMON 原子 | 独立原子 |
| 语义方向 | 对内（限制召唤出的自身） | 对外（对对方怪兽施压） |
| 作用范围 | 特定的 SS 产物 | 场上任意怪兽 |
| 取对象 | 不涉及 | 是（文本含"指定的"→True） |
| 持续性 | 取决于 SS 原子上下文 | WHILE_ON_FIELD（随此卡在场持续） |
| 解除条件 | 离场等 Rider 触发条件 | 此卡离场或变为里侧 |
| value | -0.5（负面骑手） | +1.2（正面对外压制） |

**ATTACK_LOCK_TARGET 在 ICP 聚合中的贡献**：
```
attk_lock_score = lock_atom.value(1.2 or 0.85)
    × quality_multiplier (典型: ANY_MONSTER→0.85 × MONSTER_SUB_CONSTRAINT→0.9 = 0.765)
    × source_location_multiplier (NONE→1.0)
    × speed_multiplier (取决于触发模式)
    × timing_window_multiplier (ON_FLIP→0.42, PASSIVE→1.0, IGNITION→1.0)
    × timing_word_multiplier (FLIP硬编码IF→1.0)
    × frequency_multiplier (FLIP怪兽自动修正→×1.5)
    × symmetry_multiplier (单向效果→1.0)
    × duration_multiplier (WHILE_ON_FIELD→1.0)
```

**在 MAT OBB 中的处理**：
- 若对手卡组核心怪兽需要攻击才能发挥价值（如高ATK打手）→ ATTACK_LOCK_TARGET 计入 OBB
- 若对手怪兽有对象抗性 → ATTACK_LOCK_TARGET 的 is_targeting=True 导致效果被无效
- 若对手可通过去除自身解除封锁 → conditional_on_self_survival=True → OBB 折扣

**示例（暗眼幻想师）**：
- 触发：ON_FLIP → timing_window=0.42
- 效果：ATTACK_LOCK_TARGET(1.2) × quality(0.765) × speed(1.0) × timing_window(0.42) × timing_word(1.0) × frequency(1.5) × symmetry(1.0) = 0.578
- 贡献到 ICP 中（经 0.6×LOCK缩放）：0.578 × 0.6 = 0.347

---

**S. 代破（DESTROY_SUBSTITUTE）**

判定边界：效果文本含"可以作为代替"+"取除"/"送去墓地"/"除外"/"解放"等消费性动作，换取一次不被破坏。**不是"免疫破坏"（PROTECTION），也不是"ON_DESTROYED 触发效果"**——代破是资源消耗型的条件性保护，不进入连锁（spell_speed=0），自动适用。

> **P47-FIX-3·"解放"关键词补充**：代破正则新增"解放"动作覆盖——使用"解放"（Tribute/Release）作为代破手段的卡片不罕见（如巳剑之尊系列三张下级怪兽均使用"把场上的这张卡解放"作为代破手段）。"解放"与"送去墓地"在此场景下结果等价（卡离场进入墓地），但规则处理上有细微差异——"解放"不能被"不能送去墓地"的效果阻止，但能被"不能解放"的效果阻止。框架将"解放"归入DESTROY_SUBSTITUTE_TRIBUTE_SELF子类型（base_value=1.0，等同SEND_SELF），并在规则层面的免疫差异建模中独立处理（见VUL修正）。

子类型及基准价值：

| 子类型 | 价值（每1次） | 说明 |
|--------|-------------|------|
| DESTROY_SUBSTITUTE_DETACH | 1.5 | 取除1个超量素材代替破坏 |
| DESTROY_SUBSTITUTE_SEND_SELF | 1.0 | 自身送墓代替破坏 |
| DESTROY_SUBSTITUTE_TRIBUTE_SELF | 1.0 | **P47新增·FIX-3**：自身解放代替破坏。使用"解放"（Tribute）而非"送去墓地"作为代破的执行动作。虽然结果等价（卡进入墓地），但解放是特定游戏术语，有独立的免疫/反制交互（不能被"不能送去墓地"阻止，但能被"不能解放"阻止）。base_value=1.0（等同SEND_SELF）。提取正则见下方 |
| DESTROY_SUBSTITUTE_BANISH_SELF | 1.2 | 自身除外代替破坏 |
| DESTROY_SUBSTITUTE_DESTROY_OTHER | 1.3 | 破坏自己场上其他卡代替 |
| DESTROY_SUBSTITUTE_DISCARD | 1.4 | 丢弃手卡代替破坏 |

提取规则（简体中文）：
```regex
(可以|能)(把|将)这张卡(\d+)个超量素材取除(作为代替|代替)  → DESTROY_SUBSTITUTE_DETACH
(可以|能)作为代替(把|将)这张卡(\d+)个超量素材取除         → DESTROY_SUBSTITUTE_DETACH
(可以|能)(作为代替|代替)(把|将)这张卡送去墓地              → DESTROY_SUBSTITUTE_SEND_SELF
(可以|能)(作为代替|代替)(把|将)(场上|自己场上)的这张卡解放  → DESTROY_SUBSTITUTE_TRIBUTE_SELF  # P47新增·FIX-3：解放型代破。source_locations={FIELD}。提取后(1) trigger_condition=PASSIVE_SUBSTITUTE；(2) spell_speed强制=0；(3) scope解析联动（见下方四层scope模型）
(可以|能)(作为代替|代替)(把|将)这张卡解放                  → DESTROY_SUBSTITUTE_TRIBUTE_SELF  # 无位置描述的兼容格式，source_locations默认={FIELD}
(可以|能)(作为代替|代替)(把|将)(手卡·墓地|手卡|墓地|场上|自己场上)的这张卡除外 → DESTROY_SUBSTITUTE_BANISH_SELF（**P25修复·GAP-1**：扩展正则以容纳来源位置描述。提取 source_locations 从匹配组："手卡·墓地"→{HAND, GY}；"手卡"→{HAND}；"墓地"→{GY}；"场上"/"自己场上"→{FIELD}；无位置描述→{FIELD}（默认场上的卡被破坏时代破））
(可以|能)(作为代替|代替)(把|将)这张卡除外                  → DESTROY_SUBSTITUTE_BANISH_SELF（无位置描述的兼容旧格式，source_locations 默认={FIELD}）
(可以|能)(作为代替|代替)(把|将)(自己场上)的?.*破坏          → DESTROY_SUBSTITUTE_DESTROY_OTHER
```

**代破的 source_locations 建模（P25新增·GAP-2修复）**：
代破原子新增 `source_locations: Set[Enum]` 字段，记录代破动作的发生来源（而非代破的保护范围——保护范围由 scope 控制）：
- `source_locations = {FIELD}`：代破从场上执行（如自身送墓、取除素材、破坏场上其他卡）。默认值
- `source_locations = {HAND}`：代破从手卡执行（如"把手卡的这张卡除外作为代替"）。手卡代破具有信息不对称优势——对手不知道此卡在手中有代破能力
- `source_locations = {GY}`：代破从墓地执行（如"把墓地的这张卡除外作为代替"）
- `source_locations = {HAND, GY}`：复合来源（如"把手卡·墓地的这张卡除外作为代替"）

代破的 source_locations 对价值的影响（**P25新增·ISSUE-1/ISSUE-5修复**）：
```
source_location_multiplier_destroy_sub = 1.0  # 默认基准（场上代破）
if source_locations == {HAND}: multiplier = 1.30  # 手牌代破惊喜溢价（对手不可见，信息不对称）
if source_locations == {GY}: multiplier = 0.90     # 墓地代破略微打折（对手看不到但无需保持存活）
if source_locations == {HAND, GY}: multiplier = 0.4×1.30 + 0.6×0.90 = 1.06  # 复合来源概率加权
if source_locations == {FIELD}: multiplier = 1.0   # 场上代破（默认，最标准）
```
理由：手卡代破在对手不知情时突然发动，具有"惊喜性"——对手计算斩杀线时无法预判此代破，这在实际对战中是实质优势。手卡代破比场上/墓地代破更难被对手提前规划应对。

**代破的 scope 提取联动（P25新增·GAP-3/ISSUE-2修复·P47增强·FIX-4）**：
代破正则匹配后，需进一步解析保护范围的限定条件并映射为 scopes_groups：
1. 默认 scope = SELF_ONLY（保护自身）
2. 若文本含"自己场上的怪兽"且无其他限定 → scope = SELF_AND_OWN_MONSTERS（保护自己场上全部怪兽）
3. 若文本含"自己场上的[种族/属性/卡种]怪兽"（如"自己场上的不死族怪兽"）→ scope 映射为 `ScopeGroup([ScopeCondition(RACE, "不死族"), ScopeCondition(CONTROL, "OWN")])`
4. 若文本含"[字段X]怪兽" → scope 映射为 `ScopeGroup([ScopeCondition(ARCHETYPE, "字段X"), ScopeCondition(CONTROL, "OWN")])`
5. 复合条件（如种族+控制权）→ 使用 ScopeGroup 的 AND 语义（所有条件必须同时满足）
6. **P47新增·FIX-4·四层复合scope模型**：当文本含"自己场上的其他的[种族]族怪兽"（如巳剑之尊麁正效果②："自己场上的其他的爬虫类族怪兽"）→ scope包含以下四层约束：
   - RACE:"爬虫类族" → quality ×0.80（单种族约束，约15~20%怪兽池）
   - CONTROL:"OWN" → quality ×0.90（控制权约束，己方场上，约50%怪兽）
   - self_excluded:True → quality ×0.92（"其他的"排除C自身，减少1个候选项）
   - CARD_TYPE:"MONSTER" → quality ×0.90（"怪兽"隐式约束——保护仅限于怪兽而非魔陷。场上被破坏的也可能是魔陷，代破不保护它们）
   - AND 复合惩罚 → ×0.90（四层AND复合的额外门槛）
   - **合成 quality_multiplier ≈ 0.80 × 0.90 × 0.92 × 0.90 × 0.90 = 0.537 → 保守取 0.50~0.55**
   - 旧版仅建模两层（RACE+OWN）→ quality = 0.80×0.90×0.85² = 0.578 → 高估约7~15%
7. 提取规则扩展：检测"自己场上的其他的"前缀 → (a) 标记 CONTROL:OWN；(b) 标记 self_excluded=True；(c) 检测"怪兽" → 标记 CARD_TYPE:MONSTER（区分于魔陷保护）。"其他的"后的种族/属性限定按原有规则处理

代破效果的关键属性：
- `spell_speed = 0`（不进入连锁）——**强制覆盖** ON_DESTROYED 的白名单推演
- `trigger_condition = PASSIVE_SUBSTITUTE`（**P47新增·FIX-2**：代破效果专用枚举，区别于ON_DESTROYED触发式枚举和PASSIVE传统永续枚举）
- `frequency_restriction = RESOURCE_BOUNDED`：可用次数 = floor(素材数/每次消耗)。默认 max_uses = 2
- `frequency_multiplier = 1.0 + 0.3 × (max_uses - 1)`（2次→×1.3，上限×2.0）。**P47新增·FIX-6**：若卡的频率声明为HARD_OPT_PER_EFFECT（如"这个卡名的①②的效果1回合各能使用1次"），代破的frequency_multiplier受HARD_OPT_PER_EFFECT约束，取min(RESOURCE_BOUNDED, HARD_OPT_PER_EFFECT对应乘数)。即HARD_OPT_PER_EFFECT → min(1.3, 1.0) = 1.0（每回合最多1次，无论RESOURCE_BOUNDED理论上有多少次可用）。详见§2.5频率限制min聚合规则
- `timing_window = 1.0`（自动适用，无需触发窗口）
- `scope` 默认 = SELF_ONLY。**P25增强·GAP-3修复·P47增强**：代破提取后联动 scopes 解析——若文本含"自己场上的[种族]怪兽"（如"自己场上的不死族怪兽被战斗·效果破坏的场合"），则 scope 映射按四层复合模型计算；若含"自己场上的[字段]怪兽"则同理；若仅含"自己场上的怪兽"（无种族/字段限定）则 scope=SELF_AND_OWN_MONSTERS。保护范围的窄化使代破的实际贡献应做折扣：种族限定 + self_excluded + MONSTER四层 → quality≈0.50~0.55；字段限定四层 → quality≈0.42~0.48；SELF_ONLY → ×1.0；SELF_AND_OWN_MONSTERS → ×0.7（宽但需场上还有己方怪兽）
- `source_locations: Set[Enum]`（**P25新增**）：记录代破动作的来源位置，影响代破价值乘数（见下方 `source_location_multiplier_destroy_sub`）

代破的适用场景：默认覆盖战斗破坏+效果破坏（除非文本明确指定仅某一类）。

**代破效果的 ICP 聚合（P25增强·ISSUE-1/ISSUE-5修复）**：
```
destroy_substitute_score = Σ(dest_sub_atom.value × source_location_multiplier_destroy_sub × max_uses_ratio × frequency_multiplier × 0.15)
```
- `source_location_multiplier_destroy_sub`：代破来源位置乘数（见上方 source_locations 建模）。手卡代破 ×1.30（惊喜溢价），墓地代破 ×0.90，场上代破 ×1.0，复合来源取概率加权
- `max_uses_ratio = min(max_uses, 3) / 3`
- `0.15` 为代破专用缩放系数（介于 PROTECTION 0.1 和 LOCK 0.6 之间）
- PASSIVE 类型的代破效果使用此独立路径，不适用 speed_multiplier 和 timing_window_multiplier

**代破在 EndBoard 角色中的判定**（§5.5）：若 C 有 DESTROY_SUBSTITUTE 原子 → 视为"软阻抗"，role_score 附加 +0.5。

**代破在 DB（§6.1）中的贡献**：代破对破坏类去除提供 bypass_value = 1.0。非破坏类去除不受影响。

**代破在 VUL（§6.3）中的修正**：代破对破坏类去除使 threat ×0.5，对非破坏类不变。

---

**U. 祭品数量增益（TRIBUTE_SUBSTITUTE_DOUBLE·P24新增·G11）**

判定边界：该卡自身带有"用于上级召唤时作为2只（或N只）解放"的被动增益能力。这不是主动发动的效果，而是该卡固有的召唤便利性属性——类似于 is_tuner 之于同调召唤，此属性使该卡在上级召唤场景中具有"倍化祭品"的价值。

| 子类型 | 价值 | 说明 |
|--------|------|------|
| TRIBUTE_SUBSTITUTE_DOUBLE | 1.2 | 自身可作为2只的数量解放（默认值，适用于"可以作为2只的数量解放"模式） |
| TRIBUTE_SUBSTITUTE_TRIPLE | 1.8 | 自身可作为3只的数量解放（如"这张卡可以作为3只的数量解放"——极为罕见） |
| TRIBUTE_SUBSTITUTE_DYNAMIC | 0.7×N | 自身可作为N只解放（N从文本提取）。默认 N=2 |

**特性**：
- `spell_speed = 0`（不进入连锁，自动适用的规则属性）
- `trigger_condition = USE_FACILITATION`（不触发，不发动，是卡牌自身的被动增益规则）
- `frequency_multiplier = 1.0`（无"次数"概念——只要此卡在场且被用于上级召唤，该增益始终适用）
- `timing_window = 1.0`（持续适用，无需触发窗口）
- `timing_word = N/A`
- `quality_multiplier = 1.0`（无范围约束，仅作用于自身）

**TRIBUTE_SUBSTITUTE_DOUBLE 的 ICP 聚合**：
```
tribute_multiplier_score = base_value × 0.15 × discount_factor
```
- `0.15` 为被动增益专用缩放系数
- `discount_factor`：若 D 中存在 ≥3 张需要祭品的上级怪兽（Lv5+）→ 1.0；若 D 中仅 1~2 张 → 0.6；若 D 中无上级怪兽 → 0.2（"双祭品"无人利用，基本是闲置属性）
- **条件激活 discount**：若该卡有效果可将自身特召上场（如 SS_SELF_FROM_HAND），则 discount_factor ×1.5（自跳上场后被用作祭品的实际可行性显著提高）

**在 tribute_ease 中的贡献**（§4.1.1·G14扩展）：
- 此卡的 TRIBUTE_SUBSTITUTE_DOUBLE 属性在 `tribute_ease` 公式中被扫描，为 D 中上级怪兽提供"等价祭品供给"修正
- 若此卡有效果可特召自身 → 有效等价祭品 = N（自身可作为N只解放）
- 若此卡无自身特召手段需占用通召 → 有效等价祭品 = N × 0.5

**与 COST_TRIBUTE 的关系澄清**：
- COST_TRIBUTE（-2.0）是费用的扣除——"解放自己场上1只怪兽作为费用"
- TRIBUTE_SUBSTITUTE_DOUBLE（+1.2）是正收益——"自身被用作素材时等效于提供更多祭品价值"
- 两者是互补关系：COST_TRIBUTE 是这卡的某个效果发动时支付"解放"的费用（扣分），TRIBUTE_SUBSTITUTE_DOUBLE 是这卡自身出场后被别人用于上级召唤时的增益（加分）

**V. 素材角色灵活性（MATERIAL_ROLE_FLEX·P27新增·GAP-2修复）**

判定边界：该卡在同调召唤（或其他召唤方式）时，可以临时改变其素材角色属性（如从 Tuner 变为 non-Tuner、从龙族变为任意种族等）。这不是主动发动的效果，而是该卡固有的召唤便利性属性——使一个 Tuner 怪兽获得"可充当非调整素材"的第二身份，大幅提升同调展开灵活度。

| 子类型 | 价值 | 说明 |
|--------|------|------|
| MATERIAL_ROLE_FLEX_TUNER_SWITCH | 1.3 | 自身作为同调素材时可当作非调整怪兽使用（从Tuner→non-Tuner切换）。默认值，适用于"可以把这张卡当作调整以外的怪兽使用"模式 |
| MATERIAL_ROLE_FLEX_TUNER_TO_TUNER | 1.0 | 非调整怪兽可当作调整使用（反向切换，极罕见但仍存在）。价值低于正向切换，因为非调整怪兽数量远多于调整，"再多一只调整"的价值通常低于"多一只非调整" |
| MATERIAL_ROLE_FLEX_ATTRIBUTE_SWITCH | 0.8 | 当作任意属性素材使用（如"可以当作任意属性怪兽使用"） |
| MATERIAL_ROLE_FLEX_RACE_SWITCH | 0.7 | 当作任意种族素材使用 |

**特性**：
- `spell_speed = 0`（不进入连锁，自动适用的规则属性）
- `trigger_condition = USE_FACILITATION`（子类型B：素材角色翻转）
- `frequency_multiplier = 1.0`（无"次数"概念——只要此卡在场且被用于同调召唤，该增益始终适用）
- `timing_window = 1.0`（持续适用，无需触发窗口。玩家主动控制同调召唤的时机，近似可主动触发修正 ×1.5，但因该增益是"被动适用"（不是玩家主动选发），实际不适用主动触发修正）
- `timing_word = N/A`
- `quality_multiplier = 1.0`（无范围约束，仅作用于自身）
- `is_self = True`（仅作用于自身，不改变其他怪兽的素材角色）

**MATERIAL_ROLE_FLEX 的 ICP 聚合**：
```
role_flex_icp = base_value × 1.0（频率） × 1.0（timing_window） × 1.0（quality） = base_value
```

**在 ISD 中的影响**：
- 此卡作为 Tuner 被 ISD 计入时，同时也可计入非调整素材池——等效于"1张卡提供2种素材角色"
- 在 find_synchro_combinations(target_level, D) 中（§9.5）：
  - Tuner 池中的此卡同时出现在 non_tuner_pool 中（作为等效非调整）
  - 当同调目标所需非调整素材不足时，此卡的"双身份"可缓解缺非调整的瓶颈
  - 例：目标 L7 同调需要 Tuner(1) + non-Tuner(6)，但 D 中仅有 Tuner(C) 和若干 L4 non-Tuner → 无 L6 non-Tuner 时，此卡作为 non-Tuner + L4 仍无法出 L7。但当 Tuner(C)=L3, non-Tuner(D)=L4 时，此卡可充当 L3 non-Tuner 或 L3 Tuner，提供额外的组合路径
- 在 SYN 维度的 trait_synergy 中：
  - 此属性为 D 中所有同调怪兽提供 +0.2 协同分（"Tuner可当非调整"=素材灵活性加成）
  - 对于依赖精确等级 matching 的同调卡组（如"等级8 同调"需要 Tuner(3)+non-Tuner(5)），此属性可显著降低卡手率

**与其他原子类型的关系**：
- 与 TRIBUTE_SUBSTITUTE_DOUBLE 并列：两者都是 USE_FACILITATION 的映射原子，但作用于不同召唤方式（上级 vs 同调）
- 与 USE_RESTRICTION 互为镜像：USE_RESTRICTION 是"不能作为XX素材"（负），MATERIAL_ROLE_FLEX 是"可当作YY素材使用"（正）
- 与 COST_TRIBUTE / COST_SYNCHRO_MATERIAL 无关：MATERIAL_ROLE_FLEX 不是费用扣除，而是被动增益

**提取正则（简体中文）**：
```regex
(可以)?(把自己场上的)?(这张卡|此卡)(作为同调素材|在同调召唤)(的场合)?，(可以)?(把这张卡|此卡)?当作调整(以外)?的怪兽使用
(可以)?当作(调整|非调整)怪兽(使用|作为素材)
```

**示例（娱乐伙伴 时事秀舞者 效果②）**：
- base_value = 1.2（可作为2只解放）
- D 中假设有 2 张 Lv5+ 上级怪兽 → discount_factor = 0.6
- 该卡有效果①（SS_SELF_FROM_HAND 自身特召）→ discount_factor ×1.5 = 0.9
- tribute_multiplier_score = 1.2 × 0.15 × 0.9 = 0.162

---

**W. 卡名变更（NAME_CHANGE·P34新增·GAP-4·CRITICAL）**

判定边界：效果主动改变自身（或场上其他卡）的卡名，使其在效果持续期间被视为另一张卡名。区别于 NAME_TREATED_AS_SPECIFIC_CARD（非效果性规则声明，spell_speed=0，永久生效），NAME_CHANGE 是**主动发动的效果**（spell_speed≥1，有时限，可被无效）。区别于 NAME_TREATED_AS_ARCHETYPE（字段级别的规则声明）。

卡名变更的战略价值维度：

| 价值维度 | 说明 | 量化方式 |
|---------|------|---------|
| 自我协同 | 变成另一张「字段内」卡后，可触发依赖该卡名的效果（如检索、苏生） | SYN 维度中为该卡增加依赖目标卡名的协同路径 |
| 字段内灵活性 | 在字段内可充当任意成员的名字，增加 COMBO 弹性 | base_value × 1.2（字段内灵活溢价） |
| HARD_OPT 绕过 | 若有效果限定"「XX」的效果1回合只能使用1次"，变名后可绕过（因变为不同的卡名） | +0.8 战略溢价 |
| 同名卡规避 | 规避"同名卡只能有1张在场"等限制 | +0.5 |
| 素材适配 | 作为需要特定卡名的召唤素材（如同调/超量/融合/链接） | ISD 中提供等效素材供给 |

**子类型及基准价值**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| NAME_CHANGE_ARCHETYPE | 1.0 | 变更为同字段内任意卡名（如本卡「古代的齿车机械」→宣言1个「零件」怪兽卡名）。范围限定于自身所属字段内，灵活性中等。base_value=1.0 反映"字段内变形"的基础战略价值 |
| NAME_CHANGE_ANY | 1.5 | 变更为任意卡名（不限字段，全卡池可选）。极度灵活——可变成任何需要的卡名用于检索/素材/协同。如"No.26 次元孔路 章鱼航路"等可宣言任意卡名的效果 |
| NAME_CHANGE_EXACT | 0.8 | 变更为指定卡名（如"这张卡当作「青眼白龙」使用"——只能变为固定卡名，无选择余地）。最窄范围，战略灵活性最低 |
| NAME_CHANGE_COPY | 1.3 | 复制场上/墓地某卡的卡名（来源可控性更高——玩家选择复制哪张卡的名字）。如"这张卡的卡名当作和场上的1只怪兽相同卡名使用" |
| NAME_CHANGE_UNTIL_END_PHASE | 见duration | 临时变名（直到结束阶段/回合结束）。value = 对应子类型的 base_value × duration_multiplier(0.4) |
| NAME_CHANGE_THIS_TURN | 见duration | 本回合内变名。value = 对应子类型的 base_value × duration_multiplier(0.35) |
| NAME_CHANGE_PERMANENT | 2.0 | 永久变名（极罕见——效果结算后永续维持新卡名）。因为永久变更的战略影响最大（可被持续检索、作为永久素材替代）。若含"这张卡的卡名当作「XX」使用"且无时间限制关键词 → 可能是 NAME_TREATED_AS_SPECIFIC_CARD（规则声明）而非 NAME_CHANGE（主动效果），需消歧判断 |

**关键属性**：
- `spell_speed`：取决于触发方式。IGNITION 触发 → spell_speed=1；ON_SUMMON 触发 → spell_speed=1；若文本含"对方回合也能发动" → spell_speed=2
- `duration`：UNTIL_END_PHASE（直到结束阶段）→ duration_modifier=0.4；THIS_TURN → 0.35；PERMANENT → 1.0
- `scope`：限定可变名的范围。ARCHETYPE("零件") → quality_multiplier=0.30（仅限字段内卡名，极窄）；EXACT_NAME("青眼白龙") → 0.60（仅1个卡名）；ANY → 1.0（全卡池）
- `is_self`：True（默认，自身变名）或 False（改变其他卡的卡名——极为罕见）
- `declaration_choice`：若变名需要"宣言1个卡名"→ 标记 declaration_choice=True，灵活性加分（见下文宣言选择联动）

**NAME_CHANGE 与宣言选择（DECLARATION_CHOICE）联动**：
当 NAME_CHANGE 效果含"宣言1个「字段」怪兽的卡名"时：
- 在 ScopeCondition 中设置 scope=ARCHETYPE("零件")，quality_multiplier=0.30（字段内选择空间）
- 宣言选择灵活性加分：若字段内有 N 个不同卡名的怪兽 → flexibility_bonus = 1.0 + 0.03 × min(N-1, 5)（每个额外选项提供 3% 灵活度加成，上限 5 个额外选项 = +15%）
- 例：零件字段有 6 个不同卡名怪兽 → flexibility_bonus = 1.0 + 0.03 × min(5, 5) = 1.15

**NAME_CHANGE 与 HARD_OPT 绕过的战略价值（P34新增·GAP-5）**：
若变为不同的卡名，该回合内原卡名的 HARD_OPT 限制对变名后的此卡不再适用（因为卡名已经变了）。此绕过的战略价值取决于该卡是否有其他效果受 HARD_OPT 限制：
- 若此卡仅有 NAME_CHANGE 一个效果 → 绕过价值 = 0（变名本身不受 HARD_OPT 限制，无利益）
- 若此卡有其他效果（如效果①封锁）且全卡有 HARD_OPT_CARDNAME 限制 → 变名后可用另一张同名 copy 再次发动效果①（因为卡名变了，同名限制不再触发）→ 绕过价值 = 0.8
- 注入 SYN 维度：若 D 中有其他卡名可配合变名后的新卡名（如零件字段的检索卡可检索变名后的此卡），则 NAME_CHANGE 的 SYN 价值额外 +0.3

**提取规则（简体中文）**：
```regex
# NAME_CHANGE_ARCHETYPE（字段内变名）
中文: 宣言1个「([^」]+)」怪兽的卡名才能发动。直到结束阶段，这张卡当作和宣言的卡同名卡使用
      → NAME_CHANGE_ARCHETYPE, scope=ARCHETYPE("字段名"), duration=UNTIL_END_PHASE, declaration_choice=True

# NAME_CHANGE_ANY（任意卡名）
中文: 宣言1个卡名才能发动。这张卡当作和宣言的卡同名卡使用
      → NAME_CHANGE_ANY, scope=ANY, declaration_choice=True

# NAME_CHANGE_COPY（复制卡名）
中文: (这张卡的)?卡名(直到|在).{0,10}当作和(场上|墓地)的1只怪兽相同卡名使用
      → NAME_CHANGE_COPY, scope=ANY（实际受来源约束，但可选择性复制不同卡）

# NAME_CHANGE_EXACT（指定卡名）
中文: (这张卡的)?卡名当作「([^」]+)」使用（且效果文本含"发动"关键词或有时限）
      → NAME_CHANGE_EXACT（需区分 NAME_TREATED_AS_SPECIFIC_CARD——后者无"发动"关键词、无时间限制、非效果性规则声明）

# 持续时间提取
中文: 直到结束阶段      → duration=UNTIL_END_PHASE, duration_modifier=0.4
中文: 直到回合结束      → duration=UNTIL_END_PHASE, duration_modifier=0.4
中文: 这个回合          → duration=THIS_TURN, duration_modifier=0.35
中文: （无时间关键词）   → 检查是否为规则声明——若是→NAME_TREATED_AS_SPECIFIC_CARD；若是效果→默认UNTIL_END_PHASE
```

**NAME_CHANGE 在 ICP 聚合中的贡献**：
```
name_change_score = name_change_atom.value
    × quality_multiplier（scope 范围乘数——字段限定→0.30; 精确卡名→0.60; 任意→1.0）
    × duration_modifier（UNTIL_END_PHASE→0.4; THIS_TURN→0.35; PERMANENT→1.0）
    × speed_multiplier（spell_speed=1→1.0; spell_speed=2→1.3）
    × timing_window_multiplier（IGNITION→1.0; ON_SUMMON→1.0×可主动触发修正1.5=1.5）
    × timing_word_multiplier
    × frequency_multiplier
    × flexibility_bonus（若有宣言选择→1.0+0.03×min(N-1,5); 否则1.0）
    × 0.25（NAME_CHANGE 专用缩放系数——卡名变更是辅助性效果，通常不是卡片的核心功能，缩放系数介于 PROTECTION(0.1) 和 LOCK(0.6) 之间）
```

**示例（古代的齿车机械 效果②）**：
```
NAME_CHANGE_ARCHETYPE base_value = 1.0
quality_multiplier = ARCHETYPE("零件") = 0.30
duration_modifier = UNTIL_END_PHASE = 0.4
speed_multiplier = spell_speed=1 → 1.0
timing_window_multiplier = IGNITION → 1.0 × 可主动触发修正 1.5 = 1.5
timing_word_multiplier = 1.0（起动效果无"时/场合"）
frequency_multiplier = SOFT_OPT → ×1.5
flexibility_bonus = 假定零件字段有6个怪兽 → 1.0 + 0.03×5 = 1.15
name_change_score = 1.0 × 0.30 × 0.4 × 1.0 × 1.5 × 1.0 × 1.5 × 1.15 × 0.25 = 0.078

# 低估了吗？NAME_CHANGE 的主要价值不在 ICP 自身，而在 SYN 协同路径中：
# 变名后此卡可被零件字段的检索卡（如"零件补充"等）检索，也可作为需要特定零件卡名的素材
# SYN 中的隐式协同贡献 ≈ 0.15~0.25（取决于 D 中零件字段协同卡的密度）
# 总贡献（ICP + SYN）≈ 0.078 + 0.20 = 0.278 ——这才是 NAME_CHANGE 的真实价值区间
```

**NAME_CHANGE 在 SYN 维度中的隐式协同**：
- 变名后，此卡可触发 D 中依赖特定零件卡名效果（如"自己场上有「绿色零件」存在的场合"的条件满足）
- 变名后，此卡可作为需要该卡名作为素材的同调/超量/融合/链接召唤的条件满足者
- 在 trait_synergy 中：此卡为 D 中所有"提及零件字段卡名"的效果提供 +0.1×(字段内卡名数) 的协同分

**NAME_CHANGE 与 NAME_TREATED_AS_SPECIFIC_CARD 的消歧判断**：
| 维度 | NAME_CHANGE（主动效果） | NAME_TREATED_AS_SPECIFIC_CARD（规则声明） |
|------|------------------------|----------------------------------------|
| spell_speed | ≥1（进入连锁） | 0（不进入连锁） |
| 可否被无效 | 可（能被效果无效化） | 不可（规则，不能被无效化） |
| 时限 | 通常有（"直到结束阶段"） | 永久（"只要在场上存在"） |
| 文本特征 | 含"发动"关键词 | 无"发动"关键词，含"规则上"或"当作" |
| 提取优先级 | 先检查是否含"发动"→若是→NAME_CHANGE；否则→NAME_TREATED_AS_SPECIFIC_CARD | |
| 对 SEARCH_ACC 影响 | 临时（仅在变名期间可被检索） | 永久（始终可被检索） |

---

**Y. 反制免疫（ANTI_CHAIN·P45新增·GAP-8修复）**

判定边界：效果文本声明"不能对应（这张卡/这个效果/自己魔法·陷阱卡）的发动把（魔法·陷阱·怪兽的）效果发动"——即对手不能连锁。这不是传统LOCK（不能用卡），也不是传统PROTECTION（不受效果影响），而是**反制免疫**——对手无法在连锁上响应。

**子类型及基准价值**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| ANTI_CHAIN_SELF_EFFECT | 2.5 | 仅该效果自身的发动不能被连锁（如"不能对应这个效果的发动把魔法·陷阱·怪兽的效果发动"）。单效果级别免疫，base=2.5（反射手坑/反制手段的价值） |
| ANTI_CHAIN_SELF_CARD | 3.0 | 这张卡的全部效果发动不能被连锁（如反击陷阱"不能对应这张卡的发动..."）。卡级别免疫，base=3.0 |
| ANTI_CHAIN_GLOBAL_ST | 3.5 | 自己全部的魔法·陷阱卡效果的发动不能被连锁（如"这个回合，对方不能对应自己的魔法·陷阱卡的效果的发动把魔法·陷阱·怪兽的效果发动"）。全局魔陷免疫，base=3.5 |
| ANTI_CHAIN_GLOBAL_ALL | 4.0 | 自己全部卡/效果的发动不能被连锁（最广域反制免疫）。base=4.0 |

**关键属性**：
- `spell_speed`：取决于父Effect的spell_speed（若为PASSIVE→spell_speed=0，不进入连锁；若为触发效果→继承父Effect的spell_speed）
- `duration`：从文本提取。THIS_TURN→duration_modifier=0.35；WHILE_ON_FIELD→1.0；PERMANENT→1.0
- `scope`：SELF_ONLY（自身效果/卡的发动不能被连锁——总是自身）
- `frequency_multiplier`：继承父Effect的频率限制
- `timing_window`：继承父Effect的timing_window

**提取正则（简体中文）**：
```regex
# ANTI_CHAIN_SELF_EFFECT（单效果级）
不能对应这个效果的发动把(魔法·陷阱·怪兽的|怪兽的|魔法·陷阱的)?效果发动
不能对应这张卡的发动把(魔法·陷阱·怪兽的|怪兽的|魔法·陷阱的)?效果发动

# ANTI_CHAIN_GLOBAL_ST（全局魔陷级）
对方不能对应自己的魔法·陷阱卡的效果的发动把(魔法·陷阱·怪兽的|怪兽的|魔法·陷阱的)?效果发动
这个回合，对方不能对应自己的(魔法·陷阱)?卡的效果的发动把(魔法·陷阱·怪兽的|怪兽的|魔法·陷阱的)?效果发动

# ANTI_CHAIN_GLOBAL_ALL（全局全部卡级）
对方不能对应自己的(卡|效果)的发动把(魔法·陷阱·怪兽的|怪兽的|魔法·陷阱的)?效果发动
```

**在 MAT/DB 中的处理**：
- DB：ANTI_CHAIN 防止对手在连锁上响应 → bypass_value = 1.5（等效无效发动——对手的反制手段被完全封锁）
- OBB：若对手卡组依赖手坑/反制陷阱进行阻抗 → ANTI_CHAIN 使这些阻抗全部失效
- 在 VUL 中：ANTI_CHAIN 使对手的无效/去除效果无法连锁此卡 → 提升此卡效果的结算可靠性

**ANTI_CHAIN 的 ICP 聚合**：
```
anti_chain_score = base_value × duration_modifier × 0.25（ANTI_CHAIN专用缩放系数）
# ANTI_CHAIN是辅助性免疫效果，通常不是卡片的核心功能
```

---

**Z. 自身通常召唤成本减免（NORMAL_SUMMON_COST_REDUCTION·P51新增·ARCH-1）**

判定边界：卡片自身的效果文本声明在特定条件下可以减免自身的通常召唤手续（祭品数量减少）。与TRIBUTE_SUBSTITUTE_DOUBLE（U·§3.2.1·"此卡可作为2只祭品"，方向相反——是为他者提供支援）和tribute_ease（§4.1.1·D中他者提供的支援）的关键区别：此原子是**卡片自身减免自己的出场成本**。

**子类型及基准价值**：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| NORMAL_SUMMON_COST_REDUCTION_CONDITIONAL | 2.0 | 条件性减免：需要满足场上条件才能免祭品（如"自己场上有XX卡2张以上存在的场合，这张卡可以不用解放作召唤"）。base=2.0反映"条件满足→Lv5-6从7.0ISD提升至10.0ISD"的价值增量 |
| NORMAL_SUMMON_COST_REDUCTION_UNCONDITIONAL | 2.5 | 无条件减免（如"这张卡可以不用祭品作通常召唤。那个场合，这张卡的原本攻击力变成1400"）。base=2.5，但因为通常伴有面板惩罚（ATK降低），实际净收益需扣除面板惩罚 |
| NORMAL_SUMMON_COST_DOUBLE_REDUCTION | 3.5 | 双祭品减免：Lv7+怪兽条件性免2只祭品（如"神兽王 巴巴罗斯"—3只祭品版免2只）。base=3.5，反映"Lv7+从ISD=4.0提升至7.0~10.0"的更大价值增量 |

**关键属性**：
- `trigger_condition`：CONDITIONAL_NORMAL_SUMMON_MODIFICATION（触发时已正确判定）
- `spell_speed`：0（不进入连锁——这是通常召唤手续的规则变更，非发动类效果）
- `condition_threshold`：从条件文本提取的阈值（如"2张以上"）。在ISD conditional_cost_factor中使用
- `condition_text`：条件文本（如"自己场上有「娱乐伙伴」卡2张以上存在"）。提取条件涉及的字段名用于ISD中P(condition_met|D)的估算

**提取正则（简体中文）**：
```regex
# CONDITIONAL_REDUCTION（条件性减免）
(.+?)的场合[，,]这张卡可以不用解放作召唤
(.+?)存在的场合[，,]这张卡可以不用解放作召唤

# UNCONDITIONAL_REDUCTION（无条件减免）
这张卡可以不用(?:解放|祭品)作(?:通常)?召唤

# DOUBLE_REDUCTION（双祭品减免·Lv7+）
这张卡可以不用(?:解放|祭品)作(?:上级)?召唤  # 对Lv7+卡匹配
```

**ISD中的处理（见§4.1.1 ISD conditional_cost_factor）**：
此原子不在ICP中直接贡献价值（它不是"发动→产生收益"），而是在ISD中作为修正因子：
```
ISD_effective = max(base_ISD(Lv), reduced_ISD × P(condition_met | D))
# 例：槌子巨象Lv6 → base_ISD=7.0（需1祭品）
# 效果①条件下reduced_ISD=10.0（免祭品）
# P(condition_met | D) = D中EM卡密度估算
# → ISD_effective = max(7.0, 10.0 × 0.65) = 6.5~10.0
```

**与VUL的关系**：
此原子本身不改变VUL（不改变卡在场上的存活性），但间接影响——更高的ISD意味着卡更容易出场→VUL中"出场后存活"的窗口概率略微提升（更快出场=更早开始发挥作用）。

**影响范围**：~50+卡（「可变机兽 炮手龙」「神兽王 巴巴罗斯」「雾之王」「神禽王 亚力克特尔」「娱乐伙伴 槌子巨象」等）

---

**X. 纯战力/身板价值（BATTLE_STAT_VALUE·P37新增·通常怪兽覆盖修复）**

判定边界：怪兽自身的 ATK/DEF/等级赋予其基本的"场上存在价值"——这是一张卡即使没有任何效果文本也能在游戏中发挥的核心功能。此原子不是从效果文本提取，而是从卡片数据库字段（ATK/DEF/Level）通过统计基线模型机械计算。

**设计原理**：通常怪兽（monster_type==NORMAL）的 desc 字段是纯风味文本，不含任何游戏机制信息。但它们在游戏中仍有固有的战斗价值——1800 ATK 意味着可以直接攻击对方、可以战破 ATK ≤ 1800 的怪兽、可以在对方攻击时作为防御屏障。框架必须为这种情况提供替代 ICP 路径。

**触发条件**：
- 此原子在以下两种情况启用：
  1. `monster_type == NORMAL`（通常怪兽）→ 自动启用，作为 ICP 的主要（可能是唯一）贡献来源
  2. `monster_type != NORMAL`（效果怪兽）→ 也启用，作为补充性 ICP 贡献（效果怪兽的身板价值叠加在其效果价值之上）
- 此原子默认 frequency_multiplier = 1.0（每回合可进行一次战斗交互，但受限于场上存活时间）
- 此原子不需要 spell_speed / timing_window / trigger_condition（战斗是规则动作，非效果）

**基准价值（base_value）**：
```
BATTLE_STAT_VALUE_base = ATK_normalized_value + DEF_normalized_value + LEVEL_normalized_value
```

**ATK 归一化价值**（基于 cards.cdb 全局统计基线·P39细粒度拆分·P53非线性扩展）：

| ATK 范围 | 等级基准 | 归一化价值 | 说明 |
|----------|---------|-----------|------|
| ATK ≥ 8000 | 超上级·致命级 | 6.0 | **P53新增·ARCH-8**：OTK级致命打点，单次直接攻击可结束游戏（8000=满LP）。战斗中绝对无敌（除非对手有ATK≥8000或战破免疫）。非线性溢价×2.0相对3000基准 |
| 5000 ≤ ATK < 8000 | 超上级·碾压级 | 4.5 | **P53新增·ARCH-8**：一次攻击过半LP（5000/8000=62.5%），战斗中几乎无人能挡。对手只能通过效果去除处理，不能依赖战斗破坏 |
| 4000 ≤ ATK < 5000 | 超上级·准碾压级 | 3.8 | **P53新增·ARCH-8**：可战破几乎所有下级+中上级+大部分上级（除少数4000+ATK终端）。战斗中天敌极少 |
| ATK ≥ 3000 | 远高于同等级期望 | 3.0 | 终端级打点，战斗中几乎无天敌 |
| 2500 ≤ ATK < 3000 | 高于同等级期望 | 2.2 | 上级怪兽标准打点，可战破绝大多数下级 |
| 2000 ≤ ATK < 2500 | 同等级中上 | 1.5 | 超过多数下级怪兽（常见下级 ATK 1800~2000） |
| 1600 ≤ ATK < 2000 | 同等级中等 | 0.7 | 可战破低 ATK 怪兽，处于常见下级基准线附近。**P39修复·P39-3**：旧表1500~2000统一为0.8，但1600 ATK（能战破1500线）与1800 ATK（能战破1700线）有实战差异，现拆分为独立档 |
| 1400 ≤ ATK < 1600 | 同等级中下·上段 | 0.50 | 可战破 ATK 1300~1500 区间的部分下级/TOKEN，高于"完全无力"标准线。**P40-1修复**：旧表1300~1600统一为0.45，现拆分为1400~1600（0.50）和1300~1400（0.40），与下一档(1000~1300→1100~1300=0.30)的差异因子从1.8×平滑为1.33× |
| 1300 ≤ ATK < 1400 | 同等级中下·下段 | 0.40 | 刚过"被几乎所有下级战破"的最低安全线。**P40-1新增**：拆分自旧1300~1600档，使其与同层各档跳跃趋于平滑 |
| 1100 ≤ ATK < 1300 | 同等级较低·上段 | 0.30 | 战斗中明显脆弱，但优于更低 ATK 的完全无力档。**P40-1修复**：旧表1000~1300统一为0.25，现拆分为1100~1300（0.30）和1000~1100（0.22），使1000~1400全段的阶梯跃迁均控制在1.4×以内 |
| 1000 ≤ ATK < 1100 | 同等级较低·下段 | 0.22 | 极低 ATK，可战破少数 TOKEN，但被绝大多数下级碾压。**P40-1新增**：拆分自旧1000~1300档，作为"仍有一点战斗力"的最低档位 |
| 500 ≤ ATK < 1000 | 同等级极低-可微量战斗 | 0.12 | 可战破ATK 0~400的TOKEN/极弱效果怪兽，但被几乎所有正常下级碾压。**P38修复·G1**：旧表将ATK<1000全归为0.0，使得0 ATK与900 ATK无区分度。拆分后500 ATK（如"火山鼠"）与0 ATK的差异可被量化 |
| ATK < 500 | 同等级极低-完全无力 | 0.0 | 战斗中完全无力（如"？"ATK=0 等）。注：0~499 ATK连大多数TOKEN都无法战破 |

**「钢铁巨神像」P40示例**：ATK 1400 → "1400~1600"档 → 归一化价值 = 0.50（旧P39表0.45）。P40-1修复后ATK 1400与ATK 1500(0.50)无差异（同档），1400~1600档与1300~1400档(0.40)的差异因子为1.25，更合理反映两者实战差异——ATK 1400和ATK 1500都不能战破1600+下级，只是1500刚好能战破1500自身。

**「杀人蜂」P40示例**：ATK 1200 → "1100~1300"档 → 归一化价值 = 0.30（旧P39表0.25）。P40-1修复后ATK 1200与ATK 1350(0.40)的差异因子为1.33（旧表1.8×），与ATK 1050(0.22)的差异因子为1.36（旧表无区分），全段跳跃更平滑。

**「逆转之女神」示例**：ATK 1800 → "1600~2000"档 → 归一化价值 = 0.7

**DEF 归一化价值**（守备表示的防御能力·P53非线性扩展）：

| DEF 范围 | 归一化价值 | 说明 |
|----------|-----------|------|
| DEF ≥ 5000 | 4.0 | **P53新增·ARCH-8**：不可逾越之壁——守备表示时对手无法通过战斗突破，只能依赖效果去除或贯通伤害 |
| 4000 ≤ DEF < 5000 | 3.2 | **P53新增·ARCH-8**：准不可逾越之壁——极少数怪兽能战破此DEF（需ATK≥4000） |
| 3000 ≤ DEF < 4000 | 2.5 | **P53新增·ARCH-8**：强化铁壁——只有上级/终端级怪兽能战破 |
| DEF ≥ 2500 | 2.0 | 铁壁级防御，可阻挡几乎所有下级攻击 |
| 2000 ≤ DEF < 2500 | 1.2 | 坚壁级防御（2000 DEF 是常见"高 DEF 守备怪兽"基准线） |
| 1500 ≤ DEF < 2000 | 0.6 | 中等防御，可阻挡部分下级 |
| 1000 ≤ DEF < 1500 | 0.2 | 低防御，易被贯通 |
| 500 ≤ DEF < 1000 | 0.05 | 极低防御-微有屏障，守备表示可阻挡ATK≤400的极低攻怪兽。**P38修复·G1**：旧表将DEF<1000全归为0.0导致0 DEF与900 DEF无区分。拆分后500 DEF可微幅阻挡TOKEN/低攻怪兽 |
| DEF < 500 | 0.0 | 完全无防御价值（守备表示与攻击表示在实战中无差异，被任何怪兽战破） |

**「逆转之女神」示例**：DEF 2000 → "2000~2500"档 → 归一化价值 = 1.2

**LEVEL 归一化价值**（等级赋予的祭品/素材兼容性）：

| 等级 | 归一化价值 | 说明 |
|------|-----------|------|
| Level 1 | 0.5 | 最低等级，独享专属优势：可作为LINK-1限定Lv1的素材（如「连接栗子球」）、可被「一对一」检索特召、「汪分之一机会」检索——Lv1的专属支援路径显著多于Lv2。**P38修复·G2**：旧表将Lv1~2合并为0.3，忽略了Lv1独有的多条件支援路径 |
| Level 2 | 0.3 | 低等级，适合作为低阶超量素材（但LINK-1不支持Lv2），祭品价值低。专属支援路径少于Lv1 |
| Level 3~4 | 0.8 | 中等等级，最常见的素材等级（R3/R4 超量、链接素材） |
| Level 5~6 | 0.5 | 需要 1 只祭品，但可作为 R5/R6 超量素材或同调素材 |
| Level 7~8 | 0.4 | 需要 2 只祭品，出场成本高，作为素材的频率较低 |
| Level 9+ | 0.2 | 极高等級，出场成本极高，素材兼容性差 |

**「逆转之女神」示例**：Level 6 → "5~6"档 → 归一化价值 = 0.5

**总基准价值**：
```
# P39更新：ATK 1800→0.7 (1600~2000档)
BATTLE_STAT_VALUE_base = 0.7 (ATK) + 1.2 (DEF) + 0.5 (LEVEL) = 2.4
```

**quality_multiplier**（同等级期望基线修正）：

框架需要知道"等级 6 怪兽的 ATK 期望值是多少"，以便将 1800 ATK 评级为"低于期望"（扣分）或"高于期望"（加分）。此期望值从 cards.cdb 中统计同等级通常怪兽的 ATK 分布得出。

```
# 从 cards.cdb 统计同等级通常怪兽的 ATK 分布
# 若无法访问数据库，使用以下默认期望值表（基于全局统计）：

| 等级 | ATK 期望中位数 | DEF 期望中位数 |
|------|--------------|--------------|
| 1 | 300 | 300 |
| 2 | 800 | 700 |
| 3 | 1200 | 1100 |
| 4 | 1700 | 1400 |
| 5 | 2000 | 1700 |
| 6 | 2200 | 1900 |
| 7 | 2500 | 2100 |
| 8 | 2800 | 2500 |

# ATK偏离度（相对于同等级期望中位数）
atk_deviation = (ATK - expected_ATK_for_level) / expected_ATK_for_level
# DEF偏离度（I5修复·P38：旧公式仅基于ATK偏离，完全忽略DEF偏离——
# 但"大盾守卫"DEF 2600显著高于Lv4期望DEF 1400，此偏离也是正面价值）
def_deviation = (DEF - expected_DEF_for_level) / expected_DEF_for_level
# 综合偏离度：取ATK和DEF偏离度的加权平均
# ATK权重0.65（战斗中攻击表示更频繁），DEF权重0.35（守备表示使用频率较低，但高DEF屏障有价值）
composite_deviation = 0.65 × atk_deviation + 0.35 × def_deviation
quality_multiplier = 1.0 + composite_deviation × 0.5  # 高于期望→加分，低于期望→扣分
# clamp to [0.6, 1.4]
```

**「逆转之女神」示例**：Level 6 期望 ATK = 2200，期望 DEF = 1900，实际 ATK = 1800，DEF = 2000
→ atk_deviation = (1800 - 2200) / 2200 = -0.182
→ def_deviation = (2000 - 1900) / 1900 = +0.053
→ composite_deviation = 0.65×(-0.182) + 0.35×(+0.053) = -0.118 + 0.019 = -0.099
→ quality_multiplier = 1.0 + (-0.099) × 0.5 = 0.950

**source_location_multiplier**：
- 此原子不依赖外部来源 → 固定为 1.0（身板价值是卡自身的属性，不受来源位置影响）

**speed_multiplier**：
- 战斗是规则动作，不进入连锁 → 等价于 spell_speed=0
- 但战斗交互每回合都有机会发生（只要怪兽在场上且玩家选择进行战斗）
- 使用固定乘数 1.0（战斗的"发动速度"介于 spell_speed 1 和 2 之间——在自己回合主动攻击类似 SS1，响应对方攻击类似 SS2，折中处理）

**timing_window_multiplier**：
- 战斗窗口：在己方回合主要阶段结束后（Battle Phase）或对方回合被攻击时
- 默认 0.90（战斗阶段几乎每回合都存在）
- 可主动触发修正 ×1.5（玩家主动选择是否进入战斗阶段、攻击哪个目标）
- 最终 = 0.90 × 1.5 = 1.35

**与其他原子的叠加规则**：
- 对于效果怪兽：BATTLE_STAT_VALUE 与其他原子效果的价值**并行加和**（效果怪兽的 ATK 2500 身板 + 无效效果 3.0 = 总价值 5.5，但 timing_window 不同——效果有窗口折扣，身板无——需分开计算后加和）
- 对于通常怪兽：BATTLE_STAT_VALUE 是唯一的 ICP 贡献来源（effects=[] → ICP_raw = BATTLE_STAT_VALUE 的价值）

**ICP 贡献估算（「逆转之女神」·P39更新）**：
```
BATTLE_STAT_VALUE_icp = base_value × quality_multiplier × source_location_multiplier
                       × speed_multiplier × timing_window_multiplier
                     = 2.4 × 0.950 × 1.0 × 1.0 × 1.35
                     ≈ 3.08
```
此值 3.08 是通常怪兽在 ICP 维度上的合理估计——反映其 1800 ATK / 2000 DEF / Lv6 的纯身板价值（P39 ATK细粒度分档后从 3.21→3.08，因1600~2000档从0.8降至0.7，更准确反映"可战破低ATK但被多数下级压制"的定位）。

**P53-ARCH-7·BATTLE_STAT_VALUE对"?"ATK/DEF的状态解析链路回退**：

当卡片的原始ATK/DEF为"?"（数据库raw=−2，_normalize_atk返回None）时，旧版将此归入ATK<500档（0分），导致"出场后10000 ATK"的万物创世龙身板被完全低估。修复规则：

```
# === P53-ARCH-7：BATTLE_STAT_VALUE的"?" ATK/DEF处理 ===
def compute_battle_stat_value(C):
    if C.atk is None and C.stat_resolution_path is not None:
        # 有stat_resolution_path → 使用已解析的值
        resolved_atk = C.stat_resolution_path.resolved_atk
        resolution_prob = C.stat_resolution_path.resolution_probability
        # 使用resolved_atk查ATK归一化表，再×条件满足概率
        atk_normalized = ATK_NORM_TABLE.lookup(resolved_atk)  # P53非线性表
        atk_contribution = atk_normalized × resolution_prob
        # 不适用quality_multiplier的atk_deviation修正（resolved值是绝对目标值，非"偏离期望"）
    elif C.atk is None:
        # 无stat_resolution_path且atk=None → 真正未知（如某些始终无法确定ATK的卡）
        atk_contribution = 0.0  # 保守：不可评估→0分
    else:
        atk_contribution = ATK_NORM_TABLE.lookup(C.atk)  # 正常查表
    
    # 同理处理DEF
    ...
```

**万物创世龙示例**：atk=None, stat_resolution_path.resolved_atk=10000, resolution_prob=0.35（须成功通过SUMMON_RULE出场+存活）→ atk_contribution=6.0×0.35=2.1（旧版=0.0）。同理def_contribution=4.0×0.35=1.4。BATTLE_STAT_VALUE_base=2.1+1.4+0.2(Lv10)=3.7（旧版=0.0+0.0+0.2=0.2）。此值3.7合理反映"条件性10000 ATK/DEF"的期望身板价值——比天生3000 ATK（3.0分）略高但不会溢出。

**P53-FIX-3·身板替代范式（Stat Replacement Paradigm）**：

当同一Effect同时含ATK_BECOME和DEF_BECOME（如万物创世龙效果①"攻击力·守备力变成10000"），此Effect被视为"身板替代型效果"——其本质是改写C的身板数据，而非在原有身板上叠加ATK/DEF增益。处理规则：

```
# === P53-FIX-3：身板替代范式的检测与处理 ===
def detect_stat_replacement(effect):
    """检测Effect是否同时设定ATK和DEF（身板替代型）"""
    has_atk_become = any(a.type == ATK_BECOME for a in effect.atoms)
    has_def_become = any(a.type == DEF_BECOME for a in effect.atoms)
    if has_atk_become and has_def_become:
        # 提取目标值
        atk_target = extract_atk_become_value(effect)  # 10000
        def_target = extract_def_become_value(effect)   # 10000
        # 标记为身板替代
        C.stat_resolution_path = StatResolution(
            resolved_atk=atk_target,
            resolved_def=def_target,
            resolution_effect_id=effect.id,
            resolution_condition=extract_condition(effect),  # "这个方法特殊召唤的"
            resolution_probability=estimate_resolution_prob(C, effect),
            is_stat_replacement=True  # ← 关键标记
        )
        # ATK_BECOME和DEF_BECOME原子的ICP贡献设为0
        # （BATTLE_STAT_VALUE将使用resolved值替代原身板计算，
        #   避免"原身板+ATK_BECOME增益+DEF_BECOME增益"的三重计数）
        for atom in effect.atoms:
            if atom.type in (ATK_BECOME, DEF_BECOME):
                atom.skip_in_icp = True  # 不独立计分
```

**身板替代范式的价值计算**：
- stat_replacement_value = ATK_norm(resolved_atk) + DEF_norm(resolved_def)
- 此值×resolution_probability×timing_window(=1.0 for PASSIVE)→BATTLE_STAT_VALUE的最终ICP贡献
- 万物创世龙：ATK_norm(10000)=6.0, DEF_norm(10000)=4.0, stat_replacement_value=10.0, ×0.35=3.5（身板替代值）
- 对比：如果不使用身板替代范式，旧逻辑会是 BATTLE_STAT_VALUE(0.2)+ATK_BECOME(6.0)+DEF_BECOME(4.0)=10.2——严重溢出
- 新范式正确反映"卡的唯一价值就是出场后的大身板"这一设计意图

**P53-FIX-6·resolution_probability的构成**：

对于"?" ATK卡通过SUMMON_RULE出场获得身板的场景：
```
resolution_probability = P(SUMMON_RULE条件可满足) × P(出场后在场上存活)
                     = summon_condition_feasibility × survival_to_next_phase
# summon_condition_feasibility = 1 / (1 + N_expected × 0.5)
#   万物创世龙：N_expected=4 → feasibility = 1/(1+2) = 0.333
# survival_to_next_phase ≈ 0.65（基于VUL估算，10000 DEF提供额外生存修正+0.15）
#   → survival ≈ 0.80
# resolution_probability = 0.333 × 0.80 ≈ 0.27（保守取0.30~0.35）
# 此折扣确保"条件性10000 ATK"与"天生10000 ATK"有本质区分
```

---

**X2. 二重怪兽双态建模（GEMINI_DUAL_STATE·P45新增·GAP-13修复）**

二重怪兽（Gemini）的核心机制：在场上/墓地视为通常怪兽，可通过"再度召唤"变成效果怪兽（获得效果文本中的编号效果）。框架需为这种双态切换建模。

**ISD双路径**：
1. **通常召唤路径（常态）**：二重怪兽作为通常怪兽通常召唤→ISD=通常怪兽ISD（不耗祭品，低ISD≈7.0~9.0，取决于等级）
2. **再度召唤路径**：已有二重怪兽在场上→消耗一次通召权进行"再度召唤"→变为效果怪兽并获得效果
   - 再度召唤cost = 一次通召权（机会成本≈2.0 ISD折扣）
   - ISD_gemini_effect = ISD_normal - 2.0（额外通召权消耗）
   - 总ISD = max(ISD_normal, ISD_gemini_effect)（玩家可选择不进行再度召唤）

**ICP双态**：
- **常态ICP**：仅BATTLE_STAT_VALUE（ATK/DEF/Level的通常怪兽身板价值）
- **效果态ICP**：BATTLE_STAT_VALUE + 完整效果链ICP
- 切换成本：一次通召权（在ICP中不直接扣分，但ISD的再度召唤路径成本已通过ACC维度影响总评分）

**VUL双态**：
- 常态下：视为通常怪兽，免疫"选场上1只效果怪兽"类去除（效果怪兽专用去除无法选择通常状态的二重怪兽）
  - VUL_bonus += 0.3（"效果怪兽专用去除免疫"的微量加分）
- 效果态下：正常效果怪兽脆弱性
- VUL取max(常态VUL, 效果态VUL)（玩家可选择保持在常态以规避特定威胁）

**二重怪兽效果文本的特征检测**：
二重怪兽的效果文本通常以"①：这张卡只要在场上·墓地存在，当作通常怪兽使用。②：场上的当作通常怪兽使用的这张卡可以作为通常召唤再1次召唤。那个场合这张卡也当作效果怪兽使用并得到以下效果。●..."开头。框架在解析时：(1)剥离①②为USE_FACILITATION子类型GEMINI（spell_speed=0）；(2)剥离●子项为条件性获得的效果（需再度召唤后才能生效）→使用ConditionalEffectGrant结构（见§2.6规则8），material_condition=GEMINI_RE_SUMMONED。

**对受影响卡数的估算**：~60张二重怪兽 + ~20张二重支援卡 = ~80张卡受益于双态建模。

---

**I. 遗言（FLOATING）**

"离场"触发效果的价值计算：

触发条件枚举（穷举所有可能）：

| 触发条件 | 中文模式 | 触发概率乘数（怪兽） | 触发概率乘数（魔陷） | 说明 |
|---------|---------|---------------------|---------------------|------|
| FLOAT_LEAVE_FIELD_ANY | "从场上离开时/场合" | 0.90 | 0.85 | 涵盖几乎所有离场方式 |
| FLOAT_DESTROYED_BY_BATTLE | "被战斗破坏时/场合" | 0.30 | N/A | 仅战破，魔陷不会被战斗破坏 |
| FLOAT_DESTROYED_BY_EFFECT | "被效果破坏时/场合" | 0.35 | 0.55 | 魔陷更常被效果破坏（旋风等） |
| FLOAT_DESTROYED_BY_OPPONENT_EFFECT | "被对方的效果破坏时/场合" | 0.25 | 0.40 | 仅对方效果破坏，触发范围更窄 |
| FLOAT_DESTROYED_ANY | "被破坏时/场合" | 0.65 | 0.55 | 含战破+效破（魔陷无战破，但对方通常会拆后场） |
| FLOAT_SENT_TO_GY | "被送去墓地时/场合" | 0.70 | 0.80 | 魔陷发动后自动送墓，触发率更高 |
| FLOAT_SENT_TO_GY_FROM_FIELD | "从场上送去墓地时/场合" | 0.60 | 0.70 | 必须从场上 |
| FLOAT_BANISHED | "被除外时/场合" | 0.25 | 0.20 | |
| FLOAT_RETURNED_TO_HAND | "回到手卡时/场合" | 0.15 | 0.25 | 魔陷回手概率（弹回风）较高 |
| FLOAT_RETURNED_TO_DECK | "回到卡组时/场合" | 0.10 | 0.10 | |
| FLOAT_TRIBUTED | "被解放时/场合" | 0.15 | N/A | 魔陷不会被解放 |
| FLOAT_USED_AS_MATERIAL | "作为同调/融合/链接素材" | 0.40 | N/A | 仅怪兽 |
| FLOAT_AFTER_DAMAGE_CALC | "进行战斗的伤害计算后" | 0.40 | N/A | 仅怪兽 |
| FLOAT_IF_LEAVES_BY_OPPONENT | "因对方离开场上时" | 0.50 | 0.45 | 对方回合触发概率更高 |
| FLOAT_SELF_DESTROYED | "被自身效果破坏" | 0.50 | 0.50 | 可控性高 |

触发概率乘数的来源（见 9.2 详细推导）。

**概率乘数选用规则**：
- 若遗言效果来自怪兽卡 → 使用怪兽列的概率乘数
- 若遗言效果来自魔法/陷阱卡 → 使用魔陷列的概率乘数（N/A 表示不适用该条件）
- 魔陷的遗言触发通常高于怪兽（对方常备旋风等拆后场手段），但"被战斗破坏""被解放"等仅怪兽场景对魔陷无意义

"如果"vs"时"处理：
- "场合"（if）→ 不卡时点，乘数 × 1.0
- "时"（when）→ 可能卡时点，乘数 × 0.6（基于统计：约40%的离场情境会卡时点）

### H1.1. PENDULUM_SCALE_PASSIVE 自肃评估

对于 trigger_condition == PENDULUM_SCALE_PASSIVE 且内容为灵摆召唤限制的效果：
- 提取限制范围（"不是X属性怪兽不能灵摆召唤" → 仅限灵摆召唤，非全部特召）
- 基准惩罚：LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE ~ 0.8（远低于 LOCK_SS_ONLY_ATTRIBUTE 的 1.5，因灵摆召唤仅占特召子集）
- 若含 is_negation_immune → 惩罚 × 1.3（不可规避，绝对规则）

### H2. 效果自身的抗性（元效果属性）

部分效果声明"这个效果不会被无效化"——这是**元效果属性**，非卡片/怪兽的抗性。在 Effect 对象上通过 is_negation_immune: bool 标记。
- 提取：效果文本含"这个效果不会被无效化" → is_negation_immune = True
- ICP 加分：+0.4（效果可靠性溢价）
- 若该效果为自肃类（PENDULUM_SCALE_PASSIVE / self_lock）→ 自肃惩罚 × 1.3（不可被无效规避）
- 在 MAT 中，is_negation_immune 的效果不计入对手可无效的范畴（bypass_value 永久有效）

**"时"（when）卡时点风险对普通触发效果的通用惩罚**：
上述"时"→×0.6 的处理不仅适用于遗言（FLOATING），也适用于所有以"时"结尾的触发条件（ON_* 类效果）。
- 在 Effect 对象的 timing_word 字段中：若值为 WHEN（"时"），则该 Effect 的所有原子效果的总价值 × 0.85（比遗言的 0.6 宽松，因普通触发效果通常比离场遗言不易卡时点）
- 在 ICP 聚合时，timing_word == WHEN 的 Effect 的所有原子价值 × 0.85
- 对 CONDITIONAL_IGNITION_FROM_* 类型的"时"判定：由于这类效果从手卡/墓地发动，通常不受 chain link 排布影响，不适用此惩罚

**P51-FIX-2·攻击宣言时"时"（WHEN）语境豁免**：

当 trigger_condition == ON_ATTACK_DECLARED 且 timing_word == WHEN 时，timing_word_multiplier 从 ×0.85 修正为 ×1.0。理由：

1. **攻击宣言是单一事件时点**：在OCG规则下，攻击宣言是一个不可分割的单一事件。与"怪兽被破坏时"等可被其他效果插入连锁的复合事件不同，攻击宣言事件本身不会因为其他效果的连锁而"错过"——攻击宣言声明→攻击宣言时点→效果发动→连锁处理，整个流程中攻击宣言事件是确定的
2. **"攻击宣言时"在此上下文中语义等同于"场合"**：从OCG裁定实践来看，使用"时"字样的攻击宣言触发效果同样不会错过时点（反例：如果此卡因效果不能攻击，则根本不会有攻击宣言——这是物理约束，不是timing问题）
3. **此前×0.85惩罚是过度保守的**：此惩罚源于对"时"在连锁响应中可能卡时点的假设，但攻击宣言场景不满足此假设的前提

**适用范围**：
- ON_ATTACK_DECLARED + timing_word == WHEN → ×1.0（豁免）
- ON_ATTACK_DECLARED + timing_word == IF → ×1.0（本来就无惩罚，不变）
- 其他 ON_* + timing_word == WHEN → 维持 ×0.85（如 ON_DESTROYED+WHEN 仍有卡时点风险）

**提取逻辑**：
```python
if effect.trigger_condition == ON_ATTACK_DECLARED and effect.timing_word == WHEN:
    timing_word_multiplier = 1.0  # P51-FIX-2豁免
elif effect.timing_word == WHEN:
    timing_word_multiplier = 0.85  # 通用WHEN惩罚
```

影响范围：~80+张使用"攻击宣言时"触发措辞的卡片（如槌子巨象效果③、各种攻击宣言时发动的效果等）。此前×0.85导致这些效果的ICP被系统性低估15%——修复后恢复至正确估值 |

遗言效果的价值 = 遗言产出物的价值 × 触发概率乘数 × 时机乘数。

遗言产出物的价值通过同样的原子效果体系计算（遗言特召用 SS 的计分，遗言检索用 SEARCH 的计分，等）。

**被动触发折扣（Passive Trigger Discount）**：
遗言产出的价值应低于同类型的主动发动效果，因为：
- 时机不可控（你无法精确选择何时触发遗言）
- 可能在不需要时被迫触发（如被迫回收时手卡已满）
- 对手可绕过遗言（用非破坏去除、除外、弹回等避免触发）

折扣规则：遗言产出物的原子价值 × 0.75（被动折扣系数），再参与 floating_score 计算。
例外：若遗言为"场合"（IF）且触发后无自肃/频率限制 → 折扣系数调整为 0.85（时机宽松、灵活使用）。

**资源循环引擎检测（FLOATING Chain Benefit）**：
若遗言产出（如回收魔陷）能再次触发或帮助本卡的出场/效果，形成循环，则额外加分：

1. **循环检测**：
   - 检查遗言产出的卡（如回收的"影依融合"）是否能用于再次召唤/生效 C 自身
   - 若能 → 标记为"自我循环"，floating_score 额外 × 1.5（资源引擎溢价）
2. **二次收益追踪**：
   - 向前看一步：遗言回收的卡 Y 发动后，Y 的效果能产生多少价值（取 Y 的 ICP 中相关原子价值 × 0.3 作为二次收益折扣）
   - 二次收益 = Σ(Y 的主要原子价值) × 0.3 × 触发概率
   - floating_score += 二次收益 × 0.1（缩放到 ICP 量纲）
3. **循环检测判定**：
   - 若 C 的出场需要特定魔陷/怪兽（如融合魔法），且遗言产出包含该类型的卡
   - 且 D 中存在 ≥ 1 张能被遗言回收并再次支持 C 的卡 → 循环成立

**灵摆怪兽遗言特殊处理（Pendulum Floating Extra Deck Bonus）**：
灵摆怪兽在场上被破坏时不会送墓，而是**表侧表示加入额外卡组**。这改变了"遗言→送墓→苏生"的常规循环模型：
- 灵摆怪兽被破坏 → 加入额外卡组（非墓地）→ 下次可用灵摆召唤再次召唤上场
- 此"灵摆复用"路径的循环价值与墓地苏生路径等价但机制不同
- 灵摆怪兽的 floating_score 额外 × 1.15（灵摆复用溢价，因加入额外后可通过灵摆召唤再次上场，比送墓→需要苏生卡更容易复用）
- 适用条件：C.monster_type == PENDULUM 且该遗言触发条件为 FLOAT_DESTROYED_* / FLOAT_SENT_TO_GY / FLOAT_LEAVE_FIELD_ANY 等涉及"从场上离开"的条件
- 若该灵摆怪兽 additionally 有怪兽效果可从墓地特召自身 → 两条循环路径并存，循环引擎溢价 × 1.3（双路径复用，弹性和续航更强）

**J. 伤害/回复（LP）**

| 子类型 | 价值（每 1000 LP） |
|--------|---------------------|
| LP_DAMAGE | **P52-FIX-2·按damage_amount分段** | 对**对方**造成LP伤害的正收益原子。**P52修正**：base_value从固定0.5改为按damage_amount分段的动态函数——damage≤500→0.18（500/8000=6.25%，微小影响），damage 501~1000→0.30，damage 1001~2000→0.50，damage 2001~4000→0.80，damage≥4001→1.0。旧固定值0.5对500伤害卡存在约177%系统性高估（0.5 vs 0.18）。**基础值0.3的角色保留**：§3.2.1 J表头的0.3保留为1000 LP伤害档位的base_value（向后兼容），0.18/0.30/0.50/0.80/1.0分别为各档位的替代值。**frequency联动**：若频率限制允许每回合使用多次（如TWICE_PER_TURN×1.7），则总伤害=单次伤害×频率乘数，使用总伤害的对应档位base_value。板块轰击者：500×2次(TWICE_PER_TURN)=1000→取1000档位0.30。提取正则：`(给予|给与)对方(基本分)?(\\d+)伤害` / `对方受到(\\d+)伤害`。若文本为"自己受到X伤害"→使用 SELF_LP_DAMAGE 而非此原子 |
| **SELF_LP_DAMAGE** | **-0.4 / 1000 LP**（P46新增·GAP-4修复） | **P46新增**：对**自己**造成LP伤害的负收益原子。语义上接近"支付LP作伪费用"（COST_LP = -0.5/1000LP），但以效果形式出现而非费用形式。与LP_DAMAGE（+0.3，对对方）的关键区别：(1) LP_DAMAGE对对方造成伤害→正贡献；(2) SELF_LP_DAMAGE对己方造成伤害→负贡献(-0.4/1000LP)；(3) COST_LP是显式费用(-0.5/1000LP)。SELF_LP_DAMAGE的扣分介于COST_LP和DAMAGE_TO_SELF(-0.3/1000LP)之间——作为"那之后"链条中的前段，自我伤害通常是为解锁后段正收益的必要代价。提取正则：`自己受到(\d+)伤害` / `自己受到(\d+)点伤害`。提取优先级：先检测"自己受到"→SELF_LP_DAMAGE；再检测"对方受到"→LP_DAMAGE。若D中有ON_EFFECT_DAMAGE/ON_LP_CHANGE监听卡，SELF_LP_DAMAGE可通过cost_synergy转化为SYN加分(+0.15~0.25/trigger target) |
| LP_RECOVER | 0.2 |
| LP_DAMAGE_EQUAL_TO_ATK | 按 ATK/1000 × 0.3 |
| LP_DAMAGE_DYNAMIC | 按动态值估算（见下文） |
| LP_HALVE | -1.5（对自身半减）或 3.0（让对方半减） |
| LP_DAMAGE_NEGATE | 期望战斗伤害 / 1000 × 0.3（× 触发概率乘数）|
| LP_DAMAGE_NEGATE_ALL | 2.0（全场战斗伤害变0，如"和睦的使者"级别效果）|

**LP_DAMAGE 动态值估算（ISSUE-5修复·新增）**：

当 LP_DAMAGE 的值依赖运行时变量（如"场上的卡数量×200"、"自己墓地的怪兽数量×300"等），需要估算该变量的期望值来量化 LP_DAMAGE。参照 §3.2.1 K 中 ATK 动态值估算的方法论：

```
# 通用动态值估算公式
expected_variable_value = 中位估计（基于典型游戏状态）
dynamic_lp_damage = expected_variable_value × per_unit_damage
LP_DAMAGE_value = dynamic_lp_damage / 1000 × 0.3
```

**常见动态变量的期望值估算**：

| 动态变量 | 期望值 | 估算依据 |
|---------|--------|---------|
| 场上的卡数量（融合召唤刚完成时） | 4 张 | 融合召唤通常消耗 2 只场上怪兽（素材送墓），剩下的卡包括：融合怪兽自身(1) + 对方场上期望怪兽(1~2) + 可能存在的魔陷(0~2)。取中位 4 |
| 场上的卡数量（通常召唤/一般时点） | 3 张 | 通常召唤的怪兽+对方场上期望1~2只+魔陷0~2张 |
| 场上的卡数量（灵摆召唤后） | 5~6 张 | 灵摆召唤一次通常召出 2~3 只怪兽，加上已有的刻度(2)+其他卡 |
| 自己墓地的怪兽数量 | 3~5 只 | 取决于对局进程，中期卡组通常有 3~5 只怪兽在墓地 |
| 对方墓地的怪兽数量 | 3~5 只 | 对称估计 |
| 除外状态的卡数量 | 1~2 张 | 除特定除外资策略卡组外通常较少 |
| 手卡数量（自身） | 3 张 | 起手5张，每回合消耗+补充，期望约3张 |
| 对方手卡数量 | 3 张 | 对称估计 |

**示例计算**：
- "给与对方为场上的卡数量×200伤害"（融合召唤成功时）
  - expected = 4 张 → dynamic_damage = 4 × 200 = 800
  - LP_DAMAGE_value = 800/1000 × 0.3 = 0.24
- "给与对方为自己墓地的怪兽数量×100伤害"
  - expected = 4 只 → dynamic_damage = 4 × 100 = 400
  - LP_DAMAGE_value = 400/1000 × 0.3 = 0.12

**动态变量提取正则**：
- 场上的卡数量：`场上(的卡|的怪兽)数量×?(\d+)` → per_unit = 第2捕获组
- 墓地的怪兽数量：`(自己)?墓地(的怪兽|的卡)数量×?(\d+)` → per_unit = 第3捕获组
- 手卡数量：`手卡(的)?(数量|张数)×?(\d+)` → per_unit = 第3捕获组
- 除外状态的卡数量：`除外(状态)?(的)?(卡|怪兽)数量×?(\d+)` → per_unit = 第4捕获组

**与 LP_DAMAGE_EQUAL_TO_ATK 的区别**：
- LP_DAMAGE_EQUAL_TO_ATK：伤害 = 某只怪兽的 ATK（固定值，由被参照怪兽决定）
- LP_DAMAGE_DYNAMIC：伤害 = 运行时变量 × 每单位倍率（需要估算运行时期望值）
- 若效果同时含两者（如"破坏+ATK伤害"中的 ATK 部分），ATK 部分使用 LP_DAMAGE_EQUAL_TO_ATK 计算

**LP_DAMAGE_NEGATE 提取规则**（LP免伤/战斗伤害变0）：

与 LP_RECOVER 不同，LP_DAMAGE_NEGATE 是"免除即将发生的伤害"而非"回复已损失的LP"。其价值取决于可免除的伤害的期望值：

1. **提取模式**（简体中文）：
   - `(战斗伤害|那次战斗发生的对自己的战斗伤害|对自己的战斗伤害)变成0` → LP_DAMAGE_NEGATE
   - `自己受到的全部战斗伤害变成0` → LP_DAMAGE_NEGATE_ALL（全场保护）
   - `对方怪兽的战斗发生的对自己的战斗伤害变成0` → LP_DAMAGE_NEGATE（有条件，仅对方怪兽）
   - `这个回合，自己受到的全部伤害变成0` → LP_DAMAGE_NEGATE_ALL（含效果伤害保护，价值 ×1.5）

2. **期望战斗伤害估算**：
   - 默认假设一次战斗伤害期望值 = 2000 LP（中位ATK差约2000）
   - 若在伤害步骤触发（ON_DAMAGE_STEP）→ 仅保护当次战斗 → 价值 = 2000/1000 × 0.3 = 0.6
   - 若在战斗阶段触发且覆盖全阶段 → 可保护多次战斗 → 价值 = 0.6 × 1.5 = 0.9
   - 若为 LP_DAMAGE_NEGATE_ALL（全场伤害变0持续整回合）→ 固定价值 2.0（类比 LP_RECOVER 5000 LP ≈ 1.0，但免伤价值高于回复）

3. **触发概率乘数**（仅对单次战斗保护适用）：
   - 若效果在 ON_DAMAGE_STEP 触发且时机极窄（如"战斗伤害计算时"）→ × 0.5（对方可能不使用最大攻击力怪兽攻击，或被攻击怪兽可能被战斗破坏前效果已去除）
   - 若效果可主动选择发动（如"自己场上的怪兽被选择为攻击对象时"）→ × 0.85
   - 若对手必须进攻才能触发 → × 0.6（对手可能不攻击而先去除你的怪兽）

4. **与 LP_RECOVER 的区分**：
   - LP_RECOVER（"自己回复X LP"）→ 主动回复，确定值
   - LP_DAMAGE_NEGATE（"战斗伤害变成0"）→ 被动免伤，依赖对手攻击行为
   - LP_HALVE 对手（"对方基本分变成一半"）→ 对对方状态的操作，非免伤

5. **复合效果处理**：
   - 若同一效果同时包含 LP_DAMAGE_NEGATE + RECOVER（如"气魄之力"的"伤害变0 + 回收"）→ 分别计分后求和

**K. 攻击力/守备力变化**

| 子类型 | 价值（每 500 点） |
|--------|---------------------|
| ATK_GAIN | 0.4 | 默认ATK上升（无持续时间限定时视为在场持续） |
| ATK_GAIN_PERMANENT | 0.4 | 真正永久ATK上升（文本含"只要这张卡在场上存在"+"这张卡的攻击力上升"等持续标记，或卡自身被动效果等非触发类永久buff）。在实际OCG规则下极为罕见（绝大多数"无时限"的ATK上升实质为 WHILE_ON_FIELD） |
| ATK_GAIN_WHILE_ON_FIELD | 0.38 | 在场持续ATK上升（无时间限制关键词，且无"只要这张卡在场上存在"等显式永久标记 → 默认归为此类）。离场/里侧化/暂时除外再返回后 ATK 上升消失。价值 ×0.95（介于 PERMANENT 和 TEMPORARY 之间） |
| ATK_GAIN_TEMPORARY | 0.28 | 临时ATK上升（含"直到回合结束"/"直到结束阶段"等时限文本，价值×0.7） |
| ATK_LOSE_OPPONENT | 0.5 | 降低对方ATK |
| ATK_LOSE_OPPONENT_PERMANENT | 0.5 | 永久降低对方ATK |
| ATK_LOSE_OPPONENT_TEMPORARY | 0.35 | 临时降低对方ATK（价值×0.7） |
| DEF_GAIN | 0.2 |
| DEF_GAIN_PERMANENT | 0.2 | 永久DEF上升 |
| DEF_GAIN_TEMPORARY | 0.14 | 临时DEF上升（价值×0.7） |
| DEF_LOSE_OPPONENT | 0.3 |
| ATK_BECOME | 依最终值计算。**默认公式**：(最终值 − 原ATK) / 500 × 0.4。正值为加分，负值为扣分。**P53-ARCH-7·"?" ATK处理**：当原ATK=None（数据库raw=−2，"?"）时→使用目标值直接计算：base_value = 目标值 / 500 × 0.4（无需减法，因"?"视为无确定基线）。若目标值≥5000→切换到非线性映射（见§3.2.1 X ATK非线性扩展·P53-ARCH-8）。**P53-ARCH-8·非线性映射**：当最终值≥5000时不再使用线性公式，改为查ATK归一化表：ATK_BECOME_value = ATK_normalized(target) − ATK_normalized(original)，其中ATK_normalized()使用P53扩展的非线性表。此变更反映"变成10000"比"变成3100"有本质不同的战斗溢价。**变形包例外**：若 ATK_BECOME 与 LEVEL_CHANGE（或 LEVEL_CHANGE_SELF）同时出现在同一 Effect 中，且该 Effect 包含 SS_SELF_FROM_HAND 或 SS_SELF_FROM_GY → 视为"战略性变形"，ATK_BECOME 的扣分取消（设为 0，不扣也不加）。判断条件：同一 Effect 内同时存在 (ATK_BECOME → 降低) + (SS_SELF_*) + (LEVEL_CHANGE_*)，则 ATK_BECOME 值 = 0。**P53-FIX-3·身板替代范式**：若同一Effect同时含ATK_BECOME和DEF_BECOME且两者可提取→不独立计分，而是标记为stat_replacement（见§3.2.1 X stat_replacement_paradigm），BATTLE_STAT_VALUE使用resolved值替代原身板，ATK_BECOME和DEF_BECOME原子的ICP贡献设为0（避免重复计算） |
| ATK_DOUBLE | (原ATK)/500 × 0.4 |

**P55-FIX-3·对方怪兽ATK_BECOME/DEF_BECOME未知变量估算（opponent_ATK_estimation）**：

> **设计目的**：当ATK_BECOME/DEF_BECOME原子作用于对方怪兽时（scope含CONTROL:OPPONENT），对方怪兽的原始ATK/DEF在解析时不可知，无法直接使用差值公式(最终值−原值)/500×0.4。此触及设计原则1的适用范围边界——对方场上怪兽的ATK/DEF既不在C的效果文本中，也不在D中（对方怪兽不属于己方卡组），框架必须接受"基于环境元知识的估算"。

**opponent_ATK_estimation 规则**：

| 怪兽类型 | 期望ATK | 期望DEF | 使用场景 |
|---------|--------|--------|---------|
| 下级怪兽（Lv1-4） | 1800 | 1500 | 通用默认值 |
| 上级怪兽（Lv5-6） | 2500 | 2000 | 祭品召唤的上级 |
| 最上级怪兽（Lv7+） | 2800 | 2500 | 大型终端 |
| 链接怪兽（LINK-1~4） | 2200 | N/A | 链接怪兽无DEF |
| 超量怪兽（RANK 4） | 2500 | 2000 | 标准R4超量 |
| 超量怪兽（RANK 7+） | 3000 | 2500 | 上位超量终端 |
| 融合怪兽 | 2800 | 2500 | 融合终端平均 |
| 同调怪兽（Lv8） | 3000 | 2500 | 标准Lv8同调 |

**计算公式**：
```
# ATK_BECOME targeting opponent monsters
if scope contains CONTROL:OPPONENT:
    # Step 1: Determine estimated_ATK based on scope qualifiers
    if scope contains MONSTER_CARD_TYPE:LINK:
        estimated_ATK = 2200  # Linked monster average
    elif scope contains MONSTER_CARD_TYPE:XYZ:
        estimated_ATK = 2500  # Xyz monster average (default R4)
    elif scope contains MONSTER_CARD_TYPE:SYNCHRO:
        estimated_ATK = 2800  # Synchro monster average
    elif scope contains MONSTER_CARD_TYPE:FUSION:
        estimated_ATK = 2800  # Fusion monster average
    elif scope contains LEVEL >= 7:
        estimated_ATK = 2800  # High-level monster
    elif scope contains LEVEL >= 5:
        estimated_ATK = 2500  # Mid-level monster
    else:
        estimated_ATK = 1800  # Default lower monster
    
    # Step 2: Calculate value with opponent discount
    if target_value == 0:
        # Value = negative of estimated ATK, discounted by opponent_factor
        ATK_BECOME_value = -(estimated_ATK / 500 * 0.4) * 0.6
        # 0.6 discount reflects: "effect value depends on opponent's ATK;
        # if opponent's monster already had low ATK, gain is minimal"
    else:
        ATK_BECOME_value = (target_value - estimated_ATK) / 500 * 0.4
    
    # Step 3: Mark estimation source for transparency
    ATK_BECOME_value.estimation_source = ENV_METAKNOWLEDGE
    # Distinguishes from TEXT_EXTRACTABLE values (which come from mechanical extraction)
```

**管弦乐琴示例**：
```
# ATK_BECOME(0) targeting "对方场上连接状态的表侧表示怪兽"
scope = [CONTROL:OPPONENT, LINK_STATE:LINKED, BATTLE_POSITION:FACEUP, MONSTER_CARD_TYPE:LINK]
→ MONSTER_CARD_TYPE:LINK detected → estimated_ATK = 2200
→ ATK_BECOME_value = -(2200 / 500 * 0.4) * 0.6 = -1.056
→ Normalized: -1.056 * 0.1 (PROTECTION scaling) ≈ -0.11
# Context: Orcustrion's own ATK is 3000 (BATTLE_STAT_VALUE ≈ 3.0)
# The -0.11 opponent ATK reduction is marginal relative to the card's total ICP
```

**DEF_BECOME 对称逻辑**：
```
# Same logic applied with opponent DEF estimation
if scope contains CONTROL:OPPONENT:
    estimated_DEF = ... (same table as above, DEF column)
    DEF_BECOME_value = -(estimated_DEF / 500 * 0.35) * 0.6
```

**设计原则1透明度标记**：
- `opponent_atk_estimation_source` 字段标记估算来源：
  - `ENV_METAKNOWLEDGE`：基于环境元知识的估算（如"链接怪兽平均ATK≈2200"）——此为默认值
  - `TEXT_EXTRACTABLE`：从效果文本中可直接提取原ATK（如"以对方场上1只攻击力3000的怪兽为对象"——原ATK=3000是文本显式声明的，非估算）
- 在最终评分报告中，所有`ENV_METAKNOWLEDGE`标记的值以注释形式标注"[估算]"，维护框架透明度
- 此边界不是框架设计缺陷——任何纯文本解析系统都会遇到"对方场上未知变量"的问题。框架的处理策略（使用保守默认值+透明标记）是合理的

**ATK_GAIN 永久/临时区分规则**：
- 检测效果文本中是否包含时间限制关键词：`直到回合结束`、`直到结束阶段`、`直到这个回合的结束`、`这个回合内`、`这回合`、`本次战斗中`、`直到结束流程`
- 若含上述任一关键词 → 自动归类为 TEMPORARY 子类型（价值 ×0.7）
- 若无时间限制关键词 → 归类为 PERMANENT 子类型（完整价值）
- 同理适用于 DEF_GAIN、ATK_LOSE_OPPONENT 子类型
- 注：部分卡的效果文本使用 "XXX怪兽的攻击力直到回合结束时上升XXX" 等变体，需一并匹配

**动态 ATK 上升量的通用估算方法论**（针对上升量依赖外部变量而非固定数值的效果）：

当 ATK_GAIN 的上升量无法从文本中直接提取为固定数字时（如"上升作为融合素材的怪兽的原本等级合计×100"），使用以下通用推导流程：

1. **识别依赖变量**：从效果文本中提取 ATK 变化所依赖的变量类型
   - 依赖素材等级/攻击力/守备力 → 需估算素材的典型值
   - 依赖场上/墓地/除外/手卡中的卡数量 → 使用阶段期望值
   - 依赖自身其他属性（如"等级×200"）→ 直接使用卡片已知等级
   - 依赖 LP 差值 → 使用 LP 期望差值（约 3000）

2. **素材典型值估算表**（当依赖素材时）：

| 素材约束 | 推定Level | 推定ATK | 说明 |
|---------|----------|---------|------|
| 精确卡名（如"阿不思的落胤"） | 查该卡实际等级，若数据库中可查则使用 | 查该卡实际ATK | 固定值，精确 |
| 字段约束（如"「教导」怪兽"） | 该字段怪兽等级中位数（通常4~6） | 该字段怪兽ATK中位数 | 需扫描D或外部数据库 |
| 等级约束（如"等级4以下"） | 约束范围中位数（如2.5星 → 取3） | 该范围内怪兽ATK中位数 | |
| ATK约束（如"攻击力2500以上"） | 4~8（高ATK怪兽典型等级范围），取6 | 3000（高ATK怪兽典型值中位） | 高ATK怪兽通常等级也高 |
| 种族约束（如"龙族怪兽"） | 该种族等级中位数 | 该种族ATK中位数 | |
| 无约束（"任意怪兽"） | 4（全怪兽等级中位数） | 1500（全怪兽ATK中位数） | 使用游戏全局默认值 |

3. **数量估计**（当依赖计数时）：
   - "自己墓地的怪兽数量×X" → 假设回合3~4，墓地怪兽 3~5 只 → 取中位 4
   - "除外的自己的卡的数量×X" → 假设 2~4 张 → 取 3
   - "对方场上的怪兽数量×X" → 假设 1~2 只 → 取 1.5
   - **"超量素材数量×X"**（新增） → 假设素材数 = 1.5（超量召唤刚完成时素材数为 2，之后可被取除。期望素材数取 2 和 1 的中间值 1.5）。若卡自身有效果可主动取除素材，则期望素材数下调至 1.0

4. **最终估算**：
   - ATK 上升量 = Σ(每个依赖变量的典型值) × 系数
   - 若变量有上限（如"最多上升3000"），取 min(估算值, 上限)
   - 若变量有下限（如"上升"无上限），直接使用估算值

5. **示例："灰烬龙 落胤龙" 效果①**：
   - 依赖：素材怪兽的原本等级合计 × 100
   - 素材1：「阿不思的落胤」Level 4（精确卡名）
   - 素材2：攻击力2500以上的怪兽 → Level 推定 6
   - 合计等级 = 4 + 6 = 10 → ATK 上升 1000
   - ATK_GAIN 价值 = 1000/500 × 0.4 = **0.8**

6. **置信度标记**：
   - 动态估算的价值标记 `estimated=true`
   - 在 ICP 聚合时可选择对 estimated 原子应用 ×0.9 的不确定性折扣
   - 若依赖变量涉及对手状态 → ×0.85（对手可反制）

**K1. 等级/阶级变化（LEVEL_CHANGE）**

判定边界：怪兽的等级（或阶级）被效果主动改变。区别于"等级作为素材条件"的静态匹配——这是动态的等级操作效果。

提取模式（简体中文）：
```regex
(等级|星级)(变成|变为|上升|下降)(\d+)
(这张卡的)?(等级|星级)(变成|变为)(\d+)星
```

子类型及价值：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| LEVEL_CHANGE_SELF | 0.3 × \|目标等级 - 原等级\| | 自身等级变化（双向），绝对值越大越有价值。如Lv6→Lv4 → 0.3×2=0.6 |
| LEVEL_CHANGE_OTHER | 0.5 × \|目标等级 - 原等级\| | 改变其他怪兽等级（战略价值更高：可调整同调等级、适配超量召唤等） |
| LEVEL_MODULATION | 0.8 | 等级变为任意值（如"这张卡的等级变成1~8的任意等级"），灵活性更高 |
| LEVEL_INCREASE_SELF | 0.2 × 上升量 | 自身等级上升（如"等级上升1星"），正向变化 |
| LEVEL_DECREASE_SELF | 0.25 × 下降量 | 自身等级下降（如"等级下降1星"），通常用于适配超量召唤 |
| LEVEL_CHANGE_SELF_UNTIL_END | 0.2 × \|目标-原等级\| | 临时等级变更（含"直到回合结束"等时限文本），价值×0.7 |

**来源位置乘数**：
- 自身等级变更：source_location_multiplier = 1.0（无外部来源概念）
- 改变其他怪兽等级：source_location_multiplier = 1.0（影响场上对象）

**等级变更的战略价值**：
- 超量召唤等级对齐：Lv6→Lv4 使此卡可直接参与R4超量召唤 → 额外 +0.3 synergy bonus
- 同调召唤等级调整：调整自身/他者等级以凑出目标等级 → 在SYN中额外触发trait_synergy
- 仪式召唤凑星：变更等级以满足仪式魔法要求的合计等级
- 规避等级限制效果：如规避"等级4以下的怪兽不受影响"类效果

---

**K2. 表示形式变更（BATTLE_POSITION_CHANGE）**

判定边界：将场上怪兽的表示形式从攻击表示变为守备表示（或反之），或将怪兽变为里侧守备表示。
区别于"控制权转移"（TAKE_CONTROL/GIVE_CONTROL）和"去除"（REMOVAL）——表示形式变更不改变怪兽的控制者，也不将怪兽从场上移除。

提取模式（简体中文）：
```regex
(变成|变为|变更)(守备表示|攻击表示|里侧守备表示|表侧攻击表示|表侧守备表示)
```

子类型及基准价值：

| 子类型 | 价值（每只） | 说明 |
|--------|------------|------|
| TO_DEFENSE | 0.9 | 将1只怪兽变为守备表示。防御用途：将对方高ATK怪兽转守使其无法攻击且暴露低DEF；保护用途：将自己怪兽转守避免战斗破坏 |
| TO_ATTACK | 0.7 | 将1只怪兽变为攻击表示。进攻用途：将对方守备怪兽转攻使其暴露于战斗破坏 |
| TO_FACEDOWN | 1.2 | 将1只怪兽变为里侧守备表示。重置用途：改变表示形式可重置某些状态（如"1回合1次不会被战斗破坏"——转里侧后再反转回来可重新获得效果）；干扰用途：对方怪兽变为里侧后无法发动效果或作为素材 |
| TO_FACEUP | 0.8 | 将1只里侧怪兽变为表侧（攻击或守备，视文本而定） |
| TO_DEFENSE_OPPONENT_ALL | 2.5 | 将对方场上全部攻击表示怪兽变为守备表示（群体干扰） |

**取对象修正**：
- 若文本含"以...为对象"（取对象）→ 价值 × 0.85（可被对象抗性规避）
- 若文本不含取对象（如"对方场上的怪兽全部变成守备表示"）→ 价值 × 1.2（非取对象群体效果）

**可主动触发修正**：
- 若效果可在任意主要阶段主动发动（如起動效果或通常魔法）→ 价值 × 1.1（灵活性高）
- 若效果限定为攻击宣言时触发 → 价值 × 0.9（时机受限于战斗阶段）

**战术价值说明**：
- 配合贯通伤害：将对方转守后利用有贯通效果的怪兽打出伤害 → 在SYN的TI/TO中额外触发联动
- 重置效果状态：将怪兽转里侧再反转可重置"1回合1次"等效果限制
- 规避战斗破坏：将攻击怪兽转守以保护LP或关键怪兽
- 暴露低DEF：利用守备力通常低于攻击力的特点，转守后战斗破坏对方怪兽

**来源位置乘数**：
- 表示形式变更通常作用于场上怪兽 → source_location_multiplier = 1.0（FIELD）
- 若效果从灵摆区发动（如灵摆效果中的表示形式变更）→ source_location_multiplier 使用 PENDULUM_ZONE(1.2)

---

**K3. 指示物驱动动态ATK/DEF增益估算（COUNTER_ATK/DEF·P45新增·GAP-19修复）**

当ATK/DEF增益依赖指示物数量时（如"攻击力上升这张卡的魔力指示物数量×1000"），需要估算期望指示物数量：

```
# 指示物期望值估算
expected_counters = initial_place + per_turn_accumulation × expected_turns_on_field
# initial_place：效果文本中"放置X个XX指示物"的初始量
# per_turn_accumulation："每次XX，放置1个"的每回合期望累积（默认1.0/回合）
# expected_turns_on_field：怪兽期望存活回合数（默认2.5回合）

# 若无法从文本提取初始量 → default_expected = 2.0（保守估计）
# 若指示物可作为cost被取除 → expected_counters × 0.7（部分指示物被消费）

# 最终ATK增益 = expected_counters × per_counter_value
# 例：魔力指示物数量×1000，期望3个→ ATK=3000
# ATK_GAIN_value = 3000/500 × 0.4 = 2.4（期望值，标记 estimated=true, ×0.9不确定性折扣≈2.16）
```

**提取正则**：`(?:攻击力|守备力)上升(?:这张卡的)?(.+?)指示物数量×?(\d+)`

**对受影响卡数的估算**：~150张（含指示物联动ATK/DEF的卡）。

---

**K4. 属性赋予/变更（ATTRIBUTE_CHANGE）**

判定边界：将场上（或墓地/手卡中）怪兽的属性变更为指定属性。区别于"属性作为素材条件"的静态匹配——这是动态的属性操作效果。

提取模式（简体中文）：
```regex
(属性|也?可以?)(变成|变为|当作|也当作|视为)(光|暗|地|水|炎|风|神)属性
```

子类型及基准价值：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| ATTRIBUTE_CHANGE_SELF | 0.4 | 改变自身属性（如"这张卡的属性也当作「暗」使用"）。价值低因为通常用于配合其他卡的属性要求 |
| ATTRIBUTE_CHANGE_OTHER | 0.6 | 改变其他怪兽属性（战略价值更高：可适配属性限制的素材条件、触发属性相关效果） |
| ATTRIBUTE_GRANT_ALL | 1.2 | 赋予全场/自己场上全部怪兽某属性（群体属性赋予，配合属性联动卡组） |
| ATTRIBUTE_CHANGE_GY | 0.5 | 改变墓地中怪兽的属性（如"墓地的这张卡的属性也当作「暗」使用"） |

**战术价值说明**：
- 适配素材条件：改变属性以满足特定融合/同调/超量怪兽的属性要求 → 在SYN中触发trait_synergy
- 触发属性联动：使怪兽满足属性相关的效果条件（如"暗属性怪兽才能发动的效果"）
- 规避属性限制：使对方怪兽变为某属性以适用我方的属性克制效果

---

**K4. 种族赋予/变更（RACE_CHANGE）**

判定边界：将场上（或墓地中）怪兽的种族变更为指定种族。

提取模式（简体中文）：
```regex
(种族|也?可以?)(变成|变为|当作|也当作|视为)([\u4e00-\u9fff]+)族
```

子类型及基准价值：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| RACE_CHANGE_SELF | 0.4 | 改变自身种族 |
| RACE_CHANGE_OTHER | 0.6 | 改变其他怪兽种族 |
| RACE_GRANT_ALL | 1.2 | 赋予全场/自己场上全部怪兽某种族 |
| RACE_CHANGE_GY | 0.5 | 改变墓地中怪兽的种族 |

**战术价值说明**：
- 适配种族限制素材条件 → 在SYN中触发trait_synergy
- 触发种族联动效果（如"兽族怪兽才能装备"等）
- 自身种族变更可改变此卡受种族限制的效果范围

---

**L. 追加攻击**

| 效果 | 价值 |
|------|------|
| EXTRA_ATTACK_MONSTER | 1.5（每多1次怪兽攻击） |
| ATTACK_ALL_MONSTERS | 3.0（可攻击全部对手怪兽） |
| ATTACK_DIRECTLY | 1.5 |
| PIERCING | 1.0（贯通伤害） |
| DOUBLE_BATTLE_DAMAGE | 1.0 |

**M. 衍生物（TOKEN）**

| 效果 | 价值（每只） |
|------|------------|
| GENERATE_TOKEN_SELF_FIELD | 1.3 |
| GENERATE_TOKEN_OPPONENT_FIELD | -0.5（给对方送场值） |

**N. 放置指示物（COUNTER）**

| 效果 | 价值（每个） |
|------|------------|
| PLACE_COUNTER | 0.3 |

**O. 叠放为超量素材（ATTACH_AS_XYZ_MATERIAL）**

判定边界：将满足条件的卡从手卡、场上（表侧表示）、墓地等区域移动到超量怪兽下方作为超量素材。这不是"送去墓地"、不是"除外"、不是"回手/回卡组"，而是一种特殊的跨区域移动。超量素材被取除时不算"从场上离开"，叠放时也不算"离场"（对素材卡而言）。

提取模式（简体中文）：
```regex
(把|将).{0,30}作为.{0,10}超量素材
(在.{0,10}下面重叠|重叠在.{0,10}下面)
(叠放|作为素材取除的代替)(?!.*取除)
```

子类型及价值：

| 子类型 | 来源 | 价值（每只） | 说明 |
|--------|------|------------|------|
| ATTACH_FROM_HAND | 手卡 | 0.8 | 将手卡中的怪兽叠放，节省通召但消耗手卡资源 |
| ATTACH_FROM_FIELD | 场上（表侧表示） | 1.0 | 自身已在场上，叠放后可被取除利用 |
| ATTACH_FROM_GY | 墓地 | 1.2 | 从墓地回收并转化为素材，相当于 RECOVER_TO_XYZ_MATERIAL |
| ATTACH_FROM_DECK | 卡组 | 2.0 | 从卡组直接叠放（极为稀有，压缩卡组+直接获取素材） |
| ATTACH_FROM_BANISH | 除外区 | 1.5 | 从除外区叠放，回收除外资源 |
| ATTACH_MULTI_SOURCE | 复合来源（如手卡+场上+墓地） | 按各来源加权平均 | 如"雷电邻居"的②效果 |

**复合来源价值计算**：
- 若效果同时从多个区域取素材（如"包含场上的这张卡的自己的手卡·场上·墓地2只"）
- value = Σ(各来源价值 × 各来源分别取的数量 / 总数量)
- 例：从场上取1只(1.0) + 从墓地取1只(1.2) → (1.0×1 + 1.2×1) / 2 = 1.1（每只）

**数量提取**：匹配 "(\d+)只" 或 "最多(\d+)只"。

**适用范围匹配**（scopes AND 条件）：
```regex
# 种族、属性、等级的复合条件
# 如"雷族·光属性·4星怪兽" → scopes = [RACE:"雷族", ATTRIBUTE:"光", LEVEL:"4"]
```

ATTACH_AS_XYZ_MATERIAL 的价值本质是**资源形态转换**：
- 将"可使用但未上场"的资源（手卡/墓地）转为"可用作弹药"的超量素材
- 素材可以被后续取除发动强力效果（相当于延迟收益）
- 价值不应等同于 REMOVAL（不是去除），也不等同于 SPECIAL_SUMMON（不是特召）
- 基准乘数 0.7：叠放的单卡价值低于直接上场/检索，但高于纯堆墓

**EE. 元效果赋予（MetaEffectGrant·P54新增·ARCH-1）**

| 子类型 | base_value | 说明 |
|--------|-----------|------|
| META_SPELL_SPEED_UPGRADE | 3.0~5.0 | 将其他卡效果从SS1升级为SS2（"变成对方回合也能发动"） |
| META_SPELL_SPEED_DOWNGRADE | 2.0~3.0 | 将其他卡效果从SS2降级为SS1 |
| META_ACTIVATION_TIMING_EXPAND | 2.0~4.0 | 扩展其他效果的可用时间窗口 |
| META_PROTECTION_GRANT | 1.5~3.5 | 赋予其他卡免疫/抗性（区别于H2自免疫） |
| META_ATK_DEF_AURA | 0.5~2.0 | 光环型ATK/DEF修改 |
| META_NEGATION_IMMUNITY_GRANT | 2.0~3.0 | 赋予其他卡"效果不会被无效化"的属性 |

元效果的价值公式：`value = Σ(被影响卡i的受影响维度价值增量 × reachability_i) / len(D)`。
具体计算流程见§2.3.2（Meta-Effect Subsystem）。

提取正则：从PASSIVE_META_GRANT触发条件（§2.3.3）的效果文本中自动检测"赋予他者属性"模式。

---

#### 3.2.2 负收益原子（费用与自我惩罚）

**O. 费用（COST）**

费用是效果发动的代价，在语法上位于"才能发动"之前。所有费用原子默认价值为负。

**"软费用"（Soft Cost）概念**：部分费用操作虽然在语法上是cost，但其**副作用可能是正面的**（或至少不是纯负面的）。对cost原子做二次评估：

1. **堆墓型费用**（COST_SEND_TO_GY_FROM_DECK）：若被送墓的卡属于 D 中存在 ≥1 张可被此操作触发正面墓地效果的卡 → cost扣分减半（如 -1.0 → -0.5）
2. **丢弃型费用**（COST_DISCARD）：若 D 中存在 ≥1 张被丢弃时触发正面效果（ON_DISCARD）的卡 → cost扣分减半（如 -2.5 → -1.25）
3. **解放型费用**（COST_TRIBUTE）：若被解放的怪兽在 D 中存在 ≥1 张被解放时触发正面效果（ON_TRIBUTED）的卡 → cost扣分减半（如 -2.0 → -1.0）
4. **除外型费用**（COST_BANISH_SELF_FROM_FIELD / COST_BANISH_SELF_FROM_GY）：若 D 中存在 ≥1 张被除外时触发正面效果的卡 → cost扣分减半。**P49-FIX-6细化**：软费用半减规则分别应用于两个子类型——COST_BANISH_SELF_FROM_FIELD半减后=-1.5，COST_BANISH_SELF_FROM_GY半减后=-0.75。若C的activation_source=GY且自身是"从墓地除外以触发效果"的模式（如科尔奇卡），则COST_BANISH_SELF_FROM_GY的软费用判定还应检查：C除外后自身是否进入可触发其他效果的位置（如C有除外区联动效果）→若有，扣分进一步减至1/3（-0.5）
5. **自身送墓型费用**（COST_SEND_SELF_TO_GY）：若该卡在墓地有正面效果（如可从墓地 SS_SELF_FROM_GY、RECOVER 等）→ cost扣分减半（如 -2.5 → -1.25）。判定：检查 parsed_C.effects 中是否有 source_locations 含 GY 的正收益原子 → 若有，此费用具有"转化价值"（送墓不是纯亏，而是将卡移动到可利用的位置）

软费用的"半减"仅应用于 ICP 中的 cost_atom 价值，不改变 cost 的语法标签。
若 D 中触发正面效果的卡 ≥3 张 → 扣分进一步减至 1/3。

**P45新增·DIV-2修复 — 软费用机制→SYN迁移（cost_synergy_migration）**：

软费用半减在原理上导致**双重计数**——被解放怪兽的正面效果已在其自身ICP中计分，若再在发动卡的cost中减半，相当于同一正面效果被计入两次。修复规则：
1. **ICP中保留原始cost值**（不减半），确保单卡ICP反映的是"此卡自身"的价值，不掺杂其他卡的贡献
2. **SYN维度新增 cost_synergy_bonus**（§5.2 TI-TO匹配）：当C的cost类型与D中某卡的触发条件匹配时（如C有COST_TRIBUTE且D中有ON_TRIBUTED正面效果），产生cost_synergy_bonus = Σ(被触发卡的正面效果价值 × 0.2)
3. 示例（巳剑之勾玉 + 天丛云之巳剑）：巳剑之勾玉bullet1 COST_TRIBUTE(-2.0)→天丛云之巳剑ON_TRIBUTED正面效果(ATK增益等，价值约1.5)→cost_synergy_bonus = 1.5×0.2 = 0.3（在SYN中加分，而非在ICP中减cost）
4. 此迁移消除约500张卡的ICP虚高问题（所有含COST_TRIBUTE且D中有被解放触发正面效果怪兽的卡）

**费用筛选修正（Filtered Cost Adjustment）**：
当费用操作带有属性/种族/字段/卡片类型等筛选条件时，可选卡池缩小，费用负担更重。修正规则：
- 属性筛选（如"丢弃1只风属性怪兽"）→ 基准值 × 1.12（可选池缩小约30%）
- 种族筛选 → × 1.12
- 字段筛选 → × 1.16
- 卡片类型筛选（如"丢弃1只怪兽"）→ × 1.08
- **精确卡名筛选（P44新增·GAP-2/DIV-2修复）**：当费用文本要求"原本卡名是「XX」"或"「XX」的自己场上的怪兽"时——可选池收窄至全卡池中仅1张（或少数同名卡）。这是费用筛选中最极端的形式，修正值 × 2.0（可选池从全卡池缩至1~3张）。提取正则：`原本卡名是「([^」]+)」的` / `「([^」]+)」的(自己|对方)场上的怪兽`。提取后，cost_atom的value × EXACT_NAME筛选修正 = ×2.0。此修正与字段筛选（×1.16）不是替代关系——若cost同时含EXACT_NAME和ARCHETYPE（即卡名中已含字段信息），仅取EXACT_NAME修正（更严厉的惩罚覆盖较宽松的字段惩罚，不叠加）
- 复合筛选（如"丢弃1只风属性·机械族怪兽"）→ 取最严约束 × 1.2
- 但若 D 中符合筛选条件的卡 ≥ 5 张 → 修正取消（可选池足够大，约束影响可忽略）
- 在软费用机制中，筛选型费用的软费用半减门槛从 1 张提高到 2 张（可选池更窄，更难触发正面效果）

**多目标AND费用建模（P44新增·GAP-2修复）**：

当费用文本含"各"语义（如"把...的自己场上的怪兽各1只解放"），这意味着费用需要同时满足多个精确目标（AND关系），而非任选其一（OR关系）。此AND费用语义比普通OR费用严苛得多：

```
# === P44-GAP-2 多目标AND费用建模 ===
def model_and_cost_targets(cost_text, C):
    """
    当费用文本含"各N只"模式时，所有目标都必须同时存在并被支付。
    此模型覆盖：(1) "各1只解放"——如八云断巳剑；(2) "各1只除外"——如某些多目标除外费用；
    (3) 多个EXACT_NAME目标的AND语义。
    """
    # 检测"各"语义：从.{0,30}各.{0,5}(把|将) / 各把1只 / 各把(\d+)只
    and_pattern = r'(?:从.{0,30})?各.{0,5}(?:把|将)(\d+)只'
    match = re.search(and_pattern, cost_text)
    if not match:
        return None  # 无AND语义，走标准OR费用建模
    
    per_target_count = int(match.group(1))  # 每个目标的数量（如"各1只"→1）
    
    # 提取所有AND目标
    # 模式1：精确卡名列表 "原本卡名是「A」「B」「C」的自己场上的怪兽各1只解放"
    exact_names = re.findall(r'「([^」]+)」', cost_text)
    # 模式2：数量描述 "自己场上的怪兽各1只解放"（泛用AND，非精确卡名）
    
    if exact_names:
        # AND精确卡名费用
        target_count = len(exact_names)
        total_cost_value = target_count * per_target_count * base_cost_value  # e.g. 3 × 1 × (-2.0) = -6.0
        # AND价格溢价：同时需要三张特定卡同时在场的概率远低于简单×数量暗示的成本
        # P(三张特定卡同时在场) = P(单张在场)^3 × 场上同时存在惩罚
        # 保守：取 cost_value × (target_count^(1.5)) 而非 (target_count^1.0)
        and_premium = target_count ** 0.5  # 3张→×1.732倍
        adjusted_cost = total_cost_value * and_premium
        # 八云断巳剑：3 × (-2.0) = -6.0 × 1.732 = -10.4
        
        # EXACT_NAME筛选修正：每个目标可选池收窄至1张
        exact_name_multiplier = 2.0 ** target_count  # 每增加一个EXACT_NAME目标，可行性指数级降低
        # 1张→×2.0, 2张→×4.0, 3张→×8.0
        adjusted_cost *= 2.0  # 取单张EXACT_NAME修正(×2.0)——多个EXACT_NAME的复合修正已在and_premium中反映
        
        return adjusted_cost
    else:
        # 泛用AND费用（非精确卡名，如"自己场上的怪兽各1只解放"）
        target_count = 2  # 默认2（最小AND语义——"各"至少暗示2个目标）
        # 若能从上下文中推断目标数，使用推断值
        total_cost_value = target_count * per_target_count * base_cost_value
        and_premium = target_count ** 0.4  # 泛用AND的溢价低于EXACT_NAME AND
        adjusted_cost = total_cost_value * and_premium
        return adjusted_cost

# === AND费用对cost_atom.value的影响 ===
# 标准COST_TRIBUTE = -2.0/只 → 3只 = -6.0
# 但AND语义+EXACT_NAME费用 → adjusted = -6.0 × 1.732 × 2.0 = -20.8
# 此值远高于简单加和，反映"同时需要三张指定卡在场的极端苛刻性"
# 注意：实际计算中可通过D中同名卡投入量缓和——若D中投入3张同名卡，
# 则P(同时在场)略高，and_premium可下调至 target_count^0.3
```

**AND语义对named_references的影响**：即使费用中的卡名引用（如"天丛云之巳剑"）已通过P44-GAP-4确认纳入named_references提取范围，AND费用语义还意味着：(1) 在§5.8指名关联参考图中，C到每个费用目标的边均为有向边；(2) 这些边在SYN协同度计算中不仅表示关联，还隐含了"C需要目标卡同时在场"的条件——若D中目标卡投入量少，C的实际可出性急剧下降，SYN角色贡献中的"对目标卡的依赖"修正为负数

| 费用类型 | 扣分（每单位） | 说明 |
|---------|--------------|------|
| COST_DISCARD | -2.5 | 丢弃1张手卡 |
| COST_DISCARD_SPECIFIC | -3.0 | 丢弃特定手卡 |
| COST_DISCARD_WITH_ATTRIBUTE | -2.8 | 丢弃1张特定属性的手卡（可选池缩小约30%）|
| COST_DISCARD_WITH_RACE | -2.8 | 丢弃1张特定种族的手卡（可选池缩小约30%）|
| COST_DISCARD_WITH_ARCHETYPE | -2.9 | 丢弃1张特定字段的手卡（可选池缩小约50%）|
| COST_DISCARD_WITH_TYPE | -2.7 | 丢弃1张特定卡片类型的手卡（怪兽/魔法/陷阱）|
| COST_TRIBUTE | -2.0 | 解放自己场上1只怪兽 |
| COST_TRIBUTE_OPPONENT | +2.0 | 解放对方怪兽（这是正收益） |
| **COST_TRIBUTE_VARIABLE** | **-2.0×N_expected** | **（P45新增·GAP-4修复）**可变数量的解放费用——当文本含"等级合计直到变成...为止，把自己场上的怪兽解放"时，解放数量取决于目标怪兽的等级和场上现有怪兽的等级。N_expected = max(1, ceil(target_ritual_level / expected_field_monster_level))。对巳剑之勾玉bullet2：目标Lv8，场上巳剑下级Lv4→N_expected=ceil(8/4)=2→cost=-4.0。期望值估算模型：expected_field_monster_level默认取D中怪兽等级中位数（若无D→默认4） |
| **COST_TRIBUTE_THRESHOLD** | **-2.0×N_expected×converge_factor** | **（P53新增·ARCH-6）阈值收敛型解放费用**——当解放数量不是固定值，而是"直到满足条件X为止"时（如万物创世龙"把攻击力合计和守备力合计的总计直到10000以上的自己场上的怪兽解放"）。cost=base(-2.0)×N_expected×converge_factor，其中：(1) N_expected = ceil(threshold / avg_stat_in_pool)——threshold为阈值（如10000），avg_stat_in_pool为D中怪兽的stat期望值（默认ATK+DEF≈3000→N_expected=4）；(2) converge_factor = 1.0 + 0.1×floor(threshold/2500)——阈值越高，收敛越难（10000→converge_factor=1.4，5000→1.2）。threshold_type枚举：ATK_DEF_SUM（ATK+DEF合计≥X）/ ATK_SUM（ATK合计≥X）/ DEF_SUM（DEF合计≥X）/ LEVEL_SUM（等级合计≥X）。stat_function从cost_text自动提取。与COST_TRIBUTE_VARIABLE（P45）的区别：后者解放数量由目标仪式怪兽等级决定（确定性公式），前者由解放对象的属性值累计决定（需要统计估算）。提取正则：`(?:把|将)(?:攻击力合计|守备力合计|攻击力合计和守备力合计).*?直到(\d+)以上` / `(?:合计|总计)(?:直到|达到|变成)(\d+)以上`。存入threshold_converge_info结构。成本参与ICP cost_atom计分和EFF分母计算（见§3.4.5 threshold_converge_cost·P53-ARCH-6）。**万物创世龙示例**：threshold=10000, threshold_type=ATK_DEF_SUM, N_expected=ceil(10000/3000)=4, converge_factor=1.0+0.1×4=1.4, cost=-2.0×4×1.4=-11.2（基准），乘以availability_factor(0.75)→≈-8.4。此成本反映了"需要凑齐10000 ATK+DEF总和的场上怪兽"的巨大门槛 |
| COST_DESTROY_SELF | -3.0 | 破坏自己场上1张卡 |
| **COST_BANISH_SELF_FROM_FIELD** | **-3.0** | **P49-FIX-6·从场上除外自身**：将自身从场上除外作为费用。卡在场上属于"活跃资源"（已消耗通召权/出场成本），除外意味着完全损失此资源（不能送墓触发遗言、不能回额外卡组再利用）。基准值-3.0（等同COST_DESTROY_SELF，因除外比破坏更不可逆——除外后无法被墓地苏生/回收）。适用条件：cost_text含"把这张卡除外"且activation_source∈{FIELD}（或未声明activation_source且cost_text中无"从墓地"限定） |
| **COST_BANISH_SELF_FROM_GY** | **-1.5** | **P49-FIX-6·从墓地除外自身**：将自身从墓地除外作为费用。卡在墓地属于"死资源"（已离场、不再占用场上卡位），从墓地除外的机会成本远低于从场上除外——不需要通召权、不需要出场保护、不存在"出场后立即牺牲"的隐性亏损。基准值-1.5（约为FIELD版本的一半）。适用条件：cost_text含"把这张卡除外"且(activation_source=GY 或 condition_text含"这张卡在墓地存在的状态" 或 trigger_condition∈{CONDITIONAL_IGNITION_FROM_GY})。
> **P49-FIX-6·位置转移价值建模**：若C从GY除外后进入除外区，且：(a) D中存在可从除外区回收/利用"淘气仙星"字段卡的卡→cost扣分额外+0.3修正（除外不是终点，而是中转站）；(b) C自身有ON_BANISHED触发效果→cost扣分额外+0.5修正（除外自身同时触发自身正面效果，形成自洽闭环）。若(a)(b)同时满足→取max修正值（不叠加，因为两者代表同一逻辑的不同侧面） |
| COST_BANISH_DECK_TOP | -1.5 | 里侧除外卡组上方X张 |
| **COST_BANISH_FROM_DECK_NAMED** | **-3.5** | **（P50新增·FIX-8）从卡组将指定卡名的卡表侧除外**：与COST_BANISH_DECK_TOP（-1.5，里侧随机除外未知卡）本质不同：(1) 表侧除外（卡仍是"可见"的，可被检索/追踪）；(2) 指定卡名（确定性地失去一张特定卡，损失是确定的而非期望的）；(3) 若D中仅投入1张该卡名→永久损失此资源。base_cost=-3.5（比COST_BANISH_DECK_TOP的-1.5更重，比COST_SEND_SELF_TO_GY的-2.5更重，因为除外比送墓更不可逆，且从卡组直接除外比从场上送墓更隐蔽地消耗资源）。若D中投入≥3张该卡名→cost折扣至-2.0（仍有备份可检索）。此成本也适用于SUMMON_RULE中的资源消耗（如"从手卡·卡组把1只「究极宝玉神 虹龙」除外"），通过named_card_summon_cost参与ICP和EFF计算（见§3.4、§7 P50-FIX-4）。提取正则：`从(?:手卡·卡组|卡组)把(\d+)只「([^」]+)」除外`——数量默认为1，卡名从「」提取。在§9.5 deckbuilding_constraints中与此成本联动评估卡组建设约束 |
| COST_RETURN_TO_DECK | -1.5 | 回卡组1张 |
| COST_LP | -0.5 / 1000 LP | 支付基本分 |
| COST_SELF_LP_HALF | -4.0 | LP 减半 |
| COST_SEND_TO_GY_FROM_DECK | -1.0 | 从卡组送墓 |
| COST_SKIP_BATTLE_PHASE | -2.0 | 跳过战阶 |
| COST_SKIP_DRAW_PHASE | -2.5 | 跳过抽卡阶段 |
| COST_SKIP_MAIN_PHASE | -3.0 | 跳过主要阶段 |
| COST_NO_BATTLE_DAMAGE | -1.0 | 此回合战斗伤害变成0 |
| COST_END_BATTLE_PHASE | -1.0 | 结束战斗阶段 |
| COST_DETACH_XYZ_MATERIAL | -0.8 | 取除1个超量素材（每取除1个） |
| COST_DETACH_XYZ_MATERIAL_MULTI | -0.8×N | 取除N个超量素材。**P30新增·GAP-3**：当 N 为「任意数量」（文本含"任意数量取除"而非固定数字）时，使用期望策略模型估算 N：`N_estimated = max(1, floor(剩余素材期望数 × 0.7))`。剩余素材期望数 = total_materials − 已消耗素材估计。出场时 total_materials = 2（默认，若素材要求为"2只以上"→取2；若为"3只以上"→取3）。已消耗素材估计 = Σ(同一卡的其他效果的每次 COST_DETACH 消耗期望)。若 C 有其他取除固定数量素材的效果（如"取除1个素材"），已消耗=1×该效果的期望使用次数。若 C 本身无其他取除效果 → 已消耗=0。边际收益-成本均衡点：若 ATK_GAIN_TEMPORARY 的收益也依赖同一 N（如"上升取除数量×X"），N_estimated = max(1, floor(total_materials × 0.5))（玩家通常不会取尽所有素材，保留至少1个维持 ATK 增益）。最终 N 的值同时用于 cost（-0.8×N）和 ATK/DEF/LP 增益计算 |
| COST_FUSION_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为融合素材（资源转化，介于解放-2.0和送墓-1.0之间。素材送墓后可触发墓地效果，具有转化价值） |
| COST_FUSION_MATERIAL_HAND | -2.0 | 将手卡1只怪兽作为融合素材（类似丢弃，但融合结果是资源转化非纯亏） |
| COST_FUSION_MATERIAL_DECK | -1.0 | 从卡组将融合素材送去墓地（如"从卡组把融合素材怪兽送去墓地"。来源成本更低，扣分更少。素材送墓后可用于其他墓地效果） |
| COST_SYNCHRO_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为同调素材 |
| COST_SYNCHRO_MATERIAL_HAND | -2.0 | 将手卡1只怪兽作为同调素材 |
| COST_XYZ_MATERIAL_FIELD | -1.0 | 将场上1只怪兽作为超量素材（素材叠在下方可再利用作弹药） |
| COST_LINK_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为链接素材 |
| COST_SEND_SELF_TO_GY | -2.5 | 将自身从场上送去墓地（如"把场上的这张卡送去墓地才能发动"）。区别于 COST_TRIBUTE（-2.0，解放有特定规则语义）和 COST_DESTROY_SELF（-3.0，破坏触发遗言/可被代破规避）。送墓自身是确定性的、不可规避的资源消耗，介于解放和破坏自身之间。若此卡在墓地有正面效果（如 SS_SELF_FROM_GY、RECOVER 等），软费用机制可使扣分减半（-1.25）。提取规则：文本含"把场上的这张卡送去墓地"+"才能发动"→ COST_SEND_SELF_TO_GY |
| **COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY** | **-2.0** | **P52新增·FIX-1·送永续魔陷去墓地**：将自己场上表侧表示的永续魔法/永续陷阱卡送去墓地作为费用。**经济模型**：牺牲永续卡的完整成本 = card_acquisition_cost（抽到/检索到该永续魔陷的-1.0手卡优势）+ activation_cost（占据一个魔陷区位置，-0.3机会成本）+ foregone_future_value（该永续卡后续每回合将产出的持续价值流，保守估计等于1.0×期望在场回合数1.5=-1.5）。base_cost取-2.0（保守，介于COST_DESTROY_OWN(-1.2，破坏自己怪兽)和COST_SEND_SELF_TO_GY(-2.5，牺牲自身)之间）。**与COST_DESTROY_OWN的区别**："送去墓地"不等于"破坏"——破坏可被代破/不会被破坏免疫阻挡，"送去墓地"不可阻挡。两者的游戏机制不同，不可混用。"送去墓地"是确定性的资源牺牲（无免疫/代破可规避），比"破坏"更重。**scope限制修正**（P52-FIX-3联动）：(1) 若cost_text含"表侧表示"限定→可选池排除里侧永续卡，可选池缩小约30%→cost乘以×1.15；(2) 若含"永续魔法或者永续陷阱"限定→排除通常魔法/装备/场地/反击陷阱等，可选池缩小约50%→cost乘以×1.12（较小修正因永续卡本身在场上占比较高）；(3) 若含"自己场上"限定→仅己方资源，但不影响可选池大小（对方永续卡本就不能被自己作为cost）。复合scope：1.15×1.12≈×1.29→effective_cost≈-2.0×1.29=-2.58。**availability_factor**：cost_target_availability = D中永续魔陷密度 × 平均在场概率。若D中永续魔陷≤2张→availability_factor≈0.3（难以支付）；3~6张→≈0.55；≥7张→≈0.80（几乎总是可支付）。**cost条件稀缺性惩罚**：conditional_cost_penalty = base_cost × (1 - availability_factor)参与EFF分母计算（§7 P52-FIX-5）。提取正则（主解析器）：`把自己场上(?:存在)?的(\\d)张表侧表示的永续魔法或者永续陷阱卡送去墓地`；提取正则（LegacyFallbackParser §2.7）：`把自己场上存在的(\\d)张表侧表示的永续魔法或者永续陷阱卡送去墓地`。覆盖范围：~80+张使用永续魔陷作为cost的卡片（板块轰击者、真龙拳士 雾动轰等） |
| **CostScopeConstraint** | **（P52新增·FIX-3/10）** | **CostAtom新增字段scope_constraints: List[ScopeCondition]**——存储cost动作的目标筛选条件。与Effect的atom scope（效果目标范围）平行但语义不同：(1) atom scope影响"效果能给谁用"→影响quality_multiplier；(2) cost scope影响"费用能否支付"→影响availability_factor和cost_condition_rarity_penalty。提取流程复用§3.1的scope解析器，但额外标记source_location（cost目标必须在场上/手卡/墓地等）和target_quantity（需要多少张符合条件的目标）。示例：板块轰击者→scope_constraints=[{CARD_TYPE:{CONTINUOUS_SPELL, CONTINUOUS_TRAP}, BATTLE_POSITION:FACEUP, CONTROL:OWN}]。**cost_condition_rarity_penalty公式**：penalty = product(每个scope条件独立缩小因子) - 1.0，其中各scope条件的缩小因子 = 1 / P(该条件在随机场面上满足)。表侧表示→1/0.6≈1.67，永续魔陷→1/0.4≈2.5，自己场上→1/0.9≈1.11，复合≈1.67×2.5×1.11≈4.63→条件极其苛刻。由于"自己场上"和"表侧表示"高度相关（里侧永续卡极少），实际取1.67×1.5≈2.5→cost_condition_rarity_penalty≈1.5（比无条件cost贵1.5倍）。**cost_effective公式**（P52-ARCH-1）：cost_effective = base_penalty × (1 + condition_rarity_penalty) × (1 - synergy_rebate)，其中condition_rarity_penalty从scope_constraints计算，synergy_rebate从cost→TI桥接（§5.2 P52-ARCH-2）计算 |
| **NamedCardCostDependency** | **（P56新增·FIX-5）** | **当cost的scope约束为EXACT_NAME类型时，cost的availability因子必须同时反映deckbuilding层和gameplay层的联合概率**。新增named_card_cost_dependency(C, cost_atom, D)函数：(a) 从cost_atom.scope_constraints中提取EXACT_NAME scope→识别指名卡名；(b) 计算P(card_in_D) = min(1.0, count_in_D/3)（deckbuilding层）；(c) 计算P(card_in_location | card_in_D) = 基于cost的source_location的条件概率（GY≈0.55, FIELD≈0.70, HAND≈0.45, BANISH≈0.15）（gameplay层）；(d) 计算P(card_not_yet_consumed | card_in_D) = 若D中仅1张该卡名→被消耗后二次可用概率≈0.5（需回收手段）；若≥2张→≈0.85；(e) 综合：P(cost_available) = P(in_D) × P(in_location | in_D) × P(not_consumed | in_D)。马格努姆效果②cost例：P(available) ≈ 1.0 × 0.55 × 0.80 ≈ 0.44（远低于"丢弃1张手卡"的≈0.90）。此值替代CostAtom.availability_factor的通用计算，成为EFF的conditional_cost_penalty（P52-FIX-5）和ACC的cost_precondition_detection（P52-FIX-7）的输入。与P56-FIX-1的deckbuilding_availability/gameplay_availability分层联动。覆盖范围：~200+张使用指名卡作为cost的卡片 |
| COST_SEND_SELF_TO_GY_FROM_HAND | -2.0 | **P23新增**：将自身从手卡送去墓地作为费用（如"把手卡·这张卡送去墓地才能发动"）。比从场上送墓（-2.5）扣分略低，因为手卡中的卡尚未上场（未消耗通召权/出场成本），送墓的"机会成本"更低。若此卡在墓地有正面效果→软费用半减至 -1.0。提取规则：文本含"把手卡·这张卡送去墓地"或"把这张卡从手卡送去墓地"+"才能发动"→ COST_SEND_SELF_TO_GY_FROM_HAND |
| **COST_SEND_SELF_TO_GY_COMPOUND** | **P23新增·P1**：费用来源为复合位置（如"把手卡·场上的这张卡送去墓地"）时，取 min(abs(cost_hand), abs(cost_field)) = min(2.0, 2.5) = 2.0。玩家会优先从手卡送（代价更低），因此实际cost取两种来源中代价更小的那个。**此 OR 复合取 min 规则适用于所有复合位置的费用原子**（而非取均值或加权和，因为费用是玩家选择的，玩家会选最优方案）。若"手卡"和"场上的"之间有"各"→ 则是 AND 关系（两手卡各送1张到墓地），改用 AND 规则 |

**召唤素材消耗的提取规则**：
- 从 FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON 效果文本中自动提取素材来源和数量
- 来源判定：
  - 含"手卡" → 生成对应 COST_*_MATERIAL_HAND
  - 含"场上" → 生成对应 COST_*_MATERIAL_FIELD
  - 含"卡组" → 生成对应 COST_*_MATERIAL_DECK（仅融合/仪式常见）
  - 含"墓地" → 生成 COST_FUSION_MATERIAL_GY / COST_SYNCHRO_MATERIAL_GY（扣分更少，约-0.8/只）
- 数量默认值：若文本含"怪兽×2"则2只，含"1只"则1只，含"2只以上"则取2（保守估计），若仅为"自己的手卡·场上的怪兽作为融合素材"且未指定数量 → 默认2只（以最低典型融合素材数量保守估计）
- 若 D 中存在该效果可被充分利用的证据（如融合召唤目标为高价值怪兽），可对素材消耗扣分适用软费用半减

**COST_DETACH_XYZ_MATERIAL 提取规则**：
- 中文模式：`把这张卡(\d+)个超量素材取除` 或 `把这张卡的?(\d+)个超量素材取除`
- 价值 -0.8/个的推理：取除素材比丢弃手卡（-2.5）代价低，因为素材在召唤时已投入，取除是消耗"弹药"而非额外资源
- 精细分析：素材多 → 取除成本低（≈ -0.5），素材少 → 取除成本高（≈ -1.0）。默认取中位值 -0.8

**P. 自我空场/空手惩罚**

| 惩罚 | 扣分 |
|------|------|
| SELF_DESTROY | -3.0（每1张自己场上卡被破坏） |
| SELF_BANISH | -3.5（每1张自己场上卡被除外） |
| SELF_BOUNCE | -2.0（每1张自己场上卡回手） |
| SELF_SPIN | -2.5（每1张自己卡回卡组） |
| DAMAGE_TO_SELF | -0.3 / 1000 LP |

**Q. 效果修饰器 / Rider（附着在其他原子效果上的条件性负面标记）**

Rider 不是独立的原子效果，而是附着在某个正收益原子（通常是 SPECIAL_SUMMON）上的条件性惩罚。它在父原子结算后，当某个后续条件满足时才生效。

| Rider 类型 | 扣分（每张受影响卡） | 附着对象 | 中文模式 | 说明 |
|-----------|---------------------|---------|---------|------|
| RIDER_BANISH_ON_LEAVE | -1.5 | SPECIAL_SUMMON（自身特召） | "这个效果特殊召唤的这张卡从场上离开的场合除外" | 特召后给自身打上"离场=除外"烙印 |
| RIDER_DESTROY_ON_LEAVE | -1.0 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽从场上离开的场合破坏" | 类似但送墓而非除外 |
| RIDER_RETURN_TO_HAND_ON_LEAVE | -0.8 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽...回到手卡" | 临时使用，离场回手 |
| RIDER_SHUFFLE_TO_DECK_ON_LEAVE | -0.8 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽...回到卡组" | |
| RIDER_NEGATE_EFFECTS_AFTER | -1.5 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽的效果无效化" | 召唤后效果被无效 |
| **RIDER_CANNOT_DIRECT_ATTACK** | **-0.2**（P46新增·GAP-5修复） | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽不能直接攻击" | **P46新增**：仅限制直接攻击玩家，不限制攻击怪兽。与RIDER_CANNOT_ATTACK(-0.5，全面禁止)的语义区分：(1) "不能直接攻击"=可以攻击怪兽但不能直接攻击→可用性损失约20%；(2) "不能攻击"=完全不能攻击宣言→可用性损失约50%。提取正则：`(?:这个|此)效果特殊召唤的怪兽不能直接攻击`。判定优先级：先检测"不能直接攻击"→此rider(-0.2)；再回退检测"不能攻击"→RIDER_CANNOT_ATTACK(-0.5)。P46修复前贪婪匹配导致过度扣分约2.5倍。覆盖~20+张卡 |
| RIDER_CANNOT_ATTACK | -0.5 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽不能攻击"（**不含"直接"**）| 限制攻击（P46修复·ISSUE-1）：正则使用否定预查 `不能攻击(?!直接)` 排除"不能直接攻击"变体，防止贪婪匹配导致语义错误泛化 |
| RIDER_DESTROY_END_PHASE | -1.0 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽在结束阶段破坏" | 一次性使用 |
| RIDER_NO_TRIBUTE | -0.3 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽不能为上级召唤而解放" | |
| RIDER_NO_MATERIAL | -0.5 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽不能作为同调/链接/超量素材" | |
| RIDER_CONDITIONAL_LEAVE_MODIFY | -1.2 | SPECIAL_SUMMON / USE_RESTRICTION | "从额外卡组特殊召唤的这张卡被同调召唤使用的场合除外" | **条件性离场修改**：前置条件满足时，将正常离场结果（送墓）替换为另一种结果（除外/回卡组/回手）。非附着在特召效果上的Rider，而是怪兽自身的被动规则。需同时满足：① 来源约束（如"从额外卡组特召"）② 事件约束（如"被同调召唤使用"）。触发概率 = source_constraint_prob × event_prob。在ICP中作为负原子处理（值 = 替换目标的价值差 × 触发概率）|

**Rider 价值计算**：
- Rider 的扣分附加到父原子的价值上：`adjusted_parent_value = parent_value + rider_penalty`
- 若父原子已经很低价值（如 SS_SELF_FROM_HAND = 0.8），加 rider 后可能变为负数（表示该效果净收益为负）
- RIDER_BANISH_ON_LEAVE 的实际含义是"即插即用但无法循环"——降低了 Recursion 潜力
- 触发概率：RIDER_BANISH_ON_LEAVE 的"离场"覆盖所有离场方式（除超量素材取除外），触发概率 = 1.0（几乎必然触发）

**Rider 提取规则**：
```python
# 在解析 SPECIAL_SUMMON 原子时，检查 effect_text 中是否包含 rider 文本
rider_patterns = {
    "RIDER_BANISH_ON_LEAVE": r"(这个|此)效果特殊召唤的这张卡从场上离开的场合除外",
    "RIDER_DESTROY_ON_LEAVE": r"(这个|此)效果特殊召唤的(这张卡|怪兽)从场上离开的场合破坏",
    "RIDER_RETURN_TO_HAND_ON_LEAVE": r"(这个|此)效果特殊召唤的怪兽.*(回到手卡|返回手牌)",
    "RIDER_SHUFFLE_TO_DECK_ON_LEAVE": r"(这个|此)效果特殊召唤的怪兽.*(回到卡组|返回卡组)",
    "RIDER_NEGATE_EFFECTS_AFTER": r"(这个|此)效果特殊召唤的怪兽的效果无效",
    "RIDER_CANNOT_DIRECT_ATTACK": r"(?:这个|此)效果特殊召唤的怪兽不能直接攻击",  # P46新增·GAP-5修复：先匹配"不能直接攻击"
    "RIDER_CANNOT_ATTACK": r"(?:这个|此)效果特殊召唤的怪兽(?:.(?!直接))*不能攻击",  # P46修复·ISSUE-1：排除"不能直接攻击"后匹配
    "RIDER_DESTROY_END_PHASE": r"(这个|此)效果特殊召唤的怪兽.*(结束阶段|结束流程)破坏",
    "RIDER_NO_TRIBUTE": r"(这个|此)效果特殊召唤的怪兽不能(为|作为).*解放",
    "RIDER_NO_MATERIAL": r"(这个|此)效果特殊召唤的怪兽不能作为.*素材",
    "RIDER_IGNORE_SUMMON_COND": r"无视召唤条件",  # 正向加成 ×1.5，非负向扣分
    # === 条件性离场修改（P7修复）===
    "RIDER_CONDITIONAL_LEAVE_MODIFY": r"从额外卡组特殊召唤的这张卡被(同调|融合|链接|超量)召唤使用的场合除外",  # 被动规则：条件满足时替换离场结果
}
```

### 3.3 效果质量乘数

每个原子效果的基础价值乘以以下质量乘数：

**目标范围乘数**：

| 范围类型 | 乘数 | 判定 |
|---------|------|------|
| EXACT_NAME | 1.0 | 效果指定了精确的卡名。**P36新增**：若 scope 同时带有 `exclude_exact_name` 修饰器（如"除了「XX」以外"），quality_multiplier 额外 ×0.92（排除自身卡名后目标池约少1张，对大多数字段范围影响极小，约8%折扣；但对仅指定EXACT_NAME的场景，排除自身后目标池为空 → quality=0，效果无合法目标）。提取正则：`「([^」]+)」以外` / `除了「([^」]+)」`。提取后：(1) 从 scope 组中提取排除的卡名；(2) 设置该 ScopeGroup 的 exclude_exact_name 字段；(3) 判定排除后的目标池大小：若原来的 scope 仅含 EXACT_NAME 且排除的卡名恰好等于该 EXACT_NAME → 目标池为空，quality_multiplier=0（无法满足）；若原 scope 含 ARCHETYPE → target_pool_size = 字段怪兽数，排除1张影响微小 → ×0.92 |
| EXACT_NAME_SS | 0.85 | **P23新增·G5**：EXACT_NAME scope 在 SPECIAL_SUMMON 中的专用质量乘数。精确卡名在特召中的语义与 SEARCH 不同——你知道会出什么（确定性溢价），但只能出那张卡（范围收窄）。取 0.85 介于 ARCHETYPE(0.9) 和 RACE(0.8) 之间，反映"精确但灵活度受限"的特召语义。若同时匹配 SEARCH（如从卡组特召精确卡名），SEARCH 使用自身的 search_precision_multiplier 而非此乘数 |
| ARCHETYPE | 0.9 | 效果指定了字段 |
| ARCHETYPE_CARD | 1.0 | 效果指定了字段的"卡"（含怪兽+魔法+陷阱，范围比仅字段怪兽广） |
| ARCHETYPE_MONSTER | 0.9 | 效果指定了字段的"怪兽"（仅字段怪兽） |
| RACE | 0.8 | 效果指定了种族 |
| ATTRIBUTE | 0.8 | 效果指定了属性 |
| LEVEL_RANGE | 0.75 | 效果指定了等级范围 |
| LEVEL_EXACT | 0.70 | **P28新增·ISSUE-3修复**：效果指定了精确等级（如"4星"而非"4星以下"）。精确等级的目标池比等级范围窄（无"以下"/"以上"修饰时，只能选取恰好该等级的怪兽），quality 应更低。比 LEVEL_RANGE(0.75) 窄约7%。判定：文本含等级数字但无"以上"/"以下"/"为止"等范围修饰词 → 使用 LEVEL_EXACT。若含范围词 → 回退 LEVEL_RANGE(0.75) |
| **P48-FIX-2·LEVEL "X星"格式** | （同上乘数） | **P48新增**：部分卡片使用数字前置的"X星"格式（如"5星以上"、"4星以下"）而非"等级X"或"星级X"。此格式中"星"是口语化简写，与"等级"/"星级"语义完全等价。提取正则扩展：`(\\d+)星(以上|以下|的)?`。数字部分为等级值，后缀"以上"→LEVEL_RANGE(min=N,max=None)，"以下"→LEVEL_RANGE(min=None,max=N)，无后缀→LEVEL_EXACT。影响~50+张使用"X星"简短措辞的卡片（以早期OCG第9期前卡片为主）。 |
| ATK_DEF_RANGE | 0.7 | 效果指定了攻守范围 |
| CARD_TYPE | 见子类型表 | 效果指定了卡片类型（怪兽/魔法/陷阱）。**P22修复**：细化为子类型乘数，不再统一 0.85。子类型："魔法·陷阱卡"（复合）=1.0，"怪兽卡"/"怪兽"=0.85，"魔法卡"=0.75，"陷阱卡"=0.65。"魔法·陷阱卡"覆盖场上约50%的卡（排除怪兽），比仅"魔法卡"（约30%）或仅"陷阱卡"（约15%）广，故乘数更高。见下表 |
| MONSTER_CARD_TYPE | 0.75 | 效果指定了怪兽卡类型（通常/效果/融合/同调/超量/链接），如"融合怪兽" |
| SUMMON_TYPE | 0.8 | 效果指定了召唤方式类型（特殊召唤的/通常召唤的），如"和特殊召唤的怪兽进行战斗" |
| BATTLE_POSITION | 见子类型表 | 效果指定了表示形式（攻击表示/守备表示）。**P35新增·GAP-LOW修复**：BATTLE_POSITION的子类型分化——不同表示形式的场上怪兽占比差异显著，统一0.9高估了窄表示形式（如里侧守备）的目标可达性。见下表 |
| BATTLE_POSITION_FACEUP_ATTACK | 0.75 | **P35新增**：限定为表侧攻击表示的怪兽。约50%的场上怪兽是攻击表示，目标池约半。用于scope中"攻击表示的怪兽"约束 |
| BATTLE_POSITION_FACEUP_DEFENSE | 0.75 | **P35新增**：限定为表侧守备表示的怪兽。约20~30%的场上怪兽是守备表示（含表侧），目标池较窄。用于scope中"守备表示的怪兽"约束 |
| BATTLE_POSITION_FACEDOWN_DEFENSE | 0.65 | **P35新增**：限定为里侧守备表示的怪兽。约15~20%的场上怪兽是里侧，目标池最窄。用于scope中"里侧守备表示的怪兽"约束 |
| BATTLE_POSITION_ANY_DEFENSE | 0.80 | **P35新增**：限定为守备表示的怪兽（含表侧+里侧）。比仅表侧守备(0.75)略宽（多了里侧怪兽的额外目标池）。用于scope中"守备表示存在的怪兽"约束（如"场上守备表示存在的1只怪兽"） |
| CONTROL | 0.85 | 效果指定了控制者。质量乘数0.85反映 OWN（限定自己）缩小了约15%的目标范围（排除对方的同名卡/同范围卡）；OPPONENT（限定对方场上的卡）也缩小了目标范围。适用区域：自己场上/对方场上、自己墓地/对方墓地、自己除外区/对方除外区。对于墓地/除外区的CONTROL=OWN，因"自己墓地"天然包含此卡的合法目标集合（对方墓地中的卡通常不能被自己取对象），quality_multiplier 维持0.85 |
| **MONSTER_SUB_CONSTRAINT（ISSUE-2修复）** | ×0.9 | 当效果目标限定为"怪兽"（而非"卡"）时，在已匹配的 scope 基础上额外应用此约束因子。"怪兽"将目标排除魔陷区域，进一步缩小约60%目标。当 scope 同时含 CONTROL 和"怪兽"描述时：最终 quality = CONTROL乘数 × MONSTER_SUB_CONSTRAINT = 0.85 × 0.9 = 0.765。此因子作为复合乘数的额外层，与 scope 的 AND 组合并列应用。提取规则：检查效果文本中的目标描述是否含"怪兽"（排除"卡"），若含"怪兽"且作用区域在场上 → 应用 MONSTER_SUB_CONSTRAINT。若作用区域在墓地/除外区/手卡/卡组 → 不应用（那些区域天然只含怪兽目标时无需额外折扣） |
| ABILITY | 0.70 | 效果指定了怪兽能力标签（调整/二重/灵魂/反转/卡通/同盟），如"战士族调整"。缩小了约30%的候选池（调整怪兽约占怪兽总量的10%~15%，二重/灵魂/卡通更稀少）|
| ANY | 1.1 | 效果无限制范围（但可能质量更差） |
| ANY_CARD_ON_FIELD | 1.25 | 场上任意1张卡（怪兽+魔陷+场地，最广单点范围） |
| SELF_ALL_MONSTERS | 1.25 | 自己场上全部怪兽（含多个怪兽区，不含对方） |
| OPPONENT_ALL_MONSTERS | 1.2 | 对方场上全部怪兽 |
| WHOLE_FIELD | 1.3 | 整场效果（含双方全部卡） |
| SELF_ALL_CARDS | 1.35 | 自己场上全部卡（怪兽+魔陷+场地） |
| SELF_ONLY | 1.0 | 效果仅作用于自身（如"这张卡的攻击力上升X"）。等效于无范围约束的基础情况，不施加任何范围加成或惩罚。**P48-FIX-7·触发主语抑制**：当"这张卡"作为触发条件的主语而非效果目标时（如"这张卡被破坏时，从卡组特召1只XX怪兽"），"这张卡"是触发事件的承受者，不是效果的作用目标——SELF_ONLY scope不应附着于此类效果。检测规则：若文本匹配触发主语模式 `(?:这张卡|此卡).{0,15}(?:被|送去|除外|解放|作为|回到|成为|召唤|特殊召唤|反转)`，则"这张卡"判定为触发主语，SELF_ONLY scope被抑制。此修正确保浮游/遗言类效果的scope不被自身污染，quality_multiplier从错误的×1.0（SELF_ONLY）恢复为正确的基于实际scope（ARCHETYPE/LEVEL_RANGE等）的计算值 |
| **P48-FIX-8·字段引用scope去重** | — | **P48新增**：当文本中同时出现字段引用关键词（"名字带有"/"字段"/"卡名带有"）和「」括号时，「」中的名称应仅标记为ARCHETYPE scope，不应重复添加EXACT_NAME scope。理由："名字带有「薰风」的怪兽"中"薰风"是字段名，不是精确卡名——EXACT_NAME scope（×0.90）错误高估了目标池的收窄程度，正确应仅用ARCHETYPE（×0.65）。检测规则：先扫描全文中ARCHETYPE关键词（"名字带有"/"字段"/"卡名带有"），提取其后的「」名称为字段引用名集合；再扫描全文中「」名称，若某名称已在字段引用名集合中→跳过EXACT_NAME标记，仅保留ARCHETYPE标记。此修正常见scope质量高估约20%（0.90×0.65复合→0.65单独），影响所有使用"名字带有「XX」"措辞的卡片 |
| **OPPONENT_SELF_SELECT_QUALITY** | 0.55~0.70（独立修正因子，非独立scope类型） | **P44新增·DIV-4修复 — 对方自选对quality_multiplier的影响**：当去除效果的选择权在对方（见§3.2.1 F opponent_self_select_discount）时，不仅效果的整体价值需乘以self_select折扣，目标的quality_multiplier也需独立调整。常规quality_multiplier（如ANY=1.1）假设发动方选择最优目标——即发动方会在所有可选目标中挑选价值最高的。但当对方选择时，对方会挑选**价值最低**的目标。quality_multiplier应反向调整：不是缩小目标池（对方选择时全池仍是可选的），而是降低"有效目标质量"——被选中的卡的平均价值是全池最低端的。修正规则：(1) 对opponent_self_select效果，其原子的quality_multiplier乘以 opponent_self_select_quality_discount ≈ 0.55~0.70（与self_select_discount相同量级，但独立应用——两者作用于不同计分维度）；(2) 若scope为ANY(1.1)→实际effect_quality=1.1×0.65≈0.715（略低于RACE等级的quality）；(3) 若scope为OPPONENT_ALL_MONSTERS(1.2)→effect_quality=1.2×0.65≈0.78。此修正确保"对方从自身全部卡中选择8张除外"的"任意卡"范围虽然广（quality本该高），但因选择权在对方而实际被选中的是最低价值卡。见§3.2.1 F opponent_self_select_discount与本节quality_multiplier的联动关系——两者均为乘法关系，最终效果价值 = base_value × N × (quality × opponent_self_select_quality_discount) × timing × (非取对象加成 × 对方自选修正降为1.05) × frequency × opponent_self_select_discount（重复应用但作用于不同层面：quality层面反映目标池质量，效果层面反映整体决策权折损） |

**P45新增·CHOOSE_ONE子项的P(option_usable)可用概率建模（GAP-3修复）**：

当Effect含CHOOSE_ONE子项（●bullet或"从以下效果选择1个"）时，各选项的ICP不应仅取max——还应将各选项的**可用概率**纳入计算。未使用的选项价值为0。

```
# P(option_usable) = P(cost可支付) × P(scope内有合法目标) × P(隐式条件满足)
# 对巳剑之勾玉bullet1（破坏）：
#   P(cost可支付) = P(自己场上有爬虫类族怪兽) ≈ 0.85（巳剑卡组中下级全是爬虫类族）
#   P(目标存在) = P(对方场上有表侧表示卡) ≈ 0.95（对方几乎总有表侧卡）
#   P(option_usable) = 0.85 × 0.95 ≈ 0.81
# 对巳剑之勾玉bullet2（仪式召唤）：
#   P(手卡有巳剑仪式怪兽) ≈ 0.65（D中2~3张，起手/抽到概率）
#   P(场上有足够等级怪兽) ≈ 0.70
#   P(option_usable) = 0.65 × 0.70 ≈ 0.455
# 最终Effect ICP = max(bullet1_ICP × 0.81, bullet2_ICP × 0.455) + flexibility_bonus
```

**P45新增·CHOOSE_ONE模态灵活性溢价（flexibility_bonus·GAP-4修复）**：

"一卡多模"的灵活性本身有战略价值——同一张卡可应对多种局面。在取max的基础上，额外给予flexibility_bonus：
```
flexibility_bonus = 0.3 × (num_options - 1)  # 每多一个选项+0.3，2选项→+0.3, 3选项→+0.6
# 此bonus在ICP聚合时加到CHOOSE_ONE的max值之上
# 巳剑之勾玉（2选项）→ flexibility_bonus = 0.3
```

**P45新增·对方回合惊喜/干扰溢价（opponent_turn_surprise·GAP-5修复）**：

对于可在对方回合发动的效果（spell_speed≥2且可在对方回合使用），在对方回合发动时产生"惊喜/干扰"价值——对方未预料到而被打断或震慑。
```
opponent_turn_surprise = 1.0 + 0.10（基础惊喜溢价）× filter_factor
# filter_factor：若效果含REMOVAL/NEGATE → 1.0（打断价值最高）；
# 若含SPECIAL_SUMMON → 0.8（突然跳怪有威慑但非直接打断）；
# 若含SEARCH/RECOVER → 0.5（资源调度惊喜价值较低）
# 在ICP中：speed_multiplier额外×opponent_turn_surprise
# 在DB中：opponent_turn_usable的REMOVAL/NEGATE卡→bypass_value+0.3（对手需额外防备）
```

**P45新增·is_targeting在bullet子项上的附着粒度（DIV-3修复）**：

当Effect含多个●bullet子项时，is_targeting必须附着在**子项层面**而非Effect层面。解析规则：(1) 对每个bullet子项独立判定 is_targeting；(2) bullet 1"以...为对象"→ is_targeting=True（受取对象免疫影响）；bullet 2"从手卡把1只...仪式召唤"→ is_targeting=False（不取对象）；(3) 在VUL建模中，取对象的bullet和不取对象的bullet分别应用不同的反制修正。

**CARD_TYPE 子类型质量乘数表（P22新增）**：

| CARD_TYPE 子类型 | 乘数 | 说明 |
|-----------------|------|------|
| "魔法·陷阱卡"（复合·排除怪兽） | 1.0 | 覆盖场上约50%的卡（所有后场：魔陷区+场地区），最广的后场范围。如 Knightmare Phoenix 效果①"以对方场上1张魔法·陷阱卡为对象" |
| "怪兽卡" / "怪兽" | 0.85 | 仅怪兽卡，排除魔陷。覆盖场上约50%的卡（全部怪兽区） |
| "魔法卡" | 0.75 | 仅魔法卡（约30%的后场卡规模），范围窄于"魔法·陷阱卡" |
| "陷阱卡" | 0.65 | 仅陷阱卡（约15%的后场卡规模），最窄的单卡类型 |

**提取规则**：
- 文本含"魔法·陷阱卡"（带中点·）→ quality=CARD_TYPE_MAGIC_TRAP = 1.0
- 文本含"魔法卡"且不含"陷阱" → quality=CARD_TYPE_SPELL = 0.75
- 文本含"陷阱卡"且不含"魔法" → quality=CARD_TYPE_TRAP = 0.65
- 文本含"怪兽卡"或"怪兽"（作为目标描述）→ quality=CARD_TYPE_MONSTER = 0.85
- 优先级："魔法·陷阱卡"（中点复合）优先于单独的"魔法卡"/"陷阱卡"，因为中点明确表示复合类型

**P54新增·FIX-9·timing_word对POST_ACTIVATION自肃的豁免规则**：

当LOCK的timing=POST_ACTIVATION（"这个效果的发动后"）时，自肃的时间窗约束不受Effect.timing_word（"时"/"场合"/"之际"）影响。理由：
- timing_word仅影响效果自身的发动时机（能否连锁/错过时点）
- 后置自肃是对玩家后续行为的时间窗约束——效果已经发动完毕，timing_word已不再相关
- 若Effect.timing_word="之际"（AT_THE_MOMENT_OF），不应将×1.0的timing_word_multiplier错误应用于自肃惩罚

```python
def apply_timing_word_to_lock(lock, effect):
    """
    自肃惩罚中timing_word的处理规则。
    返回: 调整后的lock_penalty（不受timing_word影响）
    """
    if lock.timing == 'POST_ACTIVATION':
        # 后置自肃：timing_word无影响
        # "这个效果的发动后，直到回合结束时不能特殊召唤"
        # → "发动后"是确定性的——效果已发动，自肃一定生效
        return lock.base_penalty  # 不乘timing_word_multiplier

    elif lock.timing == 'PERMANENT':
        # 永久自肃（如PASSIVE的自肃）：timing_word无影响
        return lock.base_penalty

    else:
        # 其他情况（如条件性自肃）→正常应用timing_word_multiplier
        return lock.base_penalty * effect.timing_word_multiplier
```

---

### 3.3.1 统一"·"（中点）消歧函数 resolve_mid_dot()（P23新增·P2·P47增强·FIX-7）

游戏王中文文本中"·"承载至少5种语义角色（OR枚举/AND交集/卡片类型/效果目标/回合归属），此前各处独立处理导致反复出现消歧缺口。统一入口函数在所有需要解析"·"的地方调用：

> **P47-FIX-7·触发条件上下文保护**："召唤·特殊召唤"中的"·"不应被拆分为两个独立trigger——这是OCG的强调性并列（"召唤"已含特召，额外并列"特殊召唤"是标准格式确认两种出场路径均接受）。resolve_mid_dot在context=TRIGGER_EVENT时，若检测到left为"召唤"且right为"特殊召唤"→不拆分，返回SINGLE_UNIT（视为一个整体，语义=ON_SUMMON，即包含所有召唤方式的广义"召唤"）。此保护防止"召唤·特殊召唤的场合"被误拆为两个独立condition_text，进而打断"或者"的AlternateTrigger后续解析。

```python
def resolve_mid_dot(left: str, right: str, context: DotContext) -> LogicRelation:
    """
    LogicRelation 取值：OR / AND / SINGLE_UNIT（P47新增·不可拆分整体）
    context 告知调用方预期的语义域：
    - SOURCE_LOCATION  → 默认 OR（区域枚举，如"手卡·墓地"）
    - CARD_TYPE        → 默认 OR（卡片大类枚举，如"魔法·陷阱卡"）
    - MONSTER_SCOPE    → 默认 AND（种族+属性+等级的筛选条件叠加，如"雷族·光属性·4星"）
    - TRIGGER_EVENT    → 默认 OR（触发事件枚举，如"攻击·效果"）
    - TURN_OWNERSHIP   → 默认 OR（自己·对方）
    - GENERIC          → 依据两侧词项类型推断
    """
    # 推断规则：若两侧映射到同一 ScopeCondition.type → OR；否则 → AND
    left_type = classify_term(left)   # 返回 ScopeCondition 类型或 None
    right_type = classify_term(right)
    
    # 特殊硬编码（优先级最高）
    if (left, right) in [("魔法", "陷阱卡"), ("魔法卡", "陷阱卡")]:
        return OR  # "魔法·陷阱卡" = 魔法或陷阱
    if (left, right) in [("攻击", "效果")]:
        return OR  # "攻击·效果的对象" = 攻击或效果
    if (left, right) in [("自己", "对方")]:
        return OR  # "自己·对方回合" = 自己或对方回合
    # P47新增·FIX-7·触发条件上下文保护
    if context == DotContext.TRIGGER_EVENT and (left, right) in [("召唤", "特殊召唤")]:
        return SINGLE_UNIT  # "召唤·特殊召唤"不再拆分——OCG强调性并列，"召唤"已含特召语义
    if context == DotContext.TRIGGER_EVENT and (left, right) in [("战斗", "效果")]:
        return OR  # "被战斗·效果破坏" = 被战斗破坏或效果破坏（双路径OR覆盖）
    
    if left_type is not None and left_type == right_type:
        return OR   # 同维度枚举（如"手卡·墓地"都是区域名）
    elif left_type is not None and right_type is not None and left_type != right_type:
        return AND  # 跨维度筛选（如"雷族·光属性"一个是种族一个是属性）
    else:
        return context.default_relation  # 无法判定时信任上下文默认值

def classify_term(term: str) -> str | None:
    """将词项分类到 ScopeCondition 类型或返回 None"""
    LOCATIONS = {"手卡", "场上", "墓地", "卡组", "除外", "额外卡组", "灵摆区"}
    CARD_TYPES = {"魔法卡", "陷阱卡", "怪兽卡", "怪兽", "魔法", "陷阱"}
    ATTRIBUTES = {"光", "暗", "地", "水", "炎", "风", "神"}
    ABILITIES = {"调整", "二重", "灵魂", "反转", "卡通", "同盟"}
    
    if term in LOCATIONS: return "LOCATION"
    if term in CARD_TYPES: return "CARD_TYPE"
    if term in ATTRIBUTES: return "ATTRIBUTE"
    if term in ABILITIES: return "ABILITY"
    if term.endswith("族"): return "RACE"
    if re.match(r'^(\d+)星$', term): return "LEVEL"
    return None
```

**应用位置**：
- §3.1 source_locations 解析 → context=SOURCE_LOCATION
- §3.3 quality_multiplier 的 CARD_TYPE 判定 → context=CARD_TYPE
- §3.1 scopes_groups 的 AND 复合解析 → context=MONSTER_SCOPE
- §2.4 spell_speed 的回合归属识别 → context=TURN_OWNERSHIP
- §2.4.0.2 ON_TARGETED 的子类型拆分 → context=TRIGGER_EVENT
- 其他未明确上下文的"·"出现时 → context=GENERIC

**复合范围乘数**（scopes_groups 的处理）：

当效果的目标用 scopes_groups（OR+AND 组合）表示时：
- 对每个 ScopeGroup 分别计算组内质量乘数（AND 逻辑）
- 最终 quality_multiplier = max(各组质量乘数)（OR 逻辑取最优）

每个 ScopeGroup 内 AND 条件的复合乘数：
```
group_quality = min(各scope类型乘数) × 复合惩罚因子
复合惩罚因子 = 0.85^(n-1)（n 为 group 内 scope 条件数，每个额外条件缩小15%的可选范围）
```

若 scopes_groups 为空（无范围限制）→ quality_multiplier = 1.0（默认）

**ANY vs ANY_CARD_ON_FIELD 的区分**：
- ANY（1.1）：效果范围无限制，但典型场景下无法覆盖全部卡类型（如"选1只怪兽"对魔陷无效）
- ANY_CARD_ON_FIELD（1.25）：明确表述"场上1张卡"，涵盖怪兽区+魔陷区+场地区全部表侧/里侧卡，单点去除中最广谱
- 判定规则：若去除效果文本含"场上1张卡"（非"场上1只怪兽"）→ 使用 ANY_CARD_ON_FIELD

**比较运算支持**：
| Scope 修饰 | 说明 | 对乘数的影响 |
|-----------|------|------------|
| "以下" / "最多" | ATK ≤ X / DEF ≤ X / 等级 ≤ X | × 1.05（范围更宽） |
| "以上" / "最少" | ATK ≥ X / DEF ≥ X / 等级 ≥ X | × 1.0 |
| "合计等级X以下" | 多只怪兽等级之和约束 | × 0.85（额外约束） |
| "同名卡最多1张" | 选卡时有去重约束 | × 0.95 |

**发动速度乘数**（Spell Speed）：

| Spell Speed | 乘数 | 说明 |
|-------------|------|------|
| 1（通常/永续/装备/场地魔法，起动效果） | 1.0 | 基准 |
| 2（速攻魔法，通常陷阱，诱发即时效果） | 1.3 | 可在对方回合发动 |
| 3（反击陷阱） | 1.5 | 难以被连锁 |
| 手坑（Spell Speed 2 + 从手卡发动） | 1.4 | 隐蔽性高 |
| **0（不进入连锁 / PASSIVE / AUTO_APPLY / DESTROY_SUBSTITUTE）** | **1.0** | **被动适用效果。speed_multiplier = 1.0——无速度概念，但价值不因"不能主动发动"而被惩罚** |

**PASSIVE 非 LOCK 原子的 timing_window 规则**（新增·P26增强）：PASSIVE 类型的增益（ATK_GAIN、DEF_GAIN）、代破（DESTROY_SUBSTITUTE）、保护（PROTECTION）等非 LOCK/非 FLOATING 的原子效果**不适用 timing_window_multiplier**（等效=1.0），因为它们是持续适用的而非窗口触发的。若 trigger_condition == PASSIVE 且 triggered_passive == False，则 speed_multiplier 锁定为 1.0，timing_window_multiplier 锁定为 1.0，timing_word_multiplier 锁定为 1.0。**P26新增·I1修复**：若 triggered_passive == True（如 FLIP→PASSIVE 复合模式），则 timing_window_multiplier 按触发源（如 ON_FLIP=0.42）计算，duration_multiplier 按持续类型计算——两者均适用而非互斥。此例外仅在 Effect.triggered_passive==True 时生效。

**发动时机窗口乘数**：

| 时机约束 | 乘数 | 说明 |
|---------|------|------|
| 任意主要阶段 | 1.0 | 无窗口限制 |
| 仅自己主要阶段 | 0.9 | |
| 仅战斗阶段 | 0.4 | |
| 仅伤害步骤 | 0.2 | 伤害步骤5个子阶段中最窄的为"伤害计算时"（子阶段③）|
| 伤害步骤开始时 | 0.25 | 伤害步骤子阶段①，窗口比"伤害计算时"略宽 |
| 伤害计算时 | 0.15 | 伤害步骤子阶段③，极窄窗口，仅在伤害计算那一瞬间可发动 |
| 召唤之际（特殊召唤无效窗口） | 0.10 | 仅比伤害计算时略宽，但极窄：仅在召唤行为正在发生但尚未成功时。须在该窗口发动才能无效召唤。用于 ON_SPECIAL_SUMMON_ATTEMPT 触发条件 |
| 同调召唤成功时 | 0.28 | ON_SPECIAL_SUMMON(0.45) × 同调比率(0.40) × 己方主要阶段主动加成(1.5) = 0.27 → 取0.28。己方主要阶段可主动执行同调召唤，有主动性加成 |
| 融合召唤成功时 | 0.26 | ON_SPECIAL_SUMMON(0.45) × 融合比率(0.38) × 主动加成(1.5) = 0.2565 → 取0.26 |
| 超量召唤成功时 | 0.30 | ON_SPECIAL_SUMMON(0.45) × 超量比率(0.45) × 主动加成(1.5) = 0.30375 → 取0.30 |
| 链接召唤成功时 | 0.37 | ON_SPECIAL_SUMMON(0.45) × 链接比率(0.55) × 主动加成(1.5) = 0.37125 → 取0.37 |
| 仪式召唤成功时 | 0.20 | ON_SPECIAL_SUMMON(0.45) × 仪式比率(0.30) × 主动加成(1.5) = 0.2025 → 取0.20 |
| 灵摆召唤成功时 | 0.16 | ON_SPECIAL_SUMMON(0.45) × 灵摆比率(0.35) × 无主动加成(1.0，灵摆召唤需两刻度+对应等级，主动性有限) = 0.1575 → 取0.16。仅己方主要阶段可执行 |
| 反转召唤成功时（ON_FLIP_SUMMON） | 0.30 | 反转召唤是主动操作（需先盖放一回合→下回合主动反转），触发概率 = 盖放下回合存活概率(0.75) × 反转操作概率(0.30) × 主动加成(1.5) = 0.3375 → 取0.30。仅在己方主要阶段可执行（反转召唤是主要阶段的主动操作） |
| FLIP反转时（ON_FLIP） | 0.42 | **P26新增·G3修复**：经典FLIP格式的触发窗口综合概率。触发路径含反转召唤(0.20)、被战斗翻开(0.30)、被效果翻开(0.15)，综合 OR 概率 0.524 × 可主动修正(×1.2) = 0.629 → 保守取0.42（考虑盖放回合被直接去除、对方跳过战斗阶段等负面影响）。详见§2.4 ON_FLIP 条目 |
| 伤害计算后 | 0.20 | 伤害步骤子阶段④ |
| 伤害步骤结束时 | 0.22 | 伤害步骤子阶段⑤，窗口较窄但比伤害计算时宽 |
| 仅结束阶段 | 0.5 | |
| 仅准备阶段 | 0.4 | |
| 仅抽卡阶段 | 0.3 | |
| 仅对方回合 | 0.7 | |
| 仅自己回合 | 0.8 | |
| 对方回合也可 | 1.1 | 灵活 |
| 受到攻击时 | 0.3 | |
| 攻击宣言时 | 0.5 | |
| 对手发动卡/效果时（ON_OTHER_CARD_ACTIVATE，默认全类型） | 0.40 | 对方回合中对方主动发动卡/效果的时机。若 sub_type 更窄则进一步打折：仅魔法→×0.75（仅对方发动魔法时，约全类型的25%）；仅陷阱→×0.70（仅对方发动陷阱时，更罕见）；仅怪兽效果→×0.85（怪兽效果发动最常见） |
| 对手发动魔法卡时（ON_OTHER_CARD_ACTIVATE + SPELL_ONLY） | 0.30 | 对方回合中仅魔法卡发动。= 0.40 × 0.75 |
| 对手发动陷阱卡时（ON_OTHER_CARD_ACTIVATE + TRAP_ONLY） | 0.28 | 对方回合中仅陷阱卡发动。= 0.40 × 0.70 |
| 对手发动怪兽效果时（ON_OTHER_CARD_ACTIVATE + MONSTER_EFFECT_ONLY） | 0.34 | 对方回合中仅怪兽效果发动。= 0.40 × 0.85 |
| 连锁X以上 | 0.7 - 0.1 × (X-2) | 数值型连锁约束。"连锁2以上"=0.7，"连锁3以上"=0.6，"连锁4以上"=0.5，"连锁5以上"=0.4 | **P58-3（定案）**：本行为权威公式（相对 §2.4 枚举表的 1/(X+2) 冲突已裁决：§3.3 专表优先）。实现 clamp ≥0.05（X=9 时公式归 0）。 |
| 连锁触发的效果响应（WHEN_CHAINING_TO_CARD_EFFECT·P27新增·GAP-3） | 0.39 | 描述型连锁触发：在对方发动卡/效果时连锁发动，chain link≥2（不能在CL1发动），总是响应对方。= ON_OTHER_CARD_ACTIVATE窗口(0.40) × 必须在连锁上的概率(0.65) × 响应对方的折扣(0.90) × 触发描述型频率折扣(0.85) ≈ 0.199，再×可主动触发修正(×1.5→上限1.0) = 0.298 → 保守取0.39（修正：在对手回合对方发动卡/效果时，CL≥2的概率高于50%） |
| 除外触发（ON_BANISHED，泛用无来源限定） | 0.30 | **P25新增·GAP-5**：任意区域被除外时的泛用窗口。被动的离场类事件，由对手的除外系去除或自身的除外代价触发 |
| 从手卡除外（ON_BANISHED_FROM_HAND） | 0.22 | 手卡除外事件较场上除外更罕见（常见场景："墓穴的指名者"、自身代破从手卡除外） |
| 从墓地除外（ON_BANISHED_FROM_GY） | 0.28 | 墓地除外比手卡除外略常见（常见场景：D.D.乌鸦、"屋敷童"等手坑） |
| 从手卡·墓地除外（ON_BANISHED_FROM_HAND_GY） | 0.25 | 复合来源，取两者概率加权（0.4×0.22 + 0.6×0.28 = 0.256 → 取0.25） |
| 从场上除外（ON_BANISHED_FROM_FIELD） | 0.35 | 场上除外最常见（常见场景：除外系去除如"大逮捕"、"无限泡影"等） |
| 从卡组除外（ON_BANISHED_FROM_DECK） | 0.10 | 极窄窗口（常见场景："强欲而贪欲之壶"里侧除外，但里侧除外通常不触发效果） |
| 被破坏时（ON_DESTROYED） | 0.45 | **P28新增·GAP-2修复**：被破坏（战斗+效果双路径）触发。比 ON_BANISHED(0.30) 更常见（战斗破坏 + 效果破坏双路径使触发概率显著更高），但仍然是离场被动触发（不可主动触发 → 不适用 ×1.5 修正）。双路径 OR 概率 ≈ 0.25（战斗破坏）+ 0.35（效果破坏）- 0.10（重叠）= 0.50 → 取0.45（保守）。若文本含"被战斗·效果破坏"（双路径OR）→ 在 ON_DESTROYED(0.45) 基础上额外 +0.05 bonus（OR 范围更广）= 0.50 |
| 被送去墓地时（ON_SENT_TO_GY） | 0.50 | **P28新增**：被送去墓地（不含限定"从场上"，含手卡/卡组/场上等多来源）。比 ON_DESTROYED(0.45) 触发范围更广（含效果送墓、cost送墓、规则送墓等路径）。不可主动触发 |
| 被解放时（ON_TRIBUTED） | 0.25 | **P47补充·FIX补充**：被解放触发（被动离场事件，通常由上级召唤/仪式/效果的解放cost触发）。自身被解放（如"这张卡被解放的场合"）→ 可主动触发修正×1.5→ 修正后=0.375。泛用被解放（不限自身，如"怪兽被解放的场合"）→ 0.20，不可主动触发。区别于ON_LEAVE_FIELD(0.40)：解放是离场的特定子集，窗口更窄。若文本明确写"被解放的场合"而非"从场上离开的场合"→使用此值 |
| 作为素材送去墓地时（ON_USED_AS_MATERIAL） | 0.45 | **P32新增·G2/P2修复**：作为召唤素材（融合/同调/链接等）送去墓地的主动诱发效果触发窗口。介于 ON_SENT_TO_GY(0.50，任意送墓→不可主动触发) 和 FLOAT_USED_AS_MATERIAL(0.40，被动遗言→见§3.2.1 I) 之间。**可主动触发修正 ×1.5**（玩家可通过选择是否用此卡作素材来主动控发，上限1.0）→ 修正后有效窗口=min(1.0, 0.45×1.5)=0.675。若同时有 SUMMON_TYPE_FILTER TriggerConstraint（如「作为融合召唤的素材」→FUSION比率0.38折扣）→ 复合窗口=0.45×0.38×1.5=0.257。若仅用于被动遗言（floating效果、无主动选择权）→不适用可主动触发修正，使用FLOAT_USED_AS_MATERIAL=0.40。区分规则：效果含"才能发动"关键词（主动诱发）→适用可主动触发修正；效果不含（被动遗言）→不适用 |
| 从场上离开时（ON_LEAVE_FIELD） | 0.40 | **P28新增**：离场触发（含破坏/除外/弹回/解放等所有离场方式）。触发范围最广（覆盖所有离场原因），但触发密度受对手去除意愿控制。不可主动触发。若用于特定离场方式（如"被解放的场合"）→ 回退为 ON_TRIBUTED(0.25，见上)，不适用此通用值 |

**可主动触发修正（Proactive Trigger Bonus）**：
若效果虽处于窄窗口（如 ON_DAMAGE_STEP 仅 0.2），但触发条件可由玩家主动操作触发（如"进行战斗时"= 玩家可选择攻击哪个怪兽；"特殊召唤成功时"= 玩家可主动特召），则 timing_window_multiplier 额外 × 1.5（上限不超过 1.0）。判定规则：
- 攻击/战斗相关触发（ON_ATTACK_DECLARED, ON_BATTLE_DAMAGE, ON_DAMAGE_STEP, ON_DAMAGE_STEP_START, ON_DAMAGE_STEP_CALC, ON_DAMAGE_STEP_AFTER, ON_DAMAGE_STEP_END, ON_BATTLE_DESTROYED_OPPONENT_MONSTER）→ 若攻击方为玩家 → 可主动触发，×1.5
- 召唤相关触发（ON_SPECIAL_SUMMON, ON_SUMMON, ON_NORMAL_SUMMON）→ 若玩家可主动特召/召唤 → ×1.5
- 离场触发（ON_SENT_TO_GY, ON_DESTROYED, ON_BANISHED 等）→ 不可主动触发（需对手配合或自己主动送墓但非直接操作），不适用
- 复合延迟触发（AUTO_APPLY_FLAG_THEN_TRIGGER）→ 不适用（延迟触发不可主动控制时机）

示例：ON_DAMAGE_STEP 的 timing_window = 0.2，但效果为"和特殊召唤的怪兽进行战斗的伤害步骤开始时"（玩家可主动选择攻击哪个怪兽）→ adjusted = 0.2 × 1.5 = 0.3（仍低但不再被过度压低）。

### 3.4 ICP 聚合公式

```
ICP = clamp(5
    + Σ(atom.value × atom.quality_multiplier × atom.source_location_multiplier
          × speed_multiplier × timing_window_multiplier
          × frequency_multiplier × timing_word_multiplier
          × symmetry_multiplier    # symmetry_multiplier: 双方对称效果 → ×0.80，单向效果 → ×1.0
          × sequential_dependency_discount)  # sequential_dependency_discount: "那之后"后段原子 → ×0.85，否则 ×1.0（新增·P19修复）
          × conditional_enhancement_factor)  # conditional_enhancement_factor: 素材条件增强原子的额外乘数 = P(素材条件满足)（GAP-2修复·新增）。
                                             #   对 base_atoms → 1.0（总是生效），对 enhanced_atoms → P(素材条件满足)（默认=0.30）。
                                             #   无 conditional_enhancement 时 → 1.0
          × conditional_effect_grant_factor)  # conditional_effect_grant_factor: 条件性效果获得的解锁概率 = P(素材条件满足)（P35新增·GAP-CRITICAL修复）。
                                             #   对 conditional_effect_grant != None 的Effect → P(material_satisfied)（默认=0.30，见§2.6规则8）。
                                             #   无 conditional_effect_grant 时 → 1.0
    + Σ(atom.rider_penalty if atom.rider else 0)
    + Σ(cost_atom.value)
    + protection_score
    + floating_score
    + lock_score           # LOCK 原子分，永续封锁类效果独立计分
    + destroy_substitute_score  # 代破原子分，资源消耗型保护效果独立计分（新增）
    + atk_def_score
    + level_change_score
    + battle_position_score
    + attribute_change_score
    + race_change_score
    + pendulum_scale_score
    + tuner_score
    + battle_stat_score    # P37新增：BATTLE_STAT_VALUE 原子分，所有怪兽的纯身板价值（ATK/DEF/Level）
    # === P23新增：自设置链条 bonus（P5）与 cost 复用 bonus（G7）===
    + self_enabling_chain_bonus   # 隐式自设置链条：若 atom_i 的 cost 将卡送入位置 X，且 atom_j 的 trigger 需要卡在位置 X → bonus
    + cost_reuse_bonus            # cost 复用效率：同一笔 cost 服务于多个效果时每额外服务一个 +0.3
    # === P29新增：装备协同联动 bonus（缺口3补充）===
    + equipment_synergy_bonus     # 装备-免疫协同：若 C 同时有 EQUIP_FROM_FIELD_TO_SELF（将某装备卡装备到自身）和 UNAFFECTED_BY_SPECIFIC_CARD（免疫该装备卡的效果）→ 负面装备转化为纯增益的联动价值。每检测到一对匹配的(装备目标卡名, 免疫卡名) → +1.0 bonus
    # === P30新增：共享资源池竞争惩罚（ISSUE-1）===
    - shared_resource_conflict_penalty  # 共享资源池竞争折扣：当多个效果消耗同一有限资源池时，effect间互斥导致独立加和高估真实价值
    # === P36新增：设计性负面效果的净收益建模 ===
    - self_destruct_design_cost       # 设计性自毁的净成本扣分（见 §3.4.1 负面效果评分体系）
    + resource_conversion_bonus       # 资源转换效率 bonus：付出→收益的转换链价值（见 §3.4.2 资源转换模型）
    # === P38修复·I2/I4：zero_self_restriction_bonus 从 ICP 移至 MAT 维度 ===
    # 理由：(1) "没有效果可被无效"≠"获得了免疫效果无效的能力"——前者是非适用性（中性描述），后者是主动抗性（正面加分）；
    #       (2) 通常怪兽在"技能抽取"环境下的相对优势属于对局相性（MAT），非单卡自身强度（ICP）；
    #       (3) 在 §6.1 DB 中已为此场景建模（not_applicable标记代替bypass加分），在 §6.4 MAT 环境修正因子中建模（zero_self_restriction_env_factor）
    , 0, 10
)
```

**self_enabling_chain_bonus（隐式自设置链条·P23新增·P5·P25增强·ISSUE-4修复）**：

当卡的一个效果的 cost 隐式地为另一个效果的触发创造了前提条件时，该卡具有"自足性"——不依赖外部卡即可完成整个流程。这在 ICP 中应获得正向奖励。

**P25增强**：新增代破→除外触发路径检测。若 C 有 DESTROY_SUBSTITUTE_BANISH_SELF 原子（代破将自身除外），且另有效果以 ON_BANISHED（或 ON_BANISHED_FROM_*）为触发条件，则代破的代价（除外自身）恰好成为另一效果的触发前提——形成自设置链条：

```
self_enabling_chain_bonus = 0
for each pair (eff_i, eff_j) in parsed_C.effects where i != j:
    # 检测：eff_i 的 cost 将卡送入位置 X，eff_j 的 trigger 需要卡在位置 X
    for each cost_atom in eff_i.costs:
        if cost_atom 将自身送入墓地 (COST_SEND_SELF_TO_GY / COST_SEND_SELF_TO_GY_FROM_HAND):
            if eff_j.trigger_constraint == SELF_IN_GY:
                # cost 创造了墓地存在的前提 → 自设置链条
                self_enabling_chain_bonus += 0.3
            if eff_j 有 SS_SELF_FROM_GY 原子:
                # cost 送墓自身后，eff_j 可从墓地自跳
                self_enabling_chain_bonus += 0.3
        if cost_atom 将自身除外:
            if eff_j.trigger_constraint == SELF_IN_BANISH:
                self_enabling_chain_bonus += 0.25

    # === P25新增·ISSUE-4：代破→除外触发路径 ===
    # 若 eff_i 包含 DESTROY_SUBSTITUTE_BANISH_SELF 原子（代破将自身除外作为保护代价）
    # 且 eff_j 的 trigger_condition ∈ {ON_BANISHED, ON_BANISHED_FROM_HAND, ON_BANISHED_FROM_GY, ON_BANISHED_FROM_HAND_GY}
    # 则代破的"代价"恰好激活了另一效果的"触发条件"——形成隐式自设置链条
    if eff_i 包含 DESTROY_SUBSTITUTE_BANISH_SELF 原子:
        if eff_j.trigger_condition in {ON_BANISHED, ON_BANISHED_FROM_HAND, ON_BANISHED_FROM_GY, ON_BANISHED_FROM_HAND_GY}:
            self_enabling_chain_bonus += 0.25
        # 若 eff_j 本身还有后续的 SS_SELF_FROM_BANISH（除外后自身特召），额外 +0.15
        if eff_j 有 SS_SELF_FROM_BANISH 原子:
            self_enabling_chain_bonus += 0.15

    # === P47新增·FIX-5补充：代破(解放/送墓/除外)→触发补偿因果链 ===
    # 若 eff_i 包含 DESTROY_SUBSTITUTE_TRIBUTE_SELF/DESTROY_SUBSTITUTE_SEND_SELF/DESTROY_SUBSTITUTE_BANISH_SELF 原子
    # 且 eff_j 的 trigger_condition 恰好匹配代破的离场动作（ON_TRIBUTED/ON_SENT_TO_GY/ON_BANISHED）
    # 则代破不仅是保护手段，更是主动触发另一效果的"起爆器"——正反馈循环
    if eff_i 包含 DESTROY_SUBSTITUTE_TRIBUTE_SELF 原子:
        if eff_j.trigger_condition == ON_TRIBUTED or eff_j.alternative_trigger中任一子选项为ON_TRIBUTED:
            # 代破解放自身 → 触发"被解放的场合"效果 → 获得补偿（如巳剑之尊麁正检索）
            self_enabling_chain_bonus += 0.40  # 精密因果链：牺牲→补偿（含替代触发window+0.15）
            # 额外交互检测：若 eff_j 的产出是SEARCH且能检索字段内同名卡→额外循环价值
            if eff_j 有 SEARCH_ARCHETYPE 原子:
                self_enabling_chain_bonus += 0.10  # 牺牲→检索→下一个同名卡上场→继续牺牲的循环潜力
    if eff_i 包含 DESTROY_SUBSTITUTE_SEND_SELF 原子:
        if eff_j.trigger_condition in {ON_SENT_TO_GY, ON_DESTROYED} or eff_j.alternative_trigger中任一子选项匹配:
            self_enabling_chain_bonus += 0.35  # 代破送墓→送墓触发补偿
    if eff_i 包含 DESTROY_SUBSTITUTE_BANISH_SELF 原子:
        if eff_j 有 SS_SELF_FROM_BANISH 原子:
            self_enabling_chain_bonus += 0.40  # 代破除外→自跳回场（完整循环）

    # === P36新增·GAP修复：自毁→墓地触发因果链 ===
    # 若 eff_i 的效果产生"自身破坏"（DESTROY+OWN），且 eff_j 的 trigger_condition ∈ {ON_DESTROYED, ON_EFFECT_DESTROYED, ON_SENT_TO_GY}
    # 则 eff_i 的执行直接为 eff_j 创造了触发前提——这是"自毁→墓地触发"型设计的核心逻辑链
    if eff_i 包含 DESTROY 原子 and eff_i 的 target_owner == OWN and eff_i.is_self == True:
        if eff_j.trigger_condition in {ON_DESTROYED, ON_EFFECT_DESTROYED, ON_SENT_TO_GY}:
            # 自毁为墓地效果创造触发前提 → 因果链 bonus
            self_enabling_chain_bonus += 0.35
            # 若 eff_j 有 DESTROYED_BY_ARCHETYPE_EFFECT TriggerConstraint → 额外 bonus
            # （需要本家配合的自毁→墓地触发链条，设计精密性更高）
            if eff_j.trigger_constraint == DESTROYED_BY_ARCHETYPE_EFFECT:
                self_enabling_chain_bonus += 0.15  # 精密因果链溢价
        # 自毁导致离场 + 墓地回收效果（RECOVER/SEARCH 从墓地回手）
        if eff_j 包含 {RECOVER_TO_HAND, RECOVER_TO_FIELD, SEARCH_FROM_DECK_TO_HAND} 原子
           and eff_j 的 source_locations 包含 GY:
            self_enabling_chain_bonus += 0.25  # 自毁→回收因果链
    # 注：此检测不要求 eff_i 和 eff_j 是同一 trigger（ON_SUMMON vs ON_DESTROYED 也检测）
    # 因为物理上 eff_i 的执行必然导致 eff_j 的前提条件被创造（卡进入墓地）

# 多级链条溢价：若形成 3+ 效果的自设置链条，额外加成
if count_self_enabling_edges >= 2:
    self_enabling_chain_bonus += 0.2  # 三级链条溢价
```

**示例（白色少女）**：效果① cost（送墓自身→GY）→ 效果② trigger（"在墓地存在的状态"=SELF_IN_GY + 自己特召青眼白龙时触发）→ self_enabling_chain_bonus = +0.3

**示例（巨食尸鬼 魔杰拉·P25新增）**：效果①（DESTROY_SUBSTITUTE_BANISH_SELF，代破时从手卡·墓地除外自身）→ 效果②（ON_BANISHED_FROM_HAND_GY，从手卡·墓地除外的场合特召自身）→ self_enabling_chain_bonus = +0.25（代破→除外触发）+ 0.15（SS_SELF_FROM_BANISH）= +0.40

**示例（废铁金刚·P36新增）**：效果①（ON_SUMMON + DESTROY+OWN，召唤时自身破坏）→ 效果②（ON_DESTROYED + DESTROYED_BY_ARCHETYPE_EFFECT，被废铁卡的效果破坏时回收）→ self_enabling_chain_bonus = +0.35（自毁→墓地触发基础因果链）+ 0.15（精密字段约束溢价）= +0.50。此 bonus 反映废铁金刚"设计性自毁"的价值——自毁不是纯粹的负面效果，而是为效果②服务的必要前置步骤。

**cost_reuse_bonus（费用复用效率·P23新增·G7）**：

同一笔 cost 如果为多个效果创造了前提条件或价值，该 cost 的"效率"高于独立 cost：

```
cost_reuse_bonus = 0
for each cost_atom in parsed_C.effects[*].costs:
    effects_served = count how many effects benefit from this cost
    # 受益判据：
    # 1. directly triggered: eff_j 的触发需要 cost 的结果状态
    # 2. indirectly enabled: eff_j 的资源来自 cost 转移的目标
    if effects_served >= 2:
        cost_reuse_bonus += 0.3 × (effects_served - 1)  # 每额外服务一个效果 +0.3
```

**示例（白色少女）**：效果①的 cost（送墓自身）→ (1) 效果①自身产出 PLACE; (2) 为效果②创造触发前提（SELF_IN_GY）; (3) 让自身进入墓地使效果③可以从墓地拉回。effects_served=3 → cost_reuse_bonus = 0.3 × 2 = +0.6

**排除规则**：
- FLOATING 效果（FLOAT_*）的原子不参与 Σ(atom.value × ...) 求和，仅通过 `floating_score` 路径贡献
- SUMMON_RULE 效果完全跳过，不参与 ICP 任何部分

**equipment_synergy_bonus（装备-免疫负向转化联动·P29新增·缺口3补充）**：
当 C 同时满足以下两个条件时，说明 C 可将一张对大多数怪兽有害的装备卡转化为对自身的纯增益：
(1) C 有 EQUIP_FROM_FIELD_TO_SELF 原子，其装备目标为卡名「X」
(2) C 有 ParameterizedProtection（effect_type=UNAFFECTED_BY_SPECIFIC_CARD）且 specific_card_name == 「X」
若检测到配对 → equipment_synergy_bonus = +1.0（负面→正面转化价值）。此 bonus 反映"装备卡对我是纯增益而对其他怪兽是净负面的不对称优势"。
检测逻辑：
```
equipment_synergy_bonus = 0.0
for each equip_atom in C.atoms where equip_atom.type == EQUIP_FROM_FIELD_TO_SELF:
    for each prot in C.parameterized_protections:
        if prot.effect_type == UNAFFECTED_BY_SPECIFIC_CARD and prot.specific_card_name == equip_atom.target_card_name:
            equipment_synergy_bonus += 1.0
            break  # 每对匹配的(装备目标, 免疫卡名)仅计算一次
```
若 C 的 EQUIP_FROM_FIELD_TO_SELF 未指定特定卡名（如"给这张卡装备"的上下文暗示而非显式卡名引用）→ 需通过 named_references 回溯匹配（检查 effect_text 中「」引用的卡名与设备目标的语义关联）。对不明确的 case（无显式卡名），默认不给 bonus（缺失具体证据）。

**费用筛选修正**：若费用原子带属性/种族/字段/类型筛选，且 D 中符合条件卡 < 5 张 → cost_atom.value × 1.12（可选池缩小）。D 中符合条件卡 < 2 张时，软费用半减门槛从 1 提高到 2。

**共享资源池竞争 ICP 聚合折扣（P30新增·ISSUE-1）**：
当一张卡的多个效果消耗**同一有限资源池**时（如同一个超量怪兽的所有素材、同一组指示物、同一个有限 ATK 基础值），这些效果不能简单地"独立加和"——玩家在使用一个效果后会减少可用于其他效果的资源，形成**效果间互斥**。框架应引入共享资源约束折扣：

```
shared_resource_conflict_penalty = 0.0
shared_resources_detected = detect_shared_resource_pools(parsed_C)

for each resource_pool in shared_resources_detected:
    effects_consuming = [eff for eff in parsed_C.effects if eff.consumes_from(resource_pool)]
    
    if len(effects_consuming) >= 2:
        # 按"资源分配最优"而非"独立加和"建模
        # 简化方案：对共享同一资源池的 N 个效果，取 max(effect_value_i) + Σ(0.35 × effect_value_j for j≠best)
        # 即：最优效果全额贡献，其余效果仅保留 35% 的"备选价值"
        sorted_values = sort_by_value(effects_consuming, descending=True)
        adjusted_value = sorted_values[0] + 0.35 × sum(sorted_values[1:])
        naive_value = sum(sorted_values)
        
        penalty = naive_value - adjusted_value
        shared_resource_conflict_penalty += penalty

# 最终 ICP 减去共享资源竞争惩罚
ICP = clamp(ICP_raw - shared_resource_conflict_penalty, 0, 10)
```

**共享资源池检测规则**：
1. **超量素材池**：若 C.monster_type == XYZ 且有 ≥2 个 effects 的 cost_atoms 包含 COST_DETACH_XYZ_MATERIAL / COST_DETACH_XYZ_MATERIAL_MULTI → 所有取除素材的效果共享同一素材池。附加检测：若某效果是 PASSIVE ATK_GAIN_WHILE_ON_FIELD 且 ATK 依赖素材数量（如"攻击力上升素材数量×X"）→ 此效果也间接消耗素材池（素材被取除后 ATK 下降），应纳入竞争者集合
2. **指示物池**：若 ≥2 个 effects 消耗同一类名称的指示物（如"魔力指示物"）→ 共享同一指示物池。检测方式：提取 effect_text 中"把X个[指示物名]取除"模式，按指示物名称分组
3. **ATK 基础值池**：若某效果的产出与 ATK 值正相关（如 LP_DAMAGE_EQUAL_TO_ATK），而另一效果的 cost 降低 ATK（如 COST_REDUCE_ATK），则两者共享 ATK 值池
4. **装备卡池**：若 C 的 EQUIP_FROM_FIELD_TO_SELF 将场上某装备卡装备到自身，且 ATK_GAIN 依赖"装备卡数量"→ 装备卡数量是共享池（装备卡可能被其他效果解除/转移）

**对 EFFECT③ 的应用示例（本卡）**：
- 效果①：PASSIVE ATK_GAIN_WHILE_ON_FIELD（素材数×500）→ 消耗素材池（间接）
- 效果②：COST_DETACH_XYZ_MATERIAL（取除1个）→ 消耗素材池（直接）
- 效果③：COST_DETACH_XYZ_MATERIAL_MULTI（任意数量取除）→ 消耗素材池（直接）
- shared_resources_detected = ["超量素材池"]
- effects_consuming = [eff①, eff②, eff③]
- 按价值排序（假设 eff③ > eff② > eff①）→ adjusted = eff③ + 0.35 × eff② + 0.35 × eff①
- 而 naive = eff③ + eff② + eff①（原框架行为）
- penalty = naive - adjusted → 扣除约 65% × eff② + 65% × eff①
- 此惩罚反映"使用效果③的任意数量取除后，效果①的 ATK 下降，效果②可能无素材可用的互斥现实"

**与 cost_reuse_bonus 的关系**：cost_reuse_bonus（同一笔 cost 服务多效果→正向奖励）和 shared_resource_conflict_penalty（资源竞争→负向惩罚）是**正交的**两个维度。cost_reuse 奖励"一次 cost 做多件事"的效率，shared_resource 惩罚"资源有限导致的互斥"。两者同时应用，结果可能相互抵消（如某卡 cost 效率高但资源总量有限）——这正是真实卡片的精确反映。

**与 RESOURCE_BOUNDED 频率限制的关系**：RESOURCE_BOUNDED 建模"单个效果能使用多少次"（频率维度），shared_resource_conflict 建模"多个效果能否同时发挥作用"（互斥维度）。两者层叠：RESOURCE_BOUNDED 先收缩每个效果的 frequency_multiplier，shared_resource 再对各效果间做互斥折扣。对 detach-type 超量怪兽而言，两个维度都适用：素材总量有限（RESOURCE_BOUNDED），多个取除效果竞争同一素材（shared_resource）。

### 3.4.1 设计性负面效果的净收益建模（P36新增·GAP修复）

部分怪兽拥有**故意设计的负面效果**（如废铁金刚的"召唤时自身破坏"、某些卡"这张卡不能攻击"等）。这些负面影响在原子层面被正确捕捉为负价值或零价值（如 DESTROY+OWN → value=0.0），但框架缺少一个**统一体系**来量化"为正面效果付出的设计成本"。

**核心概念**：在游戏王卡牌设计中，负面效果不是孤立的弱点，而是**支付的成本**——它摊薄了正面效果的得分，但也使K社允许该卡拥有更强的正面效果（因为整体设计有自平衡性）。框架应通过"设计性负面扣除"反映这一成本，同时通过"因果链 bonus"（已在 §3.4 中扩展）反映负面→正面的转化价值。

**检测条件**：满足以下条件的 DESTROY+OWN 原子被视为"设计性自毁"：
```
1. atom.type == DESTROY
2. atom.target_owner == OWN（破坏己方卡）
3. atom.is_self == True（破坏自身）
4. trigger_condition ∈ {ON_SUMMON, ON_NORMAL_SUMMON}（召唤时立即触发）
5. is_mandatory == True（必发，不可绕过）
```

**设计性自毁的成本计算**：
```
self_destruct_design_cost = 0.0
if C 有满足上述条件的自毁效果:
    # 基础成本：消耗1次通召权 + 1张手卡，获得的价值为 0（卡立即离场）
    base_cost = 2.5  # 1次通召权价值 ≈ 1.5 + 1张手卡 ≈ 1.0 = 2.5
    
    # 折扣：若自毁的产物（卡在墓地）能被其他效果利用 → 成本降低
    if C 有墓地触发效果（trigger_condition ∈ {ON_DESTROYED, ON_SENT_TO_GY, ON_EFFECT_DESTROYED}）:
        # 墓地效果将"自毁"转化为"有用资源" → 成本打折
        grave_effect_value = 该墓地效果的 ICP 贡献（独立计算的 raw_value）
        cost_discount = min(0.80, grave_effect_value / 5.0)  # 最多减免 80%
        self_destruct_design_cost = base_cost × (1.0 - cost_discount)
    else:
        # 无墓地利用效果 → 自毁是纯粹损失
        self_destruct_design_cost = base_cost  # 全额扣除
```

**示例（废铁金刚）**：
- 效果①：ON_SUMMON + DESTROY+OWN → 设计性自毁，base_cost = 2.5
- 效果②：ON_DESTROYED + 被废铁卡破坏时回收墓地废铁怪兽 → 墓地利用效果
- grave_effect_value = RECOVER_TO_HAND(2.2) × quality(0.9, 废铁怪兽) × timing_window(0.18, ON_DESTROYED×0.45 × DESTROYED_BY_ARCHETYPE_EFFECT×0.40) × frequency(1.5, P36修正) × timing_word(1.0, 场合) ≈ 0.535
- cost_discount = min(0.80, 0.535/5.0) = min(0.80, 0.107) = 0.107
- self_destruct_design_cost = 2.5 × (1.0 - 0.107) = 2.5 × 0.893 = 2.233
- 最终 ICP 贡献 = 效果②的 raw_value − 2.233（设计成本）+ 0.50（因果链 bonus）
- 净效果：自毁成本被墓地回收价值部分抵消（约11%减免），因果链 bonus 进一步奖励设计精密性

**注意**：此设计成本在 ICP 中扣分，但在 D₃ SYN（本家协同）中不重复扣分——SYN 有自己的成本收益模型。

**P42新增·DIV-2·Spirit机制性回手语境豁免**：

Spirit怪兽的SELF_RETURN_TO_HAND不应被简单视为"纯负收益"——它是Spirit生态的核心组件。Spirit卡的设计本意是"短暂存在后回手，配合Spirit支援卡形成循环玩法"。当C满足以下条件时，SELF_RETURN_TO_HAND的负收益得分应获得语境折扣：

```
# === P42-6 Spirit回手语境豁免 ===
def spirit_return_contextual_exemption(C, effect):
    """
    若C是Spirit怪兽且其回手效果是Spirit机制行为（非设计性负面），
    则给予负收益原子语境折扣，避免将Spirit机制性回手误判为纯负面。
    """
    if not (C.is_spirit or C.inferred_spirit):
        return 0.0  # 非Spirit，不适用此豁免
    
    # 检测条件：该Effect含SELF_RETURN_TO_HAND且无正收益原子补偿
    has_return = any(atom.type == SELF_RETURN_TO_HAND for atom in effect.atoms)
    has_positive_in_same_effect = any(atom.value > 0 for atom in effect.atoms)
    
    if not has_return:
        return 0.0
    
    # 检查D中是否有Spirit支援卡（使"回手→再出场"形成良性循环）
    spirit_support_in_D = any(
        other.is_spirit or other.inferred_spirit 
        or any(scope.type == ABILITY and scope.value == "SPIRIT" 
               for atom in other_effect.atoms 
               for group in atom.scopes_groups 
               for scope in group)
        for other in D.cards if other != C
        for other_effect in other.effects
    )
    
    # 豁免折扣计算
    if has_positive_in_same_effect:
        # Effect内有正收益原子（如SS_TOKEN）→ 回手是"为正面产出付出的代价"
        # 已在净收益计算中自然抵消，不需要额外豁免
        exemption_rate = 0.0
    elif spirit_support_in_D:
        # 纯回手效果 + D中有Spirit支援 → 回手是循环引擎的一部分
        # "回手→下回合再通召→再触发Spirit支援效果→再回手"形成每回合价值循环
        # 豁免50%的负收益（-2.5 → -1.25），因为回手创造了下回合再出场的"机会"
        exemption_rate = 0.50
    else:
        # 纯回手效果 + D中无Spirit支援 → 回手确实是纯损失（少有循环价值）
        # 豁免30%（保守）——即使无同系支援，回手至少避免了被战斗/效果去除
        exemption_rate = 0.30
    
    # 最终豁免值
    raw_negative = sum(atom.value for atom in effect.atoms if atom.value < 0)
    exemption_value = abs(raw_negative) * exemption_rate
    return exemption_value  # 正数，加回ICP
```

**示例（灵魂鸟-巫鹤）**：
- Effect②：仅有SELF_RETURN_TO_HAND(-2.5)，无正收益原子
- D中含其他Spirit怪兽（灵魂鸟-忍鸦、灵魂鸟-传鸠等）→ spirit_support_in_D = True
- exemption_rate = 0.50 → exemption_value = 2.5 × 0.50 = 1.25
- Effect② 净ICP贡献 = -2.5 + 1.25 = -1.25（而非原始-2.5）
- 整体ICP = Effect①(+0.95) + Effect②(-1.25) = -0.3（小幅负值，更合理反映"Spirit下级抽卡引擎但需通召权"的价值）

**与设计性自毁模型的区别**：
- 自毁模型（§3.4.1）：DESTROY+OWN在出场时触发→ 卡立即离场 → 全额扣除(2.5)，由墓地利用效果部分弥补
- Spirit回手豁免（P42-6）：SELF_RETURN_TO_HAND在结束阶段触发 → 卡已用了一回合 → 负收益打折（0.50），因为回手创造了循环机会
- 两者都是"设计性负面"，但时间维度不同（立即 vs 延迟）导致折扣率差异

**P50-FIX-9·PASSIVE负面效果的条件满足概率**：

"没有场地魔法→破坏"这类PASSIVE_CONDITIONAL_SELF_DESTROY不是无条件全场适用——其实际惩罚取决于条件不满足的概率。若玩家能主动维持条件（如D中有场地魔法），则负面效果很少触发→ICP扣分应乘以(1-condition_satisfaction_probability)：
```
# 条件满足概率 = P(条件被满足|玩家可主动维持)
if C.conditional_self_destruct and C.conditional_self_destruct.can_be_prevented_by_player:
    condition_satisfaction_probability = 0.85  # 玩家可主动维持→85%时间条件满足
else:
    condition_satisfaction_probability = 0.55  # 玩家被动受制→55%时间条件满足
# 负面的净扣分 = design_cost × (1 - condition_satisfaction_probability)
# 反映"大多数时候负面不触发"的现实——不再当作无条件全场适用
```

**P50-FIX-5·conditional_negative_removability（可主动解除的负面效果弹性）**：

当C同时拥有负面PASSIVE（如效果②"其他怪兽不能攻击"）和可触发C自毁的机制（如效果③"没有场地魔法→破坏"），负面PASSIVE不是无条件永久的——玩家可通过主动操作（去除己方场地魔法→C自毁→解除攻击限制）来终止负面效果。这种"嵌套设计"应获得战术弹性折扣：

```
# === P50-FIX-5 conditional_negative_removability ===
conditional_negative_removability_bonus = 0.0

# 检测条件：C有NEGATIVE_AURA原子 且 C有PASSIVE_CONDITIONAL_SELF_DESTROY
if C has NEGATIVE_AURA atom AND C.conditional_self_destruct is not None:
    # 玩家可通过让条件不满足（如去除场地魔法→C自毁→解除光环）来主动解除负面
    
    # 解除可行性 = P(玩家能主动让条件不满足)
    removability_feasibility = 0.0
    csd = C.conditional_self_destruct
    if csd.required_state_type == FIELD_SPELL_ABSENT:
        # 玩家可通过发动另一张场地魔法（覆盖旧场地）、用效果破坏己方场地等方式主动解除
        removability_feasibility = 0.75  # 高可行——玩家控制场地魔法的放置
    elif csd.required_state_type == FIELD_SPECIFIC_CARD_ABSENT:
        removability_feasibility = 0.50  # 取决于D中是否有手段去除该特定卡
    elif csd.required_state_type == LP_BELOW:
        removability_feasibility = 0.30  # LP只能减不能加（主动降LP风险大）
    
    # 通过自毁解除光环的代价：C死亡（失去4000ATK等）——这不是无代价的
    # 代价抵消部分弹性收益
    sacrifice_penalty = 0.65  # C的ICP价值越高，牺牲代价越大
    if C.icp_raw and C.icp_raw > 5.0:
        sacrifice_penalty = 0.45  # 高价值卡牺牲更不划算
    
    # 净弹性bonus
    removability_net = removability_feasibility × sacrifice_penalty
    # 映射到ICP加分（反映"可选择何时解除"的战略灵活性）
    conditional_negative_removability_bonus = removability_net × 0.8
    # 范围: 0.75×0.65×0.8=0.39（低价值卡）到 0.75×0.45×0.8=0.27（高价值卡）

def detect_negative_aura_removable_by_self(C):
    """
    扩展检测：负面PASSIVE是否可通过C自身的其他效果主动解除。
    不限于NEGATIVE_AURA——任何负面PASSIVE（如限制自身、限制友军）
    若可通过C自身机制解除，都适用此折扣模型。
    """
    has_negative_passive = False
    has_self_removal_mechanism = False
    
    for effect in C.effects:
        if effect.trigger_condition == PASSIVE and not effect.triggered_passive:
            if any(atom.value < 0 for atom in effect.atoms):
                has_negative_passive = True
    
    # 自毁型：通过状态条件让C自动离场
    if C.conditional_self_destruct is not None:
        has_self_removal_mechanism = True
    
    # 主动牺牲型：C有效果可以主动送墓/解放/除外自身
    for effect in C.effects:
        if effect.costs:
            for cost in effect.costs:
                if cost in {COST_SEND_SELF_TO_GY, COST_TRIBUTE_SELF, COST_BANISH_SELF_FROM_FIELD,
                            COST_DESTROY_SELF}:
                    has_self_removal_mechanism = True
                    break
    
    return has_negative_passive and has_self_removal_mechanism

# 通用应用：任何满足"负面PASSIVE + 自身可主动解除"的卡都获得此bonus
if detect_negative_aura_removable_by_self(C):
    conditional_negative_removability_bonus = max(
        conditional_negative_removability_bonus, 
        0.25  # 最低弹性bonus（即使低可行性也有基本"可解除"的战略选项价值）
    )
```

**P50-FIX-11·设计性负面区分"纯负面"和"可被自身体系利用的负面"**：
```
# 若负面效果与C自身其他效果形成因果链（如自毁→触发墓地效果），
# design_cost打折扣——因为负面不是孤立的弱点，而是效果链的必要前置
if C有design_cost（§3.4.1）:
    for each negative_effect in C.effects where negative_effect has design_cost:
        # 检查负面影响是否为另一正面效果的触发前提
        if 存在其他effect满足：
            other_effect.trigger_condition == 与negative_effect的产出相关（如ON_DESTROYED与自毁相关）
            AND other_effect有正面产出（特召/检索/回收等）:
            # 因果链检测通过→负面是"设计性前置"，cost打折扣
            design_cost *= 0.6  # P50-FIX-11折扣——"这负面不是bug，是feature"
            # 备注：self_enabling_chain_bonus（§3.4）已经为有因果链的卡加分，
            # 此折扣在design_cost层面减少扣分——两者方向一致、维度不同
```

**P51扩展·条件性自身行为限制的设计成本建模（ARCH-2补充）**：

P50的设计性负面建模仅覆盖"自毁型负面"（DESTROY+OWN，召唤时触发），未覆盖"条件性自身行为限制"（PASSIVE_CONDITIONAL_SELF_RESTRICTION）这一大类设计成本。P51扩展新增以下检测和评分路径：

```python
def conditional_self_restriction_design_cost(C):
    """
    对PASSIVE_CONDITIONAL_SELF_RESTRICTION类型的负面效果计算设计成本。
    核心原理："在条件不满足时限制自身行为"是设计者为平衡卡的强度
    而有意植入的约束——它不是偶然的弱点，而是蓄意的设计成本。
    """
    total_cost = 0.0
    
    for effect in C.effects:
        if effect.trigger_condition != PASSIVE_CONDITIONAL_SELF_RESTRICTION:
            continue
        
        # 提取限制类型
        restriction_type = extract_self_restriction_type(effect)
        # 可能的子类型：SELF_CANNOT_ATTACK, SELF_CANNOT_ACTIVATE, 
        #              SELF_CANNOT_BE_USED_AS_MATERIAL, SELF_CANNOT_DIRECT_ATTACK
        
        # 提取条件
        condition_desc = extract_condition_from_effect(effect)
        # 如："自己场上没有其他的「娱乐伙伴」卡存在"
        
        # === 条件满足概率估算 ===
        # P(条件满足 | D中有足够字段卡密度)
        archetype_in_condition = extract_archetype_from_condition(condition_desc)
        if archetype_in_condition:
            # D中该字段卡密度
            field_density = count_cards_with_archetype(D, archetype_in_condition) / len(D)
            # 场上期望已有数 = f(D中检索能力, 展开速度)
            # 简化：P(条件满足) = min(1.0, field_density × 3.0)
            # 3.0系数反映"卡组中每1/3比例字段卡≈能铺开1张字段卡在场"
            p_condition_met = min(1.0, field_density * 3.0)
        else:
            # 非字段条件（如"自己场上有怪兽存在"）
            p_condition_met = 0.80  # 较容易满足
        
        # === 基础设计成本 ===
        # 不同限制类型的成本权重
        restriction_cost_weights = {
            SELF_CANNOT_ATTACK: 1.8,          # 攻击是怪兽的基础功能，失去攻击≈半残
            SELF_CANNOT_DIRECT_ATTACK: 0.6,    # 仅不能直接攻击，仍可攻击怪兽
            SELF_CANNOT_ACTIVATE: 2.5,         # 不能发动效果≈完全无用
            SELF_CANNOT_BE_USED_AS_MATERIAL: 1.2,  # 不能作为素材≈功能性受限
        }
        base_restriction_cost = restriction_cost_weights.get(restriction_type, 1.5)
        
        # === 条件性折扣 ===
        # 高P(条件满足)→限制很少触发→设计成本低
        # 低P(条件满足)→限制经常触发→设计成本高
        condition_discount = 1.0 - p_condition_met  # P(条件不满足)=P(限制生效)
        
        # === 可解除性修正 ===
        # 玩家能否通过主动操作解除限制？
        # 条件为"有其他XX卡在场"→可通过召唤解除→可解除性高
        removability = 0.0
        if "没有其他的" in condition_desc or "不存在" in condition_desc:
            # 需要满足正向条件→可通过召唤/检索来解除
            removability = 0.25  # 25%的价值恢复（"虽然有限制但我可以主动解除"）
        elif "没有" in condition_desc:
            # 需要消除某个状态→更难主动解除
            removability = 0.10
        
        # === 净设计成本 ===
        restriction_cost = base_restriction_cost * condition_discount * (1.0 - removability)
        total_cost += restriction_cost
        
        # === P50-FIX-11兼容：因果链折扣 ===
        # 若此负面与C的其他效果形成因果链（如限制→触发另一效果）
        # → 负面是"设计性前置"，cost进一步打折扣
        if has_causal_chain_from_restriction(C, effect):
            total_cost *= 0.6  # 复用P50-FIX-11的折扣逻辑
    
    return total_cost


def extract_self_restriction_type(effect):
    """从效果文本提取自身行为限制的原子子类型"""
    text = effect.effect_text
    if "不能攻击" in text:
        if "直接攻击" in text:
            return SELF_CANNOT_DIRECT_ATTACK
        return SELF_CANNOT_ATTACK
    if "不能发动" in text:
        return SELF_CANNOT_ACTIVATE
    if "不能作为" in text and ("素材" in text or "同调" in text or "融合" in text or "链接" in text or "超量" in text):
        return SELF_CANNOT_BE_USED_AS_MATERIAL
    return SELF_CANNOT_ATTACK  # 默认fallback
```

**槌子巨象示例应用**：
```
效果②: PASSIVE_CONDITIONAL_SELF_RESTRICTION
  - restriction_type = SELF_CANNOT_ATTACK
  - condition_desc = "自己场上没有其他的「娱乐伙伴」卡存在"
  - archetype_in_condition = "娱乐伙伴"
  - field_density = 假设D中15/40=0.375（典型EM卡组）
  - p_condition_met = min(1.0, 0.375 × 3.0) = 1.0（EM卡组中极易满足）
  - condition_discount = 1.0 - 1.0 = 0.0
  - 解读：在纯EM卡组中，效果②的限制几乎不触发→设计成本接近0
  
  但若在非EM卡组（仅投入此卡，0张其他EM卡）：
  - field_density = 0.0 → p_condition_met = 0.0
  - condition_discount = 1.0 → 限制总是生效
  - restriction_cost = 1.8 × 1.0 × 0.75 = 1.35
  - 解读：此卡在非EM卡组中是"不能攻击的2600ATK墙壁"→设计成本显著
  
  → 框架通过条件概率自然地给出"此卡在EM卡组中价值高于非EM卡组"的评分差异
```

**与P50-FIX-5 conditional_negative_removability的关系**：
- P50-FIX-5建模"通过自毁来解除光环负面"的嵌套设计弹性（正面bonus）
- 本P51扩展建模"通过满足正向条件来解除自身限制"的条件性设计成本（负面cost）
- 两者方向不同：(1) P50-FIX-5奖励"有自毁出口"的设计灵活性；(2) P51扩展核算"限制在条件不满足时确实存在"的现实成本
- 两者可同时作用于同一张卡（如C同时有PASSIVE_CONDITIONAL_SELF_RESTRICTION和PASSIVE_CONDITIONAL_SELF_DESTROY）

### 3.4.1.1 ConditionalEffectAmplification 的 ICP 聚合处理（P55新增·ARCH-2）

> **设计目的**：当Effect包含ConditionalEffectAmplification结构时（效果总是可发动，但满足条件时效果增强），ICP聚合需要区分base_atoms（无条件部分·全额计分）和amplified_atoms（条件满足时追加·乘以P(amplification_condition_met)折扣）。

**ICP聚合公式**：

```python
# 对于包含ConditionalEffectAmplification的效果
if effect.conditional_amplification is not None:
    amp = effect.conditional_amplification
    
    # === base_atoms：总是全额计分 ===
    icp_base = sum(atom.value for atom in amp.base_atoms)
    
    # === amplified_atoms：乘以条件概率折扣 ===
    P_amp = amp.P_amplification_condition_met  # 从CoLinkModel或环境矩阵取值
    icp_amplified = sum(atom.value for atom in amp.amplified_atoms) * P_amp
    
    # === 总ICP ===
    icp_effect = icp_base + icp_amplified
    
    # === 频率修正 ===
    # amplified_atoms在每次效果发动时动态判定→
    # effective_frequency = frequency_multiplier × P_amp（仅对amplified部分）
    icp_effect_total = icp_base * frequency_multiplier + icp_amplified * frequency_multiplier * P_amp
```

**与 ConditionalEnhancement 的关键区别**：

| 维度 | ConditionalEnhancement（GAP-2） | ConditionalEffectAmplification（P55-ARCH-2） |
|------|-------------------------------|---------------------------------------------|
| 条件判定时机 | 召唤时一次性判定 | 每次效果发动/结算时动态判定 |
| 条件未满足时 | enhanced_atoms永久无效 | amplified_atoms本次不生效，下次可再判定 |
| P(条件满足)的影响 | 仅增强部分×P(material_satisfied) | 增强部分×P(amplification_condition_met) |
| 频率修正 | enhanced部分不额外打折 | amplified部分×P_amp作为effective_frequency |
| base_atoms | 始终全额计分 | 始终全额计分 |
| enhanced/amplified | 召唤时满足→后续一直有效 | 每次使用效果时重新判定 |

**管弦乐琴示例**：
```python
# Orcustrion Effect ② with ConditionalEffectAmplification
# base_atoms: [RETURN_TO_DECK(3 cards, scope=MACHINE+OWN from BANISH)]
#   value = 3 * RETURN_TO_DECK_from_BANISH_base(1.2) = 3.6
#
# amplified_atoms: [ATK_BECOME(0, opponent_linked), DEF_BECOME(0), NEGATE_EFFECT(opponent_linked)]
#   ATK_BECOME: -(2200/500*0.4)*0.6 = -1.056 (P55-FIX-3 opponent estimation)
#   DEF_BECOME: -(1500/500*0.35)*0.6 = -0.63
#   NEGATE_EFFECT: base=3.0 * 1.0(permanent) = 3.0
#   amplified_total = (-1.056) + (-0.63) + 3.0 = 1.314
#
# P_amp = P(opponent_has_linked_monster) ≈ 0.65 (环境常数)
#   Note: 这里不是P(linked)，而是P(对方有连接状态的怪兽)≈
#   对方卡组中有链接怪兽且处于连接状态的概率
#
# icp_effect_② = 3.6 + 1.314 * 0.65 = 3.6 + 0.854 = 4.454
# icp_effect_②_total = 3.6 * 1.0(HARD_OPT) + 0.854 * 1.0 * 0.65 = 3.6 + 0.555 = 4.155
```

**P(amplification_condition_met) 估算方法（按条件类型）**：

| 条件类型 | 估算方法 | 默认P值 |
|---------|---------|--------|
| OPPONENT_HAS_LINKED_MONSTER | 环境元知识：现代游戏王中链接怪兽极普遍 | 0.65 |
| OPPONENT_HAS_ANY_MONSTER | 环境元知识 | 0.80 |
| SELF_GY_HAS_ARCHETYPE | D中字段卡密度 × 送墓概率 | 0.55~0.75 |
| LP_COMPARE | 50%概率己方LP低于对方（对称假设） | 0.50 |
| FIELD_HAS_SPECIFIC_CARD | D中该卡的密度 × 出场概率 | 0.30~0.60 |

**与CoLinkModel（§3.4.7·P55-ARCH-3）的联动**：
- OPPONENT_HAS_LINKED_MONSTER条件：对方有链接状态的怪兽概率=对方卡组中链接怪兽密度×P(对方链接怪兽处于连接状态)
- 默认使用环境常数0.65（现代环境中约65%的对局对方场上有连接状态的链接怪兽）
- 若环境数据可用→使用真实统计数据替代默认值

### 3.4.2 资源转换效率模型（P36新增·GAP修复）

对于"付出 X → 获得 Y"型的效果链（如废铁金刚：通召权 + 手卡 + 本家破坏效果 → 回收墓地1只废铁怪兽），框架应补充一个**资源转换效率**的度量，量化"投入产出比"。

**检测条件**：
```
1. C 有设计性自毁（满足 §3.4.1 条件）
2. C 有墓地触发效果（通过因果链与自毁关联）
3. 墓地触发效果的触发需要外部资源的额外投入（如废铁金刚效果②需要另一张废铁卡发动破坏效果）
```

**资源转换效率计算**：
```
resource_conversion_bonus = 0.0
if 满足上述检测条件:
    # 投入端 (input)
    input_cost = 0
    input_cost += 1.0  # 1张手卡（废铁金刚）
    input_cost += 1.5  # 1次通常召唤权
    # 额外投入：需要另一张废铁卡的效果破坏
    external_requirement = 检测效果②是否有关联 TriggerConstraint（如 DESTROYED_BY_ARCHETYPE_EFFECT）
    if external_requirement:
        input_cost += 0.8  # 需要额外1张本家卡作为"破坏的施动者"
    
    # 产出端 (output)
    output_value = 墓地触发效果中各原子的 raw_value 之和
    # 例：废铁金刚效果②：RECOVER_TO_HAND(2.2) × quality(0.9) ≈ 1.98
    
    # 净转换效率
    net_efficiency = output_value / max(input_cost, 0.5)  # 防止除以零
    # 净效率 > 1.0 → 资源转换是正收益的（"赚资源"）
    # 净效率 < 1.0 → 资源转换是亏本的（但可能作为 extend 工具仍然有用）
    
    # 转换 bonus
    if net_efficiency >= 2.0:
        resource_conversion_bonus = 1.5  # 高效转换 → 显著加分
    elif net_efficiency >= 1.2:
        resource_conversion_bonus = 0.8  # 正收益转换
    elif net_efficiency >= 0.8:
        resource_conversion_bonus = 0.3  # 持平转换
    else:
        resource_conversion_bonus = 0.0  # 亏本转换，不加分（由设计成本扣除体现）
```

**与因果链 bonus 的区别**：
- `self_enabling_chain_bonus`：奖励"效果间的逻辑链条设计精密性"（设计维度）
- `resource_conversion_bonus`：奖励"投入产出是正收益的"（效率维度）
- 两者独立计算，可叠加：废铁金刚可同时获得因果链 bonus（+0.50）和转换 bonus（net_efficiency ≈ 1.98/3.3≈0.6 → +0.0，亏本转换无 bonus）

**注意**：资源转换模型默认假设 D 中有足够的本家卡来满足外部要求（如 DESTROYED_BY_ARCHETYPE_EFFECT 需要的本家破坏源）。若 D 中无此类卡，external_requirement 的 cost 调整为 +3.0（完全不可用，转换效率 = 0），转换 bonus = 0。

#### 变量说明

| 变量 | 含义 | 详见 |
|------|------|------|
| `atom.value` | 原子效果基准分 | §3.2 |
| `quality_multiplier` | 目标范围乘数（OR取max, AND取 min×0.85ⁿ⁻¹） | §3.3 |
| `source_location_multiplier` | 来源位置乘数（复合来源取概率加权和） | 下方乘数表 |
| `speed_multiplier` | Spell Speed 乘数（1→1.0, 2→1.3, 3→1.5, 手坑→1.4） | §3.3 |
| `timing_window_multiplier` | 时机窗口乘数（主要阶段→1.0, 战阶→0.4, 伤害步骤→0.2） | §3.3 |
| `timing_word_multiplier` | WHEN→0.85, IF→1.0, AT_THE_MOMENT_OF→1.0（"之际"效果不会错过时点，在事件发生时必然可发动，窗口窄度已由 timing_window_multiplier 单独建模，不重复惩罚）（不适用于遗言和CONDITIONAL/PASSIVE类型） | §3.3 |
| `frequency_multiplier` | NO_RESTRICTION→2.0, HARD_OPT→1.0, ONE_TIME_USE→1.0 | §3.5 |
| `protection_score` | 参数化抗性分 ×0.1（base × source_filter × duration × scope） | §3.2.1 H |
| `floating_score` | 遗言分 ×0.1（产出价值 × 被动折扣0.75~0.85 × 触发概率 × 时机 × 循环溢价） | §3.2.1 I |
| `atk_def_score` | (ATK-1500)/3000×2.0 + (DEF-1000)/3000×0.5，上限3.0。注：现代游戏环境中主流下级怪兽的ATK分布中位数接近1800~2000，但公式以1500为基准维持保守估计以兼容所有环境。DEF贡献权重0.5在链接怪兽（无DEF）占比高的现环境中偏高，但为保留守备力维度的判断价值故维持不变 | - |
| `pendulum_scale_score` | (scale/13)×2.0 + 一致性bonus + 极端性bonus，上限3.0 | §3.4 |
| `tuner_score` | 0.8 + 0.2×(D中配合非调整数/max(怪兽总数,1))×5，上限2.0 | - |
| `symmetry_multiplier` | 效果同时影响双方（"双方..."）→ ×0.80，仅影响对方/自己 → ×1.0（默认）。对称性惩罚反映封锁/负面效果对自己也产生限制的额外成本 | §3.2.1 G1 |
| `lock_score` | LOCK 原子分：Σ(lock_atom.value × scope_modifier × duration_modifier × frequency_multiplier × timing_window_multiplier* × 0.6)。*timing_window_multiplier 默认=1.0，若 triggered_passive=True 则取触发源窗口乘数（P26新增·I1修复）。涵盖 LOCK_*（全局封锁）和 ATTACK_LOCK_TARGET（单点攻击封锁·P26新增）。PASSIVE 类型的封锁效果使用 lock_score 而非主求和路径 | §3.2.1 G1·G2 |
| `destroy_substitute_score` | 代破原子分：Σ(dest_sub_atom.value × source_location_multiplier_destroy_sub × max_uses_ratio × frequency_multiplier × 0.15)。**P25增强**：新增 source_location_multiplier_destroy_sub（手卡×1.30，墓地×0.90，场上×1.0，复合来源概率加权）。PASSIVE 类型的代破效果不适用 speed/timing | §3.2.1 S |
| `level_change_score` | 等级变化效果分 ×0.1 | §3.2.1 K1 |
| `battle_position_score` | 表示形式变更效果分 ×0.1 | §3.2.1 K2 |
| `attribute_change_score` | 属性赋予/变更效果分 ×0.1 | §3.2.1 K3 |
| `race_change_score` | 种族赋予/变更效果分 ×0.1 | §3.2.1 K4 |
| `sequential_dependency_discount` | "那之后"后段原子 ×0.85（前段失败后段不发），默认1.0 | §2.6 5c |
| `self_enabling_chain_bonus` | 隐式自设置链条 bonus：cost 创造另一效果的触发前提时 +0.3/edge（P23·P5） | §3.4 ICP 聚合 |
| `cost_reuse_bonus` | 费用复用效率 bonus：同一 cost 服务于多个效果时每额外服务一个 +0.3（P23·G7） | §3.4 ICP 聚合 |
| `shared_resource_conflict_penalty` | 共享资源池竞争折扣（P30·ISSUE-1）：多效果消耗同一有限资源池时，互斥导致独立加和高估，扣除 max(最优效果) 之外其余效果的 65% | §3.4 ICP 聚合 |
| `equipment_synergy_bonus` | 装备-免疫负向转化联动 bonus（P29·缺口3补充）：负面装备转为纯增益的不对称价值 | §3.4 ICP 聚合 |

> **SS_SELF_* 系列例外**：SS_SELF_FROM_HAND / SS_SELF_FROM_GY / SS_SELF_FROM_HAND_GY / SS_SELF_FROM_BANISH / SS_SELF_FROM_PENDULUM_ZONE 的基准 value 已内嵌来源信息，source_location_multiplier 强制为 1.0。
>
> **临时保护说明**：duration=THIS_TURN 的保护 ×0.35 后 contribution 自然远低于 PERMANENT 保护，不会出现"临时保护比永久保护分高"的倒挂。

**来源位置乘数表**（source_location_multiplier）：

通用乘数（默认，适用于 SEARCH / RECOVER / REMOVAL / NEGATION / FLOATING 输出 / PROTECTION 等大多数原子类型）：

| 来源位置 | 乘数 | 说明 |
|---------|------|------|
| HAND | 0.8 | 从手卡消耗资源 |
| GY | 1.5 | 从墓地利用已消耗资源 |
| BANISH | 1.8 | 从除外区回收。**P25增强**：从除外区获取资源比从墓地回收价值更高（1.8 > 1.5），因为除外区是比墓地更"远"的资源区，卡被除外后通常更难回收。参见 §3.2.1 S 中代破的 source_location 乘数表 |
| DECK | 1.6 | 从卡组直接获取，压缩卡组 |
| FIELD | 1.0 | 从场上转移 |
| EXTRA_DECK | 1.4 | 从额外卡组获取 |
| OPPONENT_FIELD | 1.8 | 从对方场上掠夺 |
| PENDULUM_ZONE | 1.2 | 从灵摆区发动/特召。前提是此卡已被放置到灵摆区（消耗一次灵摆放置机会），但出场后的怪兽不占通召权。价值介于 FIELD(1.0) 和 HAND(0.8) 之间 |
| NONE | 1.0 | 无来源概念（如生成衍生物） |

**MILL 专用乘数表**（堆墓的价值模型不同于检索，从卡组堆墓的价值应低于从卡组检索）：

| 来源位置 | 乘数 | 说明 |
|---------|------|------|
| HAND | 0.6 | 从手卡堆墓（通常是cost） |
| DECK | 1.2 | 从卡组堆墓：压缩卡组但不如检索直接可用，乘数低于通用 DECK(1.6) |
| FIELD | 1.0 | 从场上送墓 |
| OPPONENT_FIELD | 1.5 | 从对方场上堆墓 |
| GY | 1.0 | 从墓地到墓地即为NOP |
| BANISH | 1.3 | 从除外区堆墓 |

**SPECIAL_SUMMON 专用乘数表**（SS_SELF_* 系列基准 value 已内嵌来源信息，source_location_multiplier 强制为 1.0，以下仅适用于 SS_OTHER）：

| 来源位置 | 乘数 | 说明 |
|---------|------|------|
| DECK | 1.8 | 从卡组直接拉怪（最高价值）|
| GY | 1.6 | 从墓地苏生 |
| BANISH | 1.5 | 从除外区回收上场 |
| HAND | 1.0 | 从手卡特召（消耗手卡资源）|
| EXTRA_DECK | 1.6 | 从额外卡组拉（绕过正规召唤）|
| EXTRA_DECK_FORMAL | 1.2 | 从额外卡组正规召唤（融合/同调/超量/链接召唤），不绕过手续 → 1.6 × 0.75。仅适用于 FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON 原子类型 |
| OPPONENT_FIELD | 1.8 | 从对方场上拉 |
| PENDULUM_ZONE | 1.2 | 从灵摆区特召（已在灵摆区，主动跳到怪兽区） |
| NONE | 1.0 | 生成衍生物 |

**原子类型判定 source_location_multiplier 选用表**：
| 原子类型 | 使用乘数表 | 说明 |
|---------|-----------|------|
| DRAW | 通用 | |
| SEARCH | 通用 | |
| MILL | MILL专用 | 堆墓价值模型独立 |
| RECOVER | 通用 | |
| SPECIAL_SUMMON (SS_SELF_*) | N/A（强制1.0） | value已内嵌来源 |
| SPECIAL_SUMMON (SS_OTHER) | SS专用 | |
| FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON | SS专用（使用 EXTRA_DECK_FORMAL 乘数） | 正规召唤不绕过手续 |
| REMOVAL | 通用 | |
| NEGATION | 通用 | |
| PROTECTION | NONE(1.0) | 抗性无来源概念 |
| 费用（COST_*） | N/A | 费用直接使用 §3.2.2 的固定扣分值，不使用 source_location_multiplier |

复合来源计算示例（使用概率加权和，替代旧版 max 取法）：
- source_locations = {HAND, GY}（通用表）→ 加权和 = P(来源=HAND)×0.8 + P(来源=GY)×1.5。无 D 数据时默认等权：0.5×0.8 + 0.5×1.5 = 1.15（旧版 max=1.5 高估了复合来源的便利性）
- source_locations = {DECK, GY}（通用表）→ 加权和 = P(DECK)×1.6 + P(GY)×1.5。无 D 数据默认等权：0.5×1.6 + 0.5×1.5 = 1.55
- 若 D 可用，则使用实际概率：P(来源=GY) = D 中能从墓地利用该卡的卡数 / D 总数，P(来源=DECK) = 1 - P(GY)（简化模型）
- 复合来源的加权和公式：`Σ( P(source_i) × value(source_i) )`，其中 P(source_i) 默认为 1/n（等权），有 D 数据时动态计算
- **SEARCH 复合来源特殊处理**：若 SEARCH 的 source_locations 含 {DECK, GY}，两个位置的语义不同——DECK 检索是新资源获取，GY 检索本质是 RECOVER（资源回收）。加权和后额外 × 0.85（折中系数，反映"能检索但非纯粹的检索"语义）
- 此加权规则替代旧版 §3.1 中的 `source_location_multiplier = max(map(...))` 规则

魔法/陷阱卡：ATK/DEF 视为 0，不贡献 ATK_DEF 分。

### 3.4.3 跨效果约束传播层（Cross-Effect Constraint Propagation·P51新增·ARCH-3）

**设计背景**：框架的ICP聚合（§3.4）按Effect独立计算——每个Effect有独立的timing_window、frequency、quality乘数，不与其他Effect交互。但现实中的卡牌设计经常让效果间产生条件耦合：一个Effect的限制性产出（如"不能攻击"）直接封锁另一个Effect的触发前提（如"攻击宣言时"）。这种"负面约束传播"在独立计分中被完全忽视，导致整体卡片价值被错误地按各效果独立求和评估。

**核心机制**：cross_effect_constraint_propagation在ICP聚合之后、clamp之前，扫描Card的所有Effect，检测是否存在"Effect[i]的原子产出→限制Effect[j]的触发条件"的因果链。若存在，Effect[j]的timing_window_multiplier乘以约束满足折扣（constraint_satisfaction_discount），反映"必须先解除约束才能触发"的现实。

**三类约束传播模式检测**：

```python
def detect_cross_effect_constraints(C):
    """
    扫描Card的所有Effect，建立约束传播有向图(G=(V,E))。
    节点V = {Effect[i] for i in range(len(C.effects))}
    有向边E = {(i,j) | Effect[i]的产出约束Effect[j]的触发条件}
    """
    constraints = []
    
    for i, eff_i in enumerate(C.effects):
        for j, eff_j in enumerate(C.effects):
            if i == j:
                continue
            
            # === 模式1：攻击限制→攻击宣言触发失效 ===
            # Effect[i]含"不能攻击"限制（SELF_BEHAVIOR_RESTRICTION/SELF_CANNOT_ATTACK
            # 或RIDER_CANNOT_ATTACK或NEGATIVE_AURA限制自身攻击）
            # → Effect[j]的trigger_condition=ON_ATTACK_DECLARED
            if has_attack_restriction(eff_i) and eff_j.trigger_condition == ON_ATTACK_DECLARED:
                # 检测：限制是否仅针对C自身
                restriction_scope = get_restriction_scope(eff_i)
                if restriction_scope == SELF_ONLY or restriction_scope == SELF_CONDITIONAL:
                    # C自身被限制攻击→无法触发ON_ATTACK_DECLARED
                    constraints.append(CrossEffectConstraint(
                        source=i, target=j,
                        constraint_type=ATTACK_BLOCKED,
                        satisfaction_discount=calc_attack_constraint_discount(eff_i, C)
                    ))
            
            # === 模式2：条件性自身行为限制→效果发动失效 ===
            # Effect[i]含SELF_BEHAVIOR_RESTRICTION（如"不能发动效果"子类型）
            # → Effect[j]的trigger_condition∈{IGNITION, CONDITIONAL_IGNITION_*, ON_*}
            if has_activation_restriction(eff_i):
                restricted_triggers = [ON_SUMMON, ON_SPECIAL_SUMMON, IGNITION, 
                    CONDITIONAL_IGNITION_FROM_HAND, CONDITIONAL_IGNITION_FROM_GY]
                if eff_j.trigger_condition in restricted_triggers:
                    constraints.append(CrossEffectConstraint(
                        source=i, target=j,
                        constraint_type=ACTIVATION_BLOCKED,
                        satisfaction_discount=0.0 if is_self_activation(eff_j) else 0.3
                    ))
            
            # === 模式3：召唤限制→召唤触发失效 ===
            # Effect[i]含"不能特殊召唤"限制（SS_RESTRICTION前导、LOCK_SELF_SS等）
            # → Effect[j]的trigger_condition∈{ON_SUMMON, ON_SPECIAL_SUMMON, ON_NORMAL_SUMMON}
            if has_summon_restriction(eff_i):
                restricted_triggers = [ON_SUMMON, ON_SPECIAL_SUMMON, ON_NORMAL_SUMMON, ON_FLIP_SUMMON]
                if eff_j.trigger_condition in restricted_triggers:
                    constraints.append(CrossEffectConstraint(
                        source=i, target=j,
                        constraint_type=SUMMON_BLOCKED,
                        satisfaction_discount=0.0  # 被限制的召唤方式完全无法执行
                    ))
    
    return constraints


def calc_attack_constraint_discount(eff_i, C):
    """
    计算"不能攻击"约束对攻击宣言触发的折扣。
    折扣反映"需要有其他方式解除此限制或满足条件"的概率。
    """
    # 检测限制的类型
    if eff_i.trigger_condition == PASSIVE_CONDITIONAL_SELF_RESTRICTION:
        # 条件性限制：条件满足时解除
        # 折扣 = P(条件满足|玩家可主动满足)
        condition_text = eff_i.condition_text
        
        # 提取条件："自己场上没有其他的「XX」卡存在的场合"
        # → 玩家可通过召唤其他XX卡来满足条件
        archetype_needed = extract_archetype_from_condition(condition_text)
        if archetype_needed:
            # 条件为"有其他XX卡在场"→ D中XX卡的密度影响满足概率
            p_condition_met = estimate_field_archetype_density(D, archetype_needed)
            return p_condition_met  # 范围: 0.4~0.85
        else:
            # 通用条件（如"自己场上有其他怪兽存在"→较容易满足）
            return 0.75
    
    elif has_negative_aura(eff_i):
        # NEGATIVE_AURA限制自身攻击→可通过让C离场解除
        # 折扣 = P(C可被主动离场 | 有自毁/代破/解放机制)
        if C.conditional_self_destruct is not None:
            return 0.80  # 可通过让条件不满足来让C自毁→解除限制
        else:
            return 0.35  # 需外部手段让C离场→较难主动解除
    
    else:
        # RIDER_CANNOT_ATTACK等骑手限制
        return 0.50  # 中等折扣


def apply_cross_effect_constraints(C, effect_icp_contributions):
    """
    将跨效果约束传播应用到各Effect的ICP贡献中。
    effect_icp_contributions: dict[effect_id -> raw_icp_value]
    返回调整后的dict。
    """
    constraints = detect_cross_effect_constraints(C)
    adjusted = effect_icp_contributions.copy()
    
    for constraint in constraints:
        target_id = constraint.target
        discount = constraint.satisfaction_discount
        
        # 被约束的Effect的timing_window乘以折扣
        # （本质是该Effect要触发必须先让条件满足）
        adjusted[target_id] *= discount
        
        # 记录约束传播edge用于SYN分析（§5.6）
        C.cross_effect_constraints.append(constraint)
    
    return adjusted
```

**槌子巨象示例应用**：
```
效果②: PASSIVE_CONDITIONAL_SELF_RESTRICTION（没有其他EM卡→不能攻击）
效果③: ON_ATTACK_DECLARED（攻击宣言→全体魔陷弹回）

→ cross_effect_constraint检测到模式1：效果②的"不能攻击"→封锁效果③的ON_ATTACK_DECLARED触发
→ constraint_satisfaction_discount = P(D中有其他EM卡同时在场) = ~0.65（娱乐伙伴字段密度中高）
→ 效果③的ICP贡献 × 0.65（而非原始1.0）

→ 这精确反映了"必须先铺开其他娱乐伙伴卡才能让此卡攻击并触发效果③"的设计要求
```

**跨效果约束传播与现有机制的关系**：
- 与self_enabling_chain_bonus（§3.4·P23）互补——前者建模"正面因果链"（A助力B），本层建模"负面约束链"（A封锁B）
- 与conditional_negative_removability（§3.4.1·P50-FIX-5）正交——前者奖励"可通过自毁解除光环"的设计弹性，本层惩罚"约束无条件封锁其他效果"的刚性
- 与shared_resource_conflict_penalty（§3.4·P30）类比——两者都是"效果间互斥"的建模，但前者是资源竞争维度，本层是触发条件维度

**约束传播的SYN维度影响（见§5.6 synergy_asymmetry）**：
- 当C有跨效果约束时，C在SYN中标记为"被动依赖型"（passive_dependent）——它需要字段队友在场才能发挥完整功能
- 约束传播检测到的archetype_needed（如"娱乐伙伴"）在trait_synergy中转化为字段依赖性标记

**P54新增·FIX-5·shared_opt_aggregation（共享OPT的ICP聚合模式）**：

在跨效果约束传播层中，HARD_OPT_PER_EFFECT_VARIANT3（共享OPT）是另一种"效果间互斥"约束——多个效果竞争同一个每回合使用限额。

```python
def detect_shared_opt_in_cross_effect_layer(C):
    """
    在跨效果约束传播层中检测共享OPT，并设置ICP聚合模式。

    共享OPT（HARD_OPT_PER_EFFECT_VARIANT3）的特征：
    - 多个编号效果（①②等）共享同一个"每回合1次"的配额
    - 文本模板："这个卡名的①②的效果1回合只能有1次使用其中任意1个"
    - 与CHOOSE_ONE（同一效果内的●子项选择）不同——
      共享OPT的各效果有独立的trigger_condition/scope/原子
    """
    for card in D:
        if card.frequency_restriction == 'HARD_OPT_PER_EFFECT_VARIANT3':
            # 标记为shared_opt模式
            card.shared_opt_detected = True

            # 提取受影响的效果编号
            affected_numbers = extract_affected_numbers_from_freq_text(card)
            # 如"①②" → [1, 2]

            # 设置聚合模式：max而非sum
            card.icp_aggregation_mode = 'SHARED_OPT_MAX'
            card.shared_opt_group = affected_numbers

            # 标记：这些效果在ICP聚合中不能求和
            for eff_num in affected_numbers:
                if eff_num <= len(card.effects):
                    card.effects[eff_num-1].aggregation_mode = 'MAX_IN_GROUP'
```

**在ICP聚合公式中的处理**（§3.4）：

```
# 正常模式（默认）：
ICP = Σ(effect_i.ICP) for all effect_i in C.effects

# 共享OPT模式：
shared_group_icp = max(effect_i.ICP for effect_i in shared_opt_group) + flexibility_bonus(+0.5)
other_effects_icp = Σ(effect_j.ICP for effect_j not in shared_opt_group)
ICP = shared_group_icp + other_effects_icp
```

---

### 3.4.4 通常怪兽 ICP 替代计算路径（P37新增·通常怪兽覆盖修复）

当 `monster_type == NORMAL` 且 `effects == []`（或所有 effects 的 atoms 均为空）时，框架启用替代的 ICP 计算路径。此路径不依赖效果文本提取，而是从卡片数据库字段（ATK/DEF/Level/Race/Attribute）通过统计基线模型机械计算。

**触发判定**：
```
if C.monster_type == NORMAL and (C.effects == [] or all(atoms == [] for effect in C.effects if effect.atoms is not None)):
    ICP = NORMAL_MONSTER_ICP_PATH(C)
    # 不执行正常的原子效果提取和 ICP 聚合
```

**替代 ICP 公式（P39重构·P39-5修复·level_tribute_penalty迁移至EFF）**：
```
NORMAL_MONSTER_ICP = clamp(
    dynamic_body_baseline(C)                              # 动态身板基线（替代旧硬编码5）
    + BATTLE_STAT_VALUE_contribution                      # 纯身板价值（见 §3.2.1 X）
    , 0, 10
)
```

> **P39-5重构说明**：`level_tribute_penalty` 从ICP公式中移除。原因是祭品成本在ICP中形成"出场代价压低自身价值"的语义，同时在EFF（§7）的 `tribute_cost_for_normal_summon` 中又作为分母加重"你花了很多资源才出场"的代价——同一个"需要祭品"的事实被双重计数。P39-5修复后：
> - **ICP 仅衡量"卡本身的价值"**：一张ATK 3000 / Lv8的通常怪兽在场上就是个强力打手，无论出场花了多少资源。祭品成本不应压低"在场价值"评估。
> - **EFF 集中衡量"使用成本"**：`tribute_cost_for_normal_summon` 已在EFF分母中体现"花资源出场值不值"，无需在ICP中重复扣分。
> - 此修复也消除了高ATK通常怪兽被系统性低估的问题——如4000/4000 Lv8通常怪兽旧ICP≈8.48（被level_tribute_penalty -2.0压低），新ICP≈10.0（clamped），真正反映其作为顶级打手的战场价值。

> **P38重构说明**：
> - **I1修复**：基线从硬编码 `5` 改为 `dynamic_body_baseline(C)`——旧基线使任何通常怪兽（含0/0/Lv1）至少得5.3分，在0~5分段完全失去区分度。新基线按等级分档，低等级通常怪兽的"身体存在价值"由BATTLE_STAT_VALUE差异化捕获，而非统一常量
> - **I3/G6修复**：`archetype_belonging_bonus` 和 `trait_icp_bonus` 从ICP移至 SYN 维度的 `trait_synergy` 中（§5.6）——"字段归属可被检索"属于可出性/协同范畴，非单卡自身强度。"种族/属性/等级稀有性"的价值体现在"作为不可替代素材"的协同场景中，同样属于 SYN 而非 ICP
> - **I2/I4修复**：`zero_self_restriction_bonus` 从ICP中移除——"无效果不会被无效"在DB中建模为 `not_applicable` 标记（不扣分但也不额外加分），在对局相性中建模为 MAT 环境修正因子（§6.4新增 `zero_self_restriction_env_factor`）

**各分量说明**：

**dynamic_body_baseline(C)（动态身板基线·P38新增·I1修复）**：
反映"卡在场上作为一个怪兽身体"的基础存在价值。此价值随等级变化——低等级怪兽出场容易但身体价值低（由BATTLE_STAT_VALUE捕获），高等级怪兽出场成本高但身体价值也高。动态基线避免旧硬编码5对所有等级一视同仁的问题：
```
# 可根据 cards.cdb 统计同等级通常怪兽的 ATK 中位数做更精细校准
| 等级 | body_baseline | 说明 |
|------|--------------|------|
| Level 1~4 | 2.5 | 无祭品出场，身体价值完全由BATTLE_STAT_VALUE差异化（ATK 300白骨 vs ATK 2000基因狼人差异由BATTLE_STAT_VALUE捕获） |
| Level 5~6 | 1.5 | 需1祭品，身体存在本身的价值折扣（出场成本使"作为身体"的净价值下降） |
| Level 7~8 | 1.0 | 需2祭品，出场成本极高，身体价值进一步压缩 |
| Level 9+ | 0.5 | 极高等级，出场成本使其身体基线价值极低 |
```
此基线是"身体在场"的规则性价值（可攻击/守备/作为素材/被效果指定为对象等），区别于BATTLE_STAT_VALUE中量化的"身体在战斗中的数值价值"。

**BATTLE_STAT_VALUE_contribution**：
从 §3.2.1 X 中定义的 BATTLE_STAT_VALUE 原子计算纯身板价值（见上方 ICP 公式中的 `battle_stat_score`）：
```
BATTLE_STAT_VALUE_contribution = BATTLE_STAT_VALUE_base × quality_multiplier × 1.0 × 1.0 × 1.35
                                 ≈ (ATK_norm + DEF_norm + LEVEL_norm) × quality × 1.35
```

**level_tribute_penalty（已迁移至EFF·P39-5）**：
> **P39-5**：`level_tribute_penalty` 已从ICP公式中移除，统一归入EFF的 `tribute_cost_for_normal_summon`（§7）。ICP不应扣减"使用成本"——卡本身的价值与其出场代价是两个正交维度。保留此段作为历史参考：
```
# 以下公式已不再用于ICP计算，仅供参考：
if C.level >= 7: level_tribute_penalty = 2.0
elif C.level >= 5: level_tribute_penalty = 1.0
else: level_tribute_penalty = 0.0
```

---

**P40 新·完整示例（「逆转之女神」·ATK 1800 / DEF 2000 / Lv6 / 光·战士族 / 无字段）**：

```
# Step 1: BATTLE_STAT_VALUE（P40 ATK细粒度表）
ATK_norm = 0.7    (1600 ≤ ATK=1800 < 2000 · P39-3新档)
DEF_norm = 1.2    (2000 ≤ DEF=2000 < 2500)
LEVEL_norm = 0.5  (Lv6 → Lv5~6档)
BATTLE_STAT_VALUE_base = 0.7 + 1.2 + 0.5 = 2.4

# Step 2: quality_multiplier（含DEF偏离·I5修复）
atk_dev = (1800-2200)/2200 = -0.182
def_dev = (2000-1900)/1900 = +0.053
composite = 0.65×(-0.182) + 0.35×(+0.053) = -0.099
quality = 1.0 + (-0.099)×0.5 = 0.950

# Step 3: contribution
BATTLE_STAT_VALUE_contribution = 2.4 × 0.950 × 1.35 = 3.08

# Step 4: NORMAL_MONSTER_ICP（P39-5：无level_tribute_penalty）
NORMAL_MONSTER_ICP = clamp(1.5 + 3.08, 0, 10)
                   = clamp(4.58, 0, 10) = 4.58
# 对比P38公式: clamp(1.5 + 3.21 - 1.0) = 3.71
# P39-5修复消除双重扣分：ICP从3.71→4.58，+0.87的提升来自"祭品成本不再压低自身价值"
# EPS补偿：EFF中tribute_cost_for_normal_summon仍=1.0，性价比维度独立反映使用成本
```

**P39 新·完整示例（「火山鼠」·ATK 500 / DEF 500 / Lv1 / FIRE·Pyro / 火山字段）**：

```
# Step 1: BATTLE_STAT_VALUE（P38细粒度表）
ATK_norm = 0.12   (500 ≤ ATK=500 < 1000 · P38 G1新档)
DEF_norm = 0.05   (500 ≤ DEF=500 < 1000 · P38 G1新档)
LEVEL_norm = 0.5  (Lv1 · P38 G2拆分)
BATTLE_STAT_VALUE_base = 0.12 + 0.05 + 0.5 = 0.67

# Step 2: quality_multiplier（含DEF偏离·I5修复）
atk_dev = (500-300)/300 = +0.667  (Lv1期望ATK=300)
def_dev = (500-300)/300 = +0.667  (Lv1期望DEF=300)
composite = 0.65×0.667 + 0.35×0.667 = 0.667
quality = 1.0 + 0.667×0.5 = 1.333

# Step 3: contribution
BATTLE_STAT_VALUE_contribution = 0.67 × 1.333 × 1.35 = 1.205

# Step 4: NORMAL_MONSTER_ICP（P39-5：无level_tribute_penalty·Lv1本身=0）
NORMAL_MONSTER_ICP = clamp(2.5 + 1.205, 0, 10)
                   = clamp(3.71, 0, 10) = 3.71
# 对比P38公式: clamp(2.5 + 1.205 - 0.0) = 3.71（Lv1无祭品成本，P39-5对此卡无影响）
```

**与效果怪兽 ICP 的关系**：
- 对于效果怪兽：ICP 同时包含 BATTLE_STAT_VALUE（身板）和正常原子效果分
- BATTLE_STAT_VALUE 在所有怪兽（含效果怪兽）中均计算，是 ICP 的一个常驻子项
- 效果怪兽的 ICP 通常高于通常怪兽（因为有效果加分），但高 ATK 通常怪兽也可在特定场景下与部分低价值效果怪兽竞争

### 3.4.5 成本二维修正模型（Cost 2D Model·P52新增·ARCH-1）

> **设计目的**：旧版成本模型仅使用一维标量`cost_atom.value = base_penalty × quantity`，不考虑成本的两个关键维度——(1) **可实现性**(availability_factor)：该成本载体在场上的可得概率；(2) **协同潜力**(synergy_rebate)：该成本动作可触发D中其他卡的正面效果（通过cost TI桥接§5.2）。二维模型将成本从纯"减法"扩展为"条件性减法+潜在协同回补"。

**cost_effective公式**：

```python
def calculate_cost_effective(cost_atom, C, D):
    """
    二维成本计算——替代旧版 cost_atom.value = base_penalty × quantity。
    cost_effective = base_penalty × (1 + condition_rarity_penalty) × (1 - synergy_rebate)
    
    三个因子：
    1. base_penalty：§3.2.2成本表中的基准扣分（如COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY=-2.0）
    2. condition_rarity_penalty：成本目标的scope约束产生的可选池缩小惩罚
    3. synergy_rebate：成本→TI协同的"回血"比例（∈[0, 0.40]）
    """
    base = abs(cost_atom.base_value)  # 取绝对值
    
    # === 因子1：condition_rarity_penalty ===
    # 从scope_constraints计算可选池缩小比例
    rarity_penalty = 0.0
    if cost_atom.scope_constraints and len(cost_atom.scope_constraints) > 0:
        # 每个scope条件独立缩小可选池
        # 计算乘积：(1/P(条件1满足)-1) + (1/P(条件2满足)-1) + ...
        total_narrowing = 1.0
        for scope in cost_atom.scope_constraints:
            scope_prob = estimate_scope_field_probability(scope)  # 该条件在随机场面上满足的概率
            total_narrowing *= (1.0 / max(0.05, scope_prob))
        rarity_penalty = total_narrowing - 1.0
        # 例：表侧(1/0.6≈1.67) × 永续魔陷(1/0.4≈2.5) × 自己场上(1/0.9≈1.11)=4.63→rarity_penalty=3.63
        # 由于"自己场上"和"表侧"高度相关→实际取1.67×1.5≈2.5→rarity_penalty=1.5→effective×2.5
    
    # === 因子2：synergy_rebate ===
    # 从cost TI桥接（§5.2）计算该成本触发D中其他卡的协同价值
    synergy_rebate = 0.0
    if D is not None:
        cost_ti_score = calculate_cost_ti_score_for_single_cost(cost_atom, C, D)
        # 将cost TI价值转换为回补比例（上限0.40）
        synergy_rebate = min(0.40, cost_ti_score / max(1.0, base))
        # 板块轰击者：若D中有2张真龙遗言卡（总触发价值约1.5），
        # synergy_rebate = min(0.40, 1.5/2.0) = 0.40（上限）
    
    # === 最终有效成本 ===
    cost_effective = base * (1.0 + rarity_penalty) * (1.0 - synergy_rebate)
    
    # 板块轰击者：base=2.0, rarity_penalty≈1.5, synergy_rebate≈0.40
    # cost_effective = 2.0 × 2.5 × 0.60 = 3.0（比简单的-2.0重50%）
    # 但若无协同（synergy_rebate=0）→ cost_effective=2.0×2.5=5.0（重150%——没有协同回补的scope窄成本极重）
    
    return -cost_effective  # 返回负值（扣分）
```

**与旧版一维成本的对比**：

| 维度 | 旧版一维模型 | 新版二维模型（P52） |
|------|-----------|-----------------|
| cost价值 | `base_penalty × quantity` | `base × (1+rarity_penalty) × (1-synergy_rebate)` |
| scope约束影响 | 仅通过field_filter_multiplier简单修正（×1.08~×1.16） | 通过scope概率乘积精确建模condition_rarity_penalty |
| cost→TI协同 | 通过cost_synergy_bonus在SYN中独立加分（双重计数风险） | synergy_rebate直接在cost中回补，SYN中不再重复计数 |
| 旧卡text兼容 | cost未被提取→整个cost维度缺失 | LegacyFallbackParser确保cost被提取→进入二维模型 |
| availability_factor | 无 | 隐含在condition_rarity_penalty和EFF的conditional_cost_penalty中 |

**CostAtom数据结构扩展（P52-FIX-10联动）**：
```python
CostAtom {
    type: CostType              # 成本类型枚举（已有）
    value: float                # 原始扣分值（已有，保持向后兼容）
    quantity: int               # 数量（已有）
    # === P52新增字段 ===
    scope_constraints: List[ScopeCondition] | None  # P52-FIX-3/10：成本目标scope
    availability_factor: float | None               # 成本可得性因子（∈[0,1]，从scope_constraints计算）
    # === P56新增字段（FIX-1） ===
    deckbuilding_availability: float                 # P56-FIX-1：DECKBUILDING阶段的可得性（∈{0.0, 0.33, 0.67, 1.0}，取决于D中是否投入指名卡及数量）
    gameplay_availability: float                     # P56-FIX-1：GAMEPLAY阶段的可得性（∈[0,1]，位置/状态条件）
    # availability_factor = deckbuilding_availability × gameplay_availability（两者乘法关系）
    # deckbuilding_availability的取值：(a) 0.0=D中无cost所需的指名卡→cost永远不可用→两个效果完全不可发动（如马格努姆D中无"融合"）；(b) 0.33=D中1张→低密度高波动；(c) 0.67=D中2张→中等密度；(d) 1.0=D中3张→满投入保证可用。若cost scope不是EXACT_NAME类型（泛指型cost如"丢弃1张手卡"）→deckbuilding_availability=1.0（不依赖指名卡）
    # 分层解决I3（成本可用性的deckbuilding vs gameplay维度混淆）——在deckbuilding数据不可得时使用保守默认值0.67（假设"通常会投入指名卡"），在deckbuilding数据可得时使用精确值
    synergy_rebate: float                           # 成本→TI协同回补比例（∈[0,0.40]，从cost TI桥接计算）
    triggers_ti_events: List[CostEvent] | None      # P52-ARCH-2：成本事件列表
    cost_effective: float | None                    # 二维修正后的有效成本值（缓存）
}

default_availability_factors = {
    # 无条件成本→总是可支付
    COST_DISCARD: 1.0,           # 手上有卡就可行
    COST_LP: 1.0,                # LP总是可支付（除非LP<成本）
    COST_DETACH_XYZ_MATERIAL: 0.90,  # 超量素材通常在出场时即存在
    # 有条件成本→取决于场上/手卡状态
    COST_TRIBUTE: 'from_scope',  # 取决于scope（场上需有符合条件的怪兽）
    COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY: 'from_scope',  # P52-FIX-1
    COST_DESTROY_OWN: 'from_scope',
    COST_BANISH_SELF_FROM_FIELD: 1.0,  # 自身总是在场上（出场后）
    COST_SEND_SELF_TO_GY: 1.0,        # 自身总是在场上
}
```

### 3.4.5 阈值收敛成本模型（Threshold-Convergent Cost Model·P53新增·ARCH-6）

> **设计目的**：万物创世龙暴露了成本体系的根本结构性缺口——现有所有COST类型使用`base_value × quantity`的一维乘法模型，quantity要么从文本提取固定数字（如"把1只怪兽解放"），要么通过简单公式推算（如COST_TRIBUTE_VARIABLE的等级合计）。但"解放怪兽直到ATK+DEF合计≥10000为止"这类阈值型成本不能用"多少只"建模——解放数量是解放对象属性值的函数，而非固定值。此模型将成本体系从"离散算术"扩展为"阈值收敛"。

**threshold_converge_info 结构**：

```
ThresholdConvergeInfo {
    threshold_type: Enum       # ATK_DEF_SUM / ATK_SUM / DEF_SUM / LEVEL_SUM / COUNT_MULTIPLY
    threshold_value: int       # 目标阈值（如10000）
    stat_function: str         # 从消耗对象提取统计值的函数表达式（如"atk + def"）
    stat_pool_source: Enum     # 消耗对象的来源（FIELD / HAND / GY / DECK / HAND_FIELD）
    stat_pool_scope: str       # 消耗对象的可选范围约束（如"自己场上的怪兽"→OWN_FIELD_MONSTER）
}
```

**threshold_type 枚举**：

| 枚举值 | 说明 | 典型卡片 | 提取正则 |
|--------|------|---------|---------|
| ATK_DEF_SUM | ATK+DEF合计≥X | 万物创世龙(10000) | `攻击力合计和守备力合计.*?直到(\d+)以上` |
| ATK_SUM | ATK合计≥X | "攻击力合计直到X以上"类卡 | `攻击力合计.*?直到(\d+)以上` |
| DEF_SUM | DEF合计≥X | "守备力合计直到X以上"类卡 | `守备力合计.*?直到(\d+)以上` |
| LEVEL_SUM | 等级合计≥X | 仪式魔法"直到合计等级X以上" | `直到合计(?:等级|星级)(\d+)以上` |
| COUNT_MULTIPLY | 数量×系数≥X | "墓地的爬虫类族怪兽数量×500" | `(\S+?)数量×?(\d+)` |

**N_expected 估算函数**：

```
# === P53-ARCH-6：阈值收敛的N_expected估算 ===
def estimate_tributes_for_threshold(threshold_info, D):
    """
    估算达到阈值需要消耗多少只怪兽。
    
    核心思想：扫描D中可作为消耗对象的怪兽，计算其stat_function的分布，
    然后按从大到小贪心凑阈值。
    """
    threshold = threshold_info.threshold_value
    stat_func = threshold_info.stat_function  # 如 "atk + def"
    
    # 从D中收集可消耗对象的stat值
    candidates = []
    for card in D:
        if matches_pool_scope(card, threshold_info.stat_pool_scope):
            stat_val = evaluate_stat_function(card, stat_func)
            if stat_val is not None:
                candidates.append(stat_val)
    
    # 若无D信息→使用默认统计值
    if not candidates:
        if stat_func == "atk + def":
            avg_stat = 3000  # 默认下级怪兽ATK+DEF≈3000
        elif stat_func == "atk":
            avg_stat = 1500
        elif stat_func == "def":
            avg_stat = 1200
        elif stat_func == "level":
            avg_stat = 4
        else:
            avg_stat = threshold / 4  # 保守：假设4只能凑满
        return ceil(threshold / max(1, avg_stat))
    
    # 贪心：从大到小凑阈值
    candidates.sort(reverse=True)
    accumulated = 0
    count = 0
    for val in candidates:
        accumulated += val
        count += 1
        if accumulated >= threshold:
            break
    
    # 若所有候选都不够
    if accumulated < threshold:
        count = ceil(threshold / (accumulated / max(1, count)))
    
    return max(1, count)

# 万物创世龙示例：threshold=10000, stat_func="atk+def"
# D中怪兽ATK+DEF：假设[3500, 2800, 2400, 1800, 1600, 1400, ...]
# 贪心：3500+2800+2400+1800=10500≥10000→N_expected=4
# 若无D→默认avg_stat=3000→N_expected=ceil(10000/3000)=4
```

**converge_factor（收敛难度修正）**：

```
# 阈值越高，不仅需要更多怪兽，且每只怪兽的边际贡献越难以"刚好达标"
converge_factor = 1.0 + 0.1 × floor(threshold / 2500)
# threshold=5000 → converge_factor=1.2
# threshold=10000 → converge_factor=1.4
# threshold=15000 → converge_factor=1.6
```

**cost_effective 公式**：

```
# COST_TRIBUTE_THRESHOLD的effective cost计算
N = estimate_tributes_for_threshold(threshold_info, D)
base_cost = -2.0 × N × converge_factor

# availability_factor：消耗对象在场上且满足scope约束的概率
# 对"自己场上怪兽"：availability = 场上怪兽存在概率≈0.85（通常自己回合总有怪兽）
# 对"ATK+DEF合计≥10000"：需场上怪兽满足高数值条件→额外折扣
availability_factor = 0.85 × (min(1.0, N / max(1, D中平均场上怪兽数)))

cost_effective = base_cost × (1 + condition_rarity_penalty) × (1 - synergy_rebate)
# condition_rarity_penalty 反映"需要特定数值条件"的额外难度
# 默认 condition_rarity_penalty = 0.15 + 0.05 × floor(N/2)
# N=4 → penalty=0.25
```

**万物创世龙成本计算**：
```
threshold=10000, N_expected=4, converge_factor=1.4
base_cost = -2.0 × 4 × 1.4 = -11.2
availability_factor = 0.85 × (4/5) = 0.68  # D中平均场上怪兽假设5只
condition_rarity_penalty = 0.15 + 0.05×2 = 0.25
cost_effective = -11.2 × 1.25 × 1.0 = -14.0（基准）
乘以availability_factor: cost_actual = -14.0 × 0.68 = -9.52
此值 -9.52 反映了"需要凑齐10000 ATK+DEF总和的场上怪兽"的巨大门槛——
远重于通常的COST_TRIBUTE(-2.0×1=-2.0)甚至COST_TRIBUTE_VARIABLE(-4.0)
```

**与COST_TRIBUTE_VARIABLE的区别**：

| 维度 | COST_TRIBUTE_VARIABLE（P45） | COST_TRIBUTE_THRESHOLD（P53） |
|------|---------------------------|----------------------------|
| 解放数量 | 由目标等级决定（确定性公式） | 由解放对象属性值累计决定（统计估算） |
| N_expected | ceil(target_level / expected_level) | ceil(threshold / avg_stat) |
| 不确定性 | 低（等级公式固定） | 高（取决于场上怪兽分布） |
| 典型场景 | 仪式召唤素材凑星 | "直到满足条件X为止"型出场条件 |
| 典型卡片 | 仪式怪兽、巳剑之勾玉 | 万物创世龙、究极封印神 艾克佐迪奥斯 |

**在SUMMON_RULE中的应用**：

当SUMMON_RULE的cost部分匹配COST_TRIBUTE_THRESHOLD模式时：
1. cost被提取为CostAtom(type=COST_TRIBUTE_THRESHOLD, threshold_converge_info=...)
2. ICP中：cost_effective参与cost_atom扣分（负贡献）
3. EFF中：cost_actual参与raw_cost总和（分母增大，EFF降低）
4. ISD中：N_expected和availability_factor用于计算summon_rule_cost_feasibility（见§4.1.1 P53-ARCH-9）

### 3.4.6 "成本即价值"型卡片正交建模（Cost-as-Effect Paradigm·P52新增·ARCH-4）

> **设计目的**：板块轰击者代表了框架设计哲学中的根本冲突——原子化分解的"加法假设"（价值=Σeffect产出 - Σcost扣分）在遇到"cost=主要战略产出渠道"的卡片时失效。此类卡的effect产出几乎无价值（LP_DAMAGE 500≈0.18），真正价值通过cost动作触发D中其他卡的连锁反应实现。需要引入正交标记而非重写整个原子分解体系。

**判定条件（三项全部满足→标记cost_as_effect_type）**：

1. **effect产出过低**：C的所有effect原子的ICP贡献总和 < 0.5（effect不是主要价值来源）
2. **cost动作存在**：C至少有一个cost原子（cost_text非空，已通过主解析器或LegacyFallbackParser提取）
3. **cost→TI链条存在**：C的cost动作通过cost TI桥接（§5.2）至少能触发D中≥1个卡的正面效果（即cost产生真实协同产出）

**标记后的行为变更**：

```python
def apply_cost_as_effect_modifications(C, D):
    """
    当C被标记为cost_as_effect_type时，对评分管线的多处修改。
    """
    if not C.cost_as_effect_flag:
        return
    
    # === 变更1：cost synergy_rebate提升至0.8~1.0 ===
    # 理由：cost=主要价值产出→"成本"的经济意义反转，
    # cost实际是"投资"而非"损失"
    for each cost_atom in C.effects[*].costs:
        if cost_atom.synergy_rebate:
            cost_atom.synergy_rebate = max(0.80, cost_atom.synergy_rebate)
    
    # === 变更2：TI匹配时cost权重 ≥ effect权重 ===
    # TI_score = effect_TI × 0.3 + cost_TI × 0.7（反转权重）
    # 普通卡：TI_score = effect_TI × 0.7 + cost_TI × 0.3
    C.cost_ti_weight = 0.70  # 默认0.30
    C.effect_ti_weight = 0.30  # 默认0.70
    
    # === 变更3：角色分类优先→R21 SacrificeOutlet ===
    # 自动跳过R1~R20角色匹配，直接分配到R21
    C.primary_role = R21_SacrificeOutlet
    
    # === 变更4：EFF中的conditional_cost_penalty降低 ===
    # 理由：cost即是目的→条件性惩罚中的"无法支付=价值损失"逻辑
    # 变为"支付成本=兑现价值"→条件可实现性已反映在cost_TI中
    C.eff_conditional_cost_discount = 0.50  # EFF中条件惩罚减半
```

**检测示例（板块轰击者）**：
```
# Step 1：effect产出过低？
# LP_DAMAGE(500) base=0.18 × TWICE_PER_TURN(1.7) ≈ 0.306 < 0.5 ✓

# Step 2：cost动作存在？
# COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY提取成功（经过LegacyFallbackParser）✓

# Step 3：cost→TI链条存在？
# 假设D中有真龙拳士(ON_SENT_TO_GY→检索)和真龙导士(ON_SENT_TO_GY→破坏)
# cost_TI_score = 1.5+1.8 × 0.30 = 0.99 > 0 → ✓

# → cost_as_effect_flag = True
# 角色→R21 SacrificeOutlet
# cost synergy_rebate → max(0.80, 0.40) = 0.80
# ICP中的cost_effective = 2.0 × 2.5 × (1-0.80) = 1.0（cost大幅减轻）
# TI_score = effect_TI(0) × 0.3 + cost_TI(0.99) × 0.7 = 0.693
```

**影响范围**：~100+张"价值主要通过cost动作触发体系内连锁而非effect产出"的卡片（真龙拳士类的cost→遗言引擎、部分"把自己场上的X送去墓地→触发D中其他卡"模式的卡）。

### 3.4.7 统一共链接概率模型（Unified CoLinkModel·P55新增·ARCH-3）

> **设计目的**："连接状态"（LINK_STATE）作为链接怪兽独有的运行时动态属性，横跨ICP、VUL、SYN、OBB四个维度。此前各维度独立估算P(linked)，导致概念混淆和概率不一致（ICP可能算0.6，VUL可能算0.8）。CoLinkModel为所有维度提供统一的P(linked | C在场)估算，确保框架内概率一致性。

**CoLinkModel 核心公式**：

```python
def estimate_P_linked(C, D):
    """
    估算链接怪兽C处于"连接状态"（LINK_STATE=LINKED）的概率。
    底层假设：多箭头、高链接怪兽密度、对角箭头布局都增加P(linked)。
    """
    if C.monster_type != LINK or C.link_arrow_count is None:
        return 0.0  # 非链接怪兽，无连接状态概念
    
    # === 因素1：链接箭头数量贡献 ===
    # 箭头越多→越容易指向或被指向→P(linked)越高
    arrow_factor = min(1.0, C.link_arrow_count * 0.25)
    # LINK-1: 0.25, LINK-2: 0.50, LINK-3: 0.75, LINK-4: 1.00
    
    # === 因素2：D中链接怪兽密度 ===
    # D中链接怪兽越多→C在场时越可能有其他链接怪兽与之共链接
    link_monsters_in_D = count_link_monsters_in_D(D)
    link_density = link_monsters_in_D / max(len(D), 1)
    # 密度翻倍："只要至少1只共链接怪兽"的宽松条件
    density_factor = min(1.0, link_density * 2.0)
    
    # === 因素3：对角箭头溢价 ===
    # 对角箭头（↙↗↖↘）比正交箭头（←→↑↓）更易形成共链接
    diagonal_arrows = {'↙', '↗', '↖', '↘'}
    has_diagonal = any(a in C.link_arrows for a in diagonal_arrows)
    diagonal_bonus = 0.10 if has_diagonal else 0.0
    
    # === 因素4：对方回合链接召唤能力 ===
    # 若D中含"I:P伪装舞会莱娜"等可在对方回合链接召唤的卡→
    # C在对方回合保持连接状态的概率增加
    has_opponent_turn_link = any(
        card.has_quick_link_summon_ability for card in D
    )
    quick_link_bonus = 0.10 if has_opponent_turn_link else 0.0
    
    # === 因素5：EX区域占用率期望 ===
    # 若D倾向于占据两个EX区域→连接状态更稳定
    ex_zone_occupancy = estimate_ex_zone_occupancy(D)
    ex_factor = ex_zone_occupancy * 0.15
    
    # === 综合计算 ===
    P_linked = 0.15 + arrow_factor * 0.30 + density_factor * 0.30 + diagonal_bonus + quick_link_bonus + ex_factor
    P_linked = min(0.95, max(0.05, P_linked))  # 夹紧到[0.05, 0.95]
    
    return P_linked

def estimate_P_mutual_linked(C, D):
    """
    估算链接怪兽C处于"互相连接状态"（LINK_STATE=MUTUAL_LINKED）的概率。
    互相连接需双向箭头指向→比普通连接状态更严格。
    """
    P_linked = estimate_P_linked(C, D)
    # 互相连接是连接状态的子集：需双向箭头满足
    # 对于有对角箭头的怪兽（↙↗等），形成互相连接的概率更高
    has_diagonal = any(a in {'↙', '↗', '↖', '↘'} for a in (C.link_arrows or set()))
    mutual_factor = 0.70 if has_diagonal else 0.50
    P_mutual_linked = P_linked * mutual_factor
    return min(0.90, P_mutual_linked)

def estimate_P_extra_linked(C, D):
    """
    估算额外连接状态概率（极罕见）。
    """
    # 额外连接需3只以上链接怪兽的特殊排列，默认极低
    link_count = count_link_monsters_in_D(D)
    if link_count >= 5:
        return 0.08  # 有足够链接怪兽才可能
    return 0.02
```

**各维度统一取值**：

| 维度 | 使用方式 | CoLinkModel取值 |
|------|---------|---------------|
| ICP（保护条件） | condition_satisfaction_probability = P(linked) | 保护效果价值 × P(linked) |
| ICP（效果增强） | P_amplification_condition_met = P(opponent_has_linked) | 对方有链接怪兽≈0.65（现代游戏王环境） |
| VUL（脆弱性） | P(not_linked) = 1 - P(linked) | 无保护时C的脆弱暴露概率 |
| VUL（共链接破坏） | co_link_disruption_threat × P(linked) | P(linked)高→共链接破坏的威胁也高（见P55-FIX-1） |
| OBB（对方压制） | P(opponent_has_linked_monster) | 效果②压制触发概率≈0.65~0.80 |
| SYN（共链接协同） | P(mutual_linked) | 互相链接提供的额外箭头→link_zone_enabling |

**管弦乐琴示例**：
```python
# Orcustrion: LINK-4, arrows={↙, ↓, ↑, ↗}
# D中链接怪兽密度：自奏圣乐卡组~6/20=0.30
arrow_factor = min(1.0, 4*0.25) = 1.0
density_factor = min(1.0, 0.30*2.0) = 0.60
has_diagonal = True (↙, ↗) → bonus = 0.10
has_opponent_turn_link = False (自奏圣乐无对方回合链接)
ex_factor = 0.5 * 0.15 = 0.075

P_linked = 0.15 + 1.0*0.30 + 0.60*0.30 + 0.10 + 0 + 0.075
         = 0.15 + 0.30 + 0.18 + 0.10 + 0.075 = 0.805
P_mutual_linked = 0.805 * 0.70 = 0.564

# 效果①保护：condition_satisfaction_probability = 0.805
# 保护价值 = BATTLE_DESTROY_IMMUNE(3.0独立模式) + EFFECT_DESTROY_IMMUNE(1.0)
#           = 4.0 * 0.805 = 3.22（实际生效的保护价值）
# 效果②压制：P(opponent_has_linked) = 0.65（对手有链接怪兽≈环境常数）
# VUL: P(not_linked) = 1 - 0.805 = 0.195（约20%时间C无保护）
```

**与 §3.1.1 LINK_STATE 的联动**：
- LINK_STATE scope条件在AND组内使用quality_multiplier（缩小目标候选池）
- CoLinkModel输出的P(linked)用于condition_satisfaction_probability（决定保护/增强是否生效）
- 两者是正交维度——scope quality控制"目标池大小"，P(linked)控制"效果生效概率"
- 对于路径B（自身条件·P55-FIX-4），仅使用P(linked)而不使用quality_multiplier

### 3.4.8 指名卡依赖度评估模型（Named-Card Dependency Model·P56新增·ARCH-3）

> **设计目的**：效果文本中用「卡名」精确指代了一张或多张其他卡片（如马格努姆依赖"融合"魔法卡）时，卡片的ICP不是单一固定值，而是对D中指名卡存在性的条件概率分布——有指名卡时的满分价值 vs 无指名卡时几乎归零的白板价值可能差5倍以上。此模型统一评估"指名卡依赖型引擎"（Named-Card-Dependent Engine）的依赖度，输出独立价值和条件价值两种指标。

**评估函数**：

```python
@dataclass
class NamedCardDependencyProfile:
    """指名卡依赖档案"""
    dependent_card: str                # 当前被评估的卡C
    named_card: str                    # 被依赖的指名卡名（如"融合"）
    dependency_severity: float         # 依赖严重度 ∈ [0,1]（1=完全依赖，0=无依赖）
    # dependency_severity = Σ(依赖此卡名的效果原子价值) / 总ICP
    p_in_D: float                      # P(提名卡在D中) = min(1.0, count_in_D / 3)
    p_in_location_given_in_D: float    # P(提名卡在所需位置 | 在D中)
    # 位置条件概率：墓地≈0.55，场上≈0.70，手卡≈0.45，除外区≈0.15
    standalone_ICP: float              # 独立价值（p=0时的极低保底值→仅BATTLE_STAT_VALUE+ISD贡献）
    conditional_ICP: float             # 条件价值（给定D中指名卡密度时的期望价值）

def named_card_dependency_score(C, D):
    """
    评估C对每张指名卡的依赖程度。
    扫描C的全部效果文本，提取所有EXACT_NAME scope（含cost scope和effect scope）。
    对每个指名卡名，计算依赖度和条件价值。
    """
    profiles = []
    base_ICP = compute_base_ICP(C)  # C在不考虑任何指名卡依赖时的完整ICP
    
    # 1. 扫描所有指名卡引用
    all_named_refs = set()
    for effect in C.effects:
        if effect.cost_text:
            for name in extract_exact_names(effect.cost_text):
                all_named_refs.add(name)
        for atom in effect.atoms:
            for scope_group in atom.scopes_groups:
                for scope in scope_group.scopes:
                    if scope.type == 'EXACT_NAME':
                        all_named_refs.add(scope.value)
    
    # 2. 对每个指名卡评估
    for card_name in all_named_refs:
        if card_name == C.name:
            continue  # 跳过自身引用
        
        # 计算依赖严重度
        dependent_value = sum(effect_icp for effect in C.effects
                             if card_name in extract_exact_names(effect.effect_text + effect.cost_text))
        severity = dependent_value / max(base_ICP, 0.1)
        
        # D中的可得性
        count_in_D = sum(1 for c in D if c.name == card_name)
        p_in_D = min(1.0, count_in_D / 3)
        
        # 所需位置的概率（从cost/effect的source_location推断）
        required_loc = infer_required_location(C, card_name)
        p_location = DEFAULT_LOCATION_PROBS.get(required_loc, 0.5)
        
        # 计算条件价值
        # conditional_ICP = standalone_ICP + dependent_value × P(in_location)
        # 其中 P(in_location) = p_in_D × p_in_location_given_in_D
        standalone = base_ICP - dependent_value  # 移除依赖部分后的价值
        p_available = p_in_D * p_location
        conditional = standalone + dependent_value * p_available
        
        profiles.append(NamedCardDependencyProfile(
            dependent_card=C.name,
            named_card=card_name,
            dependency_severity=severity,
            p_in_D=p_in_D,
            p_in_location_given_in_D=p_location,
            standalone_ICP=standalone,
            conditional_ICP=conditional
        ))
    
    return profiles

# 位置条件概率默认值
DEFAULT_LOCATION_PROBS = {
    'GY': 0.55,       # 通常魔法/速攻魔法使用后自然进墓地
    'FIELD': 0.70,    # 场上怪兽极易存在
    'HAND': 0.45,     # 手卡资源是不确定的
    'BANISH': 0.15,   # 除外区通常为空
    'DECK': 0.90,     # 卡组中最容易存在（检索即可）
}
```

**马格努姆示例**：
- 依赖卡名："融合"（P(融合)魔法卡）
- dependency_severity：0.72（两个效果均依赖"融合"→约72%的ICP来自"融合"依赖部分）
- p_in_D（D含3张"融合"）：1.0
- p_location（GY）：0.55
- p_available：1.0×0.55=0.55
- standalone_ICP：约2.8（仅BATTLE_STAT_VALUE+融合素材ISD贡献）
- conditional_ICP：2.8+5.0×0.55=5.55（D含3张"融合"时的条件价值）
- 若D含0张"融合"→p_available=0→conditional_ICP回到standalone_ICP=2.8

此模型使框架能输出两种评分：独立价值（standalone→不加任何外部假设时该卡的最小价值）和条件价值（conditional→给定D中指名卡密度时的最优估计）。让玩家根据自身卡组做出选择。与P56-FIX-1的deckbuilding_availability/gameplay_availability分层协同——cost atom的availability_factor在deckbuilding层使用此模型的p_in_D。

### 3.5 频率限制对 ICP 的处理

- **HARD_OPT_CARDNAME**：多效果卡 → 全部效果价值求和（因为各效果各1次，不冲突）
- **HARD_OPT_CARDNAME_VARIANT_LAUNCH**：同 HARD_OPT_CARDNAME，frequency_multiplier = 1.0。此变体是卡名级发动次数限制（"「XX」在1回合只能发动1张"），语义与 HARD_OPT_CARDNAME 完全相同（均限制整张卡1回合1次），仅表达方式不同（"发动" vs "使用"）
- **HARD_OPT_PER_EFFECT**：同上，全部求和不打折扣
- **HARD_OPT_PER_EFFECT_SELECTIVE**（P27新增·ISSUE-3修复）：仅对声明中提及的效果编号应用 HARD OPT（frequency_multiplier=1.0），其余编号效果按 NO_RESTRICTION 处理（frequency_multiplier=2.0）。若声明提及多个编号（如"这个卡名的①②的效果1回合只能使用1次"→效果①②均×1.0），其余编号效果×2.0。此修复防止"被动增益+主动效果"混合卡（如本卡）中被动增益被错误赋予 HARD OPT 折扣
- **CHOOSE_ONE_PER_TURN**：从多个选项中取价值最高的。**P27增强·ISSUE-4修复**：当多个选项映射到同一 AtomType（如两个均为 NEGATE_ACTIVATION_AND_DESTROY），但目标/条件不同时，不再简单取 max(base_value)。改为分别计算 `option_value × P(option_usable)`，取 max。其中 P(option_usable) 基于选项的 scope/条件约束估算：
  - 选项1（TRIGGERING_EFFECT）：P(usable) ≈ 1.0（只要触发条件满足，总有触发源效果可响应）
  - 选项2（PREVIOUS_CHAIN_LINK）：P(usable) ≈ 0.70（需要链长度≥2，且链上前一个效果未被无效/离场）
  - 示例（本卡效果②）：选项1 value = 3.5 × 1.0 = 3.5；选项2 value = 3.5 × 0.70 = 2.45 → 取 max = 3.5（选项1）。若选项2有更优的匹配场景（如对手核心卡在 chain link 1，选项2无法触及→P(usable)=0），则差异更大
  - 此修复防止两个表面等值但实际可用性迥异的选项被同等对待
- **OR_OUTPUT_ONE_PER_TURN**（新增）：同一 Effect 内有"A或B" / "A，或B"等OR产出表述时
  - 在 Effect 内部对该 Effect 的 atoms 列表进行检查：
    1. 检测 effect_text 中是否包含"加入手卡或特殊召唤" / "A或B"模式（不含"从以下效果选择"这种经典CHOOSE_ONE模式）
    2. 若匹配，将该 Effect 内的 atoms 按产出类型分组（SEARCH / SS / RECOVER 等），每组取 max value
    3. 最终效果价值 = Σ(各组max值)（对不同类别OR取sum，同类别OR取max）
  - 示例："从卡组选1只「教导」怪兽或「阿不思的落胤」加入手卡或特殊召唤"
    - 范围OR：[ScopeGroup([「教导」]), ScopeGroup([「阿不思的落胤」])] → 取 max quality
    - 产出OR：SEARCH value + SS value → 取 max(SEARCH, SS)
  - 提取正则：匹配 `A或B` 在效果文本的产出部分（条件子句之后），且不属于经典CHOOSE_ONE模式
- **SOFT_OPT**：效果价值 × min(投入张数在卡组中, 1.5)（考虑到可能复数使用）
- **NO_RESTRICTION**：效果价值 × 2.0（无限制，可反复使用），但需检查是否有自肃或 combo 中能反复使用
  - **P26新增·I2修复**：对 is_flip=True 且 frequency_restriction==NO_RESTRICTION 的怪兽效果，frequency_multiplier 自动降级为 ×1.5（SOFT_OPT等效）。理由：FLIP怪兽一旦表侧表示在场，无法再次反转（除非通过卡的效果再次变为里侧再翻开）——这是物理限制而非文本限制。"完全无限制反复触发反转效果"在物理上不可行，×2.0 高估了约33%的实际复用性。此修正仅适用于 is_flip=True 的怪兽；若 OCG 裁定确认该 FLIP 怪兽可通过自身效果再次盖放（极罕见），可手动覆盖为 ×2.0
- **ONE_TIME_USE**：效果价值 × 1.0（天然一次性，魔法/陷阱卡发动后送墓不可复用）
  - 自动判定：若 card_type == SPELL 且 spell_type ∈ {NORMAL, QUICKPLAY, RITUAL} → 所有效果自动标记 ONE_TIME_USE
  - 自动判定：若 card_type == TRAP 且 trap_type == NORMAL → 所有效果自动标记 ONE_TIME_USE
  - 即使效果文本中无频率限制文本（匹配为 NO_RESTRICTION），也按 ONE_TIME_USE ×1.0 处理
- **PASSIVE 永续效果（P30新增·GAP-1）**：若 trigger_condition == PASSIVE 且 triggered_passive == False 且 效果不包含 LOCK 原子 且 效果不包含 FLOATING 原子 且 效果不包含 DESTROY_SUBSTITUTE 原子 → frequency_multiplier 强制 ×1.0（永续效果是"持续适用"而非"每次发动"，×2.0 或 ×1.5 均无语义对应）。**触发条件判别**：PASSIVE 类型的增益（ATK_GAIN_WHILE_ON_FIELD、DEF_GAIN 等）、保护（PROTECTION）、代破（DESTROY_SUBSTITUTE）、永续减益等天然无"使用次数"概念，其价值体现为"持续在场时的收益"而非"每回合可执行N次操作的产出"。例外：(1) triggered_passive == True（如 FLIP→PASSIVE 复合模式）→ 按触发源的频率规则处理（不应用此拦截），因为复合模式中"触发"环节具有一次性/频率约束；(2) LOCK 原子 → 通过 lock_score 独立路径计分（§3.2.1 G1-G2），不经过主求和路径，故不适用此拦截；(3) FLOATING 原子 → 通过 floating_score 独立路径计分（§3.2.1 I），不适用此拦截；(4) DESTROY_SUBSTITUTE 原子 → 通过 destroy_substitute_score 独立路径计分（§3.2.1 S），使用 RESOURCE_BOUNDED 频率模型，不适用此拦截。此规则修复了 PASSIVE ATK_GAIN_WHILE_ON_FIELD（如本卡效果①）被错误赋予 NO_RESTRICTION ×2.0 的高估问题。**与 RESOURCE_BOUNDED 的关系**：PASSIVE 效果不是 RESOURCE_BOUNDED（后者有"每次消耗"语义），PASSIVE 的 frequency 是完全独立的概念——"持续适用"→ ×1.0
- **timing_word IGNITION 语义显式澄清（P30新增·ISSUE-4）**：IGNITION（起动效果）无触发时机词（文本不含"时"/"场合"）。timing_word_multiplier 强制 ×1.0——起动效果无"miss timing"风险，也无 IF/WHEN 的语义二元性。此规则在 §3.3 timing_word 体系中已隐含正确（未匹配到 IF/WHEN → 默认 ×1.0），此处做显式声明以消除歧义
  - 永续魔法/永续陷阱/场地魔法/装备魔法/反击陷阱不在此列（可留在场上或持续影响）
- **HARD_OPT_DUEL**：效果价值 × 1.0（只有1次，但价值不变）
- **RESOURCE_BOUNDED**（新增）：效果价值 × (1.0 + 0.3 × (max_uses - 1))，上限 ×2.0。代破 max_uses=2→×1.3，3→×1.6，4+→×2.0

---

## 四、D₂：可出性（Accessibility, ACC）

**P52新增·FIX-7·cost隐式前置条件检测**：

ACC公式为`0.35×ISD + 0.35×Searchability + 0.30×Conditions`。`_calculate_conditions`原本仅处理显式发动条件（CONDITIONAL_IGNITION的场上条件、仪式召唤的仪式魔法需求等）。P52修复增加了对cost动作中**隐式前置条件**的检测——当cost要求场上存在特定类型的卡才能支付时，即使没有显式条件声明，也构成事实上的发动前提。

```python
def detect_cost_precondition(C, D):
    """
    从C的cost原子中提取隐式前置条件（需场上存在特定卡才能支付cost），
    将cost的可实现性转化为ACC conditions折扣。
    """
    precondition_penalty = 0.0
    
    for each effect in C.effects:
        for each cost_atom in effect.costs:
            if cost_atom.scope_constraints is None:
                continue
            
            # 仅处理"需要场上存在目标"的cost类型
            if cost_atom.source_location not in [FIELD, None]:
                continue  # 从手卡/墓地等支付的cost不需要场上条件
            
            # 计算cost目标在D中的可得性
            scope = cost_atom.scope_constraints
            
            # 模式1：COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY
            #   需要场上存在表侧永续魔陷
            if cost_atom.type == COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY:
                continuous_count_in_D = count_cards_by_type(D, [CONTINUOUS_SPELL, CONTINUOUS_TRAP])
                if continuous_count_in_D < 2:
                    precondition_penalty += 0.30  # 条件极难满足
                elif continuous_count_in_D <= 5:
                    precondition_penalty += 0.15  # 条件中等
                else:
                    precondition_penalty += 0.05  # 条件几乎总是满足
            
            # 模式2：COST_TRIBUTE + scope（需要场上存在特定怪兽）
            elif cost_atom.type == COST_TRIBUTE:
                # 使用scope_constraints中的条件计算候选池密度
                target_density = estimate_scope_density_in_D(scope, D)
                if target_density < 0.05:  # 极窄scope
                    precondition_penalty += 0.25
                elif target_density < 0.15:
                    precondition_penalty += 0.10
            
            # 模式3：COST_DESTROY_OWN + scope
            elif cost_atom.type == COST_DESTROY_OWN:
                target_density = estimate_scope_density_in_D(scope, D)
                if target_density < 0.05:
                    precondition_penalty += 0.20
    
    # 应用折扣到ACC conditions子维度
    condition_discount = max(0.50, 1.0 - precondition_penalty)
    return condition_discount
```

**板块轰击者的应用**：cost要求场上存在"表侧表示的永续魔法或者永续陷阱卡"。若D中永续魔陷≤2张→conditions折扣=1.0-0.30=0.70（条件难以满足，ACC高估修正）。若D中永续魔陷≥7张→折扣=1.0-0.05=0.95（几乎总是满足，ACC准确）。

### 4.1 召唤/发动固有难度（ISD）

#### 4.1.1 主卡组怪兽

**基础难度**（由等级决定，从 10 分开始扣）：

| 等级 | 基础 ISD | 说明 |
|------|---------|------|
| 1~4 | 10.0 | 无需祭品，直接通常召唤 |
| 5~6 | 7.0 | 需要 1 只祭品，但若有 IGNITION_FROM_HAND 或 SS_SELF_FROM_HAND → ISD = 10.0（从手卡自跳，不占通召） |
| 7+ | 4.0 | 需要 2 只祭品，但若有 IGNITION_FROM_HAND 或 SS_SELF_FROM_HAND → ISD = min(10.0, 4.0 + 6.0 × (D中能检索此卡的卡数/max(D中怪兽总数,1)) × 3) |
| 10+（神） | 3.0 | 需要 3 只祭品 |

**多步出场路径 ISD 模型（P25新增·ISSUE-3修复）**：

部分怪兽不通过直接祭品召唤出场，而是依赖"触发事件→自身特召"的多步路径。例如：卡从手卡·墓地除外时（代破代价或被对手除外）→ 触发 ON_BANISHED_FROM_HAND_GY → SS_SELF_FROM_BANISH 自身特召。此多步路径的 ISD 应独立计算，与祭品路径取 max：

```
isd_multi_step = 0
for each effect in parsed_C.effects:
    # 检测：效果包含 ON_BANISHED（或 ON_BANISHED_FROM_*）触发 + SS_SELF_FROM_BANISH 原子
    if effect.trigger_condition in {ON_BANISHED, ON_BANISHED_FROM_HAND, ON_BANISHED_FROM_GY, 
                                     ON_BANISHED_FROM_HAND_GY, ON_BANISHED_FROM_FIELD}:\n        for each atom in effect.atoms:
            if atom.type == SS_SELF_FROM_BANISH:
                # 计算被除外事件的触发概率
                P_banish = trigger_probability(effect.trigger_condition)  # 见 §2.4 触发概率表
                # 多步路径 ISD = 基础分 7.0（条件触发，不需通召/祭品） + 触发概率加权
                # 高触发概率 → ISD 更高（更可靠出场）；低触发概率 → ISD 降低
                banished_isd = 7.0 × P_banish
                # 若 C 自身有效果可将自身除外（如代破代价），P_banish 额外提升
                if C 有 DESTROY_SUBSTITUTE_BANISH_SELF 原子:
                    # 自身代破代价可主动创造除外事件 → 可靠性提升
                    banished_isd = min(10.0, banished_isd × 1.5)
                isd_multi_step = max(isd_multi_step, banished_isd)

# 最终 ISD = max(祭品路径 ISD, 多步路径 ISD)
ISD = max(isd_tribute_path, isd_multi_step)
```

**示例（巨食尸鬼 魔杰拉）**：
- 祭品路径 ISD = 4.0（Lv8，需 2 只祭品）
- 除外触发路径：ON_BANISHED_FROM_HAND_GY（P=0.25 timing_window） + SS_SELF_FROM_BANISH
  - 自身有 DESTROY_SUBSTITUTE_BANISH_SELF（可主动创造除外事件）→ banished_isd = 7.0 × 0.25 × 1.5 = 2.625
  - 最终 ISD = max(4.0, 2.625) = 4.0（祭品路径仍然是更可靠的出场手段）
- 备注：若 D 中有其他卡能将此卡除外（如"封印的黄金柜"类），则 banished_isd 会因 P_banish 提升而显著增加

**P51新增·ARCH-4·ISD条件性出场成本因子（ISD Conditional Cost Factor）**：

当卡片自身的效果文本声明"在条件X下可以不用解放作召唤"时（即包含CONDITIONAL_NORMAL_SUMMON_MODIFICATION触发条件+NORMAL_SUMMON_COST_REDUCTION原子），ISD不再使用纯静态的等级→基础分计算。而是引入condition_dependent_ISD路径：

```python
def calculate_conditional_ISD(C, D):
    """
    计算包含自身祭品减免效果的怪兽的ISD。
    与tribute_ease（D中他者提供的支援）正交。
    """
    # 标准ISD（纯静态等级→基础分）
    base_isd = get_base_isd_by_level(C.level)  # Lv5-6→7.0, Lv7+→4.0
    
    # 检测是否有条件性祭品减免
    has_conditional_bypass = False
    conditional_isd_value = base_isd
    p_condition_met = 0.0
    
    for effect in C.effects:
        if effect.trigger_condition == CONDITIONAL_NORMAL_SUMMON_MODIFICATION:
            has_conditional_bypass = True
            
            # 提取减免后的等效ISD（免祭品→等同Lv4的10.0）
            # 对于双祭品减免（Lv7+）→等效ISD=7.0（仅需1祭品，而非2只）
            if C.level >= 7:
                # 原需2祭品→减免后仅需1祭品（或免祭品，看文本）
                if "不用解放" in effect.effect_text and "解放" not in effect.effect_text[effect.effect_text.index("不用解放")+4:]:
                    conditional_isd_value = 10.0  # 完全免祭品
                else:
                    conditional_isd_value = 7.0   # 减免1只，仍需1只
            elif 5 <= C.level <= 6:
                conditional_isd_value = 10.0  # 原本1祭品→免祭品
            else:
                conditional_isd_value = base_isd  # Lv1-4无需祭品，不受影响
            
            # === 条件满足概率 P(condition_met | D) ===
            condition_text = effect.condition_text
            
            # 模式1：场上有N张以上字段卡（如"自己场上有「娱乐伙伴」卡2张以上存在"）
            if "场上有" in condition_text and "以上" in condition_text:
                # 提取字段名
                archetype = extract_archetype_from_condition(condition_text)
                threshold = extract_threshold(condition_text)  # 如2
                
                # P(条件满足) = P(D中该字段卡铺开≥threshold张)
                field_card_count = count_cards_with_archetype(D, archetype)
                # 简化估算：假设D中每3张该字段卡≈能铺开1张在场
                expected_on_field = field_card_count / 3.0
                # 用泊松分布近似估算
                p_condition_met = 1.0 - poisson_cdf(threshold - 1, expected_on_field)
                # 范围限制
                p_condition_met = max(0.05, min(0.95, p_condition_met))
            
            # 模式2：通用条件（如"对方场上有怪兽存在"）
            elif "对方场上有" in condition_text:
                p_condition_met = 0.85  # 对方场上通常有怪兽
            elif "自己场上没有怪兽" in condition_text:
                p_condition_met = 0.60  # 清场后较容易满足
            else:
                # 通用估计
                p_condition_met = 0.50
            
            break  # 只处理第一个CONDITIONAL_NORMAL_SUMMON_MODIFICATION效果
    
    if has_conditional_bypass:
        # === 条件性ISD公式 ===
        # ISD = max(标准路径, 减免路径 × 条件满足概率)
        isd_conditional = conditional_isd_value * p_condition_met
        isd_effective = max(base_isd, isd_conditional)
        
        # tribute_ease仍然适用（D中他者的支援不受影响）
        isd_effective += tribute_ease_modifier(C, D)  # 他者支援修正
        
        return clamp(isd_effective, 1.0, 10.0)
    else:
        # 无条件减免路径→直接返回标准ISD+tribute_ease
        return base_isd + tribute_ease_modifier(C, D)

def poisson_cdf(k, lambda_):
    """泊松分布CDF：P(X ≤ k)"""
    import math
    cdf = 0.0
    for i in range(k + 1):
        cdf += (lambda_ ** i) * math.exp(-lambda_) / math.factorial(i)
    return cdf
```

**槌子巨象示例**：
```
C.level = 6 → base_isd = 7.0（需1祭品）
条件："自己场上有「娱乐伙伴」卡2张以上存在"
  archetype = "娱乐伙伴"
  field_card_count = 假设D中15张EM卡 → expected_on_field = 5.0
  threshold = 2 → P(condition_met) = 1 - P(X≤1 | λ=5) ≈ 0.96
  conditional_isd_value = 10.0（免祭品，等同Lv4）
  isd_conditional = 10.0 × 0.96 = 9.6
  isd_effective = max(7.0, 9.6) = 9.6
  
→ 解读：在纯EM卡组中，槌子巨象几乎总是可以免祭品出场，ISD≈9.6（接近Lv4的10.0）
→ 此ISD精确反映了"条件极易满足"的现实

但若在非EM卡组（仅投入此卡，0张其他EM卡）：
  field_card_count = 0 → expected_on_field = 0
  p_condition_met = max(0.05, 1 - P(X≤1|λ=0)) = 0.05
  isd_conditional = 10.0 × 0.05 = 0.5
  isd_effective = max(7.0, 0.5) = 7.0
  
→ 解读：在非EM卡组中条件几乎不可能满足，ISD=7.0（纯静态值）
→ 框架自然地将"此卡在EM卡组中更好出"编码进了ISD
```

**与tribute_ease的关系**：
- tribute_ease：D中**他者**提供的支援（如TRIBUTE_SUBSTITUTE_DOUBLE卡充当2祭品、Token生成卡提供祭品源）
- conditional_cost_factor：C**自身**的祭品减免能力
- 两者正交不重复——各自由不同来源驱动，在ISD中逐一叠加

**与IGNITION_FROM_HAND/SS_SELF_FROM_HAND的区分**：
- IGNITION_FROM_HAND/SS_SELF_FROM_HAND：从手卡特召→不占通召权，ISD直接=10.0（无条件）
- CONDITIONAL_NORMAL_SUMMON_MODIFICATION：修改通常召唤手续→仍占通召权，但减免祭品
- 框架对此两条路径分别建模，最终取max（并行可选）

**P51-ARCH-4设计原则**：
- ISD从纯静态扩展到"静态基础分+条件性动态调整"
- 条件概率估算来自D的字段卡密度和检索能力——不依赖combo先验知识
- 使"为何此卡在特定卡组中更好出"的评分差异从隐性变为显性

**仪式怪兽 ISD 模型**（Ritual Monster ISD）：

对于 `monster_type == RITUAL` 的怪兽，**不适用**上述通常召唤祭品模型（仪式怪兽无法通常召唤）。使用独立的仪式 ISD 公式：

```
ISD_ritual = clamp(
    3.0  # 基础分：仪式召唤需要特定仪式魔法 + 凑齐素材
    + ritual_spell_accessibility × 4.0  # 仪式魔法可达性
    + tribute_accessibility × 3.0       # 解放素材可达性
    , 1.0, 10.0
)
```

**仪式魔法可达性**（ritual_spell_accessibility）：
- 若 `ritual_spell_required` 为具体卡名（如"世界不灭"）：
  - 扫描 D 中是否有该卡名的仪式魔法 → 有则 = 1.0
  - 扫描 D 中是否有能检索该仪式魔法的卡（SEARCH 涵盖该卡名或字段）→ 有则 +0.5（上限 1.0）
  - 若 D 中无该仪式魔法且无检索手段 → = 0.0（该卡在此卡组中不可用）
- 若 `ritual_spell_required` 为 `ARCHETYPE:字段名`（如"影灵衣"）：
  - 扫描 D 中是否有该字段的任意仪式魔法 → 比例 = 有该字段仪式魔法数 / 1（至少1张即满足）→ = min(1.0, 比例)
  - 字段内仪式魔法通常有多张，可达性通常较高
- 若 `ritual_spell_required` 未提取到（如仪式怪兽无「XX」降临文本或解析失败）：
  - 回退策略：扫描 D 中是否有任意仪式魔法卡 → 有则 = 0.3（不确定适配性，保守估计）

**解放素材可达性**（tribute_accessibility）：
- 从 `desc` 文本中提取等级要求（如"直到合计等级10以上"，若仪式魔法文本不可得则使用仪式怪兽的等级作为所需合计等级）
- 所需合计等级 = C.level（默认，因仪式魔法通常要求合计等级≥仪式怪兽等级）
- 扫描 D 中能提供祭品的怪兽：
  ```
  qualifying_monsters = [m for m in D if m.level is not None and m.level >= 1]
  # 简化：需要多少只怪兽凑齐合计等级≥C.level（取最少的组合）
  sorted_by_level = sorted(qualifying_monsters, key=lambda m: m.level, reverse=True)
  accumulated = 0; count = 0
  for m in sorted_by_level:
      accumulated += m.level
      count += 1
      if accumulated >= C.level:  break
  tribute_feasibility = 1.0 if count <= 3 else 0.6  # 3只以下解放=容易，否则=困难
  ```
- tribute_accessibility = tribute_feasibility × min(1.0, len(qualifying_monsters) / 10)

**P41-5新增·仪式ISD双通道解放资源路径（墓地除外替代）**：

部分仪式魔法（如"灵魂的降神"）提供两种解放方式：(A) 手卡·场上怪兽解放；(B) 墓地灵魂怪兽除外替代。传统tribute_accessibility仅核算通道A（场上怪兽的等级凑合计），完全未考虑通道B（墓地除外替代路径），导致仪式怪兽的ISD被系统性低估。

```
# === P41-5 双通道解放资源 ===
def tribute_accessibility_dual_channel(C, D, ritual_spell):
    """
    对于仪式魔法提供两条解放路径的情况，
    取两条通道的最优可达性作为tribute_accessibility。
    """
    # === 通道A：手卡·场上怪兽解放（原逻辑） ===
    channel_A = calculate_tribute_feasibility(C.level, D)  # 原tribute_accessibility
    
    # === 通道B：墓地除外替代（从仪式魔法文本检测） ===
    channel_B = 0.0
    
    # 检测仪式魔法文本中是否含"作为解放的代替而把...除外"模式
    ritual_text = ritual_spell.desc if ritual_spell else ""
    has_banish_alternative = re.search(
        r'(?:作为解放|作为祭品)的代替而?把.{0,20}(?:墓地|除外).{0,10}除外',
        ritual_text
    ) is not None
    
    if has_banish_alternative:
        # 提取替代路径的约束条件
        # 模式1："把自己墓地的[条件]怪兽除外"（如"灵魂怪兽"）
        # 模式2："把自己墓地的[数量]只[条件]怪兽除外"
        banish_scope = extract_banish_alternative_condition(ritual_text)
        
        # 扫描D中墓地符合条件的怪兽密度
        # 需要已堆入墓地的条件怪兽（ABILITY:SPIRIT等约束）
        qualifying_in_gy = count_qualifying_monsters_in_GY(D, banish_scope)
        
        # 墓地除外替代的可行性
        if qualifying_in_gy >= 1 and len(D) > 0:
            # 灵魂鸟系列：下级灵魂怪兽（Lv4）自然在结束阶段回手前会经过场上→墓地
            # 且有灵魂鸟影在除外后可回收的循环路径
            banish_feasibility = min(1.0, qualifying_in_gy / max(1, len(D) * 0.25))
            channel_B = banish_feasibility * 0.85  # 墓地除外略低于场上解放的价值
            # ×0.85反映：(1)需要怪兽先进入墓地；(2)除外后该怪兽进入除外区而非遗留在墓地
    
    # 双通道取max（两条路径中较容易的那条主导可达性）
    tribute_accessibility = max(channel_A, channel_B)
    
    # 双通道共存时的额外加成（灵活性溢价）
    if channel_A > 0 and channel_B > 0:
        tribute_accessibility = min(1.0, tribute_accessibility + 0.05)
        # 两条路径都可用意味着解放素材来源更灵活，小幅加分
    
    return tribute_accessibility
```

**双通道对tribute_ease机会成本的影响（联动P39-4）**：

通道B（墓地除外替代）的机会成本通常**低于**通道A（场上解放），因为墓地资源不占用通召权且已在墓地中"闲置"。当通道B可用时，tribute_ease的opportunity_cost_factor可部分减免——仪式怪兽不再需要牺牲场上战力来凑素材，而是用已消耗的墓地资源作为替代。减免规则：若channel_B > channel_A → opportunity_discount = max(0.75, original_discount)，即机会成本惩罚最多减25%。

**示例（灵魂鸟神-彦孔雀，Lv8）**：
- 通道A（场上解放）：需凑齐合计Lv8（如2只Lv4），channel_A ≈ 0.7（D中Lv4怪兽充足）
- 通道B（墓地除外灵魂怪兽）：D中有2~4只下级灵魂怪兽会在结束阶段自然回手前经过墓地，channel_B ≈ 0.75 × 0.85 = 0.64
- 最终 tribute_accessibility = max(0.7, 0.64) + 0.05 = 0.75
- ISD = 3.0 + 1.0 × 4.0 + 0.75 × 3.0 = 9.25（修正前=9.1，改善+0.15）

**仪式魔法文本中"代替解放"的提取正则**：
```
作为(?:解放|祭品)的代替而?把(?:自己墓地|自己·对方墓地).{0,20}除外
# 提取约束条件（如"灵魂怪兽"、"1只怪兽"等）
```

**仪式魔法丢失时的兜底处理**：
若 D 中无所需仪式魔法，且 ritual_spell_required 非空 → 该卡在 D 中不可用，ISD = 1.0（最低）。
但若该卡有自身特召手段（如 IGNITION_FROM_HAND 或 SS_SELF_FROM_*），仍可通过 ISD = max(1.0, 自身特召ISD) 获得一定分数。

**仪式怪兽的 SUMMON_RULE 等价处理**：
仪式怪兽在主卡组中不能通常召唤，类似于 SUMMON_RULE 约束（"必须用仪式召唤才能特殊召唤"）。
但此约束不是显式文本，而是由 `monster_type == RITUAL` 隐含。框架在 ISD 中自动应用此约束。
在 SEARCH_ACC 中，仪式怪兽按主卡组怪兽处理（可从卡组被检索），但 EDA 不适用（仪式怪兽不在额外卡组中）。

**IGNITION_FROM_HAND / 手发特召自跳修正**（含仪式怪兽自身特召）：
若 parsed_C.effects 中存在 trigger_condition == IGNITION_FROM_HAND 的效果，或任何效果包含 SS_SELF_FROM_HAND 原子且 source_locations 含 HAND：
- 该卡不需要通召即可从手卡发动效果并特殊召唤自身上场
- ISD 自动修正为 `max(base_ISD, 10.0)`（最高可出性）
- 在 EFF 的 requires_normal_summon 判定中，此卡不计通召权占用（requires_normal_summon = False）
- 对仪式怪兽：若其有 IGNITION_FROM_HAND（自身特召效果），则可绕过仪式魔法要求，ISD 取两者最高值

**TUNER 标签 ISD 加成（P23新增·G8）**：
若 C.is_tuner == True 且 D 中存在 ≥3 张同调怪兽 → ISD 额外 +0.5（调整在同调卡组中是必需品，被主动检索和调度的目标，天然更易出场）。此加成的推理：同调卡组中的调整怪兽不仅可通过通常召唤出场，还可被"从卡组特殊召唤调整"类效果直接拉上场——而这些效果通常仅检索/特召调整怪兽（如"紧急瞬间移动"只召Lv3以下调整"，"调律"检索调整"）。调整怪兽的"可出性"天然高于同级别的非调整怪兽。加成仅在 D 中有足够同调密度时生效（否则调整标签无实质战略价值）。若 D 中同调怪兽 < 3 → 不加成。

**FLIP 怪兽 ISD 修正（P26新增·I3修复）**：
若 C.is_flip == True → ISD = ISD × 0.75（盖放+等待翻开的时间成本和战术脆弱性）。FLIP 怪兽的实际可出性比同级普通怪兽更低，因为：(1) 必须里侧守备表示通常召唤/盖放（消耗通召权），不能表侧攻击表示出场利用效果；(2) 盖放的当前回合不能发动效果，必须等到下回合（或被对方攻击翻开）；(3) 盖放期间可能被对方直接攻击翻开并战斗破坏（DEF 在现环境偏低增加了此风险）；(4) 被效果翻开需要依赖对方或己方的特殊卡片手段。此修正对 is_flip=True 的所有怪兽自动应用（含主卡组和额外卡组中的 FLIP 怪兽）。若 C 另有 IGNITION_FROM_HAND 或 SS_SELF 等可绕过盖放的出场方式 → 仅对通常召唤路径的 ISD 应用修正（自身特召路径的 ISD=max(10.0,...) 不受影响），最终 ISD = max(tribute_isd × 0.75, ss_self_isd)。

**Spirit 怪兽 ISD 修正（P43新增·GAP-2修复）**：
若 C.is_spirit == True 或 C.inferred_spirit == True → ISD = ISD × 0.80（Spirit怪兽循环出场成本折扣）。Spirit怪兽的实际可出性比同级普通怪兽更低，因为：(1) Spirit怪兽在结束阶段必然回手，每次出场仅持续1回合；(2) 下回合需重新消耗通召权才能再次出场——3回合内占用3次通召权；(3) 若通召权被其他怪兽占用，Spirit怪兽只能留手等待下一回合；(4) 对手可在Spirit怪兽回手前将其破坏/除外，使其连1回合的价值都无法兑现（虽然这不影响"能不能出场"，但影响"出场后能否有效"——ISD衡量的是出场难度与有效出场预期的复合）。此修正比FLIP（×0.75）略宽松，因为：(a) Spirit怪兽可表侧攻击表示出场立即利用效果，无需等待（不像FLIP需盖放1回合）；(b) 回手后Spirit在手卡中是安全的（不消耗资源，不像FLIP盖放后被破坏是永久损失）；(c) Spirit的"循环使用"在长远来看是一种资源复用能力（每回合可重新出场利用效果），而FLIP一旦翻开就失去反转能力（除非被重新盖放）。但Spirit的通召权持续消耗使"长期可出性"仍低于普通怪兽。此修正对is_spirit=True或inferred_spirit=True的所有怪兽自动应用（含仪式灵魂怪兽如"灵魂鸟神-彦孔雀"——仪式怪兽ISD中此折扣应用在仪式ISD路径上）。若C另有IGNITION_FROM_HAND或SS_SELF等可绕过通召的出场方式 → 仅对通常召唤路径的ISD应用修正（自身特召路径的ISD不受影响），最终ISD = max(tribute_isd × 0.80, ss_self_isd)。注：此折扣与FLIP折扣互斥——同时满足FLIP和Spirit的卡极为罕见（目前无此类卡），若存在则取更严厉的折扣（min(0.75, 0.80)=0.75）

**P53-ARCH-9·SUMMON_RULE自身规则特召的ISD路径（主卡组特殊召唤怪兽·无分类特殊召唤）**：

对于满足以下条件的怪兽，使用独立的SUMMON_RULE_SELF ISD公式：
- `cannot_be_normal_summoned == True`（"这张卡不能通常召唤"）
- `monster_type` 非额外卡组类型（非FUSION/SYNCHRO/XYZ/LINK）
- 效果文本含SUMMON_RULE（"才能特殊召唤"）

此类怪兽的出场方式是OCG规则书中的"无分类特殊召唤"（分類のない特殊召喚）——既不是融合/同调/超量/链接/仪式召唤，也不是通常召唤，而是通过自身规则文本定义的特殊召唤手续。代表卡片：万物创世龙、究极封印神 艾克佐迪奥斯、毒蛇神 维诺米纳迦等。

```
ISD_summon_rule_self = clamp(
    3.0  # 基础分：特殊召唤怪兽的共同基准（不能通召）
    + summon_rule_cost_feasibility × 4.0  # 出场条件的可达性
    + tribute_accessibility × 3.0         # 解放素材可达性（若cost为解放型）
    , 1.0, 10.0
)
```

**summon_rule_cost_feasibility**：
- 从SUMMON_RULE的cost部分提取资源条件类型：
  - 若cost为COST_TRIBUTE_THRESHOLD（阈值型解放）→ feasibility基于N_expected估算：
    - N_expected ≤ 2 → feasibility=0.90（2只解放容易达成）
    - N_expected ≤ 4 → feasibility=0.55（4只解放难度中高）
    - N_expected > 4 → feasibility=0.25（5只以上极难）
    - 万物创世龙：N_expected=4→feasibility=0.55
  - 若cost为COST_BANISH_FROM_DECK_NAMED等→ feasibility基于D中目标卡密度（见P50-FIX-10）
  - 若cost为文本型（无具体数值）→ feasibility=0.50（默认，保守估计）
- tribute_accessibility 复用仪式ISD的素材可达性公式，但针对SUMMON_RULE场景：
  - 扫描D中怪兽的ATK+DEF分布以估算N_expected
  - 若D中有高ATK/DEF怪兽（≥2500）→N_expected可能降低→tribute_accessibility提高

**万物创世龙ISD示例**：
- summon_rule_cost_feasibility = 0.55（需约4只怪兽解放以达到ATK+DEF≥10000）
- tribute_accessibility = min(1.0, D中可解放怪兽数/10) × avg_stat_feasibility ≈ 0.6
- ISD = 3.0 + 0.55×4.0 + 0.6×3.0 = 3.0 + 2.2 + 1.8 = 7.0
- 此ISD=7.0反映"出场极其困难但仍理论可行"的定位（对比：通常召唤Lv4怪兽ISD≈9.0~10.0，仪式怪兽ISD≈8.0~9.5）

**与仪式怪兽ISD的区分**：
- 仪式怪兽：依赖特定仪式魔法卡（外部卡）→ ritual_spell_accessibility主导ISD
- SUMMON_RULE_SELF：依赖自身规则文本定义的cost条件→ summon_rule_cost_feasibility主导ISD
- 两者都"不能通常召唤"，但出场路径不同→ISD模型需各自独立公式

**P53-FIX-4·summon_rule_cost_ease（SUMMON_RULE成本的支援修正）**：

对于SUMMON_RULE涉及场上怪兽解放的场景，D中提供祭品支援的卡同样可以降低实际出场难度：

```
# === P53-FIX-4：SUMMON_RULE的tribute_ease修正 ===
summon_rule_cost_ease = min(1.0,
    0.15  # 基础值（比通常召唤tribute_ease的0.20更低，
          #   因SUMMON_RULE的解放通常无"代替祭品"类支援卡的通用设计）
    + 0.25 × (D中增加通召权的卡数 / 40)
    + 0.45 × (D中"可以作为N只解放"的卡数 / 40)
    + 0.55 × (D中能产生衍生物的卡的平均每回合衍生物产量 / 2)
    + 0.20 × (D中ATK≥2500怪兽数 / max(5, D中怪兽总数))
)
# effective_feasibility = summon_rule_cost_feasibility × (1 + summon_rule_cost_ease × 0.3)
```

**与通常召唤tribute_ease的正交性**：
- 通常召唤tribute_ease：降低上级召唤的祭品负担
- SUMMON_RULE cost_ease：降低SUMMON_RULE出场条件的解放负担
- 两者共享部分支援卡池，但SUMMON_RULE的基础值更低（0.15 vs 0.20），因为其解放设计上比上级召唤更严格

**P36新增·GAP修复：出场即自毁型怪兽 ISD 折扣**：
若 C 有 ON_SUMMON / ON_NORMAL_SUMMON 触发效果且效果原子含 DESTROY+OWN（即通常召唤成功时自身破坏），则 C 出场后立即离场，其在场的"可用性"为 0。ISD 计算的"卡出场后留在场上产生价值"的前提已不成立——此卡真正的"有效出场"需要通过效果②（在墓地触发的回收效果）来兑现。对满足此条件的怪兽：
```
self_destruct_on_summon_isd_penalty = 0.65  # ISD折扣系数
# 理由：出场→立即自毁的怪兽，其"在场价值"完全依赖另一个墓地触发效果来转化。
# 仅当墓地效果存在且可有效触发时，出场成本才"有价值"；否则出场是一次性的资源损失。
# 此折扣比 FLIP (×0.75) 更严厉，因为 FLIP 怪兽至少还留在场上（有防御功能），
# 而自毁怪兽上场后立即消失（连防御功能也没有）。

if C 有 self_destruct_on_summon 属性:
    if C 另有墓地触发效果（如 ON_DESTROYED 或 ON_SENT_TO_GY）:
        # 有墓地效果作为"出场价值的转化出口"→ 折扣部分减轻
        ISD = ISD × 0.80  # ×0.65 → 修正为 ×0.80（墓地效果部分弥补了出场后即离场的损失）
    else:
        # 无墓地效果 → 出场完全是一次性损失，ISD 严重折扣
        ISD = ISD × 0.65
```
此折扣在 ISD 计算的最末端应用（在 FLIP 修正之后），且与自身特召路径的 ISD 分开计算：
- 通常召唤路径 ISD（受折扣影响）= base_ISD × (0.80 或 0.65)
- 自身特召路径（SS_SELF等，不受此折扣影响，因为自跳出场不触发 ON_SUMMON 自身破坏）
- 最终 ISD = max(tribute_isd × self_destruct_discount, ss_self_isd)

**灵摆区放置修正**（P10/P15修复）：
若 C.monster_type == PENDULUM：
- 灵摆怪兽可从手卡直接放置到灵摆区（不占通召权、不进入连锁）
- PENDULUM_PLACEMENT_ISD = 9.5（类似魔法卡发动，但略低因对方灵摆刻度可挤压）
- ISD = max(base_ISD, PENDULUM_PLACEMENT_ISD)
- requires_normal_summon = False（灵摆区放置不占通召权）

**卡组修正因子**（通过扫描己方卡组 D 计算）：

**P39修复·P39-4：tribute_ease机会成本因子**

旧版 `tribute_ease` 下限为 0.5，意味着任何Lv5+怪兽的ISD最低为 7.0 + (10-7.0)×0.5 = 8.5——这暗示"出场相当容易"。但对于钢铁巨神像（ATK 1400 / Lv5）这样的卡：在完全没有祭品支援的卡组中，玩家必须牺牲一只场上怪兽（可能价值更高）来召唤它。这个"隐性机会成本"在 ISD=8.5 中被严重低估。

P39-4修复：(1) 下限从 0.5 降至 0.2；(2) 新增 `opportunity_cost_factor`——若D中怪兽的ICP中位数显著高于C.ICP，则tribute_ease额外折扣。

```
tribute_ease = min(1.0, 
    0.2  # P39-4：下限从0.5降至0.2，无支援时ISD最低=7.0+(10-7.0)×0.2=7.6
    + 0.3 × (D中能增加通召权的卡数 / 40)
    + 0.5 × (D中能代替1只祭品的卡数 / 40)  # "可以当作2只解放"
    + 0.7 × (D中能产生衍生物的卡的平均每回合衍生物产量 / 2)
)

# P39-4新增·隐性机会成本因子（仅适用于通常怪兽或低价值怪兽）
if C.monster_type == NORMAL and C.level >= 5:
    # 计算D中怪兽的ICP中位数（近似"牺牲一只场上怪兽"的机会成本）
    median_icp_in_D = median([card.icp_raw for card in D if card.card_type == MONSTER])
    if C.icp_raw < median_icp_in_D:
        # 自身价值低于D中怪兽中位数 → 祭品召唤"不值得"
        icp_deficit_ratio = (median_icp_in_D - C.icp_raw) / max(median_icp_in_D, 0.1)
        opportunity_discount = max(0.5, 1.0 - icp_deficit_ratio × 0.5)
        tribute_ease *= opportunity_discount
        # 示例：钢铁巨神像 ICP≈4.58, D中怪兽中位数若为6.0 → deficit=0.237 → discount=0.88
        # ISD = 7.0 + (10-7.0) × (0.2 × 0.88) = 7.0 + 3.0 × 0.176 = 7.53（旧版=8.5）
```

"增加通召权"文本模式：
```regex
(通常召唤外加上|在通常召唤之外|可以进行\d+次通常召唤|召唤(手续|条件)不需要)
```

"代替祭品"文本模式：
```regex
(可以作为\d只解放的代替|当作\d只(的)?解放|可以(把|将).*作为解放的代替|不需要解放|可以作为\d只的数量解放|可以作为\d只的(数量)?(解放|祭品))
```
**P24扩展·G14**：新增 `可以作为\d只的数量解放` 和 `可以作为\d只的(数量)?(解放|祭品)` 模式，捕获"娱乐伙伴 时事秀舞者"效果②中"这张卡可以作为2只的数量解放"等被动增益表述。匹配后：(1) 在 `tribute_ease` 中为该卡计入"可替代祭品"修正；(2) 若该卡自身有效果可将其特召上场（如 SS_SELF_FROM_HAND），则 D 中上级怪兽的 ISD 计算中可假设该卡在场时提供 2x 祭品供给

"衍生物产量"计算：
对 D 中每张卡，提取其 TOKEN 生成效果（见 3.2.1 E）的 token_count。使用中位数作为 representative。

```
ISD = base_score + (10 - base_score) × tribute_ease
```

最终 ISD clamp 到 [1, 10]。

**P37新增·出场后最小预期收益修正（通常怪兽覆盖修复）**：
当 ISD 计算的卡 ICP≈0（或极低）时，即使卡"能出场"，其实际"值得出场"的价值也极低。此修正将 EFF/ICP 的反馈引入 ISD：
```
# 若 C 的 ICP_raw（剔除费用后）< 1.0（即出场后几乎不产生价值）
if C.icp_raw_ex_cost < 1.0:
    # 出场后价值过低 → 降低"可出性"评估（不值得出）
    low_value_discount = 0.5 + 0.5 × (C.icp_raw_ex_cost / 1.0)  # 范围 [0.5, 1.0]
    ISD = ISD × low_value_discount
```
对「逆转之女神」(ICP≈3 不含祭品成本，icp_raw_ex_cost≈1 含祭品成本) → low_value_discount≈0.5+0.5×1.0=1.0（修正不生效）。
对更差的通常怪兽（如"白骨"：ATK 300/DEF 200/Lv1 → ICP极低）→ 修正生效，ISD 折扣明确。

**P38·G5再分析：Lv1专属路径已由SEARCH_ACC的通用范围匹配自然覆盖**

Lv1怪兽的「一对一」「汪分之一机会」等专属检索/特召卡，其效果在框架中被解析为带有 scope=LEVEL_EXACT(1) 的SEARCH/SS原子。SEARCH_ACC（§4.2）在扫描D中每张卡X时，通过 `范围匹配(C)` 通用机制检查X的效果scope是否覆盖C——若C.level==1且X的效果scope含LEVEL_EXACT(1)，则自动命中，searchability+=2.0~3.0。

同理，任何Lv2、Lv3...的专属支撑卡也会被同一条通用逻辑自动捕获。在ISD中单独加Lv1分支会破坏框架的通用性，且引入"高估特定等级"的偏好偏差。

> **原G5结论修正**：原分析认为"Lv1专属路径未建模"——但实际上SEARCH_ACC的范围匹配机制已泛型覆盖此场景，只是当时未在SEARCH_ACC文档中显式举例LEVEL_EXACT的scope匹配过程。Lv1不需要特殊处理。

**特殊召唤怪兽**（文本含"不能通常召唤"/"必须用...才能特殊召唤"）：
基础 ISD = 3.0，然后根据 D 中是否有满足召唤条件的卡来加分。

**P50-FIX-10·named_card_requirement_ISD_penalty（SUMMON_RULE中指定卡名费用对ISD的影响）**：
当SUMMON_RULE的出场条件涉及将特定卡名的卡除外/送墓/解放时（如"从手卡·卡组把1只「究极宝玉神 虹龙」除外"），ISD受限于D中是否存在目标卡。此约束是**卡组建设层面的硬约束**——若D中不投入目标卡，C完全无法出场：
```
# === P50-FIX-10 named_card_requirement_ISD_penalty ===
if C有SUMMON_RULE且SUMMON_RULE涉及指定卡名费用:
    target_card_name = extract_named_card_from_summon_rule(C)
    target_cards_in_D = [card for card in D if card.name == target_card_name]
    target_count = len(target_cards_in_D)
    
    if target_count == 0:
        # D中无目标卡→C完全无法出场
        named_card_ISD_penalty = -10.0  # ISD归零
    elif target_count == 1:
        # 仅1张→出场即永久损失该资源（该卡从D中被除外后无法再被检索/抽到）
        named_card_ISD_penalty = -2.0  # ISD大幅折扣
        # 额外：若目标卡被除外后自身有效果可回收→折扣减轻
        target_card = target_cards_in_D[0]
        if target_card有除外区回收/利用效果:
            named_card_ISD_penalty += 1.0  # 部分减免
    elif target_count >= 2:
        # ≥2张→出场后有备份，损失可控
        named_card_ISD_penalty = -0.5  # 轻微折扣
        if target_count >= 3:
            named_card_ISD_penalty = 0.0  # 3张几乎无损失风险
    
    ISD += named_card_ISD_penalty
```

**P50-FIX-7·same_archetype_field_conflict（字段互斥对ISD的影响）**：
当Card.field_slot_limits非空（字段存在数量锁，如"「罪」怪兽在场上只能有1只"），若场上已有同字段怪兽，第二只同字段怪兽的出场受冲突约束：
```
# === P50-FIX-7 same_archetype_field_conflict ===
if C.field_slot_limits is not empty:
    for each (arch, limit) in C.field_slot_limits.items():
        # 检查D中是否投入了其他同字段怪兽（可能同时在场产生冲突）
        same_arch_in_D = [X for X in D if arch in X.archetypes and X != C]
        if len(same_arch_in_D) > 0:
            # 存在冲突可能：若玩家先出了另一只同字段怪兽，C就无法出场
            # （或出场导致旧卡被规则送墓）
            conflict_probability = min(0.6, len(same_arch_in_D) / max(len(D), 1) * 3)
            # 冲突折扣：ISD乘以(1 - conflict_probability × 0.6)
            # 例：D中有2只其他「罪」怪兽，冲突概率≈0.15→ISD×0.91
            # 若D中全是同字段怪兽（字段纯卡组），冲突概率≈0.6→ISD×0.64
            same_archetype_field_conflict_penalty = 1.0 - conflict_probability * 0.6
            ISD *= same_archetype_field_conflict_penalty
            # 上限：不使ISD归零（至少可通过牺牲旧卡出场）
            ISD = max(ISD, 1.5)  # 保底ISD
```

**事件触发型特殊召唤 ISD 模型（Event-Driven ISD，P17修复）**：
对于出场方式依赖游戏事件（而非玩家主动发动或静态场上条件）的怪兽，使用独立的 event_driven_ISD 公式：

```
ISD_event = base_availability × P(event_occurs) × P(card_survives_until_event) × 10
```

**各因子定义**：

| 因子 | 默认值 | 说明 |
|------|-------|------|
| base_availability | 1.0 | 该卡在手卡的天然可用性（起手5张中至少有1张此卡的概率 ≈ 5/40 = 0.125，但可通过检索提升）。若有检索手段 → +0.3；若有字段检索 → +0.2 |
| P(event_occurs) | 见下文 | 触发事件在一局游戏中发生的概率 |
| P(card_survives_until_event) | 0.85 | 卡在手卡存活到事件发生的概率（可能被丢弃/除外/返回卡组等干扰）。若对手有手牌破坏手段 → ×0.7 |

**P(event_occurs) 量化表**（触发事件概率）：

| 触发事件 | P(event_occurs) | 说明 |
|---------|----------------|------|
| 同调召唤成功 | 0.40 | D 中有同调能力的卡越多越高。若 D 中同调相关卡 ≥ 5 张 → 0.60 |
| 融合召唤成功 | 0.35 | 依赖融合魔法/效果在 D 中的密度 |
| 超量召唤成功 | 0.45 | D 中同等级怪兽密度越高越高 |
| 链接召唤成功 | 0.55 | 门槛最低，最常见 |
| 仪式召唤成功 | 0.25 | 门槛最高 |
| 灵摆召唤成功 | 0.30 | 需两个刻度+手卡有对应等级怪兽 |
| 通常召唤成功 | 0.90 | 几乎每回合都会发生 |
| 特殊召唤成功（泛用） | 0.85 | 现代游戏王中极高概率 |
| 怪兽被破坏 | 0.70 | 一局中通常发生多次 |
| 卡被送去墓地 | 0.80 | 极高概率 |

**动态 P(event_occurs) 修正**（基于 D 扫描）：
- 扫描 D 中能制造该事件的卡数量 n_event_producers
- 若 n_event_producers ≥ 3 → P(event_occurs) = min(1.0, 基础概率 + 0.15)
- 若 n_event_producers == 0 → P(event_occurs) = 基础概率 × 0.3（该事件在此卡组中极不可能发生，ISD 大幅降低）
- 若 C 自身能制造该事件（如自身有效果可进行同调召唤）→ P(event_occurs) += 0.1

**示例：同调磁铁头 (ID:50702124)**：
- 触发事件：自己对同调怪兽的同调召唤成功
- base_availability = 1.0（起手概率，字段"同调"可被检索 → +0.2 = 1.2）
- P(event_occurs) = 0.40（同调召唤，若 D 中有 ≥5 张同调相关卡 → 0.60）
- P(card_survives) = 0.85
- ISD_event = 1.0 × 0.40 × 0.85 × 10 = 3.4（默认）
- 若 D 中同调密度高：1.0 × 0.60 × 0.85 × 10 = 5.1

对比：旧版若误判为 IGNITION_FROM_HAND → ISD = 10.0（严重高估）；正确的 ISD ≈ 3.4~5.1

**事件触发型 ISD 与 COND 的交互**：
- 事件触发型出场的"条件"不在 §4.3 COND 表中重复扣分（避免双重惩罚）
- 若同一张卡同时有事件触发路径和静态条件路径（如场上条件），取 max(ISD_event, ISD_cond)

**手卡诱发效果（手坑）**：
不需要上场即可使用 → ISD = 10.0（随时可用）。

#### 4.1.2 额外卡组怪兽

**P49-FIX-3·两段式出场路径（GY/BANISH激活卡专用）**：

当C的任一效果满足`activation_source ∈ {GY, BANISH}`时，C的"可出性"不是"上场即达成"，而是"上场→进目标区域→满足触发条件"的三阶段链条。框架引入两段式ACC建模：

```
# === P49-FIX-3 两段式ACC ===
if any(effect.activation_source in {GY, BANISH} for effect in C.effects):
    # 第一段：ISD_stage1 = 标准ISD（到场上），使用原有ISD_ED公式
    ISD_stage1 = material_availability × 10  # 标准出场难度
    
    # 第二段：gy_path_reachability = 从场上到目标区域的路径可达性
    # 评分体系（累加后归一化到0.30~1.00）
    gy_path_raw = 5.0  # 基础分：卡在场上"终有一天会进墓"的保底概率
    # 加分项
    if C自身有送墓/解放/破坏自身的效果: gy_path_raw += 6.0
    if C可作为链接素材: gy_path_raw += 5.0  # 玩家主动选择→近乎确定
    if C是调整怪兽: gy_path_raw += 4.0
    if C.atk is not None and C.atk < 1500: gy_path_raw += 2.5
    elif C.atk is not None and C.atk < 2000: gy_path_raw += 1.5
    elif C.atk is not None and C.atk < 2500: gy_path_raw += 0.5
    gy_path_raw += min(3.0, count_cards_in_D_that_can_send_to_gy(C) * 1.0)
    # 扣分项
    if C.monster_type in {FUSION, SYNCHRO, XYZ, LINK} and C.atk is not None and C.atk >= 2500:
        gy_path_raw -= 1.5  # 高ATK额外怪兽对手可能绕开送墓
    if C有"不会被战斗破坏"保护: gy_path_raw -= 4.0
    if C有"不会被效果破坏"保护: gy_path_raw -= 3.0
    # 归一化：raw∈[-∞,12] → [0.30, 1.00]
    gy_path_reachability = 0.30 + 0.70 * min(1.0, max(0.0, gy_path_raw / 12.0))
    gy_path_reachability = min(1.0, max(0.30, gy_path_reachability))
    
    # 两段合成：ISD = ISD_stage1 * gy_path_reachability
    ISD_ED = ISD_stage1 * gy_path_reachability
    # 示例（科尔奇卡）：raw=5.0(base)+5.0(Link)+2.5(ATK=200<1500)=12.5→reachability=1.0→ISD=9.5×1.0=9.5 ✅
    # 示例（仅保底的卡）：raw=5.0→reachability=0.30+0.70×0.417=0.592→ISD折损约40%
else:
    # 传统ACC模型：上场即达成
    ISD_ED = material_availability × 10
```

**gy_path_reachability 评分体系**（累加后归一化到0.30~1.00）：

| 因素 | 分值 | 说明 |
|------|------|------|
| 基础保底分 | +5.0 | 场上怪兽终将被去除/作为素材（战斗/效果/规则） |
| 自身有送墓/解放/破坏自身的效果 | +6.0 | 100%主动可控送墓 |
| 可作为链接素材 | +5.0 | Link召唤是游戏中最频繁的送墓路径 |
| 可作为同调素材（含调整） | +4.0 | 同调送墓可控 |
| ATK < 1500（极低→高概率被战破） | +2.5 | 对方回合几乎必定发生 |
| ATK 1500~2000 | +1.5 | |
| ATK 2000~2500 | +0.5 | |
| D中可送墓/破坏己方卡（每张+1.0，上限+3.0） | +0~3.0 | 己方主动控制 |
| 额外怪兽ATK ≥ 2500 | -1.5 | 对手可能用非破坏去除绕开送墓 |
| 有"不会被战斗破坏"保护 | -4.0 | 战破路径完全关闭 |
| 有"不会被效果破坏"保护 | -3.0 | 效果破坏路径关闭 |

**归一化公式**：`gy_path_reachability = 0.30 + 0.70 × min(1.0, max(0.0, raw / 12.0))`
- 满分12（自送墓+可Link+低ATK）→ 1.00
- 仅保底5.0 → 0.30 + 0.70×0.417 = 0.592
- 负分（极难送墓）→ floor 0.30

**对于activation_source=GY的卡（如科尔奇卡）**，gy_path_reachability通常接近1.0（因为Link怪兽天然可通过做更高Link值怪兽送墓，路径丰富且可控）。此模型主要惩罚的是"需要被对方特定方式送墓/除外"且无自送墓能力的卡。

```
ISD_ED = material_availability × 10

**P45新增·超量叠放召唤替代ISD路径（XYZ_CHANGE_PATH·GAP-12修复）**：

当卡片文本含"这张卡也能把自己场上的[N]阶「[字段]」超量怪兽叠放来超量召唤"或类似的"叠放召唤"替代出场方式时，ISD计算中需要新增替代路径：

```
# XYZ_CHANGE_PATH ISD计算
if card 有叠放召唤替代路径:
    ISD_XYZ_CHANGE = 9.5  # 极高出性——不需要凑素材等级，仅需场上已有符合条件的超量怪兽
    ISD_ED = max(material_availability × 10, ISD_XYZ_CHANGE)
    # 叠放召唤无需素材凑齐，出场门槛极低（≈ISD魔法卡级别）
```

此路径也适用于Rank-Up Magic类效果（升阶魔法），以及"以这张卡为超量素材来超量召唤"等指定素材形式。提取正则：`(叠放|重叠).{0,10}(超量召唤|XYZ召唤)` 或 `以.{0,10}作为超量素材(来|进行)超量召唤`。

**P54新增·FIX-4·USE_RESTRICTION与XYZ_CHANGE_PATH交互澄清**：

当C同时有USE_RESTRICTION（"不能作为超量素材"）和XYZ_CHANGE_PATH（"在上面重叠来超量召唤"）时，需澄清两者的交互关系。根据OCG规则：
- **"在上面重叠来超量召唤"（stack summon）不经过标准超量召唤流程**——宣言XYZ召唤→选择素材→送墓素材→叠放XYZ怪兽——因此"不能作为超量召唤的素材"的USE_RESTRICTION不适用
- XYZ_CHANGE_PATH的出场方式**绕过**了素材选择步骤：被叠放的怪兽保留在场上（作为"基座"），不被送墓，不被计入"素材"
- 因此：伽拉忒亚i的"不能作为超量召唤的素材"不阻止丁吉尔苏在伽拉忒亚i上stack summon

```python
def apply_use_restriction_with_xyz_change_exemption(C):
    """
    在ISD计算前检查USE_RESTRICTION是否影响XYZ_CHANGE_PATH。
    若受影响→从XYZ_CHANGE_PATH中豁免该限制。
    """
    for restriction in C.use_restrictions:
        if restriction.type == 'CANNOT_BE_XYZ_MATERIAL' and C.has_xyz_change_path():
            # XYZ_CHANGE_PATH（叠放召唤）绕过素材限制
            restriction.add_exemption('XYZ_CHANGE_PATH')
            # ISD_XYZ_CHANGE保持9.5高分不受影响
            # 仅标准XYZ素材路径（ISD_material）受限制影响
            
    # 同时检查反向：如果C是"被叠放"的目标（底下的怪兽）
    # 伽拉忒亚i作为被叠放基座时，其USE_RESTRICTION同样豁免
    for card_in_D in D:
        if card_in_D.has_xyz_change_path_targeting(C):
            for restriction in C.use_restrictions:
                if restriction.type == 'CANNOT_BE_XYZ_MATERIAL':
                    restriction.add_exemption('BEING_STACKED_BY_XYZ_CHANGE')
                    # 被叠放作为基座 ≠ 作为素材送墓

# 规则依据：OCG公式数据库裁定——
# "在上面重叠来超量召唤"的怪兽不是作为"超量素材"被使用，
# 而是作为"叠放目标"。两者在规则上不同。
```

**P45新增·仪式素材来源受限ISD修正（ritual_source_restriction·DIV-4修复）**：

当仪式召唤的素材来源被限定为"仅场上"时，ISD额外折扣：
```
if ritual_source == "ONLY_FIELD":  # 如"把自己场上的怪兽解放"（非"手卡·场上"）
    ISD_ritual *= 0.85  # 需场上先有怪，出场门槛更高
elif ritual_source == "HAND_AND_FIELD":  # 标准"手卡·场上"双来源
    ISD_ritual *= 1.0
```

**P45新增·Toon怪兽ISD/OBB机制（GAP-15修复）**：

Toon怪兽的特征：存在卡通世界时可直接攻击对方玩家（除非对方也控制卡通怪兽）；卡通世界被破坏时自身破坏。在ISD中：toon_dependency_discount = 0.85（需卡通世界在场才安全）；在OBB中：toon_direct_attack_bonus = 当对方无卡通怪兽时+0.5（直接攻击能力）。
```

`material_availability` ∈ [0, 1]，由以下因素决定：

**素材要求分析**：
从效果文本/召唤条件提取素材要求：

```
MaterialRequirement {
    min_monsters: int          # 最少怪兽素材数
    max_monsters: int | None   # 最多（如"1只以上"）
    specificity: float         # 素材精确度（0~1），对混合素材使用复合specificity（见§4.1.2.1）
    composite_specificity: float | None  # 混合素材的复合精确度（取瓶颈 × compact_penalty），若非混合素材则为None
    material_specificities: List[float]  # 每只素材的独立精确度列表（用于复合计算）
    requires_tuner: bool       # 是否需要调整（同调）
    requires_non_tuner: bool   # 是否需要非调整（同调·P27新增·GAP-1）
    requires_same_level: bool  # 是否需要同等级（超量）
    requires_extra_deck_monster: bool  # 素材必须是额外卡组怪兽（P27新增·ISSUE-5修复）
    required_monster_card_type: Enum | None  # 素材必须的具体怪兽卡类型（P27新增·ISSUE-5）：SYNCHRO/FUSION/XYZ/LINK/PENDULUM/RITUAL。当 requires_extra_deck_monster=True 且指定了类型时填充
    requires_field_spell: bool # 是否需要场地魔法
    archetype_restriction: str | None
    named_material: str | None # 指定素材卡名（如"青眼白龙"），复合适配存储第一个精确卡名约束
    named_materials: List[str] # 所有指定卡名素材列表（支持多个命名素材）
    at_least_one_must_match: ScopeCondition | None  # （新增）素材中至少有1只必须满足的约束（如"包含「科技属」调整的效果怪兽2只以上"中的至少1只必须是科技属调整怪兽）。与 archetype_restriction 不同：at_least_one 仅约束部分素材，其余可为任意
    atk_min: int | None        # 素材ATK下限约束（如"攻击力2500以上"）
    atk_max: int | None        # 素材ATK上限约束（如"攻击力1500以下"）
    def_min: int | None        # 素材DEF下限约束
    def_max: int | None        # 素材DEF上限约束
    level_min: int | None      # 素材等级下限约束
    level_max: int | None      # 素材等级上限约束
    extra_constraints: List[str] # 其他文本约束（无法结构化的条件，如"从额外卡组特殊召唤的怪兽"等）
    # === P56新增（FIX-6） ===
    summon_origin_constraints: List[ScopeCondition]  # P56-FIX-6：召唤起源约束（如"从额外卡组特殊召唤的怪兽"→SUMMON_ORIGIN:FROM_EXTRA_DECK）。与extra_constraints（字符串型兜底字段）的区别：summon_origin_constraints是结构化的ScopeCondition列表，可参与specificity计算和material_availability的定量估算。提取正则：`从额外卡组特殊召唤的怪兽`→SUMMON_ORIGIN:FROM_EXTRA_DECK；`从手卡特殊召唤的怪兽`→SUMMON_ORIGIN:FROM_HAND；`仪式召唤的怪兽`→SUMMON_ORIGIN:RITUAL_SUMMONED。素材specificity受SUMMON_ORIGIN约束的影响：FROM_EXTRA_DECK→quality×0.65（约65%的场上额外卡组怪兽是正规出场的），FROM_GY→quality×0.25。P56新增·ARCH-1/FIX-6
    relational_constraints: List[RelationalConstraint]  # 素材间关系性约束（如"相同种族""属性不同""等级合计为X"等）
}
```

`specificity` 计算（静态默认值，若 D 可用则替换为动态值）：
- 素材要求精确卡名 → 0.1（极难凑）
- 素材要求字段 → 0.3
- 素材要求种族+属性 → 0.5
- 素材要求种族（仅种族约束，无属性/字段限定）→ 0.55 | **P28新增·GAP-3修复**：纯种族约束介于"种族+属性"(0.5)和"种族或属性"(0.6)之间。仅按种族筛选（如"机械族怪兽2只"），不含属性的二级过滤。类似单维度约束的宽松版本 |
- 素材要求种族或属性 → 0.6
- 素材要求"N星怪兽×M"且等级N为固定值 → 0.75（比"任意怪兽"窄，比"字段"通常宽）
  **P35新增·ISSUE修复**：min_monsters数量折扣——对超量素材行，min_monsters（素材数量M）直接影响出场难度。M=2是超量怪兽的标准门槛（大多数Rank 3-4 XYZ怪兽需要2只素材），M≥3则显著提高了场面资源要求（需凑齐3只同等级怪兽）。修正规则：
  - M=2（标准门槛）→ 不额外折扣（specificity维持原值）
  - M=3 → specificity × (2/3) ≈ ×0.667（需要多1只同等级怪兽，资源门槛约+50%）
  - M=4 → specificity × (2/4) = ×0.50（极少见的4素材超量，资源门槛极高）
  - M≥5 → specificity × (2/M)，下限×0.25（理论极值，如5素材超量）
  - 此折扣在等级密度分化修正**之后**叠加：`final_specificity = static_specificity × level_density_factor × (2 / max(min_monsters, 2))`
  - 对融合/链接/同调怪兽的素材数量折扣同理适用（min_monsters > 2 时统一应用），因为这些召唤方式同样需要更多场面资源
  **P30新增·ISSUE-3 等级密度分化修正**：固定等级约束对所有等级默认统一为 specificity=0.75，但不同等级的怪兽在全卡池中的密度差异显著。低等级（Lv1-2）怪兽在全卡池中占比约8~10%，远低于中等级（Lv3-4，约 40~50%）和高等级（Lv5+，约 35~40%）。因此"1星怪兽×2只以上"比"4星怪兽×2"的实际出场难度更高——卡池中可用的 Lv1 怪兽更少、更难凑齐2只。修正规则：
  - Lv1：specificity ×0.85（0.75→0.6375）。等级1怪兽极少（约5~8%），凑齐2只同名星级的难度显著高于Lv4
  - Lv2：specificity ×0.92（0.75→0.69）。等级2怪兽略多于Lv1（约8~12%）
  - Lv3：specificity ×0.97（0.75→0.7275）。等级3怪兽密度接近中位值
  - Lv4：specificity ×1.0（0.75→0.75，不变）。等级4是"最拥挤"的等级带，怪兽数量最多
  - Lv5+：specificity ×1.02（0.75→0.765）。高等级怪兽虽数量少，但上级怪兽常带有自身特召能力（降低了凑素材难度）
  - 此修正在动态 density 计算（基于 D 中符合等级约束的怪兽密度）之后叠加——即：`final_specificity = static_specificity × level_density_factor × (1 + 0.5 × min(density_in_D, 1.0))`
  - level_density_factor 基于固定等级 N 的全局卡池占比估计（非依赖 D 数据，因 D 的等级分布可能歪曲真实密度）
- 素材要求"N星以上/以下怪兽"（等级范围约束） → 0.85（范围更宽）
- 素材要求"任意怪兽" → 1.0
- 要求"N只以上怪兽" → 0.7 × (1 - 0.1×(N-2))。**当 N 不确定时（如"2只以上"）**：取 N = floor((min_monsters + 典型上限) / 2) 作为平均指导值。若 max_monsters=None → 取典型上限 = min_monsters + 2（如"2只以上"→N=3, specificity=0.7×(1-0.1)=0.63）。若 max_monsters 已指定 → N = ceil((min+max)/2)
- 素材要求"同调怪兽+同调怪兽"等额外怪兽作为素材 → 0.2（极难凑，需先出其他额外怪兽）
- 素材要求"同调怪兽1只以上"等单一额外卡组怪兽作为素材（P27新增·ISSUE-5修复）→ 0.35（阶跃式素材要求——玩家必须先同调/融合/超量/链接召唤出1只符合类型的额外卡组怪兽，才能将其作为素材出此卡。strictly 低于纯字段(0.3)但高于"任意怪兽"(1.0)。`requires_extra_deck_monster=True` 触发此特异性。若同时有字段约束（如"「字段」同调怪兽1只以上"）→ 复合 specificity = 0.30（字段）×0.85（同调怪兽约束）=0.255，再取 min(0.255, 0.35) = 0.255）
- 素材要求"包含字段X的怪兽"（素材中至少1只属于字段X） → 0.5（比纯字段宽，比任意窄）
- 素材要求"包含X的调整的效果怪兽"（素材中至少1只满足X+调整+效果怪兽，其余可任选） → 0.35（至少1只有三重约束，但其余自由，综合难度介于字段(0.3)和任意怪兽(1.0)之间）
  - **at_least_one_must_match 的特殊特异性计算**：
    - at_least_one_spec = 该约束自身的 specificity（如"字段+调整+效果怪兽"= 多重 AND 复合取 min×0.85²）
    - free_slot_spec = 1.0（自由素材为任意怪兽）
    - composite_specificity = at_least_one_spec × 0.5 + free_slot_spec × 0.5（至少要1只满足约束 + 其余任意，取加权平均）
    - 例如「科技属」调整(0.3) + 效果怪兽(0.75) → AND复合 ≈ 0.3 × 0.85¹ = 0.255，混合 specificity = 0.255 × 0.5 + 1.0 × 0.5 = 0.628
    - 提取正则：`包含「([^」]+)」调整的效果怪兽` / `包含.{0,10}调整.{0,10}效果怪兽`

**P48新增·融合ISD素材约束细化与融合魔法可达性（GAP-11/GAP-12修复）**：融合怪兽的ISD不仅取决于素材specificity，还需考虑：(1) 精确卡名素材惩罚——每张指定卡名素材ISD-1.0（从effect_text前段素材行提取「」括号数）；(2) 字段约束素材惩罚——每张字段约束素材ISD-0.5；(3) 素材总数惩罚——素材≥3时每多1张-0.8。同时检测D中是否有融合手段：(a) 有FUSION_SUMMON原子的效果卡→+0.3/张；(b) 有含"融合"关键词的卡→+0.5。融合魔法可达性bonus上限1.5。详见代码acc.py中`_calculate_isd`的FUSION分支 |

**P48新增·额外卡组出场成本计入EFF（GAP-18/INFRA-6修复）**：额外卡组怪兽（融合/同调/超量/链接）的EFF分母中计入隐性成本：(1) 素材消耗基础成本2.5（至少2张素材≈2.5手卡资源）；(2) 卡位机会成本0.3（1/15额外卡组位占用）。合计额外成本+2.8计入EFF分母，降低额外卡组怪兽的"性价比"评分——反映"需要投入主卡组资源+额外卡组卡位"的隐性门槛 |
- 素材要求"攻击力2500以上"（ATK范围约束）→ 0.80（比等级范围略窄，高ATK怪兽数量少于低ATK）
- 素材要求"攻击力X以下"（ATK范围约束）→ 0.90（低ATK怪兽更多，范围更宽）
- 素材要求"守备力X以上/以下" → 类比 ATK 范围，0.85~0.90

**动态 specificity 修正**（基于 D 中符合条件的怪兽密度）：
当 D 可用时，对非精确卡名的素材约束做密度修正，使 specificity 更符合实际卡组环境：

```
# 对于 种族/属性/等级/ATK 范围等全局约束：
qualifying_count = 统计 D 中满足该约束的怪兽数量
total_monsters_in_D = D 中怪兽卡总数
# 密度越高的约束越宽（specificity 上调）
density = qualifying_count / max(total_monsters_in_D, 1)
# 密度调整：若 D 中 80% 怪兽都满足约束 → 约束极宽松
dynamic_specificity = static_specificity × (1 + 0.5 × min(density, 1.0))
# 上限：static_specificity × 1.5（即最高放松 50%）
# 下限：static_specificity（不会因密度低而更严，保留静态值作为最差情况）

# 对于字段约束：
arch_count = 统计 D 中属于该字段的怪兽数量
# 字段怪兽密度越高 → 更容易满足
arch_density = arch_count / max(total_monsters_in_D, 1)
dynamic_specificity = static_specificity × (1 + 0.4 × min(arch_density, 1.0))
# 上限：static_specificity × 1.4

# 示例：影依卡组中"光属性怪兽"仅占 5/30 ≈ 0.17 → density=0.17
# dynamic_specificity = 0.80 × (1 + 0.5 × 0.17) = 0.80 × 1.085 = 0.868
# 相比静态值 0.80，略微收紧（因为 D 中光属性怪兽密度低，光属性素材实际上更稀有）
# 注意：此例中 density 低导致 specificity 仍接近原值，体现"非字段相关属性在 D 中掺杂"的额外稀缺性
```

**素材筛选特定来源的额外加成**：
- 若素材可以从卡组直接送墓（如"从卡组把融合素材送去墓地"）→ material_reachability 额外 +0.5（不需抽到素材手）
- 此加成已在 §4.1.2.2 素材可达性中通过 召唤方式可用性 +0.5（接触融合类）体现

**素材间关系性约束（RelationalConstraint）**：

当素材要求不是独立约束而是素材之间的关系时（如"相同种族而属性不同的怪兽×2"），使用 RelationalConstraint 结构建模：

```
RelationalConstraint {
    constraint_type: Enum
    # RELATION_SAME_RACE（种族相同）
    # RELATION_DIFFERENT_ATTRIBUTE（属性不同）
    # RELATION_SAME_ATTRIBUTE（属性相同）
    # RELATION_DIFFERENT_RACE（种族不同）
    # RELATION_SAME_LEVEL（等级相同）
    # RELATION_LEVEL_SUM_EQ（等级合计 = X）
    # RELATION_LEVEL_SUM_GE（等级合计 ≥ X）
    # RELATION_LEVEL_SUM_LE（等级合计 ≤ X）
    # RELATION_ATK_SUM_GE（攻击力合计 ≥ X）
    sum_value: int | None     # 合计值（用于 LEVEL_SUM_* / ATK_SUM_* 等含数值的约束）
}
```

**关系性约束对 specificity 的影响**：
- 关系性约束（如"相同种族"）不能简单等同于独立约束（如"必须是战士族"）
- "相同种族"：两只怪兽可以是任意种族（只要相同），候选空间远大于"必须是战士族"
- "属性不同"：两只怪兽属性不能相同，缩小了候选组合（若第一只是光属性，第二只不能是光）
- 计算方式：先忽略关系性约束，分别计算每只素材的 specificity（对"任意怪兽"即 1.0），再应用关系性约束折扣：
  - RELATION_SAME_RACE → 总 specificity × 0.70（"只要同种族"比"指定种族"宽松约30%）
  - RELATION_DIFFERENT_ATTRIBUTE → 总 specificity × 0.75（"属性不同"缩小组合空间约25%）
  - RELATION_SAME_ATTRIBUTE → 总 specificity × 0.65
  - RELATION_LEVEL_SUM_EQ → 总 specificity × 0.60（等级合计精确约束，更窄）
  - RELATION_LEVEL_SUM_GE / LE → 总 specificity × 0.75
  - 多个关系性约束同时存在 → 乘数累乘（如"相同种族"+"属性不同" → ×0.70×0.75 = ×0.525）

**示例（至爱英雄 火焰翼侠）**：
- 素材：相同种族而属性不同的怪兽×2
- 每只素材单独 specificity = 1.0（任意怪兽）
- 关系性约束折扣 = 0.70（同种族）× 0.75（属性不同）= 0.525
- 最终 static_specificity = 1.0 × 0.525 × 0.95(compact_penalty, n=2) = **0.499**
- 对比：若错误地当作"指定种族×2"计算 → specificity = 0.80 × 0.95 = 0.76（低估了素材凑齐难度约35%）

### 4.1.2.1 混合精确度素材的复合 specificity 计算

当素材要求包含多个独立约束（如"「阿不思的落胤」＋攻击力2500以上的怪兽"），即多个素材各自有不同的精确度时，使用以下复合计算方法：

```
# 1. 对每只素材分别计算其单独的 specificity_i
素材1: 「阿不思的落胤」（精确卡名） → spec₁ = 0.1
素材2: 攻击力2500以上的怪兽（ATK范围） → spec₂ = 0.80

# 2. 复合 specificity 取瓶颈（最窄的素材是瓶颈）
composite_specificity = min(spec₁, spec₂, ..., specₙ) × compact_penalty

# 3. 紧凑惩罚（素材越多越难凑齐所有素材同时可用）
compact_penalty = 0.95^(n-1)  # n = 素材组合数
# 例：n=2 → 0.95^(1) = 0.95
#     n=3 → 0.95^(2) = 0.9025

# 4. 对于混合类型约束（如既有精确卡名又有ATK范围），
#    每种约束类型需对应 MaterialRequirement 中的独立字段：
#    - named_material 存储精确卡名
#    - atk_min / atk_max 存储 ATK 范围
#    - level_min / level_max 存储等级范围
```

**示例计算（灰烬龙 落胤龙）**：
- 素材1 specificity = 0.1（精确卡名）
- 素材2 specificity = 0.80（ATK ≥ 2500）
- composite = min(0.1, 0.80) × 0.95 = **0.095**

**MaterialRequirement 结构扩展**（支持非名称约束的素材条件）：
- 从素材文本中提取等级/阶级数字：`(\d+)星怪兽` → 该数字 N 为指定等级
- 若素材同时包含等级范围（如"等级4以下的怪兽×2"）→ 使用"等级范围约束"规则 specificity = 0.85
- 若素材为固定等级（如"3星怪兽×2"）→ 使用"固定等级约束"规则 specificity = 0.75
- 若素材无等级约束（如"怪兽×2"）→ 按"任意怪兽"规则 specificity = 1.0

**单素材多约束的复合 specificity 计算（P21修复·新增）**：

当单个素材包含多个约束维度（如"5星以上的暗属性怪兽"同时有等级范围+属性约束），使用以下法则：

```
# 单素材内的 AND 约束复合规则（与 scopes_groups 的 AND 规则对齐）
single_material_specificity = min(各约束维度的 specificity) × 0.85^(k-1)
# 其中 k = 该素材的约束维度数
#
# 示例："5星以上的暗属性怪兽"
#   LEVEL_GTE specificity = 0.85
#   ATTRIBUTE specificity = 0.80
#   k = 2（两个约束维度）
#   single_material_specificity = min(0.85, 0.80) × 0.85^(2-1) = 0.80 × 0.85 = 0.68
#
# 区别于多素材的 compact_penalty（0.95^(n-1)）：
#   单素材内的 AND 约束更窄（multiple AND conditions narrowing the same card pool），
#   因此使用更激进的折扣 0.85^(k-1)
#   而多素材组合中不同素材池互不重叠，瓶颈效应被 0.95^(n-1) 温和建模
```

**完整 composite_specificity 计算流程**：
```
# 步骤1：对每只素材，计算其单素材 specificity（处理单素材内多约束）
spec1 = single_material_specificity(素材1)
spec2 = single_material_specificity(素材2)
# ...

# 步骤2：多素材复合（取瓶颈 × 紧凑惩罚）
composite_specificity = min(spec1, spec2, ..., specN) × 0.95^(N-1)
```

**完整示例（娱乐伙伴 机炮食尸鬼）**：
- 素材1：「娱乐伙伴」怪兽（字段约束，k=1）→ spec1 = 0.30
- 素材2：5星以上的暗属性怪兽（等级+属性，k=2）→ spec2 = min(0.85, 0.80) × 0.85^(1) = 0.68
- N = 2（两个素材）
- composite = min(0.30, 0.68) × 0.95^(1) = 0.30 × 0.95 = **0.285**

**召唤方式可用性分析**：
扫描 D 中所有卡，判断：

1. **融合怪兽**：D 中是否有融合魔法/效果？
   - 有"融合"字段魔法 → +0.4
   - 有能检索融合魔法的卡 → +0.2
   - 有"接触融合"能力的卡 → +0.5（不依赖融合魔法）
   - 自身有"把自己场上...送入墓地...从额外卡组特殊召唤（视为融合召唤）"→ availability = 1.0

2. **同调怪兽**：D 中是否有调整怪兽？
   - 有调整怪兽 且 其等级+非调整等级 能凑出目标等级 → 每种组合 +0.05（上限+0.5）
   - 有能从卡组/手卡拉出调整的卡 → +0.1 each

3. **超量怪兽**：D 中同等级怪兽的密度？
   - 对每个等级 L，计算 D 中级 L 的怪兽数量。若目标 Rank = L 且 count(L) ≥ 3 → +0.3
   - 有"叠光"类效果的卡（如"在自己场上1只超量怪兽上重叠进行超量召唤"）→ +0.4

4. **链接怪兽**：D 中能轻易产场值的卡？
   - 计算 D 中所有卡的"单卡产场值"（SS + TOKEN），取中位数。若中位数 ≥ 2 → +0.3；≥ 3 → +0.5

### 4.1.2.2 素材可达性（Material Reachability）

对于额外卡组怪兽，除了检查 D 中是否有融合魔法/调整怪兽/同等级怪兽（召唤方式可用性）之外，还需分析素材本身的检索/出场难度：

```
material_reachability = 0

# 1. 命名素材可达性
for each named_material in requirements.named_materials:
    for each X in D:
        if X.name == named_material:
            # 该素材在卡组中，进一步检查其 ISD（是否容易出场/上手）
            material_reachability += 1.0
        if X 能检索 named_material:
            material_reachability += 1.5  # 可检索比直接投入更好
    # 若该命名素材自身可从卡组被检索
    if named_material 在 D 中被 ≥1 张卡检索:
        material_reachability += 2.0

# 2. ATK范围素材可达性
if requirements.atk_min is not None or requirements.atk_max is not None:
    qualifying_count = 0
    for each X in D where X.card_type == MONSTER:
        atk = X.atk if X.atk != "?" else 1500
        if (atk_min is None or atk >= atk_min) and (atk_max is None or atk <= atk_max):
            qualifying_count += 1
    # 归一化：有 ≥3 张合格的ATK范围怪兽 → 等于"容易凑足"
    ratio = qualifying_count / max(len([c for c in D if c.card_type == MONSTER]), 1)
    material_reachability += min(3.0, qualifying_count) * 0.5  # 最多+1.5

# 3. 字段素材可达性
if requirements.archetype_restriction is not None:
    arch_count = count_cards_with_archetype(D, requirements.archetype_restriction)
    material_reachability += min(2.0, arch_count * 0.4)

# 4. 种族/属性约束素材可达性
# （类似逻辑，扫描D中符合条件的怪兽密度）

# 标准化到 [0, 1] 贡献
material_reachability_normalized = clamp(material_reachability / 5.0, 0, 1)
```

**素材可达性对 ISD_ED 的贡献**：
```
# 扩展的 material_availability 公式
material_availability = 
    (specificity × 0.3 + summon_method_availability × 0.4 + material_reachability_normalized × 0.3)
    × (1 if 该卡有自己的特殊召唤手段 else 0.5)  # 收紧：从 0.8 改为 0.5
    × (1 if 该卡无SUMMON_RULE约束 else 1.0)  # SUMMON_RULE已在specificity和material_reachability中体现

# 若该卡有 SUMMON_RULE 效果（如"这张卡用融合召唤才能从额外卡组特殊召唤"），
# 则所有替代出场路径（如"从额外卡组特殊召唤1只怪兽"的泛用卡）均被禁用。
# 该约束已在上述公式中通过以下方式体现：
#   1. SPECIFICITY 中已考虑召唤方式限制（如融合怪兽默认低specificity）
#   2. 替代出场路径的 material_availability 公式中 ×0.5 比常规 0.8 更严格
```

素材可达性的引入意味着：即使 D 中有融合魔法（召唤方式可用性高），但若素材本身极难上手/出场（如需要精确卡名的怪兽而 D 中无检索手段），ISD_ED 也会相应降低。

若扫描后 D 中完全无法满足召唤条件 → material_availability = 0 → ISD = 0（该卡在此卡组中无法使用）。

**灵摆怪兽**：
需同时考虑：
- 作为怪兽的 ISD（同主卡组怪兽或灵摆召唤的可出性）
- 作为灵摆卡（放置在灵摆区）的 ISD：PENDULUM_PLACEMENT_ISD = 9.5（从手卡直接放置到灵摆区，不占通召权，类似于魔法卡发动。略低于10.0因为会被对方灵摆刻度挤压）
- 取两者较高值作为 ISD：`ISD = max(base_ISD, PENDULUM_PLACEMENT_ISD)`
- 在 EFF 的 requires_normal_summon 判定中，若能通过 PENDULUM_PLACEMENT 路径出场 → requires_normal_summon = False

灵摆召唤的可出性 = 0.7（基础）+ 0.3 × (D中有灵摆刻度能凑出目标等级的灵摆卡数 / D中灵摆卡总数)。

#### 4.1.3 魔法卡

多数魔法卡 ISD = 10.0（直接发动，无特殊要求）。

**仪式魔法**除外：
- ISD = 6.0（需要仪式怪兽在手/场 + 凑齐解放素材）
- 若 D 中有能检索仪式魔法/仪式怪兽的卡 → +1.0 each（上限+3.0）

**场地魔法**：ISD = 9.5（可直接发动，但会被对方场地顶掉）。

**速攻魔法**：ISD = 9.0（通常只能在自己回合发动，但盖放后可在对方回合发动）。

**隐式发动条件修正（P20修复·新增·§4.1.3.1）**：
部分魔法/陷阱卡的效果文本中未显式写"自己场上有...的场合才能发动"（ON_ACTIVATION_CONDITIONAL），但其效果的作用对象隐含着"需要特定区域有卡"的前提。例如"双方的灵摆区域的卡全部破坏"——若双方灵摆区均无卡，发动此卡将破坏0张，等于空发亏1张卡而无收益。

检测规则：
1. 检查效果的前段操作是否指定了特定目标区域（如"灵摆区域"、"主要怪兽区域"等）
2. 若指定了区域且操作是破坏/去除/弹回，推断隐式条件："该区域至少需要1张卡"
3. 隐式条件扣分 = -2.0 + P(该区域有卡) × 1.5
   - P(灵摆区域有卡) = 0.35（仅灵摆卡组使用灵摆区，且不是每局都有卡在灵摆区）
   - P(场上有怪兽) = 0.90（几乎每局都有）
   - P(双方场上有怪兽) = 0.80
4. ISD_adjusted = base_ISD × (1 - 0.2 × (1 - P(区域有卡)))
   - 例：P=0.35（灵摆区）→ ISD × 0.87（折扣约13%）
   - 此折扣在 COND 中也有对应扣分：隐式条件扣分 = -1.5 + P(区域有卡) × 1.5

**"对手卡组类型依赖"的专项评分（P20修复·§4.1.3.2）**：
部分卡片本质是"针对性科技卡"（如"摇晃的目光"是灵摆内战神器、对非灵摆卡组废纸），但框架除 MAT 外的所有维度都假定 D 中生效。针对此类卡，在 ISD 中引入适用范围折扣：

```
relevance_scope_discount = 1.0

# 检测效果是否仅对特定卡组类型有效
if C 的效果仅在特定zone（如灵摆区）操作:
    # 灵摆区操作 = 仅在灵摆卡组对局中有价值
    pendulum_relevance = D中灵摆怪兽占比 × 0.6 + (1 - 对手非灵摆时此卡无用概率)
    relevance_scope_discount = min(1.0, 0.5 + pendulum_relevance)
    # 默认：0.5（50%对局有用，50%对局无用）
    # 若 D 是灵摆卡组：pendulum_relevance ≈ 1.0 → discount ≈ 1.0（不折扣）
    # 若 D 是非灵摆卡组：pendulum_relevance ≈ 0.0 → discount ≈ 0.5（大幅折扣）

ISD = base_ISD × relevance_scope_discount
```

此折扣不仅影响 ISD，也在 ICP 中通过 symmetry_multiplier 和隐式条件折扣得到部分反映（双方对称破坏的己方代价已在 owner 维度中扣减）。

#### 4.1.4 陷阱卡

基础 ISD = 7.0（需要盖放一回合才能发动）。

**情境触发式陷阱的 ISD 微分调整**：

并非所有通常陷阱的 ISD 都固定为 7.0。根据触发条件的苛刻程度，在基础值上做以下修正：

| 触发条件类型 | ISD 调整 | 说明 |
|-------------|---------|------|
| 泛用反击/无效类（可在对方大部分操作时发动）| +1.5 | 如"神之宣告"类：几乎总能找到发动时机，实际 ISD 接近 8.5 |
| 通常陷阱触发条件为 ON_ANY（可从手卡/场上任意发动）| +1.0 | 灵活性强 |
| 战斗阶段触发（ON_ATTACK_DECLARED, ON_BATTLE_DAMAGE 等）| -0.5 | 需要对方进行战斗操作 |
| 伤害步骤触发（ON_DAMAGE_STEP 及其子阶段）| -1.0 | 极窄窗口，对方可能不进入伤害步骤或不攻击 |
| 仅对方回合触发（trigger_constraint == OPPONENT_TURN）| -0.5 | 窗口缩小到对手回合 |
| 仅自己回合触发（trigger_constraint == OWN_TURN）| -0.3 | 窗口缩小到自己回合 |
| 复合触发（AUTO_APPLY_FLAG_THEN_TRIGGER）| -1.5 | 需要两个事件连续满足，实际可达性更低 |
| 含额外场上条件（CONDITIONAL_IGNITION / ON_ACTIVATION_CONDITIONAL）| -1.0 | 需要额外满足场上条件 |
| 含 TriggerConstraint 的任何约束 | -0.3 / 约束 | 每个 TriggerConstraint 使窗口收窄 |

修正后 ISD = clamp(base + adjustments, 3.0, 10.0)。

（续下）

**原有修正**（叠加在上述情境修正之上）：

| 修正 | ISD 调整 |
|------|---------|
| 有"可以从手卡发动" | ISD = 10.0（同手坑） |
| 有"这张卡发动的回合自己不能..." | ISD -= 1.0（自肃惩罚） |
| 是"反击陷阱" | ISD += 1.0（Spell Speed 3） |
| 永续陷阱 | ISD += 0.5（留在场上持续影响） |

### 4.2 检索可达性（SEARCH_ACC）

扫描己方卡组 D 中除 C 外的每张卡 X，判断 X 是否能从卡组调出 C：

**P45新增·SEARCH_ACC卡片类型scope精确匹配（GAP-5修复）**：
当某卡的检索scope限定为特定卡片类型时（如"把1只「巳剑」怪兽加入手卡"中的"怪兽"限定），SEARCH_ACC在匹配时需检查目标卡片C的card_type是否在scope允许的范围内。若scope含 CARD_TYPE:"怪兽" 或 MONSTER_CARD_TYPE 约束 → 仅怪兽卡可被匹配；若scope含 "卡"（无"怪兽"限定）→ 魔法·陷阱·怪兽卡均可被匹配。示例：巳剑之勾玉（SPELL）不能被"巳剑怪兽"scope的检索卡检索（如麁正效果①），但可被"巳剑卡"scope的回收卡回收（如草那艺效果①）。在SEARCH_ACC计算中，只有scope允许的card_type的卡才计入searchability得分。

```

**额外卡组怪兽的独立检索/召唤可达性**（Extra Deck Accessibility, EDA）：

对于 card_type == MONSTER 且 monster_type ∈ {FUSION, SYNCHRO, XYZ, LINK} 的额外卡组怪兽，其可达性路径与主卡组怪兽完全不同。以下独立计算：

```
EDA = 0

for each X in D (X ≠ C):
    for each effect in X.effects:
        # 直接从额外卡组特殊召唤（无视正规手续）
        if effect 能从额外卡组特殊召唤怪兽（source_locations 含 EXTRA_DECK）:
            if 范围匹配(C):  EDA += 3.5  # 最高价值：绕过正规出场
        
        # 从额外卡组加入手卡（如字段检索含额外怪兽）
        if effect 能将卡从额外卡组加入手卡:
            if 范围匹配(C):  EDA += 2.5
        
        # 字段检索（同一字段的检索卡通常能检索额外卡组怪兽）
        if effect 为 SEARCH_ARCHETYPE:
            if C 属于该字段:  EDA += 1.5
        # （ISSUE-6澄清）对额外卡组怪兽：SEARCH_ARCHETYPE的+1.5贡献语义是"间接帮助凑齐融合/同调/超量/链接素材"，
        # 而非"直接检索C自身到手上"。在DATA可用时，此贡献应校准为 TO 中的"素材供给协同"而非 SEARCH_ACC 的直接检索。
        # 若D不可用 → 保留+1.5作为保守乐观估计（默认假设字段检索卡能间接帮助C出场）
        
        # 素材凑齐便利度（仅对 C 所需素材类型）
        # 如 C 需要 2 只 Lv.3 怪兽，D 中能产出/检索 Lv.3 怪兽的卡 → 间接提升可达性
        if C.monster_type == XYZ and C.rank is not None:
            if X.level == C.rank and X 能被通常召唤/特召上场:
                EDA += 0.3  # 每张可用的同等级怪兽提升可达性
        if C.monster_type == SYNCHRO:
            if X.is_tuner and X 的等级能与 D 中某卡凑出 C 的等级:
                EDA += 0.3
```

**EDA 标准化**：EDA = min(10, EDA / (deck_size / 40) × 5)

在 SEARCH_ACC 中整合 EDA：
- 若 C 是主卡组怪兽 → SEARCH_ACC 使用主卡组检索逻辑（原逻辑）
- 若 C 是额外卡组怪兽 → SEARCH_ACC = max(主卡组逻辑结果, EDA)（取两条路径的最优可达性）
- 例外：若 C 的 monster_type == PENDULUM 且可同时作为怪兽和灵摆刻度 → 取两者较高值

**主卡组怪兽检索逻辑**（保持原样）：

```
searchability = 0

for each X in D (X ≠ C):
    for each effect in X.effects:
        if effect 能将卡从卡组加入手卡:
            if 范围匹配(C):  searchability += 2.0  # 精确检索上手
        if effect 能将卡从卡组特殊召唤:
            if 范围匹配(C):  searchability += 3.0  # 直接从卡组拉到场上
        if effect 能将卡从卡组送去墓地:
            if 范围匹配(C):  searchability += 0.5  # 堆墓（需后续苏生，价值打折）
```

**范围匹配算法**（支持复合 scopes 的 AND 匹配）：

> **P38·G5澄清**：SEARCH_ACC的范围匹配是泛型机制——当D中有「一对一」（scope: LEVEL_EXACT(1) + source: DECK + output: SS），任何Lv1的怪兽C匹配 `LEVEL_EXACT(1)` → searchability+=3.0。同理，「汪分之一机会」（scope: LEVEL_EXACT(1) + search to hand）→ searchability+=2.0。Lv2~Lv12的专属支撑卡也走同一条匹配路径，无需逐等级硬编码分支。原分析G5误认为"Lv1专属路径未建模"，实际是当时未在文档中显式展示LEVEL_EXACT scope在SEARCH_ACC中的匹配过程。

```
def matches(card_in_deck, scopes_groups: List[ScopeGroup]) -> bool:
    """ScopeGroup 之间为 OR 关系，任一 ScopeGroup 全部满足 → 整体满足"""
    if not scopes_groups:  # 空 scopes_groups = 无限制
        return True
    for group in scopes_groups:
        if matches_group(card_in_deck, group):  # 任一 group 全部满足
            return True
    return False

def matches_group(card_in_deck, group: ScopeGroup) -> bool:
    """ScopeGroup 内所有 scope 条件必须同时满足（AND 语义）"""
    if not group.scopes:
        return True
    for scope in group.scopes:
        if not match_single_scope(card_in_deck, scope):
            return False
    return True

def match_single_scope(card_in_deck, scope: ScopeCondition) -> bool:
    if scope.type == EXACT_NAME:
        return card_in_deck.name == scope.value
    if scope.type == ARCHETYPE or scope.type == ARCHETYPE_MONSTER or scope.type == ARCHETYPE_CARD:
        # ARCHETYPE_CARD / ARCHETYPE_MONSTER 均基于 archetypes 匹配，
        # CARD_TYPE/MONSTER 的区分在 quality_multiplier 中体现
        return scope.value in card_in_deck.archetypes
    if scope.type == RACE:
        return card_in_deck.race == scope.value
    if scope.type == ATTRIBUTE:
        return card_in_deck.attribute == scope.value
    if scope.type == LEVEL:
        if scope.operator == LTE:
            return card_in_deck.level <= int(scope.value)
        elif scope.operator == GTE:
            return card_in_deck.level >= int(scope.value)
        else:
            return card_in_deck.level == int(scope.value)
    if scope.type == ATK_RANGE:
        return scope.min <= card_in_deck.atk <= scope.max
    if scope.type == CARD_TYPE:
        # 匹配卡片类型：MONSTER / SPELL / TRAP
        ct = card_in_deck.card_type.name  # "MONSTER" / "SPELL" / "TRAP"
        if scope.value in ("魔法·陷阱卡", "魔法卡或陷阱卡"):
            return ct in ("SPELL", "TRAP")
        elif scope.value in ("魔法卡",):
            return ct == "SPELL"
        elif scope.value in ("陷阱卡",):
            return ct == "TRAP"
        elif scope.value in ("怪兽卡", "怪兽"):
            return ct == "MONSTER"
        return False
    if scope.type == MONSTER_CARD_TYPE:
        if card_in_deck.card_type.name != "MONSTER":
            return False
        # P39-2修复·MONSTER_CARD_TYPE中文→枚举映射
        # scope.value 是从正则提取的中文文本（如"通常怪兽"、"融合怪兽"等）
        # 需映射到 Card.monster_type.name 的枚举值（如 "NORMAL"、"FUSION" 等）
        MONSTER_TYPE_CN_TO_ENUM = {
            "通常怪兽": "NORMAL",
            "效果怪兽": "EFFECT",
            "融合怪兽": "FUSION",
            "同调怪兽": "SYNCHRO",
            "超量怪兽": "XYZ",
            "链接怪兽": "LINK",
            "连接怪兽": "LINK",  # 链接/连接同义
            "仪式怪兽": "RITUAL",
            "灵摆怪兽": "PENDULUM",
        }
        enum_value = MONSTER_TYPE_CN_TO_ENUM.get(scope.value, scope.value.upper())
        return card_in_deck.monster_type.name == enum_value
    if scope.type == SUMMON_TYPE:
        # 此类型用于 trigger_constraint，不在 isd 匹配中使用
        return True  # 默认通过，在TI匹配时由TriggerConstraint处理
    if scope.type == BATTLE_POSITION:
        # 表示形式匹配（动态属性，不在静态card匹配中使用）
        return True  # 默认通过
    if scope.type == CONTROL:
        # 控制者匹配："自己场上" / "对方场上"
        # 静态匹配中无法判断 → 默认通过（由 TO/TI 动态检查）
        return True
    if scope.type == ABILITY:
        if scope.value == "TUNER":
            return card_in_deck.is_tuner == True
        elif scope.value == "GEMINI":
            return card_in_deck.is_gemini == True
        elif scope.value == "SPIRIT":
            # **P41-2修复**：同时检查数据库标志位和效果文本推断
            return card_in_deck.is_spirit == True or card_in_deck.inferred_spirit == True
        elif scope.value == "FLIP":
            return card_in_deck.is_flip == True
        elif scope.value == "TOON":
            return card_in_deck.is_toon == True
        elif scope.value == "UNION":
            return card_in_deck.is_union == True
        return False
    if scope.type == SPATIAL:
        # 空间关系匹配（P18修复）：在静态 card 匹配中无法评估——SPATIAL 依赖场上布置
        # 默认返回 True（在动态 TI/TO 匹配中由实际场面状态判定）
        return True
    if scope.type == ZONE:
        # 区域约束匹配（P18修复）：静态 card 匹配中无法判定区域占用
        # 默认返回 True（在动态 ISD/出场路径判定中处理）
        return True
    if scope.type == CHAIN_REFERENCE:
        # 链式参照（"那张卡"）：仅指代触发事件的源卡
        # 静态匹配无法判定，默认返回 True
        return True
    if scope.type == ANY_MONSTER:
        return card_in_deck.card_type == MONSTER
    if scope.type == ANY_CARD:
        return True
    return False
```

**范围提取**：从原子效果的 effect_text 中提取 scope 条件。
- 单条件 → 单个 ScopeCondition 包在单个 ScopeGroup 中
- 多 AND 条件（如"雷族·光属性·4星怪兽"）→ 多个 ScopeCondition 放在同一 ScopeGroup 中
- OR 选择条件（如"A或者B"）→ 两个 ScopeGroup，各含一个 ScopeCondition
- 识别 "或者" 关键词来分割 OR 候选

**Scope 提取正则库**（简体中文 + 英文 + 日文）：

```python
# === 种族提取 ===
RACE_PATTERNS = [
    r'([\u4e00-\u9fff]+)族',                              # 中文：雷族/龙族/战士族
    r'([A-Z][a-z]+(?:-Type)?)',                             # 英文：Dragon/Thunder/Warrior
    r'([\u30a0-\u30ff]+)族',                               # 日文：ドラゴン族
]

# === 属性提取 ===
ATTRIBUTE_PATTERNS = [
    r'([光暗地水炎风神])属性',                              # 中文：光属性
    r'(LIGHT|DARK|EARTH|WATER|FIRE|WIND|DIVINE)',          # 英文
    r'(光|闇|地|水|炎|風|神)属性',                          # 日文
]

# === 等级/阶级提取 ===
LEVEL_PATTERNS = [
    r'等级(\d+)',                                          # 中文
    r'[Ll]evel\s*(\d+)',                                   # 英文
    r'レベル(\d+)',                                        # 日文
]

# === 字段提取 ===
ARCHETYPE_PATTERNS = [
    r'「([^」]+)」',                                        # 中文：字段名在「」中
    r'"([^"]+)"',                                         # 英文
    r'「([^」]+)」',                                        # 日文
]

# === archetypes 提取 ===
# 一律从 strings.conf !setname 映射表查询，不通过卡名正则推断

# === 复合 scope 提取（AND 条件） ===
# 模式：A·B·C怪兽  → 如"雷族·光属性·4星怪兽"
COMPOSITE_SCOPE_PATTERN = r'([·\u30fb].+?)怪兽'
# 拆分为独立条件后分别匹配到 ScopeCondition 列表

def extract_scopes(effect_text: str) -> List[ScopeGroup]:
    """返回 scopes_groups（组间OR，组内AND）。
    若包含"或者"，则分割为多个 ScopeGroup（OR 语义）。
    """
    # 先检查是否有 OR 语义
    or_parts = re.split(r'或者', effect_text)
    if len(or_parts) > 1:
        groups = []
        for part in or_parts:
            scopes = extract_scopes_from_part(part)
            if scopes:
                groups.append(ScopeGroup(scopes=scopes))
        return groups if groups else [ScopeGroup(scopes=[])]
    
    # 无 OR → 单 ScopeGroup（AND 语义）
    scopes = extract_scopes_from_part(effect_text)
    return [ScopeGroup(scopes=scopes)] if scopes else [ScopeGroup(scopes=[])]

def extract_scopes_from_part(text: str) -> List[ScopeCondition]:
    scopes = []
    # 1. 提取种族
    for pattern in RACE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=RACE, value=match.group(1)))
            break
    # 1.5 提取能力标签（调整/二重/灵魂/反转/卡通/同盟）
    for pattern in ABILITY_PATTERNS:
        match = re.search(pattern, text)
        if match:
            # 排除假阳性："调整"出现在种族名中（如"战士族"后面跟"调整"不是种族名的一部分）
            # 简单策略：检查匹配位置是否紧接在"族"字后面（即"XX族调整"→ABILITIY="TUNER"）
            # 或独立出现（如"调整怪兽"）
            ab_value = match.group(1)
            scopes.append(ScopeCondition(type=ABILITY, value=ab_value))
            break
    # 2. 提取属性
    for pattern in ATTRIBUTE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=ATTRIBUTE, value=match.group(1)))
            break
    # 3. 提取等级
    for pattern in LEVEL_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=LEVEL, value=match.group(1)))
            break
    # 4. 提取字段
    for pattern in ARCHETYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            # 区分"字段卡" vs "字段怪兽"
            if re.search(r'卡(?!组|片)', text[match.end():]):  # 匹配"字段+卡"
                # 但需排除"字段卡组"等假阳性
                if not re.search(r'卡组|卡片|卡片效果', text[match.end():]):
                    scopes.append(ScopeCondition(type=ARCHETYPE_CARD, value=match.group(1)))
                else:
                    scopes.append(ScopeCondition(type=ARCHETYPE_MONSTER, value=match.group(1)))
            else:
                scopes.append(ScopeCondition(type=ARCHETYPE_MONSTER, value=match.group(1)))
            break
    # 5. 提取卡片类型（魔法/陷阱/怪兽）
    for pattern in CARD_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=CARD_TYPE, value=match.group(1)))
            break
    # 6. 提取怪兽卡类型（融合/同调/超量/链接）
    for pattern in MONSTER_CARD_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=MONSTER_CARD_TYPE, value=match.group(1)))
            break
    # 7. 提取召唤方式类型（特殊召唤的/通常召唤的）
    for pattern in SUMMON_TYPE_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=SUMMON_TYPE, value=match.group(1)))
            break
    # 8. 提取表示形式（攻击表示/守备表示）
    for pattern in BATTLE_POSITION_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=BATTLE_POSITION, value=match.group(1)))
            break
    # 9. 提取控制者（自己/对方）
    for pattern in CONTROL_PATTERNS:
        match = re.search(pattern, text)
        if match:
            scopes.append(ScopeCondition(type=CONTROL, value=match.group(1)))
            break
    return scopes

# 新增 Scope 提取正则
CARD_TYPE_PATTERNS = [
    r'(魔法·陷阱卡|魔法卡|陷阱卡|怪兽卡|怪兽)',
]
MONSTER_CARD_TYPE_PATTERNS = [
    r'(融合怪兽|同调怪兽|超量怪兽|链接怪兽|仪式怪兽|通常怪兽|效果怪兽)',
]
SUMMON_TYPE_PATTERNS = [
    r'(特殊召唤的怪兽|通常召唤的怪兽)',
]
BATTLE_POSITION_PATTERNS = [
    r'(攻击表示|守备表示|里侧守备表示|表侧攻击表示|表侧守备表示)',
]
# P35新增·BATTLE_POSITION子类型映射：
# "攻击表示" / "表侧攻击表示" → value=FACEUP_ATTACK, quality_multiplier=0.75
# "守备表示" → value=ANY_DEFENSE, quality_multiplier=0.80（含表侧+里侧守备）
# "表侧守备表示" → value=FACEUP_DEFENSE, quality_multiplier=0.75
# "里侧守备表示" → value=FACEDOWN_DEFENSE, quality_multiplier=0.65
# 判定逻辑：先检测"里侧守备表示"（最窄）→"表侧守备表示"→"表侧攻击表示"→回退"守备表示"→"攻击表示"（最宽）
# 优先级从窄到宽，防止"表侧守备表示"被"守备表示"的宽泛匹配覆盖
CONTROL_PATTERNS = [
    r'(自己场上|对方场上|自己场上的|对方场上的)',
]
ABILITY_PATTERNS = [
    r'(?<=族)(调整|二重|灵魂|反转|卡通|同盟)',   # 紧接"族"后的能力标签（如"战士族调整"）
    r'(调整|二重|灵魂|反转|卡通|同盟)(?:怪兽|调整)', # 独立出现（如"调整怪兽"）
    r'^调整$|^二重$|^灵魂$|^反转$|^卡通$|^同盟$',    # 独立词（边界情况）
]
```

例如：
- "把1只雷族·光属性·4星怪兽加入手卡" → scopes_groups = [ScopeGroup([RACE:"雷族", ATTRIBUTE:"光", LEVEL:"4"])]
- "把1张「青眼」卡加入手卡" → scopes_groups = [ScopeGroup([ARCHETYPE_CARD:"青眼"])]
- "把1只「青眼」怪兽加入手卡" → scopes_groups = [ScopeGroup([ARCHETYPE_MONSTER:"青眼"])]
- "把1只龙族怪兽加入手卡" → scopes_groups = [ScopeGroup([RACE:"龙族"])]
- "把1只「A」或者「B」加入手卡" → scopes_groups = [ScopeGroup([EXACT_NAME:"A"]), ScopeGroup([EXACT_NAME:"B"])]
- "把1只等级4以下的怪兽加入手卡" → scopes_groups = [ScopeGroup([LEVEL:"4", operator: LTE])]
- "以自己墓地1张「影依」魔法·陷阱卡为对象" → scopes_groups = [ScopeGroup([ARCHETYPE_CARD:"影依", CARD_TYPE:"SPELL/TRAP"])]

**SEARCH_ACC 标准化**：

```
SEARCH_ACC = min(10, searchability / (deck_size / 40) × 5)
```

其中 deck_size 是 D 中卡的总数（通常 40~60）。除以 deck_size/40 做归一化，×5 映射到 0~10 的量纲。

**SEARCH 边际价值递减**（若 D 中已有 3 张 C）：
```
if C 在 D 中出现次数 >= 3:
    SEARCH_ACC *= 0.7  # 已经下满，检索的边际价值降低
```



**检索链路可行性拓扑排序（Search Chain Dependency Check，P17修复）**：

SEARCH_ACC 仅检查"D 中是否有能检索 C 的卡"，但不检查检索卡本身的出场条件是否与 C 冲突。当检索链中存在循环依赖时（如检索卡也需要同调召唤成功才能发动检索效果 → C 需要同调召唤成功才能出场 → 两者互相等待），实际检索可达性为 0。

```
# 检索链路可行性检查
def check_search_chain_feasibility(C, D):
    search_chain_valid = True
    for each searcher in D that can search C:
        # 检查 searcher 的出场/发动条件是否与 C 冲突
        if searcher的trigger_condition 需要同调召唤成功 and C的出场条件也需要同调召唤成功:
            # 循环依赖：两者都需要同调召唤成功，但谁是第一次同调？
            # 若 D 中无独立于此循环之外的启动件 → 链路失效
            standalone_starters = [x for x in D if x 能独立进行同调召唤 and x != searcher and x != C]
            if not standalone_starters:
                search_chain_valid = False
                # searcher 对 C 的 SEARCH_ACC 贡献 → 0（循环死锁）
        
        # 更通用的检查：searcher 的 ISD 是否依赖于 C 的出场
        if searcher.ISD < 5.0:  # searcher 本身出场困难
            # searcher 对 C 的检索价值打折
            searcher_contribution *= 0.5  # 检索器自身难出 → 检索价值减半
    
    return search_chain_valid
```

**循环依赖的惩罚规则**：
- 若 D 中存在独立启动件（无需同调召唤即可进行同调召唤的卡）→ SEARCH_ACC 正常（不惩罚）
- 若 D 中无独立启动件 → 受影响的 SEARCH_ACC 路径的贡献 ×0.0（死锁）
- 此检查在 D 数据可用时执行；若 D 未知 → 默认无惩罚（保守乐观）

### 4.3 发动条件限制（COND）

```
COND = 10 - Σ(条件扣分)
```

条件扣分表：

| 条件 | 扣分 |
|------|------|
| "自己场上没有怪兽存在的场合才能发动" | -1.0 |
| "自己场上有[N字段]怪兽存在的场合才能发动" | -2.0 + D中N字段怪兽占比×2.0 |
| "自己场上有[N]星以上的[种族]族怪兽存在的场合才能发动" | -1.5（种族限制）+ (-0.5 if N≥7 else 0)（等级门槛） + D中该种族N星+怪兽占比×2.0 |
| "自己场上有[种族]族怪兽存在的场合才能发动" | -1.5 + D中该种族怪兽占比×2.0 |
| "自己场上有[属性]属性怪兽存在的场合才能发动" | -1.5 + D中该属性怪兽占比×2.0 |
| "自己场上有[卡片类型]存在的场合才能发动" | -1.0（宽松条件） |
| "自己手卡是0张的场合才能发动" | -3.0 |
| "自己基本分比对方少的场合才能发动" | -1.5 |
| "自己基本分是1000以下的场合才能发动" | -3.0 |
| "自己墓地有[N]张以上卡的场合才能发动" | -1.0 # 通常容易满足 |
| **"自己墓地有「字段」仪式魔法卡存在的场合"**（P44新增·DIV-1修复） | **-2.5 + D中该字段仪式魔法卡占比×2.0** # 字段+卡片类型+区域的三维复合条件。比泛用"墓地有N张以上"(-1.0) 严厉得多：(1) 字段约束——必须是特定字段的卡（可选池从全卡池缩至字段内）；(2) 卡片类型约束——必须是仪式魔法卡（可选池进一步缩至魔法卡的子类型）；(3) 区域约束——必须在墓地中（该卡需已被发动并送墓）。P(条件满足) = P(D中存在该字段的仪式魔法卡) × P(该卡已被发动并送墓)。若D中无该字段的仪式魔法卡→扣分达-4.5（条件完全不可满足，该卡在D中无用）。若D中存在且仪式系统运转良好→扣分接近-2.0。此条目匹配正则：`自己墓地有「([^」]+)」([^卡的]+)(?:存在)?的场合` / `自己墓地有「([^」]+)」(.{0,15})卡存在的场合`。提取后：(1) 字段名从「」中提取；(2) 卡片类型从后续描述提取（"仪式魔法卡"→RITUAL_SPELL）；(3) 形成GY_HAS_ARCHETYPE_CARDTYPE TriggerConstraint（见§2.4.2 P44-GAP-1）。COND扣分与TriggerConstraint的timing_window折扣（×0.70）是独立的双维度惩罚：(a) COND扣分影响ISD/ACC可出性；(b) timing_window折扣影响ICP单卡强度。两者不重叠不矛盾——COND反映"条件满足的难度"，timing_window反映"条件满足后的实际发动窗口"。示例（八云断巳剑）：D中巳剑仪式魔法卡（巳剑降临）占比≈5%（1/20张卡组），已被发动并送墓的概率≈中等（需先完成仪式召唤）→COND扣分 ≈ -2.5 + 0.05×2.0 = -2.4 |
| "取对象要求墓地≥N张卡"（隐式条件·新增） | -1.0 # 效果文本中未显式写"自己墓地有N张以上的场合才能发动"，但通过取对象数量隐式表达（如"以自己墓地5张卡为对象"→需要墓地至少5张可取对象的卡）。从 scopes 和 targets_how=OBJECT 的组合推断。此扣分与显式墓地条件扣分（-1.0）等价 |
| "效果依赖特定区域有卡"（隐式区域条件·P20修复·新增） | -1.5 + P(该区域有卡) × 1.5 # 效果的作用区域需至少有1张卡才有最低收益（如"双方灵摆区域的卡全部破坏"→若双方灵摆区无卡则空发无收益）。P(区域有卡)的默认值：灵摆区=0.35，怪兽区=0.90，魔陷区=0.60。扣分示例：灵摆区 → -1.5+0.35×1.5=-0.975 |
| "从游戏中除外的自己的卡是[N]张以上的场合" | -2.0 |
| "对方场上有怪兽存在，自己场上没有怪兽存在的场合" | -1.5 |
| "将手卡全部丢弃才能发动" | -4.0 |
| "将自己场上怪兽全部解放才能发动" | -3.5 |
| "这张卡不能通常召唤。从自己墓地把[X]除外可以特殊召唤" | -1.0（有替代出场方式） |
| "我方的准备阶段/结束阶段" | -2.0（窗口窄） |
| "这张卡在手卡存在，自己场上有[种族/字段]怪兽[N]只以上的场合才能发动" | -1.5 + D中该种族占比×1.5 |
| "这张卡在墓地存在，自己场上有[种族/字段]怪兽[N]只以上的场合才能发动" | -1.0 + D中该种族占比×1.5 |
| "这张卡在手卡·墓地存在，自己场上有[种族/字段]怪兽[N]只以上的场合才能发动" | -1.0 + D中该种族占比×1.5 # 双区域更灵活 |
| "这张卡在除外状态，[条件]的场合才能发动" | -1.5 |
| "仪式召唤的这张卡在怪兽区域存在"（PASSIVE 效果前置出场方式条件） | -1.0（非 ANY 的 sumon_origin_requirement 折扣，已在 ICP 保护价值中 ×0.65~0.85。此处 COND 额外扣分反映实际出场方式未满足时该效果完全不可用的风险） |
| "只使用仪式怪兽作仪式召唤的这张卡"（summon_material_condition 素材条件） | -2.0（额外素材约束使条件更苛刻。在 ICP 中相应 PASSIVE 效果价值 ×0.6，此处 COND 扣分反映凑齐特定素材组合的难度）|
| "只使用通常怪兽作仪式召唤的这张卡" | -1.5（通常怪兽素材比仪式怪兽素材略容易凑，但仍比无条件窄）|
| "这张卡用X为素材作融合召唤的场合（素材条件增强）"（ISSUE-7修复·新增） | -1.0 + (1 - P(素材满足)) × 3.0 | **素材条件限制**：效果的一部分仅在素材包含特定类型怪兽时才生效。此扣分反映"满足该素材条件"的难度。P(素材满足) = D 中满足素材条件的怪兽密度（默认 0.30）。若 D 中该类型怪兽密度为 0 → 扣分 = -1.0 + (1-0)×3.0 = -4.0（增强效果完全不可用）。若密度为 1.0 → 扣分 = -1.0 + 0 = -1.0（几乎总能满足）|
| "这张卡在灵摆区存在，[条件]的场合才能发动" | -1.0 + D中N字段怪兽占比×1.5 | 从灵摆区发动的条件式效果：前提是该卡已被放置到灵摆区（消耗一次灵摆放置机会，但本身不占通召权）。扣分低于 FROM_HAND(-1.5) 因为灵摆区放置比手卡存在更容易实现（可从手卡直接放置） |
| "自己场上有[字段]怪兽存在的场合，这张卡从灵摆区特殊召唤" | -2.0 + D中N字段怪兽占比×2.0 | 灵摆区自跳需场上条件，同 FROM_HAND 的条件规则但来源位置为 PENDULUM_ZONE |
| "自己对同调怪兽的同调召唤成功时"（事件触发条件，P17修复） | -1.5（基础） + D同调密度修正 | **事件触发型出场条件**：该卡的出场依赖于一次游戏事件的发生（同调召唤成功），而非静态场上条件。扣分 = -1.5 + (1 - P(event_occurs)) × 3.0。P(event_occurs) 由 Event-Driven ISD 模型（§4.1.1）给出。若 D 中同调能力密度高 → 扣分接近 -1.5；若 D 中无同调手段 → 扣分达 -4.5 |
| "自己对融合/超量/链接/仪式/灵摆召唤成功时"（事件触发条件，P17修复） | -1.5（基础） + D对应召唤方式密度修正 | **通用事件触发型出场条件**：同上述规则，根据具体召唤方式的 P(event_occurs) 做线性修正。融合/同调/超量/链接/仪式/灵摆各召唤方式均有独立的 P(event_occurs) 值（见 Event-Driven ISD 模型概率表） |
| "对方把怪兽特殊召唤成功时"（对手事件触发，P17修复） | -2.0 + P(对手特召) | **对手事件触发型出场条件**：触发权在对手手中，不确定性更高。扣分更重。P(对手特召) 默认 = 0.7（现代环境中对手高概率会特召） |

**隐式发动条件的推断处理**（4.3.2·新增·P19修复）：

部分效果的发动条件并未在 text 中显式写成"自己墓地有N张以上的场合才能发动"，而是通过取对象的要求隐式表达。框架需在 COND 计算时自动检测此类隐式条件：

```
# 隐式墓地数量条件检测
for each effect in parsed_C.effects:
    if effect.targets_how == OBJECT:
        # 检查 scopes 中是否有 source_locations = {GY} 且指定了数量
        for atom in effect.atoms:
            if GY in atom.source_locations and atom.scopes_groups 指定了数量 >= N:
                if N >= 3:  # 需要墓地≥3张时才产生实质条件
                    cond_penalty += -1.0  # 与显式"墓地N张以上"同级别的扣分
                    # 扣分 = -1.0 × (N/5)^0.5（平方根缩放，N越大实质条件越苛刻但非线性增长）
                    # 对 N=5: -1.0 × √(5/5) = -1.0
                    # 对 N=10: -1.0 × √(10/5) = -1.41
                    actual_penalty = -1.0 × sqrt(N / 5)
```

**检测规则**：
1. 效果的 target_locations/source_locations 包含 GY
2. targets_how == OBJECT（取对象）
3. scopes 中此原子的数量限制 ≥ 3（N < 3 时条件过松，不产生有意义的门槛）
4. 条件文本中不含显式的"自己墓地有N张以上的场合才能发动"→ 避免双重扣分

**隐式条件 vs 显式条件的扣分对比**：
| 条件形式 | 示例 | 扣分 |
|---------|------|------|
| 显式："自己墓地有5张以上的场合才能发动" | COND表直接匹配 | -1.0 |
| 隐式："以自己墓地5张卡为对象" | 取对象推断 | -1.0（同显式） |
| 显式："自己墓地有10张以上的场合才能发动" | COND表直接匹配 | -1.0（不因10而×2） |
| 隐式："以自己墓地10张卡为对象" | 取对象推断 | -1.0 × √(10/5) = -1.41 |

---

---

**P44新增·GAP-5修复 — 跨卡前提依赖检测（cross_card_prerequisite_check）**：

部分卡的效果发动条件隐含了对D中其他卡的存在依赖——不仅需要条件自身被满足，还需要D中实际存在满足该条件的卡（且该卡已被使用/触发）。这是跨卡的前提依赖（而非单卡自身的条件），直接影响ACC维度的可出性评估。

```
# === P44-GAP-5 cross_card_prerequisite_check ===
# 检测C的发动条件是否依赖D中存在特定类型的卡
def detect_cross_card_prerequisites(C, D):
    """
    检测三类跨卡前提依赖：
    (1) 需要D中存在特定字段+类型的卡且该卡已被送入特定区域
        例：八云断巳剑需要"己方墓地有巳剑仪式魔法卡"→D中需有巳剑仪式魔法
    (2) 需要D中存在精确卡名怪兽且已在场上
        例：八云断巳剑需要"场上同时有三张精确卡名的巳剑怪兽"
    (3) 需要D中存在某类触发源（如"同调召唤成功时"→D中需有同调能力）
    """
    prerequisites = []
    
    for effect in C.effects:
        # 类型1：检测GY_HAS_ARCHETYPE_CARDTYPE约束
        if effect.trigger_constraint:
            tc = effect.trigger_constraint
            if tc.constraint_type == 'GY_HAS_ARCHETYPE_CARDTYPE':
                archetype = tc.scope[0].value  # 字段名
                card_type = tc.scope[1].value  # 卡片类型
                # 检查D中是否存在满足条件的卡
                matching_cards = [c for c in D if 
                    archetype in c.archetypes and 
                    matches_card_type(c, card_type)]
                if not matching_cards:
                    # D中无符合条件的卡→此约束永远无法满足→此卡在D中不可用
                    prerequisites.append({
                        'type': 'MISSING_PREREQUISITE_CARD',
                        'archetype': archetype,
                        'card_type': card_type,
                        'is_satisfiable': False,
                        'acc_penalty': -5.0  # 完全不可用
                    })
                else:
                    # D中有符合条件的卡→需评估该卡已被送入对应区域的概率
                    # P(已送墓)取决于该卡的使用频率和ISD
                    min_card_isd = min(c.ISD for c in matching_cards)
                    p_sent_to_gy = estimate_prob_card_in_gy(matching_cards, D)
                    prerequisites.append({
                        'type': 'PREREQUISITE_CARD_IN_ZONE',
                        'archetype': archetype,
                        'card_type': card_type,
                        'matching_count': len(matching_cards),
                        'p_in_zone': p_sent_to_gy,
                        'is_satisfiable': p_sent_to_gy > 0.1,
                        'acc_penalty': -(1.5 + (1-p_sent_to_gy) * 2.5)
                    })
        
        # 类型2：检测cost中的EXACT_NAME要求（对方需要特定卡在场）
        for cost_atom in effect.costs:
            if hasattr(cost_atom, 'exact_name_targets'):
                for target_name in cost_atom.exact_name_targets:
                    # 检查D中是否有此精确卡名的卡
                    matching = [c for c in D if c.name == target_name]
                    if not matching:
                        prerequisites.append({
                            'type': 'MISSING_COST_TARGET',
                            'card_name': target_name,
                            'is_satisfiable': False,
                            'acc_penalty': -5.0
                        })
    
    # 跨卡依赖对ACC的修正
    total_prereq_penalty = sum(p['acc_penalty'] for p in prerequisites)
    # 此惩罚直接作用于COND扣分（与单卡自身的发动条件扣分叠加）
    return total_prereq_penalty, prerequisites
```

**跨卡依赖对ACC维度的影响**：
- 若所有跨卡前提均可满足 → 额外扣分为0（依赖已在单卡COND扣分中体现）
- 若存在"缺失"型前提（D中无对应卡）→ ACC严重扣分（该卡在此D中几乎不可用）
- 若存在"概率"型前提（D中有对应卡但需要先将其送入指定区域）→ 额外扣分反映前置操作的难度

**与GY_HAS_ARCHETYPE_CARDTYPE COND扣分的关系**：
- COND扣分（§4.3表，-2.5+D占比×2.0）反映单卡条件的苛刻性
- 跨卡前提检测反映此条件在**当前D**中是否实际可满足
- 两者叠加：COND扣分是"条件本身的难度"，跨卡检测是"条件在D中的可实现性"
- 示例（八云断巳剑+D中无巳剑仪式魔法）：COND扣分=-2.5，跨卡前提penalty=-5.0→总ACC扣分=-7.5→卡在此D中几乎无用

**状态触发式发动条件的特殊处理**（4.3.1）：

当 trigger_condition 属于 `CONDITIONAL_IGNITION_FROM_*` 系列时，需对 COND 做额外分析：

1. **自身存在区域判定**：
   - 手卡存在 → 基础分无扣减（手卡是天然资源池）
   - 墓地存在 → 基础扣分 -0.5（需要先有办法把该卡送去墓地）
   - 手卡·墓地均可 → 基础扣分 0（取最优区域）
   - 灵摆区存在 → 基础扣分 -0.2（前提是此卡已被放置到灵摆区，这消耗了一次灵摆放置机会但该机会本身资源成本较低）
   - 除外状态 → 基础扣分 -0.8（需要先被除外，比墓地更难达成）

2. **场上条件量化**：
   - 提取场上的具体要求（如"自己场上有雷族怪兽2只以上"）
   - 计算 D 中满足该条件的怪兽比例 p = count_matching_in_D / total_monsters_in_D
   - penalty = base_penalty - p × relief_factor（relief_factor 见表）

3. **场上条件扣分规则**：

| 场上条件类型 | base_penalty | relief_factor | 说明 |
|-------------|-------------|--------------|------|
| 需要特定种族N只以上 | -3.0 + N×0.5 | D中该种族占比×2.0 | 种族越冷门扣分越重 |
| 需要特定属性N只以上 | -3.0 + N×0.5 | D中该属性占比×2.0 | |
| 需要特定字段N只以上 | -2.5 + N×0.3 | D中该字段占比×2.5 | 字段内凝聚力通常较高 |
| 需要超量/同调/融合怪兽 | -1.0 | D中该召唤类型怪兽占比×1.5 | |
| 需要特定等级怪兽 | -1.5 | D中该等级怪兽占比×2.0 | |

**COND→timing_window 条件联动折扣（P24新增·G15·M5·P44扩展·DIV-5）**：

当 COND 扣分反映了发动条件的存在性约束（如"对方场上有怪兽存在，自己场上没有怪兽存在的场合"）时，该条件不仅降低 ISD（可出性），也同步收窄 ICP（单卡强度）中的 timing_window——因为条件不满足时效果完全无法发动。为防止"ISD 降低但 ICP 不变"的不一致，引入联动折扣：

```
# P44扩展·DIV-5修复：适用范围从仅怪兽 CONDITIONAL_IGNITION_FROM_* 扩展至魔陷 ON_ACTIVATION_CONDITIONAL
# 对于 trigger_condition ∈ {CONDITIONAL_IGNITION_FROM_HAND, CONDITIONAL_IGNITION_FROM_GY,
#   CONDITIONAL_IGNITION_FROM_HAND_GY, CONDITIONAL_IGNITION_FROM_BANISH,
#   CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE, IGNITION_FROM_HAND（扩展版·含场上条件）,
#   ON_ACTIVATION_CONDITIONAL（P44新增·DIV-5修复——魔陷带条件发动也适用此联动）}

cond_penalty = Σ(该效果的 COND 扣分)
if cond_penalty < 0:  # 存在发动条件
    # 条件满足概率 P(cond_met) 的保守估计：
    # cond_penalty 从基准 0 到最低约 -4.5（GY_HAS_ARCHETYPE_CARDTYPE的最严情况）
    # P(cond_met) ≈ 1.0 - abs(cond_penalty) / 5.0（线性映射，上限 1.0，下限 ≈ 0.1）
    P_cond_met = max(0.1, 1.0 - abs(cond_penalty) / 5.0)
    
    # timing_window 联动折扣
    cond_timing_discount = 0.50 + 0.50 × P_cond_met
    # 范围：0.55（极严苛条件）到 1.0（无条件）
    
    # 将该折扣应用于该 Effect 中所有原子的 timing_window_multiplier
    for atom in effect.atoms:
        atom.timing_window_multiplier *= cond_timing_discount
```

**P44-DIV-5设计说明**：此前此折扣仅适用于CONDITIONAL_IGNITION_FROM_*系列（怪兽效果从手卡/墓地/除外区主动发动），ON_ACTIVATION_CONDITIONAL（魔陷带条件发动）被排除在外。这导致魔陷的条件折扣仅体现在ACC维度的COND扣分中，ICP中的timing_window不变——条件苛刻但ICP不减，造成维度间不一致。修复后魔陷同样适用cond_timing_discount，确保"条件苛刻→同时降低ISD和ICP"的对称性。

**折扣示例**：
| COND 扣分 | P(cond_met) | cond_timing_discount | 实际效果 |
|----------|------------|---------------------|--------|
| 0（无条件） | 1.0 | 1.0 | 无折扣，timing_window 不变 |
| -1.0 | 0.80 | 0.90 | 轻微折扣（"自己场上没有怪兽"等易满足条件） |
| -1.5 | 0.70 | 0.85 | 中等折扣（"对方有怪+自己空场"） |
| -2.5 | 0.50 | 0.75 | 明显折扣（"自己场上有特定字段怪兽2只以上"、"墓地有字段仪式魔法"） |
| -4.0 | 0.20 | 0.60 | 大幅折扣（"手卡为0张"等苛刻条件） |
| -4.5 | 0.10 | 0.55 | 极端折扣（"墓地有字段仪式魔法"但D中无相关卡——条件几乎不可能满足） |

**八云断巳剑的应用（P44-DIV-5验证）**：
- 效果① COND 扣分 = -2.4（"自己墓地有「巳剑」仪式魔法卡存在的场合"）
- P(cond_met) = max(0.1, 1.0 - 2.4/5.0) = 0.52
- cond_timing_discount = 0.50 + 0.50 × 0.52 = 0.76
- BANISH的 timing_window（ON_ACTIVATION_CONDITIONAL，原=1.0）→ 1.0 × 0.76 × GY_HAS_ARCHETYPE_CARDTYPE(×0.70) = 0.532
- 修复前：timing_window = 1.0（完全忽略条件对ICP的影响）→ 高估约88%
- 修复后：timing_window = 0.532 → 合理反映"条件不满足则完全无法发动"的现实

**本卡（娱乐伙伴 时事秀舞者）的应用**：
- 效果① COND 扣分 = -1.5（"对方场上有怪兽存在，自己场上没有怪兽存在的场合"）
- P(cond_met) = 1.0 - 1.5/5.0 = 0.70
- cond_timing_discount = 0.50 + 0.50 × 0.70 = 0.85
- SS_SELF_FROM_HAND 的 timing_window（原=1.0，IGNITION 级别）→ 1.0 × 0.85 = 0.85
- 联合修复前 P4 的问题（回退为 IGNITION → timing_window=1.0 高估约 18%）

**自肃惩罚计算**：

若 C 包含自肃（self_lock）：
```
lock_penalty = 0
for each lock in C.self_locks:
    base = 锁定类型的基准惩罚（见下表）
    
    # === 时间窗口乘数（新增） ===
    # 自肃的持续时间影响其实际惩罚：
    # - "直到回合结束时"（TURN_END）：仅覆盖当前回合剩余时间
    # - "这个回合"（THIS_TURN）：覆盖当前完整回合（含对方回合可覆盖的后半+对方回合）
    # - "只要这张卡在场上存在"（WHILE_ON_FIELD）：持续型，可被去除解除
    # - "决斗中"（DUEL）：整场决斗
    if lock.duration == TURN_END:
        base *= 0.8  # 仅当前回合剩余时间，影响较小
    elif lock.duration == THIS_TURN:
        base *= 1.0  # 完整回合
    elif lock.duration == WHILE_ON_FIELD:
        base *= 0.9  # 理论上永久但可被去除解除
    elif lock.duration == DUEL:
        base *= 1.5  # 整场决斗
    
    # === 操作顺序灵活性修正（新增） ===
    # 若自肃文本为"这个效果的发动后"（POST_ACTIVATION），则玩家可以先做其他操作再发动此效果，
    # 自肃只影响发动之后的操作。此灵活性使自肃的实际惩罚低于全局锁定。
    if lock.timing == POST_ACTIVATION:
        base *= 0.7  # 可在发动前完成受自肃限制的操作
    elif lock.timing == TURN_LOCK:
        base *= 1.0  # 全局回合锁定，无顺序灵活性
    elif lock.timing == IMMEDIATE:
        base *= 1.2  # 立即生效，无法先做其他操作
    
    if lock.scope != DECK_WIDE:
        base *= 0.5  # 仅限制该卡自身的自肃影响小
    
    # 计算与 D 的实际冲突程度
    conflict_ratio = percentage_of_cards_in_D_affected_by_lock(lock)
    lock_penalty += base × conflict_ratio
```

**自肃时间窗口提取规则**：
```python
# 提取 duration
if "直到回合结束时" in lock_text or "直到结束阶段" in lock_text:
    duration = TURN_END
elif "这个回合" in lock_text:
    duration = THIS_TURN
elif "只要这张卡在场上存在" in lock_text or "表侧表示存在期间" in lock_text:
    duration = WHILE_ON_FIELD
elif "决斗中" in lock_text:
    duration = DUEL
else:
    duration = THIS_TURN  # 默认

# 提取 timing
if "这个效果的发动后" in lock_text:
    timing = POST_ACTIVATION
elif "发动的回合" in lock_text or "这个回合" in lock_text:
    timing = TURN_LOCK
else:
    timing = IMMEDIATE
```

**POST_ACTIVATION + THIS_TURN 持续时间歧义消解（P18修复）**：
当自肃文本同时包含"这个效果的发动后"和"直到回合结束时"（如"这个效果的发动后，直到回合结束时自己不是「科技属」怪兽不能特殊召唤"），存在两种标记：
- `这个效果的发动后` → timing=POST_ACTIVATION
- `直到回合结束时` → duration=TURN_END

两者不冲突：POST_ACTIVATION 描述**自肃何时开始**（发动后），TURN_END 描述**自肃何时结束**（回合结束时）。框架取两者的 AND 语义：
- timing=POST_ACTIVATION（发动后开始生效，可在发动前先做其他操作）→ base ×0.7（灵活性折扣）
- duration=TURN_END（回合结束时解除）→ base ×0.8（时间窗口折扣）
- 最终 base × 0.7 × 0.8 = ×0.56
- 以此处理比纯 THIS_TURN（全局锁定×1.0）更精细，比仅 POST_ACTIVATION 更精确

**提取规则补充**：
- 若 lock_text 同时含"这个效果的发动后"和"直到回合结束时"→ timing=POST_ACTIVATION, duration=TURN_END
- 若仅含"这个效果的发动后"且无"直到"→ timing=POST_ACTIVATION, duration=THIS_TURN（默认）
- 若仅含"直到回合结束时"且无"发动后"→ timing=TURN_LOCK, duration=TURN_END

自肃类型基准惩罚：

| 自肃类型 | 基准惩罚 | 中文模式 |
|---------|---------|---------|
| LOCK_SS_ONLY_ARCHETYPE | 2.0 | "不是[字段]怪兽不能特殊召唤" |
| LOCK_SS_ONLY_TYPE | 1.5 | "不是[融合/同调/超量/链接]怪兽不能特殊召唤" |
| LOCK_SS_ONLY_RACE | 1.5 | "不是[种族]族怪兽不能特殊召唤" |
| LOCK_SS_ONLY_ATTRIBUTE | 1.5 | "不是[属性]属性怪兽不能特殊召唤" |
| LOCK_SS_FROM_ED_ONLY_TYPE | 1.0 | "不是[融合/同调/...]怪兽不能从额外卡组特殊召唤" |
| LOCK_NO_SS_AT_ALL | 4.0 | "不能把怪兽特殊召唤" |
| LOCK_NO_NS_SS_THIS_TURN | 3.0 | "这个回合不能把怪兽召唤·特殊召唤" |
| LOCK_NO_ATTACK | 1.0 | "这个回合怪兽不能攻击" |
| LOCK_NO_BATTLE_DAMAGE | 0.5 | "这个回合造成的战斗伤害变成0" |
| LOCK_NO_EFFECT_DAMAGE | 0.5 | "这个回合对方受到的效果伤害变成0" |
| LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE | 0.8 | "不是[属性]属性怪兽不能灵摆召唤" |
| LOCK_PENDULUM_SUMMON_ONLY_RACE | 0.8 | "不是[种族]族怪兽不能灵摆召唤" |
| LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE | 1.0 | "不是[字段]怪兽不能灵摆召唤" |
| LOCK_USE_AS_MATERIAL_RESTRICTION | 0.5~1.5 | "把这张卡作为同调素材的场合，不是[约束]的同调召唤不能使用" / "这张卡不能作为[XX]素材"。惩罚 = 0.5（不能作为特定召唤方式素材）+ 0.3×(约束中种族条件数) + 0.3×(约束中属性条件数) + 0.3×(约束中字段条件数) |
| LOCK_LEAVE_FIELD_MODIFY | 条件性的离场方式修改（见 RIDER_CONDITIONAL_LEAVE_MODIFY） | "从额外卡组特殊召唤的这张卡被同调召唤使用的场合除外"：前置条件(从额外特召 + 作为同调素材)满足时将"送墓"替换为"除外"。不是独立 Rider 而是怪兽自身的被动规则。在 §3.2.2 Q 中以 RIDER_CONDITIONAL_LEAVE_MODIFY 处理 |

| LOCK_ONLY_ONE_EFFECT_PER_TURN | 0.5 | "这个回合只能有1次把效果发动" |

**use_restriction_penalty 计算**（USE_RESTRICTION 独立于 self_lock 的评估）：
```
use_restriction_penalty = 0
for each effect in parsed_C.effects where trigger_condition == USE_RESTRICTION:
    # 提取产物约束条件
    if "不是[种族]·[种族]的[属性]属性的同调召唤不能使用":
        # 约束 = (种族1 OR 种族2) AND 属性
        penalty += 0.5  # 基础限制分
        penalty += 0.3  # 种族约束
        penalty += 0.3  # 属性约束
    elif "不能作为[召唤方式]素材":
        penalty += 0.5 + 0.2×(禁止的召唤方式数)
    
    # 与 D 中同调/融合/链接/超量怪兽的冲突程度
    conflict = count_cards_that_cannot_use_C_as_material(D, parsed_C) / max(len(D), 1)
    use_restriction_penalty += penalty × conflict
```

**conflict_ratio 计算**：
```
def percentage_of_cards_in_D_affected_by_lock(lock):
    affected = 0
    for card in D:
        if lock.type == LOCK_SS_ONLY_ARCHETYPE:
            if lock.value not in card.archetypes:
                affected += 1
        elif lock.type == LOCK_SS_ONLY_TYPE:
            if card.monster_type != lock.value:
                # 只统计怪兽，且只统计需要特殊召唤的怪兽
                if card.requires_special_summon:
                    affected += 1
        # ... 依此类推
    return affected / len(D)
```

**自肃"不可无效"属性修正**（P14修复）：
若包含自肃的效果声明 is_negation_immune = True（如"这个效果不会被无效化"），则该自肃不可被对方效果规避。
- lock_penalty × 1.3（不可规避的绝对自肃惩罚更重）
- 在 MAT 的 VUL 中，对手无法通过无效该效果来解除自肃 → threat_value 不变

**P39-7新增·需求驱动可达性（demand_driven_accessibility）**：

传统 SEARCH_ACC 建模的是"其他卡能否找到你"（供给侧——检索卡主动查找目标卡）。但存在另一种可达性路径："其他卡需要你"（需求侧——另一张卡将你作为 cost/条件/目标，从而激励玩家投入你）。这在通常怪兽中尤为显著——"凡人的施舍"（丢弃1只通常怪兽→抽2张）让玩家**主动希望**手中有通常怪兽。

需求驱动可达性（DDA）独立于 SEARCH_ACC，作为 ACC 的第四子维度：

```
DDA = 0
for each X in D (X ≠ C):
    # 检测 X 是否将 C 的特征作为 cost / condition / target
    demand_score = 0
    
    # 模式1：cost 需要此卡类型
    # 如"从手卡丢弃1只通常怪兽"、"把自己场上1只通常怪兽解放"
    if X 的 cost 描述含 "通常怪兽" 且 MONSTER_CARD_TYPE 匹配 C:
        # 高需求：玩家主动需要手里有此卡作为cost
        demand_score += 0.8  # 如"凡人的施舍"
    
    # 模式2：条件需要此卡类型在场/在手/在墓地
    # 如"自己场上有通常怪兽存在的场合"、"以自己墓地1只通常怪兽为对象"
    if X 的 condition 描述含 "通常怪兽" 且 匹配 C.monster_type:
        demand_score += 0.5  # 中等需求：作为条件触发
    
    # 模式3：效果目标仅限此卡类型
    # 如"从卡组把1只通常怪兽特殊召唤"、"选择自己墓地1只通常怪兽加入手卡"
    if X 的 effect scope 含 MONSTER_CARD_TYPE(NORMAL) 且 匹配 C:
        # 此模式传统上归入 SEARCH_ACC，但从DDA角度——
        # 这类效果同时表达了"需要通常怪兽作为目标"的需求
        demand_score += 0.3
    
    # 模式4：种族/属性/等级素材需求（通用需求）
    if X 的素材要求匹配 C 的 race/attribute/level:
        demand_score += 0.2  # 低需求：作为可选素材之一
    
    DDA += demand_score

DDA = min(10, DDA / (deck_size / 40) × 3)
```

**DDA vs SEARCH_ACC 的区别**：
- SEARCH_ACC：卡X能"找到"C（从卡组检索、从墓地回收等）→ 供给侧可达性
- DDA：卡X"需要"C（作为cost/条件/目标）→ 需求侧可达性
- 两者可同时生效：若D中有"通常怪兽+检索通常怪兽"的卡（如"苦涩的默札"），则 C 同时获得 SEARCH_ACC 和 DDA 贡献

**通常怪兽示例（钢铁巨神像）**：
- 若D中有"凡人的施舍"→ DDA += 0.8（高需求cost卡）
- 若D中有"苦涩的默札"→ SEARCH_ACC += 1.5（检索型）+ DDA += 0.3（需求型）
- 若D中有需要机械族素材的怪兽→ DDA += 0.2（通用素材需求）
- DDA总贡献 ≈ 1.3/40×3 = 0.10（对ACC仅微幅提升——但诚实反映了"被需求"的价值）

#### 4.3.0.1 自肃构筑机会成本（Self-Lock Deckbuilding Opportunity Cost·P54新增·FIX-1）

> **设计目的**：框架的自肃建模（§4.3）通过conflict_ratio计算自肃与D中其他卡的冲突程度。当D中所有卡都满足自肃时（如纯暗属性卡组中的暗属性自肃→conflict_ratio=0），lock_penalty≈0。但这忽略了自肃的"构筑机会成本"——自肃即使在D内无冲突，仍排斥了D外的高价值泛用卡。

**机会成本模型**：

```python
def calculate_self_lock_opportunity_cost(C, D, lock_type, lock_attribute):
    """
    计算自肃在构筑层面的机会成本。
    
    对于LOCK_SS_ONLY_ATTRIBUTE(暗)类型的自肃：
    - D内冲突: conflict_ratio = D中非暗属性怪兽占比
    - D外机会成本: 被排斥的强力泛用卡的环境出场率 × 其ICP中位数
    """
    # 1. D内冲突（现有模型）
    conflict_ratio = calculate_conflict_ratio(C, D, lock_type, lock_attribute)
    
    # 2. D外机会成本（P54新增）
    # 定义"被自肃排斥的泛用卡池"
    excluded_pool = get_excluded_staples(lock_type, lock_attribute)
    # 对于LOCK_SS_ONLY_ATTRIBUTE(暗)：
    # excluded_pool = [灰流丽(炎), 增殖的G(地), 原始生命态尼比鲁(光),
    #                  无限泡影(陷阱/非怪兽), 墓穴的指名者(速攻魔法/非怪兽), ...]
    
    opportunity_cost = 0.0
    for staple in excluded_pool:
        # 该泛用卡在环境中的出场率（默认从环境数据获取，无数据时用默认值）
        play_rate = staple.default_play_rate  # 灰流丽≈0.95, 增殖的G≈0.90, 尼比鲁≈0.55
        # 该泛用卡在一般卡组中的ICP贡献
        staple_icp = staple.default_icp  # 灰流丽≈7.5, 增殖的G≈8.0, 尼比鲁≈6.0
        # 贡献 = 出场率 × ICP × 该卡被自肃排斥的程度
        # 被排斥程度：若泛用卡与自肃完全冲突→1.0；若可部分使用→0.5
        exclusion_degree = get_exclusion_degree(staple, lock_type, lock_attribute)
        opportunity_cost += play_rate × staple_icp × exclusion_degree
    
    # 3. archetype_purity_discount：纯字段卡组本来就不投入很多泛用卡
    archetype_purity = calculate_archetype_purity(D)  # D中同字段卡占比
    if archetype_purity >= 0.8:  # 几乎纯字段
        purity_discount = 0.3  # 大幅度折扣（纯字段卡组本就不带多少泛用）
    elif archetype_purity >= 0.5:
        purity_discount = 0.6
    else:
        purity_discount = 0.9  # 混字段/均卡，泛用卡很重要
    
    opportunity_cost *= purity_discount
    
    # 4. 归一化（机会成本以ICP单位表达）
    opportunity_cost_normalized = opportunity_cost / 10.0  # 映射到0~1范围
    
    return opportunity_cost_normalized

def get_excluded_staples(lock_type, lock_attribute):
    """
    根据自肃类型返回被排斥的泛用卡列表。
    此数据来源：(1) 环境统计数据库；(2) 默认硬编码列表（无环境数据时）。
    """
    if lock_type == 'LOCK_SS_ONLY_ATTRIBUTE':
        excluded_attr = lock_attribute  # 如"暗"
        # 所有属性≠excluded_attr的常用手坑/泛用怪兽
        return [
            StapleCard('灰流丽', attribute='炎', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', attribute='地', play_rate=0.90, icp=8.0),
            StapleCard('原始生命态尼比鲁', attribute='光', play_rate=0.55, icp=6.0),
            StapleCard('效果遮蒙者', attribute='光', play_rate=0.45, icp=6.5),
            StapleCard('屋敷童', attribute='地', play_rate=0.30, icp=5.5),
            StapleCard('幽鬼兔', attribute='光', play_rate=0.25, icp=5.0),
            # ... 更多泛用卡
        ]
    elif lock_type == 'LOCK_SS_ONLY_ARCHETYPE':
        # 字段自肃→所有非该字段的怪兽被排斥
        return [所有非archetype的常用泛用怪兽]
    # ... 其他自肃类型
    return []
```

**自奏圣乐暗属性自肃示例**：

```
lock_type = LOCK_SS_ONLY_ATTRIBUTE
lock_attribute = 暗
timing = POST_ACTIVATION, TURN_END

# 1. D内冲突：纯暗属性卡组 → conflict_ratio ≈ 0
#    lock_penalty(D内) ≈ 0（现有模型结果）

# 2. D外机会成本：
#    被排斥泛用卡：灰流丽(炎, 0.95×7.5=7.13),
#                   增殖的G(地, 0.90×8.0=7.20),
#                   尼比鲁(光, 0.55×6.0=3.30),
#                   效果遮蒙者(光, 0.45×6.5=2.93),
#                   ...
#    ∑(play_rate × ICP × exclusion_degree) ≈ 7.13+7.20+3.30+2.93+... ≈ 25.0
#    archetype_purity ≈ 0.7（自奏圣乐卡组虽以本家为主但仍有空间）
#    purity_discount ≈ 0.6
#    opportunity_cost = 25.0 × 0.6 / 10.0 = 1.5

# 3. 总lock_penalty = D内冲突 + 机会成本 = 0 + 1.5 = 1.5
#    此1.5在ICP聚合中作为self_lock扣除——正确反映"暗属性自肃即使不冲突D中卡，
#    仍付出了排斥强力手坑的代价"
```

**与§9.5 deckbuilding_constraints的联动**：自肃机会成本维度从属于deckbuilding_constraints体系——它建模的不是"单卡自身的限制"，而是"这张卡对构筑的约束"。在EFF维度（§7）中，self_lock_opportunity_cost作为隐式成本纳入分母（反映"带这张卡→不能带某些强力泛用卡→EFF降低"）。

#### 4.3.0.2 "这个效果的发动后"后置自肃提取鲁棒性强化（P54新增·FIX-6）

> **问题**：自奏圣乐下级怪兽的自肃位于效果文本末尾，格式为"这个效果的发动后，直到回合结束时自己不是暗属性怪兽不能特殊召唤"。若效果分段（§2.6）或scope提取不精确，自肃可能被漏提取或关联到错误的Effect。

**增强正则**：

```python
# P54增强·后置自肃精确提取
POST_ACTIVATION_LOCK_PATTERNS = [
    # 模式1："这个效果的发动后，直到回合结束时[自肃内容]"（自奏标准模板）
    (r'这个效果的发动后[,，]直到回合结束时(.+?)(?:。|$)',
     'POST_ACTIVATION', 'TURN_END'),
    
    # 模式2："这个效果的发动后，[自肃内容]"（不含时间窗声明）
    (r'这个效果的发动后[,，](.+?)(?:。|$)',
     'POST_ACTIVATION', 'IMPLICIT_PERMANENT'),
    
    # 模式3："发动后，这个回合[自肃内容]"（旧式措辞）
    (r'(?:效果)?发动后[,，](?:这个回合|直到回合结束时)(.+?)(?:。|$)',
     'POST_ACTIVATION', 'TURN_END'),
]

def extract_post_activation_lock(effect_text):
    """
    从效果文本末尾提取后置自肃。

    关键规则：
    1. 后置自肃始终位于effect_text的**末尾**（在效果产出描述之后）
    2. 以"这个效果的发动后"或"发动后"开头
    3. 与效果本体的正收益产出独立——不在同一句号内
    """
    for pattern, timing, duration in POST_ACTIVATION_LOCK_PATTERNS:
        match = re.search(pattern, effect_text)
        if match:
            lock_raw_text = match.group(1)

            # 从lock_raw_text中提取自肃类型
            lock_type = classify_lock_from_text(lock_raw_text)
            # "不是暗属性怪兽不能特殊召唤" → LOCK_SS_ONLY_ATTRIBUTE(暗)

            return {
                'lock_type': lock_type,
                'timing': timing,      # POST_ACTIVATION
                'duration': duration,  # TURN_END
                'raw_text': lock_raw_text,
                'position_in_effect': 'TAIL',  # 位于效果末尾
            }
    return None  # 无后置自肃

def classify_lock_from_text(lock_text):
    """
    从自肃文本中分类自肃类型。
    例：
    - "不是暗属性怪兽不能特殊召唤" → LOCK_SS_ONLY_ATTRIBUTE(暗)
    - "不是「自奏圣乐」怪兽不能特殊召唤" → LOCK_SS_ONLY_ARCHETYPE(自奏圣乐)
    - "不能特殊召唤" → LOCK_SS_ALL
    """
    # 属性自肃："不是[属性]怪兽不能特殊召唤"
    attr_match = re.search(r'不是(.+?)怪兽不能特殊召唤', lock_text)
    if attr_match:
        attr_name = attr_match.group(1).strip()
        if attr_name in {'光', '暗', '地', '水', '炎', '风', '神'}:
            return ('LOCK_SS_ONLY_ATTRIBUTE', attr_name)

    # 字段自肃："不是「[字段]」怪兽不能特殊召唤"
    arch_match = re.search(r'不是「([^」]+)」怪兽不能特殊召唤', lock_text)
    if arch_match:
        return ('LOCK_SS_ONLY_ARCHETYPE', arch_match.group(1))

    # 纯文本自肃："不能特殊召唤"（无修饰）
    if '不能特殊召唤' in lock_text:
        return ('LOCK_SS_ALL', None)

    # ... 更多自肃类型
    return ('UNKNOWN_LOCK', lock_text)
```

**提取流程中的地位**：后置自肃提取在§2.6效果分段之后、§4.3自肃扣分之前执行。提取成功后：(1) 自肃文本从effect_text中剥离（不影响正收益原子的提取）；(2) 自肃关联到正确的Effect编号；(3) timing=POST_ACTIVATION自动设置对应的灵活性折扣（×0.7）。

#### 4.3.0.3 LOCK主语检测——"对方"自肃豁免（P54新增·FIX-8）

> **问题**：部分LOCK文本使用"对方不能特殊召唤"主语（限制对方行为→这是封锁/压制，非自肃）。若自肃提取正则将"对方不能特殊召唤"错误匹配为self_lock（自肃），会造成正面封锁被当作负面自肃扣分。

**修复规则**：在自肃提取前增加主语方向检测：

```python
def detect_lock_subject(lock_text):
    """
    检测LOCK文本的主语方向。
    返回: 'SELF'（自肃）、'OPPONENT'（封锁对方）、'BOTH'（双方）
    """
    # 若LOCK文本含"对方"且非"自己不是...对方..."等复合主语
    if '对方' in lock_text:
        if '自己' not in lock_text:
            return 'OPPONENT'  # 纯对方封锁 → 正面LOCK原子
        elif lock_text.index('对方') < lock_text.index('自己'):
            return 'OPPONENT'  # 主语是对方 → 正面LOCK原子

    # 若LOCK文本含"自己"或"这张卡"
    if '自己' in lock_text or '这张卡' in lock_text:
        return 'SELF'  # 自肃

    # 默认（无主语）→ 自肃
    return 'SELF'

# 使用规则：
subject = detect_lock_subject(lock_text)
if subject == 'OPPONENT':
    # 这不是自肃！是正面LOCK原子（LOCK_SCOPE: OPPONENT）
    # → 归类为§3.2.1的LOCK正面原子（非self_lock扣除）
    return ('LOCK_POSITIVE', classifiy_opponent_lock(lock_text))
elif subject == 'SELF':
    # 自肃 → 按§4.3常规流程处理
    return ('SELF_LOCK', classify_self_lock(lock_text))
```

---

### 4.3.1 FIELD_STATE_CONSTRAINT（场域状态约束·P50新增·ARCH-1）

> **P50-ARCH-1·设计目的**：区分场域状态约束与玩家行为自肃。框架的LOCK体系（§4.3）覆盖了"玩家不能做什么"（如LOCK_SS_ONLY_ARCHETYPE、LOCK_NO_ATTACK），但"场域上能同时存在什么"（如FIELD_ARCHETYPE_LIMIT）是状态层面的约束，非行为层面的自肃。

**FIELD_STATE_CONSTRAINT扣分表**：

| 约束类型 | 扣分 | 说明 |
|---------|------|------|
| FIELD_ARCHETYPE_LIMIT（字段数量锁·P50新增） | -1.5 + (limit-1)×0.5 | "「XX」怪兽在场上只能有N只表侧表示存在"。扣分反映字段内怪兽出场互斥的ISD折扣。limit=1时扣分=-1.5（最严——一次只能有1只），limit=2时扣分=-2.0（宽松些），limit≥3时扣分上限-2.5。此扣分独立于自肃惩罚（LOCK_*系列）——两维度叠加 |
| NAME_ON_FIELD_LIMIT（同名在场限制·P50新增） | -1.0 | "「XX」在场上只能有1张表侧表示存在"。扣分低于字段级限制因为范围更窄（仅同名卡） |
| CARD_TYPE_ON_FIELD_LIMIT（卡片类型在场限制·P50新增） | -2.0 | "特定类型卡在场上只能有N张"。范围介于字段级和全局级之间 |

**FIELD_STATE_CONSTRAINT与LOCK的区别**：
| 维度 | LOCK（玩家行为自肃） | FIELD_STATE_CONSTRAINT（场域状态约束） |
|------|----------------------|---------------------------------------|
| 约束对象 | 玩家能执行的操作 | 游戏状态的合法性 |
| 违反后果 | 操作不能执行 | 已有卡被规则送墓 |
| 可规避性 | 可以通过调整操作顺序 | 无法规避——状态是不可逆的 |
| ISD影响 | 间接（限制出场后的操作空间） | 直接（限制场上共存可能性） |
| SYN影响 | 间接（限制协同操作） | 直接（共字段卡互相竞争槽位→负协同） |

**联动说明**：当Card.field_slot_limits非空时：(1) §4.1.1的same_archetype_field_conflict自动应用ISD折扣；(2) §5.6的field_slot_conflict_discount自动调整trait_synergy中的同字段overlap值。FIELD_STATE_CONSTRAINT的扣分反映的是"约束本身"的设计成本，与ISD折扣和SYN折扣是三个独立维度。

### 4.4 ACC 聚合公式（P39-7更新·新增DDA维度）

```
ACC = clamp(
    0.30 × ISD
    + 0.30 × SEARCH_ACC
    + 0.20 × COND
    + 0.20 × DDA  # P39-7新增：需求驱动可达性
    , 0, 10
)
```

P39-7 权重调整说明：旧版权重 ISD 0.35/SEARCH_ACC 0.35/COND 0.30 → 新版 0.30/0.30/0.20/DDA 0.20。DDA 的权重与 COND 等同（均衡量"外在条件"），ISD 和 SEARCH_ACC 各削减 0.05 以腾出空间给新维度。总权重仍为 1.0。

### 4.5 D₆：卡组连贯性（Deck Coherence）

#### 4.5.0 设计动机

前五维（ICP/ACC/SYN/MAT/EFF）均为逐卡独立评分后取平均，无法检测"40张高分单卡拼在一起不能玩"的问题。典型症状：
- 35张Lv4怪兽抢每回合唯一的通召权
- 额外卡组有融合怪兽但主卡组无融合魔法
- Lv7+上级怪兽无祭品来源
- Starter/Extender/EndBoard比例严重失衡

D₆ 是**卡组级别**的评分维度，不参与逐卡评分，而是作为 deck_total 的**修正乘数**：

```
deck_total_final = deck_total_raw × coherence_multiplier
coherence_multiplier ∈ [0.70, 1.00]
```

#### 4.5.1 检查项

##### (a) 通召权竞争（Normal Summon Competition）

统计D中需要通常召唤才能出场的怪兽数量。每回合仅1次通召权，超过合理数量的怪兽会导致"手牌拥堵"——多张可通召怪在手上却只能拍1张。

| 通召怪数量 | 评分 | 说明 |
|---|---|---|
| ≤8 | 8.0~10.0 | 偏少，可能缺乏下级站场 |
| 8~12 | 9.0~10.0 | 可接受范围 |
| 12~18 | 10.0 | 理想范围 |
| 18~25 | 10.0→7.9 | 偏多，需3+回合铺开 |
| >25 | 7.9→3.0 | 严重拥堵 |

不占通召权的卡：魔法·陷阱、额外卡组怪兽、有SS_SELF自跳能力的怪兽、SUMMON_RULE特殊召唤怪兽。

##### (b) 额外卡组可达性（Extra Deck Accessibility）

对D中每张额外卡组怪兽，验证主卡组是否具备将其召唤出场的条件：

| 召唤方式 | 验证条件 |
|---|---|
| 融合 | D中存在融合魔法或融合召唤效果 |
| 同调 | D中存在调整怪兽 + 非调整怪兽能凑出目标等级 |
| 超量 | D中同等级怪兽≥2只 |
| 链接 | 主卡组怪兽数量≥link_rating |

评分 = summonable / total_extra × 10，线性映射。

##### (c) 祭品充足度（Tribute Accessibility）

对D中每张Lv5+可通常召唤怪兽，统计所需祭品数量，与D中祭品支援（token生成、自跳下级、追加通召、代替解放）对比：

| 支援/需求比 | 评分 |
|---|---|
| ≥1.5 | 10.0 |
| 1.0~1.5 | 8.0~10.0 |
| 0.5~1.0 | 5.0~8.0 |
| 0.25~0.5 | 2.0~5.0 |
| <0.25 | 1.0~2.0 |

##### (d) 角色平衡（Role Balance）

统计D中各角色（Starter/Extender/Handtrap/EndBoard/BoardBreaker/Searcher/Recovery）的数量，与理想区间对比。每角色偏离理想区间扣分，最终取各角色得分的均值。

| 角色 | 理想区间 (40卡卡组) |
|---|---|
| Starter | 6~12 |
| Extender | 5~10 |
| Handtrap | 4~9 |
| EndBoard | 3~8 |
| BoardBreaker | 2~6 |
| Searcher | 3~8 |
| Recovery | 2~5 |

#### 4.5.2 聚合与乘数

```
coherence = mean(通召竞争, 额外可达, 祭品充足, 角色平衡)
coherence_multiplier = 0.70 + 0.30 × (coherence / 10.0)
```

乘数下限0.70确保即使卡组连贯性极差，也不会完全否定单卡质量（保留70%的原始分）。上限1.00在连贯性满分时不扣分。

---

## 五、D₃：本家协同（Synergy, SYN）

### 5.1 卡组策略类型判定

扫描 D 中所有卡，按以下指标聚类：

| 指标 | 提取方式 |
|------|---------|
| SS 密度 | D 中每张卡的平均 SS 原子数 |
| 检索密度 | D 中每张卡的平均 SEARCH 原子数 |
| 阻抗密度 | D 中每张卡的平均 NEGATE + REMOVAL（Spell Speed ≥2）原子数 |
| 堆墓密度 | D 中每张卡的平均 MILL 原子数 |
| 抗性密度 | D 中每张卡的平均 PROTECTION 原子数 |
| 烧血密度 | D 中每张卡的平均 LP_DAMAGE 原子数 |
| 平均 ATK | D 中怪兽卡的 ATK 中位数 |

策略类型判定规则：

| 策略类型 | 判定条件 |
|---------|---------|
| COMBO（展开型） | SS 密度 > 1.0 且 检索密度 > 0.3 且 阻抗密度 > 0.2 |
| CONTROL（控制型） | 阻抗密度 > 0.8 且 抗性密度 > 0.3 |
| AGGRO（强攻型） | 平均 ATK > 2000 且 SS 密度 < 1.0 |
| BURN（烧血型） | 烧血密度 > 0.5 |
| MILL_STRATEGY（削卡型） | MILL 密度（对方卡组）> 0.3 |
| MIDRANGE（中速型） | 不符合上述任一，默认归类 |

若符合多条 → 选择指标最极端的那条。

### 5.2 触发入（Trigger-In, TI）

C 的效果是否触发 D 中其他卡的效果？

**TI 的 owner 方向性（ISSUE-3澄清）**：TI 仅扫描己方卡组 D，C 的产出若作用于对手场上（如"破坏对方场上1只怪兽"），该产出对己方 D 中"自己怪兽被破坏时"的触发条件不匹配（因为破坏的是对方怪兽）。对方怪兽被破坏应触发对手卡组 O 中的相关效果，这已在 MAT 的 OBB（§6.2）中体现（C 的去除能力对对手终端的压制），而非在己方 TI 中。框架此设计正确，无需修改。

```
TI_score = 0
for each X in D (X ≠ C):
    for each trigger_condition in X.effects[*].trigger_condition:
        for each atom in C.effects[*].atoms:
            if atom_matches_trigger(atom, trigger_condition, X):
                trigger_value = get_effect_value(X, matched_effect)  # 该触发效果的 ICP 价值
                trigger_prob = get_trigger_probability(atom, trigger_condition)
                timing_modifier = 1.0 if X.effects[matched].timing_word == "场合" else 0.6
                listener_specificity_discount = _get_listener_specificity_discount(trigger_condition, X.trigger_constraint)
                TI_score += trigger_value × trigger_prob × timing_modifier × match_discount × listener_specificity_discount
```

**atom_matches_trigger 判定**（核心：效果产出与触发条件的匹配）：

| 产出类型（atom） | 匹配触发条件 |
|-----------------|-------------|
| SS 召唤了怪兽 | ON_SPECIAL_SUMMON, ON_SUMMON。**召唤方式子类型匹配（P17修复）**：若 SS 的召唤方式可确定（如卡的效果执行的是"同调召唤"而非泛用"特殊召唤"），则额外匹配对应的 ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON / ON_XYZ_SUMMON / ON_LINK_SUMMON / ON_RITUAL_SUMMON / ON_PENDULUM_SUMMON 枚举。若 C 的产出是"同调召唤"而 X 的触发条件是 ON_SPECIAL_SUMMON（泛用），匹配成功但应用折扣 ×0.5（因为 X 的实际触发条件可能比泛用特召更窄）；若 X 的触发条件是 ON_SYNCHRO_SUMMON（精确），匹配成功且无折扣 |
| 将卡送去墓地 | ON_SENT_TO_GY |
| 破坏了卡 | ON_DESTROYED（被破坏触发）；ON_BATTLE_DESTROYED_OPPONENT_MONSTER（自身战斗破坏对方）。**卡片类型匹配修正（P0修复）**：破坏的是魔法卡/陷阱卡 vs 破坏的是怪兽，需分别匹配：(1) 若 C 破坏的是对方**魔法卡**（如链式参照中的魔法卡），仅在 X 的触发条件覆盖"卡被破坏"（非"怪兽被破坏"）时匹配；(2) 若 X 的触发条件为"自己场上的怪兽被破坏时" → 破坏魔法卡不触发；(3) 若 X 的触发条件为"自己场上的卡被破坏时"→ 破坏魔法卡可触发。为此在 atom_matches_trigger 中增加 `destroyed_card_type` 过滤维度 |
| 除外了卡 | ON_BANISHED（以及 ON_BANISHED_FROM_HAND / ON_BANISHED_FROM_GY / ON_BANISHED_FROM_HAND_GY / ON_BANISHED_FROM_FIELD）。**P25增强·GAP-5**：同 DESTROY 的卡片类型匹配修正——区分"怪兽被除外"vs"卡被除外"。同时检查 sub_type 来源约束：若 C 产出的除外事件是"从手卡除外"而 X 的触发条件是 ON_BANISHED_FROM_GY → 不匹配；若 X 使用泛用 ON_BANISHED（无来源限定）→ 匹配但应用折扣 ×0.7（泛用触发条件的窗口比来源限定宽，匹配到的概率自然更低） |
| 抽了卡 | ON_DRAW |
| 丢弃了卡 | ON_DISCARD |
| 解放了怪兽 | ON_TRIBUTED |
| 发动了效果/卡 | ON_ACTIVATION, ON_OTHER_CARD_ACTIVATE | **P58-4（留白标注）**：此行为孤儿行——框架原子目录无任何「发动效果」产出型原子（NEGATE_* 是响应而非产出，不映射），事件全集亦无 ON_ACTIVATION/ON_OTHER_CARD_ACTIVATE 两事件。代码维持现状（NEGATE_* 映射 [] 的注释正确）。若补实现需先新增窄化激活原子（如 ACTIVATE_SPELL/TRAP）并配 sub_type 过滤防稠密假环。 |
| 检索了卡（卡加入手卡） | ON_ADDED_TO_HAND（需额外添加此触发类别） |
| 特殊召唤自身 | ON_SPECIAL_SUMMON（且目标范围包含 C） |
| 生成了衍生物 | ON_SPECIAL_SUMMON |
| ATTACH_AS_XYZ_MATERIAL（将卡叠放为素材） | ON_ATTACHED_AS_XYZ_MATERIAL |
| COST_DETACH_XYZ_MATERIAL（取除超量素材） | ON_DETACHED_AS_XYZ_MATERIAL（取除后触发素材自身效果） |
| 等级变更（LEVEL_CHANGE_*） | 无直接触发条件（但可间接触发等级相关的条件效果） |
| 给予效果伤害（LP_DAMAGE / LP_DAMAGE_EQUAL_TO_ATK） | **ON_EFFECT_DAMAGE（P49-FIX-8）**。当C的产出为效果伤害时（LP_DAMAGE原子或LP_DAMAGE_EQUAL_TO_ATK原子），可触发D中监听"受到效果伤害时/场合"的卡。例：淘气仙星·科尔奇卡的效果伤害可触发淘气仙星·坎蒂娜等监听效果伤害的淘气仙星下级怪兽（对方受到效果伤害→坎蒂娜从手卡特召）。此映射此前缺失，导致~60+张烧血→触发链条断开。LP_DAMAGE与LP_DAMAGE_EQUAL_TO_ATK在TI映射中等价——两者均产生"对方受到效果伤害"这一事件，均匹配ON_EFFECT_DAMAGE触发条件 |
| 给予战斗伤害（LP_BATTLE_DAMAGE） | ON_BATTLE_DAMAGE。战斗伤害触发（区别于效果伤害），仅匹配监听"给予战斗伤害时"的卡 |
| 表示形式变更（BATTLE_POSITION_CHANGE） | 无直接触发条件（但可间接触发表示形式相关的效果，如"这张卡变成守备表示时"等） |
| 属性赋予/变更（ATTRIBUTE_CHANGE） | 无直接触发条件（但可间接触发属性相关效果） |
| 种族赋予/变更（RACE_CHANGE） | 无直接触发条件（但可间接触发种族相关效果） |

更精确的匹配需要检查产出目标是否在条件范围内（如"自己场上有[字段X]怪兽特殊召唤的场合"→ 检查产出的怪兽是否属于该字段）。

**附加条件匹配（Condition Filtering）**：
部分触发效果在基础触发条件上还有附加约束（如"被效果送去墓地的场合" vs "被送去墓地的场合"）。TI 匹配时需做二级检查：

1. **"被效果送去墓地" vs "被送去墓地"**：
   - 若 X 的触发条件文本含"被效果送去" → X 只在 C 的堆墓是"效果"（非cost/非规则送墓）时才触发
   - 若 C 的 MILL 是效果导致（trigger_condition 非 COST 非 SUMMON_RULE）→ 匹配成功
   - 若 C 的堆墓是 cost（如"丢弃1张手卡"）→ 对"被效果送去墓地"的 X 不匹配
2. **"被对方的效果送去墓地"**：
   - 仅在 C 的卡在对手卡组 O 中时考虑（即 MAT 视角）
3. **范围约束（如"自己场上的[字段]怪兽被送去墓地"）**：
   - 检查 C 的 MILL/破坏目标是否包含"自己场上"和该字段 ∈ {X 的 archetypes}
4. **TriggerConstraint 检查**：
   - 若 X.effect.trigger_constraint 存在（如 OPPONENT_MONSTER_IS_SPECIAL_SUMMONED），
     还需检查 C 的触发事件是否满足该约束 → 不满足则不匹配

**匹配精度折扣**：
若 TI 匹配时无法确认附加条件是否满足（数据不足无法精确判定），应用折扣因子：
- 附加条件明显的 → TI_score × 0.7（保守估计匹配可能虚高）
- 无附加条件（纯类型匹配）→ ×1.0
- 有 TriggerConstraint 过滤后仍然匹配 → ×0.85（约束收窄后触发概率自然降低）

**监听者泛用性折扣（listener_specificity_discount·P60-FIX-TI）**：

核心洞察：X 的触发条件固有特异性不同——ON_SUMMON/ON_SPECIAL_SUMMON 监听"任何召唤/特召"，泛用性最广；ON_FUSION_SUMMON/ON_SYNCHRO_SUMMON 等监听特定召唤方式，固有特异。若无此折扣，泛用监听者（手坑、泛用终端）因触发面宽→匹配到的 C 更多→TI 系统性虚高，导致打分系统反转"能玩"与"垃圾"的排序。

**discount = 0.35 + specificity × 0.65**，其中 specificity = min(inherent + scope_bonus, 1.0)

**inherent（触发条件固有特异性）**：

| 特异性等级 | 值 | 触发条件 |
|-----------|-----|---------|
| 极度泛用 | 0.00 | ON_SUMMON, ON_SPECIAL_SUMMON |
| 极度泛用 | 0.05 | ON_ANY |
| 高度泛用 | 0.10 | ON_DESTROYED, ON_SENT_TO_GY, ON_BANISHED, ON_RETURNED_TO_HAND, ON_RETURNED_TO_DECK, ON_LP_CHANGE |
| 高度泛用 | 0.15 | ON_DRAW, ON_ADDED_TO_HAND, ON_DISCARD, ON_BATTLE_DAMAGE |
| 高度泛用 | 0.20 | ON_TRIBUTED |
| 中度特异 | 0.30 | ON_NORMAL_SUMMON, ON_BATTLE_DESTROYED |
| 中度特异 | 0.40 | ON_EFFECT_DESTROYED, ON_EFFECT_DAMAGE |
| 中度特异 | 0.45 | ON_BANISHED_FROM_HAND/GY/FIELD/DECK, ON_BATTLE_DESTROYED_OPPONENT_MONSTER |
| 中度特异 | 0.50 | ON_BANISHED_FROM_HAND_GY, ON_SENT_TO_GY_BY_OWN, ON_DESTROYED_BY_OWN |
| 高度特异 | 0.60 | ON_DETACHED_AS_XYZ_MATERIAL, ON_OTHER_CARD_ACTIVATE |
| 高度特异 | 0.70 | ON_EQUIPPED, ON_ATTACHED_AS_XYZ_MATERIAL, ON_SPECIAL_SUMMON_ATTEMPT |
| 高度特异 | 0.80 | ON_FUSION_SUMMON, ON_SYNCHRO_SUMMON, ON_XYZ_SUMMON, ON_LINK_SUMMON, ON_RITUAL_SUMMON |

**scope_bonus（TRIGGER_SOURCE_SCOPE 约束附加特异性）**：
当 X 的 trigger_constraint 为 TRIGGER_SOURCE_SCOPE 且 scope 有意义时：
- EXACT_NAME → +0.40
- ARCHETYPE/ARCHETYPE_MONSTER/ARCHETYPE_CARD → +0.35
- MONSTER_CARD_TYPE_SINGLE → +0.30
- RACE/ATTRIBUTE/ABILITY → +0.25
- SELF_ONLY → +0.20
- 其他 → +0.15

**效果**：
- 纯 ON_SUMMON/ON_SPECIAL_SUMMON 无 scope → discount=0.35（最重折扣）
- ON_SPECIAL_SUMMON + ARCHETYPE scope → discount≈0.58（有字段约束，折扣减半）
- ON_FUSION_SUMMON 无 scope → discount≈0.87（固有特异，几乎无折扣）
- ON_SYNCHRO_SUMMON + ARCHETYPE scope → discount≈1.0（固有特异+字段约束→无折扣）

**TI 最终公式修订**：
```
TI_score += trigger_value × trigger_prob × timing_modifier × match_discount × listener_specificity_discount
```

**触发概率**：

| 情形 | 概率 |
|------|------|
| C 的效果是主动发动且激活后必然产生该产出 | 1.0 |
| C 的效果是必发效果（mandatory）| 1.0 |
| C 的效果是选发但有明确条件（如"1回合1次"） | 0.8 |
| C 的效果触发需要对手配合（如"对方把怪兽召唤时"） | 0.3 |
| C 的效果触发在对手回合（如"对方回合也能发动"） | 0.6 |
| C 的效果为复合延迟触发（CompoundTrigger） | compound_trigger_prob（见 §2.4.1） |

**P52新增·ARCH-2·成本事件→TI匹配桥接层（Cost-to-TI Bridge）**：

核心洞察：cost动作在游戏中不仅消耗资源——它还**产生事件**。"把自己场上1张永续魔法送去墓地"这个cost动作同时产生一个SEND_TO_GY事件。此事件可被D中其他卡的ON_SENT_TO_GY触发条件捕获，形成"C支付cost→触发X的遗言效果→C的价值=触发的连锁反应"的协同链条。

**cost_event_to_trigger_map（cost事件→触发条件映射表）**：

| cost类型 | 产生的TI事件类型 | 匹配的触发条件 | 事件参数 |
|---------|---------------|-------------|---------|
| COST_SEND_TO_GY | EVENT_SEND_TO_GY | ON_SENT_TO_GY, ON_SENT_TO_GY_BY_OWN | target_card_type(从scope提取), source_location=FIELD |
| COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY | EVENT_SEND_TO_GY | ON_SENT_TO_GY, ON_SENT_TO_GY_BY_OWN, 以及需检查target的card_type是否为SPELL/TRAP | target_card_type∈{CONTINUOUS_SPELL, CONTINUOUS_TRAP}, source_location=FIELD, owner=OWN |
| COST_TRIBUTE | EVENT_TRIBUTED | ON_TRIBUTED | target_card_type=MONSTER, source_location=FIELD |
| COST_DISCARD | EVENT_DISCARD | ON_DISCARD | target_card_type=ANY, source_location=HAND |
| COST_BANISH_SELF_FROM_FIELD | EVENT_BANISH | ON_BANISHED, ON_BANISHED_FROM_FIELD | target=C自身, source_location=FIELD |
| COST_BANISH_SELF_FROM_GY | EVENT_BANISH | ON_BANISHED, ON_BANISHED_FROM_GY | target=C自身, source_location=GY |
| COST_DESTROY_OWN | EVENT_DESTROY | ON_DESTROYED, ON_DESTROYED_BY_OWN | target_card_type(从scope提取), source_location=FIELD, owner=OWN |
| COST_SEND_SELF_TO_GY | EVENT_SEND_TO_GY | ON_SENT_TO_GY | target=C自身, source_location=FIELD |
| COST_DETACH_XYZ_MATERIAL | EVENT_DETACH_XYZ_MATERIAL | ON_DETACHED_AS_XYZ_MATERIAL | target=被取除的素材卡, source_location=ATTACHED |
| COST_RETURN_TO_HAND | EVENT_RETURN_TO_HAND | ON_RETURNED_TO_HAND | target(从scope提取), source_location=FIELD |

**cost TI匹配流程**：
```python
def calculate_cost_ti_score(C, D):
    """计算C的cost动作触发的TI价值"""
    cost_ti_score = 0.0
    for each effect in C.effects:
        for each cost_atom in effect.costs:
            # 1. 确定cost产生的TI事件类型
            cost_event_type = cost_event_to_trigger_map.get(cost_atom.type)
            if not cost_event_type:
                continue
            
            # 2. 提取cost事件的scope参数
            event_params = {
                'target_scope': cost_atom.scope_constraints,  # P52-FIX-3/10
                'source_location': cost_atom.source_location,
                'owner': 'OWN',  # cost总是对自己场上/手卡的卡操作
            }
            
            # 3. 在D中扫描匹配的触发条件
            for each X in D (X ≠ C):
                for each X_effect in X.effects:
                    # 检查X的trigger_condition是否匹配cost_event_type
                    if trigger_matches_cost_event(X_effect.trigger_condition, cost_event_type, event_params):
                        # 检查X的触发约束是否满足
                        if not violates_cost_event_constraint(X_effect.trigger_constraint, cost_atom):
                            triggered_value = get_effect_value(X, X_effect)
                            timing_modifier = 1.0 if X_effect.timing_word == IF else 0.6
                            # cost→TI加权：cost触发X的概率=1.0(C支付cost必然发生)，
                            # 但X效果本身的可选性折损
                            trigger_prob = 0.9 if not X_effect.is_mandatory else 1.0
                            cost_ti_score += triggered_value × trigger_prob × timing_modifier × 0.30
                            # 0.30折扣因子：cost→TI是间接价值（cost的主要目的是支付费用，
                            # 触发他者是"副作用"——但对此类卡这恰是主要价值）
    return min(3.0, cost_ti_score)
```

**与现有TI匹配的关系**：cost TI桥接是**附加**在现有TI匹配（effect产出→触发）之上的独立维度。两者并行计算：(1) effect TI = effect产出触发D中卡；(2) cost TI = cost动作触发D中卡。最终TI_score = effect_TI + cost_TI（两者无重复计数风险——effect产出和cost动作是不同的事件源）。

**cost_as_effect_flag联动（P52-ARCH-4）**：当C被标记为cost_as_effect_type时，cost TI的加权从×0.30提升至×0.70（cost=主要战略产出，触发他者的"副作用"实为主要目的）。板块轰击者：cost_TI = Σ(被触发的真龙遗言价值) × 0.70（而非普通卡的0.30）。

**P54新增·FIX-2·Cost TI主动利用桥接（Active Utilization Bridge）**：

原cost TI桥接（P52-ARCH-2）仅覆盖"被动触发"路径——cost事件→D中ON_*触发条件匹配。但还有一条重要路径：cost动作将卡移动到某个位置→为D中其他卡**创造可利用目标**（主动利用，非被动触发）。

```python
def calculate_active_utilization_synergy(C, D):
    """
    计算C的cost动作使目标卡移动到特定位置后，
    D中其他卡可利用该位置目标的额外价值。

    典型场景：
    - 自奏下级怪兽COST_BANISH_SELF_FROM_GY → 将自己从墓地移至除外区
      → 为伽拉忒亚的"以除外区机械族为对象回卡组"效果增加了一个可利用目标
    - COST_SEND_TO_GY（从场上）→ 为D中墓地苏生效果增加了一个苏生目标
    - COST_DISCARD → 为D中墓地回收效果增加了一个目标
    """
    active_util_score = 0.0

    for cost in C.costs:
        # 确定cost产生的"可利用目标"的位置和属性
        target_location = get_cost_target_location(cost)  # GY/BANISH/HAND等
        target_card_info = extract_target_card_info_from_cost(cost, C)
        # target_card_info包含：card_name, race, attribute, level, archetype等

        # 搜索D中所有可利用该位置目标的IGNITION/CONDITIONAL_IGNITION_FROM_*效果
        for X in D:
            if X == C:
                continue
            for effect in X.effects:
                # 检测X是否有以该位置为source_location的效果
                if effect_uses_location_as_source(effect, target_location):
                    # 检查X的效果scope是否匹配C被移动的卡
                    if scope_matches_target_card(effect.scope, target_card_info):
                        # C的cost为X的效果贡献了1个额外目标
                        # X效果的潜在目标总数N_expected = 估计D中满足scope的卡在该位置的期望数量
                        N_expected = estimate_expected_targets(effect, target_location, D)
                        if N_expected > 0:
                            # C的贡献 = X效果价值的1/N（每增加一个目标，边际价值递减）
                            contribution = effect.ICP / N_expected
                            contribution *= calculate_reachability_for_target(
                                C, target_location, effect
                            )
                            active_util_score += contribution * 0.25  # 主动利用折扣（不如被动触发直接）

    return min(2.0, active_util_score)

def effect_uses_location_as_source(effect, location):
    """
    判断效果是否以指定位置为操作源。
    例：伽拉忒亚效果②"以自己除外状态的1只机械族怪兽为对象"
    → source_location=BANISH, target_scope=RACE:机械族
    """
    for atom in effect.atoms:
        if hasattr(atom, 'source_locations') and location in atom.source_locations:
            return True
        # 检测取对象路径："以[N区域]的[scope]为对象"
        if atom.targets_how == OBJECT and location in get_scope_locations(atom.scopes_groups):
            return True
    return False

def estimate_expected_targets(effect, location, D):
    """
    估算D中满足effect的scope且在指定位置存在的卡的期望数量。
    对于自奏圣乐：伽拉忒亚回收除外区机械族→D中机械族怪兽约15张，
    期望在除外区的约2~3张（考虑自奏下级自除外行为），N_expected≈3
    """
    matching_cards = [c for c in D if scope_matches_target_card(effect.scope, c)]
    # 默认期望：D中满足scope的卡 × (1/3)（约1/3的此类卡可能在该位置）
    return max(1, len(matching_cards) / 3.0)
```

**自奏圣乐实例**：

```
C = 嬉游曲恶魔（墓地除外自身发动效果）
cost: COST_BANISH_SELF_FROM_GY → target_location=BANISH, target_card=嬉游曲恶魔(机械族,暗,自奏)

D中主动利用者：
1. 伽拉忒亚 效果②：以除外区机械族为对象回卡组
   → effect.ICP≈2.5（回收价值）, N_expected≈3（D中期望有3个除外区机械族）
   → contribution = 2.5 / 3 ≈ 0.83 × 0.25折扣 ≈ 0.21
2. 朗吉尔苏 效果①：以除外区自奏怪兽为对象回卡组
   → effect.ICP≈3.0, N_expected≈2, contribution = 3.0/2 × 0.25 = 0.375

active_util_score ≈ 0.21 + 0.375 = 0.585
```

此active_util_score在SYN维度中作为cost_TI的附加项加入：`total_cost_TI = passive_trigger_TI + active_util_score`。

---

### 5.3 触发出（Trigger-Out, TO）

D 中其他卡的效果是否触发/支援 C？

```
TO_score = 0
for each X in D (X ≠ C):
    # X 能否检索 C？（已在 SEARCH_ACC 中计分，此处只计算额外加成）
    
    # X 能否从卡组/墓地/除外特殊召唤 C？
    # 本条是本家检索/苏生引擎卡拿到高 TO 的命脉：X 把 C 召出来替 C 省下了 C 自己的出场成本。
    # quant代理：C 的出场难度 = (10.0 − C.ISD)。ISD 是"出场易度"语义（越高越易出场，通常怪兽≈10），
    # 取反义得到"被特召省下的成本"（通常怪兽≈0、难出终端≈6+），承载"同来源不同目标价值不同"的差异。
    # source 位置仅作二级修正（来源可达性），主值交给 C 的出场难度。
    SOURCE_RARITY = {DECK:1.0, HAND:1.0, EXTRA_DECK:0.9, GY:0.7, BANISH:0.7, FIELD:0.5, default:0.5}
    for each atom in X.effects[*].atoms:
        # atom.type 是"召唤别卡"的 SS（排除 SS_SELF_* / SS_TOKEN，它们不是把 C 召出来）
        if atom.type in {SS_FROM_DECK, SS_FROM_GY, SS_FROM_BANISH, SS_FROM_HAND, SS_FROM_EXTRA_DECK} \
           and scope_matches_any(atom.scopes_groups, C):
            difficulty = max(0.0, 10.0 − C.ISD)            # C 被特召省下的出场成本
            loc_rarity = max(SOURCE_RARITY[loc] for loc in atom.source_locations)  # 来源可达性二级修正
            TO_score += difficulty × loc_rarity × 1.0      # 归一化到 TO 量纲
    
    # X 的效果是否因 C 在场而增强？
    if has_conditional_boost_for_card(X, C):
        TO_score += 1.0  # C 在场时 X 效果增强
    
    # X 是否为 C 提供费用素材？
    # 例：X 能从卡组堆墓 → C 需要墓地有卡
    if provides_cost_resource(X, C):
        TO_score += 1.5
    
    # === 间接提供链接素材以帮助 C 出场（P22新增）===
    # 当 C 是链接怪兽时，D 中能产场值（生成Token、特召怪兽、从墓地苏生等）的卡
    # 都间接降低了 C 的链接召唤难度——更容易凑齐素材数量和满足关系性约束
    if C.monster_type == LINK:
        for each atom in X.effects[*].atoms:
            # X 产 Token → 每个Token可作1个链接素材
            if atom.type == SPECIAL_SUMMON and atom.subtype == SS_TOKEN:
                token_value = atom.value × 0.3  # Token作为链接素材的协同价值
                TO_score += token_value
            # X 从卡组/墓地特召怪兽 → 增加场上怪兽数，帮助凑齐链接素材
            if atom.type == SPECIAL_SUMMON and atom.subtype in {SS_FROM_DECK, SS_FROM_GY, SS_FROM_BANISH}:
                TO_score += 0.4  # 每次可产生的新怪兽都能用于链接召唤
            # X 有苏生/回收 → 复活墓地怪兽，间接提供链接素材
            if atom.type == RECOVER and atom.target_location in {RECOVER_TO_FIELD, RECOVER_TO_HAND}:
                TO_score += 0.3
            # X 能从手卡特召自身（Extender）→ 增加场值
            if atom.type in {SS_SELF_FROM_HAND, SS_SELF_FROM_GY, SS_SELF_FROM_HAND_GY}:
                TO_score += 0.25
        # 若 X 是链接怪兽且其 link_arrows 可指向 C 的素材区域 → 额外协同
        if X.monster_type == LINK and X.link_arrows and C.requires_co_linked:
            TO_score += 0.3  # X 的箭头可为 C 提供互相连接的可能
    
    # === P45新增·cost_synergy_bonus（DIV-2修复·软费用→SYN迁移）===
    # 当C的费用操作能触发X的正面效果时，成本折扣转移到SYN维度
    for each cost_atom in C.effects[*].costs:
        for each eff in X.effects:
            if cost_matches_trigger(cost_atom, eff.trigger_condition, X):
                # 如 C有COST_TRIBUTE 且 X有ON_TRIBUTED正面效果
                benefit_value = get_effect_value(X, eff)  # X被触发效果的价值
                cost_synergy_bonus = benefit_value × 0.2  # 20%传导率
                TO_score += cost_synergy_bonus
    
    # X 能否回收 C？
    for each atom in X.effects[*].atoms:
        if atom.type == RECOVER and matches(C, atom.scopes_groups):
            TO_score += 1.0
    
    # === 装备事件触发检测（P29新增·缺口2补充）===
    # 若 C 的原子效果类型会产生产出"卡被装备"的事件（EQUIP_FROM_FIELD_TO_SELF 或 EQUIP_TRANSFER），
    # 检查 D 中 X 是否有 ON_EQUIPPED 触发条件的效果可被此事件触发
    for each atom in C.effects[*].atoms:
        if atom.type in {EQUIP_FROM_FIELD_TO_SELF, EQUIP_TRANSFER}:
            for each eff in X.effects:
                if eff.trigger_condition == ON_EQUIPPED:
                    # X 可在卡被装备时触发 → C 的装备操作触发了 X
                    # 若 X 的触发条件还限定装备卡名（sub_type=EXACT_CARD_EQUIP），
                    # 需要装备卡名匹配
                    if eff.trigger_condition 存在 sub_type==EXACT_CARD_EQUIP:
                        # X 仅在特定卡名装备时触发
                        if eff 的 exact_card_constraint == atom 的目标卡名:
                            TO_score += 0.8  # 精确卡名匹配的触发
                    else:
                        TO_score += 0.5  # 泛用装备触发
    # 双向检测：X 的装备操作能否触发 C 的 ON_EQUIPPED
    for each atom in X.effects[*].atoms:
        if atom.type in {EQUIP_FROM_FIELD_TO_SELF, EQUIP_TRANSFER}:
            for each eff in C.effects:
                if eff.trigger_condition == ON_EQUIPPED:
                    TO_score += 0.5  # 反向触发也计入 TO

    # === 自我检索闭环检测（P20修复） ===
    # 若 C 有效果检索自身同名卡（SEARCH_EXACT_NAME 且 is_self_search=True），
    # 则形成自维持闭环：C①→发动→检索C②→下回合C②→发动→检索下一张
    # 此闭环不依赖 D 中其他卡，是 C 自身独立的循环能力
    for each effect in C.effects:
        for each atom in effect.atoms:
            if atom.type == SEARCH and atom.is_self_search:
                copies_in_D = count_copies_of(C.name, D)
                if copies_in_D >= 2:
                    # 有效循环次数 = copies - 1（首张发动后剩余可检索的张数）
                    loop_value = atom.value * (copies_in_D - 1) * 0.15
                    TO_score += min(loop_value, atom.value)  # 上限不超过单次检索价值
                    # 例：投入3张摇晃的目光 → loop=2×0.15×1.55(SEARCH_BY_MONSTER_CARD_TYPE) ≈ 0.465
    
    # X 能否通过清除对手场面为 C 创造安全的出场/站场环境？
    # （间接协同："战术空隙创造"型协同）
    if X 包含 REMOVAL 原子 and C.requires_normal_summon:
        # X 清除对手阻抗后，C 的通召更安全
        TO_score += 0.5  # 弱协同，但从场上清除阻抗的价值真实存在
    if X 包含 REMOVAL 原子 and C 是额外卡组怪兽 and C.ISD < 6:
        # X 清除对手场面后，C 的素材更安全出场
        TO_score += 0.3
    
    # X 提供的资源能否间接帮助 C？
    # （如 X 回收魔陷 → 魔陷帮助其他怪兽 → 其他怪兽帮助 C）
    # 追溯最多二层间接路径（一层已在旧版中，现扩展到二层）
    for each atom in X.effects[*].atoms:
        if atom.type == RECOVER and atom.scopes_groups 匹配"魔法·陷阱卡":
            # 第一层：检查 D 中是否有卡 Y 能利用回收的魔陷来帮助 C
            for each Y in D (Y ≠ X, Y ≠ C):
                if Y 能从回收的魔陷中获益 and Y 的效果能支援 C:
                    TO_score += 0.3  # 一层间接路径
                    
                    # 第二层：Y 的支援再间接影响 Z，Z 再影响 C
                    for each Z in D (Z ≠ X, Z ≠ Y, Z ≠ C):
                        if Z 能从 Y 的支援中获益 and Z 的效果能支援 C:
                            TO_score += 0.1  # 二层间接路径，折扣更深但非零
        
        # X 回收调整怪兽 → 调整可进行同调召唤 → 同调怪兽有强力效果（二层递推）
        if atom.type == RECOVER and atom.scopes_groups 匹配 ABILITY:TUNER:
            # 第一层：被回收的调整能帮助同调召唤
            TO_score += 0.3
            # 第二层：同调召唤出的终端怪兽的效果价值间接贡献
            # 统计 D 中能被此调整参与召唤的同调怪兽的 ICP 价值
            for each Synchro in D where Synchro.monster_type == SYNCHRO:
                if 被回收的调整等级 + D中某非调整等级 == Synchro.level:
                    TO_score += min(Synchro.ICP_atom_sum, 5.0) × 0.05  # 5% 折扣率
```

**P48新增·Protection-TO协同路径（GAP-15修复）**：C通过PASSIVE效果为scope内的其他卡提供保护时，产生非事件链的"生存增强"型TO协同——C的保护使队友更难被去除，间接提升队友的ICP和VUL。TO加分规则：(1) 检测C是否有PASSIVE效果且protection_target∈{SCOPE_OTHERS, SCOPE_ALL}；(2) 对D中每个被保护覆盖的队友：免疫类保护(IMMUNE)→+0.35/队友，代破类(DESTROY_SUBSTITUTE)→+0.25/队友；(3) 同字段额外溢价：+0.15/同字段受益队友；(4) 受益队友计数上限2.0，字段溢价上限0.6。此路径独立于传统的事件链TO（传统TO基于"C的原子产出→触发X的监听事件"），保护性TO基于"C的存在→降低X的VUL→X活得更久→产生更多ICP"的间接因果链 |

### 5.4 负协同（Negative Synergy, NS）

```
NS_score = 0
for each X in D (X ≠ C):
    # 通召权冲突
    if C.requires_normal_summon and X.requires_normal_summon:
        NS_score += 1.0  # 两者争夺同一次通召权
    
    # 自肃冲突
    for each lock in C.self_locks:
        if card_affected_by_lock(X, lock) and is_key_card(X, D):
            NS_score += 2.0  # C 的自肃封锁了 X 的核心效果
    
    # 资源冲突
    if consumes_shared_resource(C, X):
        # 例：C 需要除外墓地，X 需要墓地资源
        NS_score += 1.5
```

### 5.5 战术角色匹配（Role Match）

每张卡自动分类为若干战术角色（布尔判定）：

**R1: 启动件（Starter）**
- 在手卡且空场时，仅凭自身（+ 1 张卡通召/手卡特召）就能从卡组特召至少 1 只怪兽，或检索 1 张卡 + 自身特召
- 判定：C 的效果原子中包含 SS_FROM_DECK ≥ 1，或 (SEARCH ≥ 1 且 SS_SELF ≥ 1)

**R2: 展开件（Extender）**
- 自身可从手卡特召（不占通召），或可从墓地/除外自我苏生，或可从灵摆区自跳
- 判定：C 有 SS_SELF_FROM_HAND 或 SS_SELF_FROM_GY 或 SS_SELF_FROM_BANISH 或 SS_SELF_FROM_PENDULUM_ZONE 或 SS_SELF_FROM_HAND_GY

**R3: 检索件（Searcher）**
- 判定：SEARCH_DECK ≥ 1（任何类型）

**R4: 终端（End-board）**
- 留在场上时能在对方回合提供阻抗或持续场面压制
- 判定：(有 Quick Effect 或 spell_speed ≥ 2 或 陷阱卡) 且 (NEGATE ≥ 1 或 REMOVAL ≥ 1 或 持续锁定效果 或 LOCK ≥ 1)
- **PASSIVE 保护效果的 EndBoard 判定（新增·P18修复）**：若 C 有 trigger_condition == PASSIVE 且包含 PROTECTION 原子（参数化保护）或 extra_immunities（TARGET_IMMUNE / EFFECT_DESTROY_IMMUNE 等），且保护覆盖至少1只己方"其他怪兽"（非仅 SELF_ONLY），则视为"软终端"——
  - role_score 附加 +0.5（每个保护性 PASSIVE 效果），上限 +1.5
  - 软终端角色仅在真正的 EndBoard 角色（有 NEGATE/REMOVAL/LOCK）不匹配时生效
  - "其他怪兽"判定：scope != SELF_ONLY 或 scope_scopes_groups 中包含 ARCHETYPE/RACE/MONSTER_CARD_TYPE 等对己方卡池的约束
  - 示例："科技属 三叉戟投掷手"效果②（对方不能把链接端上的科技属同调怪兽作为效果的对象）→ 软终端 ×1
- **PASSIVE 型封锁（Floodgate）的 EndBoard 判定**：若 C 有 trigger_condition == PASSIVE 且包含 LOCK 原子，则自动匹配为 EndBoard 角色。role_score 贡献 +0.5 / 每个 LOCK 原子
- **代破效果（DESTROY_SUBSTITUTE）的 EndBoard 判定**（新增）：若 C 有 DESTROY_SUBSTITUTE 原子 → 视为"软阻抗"（对手需额外消耗1次去除才能清掉此卡）。role_score 附加 +0.5 / 每个 DESTROY_SUBSTITUTE 原子
- **事件触发型出场卡的 EndBoard 隐性贡献（P17修复）**：若 C 的出场是事件触发型（ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON / ON_XYZ_SUMMON / ON_LINK_SUMMON 等），其出场本身不产生阻抗，但出场后的存在可成为对手需要处理的"场面威胁"。在 D 中存在同调/融合/超量/链接等展开手段时，C 作为后续展开的组件具有隐性威胁值 → role_score 附加 +0.3（弱贡献，因需要先有其他展开动作）
- **覆盖面评估（Coverage Spectrum，P0修复）**：EndBoard 角色的阻抗覆盖面决定了其作为终端的实际价值。覆盖面过窄（如仅防魔法卡）的终端不应获得与广谱终端同等的 role_score：
  - **覆盖操作类型计数**（counter_coverage）：统计 C 的阻抗能响应哪些对方操作类型
    - 能响应怪兽效果发动 → +1.0（最常见的对方回合交互类型）
    - 能响应魔法卡发动 → +0.8（魔法卡在对方回合的发动频率低于怪兽效果）
    - 能响应陷阱卡发动 → +0.6（陷阱卡在对方回合发动较少）
    - 能响应怪兽召唤/特殊召唤 → +1.0（召唤响应是重要阻抗面）
    - 能响应攻击宣言 → +0.5（战斗阶段阻抗，次要交互面）
    - 持续型封锁（LOCK 原子）→ +1.5（永续类全场封锁，覆盖面最广）
  - counter_coverage 最大值为 5.4（全部覆盖+封锁）
  - **覆盖面乘数** = counter_coverage / 5.4（0~1之间）
  - 若仅能覆盖单一类型（如仅魔法卡，counter_coverage=0.8）→ 覆盖面乘数 = 0.8/5.4 ≈ 0.15
  - 若全覆盖（如"对方把卡/效果发动时无效并破坏"）→ 覆盖面乘数 = 1.0
  - 修正后的 role_score = 原 role_score × (0.25 + 0.75 × 覆盖面乘数)
  - 下限 0.25 确保即使覆盖面极窄的终端仍有最低限度的角色得分
  - 此修正确保窄覆盖面终端（如仅防魔法的"魔法反应机·袭式"）获得合理低得分，而广覆盖面终端（如"神之宣告"）获得高得分
- 陷阱卡特例：盖放的通常陷阱卡（spell_speed=2）天然满足"在对方回合发动"要求。若其效果含 NEGATE/REMOVAL → 直接判定为 End-board 角色。若效果为 LP 保护/回收等非阻抗效果 → 不判定为 End-board，归入其他匹配角色

**R5: 阻抗件（Handtrap / Disruption）**
- 能从手卡在对方回合发动，提供无效/去除
- 判定：spell_speed ≥ 2 且 condition_text 含"从手卡"且 (NEGATE ≥ 1 或 REMOVAL ≥ 1)

**R6: 续航件（Recovery）**
- 判定：RECOVER ≥ 1 或 SS_SELF_FROM_GY/BANISH ≥ 1

**R7: 解场件（Board Breaker）**
- 判定：REMOVAL ≥ 2（一次去除 2 张以上），或 (REMOVAL ≥ 1 且 非取对象 且 范围含"全部")，或 (REMOVAL ≥ 1 且 scope 为 ANY_CARD_ON_FIELD / WHOLE_FIELD / ANY_CARD（场上任意1张，泛用单点去除）)
- 说明：高质量单点去除（如"选场上1张卡里侧表示除外"）即使只有1张，因其泛用性（不限怪兽/魔陷/表侧/里侧），也应被识别为解场能力

**R8: 废件（Garnet）**
- 被 D 中 ≥ 2 张其他卡通过精确卡名检索/特召
- 且其自身 ICP < 2.0
- 且无自身特召手段

**R9: 战力增幅件（Buffer）**
- 为场上怪兽提供 ATK/DEF 增益效果，且增益效果 ≥ 1 个原子
- 判定：C 的效果原子中包含 ATK_GAIN ≥ 1 或 DEF_GAIN ≥ 1（任意子类型）
- 注意：若 C 已被归类为其他角色（如 R4 终端 + Buffer）→ 优先保留已有角色，Buffer 仅用于未被 R1~R8 覆盖的卡
- 说明：覆盖"No.20 蚁岩土 辉蚁"等纯 ATK 提升类辅助卡，使其在角色匹配中获得基本得分

**R10: 功能性件（Utility）**
- 有可量化的正面效果但无法归入 R1~R9 的任何角色
- 包括但不限于：属性赋予、种族变更、表示形式变更、等级变更、LP回复（作为主要效果）、指示物放置（作为主要效果）等
- 判定：C 的总效果原子数（仅正收益原子）> 0 且所有 R1~R9 角色判定均为 False
- Utility 的 role_score 基础加成 = 1.0（不填空白也有效果），填补0角色得分缺口

**R11: 打手型终端（Beatstick）**
- 高ATK且无典型终端阻抗（无NEGATE/REMOVAL Quick Effect），但作为高战力怪兽留在场上施加场面压力
- 判定：C.card_type == MONSTER 且 C.atk ≥ 2500 且 无 NEGATE 原子 且 无 spell_speed≥2 的 REMOVAL 原子 且 R1~R8 均为False 且 R9 (Buffer) 非唯一匹配
- 典型例子："灰烬龙 落胤龙"（ATK 2500+自身增益 → 约3500，无阻抗但有遗言检索）
- Beatstick 的 role_score 基础加成 = 2.0（高ATK的场面价值）
- 若同时匹配 R9 (Buffer) 且 ATK ≥ 3000 → role_score 额外 +0.5（打手+Buffer双重价值）

**R12: 遗言型资源补充（GrudgeFloater）**
- 离场/送墓后触发正面收益（检索/特召/回收等），但不是传统的FLOATING遗言（特召怪兽），而是提供资源续航
- 判定：Effect.trigger_condition ∈ {ON_SENT_TO_GY, FLOAT_SENT_TO_GY, AUTO_APPLY_FLAG_THEN_TRIGGER} 且该 Effect 含有 SEARCH / SPECIAL_SUMMON / RECOVER 原子（非自身特召），且不是R5(Handtrap)或R4(EndBoard)
- 典型例子："灰烬龙 落胤龙"效果③（送墓后结束阶段检索/特召「教导」或「阿不思的落胤」）
- GrudgeFloater 的 role_score 基础加成 = 2.5（送墓后补偿资源，降低对手去除你怪兽的意愿）
- 若该遗言效果触发条件为 AUTO_APPLY_FLAG_THEN_TRIGGER（复合延迟触发）→ role_score ×0.8（延迟触发不如即时触发有价值）

**R13: 刻度提供者（Scale Provider）**
- 灵摆怪兽，为灵摆卡组提供合适的灵摆刻度
- 判定：C.card_type == MONSTER 且 C.monster_type == PENDULUM 且 (C.pendulum_scale ≤ 2 或 C.pendulum_scale ≥ 7)
- Scale Provider 的 role_score 基础加成 = 2.5（极端刻度在灵摆卡组中是稀缺资源）；若 ≤1 或 ≥8 → +3.0（最极端刻度，价值最高）
- 若 D 中已有 ≥3 张同侧刻度（低或高）的灵摆卡 → role_score ×0.5（刻度供给已充足）

**R14: 调整提供者（Tuner Provider）**
- 调整怪兽，在同调卡组中作为同调召唤的必要组件
- 判定：C.is_tuner == True 且 C.level 与 D 中非调整怪兽的等级能凑出至少1个合法同调等级
- Tuner Provider 的 role_score 基础加成 = 2.0（同调召唤不可或缺）；若 D 中同调怪兽 ≥ 5 → +0.5（同调密度高时更稀缺）
- 若 D 中调整怪兽 ≥ 5 → role_score ×0.5（调整已充足）

**R15: 堆墓触发件（Mill Trigger）**
- 核心价值在于将卡从卡组送去墓地以触发其他卡的送墓效果，自身即是展开引擎
- 判定：C 的任何 Effect 包含 MILL 原子（source_locations 含 DECK）且该 MILL 可触发 D 中 ≥ 1 张卡的 ON_SENT_TO_GY 或 ON_DESTROYED 效果
- Mill Trigger 的 role_score 基础加成 = 2.5（堆墓是展开的核心引擎，单次堆墓可间接创造多头价值）
- 若该 MILL 效果没有频率限制或为 SOFT_OPT → role_score 额外 +1.0（可反复堆墓）
- 若 D 中 ≥ 3 张卡的送墓触发效果可被此 MILL 触发 → role_score 额外 +1.0（多线触发，引擎价值更高）

**R16: 表示形式干扰件（BattlePositionChanger）**
- 核心价值在于改变场上怪兽的表示形式（攻↔守、以里代攻），干扰对手攻击节奏或暴露对方低DEF怪兽
- 判定：C 的任何 Effect 包含 BATTLE_POSITION_CHANGE 原子（任何子类型）且价值 ≥ 0.8
- BattlePositionChanger 的 role_score 基础加成 = 1.5（辅助性干扰）；若含 TO_DEFENSE_OPPONENT_ALL 全体防御变更 → 2.5
- 若该效果可同时用于攻守双向（既有 TO_DEFENSE 又有 TO_ATTACK）→ role_score 额外 +0.5（战术灵活性）
- 若该效果为 spell_speed ≥ 2（可在对方回合发动）→ role_score 额外 +1.0（即时干扰价值接近手坑）

**R17: 融合召唤即时收益终端（FusionPayout，ISSUE-8修复·新增）**
- 核心价值在于融合召唤成功时一次性赚取大量场面优势（烧血、破坏、检索等），而非作为持续阻抗留在场上
- 判定：C.card_type == MONSTER 且 C.monster_type == FUSION 且 trigger_condition == ON_FUSION_SUMMON 且 该 Effect 同时包含以下至少两类原子：
  - LP_DAMAGE / LP_DAMAGE_EQUAL_TO_ATK（烧血）
  - DESTROY / BANISH / BOUNCE / SEND_TO_GY（去除）
  - SEARCH / DRAW（检索/抽卡）
  - SPECIAL_SUMMON（特召其他怪兽）
  - RECOVER（回收）
  （即：融合召唤时一次性产生多类型价值）
- FusionPayout 的 role_score 基础加成 = 2.0（中盘融合终端的即时价值）。具体值由产出原子总数决定：
  - 2 类产出 → +2.0
  - 3 类产出 → +2.5
  - 4 类以上 → +3.0
- 若融合召唤的触发是"自身约束"（文本含"这张卡融合召唤成功时"，而非任意融合）→ role_score ×0.85（仅自身融合召唤才能触发，不是泛用的融合召唤增益件）
- 区别于 R4 (EndBoard)：FusionPayout 是出场时的一次性即时价值，R4 是留场后持续提供的阻抗。两者可并存（如融合怪兽既有出场效果又有留场效果）
- 区别于 R11 (Beatstick)：FusionPayout 侧重融合召唤时的效果爆发，Beatstick 侧重高ATK站场。若同时满足 → 取两者最高 role_score（非叠加，避免重复计分）
- 典型例子："娱乐伙伴 机炮食尸鬼"（融合召唤时→烧血+破坏+ATK烧血，3类产出→+2.5）
- 典型例子："至爱英雄 火焰翼侠"（融合召唤时→ATK增益+破坏，2类产出→+2.0）

**R18: 链接攀爬中转件（LinkClimber，P22新增）**
- 核心价值在于作为链接召唤的中间跳板——低LINK值的链接怪兽出场后产生去除/检索/回收等即时价值，自身可继续作为高LINK值链接怪兽的素材攀爬
- 判定：C.card_type == MONSTER 且 C.monster_type == LINK 且 C.link_rating ≤ 3 且 满足以下条件之一：
  a. **素材转化+去除**：trigger_condition == ON_LINK_SUMMON 且有 REMOVAL ≥ 1（出场时去除对方场上卡），且素材要求不苛刻（specificity ≥ 0.4）
  b. **素材转化+资源**：trigger_condition == ON_LINK_SUMMON 且有 DRAW / SEARCH / RECOVER ≥ 1（出场时赚资源）
- LinkClimber 的 role_score 基础加成 = 2.0（链接攀爬中转的战术价值）。具体值由素材阀值决定：
  - C.link_rating == 1 → +2.5（最灵活的中转件，仅需1素材即可出场并产生价值，性价比极高）
  - C.link_rating == 2 → +2.0（常见中型中转件，需要2素材，如 Knightmare Phoenix）
  - C.link_rating == 3 → +1.5（较高LINK的中转件，需要3素材，攀爬灵活性下降）
- 若触发条件为"自身约束"（文本含"这张卡连接召唤成功时"）→ role_score ×0.85（仅自身链接召唤触发）
- 若素材要求宽松（任意怪兽×N，specificity ≥ 0.7）→ role_score ×1.1（泛用中转件溢价）
- 区别于 R7 (BoardBreaker)：LinkClimber 侧重"出场后继续作为素材攀爬"的战术角色，而非仅一次去除。若同时满足 R7 → 取两者最高 role_score
- 区别于 R10 (Utility)：LinkClimber 是主动战术节点，Utility 是被动功能件。两者可并存（如 Knightmare Phoenix = R18 + R10）
- 典型例子：
  - Knightmare Phoenix（Link-2，出场破坏1张魔陷+条件抽卡，素材"卡名不同的怪兽2只"）→ R18 + R10
  - 解码语者 扩展（Link-3，可解放自己区域怪兽获效果，素材2+）→ R18
  - 圣光的护封剑灵（Link-1，出场检索，素材"怪兽1只"）→ R18 + R3

**策略权重修饰（R18 LinkClimber，P22新增）**：

| 策略类型 | LinkClimber 权重 |
|---------|-----------------|
| COMBO | ×1.5 |
| CONTROL | ×0.8 |
| AGGRO | ×1.0 |
| BURN | ×0.7 |
| MIDRANGE | ×1.2 |

角色匹配得分：

```
role_score = 0

# === 角色质量评估函数（P20修复） ===
# 当角色计数溢出时，仍保留最低质量保底，防止独特能力被完全忽略
# 每个角色的"溢出"分支不再返回 0，而是返回 quality_bonus（最低 0.15 × base_bonus）

def assess_searcher_quality(C):
    """评估检索件的质量（精确度+自指溢价+范围广度）"""
    quality = 0
    for effect in C.effects:
        for atom in effect.atoms:
            if atom.type in SEARCH subtypes:
                # 精确度贡献：SEARCH_ARCHETYPE=1.8, SEARCH_EXACT_NAME=1.5, SEARCH_BY_MONSTER_CARD_TYPE=1.55, SEARCH_ANY_MONSTER=1.5, SEARCH_RACE=1.3
                precision_score = SEARCH_SUBTYPE_VALUES.get(atom.subtype, 1.0)
                # 自指检索溢价
                self_search_bonus = 0.3 if (atom.subtype == SEARCH_EXACT_NAME and atom.is_self_search) else 0
                # OR产出（可检索A或B）灵活性加成
                or_bonus = 0.2 if len(atom.scopes_groups) > 1 else 0
                quality += precision_score + self_search_bonus + or_bonus
    return quality / max(1, count_searcher_atoms(C))

def assess_endboard_quality(C):
    """评估终端的质量（阻抗覆盖面+原子价值总和）"""
    # counter_coverage 见 §5.5 R4 覆盖面评估
    coverage = calculate_counter_coverage(C)  # 0~5.4
    negation_value = sum(atom.value for atom in C if atom.type in NEGATION subtypes)
    removal_value = sum(atom.value for atom in C if atom.type in REMOVAL subtypes)
    lock_value = sum(atom.value for atom in C if atom.type in LOCK subtypes)
    return (coverage / 5.4) * 3.0 + (negation_value + removal_value + lock_value) * 0.5

def assess_breaker_quality(C):
    """评估解场件的质量（去除原子价值+非取对象+scope广度）"""
    quality = 0
    for atom in C.effects[*].atoms where atom.type in REMOVAL subtypes:
        quality += atom.value
        if not atom.is_targeting: quality += 1.0  # 非取对象加成
        if atom.scopes_groups covers "全部": quality += 0.5  # 全场去除加成
    return quality

# R1~R8 角色匹配（P20修复：溢出分支加入质量保底）
for each role in [Starter, Extender, Searcher, EndBoard, Handtrap, Recovery, BoardBreaker]:
    if C matches role:
        role_count_in_D = count_cards_with_role(D, role)  # 不含 C
        if role_count_in_D == 0:
            role_score += 3.0   # 填补空白
        elif role_count_in_D <= 2:
            role_score += 1.5   # 增强薄弱环节
        elif role_count_in_D <= 5:
            role_score += 0.5   # 常规补充
        else:
            # P20修复：溢出时不再返回0，而是质量保底 + 质量加成
            # 统计 D 中同角色卡的质量中位数
            quality_scores_D = [assess_generic_role_quality(X, role) for X in D if X matches role]
            median_quality = median(quality_scores_D) if quality_scores_D else 0
            C_quality = assess_generic_role_quality(C, role)
            quality_bonus = max(0, C_quality - median_quality) * 0.5
            role_score += max(0.15, quality_bonus)  # 最少15%保底

# R9 Buffer（战力增幅件）角色匹配
if C matches Buffer:
    role_count_in_D = count_cards_with_role(D, Buffer)
    if role_count_in_D == 0:
        role_score += 2.0   # 填补ATK提升空白
    elif role_count_in_D <= 2:
        role_score += 1.0
    elif role_count_in_D <= 5:
        role_score += 0.3
    else:
        role_score += 0.10 * 2.0  # P20修复：溢出时最低10%保底，兼顾同角色质量差异

# R10 Utility（功能性件）角色匹配
if C matches Utility:
    role_count_in_D = count_cards_with_role(D, Utility)
    if role_count_in_D == 0:
        role_score += 1.5   # 提供独特功能性
    elif role_count_in_D <= 3:
        role_score += 0.8
    elif role_count_in_D <= 6:
        role_score += 0.3
    else:
        role_score += 0.10 * 1.5  # P20修复：溢出时最低10%保底

# R11 Beatstick（打手型终端）角色匹配
if C matches Beatstick:
    role_count_in_D = count_cards_with_role(D, Beatstick)
    if role_count_in_D == 0:
        role_score += 2.0   # 场面打手
    elif role_count_in_D <= 2:
        role_score += 1.0
    elif role_count_in_D <= 4:
        role_score += 0.5
    else:
        role_score += 0.10 * 2.0  # P20修复：溢出时最低10%保底
    # 额外：若同时匹配 R9 Buffer → 额外加成
    if C matches Buffer and C.atk >= 3000:
        role_score += 0.5

# R12 GrudgeFloater（遗言型资源补充）角色匹配
if C matches GrudgeFloater:
    role_count_in_D = count_cards_with_role(D, GrudgeFloater)
    if role_count_in_D == 0:
        role_score += 2.5   # 遗言续航填补卡组韧性
    elif role_count_in_D <= 1:
        role_score += 1.5   # 遗言角色通常每卡组1~2个足够
    elif role_count_in_D <= 3:
        role_score += 0.5
    else:
        role_score += 0.10 * 2.5  # P20修复：溢出时最低10%保底

# R13 Scale Provider（刻度提供者）角色匹配
if C matches ScaleProvider:
    role_count_in_D = count_cards_with_role(D, ScaleProvider)
    base_bonus = 3.0 if C.pendulum_scale <= 1 or C.pendulum_scale >= 8 else 2.5
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 2:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# R14 Tuner Provider（调整提供者）角色匹配
if C matches TunerProvider:
    role_count_in_D = count_cards_with_role(D, TunerProvider)
    synchro_count = count_synchro_in_D(D)
    base_bonus = 2.0 + (0.5 if synchro_count >= 5 else 0)
    if role_count_in_D <= 2:
        role_score += base_bonus
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.5
    elif role_count_in_D <= 6:
        role_score += base_bonus * 0.2
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# R15 Mill Trigger（堆墓触发件）角色匹配
if C matches MillTrigger:
    role_count_in_D = count_cards_with_role(D, MillTrigger)
    triggered_cards_in_D = count_cards_triggered_by_mill(D, C)
    base_bonus = 2.5 + (1.0 if triggered_cards_in_D >= 3 else 0)  # 多线触发额外加分
    if role_count_in_D == 0:
        role_score += base_bonus  # 核心引擎，价值最高
    elif role_count_in_D <= 1:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 3:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

if C matches Garnet:
    role_score -= 3.0  # 废件是负资产

# R16 BattlePositionChanger（表示形式干扰件）角色匹配
if C matches BattlePositionChanger:
    role_count_in_D = count_cards_with_role(D, BattlePositionChanger)
    base_bonus = 1.5  # 表示形式变更是辅助性干扰，不如直接去除
    if C 有 TO_DEFENSE_OPPONENT_ALL 原子:
        base_bonus = 2.5  # 群体表示形式变更有战术价值（全体封锁攻击）
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 2:
        role_score += base_bonus * 0.5
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.2
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# R17 FusionPayout（融合召唤即时收益终端）角色匹配（ISSUE-8修复·新增）
if C matches FusionPayout:
    role_count_in_D = count_cards_with_role(D, FusionPayout)
    # 计算产出类别数
    output_categories = count_unique_atom_categories_in_fusion_trigger_effect(C)
    if output_categories >= 4:
        base_bonus = 3.0
    elif output_categories >= 3:
        base_bonus = 2.5
    else:
        base_bonus = 2.0
    # 自身约束折扣
    if C的融合触发效果为"自身约束"（文本含"这张卡融合召唤成功时"）:
        base_bonus *= 0.85
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 2:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# 若 C 同时匹配 R17 FusionPayout 和 R11 Beatstick → 取最大值（非叠加，避免重复计分）
if C matches FusionPayout and C matches Beatstick:
    role_score = max(base_bonus_fusion_payout, base_bonus_beatstick)

# R18 LinkClimber（链接攀爬中转件）角色匹配（P22新增）
if C matches LinkClimber:
    role_count_in_D = count_cards_with_role(D, LinkClimber)
    # 计算基础加成（由link_rating决定）
    if C.link_rating == 1:
        base_bonus = 2.5
    elif C.link_rating == 2:
        base_bonus = 2.0
    else:  # link_rating == 3
        base_bonus = 1.5
    # 自身约束折扣
    if C的链接触发效果为"自身约束"（文本含"这张卡连接召唤成功时"）:
        base_bonus *= 0.85
    # 泛用性溢价
    if C的素材 specificity >= 0.7:  # 任意怪兽素材，泛用中转件
        base_bonus *= 1.1
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 2:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# 若 C 同时匹配 R18 LinkClimber 和 R7 BoardBreaker → 取最大值
if C matches LinkClimber and C matches BoardBreaker:
    role_score = max(base_bonus_linkclimber, base_bonus_breaker)

# R19 TributeFodder（祭品提供件）角色匹配（P24新增·G16）
if C matches TributeFodder:
    role_count_in_D = count_cards_with_role(D, TributeFodder)
    # 计算基础加成（由"可作为N只解放"决定）
    tribute_count = 提取C的TRIBUTE_SUBSTITUTE_DOUBLE原子的倍率（默认2）
    if tribute_count >= 3:
        base_bonus = 2.0
    else:  # 2只
        base_bonus = 1.5
    # 自身特召可用性：若该卡可从手卡自跳（SS_SELF_FROM_HAND）→ 无需消耗通召即可成为祭品
    if C 有效果含 SS_SELF_FROM_HAND 或 SS_SELF_FROM_GY 或 IGNITION_FROM_HAND:
        base_bonus *= 1.5  # 自跳后立即充当祭品，战略价值倍增
    # D中上级怪兽密度：无"被服务对象"则此角色价值缩水
    lv5plus_count = count_monsters_in_D_with_level_ge(D, 5)
    if lv5plus_count < 2:
        base_bonus *= 0.3  # 几乎无人利用此属性
    elif lv5plus_count < 4:
        base_bonus *= 0.7
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 2:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 4:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

# R21 SacrificeOutlet（永续魔陷牺牲引擎·P52新增·FIX-6）
# 核心价值：以牺牲己方特定卡片类型/位置的卡为cost，通过cost事件触发D中其他卡的正面效果
# 板块轰击者是典型R21卡——effect(LP_DAMAGE 500≈0.18)几乎无价值，真正价值=cost送永续魔陷→触发真龙遗言
if C matches SacrificeOutlet:
    # 判定条件（全部满足）：
    # 1. C有至少1个cost原子（cost_type in CostAtom枚举，已通过主解析器或LegacyFallbackParser识别）
    # 2. 该cost动作产生可触发TI事件（SEND_TO_GY / DESTROY / TRIBUTE / BANISH SELF等）——见§5.2 cost_event_TI_bridge
    # 3. C自身effect产出价值的ICP < 1.0（effect不是主要战略产出来源）
    # 4. D中存在≥2张卡可被cost事件触发（cost→TI链条至少2跳）
    #    检测：遍历D中所有卡的trigger_condition，检查是否有≥2个ON_SENT_TO_GY/ON_DESTROYED等匹配cost事件的正面效果
    
    # 角色价值 = 传导效率
    chain_efficiency = 0.0
    cost_ti_events = get_cost_ti_events(C)  # C的cost动作产生的TI事件列表
    
    for each cost_event in cost_ti_events:
        for each X in D (X ≠ C):
            for each trigger_condition in X.effects[*].trigger_condition:
                if atom_matches_trigger(cost_event, trigger_condition, X):
                    triggered_value = get_effect_value(X, matched_effect)
                    trigger_prob = get_trigger_probability(cost_event, trigger_condition)
                    # 传导效率：cost事件触发X→X产出价值→链式反应
                    chain_efficiency += triggered_value × trigger_prob × 0.35
    
    chain_efficiency = min(3.0, chain_efficiency)  # 上限
    role_count_in_D = count_cards_with_role(D, SacrificeOutlet)
    
    if role_count_in_D == 0:
        role_score += chain_efficiency * 1.0  # 唯一引擎件
    elif role_count_in_D <= 3:
        role_score += chain_efficiency * 0.6
    else:
        role_score += chain_efficiency * 0.3  # 引擎件过多→边际价值递减
    
    # 板块轰击者示例：假设D中有真龙拳士(ON_SENT_TO_GY触发检索，价值≈1.5)和真龙导士(ON_SENT_TO_GY触发破坏，价值≈1.8)
    # → chain_efficiency = (1.5 + 1.8) × 0.35 = 1.155
    # → role_score += 1.155（作为唯一引擎件）

# R20 GenericMaterialFodder（泛用素材件·P37新增·通常怪兽覆盖修复）
# 核心价值在于无特殊效果但等级/种族/属性适合作为 D 中其他怪兽的素材
# 对应分析 §3.6 "通常怪兽作为专用素材的特殊价值未建模"
if C matches GenericMaterialFodder:
    # 判定条件：
    # 1. C 无任何正面效果原子（或仅 BATTLE_STAT_VALUE）
    # 2. C.card_type == MONSTER
    # 3. C 的等级/种族/属性组合在 D 中有至少 1 张卡可将 C 用作素材
    #    素材类型：同调(非调整)、超量(同等级)、链接(任意)、融合(种族/属性匹配)、仪式(等级合计)
    role_count_in_D = count_cards_with_role(D, GenericMaterialFodder)
    
    # 计算素材适配度
    material_adaptability = 0.0
    for each M in D where M.requires_material(C):
        # M 可以使用 C 作为素材
        if M.material_requirement 含 RACE 约束且 C.race 匹配:
            material_adaptability += 0.3
        elif M.material_requirement 含 ATTRIBUTE 约束且 C.attribute 匹配:
            material_adaptability += 0.3
        elif M.material_requirement 含 LEVEL 约束且 C.level 匹配:
            material_adaptability += 0.3
        elif M.material_requirement 含 ARCHETYPE 约束且 C 的 archetypes 匹配:
            material_adaptability += 0.5
        elif M.material_requirement specificity >= 0.5:  # 宽松素材要求（如"怪兽2只"）
            material_adaptability += 0.2
    
    # 素材适配度转换为角色得分
    base_bonus = min(2.0, material_adaptability * 1.5)
    
    # === P38增强·G3/G4：通常怪兽专用支援卡的分层协同价值 ===
    # 旧版（P37）将所有通常怪兽支援卡压缩为统一0.3溢价（normal_fodder_bonus），
    # 未区分"丢弃通常怪兽抽2"（凡人的施舍）、"通常怪兽加攻"（魔之试炼室）、
    # "只能选通常怪兽为对象"（苦涩的默札）等不同效用级。
    # P38修复：按D中通常怪兽专用支援卡的效用级分层计分。
    if C.monster_type == NORMAL:
        normal_fodder_bonus = 0.0
        for each X in D where X 有"通常怪兽"关键词:
            # 检查 X 的效果文本中"通常怪兽"的出现上下文
            if X 提供"丢弃通常怪兽→抽N张"或"破坏通常怪兽→抽N张":
                normal_fodder_bonus += 0.8  # 高价值：抽滤引擎
            elif X 提供"通常怪兽加攻/效果免疫"或"仅以通常怪兽为对象"（如"魔之试炼室"、"苦涩的默札"）:
                normal_fodder_bonus += 0.5  # 中等价值：战斗/效果增益
            elif X 提供"通常怪兽检索/特召":
                normal_fodder_bonus += 0.6  # 中高价值：专属检索
            elif X 提供"通常怪兽作为素材/祭品时额外收益":
                normal_fodder_bonus += 0.4  # 中等价值：素材收益
            else:
                normal_fodder_bonus += 0.2  # 低价值：泛用"提及通常怪兽"效果
        normal_fodder_bonus = min(2.0, normal_fodder_bonus)  # 上限防止极端卡组中过度加分
        
        # === P38新增·G4：通常怪兽作为"不可替代专用目标"的额外溢价 ===
        # 当 D 中有效果明确要求目标为"通常怪兽"（非泛用素材）时，通常怪兽获得
        # 效果怪兽无法替代的独特目标性——此价值高于泛用素材适配度。
        dedicated_target_bonus = 0.0
        for each X in D where X 有效果含"以通常怪兽为对象"或"选通常怪兽"模式:
            # X 的效果明确锁定通常怪兽为唯一目标——效果怪兽无法满足此条件
            dedicated_target_bonus += 0.7  # 不可替代性溢价
        dedicated_target_bonus = min(1.5, dedicated_target_bonus)
        base_bonus += normal_fodder_bonus + dedicated_target_bonus
    
    if role_count_in_D == 0:
        role_score += base_bonus
    elif role_count_in_D <= 3:
        role_score += base_bonus * 0.6
    elif role_count_in_D <= 6:
        role_score += base_bonus * 0.3
    else:
        role_score += 0.10 * base_bonus  # 溢出时最低10%保底
    
    # 「逆转之女神」示例：Lv6/战士族/光属性
    # 若 D 中有需要战士族素材的融合怪兽 + 需要光属性素材的仪式怪兽
    # → material_adaptability ≈ 0.6 → base_bonus ≈ 0.9 + normal_fodder(若D有凡人施舍→+0.8) = 1.7
    # "火山鼠"示例：Lv1/FIRE/Pyro/火山字段，若D含「火山」支援卡+"一对一"(Lv1专属)
    # → material_adaptability(FIRE+Pyro+Lv1+火山字段) ≈ 1.4 → base_bonus ≈ 2.1 + normal_fodder + dedicated_target

# === P41-10新增·Token→仪式解放闭环SYN/TO建模 ===
# 灵魂鸟神系列的特有协同：效果生成的衍生物（Lv4×2）恰好满足仪式召唤的等级要求（Lv8）。
# 形成"仪式出场→弹怪→结束阶段回手+生token→下回合用token再次仪式召唤"的封闭循环。
# 此闭环的精确协同价值独立于一般TO的"降低ISD"建模。

if C 有 SS_TOKEN 原子且生成的token有明确level:
    token_level = extract_token_level(C.effect_text)
    token_count = extract_token_count(C.effect_text)
    
    for each ritual in D where ritual.monster_type == RITUAL and ritual.ritual_spell_required:
        required_level_sum = ritual.level
        if token_level * token_count >= required_level_sum:
            closed_loop_bonus = min(1.5, (token_level * token_count) / required_level_sum * 0.8)
            if ritual.name == C.name:
                closed_loop_bonus += 0.5  # 自我闭环额外溢价
            TO_score += closed_loop_bonus * 0.8
            break
    
    for each tribute_monster in D where tribute_monster.level >= 5:
        if token_level * token_count >= tribute_monster.level:
            TO_score += 0.3  # token作为祭品的通用价值
            break
```

**闭环检测的范围**：此检测不仅限于C自身→自身的循环：若C生成的token恰好满足**任何**D中仪式怪兽的解放需求，均产生TO协同分。自我闭环（C→token→C再次出场）的溢价最高（+0.5）。

# === P40-3新增·通常怪兽TI/TO因果匹配补充建模 ===
# R20的分层bonus（G3/G4）已捕获大部分通常怪兽的协同价值，但在特定场景下，
# TI/TO因果图匹配能更精确地反映"支援卡需要通常怪兽"+"通常怪兽需要支援卡"的双向协同：
#
# 场景A：D中有"凡人的施舍"（丢弃通常怪兽→抽2）
#   - Bonus方式：normal_fodder_bonus += 0.8（统一加分）
#   - TI/TO方式：凡人的施舍的cost解析为COST_DISCARD + scope=NORMAL_MONSTER，
#     C（通常怪兽）匹配此scope → TO-score += 凡人的施舍的ICP × cost_linkage_factor(0.4)
#   - TI/TO的优势：能更精确反映"凡人的施舍需要手中有通常怪兽"的概率约束——
#     若D中仅有2张通常怪兽（包括C），则TO-score额外×P(手中有通常怪兽)≈0.35
#
# 场景B：D中有"魔之试炼室"（通常怪兽ATK+700）
#   - Bonus方式：normal_fodder_bonus += 0.5
#   - TI/TO方式：魔之试炼室的产出为ATK_MODIFY + scope=NORMAL_MONSTER，
#     C匹配此scope → TO-score += ATK_MODIFY的ICP × 0.35（增益折扣）
#   - TI/TO的优势：能区分"+700 ATK给2000 ATK怪兽"vs"+700 ATK给500 ATK怪兽"——
#     前者的增益价值更高（从2000→2700跨越多个战破阈值），后者仍低于1200
#
# 场景C：D中有"苦涩的默札"（通常怪兽被破坏→检索同名卡）
#   - Bonus方式：normal_fodder_bonus += 0.6
#   - TI/TO方式：C被破坏→触发苦涩的默札→检索同名C→形成"牺牲→回收→再出场"闭环
#   - 此链条需要C先被破坏（TI维度捕获），闭环价值由因果图搜索（§8）发现
#
# **推荐策略**：框架默认使用R20分层bonus（计算效率高、覆盖广），
# 在以下条件同时满足时可选启用TI/TO补充：(1) D中通常怪兽≤3张（高依赖度），
# (2) D中通常怪兽专用支援卡≥2张（有实质协同网），(3) 启用时会额外触发§8因果图搜索。
# TI/TO补充值与bonus值的最终贡献取max（而非求和），避免重复计数。

# --- 策略权重修饰 ---

| 策略类型 | Starter 权重 | Extender 权重 | EndBoard 权重 | Searcher 权重 | Handtrap 权重 | BoardBreaker 权重 | Beatstick 权重 | GrudgeFloater 权重 | MillTrigger 权重 | FusionPayout 权重 | LinkClimber 权重 | TributeFodder 权重 | GenericMaterialFodder 权重 | **SacrificeOutlet 权重(P52)** |
|---------|-------------|--------------|--------------|-------------|--------------|-----------------|---------------|-------------------|--------------------|--------------------|-------------------|-----------------------------|--------------------------|
| COMBO | ×1.5 | ×1.5 | ×1.2 | ×1.3 | ×0.8 | ×0.7 | ×0.6 | ×0.8 | ×2.0 | ×1.0 | ×1.5 | ×1.8 | ×1.2 | **×1.8** |
| CONTROL | ×1.0 | ×0.8 | ×1.5 | ×1.2 | ×1.5 | ×1.0 | ×1.0 | ×1.2 | ×0.8 | ×0.8 | ×0.8 | ×0.9 | ×0.8 | **×1.5** |
| AGGRO | ×1.2 | ×1.0 | ×1.0 | ×1.0 | ×0.7 | ×1.3 | ×1.8 | ×0.9 | ×0.6 | ×0.9 | ×1.0 | ×1.5 | ×1.3 | **×0.8** |
| BURN | ×0.8 | ×0.5 | ×0.5 | ×1.0 | ×0.5 | ×0.5 | ×0.8 | ×1.0 | ×0.5 | ×2.0 | ×0.7 | ×0.5 | ×0.6 | **×2.0** |
| MIDRANGE | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.5 | ×1.2 | ×1.3 | ×1.1 | **×1.4** |

**策略权重修饰（ScaleProvider、TunerProvider 列）**：

| 策略类型 | ScaleProvider 权重 | TunerProvider 权重 |
|---------|-------------------|-------------------|
| COMBO | ×1.3 | ×1.5 |
| CONTROL | ×0.8 | ×0.8 |
| AGGRO | ×0.6 | ×0.7 |
| BURN | ×0.5 | ×0.5 |
| MIDRANGE | ×1.0 | ×1.0 |

**策略权重修饰（Buffer、Utility、Beatstick、GrudgeFloater 列）**：

| 策略类型 | Buffer 权重 | Utility 权重 | Beatstick 权重 | GrudgeFloater 权重 |
|---------|------------|-------------|---------------|-------------------|
| COMBO | ×0.8 | ×0.6 | ×0.5 | ×0.7 |
| CONTROL | ×1.0 | ×1.0 | ×0.9 | ×1.2 |
| AGGRO | ×1.5 | ×0.8 | ×1.5 | ×0.8 |
| BURN | ×1.2 | ×1.0 | ×0.7 | ×0.8 |
| MIDRANGE | ×1.0 | ×1.0 | ×1.0 | ×1.0 |

**策略权重修饰（MillTrigger、BattlePositionChanger 列）**：

| 策略类型 | MillTrigger 权重 | BattlePositionChanger 权重 |
|---------|-----------------|--------------------------|
| COMBO | ×2.0 | ×0.5 |
| CONTROL | ×0.8 | ×1.3 |
| AGGRO | ×0.6 | ×1.0 |
| BURN | ×0.5 | ×1.0 |
| MIDRANGE | ×1.0 | ×1.0 |

### 5.6 效果驱动的卡名/等级/指名关联协同

**设计原则（P52-TRAIT-FIX）**：trait_synergy 仅从**效果文本**中提取协同信号。字段/种族/属性/等级的标签匹配不蕴含机械交互——共享字段名不保证能配合，共享种族不保证有协同。所有 label-based 项已移除。

```
trait_synergy = 0

# ==================== 逐对 (C, X) 效果驱动 overlap ====================
for each X in D (X ≠ C):
    overlap = 0

    # === 1. 卡名级别协同（NAME_TREATED_AS_SPECIFIC_CARD） ===
    if C.treated_as_name is not None:
        # C 的卡名被当作 treated_as_name → 检查 X 的效果是否涉及此卡名
        if C.treated_as_name in X.desc or X.name == C.treated_as_name:
            overlap += 0.6
        # X 有精确卡名检索 → 能检索 C
        for each effect in X.effects:
            if effect has EXACT_NAME scope and scope.value == C.treated_as_name:
                overlap += 1.2

    # === 2. 等级变更协同（LEVEL_CHANGE_SELF） ===
    if C 有 LEVEL_CHANGE_SELF 原子:
        delta_level = 提取等级变化量
        for each SynchroCard in D where SynchroCard.monster_type == SYNCHRO:
            for each TunerCard in D where TunerCard.is_tuner:
                base_sum = C.level + TunerCard.level
                adjusted_sum = (C.level + delta_level) + TunerCard.level
                if base_sum != target_level and adjusted_sum == target_level:
                    overlap += 0.6  # 关键等级对齐
                elif base_sum == target_level and adjusted_sum == target_level:
                    overlap += 0.2  # 冗余但保留灵活性

    # === 3. 等级变更协同（LEVEL_CHANGE_OTHER） ===
    if C 有 LEVEL_CHANGE_OTHER 原子:
        for each X2 in D (X2 ≠ C):
            if X2.is_tuner or X2.monster_type in {SYNCHRO, XYZ}:
                overlap += 0.3

    trait_synergy += overlap  # 不归一化——效果信号天然稀疏

# ==================== 效果驱动的 bonus ====================

# 1. archetype_synergy_bonus（字段检索/引用检测——效果驱动，非标签匹配）
# 检查 D 中是否有卡的效果检索/引用 C 的字段 → C 有被检索的潜在价值
archetype_synergy_bonus = 0.0
if len(C.archetypes) > 0:
    for each arch in C.archetypes:
        searcher_count = count_cards_in_D_with_archetype_search(D, arch)
        user_count = count_cards_in_D_referencing_archetype(D, arch)
        if searcher_count + user_count > 0:
            archetype_synergy_bonus += 0.5
        else:
            archetype_synergy_bonus += 0.15
    archetype_synergy_bonus = min(1.5, archetype_synergy_bonus)
trait_synergy += archetype_synergy_bonus  # 不归一化

# 2. trait_scarcity_bonus（素材需求驱动）
# C 的种族/属性/等级组合在 D 中有素材需求 → 独特协同价值
if C.monster_type == NORMAL:
    rarity_count = count_cards_in_cdb(race=C.race, attribute=C.attribute,
                                       level=C.level, card_type=NORMAL)
    trait_scarcity_bonus = {1:1.0, 2-3:0.5, 4-10:0.2}.get(rarity_count, 0.0)
    demand_factor = count_cards_in_D_needing_combo(D, C.race, C.attribute, C.level) / max(len(D), 1)
    trait_synergy += trait_scarcity_bonus × demand_factor

# 3. named_reference_synergy（指名关联图 §5.6.1）
# C 的效果通过 EXACT_NAME scope 或卡名引用指向 D 中其他卡 → 直接指名关联
trait_synergy += named_reference_synergy(C, D)  # 不归一化

# 4. Spirit 矛盾惩罚（出场成本+回手矛盾）
trait_synergy += spirit_penalty  # -0.35 if is_spirit/inferred_spirit
```

**已移除的 label-based 项（P52-TRAIT-FIX）**：
- ~~字段重叠 ×1.0~~——字段标签不保证机械交互
- ~~种族重叠 ×0.5~~——共种族不保证协同
- ~~属性重叠 ×0.5~~——共属性不保证协同
- ~~等级/阶级重叠 ×0.6-0.8~~——共等级不保证协同
- ~~调整兼容性 ×0.5~~——任意调整+非调整都能同调，不代表该特定配对有价值
- ~~指名关联的间接字段扩散 ×0.3~~——字段标签放大无机械依据
- ~~/(D_size-1) 归一化~~——效果信号稀疏，不应被牌组大小稀释

**P51新增·ARCH-5·字段协同不对称性（Synergy Asymmetry）**：

框架原有的trait_synergy对字段内协同采用**对称计算**："C和X属于同一字段→互相加分"，两者的overlap权重相同。但现实中，字段内各卡的功能角色是不对称的——有些卡是"引擎"（支援其他字段卡），有些卡是"终端"（依赖字段引擎才能发挥价值），有些卡（如槌子巨象）是"条件性终端"（需要字段队友在场才能工作）。P51引入**被动依赖因子（passive_dependency_factor）**来区分这两类协同：

```python
def calculate_synergy_asymmetry(C, D):
    """
    对C的trait_synergy应用不对称修正。
    C的角色通过causal_role_detection自动判定。
    """
    causal_role = detect_causal_role(C)
    # 可能的值：PASSIVE_DEPENDENT（被动依赖型）、ACTIVE_SUPPORTER（主动贡献型）、
    #           CONDITIONAL_TERMINAL（条件性终端）、SELF_SUFFICIENT（自足型）、NEUTRAL（中性）
    
    # === 被动依赖型折扣 ===
    if causal_role == PASSIVE_DEPENDENT:
        # C需要字段队友在场才能工作
        # → 高分synergy反而暴露C的高风险依赖性
        # → 折扣trait_synergy（依赖≠优势，是副作用）
        dependency_severity = estimate_dependency_severity(C)
        # dependency_severity：1=轻微（如"有其他怪兽在场+300ATK"），
        #                     2=中度（如"有其他字段卡在场才能攻击"），
        #                     3=重度（如"没有字段队友→完全不能使用"）
        if dependency_severity == 1:
            dependency_discount = 0.85  # 轻微依赖，扣15%
        elif dependency_severity == 2:
            dependency_discount = 0.70  # 中度依赖，扣30%
        else:
            dependency_discount = 0.55  # 重度依赖，扣45%
        
        # 但若D中字段密度高→依赖风险低→折扣减少
        field_density = count_cards_with_archetype(D, C.archetypes[0]) / len(D)
        risk_mitigation = min(0.30, field_density * 0.6)
        dependency_discount += risk_mitigation
        dependency_discount = min(1.0, dependency_discount)
        
        trait_synergy *= dependency_discount
    
    # === 主动贡献型溢价 ===
    elif causal_role == ACTIVE_SUPPORTER:
        # C为字段队友提供出场/检索/保护支援
        # → trait_synergy是"引擎价值"——C让队友更好用
        # → 应获得溢价
        supporter_scope = estimate_supporter_scope(C, D)
        # supporter_scope：C支援了多少张同字段卡
        # 支援1-2张→溢价×1.10（小众支援）
        # 支援3-5张→溢价×1.20（中等引擎）
        # 支援6+张→溢价×1.30（泛用引擎）
        if supporter_scope >= 6:
            trait_synergy *= 1.30
        elif supporter_scope >= 3:
            trait_synergy *= 1.20
        else:
            trait_synergy *= 1.10
    
    # === 条件性终端折扣 ===
    elif causal_role == CONDITIONAL_TERMINAL:
        # C需要条件满足才能发挥完整功能（如槌子巨象）
        # SYN得分需乘以此条件概率
        p_condition_met = estimate_condition_satisfaction(C, D)
        trait_synergy *= (0.5 + 0.5 * p_condition_met)  # 范围0.5~1.0
    
    return trait_synergy


def detect_causal_role(C):
    """
    从C的效果文本和跨效果约束自动判定C在字段体系中的功能角色。
    判定优先级：PASSIVE_DEPENDENT > ACTIVE_SUPPORTER > CONDITIONAL_TERMINAL > SELF_SUFFICIENT > NEUTRAL
    """
    # 检测1：被动依赖型——需要通过条件性自身限制/需要其他怪兽在场
    has_conditional_self_restriction = any(
        eff.trigger_condition == PASSIVE_CONDITIONAL_SELF_RESTRICTION 
        for eff in C.effects
    )
    has_cross_effect_constraints = len(C.cross_effect_constraints) > 0
    has_field_dependency_condition = any(
        "场上有" in eff.condition_text and "张以上" in eff.condition_text
        for eff in C.effects if eff.condition_text
    )
    
    if has_conditional_self_restriction or has_field_dependency_condition:
        return PASSIVE_DEPENDENT
    
    # 检测2：主动贡献型——有支援其他字段卡的效果
    has_search_for_archetype = any(
        atom.type == SEARCH and 
        any(scope.type == ARCHETYPE for group in atom.scopes_groups for scope in group)
        for eff in C.effects for atom in eff.atoms
    )
    has_ss_for_archetype = any(
        atom.type in {SPECIAL_SUMMON, SS_FROM_GY, SS_FROM_DECK} and
        any(scope.type == ARCHETYPE for group in atom.scopes_groups for scope in group)
        for eff in C.effects for atom in eff.atoms
    )
    has_protection_for_archetype = any(
        atom.type == PROTECTION and
        any(scope.type == ARCHETYPE for group in atom.scopes_groups for scope in group)
        for eff in C.effects for atom in eff.atoms
    )
    
    if has_search_for_archetype or has_ss_for_archetype or has_protection_for_archetype:
        return ACTIVE_SUPPORTER
    
    # 检测3：条件性终端——有CONDITIONAL_NORMAL_SUMMON_MODIFICATION
    has_conditional_summon = any(
        eff.trigger_condition == CONDITIONAL_NORMAL_SUMMON_MODIFICATION
        for eff in C.effects
    )
    if has_conditional_summon:
        return CONDITIONAL_TERMINAL
    
    # 检测4：自足型——有self_enabling_chain_bonus
    if hasattr(C, 'self_enabling_chain_bonus') and C.self_enabling_chain_bonus > 0:
        return SELF_SUFFICIENT
    
    return NEUTRAL


def estimate_dependency_severity(C):
    """
    估算C对字段队友的依赖程度。
    """
    severity = 0
    
    for eff in C.effects:
        if eff.trigger_condition == PASSIVE_CONDITIONAL_SELF_RESTRICTION:
            if "不能攻击" in eff.effect_text:
                severity += 1.5  # 核心功能（攻击）受限制
            if "不能发动" in eff.effect_text:
                severity += 2.0  # 极度严重——效果怪兽不能发动效果
        if eff.trigger_condition == CONDITIONAL_NORMAL_SUMMON_MODIFICATION:
            severity += 0.5  # 出场条件依赖，中低严重度（至少还能通常召唤）
    
    # 检查跨效果约束
    for constraint in getattr(C, 'cross_effect_constraints', []):
        if constraint.constraint_type == ATTACK_BLOCKED:
            severity += 1.0  # 攻击触发效果也被封锁
        if constraint.constraint_type == ACTIVATION_BLOCKED:
            severity += 1.5
    
    return min(3.0, severity)
```

**槌子巨象示例应用**：
```
causal_role = CONDITIONAL_TERMINAL（有条件性通常召唤减免+条件性自身攻击限制）
→ 同时满足了PASSIVE_DEPENDENT的条件（有条件性自身限制）→ 先判定为PASSIVE_DEPENDENT
→ dependency_severity = 1.5（不能攻击）+ 0.5（条件性出场）= 2.0 → 中度依赖
→ dependency_discount = 0.70（扣30%）
→ 但在纯EM卡组中field_density=0.375 → risk_mitigation=min(0.30, 0.375×0.6)=0.225
→ dependency_discount = 0.70 + 0.225 = 0.925
→ trait_synergy最终×0.925（而非×1.0的对称计算）

→ 解读：在纯EM卡组中，槌子巨象的字段协同仍有约92.5%的价值
→ 但在非EM卡组中field_density=0.0 → dependency_discount=0.70→trait_synergy×0.70
→ 自然反映"此卡在EM卡组中比在非EM卡组中更有价值"的差异
```

**设计原则（P51-ARCH-5）**：
- 对称协同假设"A与B同字段→互相利好"在现实卡牌设计中并不总是成立
- 引擎卡（如字段检索卡）的价值应**溢于**终端卡（如需要队友才能出场的大怪）
- 被动依赖不是优势——它暴露了卡的结构性弱点，应在SYN中打折而非加分
- 条件概率作为SYN的调节器——条件越易满足，依赖风险越低，折扣越轻

**能力标签有效性检测（Ability Tag Contradiction Detection，P17修复）**：

当一张卡的能力标签（is_tuner / is_gemini / is_spirit / is_flip / is_toon / is_union）的正常使用前提与该卡的出场条件存在逻辑矛盾时，该能力标签的协同贡献应打折：

```
ability_tag_contradiction_penalty = 1.0  # 默认无惩罚
for each ability_tag in [is_tuner, is_gemini, is_spirit, is_flip, ...]:
    if ability_tag == True:
        # 检查该能力标签的核心功能是否与出场条件矛盾
        contradiction_detected = False
        
        # 矛盾类型1：Tuner 但无法参与第一次同调
        if is_tuner and C的出场条件依赖"同调召唤成功":
            # 该Tuner需要先有一次同调成功才能出场 → 无法担任第一个同调素材
            # 在依赖同调启动的卡组中，此Tuner的实际协同价值减半
            contradiction_detected = True
            penalty_factor = 0.5
        
        # 矛盾类型2：Spirit（回合结束回手）但自身出场依赖场上条件
        if (is_spirit or inferred_spirit) and C的出场依赖场上条件:
            # Spirit 的回合结束回手意味着它在场上只停留1回合，出场成本高的Spirit价值很低
            contradiction_detected = True
            penalty_factor = 0.6
        
        # P41-12新增·矛盾类型2b：Spirit-like仪式怪兽的特殊矛盾
        # 仪式Spirit怪兽（如灵魂鸟神系列）有双重矛盾：
        # (a) 出场成本高（需要仪式魔法+解放素材，ISD≈5~7）
        # (b) 结束阶段回手（在场时间≤1回合）
        # 两者叠加使性价比极低，矛盾比纯Spirit更严重
        if inferred_spirit and C.monster_type == RITUAL:
            if not contradiction_detected:
                contradiction_detected = True
            penalty_factor = min(penalty_factor, 0.45)  # 比纯Spirit的0.6更严厉
            # 但若C有死后遗产（如token/墓地效果）来弥补短命损失→部分豁免
            has_post_departure_compensation = any(
                effect.atoms 含 SS_TOKEN 
                or effect.trigger_condition in [ON_DESTROYED, ON_SENT_TO_GY, ON_BANISHED]
                for effect in C.effects
            )
            if has_post_departure_compensation:
                penalty_factor = 0.55  # 有死后遗产→惩罚部分缓解
        
        # 矛盾类型3：二重怪兽但出场条件苛刻
        if is_gemini and C.ISD < 4.0:
            # 二重怪兽需要再次通常召唤才能获得效果，出场困难+二次投资=性价比极低
            contradiction_detected = True
            penalty_factor = 0.7
        
        # 矛盾类型4：同盟怪兽但自身不能通常召唤
        if is_union and C有"不能通常召唤"约束:
            # 同盟怪兽核心功能是装备给其他怪兽，但若自身无法通常召唤出场，装备路径受阻
            contradiction_detected = True
            penalty_factor = 0.6
        
        if contradiction_detected:
            ability_tag_contradiction_penalty = min(ability_tag_contradiction_penalty, penalty_factor)
            # 在 trait_synergy 中，将因此能力标签产生的 overlap 贡献打折
            # 打折前先记录：is_tuner 对 overlap 的贡献（同调兼容 +0.5）→ 打折后 +0.25

# 应用矛盾惩罚
if ability_tag_contradiction_penalty < 1.0:
    # 仅对受矛盾影响的能力标签相关协同分打折
    # 字段/种族/属性/等级协同分不受影响
    trait_synergy_ability_part = 计算C的能力标签对trait_synergy的贡献部分
    trait_synergy = trait_synergy_ability_part × ability_tag_contradiction_penalty + (trait_synergy原值 - trait_synergy_ability_part)
```

**矛盾检测实现细节**：
- "出场条件依赖同调召唤成功"的判断：检查 C 的效果文本是否同时含"不能通常召唤"和"同调召唤成功时"。若 is_tuner=True 且出场条件为 ON_SYNCHRO_SUMMON 触发 → 矛盾成立
- "出场依赖场上条件"的判断：C 的 ISD < 5.0（出场困难）→ Spirit 的短续航加剧此问题
- 此检测不依赖 D 数据（纯卡片自身矛盾），在单卡分析阶段即可完成

**字段内循环依赖检测（Field Cycle Dependency Detection，P17修复）**：

当 C 的出场依赖事件触发（如 ON_SYNCHRO_SUMMON），且 D 中同字段的其他卡（检索卡、支援卡）的发动条件也需要同一事件先发生，则形成循环依赖死锁。此检测扩展现有的 SEARCH_ACC 链路可行性检查到 SYN 维度：

```python
# 字段内循环依赖惩罚
field_cycle_penalty = 1.0  # 默认无惩罚

for each arch in C.archetypes:
    # 扫描 D 中同字段的其他卡
    same_arch_cards = [X for X in D if arch in X.archetypes and X != C]
    
    # 检查这些卡的发动/出场是否也依赖同一事件
    dependent_cards = []
    for X in same_arch_cards:
        for each effect in X.effects:
            if effect.trigger_condition == C的触发条件类型（如 ON_SYNCHRO_SUMMON）:
                # X 也依赖同调召唤成功才能使用
                dependent_cards.append(X)
            elif effect.trigger_condition 需要 C 先出场（如 ON_SPECIAL_SUMMON 且 scope 匹配 C）:
                # X 的发动需要 C 先出场 → 但 C 也需要同调召唤先成功 → 两级依赖
                dependent_cards.append(X)
    
    if len(dependent_cards) > 0:
        # 检查 D 中是否有独立于此循环之外的启动件
        # 独立启动件 = 能独立进行同调召唤的卡（非此字段、不依赖同调召唤成功事件）
        independent_starters = [X for X in D if 
            X != C and X not in same_arch_cards and
            (X 能进行同调召唤 or X 有 SS_FROM_DECK or X 有 SEARCH_DECK) and
            # X 的发动不依赖同调召唤成功
            not any(e.trigger_condition == ON_SYNCHRO_SUMMON for e in X.effects)
        ]
        
        if len(independent_starters) == 0:
            # 死锁：无独立启动件 → 整个字段依赖链不可用
            field_cycle_penalty = min(field_cycle_penalty, 0.3)
            # 受影响的 trait_synergy 部分打折至 30%
        elif len(independent_starters) < 3:
            # 半死锁：只有少量启动件 → 链路易断
            field_cycle_penalty = min(field_cycle_penalty, 0.7)

# 应用循环依赖惩罚到 trait_synergy 中同字段相关部分
trait_synergy_arch_part = 计算 C.archetypes 对应的 overlap 贡献
trait_synergy = trait_synergy_arch_part * field_cycle_penalty + (trait_synergy原值 - trait_synergy_arch_part)
```

**示例：同调磁铁头 + 同调字段检索卡**：
- C = 同调磁铁头（需要同调召唤成功才能出场）
- X = 同调字段检索卡（假设也有 ON_SYNCHRO_SUMMON 触发检索）
- 两者都需要同调召唤成功 → 但谁是第一次同调？
- 若 D 中没有能独立进行同调召唤的启动件（如不需要同调召唤就能进行同调的卡）→ 循环死锁
- field_cycle_penalty = 0.3 → 同调字段内 trait_synergy 打折至 30%

---

**P50-FIX-3·field_slot_conflict_discount（字段互斥对trait_synergy的负向修正）**：

当Card.field_slot_limits非空时（字段存在数量锁），同字段卡之间的trait_synergy不能线性加和——因为共字段怪兽彼此竞争同一出场槽位，投入越多冲突越严重，边际协同递减：

```
# === P50-FIX-3 field_slot_conflict_discount ===
if C.field_slot_limits is not empty:
    for each (arch, limit) in C.field_slot_limits.items():
        # 对D中每张同字段卡X，其overlap贡献乘以冲突折扣
        # limit=1（只能有1只在场）→冲突最严重→折扣最大
        # limit=2 →中等冲突→折扣中等
        # limit≥3 →轻微冲突→折扣最小
        if limit == 1:
            conflict_discount = 0.40  # 最严重：同字段卡几乎互斥
        elif limit == 2:
            conflict_discount = 0.60
        elif limit == 3:
            conflict_discount = 0.75
        else:
            conflict_discount = 0.85
        
        # 在trait_synergy循环中对同字段overlap应用折扣
        # for each X in D where arch in X.archetypes and X != C:
        #    原overlap += 1.0（旧版行为—线性加和）
        #    → overlap += 1.0 × conflict_discount（新版—冲突折扣）
```

**P50-FIX-6·lone_attacker_discount（ATK价值的上下文折扣）**：
当C有NEGATIVE_AURA限制其他怪兽攻击时（如"其他的自己怪兽不能攻击宣言"），C的ATK从"额外打点"变为"唯一打点"——你在场时牺牲了其他怪兽的战斗输出。在OBB和SYN中，ATK的"多怪兽压制"价值需要折扣：
```
# === P50-FIX-6 lone_attacker_discount ===
has_attack_restriction_aura = any(
    effect.trigger_condition == PASSIVE and 
    any(atom.type == NEGATIVE_AURA and atom.aura_type == CANNOT_ATTACK for atom in effect.atoms)
    for effect in C.effects
)
if has_attack_restriction_aura:
    # C在场时其他己方怪兽不能攻击→C的4000ATK从"额外打点"变为"唯一打点"
    # 此转变削弱了ATK在OBB中的"多怪兽协同压制"价值
    # 但C自身4000ATK作为"独打手"仍有效——折扣仅针对"多怪兽"维度
    lone_attacker_discount = 0.75  # ATK的OBB贡献打75折
    # 若C的ATK≥3000（本身即可独立作为终端），折扣减轻
    if C.atk and C.atk >= 3000:
        lone_attacker_discount = 0.85  # 高ATK独打手仍有足够压制力
    elif C.atk and C.atk >= 2500:
        lone_attacker_discount = 0.80
    # 此折扣应用于OBB（§6.2）中ATK战斗去除贡献和SYN（§5.6）中ATK协同贡献
```

### 5.6.1 指名关联参考图（Named Reference Graph·P23新增·G6）

框架的字段体系仅依赖 setcode 映射，但大量卡通过效果文本中的精确卡名（而非字段）与其他卡建立关联（如"白色少女"↔"青眼白龙"↔"真正之光"）。这些"软字段"关联在 setcode=0 时完全不可见，导致 SYN 维度系统性低估。

**构建方法**：

```python
# 在解析完 D 中所有卡的 Effect 后，建立 reference_graph
reference_graph = DirectedGraph()

for each card A in D:
    for each effect in A.effects:
        for each atom in effect.atoms:
            # 1. TO 方向：A 的效果中出现的精确卡名
            if atom.type in {SEARCH, SPECIAL_SUMMON, RECOVER, PLACE, MILL}:
                for each scope_group in atom.scopes_groups:
                    for each scope in scope_group.scopes:
                        if scope.type == EXACT_NAME:
                            target_name = scope.value
                            if target_name != A.name:  # 排除自指
                                reference_graph.add_edge(A, target_name, edge_type="TO", weight=1.0)
            
            # 2. TI 方向：A 的触发条件中出现的精确卡名
            if A.effect.trigger_constraint == SELF_SPECIAL_SUMMONS_EXACT_NAME_CONSTRAINT:
                target_name = extract_exact_name_from_constraint(A)
                reference_graph.add_edge(A, target_name, edge_type="TI", weight=0.8)

# 3. 补充：扫描 full_text 中所有「」包围的卡名（含条件子句和费用子句中的引用）
for each card A in D:
    for each quoted_name in re.findall(r'「([^」]+)」', A.desc):
        if quoted_name != A.name and quoted_name not in A.ritual_spell_required:
            # 确认不是仪式魔法名（仪式魔法是资源手段，非协同关联）
            if not (A.monster_type == RITUAL and quoted_name 出现在"降临"之前):
                reference_graph.add_edge(A, quoted_name, edge_type="NAMED_REF", weight=0.6)
```

**参考图在 SYN 中的应用**：

```python
# 1. trait_synergy 增强：若 A→B 有边，且 B 属于某字段 arch_B，则 A 获得间接字段协同
named_reference_synergy = 0
for each edge (A → target_name) in reference_graph:
    target_card = find_card_by_name(D, target_name)
    if target_card is not None:
        # A 与 target_card 有指名关联 → 两者产生协同
        named_reference_synergy += edge.weight × 0.5
        
        # A 间接获得 target_card 所属字段的协同通路
        for each arch in target_card.archetypes:
            for each X in D where arch in X.archetypes and X != A:
                named_reference_synergy += edge.weight × 0.3  # 间接字段协同

# 2. SEARCH_ACC 增强：若卡 C 能检索卡 A，且 A→B 有边，则 B 间接获得检索可达性
for each searcher in D:
    if searcher 能检索 C:
        for each edge (C → target_name) in reference_graph:
            target_card = find_card_by_name(D, target_name)
            if target_card is not None:
                target_card.indirect_searchability += 0.5  # 间接检索增益

# 3. COND 修正：若 C 的出场/发动依赖卡 B，且 B 可出性高 → C 的 COND 扣分减轻
for each edge (C → target_name) in reference_graph where edge.edge_type == "TI":
    target_card = find_card_by_name(D, target_name)
    if target_card is not None and target_card.ISD >= 7.0:
        # B 容易出场 → C 的触发条件更易满足
        C.COND_penalty_relief += 0.5  # 减轻 COND 扣分

trait_synergy += named_reference_synergy / max(len(D) - 1, 1)
```

**与 setcode 体系的关系**：
- setcode 映射（strings.conf）仍然是字段协同的**权威来源**
- reference_graph 是**补充机制**，仅覆盖 setcode=0 或跨字段的精确卡名关联
- 两者不冲突：同字段的卡同时有 setcode 和 reference_graph 边时，不重复计分
- reference_graph 的权重（0.5~0.8）低于 setcode 字段协同（1.0），反映"指名关联"不如"字段归属"稳定

**典型示例**：
- 白色少女 → "青眼白龙"（TO:SS_FROM_GY, NAMED_REF） → 青眼白龙有字段"青眼"（查 setcode）→ 白色少女间接获得"青眼"字段协同
- 白色少女 → "真正之光"（TO:PLACE, NAMED_REF） → 真正之光可能无字段归属（setcode=0），但指名关联使白色少女与真正之光之间产生双向协同
- 黑魔术师体系：多张卡指名"黑魔术师"，reference_graph 自动发现所有指向该卡名的卡并建立协同网络

---

### 5.9 资源循环闭合环检测（Closed-Loop Engine Detection·P54新增·P56增强·ARCH-2/FIX-3）

> **设计目的**：框架的SYN维度（§5.1~§5.6）将协同价值建模为成对（pairwise）关系——TI（C的产出触发X）和TO（C被D中其他卡支援）。这种方法对于线性展开型卡组（A检索B、B检索C的简单链）足够，但对于存在"A→B→C→A"闭合循环的资源引擎卡组会系统性低估总协同价值。闭合循环产生"涌现价值"（emergent value）——3张卡协同产生的价值 > A-B协同 + B-C协同 + A-C协同。本节新增闭环检测机制，对检测到的闭合环赋予额外的loop_bonus。

> **P56新增·FIX-3·跨卡片类型闭环检测增强**：P54-ARCH-2的闭环检测器在因果图构建时主要搜索怪兽→怪兽间的TI/TO因果链，对"怪兽→魔法卡→怪兽"这种跨卡片类型的资源闭环检测灵敏度不足。增强：(a) 在构建因果图时，将魔法卡（使用后进墓地的通常/速攻/仪式/永续/装备/场地魔法）和陷阱卡（使用后进墓地的通常/永续/反击陷阱）也纳入TI/TO节点——魔法/陷阱卡的使用与消耗同样产生事件（SPELL_ACTIVATED_IN_GY, TRAP_ACTIVATED_IN_GY），可作为D中怪兽的ON_*触发条件的目标；(b) 新增魔陷→怪兽的回收路径检测——若C的effect含RETURN_TO_DECK（source_location=GY, scope=EXACT_NAME+SPELL），则C能将指定魔法卡从墓地回收→形成"魔法卡进墓地→C回收魔法卡→再次使用魔法卡→魔法卡再进墓地"的跨类型闭环；(c) loop_edge类型从仅TI_MONSTER→MONSTER扩展为4种类型：TI_MONSTER→MONSTER | TI_MONSTER→SPELL | TI_SPELL→MONSTER | TI_SPELL→SPELL。检测到跨类型闭环时→若环含≥1条跨类型边→赋予cross_type_loop_bonus=loop_base_value×0.10（跨类型环路的涌现价值略低但不可忽略，因为魔法卡通常是"消耗品"而非"可循环资源"）。马格努姆示例："融合"（魔法卡）→融合召唤→"融合"进墓地→马格努姆效果①回收→"融合"再次可用→形成怪兽↔魔法卡闭环。

#### 5.9.1 闭环定义

```python
@dataclass
class ClosedLoop:
    """
    闭合资源循环的定义。
    满足以下条件的3+张卡构成一个闭合环：
    1. 环长≥3张不同的卡
    2. 每步的TI匹配概率>0（A的产出事件可触发B的触发条件）
    3. 环路的"资源守恒性"≥0.5（产出≥消耗，环可持续运转）
    """
    cards: List[Card]           # 环中卡片列表（有序，A→B→C→...→A）
    edges: List[LoopEdge]       # 环中每条边的TI/TO匹配信息
    loop_length: int             # 环长
    total_loop_value: float      # 环中所有卡效果价值的加权和
    resource_conservation: float  # 资源守恒性 ∈ [0,1]
    loop_stability: float        # 环的鲁棒性（对手可干扰哪些节点？）
    is_closed: bool              # True=环完全闭合（最后一步回到第一步的资源状态）
```

#### 5.9.2 闭环检测算法

```python
def detect_closed_loops(D):
    """
    在D的因果图（§8.1）中检测所有闭合环。

    方法：对每张卡A，从A出发在TI因果图中做BFS，检查是否存在
    路径A → B₁ → B₂ → ... → Bₙ → A（回到A，且A的资源状态可恢复）。

    环的"可恢复性"要求：
    - 若A从墓地除外→链接回收→回卡组→再送墓→再除外，则A的初始状态（墓地）
      可通过环恢复→环闭合
    - 若A被cost除外且无回收路径回到可用状态，则环不闭合
    """
    loops = []

    for each card A in D:
        # 从A出发，搜索所有以A为起点的因果路径
        for each resource_state of A (e.g., A_IN_GY, A_IN_BANISH, A_IN_HAND):
            paths = bfs_causal_paths(A, resource_state, D, max_depth=6)
            for path in paths:
                if path.last_card == A and len(path) >= 3:
                    # 检查环的闭合性：最后一步是否让A回到初始资源状态
                    if restores_resource_state(path, initial_state):
                        loop = build_closed_loop(path)
                        loops.append(loop)

    return deduplicate_loops(loops)  # 去除循环排列的重复项

def bfs_causal_paths(start_card, start_state, D, max_depth):
    """
    从start_card在start_state下出发，使用BFS搜索所有因果路径。
    每一步：card_i的effect产出事件 → 触发card_j的trigger_condition →
    card_j的effect产出下一个事件 → ...
    """
    # 使用TI匹配表（§5.2 atom_matches_trigger）判断卡间因果
    queue = [(start_card, start_state, [])]
    all_paths = []

    while queue:
        card, state, path = queue.pop(0)
        if len(path) >= max_depth:
            continue

        # 搜索D中所有可被card的事件触发的卡
        for other_card in D:
            if other_card == card and len(path) > 0:
                continue  # 不回访（除了检测环闭合时）

            for effect in card.effects:
                # 检查effect的产出事件是否可触发other_card
                for atom in effect.atoms:
                    ti_match = check_ti_match(atom, other_card)
                    if ti_match and ti_match.probability > 0:
                        new_path = path + [(card, other_card, ti_match)]
                        if other_card == start_card:
                            all_paths.append(new_path)  # 找到环
                        else:
                            queue.append((other_card, get_new_state(other_card, ti_match), new_path))

    return all_paths
```

#### 5.9.3 闭环价值计算

```python
def calculate_loop_bonus(loop, D):
    """
    计算检测到的闭合循环的额外协同价值。

    环的涌现价值来自三个方面：
    (1) 位置溢价（position premium）：每张卡在闭环中的"不可替代性"
    (2) 闭合溢价（closure premium）：闭环带来的"无限资源"特性
    (3) 稳定性溢价（stability premium）：环对中断的鲁棒性
    """
    # 1. 环的基础价值 = 环中所有卡的ICP加权和
    loop_base_value = sum(card.ICP for card in loop.cards) / loop.loop_length

    # 2. 位置溢价：每张卡在环中的贡献 = 该卡产生的TI价值/环总TI价值
    position_bonus = 0.0
    for card in loop.cards:
        card_ti_contribution = calculate_card_ti_in_loop(card, loop)
        position_bonus += card_ti_contribution * 0.3  # 位置溢价系数

    # 3. 闭合溢价：环闭合带来的"无限资源"涌现
    #    （如自奏圣乐的墓地除外→回收→再送墓→再除外，形成永不枯竭的资源循环）
    if loop.resource_conservation >= 0.7:  # 高度资源守恒
        closure_premium = loop_base_value * 0.15  # 闭合溢价
    elif loop.resource_conservation >= 0.5:
        closure_premium = loop_base_value * 0.08
    else:
        closure_premium = 0.0

    # 4. 稳定性溢价：环的鲁棒性
    #    loop_stability = 1 - 对手能打断环的概率
    #    对手能打断环 = 在对手回合有一个可被去除的薄弱节点
    stability_premium = loop.loop_stability * loop_base_value * 0.05

    # 5. 总loop bonus
    loop_bonus = position_bonus + closure_premium + stability_premium

    # 6. 归一化到大卡组
    loop_bonus /= max(len(D), 1)

    return loop_bonus

def calculate_card_ti_in_loop(card, loop):
    """计算某张卡在闭环中的TI贡献份额"""
    # card的产出事件对loop中下一步的触发价值
    next_card = loop.cards[(loop.cards.index(card) + 1) % loop.loop_length]
    ti_value = calculate_pairwise_ti(card, next_card)
    # 归一化：card的TI贡献/环中所有TI的总和
    total_ti = sum(calculate_pairwise_ti(c1, c2) for c1, c2 in zip(loop.cards, loop.cards[1:] + loop.cards[:1]))
    return ti_value / max(total_ti, 0.01)
```

#### 5.9.4 自奏圣乐闭环示例

以自奏圣乐系列典型闭环为示例：

```
闭环：嬉游曲恶魔(A) → 伽拉忒亚(B) → 朗吉尔苏(C) → 嬉游曲恶魔(A)

步骤详解：
A(嬉游曲恶魔·墓地): COST_BANISH_SELF_FROM_GY → 从卡组特召卡农曲大炮
    → 产生TI事件：自身除外(EVENT_BANISH) + 特召(EVENT_SS)
    → 触发B(伽拉忒亚)的什么？
    → 实际上A的特召为B提供了链接素材（A+特召的卡农曲大炮→链接召唤B）
    → 这是"素材供给"路径（TO匹配，非TI触发）

B(伽拉忒亚·场上): 效果②以除外区机械族为对象回卡组
    → 选择目标：被除外的A（嬉游曲恶魔）
    → 产生TI事件：卡回卡组(EVENT_RETURN_TO_DECK) + 触发A回到可再次利用状态
    → A已回到主卡组，可通过其他手段（吉尔苏/主音/合奏起音等）再次送墓

(辅助步) C(吉尔苏/主音): 将A从卡组送去墓地
    → 产生TI事件：送墓(EVENT_SEND_TO_GY)

A(嬉游曲恶魔·回到墓地): COST_BANISH_SELF_FROM_GY → ... 循环继续

环评估：
- loop_length=4（含辅助送墓步）
- resource_conservation=0.85（墓地→除外→回卡组→送墓→回墓地，资源几乎完全守恒）
- loop_stability=0.6（对手可打断点：①去除伽拉忒亚防止回收；②对墓地使用DD乌鸦在A除外前抢先除外）
- loop_base_value=(A.ICP + B.ICP + C.ICP + A'.ICP) / 4 ≈ (8.0+7.5+6.5+8.0)/4 = 7.5
- position_bonus = Σ(card_ti_contribution × 0.3) ≈ 7.5 × 0.3 × 4/4 = 2.25
- closure_premium = 7.5 × 0.15 = 1.125
- stability_premium = 7.5 × 0.6 × 0.05 = 0.225
- total_loop_bonus ≈ 2.25 + 1.125 + 0.225 = 3.6 / len(D)=20 → 0.18 per card

此loop_bonus在实际SYN聚合中加到每张环中卡的SYN得分中——
反映"这张卡不仅是好卡，它在闭环中占据不可替代的位置"。
```

#### 5.9.5 闭环与现有SYN维度的关系

- **TI/TO**：闭环检测**构建在**现有TI/TO匹配之上——每步"A的产出触发B"本身就是一个TI匹配
- **trait_synergy（§5.6）**：闭环中的卡通常属于同一字段（自奏圣乐），trait_synergy的字段协同分照常计算，不重复
- **loop_bonus是增量**：loop_bonus = 环的涌现价值 - 已由成对TI/TO捕获的部分。若TI/TO已完全捕获（如简单A→B链），loop_bonus≈0；若TI/TO只能捕获30%（如复杂闭环），loop_bonus补充剩余的70%
- **避免重复**：loop_bonus在加入SYN得分前减去已在TI_score中计分的那部分（通过环中每对卡的双向TI/TO去重）

---

### 5.10 元效果协同（Meta-Effect Synergy·P54新增·ARCH-1）

> 元效果（§2.3.2）的SYN影响：C的元效果赋予X属性→X的价值提升反映为C→X的特殊TO（赋能型TO）。

```python
def calculate_meta_effect_synergy(C, D):
    """
    计算C的元效果对D中其他卡的协同贡献。

    元效果是"赋能型"TO——C不是直接触发X的效果，
    而是让X的效果变得更有价值。这不同于传统TO的"C对X提供支援/检索/苏生"。
    """
    meta_synergy = 0.0

    for effect in C.effects:
        if effect.trigger_condition == PASSIVE_META_GRANT:
            # 提取元效果的affected_scope
            meta = parse_meta_effect_grant(effect)

            for X in D:
                if X == C:
                    continue

                if scope_matches(X, meta.affected_scope):
                    # X受C的元效果赋能
                    if meta.meta_type == META_SPELL_SPEED_UPGRADE:
                        # X的效果从SS1→SS2，在DB维度上产生增量
                        db_delta = estimate_db_delta_from_ss_upgrade(X)
                        meta_synergy += db_delta * calculate_reachability(C, X, meta.affected_scope)

                    elif meta.meta_type == META_PROTECTION_GRANT:
                        # X获得保护→VUL降低→价值提升
                        vul_improvement = estimate_vul_improvement(X, meta)
                        meta_synergy += vul_improvement * 0.5

                    elif meta.meta_type == META_ATK_DEF_AURA:
                        # X的ATK/DEF提升→OBB战斗价值提升
                        combat_gain = estimate_combat_value_gain(X, meta)
                        meta_synergy += combat_gain * 0.3

    # 归一化
    meta_synergy /= max(len(D), 1)
    return meta_synergy
```

---

### 5.7 SYN 聚合公式

```
# P54-FIX: TI 改用全局 sigmoid 归一化（替换组内 min-max）
# 理由：组内 min-max 在卡组有 TI outlier 时系统性压缩其他所有卡的 TI_norm。
# 实测：能玩 raw TI avg=1.14 > 垃圾 0.90，但归一化后 0.58 < 1.21（反转）。
# sigmoid 使用全卡池校准的固定参数，使 TI_norm 成为绝对值，不受组内 outlier 影响。
# 参数校准：2000 卡样本，TI_raw 全局分布 p50=0.57, p75=1.42, p90=2.65, p95=3.18, p99=4.50。
TI_norm = sigmoid_normalize_ti(TI_score)   # = 3 / (1 + exp(-1.5 * (TI_raw - 1.5)))
                                            # 典型映射: 0→0.29, 1.0→0.97, 2.0→2.03, 3.0→2.71, 5.0→2.98
TO_norm = sigmoid_normalize_to(TO_score)   # = 3 / (1 + exp(-0.6 * (TO_raw - 3.5)))
                                            # 典型映射: 0→0.33, 2.0→0.87, 3.5→1.50, 5.0→2.13, 7.0→2.67
NS_norm = normalize_to_range(NS_score, all_NS_scores_in_D, 0, 3)  # NS 保留 min-max：分布双峰不适用 sigmoid

# P28新增·ISSUE-5修复：链接箭头自我利用自协同 bonus
# 若 C 是链接怪兽且有 link_arrows，且 C 的某个 Effect 使用了 SPATIAL=LINKED_ZONE
# → 该效果利用了 C 自己创造的链接区域，形成"自协同"（self synergy）
self_link_zone_synergy = 0
if C.monster_type == LINK and C.link_arrows:
    for each effect in C.effects:
        for each atom in effect.atoms:
            if atom.scope_conditions 含 SPATIAL=LINKED_ZONE:
                # C 的链接箭头创造的空间被 C 自身的效果利用
                # 自协同值 = 链接箭头数量归一化（箭头越多，创造的空间越多，自利用价值越高）
                arrow_count = popcount(C.link_arrows)
                self_link_zone_synergy += 0.2 × min(arrow_count / 3.0, 1.0)
                # 上限 0.2（每效果最多 +0.2，避免多效果重复叠加过高）

SYN = clamp(
    5
    + TI_norm + TO_norm - NS_norm
    + role_score × 0.3
    + trait_synergy × 2
    + self_link_zone_synergy
    , 0, 10
)

# ===== P58-1（定案）：聚合层最终 sigmoid 重标定 =====
# 代码实现另附加变更日志已文档化的扩展项：cost_bonus（P45-DIV-2/P52-ARCH-2）、
# chain_bonus（=loop_bonus，P54-ARCH-2/§5.9.5 去重）、combo_bonus（补充3.4）、
# pendulum_scale_bonus（P57-FIX-6）、meta_synergy_bonus（§5.10，集成权重为框架留白）。
# 聚合末尾套用最终 sigmoid：syn = 10 / (1 + exp(-0.5 × (raw_syn - 5)))，作为 0~10 分尺度的
# 非线性重标定（防止 raw 常超 10 被 clamp 饱和、丧失区分度）。此为框架正文原先无定义的
# 代码先行项，P58-1 定案为文档化重标定（保留）。TI/TO 系数必须为 1.0（无 ×2.5 依据）。
```

---

## 六、D₄：对局相性（Matchup, MAT）

### 6.1 贯穿对手干扰（Disruption Bypass, DB）

```
DB = 0
for each O_j in 对手卡组 O:
    if O_j 具有无效/破坏/除外/弹回效果(any spell_speed):
        disrupt_value = get_disruption_power(O_j)  # 该干扰卡的价值（取 ICP 中相关原子）
        count_in_O = O_j 在 O 中的投入数量
        expected_hand_prob = 1 - C(deck_size - count_in_O, 5) / C(deck_size, 5)
        
        bypass_value = 0
        if C 具有 IMMUNE_ALL_EFFECTS → bypass_value = 2.0
        elif C 具有 IMMUNE_ACTIVATED_EFFECTS and O_j的干扰是"效果"类 → bypass_value = 1.5
        elif C 具有 TARGET_IMMUNE and O_j的干扰是"取对象"类 → bypass_value = 1.5
        elif C 具有 DESTROY_IMMUNE_EFFECT and O_j的干扰是"破坏"类 → bypass_value = 1.0
        elif C 具有 BANISH_IMMUNE and O_j的干扰是"除外"类 → bypass_value = 1.0
        elif C 具有 "不会被连锁" / "不能对应这张卡的发动把效果发动" → bypass_value = 2.0
        
        # === P38修复·I2：通常怪兽与效果无效化的语义纠偏 ===
        # 旧版（P37）将"通常怪兽无效果"等同于"免疫效果无效化"，赋予bypass_value=1.8
        # 此语义有误——"没有效果可被无效"是中性非适用性（不等于获得了主动免疫）
        # 正确处理：(1) 不扣分——效果无效化对此卡确实无损失；(2) 不额外加分——
        #         此卡没有"免疫能力"，仅是无目标；
        #         (3) 对局相性在§6.4 MAT环境修正因子中单独建模
        if C.monster_type == NORMAL and O_j的干扰是 NEGATE_EFFECT 类型（无效怪兽效果）:
            # 效果无效化对通常怪兽不造成功能损失——标记为not_applicable
            # not_applicable: 干扰不适用此卡，不提升bypass也不降低，DB贡献=0
            bypass_value = max(bypass_value, 0)  # 不影响DB得分——干扰对此卡无意义
            # 注：真正的优势（如在"技能抽取"下仍保持ATK战斗力）属于MAT维度，
            # 在§6.4中通过zero_self_restriction_env_factor建模
        
        # === 代破效果（DESTROY_SUBSTITUTE）的 DB 贡献（新增）===
        if C 有 DESTROY_SUBSTITUTE 原子 and O_j的干扰是"破坏"类:
            remaining_uses = C的剩余代破次数（默认 = 当前素材数，新上场时 = 2）
            if remaining_uses >= 1:
                bypass_value = max(bypass_value, 1.0)  # 代破可挡1次破坏
        elif C 有 DESTROY_SUBSTITUTE 原子 and O_j的干扰不是"破坏"类:
            pass  # 代破不能防御非破坏性去除
        
        # === 死后拉怪补偿威慑（On-Destruction Compensation，P28新增·ISSUE-4修复）===
        # 若 C 有"被破坏时触发 SS_FROM_DECK/GY"等死后补偿效果（非代破），
        # 对手破坏 C 不会净赚——C 被破坏后会从卡组/墓地拉出另一只怪兽替代
        # 这种威慑改变对手的去除优先级，但不直接抵消破坏
        if O_j的干扰是"破坏"类 and C 有 on_destruction_compensation:
            # 计算补偿价值：取 C 的所有 ON_DESTROYED 触发的 SS_FROM_DECK/GY 原子的 ICP 贡献
            compensation_value = 0
            for each effect in C.effects where effect.trigger_condition == ON_DESTROYED:
                for each atom in effect.atoms:
                    if atom.type == SPECIAL_SUMMON and atom.subtype in {SS_FROM_DECK, SS_FROM_GY}:
                        # 死后拉怪的价值 = 原子基础价值 × 死后补偿威慑折扣 0.30
                        compensation_value += atom.value × atom.quality_multiplier × 0.30
            # 死后补偿的 DB 贡献 = 补偿价值 × 期望碰到对手破坏干扰的概率
            bypass_value = max(bypass_value, min(compensation_value, 2.0))
            # 上限 2.0 防止死后补偿被误当作完全代破（它不阻止破坏本身，仅提供补偿）
        
        # on_destruction_compensation 检测规则（P28新增）：
        # - C 有 trigger_condition == ON_DESTROYED 的 Effect
        # - 该 Effect 含 SPECIAL_SUMMON 原子（SS_FROM_DECK / SS_FROM_GY / SS_FROM_BANISH 等）
        # - 或含 SEARCH 原子 + DECK source
        # - 标记 C.has_on_destruction_compensation = True
        # - compensation_value 另行按上述公式计算
        
        # === 触发条件本身的 DB 脆弱性（Trigger Condition Disruption，P17修复）===
        # 对于事件触发型效果，其触发条件本身可能被对手干扰阻断
        # 例如：同调召唤被"神之通告"无效→"同调召唤成功时"的事件未发生→触发型怪兽无法出场
        if C 的出场依赖事件触发 and O_j 能无效该事件:
            # 检查 O_j 是否能阻止触发事件的发生
            if C的触发条件是 ON_SYNCHRO_SUMMON and O_j 有"无效特殊召唤"或"无效同调召唤":
                bypass_value = max(bypass_value, 0)  # 触发事件被阻断，无法出场
                # 若 C 自身能响应阻止（如 spell_speed≥2 且可用于连锁反击陷阱）→ bypass 可能非零
                if C.trigger_condition 对应的 spell_speed ≥ 3:
                    bypass_value = max(bypass_value, 1.0)  # 可连锁无效卡
        
        # === Spell Speed 层级压制（陷阱卡 vs 反击陷阱）===
        # 陷阱卡(spell_speed≤2)天然无法自卫对抗反击陷阱(spell_speed=3)
        if C.card_type == TRAP and O_j.trap_type == COUNTER:
            if not (C 具有 "不能对应这张卡的发动把效果发动" or C.is_negation_immune):
                bypass_value = 0  # 陷阱卡无法响应反击陷阱的无效，默认无bypass
        
        # === 来源敏感保护（P12修复）===
        # 若 C 的保护是参数化保护（§3.2.1 H），检查 source_filter 是否覆盖 O_j
        if C.has_parameterized_protection:
            prot = C.parameterized_protections[0]  # 取主保护
            # O_j 的怪物来源类型影响 bypass 有效性
            if prot.source_filter == EXTRA_DECK_MONSTER and O_j 不是从额外卡组特召的怪兽:
                bypass_value = 0  # 保护不覆盖 O_j 的来源类型
            elif prot.source_filter == MAIN_DECK_MONSTER and O_j 不是主卡组怪兽:
                bypass_value = 0
            elif prot.source_filter == OPPONENT_EXTRA_DECK_MONSTER:
                if O_j 不是对方从额外卡组特召的怪兽:
                    bypass_value = 0
                else:
                    bypass_value = 1.5  # 精确覆盖
            # duration 影响：若保护已过期（THIS_TURN 且已经过了召唤回合），bypass 无效
            if prot.duration == THIS_TURN:
                bypass_value *= 0.5  # 仅在融合召唤回合有效，MAT中默认假设非当回合
        
        DB += bypass_value × expected_hand_prob × count_in_O / 3

        # === P41-11新增·仪式召唤出场前干扰窗口（Pre-Summon Disruption Window） ===
        # 仪式召唤是多阶段过程：发动仪式魔法→支付cost→仪式召唤，
        # 任一阶段被反制则C无法出场。当前DB仅评估"C在场时的贯穿力"。
        if C.monster_type == RITUAL and C.ritual_spell_required:
            for each O_j in O where O_j 有 NEGATE_SUMMON 或 NEGATE_ACTIVATION 效果:
                if O_j.spell_speed >= 3:  # 反击陷阱级别
                    DB = max(0, DB - 0.15 * O_j_count_in_O)
        if "不用仪式召唤不能特殊召唤" in C.effect_text:
            for each O_j in O where O_j 有 COUNTER_TRAP 且可无效魔法发动:
                DB = max(0, DB - 0.2 * O_j_count_in_O)

DB = min(10, DB × 5)
```

**P48新增·主动干扰DB子维度（GAP-17修复·P56扩展）**：C在对方回合具有响应型去除/无效能力时，C不仅绕过对手阻抗（防御性DB），还对对手形成主动干扰（进攻性DB）。主动干扰价值检测规则：(1) C有spell_speed≥2的效果（Quick Effect/陷阱/速攻魔法）；(2) 该效果含去除原子（DESTROY/BANISH/SPIN/BOUNCE/TRIBUTE/SEND_TO_GY）且触发文本含"对方"或"其他卡"（P56扩展·ARCH-2）→主动干扰+1.0；(3) 该效果含NEGATE原子→主动干扰+1.5（无效比去除的战略打断价值更高）。主动干扰价值上限2.5（防止单一Quick Effect怪兽在DB维度中过度膨胀）。**P56扩展（ARCH-2）**：触发主语检测从仅"对方"扩展为同时接受"其他卡"——若去除原子的触发主语为OTHER（见TriggerSubjectClassifier），该效果同样可在对方回合作为阻抗使用→应获得主动干扰加分。但OTHER主语的opponent_turn_surprise溢价从×1.10降为×1.05（因为"其他卡"也包含自己→自己不能对自己产生"惊喜"阻抗）。示例：马格努姆效果②（其他卡发动时→场上1张卡破坏，spell_speed=2）→主动干扰+1.0（Quick Effect去除），opponent_turn_surprise=×1.05（OTHER主语→溢价减半）。影响范围：~100+张具有对方回合干扰能力的Quick Effect怪兽（含"其他卡"主语变体） |

### 6.2 压制对手核心（Opponent Board Breaking, OBB）

先判定对手卡组 O 中各卡的"核心度"：

```
for each O_j in O:
    core_score = 0
    for each O_k in O (k ≠ j):
        if O_k 精确检索 O_j 的名字:
            core_score += 3
        if O_k 检索 O_j 所属字段:
            core_score += 2
        if O_k 的效果需要 O_j 作为素材/条件:
            core_score += 2
        if O_k 能从墓地特殊召唤 O_j:
            core_score += 1
        if O_k 的效果文本中出现 O_j 的卡名:
            core_score += 1
    O_j.core_score = core_score
```

高核心卡定义：core_score ≥ 5。

```
OBB = 0
for each O_j in O where O_j.core_score ≥ 5:
    if C 能去除/无效 O_j:
        bypass = 1.0
        if O_j 有 DESTROY_IMMUNE and C 用破坏 → bypass = 0
        elif O_j 有 TARGET_IMMUNE and C 用取对象去除 → bypass = 0
        elif O_j 有 IMMUNE_ALL_EFFECTS → bypass = 0 (除非 C 用解放/战斗)
        elif C 用非取对象 + 非破坏去除 → bypass = 1.5
        
        # === 去除路径可行性检查（Removal Path Feasibility, P0修复）===
        # 仅当 C 的去除原子实际可触及 O_j 时才计入 OBB
        # 检查项：去除类型、作用对象卡片类型、触发条件约束
        removal_feasible = True
        for each removal_atom in C 的 REMOVAL/NEGATE 原子:
            # 1. 检查作用对象卡片类型是否匹配
            if removal_atom 的 scope 限定为"魔法卡"且 O_j.card_type != SPELL:
                removal_feasible = False
            elif removal_atom 的 scope 限定为"陷阱卡"且 O_j.card_type != TRAP:
                removal_feasible = False
            elif removal_atom 的 scope 限定为"怪兽"且 O_j.card_type != MONSTER:
                removal_feasible = False
            # 2. 检查触发时机是否可触及 O_j
            if removal_atom 的父效果 trigger_condition == ON_OTHER_CARD_ACTIVATE:
                # 只在对方发动卡时才能去除 → 若 O_j 是永续/场地类卡（已发动在场），去除仅在其发动时有效
                # 若 O_j 已成功发动并在场上持续存在 → 需要另一次去除时机
                if O_j.card_type == MONSTER:
                    # 怪兽效果的发动可以被 ON_OTHER_CARD_ACTIVATE 响应
                    # 但此去除只能连锁怪兽效果的发动，不能随时去除场上怪兽
                    if removal_atom 的 CHAIN_REFERENCE 仅指代"那张卡"（发动中的卡）:
                        # 只能去除正在发动效果的怪兽卡，不能去除未发动效果的怪兽
                        removal_feasible = False  # 对手通常不会让核心怪兽的效果被你连锁破坏
                # 对发动中的魔法/陷阱卡 → 可以在其发动时连锁破坏（可行）
            # 3. 检查是否受对方保护影响
            if O_j 有 PROTECTION 且 removal_atom 的类型被免疫:
                removal_feasible = False
        
        if removal_feasible:
            OBB += O_j.core_score × bypass
        
        # === P37新增·战斗去除路径 ===
        # 若 C 没有效果性去除但可通过战斗去除 O_j（C.ATK ≥ O_j.ATK 且 O_j 无战破免疫）
        # 则 C 仍对 O_j 构成有效压制
        if not removal_feasible and C.card_type == MONSTER and O_j.card_type == MONSTER:
            if C.atk and C.atk != -1 and O_j.atk and O_j.atk != -1:
                if C.atk >= O_j.atk:
                    # 检查 O_j 是否有战斗破坏免疫
                    O_j_has_battle_immune = False
                    # 检查 O_j 的 PROTECTION 原子中是否包含 BATTLE_DESTROY_IMMUNE
                    # 或 O_j 有代破效果（DESTROY_SUBSTITUTE）且覆盖战斗破坏
                    for each eff in O_j.effects:
                        if eff 包含 BATTLE_DESTROY_IMMUNE:
                            O_j_has_battle_immune = True
                        if eff 包含 DESTROY_SUBSTITUTE 且 代破覆盖战斗破坏:
                            O_j_has_battle_immune = True
                    if not O_j_has_battle_immune:
                        # 战斗去除可行，但价值低于效果去除（需要消耗一次攻击机会 + 可能触发遗言）
                        battle_bypass = 0.6  # 战斗去除价值 = 效果去除的 60%
                        # ATK 压制等级溢价
                        atk_diff = C.atk - O_j.atk
                        if atk_diff >= 1000:
                            battle_bypass = 0.8  # 显著 ATK 压制，战斗去除更可靠
                        elif atk_diff >= 500:
                            battle_bypass = 0.7
                        OBB += O_j.core_score × battle_bypass

OBB = min(10, OBB / max_possible_core_sum × 10)
```

### 6.3 自身脆弱性（Vulnerability, VUL）

**P48-FIX-4·设计性脆弱（designed_floater）建模**：部分卡片的低ATK/低DEF并非"设计缺陷"，而是其价值获取机制的**必要前提**——卡片需要被破坏/送墓才能触发浮游/遗言效果产生正面价值。对于此类卡片，VUL维度中的低ATK惩罚应被修正——脆弱性在此情境下不是纯负面，而是"价值触发器的开关"。

**designed_floater 判定条件**（全部满足才标记）：
1. trigger_condition ∈ {ON_DESTROYED, ON_EFFECT_DESTROYED, ON_BATTLE_DESTROYED, ON_SENT_TO_GY, ON_BANISHED, ON_TRIBUTED}（触发事件为离场/送墓/除外等不可逆事件）**——P49-FIX-7扩展**：或 activation_source=GY且trigger_condition为非自身主语触发（如ON_BATTLE_DESTROYED_MONSTER_ALL, ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER）+ trigger_constraint含SELF_IN_GY（"墓地监视"模式）
2. 效果原子中含正面产出——SS_FROM_DECK, SS_FROM_GY, SS_FROM_BANISH, SEARCH_*, DRAW_PURE, RECOVER_*, DESTROY(对方), BANISH(对方), BOUNCE, **LP_DAMAGE**, LP_DAMAGE_EQUAL_TO_ATK等任何base_value > 0的原子类型（P49-FIX-7扩展：烧血也是正面产出）
3. C.ATK < 1500（低攻击力使其容易被战破，但恰是此"容易"帮助触发效果）

**P49-FIX-7·GY-watcher（墓地监视者）子模式**——以下条件全部满足即标记为designed_floater的GY-watcher子类型：
- 3a. activation_source = GY（效果从墓地发动/触发）
- 3b. trigger_condition为"非自身主语"类型——触发事件的主体不是C自身，而是其他怪兽（如其他淘气仙星怪兽战破对方怪兽）
- 3c. 触发事件类型为"战斗/破坏/送墓"等通常需要卡在场上才能参与的事件——C已不在场上，纯为监视者
- 3d. C.ATK < 1500（低ATK非设计缺陷，而是"尽快送墓"的手段——低ATK使C上场后极易被战破或作为Link素材送墓，从而快速进入墓地激活监视模式）
- 此模式与原有的"自身被破坏→触发"模式共享designed_floater的VUL修正，但额外增加GY-watcher_specific_bonus +0.3（墓地监视模式的"设计优雅度"溢价——设计师刻意让卡低ATK以加速进墓，而非被动等待被破坏）

**VUL修正规则**：
- ATK < 500档位的常规惩罚从 -1.5 降低为 -0.3
- ATK 500~1000档位的常规惩罚减半
- LINK怪兽的守备不能惩罚（-1.0）对designed_floater豁免
- 额外VUL加分：浮游设计意图修正 +1.0
- **P49-FIX-7新增**：GY-watcher子类型额外+0.3（墓地监视设计溢价）
- 影响范围：~200+张浮游/遗言/复仇类卡片 + ~40张GY-watcher模式卡片

**P48新增·光环怪兽死亡连锁反应VUL（GAP-13修复）**：当C是光环怪兽（protection_target=SCOPE_OTHERS或SCOPE_ALL）时，C自身的死亡不仅失去自身体力，还导致全队失去保护——对手有强烈动机优先去除C。VUL中追加惩罚：光环怪兽战略级脆弱性 -0.8（对手优先去除序列中排名最高）。若C同时是designed_floater（浮游+光环双重身份）→两者修正叠加但不重复计数（designed_floater的+1.0与光环惩罚-0.8分别作用于不同VUL子维度）。

**P48新增·PASSIVE-VUL生存联动（GAP-14修复）**：PASSIVE效果的有效持续时间受C自身VUL约束——C越脆弱（低ATK/无保护），PASSIVE效果的预期存活回合越短。在ICP的timing_window计算中（§3.3），PASSIVE的默认timing_window=1.0被C的ATK生存因子修正：ATK≥3000→×0.95，ATK≥2500→×0.90，ATK≥2000→×0.80，ATK≥1500→×0.70，ATK<1500→×0.55。若C同时是光环怪兽（protection_target=SCOPE_OTHERS/ALL）→额外×0.85（对手优先去除）。此联动修正将PASSIVE从"永远持续"修正为"受C自身脆弱性约束的有限持续" |

**P36新增·GAP修复：出场即自毁型怪兽 VUL 豁免**：
对于满足"通常召唤时自身破坏"条件的怪兽（即拥有 ON_SUMMON / ON_NORMAL_SUMMON 触发 + DESTROY+OWN 原子的效果），该怪兽出场后立即离场。这使其在 VUL 计算中的大多数脆弱性维度失去意义：
```
if C 有 self_destruct_on_summon 属性:
    # 该怪兽出场即自毁，在场上存活时间为 0，以下脆弱性维度无需计算
    # (1) 战斗脆弱性（stat_vul_penalty）：怪兽在场上存活时间不足以被战斗破坏
    #     → stat_vul_penalty = 0（自毁使战斗脆弱性无意义，战斗破坏之前怪兽已自毁）
    # (2) Floodgate 翻转脆弱性：怪兽不在场上持续存在，无 LOCK 效果可被翻转解除
    #     → floodgate_flip_vul_penalty = 0
    # (3) 对手去除效果威胁：怪兽在上场后触发自毁连锁，对手没有窗口用去除效果响应
    #     （自毁在召唤成功时作为诱发效果发动，对手只能在 chain link 2+ 响应，
    #       但此时破坏效果已在 chain 中，对手的去除对"卡已被预定破坏"的情形价值极低）
    #     → 对手去除威胁值 ×0.15（仅极小概率对手在自毁前干扰，如神之宣告等召唤无效类）
    # (4) 保留的脆弱性维度：
    #     - 召唤被无效（如神之宣告、神之警告）→ 怪兽根本未上场，自毁不触发 → 对手有窗口
    #       → 保留对"召唤无效"类反制的脆弱性评估

    total_threat *= 0.15  # 仅反制召唤无效类卡能对此卡构成威胁
    stat_vul_penalty = 0
    floodgate_flip_vul_penalty = 0
```
此豁免的边界条件：
- 若自毁是可选（is_mandatory=False）→ 玩家可能选择不破坏自身，怪兽留在场上 → 不适用此豁免，VUL 按正常流程计算
- 若自毁是必发（is_mandatory=True，如废铁金刚）→ 怪兽必然离场 → 适用此豁免
- 若 C 同时有墓地触发效果（ON_DESTROYED/ON_SENT_TO_GY）→ VUL 计算移至"墓地状态的脆弱性"维度（对方可否从墓地除外此卡、可否禁止墓地效果发动等），此为 VUL 的独立子系统（见下方）

**P36新增·GAP修复：墓地状态脆弱性子系统**（P39-8扩展：覆盖所有怪兽类型）：

**P39-8修复**：旧版墓地脆弱性子系统仅覆盖"核心效果在墓地触发"的自毁型怪兽。但实际上所有怪兽（含通常怪兽）在墓地中都面临泛用墓地干扰的威胁——被"墓穴的指名者"除外后无法被苏生、被"D.D.乌鸦"除外后失去作为素材/回收目标的价值。P39-8将此子系统扩展为全怪兽覆盖。

对于所有怪兽类型的通用墓地脆弱性：
```
# === P39-8 通用墓地脆弱性（全怪兽覆盖） ===
# 对手可通过以下泛用手段干扰墓地中的任何怪兽：
# 1. 墓地除外系（D.D.乌鸦、墓穴的指名者等）→ 将C从墓地除外
# 2. 墓地效果无效系（墓穴的指名者、技能抽取等适用墓地的无效类）→ 无效墓地效果
# 3. 墓地封锁系（王家之谷等）→ 禁止墓地卡的效果发动/特殊召唤

generic_gy_threat_levels = {
    "D.D.乌鸦类手坑除外": 0.25,      # 泛用side卡，环境出现率约25%
    "墓穴的指名者": 0.40,            # 主流泛用卡，出现率约40%
    "王家之谷等墓地封锁": 0.15,      # 特定卡组side，出现率约15%
    "屋敷童等墓地效果无效": 0.20,    # 泛用手坑，出现率约20%
}

# 通用墓地脆弱性评估
def evaluate_generic_gy_vulnerability(C, O):
    base_gy_vul = 0.0
    
    # 1. 检查C在墓地中是否有保护效果
    has_gy_protection = False
    if C.card_type == MONSTER:
        for each effect in C.effects:
            if effect 在墓地中提供保护（如 DESTROY_SUBSTITUTE 在墓地适用、
               "不会从墓地除外"、"在墓地存在时不能被除外"等）:
                has_gy_protection = True
                break
    
    if has_gy_protection:
        base_gy_vul = 0.5  # 有保护 → 低脆弱
    else:
        # 无保护 → 评估威胁暴露
        # 保守估计：对手有至少1张墓地干扰卡的概率
        P_any_gy_threat = 1.0 - product(1 - p for p in generic_gy_threat_levels.values())
        P_any_gy_threat ≈ 0.65  # 约65%的对局中对手有墓地干扰手段
        base_gy_vul = P_any_gy_threat × 2.0  # → 1.3
    
    return base_gy_vul
```

对于核心效果在墓地触发的怪兽（自毁型等），使用增强版墓地脆弱性：
```
# 墓地脆弱性计算（增强版·自毁型怪兽）
if C 的核心效果（最高价值 atom）的 trigger_condition 来自 {ON_DESTROYED, ON_EFFECT_DESTROYED, ON_SENT_TO_GY, ON_BANISHED}:
    # 对手可通过以下手段阻止墓地效果触发：
    # 1. 墓地除外系（D.D.乌鸦、墓穴的指名者等）→ 将C从墓地除外使其无法触发
    # 2. 墓地效果无效系（墓穴的指名者、技能抽取等适用墓地的效果无效类）→ 无效墓地效果
    # 3. 墓地封锁系（王家之谷等）→ 禁止墓地卡的效果发动
    gy_threat_base = 0.3 × P(对手有墓地干扰卡)  # 默认概率，有O数据时动态计算
    gy_vul = max(0, 10 - gy_threat_base × 5)
    # 最终 VUL = min(场上VUL, 墓地VUL)（取较脆弱的维度——对手会选择攻击更脆弱的一面）
    # 对自毁型怪兽：场上 VUL ≈ 10（几乎无脆弱性），最终 VUL = gy_vul
```

**P52新增·FIX-4·IGNITION效果"出场即用"VUL豁免**：

当卡的所有效果trigger_condition∈{IGNITION, CONDITIONAL_IGNITION_FROM_HAND, CONDITIONAL_IGNITION_FROM_GY, CONDITIONAL_IGNITION_FROM_BANISH}（主动起动类效果）且无CompoundTrigger（无需存活到特定阶段），怪兽被召唤后可在主要阶段**立即发动效果兑现全部价值**。对手即使在此后的战斗阶段将其战破，也无法阻止效果的价值已兑现。这与需要"存活到结束阶段"的CompoundTrigger有本质区别。

```python
def evaluate_ignition_vul_immunity(C):
    """
    检测C的所有效果是否都是IGNITION类型（出场即用），
    若是→场上VUL惩罚豁免，仅保留墓地脆弱性。
    """
    all_ignition = True
    has_compound_trigger = False
    
    for each effect in C.effects:
        if effect.trigger_condition not in {IGNITION, CONDITIONAL_IGNITION_FROM_HAND,
                                             CONDITIONAL_IGNITION_FROM_GY, CONDITIONAL_IGNITION_FROM_BANISH,
                                             CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE, IGNITION_FROM_HAND,
                                             IGNITION_FROM_PENDULUM_ZONE, PASSIVE, PASSIVE_SUBSTITUTE}:
            all_ignition = False
            break
        if effect.compound_trigger is not None:
            has_compound_trigger = True
    
    if not all_ignition or has_compound_trigger:
        return None  # 不适用豁免，走标准VUL流程
    
    # === 场上脆弱性豁免 ===
    # (1) stat_vul_penalty = 0：怪兽无需在场存活以等待触发时机
    stat_vul_penalty = 0.0
    
    # (2) floodgate_flip_vul_penalty = 0：不适用PASSIVE封锁的翻转失效风险
    floodgate_flip_vul_penalty = 0.0
    
    # (3) 对手去除威胁大幅折扣：仅"召唤被无效"（神之宣告类）可在效果发动前阻止
    #     召唤成功→发动效果（chain link 1）→对手在chain link 2+响应对"已被发动的效果"价值有限
    opponent_removal_threat = base_removal_threat × 0.20
    # 保留的0.20：仅反制召唤无效（神之宣告/神之警告/雷王等）以及能连锁无效效果发动的卡
    
    # (4) 通用墓地脆弱性保留：怪兽进墓后仍受墓地除外/无效威胁
    gy_vul = evaluate_generic_gy_vulnerability(C, O)  # P39-8通用墓地脆弱性
    
    # 最终VUL = gy_vul（墓地脆弱性）
    VUL = gy_vul  # 约1.3（65%概率对手有墓地干扰×2.0基准）
    
    return VUL
```

**与designed_floater的区别**：designed_floater的VUL豁免基于"低ATK是触发效果的开关"（价值通过被破坏实现），IGNITION豁免基于"效果已兑现，场上存活不再必要"。两者适用不同场景——designed_floater适用于被动触发的浮游卡（ON_DESTROYED等），IGNITION豁免适用于主动起动的IGNITION卡（板块轰击者等）。若一张卡同时满足两者（极罕见：既有IGNITION效果又有ON_DESTROYED浮游效果），取更宽松的豁免（max(designed_floater修正, IGNITION豁免)）。

**与CompoundTrigger survival VUL联动的关系**：P41-9的survival_VUL联动仅适用于CompoundTrigger（需存活的复合触发）。IGNITION豁免明确阻断此链路——IGNITION效果不进入survival计算。

**影响范围**：~500+张仅含IGNITION/CONDITIONAL_IGNITION效果的卡片。板块轰击者（ID=114932）是典型受益者——三行文本全部是主动发动（IGNITION+cost），出场后立即支付cost产生价值，VUL仅~1.3（墓地脆弱性）而非全部场上脆弱性惩罚（否则会被过度惩罚约2~3分）。

**Floodgate-PASSIVE 怪兽翻转连锁脆弱性（P31新增·DISC-1）**：

对于 trigger_condition == PASSIVE 且包含 LOCK 原子（含新增的 LOCK_DECK_TO_GY）的怪兽，其封锁效果仅在"表侧表示存在"时生效。这类怪兽面临特有的**翻转→失效→战破**连锁脆弱性：

1. **翻转失效**：对方使用"变成里侧守备表示"效果（如月之书、日全食之书等）→ 怪兽被覆盖 → PASSIVE 封锁暂时失效
2. **低 DEF 被战破**：翻面后若 DEF 极低（如 DEF=200），任何怪兽攻击即可战斗破坏
3. **封锁永久解除**：战斗破坏后怪兽离场 → 封锁效果永久消失

此连锁脆弱性是 floodgate 怪兽**独有**的风险模式——一般高 ATK 怪兽被翻转后仍有战斗存活能力，但 low-DEF floodgate 怪兽一旦被翻转就几乎必定死亡。

**量化模型**：
```
if C.trigger_condition == PASSIVE and C 包含任意 LOCK 原子:
    # 检测 DEF 脆弱性
    if defense > 0 and defense < 1500:
        flip_vul_factor = (1500 - defense) / 1500  # DEF 越低翻转后越脆弱
        # 对手拥有翻转类效果的期望概率（月之书等常见卡）
        P_opponent_has_flip = 0.25  # 默认保守估计，有 O 数据时动态计算
        # 翻转后存活概率
        P_survive_after_flip = max(0, 1.0 - flip_vul_factor)
        # 翻转连锁脆弱性惩罚
        floodgate_flip_vul_penalty = P_opponent_has_flip × (1.0 - P_survive_after_flip) × 2.5
        # 示例：DEF=200 → flip_vul_factor=0.87, P_survive=0.13
        # floodgate_flip_vul_penalty = 0.25 × 0.87 × 2.5 = 0.544
        VUL = max(0, VUL - floodgate_flip_vul_penalty)
```

此惩罚**叠加**在已有的 stat_vul_penalty（ATK/DEF 战力脆弱性）之上，因为两个风险维度是独立的：
- stat_vul_penalty 建模"被直接攻击战斗破坏"的风险
- floodgate_flip_vul_penalty 建模"被翻转→失效→因低 DEF 被战破"的连锁风险

两个维度叠加时应用复合折扣 ×0.85（防止过度惩罚）：
`total_vul_reduction = stat_vul_penalty + floodgate_flip_vul_penalty × 0.85`

**P41-6新增·自发离场时间脆弱性（Self-Departure Time Vulnerability）**：

部分怪兽有自身效果会使它们在特定时点自动离场（如灵魂怪兽的结束阶段回手、仪式Spirit怪兽的"特殊召唤的回合结束阶段回手"）。这引入了**时间维度脆弱性**：对手无需主动使用去除效果，只需"等待"到离场时点即可使该怪兽在场上的威胁消失。

```
# === P41-6 自发离场时间脆弱性 ===
def evaluate_self_departure_vulnerability(C):
    """
    检测C是否有自身效果导致自动离场，
    若有，评估对手"等待策略"的有效性折扣。
    """
    has_self_departure = False
    departure_timing = None  # END_PHASE / STANDBY_PHASE / BATTLE_PHASE / IMMEDIATE
    departure_predictability = 1.0  # 对手可预见性（越高越脆弱）
    
    # 扫描C的效果，检测自身回手/送墓/除外模式
    for effect in C.effects:
        effect_text = effect.effect_text
        
        # 模式1：结束阶段回手（灵魂怪兽/Spirit-like）
        if re.search(r'(?:结束阶段|エンドフェイズ).*(?:这张卡|此卡).*(?:回到持有者手卡|返回手卡)', effect_text):
            has_self_departure = True
            departure_timing = "END_PHASE"
            departure_predictability = 1.0  # 完全可预见——对手知道回合结束必回手
            break
        
        # 模式2：自身作为cost解放（出场后自毁型）
        if effect.trigger_condition in ["ON_SUMMON", "ON_NORMAL_SUMMON"] \
           and effect.atoms 含 DESTROY + OWN:
            has_self_departure = True
            departure_timing = "IMMEDIATE"  # 出场后立即自毁
            departure_predictability = 1.0  # 完全可预见
            break
        
        # 模式3：特定阶段自动除外
        if re.search(r'(?:这张卡|此卡).*(?:的回合).{0,10}(?:发动).*(?:这张卡|此卡).*(?:除外)', effect_text):
            has_self_departure = True
            departure_timing = "END_PHASE"
            departure_predictability = 0.9
            break
    
    if not has_self_departure:
        return 0.0  # 无自发离场，不增加脆弱性
    
    # === 量化自发离场脆弱性 ===
    # 对手的"等待策略"价值 = 对手去除卡的期望抽到时间 vs 卡的自发离场时间
    # 若卡在结束阶段必然回手 → 对手只需"撑过当前回合"而非"抽到去除卡"
    
    # 基础对手去除期望出牌回合（约3~5回合，取决于对手卡组去除密度）
    avg_removal_draw_turn = 4.0  # 默认期望回合
    
    if departure_timing == "END_PHASE":
        # 结束阶段离场 → 对手只需要撑过当前回合的战斗阶段
        expected_survival_turns = 1.0  # C最多在场1回合（出场→结束阶段回手）
        wait_strategy_value = max(0, (avg_removal_draw_turn - expected_survival_turns) / avg_removal_draw_turn)
        # wait_strategy_value ≈ (4 - 1) / 4 = 0.75 → 75%的情况下"等待"比"抽去除卡"更优
        
    elif departure_timing == "IMMEDIATE":
        # 出场即自毁 → 对手无需任何操作
        expected_survival_turns = 0.0
        wait_strategy_value = 1.0  # 100%被"等待"策略克制
    else:
        expected_survival_turns = 2.0
        wait_strategy_value = 0.5
    
    # === 修正因素 ===
    # 1. 离场后是否有"死后遗产"（如衍生物、墓地效果）→ 降低时间脆弱性
    has_post_departure_value = False
    for effect in C.effects:
        if effect.atoms 含 SS_TOKEN 且 departure_timing == "END_PHASE":
            # 灵魂鸟神离场后生2只token → 并非"完全消失"
            has_post_departure_value = True
            token_value = sum(atom.value for atom in effect.atoms if atom.type == SS_TOKEN)
            # 死后遗产折扣：等待策略仍有效，但离场后留下token使威胁不完全消失
            wait_strategy_value *= max(0.4, 1.0 - token_value / 5.0)
            # 示例：2只1500token → value≈2.6 → discount=1-2.6/5=0.48 → wait_strategy_value=0.75×0.48=0.36
            break
    
    # 2. 高ATK加速对手的"去除需求"——如果C的ATK足够高，
    #    对手宁愿主动去除而不愿"等待"（等待期间C可能造成致命战斗伤害）
    if C.atk and C.atk >= 2500:
        wait_strategy_value *= 0.75  # 3000ATK的怪兽等待1回合可能被打掉大量LP
    
    # 2b. P42新增·DIV-3·低ATK反向修正——如果C的ATK足够低，
    #     对手更倾向于"直接战斗破坏"而非"等待结束阶段回手"
    #     （等待策略对弱怪的价值更低，直接打死成本更低）
    if C.atk is not None and C.atk < 1500:
        # ATK<1500 → 对手大概率选择直接战斗破坏（节省等待的时间成本）
        # 修正系数 = 1.0 + (1500 - ATK) / 1500 × 0.25 → 范围[1.0, 1.25]
        atk_low_correction = 1.0 + (1500 - C.atk) / 1500 * 0.25
        wait_strategy_value *= atk_low_correction
        # 示例：ATK=1500 → ×1.0（无修正，边界值）
        #       ATK=0   → ×1.25（极弱，等待策略价值被高估25%，对手直接打死）
        #       ATK=800 → ×1.12（弱，轻微高估）
    
    # 3. C的ISD——出场成本越高，被"等待"后对手的净收益越大
    if C.isd_raw and C.isd_raw < 6.0:  # 低ISD = 高可出性 = 出场成本低
        wait_strategy_value *= 0.85  # 出场容易，被回手后也不亏
    
    # === P50-FIX-2·条件自毁脆弱性（conditional_self_destruct_vul）===
    # 当C有PASSIVE_CONDITIONAL_SELF_DESTROY（如"没有场地魔法→破坏"）时，
    # 对手可通过改变游戏状态间接触发C自毁——为对手创造了额外的去除路径
    if C.conditional_self_destruct is not None:
        csd = C.conditional_self_destruct
        # 基础间接威胁：对手去除条件卡（如场地魔法）→C自毁
        indirect_threat_base = 0.0
        if csd.required_state_type == FIELD_SPELL_ABSENT:
            # 对手去除我方场地魔法→C自毁。对手的场地去除卡（旋风、宇宙旋风等）
            # 现同时成为对C的间接去除卡——为对手创造额外攻击面
            P_opponent_has_spell_removal = 0.40  # 默认：约40%对局中对手有场地去除
            indirect_threat_base = P_opponent_has_spell_removal * 2.0  # →约0.8威胁
            # 修正：若对方场上也有场地魔法（C不自毁，条件为"没有场地魔法"非"没有己方场地魔法"）
            # C的存活依赖于双方任意一方维持场地→部分不可控→威胁修正×1.15
            if "没有场地魔法卡" in csd.condition_desc:
                indirect_threat_base *= 1.15  # 对方的场地也保护C，但对方可主动去除自己的场地→C仍危险
        elif csd.required_state_type == FIELD_SPECIFIC_CARD_ABSENT:
            P_opponent_has_removal = 0.35
            indirect_threat_base = P_opponent_has_removal * 2.5
        
        # can_be_prevented_by_player折扣：若玩家可主动维持条件（如放置场地魔法），
        # 则间接威胁部分可控→惩罚减轻
        if csd.can_be_prevented_by_player:
            indirect_threat_base *= 0.75  # 玩家可主动防御间接威胁
        
        # is_rule_destroy标志：规则破坏→不可代破、不可免疫→威胁值×1.3
        if csd.is_rule_destroy:
            indirect_threat_base *= 1.3
        
        # 间接威胁惩罚
        indirect_removal_vul_penalty = min(2.5, indirect_threat_base)
    # === P50-FIX-2·条件自毁脆弱性（conditional_self_destruct_vul）===
    # 当C有PASSIVE_CONDITIONAL_SELF_DESTROY（如"没有场地魔法→破坏"）时，
    # 对手可通过改变游戏状态间接触发C自毁——为对手创造了额外的去除路径
    indirect_removal_vul_penalty = 0.0
    if C.conditional_self_destruct is not None:
        csd = C.conditional_self_destruct
        # 基础间接威胁：对手去除条件卡（如场地魔法）→C自毁
        if csd.required_state_type == FIELD_SPELL_ABSENT:
            # 对手去除我方场地魔法→C自毁。对手的场地去除卡（旋风、宇宙旋风等）
            # 现同时成为对C的间接去除卡——为对手创造额外攻击面
            P_opponent_has_spell_removal = 0.40  # 默认：约40%对局中对手有场地去除
            indirect_threat_base = P_opponent_has_spell_removal * 2.0  # →约0.8威胁
            # 修正：若对方场上也有场地魔法（C不自毁，条件为"没有场地魔法"非"没有己方场地魔法"）
            # C的存活依赖于双方任意一方维持场地→部分不可控→威胁修正×1.15
            if "没有场地魔法卡" in csd.condition_desc:
                indirect_threat_base *= 1.15
        else:
            P_opponent_has_removal = 0.35
            indirect_threat_base = P_opponent_has_removal * 2.5
        
        # can_be_prevented_by_player折扣：若玩家可主动维持条件（如放置场地魔法），
        # 则间接威胁部分可控→惩罚减轻
        if csd.can_be_prevented_by_player:
            indirect_threat_base *= 0.75
        
        # is_rule_destroy标志：规则破坏→不可代破、不可免疫→威胁值×1.3
        if csd.is_rule_destroy:
            indirect_threat_base *= 1.3
        
        indirect_removal_vul_penalty = min(2.5, indirect_threat_base)
    
    # === 最终自发离场脆弱性惩罚 ===
    self_departure_vul_penalty = wait_strategy_value × 3.0 + indirect_removal_vul_penalty  # 映射到VUL扣分
    # 上限2.5（不超过一次完整去除的等效扣分）
    self_departure_vul_penalty = min(2.5, self_departure_vul_penalty)
    
    return self_departure_vul_penalty
```

**自发离场脆弱性与其他VUL维度的关系**：
- 与stat_vul_penalty独立——战斗和自发离场是两个不同维度
- 与对手去除威胁互补——"等待策略"在对手无去除卡时最有效（免除去除卡的抽牌成本）
- 应用复合折扣 ×0.80（防止过度惩罚）：`vul_reduction_total = stat_vul_penalty + max(floodgate_flip_vul_penalty, self_departure_vul_penalty) × 0.80`
  - 取max而非加和：翻转脆弱性和自发离场脆弱性通常不共存（自发离场的卡不依赖翻转被动等待）

**示例（灵魂鸟神-彦孔雀，ATK=3000，ISD≈7~8，有SS_TOKEN死后遗产）**：
- wait_strategy_value = 0.75（结束阶段回手）× 0.75（高ATK加速去除需求）× 0.48（死后遗产折扣）= 0.27
- self_departure_vul_penalty = 0.27 × 3.0 = 0.81
- VUL = max(0, 10 - stat_vul_penalty(0) - 0.81 × 0.80) ≈ 9.35（轻微惩罚，因死后token部分弥补+高ATK强迫对手应对）

**示例（灵魂鸟-巫鹤，ATK=1500，ISD=10.0，无死后遗产）**：
- wait_strategy_value = 0.75（结束阶段回手）
- ATK=1500 → 恰在边界上，低ATK修正 atk_low_correction = 1.0 + (1500-1500)/1500×0.25 = 1.0（无修正）
- wait_strategy_value = 0.75 × 1.0 = 0.75
- self_departure_vul_penalty = 0.75 × 3.0 = 2.25（触及上限2.5，未突破）
- VUL = max(0, 10 - stat_vul_penalty(约0.3, ATK=1500中等) - 2.25 × 0.80) ≈ 10 - 0.3 - 1.80 = 7.90

**示例（灵魂鸟-忍鸦，ATK=0，ISD=10.0，无死后遗产）**：
- wait_strategy_value = 0.75（结束阶段回手）× 1.25（ATK=0低ATK修正）= 0.9375
- 对手几乎必定选择"直接战破这0攻怪"而非"等待结束阶段"，等待策略价值被显著高估
- self_departure_vul_penalty = 0.9375 × 3.0 = 2.8125 → 触及上限，截断为 2.5
- VUL = max(0, 10 - stat_vul_penalty(约1.2, ATK=0极弱) - 2.5 × 0.80) ≈ 10 - 1.2 - 2.0 = 6.80

```
total_threat = 0
for each O_j in O where O_j 具有去除/无效效果:
    threat_value = O_j 在 O 中的投入数 / deck_size × 5  # 起手期望遇到
    
    if C 不受 O_j 影响:
        threat_value *= 0
    elif C 有部分保护 (如仅 TARGET_IMMUNE 但 O_j 不取对象):
        threat_value *= 0.5
    
    # === 代破效果（DESTROY_SUBSTITUTE）的 VUL 修正（新增）===
    if C 有 DESTROY_SUBSTITUTE 原子 and O_j的去除是"破坏"类:
        remaining_uses = C的剩余代破次数（默认 = 素材数，新上场 = 2）
        if remaining_uses >= 1:
            threat_value *= 0.5  # 首次破坏被代破挡掉
    elif C 有 DESTROY_SUBSTITUTE 原子 and O_j的去除不是"破坏"类:
        pass  # 代破对非破坏去除无防护力
    
    # === P47新增·FIX-5·自愿牺牲VUL修正（self_sacrifice_vul_modifier）===
    # 当C的代破动作是"自身解放/送墓/除外"（即C主动离开场上以保护友军）时，
    # C的脆弱性因"自愿牺牲倾向"而获得正向修正——C不"怕"离开场上，
    # 牺牲甚至是一种战术优势（因可触发被解放/送墓/除外时的正面效果，形成因果链补偿）
    if C 有 DESTROY_SUBSTITUTE 原子 and C的代破子类型 in {DESTROY_SUBSTITUTE_SEND_SELF, DESTROY_SUBSTITUTE_TRIBUTE_SELF, DESTROY_SUBSTITUTE_BANISH_SELF}:
        # 检测是否存在因果链：代破动作(解放/送墓/除外) → 触发C的另一正面效果
        casual_chain_detected = False
        for other_effect in C.effects:
            if other_effect.id != sub_effect.id:  # 不同的效果
                # 代破用"解放"且另一效果触发条件为ON_TRIBUTED → 解放触发因果链
                if sub_atom.type == DESTROY_SUBSTITUTE_TRIBUTE_SELF and other_effect.trigger_condition == "ON_TRIBUTED":
                    casual_chain_detected = True
                # 代破用"送墓"且另一效果触发条件为ON_SENT_TO_GY → 送墓触发因果链
                if sub_atom.type == DESTROY_SUBSTITUTE_SEND_SELF and other_effect.trigger_condition in {"ON_SENT_TO_GY", "ON_DESTROYED"}:
                    casual_chain_detected = True
                # 代破用"除外"且另一效果触发条件为ON_BANISHED → 除外触发因果链
                if sub_atom.type == DESTROY_SUBSTITUTE_BANISH_SELF and other_effect.trigger_condition in {"ON_BANISHED", "ON_BANISHED_FROM_FIELD"}:
                    casual_chain_detected = True
        
        # 基础自愿牺牲修正：C不像通常怪兽那样"惧怕"从场上离开
        self_sacrifice_modifier = 0.30
        
        # 若存在因果链（代破→触发补偿），修正进一步增加——战术优势
        if casual_chain_detected:
            self_sacrifice_modifier += 0.20  # 总修正=0.50（因果链使牺牲变成"收益前奏"）
        
        # 修正应用：VUL上升（脆弱性降低），因为C的"在场存活意愿"与普通怪兽不同
        # C愿意离开场上→其留场价值不完全依赖于"避免被去除"
        self_sacrifice_vul_modifier = self_sacrifice_modifier
        # 注意：此修正是正向的——C的VUL因自我牺牲倾向而上升
        # VUL上升意味着C更"不怕"被去除（因为它本来就会为友军牺牲）
    else:
        self_sacrifice_vul_modifier = 0.0
    
    total_threat += threat_value

VUL = max(0, 10 - total_threat × 3)

# === P47新增·FIX-5·自愿牺牲VUL修正应用 ===
VUL += self_sacrifice_vul_modifier  # C因自愿牺牲倾向而获得正向VUL修正
VUL = min(10, VUL)  # 上限不超10

# === 链接状态生存力修正（P22新增）===
# 若链接怪兽在互相连接时获得保护效果，实际 VUL 应提高（生存力更强）
if is_link and has_co_linked_bonus:
    VUL += co_linked_survival_bonus × 1.5  # 上限约 +0.84，加成适度
    VUL = min(10, VUL)  # 上限不超 10

# === P55-FIX-1·共链接破坏间接威胁路径（Co-Link Disruption Threat）===
# 对于有条件性"连接状态"保护的链接怪兽，对手可通过破坏共链接关系
# 间接解除保护（而不需要直接对C使用去除卡）。
# 此威胁路径不同于removal_threat（直接去除C）和indirect_removal_threat
# （P50-FIX-2，通过去除条件依赖物间接消灭C）——
# 共链接破坏使C失去保护但仍留在场上（C本身未被消灭）。
#
# 三种破坏共链接的手段：
# (1) 去除/弹回/除外与C共链接的链接怪兽→C不再处于连接状态→保护消失
# (2) 在C的链接端召唤怪兽→改变共链接状态
# (3) 翻转与C共链接的怪兽→共链接状态取决于箭头指向区域中是否有表侧表示link怪兽
#
# 计算：co_link_disruption_threat
if is_link and C 有 conditional protection based on LINK_STATE:
    # === 确定C的保护是否依赖连接状态 ===
    protection_depends_on_link = False
    co_link_dependency_threshold = 0  # 破坏多少只共链接怪兽可解除保护
    
    for each effect in parsed_C.effects:
        # 检测PASSIVE保护效果中含LINK_STATE自身条件（路径B·P55-FIX-4）
        if effect.trigger_condition == PASSIVE:
            # 检测保护效果文本中"连接状态的这张卡"模式
            if "连接状态" in effect.effect_text and "这张卡" in effect.effect_text:
                protection_depends_on_link = True
                # 估算C与几只怪兽共链接
                # 基于link_arrow_count：平均共链接怪兽数 ≈ min(arrow_count/2, 2)
                if C.link_arrow_count >= 4:
                    expected_co_linked_partners = 2.0  # 4箭头→约2只共链接
                elif C.link_arrow_count >= 3:
                    expected_co_linked_partners = 1.5
                elif C.link_arrow_count >= 2:
                    expected_co_linked_partners = 1.0
                else:
                    expected_co_linked_partners = 0.5  # LINK-1几乎不共链接
                break
    
    if protection_depends_on_link:
        # === 共链接是单点故障吗？===
        # 若C仅与1只怪兽共链接→去除那一只即可解除保护→高威胁
        # 若与2只以上共链接→需去除至少ceil(N/2)+1只→中威胁
        if expected_co_linked_partners <= 1.0:
            co_link_is_single_point_of_failure = True
            co_link_dependency_weight = 0.80
        else:
            co_link_is_single_point_of_failure = False
            co_link_dependency_weight = 0.50
        
        # === 对手去除能力评估 ===
        # opponent_removal_density: 对手卡组中有去除效果的卡密度
        opponent_removal_density = estimate_opponent_removal_density(O)
        # 默认值≈0.35（现代游戏王环境中约35%的卡有去除/干扰能力）
        
        # === 共链接破坏威胁值 ===
        # P(linked): C处于连接状态的概率（从CoLinkModel取值·P55-ARCH-3）
        P_linked = estimate_P_linked(C, D)  # 见§3.4.7
        
        # 共链接破坏威胁 = 对手有去除能力 × 单点故障权重 × P(连接时保护有价值)
        co_link_disruption_threat = opponent_removal_density * co_link_dependency_weight * P_linked
        
        # 威胁值映射到VUL扣分
        co_link_disruption_vul_penalty = co_link_disruption_threat * 2.5  # 映射系数
        co_link_disruption_vul_penalty = min(2.0, co_link_disruption_vul_penalty)  # 上限2.0
        
        VUL -= co_link_disruption_vul_penalty  # 降低VUL得分（越脆弱得分越低）
        VUL = max(0, VUL)  # 下限不低0

# === 管弦乐琴共链接破坏威胁示例 ===
# Orcustrion: LINK-4, 4箭头, 保护依赖连接状态
# expected_co_linked_partners = 2.0（4箭头→约2只共链接怪兽）
# co_link_dependency_weight = 0.50（非单点故障，需去除至少2只）
# P_linked = 0.805（从CoLinkModel）
# opponent_removal_density = 0.35
# co_link_disruption_threat = 0.35 * 0.50 * 0.805 = 0.141
# co_link_disruption_vul_penalty = 0.141 * 2.5 = 0.352
# 影响：VUL被扣约-0.35（微小影响——共链接较稳健，4箭头提供冗余）
#
# 对比：若C是LINK-2且仅与1只共链接（single_point_of_failure）
# co_link_dependency_weight = 0.80→threat=0.35*0.80*0.805=0.225→penalty=0.563
# LINK-2的连接状态保护更脆弱（只需去除1只共链接怪兽即可解除）

# === 自身战力脆弱性修正（Stat-based Vulnerability, P0修复）===
# 低 ATK/DEF 的怪兽在实战中极易被战斗破坏，即使对手没有去除效果
# 此修正独立于对手去除密度，仅基于卡片自身数值评估"被战斗去除的风险"
if C.card_type == MONSTER:
    atk = C.atk if C.atk and C.atk != -1 else 0  # "?" ATK 按 0 处理
    defense = C.def if C.def and C.def != -1 else 0
    
    # **P30新增·ISSUE-2：PASSIVE ATK 增益纳入有效 ATK 计算**
    # 部分怪兽 base ATK=0 但有 PASSIVE 永续 ATK 增益（如超量怪兽"攻击力上升素材数量×X"），
    # 出场后实际 ATK 远高于 base。VUL 若仅看 base ATK 会严重高估战斗脆弱性。
    # 扫描 C 的 PASSIVE 效果（triggered_passive=False，trigger_condition==PASSIVE），
    # 若包含 ATK_GAIN_WHILE_ON_FIELD 原子，将预期 ATK 增益加到 base ATK 上再评估。
    # **初始值优先**：VUL 评估的是卡上场时的承受打击能力，应使用初始素材数×X
    # 而非期望素材数（后者已扣减效果消耗，适用于 ICP 而非 VUL）。
    effective_atk = atk
    for each effect in parsed_C.effects:
        if effect.trigger_condition == PASSIVE and not effect.triggered_passive:
            for each atom in effect.atoms:
                if atom.type == ATK_GAIN_WHILE_ON_FIELD:
                    # 若 atom 含初始素材估值（total_materials × gain_per_material），优先使用
                    if hasattr(atom, 'initial_atk_estimate') and atom.initial_atk_estimate is not None:
                        effective_atk += atom.initial_atk_estimate
                    elif atom.value is not None and atom.value > 0:
                        effective_atk += atom.value
                    elif atom.dynamic_atk_value_estimate is not None:
                        effective_atk += atom.dynamic_atk_value_estimate
    atk = effective_atk
    
    # **链接怪兽 DEF 守卫（P18修复）**：链接怪兽的 def 字段存储的是链接箭头位掩码（非守备力），链接怪兽不能转为守备表示，无"低 DEF 被战破"风险。跳过整个 stat_vul_penalty 计算
    is_link = (C.monster_type == LINK)
    
    if is_link:
        stat_vul_penalty = 0  # 链接怪兽跳过战斗脆弱性检查
        
        # === 链接状态对 VUL 的动态修正（P22新增）===
        # 链接怪兽的"互相连接/链接状态"影响其生存能力：
        # - 若 C 在互相连接时获得战斗保护（如 Knightmare Phoenix 的 BATTLE_DESTROY_IMMUNE）→ 处于互相连接时的生存力提升
        # - 若 C 在互相连接时获得取对象免疫 → 处于互相连接时的威胁降低
        # 此修正仅在评估对手 O 的去除能力时动态应用
        has_co_linked_bonus = False
        has_co_linked_battle_protect = False
        for each effect in parsed_C.effects:
            if effect.trigger_condition == PASSIVE:
                for each atom in effect.atoms or effect.extra_immunities:
                    if atom.scope_scopes_groups 含 SPATIAL=LINKED_ZONE 或 scope 含 "互相连接":
                        has_co_linked_bonus = True
                        if atom.type == BATTLE_DESTROY_IMMUNE or atom.extra_immunities 含 BATTLE_DESTROY_IMMUNE:
                            has_co_linked_battle_protect = True
        if has_co_linked_bonus:
            # 互相连接状态的存活概率折扣
            link_density = count_link_monsters_in_D(D) / max(len(D), 1)
            P_co_linked = min(0.70, 0.20 + link_density × 2.0)  # 范围 0.20~0.70
            # co_linked_survival_bonus：抵消部分 VUL 的威胁值
            co_linked_survival_bonus = P_co_linked × 0.8  # 上限 0.56
            if has_co_linked_battle_protect:
                co_linked_survival_bonus += P_co_linked × 0.3  # 战斗保护额外加成
            # 在 total_threat 计算后应用此加成（见下文 VUL 修正）
    else:
        # === P39-1修复·最优表示形式策略模型 ===
        # OCG规则 §4.2.3.1 允许玩家在通常召唤时选择攻击表示或里侧守备表示。
        # 理性的玩家会选择对自己最有利的表示形式：
        #   - 若 DEF > ATK → 选择守备表示，以 DEF 作为被战破的基准
        #   - 若 ATK > DEF → 选择攻击表示，以 ATK 作为被战破的基准（可同时主动攻击）
        # 因此，战斗脆弱性评估应基于 max(ATK, DEF) 而非仅 ATK。
        # 旧版仅基于 ATK 评估，导致高 DEF 低 ATK 的怪兽（如钢铁巨神像 ATK 1400/DEF 1800）
        # 被误判为极度战斗脆弱（stat_vul_penalty=2.5），实则可守备表示以 DEF 1800 阻挡多数下级攻击。
        
        # 确定最优表示形式下的有效战斗值
        optimal_battle_stat = max(atk, defense)  # P39-1：使用最优表示形式
        optimal_is_defense = (defense > atk)     # True=守备表示更优
        
        # 基于最优战斗值评估战斗脆弱性
        if optimal_battle_stat < 1000:
            stat_vul_penalty = 3.0  # 极脆弱：最优战斗值 < 1000
        elif optimal_battle_stat < 1500:
            stat_vul_penalty = 2.5  # 高脆弱：最优战斗值 1000~1500
        elif optimal_battle_stat < 2000:
            stat_vul_penalty = 1.5  # 中脆弱：最优战斗值 1500~2000
        elif optimal_battle_stat < 2500:
            stat_vul_penalty = 0.8  # 低脆弱：最优战斗值 2000~2500
        elif optimal_battle_stat < 3000:
            stat_vul_penalty = 0.3  # 很低脆弱：最优战斗值 2500~3000
        else:
            stat_vul_penalty = 0.0  # 最优战斗值 ≥ 3000，战斗几乎无威胁
        
        # P39-1补充：若选择守备表示（DEF > ATK），怪兽不能主动攻击，
        # 这是"守备优先策略"的机会成本，在 VUL 中体现为轻微的威胁折扣
        if optimal_is_defense:
            stat_vul_penalty *= 0.85  # 守备表示下无法反击，对手可从容处理
            stat_vul_penalty = 0.3  # 很低脆弱：ATK 2500~3000，仅上级/终端可战破
        else:
            stat_vul_penalty = 0.0  # ATK ≥ 3000，战斗几乎无威胁
        
        # DEF 的额外脆弱性（P39-1补充：已通过max(ATK,DEF)评估主战斗脆弱性，DEF附加检查仅当DEF<ATK且DEF<1500时适用——即"坏的情况"下被强制守备的风险）
        if not optimal_is_defense and defense > 0 and defense < 1500:
            # 玩家选择攻击表示因为ATK更高，但若被效果转为守备表示 → DEF暴露脆弱
            stat_vul_penalty += min(0.8, (1500 - defense) / 1500)  # 最多+0.8（折扣因只影响被强制转守的场景）
        elif optimal_is_defense:
            # 玩家已选择守备表示（DEF>ATK），DEF已在最优值中评估 → 无额外脆弱
            pass
        
        # 检查是否有战斗保护
        has_battle_protection = False
        # 检查参数化保护的额外免疫中是否包含 BATTLE_DESTROY_IMMUNE
        # (简化为: 有 PROTECTION 原子 且 effect_type == ALL_EFFECTS → 对战斗也有保护)
        if C 有 DESTROY_SUBSTITUTE 原子 且 代破覆盖战斗破坏:
            has_battle_protection = True
            stat_vul_penalty *= 0.3  # 代破可挡1次战斗破坏
        
        if not has_battle_protection:
            VUL = max(0, VUL - stat_vul_penalty)  # 降低VUL得分（越脆弱得分越低）

# === P39-1示例·钢铁巨神像 VUL 修正前后对比 ===
# 旧版（仅ATK 1400）：stat_vul_penalty = 2.5 → VUL被扣2.5分
# P39-1（max(1400,1800)=1800，守备表示）：stat_vul_penalty = 1.5 × 0.85 = 1.275 → VUL被扣1.28分
# 修复后VUL提升约1.22分——诚实反映了"DEF 1800守备表示可阻挡大多数下级攻击"的事实

# === P37新增·DEFENSIVE_BURDEN 对称维度 ===
# VUL 的 stat_vul_penalty 只扣不加（"你有多容易被解掉"），
# 缺少对称的正向评估——"对方需要花多少资源来解你"（Defensive Burden）。
# 高 ATK 怪兽迫使对方消耗效果去除资源而非仅靠战斗解场，这增加了对方的资源负担。
if C.card_type == MONSTER:
    effective_atk_for_burden = C.atk if C.atk and C.atk != -1 else 0
    
    # DEFENSIVE_BURDEN 评估（P39-1补充：基于最优战斗值评估防御负担）
    optimal_burden_stat = max(effective_atk_for_burden, defense if defense and defense != -1 else 0)
    if optimal_burden_stat >= 3000:
        defensive_burden_bonus = 2.0  # 对方必须用效果解（罕有怪兽能战破最优值3000+）
    elif optimal_burden_stat >= 2500:
        defensive_burden_bonus = 1.5  # 对方上级怪兽或效果才能解
    elif optimal_burden_stat >= 2000:
        defensive_burden_bonus = 0.8  # 对方需要中等ATK下级+可能的辅助才能战破
    elif effective_atk_for_burden >= 1500:
        defensive_burden_bonus = 0.3  # 常见下级可战破，防御负担低
    else:
        defensive_burden_bonus = 0.0  # ATK < 1500，战斗几乎无防御负担
    
    # DEF 防御价值附加：高 DEF 在守备表示下可阻挡攻击
    def_value = C.def if C.def and C.def != -1 else 0
    if def_value >= 2500:
        defensive_burden_bonus += 0.8  # DEF 屏障
    elif def_value >= 2000:
        defensive_burden_bonus += 0.4
    elif def_value >= 1500:
        defensive_burden_bonus += 0.1
    
    VUL = min(10, VUL + defensive_burden_bonus)  # 增加 VUL 得分（防御负担越大 VUL 越高）
    
    # 「逆转之女神」示例：ATK 1800 → burden=0.3, DEF 2000 → +0.4 → 总计 +0.7
    # 反映出此卡对对手构成一定的防御负担（需要2000+ ATK或效果才能解）

# === 条件性保护脆弱性修正（Conditional Protection Vulnerability，P29新增·缺口4修复）===
# 当 PASSIVE 保护效果依赖于可被破坏/移除的条件（如装备卡、指示物、另一张特定卡在场）时，
# 保护不是"始终在线"——对手可通过去除该条件来解除保护。框架默认 VUL 计算假设保护是
# 持续生效的（如"只要这张卡在场上表侧表示存在"），对此类条件性保护过高估了生存力。
# 此修正检测并折扣条件性保护的贡献。
conditional_protection_vul_penalty = 0.0
for each effect in parsed_C.effects:
    if effect.trigger_condition == PASSIVE and (effect 包含 PROTECTION 原子 or effect.extra_immunities 非空):
        # 检测保护是否依赖外部条件
        protection_conditional = False
        conditional_fragility = 1.0  # 1.0=无条件，<1.0=条件越脆弱折扣越重
        
        # 检测模式1：装备状态条件——保护以"有「XX」装备"为前提
        # 文本如"只要这张卡有「打火石」装备"
        if effect.condition_text 含 "有「" and "」装备" or effect.effect_text 含 "有「" and "」装备":
            protection_conditional = True
            # 对手去除该装备卡后保护消失
            # 装备卡是魔法卡，存在后场，对手有约30%概率能去除（旋风/宇宙旋风等常见）
            # 且装备卡可通过 EQUIP_TRANSFER 主动转移走（解除保护）
            conditional_fragility = 0.65  # 保护有效性仅65%（35%概率被解除）
        
        # 检测模式2：指示物条件——保护以"有X个指示物"为前提
        elif effect.condition_text 含 "指示物" and ("有" or "放置" or "搭载") 在 condition_text:
            protection_conditional = True
            # 指示物可被消耗或去除，比装备卡更脆弱
            if effect.condition_text 含 "魔力指示物" or "武士道指示物":
                conditional_fragility = 0.55  # 通用指示物更容易被消耗
            else:
                conditional_fragility = 0.70  # 专用指示物稳定一些
        
        # 检测模式3：另一张特定卡在场条件——保护以"场上有「XX」表侧表示存在"为前提
        elif effect.condition_text 含 "场上有表侧表示的「" or effect.condition_text 含 "场上有「" and "」存在":
            protection_conditional = True
            # 对手去除那张卡后保护消失
            # 若该卡是怪兽（可被战斗/效果破坏），脆弱性更高；若该卡是永续魔法（仅能被效果破坏），稍好一些
            referenced_card_name = 从 condition_text 提取「」中的卡名
            referenced_card = 查 cards.cdb 获取该卡类型
            if referenced_card 存在 and referenced_card.card_type == MONSTER:
                conditional_fragility = 0.50  # 怪兽更容易被去除
            else:
                conditional_fragility = 0.65  # 魔陷相对稳定
        
        # 检测模式4：特定怪兽卡类型在场条件
        elif effect.condition_text 含 "有X只以上" or effect.condition_text 含 "怪兽存在的场合":
            protection_conditional = True
            # 需要特定数量/种类的怪兽在场
            conditional_fragility = 0.75  # 场上有怪兽的存在性条件较容易满足但也可被去除
        
        if protection_conditional:
            # 对手每有一种可能去除该条件的手段，保护脆弱性就上升
            # 简单化处理：conditional_vul_adder = (1 - conditional_fragility) × 保护贡献的 ICP 分值
            # 保护贡献越高，条件性脆弱带来的 VUL 惩罚越重
            prot_icp_contribution = 该保护效果在 ICP 中的贡献（估计值，取 protection_score 分量）
            conditional_protection_vul_penalty += (1.0 - conditional_fragility) × prot_icp_contribution × 2.0

            # 特殊处理：若 C 有 EQUIP_TRANSFER 原子，说明装备卡可主动被转移走
            # 条件被自身效果主动解除的可能性应降低 VUL（因为玩家可控制时机）
            # 但若对手在玩家转移前先去除 → 仍有风险
            if C 的 atoms 中包含 EQUIP_TRANSFER:
                conditional_protection_vul_penalty *= 0.70  # 玩家可主动控制解除时机，减轻30%惩罚

# 应用条件性保护惩罚
if conditional_protection_vul_penalty > 0:
    VUL = max(0, VUL - conditional_protection_vul_penalty)  # 条件性保护使VUL下降

# === 触发条件脆弱性（Trigger Condition Vulnerability，P17修复）===
# 对于依赖事件触发的效果（如"同调召唤成功时从手卡特召"），
# 该卡在手卡等待触发窗口期间可能被对手干扰（手牌破坏、丢弃、除外等）
if C 的有效果的 trigger_condition in {ON_SYNCHRO_SUMMON, ON_FUSION_SUMMON, ON_XYZ_SUMMON, ON_LINK_SUMMON, ON_RITUAL_SUMMON, ON_PENDULUM_SUMMON, ON_SPECIAL_SUMMON}:
    # 在手卡等待触发窗口时被意外消耗的风险
    hand_wait_vul = 0
    for each O_j in O where O_j 具有"丢弃对方手卡"/"确认对方手卡并选1张丢弃"/"随机丢弃"等手牌破坏效果:
        threat_val = O_j 在 O 中的投入数 / deck_size × 5
        hand_wait_vul += threat_val
    
    # 窗口存活概率折扣
    window_survival = 0.85  # 默认窗口大概率能存活到事件发生
    if C的触发事件是 ON_RITUAL_SUMMON:  # 仪式召唤窗口最窄
        window_survival = 0.70
    elif C的触发事件是 ON_SYNCHRO_SUMMON:
        window_survival = 0.80
    
    # 触发条件脆弱性 = 手牌破坏风险 + 窗口存活折扣
    trigger_vul_penalty = hand_wait_vul * 1.5 + (1 - window_survival) * 2.0
    VUL = max(0, VUL - trigger_vul_penalty)

# === 陷阱卡后场存活脆弱性（Trap Backrow Survival Vulnerability）===
# 陷阱卡在发动前需盖放在场上至少一个回合，此间面临被对方魔陷破坏的风险
# 此脆弱性仅在 card_type == TRAP 时适用（魔法卡直接从手卡发动，不面临盖放被拆的风险）
if C.card_type == TRAP:
    backrow_threat = 0
    for each O_j in O where O_j 具有"破坏场上的魔法·陷阱卡"或"除外场上的魔法·陷阱卡"效果:
        threat_val = O_j 在 O 中的投入数 / deck_size × 5
        # 根据去除卡的类型调整威胁值
        if O_j 的效果是"选场上1张魔法·陷阱卡破坏"（单点去除）:
            threat_val *= 1.0
        elif O_j 的效果是"对方场上的魔法·陷阱卡全部破坏"（群体去除）:
            threat_val *= 1.5
        elif O_j 的效果是"选场上1张卡里侧表示除外"（非破坏去除）:
            threat_val *= 1.3
        elif O_j 的效果是"场上1张魔法·陷阱卡回到持有者手卡"（弹回风）:
            threat_val *= 0.8  # 可重新盖放，威胁较小
        # 若陷阱卡为反击陷阱（spell_speed=3），可连锁去除发动
        if C.trap_type == COUNTER:
            threat_val *= 0.3
        elif C.trap_type == CONTINUOUS:
            threat_val *= 0.8
        # 窄窗口陷阱（如仅伤害步骤可发动）存活概率更低
        if C 有 trigger_constraint == OPPONENT_TURN and C.trigger_condition == ON_DAMAGE_STEP:
            threat_val *= 1.3
        backrow_threat += threat_val
    VUL = max(0, VUL - backrow_threat × 2)
```

**Spell Speed 层级压制（陷阱卡对反击陷阱）**：

陷阱卡的 Spell Speed=2，反击陷阱的 Spell Speed=3。当对手有反击陷阱（如"神之宣告"）时，陷阱卡无法连锁反击陷阱、只能被无效。此层级差在 §6.1 DB 中独立评估：若 C 无 is_negation_immune 或"不能对应这张卡的发动把效果发动"等保护声明，则对反击陷阱的 bypass_value 默认为 0（完全无法自卫）。具体见 §6.1 的 bypass_value 评估表。

### 6.4 MAT 环境修正因子与聚合

**P38新增·I4修复/P39-6增强：zero_self_restriction_env_factor（零自肃环境溢价）**

通常怪兽没有效果的特性在对局中是一个环境依赖的变量——在"技能抽取"类环境中它是优势，在正常环境中它是非适用性（中性）。此因子将旧版ICP中的硬编码加分移至对局相性维度，只有在检测到环境条件时才启用。

**P39-6修复**：旧版使用绝对阈值（≥2张/≥4张），导致对手有1张无效卡时（如只有1张"无限泡影"）完全不加分——但这1张无效卡面对通常怪兽就是100%的"废牌"。P39-6改用概率期望模型：只要对手有≥1张效果无效化卡就产生防御贡献，贡献量与对手卡组中无效卡的比例成正比。

```
zero_self_restriction_env_factor = 0.0
if C.monster_type == NORMAL:
    # P39-6：概率期望替代绝对阈值
    negate_cards_in_O = count_cards_with_negate_effect(O)
    if negate_cards_in_O >= 1:
        # 对手每有1张无效卡，对通常怪兽而言就是1张"废牌"
        # 贡献量 = 无效卡占比 × 期望起手出现数 × 单卡废牌价值
        negate_ratio = negate_cards_in_O / max(len(O), 1)
        expected_in_hand = min(1.0, negate_cards_in_O * 5 / max(len(O), 1))  # 起手5张期望遇到
        # 每张废牌的防御价值约0.15（使对手手牌质量下降的边际贡献）
        zero_self_restriction_env_factor = expected_in_hand * negate_cards_in_O * 0.15
        # 上限0.6（对手卡组约1/3都是无效卡时）
        zero_self_restriction_env_factor = min(0.6, zero_self_restriction_env_factor)
        # 示例：O=40张，3张无效卡 → expected=0.375, factor=0.375×3×0.15=0.169
        # 示例：O=40张，6张无效卡（重坑卡组）→ expected=0.75→clamp→0.6, factor=0.6
    else:
        # 对手没有任何效果无效化卡——"无效果"是中性属性，无加分
        zero_self_restriction_env_factor = 0.0
```

此因子的设计哲学：(1) 仅在"无效果"特性确实产生游戏内优势时才加分；(2) 加分幅度与对手干扰卡密度正相关；(3) 不影响ICP（单卡自身强度），仅影响MAT（对局相性）。

**MAT 聚合**：

```
MAT = clamp(
    0.35 × DB
    + 0.35 × OBB
    + 0.30 × VUL
    + zero_self_restriction_env_factor   # P38新增·I4修复：通常怪兽的环境适应性修正
    , 0, 10
)
```

---

**注意：ICP_raw 中已包含 `Σ(cost_atom.value)`（费用原子通常为负值），即费用已在分子中被扣分。为避免双重扣分，`raw_cost` 的分母中只计入 ICP 中未直接体现的成本。**

## 七、D₅：性价比（Efficiency, EFF）

```
# ICP_raw 中已扣费用（cost_atom 为负值），需从分母中剔除以避免双重扣分
# 以下是在 ICP_raw 中已体现的费用类型（已在 §3.2.2 中作为 cost_atom 扣分）：
#   COST_DISCARD, COST_TRIBUTE, COST_LP, COST_DESTROY_SELF, COST_BANISH_SELF,
#   COST_DETACH_XYZ_MATERIAL 等（全部 §3.2.2 O 节枚举的费用类型）
# 以下是在 ICP_raw 中未体现的成本（需在分母中体现）：
#   - 通召权占用（requires_normal_summon）
#   - 自肃惩罚（lock_penalty_normalized）
#   - 基础卡位机会成本（1 张卡位）

ICP_raw_ex_cost = ICP_raw - Σ(cost_atom.value)  # 剔除已在 ICP 中扣分的费用

raw_benefit = ICP_raw_ex_cost  # 使用剔除费用后的纯收益作为分子

# === 延迟收益折现（P13修复）===
# 当卡片的主要正收益来自延迟效果（如遗言/复合延迟触发/结束阶段触发），
# 其收益的实际价值低于立即生效的效果。引入延迟折现因子：
delay_discount = 1.0
for each effect in parsed_C.effects:
    if effect.trigger_condition == AUTO_APPLY_FLAG_THEN_TRIGGER:
        delay_discount = min(delay_discount, 0.85)  # 延迟1回合触发
    if effect.trigger_condition in {ON_SENT_TO_GY, ON_DESTROYED, ON_BANISHED, ON_LEAVE_FIELD, ON_TRIBUTED}:
        # 遗言类触发：需要等待离场事件发生
        delay_discount = min(delay_discount, 0.90)  # 轻微折扣
    if effect.trigger_condition == ON_END_PHASE and effect 的触发需要前置事件（如送墓标记）:
        delay_discount = min(delay_discount, 0.85)

raw_benefit *= delay_discount  # 对包含延迟收益的卡的整体收益打折

raw_cost = 1  # 基础机会成本（1 张卡位）
    + (1.0 if C.requires_normal_summon else 0)  # 通召权占用
    # === P52-FIX-5·conditional_cost_penalty（成本可实现性折扣·EFF分母）===
    # 核心洞察："从手卡丢弃1张卡"的成本几乎总是可支付的（手上有卡即可），
    # 而"从场上送1张特定类型的卡"的成本不是随时可支付的（需要场上恰好有且愿意牺牲）。
    # 后者的成本在EFF中应有更大的分母权重。
    #
    # conditional_cost_penalty = Σ(cost_effective × (1 - availability_factor))
    # 其中availability_factor从CostAtom.scope_constraints（§3.2.2 P52-FIX-3/10）计算
    + (calculate_conditional_cost_penalty(C, D))
    # === P50-FIX-4·summon_rule_cost（SUMMON_RULE的成本参与EFF计算）===
    # SUMMON_RULE中的资源消耗（如"从手卡·卡组把1只「究极宝玉神 虹龙」除外"）
    # 不再被完全排除——其cost纳入EFF分母，反映"出场代价"
    + (calculate_summon_rule_cost(C, D) if C有SUMMON_RULE且含资源成本 else 0)
    # === 通召权判定修正（P15修复）===
    # 灵摆怪兽可通过放置到灵摆区出场（不占通召权），故 requires_normal_summon = False
    # 若有 IGNITION_FROM_HAND / SS_SELF_FROM_HAND / PENDULUM_PLACEMENT 中任一 → False
    + lock_penalty_normalized  # 来自 4.3 的自肃惩罚，归一化到 0~3
    + (0.5 if C.is_one_time_use else 0)  # 一次性使用机会成本
    + trap_retention_cost  # 陷阱卡手卡留存成本（见下）
    + monster_hand_retention_cost  # 怪兽手卡留存成本（P17修复，见下）
    # === P37新增·显式祭品成本 ===
    + tribute_cost_for_normal_summon  # 通常召唤所需的祭品成本（见下）
    # === P40新增·通常怪兽stat_opportunity_cost（P40-2修复·EFF区分度）===
    # Lv1~4通常怪兽的raw_cost恒为2.0（1卡位+1通召权），导致EFF与ICP值完全共线。
    # 此修复引入"stat机会成本"——用同一张卡位和通召权召唤500 ATK的怪兽，
    # 机会成本远高于召唤2000 ATK的怪兽（这笔通召权"本可以"用于更强者）。
    # 仅对通常怪兽生效（效果怪兽有效果加分，不适用此惩罚）。
    + (calculate_stat_opportunity_cost(C) if C.monster_type == NORMAL and C.requires_normal_summon and C.level <= 4 else 0)
    # === 额外卡组卡位成本（P22修复·泛用性分化）===
    # 额外卡组上限 15 张，每个卡位竞争激烈。主卡组上限 40~60 张（1额外卡位≈2.5主卡位）
    # P22修复：根据素材泛用性区分卡位成本——泛用额外怪兽（多卡组可用）的机会成本低于专用件
    + (calculate_extra_deck_slot_cost(C) if C.card_type == MONSTER and C.monster_type in {FUSION, SYNCHRO, XYZ, LINK} and C 作为额外卡组怪兽投入 else 0)

```

**conditional_cost_penalty计算函数（P52新增·FIX-5）**：
```python
def calculate_conditional_cost_penalty(C, D):
    """
    计算cost动作的"条件可实现性惩罚"——反映成本不是随时可支付的额外经济代价。
    对cost_effective乘以(1 - availability_factor)后求和，加入EFF分母。
    
    板块轰击者示例：cost是送永续魔陷，availability_factor取决于D中永续魔陷密度。
    若D中仅2张永续魔陷→availability≈0.35→conditional_cost_penalty≈2.0×(1-0.35)=1.3。
    EFF分母增加1.3，正确反映"需前置条件的成本比无条件成本更贵"的经济事实。
    """
    total_penalty = 0.0
    for each effect in C.effects:
        for each cost_atom in effect.costs:
            base_cost = abs(cost_atom.value)  # 取绝对值（cost_atom.value为负数）
            
            # 获取availability_factor
            availability = cost_atom.availability_factor
            if availability is None:
                # 从scope_constraints估算
                availability = estimate_cost_availability(cost_atom, D)
            
            # 条件性惩罚：成本×(不出现在场的概率)
            conditional_penalty = base_cost * (1.0 - availability)
            
            # synergy_rebate折扣：若成本可触发TI价值（§5.2 cost TI bridge）
            synergy_rebate = cost_atom.synergy_rebate if cost_atom.synergy_rebate else 0.0
            conditional_penalty *= (1.0 - synergy_rebate * 0.5)  # synergy减轻50%的条件惩罚
            
            total_penalty += conditional_penalty
    
    return total_penalty

def estimate_cost_availability(cost_atom, D):
    """从scope_constraints估算成本目标的可得性"""
    if cost_atom.scope_constraints is None or len(cost_atom.scope_constraints) == 0:
        # 无scope约束→总是可支付（如COST_DISCARD：只要手上有卡→availability=1.0）
        return 1.0
    
    # 对每个scope条件估算场上存在概率
    availability = 1.0
    for scope in cost_atom.scope_constraints:
        scope_availability = estimate_scope_field_availability(scope, D)
        availability *= scope_availability
    
    # 示例：表侧永续魔陷+自己场上→0.6×0.9=0.54
    # 若D中永续魔陷密度高→上调至0.80
    if cost_atom.type == COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY:
        continuous_count = count_cards_by_type(D, [CONTINUOUS_SPELL, CONTINUOUS_TRAP])
        if continuous_count >= 7:
            availability = min(0.95, availability * 1.5)
        elif continuous_count >= 4:
            availability = min(0.90, availability * 1.3)
    
    return min(0.95, max(0.10, availability))
```

**额外卡组卡位成本计算函数（P22新增）**：
```
def calculate_extra_deck_slot_cost(C):
    """根据素材泛用性区分额外卡组卡位成本"""
    spec = C.material_requirement.specificity if C.material_requirement else 0.5
    
    # 泛用性等级判定
    if spec >= 0.80:
        # 极高泛用（任意怪兽×N，如"怪兽2只"的 Link-2）→ 多卡组可带，卡位竞争压力小
        slot_cost = 0.30
    elif spec >= 0.60:
        # 高泛用（轻度约束，如"卡名不同的怪兽2只"、"效果怪兽2只"）→ 多数卡组可带
        slot_cost = 0.40
    elif spec >= 0.40:
        # 中等泛用（种族/属性约束，如"龙族怪兽2只"）→ 同类卡组可带
        slot_cost = 0.50
    elif spec >= 0.20:
        # 低泛用（字段约束，如"「梦幻崩影」怪兽2只"）→ 仅特定字段卡组可带
        slot_cost = 0.60
    else:
        # 极低泛用（精确卡名+其他苛刻约束）→ 几乎仅此卡组能用
        slot_cost = 0.70
    
    return slot_cost

**stat_opportunity_cost（P40-2新增·EFF区分度修复）**：

Lv1~4通常怪兽在EFF维度中的统一raw_cost=2.0导致性价比评分与ICP完全共线——
"基因狼人"(ATK 2000)和"白骨"(ATK 300)在EFF上获得相同的2.0分母，
但实际上前者"更值"：用同样的通召权+卡位换来更高战力。

此因子通过量化"ATK低于同等级期望的程度"来差异化机会成本：

```
def calculate_stat_opportunity_cost(C):
    """计算通常怪兽的stat机会成本——用低ATK怪兽占通召权的机会损失"""
    if C.monster_type != NORMAL:
        return 0.0
    
    # 从 §3.2.1 X 的统计基线获取同等级期望ATK
    expected_atk = expected_ATK_for_level.get(C.level, 1700)
    expected_def = expected_DEF_for_level.get(C.level, 1400)
    
    # ATK偏离度（负值=低于期望，代表机会成本）
    atk_gap = max(0, expected_atk - C.atk) / max(expected_atk, 1)
    # DEF偏离度（负值=低于期望）
    def_gap = max(0, expected_def - C.def) / max(expected_def, 1)
    
    # 加权综合机会成本（ATK权重0.7·DEF权重0.3，因攻击表示更常见）
    composite_gap = 0.7 * atk_gap + 0.3 * def_gap
    
    # 映射到0~0.8的额外cost（上限防止极端惩罚）
    stat_opportunity_cost = min(0.8, composite_gap * 1.0)
    
    return stat_opportunity_cost
```

**「杀人蜂」P40示例**：ATK 1200 / DEF 1000 / Lv4，期望ATK=1700/DEF=1400：
- atk_gap = (1700-1200)/1700 = 0.294
- def_gap = (1400-1000)/1400 = 0.286
- composite_gap = 0.7×0.294 + 0.3×0.286 = 0.291
- stat_opportunity_cost = 0.291
- raw_cost = 2.0 + 0.291 = 2.291（旧版=2.0）
- EFF = clamp(3.942 / 2.291 × 2, 0, 10) = 3.44（旧版=3.942）
- → EFF与ICP产生区分度（3.44 vs 3.94），反映"用通召权召1200不如召1700"的机会成本

**「基因狼人」示例**：ATK 2000 / DEF 100 / Lv4，期望ATK=1700/DEF=1400：
- atk_gap = max(0, 1700-2000)/1700 = 0（高于期望，无机会成本）
- def_gap = (1400-100)/1400 = 0.929
- composite_gap = 0.7×0 + 0.3×0.929 = 0.279
- stat_opportunity_cost = 0.279
- raw_cost = 2.0 + 0.279 = 2.279
- 尽管DEF极低，但ATK超期望→机会成本主要由DEF拖累，EFF仍略低于ICP

**设计说明**：(1) 仅对通常怪兽生效——效果怪兽有效果加分，其"值不值得带"由效果价值主导；(2) 上限0.8防止Lv1/0 ATK怪兽被极端惩罚（如"白骨"ATK 300→gap=0.824→clamp→0.8，EFF仍能保持非零）；(3) 与ISD的low_value_discount（§4.1.1）互补——ISD回答"能不能出"，EFF回答"值不值得出"。

**tribute_cost_for_normal_summon（P37新增·通常怪兽覆盖修复）**：

祭品成本是显式的资源消耗——用于通常召唤的祭品怪兽是 D 中的另一张卡，消耗它是实实在在的资源损失。此成本独立于 ISD（ISD 衡量"能否出场"，EFF 衡量"出场代价与收益比"）：

```
tribute_cost_for_normal_summon = 0
if C.card_type == MONSTER and C.requires_normal_summon and not C.monster_type == LINK:
    if C.level >= 10:
        tribute_cost_for_normal_summon = 3.0  # 需要 3 只祭品（神属性）
    elif C.level >= 7:
        tribute_cost_for_normal_summon = 2.0  # 需要 2 只祭品
    elif C.level >= 5:
        tribute_cost_for_normal_summon = 1.0  # 需要 1 只祭品
    else:
        tribute_cost_for_normal_summon = 0    # Lv1~4，无需祭品
    
    # 若有祭品倍化效果（USE_FACILITATION / TRIBUTE_SUBSTITUTE_DOUBLE）→ 成本减半
    if C 有 TRIBUTE_SUBSTITUTE_DOUBLE 原子:
        tribute_cost_for_normal_summon *= 0.5
```

对「逆转之女神」(Lv6)：tribute_cost_for_normal_summon = 1.0
raw_cost = 1(卡位) + 1(通召权) + 1.0(祭品成本) = 3.0
EFF = clamp(raw_benefit / 3.0 × 2, 0, 10)

EFF = clamp(raw_benefit / max(raw_cost, 0.1) × 2, 0, 10)
```

分母 + 0.1 防除零。

**P50-FIX-4·calculate_summon_rule_cost（SUMMON_RULE成本函数）**：
```
def calculate_summon_rule_cost(C, D):
    """计算SUMMON_RULE中资源消耗的EFF成本。与cost_atom体系并轨。"""
    cost = 0.0
    sr_text = extract_summon_rule_text(C)
    # 模式1："从手卡·卡组把1只「XX」除外"→COST_BANISH_FROM_DECK_NAMED
    if re.search(r'从(?:手卡·卡组|卡组)把(\d+)只「([^」]+)」除外', sr_text):
        card_name = re.search(r'「([^」]+)」', sr_text).group(1)
        target_count = sum(1 for card in D if card.name == card_name)
        if target_count == 0: cost += 5.0  # 无法出场——极端成本
        elif target_count == 1: cost += 3.5  # 永久损失唯一一张
        else: cost += 2.0  # 有备份——成本降低
    # 模式2："从手卡把1只「XX」送去墓地"
    if re.search(r'从手卡把(\d+)只「([^」]+)」送去墓地', sr_text):
        cost += 2.0
    # 模式3："把自己墓地X只「XX」除外"
    if re.search(r'把自己墓地的.{0,10}「([^」]+)」除外', sr_text):
        cost += 1.5
    return cost
```

**trap_retention_cost（陷阱卡手卡留存成本）定义**：

```
trap_retention_cost = 0
if C.card_type == TRAP:
    # 基础留存成本：陷阱卡不能立即生效，需盖放一回合（占用1手卡+1魔陷区）
    trap_retention_cost = 0.3
    
    # 若陷阱卡发动窗口极窄（如 ON_DAMAGE_STEP），留存期更长，不确定性更大
    if C.trigger_condition == ON_DAMAGE_STEP:
        trap_retention_cost += 0.2
    if C.trigger_condition == ON_BATTLE_PHASE:
        trap_retention_cost += 0.1
    
    # 若陷阱卡有 OPPONENT_TURN 约束，留存窗口跨越我方回合结束+对方回合前半部分
    if C 有 trigger_constraint == OPPONENT_TURN:
        trap_retention_cost += 0.1
    
    # 若陷阱卡为反击陷阱（spell_speed=3），可连锁对方旋风等去除卡发动，留存成本低
    if C.trap_type == COUNTER:
        trap_retention_cost *= 0.3
    
    # 若陷阱卡有"可以从手卡发动"，不留存期，成本归零
    if C 有"可以从手卡发动":
        trap_retention_cost = 0
```

**monster_hand_retention_cost（怪兽手卡留存成本，P17修复）定义**：

事件触发型怪兽卡在手卡等待触发窗口期间有隐性留存成本——占用一张手卡位置、面临被丢弃/除外/返回卡组的风险、收益延迟。这些成本在旧版中仅对陷阱卡有 trap_retention_cost 概念，但触发型怪兽面临同样的等待风险：

```
monster_hand_retention_cost = 0
if C.card_type == MONSTER:
    # 仅对事件触发型怪兽计入手卡留存成本（起动型怪兽可主动发动，不等事件）
    for each effect in C.effects:
        if effect.trigger_condition in {ON_SYNCHRO_SUMMON, ON_FUSION_SUMMON, ON_XYZ_SUMMON,
                                         ON_LINK_SUMMON, ON_RITUAL_SUMMON, ON_PENDULUM_SUMMON,
                                         ON_SPECIAL_SUMMON, ON_SUMMON}:
            # 触发窗口窄的 → 留存期长 → 成本高
            if effect.trigger_condition in {ON_RITUAL_SUMMON}:
                monster_hand_retention_cost += 0.50  # 仪式召唤窗口最窄，等待最长
            elif effect.trigger_condition in {ON_SYNCHRO_SUMMON, ON_FUSION_SUMMON}:
                monster_hand_retention_cost += 0.35  # 同调/融合窗口较窄
            elif effect.trigger_condition in {ON_XYZ_SUMMON, ON_PENDULUM_SUMMON}:
                monster_hand_retention_cost += 0.25  # 超量/灵摆窗口中等
            elif effect.trigger_condition in {ON_LINK_SUMMON}:
                monster_hand_retention_cost += 0.15  # 链接召唤窗口较宽
            elif effect.trigger_condition == ON_SPECIAL_SUMMON:
                monster_hand_retention_cost += 0.10  # 泛用特召，最容易触发
            
            # "时"（WHEN）触发词 → 可能卡时点 → 留存期更长
            if effect.timing_word == WHEN:
                monster_hand_retention_cost += 0.10
    
    # 若怪兽同时有 IGNITION_FROM_HAND → 可主动出场，留存成本归零
    if C 有 IGNITION_FROM_HAND or C 有 SS_SELF_FROM_HAND 且该效果非事件触发:
        monster_hand_retention_cost = 0
```

---

## 八、Combo 发现机制（因果图搜索）

### 8.1 因果图构建

对每张卡 A 提取：
- `Input(A)` = {召唤条件, 发动条件, 费用需求} 的量化表示
- `Output(A)` = {特召了什么, 检索了什么, 送墓了什么, 堆了什么}

若 `Output(A)` 满足 `Input(B)` 的某个要素 → 建立有向边 A→B。

**陷阱卡/魔法卡特有的 Input/Output 扩展**：

陷阱卡和魔法卡在因果图中的角色与怪兽卡不同——它们不占怪兽区、不参与同调/超量等召唤方式，但其发动条件和效果产出同样影响场面状态。以下为陷阱卡/魔法卡特化定义：

```
TrapInput(card) = {
    requires_set: bool,                  # 陷阱卡需盖放一回合（通常陷阱=True，可从手卡发动=False）
    requires_opponent_turn: bool,        # 是否仅对方回合可发动
    requires_battle_phase: bool,         # 是否需战斗阶段/伤害步骤
    requires_damage_step: bool,          # 是否需伤害步骤（子阶段③更窄）
    requires_attack_target: bool,        # 是否需被选择为攻击对象（如"自己场上的怪兽被选择为攻击对象时"）
    requires_empty_field: bool,          # 是否需空场条件
    requires_specific_on_field: str|None, # 需场上存在特定卡
    requires_lp_condition: str|None,     # LP条件（如"自己基本分比对方少"）
}

TrapOutput(card) = {
    damage_prevented: int,               # 免除的战斗伤害期望值
    cards_recovered: int,                # 回收卡数
    cards_destroyed: int,               # 破坏卡数
    cards_banished: int,                # 除外卡数
    cards_negated: int,                 # 无效卡数
    lp_change: int,                     # LP变化
    protection_granted: List[str],      # 赋予的抗性
    battle_position_change: str | None, # 表示形式变更
}
```

因果边建立规则（陷阱卡）：
- `TrapOutput` 的回收/特召产出满足某怪兽的 `Input` 条件 → 有向边 Trap→Monster
- 某怪兽/魔法卡的检索/回收效果能使陷阱卡从卡组加入手卡或从墓地盖放 → 有向边 Monster→Trap
- 陷阱卡的阻抗效果（NEGATE/REMOVAL）能直接削弱对手场面 → 在 Combo 搜索中计为"阻抗提供"而非"展开步骤"，不产生向己方场的边

因果边建立规则（魔法卡）：
- 魔法卡从手卡直接发动后送入墓地（通常/速攻/仪式）→ 状态变化记为一次性边
- 永续魔法/永续陷阱装备魔法留在场上 → 可被后续步骤的卡利用（如"把场上1张表侧表示的魔法卡送去墓地发动"）

**Input/Output 的具体表示**：

```
Input(card) = {
    requires_empty_field: bool,           # 是否需要空场
    requires_monster_on_field: str|None,  # 需要场上有什么怪兽（字段/种族/属性）
    requires_cards_in_hand: int,          # 需要手卡数（含自身）
    requires_cards_in_GY: int,            # 需要墓地卡数
    requires_cards_banished: int,         # 需要除外卡数
    requires_lp_threshold: int,           # LP 门槛
    requires_normal_summon: bool,         # 是否需要通召
    requires_specific_in_GY: str|None,    # 墓地需要特定卡名
    requires_discard: int,                # 需要丢弃手卡数
    requires_tribute: int,                # 需要解放怪兽数
}

Output(card) = {
    monsters_summoned: int,               # 召唤了几只怪兽
    specific_monsters: List[str],         # 召唤的具体卡名/字段
    tokens_generated: int,                # 衍生物数
    cards_sent_to_GY: int,               # 送墓卡数
    cards_banished: int,                 # 除外卡数
    cards_added_to_hand: int,            # 加入手卡数
    cards_drawn: int,                    # 抽卡数
    # === 软效果（新增，用于因果图中非标准输出的追踪） ===
    atk_change: dict,                    # ATK变化 {target_scope: str, delta: int, is_permanent: bool}
    def_change: dict,                    # DEF变化 {target_scope: str, delta: int, is_permanent: bool}
    attribute_change: str | None,        # 属性赋予/变更效果
    race_change: str | None,             # 种族变更效果
    battle_position_change: str | None,  # 表示形式变更（"守备表示" / "攻击表示" / "里侧守备表示"）
    level_change: dict | None,           # 等级变更 {target_scope, delta}
    negate_applied: bool,                # 是否有无效效果施加在场上
    protection_granted: List[str],       # 赋予的抗性类型列表
    lp_change: int,                      # LP变化量（正=回复，负=伤害）
    control_transfer: str | None,        # 控制权转移（"give" / "take"）
    # === 灵摆召唤相关信号（P12修复）===
    pendulum_scale_set: int | None,      # 放置到灵摆区的刻度值（若此卡放置到灵摆区）
    pendulum_summon_enabled: bool,       # 此卡在场是否启用灵摆召唤（需两张刻度卡同时就位）
    pendulum_scale_zone_used: bool,      # 是否占用了灵摆区槽位
}
```

### 8.2 状态空间搜索

```
State = {
    hand: List[Card],           # 手卡
    field: List[Card],          # 场上怪兽
    spell_trap_zone: List[Card],# 魔陷区
    GY: List[Card],            # 墓地
    banished: List[Card],      # 除外
    deck: List[Card],          # 卡组（剩余）
    extra_deck: List[Card],    # 额外卡组
    LP: int,                   # 基本分
    normal_summon_used: bool,  # 通召已使用？
    phase: Enum,               # 当前阶段
}

InitialState = {
    hand: random_sample(D, 5),  # 起手5张
    deck: D - hand,
    field: [],
    GY: [],
    banished: [],
    extra_deck: D中额外卡组卡,
    LP: 8000,
    normal_summon_used: False,
    phase: MAIN_PHASE_1,
}

GoalState = 场上有效阻抗 ≥ 2（有 Quick Effect + 去除/无效能力的怪兽 ≥ 2）
```

使用 BFS 搜索，最大深度 = 8（一般 combo 不超过 8 步）。

**剪枝策略**：
1. 只考虑"可检索"的起手（起手中至少要有 Starter 或被检索卡能搜出来的 Starter）
2. 若某状态重复出现，停止扩展
3. 超过 3 张特定卡的需求（非泛用卡）→ 剪枝（不稳定 combo）

### 8.3 Combo 评分

对每条 viable combo 路径：

```
combo_score = path_consistency × end_board_quality

path_consistency = Π_{step}(probability of having required card at that step)

end_board_quality = Σ(终场怪兽的 ICP 中 DP 子维度分 + 阻抗值)
```

Combo 发现的结果会**回补**到 D₃（SYN）中：若 C 出现在高评分的 combo 路径中作为关键节点 → C 的 SYN 获得额外 bonus。

若 combo 搜索时间过长（> 1 秒），则跳过 combo 发现，仅使用 5.1~5.6 的静态分析。

---

## 九、边界情况穷举

### 9.1 "离场"的完整穷举

| # | 离场情形 | 中文文本关键词 | 是否计入"离场" | 特殊说明 |
|---|---------|-------------|-------------|---------|
| 1 | 被战斗破坏 | "被战斗破坏" | 是 | 送墓/除外（如有 macro cosmos） |
| 2 | 被效果破坏 | "被效果破坏" | 是 | |
| 3 | 被效果直接送墓 | "送去墓地"（非破坏） | 是 | |
| 4 | 被除外 | "除外" | 是 | |
| 5 | 回到手卡 | "回到手卡" | 是 | |
| 6 | 回到卡组 | "回到卡组" | 是 | |
| 7 | 回到额外卡组 | "回到额外卡组" | 是（对额外怪兽） | |
| 8 | 被解放 | "解放" | 是 | |
| 9 | 作为同调素材 | "作为同调素材送去墓地" | 是 | |
| 10 | 作为链接素材 | "作为链接素材送去墓地" | 是 | |
| 11 | 作为融合素材代用 | "作为融合素材" | 视情况 | 场上送墓/除外 → 是；回卡组/除外 → 是 |
| 12 | 超量素材被取除 | "把超量素材取除" | **否** | 超量素材不算"在场上" |
| 13 | 控制权转移 | "得到控制权" | **否** | 怪兽仍留在场上，仅控制者改变 |
| 14 | 变成里侧守备 | "变成里侧守备表示" | **否** | 仍在场上 |
| 15 | 被装备卡吸收 | "当作装备卡" | 视情况 | 从怪兽区移到魔陷区 → 视为离场 |
| 16 | 自身效果返回手卡 | "回到手卡...发动" | 是（作为cost） | |
| 17 | 暂时除外（如"直到结束阶段除外"） | "直到...除外" | 是（暂时性） | 返回时算"特殊召唤"但通常不算"离场返回" |
| 18 | 因永续效果离场（如技能抽取被破坏后） | 非触发，无对应 | **不触发** | 机械判定：无触发条件文本 |
| 19 | 融合召唤时素材送墓 | "作为融合素材送去墓地" | 视卡而定 | 通常不算"从场上送去墓地"的触发 |
| 20 | 从墓地回卡组（新增·P19修复） | "回到卡组"（来源为墓地） | **否（不计入 ON_LEAVE_FIELD）** | 从墓地洗回/回到卡组时，卡本就不在场上，故不触发 ON_LEAVE_FIELD。但可能触发 ON_RETURNED_TO_DECK 或"卡从墓地离开时"类效果。在 TI 匹配中使用 ON_RETURNED_TO_DECK（非 ON_LEAVE_FIELD）进行事件对齐。与 §9.1 第6行（从场上回卡组）属不同情形：第6行是场上→卡组（计入离场），第20行是墓地→卡组（不计入离场） |
| 21 | 从墓地除外（新增·P19修复） | "除外"（来源为墓地） | **否（不计入 ON_LEAVE_FIELD）** | 卡从墓地直接除外时，卡本就不在场上，不触发 ON_LEAVE_FIELD。但可能触发 ON_BANISHED 或其他"卡从墓地离开"类效果。与 §9.1 第4行（从场上除外）不同：第4行是场上→除外（计入离场），第21行是墓地→除外（不计入离场） |

### 9.2 触发概率的估算依据

触发概率乘数基于以下假设（可在实际程序中用蒙特卡洛模拟精确计算）：

- 单局平均回合数 ≈ 6（主流对局）
- 怪兽平均在场回合数 ≈ 2
- 对手有去除手段的期望回合数 ≈ 2（从第 2 回合开始）
- 怪兽自然留在场上到终局的概率 ≈ 0.3

各离场方式的概率估算：
- 被效果破坏/送墓/除外：对手 2~3 回合内有去除手段 → 0.6~0.7
- 被战斗破坏：取决于 ATK，若 ATK < 2000 → 0.5；ATK ≥ 3000 → 0.1
- 作为素材：取决于卡组策略，Combo 型 → 0.5；Control 型 → 0.1
- "场合" vs "时"：约 40% 的情境下 "时" 会卡时点（基于 OCG 常见 chain 构建统计）

### 9.3 "抽卡次数"提取的完整覆盖

所有可能的抽卡效果文本模式（简体中文）：

| 模式 | 正则 | 示例卡 |
|------|------|--------|
| 从卡组抽N张 | `从(自己)?卡组抽(\d+)张` | 强欲之壶 |
| 抽N张，之后丢弃 | `抽(\d+)张.*(丢弃\|舍弃)(\d+)张` | 暗之诱惑 |
| 直到手卡变成N张 | `直到手卡变成(\d+)张.*抽` | 神碑 |
| 对方抽卡 | `对方.*抽(\d+)张` | 手牌抹杀 |
| 双方抽卡 | `双方.*抽(\d+)张` | |
| 每回合抽卡 | `(每次\|每).*(准备阶段\|结束阶段).*抽(\d+)张` | |
| 抽卡+展示 | `抽(\d+)张.*(给.*观看\|展示)` | |
| 因效果抽卡 | `抽.*(每个\|每\d+).*(\d+)张` | Maxx "C"（对方特召时自己抽） |

**与"检索"的区分规则**：若文本含"翻看"+"从中选"→ 不算 DRAW，算 SEARCH。
若文本含"翻开卡组最上方X张"+"选择1张加入"→ 算 SEARCH（非 DRAW）。
若文本含"抽卡"且无"选择/选"→ 算 DRAW。

### 9.4 "不能通常召唤"相关文本的完整处理

| 文本模式 | 含义 | ISD 影响 |
|---------|------|---------|
| "这张卡不能通常召唤" | 完全不能通召 | ISD 仅依赖特召手段 |
| "这张卡不能特殊召唤" | 完全不能特召 | ACC 中特殊召唤相关 = 0。P42新增：通过 §2.6 前导剥离提取为 Card.cannot_be_special_summoned = True。在 DB 维度中，此标记产生微量被动保护加分（+0.3）：对手无法用"死者苏生"、"墓穴的指名者"等卡从己方墓地/除外区特召此卡——即免疫对方墓地掠夺。此加分仅适用于"不能特殊召唤"（对所有特召路径封闭），不适用于"不用XX召唤不能特殊召唤"（仅限定方式，对手仍可通过该方式特召）。详见 §2.6 规则2扩展和前导剥离规则 |
| "这张卡不能从卡组特殊召唤" | 仅不能从卡组特召 | 其他来源特召仍可 |
| "这张卡不用融合召唤不能特殊召唤" | 仅能融合召唤 | ISD = 融合难度 |
| "这张卡不用同调召唤不能特殊召唤" | 仅能同调召唤 | ISD = 同调难度 |
| "这张卡不用超量召唤不能特殊召唤" | 仅能超量召唤 | ISD = 超量难度 |
| "这张卡不用链接召唤不能特殊召唤" | 仅能链接召唤 | ISD = 链接难度 |
| "这张卡从额外卡组只能通过...特殊召唤" | 正规出场限制 | |
| "这张卡可以...从手卡特殊召唤" | 有自特召手段 | ISD 提升 |
| "这张卡召唤·反转召唤·特殊召唤成功时" | 不限召唤方式 | |
| "这张卡不用...不能特殊召唤。这个方法特殊召唤成功时" | 限定方式但效果绑定 | |

### 9.5 卡组建设层（Deckbuilding Constraint Layer·P50新增·ARCH-2）

> **P50-ARCH-2·设计目的**：游戏王卡牌中存在大量"游戏前"约束——在游戏开始前就必须满足的卡组建设要求。这些约束不在"游戏内"的资源流动模型中被捕获（场上→墓地→除外，通召权→手卡→检索），但对卡片的实际可用性有决定性影响。

**卡组建设约束类型**：

| 约束类型 | 建模 | 影响维度 |
|---------|------|---------|
| **named_card_must_include**（必须投入特定卡名） | 如"罪 虹龙"需要D中投入"究极宝玉神 虹龙"才能出场。若D中不投入→ACC=0（完全不可用）。若仅投入1张→永久损失风险。见§4.1.1 named_card_requirement_ISD_penalty | ACC/ISD |
| **slot_opportunity_cost**（卡位机会成本） | 在40~60张的卡组中为特定卡保留1~3个卡位本身就是机会成本。每个必投卡名占1~3个卡位，这些卡位本可用于更强力或更通用的卡。成本=必投卡数量/卡组容量×机会价值因子 | EFF |
| **same_name_limit**（同名卡投入上限） | 最多3张。影响SEARCH_ACC（自检索最多可循环2次）、ISD（被除外后剩余张数）。若已投入3张且1张被除外→ISD_discount（失去1个出场选择） | ACC/EFF |
| **extra_deck_slot_competition**（额外卡组卡位竞争） | 15张上限。已有建模在§7的calculate_extra_deck_slot_cost中。P50扩展：需考虑"此卡和另一张卡竞争同一额外卡位时两者的边际价值对比" | EFF |
| **named_card_synergy_density**（指定卡名关联密度） | C需要特定卡名作为素材/条件时，D中该卡名的投入密度直接影响C的可出性。密度 = 目标卡投入数 / 卡组总卡数。密度越高→间接ISD越高 | ACC/SYN |
| **scope_driven_named_card_requirement**（效果scope驱动的隐式指名卡投入要求·P56新增·FIX-4） | 区别于SUMMON_RULE中的显式named_card_must_include（"必须用[方式]才能特殊召唤"），此类型覆盖因效果文本中用「卡名」指代了特定卡而在客观上向卡组施加的隐含投入要求。特征：(a) 效果本身是optional/可发动的（非硬出场条件）；(b) 效果文本中用「卡名」精确指代了一张或多张其他卡片；(c) 若这些指名卡不在D中或不在所需位置，该卡的价值急剧下降（如马格努姆依赖"融合"→若无"融合"→两个效果不可用→ICP暴跌至仅身板价值）。量化模型：(1) 提取C的所有EXACT_NAME scope中涉及的卡名；(2) 对每个卡名，检查D中是否有投入→若count=0→named_card_absence_penalty=ICP×(1-deckbuilding_availability)≈ICP完全折扣；(3) 若count≥1但<3→penalty递减。在EFF分母中增加named_card_slot_cost=Σ(投入的指名卡数量×0.5)。与named_card_must_include的区别：后者是硬约束（不投入→ACC=0），前者是软约束（不投入→ICP大幅折扣但卡仍可出场） | ICP/EFF |

**named_card_must_include的量化模型**：
```
# === P50-ARCH-2 deckbuilding_constraint_cost ===
def evaluate_deckbuilding_constraint(C, D):
    """
    评估C的所有卡组建设层面约束，返回综合成本（用于EFF分母和ACC修正）。
    """
    constraint_cost = 0.0
    
    # 1. 提取SUMMON_RULE中需要的指定卡名
    required_cards = []
    if C有SUMMON_RULE:
        sr_text = extract_summon_rule_text(C)
        for each quoted_name in re.findall(r'「([^」]+)」', sr_text):
            if quoted_name != C.name:  # 排除自身引用
                required_cards.append(quoted_name)
    
    # 2. 提取效果cost/condition中需要的指定卡名（已在named_references中）
    for each name in C.named_references:
        if name not in required_cards:
            required_cards.append(name)
    
    # 3. 对每个必须投入的卡名评估
    for each card_name in required_cards:
        in_D = [c for c in D if c.name == card_name]
        count_in_D = len(in_D)
        
        if count_in_D == 0:
            # 致命：D中无此卡→C完全不可用
            constraint_cost += 8.0  # ACC严重扣分
            continue
        
        # 卡位机会成本：投入count_in_D张此卡占用了count_in_D个卡位
        # 这些卡位本可用于投入其他卡
        slot_cost = count_in_D * 0.5  # 每卡位0.5机会成本
        
        # 出场后永久损失风险（仅针对SUMMON_RULE中的除外/送墓成本）
        if C的SUMMON_RULE涉及"除外"该卡名:
            if count_in_D == 1:
                slot_cost += 1.5  # 仅1张→出场即永久损失→高风险溢价
            elif count_in_D == 2:
                slot_cost += 0.5  # 2张→有备份但仍有风险
            # 3张→基本无风险
        
        constraint_cost += slot_cost
    
    # 4. 评级转换
    if constraint_cost >= 8.0:
        deckbuilding_feasibility = "IMPOSSIBLE"  # D中缺关键卡→不可用
    elif constraint_cost >= 3.0:
        deckbuilding_feasibility = "HEAVILY_CONSTRAINED"  # 需大量卡位投入
    elif constraint_cost >= 1.0:
        deckbuilding_feasibility = "MODERATELY_CONSTRAINED"  # 需要适度投入
    else:
        deckbuilding_feasibility = "UNCONSTRAINED"  # 无额外约束
    
    return constraint_cost, deckbuilding_feasibility
```

**deckbuilding constraints对ACC的修正**：
```
# 卡组建设约束影响ACC的所有子维度
# ISD_slot_penalty = constraint_cost × 0.3（最高扣2.4分）
# 若deckbuilding_feasibility == "IMPOSSIBLE" → ACC = 0（完全不可用，覆盖所有子维度）
# 在EFF分母中：raw_cost += constraint_cost × 0.5（卡组建设的隐性成本）
```

**与§5.6字段协同的联动**：当C需要的指定卡名属于特定字段时（如"究极宝玉神 虹龙"属于"宝玉兽"系列），C间接与该字段产生正向需求协同——因为玩家本来就可能在D中投入该字段的卡。此协同通过§5.6的trait_synergy（字段匹配）和§5.6.1的reference_graph（指名关联）双重捕获。

**P54新增·FIX-1·自肃构筑机会成本在deckbuilding_constraints中的显式化**：

自肃的构筑机会成本（§4.3.0.1）属于deckbuilding_constraints维度——它建模的不是"C自身的效果限制"，而是"C对卡组构筑空间的压缩"。在deckbuilding_constraints体系中新增`lock_opportunity_cost`约束类型：

```python
@dataclass
class LockOpportunityConstraint:
    """自肃导致的构筑机会成本约束"""
    constraint_type: str = 'LOCK_OPPORTUNITY_COST'
    lock_type: str               # LOCK_SS_ONLY_ATTRIBUTE / LOCK_SS_ONLY_ARCHETYPE / ...
    lock_attribute: str          # 被锁定的属性/字段等（如"暗"）
    excluded_staple_count: int   # 被排斥的泛用卡数量
    opportunity_cost: float      # 机会成本值（ICP单位）
    archetype_purity_discount: float  # 纯字段折扣

    def get_constraint_cost(self):
        """
        自肃机会成本在deckbuilding_constraints中的代价。
        此代价参与EFF分母计算（§7），反映"带这张卡→限制卡组构筑→性价比降低"
        """
        # 机会成本越高→约束越昂贵
        return self.opportunity_cost * 2.0  # 乘以2映射到constraint_cost体系

    def get_feasibility_penalty(self):
        """
        若机会成本极高（排斥了大量泛用卡）→deckbuilding_feasibility降低
        """
        if self.opportunity_cost > 2.5:
            return 0.3  # 极昂贵——几乎强迫纯字段构筑
        elif self.opportunity_cost > 1.5:
            return 0.5
        elif self.opportunity_cost > 0.5:
            return 0.7
        else:
            return 0.9  # 几乎无影响
```

**自奏圣乐暗属性自肃的deckbuilding_constraints评估**：

```
constraint_type = LOCK_OPPORTUNITY_COST
lock_type = LOCK_SS_ONLY_ATTRIBUTE
lock_attribute = 暗
excluded_staple_count ≈ 6（灰流丽、增殖的G、尼比鲁、效果遮蒙者、屋敷童、幽鬼兔）
opportunity_cost = 1.5（来自§4.3.0.1计算）
archetype_purity_discount = 0.6

→ constraint_cost = 1.5 × 2.0 = 3.0
→ deckbuilding_feasibility_penalty = 0.7（中等约束）

在EFF分母中：raw_cost += 3.0 × 0.5 = 1.5
反映：带自奏下级怪兽→放弃强力手坑→"带这张卡的代价"增加了1.5单位
```

---

### 9.5.1 同调素材匹配的穷举（原§9.5）

调整 + 非调整组合：
```
def find_synchro_combinations(target_level, D):
    tuners = [c for c in D if c.is_tuner and c.level is not None]
    non_tuners = [c for c in D if not c.is_tuner and c.level is not None]
    combinations = []
    for t in tuners:
        for nt in non_tuners:
            if t.level + nt.level == target_level:
                combinations.append((t, nt))
    # 还需考虑：多只非调整（如"1只调整 + 2只以上非调整"）
    # 以及"以同调怪兽为素材"的特殊同调
    return combinations
```

### 9.6 "同名卡1回合1次"相关

三种典型文本及处理方式：

1. `这个卡名的效果1回合只能使用1次`
   → frequency_restriction = HARD_OPT_CARDNAME
   → 整张卡所有效果合计 1 回合只能发 1 次
   → ICP 中所有效果求和后不重复打折

2. `这个卡名的①②效果1回合各能使用1次`
   → frequency_restriction = HARD_OPT_PER_EFFECT
   → 效果① 和 效果② 各自独立 1 回合 1 次
   → ICP 中两个效果全计

3. `这个卡名的效果1回合只能使用1次，这个效果在对方回合也能发动`
   → 同 1，但多了 speed_multiplier = 1.3（Quick Effect）

**预期使用次数（expected_uses_per_turn）**：
- HARD_OPT → 1.0
- SOFT_OPT → 若有 3 张此卡在卡组中 → min(3, 期望上手数 × 可反复使用程度)
  - 简单估算：expected_uses = 1.0 + 0.3×(D中能回收此卡的卡数/10)

### 9.7 攻守为 "?" 的处理

若 ATK = "?" 或 DEF = "?"：
- 不能直接使用，需根据效果文本推导实际值
- 若效果说"这张卡的攻击力变成..." → 使用该值
- 若效果说"这张卡的攻击力·守备力是...的数值" → 需估算（通常取中位值）
- 若完全无法确定 → ATK/DEF = 1500（取所有怪兽的中位数作为默认值）

### 9.8 衍生物是否为"卡"的处理

- 衍生物（Token）**不是**卡组中的"卡"
- 衍生物离场时不算"送去墓地"（直接消灭）
- 衍生物不能被用于"回卡组/回手卡"的费用
- 但衍生物可以被解放、作为同调素材、链接素材
- 在计分时，衍生物的特召价值 = 1.3 × token_count
- 衍生物不能计入"卡差经济"中（因为它们不是真正的"卡"）

---

## 十、完整算法流程（伪代码）

```python
def score_card(C, deck_D, opponent_deck_O=None):
    """
    C:        待评分的卡片
    deck_D:   己方卡组（40~60张卡）
    opponent_deck_O: 对手卡组（可选，若为 None 则跳过 D₄）
    
    returns: {
        "total": float (0~100),
        "D1_ICP": float,
        "D2_ACC": float,
        "D3_SYN": float,
        "D4_MAT": float,
        "D5_EFF": float,
        "roles": List[str],
    }
    """
    
    # Step 0: 解析效果文本
    parsed_C = parse_card_text(C)
    parsed_D = [parse_card_text(c) for c in deck_D]
    parsed_O = [parse_card_text(c) for c in opponent_deck_O] if opponent_deck_O else None
    
    # Step 0.5: 过滤SUMMON_RULE效果（不参与ICP计分，仅在ISD中使用）
    for effect in parsed_C.effects:
        if effect.trigger_condition == SUMMON_RULE:
            effect.atoms = []  # 清空原子效果，不参与ICP
    
    # Step 1: 提取原子效果
    atoms_C = extract_atoms(parsed_C)
    atoms_D = [extract_atoms(c) for c in parsed_D]
    
    # Step 2: 计算 D₁ (ICP)
    icp = calculate_icp(atoms_C, parsed_C)
    
    # Step 3: 计算 D₂ (ACC)
    isd = calculate_isd(parsed_C, parsed_D)           # 4.1
    search_acc = calculate_searchability(parsed_C, parsed_D)  # 4.2（含 EDA 额外卡组检索逻辑）
    cond = calculate_conditions(parsed_C, parsed_D)   # 4.3
    acc = 0.35*isd + 0.35*search_acc + 0.30*cond
    
    # Step 4: 计算 D₃ (SYN)
    deck_strategy = identify_strategy(parsed_D)        # 5.1
    ti = calculate_trigger_in(parsed_C, parsed_D)      # 5.2
    to = calculate_trigger_out(parsed_C, parsed_D)     # 5.3
    ns = calculate_negative_synergy(parsed_C, parsed_D) # 5.4
    roles = classify_roles(parsed_C, parsed_D)          # 5.5（含 R1~R15 角色分类）
    role_score = calculate_role_match(roles, parsed_D, deck_strategy) # 5.5
    trait_syn = calculate_trait_synergy(parsed_C, parsed_D) # 5.6（含 rank/level 双向协同）
    syn = aggregate_synergy(ti, to, ns, role_score, trait_syn, parsed_D)
    
    # Step 5: 计算 D₄ (MAT) - 仅当对手卡组已知
    if parsed_O:
        db = calculate_disruption_bypass(parsed_C, parsed_O)   # 6.1
        obb = calculate_opponent_board_breaking(parsed_C, parsed_O) # 6.2
        vul = calculate_vulnerability(parsed_C, parsed_O)     # 6.3
        mat = 0.35*db + 0.35*obb + 0.30*vul
    else:
        mat = 5.0  # 默认中性值（或跳过）
    
    # Step 6: 计算 D₅ (EFF)
    eff = calculate_efficiency(icp_raw, parsed_C)  # 内部已含 delay_discount（§7）
    
    # Step 7: 合成总分
    if parsed_O:
        weights = [0.20, 0.25, 0.30, 0.15, 0.10]
    else:
        weights = [0.235, 0.294, 0.353, 0, 0.118]  # 等比例缩放
    
    total = (weights[0]*icp + weights[1]*acc + weights[2]*syn 
             + weights[3]*mat + weights[4]*eff) * 10
    
    return {
        "total": round(total, 1),
        "D1_ICP": round(icp, 1),
        "D2_ACC": round(acc, 1),
        "D3_SYN": round(syn, 1),
        "D4_MAT": round(mat, 1) if parsed_O else None,
        "D5_EFF": round(eff, 1),
        "roles": roles,
    }
```

---

## 附录A：完整文本模式匹配正则库（简体中文 + 英文 + 日文）

（由于篇幅，此处列出核心中文模式，完整 EN+JP 映射在实际实现中保持一致）

### 抽卡
```
中文: (从(自己)?卡组)(抽|抽出|抽取)(\d+)张
中文: 抽.*(\d+)张.*手卡
中文: 直到手卡变成(\d+)张.*从卡组抽
英文: draw (\d+) card
英文: until.*hand.*draw
日文: カードを(\d+)枚ドロー
```

### 检索
```
中文: (从卡组|デッキから).{0,15}(加入手卡|手札に加える|手牌加)
中文: 把.*从卡组.{0,20}加入手卡
英文: add.*from.*deck.*to.*hand
日文: デッキから.{0,20}手札に加える
```

### 特殊召唤
```
中文: 特殊召唤
英文: Special Summon
日文: 特殊召喚
```

### 破坏
```
中文: 破坏(?!无效)  # 仅匹配破坏，不匹配"破坏无效"类抗性文本
英文: destroy(?!.*negate)
日文: 破壊する
```

### 除外
```
中文: 里侧表示除外          # → BANISH_FACEDOWN (优先级高于普通除外)
中文: 除外(?!.*无效)         # → BANISH (表侧除外，默认)
英文: banish face-down       # → BANISH_FACEDOWN
英文: banish(?!.*negate)      # → BANISH
日文: 裏側表示で除外する       # → BANISH_FACEDOWN
日文: 除外する                 # → BANISH
```

# === 触发条件 ===
# "之际" (AT_THE_MOMENT_OF) 窗口判定
# P42修正·CR-2："之际"效果不会错过时点，timing_word_multiplier = 1.0（窗口窄度已由timing_window单独建模）
中文: (之际)(?!.*场合)(?!.*时) → timing_word = AT_THE_MOMENT_OF, timing_word_multiplier = 1.0
#   示例："对方只把怪兽1只特殊召唤之际" → AT_THE_MOMENT_OF + ON_SPECIAL_SUMMON_ATTEMPT
# "时" vs "场合" 判定
中文: 场合 → timing_word = IF
中文: (时)(?!.*场合) → timing_word = WHEN
# === P26新增·I5修复：FLIP格式的 timing_word 判定 ===
# "反转："格式无"时"或"场合"关键字，FLIP效果在OCG规则中在反转后必然发动（必发），不miss timing
中文: ^反转[：:] → timing_word = IF, timing_word_multiplier = 1.0, is_mandatory = True
# 若 context 中含"时"关键字（如"反转时"）→ 仍使用 WHEN 判定（保留原有逻辑）

### 触发条件（新增）
```
# === 原有补充 ===
中文: 被对方的效果破坏 → ON_DESTROYED_BY_OPPONENT_EFFECT
中文: 因对方从场上离开 → ON_LEFT_FIELD_BY_OPPONENT
中文: 被对方战斗破坏     → ON_DESTROYED_BY_OPPONENT_BATTLE
中文: (自己|对方)场上有.*的场合才能发动（且卡类型为魔法/陷阱） → ON_ACTIVATION_CONDITIONAL

# === P26新增·G2修复：经典FLIP触发 ===
# 优先匹配"反转："开头的经典FLIP格式（覆盖反转召唤+被战斗翻开+被效果翻开）
中文: ^反转[：:] → ON_FLIP, triggered_passive = True（若效果后续为"永续"或"只要这张卡在场上存在"等持续描述，则标记为复合模式）
# 若文本含"反转召唤"而非仅"反转"→ 回退为 ON_FLIP_SUMMON
中文: 反转召唤成功时 → ON_FLIP_SUMMON
# 判定优先级：^反转[：:] (ON_FLIP) > 反转召唤 (ON_FLIP_SUMMON)

# === 非效果性规则声明（P9修复）===
中文: 在规则上也当作「([^」]+)」卡使用
        → NAME_TREATED_AS_ARCHETYPE（非效果，spell_speed=0，追加到 archetypes）
中文: 这张卡在规则上也当作「([^」]+)」卡使用
        → NAME_TREATED_AS_ARCHETYPE

# === 仪式召唤条件（RITUAL_CONDITION）===
中文: 「([^」]+)」降临
        → RITUAL_CONDITION（预处理剥离，ritual_spell_required = 第1捕获组）
中文: 「([^」]+)」降临。
        → RITUAL_CONDITION（同）
# 若「」中内容可匹配已知字段名 → ritual_spell_required = "ARCHETYPE:字段名"

# === 卡名替代（NAME_TREATED_AS_SPECIFIC_CARD）===
中文: (这张卡的)?卡名(只要在[^存]*存在)?当作「([^」]+)」使用
        → NAME_TREATED_AS_SPECIFIC_CARD（treated_as_name = 第3捕获组）

# === 主动战斗破坏触发（ON_BATTLE_DESTROYED_OPPONENT_MONSTER）===
中文: 这张卡战斗破坏(对方)?怪兽时
        → ON_BATTLE_DESTROYED_OPPONENT_MONSTER
中文: (自己)?怪兽战斗破坏对方怪兽(时|场合)
        → ON_BATTLE_DESTROYED_OPPONENT_MONSTER

# === 召唤方式条件（summon_origin_requirement）===
中文: 仪式召唤的这张卡  → summon_origin_requirement = RITUAL_SUMMONED
中文: 融合召唤的这张卡  → summon_origin_requirement = FUSION_SUMMONED
中文: 同调召唤的这张卡  → summon_origin_requirement = SYNCHRO_SUMMONED
中文: 超量召唤的这张卡  → summon_origin_requirement = XYZ_SUMMONED
中文: 链接召唤的这张卡  → summon_origin_requirement = LINK_SUMMONED
中文: 从额外卡组特殊召唤的这张卡 → summon_origin_requirement = SPECIAL_SUMMONED_FROM_EXTRA
中文: 通常召唤的这张卡    → summon_origin_requirement = NORMAL_SUMMONED
中文: 这个方法特殊召唤的这张卡 → summon_origin_requirement = SPECIAL_SUMMONED_BY_OWN_RULE  # P53-ARCH-9新增

# === 召唤素材条件（summon_material_condition）===
中文: 只使用仪式怪兽作仪式召唤的这张卡 → SummonMaterialCondition(material_filter_type=ALL_RITUAL_MONSTERS)
中文: 只使用通常怪兽作仪式召唤的这张卡 → SummonMaterialCondition(material_filter_type=ALL_NORMAL_MONSTERS)
中文: 只使用效果怪兽作仪式召唤的这张卡 → SummonMaterialCondition(material_filter_type=ALL_EFFECT_MONSTERS)
中文: 只使用「([^」]+)」怪兽作(仪式|融合|同调)召唤的这张卡 → SummonMaterialCondition(material_filter_type=ALL_ARCHETYPE, filter_value=第1捕获组)

# === 保护范围子集过滤（scope_filter）===
# 在提取保护效果的 scope 时，同时检查是否有卡牌子集修饰
中文: (自己场|场上)的仪式怪兽      → scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "仪式")
中文: (自己场|场上)的融合怪兽      → scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "融合")
中文: (自己场|场上)的同调怪兽      → scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "同调")
中文: (自己场|场上)的超量怪兽      → scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "超量")
中文: (自己场|场上)的链接怪兽      → scope_filter = ScopeCondition(MONSTER_CARD_TYPE, "链接")
中文: (自己场|场上)的「([^」]+)」怪兽 → scope_filter = ScopeCondition(ARCHETYPE_MONSTER, 第1捕获组)
中文: 这张卡用(融合|同调|超量|链接|仪式)召唤才能从额外卡组特殊召唤
        → SUMMON_RULE
中文: 这张卡不能通常召唤。必须用.*才能特殊召唤
        → SUMMON_RULE

# === 召唤之际（无效召唤窗口） ===
中文: 对方只把怪兽1只特殊召唤之际
        → ON_SPECIAL_SUMMON_ATTEMPT + trigger_constraint: OPPONENT_SS_EXACTLY_ONE
中文: 对方(把)?怪兽特殊召唤之际
        → ON_SPECIAL_SUMMON_ATTEMPT
中文: 怪兽(把)?特殊召唤之际
        → ON_SPECIAL_SUMMON_ATTEMPT

# === 召唤无效（NEGATE_SUMMON） ===
中文: 那次特殊召唤无效(，|。)那只怪兽破坏
        → NEGATE_SUMMON
中文: 那次特殊召唤无效(并|且)破坏
        → NEGATE_SUMMON
中文: 那次召唤无效(，|。)那只怪兽破坏
        → NEGATE_SUMMON（含通常召唤无效，价值同 NEGATE_SUMMON）

# === 超量素材相关触发 ===
中文: 作为超量素材被取除(的|之)场合 → ON_DETACHED_AS_XYZ_MATERIAL
中文: 超量素材的这张卡为让超量怪兽的效果发动而被取除的场合 → ON_DETACHED_AS_XYZ_MATERIAL
中文: 成为超量素材的场合 → ON_ATTACHED_AS_XYZ_MATERIAL
英文: detached.*(as|from).*Xyz Material → ON_DETACHED_AS_XYZ_MATERIAL
英文: becomes.*Xyz Material → ON_ATTACHED_AS_XYZ_MATERIAL
日文: エクシーズ素材として取り除かれた場合 → ON_DETACHED_AS_XYZ_MATERIAL
日文: エクシーズ素材になった場合 → ON_ATTACHED_AS_XYZ_MATERIAL

# === spell_speed 对方关键词检测（P16修复）===
# 若触发条件文本含"对方"且该事件天然发生在对方回合
# → 直接推演 spell_speed≥2
中文: 对方(特殊召唤|召唤|把怪兽|把卡|发动|进行)
        → 若匹配触发条件且触发事件为对方主动行为 → spell_speed=2
# 配合 ")?之际" 时自动判定 ON_SPECIAL_SUMMON_ATTEMPT + spell_speed=2

# === 手发起动效果 ===
中文: 从手卡特殊召唤(?!.*的场合)(?!.*时) → IGNITION_FROM_HAND 候选
      （需结合上下文：无"时/场合"触发词 + cost不含"把自己解放" → 确认）

# === 自肃时间窗口 ===
中文: 直到回合结束时 → TURN_END
中文: 这个回合 → THIS_TURN
中文: 只要这张卡在场上存在 → WHILE_ON_FIELD
中文: 这个效果的发动后 → POST_ACTIVATION
```

### 无视召唤条件
```
中文: 无视召唤条件
英文: ignoring (its|their) Summoning conditions
日文: 召喚条件を無視して
→ 对应 RIDER_IGNORE_SUMMON_COND，附着的 SPECIAL_SUMMON 原子价值 ×1.5
```

### 回到卡组最下方
```
中文: 回到卡组最下面|返回卡组最下方
→ 对应 SPIN_TO_BOTTOM (价值 1.9)
```

### 召唤无效（NEGATE_SUMMON）
```
中文: (那次|这个)特殊召唤无效.*破坏
        → NEGATE_SUMMON（价值 3.5，同 NEGATE_ACTIVATION_AND_DESTROY）
中文: (那次|这个)召唤无效.*破坏
        → NEGATE_SUMMON
```

### 封锁/封禁（LOCK / Floodgate）
```
中文: (不能|无法)(用|以)(抽卡|抽牌)以外.{0,10}(从卡组|从自己卡组).{0,10}(加入手卡|加手)
        → LOCK_SEARCH_DECK
中文: 双方不能用.{0,10}(从卡组|卡组).{0,10}(加入手卡|加手|检索)
        → LOCK_SEARCH_DECK (scope=BOTH_PLAYERS, symmetry_multiplier=0.80)
中文: 不能从卡组把卡加入手卡
        → LOCK_SEARCH_DECK
中文: 不能从卡组特殊召唤
        → LOCK_SS_FROM_DECK
中文: 不能从额外卡组特殊召唤
        → LOCK_SS_FROM_EXTRA
中文: 不能从墓地特殊召唤
        → LOCK_SS_FROM_GY
中文: 不能从卡组把卡送去墓地
        → LOCK_DECK_TO_GY (P31新增·GAP-1)
中文: 不能把怪兽特殊召唤
        → LOCK_NO_SS_AT_ALL（自肃型封锁，已归入 §4.3 自肃体系）

# 范围判定（symmetry_multiplier）
中文: 双方(不能|无法)      → scope = BOTH_PLAYERS → symmetry_multiplier = 0.80
中文: 对方(不能|无法)      → scope = OPPONENT_ONLY → symmetry_multiplier = 1.0
# 默认：若 PASSIVE 类型且效果文本含"只要这张卡在"→ 通常为 BOTH_PLAYERS
```

### 无效
```
中文: 无效
英文: negate
日文: 無効にする
```

### LP免伤（LP_DAMAGE_NEGATE）
```
中文: (那次)?战斗(发生的)?(对自己的)?(战斗)?伤害变成0  → LP_DAMAGE_NEGATE
中文: 自己受到的全部战斗伤害变成0  → LP_DAMAGE_NEGATE_ALL
中文: 对方怪兽的战斗发生的对自己的战斗伤害变成0  → LP_DAMAGE_NEGATE
中文: 这个回合，自己受到的全部伤害变成0  → LP_DAMAGE_NEGATE_ALL（含效果伤害保护，价值×1.5）
英文: battle damage.*becomes 0  → LP_DAMAGE_NEGATE
英文: all damage.*becomes 0  → LP_DAMAGE_NEGATE_ALL
日文: 戦闘ダメージが０になる  → LP_DAMAGE_NEGATE
```

### 伤害步骤子阶段
```
中文: 伤害计算时  → ON_DAMAGE_STEP_CALC（伤害步骤子阶段③，timing_window=0.15）
中文: 伤害步骤开始时  → ON_DAMAGE_STEP_START（伤害步骤子阶段①，timing_window=0.25）
中文: 伤害计算后  → ON_DAMAGE_STEP_AFTER（伤害步骤子阶段④，timing_window=0.20）
中文: 伤害步骤结束时  → ON_DAMAGE_STEP_END（伤害步骤子阶段⑤，timing_window=0.22）
中文: 伤害步骤（无子阶段指定）→ ON_DAMAGE_STEP（默认，timing_window=0.20）
# 子阶段提取优先级：先匹配最精确的子阶段文本，无匹配则回退到 ON_DAMAGE_STEP
```

### 发动次数限制
```
中文: 这个卡名的效果1回合只能使用1次
中文: 1回合1次
中文: 这个卡名.*效果1回合各能使用1次
中文: 决斗中只能使用1次
英文: once per turn
英文: hard once per turn
日文: このカード名の効果は１ターンに１度しか使用できない
```

### 抗性
```
# === 参数化保护提取（优先于离散枚举）===
# source_filter 提取
中文: 从额外卡组特殊召唤的(其他)?怪兽  → source_filter = EXTRA_DECK_MONSTER
中文: 从主卡组特殊召唤的(其他)?怪兽    → source_filter = MAIN_DECK_MONSTER
中文: 对方的(其他)?怪兽               → source_filter = OPPONENT_MONSTER
中文: 对方从额外卡组特殊召唤的(其他)?怪兽 → source_filter = OPPONENT_EXTRA_DECK_MONSTER
中文: (其他)?怪兽                     → source_filter = MONSTER
中文: 魔法卡                          → source_filter = SPELL
中文: 陷阱卡                          → source_filter = TRAP

# duration 提取
中文: 这个回合                   → duration = THIS_TURN
中文: 直到结束阶段|直到回合结束    → duration = UNTIL_END_PHASE
中文: 只要这张卡在场上(表侧表示)?存在 → duration = PERMANENT

# effect_type 提取
中文: 不受.*效果影响               → effect_type = ALL_EFFECTS
中文: 不受.*发动的效果影响          → effect_type = ACTIVATED_EFFECTS
中文: 不受.*怪兽发动的效果影响      → effect_type = MONSTER_ACTIVATED_EFFECTS

# === 离散抗性（回退兜底）===
中文: 不受.*影响
中文: 不会成为.*对象
中文: 不.*被.*破坏
中文: 不.*被.*战斗破坏
中文: 不.*被.*效果破坏
英文: unaffected by
英文: cannot be targeted
英文: cannot be destroyed
日文: 影響を受けない
日文: 対象にならない
日文: 破壊されない
```

### 自肃
```
中文: 不是.*不能特殊召唤
中文: 不能把怪兽特殊召唤
中文: 只能特殊召唤.*怪兽
中文: 这个回合.*不能.*召唤
英文: cannot Special Summon.*except
英文: cannot Summon
```

### 灵摆召唤专属自肃（P4修复）
```
中文: 不是.*不能灵摆召唤
        → LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE / LOCK_PENDULUM_SUMMON_ONLY_RACE / LOCK_PENDULUM_SUMMON_ONLY_ARCHETYPE
中文: 自己不是(风|光|暗|地|水|炎)属性怪兽不能灵摆召唤
        → LOCK_PENDULUM_SUMMON_ONLY_ATTRIBUTE, 基准惩罚 0.8
```

### 使用方式限制（P3修复）
```
中文: 把这张卡作为(同调|融合|链接|超量)素材的场合，(不是|不能).*
        → USE_RESTRICTION
中文: 这张卡不能作为(同调|融合|链接|超量)素材
        → USE_RESTRICTION
```

### 触发条件附加约束（TriggerConstraint）
```
# 约束提取（在判定触发条件后，检查condition_text中的附加过滤）
中文: 和特殊召唤的怪兽进行战斗(的|时)伤害步骤开始时
        → 基础触发 ON_DAMAGE_STEP + trigger_constraint: OPPONENT_MONSTER_IS_SPECIAL_SUMMONED
中文: 自己基本分比对方(少|多)(的)?场合
        → 触发条件 + trigger_constraint: SELF_LP_LOWER
中文: 自己场上有[数字]只以上[种族]族怪兽的场合
        → 触发条件 + trigger_constraint: FIELD_CONDITION

# === BATTLE_OPPONENT_ATK_RANGE（P9修复）===
中文: (和|与).?攻击力(\d+)以上.+怪兽.*战斗.*(的|时)攻击宣言时
        → 基础触发 ON_ATTACK_DECLARED + trigger_constraint: BATTLE_OPPONENT_ATK_RANGE(min_atk=数字)
中文: (和|与).?攻击力(\d+)以下.+怪兽.*战斗
        → 基础触发 + trigger_constraint: BATTLE_OPPONENT_ATK_RANGE(max_atk=数字)
中文: (和|与).?攻击力(\d+).*的怪兽.*进行战斗
        → 若含"以上"→ min_atk=数字；若含"以下"→ max_atk=数字

# 回合约束（优先提取，在匹配 trigger_condition 之前剥离）
中文: ^对方回合的  → trigger_constraint: OPPONENT_TURN，剥离前缀后继续匹配
中文: ^自己回合的  → trigger_constraint: OWN_TURN，剥离前缀后继续匹配
中文: ^对方回合  → trigger_constraint: OPPONENT_TURN
中文: ^自己主要阶段(?!才能发动)  → trigger_constraint: OWN_TURN（若已归入 trigger_condition=ON_MAIN_PHASE 则不重复提取）
```

### 效果自身抗性（P5修复）
```
中文: 这个效果不会被无效化
        → Effect.is_negation_immune = True
英文: this effect cannot be negated
```

### 种族提取
```
中文: ([\u4e00-\u9fff]+)族       # 提取: 雷族/龙族/战士族/魔法师族/不死族 等
英文: ([A-Z][a-z]+(?:-Type)?)    # 提取: Dragon/Thunder/Warrior
日文: ([\u30a0-\u30ff]+)族        # 提取: ドラゴン族/雷族
```

### 属性提取
```
中文: ([光暗地水炎风神])属性      # 提取: 光/暗/地/水/炎/风/神
英文: (LIGHT|DARK|EARTH|WATER|FIRE|WIND|DIVINE)
日文: (光|闇|地|水|炎|風|神)属性
```

### 复合scope条件（种族·属性·等级 AND 组合 + OR 分割）
```
中文: ([^·\u30fb]+)·([^·\u30fb]+)·([^·\u30fb]+)怪兽  # 提取: 雷族/光属性/4星
      或逐项匹配 (\S+族)·(\S+属性)·(\S+怪兽)
拆分策略: 按 [·・] 分割后逐项匹配 scope 各子正则

# OR 语义分割
中文: (.+?)或者(.+?)  # 将文本按"或者"分割为多个候选，各自生成独立 ScopeGroup
                      # 例: "「A」或者「B」" → [ScopeGroup([A]), ScopeGroup([B])]

# 新增 scope 类型提取
中文: (魔法·陷阱卡|魔法卡|陷阱卡|怪兽卡)  # → CARD_TYPE
      提取: value = "SPELL/TRAP"（魔法·陷阱卡时）或 "SPELL"/"TRAP"/"MONSTER"
中文: (融合怪兽|同调怪兽|超量怪兽|链接怪兽|仪式怪兽|效果怪兽|通常怪兽)  # → MONSTER_CARD_TYPE
中文: (特殊召唤的怪兽|通常召唤的怪兽)  # → SUMMON_TYPE
      提取: value = "SPECIAL_SUMMONED" 或 "NORMAL_SUMMONED"
中文: (攻击表示|守备表示|里侧守备表示|表侧攻击表示|表侧守备表示)  # → BATTLE_POSITION
中文: (自己场上|对方场上)  # → CONTROL
      提取: value = "OWN" 或 "OPPONENT"

# 能力标签（ABILITY）提取
# 匹配调整/二重/灵魂/反转/卡通/同盟等怪兽能力标签
# 需排除假阳性："调整"可能出现在种族名之后（如"战士族调整"），需确认不是种族名的一部分
中文: (调整|二重|灵魂|反转|卡通|同盟)(?!族)  # → ABILITY
      提取: value = "TUNER"/"GEMINI"/"SPIRIT"/"FLIP"/"TOON"/"UNION"
# 排除规则：若匹配词紧接在"族"字后面（如"龙族调整"），确认是独立的能力标签
# 若匹配词独立出现（如"调整怪兽"），直接提取
中文: (?<=族)(调整|二重|灵魂|反转|卡通|同盟)  # 紧随"族"后的能力标签 → 确认为 ABILITY

# 字段卡 vs 字段怪兽 区分
中文: 「[^」]+」卡  # → ARCHETYPE_CARD（含怪兽+魔法+陷阱）
      需排除: 「[^」]+」卡组 / 「[^」]+」卡片（假阳性）
中文: 「[^」]+」怪兽  # → ARCHETYPE_MONSTER（仅怪兽）
```

### 超量素材叠放
```
中文: (把|将).{0,30}作为.{0,10}超量素材
中文: (在.{0,10}下面重叠|重叠在.{0,10}下面)
中文: (叠放|叠光)
英文: attach.*(as|to).*Xyz Material
日文: エクシーズ素材とする
```

```

### 表示形式变更
```
中文: (变成|变为|变更)(守备表示|攻击表示|里侧守备表示|表侧攻击表示|表侧守备表示)
中文: (攻击表示|守备表示)的怪兽(变成|变为)(守备表示|攻击表示)
中文: (全部|所有).*变成(守备表示|攻击表示)
英文: change.*to (Attack|Defense) Position
英文: change.*to face-down Defense Position
日文: (守備表示|攻撃表示)にする
日文: 裏側守備表示にする
```

### 超量素材取除（COST_DETACH_XYZ_MATERIAL）
```
中文: 把这张卡(\d+)个超量素材取除
→ 费用价值 -0.8/个，计入 §3.2.2 COST_DETACH_XYZ_MATERIAL

# === 代破效果（DESTROY_SUBSTITUTE）提取（P25增强·GAP-1修复）===
# 优先于 COST_DETACH 匹配——若语境是"作为代替"而非"才能发动"的cost
中文: (可以|能)(作为代替|代替)(把|将)这张卡(\d+)个超量素材取除 → DESTROY_SUBSTITUTE_DETACH
中文: (可以|能)(把|将)这张卡(\d+)个超量素材取除(作为代替|代替)     → DESTROY_SUBSTITUTE_DETACH
中文: (可以|能)(作为代替|代替)(把|将)这张卡送去墓地    → DESTROY_SUBSTITUTE_SEND_SELF
# P25扩展：匹配含来源位置描述的代破除外变体
中文: (可以|能)(作为代替|代替)(把|将)(手卡·墓地|手卡|墓地|场上|自己场上)的这张卡除外 → DESTROY_SUBSTITUTE_BANISH_SELF（提取 source_locations 从匹配组）
中文: (可以|能)(作为代替|代替)(把|将)这张卡除外        → DESTROY_SUBSTITUTE_BANISH_SELF（兼容旧格式，默认source_locations={FIELD}）

# 代破效果特殊处理：spell_speed强制=0，trigger_condition不按ON_DESTROYED处理，
# frequency=RESOURCE_BOUNDED，ICP使用destroy_substitute_score路径
# P25新增：source_locations 提取后存入代破原子，影响 value 乘数（手卡×1.30，墓地×0.90，场上×1.0）
```

### 自身送墓作为费用（COST_SEND_SELF_TO_GY）
```
中文: 把场上的这张卡送去墓地才能发动
        → COST_SEND_SELF_TO_GY（费用扣分 -2.5）
中文: 把场上的这张卡送去墓地.{0,10}才能发动
        → COST_SEND_SELF_TO_GY
英文: send this card (you control )?to the (GY|Graveyard); and if you do
        → COST_SEND_SELF_TO_GY
日文: フィールドのこのカードを墓地へ送って発動できる
        → COST_SEND_SELF_TO_GY
```

### 攻击力变化时间性区分（ATK_GAIN 永久/临时/在场持续）
```
# 临时性关键词（包含任一 → TEMPORARY）：
中文: 直到回合结束|直到结束阶段|直到这个回合的结束|这个回合内|这回合|本次战斗中|直到结束流程
英文: until the end of this turn|until the End Phase
日文: ターン終了時まで|エンドフェイズまで

# 无上述关键词 → 判定在场持续（WHILE_ON_FIELD）还是真正永久（PERMANENT）
# 在场持续（默认，绝大多数无时限ATK上升归此类）：
中文: (这张卡|那只怪兽)的攻击力上升(\d+).{0,5}$  # 后无时间限定词，且无"只要"永久标记 → WHILE_ON_FIELD
# 真正永久（极罕见，需显式永久标记）：
中文: 只要这张卡在场上(表侧表示)?存在.*攻击力上升
        → ATK_GAIN_PERMANENT
```

### 等级变化提取
```
# 自身等级变更
中文: (这张卡的)?(等级|星级)(变成|变为)(\d+)星
中文: (这张卡的)?(等级|星级)(上升|下降)(\d+)
英文: (this card's )?[Ll]evel becomes (\d+)
日文: (このカードの)?レベルは(\d+)になる

# 其他怪兽等级变更
中文: (选择|选).{0,10}(等级|星级)(变成|变为|上升|下降)(\d+)

# 等级变为任意值
中文: 等级变成(1~\d+的任意等级|任意等级)
→ 子类型：LEVEL_MODULATION

# 时间性区分（同ATK_GAIN规则）
# 含时间限制关键词 → LEVEL_CHANGE_SELF_UNTIL_END（价值×0.7）
```

### 属性赋予/变更提取
```
# 自身属性变更
中文: (这张卡的)?属性(也?)(变成|变为|当作|也当作|视为)([光暗地水炎风神])属性
中文: 这张卡(也?)(有|拥有).*属性
英文: (this card's )?[Aa]ttribute (also )?(becomes|is also treated as)

# 其他怪兽属性变更
中文: (选择|选).{0,10}属性(变成|变为)([光暗地水炎风神])属性

# 属性赋予全场
中文: (自己场上|场上)的怪兽(也?)当作([光暗地水炎风神])属性
→ 子类型：ATTRIBUTE_GRANT_ALL
```

### 种族赋予/变更提取
```
# 自身种族变更
中文: (这张卡的)?种族(也?)(变成|变为|当作|也当作|视为)([\u4e00-\u9fff]+)族
英文: (this card's )?[Tt]ype (also )?(becomes|is also treated as)

# 其他怪兽种族变更
中文: (选择|选).{0,10}种族(变成|变为)([\u4e00-\u9fff]+)族

# 种族赋予全场
中文: (自己场上|场上)的怪兽(也?)当作([\u4e00-\u9fff]+)族
→ 子类型：RACE_GRANT_ALL
```

### 控制权转移方向性区分（TAKE_CONTROL vs GIVE_CONTROL）
```
# 夺取对方怪兽（正收益）→ TAKE_CONTROL_FROM_OPPONENT
中文: (选择|选)对方场上.*得到(那个)?控制权
中文: 得到.*对方.*怪兽.*控制权
英文: take control of.*opponent.*monster

# 送怪兽给对方（战术性负面）→ GIVE_CONTROL_TO_OPPONENT
中文: (自己场上).{0,10}控制权移给对方
中文: 对方得到(这|那)张卡的控制权
中文: 控制权交给对方
英文: give control of.*to.*opponent
```

### 目标范围：自己/对方场上全部怪兽（SELF_ALL_MONSTERS / OPPONENT_ALL_MONSTERS）
```
# 自己场上全部怪兽
中文: 自己场上的全部怪兽|自己场上所有怪兽|自己场上的怪兽(全部|都)

# 对方场上全部怪兽
中文: 对方场上的全部怪兽|对方场上所有怪兽|对方场上的怪兽(全部|都)

# 自己场上全部卡（含魔陷）
中文: 自己场上的全部卡|自己场上所有卡
```

### 条件式起动效果（CONDITIONAL_IGNITION）
```
中文: 这张卡在(手卡|手牌).*存在.*才能发动
        → CONDITIONAL_IGNITION_FROM_HAND
中文: 这张卡在墓地.*存在.*才能发动
        → CONDITIONAL_IGNITION_FROM_GY
中文: 这张卡在手卡·墓地存在.*才能发动
        → CONDITIONAL_IGNITION_FROM_HAND_GY
中文: 这张卡在除外(状态)?.*存在.*才能发动
        → CONDITIONAL_IGNITION_FROM_BANISH
```

### 召唤规则（SUMMON_RULE）
```
中文: 这张卡用(融合|同调|超量|链接|仪式)召唤才能从额外卡组特殊召唤
        → SUMMON_RULE（融合/同调/超量/链接怪兽的固有出场规则）
中文: 这张卡不能通常召唤。必须用.*才能特殊召唤
        → SUMMON_RULE（替代出场路径不可用，仅指定方式）
中文: 这张卡不用(融合|同调|超量|链接)召唤不能特殊召唤
        → SUMMON_RULE
```

### 魔法/陷阱带条件发动（ON_ACTIVATION_CONDITIONAL）
```
# 适用于魔法/陷阱卡，非"自身在[区域]存在"模式
中文: (自己|对方)场上有[^的]*的场合才能发动
        → ON_ACTIVATION_CONDITIONAL
# 典型子模式:
中文: 自己场上有(\d+)星以上的([\u4e00-\u9fff]+)族怪兽存在的场合才能发动
        → 条件为等级+种族组合，在 4.3 COND 中单独扣分
```

### 正规召唤（FUSION_SUMMON / SYNCHRO_SUMMON / XYZ_SUMMON / LINK_SUMMON）（P9修复）
```
# 判定优先级高于普通 SPECIAL_SUMMON
# 融合召唤
中文: 融合召唤(?!.*无视召唤条件)
        → FUSION_SUMMON（正规融合召唤，source_location_multiplier = EXTRA_DECK_FORMAL = 1.2）
中文: 融合召唤.*无视召唤条件
        → SS_FROM_EXTRA_DECK + RIDER_IGNORE_SUMMON_COND（绕过手续，非正规）
# 同调召唤
中文: 同调召唤(?!.*无视召唤条件)
        → SYNCHRO_SUMMON（正规同调召唤）
# 超量召唤
中文: 超量召唤(?!.*无视召唤条件)
        → XYZ_SUMMON（正规超量召唤）
# 链接召唤
中文: 链接召唤(?!.*无视召唤条件)
        → LINK_SUMMON（正规链接召唤）

# 素材来源提取（从正规召唤效果文本中）
中文: (自己的|我方).*手卡.*场上.*素材.*融合召唤
        → material_sources: [{HAND, FIELD}]，消耗数量 = 默认2
中文: 手卡.*场上.*怪兽作为(融合|同调|链接)素材
        → material_sources: [{HAND, FIELD}]，消耗数量 = 默认2
中文: 场上.*怪兽作为(融合|同调|超量|链接)素材
        → material_sources: [{FIELD}]，消耗数量 = 默认1（超量常见）或默认2（融合常见）
```

### 关系性素材约束（RelationalConstraint）（P9修复）
```
# 相同种族
中文: 相同种族              → RELATION_SAME_RACE
# 属性不同
中文: 属性不同              → RELATION_DIFFERENT_ATTRIBUTE
# 属性相同
中文: 属性相同|相同属性       → RELATION_SAME_ATTRIBUTE
# 种族不同
中文: 种族不同              → RELATION_DIFFERENT_RACE
# 卡名不同（P22新增）
中文: 卡名不同的怪兽         → RELATION_DIFFERENT_NAME
# 等级相同
中文: 等级相同|相同等级       → RELATION_SAME_LEVEL
# 等级合计
中文: 等级合计(\d+)          → RELATION_LEVEL_SUM_EQ（value=数字）
中文: 等级合计(\d+)以上      → RELATION_LEVEL_SUM_GE（value=数字）
中文: 等级合计(\d+)以下      → RELATION_LEVEL_SUM_LE（value=数字）
```

### 字段提取说明

字段归属一律从 `strings.conf` 的 `!setname` 映射表查询，不再使用任何启发式方法。详见 §2.2。

### 链接区域/空间关系提取（P18修复·P22扩展）
```
# 所连接区（Link Zone）
中文: (作为)?这张卡所连接区(的(自己|对方)场上)?  → SPATIAL=LINKED_ZONE
中文: 这张卡的连接端                    → SPATIAL=LINK_ARROW_POINTS_TO
中文: (这张卡|此卡)的连接端的?           → SPATIAL=LINK_ARROW_POINTS_TO

# 同列/相邻
中文: (和|与)这张卡相同纵列              → SPATIAL=SAME_COLUMN
中文: 相邻(的)?区域                     → SPATIAL=ADJACENT_ZONE

# 特定怪兽区域
中文: (主要|主)怪兽(卡)?区域             → ZONE=MAIN_MONSTER_ZONE
中文: 额外怪兽(卡)?区域                  → ZONE=EXTRA_MONSTER_ZONE

# 互相连接状态检测（P22新增）
中文: 互相连接(状态)?的场合|互相连接(状态)?时|处于互相连接(状态)?
        → 状态条件：该链接怪兽与另一只链接怪兽的箭头互相指向
中文: 额外连接(状态)?的场合               → 状态条件：互连+联合状态（极稀有）

# 链接怪兽素材行剥离正则（P22新增·P28扩展）
# 核心正则：跳过可选前缀（种族/属性/字段/排除词/召唤方式/怪兽卡类型），定位到"怪兽N只"
中文: ^(?:[\u4e00-\u9fff]+族)?(?:[\u4e00-\u9fff]+属性)?(?:「[^」]+」)?
      (?:.{0,10}以外的)?(?:.{0,10}召唤的)?(?:卡名不同的)?(?:效果)?怪兽(\d+)只(以上)?
      → min_monsters=数字, 前缀提取race/attribute/archetype/extra_constraints
# 格式1-5（原有+P28扩展）:
中文: ^卡名不同的怪兽(\d+)只(以上)?          → min_monsters=数字, relational:[DIFFERENT_NAME]
中文: ^效果怪兽(\d+)只(以上)?              → min_monsters=数字, extra:["EFFECT_MONSTER_ONLY"]
中文: ^怪兽(\d+)只(以上)?                 → min_monsters=数字
中文: ^[\u4e00-\u9fff]+族怪兽(\d+)只(以上)?   → min_monsters=数字, race=种族（P28新增）
中文: ^「([^」]+)」怪兽(\d+)只(以上)?       → min_monsters=数字, archetype=字段（P28新增）
中文: ^[\u4e00-\u9fff]+属性怪兽(\d+)只(以上)? → min_monsters=数字, attribute=属性（P28新增）
中文: ^.{0,10}以外的怪兽(\d+)只(以上)?      → min_monsters=数字, extra:["排除条件"]（P28新增）
中文: ^包含「([^」]+)」怪兽的怪兽(\d+)只     → min_monsters=数字, at_least_one:ARCHETYPE(字段)
中文: ^包含调整的效果怪兽(\d+)只以上         → min_monsters=数字, at_least_one:ABILITY(TUNER)+EFFECT

# 融合素材行剥离正则（GAP-1修复·P28扩展）
# 模式A：「XX」怪兽＋...
中文: ^「([^」]+)」怪兽[＋+×](.+)          → 素材1=archetype, 素材2=复合约束
# 模式B：种族/属性/通常怪兽＋...（P28新增）
中文: ^(?:[\u4e00-\u9fff]+族(?:·[\u4e00-\u9fff]+属性)?(?:怪兽)?|通常怪兽|效果怪兽)[＋+×](.+) → 素材1=race/attribute/extra, 素材2=剩余

# 同调素材行剥离正则（P27新增·P28扩展）
# 核心正则：跳过可选前缀（种族/属性/字段/怪兽类型），定位到"调整"
中文: ^(?:[\u4e00-\u9fff]+族)?(?:[\u4e00-\u9fff]+属性)?(?:「[^」]+」)?(?:[\u4e00-\u9fff]+怪兽)?调整[＋+](.+)
      → tuner=1, 前缀提取race/attribute/archetype, 后段=素材约束
中文: ^调整[＋+](.+)\r?\n                   → tuner=1, 无前缀（P27原有）

# 超量素材行剥离正则（P28扩展）
# 核心正则：跳过可选前缀（属性/种族），定位到"N星[字段][通常]怪兽×M"
中文: ^(?:[\u4e00-\u9fff]+属性)?(?:[\u4e00-\u9fff]+族)?(\d+)星(?:「[^」]+」)?(?:通常)?怪兽×?(\d+)(以上)?
      → rank=等级, min_monsters=数量, 前缀提取attribute/race, 中缀提取archetype/extra
中文: ^(\d+)星怪兽×?(\d+)(以上)?            → rank=等级, min_monsters=数量（无前缀·原有）
```

### "各"（EACH）AND 来源约束提取（P18修复）
```
# "各" 表示多来源 AND 关系（非 OR）
中文: 从.{0,30}各.{0,5}(把|将)          → source_locations_and = True
中文: 各把(\d+)只                        → source_locations_and = True
# 示例："从自己的手卡·卡组·墓地各把1只「科技属」怪兽特殊召唤"
# → source_locations = {HAND, DECK, GY}, source_locations_and = True
```

### 守备表示特召提取（P18修复）
```
# 特殊召唤时指定表示形式
中文: 守备表示特殊召唤                  → battle_position = FACEUP_DEFENSE
中文: 里侧守备表示特殊召唤               → battle_position = FACEDOWN_DEFENSE
中文: 攻击表示特殊召唤                  → battle_position = FACEUP_ATTACK
中文: 表侧守备表示特殊召唤               → battle_position = FACEUP_DEFENSE
```

### 取对象免疫精细化区分（P18修复）
```
# "不能作为对象" vs "不会成为对象"
中文: 不能把.{0,20}作为(效果)?的?对象     → TARGET_IMMUNE_CANNOT_BE_TARGETED (1.6)
中文: 不能选择.{0,20}作为(效果)?的?对象   → TARGET_IMMUNE_CANNOT_BE_TARGETED (1.6)
中文: 不会成为(效果)?的?对象              → TARGET_IMMUNE (1.5)
```


---

## 补充附录：编码实现细节与系统性修复补丁

> 本附录对 `ygo_card_scoring_framework.md` 的系统性补充，填补了编码实现所需但原文中缺失、分散或不完整的关键部分。
> 每个补充项标注了缺失类型：**GAP**（完全缺失）、**SCATTER**（分散需汇总）、**AMBIG**（有歧义需澄清）、**IMPL**（有设计但缺实现细节）。

## 补充 1：cards.cdb 数据库 Schema 与加载 (GAP)

### 1.1 表结构

`cards.cdb` 是 SQLite 3 格式，包含两张核心表：

```sql
-- datas 表：卡片游戏数据
CREATE TABLE datas (
    id INTEGER PRIMARY KEY,       -- 卡号（8位数字，如 12345678）
    ot INTEGER,                   -- OCG/TCG 可用性标志
    alias INTEGER,                -- 视为别名的卡号（0=不是别名）
    setcode INTEGER,              -- 字段码（位掩码，支持多字段）
    type INTEGER,                 -- 卡片类型位掩码
    atk INTEGER,                  -- 攻击力（-2= "?"的另一种编码, 详见下文）
    def INTEGER,                  -- 守备力（链接怪兽的 link 箭头位掩码）
    level INTEGER,                -- 等级/阶级（低8位等级，高8位灵摆刻度）
    race INTEGER,                 -- 种族编码
    attribute INTEGER,            -- 属性位掩码
    category INTEGER              -- 效果分类位掩码（用于AI/搜索）
);

-- texts 表：卡片文本
CREATE TABLE texts (
    id INTEGER,                   -- 卡号
    name TEXT,                    -- 卡名
    desc TEXT,                    -- 效果文本
    str1 TEXT,                    -- 灵摆效果文本（仅灵摆怪兽）
    str2 TEXT,                    -- P效果补充
    str3 TEXT,
    str4 TEXT,
    str5 TEXT,
    str6 TEXT,
    str7 TEXT,
    str8 TEXT,
    str9 TEXT,
    str10 TEXT,
    str11 TEXT,
    str12 TEXT,
    str13 TEXT,
    str14 TEXT,
    str15 TEXT,
    str16 TEXT
);
```

### 1.2 type 位掩码解码

```python
# type 位掩码常量
TYPE_MONSTER      = 0x1       # 怪兽卡
TYPE_SPELL        = 0x2       # 魔法卡
TYPE_TRAP         = 0x4       # 陷阱卡
TYPE_NORMAL       = 0x10      # 通常怪兽
TYPE_EFFECT       = 0x20      # 效果怪兽
TYPE_FUSION       = 0x40      # 融合怪兽
TYPE_RITUAL       = 0x80      # 仪式怪兽
TYPE_TRAP_MONSTER = 0x100     # 陷阱怪兽
TYPE_SPIRIT       = 0x200     # 灵魂怪兽
TYPE_UNION        = 0x400     # 同盟怪兽
TYPE_GEMINI       = 0x800     # 二重怪兽
TYPE_TUNER        = 0x1000    # 调整怪兽
TYPE_SYNCHRO      = 0x2000    # 同调怪兽
TYPE_TOKEN        = 0x4000    # 衍生物
TYPE_QUICKPLAY    = 0x10000   # 速攻魔法
TYPE_CONTINUOUS   = 0x20000   # 永续魔法/陷阱
TYPE_EQUIP        = 0x40000   # 装备魔法
TYPE_FIELD        = 0x80000   # 场地魔法
TYPE_COUNTER      = 0x100000  # 反击陷阱
TYPE_FLIP         = 0x200000  # 反转怪兽
TYPE_TOON         = 0x400000  # 卡通怪兽
TYPE_XYZ          = 0x800000  # 超量怪兽
TYPE_PENDULUM     = 0x1000000 # 灵摆怪兽
TYPE_LINK         = 0x4000000 # 链接怪兽

# 判定函数
def is_monster(type_val: int) -> bool:
    return bool(type_val & TYPE_MONSTER)

def determine_card_type(type_val: int) -> str:
    """判定卡片大类"""
    if type_val & TYPE_MONSTER:
        return "MONSTER"
    elif type_val & TYPE_SPELL:
        return "SPELL"
    elif type_val & TYPE_TRAP:
        return "TRAP"
    raise ValueError(f"Unknown card type: {type_val:#x}")

def determine_monster_type(type_val: int) -> str | None:
    """判定怪兽子类型（仅当 is_monster=True 时调用）"""
    if not (type_val & TYPE_MONSTER):
        return None
    if type_val & TYPE_LINK:
        return "LINK"
    if type_val & TYPE_XYZ:
        return "XYZ"
    if type_val & TYPE_SYNCHRO:
        return "SYNCHRO"
    if type_val & TYPE_FUSION:
        return "FUSION"
    if type_val & TYPE_RITUAL:
        return "RITUAL"
    if type_val & TYPE_PENDULUM:
        return "PENDULUM"
    if type_val & TYPE_EFFECT:
        return "EFFECT"
    if type_val & TYPE_NORMAL:
        return "NORMAL"
    return "EFFECT"  # fallback

def determine_spell_type(type_val: int) -> str:
    """判定魔法卡子类型"""
    if type_val & TYPE_QUICKPLAY:
        return "QUICKPLAY"
    if type_val & TYPE_RITUAL:
        return "RITUAL"
    if type_val & TYPE_CONTINUOUS:
        return "CONTINUOUS"
    if type_val & TYPE_EQUIP:
        return "EQUIP"
    if type_val & TYPE_FIELD:
        return "FIELD"
    return "NORMAL"

def determine_trap_type(type_val: int) -> str:
    """判定陷阱卡子类型"""
    if type_val & TYPE_COUNTER:
        return "COUNTER"
    if type_val & TYPE_CONTINUOUS:
        return "CONTINUOUS"
    return "NORMAL"
```

### 1.3 ATK/DEF 特殊值处理

```python
# ATK/DEF 数据库编码规则
# -1: 显示为 "?"
# -2: 也显示为 "?"（旧编码惯例）
# ≥0: 正常数值
# 链接怪兽：def 字段存储 link_arrows 位掩码（不是守备力）

def normalize_atk(raw_atk: int) -> int | None:
    if raw_atk < 0:
        return None  # "?"
    return raw_atk

def normalize_def(raw_def: int, monster_type: str | None) -> int | None:
    if monster_type == "LINK":
        # def 字段是 link_arrows 位掩码，不是守备力
        return None
    if raw_def < 0:
        return None  # "?"
    return raw_def

def decode_level(raw_level: int) -> dict:
    """解码 level 字段（复合编码）"""
    return {
        "level_or_rank": raw_level & 0xFF,      # 低8位：等级或阶级
        "pendulum_scale_left": (raw_level >> 24) & 0xFF,   # 灵摆左刻度
        "pendulum_scale_right": (raw_level >> 16) & 0xFF,  # 灵摆右刻度
    }

def decode_link_arrows(raw_def: int) -> list[str]:
    """从 def 字段解码链接箭头方向"""
    arrows = []
    directions = {
        0x1: "BOTTOM_LEFT",
        0x2: "BOTTOM",
        0x4: "BOTTOM_RIGHT",
        0x8: "LEFT",
        0x20: "RIGHT",
        0x40: "TOP_LEFT",
        0x80: "TOP",
        0x100: "TOP_RIGHT",
    }
    for mask, name in directions.items():
        if raw_def & mask:
            arrows.append(name)
    return arrows
```

### 1.4 CardDatabase 加载类

```python
import sqlite3
from dataclasses import dataclass, field
from typing import Optional

@dataclass
class RawCardData:
    id: int
    ot: int
    alias: int
    setcode: int
    type_val: int
    atk_raw: int
    def_raw: int
    level_raw: int
    race: int
    attribute: int
    category: int
    name: str = ""
    desc: str = ""
    pendulum_effect: str = ""

class CardDatabase:
    def __init__(self, cdb_path: str, strings_conf_path: str):
        self.conn = sqlite3.connect(cdb_path)
        self.string_table = StringTable(strings_conf_path)
    
    def get_card_raw(self, card_id: int) -> Optional[RawCardData]:
        """根据卡号获取卡片原始数据"""
        cur = self.conn.execute(
            "SELECT d.id, d.ot, d.alias, d.setcode, d.type, d.atk, d.def, "
            "d.level, d.race, d.attribute, d.category, "
            "t.name, t.desc, t.str1 "
            "FROM datas d LEFT JOIN texts t ON d.id=t.id "
            "WHERE d.id=?", (card_id,)
        )
        row = cur.fetchone()
        if not row:
            return None
        return RawCardData(
            id=row[0], ot=row[1], alias=row[2], setcode=row[3],
            type_val=row[4], atk_raw=row[5], def_raw=row[6],
            level_raw=row[7], race=row[8], attribute=row[9],
            category=row[10], name=row[11] or "", desc=row[12] or "",
            pendulum_effect=row[13] or ""
        )
    
    def resolve_alias(self, card_id: int) -> int:
        """如果卡是别名，返回实际卡号"""
        cur = self.conn.execute("SELECT alias FROM datas WHERE id=?", (card_id,))
        row = cur.fetchone()
        if row and row[0] != 0:
            return row[0]
        return card_id
    
    def get_archetypes(self, setcode: int) -> set[str]:
        """从 setcode 查询字段名集合"""
        archetypes = set()
        codes = self.string_table.get_setnames()
        for sc, name in codes.items():
            if setcode & sc:
                archetypes.add(name)
        return archetypes
```

---

## 补充 2：§3.3 时机窗口乘数完整汇总表 (SCATTER)

框架在 §2.4、§2.4.1、§2.4.0.2、§2.4.0.3、§3.3 等多处零散描述 timing_window_multiplier。以下为完整汇总，可直接作为代码中的查找表：

```python
TIMING_WINDOW_MULTIPLIER: dict[str, float] = {
    # === 主动回合窗口（己方可控制） ===
    "IGNITION": 1.0,                                          # 主要阶段主动发动，完全可控
    "IGNITION_FROM_HAND": 1.0,                                # 手发起动（从手卡特召），不占通召权
    "IGNITION_FROM_PENDULUM_ZONE": 1.0,                       # 从灵摆区自跳
    "ON_ACTIVATION_CONDITIONAL": 1.0,                         # 魔陷主动发动（发动时间可控）

    # === 召唤事件窗口 ===
    "ON_SUMMON": 1.0,                                         # 自己召唤时触发（确定性事件，卡出场即触发）
    "ON_NORMAL_SUMMON": 0.70,                                 # 仅通常召唤时触发（SET除外）
    "ON_SPECIAL_SUMMON": 0.45,                                # 任意特殊召唤触发
    "ON_PENDULUM_SUMMON": 0.35,                               # 灵摆召唤（需凑齐两个刻度）
    "ON_SYNCHRO_SUMMON": 0.40,                                # 同调召唤（需调整+非调整+等级匹配）
    "ON_FUSION_SUMMON": 0.38,                                 # 融合召唤（需融合魔法/效果+素材）
    "ON_XYZ_SUMMON": 0.45,                                    # 超量召唤（需同等级2只以上）
    "ON_LINK_SUMMON": 0.55,                                   # 链接召唤（门槛最低，任意怪兽凑LINK值）
    "ON_RITUAL_SUMMON": 0.30,                                 # 仪式召唤（需特定仪式魔法+素材等级）
    "ON_FLIP_SUMMON": 0.20,                                   # 反转召唤（仅主动反转召唤）
    "ON_FLIP": 0.42,                                          # 经典FLIP触发（反转召唤OR被战斗翻开OR被效果翻开）
    "ON_SPECIAL_SUMMON_ATTEMPT": 0.10,                        # 召唤之际（极窄窗口，召唤成功前）

    # === 离场事件窗口 ===
    "ON_DESTROYED": 0.45,                                     # 被破坏（含战破+效破）
    "ON_BATTLE_DESTROYED": 0.30,                              # 被战斗破坏
    "ON_EFFECT_DESTROYED": 0.35,                              # 被效果破坏
    "ON_SENT_TO_GY": 0.55,                                    # 被送去墓地（非破坏也触发）
    "ON_LEAVE_FIELD": 0.70,                                   # 从场上离开（含全部离场方式）
    "ON_BANISHED": 0.30,                                      # 被除外（泛用）
    "ON_BANISHED_FROM_HAND": 0.22,                            # 从手卡被除外
    "ON_BANISHED_FROM_GY": 0.28,                              # 从墓地被除外
    "ON_BANISHED_FROM_HAND_GY": 0.25,                         # 从手卡·墓地复合除外
    "ON_BANISHED_FROM_FIELD": 0.35,                           # 从场上除外
    "ON_BANISHED_FROM_DECK": 0.10,                            # 从卡组除外（极罕见）
    "ON_TRIBUTED": 0.25,                                      # 被解放
    "ON_RETURNED_TO_HAND": 0.15,                              # 回到手卡
    "ON_RETURNED_TO_DECK": 0.10,                              # 回到卡组
    "ON_USED_AS_MATERIAL": 0.45,                              # 作为素材时触发

    # === 战斗窗口 ===
    "ON_ATTACK_DECLARED": 0.50,                               # 攻击宣言
    "ON_BATTLE_DAMAGE": 0.35,                                 # 给予战斗伤害
    "ON_BATTLE_DESTROYED_OPPONENT_MONSTER": 0.35,            # 战斗破坏对方怪兽（主动触发）
    "ON_DAMAGE_STEP": 0.20,                                   # 伤害步骤（泛用）
    "ON_DAMAGE_STEP_START": 0.25,                             # 伤害步骤开始时
    "ON_DAMAGE_STEP_CALC": 0.10,                              # 伤害计算时（极窄窗口）
    "ON_DAMAGE_STEP_AFTER": 0.30,                             # 伤害计算后
    "ON_DAMAGE_STEP_END": 0.25,                               # 伤害步骤结束时

    # === 对手回合事件窗口（被动） ===
    "ON_OTHER_CARD_ACTIVATE": 0.40,                           # 对方发动卡/效果时
    "ON_TARGETED": 0.30,                                      # 被取对象时（效果对象）
    "ON_CHAIN": 0.25,                                         # 连锁触发（默认CHAIN_LINK_2）
    "ON_EQUIPPED": 0.28,                                      # 被装备时
    "ON_EFFECT_DAMAGE": 0.35,                                 # 受到效果伤害时
    "ON_DETACHED_AS_XYZ_MATERIAL": 0.28,                      # 作为超量素材被取除
    "ON_ATTACHED_AS_XYZ_MATERIAL": 0.20,                      # 成为超量素材

    # === 阶段触发窗口 ===
    "ON_END_PHASE": 0.75,                                     # 结束阶段
    "ON_STANDBY_PHASE": 0.85,                                 # 准备阶段
    "ON_MAIN_PHASE": 0.95,                                    # 主要阶段
    "ON_BATTLE_PHASE": 0.90,                                  # 战斗阶段

    # === 其他 ===
    "ON_DRAW": 0.30,                                          # 抽卡时触发
    "ON_DISCARD": 0.25,                                       # 被丢弃时触发
    "ON_LP_CHANGE": 0.40,                                     # LP变化时触发

    # === 永续/代破（无窗口概念） ===
    "PASSIVE": 1.0,                                           # 永续效果，始终适用
    "PASSIVE_SUBSTITUTE": 1.0,                                # 代破效果，始终适用
    "ON_ANY": 1.0,                                            # 无条件，随时可发动

    # === 回退值 ===
    "UNKNOWN": 0.50,                                          # 未知触发条件，保守估计
}

# 可主动触发修正的触发条件（玩家可选择是否进入该情境）
PROACTIVE_TRIGGER_CONDITIONS = {
    "IGNITION", "IGNITION_FROM_HAND", "IGNITION_FROM_PENDULUM_ZONE",
    "ON_ACTIVATION_CONDITIONAL", "ON_ATTACK_DECLARED",
    "ON_BATTLE_DESTROYED_OPPONENT_MONSTER", "ON_DAMAGE_STEP_START",
    "ON_DAMAGE_STEP_CALC", "ON_DAMAGE_STEP_AFTER", "ON_DAMAGE_STEP_END",
}
PROACTIVE_CORRECTION = 1.5  # 可主动触发修正

def get_effective_timing_window(trigger_condition: str) -> float:
    """计算考虑可主动触发修正后的有效timing_window"""
    base = TIMING_WINDOW_MULTIPLIER.get(trigger_condition, 0.50)
    if trigger_condition in PROACTIVE_TRIGGER_CONDITIONS:
        base *= PROACTIVE_CORRECTION
    return min(base, 1.0)  # 窗口上限为1.0
```

---

## 补充 3：§8 Combo发现机制完整实现 (IMPL)

框架 §8 给出了数据结构和 BFS 框架，但缺少状态转移函数、合法移动生成、路径评分等核心实现细节。

### 3.1 状态转移函数

```python
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from collections import deque
import random

class Phase(Enum):
    DRAW = "draw"
    STANDBY = "standby"
    MAIN1 = "main1"
    BATTLE = "battle"
    MAIN2 = "main2"
    END = "end"

@dataclass
class GameState:
    hand: list[str]            # 手卡（卡名列表）
    field: list[str]           # 场上怪兽区（卡名列表）
    spell_trap_zone: list[str] # 魔陷区（卡名列表）
    gy: list[str]              # 墓地
    banished: list[str]        # 除外区
    deck: list[str]            # 卡组剩余
    extra_deck: list[str]      # 额外卡组
    lp: int = 8000
    normal_summon_used: bool = False
    phase: Phase = Phase.MAIN1
    turn_count: int = 0
    
    def __hash__(self):
        # 用于去重（相同状态不重复展开）
        return hash((
            tuple(sorted(self.hand)), tuple(sorted(self.field)),
            tuple(sorted(self.gy)), tuple(sorted(self.banished)),
            self.normal_summon_used, self.turn_count
        ))

@dataclass 
class ComboPath:
    states: list[GameState]
    actions: list[str]         # 每步的描述
    consistency: float         # 路径一致性概率
    end_board_score: float     # 终场质量

# === 合法移动生成 ===

def generate_legal_moves(state: GameState, card_db: CardDatabase) -> list[tuple[str, str]]:
    """
    为给定状态生成合法的下一步操作。
    返回 (操作描述, 目标卡号) 的列表。
    """
    moves = []
    parsed_cards = {name: card_db.get_parsed_card_by_name(name) for name in state.hand 
                    if card_db.get_parsed_card_by_name(name)}
    
    for card_name, parsed in parsed_cards.items():
        C = parsed
        
        # 1. 通常召唤（如果未使用通召权）
        if not state.normal_summon_used and C.card_type == "MONSTER":
            if C.monster_type == "NORMAL" or C.monster_type == "EFFECT":
                level = C.level or 0
                if level <= 4:
                    moves.append((f"通常召唤 {card_name}", C.id))
                elif level <= 6 and len(state.field) >= 1:
                    moves.append((f"上级召唤 {card_name}（解放1只）", C.id))
                elif level >= 7 and len(state.field) >= 2:
                    moves.append((f"上级召唤 {card_name}（解放2只）", C.id))
        
        # 2. 手卡发动效果
        for effect in C.effects:
            # 2a. 从手卡自身特召（SS_SELF_FROM_HAND）
            if has_atom_type(effect, "SS_SELF_FROM_HAND"):
                if can_pay_cost(state, effect.costs):
                    moves.append((f"{card_name} 从手卡自身特召", C.id))
            
            # 2b. 手卡检索（SEARCH_FROM_DECK）
            if has_atom_type(effect, "SEARCH") and effect.trigger_condition in (
                "IGNITION_FROM_HAND", "CONDITIONAL_IGNITION_FROM_HAND", "ON_ANY"
            ):
                if can_pay_cost(state, effect.costs):
                    target_cards = resolve_search_scope(effect, card_db)
                    for target in target_cards[:5]:  # 限制候选项
                        moves.append((f"{card_name} 检索 {target.name}", C.id))
        
        # 3. 启动连锁中的效果
        for effect in C.effects:
            if effect.trigger_condition == "IGNITION" and C.name in state.field:
                if can_pay_cost(state, effect.costs):
                    moves.append((f"{card_name} 发动起动效果", C.id))
    
    return moves
```

### 3.2 BFS Combo搜索

```python
@dataclass
class ComboSearchResult:
    paths: list[ComboPath]
    max_depth_reached: int
    states_explored: int
    timeout_reached: bool

def search_combos(
    card_db: CardDatabase,
    deck_D: list[str],       # 卡组卡名列表
    max_depth: int = 8,
    max_states: int = 50000,
    timeout_ms: float = 1000.0,
    starter_ratio: float = 0.6,  # 起手中必须有Starter的比例
) -> ComboSearchResult:
    """
    BFS搜索从起手5张到终场（≥2阻抗）的combo路径。
    """
    import time
    start_time = time.time()
    
    # 预分类D中的卡
    starters = classify_starters(deck_D, card_db)
    extenders = classify_extenders(deck_D, card_db)
    handtraps = classify_handtraps(deck_D, card_db)
    
    # 初始化：随机抽样5张起手（实际应多次抽样取平均）
    initial_hand = random.sample(deck_D, min(5, len(deck_D)))
    
    initial_state = GameState(
        hand=list(initial_hand),
        deck=[c for c in deck_D if c not in initial_hand],
        field=[],
        spell_trap_zone=[],
        gy=[],
        banished=[],
        extra_deck=[c for c in deck_D if is_extra_deck(c, card_db)],
        phase=Phase.MAIN1
    )
    
    # 起手必须至少有1张Starter（否则剪枝）
    starter_in_hand = any(s in initial_hand for s in starters)
    if not starter_in_hand:
        return ComboSearchResult(paths=[], max_depth_reached=0, states_explored=1, timeout_reached=False)
    
    # BFS
    visited = set()
    queue = deque()
    queue.append((initial_state, [], 0))  # (state, action_log, depth)
    visited.add(hash(initial_state))
    
    viable_paths = []
    states_explored = 0
    
    while queue and states_explored < max_states:
        state, actions, depth = queue.popleft()
        states_explored += 1
        
        # 检查终场条件
        if is_end_board(state, card_db):
            path = ComboPath(
                states=[state],
                actions=actions,
                consistency=calculate_path_consistency(actions, card_db),
                end_board_score=calculate_end_board_quality(state, card_db)
            )
            viable_paths.append(path)
            continue  # 达到终场，不再展开
        
        # 深度剪枝
        if depth >= max_depth:
            continue
        
        # 生成下一步
        moves = generate_legal_moves(state, card_db)
        for desc, card_id in moves:
            new_state = apply_move(state, desc, card_id, card_db)
            if new_state is None:
                continue
            state_hash = hash(new_state)
            if state_hash in visited:
                continue  # 重复状态
            visited.add(state_hash)
            queue.append((new_state, actions + [desc], depth + 1))
        
        # 超时检查
        if time.time() - start_time > timeout_ms / 1000.0:
            return ComboSearchResult(
                paths=viable_paths, max_depth_reached=depth,
                states_explored=states_explored, timeout_reached=True
            )
    
    return ComboSearchResult(
        paths=viable_paths, max_depth_reached=max_depth,
        states_explored=states_explored, timeout_reached=False
    )
```

### 3.3 终场判定与路径一致性

```python
def is_end_board(state: GameState, card_db: CardDatabase) -> bool:
    """判定当前终场是否有≥2有效阻抗"""
    disruption_count = 0
    for card_name in state.field + state.spell_trap_zone:
        parsed = card_db.get_parsed_card_by_name(card_name)
        if not parsed:
            continue
        for effect in parsed.effects:
            # 有Quick Effect且含NEGATE/REMOVAL/LOCK原子
            if effect.is_quick_effect or effect.spell_speed >= 2:
                if has_any_atom_type(effect, ["NEGATE", "REMOVAL", "LOCK"]):
                    disruption_count += 1
                    break
            # 盖放的陷阱卡天然是阻抗
            if parsed.card_type == "TRAP":
                disruption_count += 1
                break
    return disruption_count >= 2

def calculate_path_consistency(actions: list[str], card_db: CardDatabase) -> float:
    """
    路径一致性 = Π(每一步的成功概率)
    基础一致性 = 1.0，每一步乘以对应的条件概率
    """
    consistency = 1.0
    
    # 简化模型：combo越长，受手坑干扰的概率越高
    handtrap_interrupt_rate = 0.30  # 每步被手坑干扰的概率
    for i, _ in enumerate(actions):
        step_survival = (1.0 - handtrap_interrupt_rate) ** i
        consistency *= step_survival
    
    # 2卡combo起手概率修正
    if len(set(a.split()[0] for a in actions[:2])) == 2:
        # 需要2张特定起手卡的概率
        consistency *= 0.65  # 2卡组合约65%概率同时上手（粗略建模）
    
    if len(set(a.split()[0] for a in actions[:3])) == 3:
        consistency *= 0.35  # 3卡组合约35%
    
    return clamp(consistency, 0.05, 1.0)

def calculate_end_board_quality(state: GameState, card_db: CardDatabase) -> float:
    """终场质量 = Σ(终场怪兽的ICP_DP子维度 + 阻抗值)"""
    score = 0.0
    for card_name in state.field + state.spell_trap_zone:
        parsed = card_db.get_parsed_card_by_name(card_name)
        if not parsed:
            continue
        # 取该卡ICP评分（归一化到0~10）
        card_icp = calculate_icp(parsed)
        score += card_icp * 0.3  # ICP的30%计入终场质量
    return clamp(score, 0, 10)
```

### 3.4 Combo结果回补SYN

```python
def combo_bonus_for_card(
    card_name: str, 
    combo_results: ComboSearchResult,
    card_db: CardDatabase
) -> float:
    """
    若C出现在高评分combo路径中 → 为C的SYN维度加分。
    """
    bonus = 0.0
    for path in combo_results.paths:
        # 检查C是否在路径的action日志中
        if any(card_name in action for action in path.actions):
            combo_value = path.consistency * path.end_board_score
            bonus += combo_value * 0.15  # 15%传导率
    
    return clamp(bonus, 0.0, 2.0)  # combo bonus上限2.0
```

---

## 补充 4：跨维度迭代收敛方案 (AMBIG)

### 4.1 依赖关系图

```
ICP ← (Card自身，无跨卡依赖)
ACC ← ICP(自身) + D中其他卡的ISD/TI/TO路径
SYN ← D中所有卡的ICP + TI/TO匹配
MAT ← 对手卡组O + C的VUL + C的DB
EFF ← ICP + cost复用效率
```

实际依赖链：
1. **ICP** 无跨卡依赖 → 始终可先算
2. **ACC** 依赖D中卡的存在性（ISD中的替代出场路径、SEARCH_ACC中谁会检索C）
3. **SYN** 依赖D中所有其他卡的ICP值 + ACC值
4. **MAT** 独立（仅依赖对手卡组O）
5. **EFF** 依赖ICP_raw

循环依赖：SYN计算C的TI时，需要X.ICP（X是触发C效果的卡），而X.ICP的计算又可能依赖SYN。这是一个需要迭代求解的问题。

### 4.2 定点迭代方案

```python
def score_all_cards_iteratively(
    deck_D: list[Card], 
    opponent_deck_O: list[Card] | None = None,
    card_db: CardDatabase | None = None,
    max_iterations: int = 5,
    convergence_threshold: float = 0.01
) -> dict[str, dict]:
    """
    使用定点迭代求解所有卡的总评分。
    第1轮：所有卡ICP独立计算，SYN用ICP(0)=中性值初始化
    第2轮：用第1轮的ICP更新SYN
    ...
    直到收敛或max_iterations。
    """
    # 第0轮：计算所有卡的ICP（独立）
    icp_scores = {}
    acc_scores = {}
    for C in deck_D:
        icp_scores[C.name] = calculate_icp(C)
        acc_scores[C.name] = calculate_acc(C, deck_D, icp_scores)
    
    # 初始化syn为中性值
    syn_scores = {C.name: 5.0 for C in deck_D}
    
    for iteration in range(max_iterations):
        max_change = 0.0
        new_syn_scores = {}
        
        for C in deck_D:
            # 用当前已知的所有卡的ICP和SYN计算C的TI/TO
            # 关键：C的TI依赖X.ICP（X触发C），C的TO依赖Y.ICP（C触发Y）
            new_syn = calculate_syn(C, deck_D, icp_scores, syn_scores)
            new_syn_scores[C.name] = new_syn
            
            change = abs(new_syn - syn_scores[C.name])
            max_change = max(max_change, change)
        
        syn_scores = new_syn_scores
        
        if max_change < convergence_threshold:
            break  # 收敛
    
    # 最终聚合
    final_scores = {}
    for C in deck_D:
        icp = icp_scores[C.name]
        acc = acc_scores[C.name]
        syn = syn_scores[C.name]
        mat = calculate_mat(C, opponent_deck_O) if opponent_deck_O else 5.0
        eff = calculate_efficiency(C, icp_raw(C))
        
        if opponent_deck_O:
            weights = [0.20, 0.25, 0.30, 0.15, 0.10]
        else:
            weights = [0.235, 0.294, 0.353, 0, 0.118]
        
        total = sum(w * v for w, v in zip(weights, [icp, acc, syn, mat, eff])) * 10
        
        final_scores[C.name] = {
            "total": round(total, 1),
            "D1_ICP": round(icp, 1),
            "D2_ACC": round(acc, 1),
            "D3_SYN": round(syn, 1),
            "D4_MAT": round(mat, 1),
            "D5_EFF": round(eff, 1),
        }
    
    return final_scores
```

---

## 补充 5：ATK/DEF/LEVEL归一化完整代码 (SCATTER)

```python
# === 5.1 ATK归一化查表 ===

ATK_NORMALIZATION = [
    # (min_atk, max_atk, normalized_value, 说明)
    (3000, None,  3.0,  "终端级打点"),
    (2500, 2999,  2.2,  "上级怪兽标准打点"),
    (2000, 2499,  1.5,  "同等级中上"),
    (1600, 1999,  0.7,  "同等级中等，常见下级基准线"),
    (1400, 1599,  0.50, "同等级中下·上段，可战破1300~1500区间"),
    (1300, 1399,  0.40, "同等级中下·下段，最低安全线"),
    (1100, 1299,  0.30, "同等级较低·上段，战斗中明显脆弱"),
    (1000, 1099,  0.22, "同等级较低·下段，极低ATK"),
    (500,   999,  0.12, "同等级极低，可微量战斗"),
    (0,     499,  0.0,  "完全无力"),
]

def get_atk_normalized(atk: int | None) -> float:
    """根据ATK值返回归一化价值"""
    if atk is None:
        return 0.0  # ATK为"?"
    for min_atk, max_atk, val, _ in ATK_NORMALIZATION:
        if atk >= min_atk and (max_atk is None or atk <= max_atk):
            return val
    return 0.0

# === 5.2 DEF归一化查表 ===

DEF_NORMALIZATION = [
    (2500, None,  2.0,  "铁壁级"),
    (2000, 2499,  1.2,  "坚壁级"),
    (1500, 1999,  0.6,  "中等防御"),
    (1000, 1499,  0.2,  "低防御"),
    (500,   999,  0.05, "极低防御"),
    (0,     499,  0.0,  "完全无防御"),
]

def get_def_normalized(def_val: int | None) -> float:
    if def_val is None:
        return 0.0
    for min_def, max_def, val, _ in DEF_NORMALIZATION:
        if def_val >= min_def and (max_def is None or def_val <= max_def):
            return val
    return 0.0

# === 5.3 LEVEL归一化查表 ===

LEVEL_NORMALIZATION = {
    1:  0.5,   # 独享Lv1专属支援路径
    2:  0.3,   # 低等级，支援少于Lv1
    3:  0.8,
    4:  0.8,   # 最常见素材等级
    5:  0.5,
    6:  0.5,   # 需要1只祭品
    7:  0.4,
    8:  0.4,   # 需要2只祭品
}

def get_level_normalized(level: int | None) -> float:
    if level is None:
        return 0.0
    if level >= 9:
        return 0.2
    return LEVEL_NORMALIZATION.get(level, 0.0)

# === 5.4 同等级ATK/DEF期望中位数 ===

EXPECTED_STATS_BY_LEVEL = {
    1:  (300,  300),
    2:  (800,  700),
    3:  (1200, 1100),
    4:  (1700, 1400),
    5:  (2000, 1700),
    6:  (2200, 1900),
    7:  (2500, 2100),
    8:  (2800, 2500),
    9:  (2900, 2600),
    10: (3200, 2800),
    11: (3500, 3000),
    12: (4000, 3500),
}

def calculate_quality_multiplier(atk: int | None, def_val: int | None, level: int | None) -> float:
    """基于同等级期望偏差的quality修正"""
    if level is None or level not in EXPECTED_STATS_BY_LEVEL:
        return 1.0
    exp_atk, exp_def = EXPECTED_STATS_BY_LEVEL[level]
    
    atk_dev = ((atk or 1500) - exp_atk) / max(exp_atk, 1)
    def_dev = ((def_val or 1500) - exp_def) / max(exp_def, 1)
    
    # ATK权重0.65（攻击表示更频繁），DEF权重0.35
    composite_dev = 0.65 * atk_dev + 0.35 * def_dev
    quality = 1.0 + composite_dev * 0.5
    
    return clamp(quality, 0.6, 1.4)
```

---

## 补充 6：自肃体系完整扣分表 (§4.3) (SCATTER)

```python
# === 自肃类型枚举与扣分值 ===

SELF_LOCK_PENALTIES = {
    # 召唤限制
    "LOCK_NO_SS_AT_ALL":                -4.0,   # "不能把怪兽特殊召唤" → 最严厉自肃
    "LOCK_NO_SS_FROM_DECK":             -1.5,   # 不能从卡组特召
    "LOCK_NO_SS_FROM_EXTRA":            -2.0,   # 不能从额外特召
    "LOCK_NO_SS_FROM_GY":               -1.0,   # 不能从墓地特召
    "LOCK_NO_SS_FROM_HAND":             -1.2,   # 不能从手卡特召
    "LOCK_NO_NORMAL_SUMMON":            -1.5,   # 不能通常召唤
    "LOCK_NO_SS_SPECIFIC_RACE":         -0.8,   # 不能把特定种族怪兽特召
    "LOCK_NO_SS_SPECIFIC_ATTRIBUTE":    -0.8,   # 不能把特定属性怪兽特召
    "LOCK_NO_SS_SPECIFIC_CARD_TYPE":    -1.0,   # 不能把融合/同调/超量/链接怪兽特召（单一类型）
    
    # 效果发动限制
    "LOCK_NO_MONSTER_EFFECT":           -2.5,   # 不能发动怪兽效果
    "LOCK_NO_SPELL_TRAP":               -1.5,   # 不能发动魔法·陷阱卡
    "LOCK_NO_ATTACK":                    -1.0,   # 不能攻击
    
    # 字段/类型限制
    "LOCK_ONLY_ARCHETYPE_SS":           -0.5,   # 只能把指定字段怪兽特召
    "LOCK_SYNCHRO_ONLY":                -0.8,   # 只能用指定方式召唤
}

# === 自肃时限修正 ===

DURATION_PENALTY_MODIFIERS = {
    "PERMANENT":      1.0,    # 永久自肃（全额扣分）
    "THIS_TURN":      0.35,   # 仅当回合（扣35%）
    "WHILE_ON_FIELD": 0.60,   # 在场时（扣60%）
    "POST_ACTIVATION": 0.50,  # 效果发动后（扣50%）
}

def calculate_self_lock_penalty(effect: Effect) -> float:
    """计算单个效果的自肃扣分"""
    penalty = 0.0
    for lock in effect.self_lock:
        base = SELF_LOCK_PENALTIES.get(lock.lock_type, -0.5)
        duration_mod = DURATION_PENALTY_MODIFIERS.get(lock.duration, 1.0)
        penalty += base * duration_mod
    return penalty
```

---

## 补充 7：cost_synergy_bonus 从ICP→SYN的完整迁移实现 (IMPL)

框架 P45 决定将"费用操作触发其他卡正面效果"的 bonus 从ICP维度迁移到SYN维度。以下为完整实现：

```python
def calculate_cost_synergy_bonus(C: Card, D: list[Card]) -> float:
    """
    SYN维度：C的费用操作触发D中其他卡(X)的正面效果时，产生协同加分。
    
    原理：C支付cost（如解放、送墓、取除素材），X恰好有"被解放/送墓时触发"的效果。
    此bonus从ICP维度迁移到SYN维度，避免双重计数。
    """
    bonus = 0.0
    
    for effect in C.effects:
        for cost_atom in effect.costs:
            for X in D:
                if X.name == C.name:
                    continue
                for x_effect in X.effects:
                    # 检查cost是否匹配X的触发条件
                    if cost_matches_trigger(cost_atom, x_effect, X):
                        # X被触发效果的价值 * 20%传导率
                        triggered_value = get_effect_raw_value(X, x_effect)
                        bonus += triggered_value * 0.20
    
    return clamp(bonus, 0.0, 3.0)

def cost_matches_trigger(cost_atom: CostAtom, effect: Effect, card: Card) -> bool:
    """
    判断cost原子是否能触发指定效果。
    例：C的COST_TRIBUTE + X的ON_TRIBUTED且scope匹配card自身
    """
    cost_to_trigger_map = {
        "COST_TRIBUTE":           "ON_TRIBUTED",
        "COST_SEND_TO_GY":        "ON_SENT_TO_GY",
        "COST_DESTROY":           "ON_DESTROYED",
        "COST_BANISH":            "ON_BANISHED",
        "COST_DISCARD":           "ON_DISCARD",
        "COST_DETACH_XYZ_MATERIAL": "ON_DETACHED_AS_XYZ_MATERIAL",
        "COST_RETURN_TO_HAND":    "ON_RETURNED_TO_HAND",
        "COST_RETURN_TO_DECK":    "ON_RETURNED_TO_DECK",
    }
    
    expected_trigger = cost_to_trigger_map.get(cost_atom.type)
    if expected_trigger is None:
        return False
    
    # 检查触发条件匹配
    if effect.trigger_condition != expected_trigger:
        # 如果是AlternativeTrigger，检查任一子选项
        if effect.alternative_trigger:
            if not any(opt.trigger_condition == expected_trigger 
                       for opt in effect.alternative_trigger.triggers):
                return False
        else:
            return False
    
    # 检查scope匹配（cost操作的对象是否在effect的scope内）
    if effect.atoms:
        for atom in effect.atoms:
            if atom.scopes_groups:
                for scopes in atom.scopes_groups:
                    for scope in scopes:
                        if scope_matches_card(scope, card):
                            return True
        return False  # 有scope但不匹配
    return True  # 无scope约束 → 泛用触发 → 匹配
```

---

## 补充 8：P42 OCG规则书合规修正的完整代码 (AMBIG)

框架 P42 修正了 spell_speed 推演和 timing_word 处理。以下整合所有合规修正：

```python
def determine_spell_speed(effect: Effect, card: Card) -> int:
    """
    确定效果的法术速度（SS1/SS2/SS3）。
    严格遵守OCG规则书：怪兽诱发效果默认SS1，仅Quick Effect关键词赋予SS2。
    """
    
    # === 天然SS0（不进入连锁） ===
    if effect.trigger_condition in (
        "PASSIVE", "PASSIVE_SUBSTITUTE", "SUMMON_RULE",
        "AUTO_APPLY_ON_SUMMON", "PENDULUM_SCALE_PASSIVE",
        "USE_RESTRICTION", "USE_FACILITATION",
        "NAME_TREATED_AS_ARCHETYPE", "NAME_TREATED_AS_SPECIFIC_CARD"
    ):
        return 0
    
    # === 天然SS3（反击陷阱） ===
    if card.card_type == "TRAP" and card.trap_type == "COUNTER":
        return 3
    
    # === 天然SS2（速攻魔法、陷阱卡） ===
    if card.card_type == "SPELL" and card.spell_type == "QUICKPLAY":
        return 2
    if card.card_type == "TRAP":
        return 2
    
    # === Quick Effect关键词检测（怪兽效果→SS2） ===
    if card.card_type == "MONSTER":
        quick_effect_patterns = [
            r'对方回合也能发动',
            r'自己·对方回合',
            r'双方回合',
            r'任一方的回合',
            r'在自己或对方回合',
            r'自己·对方的(?:回合|主要阶段|战斗阶段|伤害步骤|结束阶段|准备阶段|抽卡阶段)',
        ]
        text = f"{effect.condition_text} {effect.effect_text}"
        for pattern in quick_effect_patterns:
            if re.search(pattern, text):
                return 2
    
    # === ON_SPECIAL_SUMMON_ATTEMPT（召唤无效窗口→SS2） ===
    if effect.trigger_condition == "ON_SPECIAL_SUMMON_ATTEMPT":
        return 2
    
    # === 对方关键词 + 对方主动事件 → SS2 ===
    if card.card_type == "MONSTER" and "对方" in effect.condition_text:
        opponent_event_patterns = [
            r'对方(特殊召唤|召唤|把怪兽|把卡|发动|进行|怪兽攻击)',
        ]
        for pattern in opponent_event_patterns:
            if re.search(pattern, effect.condition_text):
                return 2
    
    # === 默认SS1（怪兽诱发效果） ===
    return 1


def get_timing_word_multiplier(timing_word: str) -> float:
    """
    P42-CR-2修正：
    - IF（场合）：×1.0（不卡时点）
    - WHEN（时）：×0.85（可能miss timing）
    - AT_THE_MOMENT_OF（之际）：×1.0（不会miss timing，"之际"窗口窄度已由timing_window单独建模）
    """
    multipliers = {
        "IF": 1.0,
        "WHEN": 0.85,
        "AT_THE_MOMENT_OF": 1.0,
    }
    return multipliers.get(timing_word, 1.0)
```

---

## 补充 9：频率限制聚合实现 (AMBIG·澄清)

框架 §2.5 中描述：HARD_OPT_PER_EFFECT + RESOURCE_BOUNDED 取min，但未规定≥3个约束共存时的处理。以下为统一聚合函数：

```python
def aggregate_frequency_multiplier(effect: Effect, card: Card) -> float:
    """
    聚合所有频率约束，取最严格的（最低值）。
    约束来源优先级：
    1. 物理一次性（physical_one_time）：×1.0
    2. HARD_OPT_CARDNAME / HARD_OPT_PER_EFFECT：×1.0
    3. ONE_TIME_USE（魔陷天然）：×1.0
    4. RESOURCE_BOUNDED（素材/指示物限制）：resource_multiplier
    5. NO_RESTRICTION：×2.0（默认）
    
    核心规则：所有约束取min。
    """
    multipliers = []
    
    # 魔陷天然一次性
    if card.card_type in ("SPELL", "TRAP"):
        multipliers.append(1.0)
    
    # 文本频率声明
    freq_map = {
        "HARD_OPT_CARDNAME": 1.0,
        "HARD_OPT_CARDNAME_VARIANT_LAUNCH": 1.0,
        "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF": 1.0,
        "HARD_OPT_PER_EFFECT": 1.0,
        "CHOOSE_ONE_PER_TURN": 1.0,
        "ONE_TIME_USE": 1.0,
        "SOFT_OPT": 1.5,
        "NO_RESTRICTION": 2.0,
    }
    if effect.frequency_restriction in freq_map:
        multipliers.append(freq_map[effect.frequency_restriction])
    
    # RESOURCE_BOUNDED计算
    if effect.frequency_restriction == "RESOURCE_BOUNDED":
        resource_limit = calculate_resource_bound(effect, card)
        multipliers.append(resource_limit)
    
    # 物理一次性修正（P35/P36/P42-GAP-5）
    physical_one_time = check_physical_one_time(effect, card)
    if physical_one_time:
        multipliers.append(1.0)
    
    # NO_RESTRICTION特殊修正
    if effect.frequency_restriction == "NO_RESTRICTION":
        # SS_SELF类主动效果默认折扣×1.5（P24-G13）
        if has_ss_self_atom(effect) and card.card_type == "MONSTER":
            multipliers.append(1.5)
        # 墓地触发回收效果物理约束×1.5（P36）
        if is_grave_recovery_effect(effect):
            multipliers.append(1.5)
    
    if not multipliers:
        return 1.0
    
    return min(multipliers)


def check_physical_one_time(effect: Effect, card: Card) -> bool:
    """
    检查效果是否物理上等价于ONE_TIME_USE。
    """
    # P35白名单：自身召唤触发+自身约束
    physical_one_time_triggers = {
        "ON_SUMMON", "ON_NORMAL_SUMMON", "ON_XYZ_SUMMON", "ON_SYNCHRO_SUMMON",
        "ON_FUSION_SUMMON", "ON_LINK_SUMMON", "ON_RITUAL_SUMMON"
    }
    if effect.trigger_condition in physical_one_time_triggers:
        if "这张卡" in effect.condition_text:
            return True
    
    # P42-GAP-5：Spirit怪兽回手物理一次性
    if (card.is_spirit or card.inferred_spirit):
        if any(atom.type == "SELF_RETURN_TO_HAND" for atom in effect.atoms):
            return True
    
    return False
```

---

## 补充 10：template_regex_generator.py —— 模板表驱动的正则生成器 (P46-ARCH-1)

这是框架 P46 提出的架构性改造的核心实现。

```python
"""
template_regex_generator.py
从OCG标准措辞模板表自动生成正则表达式。
解决"30个版本累计344次修补"的根本架构缺陷。
"""

import re
from typing import Optional
from dataclasses import dataclass, field

@dataclass
class RegexTemplate:
    template_id: str
    category: str           # 如 "frequency", "choose_one", "cost", "rider"
    template: str            # 含占位符 {NAME}/{N}/{选择|选} 的模板
    known_variants: list[str] = field(default_factory=list)
    target_output: str       # 解析目标（如枚举值、数据结构）
    priority: str              # "高" / "中" / "低"

class RegexGenerator:
    """
    从模板表生成正则。
    使用方法：
        gen = RegexGenerator()
        gen.add_template(...)
        pattern = gen.generate("FREQ_LAUNCH_001", NAME="青眼白龙")
        match = pattern.search(text)
    """
    
    def __init__(self):
        self.templates: dict[str, RegexTemplate] = {}
        self._init_default_templates()
    
    def _init_default_templates(self):
        """加载框架§2.0中定义的所有模板"""
        defaults = [
            # 频率限制模板
            RegexTemplate("FREQ_LAUNCH_001", "frequency",
                r'「(?P<name>[^」]+)」在1回合只能发动1张',
                [], "HARD_OPT_CARDNAME_VARIANT_LAUNCH", "高"),
            RegexTemplate("FREQ_LAUNCH_002", "frequency",
                r'这个卡名的卡在1回合只能发动1张',
                [r'这张卡名的卡1回合只能发动1张'], 
                "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF", "高"),
            RegexTemplate("FREQ_CARDNAME_001", "frequency",
                r'这个卡名的效果1回合只能使用1次',
                [], "HARD_OPT_CARDNAME", "高"),
            RegexTemplate("FREQ_PER_EFFECT_001", "frequency",
                r'这个卡名的(?:[①②③④⑤])(?:[①②③④⑤])?效果1回合各能使用1次',
                [r'1回合可以各使用1次'], "HARD_OPT_PER_EFFECT", "高"),
            RegexTemplate("FREQ_CHOOSE_001", "frequency",
                r'1回合1次.{0,10}(?:以下效果|从以下).{0,10}(?:选择|选)(?P<n>\d+)个(?:发动|适用)',
                [], "CHOOSE_ONE_PER_TURN", "高"),
            
            # CHOOSE_ONE模板
            RegexTemplate("CHOOSE_001", "choose_one",
                r'从以下效果(?:选择|选)(?P<n>\d+)个(?:发动|适用)',
                [], "CHOOSE_ONE", "高"),
            RegexTemplate("CHOOSE_UPGRADE_001", "choose_one",
                r'(?P<cost>.{0,30})来发动的场合.{0,5}(?:可以选|选)(?:两方|(?P<n>\d+)方)适用',
                [], "ConditionalChoiceUpgrade", "中"),
            
            # 费用模板
            RegexTemplate("OPT_COST_001", "cost",
                r'这张卡也能(?:把自己|通过).{0,30}(?:解放|送去墓地|除外)来发动',
                [], "OptionalAlternativeActivationCost", "中"),
            
            # 自伤模板
            RegexTemplate("SELF_DAMAGE_001", "atom",
                r'自己受到(?P<damage>\d+)伤害',
                [r'自己受到(?P<damage>\d+)点伤害'], "SELF_LP_DAMAGE", "中"),
            
            # 攻击限制模板
            RegexTemplate("RIDER_DIRECT_001", "rider",
                r'(?:这个|此)效果特殊召唤的怪兽不能直接攻击',
                [], "RIDER_CANNOT_DIRECT_ATTACK", "中"),
            RegexTemplate("RIDER_ATTACK_001", "rider",
                r'(?:这个|此)效果特殊召唤的怪兽不能攻击(?!.*直接)',
                [], "RIDER_CANNOT_ATTACK", "中"),
            
            # bullet CHOOSE_ONE模板
            RegexTemplate("BULLET_CHOOSE_001", "bullet",
                r'\n●(?P<content>.+?)(?=\n●|\n(?:\d+[．.：:]|$))',
                [], "bullet_item", "高"),
        ]
        
        for tmpl in defaults:
            self.add_template(tmpl)
    
    def add_template(self, tmpl: RegexTemplate):
        self.templates[tmpl.template_id] = tmpl
    
    def generate(self, template_id: str, **kwargs) -> re.Pattern:
        """
        生成正则表达式。
        
        参数 kwargs 用于替换模板中的占位符：
        - NAME → 具体卡名
        - N → 数字
        
        返回预编译的正则对象。
        """
        if template_id not in self.templates:
            raise ValueError(f"Unknown template: {template_id}")
        
        tmpl = self.templates[template_id]
        pattern = tmpl.template
        
        # 替换占位符
        if "NAME" in kwargs:
            pattern = pattern.replace("{NAME}", re.escape(kwargs["NAME"]))
        if "N" in kwargs:
            pattern = pattern.replace("{N}", str(kwargs["N"]))
        
        # 默认占位符替换为通配模式（若未提供具体值）
        pattern = pattern.replace("{NAME}", r'(?P<name>[^」]+)')
        pattern = pattern.replace("{N}", r'(?P<n>\d+)')
        pattern = pattern.replace("{选择|选}", r'(?:选择|选)')
        
        return re.compile(pattern, re.DOTALL)
    
    def match_template(self, text: str, template_id: str) -> Optional[re.Match]:
        """尝试用指定模板匹配文本"""
        pattern = self.generate(template_id)
        return pattern.search(text)
    
    def match_category(self, text: str, category: str) -> Optional[tuple[str, re.Match]]:
        """在指定类别中搜索第一个匹配的模板"""
        for tid, tmpl in self.templates.items():
            if tmpl.category == category:
                match = self.match_template(text, tid)
                if match:
                    return (tid, match)
        return None
    
    def add_known_variant(self, template_id: str, variant_regex: str):
        """添加已知变体（框架迭代中发现的文本变体）"""
        if template_id in self.templates:
            self.templates[template_id].known_variants.append(variant_regex)
```

---

## 补充 11：共享资源池竞争检测完整实现 (P30·ISSUE-1)

```python
@dataclass
class SharedResourcePool:
    pool_type: str          # "xyz_material" / "counter" / "atk_base" / "equip_slots"
    pool_identifier: str    # 素材类型/指示物名称/装备卡名
    max_capacity: int       # 初始池容量
    consuming_effects: list[int]  # 消耗此池的效果ID列表

def detect_shared_resource_pools(card: Card) -> list[SharedResourcePool]:
    """检测一张卡上的所有共享资源池"""
    pools = []
    
    # 1. 超量素材池
    if card.monster_type == "XYZ":
        detach_effects = []
        for effect in card.effects:
            for cost in effect.costs:
                if cost.type in ("COST_DETACH_XYZ_MATERIAL", "COST_DETACH_XYZ_MATERIAL_MULTI"):
                    detach_effects.append(effect.id)
                    break
        if len(detach_effects) >= 2:
            pools.append(SharedResourcePool(
                pool_type="xyz_material",
                pool_identifier="超量素材",
                max_capacity=2,  # 默认2素材（被消耗后可减少）
                consuming_effects=detach_effects
            ))
    
    # 2. 指示物池
    counter_effects_by_name = {}
    for effect in card.effects:
        for cost in effect.costs:
            if cost.type == "COST_REMOVE_COUNTERS":
                counter_name = cost.counter_name
                if counter_name not in counter_effects_by_name:
                    counter_effects_by_name[counter_name] = []
                counter_effects_by_name[counter_name].append(effect.id)
    
    for cname, eff_ids in counter_effects_by_name.items():
        if len(eff_ids) >= 2:
            pools.append(SharedResourcePool(
                pool_type="counter",
                pool_identifier=cname,
                max_capacity=3,  # 默认指示物上限（效果可能改变）
                consuming_effects=eff_ids
            ))
    
    return pools

def apply_shared_resource_penalty(icp_raw: float, card: Card, pools: list[SharedResourcePool]) -> float:
    """应用共享资源池竞争惩罚"""
    penalty = 0.0
    
    for pool in pools:
        consuming_effects = [e for e in card.effects if e.id in pool.consuming_effects]
        if len(consuming_effects) < 2:
            continue
        
        # 按价值排序，最优效果全额，其余35%
        sorted_effects = sorted(consuming_effects, 
                                key=lambda e: get_effect_icp_raw(e, card), 
                                reverse=True)
        
        naive_sum = sum(get_effect_icp_raw(e, card) for e in sorted_effects)
        adjusted = get_effect_icp_raw(sorted_effects[0], card)
        for e in sorted_effects[1:]:
            adjusted += get_effect_icp_raw(e, card) * 0.35
        
        penalty += naive_sum - adjusted
    
    return clamp(icp_raw - penalty, 0.0, 10.0)
```

---

## 补充 12：复合coverage折扣系数的统一规则 (AMBIG)

框架多处出现类似 `0.90 × 0.92 × 0.90 = 0.745` 的复合折扣，其中第三个 0.90 被描述为"组合折中系数"。以下统一规则：

```python
def composite_discount(*discounts: float) -> float:
    """
    统一复合折扣计算规则。
    
    规则：
    1. N=1：直接返回该折扣
    2. N=2：两值之积
    3. N≥3：两值之积 × 0.90^(N-2)（每多一个约束，额外折中系数×0.90）
    
    理由："第三个0.90"反映多个条件同时满足的额外门槛——
    当场上同时需要"己方怪兽参战"+"排除自身"+"在伤害步骤"三个条件时，
    其组合概率低于两两独立概率的简单乘积。每个额外约束增加约10%的组合门槛。
    """
    if len(discounts) == 0:
        return 1.0
    if len(discounts) == 1:
        return discounts[0]
    
    result = 1.0
    for d in discounts:
        result *= d
    
    # N-2个额外的折中系数
    for _ in range(len(discounts) - 2):
        result *= 0.90
    
    return result

# 示例：
# composite_discount(0.90, 0.92) → 0.828（2个约束，无额外折中）
# composite_discount(0.90, 0.92, 0.25) → 0.90×0.92×0.25×0.90 = 0.186（3个约束，1个折中）
```

---

## 补充 13：self_excluded 乘数常量集中管理 (AMBIG)

```python
# 触发源层面self_excluded（影响timing_window_multiplier）
TRIGGER_SOURCE_SELF_EXCLUDED_MULTIPLIER = 0.92

# 原子目标层面self_excluded（影响quality_multiplier）  
TARGET_SCOPE_SELF_EXCLUDED_MULTIPLIER = 0.92

# 说明：两值恰好相等的理由：两种排除的语义高度相似——
# "排除自身"意味着在满足条件的候选池中自身不参与，
# 无论此排除作用于触发源还是原子目标，收窄比例相近。
# 若未来需要独立调整（例如触发源排除比目标排除对窗口影响更大），
# 在此处分离常量即可。
```

---

## 补充 14：probability_tables.py 完整概率常量 (SCATTER)

```python
"""
probability_tables.py
所有概率常量和查找表的集中管理。
修改任何概率值时只需改此文件。
"""

# === timing_word 乘数 ===
TIMING_WORD_MULTIPLIER = {
    "IF": 1.0,
    "WHEN": 0.85,
    "AT_THE_MOMENT_OF": 1.0,  # P42-CR-2修正
}

# === Spell Speed 乘数 ===
SPELL_SPEED_MULTIPLIER = {
    0: 1.0,   # 不进入连锁（PASSIVE等）
    1: 1.0,   # SS1通常效果
    2: 1.3,   # SS2速攻/陷阱/Quick Effect
    3: 1.5,   # SS3反击陷阱（更高速，可反制SS2）
}

# === 来源位置乘数（source_location_multiplier） ===
SOURCE_LOCATION_MULTIPLIER = {
    "HAND": 0.8,
    "DECK": 1.6,
    "GY": 1.5,
    "BANISH": 1.4,
    "EXTRA_DECK": 1.6,          # 从额外卡组绕过正规出场
    "EXTRA_DECK_FORMAL": 1.2,   # 正规召唤从额外出场
    "FIELD": 0.9,
}

# === Quality Multiplier（scope收窄 → 质量乘数） ===
QUALITY_MULTIPLIER = {
    "SELF_ONLY": 1.0,           # 仅自身（无范围不确定性）
    "EXACT_NAME": 0.90,         # 精确卡名
    "ARCHETYPE": 0.65,          # 单字段
    "ARCHETYPE_MONSTER": 0.55,  # 字段怪兽（比字段卡更窄）
    "ARCHETYPE_CARD": 0.60,     # 字段卡（含魔陷）
    "RACE": 0.80,               # 单种族
    "ATTRIBUTE": 0.80,          # 单属性
    "LEVEL_EXACT": 0.75,        # 精确等级
    "LEVEL_RANGE": 0.70,        # 等级范围
    "ATK_RANGE": 0.72,          # ATK范围
    "MONSTER_CARD_TYPE_SINGLE": 0.75,  # 单一怪兽卡类型（如仅"融合怪兽"）
    "ABILITY": 0.70,            # 能力标签（如"灵魂" / "调整"）
    "CARD_TYPE": 0.85,          # 卡片类型（怪兽/魔法/陷阱）
    "AND_COMPACT_PENALTY": 0.95, # 双scope AND的折中系数
    "ANY_MONSTER": 1.0,         # 任意怪兽
    "ANY_CARD": 1.0,            # 任意卡
}

# === CompoundTrigger 阶段存活概率 ===
PHASE_SURVIVAL_PROB = {
    "ON_END_PHASE": 0.70,
    "ON_STANDBY_PHASE": 0.85,
    "ON_BATTLE_PHASE": 0.90,
    "ON_MAIN_PHASE": 0.95,
}

# === TriggerConstraint 专用乘数 ===
TRIGGER_CONSTRAINT_MULTIPLIER = {
    "DESTROYED_BY_ARCHETYPE_EFFECT": 0.40,   # 被本家效果破坏
    "FIELD_HAS_SPECIFIC_CARD": 0.60,         # 场上存在特定卡名
    "FIELD_CONDITION": 0.85,                 # 通用场上条件
    "SELF_IN_GY": 0.85,                      # 自身在墓地
    "SELF_IN_BANISH": 0.80,                  # 自身在除外区
    "SELF_IN_MONSTER_ZONE": 0.92,            # 自身在怪兽区
    "SELF_MONSTER_IN_BATTLE": 0.90,          # 己方怪兽参战
    "EXCLUDES_SELF_AS_PARTICIPANT": 0.92,    # 排除自身参战
    "GY_HAS_ARCHETYPE_CARDTYPE": 0.70,       # 墓地有特定字段+卡片类型
    "GENERIC_TRIGGER_CONSTRAINT": 0.85,      # 其他未分类TriggerConstraint的默认折扣
}

# === ATK等级期望中位数（用于quality_multiplier计算） ===
# 已在补充5中定义，此处不再重复

# === MAT/DB概率期望默认值 ===
DEFAULT_HANDTRAP_RATE = 0.30      # 对方起手有手坑的概率（对局内部用）
DEFAULT_BOARD_BREAKER_RATE = 0.25 # 对方有解场卡的概率
ZERO_SELF_RESTRICTION_THRESHOLD = 0.70  # DB零自肃概率期望阈值（P39-6）
```

---

## 补充 15：完整算法流程修正版（含迭代收敛） (IMPL)

```python
"""
scoring_engine.py
修正版完整算法流程，整合所有补充项。
"""

def score_card(C: Card, deck_D: list[Card], opponent_deck_O: Optional[list[Card]] = None) -> dict:
    """
    综合评分入口。整合：
    - ICP独立计算（无跨卡依赖）
    - ACC依赖D上下文
    - SYN通过定点迭代收敛
    - MAT依赖对手卡组O
    - EFF依赖ICP_raw
    
    返回: {
        "total": 0~100,
        "D1_ICP": 0~10,
        "D2_ACC": 0~10,
        "D3_SYN": 0~10,
        "D4_MAT": 0~10 or None,
        "D5_EFF": 0~10,
        "roles": [str, ...],
    }
    """
    # Step 0: 解析（假设Card已从数据库加载并解析）
    # parsed_C = C  (Card对象已含所有解析信息)
    
    # Step 1: 过滤SUMMON_RULE效果
    for effect in C.effects:
        if effect.trigger_condition == "SUMMON_RULE":
            effect.atoms = []
    
    # Step 2: 计算D₁ (ICP) - 无跨卡依赖，可直接算
    icp_raw = calculate_icp_raw_contribution(C)
    
    # 共享资源池竞争惩罚
    pools = detect_shared_resource_pools(C)
    icp_raw = apply_shared_resource_penalty(icp_raw, C, pools)
    
    # 设计性自毁成本
    self_destruct_cost = calculate_self_destruct_design_cost(C)
    icp_raw -= self_destruct_cost
    
    # 资源转换效率bonus
    resource_conversion_bonus = calculate_resource_conversion_bonus(C)
    icp_raw += resource_conversion_bonus
    
    icp = clamp(icp_raw * ICP_SCALE_FACTOR, 0, 10)
    
    # Step 3: 计算D₂ (ACC)
    isd = calculate_isd(C, deck_D)
    search_acc = calculate_searchability(C, deck_D)
    cond = calculate_conditions(C, deck_D)
    acc = 0.35 * isd + 0.35 * search_acc + 0.30 * cond
    acc = clamp(acc, 0, 10)
    
    # Step 4: 计算D₃ (SYN) - 需要迭代收敛
    # 先获取D中所有卡的ICP（用于TI/TO计算）
    all_icp_scores = {card.name: calculate_icp(card) for card in deck_D}
    
    deck_strategy = identify_strategy(deck_D)
    ti = calculate_trigger_in(C, deck_D, all_icp_scores)
    to = calculate_trigger_out(C, deck_D, all_icp_scores)
    ns = calculate_negative_synergy(C, deck_D)
    roles = classify_roles(C, deck_D)
    role_score = calculate_role_match(roles, deck_D, deck_strategy)
    trait_syn = calculate_trait_synergy(C, deck_D)
    
    # cost_synergy_bonus（从ICP迁移到SYN）
    cost_syn_bonus = calculate_cost_synergy_bonus(C, deck_D)
    
    syn = aggregate_synergy(ti, to, ns, role_score, trait_syn, cost_syn_bonus)
    syn = clamp(syn, 0, 10)
    
    # Step 5: 计算D₄ (MAT)
    if opponent_deck_O:
        db = calculate_disruption_bypass(C, opponent_deck_O)
        obb = calculate_opponent_board_breaking(C, opponent_deck_O)
        vul = calculate_vulnerability(C, opponent_deck_O)
        mat = 0.35 * db + 0.35 * obb + 0.30 * vul
        mat = clamp(mat, 0, 10)
    else:
        mat = None
    
    # Step 6: 计算D₅ (EFF)
    eff = calculate_efficiency(C, icp_raw)
    eff = clamp(eff, 0, 10)
    
    # Step 7: 聚合总分
    if mat is not None:
        weights = [0.20, 0.25, 0.30, 0.15, 0.10]
        values = [icp, acc, syn, mat, eff]
    else:
        weights = [0.235, 0.294, 0.353, 0, 0.118]
        values = [icp, acc, syn, 5.0, eff]  # mat用中性值5.0占位
    
    total = sum(w * v for w, v in zip(weights, values)) * 10
    
    return {
        "total": round(total, 1),
        "D1_ICP": round(icp, 1),
        "D2_ACC": round(acc, 1),
        "D3_SYN": round(syn, 1),
        "D4_MAT": round(mat, 1) if mat is not None else None,
        "D5_EFF": round(eff, 1),
        "roles": roles,
    }
```

---

## 补充 16：ISD计算子函数 (GAP)

框架 §4.1.1 描述了ISD的概念但缺少具体计算函数：

```python
def calculate_isd(C: Card, deck_D: list[Card]) -> float:
    """
    计算一张卡的出场难度（Inherent Summoning Difficulty）。
    返回值 0~10。得分越高 = 越容易出场。
    
    基础分数 = 10（满分）
    每有一个困难 → 扣分
    """
    base = 10.0
    
    # === 主卡组怪兽 ISD ===
    if C.card_type == "MONSTER" and C.monster_type not in (
        "FUSION", "SYNCHRO", "XYZ", "LINK"
    ):
        # 通常怪兽 / 效果怪兽（主卡组）
        level = C.level or 4
        
        if C.cannot_be_normal_summoned and C.cannot_be_special_summoned:
            return 0.0  # 完全不能出场
        
        if C.cannot_be_normal_summoned:
            # 只能特召出场
            if has_self_ss(C):
                base = 8.0  # 可通过自身效果特召
            else:
                base = 5.0  # 需要其他卡特召
        else:
            # 可通常召唤
            if level <= 4:
                base = 9.5  # 不耗祭品，随时可通召
            elif level <= 6:
                base = 7.0  # 需要1只祭品
                base += tribute_ease(C, deck_D)  # 祭品供给修正
            else:
                base = 5.0  # 需要2只祭品
                base += tribute_ease(C, deck_D)
            
            # 自跳手段（不占通召权）
            if has_self_ss(C):
                base = max(base, 9.0)  # 自跳后ISD至少9.0
        
        # Spirit怪兽ISD折扣（P43-GAP-2）
        if C.is_spirit or C.inferred_spirit:
            base -= 0.5  # Spirit回手需要再出场
        
        # 二重怪兽修正
        if C.is_gemini:
            base -= 0.3  # 再度召唤需要额外通召权
    
    # === 额外卡组怪兽 ISD ===
    elif C.monster_type in ("FUSION", "SYNCHRO", "XYZ", "LINK"):
        base = calculate_extra_deck_isd(C, deck_D)
    
    # === 魔法卡 / 陷阱卡 ISD ===
    elif C.card_type in ("SPELL", "TRAP"):
        base = 9.5  # 魔法卡从手卡直接发动，陷阱卡需盖放一回合
        if C.card_type == "TRAP" and C.trap_type != "COUNTER":
            base -= 1.5  # 陷阱卡延迟发动
    
    return clamp(base, 0, 10)

def tribute_ease(C: Card, deck_D: list[Card]) -> float:
    """
    祭品供给便利性修正。
    检查D中是否有能提供额外祭品/代用祭品的卡。
    """
    bonus = 0.0
    for other in deck_D:
        if other.name == C.name:
            continue
        for effect in other.effects:
            # Token生成（提供祭品）
            if has_atom_with_scope(effect, "SS_TOKEN", SELF_ONLY):
                bonus += 0.5
            # 双重祭品（USE_FACILITATION TRIBUTE_SUBSTITUTE）
            if effect.trigger_condition == "USE_FACILITATION":
                if any(cost.type == "TRIBUTE_SUBSTITUTE_DOUBLE" for cost in effect.costs):
                    bonus += 0.8
    return clamp(bonus, -1.0, 2.0)
```

---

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

## 补充 17：魔法·陷阱卡的触发条件分类体系 (GAP)

### 17.1 问题

框架 §2.4 的触发条件体系完全从怪兽视角设计——IGNITION（主要阶段主动发动）、ON_SUMMON（召唤触发）、ON_DESTROYED（被破坏触发）等全部基于"怪兽在场→事件触发"模型。**魔法卡和陷阱卡没有召唤事件、没有离场触发（除少数例外），但框架未定义魔陷卡应如何分类。**

这导致解析器对大量魔陷卡返回 `UNKNOWN` 触发条件（审计显示 ~3,000 张卡），虽然效果原子被正确提取，但 timing_window 取回退值 0.50（UNKNOWN默认），而非正确的 1.0（主动发动）。

### 17.2 按卡片类型的触发条件继承规则

**规则：魔法·陷阱卡的触发条件不由文本推断，由其卡片类型自然决定。**

| 卡片类型 | 触发条件 | spell_speed | timing_window | 说明 |
|---------|----------|-------------|---------------|------|
| 通常魔法 (NORMAL SPELL) | `IGNITION` | 1 | 1.0 | 仅己方主要阶段从手卡主动发动 |
| 速攻魔法 (QUICKPLAY SPELL) | `IGNITION` | 2 | 1.0 | 己方回合可手发/盖放后对方回合可发 |
| 仪式魔法 (RITUAL SPELL) | `IGNITION` | 1 | 1.0 | 发动仪式召唤，仅己方主要阶段 |
| 通常陷阱 (NORMAL TRAP) | `IGNITION` | 2 | 1.0 | 盖放后下回合起可发（对方回合也可） |
| 永续陷阱 (CONTINUOUS TRAP) | `PASSIVE` + `IGNITION` | 2 | 1.0 | 持续效果为PASSIVE，起动效果为IGNITION |
| 反击陷阱 (COUNTER TRAP) | `IGNITION` | 3 | 1.0 | 最高 spell_speed，响应对方发动后连锁 |
| 永续魔法 (CONTINUOUS SPELL) | `PASSIVE` + `IGNITION` | 1 | 1.0 | 同永续陷阱，spell_speed=1 |
| 装备魔法 (EQUIP SPELL) | `IGNITION` | 1 | 1.0 | 发动时选目标，装备后PASSIVE增益 |
| 场地魔法 (FIELD SPELL) | `PASSIVE` + `IGNITION` | 1 | 1.0 | 场地持续效果+可能有的起动效果 |

**关键例外：**
- 部分永续陷阱有"卡的发动时的效果处理"（如"这张卡的发动时，可以..."），这在OCG中属于卡的发动时适用的效果，不是独立的效果编号。框架中应作为该卡 `IGNITION` 效果的 atom 提取，不创建独立的 ON_ACTIVATION 效果。
- 部分永续魔法/陷阱有被动触发式效果（如"1回合1次，自己把魔法卡发动的场合才能发动"），此时触发条件不从卡片类型继承，而按正常的ON_*流程判定。
- 部分陷阱卡（如"强制脱出装置"）无触发条件——它们是"free chain"陷阱，可在任意时机发动。此类卡的触发条件 = `IGNITION`（主动选择时机发动），spell_speed=2。

### 17.3 判定流程

```
对于 card_type ∈ {SPELL, TRAP}：
1. 先检查文本是否含明确的ON_*触发条件（如"对方把怪兽特殊召唤的场合才能发动"）
   → 若有，按正常ON_*流程判定（不继承卡片类型默认）
2. 若文本含持续效果关键词（"只要这张卡在场上存在" + 无"发动"关键词）
   → 该部分为 PASSIVE
3. 若文本含"才能发动" 且无ON_*匹配
   → IGNITION（spell_speed由卡片类型决定：陷阱=2, 速攻魔法=2, 其他=1）
4. 若以上均不匹配
   → IGNITION（默认：魔法陷阱是主动发动的卡）
```

### 17.4 对ICP计分的影响

魔陷卡使用卡片类型默认触发条件后：
- timing_window 从 0.50（UNKNOWN）修正为 1.0（IGNITION）→ ICP贡献翻倍
- spell_speed 从文本推断改为卡片类型决定 → 更准确
- EFFECTIVENESS（§5）中的"发动时机灵活度"正确反映：速攻魔法(SS2) > 通常魔法(SS1); 反击陷阱(SS3) > 通常陷阱(SS2)

---

## 补充 18：原子提取简化措辞模式 (GAP)

### 18.1 问题

框架 §3.2.1 定义的原子提取正则基于"完整OCG标准措辞"，如 `从卡组.{0,15}加入手卡` 要求明确写出"从卡组"。但实际文本中存在大量简化措辞：
- "那张卡破坏" → 无来源限定、无scope的bare destruction
- "加入手卡" → 未写明"从卡组"（上下文隐含）
- "特殊召唤" → 未写明来源区域
- "回到卡组" → 无"对方/自己"限定

审计显示 ~2,754 张卡存在"0原子但文本含效果关键词"的问题，核心原因是原子提取正则对简化措辞覆盖不足。

### 18.2 补充的原子提取模式

在现有 `extract_atoms` 流程末尾，新增回退模式（仅在前述精确模式均未匹配时生效）：

```python
# === 回退：简化措辞原子提取（仅当精确模式未命中时） ===

# BARE_DESTROY: "(那张/那些/这些)卡破坏" + 无明确来源
if not any(a.type == 'DESTROY' for a in atoms):
    if re.search(r'(?:那张|那些|这些|场上的|对方场上|自己场上).{0,10}破坏', text):
        atoms.append(AtomEffect(type='DESTROY', base_value=1.8,  # 略低，因无scope = 泛用
                                scopes_groups=[]))

# BARE_SEARCH: "加入手卡" 无"从卡组"前缀
if not any(a.type and a.type.startswith('SEARCH') for a in atoms):
    if re.search(r'(?:加入手卡|加入到手卡)', text) and '从卡组' not in text:
        # 不标注source_location（上下文决定），base_value略低
        atoms.append(AtomEffect(type='SEARCH_ANY_CARD', base_value=1.2))

# BARE_SS: "特殊召唤" 无来源区域
if not any(a.type and (a.type.startswith('SS_') or 'SUMMON' in a.type) for a in atoms):
    if '特殊召唤' in text and not re.search(r'从(?:卡组|手卡|墓地|除外|额外卡组)', text):
        atoms.append(AtomEffect(type='SS_UNSPECIFIED', base_value=1.0,
                                source_locations={'UNKNOWN'}))

# BARE_SPIN: "回到卡组" 无明确对方/自己
if not any(a.type == 'SPIN' for a in atoms):
    if re.search(r'(?:回到|返回)卡组', text):
        atoms.append(AtomEffect(type='SPIN', base_value=1.5))  # 泛用回卡组

# BARE_BOUNCE: "回到手卡" + 对方
if not any(a.type == 'BOUNCE' for a in atoms):
    if re.search(r'(?:回到|返回).{0,5}手卡', text) and '对方' in text:
        atoms.append(AtomEffect(type='BOUNCE', base_value=1.3))

# BARE_MILL: "送去墓地" 从卡组 无"对方"上下文
if not any(a.type == 'MILL_DECK_TOP' for a in atoms):
    if re.search(r'从卡组.{0,15}(?:送去墓地|送入墓地)', text):
        atoms.append(AtomEffect(type='MILL_DECK_TOP', base_value=0.6))
```

### 18.3 简化措辞原子的base_value调整

简化措辞的原子因缺少scope/来源限定，base_value应在原完整措辞的60~85%之间：

| 原子类型 | 完整措辞base_value | 简化措辞base_value | 折扣原因 |
|---------|-------------------|-------------------|---------|
| DESTROY | 2.0 | 1.8 | 无scope限定 → 泛用但质量略低 |
| SEARCH | 1.5~1.6 | 1.2 | 无来源标注 → 不支持source_location bonus |
| SS_UNSPECIFIED | N/A (新) | 1.0 | 无来源 = 最低价值（通常是对手场上SS） |
| SPIN | 1.8 | 1.5 | 无"对方/自己"区分 |
| BOUNCE | 1.5 | 1.3 | 同上 |

---

## 补充 19：PASSIVE上下文下的NEGATE原子提取排除规则 (GAP)

### 19.1 问题

框架 §3.2.1 G 定义了 NEGATE 原子（NEGATE_EFFECT_ONLY、NEGATE_EFFECT_AND_DESTROY 等），但未区分"主动无效"（对方发动效果→连锁无效）和"永续阻止"（只要这张卡在场上存在，对方不能发动XX）。

在 PASSIVE 或 PASSIVE_SUBSTITUTE 触发条件下，文本中的"不能发动"、"效果无效"等关键词表示的是**持续预防**（永续效果/永续类效果），不是**反应式无效**（进入连锁的无效效果）。但当前代码将两类均提取为 NEGATE 原子，导致 ~131 张卡的 PASSIVE 效果被错误赋予 NEGATE 价值。

### 19.2 判定规则

**规则：若 Effect 的 trigger_condition ∈ {PASSIVE, PASSIVE_SUBSTITUTE, PENDULUM_SCALE_PASSIVE}，则不应提取 NEGATE 类原子。**

理由：
- PASSIVE效果是"只要这张卡在场上存在，[效果]"——这是持续适用的规则，对方无法以"发动卡/效果"的方式应对（只能以"先去除C再发动"的方式绕过）
- NEGATE 原子的价值来自"反应窗口"（对方发动→我连锁无效）——PASSIVE没有这个窗口
- PASSIVE的"不能"效果应通过 LOCK 原子建模（如 LOCK_ACTIVATE_SPELL、LOCK_ACTIVATE_TRAP），它反映的是持续封锁价值，而非一次性的无效+破坏价值

### 19.3 例外

以下情况即使在 PASSIVE 上下文中也应提取 NEGATE：
- 文本明确描述一次性的无效：如"1回合1次，对方把怪兽的效果发动时才能发动。那个发动无效并破坏。"——此效果虽在 PASSIVE 卡上，但有独立的 ON_OTHER_CARD_ACTIVATE 触发（不是PASSIVE的一部分），会在独立的 Effect 对象中被正确解析。

### 19.4 代码实现

```python
def _extract_negate(atoms, text, card, trigger_condition):
    # 补充19：PASSIVE上下文不提取NEGATE
    if trigger_condition in (T.PASSIVE, T.PASSIVE_SUBSTITUTE, T.PENDULUM_SCALE_PASSIVE):
        return
    # ... 原有NEGATE提取逻辑 ...
```

---

## 补充 20：ON_ACTIVATION_CONDITIONAL 扩展——非场上条件的魔陷发动 (GAP)

### 20.1 问题

框架 §2.4 定义 `ON_ACTIVATION_CONDITIONAL` 为"自己/对方场上有[条件]的场合才能发动"，触发条件仅限于**场上条件**。但实际存在大量非场上条件的魔陷发动限制：
- LP条件："自己基本分比对方少的场合才能发动"
- 手卡条件："自己手卡是0张的场合才能发动"
- 墓地条件："自己墓地有[XX]存在的场合才能发动"
- 除外条件："自己的除外状态的卡有3张以上的场合才能发动"
- 卡组条件："自己卡组的卡在5张以下的场合才能发动"
- 回合条件："这个卡名的卡在1回合只能发动1张"（频率限制，非发动条件）

这些条件被当前框架部分捕获为 TriggerConstraint（如 SELF_LP_LOWER、GY_HAS_ARCHETYPE_CARDTYPE），但触发条件本身仍被归类为 IGNITION 或 UNKNOWN，未正确反映"有发动条件，但仍是主动发动"的语义。

### 20.2 扩展定义

`ON_ACTIVATION_CONDITIONAL` 的覆盖范围应从"场上条件"扩展为"任意游戏状态条件"：

| 条件类型 | 示例文本 | TriggerConstraint 映射 |
|---------|---------|----------------------|
| 场上条件 | "自己场上有「XX」存在的场合才能发动" | FIELD_CONDITION |
| LP条件 | "自己基本分比对方少的场合才能发动" | SELF_LP_LOWER |
| 墓地条件 | "自己墓地有「XX」仪式魔法卡存在的场合才能发动" | GY_HAS_ARCHETYPE_CARDTYPE |
| 手卡条件 | "自己手卡是0张的场合才能发动" | (新增) HAND_EMPTY |
| 除外条件 | "自己的除外状态的卡有3张以上的场合才能发动" | (新增) BANISH_COUNT |
| 卡组条件 | "自己卡组的卡在5张以下的场合才能发动" | (新增) DECK_COUNT |

### 20.3 判定流程

```
对于 card_type ∈ {SPELL, TRAP}：
1. 若文本含"才能发动"且含"的场合"模式 → 检查条件类型
   a. 含场上描述（"场上"+"存在"） → ON_ACTIVATION_CONDITIONAL + FIELD_CONDITION constraint
   b. 含LP描述 → ON_ACTIVATION_CONDITIONAL + SELF_LP_LOWER constraint
   c. 含墓地条件 → ON_ACTIVATION_CONDITIONAL + GY_HAS_ARCHETYPE_CARDTYPE constraint
   d. 含其他游戏状态 → ON_ACTIVATION_CONDITIONAL + 对应constraint
2. 若无"的场合"但含"才能发动" → IGNITION（无条件发动）
```

### 20.4 timing_window 影响

`ON_ACTIVATION_CONDITIONAL` 的 timing_window 始终 = 1.0（发动时机可控），但 TriggerConstraint 提供额外折扣：
- FIELD_CONDITION ×0.85
- SELF_LP_LOWER ×0.80
- GY_HAS_ARCHETYPE_CARDTYPE ×0.70
- HAND_EMPTY ×0.75
- BANISH_COUNT ×0.70
- DECK_COUNT ×0.85

多个条件同时存在的复合折扣 = min(各条件乘数)。

---

## 补充 21：`is_negate` 判定规则细化——独立去除句不应被误判 (GAP)

### 21.1 问题

框架 §3.2.1 定义了 `is_negate` 标志用于阻止从否定效果（"那个效果无效并破坏"）中错误提取 DESTROY/BANISH 等去除原子。但当前判定正则：

```python
is_negate = (
    bool(re.search(r'(?:那个|该|那些|对象).{0,10}(?:效果|发动|召唤).{0,10}(?:无效|破坏)', text)) or
    ...
)
```

对"那些卡破坏"（独立去除句，非否定语境）也返回 True——因为"那些"匹配第一组、"破坏"匹配最后一组，中间即使没有"效果|发动|召唤"也能通过 `.{0,10}` 短路匹配。

这导致所有含"那些"+"破坏"的独立去除效果（如废品破坏王、暗黑界的龙神等）的全部去除原子被跳过。审计显示约 **800+ 个怪兽效果**因此丢失 DESTROY/BANISH 原子。

### 21.2 修正规则

`is_negate` 应仅在以下两种")明确否定语义"模式下为 True：

**模式A：否认效果+破坏（否定对方的发动的卡）**
- "那个效果无效并破坏" → is_negate = True
- "那个发动无效并破坏" → is_negate = True
- "那次特殊召唤无效并破坏" → is_negate = True
- 关键："无效" 和 "破坏" 必须在同一句中，且"无效"在前

**模式B：不能对应发动（Anti-chain）**
- "不能对应这个效果的发动把魔法·陷阱·怪兽的效果发动" → is_negate = True
- 关键："不能对应" + 发动

**以下模式不应设为 is_negate：**
- "那些卡破坏" — 独立去除句，无"无效"上下文
- "那张卡除外" — 同上
- "选对方场上1张卡破坏" — 明确的非否定去除
- "这张卡被破坏时" — 触发条件描述，非否定语义

### 21.3 修正后的判定正则

```python
def _is_negate_context(text: str) -> bool:
    """判定文本是否处于否定语义上下文（应阻止去除原子提取）"""
    # 模式A：无效+破坏在同一个语义单元中
    if re.search(r'(?:那个|该|那次).{0,5}(?:效果|发动|召唤).{0,5}无效', text):
        if re.search(r'破坏', text):
            return True
    if re.search(r'(?:无效|不能发动).{0,10}(?:那个|该|那次)', text):
        return True
    # 模式B：Anti-chain
    if re.search(r'不能对应.{0,10}发动', text):
        return True
    return False
```

### 21.4 对评分的影响

修正后，~800个被误跳过的去除原子将被正确提取，对应卡的 DESTROY/BANISH ICP 贡献恢复。

---

## 补充 22：旧卡非PSCT文本的触发条件回退规则 (GAP)

### 22.1 问题

框架 §2.4 的 IGNITION 判定以"才能发动"为核心关键词：

```
11. CONDITIONAL_IGNITION
   if '才能发动' in text:
       ...
       return T.IGNITION
```

但在第9期统一PSCT（效果文本规范）之前，大量旧卡使用非标准措辞：

| 旧卡措辞 | 标准PSCT对应 | 当前判定 |
|---------|------------|---------|
| "可以...发动" | "才能发动" | 漏判→UNKNOWN |
| "...场合，可以..." | "...的场合才能发动" | 漏判→UNKNOWN |
| "1回合1次，..." | "1回合1次，...才能发动" | 漏判→UNKNOWN |
| "自己的主要阶段时，..." | "自己主要阶段才能发动" | 漏判→UNKNOWN |
| 无触发词，直接描述效果 | IGNITION | 漏判→UNKNOWN |

这导致约 **800+ 张旧怪兽卡**的触发条件被误判为 UNKNOWN。

### 22.2 回退规则

**规则：若文本不含任何 ON_* 触发事件模式，但含主动发动语义关键词，则回退为 IGNITION。**

主动发动语义关键词（按优先级）：
1. `才能发动` — 标准PSCT（已在框架中覆盖）
2. `可以发动` — 旧卡变体（如"选择对方场上1只怪兽可以发动"）
3. `可以.{0,20}(?:特殊召唤|加入手卡|破坏|除外|送去墓地)` — 旧卡"可以+效果动词"模式
4. `1回合1次` — 频率限制暗示这是一个可主动发动的效果
5. `自己的主要阶段` — 明确的时机窗口，暗示主动发动
6. `发动。` — 句末发动声明（旧卡格式）

### 22.3 判定流程修正

在现有 `_detect_trigger` 的步骤11（IGNITION判定）中，扩展"才能发动"检查为：

```python
# 步骤11：扩展IGNITION判定
has_activation_marker = (
    '才能发动' in text or           # 标准PSCT
    '可以发动' in text or            # 旧卡变体
    bool(re.search(r'可以.{0,20}(?:特殊召唤|加入手卡|破坏|除外|送去墓地)', text)) or
    '1回合1次' in text or            # 频率限制暗示
    '自己的主要阶段' in text or       # 时机窗口暗示
    bool(re.search(r'发动[。]', text))  # 句末发动声明
)

if has_activation_marker and no_on_event_matched:
    # 进一步判断来源位置
    if re.search(r'(?:这张卡|此卡)在手卡.{0,10}墓地', text):
        return T.CONDITIONAL_IGNITION_FROM_HAND_GY
    if re.search(r'(?:这张卡|此卡)在手卡', text):
        return T.CONDITIONAL_IGNITION_FROM_HAND
    # ... 其他位置判断 ...
    return T.IGNITION
```

### 22.4 边界保护

为避免旧卡回退规则误覆盖真正的 ON_* 触发效果，需满足：
- 在回退到 IGNITION 之前，必须确保所有 ON_* 模式（步骤7-10）均未命中
- 若文本同时含"时"或"场合" + 明确的被动事件关键词（"被破坏"、"被送去墓地"等），ON_* 触发判定应优先于回退规则
- "可以发动"检测仅适用于"可以"作为助动词修饰"发动"的场合，不适用于"对手可以发动"等描述对方行为的场景

---

## 补充 23：SUMMON_RULE 召唤规则变体覆盖 (GAP)

### 23.1 问题

框架 §2.4.1.2 定义的 SUMMON_RULE 判定正则为：

```
"才能从额外卡组特殊召唤" 或 "不能通常召唤。必须用[方式]才能特殊召唤"
```

但实际 OCG 文本中存在多种召唤规则变体未被覆盖：

| 变体 | 示例 | 当前判定 |
|------|------|---------|
| "不用XX召唤不能特殊召唤" | 流天类星龙"不用同调召唤不能特殊召唤" | 漏判→UNKNOWN |
| "这张卡不能特殊召唤" | 炎狱死亡枪手"这张卡不能被特殊召唤" | 漏判→UNKNOWN |
| "只能通过XX来召唤" | "只能通过解放...来召唤" | 漏判→UNKNOWN |
| "这张卡用XX才能特殊召唤" | "这张卡用融合召唤才能特殊召唤" | 部分覆盖 |
| "必须用XX才能从额外卡组特殊召唤" | 标准PSCT | 已覆盖 |

### 23.2 补充的正则模式

```python
SUMMON_RULE_PATTERNS = [
    # 标准PSCT
    r'才能从额外卡组特殊召唤',
    r'不能通常召唤.{0,20}必须用',
    # 变体1：否定型召唤规则
    r'不用.{0,10}(?:召唤|特殊召唤).{0,5}不能(?:特殊召唤|召唤)',
    # 变体2：禁止特殊召唤声明
    r'(?:这张卡|此卡)不能(?:特殊召唤|被特殊召唤)',
    # 变体3：唯一召唤方式声明
    r'只能通过.{0,20}(?:来召唤|才能特殊召唤|来特殊召唤)',
    # 变体4：旧卡格式
    r'这张卡用.{0,10}才能(?:从.{0,10})?特殊召唤',
]
```

### 23.3 SUMMON_RULE 的处理

SUMMON_RULE 不是效果——它不进入连锁、不需要发动声明。框架已正确定义其处理方式：
- spell_speed = 0
- atoms 强制为空
- ICP 计分中完全跳过
- 仅在 ISD (§4.1.2) 中作为素材约束和替代出场路径禁用依据

补充23仅扩展识别正则，不改变处理逻辑。

---

## 补充 24：缺失原子类型定义 (GAP)

### 24.1 问题

框架 §3.2.1 定义了 ~30 种原子类型，但全卡池审计发现以下常见效果类型完全没有对应原子。这些效果虽不直接改变场面优劣，但对单卡强度评估至关重要（ATK临时变化影响战斗价值、指示物影响后续展开、里侧化是软去除等）。

### 24.2 新增原子类型

| 原子类型 | base_value | 说明 | 典型文本 | 影响卡数 |
|---------|-----------|------|---------|---------|
| `LEVEL_CHANGE` | 0.5 | 变更怪兽等级/阶级 | "变成等级4"、"等级上升1" | ~50 |
| `ATTRIBUTE_CHANGE` | 0.3 | 变更怪兽属性 | "变成光属性" | ~5 |
| `RACE_CHANGE` | 0.3 | 变更怪兽种族 | "变成战士族" | ~5 |
| `SET_FACEDOWN` | 1.2 | 将卡变为里侧守备表示（软去除） | "变成里侧守备表示" | ~6 |
| `RETURN_TO_EXTRA_DECK` | 1.5 | 回到额外卡组 | "回到额外卡组" | ~7 |
| `DICE_ROLL` | 0.4 | 掷骰子效果 | "掷1次骰子" | ~3 |
| `COIN_TOSS` | 0.4 | 投硬币效果 | "投1次硬币" | ~3 |
| `BATTLE_POSITION_CHANGE` | 0.6 | 变更表示形式 | "变成表侧攻击表示"、"变成守备表示" | ~30 |

### 24.3 base_value 的取值逻辑

- `LEVEL_CHANGE` 0.5：等级变更的战术价值中等——可用于同调/超量素材调整，但单独使用价值有限
- `SET_FACEDOWN` 1.2：里侧化是有效的软去除（翻转效果被封印、不能作为链接素材），但不如破坏/除外彻底
- `RETURN_TO_EXTRA_DECK` 1.5：对额外卡组怪兽的去除，但不触发墓地效果，约等于SPIN的弱化版
- `DICE_ROLL`/`COIN_TOSS` 0.4：随机效果的本质期望值，单独价值很低（除非配合特定卡组）
- `BATTLE_POSITION_CHANGE` 0.6：可攻守转换或在对手回合将对手怪兽扭防（战斗封锁），战术灵活性中等

### 24.4 提取正则

```python
# LEVEL_CHANGE
if re.search(r'(?:等级|星级).{0,5}(?:变成|上升|下降|变化|变更)', text) or \
   re.search(r'(?:变成|变为).{0,5}(?:等级|星级)', text):
    atoms.append(AtomEffect(type='LEVEL_CHANGE', base_value=0.5))

# SET_FACEDOWN
if re.search(r'变成里侧', text):
    atoms.append(AtomEffect(type='SET_FACEDOWN', base_value=1.2))

# RETURN_TO_EXTRA_DECK
if re.search(r'回到(?:持有者)?(?:的)?额外卡组', text):
    atoms.append(AtomEffect(type='RETURN_TO_EXTRA_DECK', base_value=1.5))

# DICE_ROLL
if re.search(r'掷.*?骰子', text):
    atoms.append(AtomEffect(type='DICE_ROLL', base_value=0.4))

# COIN_TOSS
if re.search(r'投.*?硬币', text):
    atoms.append(AtomEffect(type='COIN_TOSS', base_value=0.4))

# BATTLE_POSITION_CHANGE
if re.search(r'变成(?:表侧攻击|表侧守备|里侧守备|攻击表示|守备表示)', text):
    atoms.append(AtomEffect(type='BATTLE_POSITION_CHANGE', base_value=0.6))

# COUNTER_PLACE (已有原子类型，补充提取正则)
if re.search(r'放置.*?指示物', text):
    qty = int(m.group(1)) if (m := re.search(r'(\d+)个', text)) else 1
    atoms.append(AtomEffect(type='COUNTER_PLACE', base_value=0.3, quantity=qty))

# COUNTER_REMOVE
if re.search(r'取除.*?指示物', text):
    qty = int(m.group(1)) if (m := re.search(r'(\d+)个', text)) else 1
    atoms.append(AtomEffect(type='COUNTER_REMOVE', base_value=-0.3, quantity=qty))
```

---

## 补充 25：已有原子类型的提取正则扩展 (GAP)

### 25.1 问题

部分已有原子类型的提取正则过于严格，导致常见的措辞变体漏检。审计中识别出以下主要漏检模式：

| 已有原子 | 问题 | 漏检模式 | 影响 |
|---------|------|---------|------|
| `ATK_GAIN` | 只匹配 `攻击力[上升\|提升\|增加]` | 漏检 "攻击力...直到回合结束时上升" | ~187 |
| `DEF_GAIN` | 同上 | 漏检临时守备力变化 | ~30 |
| `BOUNCE` | 需 `回到持有者手卡` + `对方` | 漏检 "那只怪兽回到手卡" | ~109 |
| `LP_DAMAGE` | 需 `给予...\d+伤害` | 漏检 "给与对方...的伤害" | ~36 |
| `LP_RECOVER` | 需 `回复` + `基本分` | 漏检 "基本分回复" 语序 | ~5 |
| `PIERCING_DAMAGE` | 需 `贯穿` 关键词 | 漏检 "守备力超过...给与伤害" | ~22 |
| `DIRECT_ATTACK` | 需 完整措辞 | 漏检简化措辞 | ~10 |
| `TAKE_CONTROL` | 需 `得到...控制权` 顺序 | 已在补充18中双向匹配修复 | — |

### 25.2 扩展的正则

```python
# ATK_GAIN — 扩展：匹配临时变化（直到回合结束时/直到结束阶段时）
if re.search(r'(?:攻击力|ATK).{0,20}(?:上升|提升|增加|变成|变为)', text) or \
   re.search(r'(?:上升|提升|增加|变成).{0,20}(?:攻击力|ATK)', text):
    base = 0.25 if re.search(r'直到(?:回合|结束阶段)', text) else 0.38
    atoms.append(AtomEffect(type='ATK_GAIN', base_value=base))

# DEF_GAIN — 同上扩展
if re.search(r'(?:守备力|DEF).{0,20}(?:上升|提升|增加|变成|变为)', text) or \
   re.search(r'(?:上升|提升|增加|变成).{0,20}(?:守备力|DEF)', text):
    base = 0.20 if re.search(r'直到(?:回合|结束阶段)', text) else 0.30
    atoms.append(AtomEffect(type='DEF_GAIN', base_value=base))

# BOUNCE — 扩展：接受简化的"回到手卡"措辞（不需"持有者"）
if re.search(r'(?:那只|那些|这些|对方场上).{0,10}(?:回到|返回).{0,5}手卡', text):
    atoms.append(AtomEffect(type='BOUNCE', base_value=1.3))

# LP_DAMAGE — 扩展：接受无具体数值的伤害描述
if re.search(r'给与.*?(?:伤害|效果伤害)', text) and not any(a.type == 'LP_DAMAGE' for a in atoms):
    m = re.search(r'(\d+)', text)
    if m:
        atoms.append(AtomEffect(type='LP_DAMAGE', base_value=min(int(m.group(1)) / 1000 * 0.5, 2.0)))
    else:
        # 无具体数值 → 保守估计
        atoms.append(AtomEffect(type='LP_DAMAGE', base_value=0.8))

# LP_RECOVER — 扩展：双向语序
if (re.search(r'回复.*?基本分', text) or re.search(r'基本分.*?回复', text)):
    atoms.append(AtomEffect(type='LP_RECOVER', base_value=0.3))

# PIERCING_DAMAGE — 扩展：接受"超过...给与伤害"措辞
if re.search(r'贯穿', text) or re.search(r'(?:守备力|守备|防御).{0,10}(?:超过|大于|高于).{0,10}(?:给与|给予)', text):
    atoms.append(AtomEffect(type='PIERCING_DAMAGE', base_value=0.5))

# DIRECT_ATTACK — 扩展：接受简化措辞
if re.search(r'可以直接攻击', text) or re.search(r'直接攻击(?:对方)?(?:玩家)?', text):
    atoms.append(AtomEffect(type='DIRECT_ATTACK', base_value=0.3))
```

### 25.3 临时效果 vs 永久效果的 base_value 区分

临时ATK/DEF变化（"直到回合结束时"、"直到结束阶段时"）的 base_value 取永久效果的 ~65%：
- ATK_GAIN: 永久0.38 → 临时0.25
- DEF_GAIN: 永久0.30 → 临时0.20
- 理由：临时效果仅持续1回合，对方可以通过"等1回合再处理"规避
