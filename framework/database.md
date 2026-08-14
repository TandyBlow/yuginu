# database.md（由 split_framework.py 从 ygo_card_scoring_framework.md 拆出）

> 来源：原文档对应章节。编号修复见各 Task。

> 本文件为权威常量/schema 集中区（由补充N合并，Phase B 将与主干表裁决去重）。

## 目录

- [补充附录：编码实现细节与系统性修复补丁](#补充附录编码实现细节与系统性修复补丁)
- [补充 1：cards.cdb 数据库 Schema 与加载 (GAP)](#补充-1cardscdb-数据库-schema-与加载-gap)
  - [1.1 表结构](#11-表结构)
  - [1.2 type 位掩码解码](#12-type-位掩码解码)
  - [1.3 ATK/DEF 特殊值处理](#13-atkdef-特殊值处理)
  - [1.4 CardDatabase 加载类](#14-carddatabase-加载类)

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
    str1 TEXT,                    -- 灵摆效果文本（标准库 schema）；⚠ 本项目实际 cards.cdb 为效果标签列（"特殊召唤"/"发动"等短词），0/370 灵摆卡含①-⑳编号→不可信，真源在 desc 内嵌段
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

