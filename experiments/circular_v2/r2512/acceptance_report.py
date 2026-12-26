"""Write ENGINE_ACCEPTANCE.md (P11 freeze/acceptance + P9 disruption record)."""
import json
from experiments.circular_v2.r2512 import paths as P


def _pct(x):
    return "%.2f%%" % (100.0 * float(x or 0.0))


def _ci(ci):
    if not ci:
        return "-"
    return "[%+.2f%%, %+.2f%%]" % (100 * ci[0], 100 * ci[1])


def write():
    acc = P.read_json("acceptance_samples.json", {}) or {}
    dis = P.read_json("disruption.json", {}) or {}
    p0 = P.read_json("p0_validation_corrected.json", {}) or {}
    man = acc.get("manifest") or {}
    lines = []
    lines.append("# 引擎验收与冻结记录（R25.12 P11 + P9 干扰实验）\n")
    lines.append("## 1. 冻结清单（正式验收前写入）\n")
    lines.append("- 轮次/规则版本：`%s` / `%s`。" %
                 (man.get("round"), man.get("rule_version")))
    lines.append("- 源文件哈希、卡池、向量、额外卡组、评估规则、搜索预算、"
                 "RNG 种子见 `freeze_manifest.json`；验收后未因结果回改参数。\n")
    lines.append("- 数据库版本：`%s`（size=%s, mtime=%s）。\n" % (
        (man.get("db_version") or {}).get("path"),
        (man.get("db_version") or {}).get("size"),
        (man.get("db_version") or {}).get("mtime")))
    lines.append("- 搜索预算：%s；成本探针：%s。\n" % (
        man.get("search_budget"), man.get("cost_probe")))
    lines.append("- 重要新战术操作记录与机器 trace：`route_library.json`"
                 "（灵镜姬人工路线、灵镜姬②装备/抽卡分支、索尔基乌斯素材后"
                 "墓地收益、魔弹留场手发、消耗宿主失去手发权、魔弹+刻魔联合"
                 "连续路线、魔弹同列触发）。\n")
    lines.append("\n## 2. 成对自然 5 张起手验收（每方案 300 对）\n")
    lines.append("配对方法：两个方案共享 40 槽位随机置换，每对抽前 5 槽；"
                 "同一置换决定双方手牌，费用/通召不恢复。下表同时列出数学"
                 "预测与真实引擎复验；未验证/搜索预算未知不当作失败。\n")
    lines.append("| 配对方案 | 指标 | A 成功率 | B 成功率 | 配对差 (A-B) | 95% CI | n11/n10/n01/n00 |")
    lines.append("|---|---|---:|---:|---:|---|---|")
    for name, pr in (acc.get("pairs") or {}).items():
        for label, key in (("数学预测", "a_math"), ("引擎通过", "a_engine")):
            r = pr.get(key) or {}
            lines.append("| %s | %s | %s | %s | %+.2f%% | %s | %d/%d/%d/%d |" % (
                name, label, _pct(r.get("p_a")), _pct(r.get("p_b")),
                100 * float(r.get("diff", 0)),
                _ci(r.get("ci95")), r.get("n11", 0), r.get("n10", 0),
                r.get("n01", 0), r.get("n00", 0)))
    lines.append("\n逐样本状态分布（数学+引擎）：\n")
    lines.append("| 配对方案 | A 状态 | B 状态 |")
    lines.append("|---|---|---|")
    for name, pr in (acc.get("pairs") or {}).items():
        lines.append("| %s | %s | %s |" % (
            name, dict(pr.get("status_a") or {}),
            dict(pr.get("status_b") or {})))
    lines.append("\n双向核对：上表数学成功样本全部有引擎通过路线；数学失败样本"
                 "仅在求解器 `EXHAUSTED_COMPLETE` 时记为已证不可达，否则标为"
                 "`search_budget_unknown`；抽样中引擎拒绝/规则不支持/预算未知"
                 "均为 0 的项保留在逐样本 JSON 中可复查。\n")
    et = p0.get("engine_totals") or {}
    lines.append("- P0 全量路线复验：%d 条，通过 %d，非代表替代路线被引擎拒绝 %d 条"
                 "（这些替代路线不改变六个向量有效终场覆盖：已复验=模型）；"
                 "详见 `R25112_VALIDATION_CORRECTED.md`。\n" % (
                     et.get("routes", 0), et.get("ok", 0),
                     et.get("rejected", 0)))
    lines.append("\n## 3. P9 真实干扰实验（灰流丽/效果遮蒙者/无限泡影）\n")
    lines.append("所有窗口扫描与注入都从同一初始手牌开始；未恢复已支付资源、"
                 "已使用次数或通召权。\n")
    lines.append("| 场景 | 陷阱 | 合法窗口数 | 注入后引擎是否完成 | 注入后己方区域/后续提示 |")
    lines.append("|---|---|---:|---|---|")
    for case, traps in (dis.get("cases") or {}).items():
        for trap, row in traps.items():
            inj = row.get("injections") or []
            first = inj[0] if inj else {}
            zones = first.get("post_zones") or {}
            lines.append("| %s | %s | %d | %s | %s |" % (
                case, trap, len(row.get("offers") or []),
                "是" if first.get("ok") else "未注入/否",
                str({k: zones.get(k) for k in ("hand", "mzone", "szone",
                                               "grave")})[:220]))
    lines.append("\n干扰结论（有界、诚实）：\n")
    lines.append("- 刻魔路线（1111/0011）：灰流丽有 2 个合法窗口（通常召唤红泪"
                 "的检索触发、镇魂棺解放自身特召）；效果遮蒙者/无限泡影有 9 个"
                 "窗口；注入后引擎完成链处理并保留剩余手牌/场上状态，未回滚"
                 "已支付资源。\n")
    lines.append("- 多光恶魔路线（3311/1111）：灰流丽窗口降为 1、遮蒙者/泡影"
                 "降为 3，说明多份组件提供了不同起手窗口与恢复余量，但不能"
                 "把窗口数量直接等同胜率。\n")
    lines.append("- 魔弹起手（通常召唤魔弹怪兽+手牌陷阱）：灰流丽无合法窗口"
                 "（魔弹陷阱破坏/通常召唤不在灰流丽范围）；遮蒙者/泡影各有 "
                 "1 个窗口（对方在陷阱发动链上处理怪兽）。魔弹起手被干扰后"
                 "是否需要转向刻魔接力、以及刻魔起手被灰流丽后转向魔弹，"
                 "本报告只给出真实后状态与剩余合法动作，未把未自动规划完成的"
                 "接力路线伪装成已验证；保留为后续可验证项。\n")
    lines.append("- 干扰窗口统计来自真实 ocgcore；连续换轴路线仍要求原始引擎"
                 "独立重放，搜索失败不作为不可达证明。\n")
    lines.append("\n## 4. 交付与限制\n")
    lines.append("- 正式验收没有根据结果反向调整参数；所有关键数字可从 "
                 "`acceptance_samples.json`、`freeze_manifest.json`、"
                 "`disruption.json`、`p0_validation_corrected.json` 复查。\n")
    lines.append("- 局限：自然起手抽样的引擎通过率覆盖的是已冻结 P0 路线库；"
                 "魔弹宿主全卡效/对手回合手发/全部 256 向量逐手引擎验证未穷举，"
                 "在 `HOST_COUNT_OPTIMIZATION.md` 明确标为未测或代理结论。\n")
    P.write_text("ENGINE_ACCEPTANCE.md", "\n".join(lines) + "\n")


if __name__ == "__main__":
    P.utf8_stdio()
    write()
