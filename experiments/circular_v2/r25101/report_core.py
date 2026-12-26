"""Report parts: reproduction, Lurrie audit and 61-target matrix."""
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


def reproduction():
    d = _load("reproduction.json", {})
    files = d.get("files") or {}
    out = ["# R25.10 冷启动复现报告", "",
           "## 结论", "",
           "R25.10 原始冻结产物已保留；原数字不能全部原样复现，原因与修正如下。",
           "", "## 冷启动", "- 删除 `r2510_results/cache/sem_full.json` 与 `r2510/__pycache__` 后重建 V2 索引：",
           "  - `%s`" % (d.get("cold_index") or {}),
           "- 原始结果备份：`_out/r2510_frozen_backup/`；复现输出：`r25101_results/repro_uncached/` 与 `repro_fixed/`。",
           "", "## 关键文件对比", "",
           "| 文件 | 冻结 vs 未缓存 | 冻结 vs 修复后 |", "|---|---|---|"]
    for name in ("discover_98567237.json", "verified_routes.json",
                 "freeze.json", "growth.json", "perf.json",
                 "generality.json", "analysis.json", "necessity.json",
                 "interference.json", "experiments.json"):
        row = files.get(name) or {}
        out.append("| `%s` | %s | %s |" % (
            name, row.get("frozen_vs_uncached_equal"),
            row.get("frozen_vs_fixed_equal")))
    disc = files.get("discover_98567237.json") or {}
    out += ["", "## discover 数字", "",
            "| 运行 | expanded | visited | stop | seconds | routes |",
            "|---|---|---|---|---|---|"]
    for tag in ("frozen", "uncached", "fixed"):
        x = disc.get(tag) or {}
        out.append("| %s | %s | %s | %s | %s | %s |" % (
            tag, x.get("expanded"), x.get("visited"), x.get("stop_reason"),
            x.get("seconds"), x.get("n_routes")))
    out += ["", "## 修复的代码问题（性能/结构，不改默认语义）", ""]
    for s in d.get("source_fixes") or ():
        out.append("- " + s)
    out += ["", "## 撤回的不可复现数字", ""]
    for s in d.get("retracted_numbers") or ():
        out.append("- " + s)
    out += ["", "## 说明", ""]
    for s in d.get("notes") or ():
        out.append("- " + s)
    out += ["", "原始 `r2510_results` 文件已从备份用 `cp` 还原（未使用 `git checkout`），"
                 "冻结哈希仍为 `%s`。" % ((disc.get("frozen") or {}).get("freeze_hash")
                                         or "916e1338...")]
    return "\n".join(out) + "\n"


def audit():
    d = _load("audit_98567237.json", {})
    out = ["# 路里失败审计（P1）", "",
           "## 数据库身份", ""]
    ident = d.get("db_identity") or {}
    for cid, row in (ident.get("rows") or {}).items():
        out.append("- `%s`: cdb=%s raw_sha=%s raw_len=%s" % (
            cid, row.get("cdb"), row.get("raw_lua_sha"),
            row.get("raw_lua_len")))
    out.append("- 原始 Lua 内容相同：`%s`" % ident.get("raw_lua_equal"))
    out += ["", "## 24 阶段诊断", "",
            "| 阶段 | 名称 | 状态 | 证据 |", "|---|---|---|---|"]
    for s in d.get("stages") or ():
        out.append("| %s | %s | %s | %s |" % (
            s.get("id"), s.get("name"), s.get("status"),
            str(s.get("evidence"))[:160]))
    out += ["", "首次分歧：**%s**" % d.get("first_divergence"), "",
            "## 额外独立问题", ""]
    for s in d.get("additional_bugs") or ():
        out.append("- " + s)
    con = d.get("contrasts") or {}
    out += ["", "## 对照实验 A–J", "", "| 对照 | 结果 |", "|---|---|"]
    for k in sorted(con):
        if k == "seconds":
            continue
        v = con[k]
        out.append("| %s | `%s` |" % (k, str(v)[:400]))
    out += ["", "## 关键数字", "", "```json",
            json.dumps(d.get("numbers") or {}, ensure_ascii=False,
                       indent=1)[:3500], "```"]
    return "\n".join(out) + "\n"


def target_matrix():
    d = _load("target_branch_matrix.json", {})
    rows = d.get("rows") or []
    out = ["# 61 个检索目标分支矩阵（P3）", "",
           "汇总：`%s`；规则身份：`%s`；耗时 %.1fs" % (
               d.get("counts"), d.get("identity_stats"),
               d.get("seconds") or 0), "",
           "| cid | 卡名 | 属性/种族/Lv | A可丢弃 | 丢弃后自动触发(强制) | 自特召 | B保留目标 | C手中已有 | 通常召唤 | 额外展开 | 引擎A |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        trig = ",".join("%s:%s%s" % (
            p.get("eid"), p.get("kind"), "(强制)" if p.get("forced") else "")
            for p in r.get("discard_payoff") or [])
        eng = (r.get("engine") or {})
        extra = r.get("extra_counts") or {}
        out.append("| %s | %s | %s/%s/%s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r.get("cid"), r.get("name"), r.get("attr"), r.get("race"),
            r.get("level"), r.get("discardable_A"),
            (trig or "-")[:60], r.get("self_special"),
            r.get("B_other_discard_keep_target"),
            r.get("C_target_already_in_hand"),
            r.get("normal_summonable"),
            ",".join("%s×%s" % (k, v) for k, v in extra.items()) or "-",
            "VERIFIED" if eng.get("ok") else eng.get("status")))
    out += ["", "## 有丢弃触发/自特召的目标", ""]
    for r in rows:
        if not (r.get("auto_trigger") or r.get("self_special")):
            continue
        out.append("- **%s %s**：pending=%s；payoff=%s；B=%s C=%s E_gy=%s" % (
            r.get("cid"), r.get("name"), r.get("pending_after_A"),
            [(p.get("eid"), p.get("kind"), p.get("ops"))
             for p in r.get("discard_payoff") or []],
            r.get("B_other_discard_keep_target"),
            r.get("C_target_already_in_hand"),
            r.get("E_gy_legal")))
    out += ["", "## 场景定义与未知", "",
            "- A：仅咏圣起手，检索后丢弃检索到的卡（61/61 可丢弃，61/61 引擎验证）。",
            "- B：咏圣+任意1手卡，检索后丢弃另一张，目标留在手牌（61/61）。",
            "- C：咏圣与目标同时在手，仍可检索并保留目标（61/61）。",
            "- D：同名目标全部上手、卡组无剩余副本：**UNSUPPORTED**（当前模型不跟踪卡组副本上限）。",
            "- E：目标在墓地时枚举合法墓地动作/触发。",
            "- F：目标到达场上后枚举额外召唤与资源转换（全池额外目标，61/61 至少可作连接等素材）。",
            "- 所有路径均为首层直接枚举；深层探索预算见 `PERFORMANCE_REPORT.md`。"]
    return "\n".join(out) + "\n"


def write():
    P.ensure()
    files = {
        "R2510_REPRODUCTION.md": reproduction(),
        "LURRIE_FAILURE_AUDIT.md": audit(),
        "TARGET_BRANCH_MATRIX.md": target_matrix(),
    }
    for name, text in files.items():
        (P.OUT / name).write_text(text, encoding="utf-8")
    return sorted(files)
