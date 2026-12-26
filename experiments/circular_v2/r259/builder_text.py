"""Chinese labels and line rendering helpers (split from builder_report)."""
from . import paths as P

REL_CN = {
    "A_supply": "资源供给", "B_cost_use": "cost 利用", "C_event": "事件利用",
    "D_identity": "身份复用", "E_route_switch": "路线切换",
    "F_dead_card": "废件利用", "G_lock_ok": "无自锁冲突",
    "G_lock_conflict": "自锁/通召冲突", "G_lock_orderable": "先B后A可规避锁定",
    "H_negative": "负面效果利用", "I_shared_extra": "共用额外",
    "J_utility_reuse": "泛用/手坑复用", "K_relay": "被断后接力",
}
OP_CN = {"activate": "发动", "trigger": "触发", "normal_summon": "通召",
         "xyz_summon": "超量召唤", "link_summon": "连接召唤",
         "synchro_summon": "同调召唤", "fusion_summon": "融合召唤",
         "contact_fusion": "接触融合", "search": "检索", "send_to_grave": "送墓",
         "summon_deck": "卡组特召", "summon_self": "自身特召",
         "revive": "墓地特召", "special_summon_other": "特召", "destroy": "破坏",
         "banish": "除外", "draw": "抽卡", "set_szone": "盖放", "discard": "丢弃",
         "normal_summon_out": "通召", "to_hand": "加入手牌"}


def _name(cid):
    return P.card_name(int(cid)) if cid is not None else "?"


def _role_map(rec, core_tactics):
    roles = {}
    for t in core_tactics:
        tid = t.get("id")
        for c in (t.get("plan") or {}).get("hand_init") or ():
            roles.setdefault(int(c), []).append("起手(%s)" % tid[-4:])
        for c in (t.get("slots_info") or {}).get("required_main") or {}:
            roles.setdefault(int(c), []).append("卡组需要(%s)" % tid[-4:])
        for c in (t.get("slots_info") or {}).get("required_extra") or {}:
            roles.setdefault(int(c), []).append("额外终端(%s)" % tid[-4:])
    return roles


def _line_text(t):
    plan = t.get("plan") or {}
    out = []
    for s in plan.get("steps") or ():
        op = OP_CN.get(s.get("op"), str(s.get("op")))
        card = _name(s.get("card")) if s.get("card") else ""
        eid = s.get("effect") or ""
        tg = s.get("targets") or []
        ms = s.get("materials") or []
        extra = ""
        if tg:
            extra = " 目标=" + ",".join(_name(x) for x in tg)
        if ms:
            extra += " 素材=" + ",".join(_name(x) for x in ms)
        out.append("%s %s%s%s" % (op, card, (" " + str(eid)) if eid else "",
                                   extra))
    oc = []
    for o in plan.get("outcomes") or ():
        for mv in o.get("moves") or ():
            if mv.get("target") is None:
                continue
            oc.append("%s %s(%s)" % (OP_CN.get(mv.get("op"), mv.get("op")),
                                     _name(mv["target"]), mv.get("from") or ""))
    return "; ".join(out), "; ".join(oc)


def _pct(x):
    return "%d%%" % round(float(x or 0) * 100)
