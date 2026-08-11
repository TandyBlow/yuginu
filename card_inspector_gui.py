#!/usr/bin/env python3
"""card_inspector_gui.py — 随机抽卡解析检视器

按钮 → 从 cards.cdb 随机抽一张卡 → segment_effects 全量解析 →
卡片信息 / 原始文本 / 效果解析 / 剥离产物 四块展示。

打包: pyinstaller --onefile --windowed --name card_inspector \
       --paths scorer --add-data "cards.cdb;." --add-data "strings.conf;." \
       card_inspector_gui.py
"""
import os
import sqlite3
import sys
from dataclasses import fields

BASE_DIR = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
SCORER_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scorer')
if os.path.isdir(SCORER_DIR) and SCORER_DIR not in sys.path:
    sys.path.insert(0, SCORER_DIR)

CDB_PATH = os.path.join(BASE_DIR, 'cards.cdb')
STRINGS_PATH = os.path.join(BASE_DIR, 'strings.conf')
TOKEN_BIT = 0x4000

from database.card_db import CardDatabase, TYPE_TUNER, TYPE_GEMINI, TYPE_SPIRIT, TYPE_FLIP, TYPE_TOON, TYPE_UNION, TYPE_TRAP_MONSTER
from parser.text_parser import segment_effects
from model.card import declaration_names, declaration_first_name, has_declaration, declaration_pairs, declaration_payload, material_requirement

_db = None


def _init_db():
    global _db
    if _db is None:
        _db = CardDatabase(CDB_PATH, STRINGS_PATH)


def _random_card_id() -> int:
    con = sqlite3.connect(CDB_PATH)
    try:
        row = con.execute(
            "SELECT id FROM datas WHERE NOT (type & ?) ORDER BY RANDOM() LIMIT 1",
            (TOKEN_BIT,),
        ).fetchone()
    finally:
        con.close()
    return row[0]


def _fmt_atoms(atoms) -> str:
    parts = []
    for a in atoms:
        q = f"×{a.quantity}" if getattr(a, 'quantity', 1) != 1 else ""
        parts.append(f"{a.type}(v={a.base_value}{q})")
    return ", ".join(parts) if parts else "（无原子）"


def _fmt_costs(costs) -> str:
    parts = []
    for c in costs:
        for f in fields(c):
            v = getattr(c, f.name)
            if v is None or v == "" or v == [] or v == {} or v is False or v == 0:
                continue
            parts.append(f"{f.name}={v}")
    return ", ".join(parts) if parts else "（无cost）"


def _fmt_effect(e, tag: str, idx: int) -> str:
    lines = [
        f"[{tag}{idx}] source={e.source or '-'} activation_source={e.activation_source.name if e.activation_source else '-'}",
        f"  触发: {e.trigger_condition.name if e.trigger_condition else '?'}"
        f"  timing={e.timing_word.name if e.timing_word else '?'}"
        f"  必发={e.is_mandatory} 快速效果={e.is_quick_effect} 咒速={e.spell_speed}",
        f"  频率: {e.frequency_restriction.name if e.frequency_restriction else '?'}"
        f"  targets={e.targets_how.name if e.targets_how else '?'}"
        f"  自锁={len(e.self_lock)}",
    ]
    if e.condition_text:
        lines.append(f"  条件: {e.condition_text[:80]}")
    if e.cost_text:
        lines.append(f"  cost文本: {e.cost_text[:80]}")
    if e.effect_text:
        lines.append(f"  原文: {e.effect_text[:120]}")
    lines.append(f"  原子: {_fmt_atoms(e.atoms)}")
    lines.append(f"  costs: {_fmt_costs(e.costs)}")
    return "\n".join(lines)


def _fmt_rule_obj(obj) -> str:
    """通用 dataclass 字段转文本（非默认值才显示）"""
    if obj is None:
        return "None"
    parts = []
    for f in fields(obj):
        v = getattr(obj, f.name)
        if v is None or v == "" or v == [] or v == {} or v is False or v == 0 or v == 1:
            continue
        parts.append(f"{f.name}={v}")
    return ", ".join(parts) if parts else "（全默认值）"


