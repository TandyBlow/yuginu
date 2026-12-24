"""Human-readable Chinese rendering of engine route entries."""
from . import paths
from . import v2_features as VF

PREFIX_ZH = {
    "no_chain": "不连锁", "yes": "是", "no": "否", "to_bp": "进入战斗阶段",
    "to_m2": "进入主要阶段2", "to_ep": "结束回合", "summon": "通常召唤",
    "activate": "发动效果", "spsummon": "特殊召唤", "sset": "盖放魔陷",
    "mset": "里侧守备盖放", "position": "变更表示形式", "attack": "攻击",
    "place": "放置", "select": "选择", "select_sum": "选择素材",
    "unselect_pick": "选择连接/融合素材", "finish": "完成", "cancel": "取消",
    "chain": "发动连锁", "option": "选择选项", "reposition": "变更位置",
    "to_hand": "加入手卡", "direct": "直接攻击",
}
PROMPT_ZH = {
    "SELECT_IDLECMD": "主要阶段行动", "SELECT_BATTLECMD": "战斗阶段行动",
    "SELECT_CARD": "选择卡片", "SELECT_CHAIN": "连锁选择",
    "SELECT_YESNO": "是否选择", "SELECT_EFFECTYN": "是否发动效果",
    "SELECT_PLACE": "选择位置", "SELECT_POSITION": "选择表示形式",
    "SELECT_UNSELECT_CARD": "选择/取消卡片", "SELECT_SUM": "选择素材",
    "SELECT_TRIBUTE": "选择解放", "SELECT_RELEASE": "选择解放",
    "SELECT_OPTION": "选择效果选项", "SELECT_ATTACK_TARGET": "选择攻击目标",
}


def _decode_label(label):
    if not label:
        return ""
    parts = label.split(":")
    out = PREFIX_ZH.get(parts[0], parts[0])
    extras = []
    for part in parts[1:]:
        if part.startswith("c") and part[1:].isdigit():
            code = int(part[1:])
            extras.append(f"{VF.card_label(code)}({code})")
        elif part.startswith("d") and part[1:].isdigit():
            continue
        elif part.startswith("i") and part[1:].isdigit():
            continue
        elif "@" in part:
            cell = part.split("@", 1)[1]
            extras.append(f"位置{cell}")
        elif part.replace("/", "").isdigit():
            extras.append(part)
    if extras:
        out += " " + ", ".join(extras)
    return out


def route_to_chinese(route, max_steps=None, player=1):
    lines = []
    items = route if max_steps is None else route[:max_steps]
    for i, ent in enumerate(items):
        pt = ent.get("pt", "")
        who = "我方" if ent.get("player") == player else "对方"
        label = ent.get("label", "")
        if label.startswith("select:c"):
            pass
        lines.append(f"{i + 1:03d}. [{who}] {PROMPT_ZH.get(pt, pt)}："
                     f"{_decode_label(label)}")
    return "\n".join(lines)


def write_route_text(route, path, header=""):
    text = header + ("\n" if header and not header.endswith("\n") else "")
    text += route_to_chinese(route) + "\n"
    p = paths.ensure(paths.OUT / "routes") / path
    p.write_text(text, encoding="utf-8")
    return p
