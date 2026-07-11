# 游戏王卡片量化评分框架（完整可编程版）

## 〇、设计原则

1. **一切变量均可从效果文本机械提取**：不依赖主观判断，不依赖"环境常识"，不依赖 combo 先验知识。
2. **一切判定边界必须穷举**：任何概念的边界（如"离场"包含哪些具体情况）必须在本文档中以穷举方式列出。
3. **一切公式必须可计算**：变量名、运算规则、归一化方式必须明确，可直接转为程序代码。
4. **覆盖所有卡片类型**：主卡组怪兽、额外卡组怪兽（融合/同调/超量/链接）、魔法卡（通常/速攻/永续/装备/场地/仪式）、陷阱卡（通常/永续/反击）、灵摆怪兽（含灵摆效果文本）。
5. **不依赖 combo 先验知识**：Combo 必须通过因果图搜索自行发现（见第八节），而非预设"某卡组的典型展开路线"。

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

---

## 二、效果文本解析系统

### 2.1 多语言支持

本框架以**简体中文**为主要解析语言（因使用者在中文环境）。英文（TCG PSCT）和日文（OCG）作为备选。所有模式匹配规则同时提供三种语言的对应正则。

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
    pendulum_scale: int | None   # 灵摆刻度（仅灵摆卡有值）
    atk: int | None              # 攻击力（"?" 记为 -1）
    def: int | None              # 守备力（"?" 记为 -1）
    spell_type: Enum | None      # NORMAL / QUICKPLAY / CONTINUOUS / EQUIP / FIELD / RITUAL
    trap_type: Enum | None       # NORMAL / CONTINUOUS / COUNTER
    effect_text: str             # 完整效果文本（含多个编号效果）
    pendulum_effect: str | None  # 灵摆效果文本（仅灵摆卡）
    effects: List[Effect]        # 解析后的结构化效果列表
    archetypes: Set[str]         # 所属字段集合（仅从 strings.conf !setname 映射 + NAME_TREATED_AS_ARCHETYPE 规则声明获取）
    is_tuner: bool               # 是否调整怪兽
    is_gemini: bool              # 是否二重怪兽
    is_spirit: bool              # 是否灵魂怪兽
    is_flip: bool                # 是否反转怪兽
    is_toon: bool                # 是否卡通怪兽
    is_union: bool               # 是否同盟怪兽
    ritual_spell_required: str | None  # 所需仪式魔法卡名（如"世界不灭"），从"「XX」降临"模式提取
    treated_as_name: str | None   # 卡名替代目标（如"破灭之女神 露茵"），从"卡名当作「XX」使用"提取
    summon_origin_requirement: Enum | None  # PASSIVE/AUTO_APPLY效果的前置出场方式条件
        # RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED / LINK_SUMMONED /
        # SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY_SUMMONED
}
```

**archetypes 提取规则**：

字段归属**一律从 `strings.conf` 的 `!setname` 映射表查询**，不通过卡名推断、正则匹配等任何启发式方法猜测。

| 来源 | 方法 | 置信度 | 说明 |
|------|------|--------|------|
| setcode 映射 | 从 `datas.setcode` 取值，查 `strings.conf` 中 `!setname 0xXX` 行获取字段名 | 1.0 | 唯一权威来源。查不到即视为无字段 |
| 规则声明 | 从效果文本中提取"规则上也当作「XX」卡使用"（NAME_TREATED_AS_ARCHETYPE），追加到 archetypes 集合 | 1.0 | 非效果性规则覆盖，与 setcode 映射结果并列 |

> **禁止**：不再从卡名正则、效果文本推断、编号前缀、后缀模式等任何启发式方法提取字段。字段只从 setcode 查，查不到就没有。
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
    trigger_condition: Enum      # 触发条件类型（见 §2.4）
    compound_trigger: CompoundTrigger | None      # 复合触发（见 §2.4.1）
    trigger_constraint: TriggerConstraint | None  # 触发附加约束（见 §2.4.2）
    is_negation_immune: bool     # "不会被无效化"元属性（见 §3.2.1 H2）
    timing_word: Enum            # IF（"场合"）/ WHEN（"时"）/ AT_THE_MOMENT_OF（"之际"）
    targets_how: Enum            # OBJECT / NON_OBJECT / NOT_APPLICABLE
    frequency_restriction: Enum  # 频率限制（见 §2.5）
    is_one_time_use: bool        # 天然一次性（魔陷自动判定）
    self_lock: List[Lock]        # 自肃列表（见 §6.2.3）
    summon_origin_requirement: Enum | None  # PASSIVE/AUTO_APPLY 效果的前置出场方式条件
        # RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED /
        # LINK_SUMMONED / SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY
        # 若非 ANY → 该效果仅在卡以指定方式出场后适用，保护/增益价值 × sumon_origin_discount
    summon_material_condition: SummonMaterialCondition | None  
        # 召唤时的素材条件限制（如"只使用仪式怪兽作仪式召唤的这张卡"）
        # 此条件比 summon_origin_requirement 更苛刻——不仅要求"仪式召唤"，还要求
        # "全部素材都是仪式怪兽"。若存在 → 该 PASSIVE 效果的价值额外 ×0.6（极苛刻条件折扣）
    atoms: List[AtomEffect]      # 原子效果列表（见 §3.1）
    costs: List[CostAtom]        # 费用原子列表（见 §3.5）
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

2. **白名单**（以下触发条件 → 自动 spell_speed=2）：
   `ON_DESTROYED`, `ON_SENT_TO_GY`, `ON_BANISHED`, `ON_TARGETED`, `ON_LEAVE_FIELD`,
   `ON_DISCARD`, `ON_TRIBUTED`, `ON_USED_AS_MATERIAL`, `ON_RETURNED_TO_HAND`, `ON_RETURNED_TO_DECK`,
   `ON_DETACHED_AS_XYZ_MATERIAL`, `ON_ATTACHED_AS_XYZ_MATERIAL`,
   `ON_OTHER_CARD_ACTIVATE`, `ON_DRAW`, `ON_DAMAGE_STEP`, `ON_DAMAGE_STEP_START`, `ON_DAMAGE_STEP_CALC`, `ON_DAMAGE_STEP_AFTER`, `ON_DAMAGE_STEP_END`, `ON_BATTLE_DAMAGE`, `ON_ATTACK_DECLARED`,
   `ON_BATTLE_DESTROYED`, `ON_EFFECT_DESTROYED`, `ON_DESTROYED_BY_OPPONENT_EFFECT`, `ON_DESTROYED_BY_OPPONENT_BATTLE`,
   `ON_BATTLE_DESTROYED_OPPONENT_MONSTER`

   **⚠️ 代破效果（DESTROY_SUBSTITUTE）的 spell_speed 覆盖规则**：若效果文本匹配代破模式（含"作为代替"+"取除"/"送去墓地"等），即使其基础触发条件被白名单推演为 ON_DESTROYED → spell_speed=2，**也必须强制改写为 spell_speed=0**（不进入连锁）。代破是自动适用的永续类效果。此覆盖在 trigger_condition 判定之前完成。

3. **排除名单**（维持 spell_speed=1）：
   `ON_MAIN_PHASE`, `ON_BATTLE_PHASE`, `ON_END_PHASE`, `ON_STANDBY_PHASE`,
   `IGNITION`, `PASSIVE`, `ON_SUMMON`, `ON_PENDULUM_SUMMON`,
   `ON_SYNCHRO_SUMMON`, `ON_FUSION_SUMMON`, `ON_XYZ_SUMMON`, `ON_LINK_SUMMON`, `ON_RITUAL_SUMMON`,
   `CONDITIONAL_IGNITION_FROM_*`, `IGNITION_FROM_HAND`, `IGNITION_FROM_PENDULUM_ZONE`

3.1 **ON_BATTLE_DESTROYED_OPPONENT_MONSTER 特殊处理**：
   此触发条件表示"自己战斗破坏对方怪兽"——这是主动触发，仅在己方回合攻击时发生。
   默认 spell_speed=1（在自己回合主动攻击时触发）。
   若效果文本含"对方回合也能发动" → spell_speed=2（对方回合也可用于反击破坏）。
   不适用白名单自动推演（因为这不是被动等待事件，而是玩家主动操作的结果）。

4. **ON_SPECIAL_SUMMON / ON_SPECIAL_SUMMON_ATTEMPT**：
   - ON_SPECIAL_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合特召的卡 → spell_speed=2
   - ON_SPECIAL_SUMMON_ATTEMPT: **始终 spell_speed=2**（召唤之际的窗口仅在召唤行为进行中可用，且触发条件含"对方"→天然指定对方回合事件）

4.1 **ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON / ON_XYZ_SUMMON / ON_LINK_SUMMON / ON_RITUAL_SUMMON / ON_PENDULUM_SUMMON（P17修复）**：
   - ON_SYNCHRO_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合同调召唤的卡（如"紧急同调"）→ spell_speed=2
   - ON_FUSION_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合融合召唤的卡（如"超融合"）→ spell_speed=2
   - ON_XYZ_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合超量召唤的卡 → spell_speed=2
   - ON_LINK_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合链接召唤的卡 → spell_speed=2
   - ON_RITUAL_SUMMON: 默认 spell_speed=1（仪式召唤始终在己方回合）
   - ON_PENDULUM_SUMMON: 默认 spell_speed=1（灵摆召唤仅在己方主要阶段）
   - 均在排除名单中（不适用白名单自动推演），因为这些都是主动操作的结果
   - **"对方"关键词检测规则**（P16修复）：若触发条件文本中含有"对方"（如"对方特殊召唤之际"、"对方怪兽召唤时"等），且该事件天然发生在对方回合（如召唤、攻击宣言、效果发动等对方主动操作），则**直接推演 spell_speed≥2**，无需检查白名单或 D 数据。判定方式：(1) 提取 condition_text 中是否含"对方"；(2) 判断该触发事件是否由对方主动行为引发；(3) 若是 → spell_speed = 2（或3，若文本含"才能发动"且卡为反击陷阱）

| 枚举值 | 中文文本模式 | 说明 |
|--------|-------------|------|
| ON_SUMMON | "召唤成功时/场合" | 含通常召唤、反转召唤、特殊召唤 |
| ON_NORMAL_SUMMON | "通常召唤成功时/场合" | 仅通常召唤（表格中未列全，完整匹配见附录A） |
| ON_SPECIAL_SUMMON | "特殊召唤成功时/场合" | |
| ON_PENDULUM_SUMMON | "灵摆召唤成功时/场合" | 灵摆召唤是特殊召唤的子集，但触发概率显著低于普通特召（需凑齐两个刻度+手中有对应等级怪兽）。在 §2.4 触发概率推演中，ON_PENDULUM_SUMMON 的触发概率 = ON_SPECIAL_SUMMON 概率 × 0.35（灵摆召唤的额外门槛）。不适用 spell_speed 白名单自动推演（灵摆召唤仅在己方主要阶段可执行，spell_speed=1） |
| ON_FLIP_SUMMON | "反转召唤成功时/场合" | |
| ON_SYNCHRO_SUMMON | "同调召唤成功时/场合" | **同调召唤作为触发条件**（P17修复）：同调召唤是特殊召唤的子集，但触发窗口比泛用特召窄。同调召唤仅在己方主要阶段可执行（除非有"对方回合同调召唤"类效果），需要场上存在调整怪兽+非调整怪兽（等级合计=目标等级），且不消耗通召权。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.40（同调召唤的额外门槛：需调整+非调整同时在场+等级匹配）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合同调召唤的卡（如"紧急同调"）→ spell_speed=2。详见 §3.3 时机窗口乘数表 |
| ON_FUSION_SUMMON | "融合召唤成功时/场合" | **融合召唤作为触发条件**（P17修复）：融合召唤需要融合魔法/效果+素材，触发概率 = ON_SPECIAL_SUMMON 概率 × 0.38（融合的额外门槛：需特定魔法/效果+素材在手/场上）。spell_speed=1（默认仅在己方回合触发） |
| ON_XYZ_SUMMON | "超量召唤成功时/场合" | **超量召唤作为触发条件**（P17修复）：超量召唤需要同等级怪兽2只以上在场，触发概率 = ON_SPECIAL_SUMMON 概率 × 0.45（超量门槛略低于同调/融合，因不需调整/魔法卡）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合超量召唤的卡（如"超量叠光延迟"类效果）→ spell_speed=2 |
| ON_LINK_SUMMON | "链接召唤成功时/场合" | **链接召唤作为触发条件**（P17修复）：链接召唤需要任意怪兽凑齐LINK值，门槛最低。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.55（链接召唤门槛最低：不需调整/魔法/同等级）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合链接召唤的卡（如"I:P伪装舞会莱娜"类效果）→ spell_speed=2 |
| ON_RITUAL_SUMMON | "仪式召唤成功时/场合" | **仪式召唤作为触发条件**（P17修复）：仪式召唤需要仪式魔法+素材。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.30（仪式召唤额外门槛最高：需特定仪式魔法+凑齐素材等级）。spell_speed=1（默认仅在己方回合触发） |
| ON_SPECIAL_SUMMON_ATTEMPT | "对方只把怪兽1只特殊召唤之际" / "对方特殊召唤之际" / "怪兽特殊召唤之际" | **召唤之际（召唤无效窗口）**：比 ON_SPECIAL_SUMMON（召唤成功时）更窄的窗口，在召唤行为正在发生但尚未成功时发动。类似于反击陷阱的"发动之际"窗口。timing_window_multiplier = 0.10（极窄窗口，仅次于伤害计算时的 0.15）。默认 spell_speed=2（只能在召唤发生过程中响应，通常发生在对方回合）。详见 §3.3 时机窗口乘数表 |
| ON_SENT_TO_GY | "被送去墓地时/场合" | 从场上 |
| ON_DESTROYED | "被破坏时/场合" | 区分战斗破坏和效果破坏 |
| ON_BATTLE_DESTROYED | "被战斗破坏时/场合" | |
| ON_EFFECT_DESTROYED | "被效果破坏时/场合" | |
| ON_BATTLE_DESTROYED_OPPONENT_MONSTER | "这张卡战斗破坏对方怪兽时/场合" / "战斗破坏对方怪兽时" | **主动触发**：自己战斗破坏对方怪兽（非被动被战破）。玩家可选择攻击目标，故有主动性。spell_speed=1（默认在己方回合攻击时触发，若文本含"对方回合也能发动"则为2）。timing_window_multiplier=0.35（战斗破坏窗口）。可主动触发修正 ×1.5。区别于 ON_BATTLE_DESTROYED（被动被战斗破坏）和 ON_DAMAGE_STEP_AFTER（伤害计算后，窗口类似但触发条件完全不同）。正则：`这张卡战斗破坏(对方)?怪兽时/场合` / `(自己的)?怪兽战斗破坏对方怪兽时/场合` |
| ON_DESTROYED_BY_OPPONENT_EFFECT | "被对方的效果破坏时/场合" | 仅对方效果破坏 |
| ON_DESTROYED_BY_OPPONENT_BATTLE | "被对方战斗破坏时/场合" | 仅对方战斗破坏 |
| ON_LEFT_FIELD_BY_OPPONENT | "因对方从场上离开时/场合" | 因对方行为离场 |
| ON_BANISHED | "被除外时/场合" | |
| ON_RETURNED_TO_HAND | "回到手卡时/场合" | |
| ON_RETURNED_TO_DECK | "回到卡组时/场合" | |
| ON_TRIBUTED | "被解放时/场合" | |
| ON_USED_AS_MATERIAL | "作为素材送去墓地时/场合" | 同调/融合/Link 召唤用 |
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
| ON_TARGETED | "被选择为对象时/场合" | |
| ON_LP_CHANGE | "基本分变化时/场合" | |
| ON_CHAIN | "连锁X以上" | X 为数字 |
| PASSIVE | "只要这张卡在场上/墓地存在" / "只要这张卡在怪兽区域存在" | 永续类效果，不触发。若限定为"怪兽区域"（而非泛指"场上"），则效果在卡被移动到魔陷区（如被当作装备卡）后失效。框架默认 PASSIVE 效果域为"场上"，若文本明确写"怪兽区域"→ 在Effect对象中添加 `passive_zone: Enum = MONSTER_ZONE`（枚举: FIELD / MONSTER_ZONE / SPELL_TRAP_ZONE），在 timing 和 vulnerability 中分别评分。"场上"包含怪兽区+魔陷区+场地区；"怪兽区域"仅怪兽区。对大多数卡而言影响微小（仅在被移动到非怪兽区时产生差异），但在精确计分中需保留此区分。\n\n**PASSIVE 效果的前置出场方式条件**（summon_origin_requirement）：部分 PASSIVE 效果带有隐含前提——该怪兽必须通过特定方式出场才适用。如"仪式召唤的这张卡在怪兽区域存在"中"仪式召唤的"条件。框架在 Effect 对象中添加 `summon_origin_requirement` 字段（取值: RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED / LINK_SUMMONED / SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY），默认 ANY 表示无视出场方式。若为非 ANY 值 → 该 PASSIVE 效果的保护/增益价值 ×0.7（出场方式条件折扣），且在 ISD 中该条件增加了实际上场难度。详见 §3.2.1 H3 |
| IGNITION | 无触发条件，主要阶段主动发动 | 起动效果 |
| ON_ANY | 无条件，随时可发动（如手坑的"丢弃发动"） | |
| ON_ACTIVATION_CONDITIONAL | "自己/对方场上有[条件]的场合才能发动" | 魔法/陷阱卡带场上条件才能发动（非怪兽自身存在区域的条件） |
| CONDITIONAL_IGNITION_FROM_HAND | "这张卡在手卡存在，[条件]的场合才能发动" | 需要满足场上条件的手卡起动效果 |
| CONDITIONAL_IGNITION_FROM_GY | "这张卡在墓地存在，[条件]的场合才能发动" | 需要满足场上条件的墓地起动效果 |
| CONDITIONAL_IGNITION_FROM_HAND_GY | "这张卡在手卡·墓地存在，[条件]的场合才能发动" | 需要满足场上条件的手卡/墓地双位置起动效果 |
| CONDITIONAL_IGNITION_FROM_BANISH | "这张卡在除外状态，[条件]的场合才能发动" | 需要满足场上条件的除外区起动效果 |
| CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE | "这张卡在灵摆区存在，[条件]的场合才能发动" | 从灵摆区发动的条件式起动效果（如灵摆区的自跳、检索、破坏等）。区别于 CONDITIONAL_IGNITION_FROM_HAND：灵摆区是场上区域（魔陷区），卡已在场上可见。触发概率：需先有刻度配合将此卡放置到灵摆区 → ISD_PATH = PENDULUM_PLACEMENT，在 §4.3 中为其分配独立的条件扣分规则 |
| IGNITION_FROM_HAND | 效果文本含"从手卡特殊召唤"，且 cost/condition 中无"把自己解放/把自己场上...送去墓地"，且无"时/场合"触发词 | 手发起动效果：不依赖场上存在，从手卡可直接发动自身特召（非手坑，spell_speed=1）。区别于手坑类（ON_ANY + spell_speed≥2）和 CONDITIONAL_IGNITION_FROM_HAND（文本含"这张卡在手卡存在"） |
| IGNITION_FROM_PENDULUM_ZONE | 灵摆效果文本中含"这张卡特殊召唤"（自身从灵摆区特召），且无"时/场合"触发词和场上条件 | 从灵摆区发动的起动效果：该卡已在灵摆区（作为刻度卡），主动发动效果将自身从灵摆区特殊召唤到怪兽区。spell_speed=1。在 ISD 中不占用通召权。区别于 CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE（需额外场上条件） |
| PENDULUM_PLACEMENT | 灵摆怪兽可从手卡直接放置到灵摆区（不占通召权，不进入连锁） | **灵摆区放置**：灵摆怪兽的第二出场路径。ISD 计算中作为独立路径处理（9.5 → 类似魔法卡直接发动）。spell_speed = 0（不进入连锁）。不是效果触发的，而是规则动作。在 §4.1.1 ISD 中：灵摆怪兽 ISD = max(通常召唤 ISD, PENDULUM_PLACEMENT ISD=9.5) |
| ON_DETACHED_AS_XYZ_MATERIAL | "作为超量素材被取除的场合" / "超量素材的这张卡为让超量怪兽的效果发动而被取除的场合" | 超量素材取除触发（可发生在任意玩家的回合） |
| ON_ATTACHED_AS_XYZ_MATERIAL | "成为超量素材的场合" | 被叠放为素材时触发 |
| AUTO_APPLY_ON_SUMMON | "召唤时适用" / "特殊召唤时适用" / "召唤的回合适用" / "特殊召唤的回合适用" | 召唤瞬间自动生效、无需发动的半永久/临时效果。区别于 ON_SUMMON（需要发动），AUTO_APPLY 是"适用"而非"发动"。spell_speed 不适用（不进入连锁），但有时限（如"这个回合"）。详见 §3.2.1 H1 对自动适用保护效果的专用建模 |
| AUTO_APPLY_FLAG_THEN_TRIGGER | "被送去墓地的回合的结束阶段才能发动" / "被[事件X]的回合的[阶段Y]才能发动" | **复合/延迟触发**：一级事件（送墓）标记卡片状态，在当回合特定阶段延迟触发二级效果。需要两个条件同时满足：（1）一级事件已发生；（2）特定阶段已到达。实现为 CompoundTrigger（见下文） |
| PENDULUM_SCALE_PASSIVE | 灵摆效果文本中无"发动"关键词、无触发条件、且在灵摆区持续适用的效果（如"自己不是X属性怪兽不能灵摆召唤"） | **灵摆区持续规则效果**：只要该卡在灵摆区存在就持续适用的规则/自肃效果，不进入连锁、无需发动声明。区别于 PASSIVE（怪兽区），此效果的作用域是灵摆区。spell_speed = 0（不适用spell_speed体系），timing_word = N/A。在 §3.2.1 H1.1 中，此类型的自肃效果使用 penduum_scale_lock 模型单独计分 |
| USE_RESTRICTION | "把这张卡作为同调素材的场合，不是[约束]的同调召唤不能使用" / "这张卡不能作为[同调/链接/超量/融合]素材" | **使用方式限制**：怪兽自身的素材使用约束，限制该卡能/不能参与哪种召唤、被用于什么用途。非触发条件、非自肃（不限制玩家整回合行为），而是该卡自身的使用规则。spell_speed = N/A（不进入连锁）。在 §4.3 自肃体系中使用专门的 use_restriction_penalty 建模 |
| SUMMON_RULE | "这张卡用[方式]才能从额外卡组特殊召唤" / "这张卡不能通常召唤。必须用[方式]才能特殊召唤" | **召唤规则/正规出场手续**：不是效果，而是卡片自身的出场规则约束。不进入连锁、不需要发动声明。在 ICP 计分中**完全跳过**（不参与原子效果计分），仅在 ISD（§4.1.2）中作为素材约束和替代出场路径禁用依据。spell_speed = 0（不进入连锁），不适用于任何原子效果提取。判定方法：文本含"才能从额外卡组特殊召唤"或"不能通常召唤。必须用"等规则约束模式，且不含"发动""触发"关键词 → SUMMON_RULE |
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

**CompoundTrigger 的触发概率** = primary 的触发概率 × secondary 的窗口存活概率：
- primary 触发概率沿用 §3.2.1 I 中的触发概率乘数表
- secondary 阶段到达存活概率（默认值）：
  - ON_END_PHASE: 0.70（结束阶段通常能到达，但可能被 OTK 跳过）
  - ON_STANDBY_PHASE: 0.85（准备阶段几乎总能到达）
  - ON_BATTLE_PHASE: 0.90（战斗阶段很少被跳过）
  - ON_MAIN_PHASE: 0.95
- 复合触发概率 = min(primary_prob, secondary_survival_prob)（取瓶颈）

**CompoundTrigger 的 spell_speed 推演**：
- 若 primary_trigger 在触发条件白名单中（见 §2.4 规则2）→ spell_speed = 2
- 若 primary_trigger 在排除名单中 → spell_speed = 1
- 对 ON_SENT_TO_GY（白名单）→ spell_speed = 2 → 复合延迟触发效果可在对方回合触发（若primary满足）
- 对 ON_SPECIAL_SUMMON（需结合上下文）→ 默认 spell_speed = 1，但若 D 中存在可在对方回合特召的卡 → spell_speed = 2

**时机窗口乘数**：CompoundTrigger 的 timing_window_multiplier（§3.3）取 primary 和 secondary 中更窄的窗口值，再额外 ×0.85（复合约束惩罚）。

**判定优先级**（从高到低，匹配后立即返回）：
0. RITUAL_CONDITION（仪式召唤条件「XX」降临）→ 预处理剥离，不生成Effect
1. AUTO_APPLY_FLAG_THEN_TRIGGER（复合延迟触发）
2. SUMMON_RULE（召唤规则）
3. AUTO_APPLY_ON_SUMMON（自动适用效果）
4. PENDULUM_SCALE_PASSIVE（灵摆区持续效果）
5. USE_RESTRICTION（使用方式限制）
6. NAME_TREATED_AS_ARCHETYPE（规则上也当作「XX」卡使用）
7. NAME_TREATED_AS_SPECIFIC_CARD（卡名当作「XX」使用）
8. CONDITIONAL_IGNITION_FROM_*（条件式起动效果）
9. IGNITION_FROM_HAND / IGNITION_FROM_PENDULUM_ZONE（手发/灵摆区起动）
10. ON_ACTIVATION_CONDITIONAL（魔陷带条件发动）
11. ON_* 标准触发条件枚举匹配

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

文本含"才能从额外卡组特殊召唤"或"不能通常召唤。必须用[方式]才能特殊召唤"。spell_speed=0，不进入连锁，atoms 强制为空。仅在 ISD（§4.1.2）中作为"禁止替代出场路径"约束使用。

#### 2.4.1.3 AUTO_APPLY_ON_SUMMON（自动适用效果）

文本含"召唤时适用"/"特殊召唤时适用"。不需要"发动"声明，自动生效。spell_speed=0，timing_word_multiplier=1.0。保护/增益效果使用 parameterized 抗性模型（含 source_filter、duration 等维度），详见 §3.2.1 H1。

#### 2.4.1.4 PENDULUM_SCALE_PASSIVE（灵摆区持续规则效果）

条件：card_type==MONSTER 且 monster_type==PENDULUM 且效果位于 pendulum_effect，无"发动"关键词。spell_speed=0。自肃效果使用 penduum_scale_lock 模型（§4.3），范围仅限灵摆召唤。含 is_negation_immune 时在 §3.2.1 H2 中加分。

#### 2.4.1.5 USE_RESTRICTION（使用方式限制）

文本含"把这张卡作为[同调/融合/链接/超量]素材的场合...不能使用"或"这张卡不能作为[XX]素材"。spell_speed=N/A。在 §4.3 中以 use_restriction_penalty 处理。区别于自肃：只限制该卡自身的素材路径，不限制玩家全局行为。

#### 2.4.1.6 CONDITIONAL_IGNITION 系列（条件式起动效果）

文本含"这张卡在（手卡/墓地/除外/灵摆区）存在"+"才能发动"。自身不处于常规可发动区域但仍可通过自身效果跳出来。在 §4.3 COND 中对场上条件单独扣分。

#### 2.4.1.7 IGNITION_FROM_HAND / IGNITION_FROM_PENDULUM_ZONE（手发/灵摆区起动）

IGNITION_FROM_HAND：文本含"从手卡特殊召唤"且无"时/场合"触发词和解放/送墓费用。ISD 基值 = 10.0（不占通召权）。

**IGNITION_FROM_HAND 判定鲁棒性增强（P17修复）**：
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

### 2.4.2 触发条件的附加约束（TriggerConstraint）

部分触发效果在基础触发条件之上还带有附加过滤条件（如"和特殊召唤的怪兽进行战斗时"= 战斗触发 + 对手怪兽是特殊召唤的）。使用 TriggerConstraint 结构建模：

```
TriggerConstraint {
    constraint_type: Enum       # 约束类型
    scope: ScopeCondition       # 约束的筛选条件（如 SUMMON_TYPE:"SPECIAL_SUMMONED"）
    relation: Enum              # 约束与触发条件的关系：AND（同时满足）/ IF（条件满足时才检查触发）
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
| SUMMON_TYPE_FILTER | "同调召唤成功时" / "融合召唤成功时" / "超量召唤成功时" / "链接召唤成功时" / "仪式召唤成功时" | **召唤方式过滤约束**（P17修复）：基础的 ON_SPECIAL_SUMMON 触发被进一步限制为仅特定召唤方式才能触发。此约束将触发窗口从"任意特殊召唤"收窄到"仅指定召唤方式的特殊召唤"，显著降低触发概率。value 取值: SYNCHRO / FUSION / XYZ / LINK / RITUAL / PENDULUM。timing_window_multiplier 额外 × 触发概率比率（见对应 ON_* 枚举的触发概率说明）。若卡片的 trigger_condition 可直接匹配 ON_SYNCHRO_SUMMON 等精确枚举，则不需要此约束；此约束用于回退情况（trigger_condition 匹配为 ON_SPECIAL_SUMMON，但文本实际是"同调召唤成功时"），此时回退的 timing_window 修正为 ON_SPECIAL_SUMMON × 对应召唤方式的比率 |
| SELF_LP_LOWER | "自己基本分比对方少的场合" | 需LP条件满足才触发 |
| FIELD_CONDITION | "自己场上有[X]只以上[Y]族怪兽的场合" | 场上条件约束 |
| NOT_SELF_ACTIVATED | "自己不是因自身效果特殊召唤的场合" | 排除自身触发 |
| AFTER_CHAIN_LINK | "连锁X以上" | 需要在指定连锁位置 |
| OPPONENT_TURN | "对方回合" | 仅在对方回合可发动（如陷阱卡或手坑的回合限制）|
| OWN_TURN | "自己回合" / "自己主要阶段" | 仅在自己回合可发动 |
| BATTLE_OPPONENT_ATK_RANGE | "和攻击力X以上的怪兽进行战斗" | 战斗触发 + 对手攻击怪兽的ATK在指定范围内。提取 min_atk（如"攻击力2200以上"→ min=2200）和 max_atk（如"攻击力X以下"→ max=X，无上限则为None）。此约束直接影响：（1）timing_window_multiplier 额外 ×0.85；（2）在 TI 匹配时作为 AND 条件检查，D 中若对方无 ATK≥X 的怪兽则该效果的 MAT/DB=0；（3）在 MAT DB 计算中，若对手卡组 ATK 中位数 < min_atk，则该效果触发概率急剧下降 |

**BATTLE_OPPONENT_ATK_RANGE 对 timing_window 的双重惩罚**：
- 基础 timing_window（如 ON_ATTACK_DECLARED）= 0.5
- 自身必须是参战怪兽（非"任意攻击宣言"）→ 附加 0.9 折扣（仅战斗相关触发中，若 effect 自身为参战怪兽）
- trigger_constraint 惩罚 → ×0.85
- 即：0.5 × 0.9 × 0.85 × 主动触发加成1.5 = **0.574**（而非之前的 0.75）

**TriggerConstraint 对 ICP 的影响**：
- 有 trigger_constraint 的效果，其 timing_window_multiplier 额外 × 0.85（附加约束使触发时机更窄）
- 若约束为 OPPONENT_TURN 或 OWN_TURN → 不适用上述 0.85 惩罚，而是直接应用对应的回合约束乘数（见 §3.3 时机窗口乘数表），并与基础 timing_window 乘数相乘
  - 如 ON_DAMAGE_STEP(0.2) + OPPONENT_TURN → adjusted = 0.2 × 0.7 = 0.14
  - 如 ON_ATTACK_DECLARED(0.5) + OWN_TURN → adjusted = 0.5 × 0.8 = 0.40
- 若约束表达了过滤条件（如 OPPONENT_MONSTER_IS_SPECIAL_SUMMONED），该过滤在 §5.2 TI 匹配时也作为 AND 条件检查，降低误匹配概率
- 若 trigger_condition 本身未被细分（如 ON_DAMAGE_STEP），trigger_constraint 的存在能让评分更准确地反映触发频率

**提取规则**：
1. 在解析 Effect 的 trigger_condition 后，检查 condition_text 中是否有附加过滤
2. 匹配常见模式："[触发条件]时/场合，[附加条件]"
3. 若条件子句中出现"对方"+"特殊召唤"+"怪兽"+无"时/场合" → OPPONENT_MONSTER_IS_SPECIAL_SUMMONED
4. 若条件子句中出现"自己基本分比对方"+"少/多" → SELF_LP_LOWER
5. 若触发条件文本以"对方回合"开头（如"对方回合的战斗伤害计算时才能发动"）→ OPPONENT_TURN，提取后从 condition_text 中移除该前缀再匹配 trigger_condition
6. 若条件子句中出现"自己回合" / "自己主要阶段"（非"在主要阶段才能发动"这种已归入 trigger_condition 的）→ OWN_TURN
8. 若条件子句中出现"攻击力"+"以上"+"怪兽"+"战斗"且 trigger_condition 为 ON_ATTACK_DECLARED 或 ON_DAMAGE_STEP_* → BATTLE_OPPONENT_ATK_RANGE。提取 min_atk = 紧跟"攻击力"后的数字（如"2200以上"→ 2200），max_atk = 若含"以下"则提取否则 None
9. 提取的 constraint 存入 Effect.trigger_constraint

### 2.5 频率限制类型枚举

| 枚举值 | 中文文本模式 | 说明 |
|--------|-------------|------|
| NO_RESTRICTION | 无限制文本 | 可无限次使用（受其他约束） |
| ONE_TIME_USE | 天然一次性（魔法/陷阱卡发动后送墓） | 仅一次性使用，不可循环 |
| HARD_OPT_CARDNAME | "这个卡名的效果1回合只能使用1次" | 全卡 Hard OPT |
| HARD_OPT_PER_EFFECT | "这个卡名的①②效果1回合各能使用1次" | 每个编号效果独立 Hard OPT |
| HARD_OPT_DUEL | "决斗中只能使用1次" | 一场决斗一次 |
| SOFT_OPT | "1回合1次"（不含"这个卡名"） | 每张同名 copy 均可使用 1 次 |
| SOFT_OPT_PER_EFFECT | "1回合1次，[效果描述]" | 每个此效果每 copy 各 1 次 |
| CHOOSE_ONE_PER_TURN | "1回合1次，从以下效果选择1个发动" | 多选一 |
| OR_OUTPUT_ONE_PER_TURN | "加入手卡或特殊召唤" / "A或B" / "A，或B" | 产出侧二选一（非标准"从以下效果选择"格式）。同一Effect内的多个产出是OR关系，玩家只能选择其一。详见§3.5 ICP聚合中的OR产出处理 |
| TWICE_PER_TURN | "1回合最多2次" | |
| OPT_OPPONENT_TURN | "对方回合1次" | |
| **RESOURCE_BOUNDED** | 无频率文本，但效果受隐式资源约束（如代破消耗素材、取除指示物）。可用次数 = floor(可用资源量/每次消耗量)。默认 max_uses = 2（超量怪兽代破的典型值）。频率乘数 = 1.0 + 0.3×(max_uses - 1) | 资源约束下的有限复用。代破效果自动标记为此类型 |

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
    "HARD_OPT_CARDNAME_VARIANT2": r"这个卡名的效果1回合只能有1次使用其中任意1个",          # 全卡选发HARD OPT
    "HARD_OPT_DUEL": r"(决斗中|在决斗中)只能使用1次",
    "SOFT_OPT_PER_EFFECT_VARIANT": r"这个效果1回合只能使用1次",
    "SOFT_OPT_PER_EFFECT_VARIANT_N": r"这个效果1回合只能使用(\d+)次",
    "SOFT_OPT_VARIANT": r"1回合只能使用1次",
    "SOFT_OPT": r"(?<!"这个卡名的效果")(?<!"这个卡名的)(?<!"这个效果的)(?<!"这个效果)1回合1次",
    "CHOOSE_ONE_PER_TURN": r"1回合1次.*从以下效果选择\d个发动",
    "OR_OUTPUT_ONE_PER_TURN": r"(加入手卡或特殊召唤|[^从以].*?或.*?(特殊召唤|加入手卡|送去墓地|除外|回到))",  # 产出侧二选一：A或B模式（非经典CHOOSE_ONE格式），需二次确认不是scopes的"A或者B"
    "TWICE_PER_TURN": r"1回合最多2次",
    "OPT_OPPONENT_TURN": r"对方回合1次",
    # RESOURCE_BOUNDED 不由正则提取——由代破效果识别后自动设定
}
```

### 2.6 效果文本分段

将 effect_text 按以下规则拆分为多个 Effect：

1. **有编号的效果**：匹配 `①|②|③|④|⑤|⑥|⑦|⑧|⑨|⑩` 以及 `1.|2.|3.` 等编号。每个编号段 = 一个 Effect。
2. **无编号效果**：若无任何编号标记，整段文本为单个 Effect（id = -1）。
   **"不能通常召唤"前导声明的智能分段（P17修复）**：当无编号文本以"这张卡不能通常召唤。"开头时，此句是限制性声明（非效果），应剥离为独立的 SUMMON_RULE 或特殊标记。此句后的效果文本（如"自己对同调怪兽的同调召唤成功时..."）作为独立 Effect 解析。剥离正则：`^这张卡不能通常召唤。` → 提取为 cannot_normal_summon 标记，从 effect_text 中移除该前缀后再进行效果解析。此剥离防止限制性声明被误当作 cost_text / condition_text 的一部分。
3. **灵摆怪兽**：灵摆效果文本（pendulum_effect）独立解析。怪兽效果文本独立解析。两部分 Effect 列表合并，但 source 标记不同（PENDULUM_ZONE vs MONSTER_ZONE）。

4. **非效果性规则声明的预处理**：在效果分段之前，先剥离以下非效果性文本：
   - `NAME_TREATED_AS_ARCHETYPE`
   - `SUMMON_RULE`
   - `USE_RESTRICTION`
   - **`超量素材行`**：匹配 `(\d+)星怪兽×(\d+)`（如"2星怪兽×2"）。提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2），**不在 ICP 中生成 Effect**。此剥离优先于效果编号匹配。剥离逻辑：匹配 `^((\d+)星怪兽×?(\d+)(以上)?)\r?\n` → rank=第2捕获组，min_monsters=第3捕获组，requires_same_level=True

5. **效果内部分段（"那之后，可以"混合必发/选发语义提取）**：
   - 若效果文本包含"那之后，可以" → 该 Effect 被拆分为两个逻辑段
   - 前段（"那之后"之前）：若不含"可以" → is_mandatory = True（必发）
   - 后段（"那之后，可以"之后）：is_mandatory = False（选发）
   - 两段各自的 atom 生成时，分别赋予对应的 is_mandatory 值
   - 此规则也适用于"那之后，...可以..."等变体（"可以"在后半段的任意位置）
   - 示例："那次战斗发生的对自己的战斗伤害变成0。那之后，可以把自己墓地存在的1只守备力1500以下的战士族调整加入手卡。"
     → 前段 atoms（LP_DAMAGE_NEGATE）→ is_mandatory = True
     → 后段 atoms（RECOVER）→ is_mandatory = False

**is_mandatory 对 ICP 的影响**：
- is_mandatory = True → 效果必然发动，触发概率 = 1.0，不受 timing_word 惩罚
- is_mandatory = False → 效果可选发动，触发概率 = 0.9（默认玩家会在有利时发动），受 timing_word 惩罚（WHEN × 0.85）
- 在 TI 匹配（§5.2）中，is_mandatory = True 的原子触发概率 = 1.0；False 的原子 = 0.8

---

## 三、D₁：单卡强度（Individual Card Power, ICP）

**假设**：该卡的效果必定成功结算（不被无效、不被去除、条件满足）。

### 3.1 原子效果提取

每个 Effect 的 effect_text 和 cost_text 被拆解为若干原子效果（AtomEffect）。

```
ScopeCondition {
    type: Enum                  # ARCHETYPE / RACE / ATTRIBUTE / LEVEL / ATK_RANGE / DEF_RANGE / CARD_TYPE / MONSTER_CARD_TYPE / SUMMON_TYPE / BATTLE_POSITION / CONTROL / ANY_MONSTER / ANY_CARD / EXACT_NAME / ABILITY / ...
    value: str                  # 具体值（如"雷族"、"光"、"4"、"SPELL"、"FUSION"、"SPECIAL_SUMMONED"、"FACEUP_ATTACK"、"OWN"、"TUNER"）
    operator: Enum              # EQ / NEQ / GT / LT / GTE / LTE（默认 EQ）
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
}
```

**source_locations 复合来源取值规则**：
- 若效果明确从单一位置（如"从手卡"）→ `source_locations = {HAND}`
- 若效果包含多个候选位置（如"在手卡·墓地存在"）→ `source_locations = {HAND, GY}`
- 多来源的价值按**概率加权和**计算（替代旧版 max 取法，因为多个位置的可用性互相补充而非简单取最优）：
  `source_location_multiplier = Σ( P(source_i) × value(source_i) )`
  其中 P(source_i) 默认为 1/n（等权），有 D 数据时动态估算（如 P(GY)=D中能从墓地触发该卡的卡密度）
- 在计分时，此加权和已在 §3.4 的 source_location_multiplier 计算中统一应用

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
| SEARCH_ANY_CARD | "把1张卡加入手卡" | 1.6 | 任意卡（含魔陷） |
| SEARCH_MULTI | "把最多N张...加入手卡" | 乘数 × min(N, 2) | 多张检索 |

SEARCH 基准价值 = 同数量 DRAW_PURE × 1.5（确定性溢价）。

检索数量提取：同"抽卡次数"规则，匹配 "1张/N张/最多N张"。

**C. MILL（堆墓）**

判定边界：从**卡组**或**手卡**将卡**送去墓地**，不含"破坏"语义。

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
| SS_SELF_FROM_PENDULUM_ZONE | 1.1 | 自身从灵摆区特召到怪兽区。价值介于 SS_SELF_FROM_HAND(0.8) 和 SS_SELF_FROM_GY(1.5) 之间：前提是此卡已被放置到灵摆区（消耗一次灵摆放置机会），但召唤出的怪兽本身不消耗通召权 |
| SS_TOKEN | 1.3 | 生成衍生物 |

**"无视召唤条件"修饰器**：
若效果文本含"无视召唤条件"（如"从卡组把1只「XX」无视召唤条件特殊召唤"），该 SPECIAL_SUMMON 原子的 value 额外 × 1.5（绕过常规出场手续的价值加成）。
该修饰器对应的 rider 枚举值为 `RIDER_IGNORE_SUMMON_COND`，在 ICP 聚合时作为额外乘数应用，而非负向扣分。
常见场合：从卡组/墓地直接拖出需要仪式召唤、融合召唤、同调召唤等正规手续的怪兽。
提取正则：`无视召唤条件`。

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

**F. 去除（REMOVAL）**

判定：将对方场上的卡从场上移除。

子类型及基准价值：

| 子类型 | 价值（每张） | 说明 |
|--------|------------|------|
| DESTROY | 2.0 | 破坏（触发遗言，可被代破） |
| BANISH | 2.5 | 表侧除外（绕过破坏抗性，不触发破弃遗言，可被除外回收触及） |
| BANISH_FACEDOWN | 3.2 | 里侧表示除外（无法被绝大多数回收卡触及，实质永久移除） |
| BOUNCE | 1.5 | 弹回手卡（不消灭，对方可再出） |
| SPIN | 1.8 | 弹回卡组（比回手更狠，需再检索） |
| SPIN_TO_BOTTOM | 1.9 | 弹回卡组最下方（比随机弹回可控性略高） |
| SEND_TO_GY | 2.0 | 送墓（非破坏，不触发"被破坏时"遗言） |
| TRIBUTE | 2.5 | 解放（不受效果影响也挡不住） |
| TAKE_CONTROL_FROM_OPPONENT | 2.5 | 从对方夺取怪兽控制权（去除+自己得一只） |
| GIVE_CONTROL_TO_OPPONENT | -0.5 | 将自己场上怪兽控制权转移给对方（战术性负面/交换效果，可配合回收卡转正） |
| EQUIP_OPPONENT | 1.5 | 当装备卡吸收（软去除） |
| SET_IN_SLOT | 1.2 | 里侧表示放置（不是真正去除） |

**GIVE_CONTROL_TO_OPPONENT 提取规则**：
- 中文模式：`控制权移给对方` / `控制权交给对方` / `得到...的控制权`（主语为自己怪兽转移给对方时）→ GIVE_CONTROL_TO_OPPONENT
- 区分方法：检查主语——若"自己场上"的怪兽控制权"移给对方" → GIVE_CONTROL；若"对方场上"怪兽"得到控制权" → TAKE_CONTROL_FROM_OPPONENT
- 战术价值：配合"洗脑解除"等回收卡、将负面怪兽（如熔岩魔神）送对方、触发离场/转移效果。默认价值 -0.5（纯"送出"无回报时为负），但在特定卡组中可转为正收益

**BANISH_FACEDOWN 提取规则**：
文本含"里侧表示除外" → BANISH_FACEDOWN
文本含"除外"但不含"里侧表示" → BANISH（表侧除外，默认）

**SPIN_TO_BOTTOM 提取规则**：
文本含"回到卡组最下面" / "返回卡组最下方" → SPIN_TO_BOTTOM

若去除为**非取对象**（文本中无"以...为对象"），× 1.3。

若去除为**不取对象**但非"选"（如"对方场上的怪兽全部破坏"），× 1.5（整场去除加成）。

"取对象"判断：
- 含 "以...为对象" / "选择...为对象" / "target" → 取对象
- 含 "选" 但不含 "为对象" → 需看 OCG 裁定。简化处理：若"选"出现在效果文本（非费用文本）中且后续是单张/单只 → 取对象。若"选"之后是"全部"→ 不取对象。若"选X张"且无"为对象" → 默认为取对象（保守估计）。
- **战斗对象指代（特殊规则）**：若效果在战斗相关触发（ON_DAMAGE_STEP / ON_BATTLE_DAMAGE / ON_ATTACK_DECLARED）中，文本含"那只怪兽"→ 这是指代已确定的战斗对象，**不取对象**。战斗已经确定了攻击对象和攻击目标，战斗破坏效果不以"选择对象"的方式运作（OCG规则：战斗破坏效果不取对象）。此规则防止误将战斗破坏判定为取对象。

**G. 无效（NEGATION）**

子类型：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| NEGATE_ACTIVATION | 3.0 | 无效发动（卡被无效后送墓，不计算为场上发动） |
| NEGATE_ACTIVATION_AND_DESTROY | 3.5 | 无效并破坏 |
| NEGATE_SUMMON | 3.5 | 无效特殊召唤（如"那次特殊召唤无效，那只怪兽破坏"）。**区别于 NEGATE_ACTIVATION（无效卡的发动）**：召唤本身不是"发动"行为，而是召唤行为。NEGATE_SUMMON 反制的是"召唤"这一动作，而非"卡的发动"。在 OCG 规则中两者窗口不同（召唤之际 vs 卡发动之际），但战术价值相近。提取：文本含"那次特殊召唤无效"+"破坏"→ NEGATE_SUMMON。NEGATE_SUMMON 的基础价值与 NEGATE_ACTIVATION_AND_DESTROY 相同（3.5），因为无效+破坏的组合价值等价。若仅含"无效"不含"破坏"→ 价值降至 2.5（相当于 NEGATE_EFFECT 等级） |
| NEGATE_EFFECT | 2.5 | 仅无效效果（卡仍留在场上） |
| NEGATE_EFFECT_PERMANENTLY | 3.0 | 永久无效 |
| NEGATE_ALL_ON_FIELD | 4.0 | 全场无效 |

提取：
```regex
无效(?!.*已经).{0,20}(发动|效果)
```

区分 NEGATE_ACTIVATION 与 NEGATE_EFFECT：
- 含 "发动无效" → NEGATE_ACTIVATION
- 含 "效果无效" 且不含 "发动无效" → NEGATE_EFFECT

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

**链式参照（CHAIN_REFERENCE）scope 处理**：
- 当效果文本中出现"那张卡"、"那些卡"、"那张魔法卡"等指代触发源的代词时，这些词不是常规范围描述
- 在 scope 提取中，链式参照被识别为特殊 ScopeCondition：`ScopeCondition(type=CHAIN_REFERENCE, value="TRIGGERING_CARD")`
- quality_multiplier 对 CHAIN_REFERENCE = 1.0（作用对象是确定的触发源卡，无范围不确定性）
- 在 TI 匹配中，CHAIN_REFERENCE 作用对象不触发"任意卡被破坏"类效果（因为破坏对象是正在发动的卡，而非场上任意选择的卡）
- 提取正则：`那张(魔法卡|陷阱卡|怪兽|卡)` / `那些卡` / `那个效果`

**隐式无效在 MAT 中的影响**：
- DB：若无其他 bypass，此卡的隐式无效可用于贯穿对手的发动 → bypass_value = 1.5（等效无效发动）
- OBB：若对手核心卡的发动可被此卡响应 → OBB 计算中计入 NEGATE_ACTIVATION 价值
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
        # ALL_EFFECTS / ACTIVATED_EFFECTS / CONTINUOUS_EFFECTS / MONSTER_ACTIVATED_EFFECTS
    scope: Enum               # 保护覆盖对象
        # SELF_ONLY（仅自身）/ SELF_AND_OWN_MONSTERS（自身+自己场上）/ FIELD_ALL（全己方场上）
    duration: Enum            # 持续时间
        # PERMANENT（永久，只要在场上） / THIS_TURN（仅本回合） / WHILE_ON_FIELD（在场持续）/
        # UNTIL_END_PHASE（直到结束阶段） / UNTIL_LEAVES_FIELD（直到离场）
    excludes_self: bool       # 是否排除自身（如"其他怪兽发动的效果"中"其他"排除自身）
    extra_immunities: Set[Enum]  # 额外叠加的免疫类型（BATTLE_DESTROY / EFFECT_DESTROY / TARGET / BANISH / BOUNCE / TRIBUTE / CONTROL）
}

value = base_value × source_filter_multiplier × duration_multiplier × scope_multiplier
```

