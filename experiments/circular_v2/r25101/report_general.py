"""Report parts: generalization, performance, Q1-Q24 round report, player guide."""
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


def generalization():
    d = _load("generalization_r25101.json", {}) or {}
    out = ["# 泛化报告（P14）", "",
           "冻结刻魔算法/参数后，冷启动运行以下主题；替换答案未预设：", "",
           "| 卡号 | 名称 | 搜索状态 | 路线数 | 引擎 | 替换计划 | 优化状态 |",
           "|---|---|---|---|---|---|---|"]
    for t in d.get("targets") or ():
        ev = t.get("engine_verify_top") or {}
        out.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            t.get("cid"), t.get("name"), t.get("search_status"),
            t.get("n_routes"), ev.get("status"),
            (t.get("replacement_plan") or {}).get("ok"),
            (t.get("optimize") or {}).get("status")))
    out += ["", "## 说明", ""]
    for t in d.get("targets") or ():
        out.append("- **%s** (%s): 名称解析=%s；优化=%s" % (
            t.get("name"), t.get("cid"), t.get("resolve_note"),
            str(t.get("optimize"))[:260]))
    out += ["", "## 负面结果与状态边界", "",
            "- **名称解析**：`超阶乘至拉普拉斯`、`耀圣小红`、`救援ACE` 在本地 DB 无完全同名"
            "记录，已使用最近匹配并保留原名称说明。",
            "- **`PROVEN_IMPOSSIBLE` 的有限域**：`斩机超阶乘`、`耀圣之花诗 卢西娜`、"
            "`魔女的一击` 的初始域为“起手仅目标卡、无其他卡、无对手事件”，"
            "在该域内首步无合法动作即 exhausted；不能据此推断含配合卡的完整主题不可行。"
            "`魔女的一击` 四卡主动触发需要对手事件语义，本轮未求解（域外 UNSUPPORTED）。",
            "- **`斩机圆武` 引擎拒绝**：形式搜索找到 14 条路线，但排序后首条"
            "“圆武①特召自身→圆武②检索斩机方程式”被真实引擎拒绝（场上有圆武、"
            "墓地西格马正确，但手牌无方程式）。核对卡文：圆武②要求在场时"
            "另有「斩机」怪兽召唤·特殊召唤，模型误把自身特召当作②的触发，"
            "属 V2 触发条件过近似；单步路线 `r25101-cdd35ffa9126`（仅①）引擎验证通过。",
            "- **`愚蠢的埋葬`**：`BUDGET_EXHAUSTED`（15s 时间预算耗尽，未穷举）。",
            "- **`冰结界的镜魔师`**：找到 1 条引擎验证路线，但替换计划为"
            "`no_concrete_search`（路线不含具体检索实体），优化状态 `UNSUPPORTED`。"]
    return "\n".join(out) + "\n"


def performance():
    d = _load("perf_r25101.json", {}) or {}
    rp = _load("reproduction.json", {}) or {}
    out = ["# 性能与状态报告（P17）", "",
           "## 基本指标", "",
           "```json",
           json.dumps({k: d.get(k) for k in (
               "pool", "formal_first_layer", "state_key_ms", "r2510_search",
               "formal_discover", "route_optimizer", "memory_rss_mb",
               "seconds")}, ensure_ascii=False, indent=1)[:3500], "```",
           "", "## 冷/热缓存", ""]
    idx = (d.get("r2510_index") or {})
    out.append("- 索引参数（冻结 perf.json，其中 252.36s 已撤回）：`%s`" % str(idx)[:600])
    out.append("- 冷启动重建：`%s`" % str(rp.get("cold_index")))
    out.append("- 注：上表 `r2510_search` 为 R25.10 冻结记录（已撤回）；"
               "修复缓存后冷启动实测 377 展开/9.56s，未缓存冷启动 42 展开/20.62s，"
               "见 `R2510_REPRODUCTION.md`。")
    out += ["", "## 统一状态", "",
            "`VERIFIED`, `PROVEN_IMPOSSIBLE`, `BUDGET_EXHAUSTED`, "
            "`UNSUPPORTED`, `ENGINE_REJECTED`, `NOT_ATTEMPTED`, `UNKNOWN`",
            "", "## 预算与截断", "",
            "- 形式搜索：`max_expansions`、`time_limit`、`max_depth`、`per_branch_cap`、`frontier_cap` 均显式记录在结果 JSON 的 `stats.budget`。",
            "- 人工评分/候选截断/签名去重/结果16截断：形式路径已移除；旧 R25.10 保留作对照。",
            "- `PROVEN_IMPOSSIBLE` 仅在 `stats.stop_reason == exhausted` 且有限搜索域完整枚举时给出。"]
    return "\n".join(out) + "\n"




