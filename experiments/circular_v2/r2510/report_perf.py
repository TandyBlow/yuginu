"""Generate ENGINE_VALIDATION.md and SEARCH_PERFORMANCE.md."""
from .report_utils import load, nm, route_end, route_open, route_steps, write


def engine_validation(vr, exp, inter, perf, disc, replay):
    lines = ["# 真实引擎验证记录（P10）", "",
             "所有验证由真实 ocgcore（R17 回放）从空场空墓、合法 40 张主卡测试牌组与"
             "5 张起手开始，连续执行整条路线；填充卡单独绑定为中性通常怪兽，不参与"
             "搜索/特召/素材/连招，并至少测试两个填充变体。", "",
             "## 已证路线（%d 条）" % len(vr), ""]
    for r in vr:
        ev = r.get("engine_verify") or {}
        vs = ev.get("variants") or []
        lines.append("- `%s`：ok=%s，路线=%s，起手=%s，终场=%s，option_mode=%s，"
                     "填充变体=%d，检查=%s" % (
                         r["route_id"], ev.get("ok"), r.get("route_class"),
                         route_open(r), route_end(r),
                         ev.get("option_mode_used"), len(vs),
                         [v.get("checks") for v in vs[:1]]))
    fails = disc.get("verification_failures") or []
    lines += ["", "## 被引擎拒绝的候选（未计入最终路线）", "",
              "- discover 阶段失败 %d 条；实验 G 允许额外卡组候选中验证通过 "
              "%d/%d。" % (
                  len(fails),
                  sum(1 for x in (exp.get("G_extra") or {}).get(
                      "extra_allowed", {}).get("verified") or [] if x.get("ok")),
                  len((exp.get("G_extra") or {}).get(
                      "extra_allowed", {}).get("verified") or [])),
              "- 失败类型包括：效果发动条件未建模、连接/融合素材描述未解析、"
              "可选分支与最终区域不一致、对手条件（互相连接/对方场上）等。"]
    for f in fails[:10]:
        lines.append("- 失败 `%s`：%s" % (
            f["route_id"], (f.get("engine_verify") or {}).get("attempts", [{}])[0].get("mismatch")))
    rc = replay or {}
    lines += ["", "## 重放一致性", "",
              "- 路线 `%s`：重复重放 ok=%s，trace_equal=%s，zones_equal=%s，"
              "trace_len=%s" % (rc.get("route_id"), rc.get("ok"),
                                rc.get("trace_equal"), rc.get("zones_equal"),
                                rc.get("trace_len")), ""]
    lines += ["## 其他真实引擎验证", "",
              "- B 全池检索目标：%s/%s 检索成功、%s/%s 可丢弃刚检索卡" % (
                  (exp.get("B_search_scan") or {}).get("n_search_ok"),
                  (exp.get("B_search_scan") or {}).get("n_checked"),
                  (exp.get("B_search_scan") or {}).get("n_discard_self_ok"),
                  (exp.get("B_search_scan") or {}).get("n_checked")),
              "- C 单卡：%s" % [(x["route_id"], x["ok"]) for x in
                               (exp.get("C_single_card") or {}).get("verified") or []]]
    for key in ("D_pseudo_one", "F_multi_card", "H_isolation"):
        d = exp.get(key) or {}
        lines.append("- %s：%s" % (key, [(x["route_id"], x["ok"]) for x in
                                         d.get("verified") or []]))
    for row in inter.get("probes") or []:
        pass
    routes = inter.get("routes") or []
    for rr in routes:
        lines.append("- J 干扰探测 `%s`：%s" % (rr.get("route_id"), rr.get("summary")))
        for p in rr.get("probes") or []:
            lines.append("  - %s(%s)：注入=%s 窗口=%s 最终=%s ok=%s" % (
                p.get("name"), p.get("cid"), p.get("injected"),
                p.get("window_label"), p.get("final_field"), p.get("ok")))
    for rr in inter.get("resilience") or []:
        lines.append("- J 灰流丽韧性 `%s`：无备用=%s，有备用(%s)=%s，增益=%s" % (
            rr.get("route_id"), (rr.get("without_backup") or {}).get("ok"),
            rr.get("backup_name"), (rr.get("with_backup") or {}).get("ok"),
            rr.get("resilience_gain")))
    lines += ["", "## 开发期引擎反馈修正（%d 条）" % (
        perf.get("n_feedback_corrections") or 0)]
    for x in perf.get("feedback_corrections") or []:
        lines.append("- %s" % x)
    return "\n".join(lines)


