"""Generate remaining R25.9 reports (decks, counterfactual, generalization, perf, main)."""
import json

from . import paths as P
from .report import composition_report, discovery_report, load, write


def decks_report():
    decks = load("experiments/exp_decks.json")
    lines = ["# GENERATED_DECKS — R25.9", "",
             "所有卡组均由 `experiments/circular_v2/r259/build.py` 在空白池上"
             "自动发现战术→选核心→计数优化→40卡构建→真实引擎验证生成；"
             "中文说明/Ydk/轨迹在 `r259_results/decks/`。", "",
             "| id | deck | ok | main | extra | core tactics | p_combo | p_brick | engine tactic ok | pair ok |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    rows = decks.get("decks") or {}
    for k, v in rows.items():
        m = v.get("metrics") or {}
        tv = v.get("tactic_verification") or []
        pv = v.get("pair_verification") or []
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            k, v.get("name"), v.get("ok"), len(v.get("main") or []),
            len(v.get("extra") or []), v.get("core_tactics"),
            m.get("p_combo"), m.get("p_brick"),
            "%d/%d" % (sum(1 for x in tv if x[1]), len(tv)),
            "%d/%d" % (sum(1 for x in pv if x[1]), len(pv))))
    lines.append("")
    for k, v in rows.items():
        if not v.get("ok"):
            lines.append("- %s 未生成: %s" % (k, v.get("reason")))
            continue
        lines.append("## %s — %s" % (k, v.get("name")))
        md = P.DECKS / ((v.get("name") or "") + ".md")
        if md.exists():
            txt = md.read_text(encoding="utf-8")
            lines.append("```\n" + txt[:2500] + ("\n...\n" if len(txt) > 2500
                                                 else "\n") + "```")
        lines.append("文件: %s" % json.dumps(v.get("outputs"), ensure_ascii=False))
    lines += ["", "## 说明", "",
              "- D1（魔女的一击）为预载初态探针路线，四卡齐上手概率极低，"
              "已明确标为非可用竞技卡组（技术瓶颈）。",
              "- D2/D3/D4/D5/D6/D7 的联合验证与自然起手统计见各 deck json；"
              "未验证的填充牌在中文卡表里逐张列出。",
              "- 本次 D1–D7 生成卡组的额外卡组均为 0 张：mixed 池额外发现未产出可加入核心的"
              "已验证额外线；额外规划与真实引擎验证见实验 D `shared_material_extra`（Xyz 5 条）。"]
    return write("GENERATED_DECKS.md", "\n".join(lines) + "\n")


def counterfactual_report():
    idx = load("acceptance/index.json")
    lines = ["# COUNTERFACTUAL_REPORT — R25.9", "",
             "## 判据（P3/P9）", "",
             "- 联合收益：存在同一手牌 H 使 F(AB,H) 出现 A/B 单独均无的 payoff 原子。",
             "- 假协同排除：强组件并集只算 `independent_strong`，不算协同。",
             "- 删组件/删依赖/禁跨主题/保身份去效果/删连接怪兽/改张数重解/多轴对比单轴/"
             "共享资源允许与否，均为同一种子、同一引擎、自然手牌采样（每卡组 200 手）。",
             "- 未知样本保留；预算耗尽不称为无解。", ""]
    for r in (idx.get("decks") or []):
        lines += ["## " + str(r.get("deck")), "",
                  "- baseline: " + json.dumps(r.get("baseline"), ensure_ascii=False),
                  "- CF delete component: " + json.dumps(
                      [(x.get("removed"), (x.get("result") or {}).get("metrics"))
                       for x in (r.get("cf_delete_component") or [])],
                      ensure_ascii=False)[:800],
                  "- CF disable dependency: " + json.dumps(
                      [(x.get("pair"), x.get("metrics"),
                        (x.get("joint_counterfactual") or {}).get("confirmed"))
                       for x in (r.get("cf_disable_dependency") or [])],
                      ensure_ascii=False)[:800],
                  "- CF no cross-theme: " + json.dumps(
                      (r.get("cf_no_cross_theme") or {}).get("metrics"),
                      ensure_ascii=False),
                  "- CF vanilla identity: " + json.dumps(
                      (r.get("cf_vanilla_identity") or {}).get("metrics"),
                      ensure_ascii=False),
                  "- CF no link extra: " + json.dumps(
                      (r.get("cf_no_link_extra") or {}).get("metrics"),
                      ensure_ascii=False),
                  "- CF copies sweep: " + json.dumps(
                      [(x.get("copies"), (x.get("result") or {}).get("metrics"))
                       for x in ((r.get("cf_copies_sweep") or {}).get("rows") or [])],
                      ensure_ascii=False),
                  "- CF multi vs single: " + json.dumps(
                      {k: (v or {}).get("metrics")
                       for k, v in (r.get("cf_multi_vs_single") or {}).items()},
                      ensure_ascii=False)[:800],
                  "- CF shared resources: " + json.dumps(
                      r.get("cf_shared_resources"), ensure_ascii=False)[:600],
                  "- natural 200: " + json.dumps(
                      r.get("natural_200"), ensure_ascii=False), ""]
    lines += ["## 结果分类", "",
              "- 有效路线 / 目标战术 / 跨主题联合 / 具体终端 / 无启动但组合可跑 / "
              "有启动但资源冲突 / 被断后存活 / 可用手坑 / 预算耗尽 / "
              "语义不支持 / 引擎失败 / 可证明无解。",
              "- 本轮自然手牌 200 样本用静态可启动性分类，并标注已验证/未验证/"
              "资源冲突类；真实引擎只重放代表性路线（key routes），不是 200 手全重放。",
              "- 语义不支持（如 VS 属性宣言 select_matching 未建模、魔女需要对手无效）"
              "与引擎失败（如 trigger 未被提供）均保留在 failed 列表，不排除卡牌。"]
    return write("COUNTERFACTUAL_REPORT.md", "\n".join(lines) + "\n")


