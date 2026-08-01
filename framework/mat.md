# mat.md（由 split_framework.py 从 ygo_card_scoring_framework.md 拆出）

> 来源：原文档对应章节。编号修复见各 Task。

## 目录

- [六、D₄：对局相性（Matchup, MAT）](#六d₄对局相性matchup-mat)
  - [6.1 贯穿对手干扰（Disruption Bypass, DB）](#61-贯穿对手干扰disruption-bypass-db)
  - [6.2 压制对手核心（Opponent Board Breaking, OBB）](#62-压制对手核心opponent-board-breaking-obb)
  - [6.3 自身脆弱性（Vulnerability, VUL）](#63-自身脆弱性vulnerability-vul)
  - [6.4 MAT 环境修正因子与聚合](#64-mat-环境修正因子与聚合)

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
    # > （Phase A 记录：与上方块重复且 elif→else 语义变化，裁决留 Phase B）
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
            # （Phase A 记录：此行覆盖上文 ×0.85 折扣，裁决留 Phase B）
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

