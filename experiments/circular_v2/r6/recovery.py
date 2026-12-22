"""R6 section 2: re-evaluate R5 interference branches without history inflation."""
from collections import Counter
from pathlib import Path

from ..r4.search import run_search
from ..r5 import defaults, exp_interference, openings, specs
from .core import ensure_results, r6_cfg, sha256_obj, write_json
from .recovery_eval import evaluate_route


def _reason_of(row):
    if not row.get("ok"):
        return "apply_failed:" + str(row.get("reason"))
    if row.get("kind") != "our_decision":
        return "immediate_" + str(row.get("kind") or row.get("termination"))
    cls = row.get("r6_class")
    if cls == "fixed_route_new":
        return "fixed_route_new_actions_or_resources"
    if cls == "replan_new":
        return "replan_new_actions_or_resources"
    rp = row.get("replan") or {}
    st = rp.get("status")
    st = st.get("primary") if isinstance(st, dict) else st
    fx = row.get("fixed") or {}
    if st == "budget_exhausted":
        return "replan_budget_exhausted_no_new"
    if fx.get("status") == "fixed_route_failed":
        return "fixed_route_failed_replan_no_new"
    return "no_new_actions_or_resources"


def summarize_rows(rows):
    old = Counter(r["old_r5_class"] for r in rows)
    new = Counter(r["r6_class"] for r in rows)
    reasons = Counter(_reason_of(r) for r in rows)
    pre_ext = sum(1 for r in rows
                  if (r.get("pre_criteria") or {}).get("extension"))
    pre_rext = sum(1 for r in rows
                   if (r.get("pre_criteria") or {}).get("resource_extension"))
    act_deltas = Counter()
    res_deltas = Counter()
    resolution = Counter()
    for r in rows:
        inc = r.get("resolution_delta") or {}
        resolution["actions:" + str(inc.get("new_action_count", 0))] += 1
        resolution["resources:" + str(min(inc.get("new_resource_gain", 0), 5))] += 1
        for part in ("fixed", "replan"):
            inc = (r.get(part) or {}).get("incremental") or {}
            if inc:
                act_deltas[f"{part}:{inc.get('new_action_count', 0)}"] += 1
                res_deltas[f"{part}:{min(inc.get('new_resource_gain', 0), 5)}"] += 1
    return {
        "rows": len(rows), "old_r5_class": dict(old),
        "r6_class": dict(new), "reasons": dict(reasons),
        "pre_existing_cumulative_extension": pre_ext,
        "pre_existing_cumulative_resource_extension": pre_rext,
        "resolution_delta_hist": dict(resolution),
        "post_interference_new_action_counts": dict(act_deltas),
        "post_interference_new_resource_hist": dict(res_deltas),
    }


def run_recovery(root, corpus, results_dir=None, n_openings=6,
                 include_rows=True):
    results_dir = Path(results_dir or ensure_results())
    cfg = r6_cfg(node_budget=60, time_budget=15.0)
    decks = specs.load_all(root)
    opp = decks["耀圣.ydk"]
    out = {"cfg": cfg.as_dict(), "sample_seed": 5100,
           "n_openings": n_openings, "decks": {}}
    for deck_name in ("原神.ydk", "耀圣.ydk"):
        deck = decks[deck_name]
        sample = openings.sample_openings(deck["main"], n_openings, seed=5100)
        deck_out = []
        all_rows = []
        for i, row in enumerate(sample):
            sp = specs.hand_spec(deck, row["hand"], seed=51000 + i,
                                 opp_deck=opp, opp_seed=61000 + i)
            res = run_search(sp, cfg, root=root, corpus=corpus)["result"]
            terms = res.get("terminals", ())
            routes = []
            for ri, t in enumerate(exp_interference.select_routes(
                    terms, max_routes=2)):
                ev = evaluate_route(
                    sp, t["prefix"], cfg, root, corpus=corpus,
                    max_windows=6, max_options=2, max_outcomes=4,
                    replan_nodes=8, replan_time=8.0)
                ev["route_index"] = ri
                ev["route_prefix_len"] = len(t["prefix"])
                ev["route_prefix_sha256"] = t.get("prefix_sha256")
                ev["route_prefix_hash_check"] = (
                    _prefix_sha(t["prefix"]) == t.get("prefix_sha256"))
                routes.append(ev)
                all_rows.extend(ev["rows"])
            deck_out.append({
                "opening_index": i, "hand": list(row["hand"]),
                "seed": sp.get("seed"), "prob": row.get("prob"),
                "search": {"nodes": res["stats"].get("nodes_explored"),
                           "decisions": res["stats"].get("decisions"),
                           "elapsed_sec": res["stats"].get("elapsed_sec"),
                           "terminals": len(terms),
                           "budget": res["stats"].get("budget")},
                "routes": routes,
            })
        summary = summarize_rows(all_rows)
        out["decks"][deck_name] = {"openings": deck_out, "summary": summary}
    out["summary_sha256"] = sha256_obj(
        {k: v["summary"] for k, v in out["decks"].items()})
    rec = write_json(results_dir / "recovery.json", out)
    out["written"] = rec
    return out


def _prefix_sha(prefix):
    import json, hashlib
    raw = json.dumps(prefix, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(raw.encode()).hexdigest()


if __name__ == "__main__":
    from ..native_duel import find_root
    from script_model.engine.corpus import Corpus
    root = find_root()
    corp = Corpus(root=root)
    try:
        r = run_recovery(root, corp)
        for deck, d in r["decks"].items():
            print(deck, d["summary"]["rows"], d["summary"]["old_r5_class"],
                  d["summary"]["r6_class"])
    finally:
        corp.close()