def digest_card(card) -> dict:
    """把一张卡解析后的全部数据格式化为 4 块文本。"""
    t = card.card_type
    mt = card.monster_type
    info = [
        f"名称: {card.name}",
        f"类型: {t.name if t else '-'} / {mt.name if mt else '-'}",
        f"属性: {next(iter(card.attribute), '') or '-'}  种族: {next(iter(card.race), '') or '-'}",
    ]
    if card.level:
        info.append(f"等级: {card.level}")
    if card.rank:
        info.append(f"阶级: {card.rank}")
    if card.link_rating:
        info.append(f"连接: {card.link_rating} {sorted(card.link_arrows) if card.link_arrows else ''}")
    if card.pendulum_scale:
        info.append(f"灵摆刻度: {card.pendulum_scale}")
    if card.card_type_name == 'MONSTER' and card.atk is not None:
        info.append(f"ATK: {card.atk}  DEF: {card.def_value if card.def_value is not None else '-'}")
    flags = []
    if card.card_type & TYPE_TUNER: flags.append('is_tuner')
    if card.card_type & TYPE_GEMINI: flags.append('is_gemini')
    if card.card_type & TYPE_SPIRIT: flags.append('is_spirit')
    if card.card_type & TYPE_FLIP: flags.append('is_flip')
    if card.card_type & TYPE_TOON: flags.append('is_toon')
    if card.card_type & TYPE_UNION: flags.append('is_union')
    if card.card_type & TYPE_TRAP_MONSTER: flags.append('is_trap_monster')
    if flags:
        info.append(f"标记: {', '.join(flags)}")
    if card.archetypes:
        info.append(f"字段: {', '.join(sorted(card.archetypes))}")
    _named_refs = declaration_names(card, "NAME_REFERENCE")
    if _named_refs:
        info.append(f"指名: {', '.join(sorted(_named_refs))}")
    _ritual_req = declaration_first_name(card, "RITUAL_SPELL_REQUIRED")
    if _ritual_req:
        info.append(f"仪式魔法: {_ritual_req}")

    raw = []
    if card.effect_text:
        raw.append("【effect_text】")
        raw.append(card.effect_text)
    if card.pendulum_effect:
        raw.append("\n【pendulum_effect】")
        raw.append(card.pendulum_effect)

    eff = []
    if card.effects:
        for i, e in enumerate(card.effects, 1):
            eff.append(_fmt_effect(e, "E", i))
    else:
        eff.append("（无怪兽效果——通常怪兽风味文本或解析为空）")
    if card.pendulum_effects:
        eff.append("")
        for i, e in enumerate(card.pendulum_effects, 1):
            eff.append(_fmt_effect(e, "P", i))

    rules = [
        f"material_requirement: {_fmt_rule_obj(material_requirement(card))}",
        f"cannot_be_normal_summoned: {has_declaration(card, 'CANNOT_NORMAL_SUMMON')}",
        f"cannot_be_special_summoned: {has_declaration(card, 'CANNOT_SPECIAL_SUMMON')}",
        f"frequency_restriction_source: {card.frequency_restriction_source or '-'}",
        f"summon_origin_requirement: {card.summon_origin_requirement.name if card.summon_origin_requirement else '-'}",
        f"equipment_cap: {dict(declaration_pairs(card, 'EQUIPMENT_CAP')) or '-'}",
        f"field_slot_limits: {dict(declaration_pairs(card, 'FIELD_SLOT_LIMIT')) or '-'}",
        f"conditional_self_destruct: {_fmt_rule_obj(declaration_payload(card, 'CONDITIONAL_SELF_DESTRUCT'))}",
        f"treated_as_name: {declaration_first_name(card, 'TREATED_AS_NAME') or '-'}",
        f"shared_opt_detected: {card.shared_opt_detected}  icp_aggregation_mode: {card.icp_aggregation_mode or '-'}",
    ]

    return {
        "info": "\n".join(info),
        "raw": "\n".join(raw) if raw else "（无文本）",
        "effects": "\n\n".join(eff),
        "rules": "\n".join(rules),
    }


def random_card_digest() -> dict:
    """随机抽卡 → 解析 → 格式化。无 GUI 依赖，可直接测试。"""
    _init_db()
    cid = _random_card_id()
    card = _db.get_card(cid)
    if card is None:
        raise RuntimeError(f"卡 {cid} 加载失败")
    card.effects = segment_effects(card)
    return {"id": cid, "name": card.name, "blocks": digest_card(card)}


# ================= GUI =================

def _build_gui():
    import tkinter as tk
    from tkinter.scrolledtext import ScrolledText

    root = tk.Tk()
    root.title("卡片解析检视器")
    root.geometry("980x780")

    top = tk.Frame(root)
    top.pack(fill=tk.X, padx=8, pady=6)

    def on_draw():
        try:
            d = random_card_digest()
        except Exception as exc:
            title_var.set(f"解析失败: {exc}")
            return
        title_var.set(f"[#{d['id']}] {d['name']}  —— 随机抽卡解析")
        for key in ("info", "raw", "effects", "rules"):
            boxes[key].delete("1.0", tk.END)
            boxes[key].insert("1.0", d["blocks"][key])

    tk.Button(top, text="随机抽一张卡", command=on_draw, padx=16, pady=4).pack(side=tk.LEFT)
    title_var = tk.StringVar(value="点击按钮随机抽卡")
    tk.Label(top, textvariable=title_var, anchor="w").pack(side=tk.LEFT, padx=12)

    sections = (
        ("卡片信息", "info", 3),
        ("原始文本", "raw", 5),
        ("效果解析（E=怪兽 / P=灵摆）", "effects", 10),
        ("剥离产物 / 规则字段", "rules", 5),
    )
    boxes = {}
    for label, key, height in sections:
        frame = tk.Frame(root)
        frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(4, 2))
        tk.Label(frame, text=label, anchor="w").pack(fill=tk.X)
        box = ScrolledText(frame, height=height, wrap=tk.WORD, font=("Consolas", 10))
        box.pack(fill=tk.BOTH, expand=True)
        boxes[key] = box

    root.mainloop()


if __name__ == "__main__":
    _build_gui()
