"""Chinese explanation renderers for R25.5 tactic records."""
from experiments.circular_v2.r251 import cards as C
from . import paths as P

OP_ZH = {"search": "从卡组加入手卡", "send_to_grave": "送去墓地",
         "summon_self": "自身特殊召唤", "summon_deck": "从卡组特殊召唤",
         "summon_from_hand": "从手卡特殊召唤", "revive": "墓地特殊召唤",
         "destroy": "破坏", "draw": "抽卡", "set_szone": "盖放魔陷",
         "normal_summon": "通常召唤", "discard_effect": "丢弃手卡",
         "to_deck": "返回卡组", "to_hand": "加入手卡", "banish": "除外",
         "release": "解放"}
EXT_ZH = {"opp_monster_effect_on_field": "对方场上有怪兽效果发动",
          "opp_add_to_hand": "对方以抽卡以外方式让手卡加入卡片",
          "opponent_turn": "对方回合限定",
          "opp_field_card": "对方场上存在指定怪兽"}


def card_zh(cid):
    return "%s(%d)" % (P.name(int(cid)), int(cid))


def cards_zh(cids):
    return "、".join(card_zh(c) for c in cids or ())


def plan_lines(plan):
    lines = []
    for i, s in enumerate(plan.get("steps") or ()):
        cid = int(s.get("card"))
        op = s.get("op")
        verb = {"normal_summon": "通常召唤", "activate": "发动效果",
                "trigger": "触发效果"}.get(op, op or "")
        parts = [cards_zh([cid])]
        for c in s.get("costs") or ():
            parts.append("支付 " + cards_zh([c["cid"]]))
        for t in s.get("targets") or ():
            parts.append("对象 " + cards_zh([t]))
        for t in s.get("search") or ():
            parts.append("卡组选择 " + cards_zh([t]))
        for t in s.get("discard") or ():
            parts.append("丢弃1张手卡" if not t else "丢弃 " + cards_zh([t]))
        lines.append("%d. %s：%s" % (i + 1, verb, "，".join(parts)))
    return lines


def tactic_zh(tac):
    meta = tac.get("meta") or {}
    plan = meta.get("plan") or tac.get("A", {}).get("steps") and {
        "steps": tac["A"]["steps"]}
    eng = tac.get("engine") or {}
    lines = []
    lines.append("卡牌：%s" % cards_zh(tac.get("cards") or []))
    lines.append("起手需求：%s" % (
        cards_zh([h.get("cid") for h in tac.get("H") or []
                  if h.get("cid")]) or "无"))
    req_main = meta.get("required_main") or {}
    lines.append("主卡组构成需求：%s" % (
        "、".join("%s×%s" % (card_zh(int(k)), v)
                 for k, v in sorted(req_main.items(), key=lambda x: int(x[0])))
        or "无"))
    req_extra = meta.get("required_extra") or {}
    lines.append("额外卡组需求：%s" % (
        "、".join("%s×%s" % (card_zh(int(k)), v)
                 for k, v in sorted(req_extra.items(), key=lambda x: int(x[0])))
        or "无"))
    if plan:
        lines.append("合法步骤：")
        lines.extend("  " + x for x in plan_lines(plan))
    outputs = (tac.get("O") or {}).get("outputs") or []
    if outputs:
        lines.append("收益：%s" % "、".join(
            "%s→%s" % (OP_ZH.get(o.get("op"), o.get("op")),
                       cards_zh([o.get("target")]) if o.get("target")
                       else "抽卡") for o in outputs))
    ext = tac.get("X") or []
    if ext:
        lines.append("外部依赖：%s" % "、".join(
            EXT_ZH.get(e.get("kind") if isinstance(e, dict) else str(e),
                       str(e)) for e in ext))
    cf = tac.get("counterfactual") or {}
    if cf:
        rem = cf.get("removal") or {}
        if rem.get("tests"):
            lines.append("反事实移除测试：%s" % "、".join(
                "%s移除后%s" % (card_zh(t["cid"]),
                                "失败" if t.get("counterfactual_fails")
                                else "仍通过")
                for t in rem["tests"]))
    if eng:
        lines.append("引擎证据：%s；检查=%s；未结束步骤=%s" % (
            "通过" if eng.get("checks_all") else
            ("已执行" if eng.get("executed") else "失败"),
            eng.get("checks"), eng.get("unclosed_steps")))
    return "\n".join(lines)


def tactic_brief(tac):
    meta = tac.get("meta") or {}
    plan = meta.get("plan") or {}
    if not plan and tac.get("A"):
        plan = {"steps": tac["A"].get("steps")}
    return {
        "id": tac.get("id"), "cards": [card_zh(c) for c in tac.get("cards")
                                       or []],
        "level": tac.get("level"), "status": tac.get("status"),
        "steps": plan_lines(plan),
        "payoff": [o.get("label") for o in (tac.get("O") or {}).get(
            "outputs") or []],
        "external": tac.get("X"),
        "required_main": meta.get("required_main"),
        "required_extra": meta.get("required_extra"),
        "engine_verified": bool((tac.get("engine") or {}).get("checks_all")),
        "incremental": meta.get("host_incremental"),
    }
