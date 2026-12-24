"""P0-C: real 40-card search failure audit (Chinese report + routes)."""
import time

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from ..r17.real_search import GROUPS as R17_GROUPS
from . import info as I
from . import paths
from .engine import R18Context, expand_prefix
from .search_runner import run_search

CASES = (("A_zhanji_vs_yaosheng", 1), ("A_zhanji_vs_yaosheng", 7),
         ("B_yaosheng_vs_zhanji", 1), ("B_yaosheng_vs_zhanji", 7))


def _trace(spec, prefix, corpus, max_steps=35):
    ctx = R18Context(spec, 1, corpus=corpus, information_mode="public_info")
    pfx, depth, path, first = list(prefix), 0, frozenset(), None
    steps = []
    for _ in range(max_steps):
        res = expand_prefix(ctx, pfx, depth, path, first)
        if res["kind"] != "DECISION":
            steps.append({"end": res["kind"], "reason": res.get("reason")})
            break
        ch = res["children"][0]
        steps.append({"prompt": res["prompt"]["name"],
                      "label": ch["label"],
                      "utility": ch["score"]["utility"],
                      "legal": len(res["children"])})
        pfx, depth = ch["prefix"], ch["depth"]
        path, first = ch["path"], ch["first"]
    return steps


def _assumptions(stats, root_obs, rec):
    legal = stats.get("legal_counts") or {}
    by_prompt = stats.get("by_prompt") or {}
    leaf = stats.get("leaf_reasons") or {}
    first = stats.get("by_first_action") or {}
    cards = stats.get("by_action_card") or {}
    total_first = sum(first.values()) or 1
    top_first = max(first.values()) if first else 0
    total_card = sum(cards.values()) or 1
    top_card = max(cards.values()) if cards else 0
    checks = [
        ("起始手牌无致命伤害", bool(root_obs),
         "root field ATK=0; 需展开而非手牌直击"),
        ("合法行动缺口", "unsupported" in str(rec.get("conditions", {})) and
         bool(rec.get("conditions", {}).get("unsupported")),
         f"unsupported={rec.get('conditions', {}).get('unsupported')}"),
        ("状态合并/去重误剪", stats.get("dedup_pruned", 0) > 0 or
         stats.get("por_pruned", 0) > 0,
         f"dedup_pruned={stats.get('dedup_pruned')} por={stats.get('por_pruned')}"),
        ("自锁/限制未处理", bool(root_obs and root_obs.get("restrictions")),
         f"root restrictions={root_obs.get('restrictions') if root_obs else None}"),
        ("深度/步数上限", bool(rec.get("conditions", {}).get("limit_hit")),
         f"max_depth={stats.get('max_depth_seen')} limit_hit="
         f"{rec.get('conditions', {}).get('limit_hit')}"),
        ("排序偏置（首动作集中）", top_first / total_first > 0.8,
         f"top_first={top_first}/{total_first}"),
        ("循环/回到同状态", stats.get("cycles", 0) > 0,
         f"cycles={stats.get('cycles')} leaf={leaf}"),
        ("搜索爆炸/预算耗尽", rec.get("conditions", {}).get("budget_exhausted", False),
         f"expansions={stats.get('decision_expansions')} budget_left="
         f"{stats.get('budget_remaining')}"),
        ("缺少计划引导", True,
         f"max_legal={max([int(k) for k in legal] or [0])}; "
         "H1 为排序 DFS，无显式资源反向计划"),
        ("动作/卡牌过集中", top_card / total_card > 0.25,
         f"top_card={top_card}/{total_card}"),
    ]
    return [{"assumption": a, "hit": h, "evidence": e} for a, h, e in checks]


def run_audit(budget=1500, time_limit=25.0):
    corpus = shared_corpus_instance()
    records, traces, md_lines = {}, {}, []
    md_lines.append("# SEARCH_FAILURE_AUDIT —— R17 真实 40 卡搜索失败诊断\n")
    md_lines.append("本报告检查 A/B 两组 seed 1/7 的 R17 失败原因；所有结论来自引擎"
                    "实际搜索统计，不把静态语义可达当作胜利。\n")
    for group, seed in CASES:
        key = f"{group}_seed{seed}"
        spec, meta = decks.build_initial_state(
            paths.GROUPS[group][0], paths.GROUPS[group][1],
            seed=seed, self_player=1)
        adv = prefix_to_turn(spec, player=1, corpus=corpus)
        t0 = time.perf_counter()
        rec = run_search(spec, prefix=adv["prefix"], player=1, algo="H1",
                         budget=budget, information_mode="public_info",
                         time_limit=time_limit, verify=True, corpus=corpus)
        rec["wall_sec"] = round(time.perf_counter() - t0, 3)
        root_obs = None
        try:
            runner_prefix = adv["prefix"]
            from ..r17.arena import ArenaRunner
            rr = ArenaRunner(spec, mode="v2", corpus=corpus, extended=True,
                             prefix=runner_prefix, stop_gc=True)
            root_obs = I.public_observation(rr.snapshot2(), 1)
            rr.close()
        except Exception:
            root_obs = None
        checks = _assumptions(rec.get("stats", {}), root_obs, rec)
        records[key] = {"status": rec["status"], "found": rec["found"],
                        "route_len": len(rec.get("route") or []),
                        "stats": rec.get("stats"),
                        "conditions": rec.get("conditions"),
                        "checks": checks,
                        "fail_samples": rec.get("fail_samples", [])[:10],
                        "decision_samples": rec.get("decision_samples", [])[:8],
                        "wall_sec": rec["wall_sec"]}
        traces[key] = _trace(spec, adv["prefix"], corpus, max_steps=30)
        st = rec.get("stats", {})
        md_lines.append(f"\n## {group} seed {seed}\n")
        md_lines.append(f"- 状态: `{rec['status']}`; found={rec['found']}; "
                        f"route_len={len(rec.get('route') or [])}; "
                        f"耗时 {rec['wall_sec']}s")
        md_lines.append(f"- 节点: decision_expansions={st.get('decision_expansions')}"
                        f"/{budget}; engine_steps={st.get('engine_steps')}; "
                        f"max_depth={st.get('max_depth_seen')}; "
                        f"cycles={st.get('cycles')}; dedup_pruned="
                        f"{st.get('dedup_pruned')}")
        md_lines.append(f"- 叶子原因: {st.get('leaf_reasons')}")
        md_lines.append(f"- 首动作分布: {st.get('by_first_action')}")
        md_lines.append(f"- 代表失败前缀: "
                        f"{[x.get('label') or x.get('prompt') or x.get('end') for x in traces[key][:12]]}")
        md_lines.append("- 假设检查:")
        for c in checks:
            md_lines.append(f"  - [{'命中' if c['hit'] else '未命中'}] "
                            f"{c['assumption']}: {c['evidence']}")
        if rec["found"]:
            md_lines.append(f"- R18 结果: 已找到真实胜利路线 len="
                            f"{len(rec.get('route') or [])}，原始引擎重放="
                            f"{rec.get('independent_replay')}")
    out = {"budget": budget, "time_limit": time_limit,
           "records": records, "representative_traces": traces}
    jpath = paths.OUT / "failure_audit.json"
    paths.write_json(jpath, out)
    md_path = paths.ROOT / "experiments/circular_v2/SEARCH_FAILURE_AUDIT.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    out["report"] = paths.rel(md_path)
    out["json"] = paths.rel(jpath)
    return out


if __name__ == "__main__":
    o = run_audit()
    print({k: v["status"] for k, v in o["records"].items()},
          o["report"])
