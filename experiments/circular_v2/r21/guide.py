"""Generate Chinese deck operation manuals from verified engine routes."""
import json
import time
from collections import Counter
from pathlib import Path

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r16.verify_route import verify_route
from ..r17.backend import shared_corpus_instance
from ..r20 import plan_runner
from . import library as L
from . import narrate as N
from . import paths
from . import policy as POL

GUIDE_SEEDS = tuple(range(20001, 20041)) + tuple(range(31001, 31025))
PROFILES = {
    "yaosheng": {"zh": "耀圣", "deck_key": "user_yaosheng",
                 "opp_key": "user_zhanji"},
    "zhanji": {"zh": "斩机", "deck_key": "user_zhanji",
               "opp_key": "user_yaosheng"},
}


def _opp(profile):
    return paths.ROOT / paths.R20_DECKS[PROFILES[profile]["opp_key"]] \
        if hasattr(paths, "R20_DECKS") else \
        paths.ROOT / "experiments/circular_v2/r5_decks/" + (
            "原神.ydk" if profile == "yaosheng" else "耀圣.ydk")


def _zh_path(profile):
    from ..r20 import paths as P20
    return paths.ROOT / P20.DECKS[PROFILES[profile]["opp_key"]]


def _library_for(profile):
    p = paths.OUT / "libraries" / f"{profile}_r21_library.json"
    if p.exists():
        return p
    return paths.R20_OUT / "tactics_db_final.json"


def find_routes(profile, deck, lib_path, max_routes=8, max_seeds=40,
                corpus=None):
    corpus = corpus or shared_corpus_instance()
    opp = _zh_path(profile)
    lib = L.load_library(str(lib_path))
    dc, ec = L.deck_counts(deck)
    stats = L.empirical_stats_from_audit()
    mass = L.tactic_masses(lib, dc, ec)
    out, seen_tid, seen_hands = [], set(), []
    tried = 0
    for seed in GUIDE_SEEDS[:max_seeds]:
        spec, meta = decks.build_initial_state(
            str(deck), str(opp), seed=int(seed), self_player=1)
        opening = [int(c) for c in meta["expected_self_opening"]] + \
            [int(meta["expected_next_draw_self"])]
        root = prefix_to_turn(spec, player=1, corpus=corpus).get(
            "prefix") or []
        matched = L.match_tactics(opening, dc, ec, lib)
        if not matched:
            continue
        matched = POL.selection_order(matched, "coverage", stats, mass)
        for t in matched[:4]:
            tried += 1
            plan = {"plan_id": t["plan_id"], "tactic_id": t["tactic_id"],
                    "ops": t["ops"]}
            r = plan_runner.run_plan(
                spec, plan, viewer=1, root_prefix=root, tier="T1",
                max_nodes=200, time_limit=2.0, corpus=corpus)
            ok = bool(r.get("ok") and (r.get("verified") or {}).get("ok"))
            if not ok:
                continue
            hand = tuple(sorted(opening))
            tid = t["tactic_id"]
            if tid in seen_tid:
                if any(len(set(hand) ^ set(h)) < 2 for h in seen_hands):
                    continue
            chk = verify_route(spec, r["route"], 1, corpus=corpus)
            w = chk.get("win") or {}
            if not (chk.get("ok") and w.get("status") == "WIN_SELF"):
                continue
            rec = {
                "seed": int(seed), "tactic_id": tid, "opening_hand": opening,
                "root_prefix_len": len(root), "route": r["route"],
                "route_len": r.get("route_len"),
                "executed_ops": r.get("executed_ops"),
                "planned_ops": r.get("planned_ops"),
                "final_lp": (r.get("verified") or {}).get("final_lp"),
                "verify_ok": True, "tactic": t,
            }
            out.append(rec)
            seen_tid.add(tid)
            seen_hands.append(hand)
            break
        if len(out) >= max_routes:
            break
    return {"routes": out, "tried": tried,
            "opp": str(opp), "lib_path": str(lib_path)}


def _clause_text(t):
    parts = []
    for cl in t.get("clauses") or []:
        hm = cl.get("hand_min") or {}
        if hm:
            parts.append("起手至少" + "、".join(
                f"{N._card_zh(int(c))}×{n}" for c, n in hm.items()))
        for key, label in (("deck_min", "卡组要求"), ("extra_min", "额外要求")):
            d = cl.get(key) or {}
            if d:
                parts.append(label + "：" + "、".join(
                    f"{N._card_zh(int(c))}×{n}" for c, n in d.items()))
        if cl.get("generic_costs"):
            parts.append(f"通用代价{cl['generic_costs']}")
        if cl.get("random_required"):
            parts.append("含随机成分")
    return "；".join(parts) if parts else "无显式手牌子句（需人工核查）"


