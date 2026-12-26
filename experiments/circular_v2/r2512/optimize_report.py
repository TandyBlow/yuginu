"""Write HOST_COUNT_OPTIMIZATION.md from P10 JSON artifacts."""
import collections
from experiments.circular_v2.r2512 import paths as P

HL = ("0000", "1000", "1100", "1110", "1101", "1111", "2111", "3110",
      "3311")


def write():
    d = P.read_json("host_count_optimization.json", {}) or {}
    names = {}
    for k, v in (d.get("representative_decks") or {}).items():
        names[k] = v
    lines = []
    lines.append("# 真实魔弹宿主下 256 个刻魔向量的卡位优化（R25.12 P10）\n")
    lines.append("## 1. 评估方法与状态（未测 ≠ 失败）\n")
    lines.append("对全部 256 个 `(a,b,c,d)∈{0..3}^4` 向量记录详细状态；"
                 "`host_count_optimization.json` 保存每一向量的状态、代理配置、"
                 "额外容量 2/3/4 变体与非支配集合。代理环境为真实魔弹宿主卡组"
                 "分类近似：14 张魔弹怪兽、3 张手坑、额外容量 3；它是规则模型"
                 "代理，不等于 256 个向量都已逐手做过真实引擎验证。\n")
    sts = collections.Counter(v.get("status") for v in
                              (d.get("status") or {}).values())
    lines.append("| 状态 | 向量数 | 含义 |")
    lines.append("|---|---:|---|")
    meaning = {
        "p0_full_enum_and_engine_verified":
            "P0 六向量：逐向量合法 40 张牌组求解且代表路线真实引擎复验",
        "necroquip_single_engraver_engine_verified":
            "1000：单锻冶师+灵镜姬路线求解器与引擎验证，见 P1 报告",
        "pure_musket_host_engine_probe":
            "0000：纯魔弹宿主真实引擎手发/同列探针",
        "virtual_proxy_only_untested_not_failed":
            "仅代理规则模型评估，分层抽样预算尚未覆盖引擎验证；不等于不可达",
    }
    for k, n in sts.items():
        lines.append("| %s | %d | %s |" % (k, n, meaning.get(k, "")))
    lines.append("\n## 2. 各额外容量下的非支配向量\n")
    lines.append("目标：任意终场/联合/单轴/收益/保通召/重建最大化，刻魔卡位数"
                 "最小化；不把宿主与刻魔折算成单一交换率。\n")
    lines.append("| 额外容量 | 最大联合终场概率 | 最大任意终场概率 | 非支配向量 |")
    lines.append("|---:|---:|---:|---|")
    for cap, row in (d.get("pareto_by_capacity") or {}).items():
        lines.append("| %s | %.4f | %.4f | %s |" % (
            cap, row.get("max_joint", 0), row.get("max_any", 0),
            ", ".join(row.get("pareto_vectors") or [])))
    lines.append("\n注意：`max_any` 在代理模型中包含宿主轴；`max_joint` 是同时"
                 "保留宿主与刻魔终场的概率。容量 1 时联合为 0；容量 2 才开放"
                 "刻魔单轴；容量 3 才开放联合；容量 4 对代理结果无进一步增益，"
                 "但真实 15 张额外卡组中多带第 2 张凯撒/震怒/大圣棺等可增加"
                 "第二路线与重建资源。\n")
    lines.append("## 3. 代表向量（代理精确概率，非人工打分）\n")
    lines.append("| 向量 | 宿主 | 刻魔单轴 | 联合终场 | 任意终场 | 保通召 | 重建 | 刻魔卡位数 |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for k in HL:
        st = (d.get("status") or {}).get(k) or {}
        pr = st.get("proxy_profile_cap3") or {}
        lines.append("| %s | %.4f | %.4f | %.4f | %.4f | %.4f | %.4f | %d |" % (
            k, pr.get("host", 0), pr.get("fs_solo", 0),
            pr.get("joint", 0), pr.get("any", 0),
            pr.get("normal_preserved", 0), pr.get("recover", 0),
            st.get("slot_cost", 0)))
    lines.append("\n## 4. 代表比例完整卡组（40 张主卡组 + 额外）\n")
    lines.append("| 向量 | YDK | 主卡组计数（省略中性填充） | 额外 |")
    lines.append("|---|---|---|---|")
    for k, row in (d.get("representative_decks") or {}).items():
        counts = collections.Counter(row.get("main") or [])
        core = ", ".join("%s×%d" % (cid, n) for cid, n in sorted(
            counts.items()) if cid in {
                *[int(x) for x in (row.get("fcounts") or {})]})
        lines.append("| %s | `%s` | 刻魔：%s；主卡 40 张 | 额外 %d 张 |" %
                     (k, row.get("ydk"), core or "无",
                      len(row.get("extra") or [])))
    lines.append("\n所有 `musket_rep_*.ydk` 均为合法 40 张主卡组测试牌组；"
                 "`musket_pure_host.ydk` 为无刻魔宿主基线。\n")
    lines.append("## 5. 组件实际任务与新用途\n")
    for cid, role in (d.get("component_roles") or {}).items():
        lines.append("- `%s`：%s" % (cid, role))
    lines.append("- **额外副本的新用途**：第 2/3 张锻冶师既提高起手弃自身检索，"
                 "又可在墓地复活路线中重复使用；额外路里/红泪副本提高弃牌/特召"
                 "触发概率及第二身体供给；额外镇魂棺/大圣棺副本允许第一次链接"
                 "被打断后重建；额外凯撒/震怒第二副本提供第二终场选择；灵镜姬"
                 "提供接触融合新路线（仅 1 张时是额外卡组瓶颈，P1 禁止灵镜姬"
                 "时 5 状态无路线）。\n")
    lines.append("## 6. 能力得失与无刻魔环境\n")
    lines.append("- 不带刻魔：保留魔弹宿主手发魔陷、同列触发与独立阻抗，"
                 "失去镇魂棺/锻冶师/凯撒/灵镜姬带来的刻魔单轴与联合终场；"
                 "在“宿主必须留场/通召已被占用/手坑预算优先”的环境下，"
                 "代理非支配集合包含 0000，且卡位竞争报告显示手坑→刻魔会以 "
                 "-10% 独立阻抗换 +10.6% 刻魔终场，不能预设多轴必胜。\n")
    lines.append("- 带刻魔但不保留宿主：`hand_activation_after_consuming_host` "
                 "真实引擎证明唯一魔弹怪兽作为连接素材后失去手牌魔弹魔陷发动"
                 "权限；只有用另一只光恶魔（如路里）承担镇魂棺素材时，"
                 "`keep_host_joint_line` 才能同时保留宿主与凯撒+灵镜姬终场。\n")
    lines.append("- 带刻魔并保留宿主：需要额外光恶魔身体、更多额外卡组位与"
                 "手牌资源；能力集合不同，故本报告保留所有非支配终场而不是"
                 "把“凯撒=几次魔弹干扰”换算成单一分数。\n")
    lines.append("## 7. 结论\n")
    lines.append("相同刻魔组件在不同宿主条件下产生不同非支配比例：无宿主"
                 "光恶魔时 1110/1111 只是单轴动点增量；有可保留宿主且额外"
                 "容量≥3 时，必须投入能提供第二光恶魔身体的组件（路里/红泪）"
                 "才能同时保留宿主与联合终场；额外容量不足或宿主能力价值高时"
                 "0000/1000 等低投入方案保留在非支配集合。未测向量明确标为"
                 "未验证而非不可达。\n")
    P.write_text("HOST_COUNT_OPTIMIZATION.md", "\n".join(lines) + "\n")


if __name__ == "__main__":
    P.utf8_stdio()
    write()