def search_performance(perf, gen):
    idx = perf.get("index") or {}
    ab = perf.get("ablations") or {}
    lines = ["# 搜索性能与消融（P14）", "",
             "## 索引与缓存", "",
             "- 语义缓存：%s MB，%s 张卡，命中率 %s，加载 %.3fs" % (
                 idx.get("cache_file_mb"), idx.get("cache_cards"),
                 idx.get("cache_hit_rate"), idx.get("cache_load_seconds") or 0),
             "- 池查询 cold/hot：%ss / %ss" % (
                 idx.get("query_cold_seconds"), idx.get("query_hot_seconds")),
             "- 全池索引构建：%ss，workers=%s，n_cids=%s，errors=%s；"
             "30 卡顺序抽样 %ss/卡，全量顺序外推 %ss，多进程估计加速 %.2fx" % (
                 idx.get("index_full_build_seconds"), idx.get("index_workers"),
                 idx.get("index_n_cids"), idx.get("index_errors"),
                 idx.get("sample_extract_seconds_per_card"),
                 idx.get("sequential_estimate_seconds"),
                 idx.get("multiprocess_speedup_est") or 0),
             "- 峰值 RSS 约 %s MB；状态去重比 %s；beam 剪枝计数 %s；"
             "首次路线深度=%s，耗时=%ss" % (
                 idx.get("rss_mb"), idx.get("dedup_ratio"),
                 idx.get("pruned_beam"), idx.get("first_route_depth"),
                 idx.get("first_route_seconds")), ""]
    lines += ["## 逐层搜索统计", "",
              "| 深度 | 子状态 | 保留 | 新能力签名 | 层耗时(s) | score_max |",
              "|---|---|---|---|---|---|"]
    for lv in idx.get("levels") or []:
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            lv.get("depth"), lv.get("children"), lv.get("kept"),
            lv.get("new_cap_signatures"), lv.get("level_seconds"),
            lv.get("score_max")))
    lines += ["", "## 消融对比（同 beam/depth/time_budget）", "",
              "| 变体 | 路线 | 最高层 | 扩展 | 访问 | 去重 | beam剪枝 | 停止 |",
              "|---|---|---|---|---|---|---|---|"]
    order = ["forward_only", "backward_only", "bidirectional", "no_extra",
             "no_gy_event", "no_cost_payoff", "no_multi_card",
             "no_engine_feedback"]
    for k in order:
        v = ab.get(k) or {}
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            k, v.get("n_routes", 0), v.get("max_tier"), v.get("expanded", 0),
            v.get("visited", 0), v.get("dedup_merges", 0),
            v.get("pruned_beam", 0), v.get("stop_reason")))
    lines += ["", "- no_engine_feedback 临时移除描述/素材约束，返回 40 条路线但存在"
              "引擎不可执行候选；说明引擎反馈修正对合法性的作用。",
              "- backward_only 不做前向搜索，只输出需求图节点/边；bidirectional 用"
              "后向最高分提供者作为额外起手种子再前向搜索。", "",
              "## 确定性与引擎验证统计", "",
              "- 重复搜索：equal_route_ids=%s，expanded_equal=%s，visited_equal=%s，"
              "两次耗时 %ss / %ss" % (
                  (perf.get("determinism") or {}).get("equal_route_ids"),
                  (perf.get("determinism") or {}).get("expanded_equal"),
                  (perf.get("determinism") or {}).get("visited_equal"),
                  (perf.get("determinism") or {}).get("seconds_a"),
                  (perf.get("determinism") or {}).get("seconds_b")),
              "- 已保存路线引擎验证成功率：%s/%s" % (
                  (perf.get("engine_verification") or {}).get("verified_ok"),
                  (perf.get("engine_verification") or {}).get("verified_total")),
              "- 缓存命中率、语义索引构建、搜索耗时均为本机实测；"
              "多进程加速由顺序抽样外推，非全池顺序实测。", "",
              "## P15 泛化迁移", ""]
    for r in (gen.get("named") or []) + (gen.get("holdout") or []):
        lines.append("- %s(%s)：动作=%s 路线=%s 最高层=%s 额外路线=%s "
                     "层(1/2/3)=%s/%s/%s 验证=%s 停止=%s 缺口=%s" % (
                         r.get("name"), r.get("target"),
                         (r.get("semantics") or {}).get("n_actions"),
                         r.get("n_routes"), r.get("max_yield_tier"),
                         r.get("auto_extra_routes"),
                         (r.get("layers") or {}).get("counts", {}).get("l1"),
                         (r.get("layers") or {}).get("counts", {}).get("l2"),
                         (r.get("layers") or {}).get("counts", {}).get("l3"),
                         [(v.get("route_id"), v.get("ok")) for v in
                          r.get("verified") or []],
                         r.get("stop_reason"), r.get("gaps")))
    return "\n".join(lines)


def build(vr, exp, inter, perf, disc, replay, gen):
    write("ENGINE_VALIDATION.md", engine_validation(vr, exp, inter, perf, disc, replay))
    write("SEARCH_PERFORMANCE.md", search_performance(perf, gen))
