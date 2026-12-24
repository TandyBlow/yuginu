"""Frozen user acceptance cases and held-out cards; analyzer never reads them."""
from . import identity as ID
from . import roles as RL

# Expected families fixed before model comparison. Family names expand:
# starter -> any starter_*; extender -> any extender_*.
def _case(cid, deck, present=None, absent=None, note=""):
    return {"cid": int(cid), "deck": deck, "expected_present": present or [],
            "expected_absent": absent or [], "note": note}


USER_CASES = [
    {"id": "A", "label": "陀螺（疾行机人 贝陀螺集合体）", "cards": [
        _case(81275020, "speedroid", ["starter_direct"], ["brick_in_hand"],
              "手卡空场自跳并触发检索")]},
    {"id": "B", "label": "圆武（斩机 圆武）", "cards": [
        _case(36521307, "zhanji", ["starter_direct"], ["brick_in_hand"],
              "堆墓自身起跳并触发检索")]},
    {"id": "C", "label": "照魔师（冰结界的照魔师）", "cards": [
        _case(18319762, "icebarrier_built", ["starter_pseudo"],
              ["starter_direct"], "需要丢弃一张手卡")]},
    {"id": "D", "label": "镜魔师（冰结界的镜魔师）", "cards": [
        _case(9396662, "icebarrier_built", ["extender_pre"],
              ["starter_any"], "需要解放场上其他效果怪兽")]},
    {"id": "E", "label": "强欲之壶", "cards": [
        _case(55144522, "zhanji", ["plus_earner"],
              ["starter_any", "extender_any"], "纯抽牌不产生展开资源")]},
    {"id": "F", "label": "增援", "cards": [
        _case(32807846, "hero", ["starter_direct", "search_access"],
              ["brick_in_hand"], "检索战士族并依赖卡组目标")]},
    {"id": "G", "label": "愚蠢的埋葬", "cards": [
        _case(81439173, "hero", ["starter_indirect"],
              ["starter_direct"], "堆墓需墓地触发卡承接")]},
    {"id": "H", "label": "死者苏生", "cards": [
        _case(83764718, "zhanji", ["revive_utility"],
              ["starter_direct"], "空墓地不能发动")]},
    {"id": "I", "label": "篝火", "cards": [
        _case(85106525, "hero", ["search_access"],
              ["brick_in_hand"], "检索4星以下炎族；hero 无合法目标时仅条件检索")]},
    {"id": "J", "label": "征服斗魂 重型电子人", "cards": [
        _case(92895501, "vs", ["extender_post"],
              ["starter_direct"], "需场上有可回手的本家怪兽"),
        _case(9091064, "vs", ["starter_pseudo"],
              ["brick_in_hand"], "需展示另一张本家卡才能自跳；空手牌不可")]},
    {"id": "K", "label": "刻魔", "cards": [
        _case(35552985, "fiendsmith", ["starter_direct"], [],
              "赞圣一卡出衍生物连接镇魂棺"),
        _case(2463794, "fiendsmith", ["extender_post", "material_for_extra"],
              ["starter_any"], "镇魂棺需额外资源/场上载体"),
        _case(11464648, "fiendsmith", ["material_for_extra"], ["starter_any"],
              "额外融合怪兽不能从手卡直接起跳")]},
    {"id": "L", "label": "白银城", "cards": [
        _case(2511, "labrynth", ["utility"], ["starter_direct"],
              "狂时钟服务盖放回合发动"),
        _case(1225009, "labrynth", ["starter_any"], ["brick_in_hand"],
              "召唤检索本家"),
        _case(2347656, "labrynth", ["interaction"], ["starter_any"],
              "拉比林斯依赖陷阱与连锁")]},
    {"id": "M", "label": "旅鸟", "cards": [
        _case(18940725, "floowandereeze_built", ["starter_direct"], [],
              "通召检索并追加召唤"),
        _case(17827173, "floowandereeze_built", ["extender_post", "utility"],
              ["starter_direct"], "需除外区本家卡")]},
    {"id": "N", "label": "教导", "cards": [
        _case(60303688, "dogmatika", ["starter_direct"], [],
              "通召/额外存在时自跳并检索"),
        _case(1984618, "dogmatika", ["starter_direct"], [],
              "额外送墓加检索")]},
]

