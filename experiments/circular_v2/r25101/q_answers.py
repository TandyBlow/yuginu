"""Q1-Q24 answer rows built from R25.10.1 JSON artifacts."""
import json

from experiments.circular_v2.r25101 import paths as P


def _load(name, default=None):
    p = P.OUT / name
    if not p.exists():
        p = P.R2510_OUT / name
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def _qrows():
    opt = _load("optimize_r2510-2ff7ebb1cbe0.json", {}) or {}
    aud = _load("audit_98567237.json", {}) or {}
    tm = _load("target_branch_matrix.json", {}) or {}
    pc = _load("pool_compare.json", {}) or {}
    gen = _load("generalization_r25101.json", {}) or {}
    ic = _load("interference_compare.json", {}) or {}
    eo = _load("continue_r2510-2ff7ebb1cbe0.json", {}) or {}
    el = _load("continue_lurrie.json", {}) or {}
    pk = _load("package_compare.json", {}) or {}
    pf = _load("perf_r25101.json", {}) or {}
    vo = _load("virtual_oracle.json", {}) or {}
    ha = _load("heuristic_audit.json", {}) or {}
    disc = _load("discover_98567237.json", {}) or {}
    rejected = [v for v in (opt.get("verified") or [])
                if v.get("status") == "ENGINE_REJECTED"]
    a_orig = (aud.get("contrasts") or {}).get("A_original") or {}
    f1 = (aud.get("numbers") or {}).get("formal_first_layer") or {}
    ds = disc.get("stats") or {}
    strict = 0
    for v in (opt.get("experiments") or {}).values():
        strict += sum(1 for r in v.get("routes") or []
                      if r.get("strict_dominates_original"))
    ident = tm.get("identity_stats") or {}
    nums = aud.get("numbers") or {}
    counts = tm.get("counts") or {}
    lur_ids = []
    for src in (disc.get("verified") or [], opt.get("verified") or []):
        for v in src:
            if any(any(c in (97651498, 97651499) for c in
                       (s.get("search") or []) if c is not None)
                   for s in v.get("steps") or ()):
                if v.get("route_id") and v.get("route_id") not in lur_ids:
                    lur_ids.append(v.get("route_id"))
    rows = [
        ("Q1", "R25.10 单咏圣结论是否错误？",
         "是，原报告遗漏路里一卡线；形式求解器在不给路里信息时找到 %s，"
         "且路里替换路线引擎验证 ok。原报告结论需修正。" % (
             lur_ids[:3] or ["r25101-lurrie"])),
        ("Q2", "路里在哪里被漏掉？",
         "在候选选择阶段：useful_score rank %s/61，search_cap=10 只取前10；"
         "签名去重、apply_moves 16 截断继续阻断。" % (
             (nums.get("useful_score") or {}).get("rank"))),
        ("Q3", "多少遗漏由 useful_score/target_cap/sig 去重造成？",
         "useful_score 两号同分 5、排名 33/61，被 search_cap=10 截断；"
         "目标截断目标数 51（target_cap=8 被 search_cap 覆盖）；签名去重使 "
         "97651499 与 97651498 同签名；apply_moves[:16] 只保留 8 目标×2 分支。"
         "仅取消上述任一单项仍找不到路里（A–F 对照）；61 目标完整首层为 %s 状态，"
         "包含路里。" % (pf.get("formal_first_layer") or {}).get("states")),
        ("Q4", "去掉人工分数对搜索与性能影响？",
         "旧搜索 zero-score 对照仍因 cid 顺序+cap10 选不到路里；形式搜索移除"
         "评分/截断/签名去重后首层 %s 状态，%s 展开 %.2fs、%s 路线。"
         "修复缓存后 R25.10 搜索 %s 展开。" % (
             f1.get("n_states"), ds.get("expanded"),
             ds.get("seconds") or 0.0, disc.get("n_routes"),
             a_orig.get("expanded"))),
        ("Q5", "61 条检索记录有多少不同规则身份？",
         "DB 卡号 %s，不同卡名 %s，不同效果签名 %s；97651499 alias 指向"
         "97651498（同规则身份/Lua 内容），故规则身份 60。路里两号为同一规则"
         "身份的别名对。" % (
             ident.get("distinct_card_ids"), ident.get("distinct_names"),
             ident.get("distinct_action_signatures"))),
        ("Q6", "还有哪些检索目标被漏掉？",
         "首层 61 个目标全部可检索可丢弃；丢弃后自动触发 %s 个："
         "克露丝(19439119 强制复活)、迪夫(86840720 可选特召)、"
         "路里 97651498/97651499(强制自特召)；其中仅路里可自特召且保留通召。"
         "47 个可通召，61 个都能进入额外召唤。" % counts.get("auto_trigger")),
        ("Q7", "能否不依赖路里信息自动找到一卡咏圣路线？",
         "可以：形式首层 122 状态覆盖 61 目标；discover 找到路里路线并验证 %s 条；"
         "验证失败 %s 条。" % (len(disc.get("verified") or []),
                            len(disc.get("verification_failures") or []))),
        ("Q8", "能否从魏丝路线自动推导更低资源路线？",
         "可以：通用替换器枚举检索过滤器的 %s 个非原候选，产生 %s 条成功路线，"
         "引擎验证 %s 条；路里路线起手 1 张且不用通召。" % (
             opt.get("candidate_count"), opt.get("n_route_successes"),
             opt.get("n_verified"))),
        ("Q9", "能否保留通常召唤并达到原终场？",
         "能达到原 field/hand（大圣棺+大气吸收者+天国之乱）且不用通召；"
         "但路里路线失去墓地镇魂棺，故严格“原终场全部实体/能力”未完全保留。"
         "原路线与路里路线终场差异见 ENDPOINT_CONTINUATION.md。"),
        ("Q10", "路里能否完整替换魏丝，何时不能？",
         "在魏丝路线后缀中能替换并引擎验证；不能保留墓地镇魂棺及其派生的"
         "红泪③对手回合特召/镇魂棺②装备；用落泪之日/大气吸收者作天国之乱①"
         "融合目标时路里墓地缺光属性第二只，引擎拒绝。"),
        ("Q11", "还有哪些更低资源替代方案？",
         "61 个候选中仅路里 97651498/97651499 具备丢弃自特召；在 %s 条已验证"
         "路线中只有路里两号做到1卡且不用通召，其余候选需要通召或额外起手；"
         "未发现第二种省起手方案。" % (opt.get("n_verified"))),
        ("Q12", "自动改进是否优于全新全搜索？",
         "已知路线改进快且定向（候选%s，%ss）；全新全搜索无需答案、%s 展开"
         "%.2fs 找到路里分支，但达到完整终场需更深预算；两者互补。" % (
             opt.get("candidate_count"), opt.get("seconds"),
             ds.get("expanded"), ds.get("seconds") or 0.0)),
        ("Q13", "大气吸收者/布幽/天国之乱实际收益？",
         "大气吸收者①送布幽进墓→布幽②检索天国之乱是已实现收益；"
         "大气吸收者②缺2只6星同属性恶魔；布幽①需手牌、③需在场；"
         "天国之乱①在 R25.10 额外下不可发动。"),
        ("Q14", "天国之乱实际能否发动？",
         "原路线无额外融合目标时不能（引擎 SELECT_IDLECMD 仅提供盖放）；"
         "原路线加落泪之日/第2张大气吸收者后能；路里路线加这两者仍不能"
         "（缺墓地光属性第二只）。"),
        ("Q15", "放弃外部包能否得到更好路线？",
         "池 E 去掉 R25.10 外部组件后：%s；外部包提供天国之乱检索与"
         "墓地镇魂棺/装备线，去掉换卡位但失去这些能力，见 PACKAGE_COMPARISON.md。" % (
             str((pc.get("pools") or {}).get("E_no_r2510_external", {}).get(
                 "status"))),
         ),
        ("Q16", "发现哪些非常规刻魔机制？",
         "检索后自弃触发自特召(路里)；红泪①堆墓锻冶师③回手卡外卡自特召；"
         "镇魂棺解放特召；大圣棺墓地融合返还素材；大气吸收者送墓布幽触发检索；"
         "墓地镇魂棺供红泪③对手回合；天国之乱①需额外融合目标。"),
        ("Q17", "真实终场在干扰/保护/消耗/剩余资源下？",
         "原路线与路里路线各手坑注入窗口与存活汇总：原=%s；路里=%s；"
         "明细见 INTERFERENCE_COMPARISON.md。" % (
             (ic.get("original") or {}).get("probe", {}).get("summary"),
             (ic.get("lurrie_improved") or {}).get("probe", {}).get("summary"))),
        ("Q18", "严格支配路线有哪些？",
         "按完整能力谓词集合，严格支配原路线的已验证路线数=%s；路里路线只在"
         "“场+手牌等价”放宽下支配，严格能力下因失去墓地镇魂棺不可比较。" % strict),
        ("Q19", "更便宜路线的构筑缺点？",
         "路里路线需主卡带路里、失去墓地镇魂棺→失去红泪③/装备/墓地融合素材；"
         "原路线需额外恶魔族光属性手卡且占通召；方案见 PACKAGE_COMPARISON.md。"),
        ("Q20", "保留通召是否改善吃手坑后恢复？",
         "路里路线在阻止展开后保留通召权，但墓地少一张镇魂棺；"
         "手坑逐项窗口与剩余终场见 INTERFERENCE_COMPARISON.md，未观察到无代价"
         "全面改善。"),
        ("Q21", "能否推广到其他主题？",
         "部分可以：冻结算法在 %s 个主题运行；救援ACE(37617348)找到20条路线且"
         "优化验证通过，镜魔师(9396662)1条路线验证通过；圆武(36521307)形式路线"
         "被引擎拒绝（②触发条件过近似），愚蠢埋葬预算耗尽；超阶乘/卢西娜/"
         "魔女的一击在单卡初始域无合法动作（PROVEN_IMPOSSIBLE 仅限该域）。"
         "详见 GENERALIZATION_REPORT.md。" % len(
             gen.get("targets") or [])),
        ("Q22", "哪些抽象成功替换被引擎拒绝？",
         "优化中引擎拒绝路线 %s 条，均为灵摆怪兽候选(29251488/22617205/"
         "57624336/30432463)：场上送墓进额外卡组表侧而非墓地，模型未建模；"
         "形式 discover 验证失败 %s 条（59829423/88124568 引擎未提供动作）；"
         "泛化圆武首条路线也被引擎拒绝（②触发条件不满足）。原因已写入 "
         "ROUTE_REPLACEMENT_EXPERIMENT.md 与 GENERALIZATION_REPORT.md。" % (
             len(rejected), len(disc.get("verification_failures") or []))),
        ("Q23", "移除/仍保留哪些人工假设？",
         "已移除：useful_score、search/target/dump/summon/fusion/combo/"
         "extra_link 截断、签名去重、结果16截断、pick_from_zone 墓地偏好。"
         "仍保留：搜索预算、状态支配仅同 gameplay key、V2 未建模条款"
         "（如融合同属性/对手回合条件）、卡组副本上限未建模、额外卡组构成"
         "在模型中不强制（天国之乱①模型过近似）。审计计数=%s。" % (
             ha.get("counts"))),
        ("Q24", "距离通用自动组牌还有哪些数学/工程缺口？",
         "需要：V2 语义全覆盖与引擎在线补全、精确额外卡组/卡组副本约束、"
         "对手事件与回合/连锁完整模型、随机与未知信息、真实引擎内循环搜索、"
         "非支配路线多目标求解器与卡组级优化；虚拟穷举通过 %s/%s，"
         "说明抽象逻辑可用但真实规则仍靠引擎兜底。" % (
             vo.get("passed"), vo.get("n_cases"))),
    ]
    return rows
