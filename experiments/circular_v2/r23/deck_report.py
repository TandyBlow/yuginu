"""Markdown and file output helpers for R23 deck analysis."""
from pathlib import Path

from . import paths


def save_deck_outputs(result):
    paths.ensure(paths.OUT)
    out = paths.OUT / ("deck_%s.json" % result["deck"])
    paths.write_json(out, result)
    csv_path = paths.OUT / ("deck_%s_cards.csv" % result["deck"])
    fields = ["card", "name", "zone", "count", "identity", "roles",
              "starter", "extender", "overall_status", "semantic_status"]
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in result["cards"]:
            row = {k: r.get(k) for k in fields}
            row["roles"] = ";".join("%s:%s" % (k, v)
                                    for k, v in (r.get("roles") or {}).items())
            w.writerow(row)
    md = render_deck_md(result)
    paths.write_text(paths.OUT / ("deck_%s.md" % result["deck"]), md)
    return {"json": str(out), "csv": str(csv_path)}


def render_deck_md(result):
    p = result["probability"]["exact"]
    lines = [
        "# 卡组分析：%s（%s）" % (result["label"], result["deck"]),
        "",
        "- 主卡组 %d 张，额外卡组 %d 张" % (result["main_count"],
                                           result["extra_count"]),
        "- 起手 %d 张：任一动点概率 %.1f%%，任意有用角色 %.1f%%，"
        "动点+补点同时上手 %.1f%%" % (
            p["hand_size"], 100 * p["present_prob"].get("starter_any", 0),
            100 * p.get("any_useful_prob", 0),
            100 * p["joint"].get("starter_and_extender", 0)),
        "- 共享关系 %d 条，超边 %d 条，资源冲突 %d 条" % (
            len(result["compat"]["matrix"]["edges"]),
            len(result["compat"]["hyperedges"]),
            len(result["compat"]["conflicts"])),
        "",
        "## 逐卡角色",
        "",
        "| 卡号 | 名称 | 数量 | 角色（状态） | 语义状态 |",
        "|---|---|---|---|---|",
    ]
    for r in result["cards"]:
        roles = "、".join("%s(%s)" % (k, v)
                         for k, v in (r.get("roles") or {}).items())
        lines.append("| %s | %s | %s | %s | %s |" % (
            r["card"], r["name"], r["count"], roles or "无已观测角色",
            r.get("semantic_status")))
    lines += ["", "## 额外卡组联动", ""]
    for ex, v in result["extra_structure"]["extras"].items():
        lines.append("- %s %s（%s）：主卡组素材 %d 张，示例素材 %s" % (
            ex, v["name"], ED.MAT.describe_materials(
                ED.EP.card_semantics(int(ex)).get("materials")),
            sum(len(x["members"]) for x in v["per_part"]),
            v.get("example_combos") or []))
    if result.get("extra_impact"):
        imp = result["extra_impact"]
        lines += ["", "## 额外替换反事实", "",
                  "- 移除 %s %s，加入 %s %s" % (
                      imp.get("remove"), imp.get("remove_name"),
                      imp.get("add"), imp.get("add_name")),
                  "- 重算受影响主卡 %d 张，角色变化 %d 张" % (
                      len(imp.get("affected_main_cards") or []),
                      len(imp.get("role_deltas") or []))]
        for d in (imp.get("role_deltas") or [])[:8]:
            lines.append("  - %s %s：新增 %s，失去 %s，状态变化 %s" % (
                d["card"], d["name"], d.get("added_roles"),
                d.get("removed_roles"), d.get("changed_status")))
    lines += ["", "## 角色冲突与共享关系", ""]
    for c in result["compat"]["conflicts"][:20]:
        lines.append("- [%s] %s" % (c["category"], c["description"]))
    return "\n".join(lines) + "\n"
