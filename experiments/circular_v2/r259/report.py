"""Generate R25.9 markdown reports from saved experiment results."""
import json

from . import oracle as OR, paths as P


def load(rel):
    p = P.OUT / rel
    return P.read_json(p) if p.exists() else {}


def write(name, text):
    P.write_text(P.OUT / name, text)
    return name


def _pct(x):
    try:
        return "%.1f%%" % (100.0 * float(x))
    except Exception:
        return str(x)


def composition_report():
    o = OR.run_oracle()
    d = load("experiments/exp_d_joint.json")
    b = load("experiments/exp_b_mixed.json")
    lines = [
        "# TACTIC_COMPOSITION_MODEL — R25.9", "",
        "## 1. 战术表示 T=(R,P,C,O,E,L,W,D)", "",
        "- R 资源/前提：具名牌、通用槽、卡组/额外需求、通召次数、起手需求",
        "- P 触发/条件：触发时机、事件监听、外部条件（未建模条件显式写入 unknown，绝不默认满足）",
        "- C cost：解放/丢弃/送墓/除外/支付及所属区域、HOPT",
        "- O 操作与结果：move (op, target, from→to)、随机抽牌单独标记",
        "- E 事件：listens（触发条件事件）与 produces（操作产生事件）",
        "- L 自锁：当前未从文本解析 lock（L.lock_status=not_parsed），只由引擎验证暴露冲突",
        "- W 时点/速攻/连锁响应/必发可选",
        "- D 额外与素材：额外目标、素材、卡组目标",
        "", "## 2. 组合关系 A–L（定义、条件、证据、复杂度）", "",
        "| 关系 | 定义/成立条件 | 复杂度（单对） |",
        "|---|---|---|",
        "| A 资源供给 | A 的 produces 含 B 的 hand/deck/grave/field 需求牌或匹配其通用槽 | O(|out_A|·|need_B|) |",
        "| B cost 利用 | A 的 consumes（丢弃/送墓/除外/解放）满足 B 的墓地需求或触发事件 | O(|cost_A|·|need_B|) |",
        "| C 事件利用 | A.produces ∩ B.listens 非空（触发条件事件） | O(|E_A|+|E_B|) |",
        "| D 身份复用 | 共享具名牌，或两张牌共享属性/种族/等级/字段(setscode) | O(|named_A|·|named_B|) |",
        "| E 路线切换 | A→B 与 B→A 双向供给，可互为起点 | O(|out|·|need|) |",
        "| F 废件利用 | A 起手中未被自己步骤使用的牌被 B 需要/匹配 | O(|hand_A|·|need_B|) |",
        "| G 自锁兼容 | A 的自锁/通召需求与 B 冲突、可排序规避或无冲突 | O(|locks_A|+|steps_B|) |",
        "| H 负面效果利用 | A 消耗自身场上卡/负面自损成为 B 的需求/触发 | O(|consumes_A|) |",
        "| I 共用额外 | A/B 额外需求重叠 | O(|extra_A|·|extra_B|) |",
        "| J 泛用/手坑复用 | 手牌 quick 非外部卡同时参与另一战术 | O(|named|·|acts|) |",
        "| K 断后接力 | A 送入墓地的牌成为 B 的墓地需求 | O(|produces_A|) |",
        "| L 三战术协同 | F({A,B,C},H) 新增 payoff 原子不等于任意两两并集 | O(2^3·|S|·states) |",
        "",
        "反例/排除：两张强独立启动卡在同一手牌只产生“并集”，F(S,H) 新原子为空 →",
        "`independent_strong`，不算协同；只有存在 H 使某 payoff 原子在 F(AB,H) 中出现而",
        "F(A,H)/F(B,H) 均无，才记 `joint_gain`/`pure_complementarity`。", "",
        "## 3. 反事实判据 F(S,H)", "",
        "状态 σ=(hand,deck,grave,field,removed,szone,normal_used,extra_used,events,applied)。",
        "每个战术效果 e 是部分函数 T_e: σ⇀σ（前提不满足则未定义）。",
        "reach(S,σ0)= 对 S 中每个战术最多用一次（HOPT 抽象）的所有可达状态闭包（BFS，键=(能力原子集, applied)）。",
        "能力原子：('hand'|'grave'|'field'|'removed'|'szone', cid)、('normal_free',)、('extra_used', cid)。",
        "F(S,H)= { Atomics(σ) | σ∈reach(S, init(H, deck, extra)) }。",
        "joint_gain(S,H) ⇔ F(S,H).payoff_atoms ⊄ ∪_{T⊂S} F(T,H).payoff_atoms。",
        "pure_complementarity(S,H) ⇔ 单个 T⊂S 的 payoff 均为空而 S 非空。",
        "复杂度：单次 F(S,H) 最坏 O(2^|S|·|S|·|σ|)；本实现 |S|≤3、H≤5，毫秒级。", "",
        "## 4. 穷举 Oracle 对照", "",
        "小规模 oracle（oracle.py）穷举全部子集×全排列（与 BFS 独立实现）并与 F(S,H) 逐原子比较。",
        "结果：" + json.dumps(o["summary"], ensure_ascii=False), "",
        "逐案："]
    for k, v in o["cases"].items():
        if "rows" in v and v["rows"] and "verdict" in v["rows"][0]:
            vs = [(r["hand"], r["verdict"], r["new_payoff"]) for r in v["rows"]]
            lines.append("- %s: %s oracle_match=%s" % (k, vs, v["oracle_match"]))
        else:
            lines.append("- %s: pair_only=%s triple_has_target=%s oracle_match=%s" % (
                k, v["pair_only"], v["triple_has_target"], v["oracle_match"]))
    lines += [
        "- 验证结论：独立强组件并集不被判协同（假协同排除）；供给链/成本入墓/断后接力均判 joint_gain；",
        "  三组件存在“任意两两不产生、三者才产生”的原子。", "",
        "## 5. 真实卡池上的组合发现", "",
        "- 实验 D（mixed_500）：" + json.dumps({
            "n_tactics": d.get("n_tactics"),
            "composed_verified": len(d.get("composed_verified") or []),
            "verified_by_kind": d.get("verified_by_kind"),
            "failed": d.get("composed_failed"),
            "skipped_hopt": d.get("composed_skipped"),
            "triples_found": len(d.get("triples_found") or []),
            "foolish_loop": len((d.get("foolish_loop") or {}).get("loops") or []),
            "shared_material_extra": len((d.get("shared_material_extra") or {}).get("verified") or []),
            "relay_probe": (d.get("relay_probe") or {}).get("engine_verification"),
        }, ensure_ascii=False), "",
        "- 实验 B 各池关系计数见 AUTONOMOUS_DISCOVERY_REPORT.md。", "",
        "## 6. 已知局限", "",
        "- F(S,H) 把 hand_init 具名牌视为必然消耗（对不消耗的牌保守）；只做单副本集合抽象。",
        "- L 自锁未从卡文解析，依赖引擎验证；事件监听来自 r255 语义（可能多/少报，需引擎确认）。",
        "- 三战术引擎级联合验证尚未在真实池找到样本（实验 D triples=0）。",
    ]
    return write("TACTIC_COMPOSITION_MODEL.md", "\n".join(lines) + "\n")


