# combo.md（由 split_framework.py 从 ygo_card_scoring_framework.md 拆出）

> 来源：原文档对应章节。编号修复见各 Task。

## 目录

- [八、Combo 发现机制（因果图搜索）](#八combo-发现机制因果图搜索)
  - [8.1 因果图构建](#81-因果图构建)
  - [8.2 状态空间搜索](#82-状态空间搜索)
  - [8.3 Combo 评分](#83-combo-评分)
- [十、完整算法流程（伪代码）](#十完整算法流程伪代码)
- [补充 3：§8 Combo发现机制完整实现 (IMPL)](#补充-38-combo发现机制完整实现-impl)
  - [3.1 状态转移函数](#31-状态转移函数)
  - [3.2 BFS Combo搜索](#32-bfs-combo搜索)
  - [3.3 终场判定与路径一致性](#33-终场判定与路径一致性)
  - [3.4 Combo结果回补SYN](#34-combo结果回补syn)
- [补充 15：完整算法流程修正版（含迭代收敛） (IMPL)](#补充-15完整算法流程修正版含迭代收敛-impl)

## 八、Combo 发现机制（因果图搜索）

### 8.1 因果图构建

对每张卡 A 提取：
- `Input(A)` = {召唤条件, 发动条件, 费用需求} 的量化表示
- `Output(A)` = {特召了什么, 检索了什么, 送墓了什么, 堆了什么}

若 `Output(A)` 满足 `Input(B)` 的某个要素 → 建立有向边 A→B。
> **【2026-08-02 真留白标注】**"满足"匹配谓词（精确相等/包含/阈值）未定义；代码 `synergy/combo_search/moves/_bfs.py` 未按 Input/Output 图建模，`generate_legal_moves` 直接从效果原子生成可行操作。本行是设计描述，非可机检规则。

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
   > **【2026-08-02 真留白标注】**"被检索卡能搜出来"判定未定义；代码 `combo_search/search.py:50` 只检查直接 Starter（`_has_starter_in_hand`），丢弃"可检索 Starter"分支。剪枝 #3 的"特定卡需求计数/非泛用卡定义"亦未实现。
2. 若某状态重复出现，停止扩展
3. 超过 3 张特定卡的需求（非泛用卡）→ 剪枝（不稳定 combo）

### 8.3 Combo 评分

对每条 viable combo 路径：

```
combo_score = path_consistency × end_board_quality

path_consistency = Π_{step}(probability of having required card at that step)
# 【2026-08-02 真留白标注】逐卡持有概率模型未实现：代码 `synergy/combo_search/scoring.py` 用
# handtrap-survival 模型替代（handtrap_interrupt_rate=0.30，step_survival=(1-0.30)^i）。
# 两模型无归一化衔接（框架 §8.3 vs 补充3 3.3 矛盾，代码以补充3 为准）。

end_board_quality = clamp(Σ_{card ∈ 场上怪兽区 ∪ 魔陷区}(该卡完整ICP × 0.3), 0, 10)
# Phase B 定案（2026-08-01，以代码为准）：遍历范围 = state.field + state.spell_trap_zone（含魔陷区）；
# 取该卡完整 calculate_icp（0~10 float，无 DP 子维度——该概念在 ICP 框架与代码中均不存在）；×0.3 折扣；clamp 到 [0,10]。
# "阻抗值"不进入质量公式——阻抗仅作为 is_end_board（≥2 有效阻抗）的终场判定闸门，不参与 end_board_score。
```

Combo 发现的结果会**回补**到 D₃（SYN）中：若 C 出现在高评分的 combo 路径中作为关键节点 → C 的 SYN 获得额外 bonus。

若 combo 搜索时间过长（> 1 秒），则跳过 combo 发现，仅使用 5.1~5.6 的静态分析。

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
    
    # Step 0.5: （2026-08-13 迁移删除）SUMMON_RULE 已为 ceffects[0] 声明原子，
    # parser 不再生成 row1 SUMMON_RULE 效果，此处过滤/清空原子不再需要。
    
    # Step 1: 提取原子效果
    atoms_C = extract_atoms(parsed_C)
    atoms_D = [extract_atoms(c) for c in parsed_D]
    
    # Step 2: 计算 D₁ (ICP)
    icp = calculate_icp(atoms_C, parsed_C)
    
    # Step 3: 计算 D₂ (ACC) —— Phase B 定案：P39-7 权重 + DDA 第四维度
    isd = calculate_isd(parsed_C, parsed_D)           # 4.1
    search_acc = calculate_searchability(parsed_C, parsed_D)  # 4.2（含 EDA 额外卡组检索逻辑）
    cond = calculate_conditions(parsed_C, parsed_D)   # 4.3
    dda = calculate_dda(parsed_C, parsed_D)           # 4.4 P39-7 新增（需求驱动可达性）
    acc = 0.30*isd + 0.30*search_acc + 0.20*cond + 0.20*dda
    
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
    """终场质量 = clamp(Σ_{场上怪兽区∪魔陷区}(完整ICP × 0.3), 0, 10)  # Phase B 定案：与 §8.3 统一，覆盖旧式"ICP_DP子维度 + 阻抗值"定义"""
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

> （Phase B 定案 2026-08-01：与 §8.3 冲突已裁决，以代码为准——终场质量 = clamp(Σ_{field ∪ 魔陷区}(完整ICP×0.3), 0, 10)；阻抗值不进入质量公式，仅作为 is_end_board ≥2 有效阻抗闸门，search.py `_count_disruption` 不参与 end_board_score）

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

> **2026-08-14 移除**：`combo_bonus_for_card` 不再被 `score_card` / `calculate_syn` 调用——combo 路径搜索已退出打分流程（§5.7 SYN 聚合不再含 combo_bonus）。`search_combos` / `ComboSearchResult` 整套保留为离线分析工具，不喂逐卡 SYN。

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
    - SYN单遍计算（"定点迭代收敛"从未启用：iterative.py 无调用者，2026-10-02 删除）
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
    
    # Step 1: （2026-08-13 迁移删除）SUMMON_RULE 已为 ceffects[0] 声明原子，不再有 row1 效果需过滤。
    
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
    
    # Step 3: 计算D₂ (ACC) —— Phase B 定案：P39-7 权重 + DDA 第四维度
    isd = calculate_isd(C, deck_D)
    search_acc = calculate_searchability(C, deck_D)
    cond = calculate_conditions(C, deck_D)
    dda = calculate_dda(C, deck_D)          # 4.4 P39-7 新增（需求驱动可达性）
    acc = 0.30 * isd + 0.30 * search_acc + 0.20 * cond + 0.20 * dda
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