def _deck_section(profile, deck, extra):
    lines = ["## 一、卡组构成", ""]
    main_c = Counter(int(c) for c in deck)
    lines.append(f"主卡组（{len(deck)} 张）：")
    lines.append("")
    for code, n in sorted(main_c.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"- {n}× {N._card_zh(code)}")
    lines.append("")
    lines.append(f"额外卡组（{len(extra)} 张）：")
    lines.append("")
    for code, n in sorted(Counter(int(c) for c in extra).items(),
                          key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"- {n}× {N._card_zh(code)}")
    lines += [
        "", "脚本及 overlay 依赖：",
        "- 本地 vendored ocgcore arena（`ocgcore.dll`），卡图文本脚本 "
        "`script.zip` 与卡片数据库 `cards.cdb`。",
        f"- 引擎版本哈希 `{paths.engine_version()[:16]}`；"
        "不依赖 MDPro3 安装或额外 overlay。", ""]
    return lines


def _tactic_section(routes, profile):
    lines = ["## 二、主要战术", ""]
    seen = set()
    for i, r in enumerate(routes, 1):
        t = r["tactic"]
        if t["tactic_id"] in seen:
            continue
        seen.add(t["tactic_id"])
        prov = t.get("provenance") or {}
        if isinstance(prov, dict):
            source = prov.get("source", "r20_db")
        elif isinstance(prov, list) and prov and isinstance(prov[0], dict):
            source = prov[0].get("source", "counterfactual_hand")
        else:
            source = "r20_db"
        lines.append(f"### 战术 {i}：`{t['tactic_id']}`")
        lines.append("")
        lines.append(f"- 适用起手条件：{_clause_text(t)}")
        lines.append(f"- 所需卡组资源：{len(t.get('ops') or [])} 个参数化操作；"
                     f"计划 ID `{t.get('plan_id')}`")
        lines.append(f"- 展开需要保留的组件：计划操作引用的对象见机器计划"
                     f"（`{paths.rel(_library_for(profile))}`）；"
                     f"源路线摘要 `{str(t.get('source_route_digest'))[:16]}`")
        lines.append(f"- 来源：{source}，"
                     f"case `{t.get('case_id')}`")
        locks = set()
        for op in t.get("ops") or []:
            rest = (op.get("preconditions") or {}).get("restrictions")
            if isinstance(rest, dict):
                for pl, flags in rest.items():
                    if not isinstance(flags, dict):
                        continue
                    on = [k for k, v in flags.items() if v]
                    if on:
                        locks.add(f"玩家{pl}:" + ",".join(sorted(on)))
        lines.append(f"- 自肃/限制（计划前置条件记录）："
                     f"{'；'.join(sorted(locks)) if locks else '未记录有效自肃（均为False）'}")
        lines.append("")
    return lines


def _examples_section(profile, routes, spec_cache, corpus):
    lines = ["## 三、完整展开示例", ""]
    rep_dir = paths.ensure(paths.OUT / "replays")
    if not routes:
        lines += ["未找到经真实引擎验证的完整路线（不虚构展开）。", ""]
        return lines
    for i, r in enumerate(routes, 1):
        spec = spec_cache[(r["seed"],)]
        nar = N.narrate_route(spec, r["route"], viewer=1, corpus=corpus)
        rp = rep_dir / f"{profile}_route{i}_seed{r['seed']}.json"
        paths.write_json(rp, {
            "profile": profile, "seed": r["seed"],
            "tactic_id": r["tactic_id"], "opening_hand": r["opening_hand"],
            "root_prefix_len": r["root_prefix_len"], "route": r["route"],
            "final_lp": r.get("final_lp"), "verify_ok": r.get("verify_ok"),
            "narration_lines": nar.get("lines")})
        hand_txt = "、".join(N._card_zh(c) for c in r["opening_hand"])
        lines.append(f"### 路线 {i}（seed {r['seed']}，战术 "
                     f"`{r['tactic_id']}`）")
        lines.append("")
        lines.append(f"- 起手：{hand_txt}")
        lines.append(f"- 引擎验证：胜利确认；最终 LP：{r.get('final_lp')}；"
                     f"操作数 {r.get('executed_ops')}/{r.get('planned_ops')}；"
                     f"路线长度 {r.get('route_len')}")
        lines.append(f"- 完整机器重放：`{paths.rel(rp)}`")
        lines.append("")
        lines.append("玩家步骤：")
        lines.append("")
        for l in nar.get("lines") or []:
            lines.append(f"- {l}")
        lines.append("")
    return lines


