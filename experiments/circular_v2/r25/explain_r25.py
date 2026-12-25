"""Chinese explanation generated from structured R25 discovery results."""
from . import cap_cache as CC

KIND_ZH = {"negate": "康（无效）", "removal": "去除", "erase": "擦（效果无效化）",
           "grave_banish": "刨坟", "discard": "削手", "lock": "封锁",
           "protection": "保护", "recovery": "回收/资源", "direct_win": "特殊胜利",
           "burn": "烧血", "resource": "资源转换", "unknown": "未知"}
MODE_ZH = {"activate": "无效发动", "effect": "无效效果", "summon": "无效召唤"}
SCOPE_ZH = {"monster": "怪兽效果", "spell": "魔法", "trap": "陷阱",
            "spell_trap": "魔陷", "omni": "全能（三色）", "summon": "召唤"}
HARD_ZH = {"hard": "硬康（附带破坏/除外）", "soft": "软康（仅无效）"}
REM_ZH = {"destroy": "破坏", "banish": "除外", "send_grave": "送墓",
          "to_hand": "弹回手牌", "to_deck": "洗回卡组", "other_leave": "其他离场"}
STEP_ZH = {"normal_summon": "通常召唤", "hand_self_summon": "自身特召",
           "activate_spell": "发动魔法", "set_trap": "盖放陷阱",
           "generic_extra_summon": "额外卡组召唤（素材规则抽象）",
           "extra_link_summon": "连接召唤", "extra_xyz_summon": "超量召唤",
           "extra_synchro_summon": "同调召唤", "search_deck": "卡组检索",
           "summon_deck": "卡组特召", "revive_gy": "墓地复活",
           "place_from_deck": "从卡组放置魔陷",
           "send_deck_or_extra_to_grave": "从卡组/额外送墓"}


def _n(cid):
    if not cid:
        return "?"
    return CC.name(int(cid))


def _names(cids):
    return "、".join("%s(%s)" % (_n(c), c) for c in cids) if cids else "无"


def steps_zh(steps):
    out = []
    for i, s in enumerate(steps or ()):
        t = s.get("type")
        base = STEP_ZH.get(t, t)
        if t == "generic_extra_summon":
            out.append("%d. %s → %s（素材：%s）" % (
                i + 1, base, _n(s.get("target")),
                _names(s.get("materials"))))
        elif "cid" in s:
            out.append("%d. %s → %s" % (i + 1, base, _n(s.get("cid"))))
        else:
            out.append("%d. %s：%s → %s" % (
                i + 1, base, _n(s.get("source")), _n(s.get("target"))))
    return out


def board_zh(b):
    return {
        "field": _names(b.get("field_cids")),
        "backrow": _names(b.get("backrow_cids")),
        "grave": _names(b.get("grave_cids")),
        "hand": _names(b.get("hand_cids")),
        "counts": {
            "阻抗单位": b.get("field_impedance"),
            "康": b.get("field_negate"), "去除": b.get("field_removal"),
            "擦": b.get("field_erase"), "刨坟": b.get("field_grave_banish"),
            "削手效果": b.get("discard_units"),
            "削手牌数": b.get("discard_cards"),
            "封锁": b.get("lock_units"), "保护": b.get("protection_units"),
            "回收": b.get("recovery_units"),
            "特殊胜利": b.get("direct_win_units")},
    }


def answers(b, cons, providers, budget, mode_results, disabled, engine_pieces):
    c = cons or {}
    counts = board_zh(b)["counts"]
    cons_line = ("独立效果数 %s；共同可用 %s；时间顺序 %s；对手事件实现 %s；"
                 "实际结算 %s" % (
                     c.get("independent_effect_units"), c.get("co_usable"),
                     c.get("temporal"), c.get("opponent_realized"),
                     c.get("resolved"))) if c else "未构建约束场景（无阻抗）"
    dis = disabled or "无"
    return [
        {"q": "1. 当前终场是什么，有多少阻抗单位？",
         "a": "场上：%s；后场：%s；墓地：%s。场/后场阻抗单位 %s（康 %s、去除 %s、"
              "擦 %s、刨坟 %s），手牌干扰另计。" % (
                  _names(b.get("field_cids")), _names(b.get("backrow_cids")),
                  _names(b.get("grave_cids")), counts["阻抗单位"],
                  counts["康"], counts["去除"], counts["擦"], counts["刨坟"])},
        {"q": "2. 干扰类型、发动/效果无效、硬软康如何区分？",
         "a": "只按效果本体计数：一次发动无效并破坏/除外仍算 1 次阻抗；"
              "多目标送墓只记 1 次阻抗，并把目标数记在潜在卡数。当前：%s" %
              "；".join("%s=%s" % (k, v) for k, v in counts.items())},
        {"q": "3. 削手、封锁、保护、回收资源如何分别记录？",
         "a": "削手效果 %s 个/已知牌数 %s；封锁 %s；保护 %s；回收/资源 %s。"
              "这些不折算成阻抗次数。" % (
                  counts["削手效果"], counts["削手牌数"], counts["封锁"],
                  counts["保护"], counts["回收"])},
        {"q": "4. 共享材料/手牌代价/同名一回合一次/区域冲突如何处理？",
         "a": cons_line},
        {"q": "5. 哪些能力是当前可用，哪些依赖对手事件、素材或后续回合？",
         "a": "约束场景假设：%s。待对手事件触发的阻抗 %s 个；完整可用性还需要"
              "真实引擎逐步验证。" % (
                  "；".join((c.get("scenario") or {}).get("assumptions") or ())
                  or "无", b.get("pending_events_required"))},
        {"q": "6. 哪些卡是需求供给卡，哪些有真实引擎逐项证据？",
         "a": "需求供给卡：%s。引擎逐项样本：%s。注意这些是逐项证据，"
              "不等同于整套终场同时成立。" % (
                  _names(providers), "、".join(engine_pieces) or "无")},
        {"q": "7. 如果禁用一张关键卡，重新计算后的剩余能力是什么？",
         "a": "禁用：%s；当前重算阻抗 %s、约束共同可用 %s。" % (
                  dis, counts["阻抗单位"], c.get("co_usable"))},
        {"q": "8. 搜索是否穷尽？未达成时是预算、规则冲突还是未建模？",
         "a": "预算 %s，预算耗尽=%s，深度耗尽=%s。未建模项：%s。"
              "没有新结果不等于已证明不可达。" % (
                  budget.get("budget"), budget.get("budget_exhausted"),
                  budget.get("depth_exhausted"),
                  "；".join(b.get("assumptions") or ()) or "无")},
    ]
