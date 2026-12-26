"""Chinese decklist, tactic mapping and play explanations for R25.9 builds."""
from . import paths as P
from .builder_text import (OP_CN, REL_CN, _line_text, _name, _pct,  # noqa
                           _role_map)


def render(rec, core_tactics):
    name = rec["name"]
    mc, xc = rec["main_counts"], rec["extra_counts"]
    m = rec.get("metrics") or {}
    lines = ["# %s" % name, "",
             "来源池: %s | 变体: %s | 种子: %s | 目标: %s" %
             (rec.get("pool"), rec.get("variant"), rec.get("seed"),
              rec.get("target")), ""]
    for note in rec.get("notes") or ():
        lines.append("> 说明: %s" % note)
    if rec.get("notes"):
        lines.append("")
    roles = _role_map(rec, core_tactics)
    lines += ["## 主卡组 (%d 张)" % sum(mc.values()), ""]
    for cid, n in sorted(mc.items(), key=lambda kv: (-kv[1], int(kv[0]))):
        r = " / ".join(roles.get(int(cid), ["支援/填充(未直接引擎验证)"]))
        lines.append("%dx %s (%s) —— %s" % (n, _name(cid), cid, r))
    lines += ["", "## 额外卡组 (%d 张)" % sum(xc.values()), ""]
    if xc:
        for cid, n in sorted(xc.items(), key=lambda kv: (-kv[1], int(kv[0]))):
            lines.append("%dx %s (%s)" % (n, _name(cid), cid))
    else:
        lines.append("（未使用额外卡组）")
    lines += ["", "## 战术映射", ""]
    for t in core_tactics:
        st, oc = _line_text(t)
        lines.append("- %s | 起手: %s | 步骤: %s | 结果: %s | 证据: %s%s" % (
            t.get("id"),
            ",".join(_name(c) for c in
                     (t.get("plan") or {}).get("hand_init") or ()),
            st or "（额外召唤）", oc or "（见检查）", t.get("evidence"),
            " | 对手依赖: " + str((t.get("P") or {}).get("external"))
            if (t.get("P") or {}).get("external") else ""))
    lines += ["", "## 为什么带这些组件", ""]
    lines.append("核心战术来自池内自动发现并通过真实引擎验证（S4/S5），"
                 "非人工预置组合。共选中 %d 条战术。" % len(core_tactics))
    for t in core_tactics:
        ext = (t.get("P") or {}).get("external")
        lines.append("- %s: 由 %s 发起，%s。" % (
            t.get("id"), _name(t.get("starter")),
            "依赖对手行为/外部条件 " + str(ext) if ext else "己方回合可独立完成"))
    pv = rec.get("pair_verification") or []
    if pv:
        lines.append("组合关系（真实引擎验证）：")
        for r in pv:
            kinds = ",".join(REL_CN.get(k, k) for k in (r.get("kinds") or []))
            lines.append("- %s + %s: %s，结果=%s" % (
                r.get("pair", ["", ""])[0], r.get("pair", ["", ""])[1],
                kinds, "通过" if r.get("ok") else "未通过"))
    lines += ["", "## 数量依据（精确起手概率，无加权总分）", ""]
    lines.append("- 5卡起手能启动任一已验证战术: %s" % _pct(m.get("p_combo")))
    lines.append("- 起手可用单卡启动（1卡起手）: %s" % _pct(m.get("p_one_card")))
    lines.append("- 起手可启动两条以上路线: %s" % _pct(m.get("p_multi_line")))
    lines.append("- 起手有启动/延伸点（非纯卡手）: %s" %
                 _pct(m.get("p_has_starter_or_ext")))
    lines.append("- 起手完全卡手（无启动、无延伸、无手坑）: %s" %
                 _pct(m.get("p_brick")))
    lines.append("- 起手有可用手坑/泛用交互: %s" % _pct(m.get("p_utility")))
    lines.append("- 起手抽到重复 HOPT 件: %s" % _pct(m.get("p_dup_hopt")))
    co = rec.get("counts_optimization") or {}
    lines.append("- 计数枚举评估了 %s 组方案，保留 %d 组 Pareto 非支配解；"
                 "按“最大化启动率→最大化多路线→最小化卡手→最小化HOPT重复”选择。"
                 % (co.get("n_evaluated"), len(rec.get("pareto") or [])))
    lines.append("- 参与计数优化的牌: %s" % ", ".join(
        _name(c) for c in co.get("variable_cards") or []))
    pt = m.get("per_tactic") or []
    if pt:
        for row in pt:
            lines.append("- 单条路线起手可用率 %s: %s%s" % (
                row.get("tactic"), _pct(row.get("p_have")),
                "" if row.get("extra_ok") else "（额外不足）"))
    lines += ["", "## 代表性展开路线", ""]
    tv = rec.get("tactic_verification") or []
    for r in tv:
        t = next((x for x in core_tactics if x.get("id") == r.get("tactic_id")),
                 None)
        if t is None:
            continue
        st, oc = _line_text(t)
        lines.append("- %s [引擎=%s] 起手样本 %s: %s → %s" % (
            r.get("tactic_id"), "通过" if r.get("ok") else
            ("失败:" + str(r.get("mismatch") or r.get("error"))),
            ",".join(_name(c) for c in (r.get("hand") or [])), st, oc))
    for r in rec.get("pair_verification") or []:
        lines.append("- 双战术组合 %s [引擎=%s] 方式=%s 起手=%s" % (
            r.get("pair"), "通过" if r.get("ok") else "失败",
            r.get("kind"), ",".join(_name(c) for c in (r.get("hand") or []))))
    lines += ["", "## 自然起手分布（%d 个5卡样本）" %
              (rec.get("hand_classes") or {}).get("n_hands", 0), ""]
    for k, v in sorted(((rec.get("hand_classes") or {}).get("counts") or {}).items()):
        lines.append("- %s: %d (%.1f%%)" % (k, v, 100.0 * v /
                     max(1, (rec.get("hand_classes") or {}).get("n_hands", 1))))
    lines += ["", "## 抽到会卡手的牌 / 手牌与卡组冲突", ""]
    unv = rec.get("unverified_cards") or []
    lines.append("- 未直接参与已验证路线的牌（支援/填充）: %s" % (
        ", ".join("%s(%s)" % (_name(c), c) for c in unv) or "无"))
    ext_t = [t for t in core_tactics
             if (t.get("P") or {}).get("opponent_play_required")]
    if ext_t:
        lines.append("- 条件件（需对手行为才成立，单独抽到可能无用）: %s" %
                     ", ".join(sorted({_name(t.get("starter")) for t in ext_t})))
    lines.append("- 起手重复 HOPT 件概率: %s" % _pct(m.get("p_dup_hopt")))
    lines += ["", "## 对手干扰点与被断后备选", ""]
    for t in core_tactics:
        acts = [s for s in (t.get("plan") or {}).get("steps") or ()
                if s.get("op") in ("activate", "trigger")]
        if acts:
            lines.append("- %s 可被打断的发动/触发点: %s" % (
                t.get("id"), ", ".join("%s %s" %
                                       (OP_CN.get(s.get("op")), _name(s.get("card")))
                                       for s in acts)))
    if len(core_tactics) > 1:
        lines.append("- 备选路线：池内/卡组内另有 %d 条其他已验证战术可尝试"
                     % (len(core_tactics) - 1))
    else:
        lines.append("- 备选路线：当前核心仅 1 条已验证战术，被断后只能依赖抽牌")
    lines += ["", "## 相对单个组件的新能力", ""]
    ok_pairs = [r for r in (rec.get("pair_verification") or []) if r.get("ok")]
    if ok_pairs:
        for r in ok_pairs:
            lines.append("- %s 联合执行成功（%s），关系: %s；单独组件不具备该联合结果。"
                         % (r.get("pair"), r.get("kind"),
                            ",".join(REL_CN.get(k, k)
                                     for k in (r.get("kinds") or []))))
    else:
        lines.append("- 未观察到通过引擎验证的双战术新增能力；本卡组仅依赖单组件。")
    lines += ["", "## 未在真实引擎中验证的牌", ""]
    lines.append(", ".join("%s(%s)" % (_name(c), c) for c in unv) or "无")
    return "\n".join(lines) + "\n"


def write_build(rec, index, out_dir=None):
    d = out_dir or P.DECKS
    P.ensure(d)
    base = d / rec["name"]
    P.write_ydk(base.with_suffix(".ydk"), rec["deck"]["main"],
                rec["deck"]["extra"])
    core_tactics = rec.get("core_tactics") or []
    text = render(rec, core_tactics)
    P.write_text(base.with_suffix(".txt"), text)
    P.write_text(base.with_suffix(".md"), text)
    rec_json = {k: v for k, v in rec.items()
                if k not in ("engine_traces", "core_tactics")}
    P.write_json(base.with_suffix(".json"), rec_json)
    P.write_json(d / (rec["name"] + "_traces.json"),
                 rec.get("engine_traces") or {})
    P.write_json(d / (rec["name"] + "_tactics.json"),
                 core_tactics)
    return {"ydk": str(base.with_suffix(".ydk")),
            "txt": str(base.with_suffix(".txt")),
            "md": str(base.with_suffix(".md")),
            "json": str(base.with_suffix(".json")),
            "tactics": str(d / (rec["name"] + "_tactics.json")),
            "traces": str(d / (rec["name"] + "_traces.json"))}
