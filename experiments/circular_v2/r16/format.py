"""Chinese readable action rendering for real engine routes."""

PREFIX_ZH = {
    "to_bp": "进入战斗阶段", "to_ep": "结束阶段/回合", "to_m2": "进入主要阶段2",
    "attack": "宣言攻击", "chain": "发动连锁", "no_chain": "放弃连锁",
    "activate": "发动效果", "summon": "通常召唤", "spsummon": "特殊召唤",
    "mset": "盖放怪兽", "sset": "盖放魔陷", "reposition": "变更表示形式",
    "select": "选择卡片", "tribute": "解放", "place": "选择位置",
    "position": "选择表示形式", "option": "选择选项",
    "unselect": "选择卡片", "yes": "确认", "no": "拒绝",
}


def action_zh(entry, self_player=None):
    label = entry.get("label", "")
    pref = label.split(":", 1)[0]
    who = ""
    if self_player is not None and entry.get("player") is not None:
        who = "我方" if entry["player"] == self_player else "对方"
    text = PREFIX_ZH.get(pref, pref)
    if pref in ("yes", "no"):
        return f"{who}{text}"
    return f"{who}{text} {label}"


def route_zh(route, self_player=None):
    out, pass_n = [], 0

    def flush():
        nonlocal pass_n
        if pass_n:
            out.append(f"连续放弃连锁 x{pass_n}")
            pass_n = 0
    for e in route:
        label = e.get("label", "")
        if label == "no_chain":
            pass_n += 1
            continue
        flush()
        out.append(action_zh(e, self_player))
    flush()
    return out
