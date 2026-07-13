# 游戏王卡片量化评分框架 —— 补充与修复文档

> 本文档是对 `ygo_card_scoring_framework.md` 的系统性补充，填补了编码实现所需但原文中缺失、分散或不完整的关键部分。
> 每个补充项标注了对应原文的缺失类型：**GAP**（完全缺失）、**SCATTER**（分散需汇总）、**AMBIG**（有歧义需澄清）、**IMPL**（有设计但缺实现细节）。

---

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