**基准价值（base_value）**：

| effect_type | 基准价值 | 说明 |
|------------|---------|------|
| ALL_EFFECTS | 8.0 | "不受效果影响" |
| ACTIVATED_EFFECTS | 6.0 | "不受发动的效果影响" |
| MONSTER_ACTIVATED_EFFECTS | 4.5 | "不受怪兽发动的效果影响" |
| CONTINUOUS_EFFECTS | 2.0 | 仅免疫永续类效果（少见） |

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

| 额外免疫 | 叠加价值 |
|---------|---------|
| BATTLE_DESTROY_IMMUNE | 0.5 |
| EFFECT_DESTROY_IMMUNE | 1.0 |
| TARGET_IMMUNE | 1.5 |
| BANISH_IMMUNE | 0.75 |
| BOUNCE_IMMUNE | 0.5 |
| TRIBUTE_IMMUNE | 0.5 |
| CONTROL_IMMUNE | 0.25 |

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
| LOCK_ACTIVATE_SPELL_TRAP | 2.5 | 不能发动魔法/陷阱卡的效果 |
| LOCK_ACTIVATE_MONSTER_EFFECT | 3.0 | 不能发动怪兽效果（如"技能抽取"） |
| LOCK_SUMMON_TYPE | 2.0 | 不能进行特定类型的召唤（如"不能融合召唤"） |
| LOCK_SPECIFIC_ACTION_SEARCH | 3.5 | 封锁特定动作（如"不能用抽卡以外的方法从卡组把卡加入手卡"）。比 LOCK_SEARCH_DECK 范围略窄（抽卡仍可用），价值同上 |
| LOCK_GRAVEYARD_ACTIVATION | 2.0 | 不能发动墓地卡的效果 |
| LOCK_BANISH_ACTIVATION | 1.5 | 不能发动除外区卡的效果 |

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