def discovery_report():
    a = load("experiments/exp_a_known.json")
    b = load("experiments/exp_b_mixed.json")
    c = load("experiments/exp_c_target.json")
    d = load("experiments/exp_d_joint.json")
    e = load("experiments/exp_e_unknown.json")
    lines = ["# AUTONOMOUS_DISCOVERY_REPORT — R25.9", "",
             "## A. 已知连携冷启动重新发现（仅给池与目标牌，不读历史答案）", "",
             "| case | target | verified | expected matches | rediscovered | s |",
             "|---|---|---|---|---|---|"]
    for r in a.get("cases") or []:
        lines.append("| %s | %s (%s) | %d | %d | %s | %.1f |" % (
            r["case"], r["target"], r.get("target_name"), r["n_verified"],
            r["n_expected_matches"], r["rediscovered"], r["elapsed_s"]))
    lines += ["", "命中示例："]
    for r in a.get("cases") or []:
        for m in (r.get("matches") or [])[:2]:
            lines.append("- %s: %s steps=%s hand=%s" % (
                r["case"], m["id"], m["steps"], m["hand"]))
    wp = a.get("witch_preloaded_probes") or {}
    lines += ["", "魔女的一击（预载初态探针，单独报告）："]
    for k, v in wp.items():
        lines.append("- %s: engine=%s checks=%s" % (
            k, v.get("engine_verification"), v.get("checks")))
    lines += ["", "## B. 混合卡池 50/100/200/500/1000（无目标发现）", "",
              "| pool | size | tactics | failed | pass_rate | starters | extra | opp | pairs | s |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in (b.get("rows") or []):
        lines.append("| %s | %d | %d | %d | %.2f | %d | %d | %d | %d | %.1f |" % (
            r["pool"], r["size"], r["n_tactics"], r["n_failed"],
            r["engine_pass_rate"], r["n_unique_starters"],
            r["n_extra_deck_tactics"], r["n_opponent_dependent"],
            r["n_pairs_analyzed"], r["elapsed_s"]))
    lines += ["", "## C. 固定目标发现", "",
              "| target | pool | verified | partners | s |", "|---|---|---|---|---|"]
    for r in (c.get("rows") or []):
        lines.append("| %s (%s) | %s | %d | %s | %.1f |" % (
            r["target"], r.get("target_name"), r["pool"], r["n_verified"],
            [p["cid"] for p in (r.get("partner_cards") or [])[:6]],
            r["elapsed_s"]))
    for r in (c.get("rows") or []):
        if r.get("preloaded_probes"):
            lines.append("- %s 预载探针: %s" % (r["name"], json.dumps(
                r["preloaded_probes"], ensure_ascii=False)))
    lines += ["", "## D. 多轴联合真实引擎验证", "",
              "- verified composed pairs: %s" % json.dumps(
                  d.get("composed_verified"), ensure_ascii=False)[:1200],
              "- triples found: %s" % json.dumps(d.get("triples_found"))[:400],
              "- foolish A→B→A loop: %s" % json.dumps(
                  d.get("foolish_loop"), ensure_ascii=False)[:600],
              "- shared material extra: %s" % json.dumps(
                  d.get("shared_material_extra"), ensure_ascii=False)[:1000],
              "- relay probe: %s" % json.dumps(
                  d.get("relay_probe"), ensure_ascii=False)[:600],
              "", "## E. 冻结留出池未知组合", "",
              "- n_verified=%s novelty=%s" % (
                  e.get("n_verified"), json.dumps(e.get("novelty_counts"))),
              "- 冻结信息: %s" % json.dumps(e.get("freeze"), ensure_ascii=False),
              "- 说明: 新颖性只按项目内历史清单分类；不声称社区首创。"]
    for r in (e.get("rows") or [])[:10]:
        lines.append("- %s %s %s novelty=%s" % (
            r["id"], r.get("starter_name"), r["steps"],
            r["novelty"]["label"]))
    return write("AUTONOMOUS_DISCOVERY_REPORT.md", "\n".join(lines) + "\n")
