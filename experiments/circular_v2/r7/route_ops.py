"""Semantic route step definitions mapped to generic engine operations."""
from .core import card_name
from .route_errors import RouteStepError


def _execute_step(ex, step, cards):
    kind = step[0]
    args = step[1:]
    drv = ex.drv
    drv.semantic_step = ex.step_index
    drv.semantic_kind = kind
    if kind == "special_center":
        code = args[0]
        ex.expect("SELECT_IDLECMD", lambda l, p: l.startswith(f"spsummon:c{code}:"),
                  f"特殊召唤 {card_name(cards, code)}（自跳中央）")
        ex.position("表示形式")
        return {"kind": kind, "code": code, "policy": "center"}
    if kind == "search":
        code, target = args
        hit = ex.expect_label(
            lambda l, p: (p["name"] == "SELECT_IDLECMD" and
                          l.startswith(f"activate:c{code}:")) or
                         (p["name"] == "SELECT_EFFECTYN" and
                          l.startswith(f"yes:c{code}")),
            f"发动 {card_name(cards, code)} 检索效果")
        ex.pick_card(target, f"选择检索对象 {card_name(cards, target)}")
        return {"kind": kind, "actor": code, "target": target,
                "effect_label": hit["label"], "trigger_prompt": hit.get("_pt")}
    if kind == "normal":
        code = args[0]
        ex.expect("SELECT_IDLECMD", lambda l, p: l.startswith(f"summon:c{code}:"),
                  f"通常召唤 {card_name(cards, code)}")
        ex.place("any", "放置通常召唤怪兽")
        ex.position("通常召唤表示形式")
        return {"kind": kind, "code": code}
    if kind in ("synchro", "synchro_leave_center_free", "synchro_center"):
        target, mats = args[0], args[1]
        ex.expect("SELECT_IDLECMD", lambda l, p: l.startswith(f"spsummon:c{target}:"),
                  f"同调召唤 {card_name(cards, target)}")
        ex.select_materials(mats, f"同调素材 {mats}")
        policy = ("non_center" if kind == "synchro_leave_center_free" else
                  "center" if kind == "synchro_center" else "any")
        ex.place(policy, f"放置 {card_name(cards, target)}")
        ex.position("同调召唤表示形式")
        return {"kind": kind, "target": target, "materials": mats,
                "place_policy": policy}
    if kind == "revive_no_level_drop":
        actor, target = args
        hit = ex.expect("SELECT_IDLECMD", lambda l, p: l.startswith(f"activate:c{actor}:"),
                        f"发动 {card_name(cards, actor)} 复活效果")
        ex.pick_card(target, f"选择复活对象 {card_name(cards, target)}")
        ex.place("any", "放置复活怪兽")
        ex.position("复活怪兽表示形式")
        ex.yesno_no("放弃可选降星")
        return {"kind": kind, "actor": actor, "target": target,
                "effect_label": hit["label"]}
    if kind == "place_faceup":
        actor, target = args
        hit = ex.expect("SELECT_IDLECMD", lambda l, p: l.startswith(f"activate:c{actor}:"),
                        f"发动 {card_name(cards, actor)} 放置效果")
        ex.pick_card(target, f"选择放置对象 {card_name(cards, target)}")
        ex.place("szone", "放置魔陷")
        return {"kind": kind, "actor": actor, "target": target,
                "effect_label": hit["label"]}
    if kind == "send_summon_center_defense":
        actor, cost, target = args
        hit = ex.expect("SELECT_IDLECMD", lambda l, p: l.startswith(f"activate:c{actor}:"),
                        f"发动 {card_name(cards, actor)} 送墓特召效果")
        ex.pick_card(cost, f"支付代价 {card_name(cards, cost)}")
        ex.pick_card(target, f"从卡组特召 {card_name(cards, target)}")
        ex.place("center", "特召到中央怪兽区")
        return {"kind": kind, "actor": actor, "cost": cost, "target": target,
                "effect_label": hit["label"]}
    if kind == "summon_from_deck":
        trigger, target = args
        ex.effectyn_yes(trigger, f"{card_name(cards, trigger)} 触发效果")
        ex.pick_card(target, f"选择卡组特召对象 {card_name(cards, target)}")
        ex.place("any", "放置卡组特召怪兽")
        ex.position("卡组特召怪兽表示形式")
        return {"kind": kind, "trigger": trigger, "target": target}
    if kind == "send_revive":
        actor, cost, target = args
        hit = ex.expect("SELECT_IDLECMD", lambda l, p: l.startswith(f"activate:c{actor}:"),
                        f"发动 {card_name(cards, actor)} 复活效果")
        ex.pick_card(cost, f"支付代价 {card_name(cards, cost)}")
        ex.pick_card(target, f"选择复活对象 {card_name(cards, target)}")
        ex.place("any", "放置复活怪兽")
        ex.position("复活怪兽表示形式")
        return {"kind": kind, "actor": actor, "cost": cost, "target": target,
                "effect_label": hit["label"]}
    if kind == "level_plus_3_skip_optional_synchro":
        actor, target = args
        hit = ex.expect("SELECT_IDLECMD", lambda l, p: l.startswith(f"activate:c{actor}:"),
                        f"发动 {card_name(cards, actor)} 升星效果")
        ex.maybe("SELECT_CARD", lambda l, p: f"c{target}" in l, "选择升星目标")
        opt = ex.maybe("SELECT_YESNO", lambda l, p: l.startswith("no"),
                       "放弃效果附带的可选同调召唤")
        return {"kind": kind, "actor": actor, "target": target,
                "effect_label": hit["label"],
                "optional_synchro_prompt": opt is not None}
    if kind == "recover":
        code = args[0]
        ex.effectyn_yes(code, f"{card_name(cards, code)} 同调素材送墓回手")
        return {"kind": kind, "code": code}
    raise RouteStepError(f"unknown route op: {kind}", "route_description_missing_condition",
                         {"step": list(step)})
