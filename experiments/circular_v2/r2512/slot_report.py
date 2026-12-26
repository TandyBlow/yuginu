"""Write SLOT_COMPETITION_REPORT.md from slot_competition.json."""
from experiments.circular_v2.r2512 import paths as P


def _pct(x):
    return "%+.2f%%" % (100.0 * float(x or 0.0))


def write():
    d = P.read_json("slot_competition.json", {}) or {}
    names = d.get("card_names") or {}
    base = d.get("base_cat") or {}
    lines = []
    lines.append("# 真实卡位竞争报告（R25.12 P7）\n")
    lines.append("固定 40 张主卡组的真实卡位替换，不是只用中性填充卡替换："
                 "基底为 25 张魔弹宿主核心（14 魔弹怪兽 + 11 魔弹魔陷）+ 3 张手坑"
                 "（灰流丽/效果遮蒙者/无限泡影）+ 12 张非光恶魔中性怪兽。"
                 "分类计数：%s。\n" % base)
    lines.append("每个替换使用共享 40 张牌组的配对条件分解："
                 "`Δ_total = Σ_k P(K=k)·Δ_k`；单卡替换时 `P(K=1)=5/40`、"
                 "`P(K=0)=35/40`，两卡替换时有 `k=0,1,2` 三层，权重为精确"
                 "超几何 `C(m,k)C(40-m,5-k)/C(40,5)`。`Δ_drawn` 与 "
                 "`Δ_remaining_deck` 分别表示替换卡被抽到/未被抽到时的条件差；"
                 "未被抽到不等于无影响（例如检索目标仍在卡组、卡组内组件改变"
                 "后续检索/通召分配）。\n")
    lines.append("## 1. 单卡与两卡替换总表\n")
    lines.append("| 替换 | 移除用途→新用途 | Δ宿主 | Δ宿主+魔陷 | Δ刻魔 | Δ联合 | Δ任意终场 | Δ手坑 |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for r in d.get("swaps") or []:
        dt = r.get("delta_total") or {}
        rem = ",".join(names.get(str(c), str(c)) for c in r.get("removed") or [])
        add = ",".join(names.get(str(c), str(c)) for c in r.get("added") or [])
        lines.append("| %s | %s → %s（%s） | %s | %s | %s | %s | %s | %s |" % (
            r.get("label"), rem, add, r.get("note"),
            _pct(dt.get("host")), _pct(dt.get("host_st")),
            _pct(dt.get("fs")), _pct(dt.get("joint")),
            _pct(dt.get("any")), _pct(dt.get("disrupt1"))))
    lines.append("\n## 2. 配对分层：抽到 vs 未抽到\n")
    lines.append("| 替换 | 层 | 权重 | Δ宿主+魔陷 | Δ刻魔 | Δ联合 | Δ手坑 |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for r in d.get("swaps") or []:
        if r.get("label") not in (
                "Z->Engraver", "host monster->Engraver",
                "handtrap->Engraver", "host S/T->Engraver",
                "2Z->Tract+Lurrie", "2host monster->Tract+Lurrie",
                "2handtraps->host ST+Tract"):
            continue
        for L in r.get("layers") or []:
            de = L.get("delta") or {}
            lines.append("| %s | k=%d | %.3f | %s | %s | %s | %s |" % (
                r["label"], L["k_drawn"], L["weight"],
                _pct(de.get("host_st")), _pct(de.get("fs")),
                _pct(de.get("joint")), _pct(de.get("disrupt1"))))
    lines.append("\n## 3. 移除/新增卡位的用途、收益与损害\n")
    lines.append("- 中性怪兽 → 锻冶师/咏圣：新增刻魔单轴终场概率约 +10.6%、"
                 "联合终场约 +3.5%，宿主概率不变；代价是手牌/通召与额外卡组"
                 "资源被刻魔占用，且新卡未抽到层仍可能改变卡组检索内容。\n")
    lines.append("- 本家怪兽 → 锻冶师：刻魔 +10.2%，但宿主 -2.3%、宿主+魔陷 "
                 "-2.1%；这是真实卡位竞争，不是只替换填充卡。\n")
    lines.append("- 手坑 → 锻冶师：刻魔 +10.6%，独立阻抗 -10.0%；两者不能"
                 "被折算成同一分，报告保留双目标 trade-off。\n")
    lines.append("- 手坑 → 本家魔陷：宿主+魔陷 +3.0%，独立阻抗 -10.0%。\n")
    lines.append("- 两张中性/本家卡 → 咏圣+路里：联合终场仅小幅提升（约 "
                 "+0.5%），刻魔单轴 +10.6%~10.9%，但两张本家怪兽被移除时"
                 "宿主 -4.9%、宿主+魔陷 -4.5%、任意终场 -4.5%；双卡联合"
                 "需要两张同时上手，不能把 B 与 C 的价值当成两张独立动点相加。\n")
    lines.append("- 两张手坑 → 本家魔陷+咏圣：宿主+魔陷 +3.0%、刻魔 +10.6%，"
                 "但手坑 -21.3%；说明干扰、宿主与刻魔在同一 40 张主卡组内"
                 "直接竞争。\n")
    lines.append("\n## 4. 额外卡组卡位竞争\n")
    lines.append("| 额外容量 | 新卡组场景 | 新卡组刻魔终场 | 新卡组联合终场 | 新卡组宿主 | 新卡组宿主+魔陷 |")
    lines.append("|---:|---|---:|---:|---:|---:|")
    for label, rows in (d.get("extra_capacity_cases") or {}).items():
        for capk, row in rows.items():
            new = row.get("new") or {}
            lines.append("| %s | %s | %s | %s | %s | %s |" % (
                capk, label, _pct(new.get("fs")), _pct(new.get("joint")),
                _pct(new.get("host")), _pct(new.get("host_st"))))
    lines.append("\n容量 1–2 时联合终场被阻断（虚拟/规则模型），容量达到 3 "
                 "后才可出现灵镜姬+凯撒联合路线；真实引擎联合探针使用了额外"
                 "镇魂棺、灵镜姬、凯撒等卡位，额外卡组 15 张预算与魔弹连接"
                 "怪兽、刻魔额外怪兽互相竞争。\n")
    lines.append("## 5. 结论\n")
    lines.append("1. 卡位竞争结果保留了所有目标向量，不把宿主、刻魔、联合、"
                 "手坑、保通召强行合成单一分数。\n")
    lines.append("2. 任何单张替换都存在抽到层与未抽到层；两卡替换必须按实际"
                 "抽到张数分层，不能用“替换卡没抽到就没有影响”的假设。\n")
    lines.append("3. 本报告是抽象规则+精确条件枚举的卡位分解，真实引擎验证"
                 "由 P5/P9/P11 的连续路线与验收补充；模型未覆盖的个别卡效"
                 "标为未验证，不当作失败。\n")
    P.write_text("SLOT_COMPETITION_REPORT.md", "\n".join(lines) + "\n")


if __name__ == "__main__":
    P.utf8_stdio()
    write()