def _alternatives_section(profile, routes, lib_path):
    lines = ["## 四、替代起手", ""]
    lib = {t["tactic_id"]: t for t in L.load_library(str(lib_path))}
    by_tid = {}
    for r in routes:
        by_tid.setdefault(r["tactic_id"], []).append(r)
    for tid, rs in by_tid.items():
        lines.append(f"- 战术 `{tid}` 已验证起手：")
        for r in rs:
            lines.append("  - seed " + str(r["seed"]) + "："
                         + "、".join(N._card_zh(c)
                                     for c in r["opening_hand"]))
    if len(routes) >= 2:
        lines.append("- 同一手牌可匹配其他战术的检查来自库中静态子句；"
                     "执行期匹配按公开提示序进行，未验证的替代不在此列出。")
    lines.append("- 失效条件：手牌不满足子句；检索/特召提示序与计划不匹配；"
                 "自肃或素材不足导致前置条件改变（见第七节统计）。")
    lines.append("")
    return lines


def _interference_section():
    lines = ["## 五、受到干扰怎么办", ""]
    p = paths.OUT / "interference_r21.json"
    if not p.exists():
        lines += ["尚未运行干扰实验，因此不列出任何处理方式。", ""]
        return lines
    doc = paths.read_json(p)
    trig = [r for r in doc.get("scenarios") or [] if r.get("triggered")]
    if not trig:
        lines += ["干扰实验中没有合法触发场景，故无已验证应对。", ""]
        return lines
    for r in trig:
        lines.append(f"- {r.get('card_name') or r['scenario']} "
                     f"（`{r['scenario']}`，实际触发）：")
        lines.append(f"  - 原固定路线继续：{'胜' if r['fixed_route'].get('win') else '未胜'}")
        lines.append(f"  - 语义重新匹配：{'胜' if r['B_semantic_rematch'].get('win') else '未胜'}")
        lines.append(f"  - 局部修复：{'胜' if r['C_local_repair'].get('win') else '未胜'}"
                     f"（修复直接取胜：{'是' if r['C_local_repair'].get('win_via_repair') else '否'}）")
        lines.append(f"  - 动态切换：{'胜' if r['D_dynamic_switch'].get('win') else '未胜'}")
        lines.append(f"  - 干扰后完全搜索：{'胜' if r['E_full_search_post_state'].get('win') else '未胜'}")
        lines.append(f"  - 未知干扰在线策略：{'胜' if r['F_online_unknown_interference'].get('win') else '未胜'}")
    untrig = [r["scenario"] for r in doc.get("scenarios") or []
              if not r.get("triggered")]
    if untrig:
        lines.append(f"- 未触发（不计入成功率分母）：{', '.join(untrig)}")
    lines.append("")
    return lines


def _inclusion_section(profile, deck):
    lines = ["## 六、投入理由", ""]
    p = paths.OUT / f"contribution_{profile}.json"
    if not p.exists():
        lines += ["逐卡贡献实验尚未完成，暂不给出投入数量结论。", ""]
        return lines
    doc = paths.read_json(p)
    lines.append("以下为代表性卡片在 k=0..3 时的静态覆盖率（%）、"
                 "同种子 P5 在线策略胜场（每档16个训练种子）与局部静态重优化结果：")
    lines.append("")
    for row in doc.get("rows") or []:
        lines.append(f"- {row['name']}（`{row['code']}`）：")
        for k, v in sorted(row["v_by_k"].items()):
            on = v.get("online") or {}
            lines.append(f"  - {k}张：静态 {v['static_percent']:.2f}%，"
                         f"在线胜 {on.get('wins')}/{on.get('seeds')}"
                         f"（匹配率 {on.get('matched_rate')}）")
    inter = doc.get("interaction")
    if inter:
        lines.append(f"- 交互项 I({inter['A']['name']}, {inter['B']['name']})"
                     f" = {inter.get('I_win_rate')}（公式：{inter['formula']}）")
    lines.append("- 证据限制：局部静态优化（1 轮、上限 3、同卡池与额外）；"
                 "在线评价用 16 个独立调优种子的 P5 策略；"
                 "未做逐 k 新战术发现或按牌组可执行性过滤，存在证据缺口。")
    lines.append("")
    return lines