# 范围检测
中文: 双方不能用      → scope = BOTH_PLAYERS，对称惩罚 ×0.80
中文: 对方不能用      → scope = OPPONENT_ONLY，无惩罚
中文: 不能用（无主语）→ 默认判断：若效果文本含"只要这张卡在"且为 PASSIVE → 通常是 BOTH_PLAYERS（对称封锁）；若为主动触发 → 可能是 OPPONENT_ONLY
```

**LOCK 在 ICP 聚合中的贡献**：
```
lock_score = Σ(lock_atom.value × scope_modifier × duration_modifier × frequency_multiplier × 0.6)
```
其中 0.6 为 LOCK 专用缩放系数（高于 PROTECTION 的 0.1 和 FLOATING 的 0.1，因为封锁/压制往往是卡片的核心功能而非辅助属性）

---

**S. 代破（DESTROY_SUBSTITUTE）**

判定边界：效果文本含"可以作为代替"+"取除"/"送去墓地"/"除外"等消费性动作，换取一次不被破坏。**不是"免疫破坏"（PROTECTION），也不是"ON_DESTROYED 触发效果"**——代破是资源消耗型的条件性保护，不进入连锁（spell_speed=0），自动适用。

子类型及基准价值：

| 子类型 | 价值（每1次） | 说明 |
|--------|-------------|------|
| DESTROY_SUBSTITUTE_DETACH | 1.5 | 取除1个超量素材代替破坏 |
| DESTROY_SUBSTITUTE_SEND_SELF | 1.0 | 自身送墓代替破坏 |
| DESTROY_SUBSTITUTE_BANISH_SELF | 1.2 | 自身除外代替破坏 |
| DESTROY_SUBSTITUTE_DESTROY_OTHER | 1.3 | 破坏自己场上其他卡代替 |
| DESTROY_SUBSTITUTE_DISCARD | 1.4 | 丢弃手卡代替破坏 |

提取规则（简体中文）：
```regex
(可以|能)(把|将)这张卡(\d+)个超量素材取除(作为代替|代替)  → DESTROY_SUBSTITUTE_DETACH
(可以|能)作为代替(把|将)这张卡(\d+)个超量素材取除         → DESTROY_SUBSTITUTE_DETACH
(可以|能)(作为代替|代替)(把|将)这张卡送去墓地              → DESTROY_SUBSTITUTE_SEND_SELF
(可以|能)(作为代替|代替)(把|将)这张卡除外                  → DESTROY_SUBSTITUTE_BANISH_SELF
(可以|能)(作为代替|代替)(把|将)(自己场上)的?.*破坏          → DESTROY_SUBSTITUTE_DESTROY_OTHER
```

代破效果的关键属性：
- `spell_speed = 0`（不进入连锁）——**强制覆盖** ON_DESTROYED 的白名单推演
- `frequency_restriction = RESOURCE_BOUNDED`：可用次数 = floor(素材数/每次消耗)。默认 max_uses = 2
- `frequency_multiplier = 1.0 + 0.3 × (max_uses - 1)`（2次→×1.3，上限×2.0）
- `timing_window = 1.0`（自动适用，无需触发窗口）
- `scope` 默认 = SELF_ONLY（若文本含"自己场上的怪兽"则 scope=SELF_AND_OWN_MONSTERS）

代破的适用场景：默认覆盖战斗破坏+效果破坏（除非文本明确指定仅某一类）。

**代破效果的 ICP 聚合**：
```
destroy_substitute_score = Σ(dest_sub_atom.value × max_uses_ratio × frequency_multiplier × 0.15)
```
- `max_uses_ratio = min(max_uses, 3) / 3`
- `0.15` 为代破专用缩放系数（介于 PROTECTION 0.1 和 LOCK 0.6 之间）
- PASSIVE 类型的代破效果使用此独立路径，不适用 speed_multiplier 和 timing_window_multiplier

**代破在 EndBoard 角色中的判定**（§5.5）：若 C 有 DESTROY_SUBSTITUTE 原子 → 视为"软阻抗"，role_score 附加 +0.5。

**代破在 DB（§6.1）中的贡献**：代破对破坏类去除提供 bypass_value = 1.0。非破坏类去除不受影响。

**代破在 VUL（§6.3）中的修正**：代破对破坏类去除使 threat ×0.5，对非破坏类不变。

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
| LP_DAMAGE | 0.3 |
| LP_RECOVER | 0.2 |
| LP_DAMAGE_EQUAL_TO_ATK | 按 ATK/1000 × 0.3 |
| LP_HALVE | -1.5（对自身半减）或 3.0（让对方半减） |
| LP_DAMAGE_NEGATE | 期望战斗伤害 / 1000 × 0.3（× 触发概率乘数）|
| LP_DAMAGE_NEGATE_ALL | 2.0（全场战斗伤害变0，如"和睦的使者"级别效果）|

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
| ATK_BECOME | 依最终值计算。默认公式：(最终值 - 原ATK) / 500 × 0.4。正值为加分，负值为扣分。**变形包例外**：若 ATK_BECOME 与 LEVEL_CHANGE（或 LEVEL_CHANGE_SELF）同时出现在同一 Effect 中，且该 Effect 包含 SS_SELF_FROM_HAND 或 SS_SELF_FROM_GY → 视为"战略性变形"，ATK_BECOME 的扣分取消（设为 0，不扣也不加）。判断条件：同一 Effect 内同时存在 (ATK_BECOME → 降低) + (SS_SELF_*) + (LEVEL_CHANGE_*)，则 ATK_BECOME 值 = 0 |
| ATK_DOUBLE | (原ATK)/500 × 0.4 |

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

**K3. 属性赋予/变更（ATTRIBUTE_CHANGE）**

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

#### 3.2.2 负收益原子（费用与自我惩罚）

**O. 费用（COST）**

费用是效果发动的代价，在语法上位于"才能发动"之前。所有费用原子默认价值为负。

**"软费用"（Soft Cost）概念**：部分费用操作虽然在语法上是cost，但其**副作用可能是正面的**（或至少不是纯负面的）。对cost原子做二次评估：

1. **堆墓型费用**（COST_SEND_TO_GY_FROM_DECK）：若被送墓的卡属于 D 中存在 ≥1 张可被此操作触发正面墓地效果的卡 → cost扣分减半（如 -1.0 → -0.5）
2. **丢弃型费用**（COST_DISCARD）：若 D 中存在 ≥1 张被丢弃时触发正面效果（ON_DISCARD）的卡 → cost扣分减半（如 -2.5 → -1.25）
3. **解放型费用**（COST_TRIBUTE）：若被解放的怪兽在 D 中存在 ≥1 张被解放时触发正面效果（ON_TRIBUTED）的卡 → cost扣分减半（如 -2.0 → -1.0）
4. **除外型费用**（COST_BANISH_SELF）：若 D 中存在 ≥1 张被除外时触发正面效果的卡 → cost扣分减半
5. **自身送墓型费用**（COST_SEND_SELF_TO_GY）：若该卡在墓地有正面效果（如可从墓地 SS_SELF_FROM_GY、RECOVER 等）→ cost扣分减半（如 -2.5 → -1.25）。判定：检查 parsed_C.effects 中是否有 source_locations 含 GY 的正收益原子 → 若有，此费用具有"转化价值"（送墓不是纯亏，而是将卡移动到可利用的位置）

软费用的"半减"仅应用于 ICP 中的 cost_atom 价值，不改变 cost 的语法标签。
若 D 中触发正面效果的卡 ≥3 张 → 扣分进一步减至 1/3。

**费用筛选修正（Filtered Cost Adjustment）**：
当费用操作带有属性/种族/字段/卡片类型等筛选条件时，可选卡池缩小，费用负担更重。修正规则：
- 属性筛选（如"丢弃1只风属性怪兽"）→ 基准值 × 1.12（可选池缩小约30%）
- 种族筛选 → × 1.12
- 字段筛选 → × 1.16
- 卡片类型筛选（如"丢弃1只怪兽"）→ × 1.08
- 复合筛选（如"丢弃1只风属性·机械族怪兽"）→ 取最严约束 × 1.2
- 但若 D 中符合筛选条件的卡 ≥ 5 张 → 修正取消（可选池足够大，约束影响可忽略）
- 在软费用机制中，筛选型费用的软费用半减门槛从 1 张提高到 2 张（可选池更窄，更难触发正面效果）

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
| COST_DESTROY_SELF | -3.0 | 破坏自己场上1张卡 |
| COST_BANISH_SELF | -3.0 | 除外自己场上/墓地1张卡 |
| COST_BANISH_DECK_TOP | -1.5 | 里侧除外卡组上方X张 |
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
| COST_DETACH_XYZ_MATERIAL_MULTI | -0.8×N | 取除N个超量素材 |
| COST_FUSION_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为融合素材（资源转化，介于解放-2.0和送墓-1.0之间。素材送墓后可触发墓地效果，具有转化价值） |
| COST_FUSION_MATERIAL_HAND | -2.0 | 将手卡1只怪兽作为融合素材（类似丢弃，但融合结果是资源转化非纯亏） |
| COST_FUSION_MATERIAL_DECK | -1.0 | 从卡组将融合素材送去墓地（如"从卡组把融合素材怪兽送去墓地"。来源成本更低，扣分更少。素材送墓后可用于其他墓地效果） |
| COST_SYNCHRO_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为同调素材 |
| COST_SYNCHRO_MATERIAL_HAND | -2.0 | 将手卡1只怪兽作为同调素材 |
| COST_XYZ_MATERIAL_FIELD | -1.0 | 将场上1只怪兽作为超量素材（素材叠在下方可再利用作弹药） |
| COST_LINK_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为链接素材 |
| COST_SEND_SELF_TO_GY | -2.5 | 将自身从场上送去墓地（如"把场上的这张卡送去墓地才能发动"）。区别于 COST_TRIBUTE（-2.0，解放有特定规则语义）和 COST_DESTROY_SELF（-3.0，破坏触发遗言/可被代破规避）。送墓自身是确定性的、不可规避的资源消耗，介于解放和破坏自身之间。若此卡在墓地有正面效果（如 SS_SELF_FROM_GY、RECOVER 等），软费用机制可使扣分减半（-1.25）。提取规则：文本含"把场上的这张卡送去墓地"+"才能发动"→ COST_SEND_SELF_TO_GY |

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
| RIDER_CANNOT_ATTACK | -0.5 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽不能攻击" | 限制攻击 |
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
    "RIDER_CANNOT_ATTACK": r"(这个|此)效果特殊召唤的怪兽.*不能攻击",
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
| EXACT_NAME | 1.0 | 效果指定了精确的卡名 |
| ARCHETYPE | 0.9 | 效果指定了字段 |
| ARCHETYPE_CARD | 1.0 | 效果指定了字段的"卡"（含怪兽+魔法+陷阱，范围比仅字段怪兽广） |
| ARCHETYPE_MONSTER | 0.9 | 效果指定了字段的"怪兽"（仅字段怪兽） |
| RACE | 0.8 | 效果指定了种族 |
| ATTRIBUTE | 0.8 | 效果指定了属性 |
| LEVEL_RANGE | 0.75 | 效果指定了等级范围 |
| ATK_DEF_RANGE | 0.7 | 效果指定了攻守范围 |
| CARD_TYPE | 0.85 | 效果指定了卡片类型（怪兽/魔法/陷阱），如"魔法·陷阱卡" |
| MONSTER_CARD_TYPE | 0.75 | 效果指定了怪兽卡类型（通常/效果/融合/同调/超量/链接），如"融合怪兽" |
| SUMMON_TYPE | 0.8 | 效果指定了召唤方式类型（特殊召唤的/通常召唤的），如"和特殊召唤的怪兽进行战斗" |
| BATTLE_POSITION | 0.9 | 效果指定了表示形式（攻击表示/守备表示） |
| CONTROL | 0.85 | 效果指定了控制者（自己场上/对方场上） |
| ABILITY | 0.70 | 效果指定了怪兽能力标签（调整/二重/灵魂/反转/卡通/同盟），如"战士族调整"。缩小了约30%的候选池（调整怪兽约占怪兽总量的10%~15%，二重/灵魂/卡通更稀少）|
| ANY | 1.1 | 效果无限制范围（但可能质量更差） |
| ANY_CARD_ON_FIELD | 1.25 | 场上任意1张卡（怪兽+魔陷+场地，最广单点范围） |
| SELF_ALL_MONSTERS | 1.25 | 自己场上全部怪兽（含多个怪兽区，不含对方） |
| OPPONENT_ALL_MONSTERS | 1.2 | 对方场上全部怪兽 |
| WHOLE_FIELD | 1.3 | 整场效果（含双方全部卡） |
| SELF_ALL_CARDS | 1.35 | 自己场上全部卡（怪兽+魔陷+场地） |
| SELF_ONLY | 1.0 | 效果仅作用于自身（如"这张卡的攻击力上升X"）。等效于无范围约束的基础情况，不施加任何范围加成或惩罚 |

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

**PASSIVE 非 LOCK 原子的 timing_window 规则**（新增）：PASSIVE 类型的增益（ATK_GAIN、DEF_GAIN）、代破（DESTROY_SUBSTITUTE）、保护（PROTECTION）等非 LOCK/非 FLOATING 的原子效果**不适用 timing_window_multiplier**（等效=1.0），因为它们是持续适用的而非窗口触发的。若 trigger_condition == PASSIVE，则 speed_multiplier 锁定为 1.0，timing_window_multiplier 锁定为 1.0，timing_word_multiplier 锁定为 1.0。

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
| 连锁X以上 | 0.7 - 0.1 × (X-2) | |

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
          × symmetry_multiplier)    # symmetry_multiplier: 双方对称效果 → ×0.80，单向效果 → ×1.0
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
    , 0, 10
)
```

**排除规则**：
- FLOATING 效果（FLOAT_*）的原子不参与 Σ(atom.value × ...) 求和，仅通过 `floating_score` 路径贡献
- SUMMON_RULE 效果完全跳过，不参与 ICP 任何部分

**费用筛选修正**：若费用原子带属性/种族/字段/类型筛选，且 D 中符合条件卡 < 5 张 → cost_atom.value × 1.12（可选池缩小）。D 中符合条件卡 < 2 张时，软费用半减门槛从 1 提高到 2。

#### 变量说明

| 变量 | 含义 | 详见 |
|------|------|------|
| `atom.value` | 原子效果基准分 | §3.2 |
| `quality_multiplier` | 目标范围乘数（OR取max, AND取 min×0.85ⁿ⁻¹） | §3.3 |
| `source_location_multiplier` | 来源位置乘数（复合来源取概率加权和） | 下方乘数表 |
| `speed_multiplier` | Spell Speed 乘数（1→1.0, 2→1.3, 3→1.5, 手坑→1.4） | §3.3 |
| `timing_window_multiplier` | 时机窗口乘数（主要阶段→1.0, 战阶→0.4, 伤害步骤→0.2） | §3.3 |
| `timing_word_multiplier` | WHEN→0.85, IF→1.0, AT_THE_MOMENT_OF→0.65（"之际"窗口比"时"更窄，约70%的"时"概率×约0.92="之际"独有窄窗修正=0.65）（不适用于遗言和CONDITIONAL/PASSIVE类型） | §3.3 |
| `frequency_multiplier` | NO_RESTRICTION→2.0, HARD_OPT→1.0, ONE_TIME_USE→1.0 | §3.5 |
| `protection_score` | 参数化抗性分 ×0.1（base × source_filter × duration × scope） | §3.2.1 H |
| `floating_score` | 遗言分 ×0.1（产出价值 × 被动折扣0.75~0.85 × 触发概率 × 时机 × 循环溢价） | §3.2.1 I |
| `atk_def_score` | (ATK-1500)/3000×2.0 + (DEF-1000)/3000×0.5，上限3.0。注：现代游戏环境中主流下级怪兽的ATK分布中位数接近1800~2000，但公式以1500为基准维持保守估计以兼容所有环境。DEF贡献权重0.5在链接怪兽（无DEF）占比高的现环境中偏高，但为保留守备力维度的判断价值故维持不变 | - |
| `pendulum_scale_score` | (scale/13)×2.0 + 一致性bonus + 极端性bonus，上限3.0 | §3.4 |
| `tuner_score` | 0.8 + 0.2×(D中配合非调整数/max(怪兽总数,1))×5，上限2.0 | - |
| `symmetry_multiplier` | 效果同时影响双方（"双方..."）→ ×0.80，仅影响对方/自己 → ×1.0（默认）。对称性惩罚反映封锁/负面效果对自己也产生限制的额外成本 | §3.2.1 G1 |
| `lock_score` | LOCK 原子分：Σ(lock_atom.value × scope_modifier × duration_modifier × frequency_multiplier × 0.1)。PASSIVE 类型的封锁效果使用 lock_score 而非主求和路径 | §3.2.1 G1 |
| `destroy_substitute_score` | 代破原子分：Σ(dest_sub_atom.value × max_uses_ratio × frequency_multiplier × 0.15)。PASSIVE 类型的代破效果不适用 speed/timing | §3.2.1 S |
| `level_change_score` | 等级变化效果分 ×0.1 | §3.2.1 K1 |
| `battle_position_score` | 表示形式变更效果分 ×0.1 | §3.2.1 K2 |
| `attribute_change_score` | 属性赋予/变更效果分 ×0.1 | §3.2.1 K3 |
| `race_change_score` | 种族赋予/变更效果分 ×0.1 | §3.2.1 K4 |

> **SS_SELF_* 系列例外**：SS_SELF_FROM_HAND / SS_SELF_FROM_GY / SS_SELF_FROM_HAND_GY 的基准 value 已内嵌来源信息，source_location_multiplier 强制为 1.0。
>
> **临时保护说明**：duration=THIS_TURN 的保护 ×0.35 后 contribution 自然远低于 PERMANENT 保护，不会出现"临时保护比永久保护分高"的倒挂。

**来源位置乘数表**（source_location_multiplier）：

通用乘数（默认，适用于 SEARCH / RECOVER / REMOVAL / NEGATION / FLOATING 输出 / PROTECTION 等大多数原子类型）：

| 来源位置 | 乘数 | 说明 |
|---------|------|------|
| HAND | 0.8 | 从手卡消耗资源 |
| GY | 1.5 | 从墓地利用已消耗资源 |
| BANISH | 1.3 | 从除外区回收 |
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

### 3.5 频率限制对 ICP 的处理

- **HARD_OPT_CARDNAME**：多效果卡 → 全部效果价值求和（因为各效果各1次，不冲突）
- **HARD_OPT_PER_EFFECT**：同上，全部求和不打折扣
- **CHOOSE_ONE_PER_TURN**：只取价值最高的那个效果，其余效果价值 × 0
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
- **ONE_TIME_USE**：效果价值 × 1.0（天然一次性，魔法/陷阱卡发动后送墓不可复用）
  - 自动判定：若 card_type == SPELL 且 spell_type ∈ {NORMAL, QUICKPLAY, RITUAL} → 所有效果自动标记 ONE_TIME_USE
  - 自动判定：若 card_type == TRAP 且 trap_type == NORMAL → 所有效果自动标记 ONE_TIME_USE
  - 即使效果文本中无频率限制文本（匹配为 NO_RESTRICTION），也按 ONE_TIME_USE ×1.0 处理
  - 永续魔法/永续陷阱/场地魔法/装备魔法/反击陷阱不在此列（可留在场上或持续影响）
- **HARD_OPT_DUEL**：效果价值 × 1.0（只有1次，但价值不变）
- **RESOURCE_BOUNDED**（新增）：效果价值 × (1.0 + 0.3 × (max_uses - 1))，上限 ×2.0。代破 max_uses=2→×1.3，3→×1.6，4+→×2.0

---

## 四、D₂：可出性（Accessibility, ACC）

### 4.1 召唤/发动固有难度（ISD）

#### 4.1.1 主卡组怪兽

**基础难度**（由等级决定，从 10 分开始扣）：

| 等级 | 基础 ISD | 说明 |
|------|---------|------|
| 1~4 | 10.0 | 无需祭品，直接通常召唤 |
| 5~6 | 7.0 | 需要 1 只祭品，但若有 IGNITION_FROM_HAND 或 SS_SELF_FROM_HAND → ISD = 10.0（从手卡自跳，不占通召） |
| 7+ | 4.0 | 需要 2 只祭品，但若有 IGNITION_FROM_HAND 或 SS_SELF_FROM_HAND → ISD = min(10.0, 4.0 + 6.0 × (D中能检索此卡的卡数/max(D中怪兽总数,1)) × 3) |
| 10+（神） | 3.0 | 需要 3 只祭品 |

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

**灵摆区放置修正**（P10/P15修复）：
若 C.monster_type == PENDULUM：
- 灵摆怪兽可从手卡直接放置到灵摆区（不占通召权、不进入连锁）
- PENDULUM_PLACEMENT_ISD = 9.5（类似魔法卡发动，但略低因对方灵摆刻度可挤压）
- ISD = max(base_ISD, PENDULUM_PLACEMENT_ISD)
- requires_normal_summon = False（灵摆区放置不占通召权）

**卡组修正因子**（通过扫描己方卡组 D 计算）：

```
tribute_ease = min(1.0, 
    0.5
    + 0.3 × (D中能增加通召权的卡数 / 40)
    + 0.5 × (D中能代替1只祭品的卡数 / 40)  # "可以当作2只解放"
    + 0.7 × (D中能产生衍生物的卡的平均每回合衍生物产量 / 2)
)
```

"增加通召权"文本模式：
```regex
(通常召唤外加上|在通常召唤之外|可以进行\d+次通常召唤|召唤(手续|条件)不需要)
```

"代替祭品"文本模式：
```regex
(可以作为\d只解放的代替|当作\d只(的)?解放|可以(把|将).*作为解放的代替|不需要解放)
```

"衍生物产量"计算：
对 D 中每张卡，提取其 TOKEN 生成效果（见 3.2.1 E）的 token_count。使用中位数作为 representative。

```
ISD = base_score + (10 - base_score) × tribute_ease
```

最终 ISD clamp 到 [1, 10]。

**特殊召唤怪兽**（文本含"不能通常召唤"/"必须用...才能特殊召唤"）：
基础 ISD = 3.0，然后根据 D 中是否有满足召唤条件的卡来加分。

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