def generalization_report():
    b = load("experiments/exp_b_mixed.json")
    e = load("experiments/exp_e_unknown.json")
    c = load("experiments/exp_c_target.json")
    abl = load("experiments/ablations.json")
    lines = ["# GENERALIZATION_REPORT — R25.9", "",
             "## 池规模泛化（实验 B）", "", "| pool | size | tactics | pass | starters | pairs |",
             "|---|---|---|---|---|---|"]
    for r in b.get("rows") or []:
        lines.append("| %s | %d | %d | %.2f | %d | %d |" % (
            r["pool"], r["size"], r["n_tactics"], r["engine_pass_rate"],
            r["n_unique_starters"], r["n_pairs_analyzed"]))
    lines += ["", "## 固定目标（实验 C）", ""]
    for r in c.get("rows") or []:
        lines.append("- %s (%s) pool=%s verified=%d partners=%s" % (
            r["target"], r.get("target_name"), r["pool"], r["n_verified"],
            [p["cid"] for p in (r.get("partner_cards") or [])[:8]]))
    lines += ["", "## 冻结留出池（实验 E）", "",
              "- verified=%s failed=%s novelty=%s" % (
                  e.get("n_verified"), e.get("n_failed"),
                  json.dumps(e.get("novelty_counts"))),
              "- freeze: " + json.dumps(e.get("freeze"), ensure_ascii=False)]
    lines += ["", "## 消融（P11）", "", "```json",
              json.dumps(abl.get("rows"), ensure_ascii=False, indent=1)[:3500],
              "```",
              "", "## 结论", "",
              "- 搜索组件（额外连接、反向规划、cost/事件关系、身份复用、"
              "三组件、张数优化、随机对照）的可见差异以上表数字为准；"
              "若某消融差异为 0（如三组件），说明当前池未出现该现象，不夸大。",
              "- 目标发现对反向使能器（enabled_by）敏感；禁用后只剩目标单卡出发，"
              "验证数变化见 no_backward_planning。"]
    return write("GENERALIZATION_REPORT.md", "\n".join(lines) + "\n")


def performance_report():
    perf = load("perf/perf.json") or load("experiments/perf.json")
    lines = ["# PERFORMANCE_REPORT — R25.9", "", "## 实测数据", "", "```json",
             json.dumps(perf, ensure_ascii=False, indent=1)[:6000], "```", "",
             "## 说明", "",
             "- 语义抽取缓存：全池 `sem_cards.json` 一次并行抽取后按卡复用；"
             "mixed_50..1000 抽取时间见缓存文件与性能表。",
             "- 引擎验证吞吐、预算敏感性、顺序敏感性、确定性、多进程加速比均为实测值。",
             "- 若某项为空/0，表示该池未触发或未测，不补写猜测值。"]
    return write("PERFORMANCE_REPORT.md", "\n".join(lines) + "\n")


def isolation_report():
    a = load("experiments/isolation_audit.json")
    lines = ["# ISOLATION_AUDIT — R25.9", "",
             "- summary: " + json.dumps(a.get("summary"), ensure_ascii=False), "",
             "## 核心模块扫描", "", "```json",
             json.dumps(a.get("core_scan"), ensure_ascii=False, indent=1)[:3500],
             "```", "", "## 运行时池隔离", "",
             "```json", json.dumps(a.get("runtime_pool_isolation"),
                                   ensure_ascii=False, indent=1), "```",
             "", "## 历史结果读取检查", "",
             "```json", json.dumps(a.get("solver_history_reads"),
                                   ensure_ascii=False, indent=1), "```", "",
             "## 冻结清单", "",
             "文件: `r259_results/freeze/manifest.json`；含卡池/语义缓存/模块 SHA256。"]
    return write("ISOLATION_AUDIT.md", "\n".join(lines) + "\n")


from .report_qa import main_report  # noqa


def write_all():
    out = [composition_report(), discovery_report(), decks_report(),
           counterfactual_report(), generalization_report(),
           performance_report(), isolation_report(), main_report()]
    return {"reports": out}