def _open_issues_section(profile, routes, lib_path):
    lines = ["## 七、未解决的问题", ""]
    lines.append(f"- 本手册仅列出 {len(routes)} 条经引擎验证的不同路线；"
                 "未找到足够路线时不补写未经证实的展开。")
    zd = paths.OUT / "zhanji_diagnosis.json"
    if profile == "zhanji" and zd.exists():
        d = paths.read_json(zd)
        for g in ("S7_natural_random", "S8_modified_deck_random",
                  "S9_cap2_singleton"):
            s = (d.get("summary") or {}).get(g)
            if s:
                lines.append(f"- 诊断 {g}：n={s['n']}，任一方法获胜 "
                             f"{s['any_win']}，匹配战术 {s['matched_any']}；"
                             f"方法胜场 {s['methods']}")
        lines.append("- 斩机自然起手主要瓶颈：战术库静态子句匹配率低、"
                     "H1 低预算未找到路线但高预算可找到部分路线；"
                     "并非所有低预算失败都已证明无解。")
    rev = paths.OUT / "revaluation_r21.json"
    if rev.exists():
        d = paths.read_json(rev)
        row = (d.get("summary") or {}).get(f"{profile}_r21_free")
        if row:
            line = "；".join(f"{m}: {v['wins']}/{v['n']} (匹配 {v['matched']})"
                             for m, v in row.items())
            lines.append(f"- 诊断种子上的新构筑评价：{line}")
    lines += [
        "- 战术依赖公开提示序与资源绑定；换牌组/换牌序可能改变可匹配操作。",
        "- 依赖特定未来抽牌顺序的路线未作为公开可执行保证。",
        "- 部分卡片语义（复杂复合效果）在解析中可能缺失，"
        "未出现在子句中的卡片不等于无配合价值。",
        "- 替代组件是否等价尚未全量验证；库中不同卡名是否可承担相同角色"
        "受限于现有战术发现覆盖。", ""]
    return lines


def generate_guide(profile, workers=1):
    t0 = time.perf_counter()
    deck_path = paths.OUT / "decks" / f"{profile}_r21_free.ydk"
    if not deck_path.exists():
        raise FileNotFoundError(deck_path)
    yd = decks.parse_ydk(str(deck_path))
    main = [int(x) for x in yd["main"]]
    extra = [int(x) for x in yd["extra"]]
    lib_path = _library_for(profile)
    corpus = shared_corpus_instance()
    found = find_routes(profile, deck_path, lib_path, max_routes=8,
                        max_seeds=40, corpus=corpus)
    routes = found["routes"]
    spec_cache = {}
    for r in routes:
        spec, _m = decks.build_initial_state(
            str(deck_path), found["opp"], seed=r["seed"], self_player=1)
        spec_cache[(r["seed"],)] = spec
    lines = [f"# {PROFILES[profile]['zh']} R21 卡组操作手册", "",
             "> 本文由程序根据真实引擎验证路线、战术数据库与引擎事件自动生成；"
             "未验证的展开不写入。", ""]
    lines += _deck_section(profile, main, extra)
    lines += _tactic_section(routes, profile)
    lines += _examples_section(profile, routes, spec_cache, corpus)
    lines += _alternatives_section(profile, routes, lib_path)
    lines += _interference_section()
    lines += _inclusion_section(profile, main)
    lines += _open_issues_section(profile, routes, lib_path)
    md_dir = paths.ensure(paths.ROOT / "experiments/circular_v2/manuals")
    out_path = md_dir / f"{profile}_r21_manual.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary = {
        "profile": profile, "deck": paths.rel(deck_path),
        "library": paths.rel(lib_path), "manual": paths.rel(out_path),
        "n_routes": len(routes),
        "routes": [{"seed": r["seed"], "tactic_id": r["tactic_id"],
                    "opening_hand": r["opening_hand"],
                    "route_len": r["route_len"],
                    "final_lp": r.get("final_lp")} for r in routes],
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }
    paths.write_json(paths.OUT / f"guide_{profile}.json", summary)
    return summary


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--profile", choices=("yaosheng", "zhanji", "both"),
                   default="both")
    a = p.parse_args(argv)
    profiles = ("yaosheng", "zhanji") if a.profile == "both" else (a.profile,)
    for pr in profiles:
        s = generate_guide(pr)
        print(json.dumps({k: s[k] for k in ("profile", "manual",
                                            "n_routes", "elapsed_sec")},
                         ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