```
ISD_ED = material_availability × 10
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
    requires_same_level: bool  # 是否需要同等级（超量）
    requires_field_spell: bool # 是否需要场地魔法
    archetype_restriction: str | None
    named_material: str | None # 指定素材卡名（如"青眼白龙"），复合适配存储第一个精确卡名约束
    named_materials: List[str] # 所有指定卡名素材列表（支持多个命名素材）
    atk_min: int | None        # 素材ATK下限约束（如"攻击力2500以上"）
    atk_max: int | None        # 素材ATK上限约束（如"攻击力1500以下"）
    def_min: int | None        # 素材DEF下限约束
    def_max: int | None        # 素材DEF上限约束
    level_min: int | None      # 素材等级下限约束
    level_max: int | None      # 素材等级上限约束
    extra_constraints: List[str] # 其他文本约束（无法结构化的条件，如"从额外卡组特殊召唤的怪兽"等）
    relational_constraints: List[RelationalConstraint]  # 素材间关系性约束（如"相同种族""属性不同""等级合计为X"等）
}
```

`specificity` 计算（静态默认值，若 D 可用则替换为动态值）：
- 素材要求精确卡名 → 0.1（极难凑）
- 素材要求字段 → 0.3
- 素材要求种族+属性 → 0.5
- 素材要求种族或属性 → 0.6
- 素材要求"N星怪兽×M"且等级N为固定值 → 0.75（比"任意怪兽"窄，比"字段"通常宽）
- 素材要求"N星以上/以下怪兽"（等级范围约束） → 0.85（范围更宽）
- 素材要求"任意怪兽" → 1.0
- 要求"N只以上怪兽" → 0.7 × (1 - 0.1×(N-2))
- 素材要求"同调怪兽+同调怪兽"等额外怪兽作为素材 → 0.2（极难凑，需先出其他额外怪兽）
- 素材要求"包含字段X的怪兽"（素材中至少1只属于字段X） → 0.5（比纯字段宽，比任意窄）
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
        return card_in_deck.monster_type.name == scope.value.upper()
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
            return card_in_deck.is_spirit == True
        elif scope.value == "FLIP":
            return card_in_deck.is_flip == True
        elif scope.value == "TOON":
            return card_in_deck.is_toon == True
        elif scope.value == "UNION":
            return card_in_deck.is_union == True
        return False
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
| "这张卡在灵摆区存在，[条件]的场合才能发动" | -1.0 + D中N字段怪兽占比×1.5 | 从灵摆区发动的条件式效果：前提是该卡已被放置到灵摆区（消耗一次灵摆放置机会，但本身不占通召权）。扣分低于 FROM_HAND(-1.5) 因为灵摆区放置比手卡存在更容易实现（可从手卡直接放置） |
| "自己场上有[字段]怪兽存在的场合，这张卡从灵摆区特殊召唤" | -2.0 + D中N字段怪兽占比×2.0 | 灵摆区自跳需场上条件，同 FROM_HAND 的条件规则但来源位置为 PENDULUM_ZONE |
| "自己对同调怪兽的同调召唤成功时"（事件触发条件，P17修复） | -1.5（基础） + D同调密度修正 | **事件触发型出场条件**：该卡的出场依赖于一次游戏事件的发生（同调召唤成功），而非静态场上条件。扣分 = -1.5 + (1 - P(event_occurs)) × 3.0。P(event_occurs) 由 Event-Driven ISD 模型（§4.1.1）给出。若 D 中同调能力密度高 → 扣分接近 -1.5；若 D 中无同调手段 → 扣分达 -4.5 |
| "自己对融合/超量/链接/仪式/灵摆召唤成功时"（事件触发条件，P17修复） | -1.5（基础） + D对应召唤方式密度修正 | **通用事件触发型出场条件**：同上述规则，根据具体召唤方式的 P(event_occurs) 做线性修正。融合/同调/超量/链接/仪式/灵摆各召唤方式均有独立的 P(event_occurs) 值（见 Event-Driven ISD 模型概率表） |
| "对方把怪兽特殊召唤成功时"（对手事件触发，P17修复） | -2.0 + P(对手特召) | **对手事件触发型出场条件**：触发权在对手手中，不确定性更高。扣分更重。P(对手特召) 默认 = 0.7（现代环境中对手高概率会特召） |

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

### 4.4 ACC 聚合公式

```
ACC = clamp(
    0.35 × ISD
    + 0.35 × SEARCH_ACC
    + 0.30 × COND
    , 0, 10
)
```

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

```
TI_score = 0
for each X in D (X ≠ C):
    for each trigger_condition in X.effects[*].trigger_condition:
        for each atom in C.effects[*].atoms:
            if atom_matches_trigger(atom, trigger_condition, X):
                trigger_value = get_effect_value(X, matched_effect)  # 该触发效果的 ICP 价值
                trigger_prob = get_trigger_probability(atom, trigger_condition)
                timing_modifier = 1.0 if X.effects[matched].timing_word == "场合" else 0.6
                TI_score += trigger_value × trigger_prob × timing_modifier
```

**atom_matches_trigger 判定**（核心：效果产出与触发条件的匹配）：

| 产出类型（atom） | 匹配触发条件 |
|-----------------|-------------|
| SS 召唤了怪兽 | ON_SPECIAL_SUMMON, ON_SUMMON。**召唤方式子类型匹配（P17修复）**：若 SS 的召唤方式可确定（如卡的效果执行的是"同调召唤"而非泛用"特殊召唤"），则额外匹配对应的 ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON / ON_XYZ_SUMMON / ON_LINK_SUMMON / ON_RITUAL_SUMMON / ON_PENDULUM_SUMMON 枚举。若 C 的产出是"同调召唤"而 X 的触发条件是 ON_SPECIAL_SUMMON（泛用），匹配成功但应用折扣 ×0.5（因为 X 的实际触发条件可能比泛用特召更窄）；若 X 的触发条件是 ON_SYNCHRO_SUMMON（精确），匹配成功且无折扣 |
| 将卡送去墓地 | ON_SENT_TO_GY |
| 破坏了卡 | ON_DESTROYED（被破坏触发）；ON_BATTLE_DESTROYED_OPPONENT_MONSTER（自身战斗破坏对方）。**卡片类型匹配修正（P0修复）**：破坏的是魔法卡/陷阱卡 vs 破坏的是怪兽，需分别匹配：(1) 若 C 破坏的是对方**魔法卡**（如链式参照中的魔法卡），仅在 X 的触发条件覆盖"卡被破坏"（非"怪兽被破坏"）时匹配；(2) 若 X 的触发条件为"自己场上的怪兽被破坏时" → 破坏魔法卡不触发；(3) 若 X 的触发条件为"自己场上的卡被破坏时"→ 破坏魔法卡可触发。为此在 atom_matches_trigger 中增加 `destroyed_card_type` 过滤维度 |
| 除外了卡 | ON_BANISHED。同 DESTROY 的卡片类型匹配修正：区分"怪兽被除外"vs"卡被除外" |
| 抽了卡 | ON_DRAW |
| 丢弃了卡 | ON_DISCARD |
| 解放了怪兽 | ON_TRIBUTED |
| 发动了效果/卡 | ON_ACTIVATION, ON_OTHER_CARD_ACTIVATE |
| 检索了卡（卡加入手卡） | ON_ADDED_TO_HAND（需额外添加此触发类别） |
| 特殊召唤自身 | ON_SPECIAL_SUMMON（且目标范围包含 C） |
| 生成了衍生物 | ON_SPECIAL_SUMMON |
| ATTACH_AS_XYZ_MATERIAL（将卡叠放为素材） | ON_ATTACHED_AS_XYZ_MATERIAL |
| COST_DETACH_XYZ_MATERIAL（取除超量素材） | ON_DETACHED_AS_XYZ_MATERIAL（取除后触发素材自身效果） |
| 等级变更（LEVEL_CHANGE_*） | 无直接触发条件（但可间接触发等级相关的条件效果） |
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

**触发概率**：

| 情形 | 概率 |
|------|------|
| C 的效果是主动发动且激活后必然产生该产出 | 1.0 |
| C 的效果是必发效果（mandatory）| 1.0 |
| C 的效果是选发但有明确条件（如"1回合1次"） | 0.8 |
| C 的效果触发需要对手配合（如"对方把怪兽召唤时"） | 0.3 |
| C 的效果触发在对手回合（如"对方回合也能发动"） | 0.6 |
| C 的效果为复合延迟触发（CompoundTrigger） | compound_trigger_prob（见 §2.4.1） |

### 5.3 触发出（Trigger-Out, TO）

D 中其他卡的效果是否触发/支援 C？

```
TO_score = 0
for each X in D (X ≠ C):
    # X 能否检索 C？（已在 SEARCH_ACC 中计分，此处只计算额外加成）
    
    # X 能否从卡组/墓地/除外特殊召唤 C？
    for each atom in X.effects[*].atoms:
        if atom.type == SPECIAL_SUMMON and scope_matches_any(atom.scopes_groups, C):
            # 取所有来源中的最优来源价值
            best_source_value = max(source_value_map[loc] for loc in atom.source_locations)
            TO_score += best_source_value * 1.0  # 归一化到 TO 量纲
    
    # X 的效果是否因 C 在场而增强？
    if has_conditional_boost_for_card(X, C):
        TO_score += 1.0  # C 在场时 X 效果增强
    
    # X 是否为 C 提供费用素材？
    # 例：X 能从卡组堆墓 → C 需要墓地有卡
    if provides_cost_resource(X, C):
        TO_score += 1.5
    
    # X 能否回收 C？
    for each atom in X.effects[*].atoms:
        if atom.type == RECOVER and matches(C, atom.scopes_groups):
            TO_score += 1.0
    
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
- 留在场上时能在对方回合提供阻抗
- 判定：(有 Quick Effect 或 spell_speed ≥ 2 或 陷阱卡) 且 (NEGATE ≥ 1 或 REMOVAL ≥ 1 或 持续锁定效果 或 LOCK ≥ 1)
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

角色匹配得分：

```
role_score = 0
# R1~R8 角色匹配
for each role in [Starter, Extender, Searcher, EndBoard, Handtrap, Recovery, BoardBreaker]:
    if C matches role:
        # 统计 D 中属于该角色的卡数量
        role_count_in_D = count_cards_with_role(D, role)  # 不含 C
        if role_count_in_D == 0:
            role_score += 3.0   # 填补空白
        elif role_count_in_D <= 2:
            role_score += 1.5   # 增强薄弱环节
        elif role_count_in_D <= 5:
            role_score += 0.5   # 常规补充
        else:
            role_score += 0     # 溢出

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
        role_score += 0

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
        role_score += 0.1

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
        role_score += 0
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
        role_score += 0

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
        role_score += 0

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
        role_score += 0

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
        role_score += 0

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
        role_score += 0
```

**策略权重修饰**（根据 5.1 判定的策略类型）：

| 策略类型 | Starter 权重 | Extender 权重 | EndBoard 权重 | Searcher 权重 | Handtrap 权重 | BoardBreaker 权重 | Beatstick 权重 | GrudgeFloater 权重 | MillTrigger 权重 |
|---------|-------------|--------------|--------------|-------------|--------------|-----------------|---------------|-------------------|--------------------|
| COMBO | ×1.5 | ×1.5 | ×1.2 | ×1.3 | ×0.8 | ×0.7 | ×0.6 | ×0.8 | ×2.0 |
| CONTROL | ×1.0 | ×0.8 | ×1.5 | ×1.2 | ×1.5 | ×1.0 | ×1.0 | ×1.2 | ×0.8 |
| AGGRO | ×1.2 | ×1.0 | ×1.0 | ×1.0 | ×0.7 | ×1.3 | ×1.8 | ×0.9 | ×0.6 |
| BURN | ×0.8 | ×0.5 | ×0.5 | ×1.0 | ×0.5 | ×0.5 | ×0.8 | ×1.0 | ×0.5 |
| MIDRANGE | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 |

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

### 5.6 字段/种族/属性/等级/卡名协同

```
trait_synergy = 0
for each X in D (X ≠ C):
    overlap = 0
    for each arch in C.archetypes:
        if arch in X.archetypes:
            overlap += 1.0  # 共字段（字段均来自 setcode 映射或规则声明，置信度均为 1.0）
    
    # === 卡名级别协同（NAME_TREATED_AS_SPECIFIC_CARD 的协同路径）===
    if C.treated_as_name is not None:
        # 若 C 的卡名被当作 treated_as_name 使用，则 C 在逻辑上等价于目标卡名,
        # 检查 X 的效果文本是否涉及 treated_as_name
        if C.treated_as_name in X.desc or X.name == C.treated_as_name:
            overlap += 0.6  # 卡名级别的间接协同
        # 若 X 能检索 treated_as_name（精确卡名检索），则 X 也能检索 C
        for each effect in X.effects:
            if effect has EXACT_NAME scope and scope.value == C.treated_as_name:
                overlap += 1.2  # 精确卡名检索的协同价值（高于字段检索的0.5）
            # 若 X 能检索 treated_as_name 所属字段，则间接覆盖 C
            if C.treated_as_archetypes:  # treated_as_name 所属字段（查 strings.conf setcode 映射）
                for each arch in C.treated_as_archetypes:
                    if arch in X.archetypes:
                        overlap += 0.3  # 间接字段协同
    
    if C.race == X.race:
        overlap += 0.5     # 共种族
    if C.attribute == X.attribute:
        overlap += 0.5     # 共属性
    if C.level is not None and X.level is not None and C.level == X.level:
        overlap += 0.8     # 共等级（同调素材兼容、仪式解放兼容）
    if C.rank is not None and X.level is not None and C.rank == X.level:
        overlap += 0.8     # 超量怪兽阶级=主卡组怪兽等级（超量素材兼容）
    if C.level is not None and X.rank is not None and C.level == X.rank:
        overlap += 0.8     # 主卡组怪兽等级=超量怪兽阶级（反向素材兼容）
    if C.rank is not None and X.rank is not None and C.rank == X.rank:
        overlap += 0.6     # 同阶级超量怪兽（可叠放升阶）
    if C.is_tuner and not X.is_tuner:
        if C.level + X.level <= 12:
            overlap += 0.5  # 同调兼容
    
    trait_synergy += overlap / max(len(D) - 1, 1)
```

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
        if is_spirit and C的出场依赖场上条件:
            # Spirit 的回合结束回手意味着它在场上只停留1回合，出场成本高的Spirit价值很低
            contradiction_detected = True
            penalty_factor = 0.6
        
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

### 5.7 SYN 聚合公式

```
# 对 TI_score、TO_score、NS_score 做 min-max 归一化到 [0, 3]
# 方法：在整个 D 卡组的卡之间做排名
TI_norm = normalize_to_range(TI_score, all_TI_scores_in_D, 0, 3)
TO_norm = normalize_to_range(TO_score, all_TO_scores_in_D, 0, 3)
NS_norm = normalize_to_range(NS_score, all_NS_scores_in_D, 0, 3)

SYN = clamp(
    5
    + TI_norm + TO_norm - NS_norm
    + role_score × 0.3
    + trait_synergy × 2
    , 0, 10
)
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
        
        # === 代破效果（DESTROY_SUBSTITUTE）的 DB 贡献（新增）===
        if C 有 DESTROY_SUBSTITUTE 原子 and O_j的干扰是"破坏"类:
            remaining_uses = C的剩余代破次数（默认 = 当前素材数，新上场时 = 2）
            if remaining_uses >= 1:
                bypass_value = max(bypass_value, 1.0)  # 代破可挡1次破坏
        elif C 有 DESTROY_SUBSTITUTE 原子 and O_j的干扰不是"破坏"类:
            pass  # 代破不能防御非破坏性去除
        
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

DB = min(10, DB × 5)
```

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

OBB = min(10, OBB / max_possible_core_sum × 10)
```

### 6.3 自身脆弱性（Vulnerability, VUL）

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
    
    total_threat += threat_value

VUL = max(0, 10 - total_threat × 3)

# === 自身战力脆弱性修正（Stat-based Vulnerability, P0修复）===
# 低 ATK/DEF 的怪兽在实战中极易被战斗破坏，即使对手没有去除效果
# 此修正独立于对手去除密度，仅基于卡片自身数值评估"被战斗去除的风险"
if C.card_type == MONSTER:
    atk = C.atk if C.atk and C.atk != -1 else 0  # "?" ATK 按 0 处理
    defense = C.def if C.def and C.def != -1 else 0
    
    # 战斗存活评估：计算会被多少攻击力范围的怪兽战斗破坏
    # 现代游戏环境中，常见怪兽 ATK 范围为 1000~3000
    # 若 ATK < 1500 → 几乎必定被战斗破坏，极大脆弱
    # 若 ATK 1500~2000 → 中低脆弱，能被多数下级战斗破坏
    # 若 ATK 2000~2800 → 低脆弱，仅上级/终端能战斗破坏
    # 若 ATK ≥ 3000 → 极低脆弱，罕有怪兽能直接战斗破坏
    
    if atk < 1000:
        stat_vul_penalty = 3.0  # 极脆弱：ATK < 1000，几乎任何怪兽都能战斗破坏
    elif atk < 1500:
        stat_vul_penalty = 2.5  # 高脆弱：ATK 1000~1500，多数下级怪兽能战破
    elif atk < 2000:
        stat_vul_penalty = 1.5  # 中脆弱：ATK 1500~2000，常见下级基准线
    elif atk < 2500:
        stat_vul_penalty = 0.8  # 低脆弱：ATK 2000~2500，超过大多数下级
    elif atk < 3000:
        stat_vul_penalty = 0.3  # 很低脆弱：ATK 2500~3000，仅上级/终端可战破
    else:
        stat_vul_penalty = 0.0  # ATK ≥ 3000，战斗几乎无威胁
    
    # DEF 的额外脆弱性：低 DEF 怪兽在被转守后极易被战斗破坏
    if defense > 0 and defense < 1500:
        stat_vul_penalty += min(1.0, (1500 - defense) / 1500)  # 最多 +1.0
    
    # 检查是否有战斗保护
    has_battle_protection = False
    # 检查参数化保护的额外免疫中是否包含 BATTLE_DESTROY_IMMUNE
    # (简化为: 有 PROTECTION 原子 且 effect_type == ALL_EFFECTS → 对战斗也有保护)
    if C 有 DESTROY_SUBSTITUTE 原子 且 代破覆盖战斗破坏:
        has_battle_protection = True
        stat_vul_penalty *= 0.3  # 代破可挡1次战斗破坏
    
    if not has_battle_protection:
        VUL = max(0, VUL - stat_vul_penalty)  # 降低VUL得分（越脆弱得分越低）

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

### 6.4 MAT 聚合

```
MAT = clamp(
    0.35 × DB
    + 0.35 × OBB
    + 0.30 × VUL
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
    # === 通召权判定修正（P15修复）===
    # 灵摆怪兽可通过放置到灵摆区出场（不占通召权），故 requires_normal_summon = False
    # 若有 IGNITION_FROM_HAND / SS_SELF_FROM_HAND / PENDULUM_PLACEMENT 中任一 → False
    + lock_penalty_normalized  # 来自 4.3 的自肃惩罚，归一化到 0~3
    + (0.5 if C.is_one_time_use else 0)  # 一次性使用机会成本
    + trap_retention_cost  # 陷阱卡手卡留存成本（见下）
    + monster_hand_retention_cost  # 怪兽手卡留存成本（P17修复，见下）
    # === 额外卡组卡位成本（新增）===
    # 额外卡组上限 15 张，每个卡位竞争激烈。主卡组上限 40~60 张（1额外卡位≈2.5主卡位）
    + (0.5 if C.card_type == MONSTER and C.monster_type in {FUSION, SYNCHRO, XYZ, LINK} and C 作为额外卡组怪兽投入 else 0)

EFF = clamp(raw_benefit / max(raw_cost, 0.1) × 2, 0, 10)
```

分母 + 0.1 防除零。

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
| "这张卡不能特殊召唤" | 完全不能特召 | ACC 中特殊召唤相关 = 0 |
| "这张卡不能从卡组特殊召唤" | 仅不能从卡组特召 | 其他来源特召仍可 |
| "这张卡不用融合召唤不能特殊召唤" | 仅能融合召唤 | ISD = 融合难度 |
| "这张卡不用同调召唤不能特殊召唤" | 仅能同调召唤 | ISD = 同调难度 |
| "这张卡不用超量召唤不能特殊召唤" | 仅能超量召唤 | ISD = 超量难度 |
| "这张卡不用链接召唤不能特殊召唤" | 仅能链接召唤 | ISD = 链接难度 |
| "这张卡从额外卡组只能通过...特殊召唤" | 正规出场限制 | |
| "这张卡可以...从手卡特殊召唤" | 有自特召手段 | ISD 提升 |
| "这张卡召唤·反转召唤·特殊召唤成功时" | 不限召唤方式 | |
| "这张卡不用...不能特殊召唤。这个方法特殊召唤成功时" | 限定方式但效果绑定 | |

### 9.5 同调素材匹配的穷举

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
中文: (之际)(?!.*场合)(?!.*时) → timing_word = AT_THE_MOMENT_OF, timing_word_multiplier = 0.65
#   "之际"窗口比"时"更窄，在OCG规则中需在事件发生的同时发动
#   示例："对方只把怪兽1只特殊召唤之际" → AT_THE_MOMENT_OF + ON_SPECIAL_SUMMON_ATTEMPT
# "时" vs "场合" 判定
中文: 场合 → timing_word = IF
中文: (时)(?!.*场合) → timing_word = WHEN

### 触发条件（新增）
```
# === 原有补充 ===
中文: 被对方的效果破坏 → ON_DESTROYED_BY_OPPONENT_EFFECT
中文: 因对方从场上离开 → ON_LEFT_FIELD_BY_OPPONENT
中文: 被对方战斗破坏     → ON_DESTROYED_BY_OPPONENT_BATTLE
中文: (自己|对方)场上有.*的场合才能发动（且卡类型为魔法/陷阱） → ON_ACTIVATION_CONDITIONAL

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

# === 代破效果（DESTROY_SUBSTITUTE）提取（新增）===
# 优先于 COST_DETACH 匹配——若语境是"作为代替"而非"才能发动"的cost
中文: (可以|能)(作为代替|代替)(把|将)这张卡(\d+)个超量素材取除 → DESTROY_SUBSTITUTE_DETACH
中文: (可以|能)(把|将)这张卡(\d+)个超量素材取除(作为代替|代替)     → DESTROY_SUBSTITUTE_DETACH
中文: (可以|能)(作为代替|代替)(把|将)这张卡送去墓地    → DESTROY_SUBSTITUTE_SEND_SELF
中文: (可以|能)(作为代替|代替)(把|将)这张卡除外        → DESTROY_SUBSTITUTE_BANISH_SELF

# 代破效果特殊处理：spell_speed强制=0，trigger_condition不按ON_DESTROYED处理，
# frequency=RESOURCE_BOUNDED，ICP使用destroy_substitute_score路径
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
# 等级相同
中文: 等级相同|相同等级       → RELATION_SAME_LEVEL
# 等级合计
中文: 等级合计(\d+)          → RELATION_LEVEL_SUM_EQ（value=数字）
中文: 等级合计(\d+)以上      → RELATION_LEVEL_SUM_GE（value=数字）
中文: 等级合计(\d+)以下      → RELATION_LEVEL_SUM_LE（value=数字）
```

### 字段提取说明

字段归属一律从 `strings.conf` 的 `!setname` 映射表查询，不再使用任何启发式方法。详见 §2.2。

戏王卡片量化评分框架（完整可编程版）

## 〇、设计原则

1. **一切变量均可从效果文本机械提取**：不依赖主观判断，不依赖"环境常识"，不依赖 combo 先验知识。
2. **一切判定边界必须穷举**：任何概念的边界（如"离场"包含哪些具体情况）必须在本文档中以穷举方式列出。
3. **一切公式必须可计算**：变量名、运算规则、归一化方式必须明确，可直接转为程序代码。
4. **覆盖所有卡片类型**：主卡组怪兽、额外卡组怪兽（融合/同调/超量/链接）、魔法卡（通常/速攻/永续/装备/场地/仪式）、陷阱卡（通常/永续/反击）、灵摆怪兽（含灵摆效果文本）。
5. **不依赖 combo 先验知识**：Combo 必须通过因果图搜索自行发现（见第八节），而非预设"某卡组的典型展开路线"。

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

---

## 二、效果文本解析系统

### 2.1 多语言支持

