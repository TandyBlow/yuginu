"""Chinese answer rendering from structured R24 results (no LLM)."""
from experiments.circular_v2.r23 import identity as ID

ACTION_ZH = {"normal_summon": "通常召唤", "tribute_summon": "解放召唤",
             "extra_summon": "额外卡组召唤", "set_trap": "盖放陷阱",
             "activate_place": "放置魔陷", "activate": "发动效果",
             "trigger": "发动触发效果", "skip_pending": "放弃触发"}
USE_ZH = {
    "independent_starter": "独立初动", "indirect_starter": "间接初动",
    "provides_field": "提供场上怪兽", "provides_material": "作为素材",
    "provides_search": "检索", "provides_hand_cost": "作为手牌代价",
    "provides_specific_cost": "作为特定身份代价",
    "provides_activation_condition": "满足发动条件",
    "provides_reveal": "展示/观看", "provides_grave_resource": "墓地资源",
    "provides_extra_normal": "追加通召", "protects_other_resources": "保护资源",
    "provides_terminal": "提供终端干扰", "provides_support": "辅助支持",
    "backup_starter": "备用初动", "followup": "后续可用",
    "unused_but_useful": "未使用但有用", "no_legal_use_found": "未找到合法用途",
    "blocked_by_conflict": "被冲突阻塞", "restricts": "带来限制"}
CONFLICT_ZH = {
    "normal_summon_contention": "通召权竞争：多张卡都要消耗通常召唤权",
    "extra_normal_contention": "额外通召竞争：通召名额不足",
    "hopt_contention": "同名/同效果一回合一次冲突",
    "deck_search_target_exhaustion": "卡组检索目标不足或不存在",
    "deck_ss_target_exhaustion": "卡组特召目标不足或不存在",
    "grave_target_contention": "墓地目标竞争",
    "extra_deck_monster_contention": "额外卡组同名怪兽竞争",
    "same_entity_repeated_as_material": "同一实体被多个动作重复消耗",
    "zone_occupation": "区域占用冲突",
    "empty_field_condition_conflict": "空场条件冲突：先上怪会卡住空场效果",
    "attribute_race_lock_conflict": "属性/种族限制冲突",
    "extra_deck_restriction_conflict": "额外卡组自肃冲突",
    "activation_order_conflict": "发动顺序冲突：A→B 合法但 B→A 不合法",
    "insufficient_hand_cost": "手牌代价不足",
    "specific_identity_cost_insufficiency": "特定身份代价不足",
    "same_card_as_cost_and_retained_resource":
        "同一张卡既要当代价又要保留",
}
ZONE_ZH = {"hand": "手牌", "mzone": "主怪兽区", "emz": "额外怪兽区",
           "szone": "魔陷区", "fzone": "场地", "pzone": "灵摆区",
           "grave": "墓地", "removed": "除外", "deck": "卡组",
           "extra": "额外卡组"}


def name_of(cid):
    try:
        return ID.name(int(cid)) if cid else "?"
    except Exception:
        return str(cid)


def action_zh(act):
    t = act.get("type")
    base = ACTION_ZH.get(t, t)
    cid = act.get("cid")
    nm = name_of(cid)
    eid = act.get("eid")
    if t in ("activate", "trigger") and eid:
        base += "%s 的 %s" % (nm, eid)
    elif t == "extra_summon":
        mats = ",".join(act.get("materials") or ())
        base += "%s（素材 uid：%s）" % (nm, mats)
    elif t == "tribute_summon":
        base += "%s" % nm
    elif t == "skip_pending":
        return base
    elif nm and nm != "?":
        base += " %s" % nm
    return base


def diff_zh(diff):
    parts = []
    for m in diff.get("moved") or ():
        parts.append("%s→%s" % (ZONE_ZH.get(m.get("from"), m.get("from")),
                                ZONE_ZH.get(m.get("to"), m.get("to"))))
    for c, d in (diff.get("deck_delta") or {}).items():
        if d < 0:
            parts.append("卡组-%d×%s" % (-d, name_of(c)))
    if diff.get("normal_used_delta"):
        parts.append("通常召唤权-%d" % diff["normal_used_delta"])
    if diff.get("extra_normal_delta"):
        parts.append("额外通召+%d" % diff["extra_normal_delta"])
    for lk in diff.get("locks_added") or ():
        parts.append("自肃:%s" % lk)
    for hk in diff.get("hopt_added") or ():
        parts.append("HOPT:%s" % hk)
    return "；".join(parts) if parts else "无变化"


def steps_zh(trace):
    out = []
    for i, st in enumerate(trace or ()):
        act = st.get("action") or {}
        out.append("%d. %s（%s）" % (i + 1, action_zh(act),
                                    diff_zh(st.get("diff") or {})))
    return out


def usage_lines_zh(entities):
    lines = []
    for e in entities or ():
        tags = [USE_ZH.get(t, t) for t in e.get("uses") or ()]
        lines.append("- %s：%s" % (e.get("name"), "、".join(tags) or "无"))
    return lines


def hand_answer_zh(p):
    lines = ["手牌：%s" % "、".join(p.get("hand_names") or ()), ""]
    if p.get("duplicate_note"):
        lines.append(p["duplicate_note"])
    if p.get("best_steps"):
        lines.append("最佳可执行方案：")
        lines += ["  " + x for x in p["best_steps"]]
    else:
        lines.append("没有找到可执行方案（搜索深度/预算内）。")
    if p.get("outcome_summary"):
        lines.append("结果摘要：%s" % p["outcome_summary"])
    lines.append("")
    lines.append("资源冲突：")
    cs = p.get("conflicts") or []
    if not cs:
        lines.append("- 未发现类型化冲突")
    for c in cs:
        lines.append("- %s；可重排规避=%s；真实不兼容=%s" % (
            CONFLICT_ZH.get(c.get("type"), c.get("type")),
            c.get("avoidable_by_reorder"), c.get("genuine_incompatibility")))
    lines.append("")
    lines.append("每张初始卡用途：")
    lines += usage_lines_zh(p.get("usage"))
    if p.get("engine_evidence"):
        lines.append("")
        lines.append("真实引擎证据：")
        for ev in p["engine_evidence"]:
            lines.append("- %s：%s 级，V5 命中=%s，分歧=%s" % (
                ev.get("label"), ev.get("level"), ev.get("v5_hits"),
                ev.get("divergence")))
    if p.get("unknown"):
        lines.append("")
        lines.append("未知/未建模：%s" % "；".join(p["unknown"]))
    return "\n".join(lines)


def diff_answer_zh(label_a, a, label_b, b):
    return ("对比 %s → %s：能力数 %s → %s，干扰 %s → %s，场面怪兽 %s → %s；"
            "可执行=%s → %s" % (
                label_a, label_b, a.get("cap_count"), b.get("cap_count"),
                a.get("terminal"), b.get("terminal"),
                a.get("field_count"), b.get("field_count"),
                a.get("effective"), b.get("effective")))
