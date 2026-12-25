"""Chinese markdown sections for R231_CORRECTIONS.md."""


def _md_fix(fix):
    s = fix["semantic_status_fix"]
    c = s["status_counts"]
    lines = [
        "## 1. 验收导出 semantic_status 修复（P0-D）",
        "",
        "- 源文件：`%s`（冻结，不修改）。" % s["source"],
        "- 修复前：user 行 `semantic_status` 为空 %d/%d，heldout_all 为空 %d/%d。"
        % (s["nulls_before"]["user"], sum(c["user"].values()),
           s["nulls_before"]["heldout_all"], sum(c["heldout"].values())),
        "- 修复后：user 空 %d，heldout_all 空 %d。"
        % (s["nulls_after"]["user"], s["nulls_after"]["heldout_all"]),
        "- 取值分布（user）：%s；heldout_all：%s。"
        % (c["user"], c["heldout"]),
        "- 方法：`semantic_status.card_semantic_status(cid)` 逐效果读取 "
        "`patches._semantics(cid)` 的 `status`/`unmodeled`，卡级 roll-up "
        "partial > unsupported > ok；输出 `acceptance_r231_fixed.json`，"
        "其余字段原样保留。",
        ""]
    return lines


def _md_routes(rows):
    lines = ["## 2. 路由归因修复（P0-B 前后对比）", "",
             "旧 `r231.hand_api.find_start_routes/find_extension_routes` 直接返回 "
             "`state_eval.top_trace`（整手最优轨迹，与指定卡无关）。新 "
             "`r24.routes.analyze_routes` 按实例 uid 绑定：首动作必须是指定卡"
             "自身，或该实例在后续步骤被使用，且相对去掉该卡后的基线有增量。",
             ""]
    for r in rows:
        o, n = r["old"], r["new"]
        ot = [s.get("name") or s.get("type") for s in o["start_trace"]]
        nt = [[s.get("name") or s.get("type") for s in tr]
              for tr in n["start_first_traces"]]
        lines.append("- %s(%d)" % (r["name"], r["card"]))
        lines.append("  - 旧：starter 角色 %s；top_trace 首段 %s；extender 角色 %s"
                     % (o["start_roles"], ot[:4], o["extension_roles"]))
        lines.append("  - 新：start 路线 %d 条 %s；extension 路线 %d 条；"
                     "单独在场可启动=%s"
                     % (n["start_route_count"], nt[:2],
                        n["extension_route_count"], n["alone_effective"]))
    lines.append("")
    return lines


def _md_engine(rows, stats):
    lines = ["## 3. 引擎验证复核：R23.1 旧判定 vs R24 的 V0–V5", "",
             "| 探针 | 旧 verified | 新等级 | V5 证据 | 分歧 |",
             "| --- | --- | --- | --- | --- |"]
    for r in rows:
        old = "None" if r["old_verified"] is None else str(r["old_verified"])
        lines.append("| %s | %s | %s | %s | %s |" % (
            r["label"], old, r["new_level"],
            ", ".join(r["v5_hits"]) or "-", r["divergence"] or "-"))
    dist = stats.get("level_distribution") or {}
    lines += ["",
              "- 17 条探针：%s；目标等级达成 %d/17；负对照 %d/%d 通过。"
              % (dist, stats.get("targets_met", 0),
                 stats.get("negative_controls_passed", 0),
                 stats.get("negative_controls", 0)),
              "- R23.1 旧验证 10/14 为关键词命中（只等价于 V1 级弱证据）："
              "关键词可在任意后续标签或事件里命中，不要求发动/代价/结算/入区。",
              "- 4 条旧 unverified（篝火/刻魔镇魂棺/狂时钟/天底使徒）均为"
              "情景搭建缺失（无合法检索目标、L1 放在手卡、期望 `sset` 而实际为 "
              "`SELECT_CHAIN`、缺额外卡组/卡组目标），修好情景后全部到 V5/V4。",
              "- 新增重型电子人 92895501：引擎 V5；同时暴露抽象解析分歧"
              "（e1 语义把目标写成 `hand` + 机械族，引擎实际接受场上非机械族"
              "「征服斗魂」；抽象模拟器在该情景不枚举此发动）。",
              ""]
    return lines
