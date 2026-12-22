"""Hybrid budget scheduling and cross-opening route migration."""
import time

from ..goaless_engine import drive_prefix2
from ..goaless_search import explore_goaless
from ..native_duel import find_root
from ..replay import make_entry
from ..r4.config import SearchConfig
from ..r4.coverage import summarize_terminals
from ..r4.orders import make_order_fn
from ..r4.reuse import replay_template, template_from_prefix
from ..r4.search import run_search
from .criteria import criteria_of


def fair_branch_search(spec, cfg, root, corpus=None, node_budget=60,
                       time_budget=30.0, orders=("default", "reverse", "label")):
    root = root or find_root()
    res = drive_prefix2(spec, cfg.pruning_mode, [], root=root, corpus=corpus,
                        script_source=cfg.script_source,
                        strict_scripts=cfg.strict_scripts,
                        allow_missing_scripts=cfg.allow_missing_scripts)
    if res["status"] != "decision":
        raw = explore_goaless(spec, mode=cfg.pruning_mode, max_nodes=node_budget,
                              timeout=time_budget, max_depth=cfg.max_depth, root=root,
                              corpus=corpus, collect_snapshots=True,
                              measure_memory=False, dedup_states=cfg.effective_dedup(),
                              symmetry_prune=cfg.symmetry_prune(),
                              script_source=cfg.script_source,
                              strict_scripts=cfg.strict_scripts,
                              allow_missing_scripts=cfg.allow_missing_scripts)
        return raw
    prompt, choices = res["prompt"], res["choices"]
    initial = res["snapshot"]
    base_prefix = res["prefix"]
    n = len(choices)
    base, rem = divmod(node_budget, max(1, n))
    terminals, tstats = [], {"nodes_explored": 0, "decisions": 0,
                             "blocked_states": 0, "error_states": 0,
                             "budget": set(), "fresh_sessions": 0,
                             "unexplored_children": 0, "elapsed_sec": 0.0,
                             "terminations": {}}
    t0 = time.perf_counter()
    for i, choice in enumerate(choices):
        share = base + (1 if i < rem else 0)
        if share <= 0:
            continue
        t_left = max(0.1, (time_budget or 30.0) / max(1, n))
        order_fn = make_order_fn(orders[i % len(orders)], cfg.seed + i)
        part_offset = time.perf_counter() - t0
        part = explore_goaless(
            spec, mode=cfg.pruning_mode, max_nodes=share, timeout=t_left,
            max_depth=cfg.max_depth, root=root, corpus=corpus,
            collect_snapshots=True, measure_memory=False,
            dedup_states=cfg.effective_dedup(), symmetry_prune=cfg.symmetry_prune(),
            start_prefix=base_prefix + [make_entry(choice, prompt)],
            initial_snap=initial,
            order_fn=order_fn, script_source=cfg.script_source,
            strict_scripts=cfg.strict_scripts,
            allow_missing_scripts=cfg.allow_missing_scripts, collect_features=True)
        st = part["stats"]
        for t in part["terminals"]:
            t["_local_offset"] = part_offset
        terminals.extend(part["terminals"])
        for k in ("nodes_explored", "decisions", "blocked_states", "error_states",
                  "fresh_sessions", "unexplored_children",
                  "pruned_duplicate_states", "pruned_cycles"):
            tstats[k] = tstats.get(k, 0) + st.get(k, 0)
        tstats["budget"].update(st.get("budget", ()))
    tstats["elapsed_sec"] = round(time.perf_counter() - t0, 4)
    tstats["budget"] = sorted(tstats["budget"])
    return {"stats": tstats, "terminals": terminals, "initial": initial}


def _subset_cfg(cfg, **kw):
    base = {k: getattr(cfg, k) for k in (
        "script_source", "pruning_mode", "action_order", "node_budget",
        "time_budget", "turn_limit", "workers", "seed", "max_depth",
        "strict_scripts", "allow_missing_scripts", "store_history",
        "collect_snapshots", "resource_eval", "dedup_states")}
    base.update(kw)
    return SearchConfig(**base)


