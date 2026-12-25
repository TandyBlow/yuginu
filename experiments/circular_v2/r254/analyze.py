"""Generic YDK analyzer CLI: axes, relations, compat, counterfactuals, engine."""
import argparse
import sys
import time

from . import axes as AX, compat as CP, counterfactual as CF, extract as EX
from . import paths as P, profile as PR, relations as REL, tactics as TA


def _emit(name, value):
    print("  %s: %s" % (name, value))


def _print_axis(i, a):
    m = a.get("meta") or {}
    zh = {"conditional_chain": "条件/触发链", "search_entry_chain": "检索入场链",
          "attribute_reveal_network": "属性展示网络",
          "extra_material_hyperedge": "额外素材超边",
          "solver_xyz_tactic": "求解器超量战术"}
    print("[%d] %s %s" % (i, zh.get(m.get("kind"), m.get("kind")), a["id"]))
    print("  卡片: " + " / ".join(P.name(c) for c in a["cards"][:14]))
    print("  实数输出: %s | 条件输出: %s" % (
        a["outputs"]["realized"], a["outputs"]["conditional"]))
    if a.get("external_inputs"):
        inp = ["%s(%s%s)" % (P.name(x["cid"]), x["kind"],
                             ",".join(x.get("attrs") or []))
               for x in a["external_inputs"][:6]]
        print("  外部/条件输入: " + "; ".join(inp))
    comp = EX.extract_axis_components(a)
    print("  核心/可替代/可选: %s | %s | %s" % (
        [P.name(c) for c in comp["essential"]],
        [P.name(c) for c in comp["substitutable"]],
        [P.name(c) for c in comp["optional"][:8]]))


def _counterfactual(deck, axes):
    out = []
    for a in axes:
        comp = EX.extract_axis_components(a)
        ess = comp["essential"]
        if len(ess) < 2:
            continue
        pair = CF.joint_contribution(deck, ess[0], ess[1])
        base = CF.deck_capability_score(deck)["score"]
        without = CF.deck_capability_score(
            CF.deck_with(deck, remove=ess[:2]))["score"]
        attrs = sorted({PR.profile(c).get("attr_name") for c in a["cards"]}
                       - {None})
        rev = [CF.reveal_attr_summary(deck, at) for at in attrs]
        out.append({"axis_id": a["id"], "pair": ess[:2],
                    "baseline_score": base, "remove_pair_score": without,
                    "joint": pair,
                    "reveal_summary": [{"attr": r.get("attr"),
                                        "n_consumers": r["n_consumers"],
                                        "n_providers": r["n_providers"]}
                                       for r in rev]})
        break
    return out


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="R25.4 generic YDK tactical analyzer")
    ap.add_argument("--deck", required=True)
    ap.add_argument("--discover-axes", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--counterfactual", action="store_true")
    ap.add_argument("--compat", action="store_true")
    ap.add_argument("--relations", action="store_true")
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--export")
    args = ap.parse_args(argv)
    deck = P.read_ydk(args.deck)
    print("卡组: %s 主卡组 %d 额外 %d" % (
        args.deck, len(deck["main"]), len(deck["extra"])))
    t0 = time.time()
    graph = REL.build_graph(deck)
    t1 = time.time()
    solver = None
    if args.verify:
        solver = TA.auto_solve_deck(deck, max_hand=2, budget=20000,
                                    max_solutions=4, verify=True)
    axes_res = AX.discover_axes(deck, graph, solver=solver, limit=args.limit)
    t2 = time.time()
    axes = axes_res["axes"]
    print("资源图: %s | 耗时 %.2fs" % (graph["stats"], t1 - t0))
    print("轴候选: %s | 耗时 %.2fs" % (axes_res["stats"], t2 - t1))
    for i, a in enumerate(axes, 1):
        _print_axis(i, a)
    if axes_res.get("material_candidates"):
        print("泛用素材候选（不计入轴）: %d 个" % len(
            axes_res["material_candidates"]))
    if args.relations:
        print("关系类型统计: %s" % graph["stats"].get("by_type"))
        for r in graph["relations"][:30]:
            print("  %s: %s -> %s (%s)" % (
                r["type"], P.name(r["provider"]), P.name(r["consumer"]),
                r["via_effect"]))
        for h in graph["hyperedges"][:12]:
            print("  超边 %s target=%s inputs=%s" % (
                h["kind"], P.name(h["target"]),
                [P.name(x) for x in h["inputs"][:8]]))
    compat = None
    if args.compat:
        compat = CP.compatibility_matrix(axes, graph)
        print("轴间关系计数: %s" % compat["present_counts"])
        shown = [p for p in compat["pairs"]
                 if any(v["present"] for v in p["relations"].values())][:12]
        for p in shown:
            pres = {k: v["n"] for k, v in p["relations"].items()
                    if v["present"]}
            print("  %s <-> %s: %s" % (p["a"], p["b"], pres))
    cf = None
    if args.counterfactual:
        cf = _counterfactual(deck, axes)
        print("反事实: %s" % cf)
    if solver is not None:
        print("真实引擎/求解验证: %s" % solver["stats"])
        for r in solver["results"]:
            for q in r["tactics"]:
                if q["status"] == "engine_verified":
                    print("  verified target=%s %s hand=%s steps=%s" % (
                        P.name(r["target"]), q["tactic_id"], q["hand_req"],
                        [s.get("op") for s in q["steps"][:6]]))
    if args.export:
        from pathlib import Path
        out_path = Path(args.export).resolve()
        P.write_json(out_path, {
            "deck_path": args.deck, "graph": graph, "axes_result": axes_res,
            "compat": compat, "counterfactual": cf, "solver": solver,
            "timing": {"graph_sec": round(t1 - t0, 2),
                       "axes_sec": round(t2 - t1, 2)}})
        print("导出: %s" % out_path)


if __name__ == "__main__":
    main()