本框架以**简体中文**为主要解析语言（因使用者在中文环境）。英文（TCG PSCT）和日文（OCG）作为备选。所有模式匹配规则同时提供三种语言的对应正则。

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
    pendulum_scale: int | None   # 灵摆刻度（仅灵摆卡有值）
    atk: int | None              # 攻击力（"?" 记为 -1）
    def: int | None              # 守备力（"?" 记为 -1）
    spell_type: Enum | None      # NORMAL / QUICKPLAY / CONTINUOUS / EQUIP / FIELD / RITUAL
    trap_type: Enum | None       # NORMAL / CONTINUOUS / COUNTER
    effect_text: str             # 完整效果文本（含多个编号效果）
    pendulum_effect: str | None  # 灵摆效果文本（仅灵摆卡）
    effects: List[Effect]        # 解析后的结构化效果列表
    archetypes: Set[str]         # 所属字段集合（仅从 strings.conf !setname 映射 + NAME_TREATED_AS_ARCHETYPE 规则声明获取）
    is_tuner: bool               # 是否调整怪兽
    is_gemini: bool              # 是否二重怪兽
    is_spirit: bool              # 是否灵魂怪兽
    is_flip: bool                # 是否反转怪兽
    is_toon: bool                # 是否卡通怪兽
    is_union: bool               # 是否同盟怪兽
    ritual_spell_required: str | None  # 所需仪式魔法卡名（如"世界不灭"），从"「XX」降临"模式提取
    treated_as_name: str | None   # 卡名替代目标（如"破灭之女神 露茵"），从"卡名当作「XX」使用"提取
    summon_origin_requirement: Enum | None  # PASSIVE/AUTO_APPLY效果的前置出场方式条件
        # RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED / LINK_SUMMONED /
        # SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY_SUMMONED
}
```

**archetypes 提取规则**：

字段归属**一律从 `strings.conf` 的 `!setname` 映射表查询**，不通过卡名推断、正则匹配等任何启发式方法猜测。

| 来源 | 方法 | 置信度 | 说明 |
|------|------|--------|------|
| setcode 映射 | 从 `datas.setcode` 取值，查 `strings.conf` 中 `!setname 0xXX` 行获取字段名 | 1.0 | 唯一权威来源。查不到即视为无字段 |
| 规则声明 | 从效果文本中提取"规则上也当作「XX」卡使用"（NAME_TREATED_AS_ARCHETYPE），追加到 archetypes 集合 | 1.0 | 非效果性规则覆盖，与 setcode 映射结果并列 |

> **禁止**：不再从卡名正则、效果文本推断、编号前缀、后缀模式等任何启发式方法提取字段。字段只从 setcode 查，查不到就没有。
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
    trigger_condition: Enum      # 触发条件类型（见 §2.4）
    compound_trigger: CompoundTrigger | None      # 复合触发（见 §2.4.1）
    trigger_constraint: TriggerConstraint | None  # 触发附加约束（见 §2.4.2）
    is_negation_immune: bool     # "不会被无效化"元属性（见 §3.2.1 H2）
    timing_word: Enum            # IF（"场合"）/ WHEN（"时"）/ AT_THE_MOMENT_OF（"之际"）
    targets_how: Enum            # OBJECT / NON_OBJECT / NOT_APPLICABLE
    frequency_restriction: Enum  # 频率限制（见 §2.5）
    is_one_time_use: bool        # 天然一次性（魔陷自动判定）
    self_lock: List[Lock]        # 自肃列表（见 §6.2.3）
    summon_origin_requirement: Enum | None  # PASSIVE/AUTO_APPLY 效果的前置出场方式条件
        # RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED /
        # LINK_SUMMONED / SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY
        # 若非 ANY → 该效果仅在卡以指定方式出场后适用，保护/增益价值 × sumon_origin_discount
    summon_material_condition: SummonMaterialCondition | None  
        # 召唤时的素材条件限制（如"只使用仪式怪兽作仪式召唤的这张卡"）
        # 此条件比 summon_origin_requirement 更苛刻——不仅要求"仪式召唤"，还要求
        # "全部素材都是仪式怪兽"。若存在 → 该 PASSIVE 效果的价值额外 ×0.6（极苛刻条件折扣）
    atoms: List[AtomEffect]      # 原子效果列表（见 §3.1）
    costs: List[CostAtom]        # 费用原子列表（见 §3.5）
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

2. **白名单**（以下触发条件 → 自动 spell_speed=2）：
   `ON_DESTROYED`, `ON_SENT_TO_GY`, `ON_BANISHED`, `ON_TARGETED`, `ON_LEAVE_FIELD`,
   `ON_DISCARD`, `ON_TRIBUTED`, `ON_USED_AS_MATERIAL`, `ON_RETURNED_TO_HAND`, `ON_RETURNED_TO_DECK`,
   `ON_DETACHED_AS_XYZ_MATERIAL`, `ON_ATTACHED_AS_XYZ_MATERIAL`,
   `ON_OTHER_CARD_ACTIVATE`, `ON_DRAW`, `ON_DAMAGE_STEP`, `ON_DAMAGE_STEP_START`, `ON_DAMAGE_STEP_CALC`, `ON_DAMAGE_STEP_AFTER`, `ON_DAMAGE_STEP_END`, `ON_BATTLE_DAMAGE`, `ON_ATTACK_DECLARED`,
   `ON_BATTLE_DESTROYED`, `ON_EFFECT_DESTROYED`, `ON_DESTROYED_BY_OPPONENT_EFFECT`, `ON_DESTROYED_BY_OPPONENT_BATTLE`,
   `ON_BATTLE_DESTROYED_OPPONENT_MONSTER`

   **⚠️ 代破效果（DESTROY_SUBSTITUTE）的 spell_speed 覆盖规则**：若效果文本匹配代破模式（含"作为代替"+"取除"/"送去墓地"等），即使其基础触发条件被白名单推演为 ON_DESTROYED → spell_speed=2，**也必须强制改写为 spell_speed=0**（不进入连锁）。代破是自动适用的永续类效果。此覆盖在 trigger_condition 判定之前完成。

3. **排除名单**（维持 spell_speed=1）：
   `ON_MAIN_PHASE`, `ON_BATTLE_PHASE`, `ON_END_PHASE`, `ON_STANDBY_PHASE`,
   `IGNITION`, `PASSIVE`, `ON_SUMMON`, `ON_PENDULUM_SUMMON`,
   `ON_SYNCHRO_SUMMON`, `ON_FUSION_SUMMON`, `ON_XYZ_SUMMON`, `ON_LINK_SUMMON`, `ON_RITUAL_SUMMON`,
   `CONDITIONAL_IGNITION_FROM_*`, `IGNITION_FROM_HAND`, `IGNITION_FROM_PENDULUM_ZONE`

3.1 **ON_BATTLE_DESTROYED_OPPONENT_MONSTER 特殊处理**：
   此触发条件表示"自己战斗破坏对方怪兽"——这是主动触发，仅在己方回合攻击时发生。
   默认 spell_speed=1（在自己回合主动攻击时触发）。
   若效果文本含"对方回合也能发动" → spell_speed=2（对方回合也可用于反击破坏）。
   不适用白名单自动推演（因为这不是被动等待事件，而是玩家主动操作的结果）。

4. **ON_SPECIAL_SUMMON / ON_SPECIAL_SUMMON_ATTEMPT**：
   - ON_SPECIAL_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合特召的卡 → spell_speed=2
   - ON_SPECIAL_SUMMON_ATTEMPT: **始终 spell_speed=2**（召唤之际的窗口仅在召唤行为进行中可用，且触发条件含"对方"→天然指定对方回合事件）

4.1 **ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON / ON_XYZ_SUMMON / ON_LINK_SUMMON / ON_RITUAL_SUMMON / ON_PENDULUM_SUMMON（P17修复）**：
   - ON_SYNCHRO_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合同调召唤的卡（如"紧急同调"）→ spell_speed=2
   - ON_FUSION_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合融合召唤的卡（如"超融合"）→ spell_speed=2
   - ON_XYZ_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合超量召唤的卡 → spell_speed=2
   - ON_LINK_SUMMON: 默认 spell_speed=1，若 D 中存在可在对方回合链接召唤的卡 → spell_speed=2
   - ON_RITUAL_SUMMON: 默认 spell_speed=1（仪式召唤始终在己方回合）
   - ON_PENDULUM_SUMMON: 默认 spell_speed=1（灵摆召唤仅在己方主要阶段）
   - 均在排除名单中（不适用白名单自动推演），因为这些都是主动操作的结果
   - **"对方"关键词检测规则**（P16修复）：若触发条件文本中含有"对方"（如"对方特殊召唤之际"、"对方怪兽召唤时"等），且该事件天然发生在对方回合（如召唤、攻击宣言、效果发动等对方主动操作），则**直接推演 spell_speed≥2**，无需检查白名单或 D 数据。判定方式：(1) 提取 condition_text 中是否含"对方"；(2) 判断该触发事件是否由对方主动行为引发；(3) 若是 → spell_speed = 2（或3，若文本含"才能发动"且卡为反击陷阱）

| 枚举值 | 中文文本模式 | 说明 |
|--------|-------------|------|
| ON_SUMMON | "召唤成功时/场合" | 含通常召唤、反转召唤、特殊召唤 |
| ON_NORMAL_SUMMON | "通常召唤成功时/场合" | 仅通常召唤（表格中未列全，完整匹配见附录A） |
| ON_SPECIAL_SUMMON | "特殊召唤成功时/场合" | |
| ON_PENDULUM_SUMMON | "灵摆召唤成功时/场合" | 灵摆召唤是特殊召唤的子集，但触发概率显著低于普通特召（需凑齐两个刻度+手中有对应等级怪兽）。在 §2.4 触发概率推演中，ON_PENDULUM_SUMMON 的触发概率 = ON_SPECIAL_SUMMON 概率 × 0.35（灵摆召唤的额外门槛）。不适用 spell_speed 白名单自动推演（灵摆召唤仅在己方主要阶段可执行，spell_speed=1） |
| ON_FLIP_SUMMON | "反转召唤成功时/场合" | |
| ON_SYNCHRO_SUMMON | "同调召唤成功时/场合" | **同调召唤作为触发条件**（P17修复）：同调召唤是特殊召唤的子集，但触发窗口比泛用特召窄。同调召唤仅在己方主要阶段可执行（除非有"对方回合同调召唤"类效果），需要场上存在调整怪兽+非调整怪兽（等级合计=目标等级），且不消耗通召权。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.40（同调召唤的额外门槛：需调整+非调整同时在场+等级匹配）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合同调召唤的卡（如"紧急同调"）→ spell_speed=2。详见 §3.3 时机窗口乘数表 |
| ON_FUSION_SUMMON | "融合召唤成功时/场合" | **融合召唤作为触发条件**（P17修复）：融合召唤需要融合魔法/效果+素材，触发概率 = ON_SPECIAL_SUMMON 概率 × 0.38（融合的额外门槛：需特定魔法/效果+素材在手/场上）。spell_speed=1（默认仅在己方回合触发） |
| ON_XYZ_SUMMON | "超量召唤成功时/场合" | **超量召唤作为触发条件**（P17修复）：超量召唤需要同等级怪兽2只以上在场，触发概率 = ON_SPECIAL_SUMMON 概率 × 0.45（超量门槛略低于同调/融合，因不需调整/魔法卡）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合超量召唤的卡（如"超量叠光延迟"类效果）→ spell_speed=2 |
| ON_LINK_SUMMON | "链接召唤成功时/场合" | **链接召唤作为触发条件**（P17修复）：链接召唤需要任意怪兽凑齐LINK值，门槛最低。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.55（链接召唤门槛最低：不需调整/魔法/同等级）。spell_speed=1（默认仅在己方回合触发），若 D 中存在可在对方回合链接召唤的卡（如"I:P伪装舞会莱娜"类效果）→ spell_speed=2 |
| ON_RITUAL_SUMMON | "仪式召唤成功时/场合" | **仪式召唤作为触发条件**（P17修复）：仪式召唤需要仪式魔法+素材。触发概率 = ON_SPECIAL_SUMMON 概率 × 0.30（仪式召唤额外门槛最高：需特定仪式魔法+凑齐素材等级）。spell_speed=1（默认仅在己方回合触发） |
| ON_SPECIAL_SUMMON_ATTEMPT | "对方只把怪兽1只特殊召唤之际" / "对方特殊召唤之际" / "怪兽特殊召唤之际" | **召唤之际（召唤无效窗口）**：比 ON_SPECIAL_SUMMON（召唤成功时）更窄的窗口，在召唤行为正在发生但尚未成功时发动。类似于反击陷阱的"发动之际"窗口。timing_window_multiplier = 0.10（极窄窗口，仅次于伤害计算时的 0.15）。默认 spell_speed=2（只能在召唤发生过程中响应，通常发生在对方回合）。详见 §3.3 时机窗口乘数表 |
| ON_SENT_TO_GY | "被送去墓地时/场合" | 从场上 |
| ON_DESTROYED | "被破坏时/场合" | 区分战斗破坏和效果破坏 |
| ON_BATTLE_DESTROYED | "被战斗破坏时/场合" | |
| ON_EFFECT_DESTROYED | "被效果破坏时/场合" | |
| ON_BATTLE_DESTROYED_OPPONENT_MONSTER | "这张卡战斗破坏对方怪兽时/场合" / "战斗破坏对方怪兽时" | **主动触发**：自己战斗破坏对方怪兽（非被动被战破）。玩家可选择攻击目标，故有主动性。spell_speed=1（默认在己方回合攻击时触发，若文本含"对方回合也能发动"则为2）。timing_window_multiplier=0.35（战斗破坏窗口）。可主动触发修正 ×1.5。区别于 ON_BATTLE_DESTROYED（被动被战斗破坏）和 ON_DAMAGE_STEP_AFTER（伤害计算后，窗口类似但触发条件完全不同）。正则：`这张卡战斗破坏(对方)?怪兽时/场合` / `(自己的)?怪兽战斗破坏对方怪兽时/场合` |
| ON_DESTROYED_BY_OPPONENT_EFFECT | "被对方的效果破坏时/场合" | 仅对方效果破坏 |
| ON_DESTROYED_BY_OPPONENT_BATTLE | "被对方战斗破坏时/场合" | 仅对方战斗破坏 |
| ON_LEFT_FIELD_BY_OPPONENT | "因对方从场上离开时/场合" | 因对方行为离场 |
| ON_BANISHED | "被除外时/场合" | |
| ON_RETURNED_TO_HAND | "回到手卡时/场合" | |
| ON_RETURNED_TO_DECK | "回到卡组时/场合" | |
| ON_TRIBUTED | "被解放时/场合" | |
| ON_USED_AS_MATERIAL | "作为素材送去墓地时/场合" | 同调/融合/Link 召唤用 |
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
| ON_TARGETED | "被选择为对象时/场合" | |
| ON_LP_CHANGE | "基本分变化时/场合" | |
| ON_CHAIN | "连锁X以上" | X 为数字 |
| PASSIVE | "只要这张卡在场上/墓地存在" / "只要这张卡在怪兽区域存在" | 永续类效果，不触发。若限定为"怪兽区域"（而非泛指"场上"），则效果在卡被移动到魔陷区（如被当作装备卡）后失效。框架默认 PASSIVE 效果域为"场上"，若文本明确写"怪兽区域"→ 在Effect对象中添加 `passive_zone: Enum = MONSTER_ZONE`（枚举: FIELD / MONSTER_ZONE / SPELL_TRAP_ZONE），在 timing 和 vulnerability 中分别评分。"场上"包含怪兽区+魔陷区+场地区；"怪兽区域"仅怪兽区。对大多数卡而言影响微小（仅在被移动到非怪兽区时产生差异），但在精确计分中需保留此区分。\n\n**PASSIVE 效果的前置出场方式条件**（summon_origin_requirement）：部分 PASSIVE 效果带有隐含前提——该怪兽必须通过特定方式出场才适用。如"仪式召唤的这张卡在怪兽区域存在"中"仪式召唤的"条件。框架在 Effect 对象中添加 `summon_origin_requirement` 字段（取值: RITUAL_SUMMONED / FUSION_SUMMONED / SYNCHRO_SUMMONED / XYZ_SUMMONED / LINK_SUMMONED / SPECIAL_SUMMONED_FROM_EXTRA / NORMAL_SUMMONED / ANY），默认 ANY 表示无视出场方式。若为非 ANY 值 → 该 PASSIVE 效果的保护/增益价值 ×0.7（出场方式条件折扣），且在 ISD 中该条件增加了实际上场难度。详见 §3.2.1 H3 |
| IGNITION | 无触发条件，主要阶段主动发动 | 起动效果 |
| ON_ANY | 无条件，随时可发动（如手坑的"丢弃发动"） | |
| ON_ACTIVATION_CONDITIONAL | "自己/对方场上有[条件]的场合才能发动" | 魔法/陷阱卡带场上条件才能发动（非怪兽自身存在区域的条件） |
| CONDITIONAL_IGNITION_FROM_HAND | "这张卡在手卡存在，[条件]的场合才能发动" | 需要满足场上条件的手卡起动效果 |
| CONDITIONAL_IGNITION_FROM_GY | "这张卡在墓地存在，[条件]的场合才能发动" | 需要满足场上条件的墓地起动效果 |
| CONDITIONAL_IGNITION_FROM_HAND_GY | "这张卡在手卡·墓地存在，[条件]的场合才能发动" | 需要满足场上条件的手卡/墓地双位置起动效果 |
| CONDITIONAL_IGNITION_FROM_BANISH | "这张卡在除外状态，[条件]的场合才能发动" | 需要满足场上条件的除外区起动效果 |
| CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE | "这张卡在灵摆区存在，[条件]的场合才能发动" | 从灵摆区发动的条件式起动效果（如灵摆区的自跳、检索、破坏等）。区别于 CONDITIONAL_IGNITION_FROM_HAND：灵摆区是场上区域（魔陷区），卡已在场上可见。触发概率：需先有刻度配合将此卡放置到灵摆区 → ISD_PATH = PENDULUM_PLACEMENT，在 §4.3 中为其分配独立的条件扣分规则 |
| IGNITION_FROM_HAND | 效果文本含"从手卡特殊召唤"，且 cost/condition 中无"把自己解放/把自己场上...送去墓地"，且无"时/场合"触发词 | 手发起动效果：不依赖场上存在，从手卡可直接发动自身特召（非手坑，spell_speed=1）。区别于手坑类（ON_ANY + spell_speed≥2）和 CONDITIONAL_IGNITION_FROM_HAND（文本含"这张卡在手卡存在"） |
| IGNITION_FROM_PENDULUM_ZONE | 灵摆效果文本中含"这张卡特殊召唤"（自身从灵摆区特召），且无"时/场合"触发词和场上条件 | 从灵摆区发动的起动效果：该卡已在灵摆区（作为刻度卡），主动发动效果将自身从灵摆区特殊召唤到怪兽区。spell_speed=1。在 ISD 中不占用通召权。区别于 CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE（需额外场上条件） |
| PENDULUM_PLACEMENT | 灵摆怪兽可从手卡直接放置到灵摆区（不占通召权，不进入连锁） | **灵摆区放置**：灵摆怪兽的第二出场路径。ISD 计算中作为独立路径处理（9.5 → 类似魔法卡直接发动）。spell_speed = 0（不进入连锁）。不是效果触发的，而是规则动作。在 §4.1.1 ISD 中：灵摆怪兽 ISD = max(通常召唤 ISD, PENDULUM_PLACEMENT ISD=9.5) |
| ON_DETACHED_AS_XYZ_MATERIAL | "作为超量素材被取除的场合" / "超量素材的这张卡为让超量怪兽的效果发动而被取除的场合" | 超量素材取除触发（可发生在任意玩家的回合） |
| ON_ATTACHED_AS_XYZ_MATERIAL | "成为超量素材的场合" | 被叠放为素材时触发 |
| AUTO_APPLY_ON_SUMMON | "召唤时适用" / "特殊召唤时适用" / "召唤的回合适用" / "特殊召唤的回合适用" | 召唤瞬间自动生效、无需发动的半永久/临时效果。区别于 ON_SUMMON（需要发动），AUTO_APPLY 是"适用"而非"发动"。spell_speed 不适用（不进入连锁），但有时限（如"这个回合"）。详见 §3.2.1 H1 对自动适用保护效果的专用建模 |
| AUTO_APPLY_FLAG_THEN_TRIGGER | "被送去墓地的回合的结束阶段才能发动" / "被[事件X]的回合的[阶段Y]才能发动" | **复合/延迟触发**：一级事件（送墓）标记卡片状态，在当回合特定阶段延迟触发二级效果。需要两个条件同时满足：（1）一级事件已发生；（2）特定阶段已到达。实现为 CompoundTrigger（见下文） |
| PENDULUM_SCALE_PASSIVE | 灵摆效果文本中无"发动"关键词、无触发条件、且在灵摆区持续适用的效果（如"自己不是X属性怪兽不能灵摆召唤"） | **灵摆区持续规则效果**：只要该卡在灵摆区存在就持续适用的规则/自肃效果，不进入连锁、无需发动声明。区别于 PASSIVE（怪兽区），此效果的作用域是灵摆区。spell_speed = 0（不适用spell_speed体系），timing_word = N/A。在 §3.2.1 H1.1 中，此类型的自肃效果使用 penduum_scale_lock 模型单独计分 |
| USE_RESTRICTION | "把这张卡作为同调素材的场合，不是[约束]的同调召唤不能使用" / "这张卡不能作为[同调/链接/超量/融合]素材" | **使用方式限制**：怪兽自身的素材使用约束，限制该卡能/不能参与哪种召唤、被用于什么用途。非触发条件、非自肃（不限制玩家整回合行为），而是该卡自身的使用规则。spell_speed = N/A（不进入连锁）。在 §4.3 自肃体系中使用专门的 use_restriction_penalty 建模 |
| SUMMON_RULE | "这张卡用[方式]才能从额外卡组特殊召唤" / "这张卡不能通常召唤。必须用[方式]才能特殊召唤" | **召唤规则/正规出场手续**：不是效果，而是卡片自身的出场规则约束。不进入连锁、不需要发动声明。在 ICP 计分中**完全跳过**（不参与原子效果计分），仅在 ISD（§4.1.2）中作为素材约束和替代出场路径禁用依据。spell_speed = 0（不进入连锁），不适用于任何原子效果提取。判定方法：文本含"才能从额外卡组特殊召唤"或"不能通常召唤。必须用"等规则约束模式，且不含"发动""触发"关键词 → SUMMON_RULE |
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

**CompoundTrigger 的触发概率** = primary 的触发概率 × secondary 的窗口存活概率：
- primary 触发概率沿用 §3.2.1 I 中的触发概率乘数表
- secondary 阶段到达存活概率（默认值）：
  - ON_END_PHASE: 0.70（结束阶段通常能到达，但可能被 OTK 跳过）
  - ON_STANDBY_PHASE: 0.85（准备阶段几乎总能到达）
  - ON_BATTLE_PHASE: 0.90（战斗阶段很少被跳过）
  - ON_MAIN_PHASE: 0.95
- 复合触发概率 = min(primary_prob, secondary_survival_prob)（取瓶颈）

**CompoundTrigger 的 spell_speed 推演**：
- 若 primary_trigger 在触发条件白名单中（见 §2.4 规则2）→ spell_speed = 2
- 若 primary_trigger 在排除名单中 → spell_speed = 1
- 对 ON_SENT_TO_GY（白名单）→ spell_speed = 2 → 复合延迟触发效果可在对方回合触发（若primary满足）
- 对 ON_SPECIAL_SUMMON（需结合上下文）→ 默认 spell_speed = 1，但若 D 中存在可在对方回合特召的卡 → spell_speed = 2

**时机窗口乘数**：CompoundTrigger 的 timing_window_multiplier（§3.3）取 primary 和 secondary 中更窄的窗口值，再额外 ×0.85（复合约束惩罚）。

**判定优先级**（从高到低，匹配后立即返回）：
0. RITUAL_CONDITION（仪式召唤条件「XX」降临）→ 预处理剥离，不生成Effect
1. AUTO_APPLY_FLAG_THEN_TRIGGER（复合延迟触发）
2. SUMMON_RULE（召唤规则）
3. AUTO_APPLY_ON_SUMMON（自动适用效果）
4. PENDULUM_SCALE_PASSIVE（灵摆区持续效果）
5. USE_RESTRICTION（使用方式限制）
6. NAME_TREATED_AS_ARCHETYPE（规则上也当作「XX」卡使用）
7. NAME_TREATED_AS_SPECIFIC_CARD（卡名当作「XX」使用）
8. CONDITIONAL_IGNITION_FROM_*（条件式起动效果）
9. IGNITION_FROM_HAND / IGNITION_FROM_PENDULUM_ZONE（手发/灵摆区起动）
10. ON_ACTIVATION_CONDITIONAL（魔陷带条件发动）
11. ON_* 标准触发条件枚举匹配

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

文本含"才能从额外卡组特殊召唤"或"不能通常召唤。必须用[方式]才能特殊召唤"。spell_speed=0，不进入连锁，atoms 强制为空。仅在 ISD（§4.1.2）中作为"禁止替代出场路径"约束使用。

#### 2.4.1.3 AUTO_APPLY_ON_SUMMON（自动适用效果）

文本含"召唤时适用"/"特殊召唤时适用"。不需要"发动"声明，自动生效。spell_speed=0，timing_word_multiplier=1.0。保护/增益效果使用 parameterized 抗性模型（含 source_filter、duration 等维度），详见 §3.2.1 H1。

#### 2.4.1.4 PENDULUM_SCALE_PASSIVE（灵摆区持续规则效果）

条件：card_type==MONSTER 且 monster_type==PENDULUM 且效果位于 pendulum_effect，无"发动"关键词。spell_speed=0。自肃效果使用 penduum_scale_lock 模型（§4.3），范围仅限灵摆召唤。含 is_negation_immune 时在 §3.2.1 H2 中加分。

#### 2.4.1.5 USE_RESTRICTION（使用方式限制）

文本含"把这张卡作为[同调/融合/链接/超量]素材的场合...不能使用"或"这张卡不能作为[XX]素材"。spell_speed=N/A。在 §4.3 中以 use_restriction_penalty 处理。区别于自肃：只限制该卡自身的素材路径，不限制玩家全局行为。

#### 2.4.1.6 CONDITIONAL_IGNITION 系列（条件式起动效果）

文本含"这张卡在（手卡/墓地/除外/灵摆区）存在"+"才能发动"。自身不处于常规可发动区域但仍可通过自身效果跳出来。在 §4.3 COND 中对场上条件单独扣分。

#### 2.4.1.7 IGNITION_FROM_HAND / IGNITION_FROM_PENDULUM_ZONE（手发/灵摆区起动）

IGNITION_FROM_HAND：文本含"从手卡特殊召唤"且无"时/场合"触发词和解放/送墓费用。ISD 基值 = 10.0（不占通召权）。

**IGNITION_FROM_HAND 判定鲁棒性增强（P17修复）**：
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

### 2.4.2 触发条件的附加约束（TriggerConstraint）

部分触发效果在基础触发条件之上还带有附加过滤条件（如"和特殊召唤的怪兽进行战斗时"= 战斗触发 + 对手怪兽是特殊召唤的）。使用 TriggerConstraint 结构建模：

```
TriggerConstraint {
    constraint_type: Enum       # 约束类型
    scope: ScopeCondition       # 约束的筛选条件（如 SUMMON_TYPE:"SPECIAL_SUMMONED"）
    relation: Enum              # 约束与触发条件的关系：AND（同时满足）/ IF（条件满足时才检查触发）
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
| SUMMON_TYPE_FILTER | "同调召唤成功时" / "融合召唤成功时" / "超量召唤成功时" / "链接召唤成功时" / "仪式召唤成功时" | **召唤方式过滤约束**（P17修复）：基础的 ON_SPECIAL_SUMMON 触发被进一步限制为仅特定召唤方式才能触发。此约束将触发窗口从"任意特殊召唤"收窄到"仅指定召唤方式的特殊召唤"，显著降低触发概率。value 取值: SYNCHRO / FUSION / XYZ / LINK / RITUAL / PENDULUM。timing_window_multiplier 额外 × 触发概率比率（见对应 ON_* 枚举的触发概率说明）。若卡片的 trigger_condition 可直接匹配 ON_SYNCHRO_SUMMON 等精确枚举，则不需要此约束；此约束用于回退情况（trigger_condition 匹配为 ON_SPECIAL_SUMMON，但文本实际是"同调召唤成功时"），此时回退的 timing_window 修正为 ON_SPECIAL_SUMMON × 对应召唤方式的比率 |
| SELF_LP_LOWER | "自己基本分比对方少的场合" | 需LP条件满足才触发 |
| FIELD_CONDITION | "自己场上有[X]只以上[Y]族怪兽的场合" | 场上条件约束 |
| NOT_SELF_ACTIVATED | "自己不是因自身效果特殊召唤的场合" | 排除自身触发 |
| AFTER_CHAIN_LINK | "连锁X以上" | 需要在指定连锁位置 |
| OPPONENT_TURN | "对方回合" | 仅在对方回合可发动（如陷阱卡或手坑的回合限制）|
| OWN_TURN | "自己回合" / "自己主要阶段" | 仅在自己回合可发动 |
| BATTLE_OPPONENT_ATK_RANGE | "和攻击力X以上的怪兽进行战斗" | 战斗触发 + 对手攻击怪兽的ATK在指定范围内。提取 min_atk（如"攻击力2200以上"→ min=2200）和 max_atk（如"攻击力X以下"→ max=X，无上限则为None）。此约束直接影响：（1）timing_window_multiplier 额外 ×0.85；（2）在 TI 匹配时作为 AND 条件检查，D 中若对方无 ATK≥X 的怪兽则该效果的 MAT/DB=0；（3）在 MAT DB 计算中，若对手卡组 ATK 中位数 < min_atk，则该效果触发概率急剧下降 |

**BATTLE_OPPONENT_ATK_RANGE 对 timing_window 的双重惩罚**：
- 基础 timing_window（如 ON_ATTACK_DECLARED）= 0.5
- 自身必须是参战怪兽（非"任意攻击宣言"）→ 附加 0.9 折扣（仅战斗相关触发中，若 effect 自身为参战怪兽）
- trigger_constraint 惩罚 → ×0.85
- 即：0.5 × 0.9 × 0.85 × 主动触发加成1.5 = **0.574**（而非之前的 0.75）

**TriggerConstraint 对 ICP 的影响**：
- 有 trigger_constraint 的效果，其 timing_window_multiplier 额外 × 0.85（附加约束使触发时机更窄）
- 若约束为 OPPONENT_TURN 或 OWN_TURN → 不适用上述 0.85 惩罚，而是直接应用对应的回合约束乘数（见 §3.3 时机窗口乘数表），并与基础 timing_window 乘数相乘
  - 如 ON_DAMAGE_STEP(0.2) + OPPONENT_TURN → adjusted = 0.2 × 0.7 = 0.14
  - 如 ON_ATTACK_DECLARED(0.5) + OWN_TURN → adjusted = 0.5 × 0.8 = 0.40
- 若约束表达了过滤条件（如 OPPONENT_MONSTER_IS_SPECIAL_SUMMONED），该过滤在 §5.2 TI 匹配时也作为 AND 条件检查，降低误匹配概率
- 若 trigger_condition 本身未被细分（如 ON_DAMAGE_STEP），trigger_constraint 的存在能让评分更准确地反映触发频率

**提取规则**：
1. 在解析 Effect 的 trigger_condition 后，检查 condition_text 中是否有附加过滤
2. 匹配常见模式："[触发条件]时/场合，[附加条件]"
3. 若条件子句中出现"对方"+"特殊召唤"+"怪兽"+无"时/场合" → OPPONENT_MONSTER_IS_SPECIAL_SUMMONED
4. 若条件子句中出现"自己基本分比对方"+"少/多" → SELF_LP_LOWER
5. 若触发条件文本以"对方回合"开头（如"对方回合的战斗伤害计算时才能发动"）→ OPPONENT_TURN，提取后从 condition_text 中移除该前缀再匹配 trigger_condition
6. 若条件子句中出现"自己回合" / "自己主要阶段"（非"在主要阶段才能发动"这种已归入 trigger_condition 的）→ OWN_TURN
8. 若条件子句中出现"攻击力"+"以上"+"怪兽"+"战斗"且 trigger_condition 为 ON_ATTACK_DECLARED 或 ON_DAMAGE_STEP_* → BATTLE_OPPONENT_ATK_RANGE。提取 min_atk = 紧跟"攻击力"后的数字（如"2200以上"→ 2200），max_atk = 若含"以下"则提取否则 None
9. 提取的 constraint 存入 Effect.trigger_constraint

### 2.5 频率限制类型枚举

| 枚举值 | 中文文本模式 | 说明 |
|--------|-------------|------|
| NO_RESTRICTION | 无限制文本 | 可无限次使用（受其他约束） |
| ONE_TIME_USE | 天然一次性（魔法/陷阱卡发动后送墓） | 仅一次性使用，不可循环 |
| HARD_OPT_CARDNAME | "这个卡名的效果1回合只能使用1次" | 全卡 Hard OPT |
| HARD_OPT_PER_EFFECT | "这个卡名的①②效果1回合各能使用1次" | 每个编号效果独立 Hard OPT |
| HARD_OPT_DUEL | "决斗中只能使用1次" | 一场决斗一次 |
| SOFT_OPT | "1回合1次"（不含"这个卡名"） | 每张同名 copy 均可使用 1 次 |
| SOFT_OPT_PER_EFFECT | "1回合1次，[效果描述]" | 每个此效果每 copy 各 1 次 |
| CHOOSE_ONE_PER_TURN | "1回合1次，从以下效果选择1个发动" | 多选一 |
| OR_OUTPUT_ONE_PER_TURN | "加入手卡或特殊召唤" / "A或B" / "A，或B" | 产出侧二选一（非标准"从以下效果选择"格式）。同一Effect内的多个产出是OR关系，玩家只能选择其一。详见§3.5 ICP聚合中的OR产出处理 |
| TWICE_PER_TURN | "1回合最多2次" | |
| OPT_OPPONENT_TURN | "对方回合1次" | |
| **RESOURCE_BOUNDED** | 无频率文本，但效果受隐式资源约束（如代破消耗素材、取除指示物）。可用次数 = floor(可用资源量/每次消耗量)。默认 max_uses = 2（超量怪兽代破的典型值）。频率乘数 = 1.0 + 0.3×(max_uses - 1) | 资源约束下的有限复用。代破效果自动标记为此类型 |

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
    "HARD_OPT_CARDNAME_VARIANT2": r"这个卡名的效果1回合只能有1次使用其中任意1个",          # 全卡选发HARD OPT
    "HARD_OPT_DUEL": r"(决斗中|在决斗中)只能使用1次",
    "SOFT_OPT_PER_EFFECT_VARIANT": r"这个效果1回合只能使用1次",
    "SOFT_OPT_PER_EFFECT_VARIANT_N": r"这个效果1回合只能使用(\d+)次",
    "SOFT_OPT_VARIANT": r"1回合只能使用1次",
    "SOFT_OPT": r"(?<!"这个卡名的效果")(?<!"这个卡名的)(?<!"这个效果的)(?<!"这个效果)1回合1次",
    "CHOOSE_ONE_PER_TURN": r"1回合1次.*从以下效果选择\d个发动",
    "OR_OUTPUT_ONE_PER_TURN": r"(加入手卡或特殊召唤|[^从以].*?或.*?(特殊召唤|加入手卡|送去墓地|除外|回到))",  # 产出侧二选一：A或B模式（非经典CHOOSE_ONE格式），需二次确认不是scopes的"A或者B"
    "TWICE_PER_TURN": r"1回合最多2次",
    "OPT_OPPONENT_TURN": r"对方回合1次",
    # RESOURCE_BOUNDED 不由正则提取——由代破效果识别后自动设定
}
```

### 2.6 效果文本分段

将 effect_text 按以下规则拆分为多个 Effect：

1. **有编号的效果**：匹配 `①|②|③|④|⑤|⑥|⑦|⑧|⑨|⑩` 以及 `1.|2.|3.` 等编号。每个编号段 = 一个 Effect。
2. **无编号效果**：若无任何编号标记，整段文本为单个 Effect（id = -1）。
   **"不能通常召唤"前导声明的智能分段（P17修复）**：当无编号文本以"这张卡不能通常召唤。"开头时，此句是限制性声明（非效果），应剥离为独立的 SUMMON_RULE 或特殊标记。此句后的效果文本（如"自己对同调怪兽的同调召唤成功时..."）作为独立 Effect 解析。剥离正则：`^这张卡不能通常召唤。` → 提取为 cannot_normal_summon 标记，从 effect_text 中移除该前缀后再进行效果解析。此剥离防止限制性声明被误当作 cost_text / condition_text 的一部分。
3. **灵摆怪兽**：灵摆效果文本（pendulum_effect）独立解析。怪兽效果文本独立解析。两部分 Effect 列表合并，但 source 标记不同（PENDULUM_ZONE vs MONSTER_ZONE）。

4. **非效果性规则声明的预处理**：在效果分段之前，先剥离以下非效果性文本：
   - `NAME_TREATED_AS_ARCHETYPE`
   - `SUMMON_RULE`
   - `USE_RESTRICTION`
   - **`超量素材行`**：匹配 `(\d+)星怪兽×(\d+)`（如"2星怪兽×2"）。提取为 MaterialRequirement，存于 Card 对象中供 ISD 计算（§4.1.2），**不在 ICP 中生成 Effect**。此剥离优先于效果编号匹配。剥离逻辑：匹配 `^((\d+)星怪兽×?(\d+)(以上)?)\r?\n` → rank=第2捕获组，min_monsters=第3捕获组，requires_same_level=True

5. **效果内部分段（"那之后，可以"混合必发/选发语义提取）**：
   - 若效果文本包含"那之后，可以" → 该 Effect 被拆分为两个逻辑段
   - 前段（"那之后"之前）：若不含"可以" → is_mandatory = True（必发）
   - 后段（"那之后，可以"之后）：is_mandatory = False（选发）
   - 两段各自的 atom 生成时，分别赋予对应的 is_mandatory 值
   - 此规则也适用于"那之后，...可以..."等变体（"可以"在后半段的任意位置）
   - 示例："那次战斗发生的对自己的战斗伤害变成0。那之后，可以把自己墓地存在的1只守备力1500以下的战士族调整加入手卡。"
     → 前段 atoms（LP_DAMAGE_NEGATE）→ is_mandatory = True
     → 后段 atoms（RECOVER）→ is_mandatory = False

**is_mandatory 对 ICP 的影响**：
- is_mandatory = True → 效果必然发动，触发概率 = 1.0，不受 timing_word 惩罚
- is_mandatory = False → 效果可选发动，触发概率 = 0.9（默认玩家会在有利时发动），受 timing_word 惩罚（WHEN × 0.85）
- 在 TI 匹配（§5.2）中，is_mandatory = True 的原子触发概率 = 1.0；False 的原子 = 0.8

---

## 三、D₁：单卡强度（Individual Card Power, ICP）

**假设**：该卡的效果必定成功结算（不被无效、不被去除、条件满足）。

### 3.1 原子效果提取

每个 Effect 的 effect_text 和 cost_text 被拆解为若干原子效果（AtomEffect）。

```
ScopeCondition {
    type: Enum                  # ARCHETYPE / RACE / ATTRIBUTE / LEVEL / ATK_RANGE / DEF_RANGE / CARD_TYPE / MONSTER_CARD_TYPE / SUMMON_TYPE / BATTLE_POSITION / CONTROL / ANY_MONSTER / ANY_CARD / EXACT_NAME / ABILITY / ...
    value: str                  # 具体值（如"雷族"、"光"、"4"、"SPELL"、"FUSION"、"SPECIAL_SUMMONED"、"FACEUP_ATTACK"、"OWN"、"TUNER"）
    operator: Enum              # EQ / NEQ / GT / LT / GTE / LTE（默认 EQ）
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
}
```

**source_locations 复合来源取值规则**：
- 若效果明确从单一位置（如"从手卡"）→ `source_locations = {HAND}`
- 若效果包含多个候选位置（如"在手卡·墓地存在"）→ `source_locations = {HAND, GY}`
- 多来源的价值按**概率加权和**计算（替代旧版 max 取法，因为多个位置的可用性互相补充而非简单取最优）：
  `source_location_multiplier = Σ( P(source_i) × value(source_i) )`
  其中 P(source_i) 默认为 1/n（等权），有 D 数据时动态估算（如 P(GY)=D中能从墓地触发该卡的卡密度）
- 在计分时，此加权和已在 §3.4 的 source_location_multiplier 计算中统一应用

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
| SEARCH_ANY_CARD | "把1张卡加入手卡" | 1.6 | 任意卡（含魔陷） |
| SEARCH_MULTI | "把最多N张...加入手卡" | 乘数 × min(N, 2) | 多张检索 |

SEARCH 基准价值 = 同数量 DRAW_PURE × 1.5（确定性溢价）。

检索数量提取：同"抽卡次数"规则，匹配 "1张/N张/最多N张"。

**C. MILL（堆墓）**

判定边界：从**卡组**或**手卡**将卡**送去墓地**，不含"破坏"语义。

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
| SS_SELF_FROM_PENDULUM_ZONE | 1.1 | 自身从灵摆区特召到怪兽区。价值介于 SS_SELF_FROM_HAND(0.8) 和 SS_SELF_FROM_GY(1.5) 之间：前提是此卡已被放置到灵摆区（消耗一次灵摆放置机会），但召唤出的怪兽本身不消耗通召权 |
| SS_TOKEN | 1.3 | 生成衍生物 |

**"无视召唤条件"修饰器**：
若效果文本含"无视召唤条件"（如"从卡组把1只「XX」无视召唤条件特殊召唤"），该 SPECIAL_SUMMON 原子的 value 额外 × 1.5（绕过常规出场手续的价值加成）。
该修饰器对应的 rider 枚举值为 `RIDER_IGNORE_SUMMON_COND`，在 ICP 聚合时作为额外乘数应用，而非负向扣分。
常见场合：从卡组/墓地直接拖出需要仪式召唤、融合召唤、同调召唤等正规手续的怪兽。
提取正则：`无视召唤条件`。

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

**F. 去除（REMOVAL）**

判定：将对方场上的卡从场上移除。

子类型及基准价值：

| 子类型 | 价值（每张） | 说明 |
|--------|------------|------|
| DESTROY | 2.0 | 破坏（触发遗言，可被代破） |
| BANISH | 2.5 | 表侧除外（绕过破坏抗性，不触发破弃遗言，可被除外回收触及） |
| BANISH_FACEDOWN | 3.2 | 里侧表示除外（无法被绝大多数回收卡触及，实质永久移除） |
| BOUNCE | 1.5 | 弹回手卡（不消灭，对方可再出） |
| SPIN | 1.8 | 弹回卡组（比回手更狠，需再检索） |
| SPIN_TO_BOTTOM | 1.9 | 弹回卡组最下方（比随机弹回可控性略高） |
| SEND_TO_GY | 2.0 | 送墓（非破坏，不触发"被破坏时"遗言） |
| TRIBUTE | 2.5 | 解放（不受效果影响也挡不住） |
| TAKE_CONTROL_FROM_OPPONENT | 2.5 | 从对方夺取怪兽控制权（去除+自己得一只） |
| GIVE_CONTROL_TO_OPPONENT | -0.5 | 将自己场上怪兽控制权转移给对方（战术性负面/交换效果，可配合回收卡转正） |
| EQUIP_OPPONENT | 1.5 | 当装备卡吸收（软去除） |
| SET_IN_SLOT | 1.2 | 里侧表示放置（不是真正去除） |

**GIVE_CONTROL_TO_OPPONENT 提取规则**：
- 中文模式：`控制权移给对方` / `控制权交给对方` / `得到...的控制权`（主语为自己怪兽转移给对方时）→ GIVE_CONTROL_TO_OPPONENT
- 区分方法：检查主语——若"自己场上"的怪兽控制权"移给对方" → GIVE_CONTROL；若"对方场上"怪兽"得到控制权" → TAKE_CONTROL_FROM_OPPONENT
- 战术价值：配合"洗脑解除"等回收卡、将负面怪兽（如熔岩魔神）送对方、触发离场/转移效果。默认价值 -0.5（纯"送出"无回报时为负），但在特定卡组中可转为正收益

**BANISH_FACEDOWN 提取规则**：
文本含"里侧表示除外" → BANISH_FACEDOWN
文本含"除外"但不含"里侧表示" → BANISH（表侧除外，默认）

**SPIN_TO_BOTTOM 提取规则**：
文本含"回到卡组最下面" / "返回卡组最下方" → SPIN_TO_BOTTOM

若去除为**非取对象**（文本中无"以...为对象"），× 1.3。

若去除为**不取对象**但非"选"（如"对方场上的怪兽全部破坏"），× 1.5（整场去除加成）。

"取对象"判断：
- 含 "以...为对象" / "选择...为对象" / "target" → 取对象
- 含 "选" 但不含 "为对象" → 需看 OCG 裁定。简化处理：若"选"出现在效果文本（非费用文本）中且后续是单张/单只 → 取对象。若"选"之后是"全部"→ 不取对象。若"选X张"且无"为对象" → 默认为取对象（保守估计）。
- **战斗对象指代（特殊规则）**：若效果在战斗相关触发（ON_DAMAGE_STEP / ON_BATTLE_DAMAGE / ON_ATTACK_DECLARED）中，文本含"那只怪兽"→ 这是指代已确定的战斗对象，**不取对象**。战斗已经确定了攻击对象和攻击目标，战斗破坏效果不以"选择对象"的方式运作（OCG规则：战斗破坏效果不取对象）。此规则防止误将战斗破坏判定为取对象。

**G. 无效（NEGATION）**

子类型：

| 子类型 | 价值 | 说明 |
|--------|------|------|
| NEGATE_ACTIVATION | 3.0 | 无效发动（卡被无效后送墓，不计算为场上发动） |
| NEGATE_ACTIVATION_AND_DESTROY | 3.5 | 无效并破坏 |
| NEGATE_SUMMON | 3.5 | 无效特殊召唤（如"那次特殊召唤无效，那只怪兽破坏"）。**区别于 NEGATE_ACTIVATION（无效卡的发动）**：召唤本身不是"发动"行为，而是召唤行为。NEGATE_SUMMON 反制的是"召唤"这一动作，而非"卡的发动"。在 OCG 规则中两者窗口不同（召唤之际 vs 卡发动之际），但战术价值相近。提取：文本含"那次特殊召唤无效"+"破坏"→ NEGATE_SUMMON。NEGATE_SUMMON 的基础价值与 NEGATE_ACTIVATION_AND_DESTROY 相同（3.5），因为无效+破坏的组合价值等价。若仅含"无效"不含"破坏"→ 价值降至 2.5（相当于 NEGATE_EFFECT 等级） |
| NEGATE_EFFECT | 2.5 | 仅无效效果（卡仍留在场上） |
| NEGATE_EFFECT_PERMANENTLY | 3.0 | 永久无效 |
| NEGATE_ALL_ON_FIELD | 4.0 | 全场无效 |

提取：
```regex
无效(?!.*已经).{0,20}(发动|效果)
```

区分 NEGATE_ACTIVATION 与 NEGATE_EFFECT：
- 含 "发动无效" → NEGATE_ACTIVATION
- 含 "效果无效" 且不含 "发动无效" → NEGATE_EFFECT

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

**链式参照（CHAIN_REFERENCE）scope 处理**：
- 当效果文本中出现"那张卡"、"那些卡"、"那张魔法卡"等指代触发源的代词时，这些词不是常规范围描述
- 在 scope 提取中，链式参照被识别为特殊 ScopeCondition：`ScopeCondition(type=CHAIN_REFERENCE, value="TRIGGERING_CARD")`
- quality_multiplier 对 CHAIN_REFERENCE = 1.0（作用对象是确定的触发源卡，无范围不确定性）
- 在 TI 匹配中，CHAIN_REFERENCE 作用对象不触发"任意卡被破坏"类效果（因为破坏对象是正在发动的卡，而非场上任意选择的卡）
- 提取正则：`那张(魔法卡|陷阱卡|怪兽|卡)` / `那些卡` / `那个效果`

**隐式无效在 MAT 中的影响**：
- DB：若无其他 bypass，此卡的隐式无效可用于贯穿对手的发动 → bypass_value = 1.5（等效无效发动）
- OBB：若对手核心卡的发动可被此卡响应 → OBB 计算中计入 NEGATE_ACTIVATION 价值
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
        # ALL_EFFECTS / ACTIVATED_EFFECTS / CONTINUOUS_EFFECTS / MONSTER_ACTIVATED_EFFECTS
    scope: Enum               # 保护覆盖对象
        # SELF_ONLY（仅自身）/ SELF_AND_OWN_MONSTERS（自身+自己场上）/ FIELD_ALL（全己方场上）
    duration: Enum            # 持续时间
        # PERMANENT（永久，只要在场上） / THIS_TURN（仅本回合） / WHILE_ON_FIELD（在场持续）/
        # UNTIL_END_PHASE（直到结束阶段） / UNTIL_LEAVES_FIELD（直到离场）
    excludes_self: bool       # 是否排除自身（如"其他怪兽发动的效果"中"其他"排除自身）
    extra_immunities: Set[Enum]  # 额外叠加的免疫类型（BATTLE_DESTROY / EFFECT_DESTROY / TARGET / BANISH / BOUNCE / TRIBUTE / CONTROL）
}

value = base_value × source_filter_multiplier × duration_multiplier × scope_multiplier
```

