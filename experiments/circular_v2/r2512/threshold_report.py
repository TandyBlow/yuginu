"""Write VIRTUAL_HOST_THRESHOLD.md combining P2/P3/P4 results."""
from experiments.circular_v2.r2512 import paths as P

HL = ("0000", "1000", "1100", "1110", "1101", "1111", "2111", "3110",
      "3311")


def _num(x):
    return "%.4f" % float(x or 0.0)


def write():
    vh = P.read_json("virtual_host.json", {}) or {}
    th = P.read_json("threshold.json", {}) or {}
    hr = P.read_json("host_resources.json", {}) or {}
    lines = []
    lines.append("# 虚拟宿主阈值实验（R25.12 P2/P3/P4）\n")
    lines.append("本报告是独立抽象规则模型的精确枚举结果，用于检验“同一套刻魔"
                 "组件是否因宿主环境不同而得到不同合理比例”的数学结构；"
                 "它不替代真实 ocgcore 结论，真实牌结论以 P5/P10/P11 引擎验收为准。"
                 "所有概率均为 40 张固定卡组抽 5 张的精确超几何枚举，不使用人类"
                 "比例、流行度、历史频率、同系列/属性加分或人工质量评分。\n")
    lines.append("## 1. P2 宿主资源条件 G1–G10（真实状态谓词）\n")
    lines.append("以魔弹宿主为例，`host_resources.py` 对真实引擎终态快照计算：\n")
    lines.append("- G1 卡在卡组；G2 在起手；G3 可通常召唤且通召未用；"
                 "G4 可从手牌特召；G5 可作为素材（光恶魔）；"
                 "G6 可不伤害宿主地作为素材；G7 作为素材后有墓地收益；"
                 "G8 可从卡组检索；G9 可从墓地复活；G10 可保留宿主本体。\n")
    lines.append("| 状态 | 宿主能力 | G1 | G2 | G3 | G4 | G5 | G6 | G7 | G8 | G9 | G10 |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, st in (hr.get("states") or {}).items():
        lines.append("| %s | %s | %s |" % (
            name, st.get("host_ability_active"),
            " | ".join("1" if st.get("G%d" % i + ("_in_deck", "_in_hand",
                                                 "_normal_summonable",
                                                 "_special_summonable_hand",
                                                 "_usable_as_material",
                                                 "_usable_without_harming_host",
                                                 "_extra_benefit_after_material",
                                                 "_searchable_from_deck",
                                                 "_revivable_from_gy",
                                                 "_keep_host_body")[i - 1])
                       else "0" for i in range(1, 11))))
    lines.append("\n说明：真实魔弹怪兽在场时手牌魔弹魔陷可发动（探针已验证），"
                 "被连接送墓后该能力消失；宿主本体与“另一只光恶魔”是可分离的"
                 "资源位，不能把同一只怪兽既当已消耗素材又当在场宿主。\n")
    lines.append("## 2. P3 虚拟宿主 256 向量与单变量实验\n")
    lines.append("资源类别：N=通召光恶魔身体，S=无条件自特召光恶魔，"
                 "L=必须留场维持宿主能力的光恶魔，G=作为素材后有墓地收益的"
                 "光恶魔，B=非光恶魔普通身体，D=弃牌收益件，I=独立阻抗，Z=中性。"
                 "刻魔 F=(a,b,c,d)∈{0..3}^4，共 256 向量。\n")
    lines.append("### 2.1 各宿主环境下代表向量（精确概率）\n")
    lines.append("| 环境 | 向量 | 宿主 | 刻魔单轴 | 联合终场 | 任意终场 | 额外收益 | 保通召 | 重建 |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for env, ed in (vh.get("envs") or {}).items():
        for vec in HL:
            r = (ed.get("highlight") or {}).get(vec)
            if not r:
                continue
            lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                env, vec, _num(r.get("host")), _num(r.get("fs_solo")),
                _num(r.get("joint")), _num(r.get("any")),
                _num(r.get("bonus")), _num(r.get("normal_preserved")),
                _num(r.get("recover"))))
    lines.append("\n### 2.2 非支配向量（目标：任意终场/联合/单轴/收益/保通召/"
                 "重建最大化，刻魔卡位数最小化）\n")
    lines.append("| 环境 | 非支配向量 |")
    lines.append("|---|---|")
    for env, ed in (vh.get("envs") or {}).items():
        lines.append("| %s | %s |" % (env, ", ".join(
            ed.get("pareto_vectors") or [])))
    lines.append("\n### 2.3 单变量实验 A–I（节选，完整数据见 virtual_host.json）\n")
    exp = vh.get("experiments") or {}
    for key in ("A_light_fiend_count", "B_normal_vs_special_mix",
                "C_stay_share", "D_normal_already_spent",
                "E_plain_bodies", "F_discard_beneficiary",
                "G_disruption_count", "H_extra_capacity"):
        rows = exp.get(key) or []
        if not rows:
            continue
        lines.append("**%s**\n" % key)
        lines.append("| 设置 | 1100联/任 | 1110联/任 | 1111联/任 | 3311联/任 |")
        lines.append("|---|---|---|---|---|")
        for row in rows:
            by = row.get("by_vector") or {}
            def cell(v):
                r = by.get(v) or {}
                return "%s/%s" % (_num(r.get("joint")), _num(r.get("any")))
            lines.append("| %s | %s | %s | %s | %s |" % (
                row.get("label"), cell("1100"), cell("1110"),
                cell("1111"), cell("3311")))
        lines.append("")
    lines.append("**I 交互实验**：`N×I` 与 `N/S×额外容量` 网格见 "
                 "`virtual_host.json` 的 `I_interaction_*`；结果显示联合终场"
                 "概率随宿主光恶魔数量、自特召比例与额外容量变化，而单轴概率"
                 "只随刻魔组件变化，说明不存在与环境无关的最优投入。\n")
    lines.append("## 3. P4 简化阈值精确校验\n")
    b = th.get("basic") or {}
    lines.append("简化式：`P(a,b)=1-C(40-a,5)/C(40,5)-C(40-b,5)/C(40,5)+"
                 "C(40-a-b,5)/C(40,5)`；方案 A=1100+2干扰（n+2 动点，h+2 干扰），"
                 "B=1110+1干扰（n+3,h+1），C=1111（n+4,h），总动点+干扰槽位"
                 "恒为 n+h+4。\n")
    lines.append("- 精确枚举网格合法点数：%d；A 严格击败 C 等价于 n>h-2 的"
                 "反例数：%d；A 同时严格击败 B/C 等价于 n≥h 的反例数：%d。" %
                 (b.get("ac_checked", 0), b.get("ac_mismatch_count", 0),
                  b.get("abc_mismatch_count", 0)))
    lines.append("- 平局：n=h-2 时 A=C；n=h-1 时 A=B（例如 (n,h)=(0,1) 的 A=B，"
                 "(1,2) 的 A=B，(2,4) 的 A=C，(1,4) 的 B=C）；这些点在表中明确标为平局，"
                 "不能被当作严格优势。\n")
    lines.append("| n | h | A | B | C | A>C | A>B且A>C | 平局 |")
    lines.append("|---:|---:|---:|---:|---:|---|---|---|")
    for r in (b.get("rows") or [])[:32]:
        lines.append("| %d | %d | %s | %s | %s | %s | %s | %s |" % (
            r["n"], r["h"], _num(r["A"]), _num(r["B"]), _num(r["C"]),
            r["A_gt_C"], r["A_gt_BC"], ",".join(r.get("ties") or []) or "-"))
    lines.append("\n### 3.1 放宽简化假设后的反例\n")
    lines.append("| 放宽模型 | n,h | P(A) | P(B) | P(C) | A>C | 基本条件A>C | 平局 |")
    lines.append("|---|---:|---:|---:|---:|---|---|---|")
    for name, rows in (th.get("relaxations") or {}).items():
        pick = next((r for r in rows if r.get("flips_AC") and
                     not (abs(r["A"] - r["B"]) < 1e-9 and
                          abs(r["B"] - r["C"]) < 1e-9)), rows[0])
        lines.append("| %s | %d,%d | %s | %s | %s | %s | %s | %s |" % (
            name, pick["n"], pick["h"], _num(pick["A"]), _num(pick["B"]),
            _num(pick["C"]), pick["A_gt_C"], pick["basic_cond_AC"],
            ",".join(pick.get("ties") or []) or "-"))
    lines.append("\n各反例模型含义：R1 检索重名坍缩导致独立动点数不等价；"
                 "R2 通召权被多个组件竞争；R3 阻抗同时是动点（双轴同一实体）；"
                 "R4 同名冲突/两组动点需求；R5 检索目标提前上手使多余检索件失效；"
                 "R6 L 型必须留场，消耗后失去宿主能力；R7 额外卡组容量不足使"
                 "第4个刻魔槽位失效；R8 被干扰后重建需要两份独立资源。"
                 "每个模型都存在方案排序与 n>h-2 / n≥h 不符的点，因此**不存在"
                 "普适阈值**；阈值必须由具体宿主资源、通召占用、留场约束、"
                 "额外容量与干扰条件联合决定。\n")
    lines.append("## 4. 结论\n")
    lines.append("- 在“无光恶魔/宿主必须留场/通召已被占用/额外容量受限”等不同"
                 "环境下，同一套刻魔组件的非支配比例确实不同：例如无宿主环境 "
                 "1100/1111 的优势取决于动点槽位，而联合环境下保留通召与额外"
                 "身体更关键。求解器不预设多轴必胜，允许 0000、1000、1100 等"
                 "方案成为非支配点。\n")
    lines.append("- 平局与反例必须保留；不得把简化式当普适规律，也不得把"
                 "抽象模型结果直接当真实牌组结论。\n")
    P.write_text("VIRTUAL_HOST_THRESHOLD.md", "\n".join(lines) + "\n")
    return {"path": str(P.OUT / "VIRTUAL_HOST_THRESHOLD.md")}


if __name__ == "__main__":
    P.utf8_stdio()
    write()
