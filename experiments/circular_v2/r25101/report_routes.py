"""Report parts: route model/optimizer, endpoint, package, interference."""
import json

from experiments.circular_v2.r25101 import paths as P

def _load(name, default=None):
    p = P.OUT / name
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default

def _first_mismatch(ev):
    for a in ev.get("attempts") or ():
        m = a.get("mismatch")
        if m:
            return "%s step=%s available=%s" % (
                m.get("reason"), m.get("step"), m.get("available"))
    return ev.get("failure") or "unknown"

def route_model():
    opt = _load("optimize_r2510-2ff7ebb1cbe0.json", {}) or {}
    out = ["# 路线优化数学模型（P5–P8）", "",
           "## P=(H,D,X,C,A,O,L,R)", "",
           "- H 起手需求：`opening_requirements`（槽位、类型过滤、固定卡、是否消耗）",
           "- D 主卡组件：`deck_req`；X 额外组件：`extra_req`；C 动作序列：`steps`",
           "- A 终场能力：`capability_predicates`；O 终场区域：`final_zones`",
           "- L 限制：`locks`；R 资源向量：`resource_vector`（opening_slots / typed_slots / normal_used / deck_component_cards / extra_component_distinct / lock_count / hand_remaining / field_count / grave_count 等）",
           "", "## 支配与不可比较", "",
           "- 严格支配：Q 的能力谓词集合 ⊇ P 的集合，且所有资源轴不差、至少一轴更好（`route_model.dominates`）。",
           "- 无加权总分；所有 Pareto 非支配路线全部保留（`route_model.pareto_front`）。",
           "- 路线等价级别 E0–E5 定义见 `route_model.equivalence_level`；E4 需真实引擎干扰探测。",
           "", "## 后向需求与替换", "",
           "- `dependency.replacement_plan` 提取检索实体、过滤条件、下游角色（通常召唤/连接素材/融合素材/代价/目标）。",
           "- `route_match.replay` 支持前缀替换 + 后缀重连、跳过已满足的通常召唤、按原后缀目标缩小候选分支。",
           "- 引擎验证 `verify.verify_route` 对每条候选路线独立重放；失败状态 `ENGINE_REJECTED`。",
           "", "## 本次优化运行", "",
           "```json", json.dumps({
               "route_id": opt.get("route_id"), "status": opt.get("status"),
               "candidate_count": opt.get("candidate_count"),
               "n_route_successes": opt.get("n_route_successes"),
               "n_verified": opt.get("n_verified"),
               "seconds": opt.get("seconds"),
               "orig_resources": opt.get("orig_resources"),
               "plan": {k: (opt.get("plan") or {}).get(k) for k in
                        ("ok", "search_step", "entity", "roles",
                         "search_filter")},
           }, ensure_ascii=False, indent=1)[:2500], "```"]
    return "\n".join(out) + "\n"

def route_experiment():
    opt = _load("optimize_r2510-2ff7ebb1cbe0.json", {}) or {}
    out = ["# 路线替换实验（P7 A–K）", "",
           "输入：`r2510-2ff7ebb1cbe0`；不预设替换怪兽，候选来自检索过滤器全集：",
           "- 候选数：%s；路线成功：%s；引擎验证：%s；耗时：%ss" % (
               opt.get("candidate_count"), opt.get("n_route_successes"),
               opt.get("n_verified"), opt.get("seconds")),
           "", "| 实验 | 目标 | 已验证 | 引擎拒绝 |", "|---|---|---|---|"]
    for e, v in sorted((opt.get("experiments") or {}).items()):
        out.append("| %s | %s | %s | %s |" % (
            e, v.get("goal"), v.get("verified_count"),
            v.get("engine_rejected_count")))
    out += ["", "## 各实验前几条路线", ""]
    for e, v in sorted((opt.get("experiments") or {}).items()):
        for r in (v.get("routes") or [])[:2]:
            out.append("- %s `%s` open=%s normal=%s better=%s worse=%s eq=%s" % (
                e, r.get("route_id"), r.get("opening_slots"),
                r.get("normal_used"), r.get("axes_better"),
                r.get("axes_worse"), (r.get("equivalence") or {}).get("level")))
    out += ["", "## 引擎拒绝的抽象成功替换", ""]
    seen = set()
    for v in (opt.get("verified") or []):
        if v.get("status") == "ENGINE_REJECTED":
            rid = v.get("route_id")
            if rid in seen:
                continue
            seen.add(rid)
            mism = _first_mismatch(v.get("engine_verify") or {})
            st0 = (v.get("steps") or [{}])[0]
            out.append("- `%s` candidate=%s(%s) search=%s mismatch=%s" % (
                rid, v.get("_candidate"),
                (st0.get("search_names") or [None])[0],
                st0.get("search"), mism))
    out += ["", "拒绝根因（人工核对）：以上候选均为灵摆怪兽"
                "（29251488/22617205/57624336/30432463）。灵摆怪兽从场上"
                "作为融合/连接素材送墓时进入额外卡组表侧，而非墓地；"
                "形式状态转换未建模该去向，后缀中依赖墓地的步骤在真实引擎"
                "不被提供（布幽②不在引擎动作列表）。这属于 `UNSUPPORTED` "
                "语义缺口在真实引擎中的暴露，不是随机失败。"]
    out += ["", "## 路里路线（1卡/无通召）", ""]
    for v in (opt.get("verified") or [])[:2]:
        out.append("- `%s` open=%s normal=%s zones=%s" % (
            v.get("route_id"), len(v.get("opening_requirements") or []),
            v.get("normal_used"), v.get("final_zones")))
    out += ["", "### 取舍", "",
            "- 路里替换魏丝：起手 2→1，通常召唤 True→False；终场 field/hand 相同。",
            "- 但路里路线失去墓地镇魂棺（被锻冶师③返回额外），原路线保留的 `grave:2463794` 缺失；",
            "  该差异使严格能力支配不成立，并影响红泪③对手回合与天国之乱①。",
            "- 实验 A/B/I/J/K 在当前 61 候选与同一后缀下未产生额外严格支配路线。"]
    return "\n".join(out) + "\n"