**基准价值（base_value）**：

| effect_type | 基准价值 | 说明 |
|------------|---------|------|
| ALL_EFFECTS | 8.0 | "不受效果影响" |
| ACTIVATED_EFFECTS | 6.0 | "不受发动的效果影响" |
| MONSTER_ACTIVATED_EFFECTS | 4.5 | "不受怪兽发动的效果影响" |
| CONTINUOUS_EFFECTS | 2.0 | 仅免疫永续类效果（少见） |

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

| 额外免疫 | 叠加价值 |
|---------|---------|
| BATTLE_DESTROY_IMMUNE | 0.5 |
| EFFECT_DESTROY_IMMUNE | 1.0 |
| TARGET_IMMUNE | 1.5 |
| BANISH_IMMUNE | 0.75 |
| BOUNCE_IMMUNE | 0.5 |
| TRIBUTE_IMMUNE | 0.5 |
| CONTROL_IMMUNE | 0.25 |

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
| LOCK_ACTIVATE_SPELL_TRAP | 2.5 | 不能发动魔法/陷阱卡的效果 |
| LOCK_ACTIVATE_MONSTER_EFFECT | 3.0 | 不能发动怪兽效果（如"技能抽取"） |
| LOCK_SUMMON_TYPE | 2.0 | 不能进行特定类型的召唤（如"不能融合召唤"） |
| LOCK_SPECIFIC_ACTION_SEARCH | 3.5 | 封锁特定动作（如"不能用抽卡以外的方法从卡组把卡加入手卡"）。比 LOCK_SEARCH_DECK 范围略窄（抽卡仍可用），价值同上 |
| LOCK_GRAVEYARD_ACTIVATION | 2.0 | 不能发动墓地卡的效果 |
| LOCK_BANISH_ACTIVATION | 1.5 | 不能发动除外区卡的效果 |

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

