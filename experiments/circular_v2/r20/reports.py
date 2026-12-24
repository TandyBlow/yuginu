"""Write the five R20 markdown deliverables from artifacts."""
import json

from .reports_sections import (_audit_lines, _diag_lines, _interference_lines,
                               _round_lines, _val_lines, build_questions)
from .reports_tables import build_context


def _write(name, text):
    from . import paths
    p = paths.ROOT / "experiments/circular_v2" / name
    p.write_text(text, encoding="utf-8")
    return paths.rel(p)


def write_reports():
    c = build_context()
    audit, repro, disc, v = c["audit"], c["repro"], c["disc"], c["v"]
    val, ev, cross, valfp = c["val"], c["ev"], c["cross"], c["valfp"]
    repair, toy, diag, inter, it = (c["repair"], c["toy"], c["diag"],
                                     c["inter"], c["iter"])
    top = ["# ROUND20 报告：战术数据库可信度、跨卡组转移、主动发现与评估修正",
           "", "## 顶部 20 问", ""]
    for i, (qq, aa) in enumerate(build_questions(c), 1):
        top.append(f"{i}. **{qq}** {aa}")
    top += ["", "## 总体审计与关键实验", "", "### 配对审计明细",
            _audit_lines(c), "", "### 诊断", _diag_lines(c),
            "", "### 跨构筑", json.dumps(cross.get("summary", {}),
                                        ensure_ascii=False),
            "", "### 发现", json.dumps(
                {k: disc.get(k) for k in ("coverage", "compression",
                                          "search_results")},
                ensure_ascii=False),
            "", "### 迭代", _round_lines(c), "", "### 验收", _val_lines(c),
            "", "### 干扰", _interference_lines(c),
            "", "### 产物路径",
            "源: experiments/circular_v2/r20/; 结果: experiments/circular_v2/r20_results/; "
            "CLI: python -m experiments.circular_v2.r20.run_r20 <cmd>; "
            "同目录另见 PREDICTION_ERROR_AUDIT.md / TACTIC_TRANSFER_REPORT.md / "
            "ACTIVE_DISCOVERY_REPORT.md / DECK_COMPARISON_REPORT.md。", ""]
    _write("ROUND20_REPORT.md", "\n".join(top))

    pe = ["# PREDICTION_ERROR_AUDIT", "", "## R19 审计结论",
          f"- manifest: all_ok={repro.get('manifest', {}).get('all_ok')}",
          f"- counts: {json.dumps(repro.get('counts', {}), ensure_ascii=False)}",
          f"- validation: {json.dumps(repro.get('validation_audit', {}), ensure_ascii=False)[:1200]}",
          f"- v_table: {json.dumps(repro.get('v_table_audit', {}), ensure_ascii=False)[:1200]}",
          f"- extraction: {json.dumps(repro.get('extraction_audit', {}), ensure_ascii=False)[:800]}",
          f"- hands/seeds: {json.dumps(repro.get('hands_and_seeds', {}), ensure_ascii=False)[:800]}",
          f"- budget: {json.dumps(repro.get('budget', {}), ensure_ascii=False)}",
          "", "## 每样本配对审计", _audit_lines(c), "",
          "## 修正数据库差异", json.dumps(c["dbdiff"], ensure_ascii=False)[:2000], "",
          "## V 定义更正", json.dumps(
              {k: v.get(k) for k in ("domain", "r19_v_table_note",
                                     "definitions")}, ensure_ascii=False),
          "", "## 证据分层", json.dumps(
              dict(__import__("collections").Counter(
                  e["status"] for e in ev.get("evidence", []))),
              ensure_ascii=False), ""]
    _write("PREDICTION_ERROR_AUDIT.md", "\n".join(pe))

    tr = ["# TACTIC_TRANSFER_REPORT", "", "## 跨构筑 6 例",
          json.dumps(cross, ensure_ascii=False)[:8000],
          "", "## 每样本转移（审计）", _audit_lines(c), "",
          "## 验证 FP 重建", json.dumps(valfp.get("summary", {}),
                                      ensure_ascii=False),
          json.dumps(valfp.get("cases", []), ensure_ascii=False)[:4000],
          "", "## 证据", json.dumps(ev, ensure_ascii=False)[:5000],
          "", "## 修复预算", json.dumps(repair.get("summary", {}),
                                      ensure_ascii=False), ""]
    _write("TACTIC_TRANSFER_REPORT.md", "\n".join(tr))

    ad = ["# ACTIVE_DISCOVERY_REPORT", "",
          f"- deck: {disc.get('deck')}, pool={disc.get('pool_size')}, "
          f"seed_start={disc.get('seed_start')}, per_strategy={disc.get('n_per_strategy')}",
          f"- categories: {json.dumps(disc.get('category_counts_pool'), ensure_ascii=False)}",
          f"- search: {json.dumps(disc.get('search_results'), ensure_ascii=False)}",
          f"- coverage: {json.dumps(disc.get('coverage'), ensure_ascii=False)}",
          f"- compression: {json.dumps(disc.get('compression'), ensure_ascii=False)}",
          "", "## 策略", json.dumps(disc.get("strategies", []),
                                  ensure_ascii=False)[:6000],
          "", "## 新战术", json.dumps(disc.get("new_tactics", []),
                                    ensure_ascii=False)[:8000],
          "", "## 迭代与数据库更新", _round_lines(c), ""]
    _write("ACTIVE_DISCOVERY_REPORT.md", "\n".join(ad))

    dc = ["# DECK_COMPARISON_REPORT", "", "## 独立冻结验收",
          _val_lines(c), "", "## 三轮优化/控制 A-E", _round_lines(c), "",
          "## 真实 V(i,k) 与 Δ", json.dumps(v, ensure_ascii=False)[:8000], "",
          "## 干扰验证", _interference_lines(c), "",
          "## 诊断", _diag_lines(c), ""]
    _write("DECK_COMPARISON_REPORT.md", "\n".join(dc))
    return {"reports": ["ROUND20_REPORT.md", "PREDICTION_ERROR_AUDIT.md",
                        "TACTIC_TRANSFER_REPORT.md",
                        "ACTIVE_DISCOVERY_REPORT.md",
                        "DECK_COMPARISON_REPORT.md"]}
