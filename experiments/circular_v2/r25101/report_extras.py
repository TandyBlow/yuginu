"""Report parts: package, interference, virtual oracle."""
import json

from experiments.circular_v2.r25101 import paths as P


def _load(name, default=None):
    p = P.OUT / name
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def package():
    d = _load("package_compare.json", {}) or {}
    out = ["# 卡组组件比较（P11）", "",
           "| cid | 卡名 | 路线角色 | 1/2/3 张效用 |", "|---|---|---|---|"]
    for c in d.get("components") or ():
        cp = c.get("copies") or {}
        out.append("| %s | %s | %s | 1:%s；2:%s；3:%s |" % (
            c.get("cid"), c.get("name"), ",".join(c.get("route_roles") or []),
            cp.get("1"), cp.get("2"), cp.get("3")))
    out += ["", "## 非支配组件方案", ""]
    for plan in d.get("plans") or ():
        out.append("### %s" % plan.get("plan_id"))
        out.append("- 指定组件数：%s；未指定补位：%s；通召需求=%s；起手卡需求=%s" % (
            plan.get("specified_count"), plan.get("unspecified_slots"),
            plan.get("normal_summon_need"), plan.get("opening_card_need")))
        out.append("- 主卡：%s" % ", ".join(
            "%s×%s" % (x["name"], x["count"])
            for x in plan.get("specified_main") or []))
        out.append("- 额外：%s" % ", ".join(
            "%s×%s" % (x["name"], x["count"])
            for x in plan.get("specified_extra") or []))
        out.append("- 取舍：%s" % "；".join(plan.get("tradeoffs") or []))
    out += ["", "原则：路线资源更少不等于删除旧卡；上表保留多套非支配方案，"
                "未指定槽位不默认补满 40 张。"]
    return "\n".join(out) + "\n"


def interference():
    d = _load("interference_compare.json", {}) or {}
    out = ["# 手坑干扰比较（P12）", "",
           "| 手坑 | 原路线窗口 | 原ok | 路里窗口 | 路里ok | 原终场 | 路里终场 |",
           "|---|---|---|---|---|---|---|"]
    for r in d.get("comparison") or ():
        out.append("| %s(%s) | %s | %s | %s | %s | %s | %s |" % (
            r.get("name"), r.get("trap"), r.get("orig_window"),
            r.get("orig_ok"), r.get("lur_window"), r.get("lur_ok"),
            str(r.get("orig_final_field"))[:120],
            str(r.get("lur_final_field"))[:120]))
    out += ["", "## 汇总", ""]
    for tag in ("original", "lurrie_improved"):
        v = d.get(tag) or {}
        if v:
            out.append("- **%s** `%s`: %s" % (
                tag, v.get("route_id"),
                (v.get("probe") or {}).get("summary")))
    out += ["", "说明：引擎从被干扰后的真实状态继续，不回滚、不补资源；"
                "未注入窗口与注入后失败分别计数。路里路线未使用通常召唤，"
                "在被阻止继续展开时仍保留通召权，但失去墓地镇魂棺的对手回合线。"]
    return "\n".join(out) + "\n"


def virtual():
    d = _load("virtual_oracle.json", {}) or {}
    out = ["# 虚拟穷举对照（P13）", "",
           "通过 %s/%s 个 A–O 案例。" % (d.get("passed"), d.get("n_cases")),
           "", "| 案例 | 问题 | 期望 | 结果 |", "|---|---|---|---|"]
    for c in d.get("cases") or ():
        out.append("| %s | %s | %s | %s |" % (
            c.get("case"), c.get("ask"), c.get("expected"),
            str(c.get("got"))[:220]))
    out += ["", "限制：这是抽象资源/能力模型穷举对照，不替代真实引擎重放。"]
    return "\n".join(out) + "\n"