# 范围检测
中文: 双方不能用      → scope = BOTH_PLAYERS，对称惩罚 ×0.80
中文: 对方不能用      → scope = OPPONENT_ONLY，无惩罚
中文: 不能用（无主语）→ 默认判断：若效果文本含"只要这张卡在"且为 PASSIVE → 通常是 BOTH_PLAYERS（对称封锁）；若为主动触发 → 可能是 OPPONENT_ONLY
```

**LOCK 在 ICP 聚合中的贡献**：
```
lock_score = Σ(lock_atom.value × scope_modifier × duration_modifier × frequency_multiplier × 0.6)
```
其中 0.6 为 LOCK 专用缩放系数（高于 PROTECTION 的 0.1 和 FLOATING 的 0.1，因为封锁/压制往往是卡片的核心功能而非辅助属性）

---

**S. 代破（DESTROY_SUBSTITUTE）**

判定边界：效果文本含"可以作为代替"+"取除"/"送去墓地"/"除外"等消费性动作，换取一次不被破坏。**不是"免疫破坏"（PROTECTION），也不是"ON_DESTROYED 触发效果"**——代破是资源消耗型的条件性保护，不进入连锁（spell_speed=0），自动适用。

子类型及基准价值：

| 子类型 | 价值（每1次） | 说明 |
|--------|-------------|------|
| DESTROY_SUBSTITUTE_DETACH | 1.5 | 取除1个超量素材代替破坏 |
| DESTROY_SUBSTITUTE_SEND_SELF | 1.0 | 自身送墓代替破坏 |
| DESTROY_SUBSTITUTE_BANISH_SELF | 1.2 | 自身除外代替破坏 |
| DESTROY_SUBSTITUTE_DESTROY_OTHER | 1.3 | 破坏自己场上其他卡代替 |
| DESTROY_SUBSTITUTE_DISCARD | 1.4 | 丢弃手卡代替破坏 |

提取规则（简体中文）：
```regex
(可以|能)(把|将)这张卡(\d+)个超量素材取除(作为代替|代替)  → DESTROY_SUBSTITUTE_DETACH
(可以|能)作为代替(把|将)这张卡(\d+)个超量素材取除         → DESTROY_SUBSTITUTE_DETACH
(可以|能)(作为代替|代替)(把|将)这张卡送去墓地              → DESTROY_SUBSTITUTE_SEND_SELF
(可以|能)(作为代替|代替)(把|将)这张卡除外                  → DESTROY_SUBSTITUTE_BANISH_SELF
(可以|能)(作为代替|代替)(把|将)(自己场上)的?.*破坏          → DESTROY_SUBSTITUTE_DESTROY_OTHER
```

代破效果的关键属性：
- `spell_speed = 0`（不进入连锁）——**强制覆盖** ON_DESTROYED 的白名单推演
- `frequency_restriction = RESOURCE_BOUNDED`：可用次数 = floor(素材数/每次消耗)。默认 max_uses = 2
- `frequency_multiplier = 1.0 + 0.3 × (max_uses - 1)`（2次→×1.3，上限×2.0）
- `timing_window = 1.0`（自动适用，无需触发窗口）
- `scope` 默认 = SELF_ONLY（若文本含"自己场上的怪兽"则 scope=SELF_AND_OWN_MONSTERS）

代破的适用场景：默认覆盖战斗破坏+效果破坏（除非文本明确指定仅某一类）。

**代破效果的 ICP 聚合**：
```
destroy_substitute_score = Σ(dest_sub_atom.value × max_uses_ratio × frequency_multiplier × 0.15)
```
- `max_uses_ratio = min(max_uses, 3) / 3`
- `0.15` 为代破专用缩放系数（介于 PROTECTION 0.1 和 LOCK 0.6 之间）
- PASSIVE 类型的代破效果使用此独立路径，不适用 speed_multiplier 和 timing_window_multiplier

**代破在 EndBoard 角色中的判定**（§5.5）：若 C 有 DESTROY_SUBSTITUTE 原子 → 视为"软阻抗"，role_score 附加 +0.5。

**代破在 DB（§6.1）中的贡献**：代破对破坏类去除提供 bypass_value = 1.0。非破坏类去除不受影响。

**代破在 VUL（§6.3）中的修正**：代破对破坏类去除使 threat ×0.5，对非破坏类不变。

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
| LP_DAMAGE | 0.3 |
| LP_RECOVER | 0.2 |
| LP_DAMAGE_EQUAL_TO_ATK | 按 ATK/1000 × 0.3 |
| LP_HALVE | -1.5（对自身半减）或 3.0（让对方半减） |
| LP_DAMAGE_NEGATE | 期望战斗伤害 / 1000 × 0.3（× 触发概率乘数）|
| LP_DAMAGE_NEGATE_ALL | 2.0（全场战斗伤害变0，如"和睦的使者"级别效果）|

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
| ATK_BECOME | 依最终值计算。默认公式：(最终值 - 原ATK) / 500 × 0.4。正值为加分，负值为扣分。**变形包例外**：若 ATK_BECOME 与 LEVEL_CHANGE（或 LEVEL_CHANGE_SELF）同时出现在同一 Effect 中，且该 Effect 包含 SS_SELF_FROM_HAND 或 SS_SELF_FROM_GY → 视为"战略性变形"，ATK_BECOME 的扣分取消（设为 0，不扣也不加）。判断条件：同一 Effect 内同时存在 (ATK_BECOME → 降低) + (SS_SELF_*) + (LEVEL_CHANGE_*)，则 ATK_BECOME 值 = 0 |
| ATK_DOUBLE | (原ATK)/500 × 0.4 |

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

**K3. 属性赋予/变更（ATTRIBUTE_CHANGE）**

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

#### 3.2.2 负收益原子（费用与自我惩罚）

**O. 费用（COST）**

费用是效果发动的代价，在语法上位于"才能发动"之前。所有费用原子默认价值为负。

**"软费用"（Soft Cost）概念**：部分费用操作虽然在语法上是cost，但其**副作用可能是正面的**（或至少不是纯负面的）。对cost原子做二次评估：

1. **堆墓型费用**（COST_SEND_TO_GY_FROM_DECK）：若被送墓的卡属于 D 中存在 ≥1 张可被此操作触发正面墓地效果的卡 → cost扣分减半（如 -1.0 → -0.5）
2. **丢弃型费用**（COST_DISCARD）：若 D 中存在 ≥1 张被丢弃时触发正面效果（ON_DISCARD）的卡 → cost扣分减半（如 -2.5 → -1.25）
3. **解放型费用**（COST_TRIBUTE）：若被解放的怪兽在 D 中存在 ≥1 张被解放时触发正面效果（ON_TRIBUTED）的卡 → cost扣分减半（如 -2.0 → -1.0）
4. **除外型费用**（COST_BANISH_SELF）：若 D 中存在 ≥1 张被除外时触发正面效果的卡 → cost扣分减半
5. **自身送墓型费用**（COST_SEND_SELF_TO_GY）：若该卡在墓地有正面效果（如可从墓地 SS_SELF_FROM_GY、RECOVER 等）→ cost扣分减半（如 -2.5 → -1.25）。判定：检查 parsed_C.effects 中是否有 source_locations 含 GY 的正收益原子 → 若有，此费用具有"转化价值"（送墓不是纯亏，而是将卡移动到可利用的位置）

软费用的"半减"仅应用于 ICP 中的 cost_atom 价值，不改变 cost 的语法标签。
若 D 中触发正面效果的卡 ≥3 张 → 扣分进一步减至 1/3。

**费用筛选修正（Filtered Cost Adjustment）**：
当费用操作带有属性/种族/字段/卡片类型等筛选条件时，可选卡池缩小，费用负担更重。修正规则：
- 属性筛选（如"丢弃1只风属性怪兽"）→ 基准值 × 1.12（可选池缩小约30%）
- 种族筛选 → × 1.12
- 字段筛选 → × 1.16
- 卡片类型筛选（如"丢弃1只怪兽"）→ × 1.08
- 复合筛选（如"丢弃1只风属性·机械族怪兽"）→ 取最严约束 × 1.2
- 但若 D 中符合筛选条件的卡 ≥ 5 张 → 修正取消（可选池足够大，约束影响可忽略）
- 在软费用机制中，筛选型费用的软费用半减门槛从 1 张提高到 2 张（可选池更窄，更难触发正面效果）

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
| COST_DESTROY_SELF | -3.0 | 破坏自己场上1张卡 |
| COST_BANISH_SELF | -3.0 | 除外自己场上/墓地1张卡 |
| COST_BANISH_DECK_TOP | -1.5 | 里侧除外卡组上方X张 |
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
| COST_DETACH_XYZ_MATERIAL_MULTI | -0.8×N | 取除N个超量素材 |
| COST_FUSION_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为融合素材（资源转化，介于解放-2.0和送墓-1.0之间。素材送墓后可触发墓地效果，具有转化价值） |
| COST_FUSION_MATERIAL_HAND | -2.0 | 将手卡1只怪兽作为融合素材（类似丢弃，但融合结果是资源转化非纯亏） |
| COST_FUSION_MATERIAL_DECK | -1.0 | 从卡组将融合素材送去墓地（如"从卡组把融合素材怪兽送去墓地"。来源成本更低，扣分更少。素材送墓后可用于其他墓地效果） |
| COST_SYNCHRO_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为同调素材 |
| COST_SYNCHRO_MATERIAL_HAND | -2.0 | 将手卡1只怪兽作为同调素材 |
| COST_XYZ_MATERIAL_FIELD | -1.0 | 将场上1只怪兽作为超量素材（素材叠在下方可再利用作弹药） |
| COST_LINK_MATERIAL_FIELD | -1.5 | 将场上1只怪兽作为链接素材 |
| COST_SEND_SELF_TO_GY | -2.5 | 将自身从场上送去墓地（如"把场上的这张卡送去墓地才能发动"）。区别于 COST_TRIBUTE（-2.0，解放有特定规则语义）和 COST_DESTROY_SELF（-3.0，破坏触发遗言/可被代破规避）。送墓自身是确定性的、不可规避的资源消耗，介于解放和破坏自身之间。若此卡在墓地有正面效果（如 SS_SELF_FROM_GY、RECOVER 等），软费用机制可使扣分减半（-1.25）。提取规则：文本含"把场上的这张卡送去墓地"+"才能发动"→ COST_SEND_SELF_TO_GY |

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
| RIDER_CANNOT_ATTACK | -0.5 | SPECIAL_SUMMON | "这个效果特殊召唤的怪兽不能攻击" | 限制攻击 |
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
    "RIDER_CANNOT_ATTACK": r"(这个|此)效果特殊召唤的怪兽.*不能攻击",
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
| EXACT_NAME | 1.0 | 效果指定了精确的卡名 |
| ARCHETYPE | 0.9 | 效果指定了字段 |
| ARCHETYPE_CARD | 1.0 | 效果指定了字段的"卡"（含怪兽+魔法+陷阱，范围比仅字段怪兽广） |
| ARCHETYPE_MONSTER | 0.9 | 效果指定了字段的"怪兽"（仅字段怪兽） |
| RACE | 0.8 | 效果指定了种族 |
| ATTRIBUTE | 0.8 | 效果指定了属性 |
| LEVEL_RANGE | 0.75 | 效果指定了等级范围 |
| ATK_DEF_RANGE | 0.7 | 效果指定了攻守范围 |
| CARD_TYPE | 0.85 | 效果指定了卡片类型（怪兽/魔法/陷阱），如"魔法·陷阱卡" |
| MONSTER_CARD_TYPE | 0.75 | 效果指定了怪兽卡类型（通常/效果/融合/同调/超量/链接），如"融合怪兽" |
| SUMMON_TYPE | 0.8 | 效果指定了召唤方式类型（特殊召唤的/通常召唤的），如"和特殊召唤的怪兽进行战斗" |
| BATTLE_POSITION | 0.9 | 效果指定了表示形式（攻击表示/守备表示） |
| CONTROL | 0.85 | 效果指定了控制者（自己场上/对方场上） |
| ABILITY | 0.70 | 效果指定了怪兽能力标签（调整/二重/灵魂/反转/卡通/同盟），如"战士族调整"。缩小了约30%的候选池（调整怪兽约占怪兽总量的10%~15%，二重/灵魂/卡通更稀少）|
| ANY | 1.1 | 效果无限制范围（但可能质量更差） |
| ANY_CARD_ON_FIELD | 1.25 | 场上任意1张卡（怪兽+魔陷+场地，最广单点范围） |
| SELF_ALL_MONSTERS | 1.25 | 自己场上全部怪兽（含多个怪兽区，不含对方） |
| OPPONENT_ALL_MONSTERS | 1.2 | 对方场上全部怪兽 |
| WHOLE_FIELD | 1.3 | 整场效果（含双方全部卡） |
| SELF_ALL_CARDS | 1.35 | 自己场上全部卡（怪兽+魔陷+场地） |
| SELF_ONLY | 1.0 | 效果仅作用于自身（如"这张卡的攻击力上升X"）。等效于无范围约束的基础情况，不施加任何范围加成或惩罚 |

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

**PASSIVE 非 LOCK 原子的 timing_window 规则**（新增）：PASSIVE 类型的增益（ATK_GAIN、DEF_GAIN）、代破（DESTROY_SUBSTITUTE）、保护（PROTECTION）等非 LOCK/非 FLOATING 的原子效果**不适用 timing_window_multiplier**（等效=1.0），因为它们是持续适用的而非窗口触发的。若 trigger_condition == PASSIVE，则 speed_multiplier 锁定为 1.0，timing_window_multiplier 锁定为 1.0，timing_word_multiplier 锁定为 1.0。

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
| 连锁X以上 | 0.7 - 0.1 × (X-2) | |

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
          × symmetry_multiplier)    # symmetry_multiplier: 双方对称效果 → ×0.80，单向效果 → ×1.0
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
    , 0, 10
)
```

**排除规则**：
- FLOATING 效果（FLOAT_*）的原子不参与 Σ(atom.value × ...) 求和，仅通过 `floating_score` 路径贡献
- SUMMON_RULE 效果完全跳过，不参与 ICP 任何部分

**费用筛选修正**：若费用原子带属性/种族/字段/类型筛选，且 D 中符合条件卡 < 5 张 → cost_atom.value × 1.12（可选池缩小）。D 中符合条件卡 < 2 张时，软费用半减门槛从 1 提高到 2。

#### 变量说明

| 变量 | 含义 | 详见 |
|------|------|------|
| `atom.value` | 原子效果基准分 | §3.2 |
| `quality_multiplier` | 目标范围乘数（OR取max, AND取 min×0.85ⁿ⁻¹） | §3.3 |
| `source_location_multiplier` | 来源位置乘数（复合来源取概率加权和） | 下方乘数表 |
| `speed_multiplier` | Spell Speed 乘数（1→1.0, 2→1.3, 3→1.5, 手坑→1.4） | §3.3 |
| `timing_window_multiplier` | 时机窗口乘数（主要阶段→1.0, 战阶→0.4, 伤害步骤→0.2） | §3.3 |
| `timing_word_multiplier` | WHEN→0.85, IF→1.0, AT_THE_MOMENT_OF→0.65（"之际"窗口比"时"更窄，约70%的"时"概率×约0.92="之际"独有窄窗修正=0.65）（不适用于遗言和CONDITIONAL/PASSIVE类型） | §3.3 |
| `frequency_multiplier` | NO_RESTRICTION→2.0, HARD_OPT→1.0, ONE_TIME_USE→1.0 | §3.5 |
| `protection_score` | 参数化抗性分 ×0.1（base × source_filter × duration × scope） | §3.2.1 H |
| `floating_score` | 遗言分 ×0.1（产出价值 × 被动折扣0.75~0.85 × 触发概率 × 时机 × 循环溢价） | §3.2.1 I |
| `atk_def_score` | (ATK-1500)/3000×2.0 + (DEF-1000)/3000×0.5，上限3.0。注：现代游戏环境中主流下级怪兽的ATK分布中位数接近1800~2000，但公式以1500为基准维持保守估计以兼容所有环境。DEF贡献权重0.5在链接怪兽（无DEF）占比高的现环境中偏高，但为保留守备力维度的判断价值故维持不变 | - |
| `pendulum_scale_score` | (scale/13)×2.0 + 一致性bonus + 极端性bonus，上限3.0 | §3.4 |
| `tuner_score` | 0.8 + 0.2×(D中配合非调整数/max(怪兽总数,1))×5，上限2.0 | - |
| `symmetry_multiplier` | 效果同时影响双方（"双方..."）→ ×0.80，仅影响对方/自己 → ×1.0（默认）。对称性惩罚反映封锁/负面效果对自己也产生限制的额外成本 | §3.2.1 G1 |
| `lock_score` | LOCK 原子分：Σ(lock_atom.value × scope_modifier × duration_modifier × frequency_multiplier × 0.1)。PASSIVE 类型的封锁效果使用 lock_score 而非主求和路径 | §3.2.1 G1 |
| `destroy_substitute_score` | 代破原子分：Σ(dest_sub_atom.value × max_uses_ratio × frequency_multiplier × 0.15)。PASSIVE 类型的代破效果不适用 speed/timing | §3.2.1 S |
| `level_change_score` | 等级变化效果分 ×0.1 | §3.2.1 K1 |
| `battle_position_score` | 表示形式变更效果分 ×0.1 | §3.2.1 K2 |
| `attribute_change_score` | 属性赋予/变更效果分 ×0.1 | §3.2.1 K3 |
| `race_change_score` | 种族赋予/变更效果分 ×0.1 | §3.2.1 K4 |

> **SS_SELF_* 系列例外**：SS_SELF_FROM_HAND / SS_SELF_FROM_GY / SS_SELF_FROM_HAND_GY 的基准 value 已内嵌来源信息，source_location_multiplier 强制为 1.0。
>
> **临时保护说明**：duration=THIS_TURN 的保护 ×0.35 后 contribution 自然远低于 PERMANENT 保护，不会出现"临时保护比永久保护分高"的倒挂。

**来源位置乘数表**（source_location_multiplier）：

通用乘数（默认，适用于 SEARCH / RECOVER / REMOVAL / NEGATION / FLOATING 输出 / PROTECTION 等大多数原子类型）：

| 来源位置 | 乘数 | 说明 |
|---------|------|------|
| HAND | 0.8 | 从手卡消耗资源 |
| GY | 1.5 | 从墓地利用已消耗资源 |
| BANISH | 1.3 | 从除外区回收 |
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

### 3.5 频率限制对 ICP 的处理

- **HARD_OPT_CARDNAME**：多效果卡 → 全部效果价值求和（因为各效果各1次，不冲突）
- **HARD_OPT_PER_EFFECT**：同上，全部求和不打折扣
- **CHOOSE_ONE_PER_TURN**：只取价值最高的那个效果，其余效果价值 × 0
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
- **ONE_TIME_USE**：效果价值 × 1.0（天然一次性，魔法/陷阱卡发动后送墓不可复用）
  - 自动判定：若 card_type == SPELL 且 spell_type ∈ {NORMAL, QUICKPLAY, RITUAL} → 所有效果自动标记 ONE_TIME_USE
  - 自动判定：若 card_type == TRAP 且 trap_type == NORMAL → 所有效果自动标记 ONE_TIME_USE
  - 即使效果文本中无频率限制文本（匹配为 NO_RESTRICTION），也按 ONE_TIME_USE ×1.0 处理
  - 永续魔法/永续陷阱/场地魔法/装备魔法/反击陷阱不在此列（可留在场上或持续影响）
- **HARD_OPT_DUEL**：效果价值 × 1.0（只有1次，但价值不变）
- **RESOURCE_BOUNDED**（新增）：效果价值 × (1.0 + 0.3 × (max_uses - 1))，上限 ×2.0。代破 max_uses=2→×1.3，3→×1.6，4+→×2.0

---

## 四、D₂：可出性（Accessibility, ACC）

### 4.1 召唤/发动固有难度（ISD）

#### 4.1.1 主卡组怪兽

**基础难度**（由等级决定，从 10 分开始扣）：

| 等级 | 基础 ISD | 说明 |
|------|---------|------|
| 1~4 | 10.0 | 无需祭品，直接通常召唤 |
| 5~6 | 7.0 | 需要 1 只祭品，但若有 IGNITION_FROM_HAND 或 SS_SELF_FROM_HAND → ISD = 10.0（从手卡自跳，不占通召） |
| 7+ | 4.0 | 需要 2 只祭品，但若有 IGNITION_FROM_HAND 或 SS_SELF_FROM_HAND → ISD = min(10.0, 4.0 + 6.0 × (D中能检索此卡的卡数/max(D中怪兽总数,1)) × 3) |
| 10+（神） | 3.0 | 需要 3 只祭品 |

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

**灵摆区放置修正**（P10/P15修复）：
若 C.monster_type == PENDULUM：
- 灵摆怪兽可从手卡直接放置到灵摆区（不占通召权、不进入连锁）
- PENDULUM_PLACEMENT_ISD = 9.5（类似魔法卡发动，但略低因对方灵摆刻度可挤压）
- ISD = max(base_ISD, PENDULUM_PLACEMENT_ISD)
- requires_normal_summon = False（灵摆区放置不占通召权）

**卡组修正因子**（通过扫描己方卡组 D 计算）：

```
tribute_ease = min(1.0, 
    0.5
    + 0.3 × (D中能增加通召权的卡数 / 40)
    + 0.5 × (D中能代替1只祭品的卡数 / 40)  # "可以当作2只解放"
    + 0.7 × (D中能产生衍生物的卡的平均每回合衍生物产量 / 2)
)
```

"增加通召权"文本模式：
```regex
(通常召唤外加上|在通常召唤之外|可以进行\d+次通常召唤|召唤(手续|条件)不需要)
```

"代替祭品"文本模式：
```regex
(可以作为\d只解放的代替|当作\d只(的)?解放|可以(把|将).*作为解放的代替|不需要解放)
```

"衍生物产量"计算：
对 D 中每张卡，提取其 TOKEN 生成效果（见 3.2.1 E）的 token_count。使用中位数作为 representative。

```
ISD = base_score + (10 - base_score) × tribute_ease
```

最终 ISD clamp 到 [1, 10]。

**特殊召唤怪兽**（文本含"不能通常召唤"/"必须用...才能特殊召唤"）：
基础 ISD = 3.0，然后根据 D 中是否有满足召唤条件的卡来加分。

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

```
ISD_ED = material_availability × 10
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
    requires_same_level: bool  # 是否需要同等级（超量）
    requires_field_spell: bool # 是否需要场地魔法
    archetype_restriction: str | None
    named_material: str | None # 指定素材卡名（如"青眼白龙"），复合适配存储第一个精确卡名约束
    named_materials: List[str] # 所有指定卡名素材列表（支持多个命名素材）
    atk_min: int | None        # 素材ATK下限约束（如"攻击力2500以上"）
    atk_max: int | None        # 素材ATK上限约束（如"攻击力1500以下"）
    def_min: int | None        # 素材DEF下限约束
    def_max: int | None        # 素材DEF上限约束
    level_min: int | None      # 素材等级下限约束
    level_max: int | None      # 素材等级上限约束
    extra_constraints: List[str] # 其他文本约束（无法结构化的条件，如"从额外卡组特殊召唤的怪兽"等）
    relational_constraints: List[RelationalConstraint]  # 素材间关系性约束（如"相同种族""属性不同""等级合计为X"等）
}
```