def endpoint():
    o = _load("continue_r2510-2ff7ebb1cbe0.json", {}) or {}
    l = _load("continue_lurrie.json", {}) or {}
    ans = _load("endpoint_answers.json", {}) or {}
    out = ["# 终场组件继续推导（P9）", "",
           "原路线 `%s`；路里路线 `%s`。" % (
               o.get("route_id"), l.get("route_id")), "",
           "## 真实引擎：天国之乱①", "",
           "| 路线 | 额外加入 | ok | executed | mismatch |",
           "|---|---|---|---|---|"]
    for tag, d in (("原路线", o), ("路里路线", l)):
        for p in d.get("engine_tian_fusion_probes") or ():
            out.append("| %s | %s | %s | %s | %s |" % (
                tag, p.get("extra_add"), p.get("ok"), p.get("executed"),
                str(p.get("mismatch"))[:160]))
    out += ["", "## 终场事实", ""]
    for tag, d in (("原路线", o), ("路里路线", l)):
        out.append("- **%s** 墓地=%s；形式模型当前动作=%s（过近似，引擎实测见上表）；"
                   "HOPT重置后形式动作=%s" % (
            tag, d.get("gy"), d.get("legal_now"),
            [x for x in d.get("legal_next_own_turn") or []
             if x.get("card") in (71593652, 19000848, 28143384)][:8]))
        out.append("- 对手回合动作=%s" % [
            (x.get("card"), x.get("effect"), x.get("kind"))
            for x in d.get("opponent_turn_actions") or []
            if x.get("card") in (28803166, 2463794, 19000848)])
    out += ["", "## 15 个问题", "", "| # | 问题 | 回答 |", "|---|---|---|"]
    for a in ans.get("answers") or ():
        out.append("| %s | %s | %s |" % (a.get("q"), a.get("ask"),
                                         str(a.get("answer")).replace("|",
                                                                       "/")))
    out += ["", "注意：形式模型当前把天国之乱①标为可发动，但真实引擎在额外卡组"
                "缺融合目标时拒绝（SELECT_IDLECMD 仅提供盖放）；以引擎结果为准，"
                "该差异记录为模型过近似。"]
    return "\n".join(out) + "\n"

def write():
    from experiments.circular_v2.r25101 import report_extras as RE
    P.ensure()
    files = {
        "ROUTE_OPTIMIZATION_MODEL.md": route_model(),
        "ROUTE_REPLACEMENT_EXPERIMENT.md": route_experiment(),
        "ENDPOINT_CONTINUATION.md": endpoint(),
        "PACKAGE_COMPARISON.md": RE.package(),
        "INTERFERENCE_COMPARISON.md": RE.interference(),
        "VIRTUAL_ORACLE.md": RE.virtual(),
    }
    for name, text in files.items():
        (P.OUT / name).write_text(text, encoding="utf-8")
    return sorted(files)
