"""Condition tags from R23 effect semantics and clause text."""
from .rule_tables import _clause
def condition_tags(eff, desc):
    tags = set()
    if eff.get("trigger_like"):
        tags.add("trigger")
        if eff.get("trigger_subject_self"):
            tags.add("self_trigger")
        else:
            tags.add("event_trigger")
    if eff.get("kind") == "quick":
        tags.add("quick")
    if eff.get("mandatory"):
        tags.add("mandatory")
    for c in eff.get("conditions") or ():
        if c.get("kind") == "reaction_window":
            tags.add("window:" + str(c.get("reason") or ""))
        elif c.get("kind") == "trigger_event_filter":
            tags.add("trigger_filter")
    d = desc or ""
    cl = _clause(d)
    if "对方" in cl and "自己" not in cl:
        tags.add("external_trigger")
    if "对方主要阶段" in cl and "自己" not in cl and "双方" not in cl:
        tags.add("opp_main_phase")
    if "对方回合" in cl and "自己" not in cl and "双方" not in cl:
        tags.add("opp_turn_only")
    if "对方" in d and "怪兽的效果" in d and "发动" in d and "场上" in d:
        tags.add("opp_monster_effect_on_field")
    if "对方" in d and "手卡" in d and "加入" in d and "抽卡以外" in d:
        tags.add("opp_add_to_hand_except_draw")
    if "对方把怪兽的效果" in d and "墓地" in d:
        tags.add("opp_grave_monster_effect")
    if "被送去墓地" in d or "送去墓地的场合" in d:
        tags.add("sent_to_grave")
    if "被除外" in d:
        tags.add("banished")
    if "作为" in d and "素材" in d:
        tags.add("used_as_material")
    if "对方主要阶段" in d or "对方回合" in d:
        tags.add("opponent_turn")
    return sorted(tags)


def exogenous(tags):
    return any(t in ("external_trigger", "opp_main_phase", "opp_turn_only",
                     "opp_monster_effect_on_field",
                     "opp_add_to_hand_except_draw", "opp_grave_monster_effect",
                     "window:chain") or t.startswith("window:")
               for t in tags)