`specificity` 计算（静态默认值，若 D 可用则替换为动态值）：
- 素材要求精确卡名 → 0.1（极难凑）
- 素材要求字段 → 0.3
- 素材要求种族+属性 → 0.5
- 素材要求种族或属性 → 0.6
- 素材要求"N星怪兽×M"且等级N为固定值 → 0.75（比"任意怪兽"窄，比"字段"通常宽）
- 素材要求"N星以上/以下怪兽"（等级范围约束） → 0.85（范围更宽）
- 素材要求"任意怪兽" → 1.0
- 要求"N只以上怪兽" → 0.7 × (1 - 0.1×(N-2))
- 素材要求"同调怪兽+同调怪兽"等额外怪兽作为素材 → 0.2（极难凑，需先出其他额外怪兽）
- 素材要求"包含字段X的怪兽"（素材中至少1只属于字段X） → 0.5（比纯字段宽，比任意窄）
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
        return card_in_deck.monster_type.name == scope.value.upper()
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
            return card_in_deck.is_spirit == True
        elif scope.value == "FLIP":
            return card_in_deck.is_flip == True
        elif scope.value == "TOON":
            return card_in_deck.is_toon == True
        elif scope.value == "UNION":
            return card_in_deck.is_union == True
        return False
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
| "这张卡在灵摆区存在，[条件]的场合才能发动" | -1.0 + D中N字段怪兽占比×1.5 | 从灵摆区发动的条件式效果：前提是该卡已被放置到灵摆区（消耗一次灵摆放置机会，但本身不占通召权）。扣分低于 FROM_HAND(-1.5) 因为灵摆区放置比手卡存在更容易实现（可从手卡直接放置） |
| "自己场上有[字段]怪兽存在的场合，这张卡从灵摆区特殊召唤" | -2.0 + D中N字段怪兽占比×2.0 | 灵摆区自跳需场上条件，同 FROM_HAND 的条件规则但来源位置为 PENDULUM_ZONE |
| "自己对同调怪兽的同调召唤成功时"（事件触发条件，P17修复） | -1.5（基础） + D同调密度修正 | **事件触发型出场条件**：该卡的出场依赖于一次游戏事件的发生（同调召唤成功），而非静态场上条件。扣分 = -1.5 + (1 - P(event_occurs)) × 3.0。P(event_occurs) 由 Event-Driven ISD 模型（§4.1.1）给出。若 D 中同调能力密度高 → 扣分接近 -1.5；若 D 中无同调手段 → 扣分达 -4.5 |
| "自己对融合/超量/链接/仪式/灵摆召唤成功时"（事件触发条件，P17修复） | -1.5（基础） + D对应召唤方式密度修正 | **通用事件触发型出场条件**：同上述规则，根据具体召唤方式的 P(event_occurs) 做线性修正。融合/同调/超量/链接/仪式/灵摆各召唤方式均有独立的 P(event_occurs) 值（见 Event-Driven ISD 模型概率表） |
| "对方把怪兽特殊召唤成功时"（对手事件触发，P17修复） | -2.0 + P(对手特召) | **对手事件触发型出场条件**：触发权在对手手中，不确定性更高。扣分更重。P(对手特召) 默认 = 0.7（现代环境中对手高概率会特召） |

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

### 4.4 ACC 聚合公式

```
ACC = clamp(
    0.35 × ISD
    + 0.35 × SEARCH_ACC
    + 0.30 × COND
    , 0, 10
)
```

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

```
TI_score = 0
for each X in D (X ≠ C):
    for each trigger_condition in X.effects[*].trigger_condition:
        for each atom in C.effects[*].atoms:
            if atom_matches_trigger(atom, trigger_condition, X):
                trigger_value = get_effect_value(X, matched_effect)  # 该触发效果的 ICP 价值
                trigger_prob = get_trigger_probability(atom, trigger_condition)
                timing_modifier = 1.0 if X.effects[matched].timing_word == "场合" else 0.6
                TI_score += trigger_value × trigger_prob × timing_modifier
```

**atom_matches_trigger 判定**（核心：效果产出与触发条件的匹配）：

| 产出类型（atom） | 匹配触发条件 |
|-----------------|-------------|
| SS 召唤了怪兽 | ON_SPECIAL_SUMMON, ON_SUMMON。**召唤方式子类型匹配（P17修复）**：若 SS 的召唤方式可确定（如卡的效果执行的是"同调召唤"而非泛用"特殊召唤"），则额外匹配对应的 ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON / ON_XYZ_SUMMON / ON_LINK_SUMMON / ON_RITUAL_SUMMON / ON_PENDULUM_SUMMON 枚举。若 C 的产出是"同调召唤"而 X 的触发条件是 ON_SPECIAL_SUMMON（泛用），匹配成功但应用折扣 ×0.5（因为 X 的实际触发条件可能比泛用特召更窄）；若 X 的触发条件是 ON_SYNCHRO_SUMMON（精确），匹配成功且无折扣 |
| 将卡送去墓地 | ON_SENT_TO_GY |
| 破坏了卡 | ON_DESTROYED（被破坏触发）；ON_BATTLE_DESTROYED_OPPONENT_MONSTER（自身战斗破坏对方）。**卡片类型匹配修正（P0修复）**：破坏的是魔法卡/陷阱卡 vs 破坏的是怪兽，需分别匹配：(1) 若 C 破坏的是对方**魔法卡**（如链式参照中的魔法卡），仅在 X 的触发条件覆盖"卡被破坏"（非"怪兽被破坏"）时匹配；(2) 若 X 的触发条件为"自己场上的怪兽被破坏时" → 破坏魔法卡不触发；(3) 若 X 的触发条件为"自己场上的卡被破坏时"→ 破坏魔法卡可触发。为此在 atom_matches_trigger 中增加 `destroyed_card_type` 过滤维度 |
| 除外了卡 | ON_BANISHED。同 DESTROY 的卡片类型匹配修正：区分"怪兽被除外"vs"卡被除外" |
| 抽了卡 | ON_DRAW |
| 丢弃了卡 | ON_DISCARD |
| 解放了怪兽 | ON_TRIBUTED |
| 发动了效果/卡 | ON_ACTIVATION, ON_OTHER_CARD_ACTIVATE |
| 检索了卡（卡加入手卡） | ON_ADDED_TO_HAND（需额外添加此触发类别） |
| 特殊召唤自身 | ON_SPECIAL_SUMMON（且目标范围包含 C） |
| 生成了衍生物 | ON_SPECIAL_SUMMON |
| ATTACH_AS_XYZ_MATERIAL（将卡叠放为素材） | ON_ATTACHED_AS_XYZ_MATERIAL |
| COST_DETACH_XYZ_MATERIAL（取除超量素材） | ON_DETACHED_AS_XYZ_MATERIAL（取除后触发素材自身效果） |
| 等级变更（LEVEL_CHANGE_*） | 无直接触发条件（但可间接触发等级相关的条件效果） |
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

**触发概率**：

| 情形 | 概率 |
|------|------|
| C 的效果是主动发动且激活后必然产生该产出 | 1.0 |
| C 的效果是必发效果（mandatory）| 1.0 |
| C 的效果是选发但有明确条件（如"1回合1次"） | 0.8 |
| C 的效果触发需要对手配合（如"对方把怪兽召唤时"） | 0.3 |
| C 的效果触发在对手回合（如"对方回合也能发动"） | 0.6 |
| C 的效果为复合延迟触发（CompoundTrigger） | compound_trigger_prob（见 §2.4.1） |

### 5.3 触发出（Trigger-Out, TO）

D 中其他卡的效果是否触发/支援 C？

```
TO_score = 0
for each X in D (X ≠ C):
    # X 能否检索 C？（已在 SEARCH_ACC 中计分，此处只计算额外加成）
    
    # X 能否从卡组/墓地/除外特殊召唤 C？
    for each atom in X.effects[*].atoms:
        if atom.type == SPECIAL_SUMMON and scope_matches_any(atom.scopes_groups, C):
            # 取所有来源中的最优来源价值
            best_source_value = max(source_value_map[loc] for loc in atom.source_locations)
            TO_score += best_source_value * 1.0  # 归一化到 TO 量纲
    
    # X 的效果是否因 C 在场而增强？
    if has_conditional_boost_for_card(X, C):
        TO_score += 1.0  # C 在场时 X 效果增强
    
    # X 是否为 C 提供费用素材？
    # 例：X 能从卡组堆墓 → C 需要墓地有卡
    if provides_cost_resource(X, C):
        TO_score += 1.5
    
    # X 能否回收 C？
    for each atom in X.effects[*].atoms:
        if atom.type == RECOVER and matches(C, atom.scopes_groups):
            TO_score += 1.0
    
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
- 留在场上时能在对方回合提供阻抗
- 判定：(有 Quick Effect 或 spell_speed ≥ 2 或 陷阱卡) 且 (NEGATE ≥ 1 或 REMOVAL ≥ 1 或 持续锁定效果 或 LOCK ≥ 1)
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

角色匹配得分：

```
role_score = 0
# R1~R8 角色匹配
for each role in [Starter, Extender, Searcher, EndBoard, Handtrap, Recovery, BoardBreaker]:
    if C matches role:
        # 统计 D 中属于该角色的卡数量
        role_count_in_D = count_cards_with_role(D, role)  # 不含 C
        if role_count_in_D == 0:
            role_score += 3.0   # 填补空白
        elif role_count_in_D <= 2:
            role_score += 1.5   # 增强薄弱环节
        elif role_count_in_D <= 5:
            role_score += 0.5   # 常规补充
        else:
            role_score += 0     # 溢出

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
        role_score += 0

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
        role_score += 0.1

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
        role_score += 0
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
        role_score += 0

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
        role_score += 0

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
        role_score += 0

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
        role_score += 0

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
        role_score += 0
```

**策略权重修饰**（根据 5.1 判定的策略类型）：

| 策略类型 | Starter 权重 | Extender 权重 | EndBoard 权重 | Searcher 权重 | Handtrap 权重 | BoardBreaker 权重 | Beatstick 权重 | GrudgeFloater 权重 | MillTrigger 权重 |
|---------|-------------|--------------|--------------|-------------|--------------|-----------------|---------------|-------------------|--------------------|
| COMBO | ×1.5 | ×1.5 | ×1.2 | ×1.3 | ×0.8 | ×0.7 | ×0.6 | ×0.8 | ×2.0 |
| CONTROL | ×1.0 | ×0.8 | ×1.5 | ×1.2 | ×1.5 | ×1.0 | ×1.0 | ×1.2 | ×0.8 |
| AGGRO | ×1.2 | ×1.0 | ×1.0 | ×1.0 | ×0.7 | ×1.3 | ×1.8 | ×0.9 | ×0.6 |
| BURN | ×0.8 | ×0.5 | ×0.5 | ×1.0 | ×0.5 | ×0.5 | ×0.8 | ×1.0 | ×0.5 |
| MIDRANGE | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 | ×1.0 |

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

### 5.6 字段/种族/属性/等级/卡名协同

```
trait_synergy = 0
for each X in D (X ≠ C):
    overlap = 0
    for each arch in C.archetypes:
        if arch in X.archetypes:
            overlap += 1.0  # 共字段（字段均来自 setcode 映射或规则声明，置信度均为 1.0）
    
    # === 卡名级别协同（NAME_TREATED_AS_SPECIFIC_CARD 的协同路径）===
    if C.treated_as_name is not None:
        # 若 C 的卡名被当作 treated_as_name 使用，则 C 在逻辑上等价于目标卡名,
        # 检查 X 的效果文本是否涉及 treated_as_name
        if C.treated_as_name in X.desc or X.name == C.treated_as_name:
            overlap += 0.6  # 卡名级别的间接协同
        # 若 X 能检索 treated_as_name（精确卡名检索），则 X 也能检索 C
        for each effect in X.effects:
            if effect has EXACT_NAME scope and scope.value == C.treated_as_name:
                overlap += 1.2  # 精确卡名检索的协同价值（高于字段检索的0.5）
            # 若 X 能检索 treated_as_name 所属字段，则间接覆盖 C
            if C.treated_as_archetypes:  # treated_as_name 所属字段（查 strings.conf setcode 映射）
                for each arch in C.treated_as_archetypes:
                    if arch in X.archetypes:
                        overlap += 0.3  # 间接字段协同
    
    if C.race == X.race:
        overlap += 0.5     # 共种族
    if C.attribute == X.attribute:
        overlap += 0.5     # 共属性
    if C.level is not None and X.level is not None and C.level == X.level:
        overlap += 0.8     # 共等级（同调素材兼容、仪式解放兼容）
    if C.rank is not None and X.level is not None and C.rank == X.level:
        overlap += 0.8     # 超量怪兽阶级=主卡组怪兽等级（超量素材兼容）
    if C.level is not None and X.rank is not None and C.level == X.rank:
        overlap += 0.8     # 主卡组怪兽等级=超量怪兽阶级（反向素材兼容）
    if C.rank is not None and X.rank is not None and C.rank == X.rank:
        overlap += 0.6     # 同阶级超量怪兽（可叠放升阶）
    if C.is_tuner and not X.is_tuner:
        if C.level + X.level <= 12:
            overlap += 0.5  # 同调兼容
    
    trait_synergy += overlap / max(len(D) - 1, 1)
```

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
        if is_spirit and C的出场依赖场上条件:
            # Spirit 的回合结束回手意味着它在场上只停留1回合，出场成本高的Spirit价值很低
            contradiction_detected = True
            penalty_factor = 0.6
        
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
                dependent_cards.append(X)
            elif effect.trigger_condition 需要 C 先出场（如 ON_SPECIAL_SUMMON 且 scope 匹配 C）:
                dependent_cards.append(X)
    
    if len(dependent_cards) > 0:
        independent_starters = [X for X in D if 
            X != C and X not in same_arch_cards and
            (X 能进行同调召唤 or X 有 SS_FROM_DECK or X 有 SEARCH_DECK) and
            not any(e.trigger_condition == ON_SYNCHRO_SUMMON for e in X.effects)
        ]
        
        if len(independent_starters) == 0:
            field_cycle_penalty = min(field_cycle_penalty, 0.3)
        elif len(independent_starters) < 3:
            field_cycle_penalty = min(field_cycle_penalty, 0.7)

trait_synergy_arch_part = 计算 C.archetypes 对应的 overlap 贡献
trait_synergy = trait_synergy_arch_part * field_cycle_penalty + (trait_synergy原值 - trait_synergy_arch_part)
```

**示例：同调磁铁头 + 同调字段检索卡**：
- C = 同调磁铁头（需要同调召唤成功才能出场）
- X = 同调字段检索卡（假设也有 ON_SYNCHRO_SUMMON 触发检索）
- 两者都需要同调召唤成功 → 但谁是第一次同调？
- 若 D 中没有能独立进行同调召唤的启动件 → 循环死锁
- field_cycle_penalty = 0.3 → 同调字段内 trait_synergy 打折至 30%

### 5.7 SYN 聚合公式

```
# 对 TI_score、TO_score、NS_score 做 min-max 归一化到 [0, 3]
# 方法：在整个 D 卡组的卡之间做排名
TI_norm = normalize_to_range(TI_score, all_TI_scores_in_D, 0, 3)
TO_norm = normalize_to_range(TO_score, all_TO_scores_in_D, 0, 3)
NS_norm = normalize_to_range(NS_score, all_NS_scores_in_D, 0, 3)

SYN = clamp(
    5
    + TI_norm + TO_norm - NS_norm
    + role_score × 0.3
    + trait_synergy × 2
    , 0, 10
)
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
        
        # === 代破效果（DESTROY_SUBSTITUTE）的 DB 贡献（新增）===
        if C 有 DESTROY_SUBSTITUTE 原子 and O_j的干扰是"破坏"类:
            remaining_uses = C的剩余代破次数（默认 = 当前素材数，新上场时 = 2）
            if remaining_uses >= 1:
                bypass_value = max(bypass_value, 1.0)  # 代破可挡1次破坏
        elif C 有 DESTROY_SUBSTITUTE 原子 and O_j的干扰不是"破坏"类:
            pass  # 代破不能防御非破坏性去除
        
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

DB = min(10, DB × 5)
```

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

OBB = min(10, OBB / max_possible_core_sum × 10)
```

### 6.3 自身脆弱性（Vulnerability, VUL）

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
    
    total_threat += threat_value

VUL = max(0, 10 - total_threat × 3)

# === 自身战力脆弱性修正（Stat-based Vulnerability, P0修复）===
# 低 ATK/DEF 的怪兽在实战中极易被战斗破坏，即使对手没有去除效果
# 此修正独立于对手去除密度，仅基于卡片自身数值评估"被战斗去除的风险"
if C.card_type == MONSTER:
    atk = C.atk if C.atk and C.atk != -1 else 0  # "?" ATK 按 0 处理
    defense = C.def if C.def and C.def != -1 else 0
    
    # 战斗存活评估：计算会被多少攻击力范围的怪兽战斗破坏
    # 现代游戏环境中，常见怪兽 ATK 范围为 1000~3000
    # 若 ATK < 1500 → 几乎必定被战斗破坏，极大脆弱
    # 若 ATK 1500~2000 → 中低脆弱，能被多数下级战斗破坏
    # 若 ATK 2000~2800 → 低脆弱，仅上级/终端能战斗破坏
    # 若 ATK ≥ 3000 → 极低脆弱，罕有怪兽能直接战斗破坏
    
    if atk < 1000:
        stat_vul_penalty = 3.0  # 极脆弱：ATK < 1000，几乎任何怪兽都能战斗破坏
    elif atk < 1500:
        stat_vul_penalty = 2.5  # 高脆弱：ATK 1000~1500，多数下级怪兽能战破
    elif atk < 2000:
        stat_vul_penalty = 1.5  # 中脆弱：ATK 1500~2000，常见下级基准线
    elif atk < 2500:
        stat_vul_penalty = 0.8  # 低脆弱：ATK 2000~2500，超过大多数下级
    elif atk < 3000:
        stat_vul_penalty = 0.3  # 很低脆弱：ATK 2500~3000，仅上级/终端可战破
    else:
        stat_vul_penalty = 0.0  # ATK ≥ 3000，战斗几乎无威胁
    
    # DEF 的额外脆弱性：低 DEF 怪兽在被转守后极易被战斗破坏
    if defense > 0 and defense < 1500:
        stat_vul_penalty += min(1.0, (1500 - defense) / 1500)  # 最多 +1.0
    
    # 检查是否有战斗保护
    has_battle_protection = False
    # 检查参数化保护的额外免疫中是否包含 BATTLE_DESTROY_IMMUNE
    # (简化为: 有 PROTECTION 原子 且 effect_type == ALL_EFFECTS → 对战斗也有保护)
    if C 有 DESTROY_SUBSTITUTE 原子 且 代破覆盖战斗破坏:
        has_battle_protection = True
        stat_vul_penalty *= 0.3  # 代破可挡1次战斗破坏
    
    if not has_battle_protection:
        VUL = max(0, VUL - stat_vul_penalty)  # 降低VUL得分（越脆弱得分越低）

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

### 6.4 MAT 聚合

```
MAT = clamp(
    0.35 × DB
    + 0.35 × OBB
    + 0.30 × VUL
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
    # === 通召权判定修正（P15修复）===
    # 灵摆怪兽可通过放置到灵摆区出场（不占通召权），故 requires_normal_summon = False
    # 若有 IGNITION_FROM_HAND / SS_SELF_FROM_HAND / PENDULUM_PLACEMENT 中任一 → False
    + lock_penalty_normalized  # 来自 4.3 的自肃惩罚，归一化到 0~3
    + (0.5 if C.is_one_time_use else 0)  # 一次性使用机会成本
    + trap_retention_cost  # 陷阱卡手卡留存成本（见下）
    + monster_hand_retention_cost  # 怪兽手卡留存成本（P17修复，见下）
    # === 额外卡组卡位成本（新增）===
    # 额外卡组上限 15 张，每个卡位竞争激烈。主卡组上限 40~60 张（1额外卡位≈2.5主卡位）
    + (0.5 if C.card_type == MONSTER and C.monster_type in {FUSION, SYNCHRO, XYZ, LINK} and C 作为额外卡组怪兽投入 else 0)

EFF = clamp(raw_benefit / max(raw_cost, 0.1) × 2, 0, 10)
```

分母 + 0.1 防除零。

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
| "这张卡不能特殊召唤" | 完全不能特召 | ACC 中特殊召唤相关 = 0 |
| "这张卡不能从卡组特殊召唤" | 仅不能从卡组特召 | 其他来源特召仍可 |
| "这张卡不用融合召唤不能特殊召唤" | 仅能融合召唤 | ISD = 融合难度 |
| "这张卡不用同调召唤不能特殊召唤" | 仅能同调召唤 | ISD = 同调难度 |
| "这张卡不用超量召唤不能特殊召唤" | 仅能超量召唤 | ISD = 超量难度 |
| "这张卡不用链接召唤不能特殊召唤" | 仅能链接召唤 | ISD = 链接难度 |
| "这张卡从额外卡组只能通过...特殊召唤" | 正规出场限制 | |
| "这张卡可以...从手卡特殊召唤" | 有自特召手段 | ISD 提升 |
| "这张卡召唤·反转召唤·特殊召唤成功时" | 不限召唤方式 | |
| "这张卡不用...不能特殊召唤。这个方法特殊召唤成功时" | 限定方式但效果绑定 | |

### 9.5 同调素材匹配的穷举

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
中文: (之际)(?!.*场合)(?!.*时) → timing_word = AT_THE_MOMENT_OF, timing_word_multiplier = 0.65
#   "之际"窗口比"时"更窄，在OCG规则中需在事件发生的同时发动
#   示例："对方只把怪兽1只特殊召唤之际" → AT_THE_MOMENT_OF + ON_SPECIAL_SUMMON_ATTEMPT
# "时" vs "场合" 判定
中文: 场合 → timing_word = IF
中文: (时)(?!.*场合) → timing_word = WHEN

### 触发条件（新增）
```
# === 原有补充 ===
中文: 被对方的效果破坏 → ON_DESTROYED_BY_OPPONENT_EFFECT
中文: 因对方从场上离开 → ON_LEFT_FIELD_BY_OPPONENT
中文: 被对方战斗破坏     → ON_DESTROYED_BY_OPPONENT_BATTLE
中文: (自己|对方)场上有.*的场合才能发动（且卡类型为魔法/陷阱） → ON_ACTIVATION_CONDITIONAL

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

# === 代破效果（DESTROY_SUBSTITUTE）提取（新增）===
# 优先于 COST_DETACH 匹配——若语境是"作为代替"而非"才能发动"的cost
中文: (可以|能)(作为代替|代替)(把|将)这张卡(\d+)个超量素材取除 → DESTROY_SUBSTITUTE_DETACH
中文: (可以|能)(把|将)这张卡(\d+)个超量素材取除(作为代替|代替)     → DESTROY_SUBSTITUTE_DETACH
中文: (可以|能)(作为代替|代替)(把|将)这张卡送去墓地    → DESTROY_SUBSTITUTE_SEND_SELF
中文: (可以|能)(作为代替|代替)(把|将)这张卡除外        → DESTROY_SUBSTITUTE_BANISH_SELF

# 代破效果特殊处理：spell_speed强制=0，trigger_condition不按ON_DESTROYED处理，
# frequency=RESOURCE_BOUNDED，ICP使用destroy_substitute_score路径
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
# 等级相同
中文: 等级相同|相同等级       → RELATION_SAME_LEVEL
# 等级合计
中文: 等级合计(\d+)          → RELATION_LEVEL_SUM_EQ（value=数字）
中文: 等级合计(\d+)以上      → RELATION_LEVEL_SUM_GE（value=数字）
中文: 等级合计(\d+)以下      → RELATION_LEVEL_SUM_LE（value=数字）
```

# 常见字段后缀（需持续维护此规则库）：
中文: (.+)英雄$             → 候选字段名 = "{匹配组1}英雄"（如"至爱英雄 火焰翼侠"→"至爱英雄"，需排除"元素英雄"等已知字段）
中文: (.+)龙$               → 候选字段名 = "{匹配组1}龙"
中文: (.+)骑士$             → 候选字段名 = "{匹配组1}骑士"
中文: (.+)魔术师$           → 候选字段名 = "{匹配组1}魔术师"
中文: (.+)机人$             → 候选字段名 = "{匹配组1}机人"
