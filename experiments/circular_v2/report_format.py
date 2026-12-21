"""Formatting helpers for the Chinese Markdown report."""
from .card_data import NINE_NAMES, DDCROW, MST
from .semantic_support import LABELS


def card_name(code):
    return NINE_NAMES.get(code, str(code))


def field(cards):
    parts = []
    for c in cards:
        s = f"{card_name(c['code'])}#{c.get('sequence', 0)}@{c.get('position', 0)}"
        if c.get("disabled"):
            s += "(disabled)"
        if c.get("overlays"):
            s += "[" + ",".join(card_name(x) for x in c["overlays"]) + "]"
        parts.append(s)
    return ", ".join(parts) or "空"


def event_label(e):
    key = (e.get("code"), e.get("desc_code"), e.get("desc_index"))
    if key in LABELS:
        return LABELS[key]
    if e.get("code") == DDCROW:
        return "D.D. 乌鸦效果"
    if e.get("code") == MST:
        return "旋风(MST)效果"
    return f"c{e.get('code')}/d{e.get('desc_code')}/{e.get('desc_index')}"


def interference(i):
    acts = [f"{event_label(a)}@L{a['location']}:{a['sequence']}"
            for a in i["opponent_activations"]]
    neg = [f"{n['kind']}({n.get('payload')})" for n in i["negated_events"]]
    return (
        f"对手手牌 {i['opponent_hand_before']}->{i['opponent_hand_after']}；"
        f"怪兽区 {i['opponent_mzone_before']}->{i['opponent_mzone_after']}；"
        f"魔陷区 {i['opponent_szone_before']}->{i['opponent_szone_after']}；"
        f"墓地 {i['opponent_grave_before']}->{i['opponent_grave_after']}；"
        f"对手连锁={acts or '无'}；无效事件={neg or '无'}"
    )