HELDOUT_CASES = [
    _case(14558127, "hero", ["interaction"], ["starter_any", "brick_in_hand"], "手坑"),
    _case(10045474, "labrynth", ["interaction"], ["starter_direct"], "泡影"),
    _case(97268402, "zhanji", ["interaction"], ["starter_any"], "遮蒙者"),
    _case(73642296, "zhanji", ["interaction"], ["starter_any"], "屋敷童"),
    _case(94145021, "floowandereeze_built", ["interaction"], ["starter_any"], "锁鸟"),
    _case(23434538, "zhanji", ["interaction"], ["starter_any"], "G"),
    _case(24224830, "zhanji", ["interaction"], ["starter_any"], "墓指"),
    _case(65681983, "zhanji", ["interaction"], ["starter_any"], "抹指"),
    _case(49238328, "zhanji", ["plus_earner"], ["starter_any"], "金满壶"),
    _case(84211599, "hero", ["search_access", "utility"], [], "谦虚壶"),
    _case(40044918, "hero", ["starter_any"], ["brick_in_hand"], "天空侠"),
    _case(50720316, "hero", ["search_access", "extender_post", "engine_piece"],
          ["starter_direct", "brick_in_hand"], "影雾女郎"),
    _case(9411399, "hero", ["extender_post", "engine_piece"],
          ["starter_direct", "brick_in_hand"], "魔性人"),
    _case(21143940, "hero", ["extender_post", "utility"], ["starter_direct"],
          "假面变化需场上英雄"),
    _case(59392529, "hero", ["engine_piece", "extender_post"],
          ["starter_direct"], "液态侠需墓地目标"),
    _case(17946349, "zhanji", ["engine_piece", "extender_post", "material_for_extra"],
          ["starter_direct"], "径武需墓地目标"),
    _case(16360142, "zhanji", ["extender_any"],
          ["starter_any"], "减武需场上怪兽"),
    _case(80965043, "zhanji", ["extender_any"],
          ["starter_any"], "加武需场上怪兽"),
    _case(85692042, "zhanji", ["material_for_extra", "engine_piece"], ["starter_any"],
          "块斩机额外超量"),
    _case(87804365, "zhanji", ["utility"], ["starter_direct"],
          "超阶乘需墓地与盖放"),
    _case(14025912, "zhanji", ["revive_utility", "extender_any"],
          ["starter_direct"], "方程式需墓地斩机"),
    _case(53932291, "speedroid", ["extender_any"],
          ["starter_direct"], "竹蜻蜓需风属性场上"),
    _case(53054833, "speedroid", ["engine_piece", "extender_post"],
          ["starter_direct"], "双球需墓地目标"),
    _case(88494899, "icebarrier_built", [], ["starter_direct"],
          "交灵师需对方场面差，本地模型无对手字段"),
    _case(23950192, "icebarrier_built", ["interaction"],
          ["starter_direct"], "术者持续限制"),
    _case(81275309, "icebarrier_built", ["interaction"],
          ["starter_direct"], "莱蓬持续效果"),
    _case(69680031, "dogmatika", ["extender_any", "interaction"],
          ["starter_direct"], "骑士需额外怪兽在场"),
    _case(80433039, "floowandereeze_built", ["utility", "extender_post", "engine_piece"],
          ["brick_in_hand"], "鸵鸟通召除外墓地"),
    _case(54334420, "floowandereeze_built", ["starter_any"],
          ["brick_in_hand"], "白头鹰通召检索上级"),
    _case(53212882, "floowandereeze_built", ["utility", "extender_post"],
          ["starter_direct"], "雪猫头鹰追加通召"),
]

_FAMILIES = {
    "starter_any": lambda k: k.startswith("starter"),
    "starter_direct": lambda k: k == "starter_direct",
    "starter_pseudo": lambda k: k == "starter_pseudo",
    "starter_indirect": lambda k: k == "starter_indirect",
    "extender_any": lambda k: k.startswith("extender"),
    "extender_pre": lambda k: k == "extender_pre",
    "extender_post": lambda k: k == "extender_post",
}


def _expand(family):
    fn = _FAMILIES.get(family)
    return fn or (lambda k, f=family: k == f)


def _match_expected(role_names, expected):
    return any(_expand(f)(k) for k in role_names for f in expected)


def check_card(cid, deck, expected_present, expected_absent, note="",
               depth=4, budget=260, choice_cap=4, model_output=None):
    r = model_output or RL.analyze_card(cid, deck, depth=depth, budget=budget,
                                        choice_cap=choice_cap)
    names = set((r.get("roles") or {}).keys())
    missing = [f for f in expected_present if not _match_expected(names, [f])]
    unexpected = [f for f in expected_absent if _match_expected(names, [f])]
    return {
        "card": int(cid), "name": ID.name(cid), "deck": deck,
        "expected_present": expected_present,
        "expected_absent": expected_absent, "note": note,
        "predicted_roles": {k: v.get("status")
                            for k, v in (r.get("roles") or {}).items()},
        "overall_status": r.get("overall_status"),
        "semantic_status": r.get("semantic_status"),
        "matched": not missing and not unexpected,
        "missing_expected": missing,
        "unexpected_roles": unexpected,
        "contexts_effective": {k: v.get("effective")
                               for k, v in (r.get("contexts") or {}).items()},
    }


def run_acceptance(depth=5, budget=350, choice_cap=4, model_outputs=None):
    rows = []
    for case in USER_CASES:
        for c in case["cards"]:
            mo = (model_outputs or {}).get(str(c["cid"]))
            row = check_card(c["cid"], c["deck"], c["expected_present"],
                             c["expected_absent"], c["note"], depth=depth,
                             budget=budget, choice_cap=choice_cap,
                             model_output=mo)
            row["case"] = case["id"]
            row["label"] = case["label"]
            rows.append(row)
    return rows


def run_heldout(depth=4, budget=260, choice_cap=4, model_outputs=None):
    rows = []
    for c in HELDOUT_CASES:
        mo = (model_outputs or {}).get(str(c["cid"]))
        rows.append(check_card(c["cid"], c["deck"], c["expected_present"],
                               c["expected_absent"], c["note"], depth=depth,
                               budget=budget, choice_cap=choice_cap,
                               model_output=mo))
    return rows


def summary(rows):
    total = len(rows)
    ok = sum(1 for r in rows if r["matched"])
    misses = [r for r in rows if r["missing_expected"]]
    unexpected = [r for r in rows if r["unexpected_roles"]]
    return {"total": total, "matched": ok,
            "match_rate": ok / total if total else 0.0,
            "assertion_total": sum(len(r["expected_present"]) +
                                   len(r["expected_absent"]) for r in rows),
            "miss_rows": len(misses), "unexpected_rows": len(unexpected),
            "multi_role_cards": sum(
                1 for r in rows if len(r["predicted_roles"]) > 1),
            "partial_or_conditional": sum(
                1 for r in rows if r["semantic_status"] != "ok" or
                any(v != "confirmed" for v in r["predicted_roles"].values()))}
