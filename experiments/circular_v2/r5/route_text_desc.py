"""Chinese descriptions for route labels, zone moves, and events."""

LOC = {1: "卡组", 2: "手卡", 4: "怪兽区", 8: "魔陷区", 16: "墓地",
       32: "除外区", 64: "额外卡组", 128: "超量素材", 256: "场地"}
REASONS = {0x1: "破坏", 0x2: "解放", 0x8: "素材", 0x10: "战斗", 0x40: "效果",
           0x80: "代价", 0x200000: "超量", 0x80000: "同调", 0x10000000: "连接",
           0x2000000: "抽卡"}


def _loc_name(v):
    return LOC.get(v, f"区域{v}")


def _code_in(part):
    return int(part[1:]) if part.startswith("c") and part[1:].isdigit() else None


def _card_refs(label):
    return [p for p in label.replace(":", ",").split(",")
            if p.startswith("c") and "@" in p]


def describe_label(label, names):
    if label is None:
        return ""
    parts = label.split(":")
    p0 = parts[0]
    if p0 in ("chain", "activate") and len(parts) >= 2:
        code = next((int(x[1:]) for x in parts
                     if x.startswith("c") and x[1:].isdigit()), None)
        desc = next((x[1:] for x in parts
                     if x.startswith("d") and x[1:].isdigit()), "")
        verb = "连锁发动" if p0 == "chain" else "发动"
        return f"{verb} {names.name(code) if code else '?'}（效果{desc}）"
    if p0 in ("summon", "spsummon", "mset", "sset", "reposition"):
        code = next((_code_in(x) for x in parts[1:] if _code_in(x)), None)
        words = {"summon": "通常召唤", "spsummon": "特殊召唤", "mset": "盖放怪兽",
                 "sset": "盖放魔法/陷阱", "reposition": "变更表示形式"}
        return f"{words[p0]} {names.name(code) if code else '?'}"
    if p0 in ("select", "select_sum"):
        refs = _card_refs(label)
        vals = []
        for r in refs:
            card, where = r.split("@", 1)
            vals.append(names.name(int(card[1:])) + f"（{where}）")
        return ("选择 " + "、".join(vals)) if vals else "选择无"
    if p0 == "unselect_pick":
        refs = _card_refs(label)
        return "取消选择 " + "、".join(names.name(int(r.split("@")[0][1:]))
                                     for r in refs)
    if p0 == "tribute":
        return "解放 " + "、".join(names.name(int(x[1:])) for x in parts[1:]
                                 if x.startswith("c") and x[1:].isdigit())
    if p0 == "place":
        return "放置到 " + (parts[1] if len(parts) > 1 else "?")
    if p0 == "position":
        return "表示形式 " + (parts[1] if len(parts) > 1 else "?")
    if p0 == "yes":
        return "确认/发动 " + (names.name(int(parts[1][1:]))
                            if len(parts) > 1 and _code_in(parts[1]) else label)
    if p0 == "no":
        return "取消/否 " + (names.name(int(parts[1][1:]))
                           if len(parts) > 1 and _code_in(parts[1]) else label)
    if p0 == "announce":
        return "宣言 " + (names.name(int(parts[1][1:])) if len(parts) > 1
                         and _code_in(parts[1]) else label)
    return {"no_chain": "放弃连锁", "to_ep": "结束主要阶段", "to_bp": "进入战斗阶段",
            "finish": "结束选择", "cancel": "取消", "option": "选择选项"}.get(p0, label)


def _zone_map(snap):
    out = {}
    for p in ("0", "1"):
        z = snap["zones"][p]
        for name in ("hand", "mzone", "szone", "grave", "removed", "extra", "fzone"):
            for c in z.get(name, ()):
                out[(p, name, c["fid"])] = c["code"]
                if name == "mzone":
                    for o in c.get("overlays", ()):
                        out[(p, "overlay", o["fid"])] = o["code"]
        for c in snap["deck_order"][int(p)]:
            out[(p, "deck", c["fid"])] = c["code"]
    return out


def _moves(before, after, names):
    out = []
    for key, code in after.items():
        if before.get(key) != code:
            out.append({"player": int(key[0]), "code": code,
                        "to": key[1], "from": None})
    for key, code in before.items():
        if key not in after:
            out.append({"player": int(key[0]), "code": code, "from": key[1],
                        "to": None})
    merged = {}
    for m in out:
        merged.setdefault((m["player"], m["code"]), []).append(m)
    res = []
    for (p, code), items in merged.items():
        srcs = [i["from"] for i in items if i["from"]]
        dsts = [i["to"] for i in items if i["to"]]
        res.append({"player": p, "code": code, "name": names.name(code),
                    "from": "/".join(srcs) or None, "to": "/".join(dsts) or None})
    return res


def _event_text(e, names):
    k = e["kind"]
    if k == "chain_activate":
        return f"{'我方' if e['controller'] == 0 else '对方'}发动 {names.name(e['code'])}"
    if k in ("summoning", "spsummoning"):
        return f"{'召唤' if k == 'summoning' else '特殊召唤'} {names.name(e['code'])}"
    if k == "move":
        reason = "/".join(v for bit, v in REASONS.items() if e["reason"] & bit) or "移动"
        return (f"{names.name(e['code'])}: {_loc_name(e['from']['location'])}→"
                f"{_loc_name(e['to']['location'])}（{reason}）")
    if k == "draw":
        return f"玩家{e['player']}抽 {e.get('count', 1)} 张"
    if k == "pay_lp":
        return f"玩家{e['player']}支付 {e.get('amount')} LP"
    if k == "set":
        return f"盖放 {names.name(e['code'])}"
    if k in ("chain_negated", "chain_disabled"):
        return "效果被无效/无效化"
    return None
