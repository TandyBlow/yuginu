"""Route decision table and existing-search failure diagnostics (experiment C)."""
import json
from collections import Counter
from pathlib import Path

from .core import (ELF_CAND, card_name, ensure_dir, route_cfg, write_artifact)
from .diag_recorder import RouteDiagnosticRecorder
from .route_checkpoints import collect_route_checkpoints, load_cards_safe
from .search_runner import run_diag_search


def static_diagnostics(deck_name=ELF_CAND, root=None, corpus=None):
    cps = collect_route_checkpoints(deck_name=deck_name, root=root, corpus=corpus)
    cards = load_cards_safe(root) if root else None
    rows = []
    for cp in cps["checkpoints"]:
        rows.append({
            "id": cp["id"], "semantic_step": cp["semantic_step"],
            "semantic_kind": cp["semantic_kind"], "prompt": cp["prompt"],
            "raw_legal_actions": cp["raw_count"],
            "filtered_legal_actions": cp["filtered_count"],
            "correct_action": cp["chosen_label"],
            "present_in_raw": cp["present_raw"],
            "present_in_filtered": cp["present_filtered"],
            "correct_rank_in_default_order": cp["rank_ordered"],
            "pruned_reason": cp["pruned_reason"],
            "prefix_len_before": cp["prefix_len_before"],
            "state_hash": cp["state_hash"], "board_hash": cp["board_hash"],
            "snapshot": cp["snapshot"], "levels": cp["levels"],
        })
    state_groups = {}
    board_groups = {}
    for cp in cps["checkpoints"]:
        if cp.get("state_hash"):
            state_groups.setdefault(cp["state_hash"], []).append(cp["id"])
        if cp.get("board_hash"):
            board_groups.setdefault(cp["board_hash"], []).append(cp["id"])
    present_fail = [r["id"] for r in rows if not r["present_in_filtered"]]
    pruned = Counter(r["pruned_reason"] for r in rows if r["pruned_reason"])
    rank_hist = Counter(r["correct_rank_in_default_order"] for r in rows)
    return {
        "checkpoints": cps["checkpoints"],
        "rows": rows,
        "summary": {
            "deck": deck_name, "decision_checkpoints": len(rows),
            "auto_collapsed_or_single_filtered": sum(
                1 for r in rows if r["state_hash"] is None),
            "correct_action_missing_from_raw": [
                r["id"] for r in rows if not r["present_in_raw"]],
            "correct_action_missing_from_filtered": present_fail,
            "pruned_reason_counts": dict(pruned),
            "rank_histogram": {str(k): v for k, v in sorted(rank_hist.items())},
            "rank_gt1_count": sum(1 for r in rows
                                  if (r["correct_rank_in_default_order"] or 1) > 1),
            "duplicate_state_hash_groups": [
                {"hash": h, "ids": ids} for h, ids in state_groups.items()
                if len(ids) > 1],
            "duplicate_board_hash_groups": [
                {"hash": h, "ids": ids} for h, ids in board_groups.items()
                if len(ids) > 1],
            "state_hash_count": len(state_groups),
            "board_hash_count": len(board_groups),
        },
        "failures": cps["failures"],
    }


def run_search_diagnostics(deck_name=ELF_CAND, root=None, corpus=None,
                           algorithms=("dfs", "bfs", "fair", "novelty",
                                       "hybrid"),
                           node_budget=300, time_budget=30.0,
                           order="default", seed=7, checkpoints=None,
                           write=True):
    from .core import lucina_spec
    root = Path(root) if root else None
    static = None
    if checkpoints is None:
        static = static_diagnostics(deck_name, root=root, corpus=corpus)
        checkpoints = static["checkpoints"]
    spec = lucina_spec(deck_name, root)
    cfg = route_cfg(node_budget=node_budget, time_budget=time_budget,
                    action_order=order, seed=seed)
    results = {}
    for algo in algorithms:
        rec = RouteDiagnosticRecorder(checkpoints)
        out = run_diag_search(spec, cfg, algo, root=root, corpus=corpus,
                              recorder=rec, goal_fn=None)
        r = out["result"]
        summary = rec.summary(r.get("stats", {}))
        results[algo] = {
            "algorithm": algo, "elapsed_sec": out["elapsed_sec"],
            "search_stats": r.get("stats", {}),
            "event_counts": rec.event_counts,
            "budget_events": rec.budget_events[:5],
            "first_divergence": summary["first_divergence"],
            "rows": summary["rows"],
        }
    out = {
        "schema": "r7_route_diag_v1", "deck": deck_name,
        "node_budget": node_budget, "time_budget": time_budget,
        "order": order, "seed": seed, "results": results,
    }
    if write:
        rec = write_artifact("C", f"route_diag_{order}_{node_budget}.json", out)
        ensure_dir("C").joinpath(f"route_diag_{order}_{node_budget}_zh.txt").write_text(
            render_diag_zh(out, static), encoding="utf-8")
        out["_artifact"] = rec
    return out


def render_diag_zh(out, static=None):
    lines = ["# R7 路线决策与既有搜索失败诊断", ""]
    if static:
        s = static["summary"]
        lines += [f"卡组: {s['deck']}，决策检查点: {s['decision_checkpoints']}",
                  f"正确动作不在原始生成: {s['correct_action_missing_from_raw']}",
                  f"正确动作被过滤/剪枝: {s['correct_action_missing_from_filtered']}",
                  f"默认排序下正确动作排名>1的数量: {s['rank_gt1_count']}",
                  f"排名直方图: {s['rank_histogram']}",
                  f"重复状态哈希组: {len(s['duplicate_state_hash_groups'])}，"
                  f"重复棋盘哈希组: {len(s['duplicate_board_hash_groups'])}", ""]
    for algo, res in out["results"].items():
        st = res["search_stats"]
        fd = res["first_divergence"]
        lines += [f"## {algo} (节点 {st.get('nodes_explored')}/{out['node_budget']}, "
                  f"耗时 {res['elapsed_sec']}s)", "",
                  f"首次偏离: {fd}", ""]
    lines += ["## 逐检查点诊断（各算法）", "",
              "| cp | step | kind | prompt | raw | filtered | correct rank | "
              + " | ".join(out["results"]), "|---:|---:|---|---|---:|---:|---:|"
              + "---|" * len(out["results"])]
    for i in range(len(next(iter(out["results"].values()))["rows"])):
        base = next(iter(out["results"].values()))["rows"][i]
        cells = []
        for algo in out["results"]:
            row = out["results"][algo]["rows"][i]
            cells.append(
                f"{row['failure_reason']} visited={row['visited']} "
                f"nodes_before={row['nodes_before_correct_action']}")
        lines.append(
            f"| {base['id']} | {base['semantic_step']} | "
            f"{base['semantic_kind']} | {base['prompt']} | "
            f"{base['raw_count']} | {base['filtered_count']} | "
            f"{base['rank_ordered']} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    st = static_diagnostics()
    print(json.dumps(st["summary"], ensure_ascii=False, indent=1))
    diag = run_search_diagnostics(checkpoints=st["checkpoints"])
    for algo, r in diag["results"].items():
        print(algo, r["first_divergence"], r["elapsed_sec"],
              r["search_stats"].get("nodes_explored"))