def hybrid_search(spec, cfg, root=None, corpus=None,
                  parts=(("dfs", 0.6), ("branch", 0.2), ("novelty", 0.2))):
    """Split the same budget across DFS, root-branch fair, and novelty search."""
    root = root or find_root()
    t0 = time.perf_counter()
    components, terminals = [], []
    total_nodes = 0
    offset = 0.0
    for kind, frac in parts:
        nodes = max(1, int(cfg.node_budget * frac))
        time_b = (cfg.time_budget * frac) if cfg.time_budget else None
        sub = _subset_cfg(cfg, node_budget=nodes, time_budget=time_b)
        c0 = time.perf_counter()
        if kind == "branch":
            raw = fair_branch_search(spec, sub, root, corpus=corpus,
                                     node_budget=nodes, time_budget=time_b or 30.0)
        elif kind == "novelty":
            out = run_search(spec, _subset_cfg(sub, search_algorithm="novelty"),
                             root=root, corpus=corpus)
            raw = out["result"]
        else:
            out = run_search(spec, _subset_cfg(sub, search_algorithm="dfs"),
                             root=root, corpus=corpus)
            raw = out["result"]
        dt = time.perf_counter() - c0
        st = raw.get("stats", {})
        terms = raw.get("terminals", [])
        for t in terms:
            t = dict(t)
            t["_hybrid_offset"] = offset
            t["_global_time"] = round(offset + t.get("_local_offset", 0.0) +
                                      (t.get("time_sec") or 0.0), 6)
            terminals.append(t)
        components.append({"kind": kind, "nodes": st.get("nodes_explored", 0),
                           "decisions": st.get("decisions", 0),
                           "elapsed_sec": round(dt, 4),
                           "terminals": len(terms),
                           "budget": sorted(st.get("budget", []))})
        total_nodes += st.get("nodes_explored", 0)
        offset += dt
    elapsed = round(time.perf_counter() - t0, 4)
    first_ext = first_any = None
    for t in terminals:
        at = t.get("_global_time", 0.0)
        first_any = at if first_any is None else min(first_any, at)
        if criteria_of(t.get("features")).get("extension"):
            first_ext = at if first_ext is None else min(first_ext, at)
    stats = {"nodes_explored": total_nodes, "decisions": sum(c["decisions"] for c in components),
             "elapsed_sec": elapsed, "budget": ["hybrid"],
             "first_extension_sec": first_ext, "first_any_sec": first_any}
    return {"stats": stats, "terminals": terminals, "components": components,
            "coverage": summarize_terminals(terminals)}


def migrate_template(source_prefix, targets, cfg, root=None, corpus=None,
                     replan_nodes=8, time_budget=8.0):
    root = root or find_root()
    tmpl = template_from_prefix(source_prefix)
    rows = []
    for name, spec in targets:
        t0 = time.perf_counter()
        mig = replay_template(spec, tmpl, cfg, root=root, corpus=corpus)
        dt = time.perf_counter() - t0
        row = {"name": name, "ok": mig["ok"], "reason": mig.get("reason"),
               "step": mig.get("step"), "steps": mig.get("steps"),
               "replay_sec": round(dt, 4)}
        if mig["ok"]:
            inc = explore_goaless(
                spec, mode=cfg.pruning_mode, max_nodes=replan_nodes,
                timeout=time_budget, max_depth=cfg.max_depth, root=root,
                corpus=corpus, collect_snapshots=True, measure_memory=False,
                dedup_states=cfg.effective_dedup(),
                symmetry_prune=cfg.symmetry_prune(),
                start_prefix=mig["prefix"], script_source=cfg.script_source,
                strict_scripts=cfg.strict_scripts,
                allow_missing_scripts=cfg.allow_missing_scripts,
                collect_features=True)
            row["incremental"] = {
                "nodes": inc["stats"]["nodes_explored"],
                "decisions": inc["stats"]["decisions"],
                "terminals": len(inc["terminals"]),
                "elapsed_sec": inc["stats"]["elapsed_sec"],
                "extension_terminals": sum(
                    1 for t in inc["terminals"]
                    if criteria_of(t.get("features")).get("extension")),
                "new_prefixes": len({t.get("prefix_sha256") for t in inc["terminals"]}
                                    - {mig["prefix"][-1].get("ph")}),
            }
        rows.append(row)
    return {"template": {"length": tmpl["length"],
                         "prefix_sha256": tmpl["prefix_sha256"]},
            "targets": rows}