def round_report():
    rows = _qrows()
    out = ["# R25.10.1 总报告", "",
           "## 直接回答 Q1–Q24", "", "| # | 问题 | 回答 |", "|---|---|---|"]
    for q, ask, ans in rows:
        out.append("| %s | %s | %s |" % (q, ask, str(ans).replace("|", "/")))
    out += ["", "## 关键交付", "",
            "- `R2510_REPRODUCTION.md` 复现与原数字撤回",
            "- `LURRIE_FAILURE_AUDIT.md` 路里 24 阶段与 A–J 对照",
            "- `TARGET_BRANCH_MATRIX.md` 61 目标 A–F 矩阵",
            "- `ROUTE_OPTIMIZATION_MODEL.md` / `ROUTE_REPLACEMENT_EXPERIMENT.md`",
            "- `ENDPOINT_CONTINUATION.md` / `PACKAGE_COMPARISON.md`",
            "- `INTERFERENCE_COMPARISON.md` / `GENERALIZATION_REPORT.md`",
            "- `PERFORMANCE_REPORT.md` / `VIRTUAL_ORACLE.md`",
            "- `PLAYER_ROUTE_GUIDE.md` 面向玩家的中文路线指南",
            "", "## 诚实声明", "",
            "- 负面结果与反例保留在 JSON/Markdown；未把预算耗尽/引擎拒绝/"
            "语义不支持混为同一状态。",
            "- 路里一卡线严格意义上不是原路线的完全能力支配（失去墓地镇魂棺）；"
            "它节省起手与通召，是多目标非支配路线。",
            "- 天国之乱①在原终场缺额外融合目标，引擎实测不可发动；"
            "加入额外融合目标后原路线可发动，路里路线仍不可。" ]
    return "\n".join(out) + "\n"


def player_guide():
    return "\n".join([
        "# 玩家路线指南（R25.10.1）", "",
        "## 一卡启动（魔轰神 路里）", "",
        "1. 发动「刻魔的咏圣」①：从卡组检索「魔轰神 路里」。",
        "2. 咏圣①后续丢弃路里；路里①强制触发，从墓地特殊召唤。",
        "3. 用路里连接召唤「刻魔的镇魂棺」。",
        "4. 镇魂棺①解放自身，从卡组特殊召唤「红泪之魔 落泪」。",
        "5. 红泪①堆「刻印群魔的刻魔锻冶师」进墓；锻冶师③把墓地1只其他恶魔族·光属性怪兽"
        "（路里）返回卡组/额外，自己特殊召唤。",
        "6. 红泪+锻冶师连接召唤「刻魔的大圣棺」。",
        "7. 大圣棺①用墓地路里+锻冶师（返还卡组）融合召唤「大气吸收者」。",
        "8. 大气吸收者①从卡组送「夜明之光 布幽」进墓；布幽②从卡组检索「天国之乱」。",
        "", "终场：大圣棺 + 大气吸收者，手牌天国之乱，墓地咏圣/红泪/布幽。",
        "代价：不能用墓地镇魂棺，红泪③对手回合线与镇魂棺②装备不可用；"
        "天国之乱①还需额外卡组再带1只可用融合目标才可发动。",
        "", "## 两张起手（光道恶魔 魏丝）", "",
        "起手需要咏圣 + 1张恶魔族·光属性手卡（作为咏圣①丢弃代价）。",
        "后续同上，但通常召唤魏丝并用魏丝连接镇魂棺；终场保留墓地镇魂棺，"
        "可发动红泪③（对手回合）和镇魂棺②。",
        "", "## 天国之乱怎么用", "",
        "- 只有天国之乱在手，而额外卡组没有融合目标时：不能发动。",
        "- 额外加「刻魔 落泪之日」或第2张「大气吸收者」，且墓地有红泪+镇魂棺"
        "（原路线）：可以发动①，把墓地素材返回卡组融合召唤。",
        "- 路里路线墓地只有红泪(光)+布幽(暗)，上述两个融合目标都不满足，仍不能发动。",
    ]) + "\n"


def event_model():
    return "\n".join([
        "# 事件与触发模型（P4）", "",
        "- 统一字段：`event_type, affected_entities, previous_locations, "
        "current_locations, reason, reason_effect, reason_player, controller, "
        "owner, source_entity, turn, phase, chain_id, sequence, timing`。",
        "- 区分效果丢弃/代价丢弃、手卡→墓地/卡组→墓地、破坏/素材、检索后丢弃、"
        "强制/可选、同时触发排序、HOPT、离场后的区域校验。",
        "- 测试：`tests/test_r25101_events.py`（8 项）覆盖事件字段、"
        "路里强制触发、迪夫可选、克露丝强制、35699 误触发回归、"
        "卡组检索事件、可选时点错失。",
        "- 已知语义缺口：连锁/发动无效的完整结算、对手事件、部分 V2 未建模"
        "条件（见 heuristic_audit 与端点报告）；正式路线一律以真实引擎重放兜底。",
    ]) + "\n"


def write():
    P.ensure()
    files = {
        "GENERALIZATION_REPORT.md": generalization(),
        "PERFORMANCE_REPORT.md": performance(),
        "ROUND25101_REPORT.md": round_report(),
        "PLAYER_ROUTE_GUIDE.md": player_guide(),
        "EVENT_MODEL.md": event_model(),
    }
    for name, text in files.items():
        (P.OUT / name).write_text(text, encoding="utf-8")
    return sorted(files)

from experiments.circular_v2.r25101.q_answers import _qrows
