"""Chinese explanation renderer for finalized plans."""
from .naming import _name


def explain_zh(plan):
    lines = []
    lines.append("目标：%s 效果 %s" % (_name(plan["target_card"]),
                                       plan["target_effect"]))
    init = plan["initial"]
    lines.append("初始条件：")
    if init["hand"]:
        lines.append("  我方手卡：%s" % "、".join(
            "%s" % h["name"] for h in init["hand"]))
    for key, label in (("our_mzone", "我方怪兽区"), ("our_szone", "我方魔陷区"),
                       ("opp_mzone", "对方怪兽区"),
                       ("opp_szone", "对方魔陷区")):
        if init.get(key):
            parts = []
            for x in init[key]:
                tag = "盖放" if x.get("set") else ("表侧" if x.get(
                    "faceup", True) else "里侧")
                parts.append("%s[%s]" % (x.get("name"), tag))
            lines.append("  %s：%s" % (label, "、".join(parts)))
    if init.get("opp_hand_count"):
        lines.append("  对方手卡：%d 张（通用起手）" % init["opp_hand_count"])
    for a in plan.get("assumptions") or ():
        lines.append("  假设：%s" % a)
    for u in plan.get("unverified") or ():
        lines.append("  未验证条件：%s" % str(u)[:120])
    for o in plan.get("open_conditions") or ():
        lines.append("  未解决条件：%s" % str(o)[:120])
    lines.append("步骤：")
    by_turn = {}
    for st in plan["schedule"]:
        by_turn.setdefault(st["turn"], []).append(st)
    for turn in sorted(by_turn):
        lines.append("  第%d回合：" % turn)
        for st in by_turn[turn]:
            lines.append("    - %s" % _step_zh(st))
    if plan.get("chain"):
        parts = []
        for st in plan["chain"]:
            parts.append("CL%d %s" % (st.get("chain_pos") or 0,
                                      _name(st.get("card"))))
        lines.append("  连锁顺序：%s" % " -> ".join(parts))
    if plan.get("variables"):
        vs = ["%s=%s" % (v, _name(c)) for v, c in
              plan["variables"].items()]
        lines.append("对象绑定：%s" % "；".join(vs))
    return "\n".join(lines)


def _step_zh(st):
    op = st.get("op")
    nm = _name(st.get("card"))
    eff = st.get("effect_id")
    who = "对方" if st.get("actor") == "opp" else "我方"
    base = {
        "set_trap": "盖放 %s" % nm,
        "summon": "通常召唤 %s" % nm,
        "activate_card": "%s发动 %s（%s）" % (who, nm, eff),
        "activate_spell": "发动 %s（%s）" % (nm, eff),
        "trigger_effect": "%s触发效果 %s（%s）" % (who, nm, eff),
        "chain_activate": "%s连锁发动 %s（%s）" % (who, nm, eff),
    }.get(op, "%s %s" % (op, nm))
    if st.get("target"):
        base += " 目标=%s" % "、".join(t["name"] for t in st["target"])
    oc = []
    for o in st.get("outcomes") or ():
        if not isinstance(o, dict):
            continue
        if o.get("op") in ("control_change", "control_swap"):
            oc.append("控制权变化→对方")
        elif o.get("op") == "destroy":
            oc.append("破坏")
        elif o.get("op") == "event":
            oc.append("产生事件 %s(%s)" % (o.get("event"), o.get("actor")))
        elif o.get("op") == "special_summon_to_opponent":
            oc.append("在对方场上特殊召唤")
        elif o.get("op") == "capability" and o.get("name") in (
                "negate_activation", "negate_summon"):
            oc.append("无效能力[%s]" % o.get("name"))
        elif o.get("op") == "targets_card":
            oc.append("取对象")
        elif o.get("op") == "capability" and o.get("name") == "trap_same_turn":
            oc.append("当回合可发动陷阱")
    if oc:
        base += "→" + "；".join(oc)
    return base


