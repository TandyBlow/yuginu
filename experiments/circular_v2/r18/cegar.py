"""K: CEGAR-style failure feedback refinement for search ordering/params."""
import time

from ..r16 import decks
from ..r16.turns import prefix_to_turn
from ..r17.backend import shared_corpus_instance
from . import paths
from .search_runner import run_search


def _feedback(rec):
    """Extract counterexample labels/features from a failed search record."""
    stats = rec.get("stats") or {}
    out = []

    def _add(label, why):
        if label and label != "None" and label not in out:
            out.append(label)

    for key in ("leaf_first_action", "by_first_action"):
        for label, _cnt in sorted((stats.get(key) or {}).items(),
                                  key=lambda kv: -kv[1]):
            _add(label, key)
    for c in (rec.get("decision_samples") or [])[:6]:
        ordered = c.get("ordered") or []
        if ordered and c.get("first"):
            _add(ordered[0], "decision")
    for s in rec.get("fail_samples") or []:
        if isinstance(s, dict):
            _add(s.get("first"), "fail_sample")
    return out


def run_cegar(spec, prefix=(), player=1, budget=120, max_iters=4,
              time_limit=15.0, corpus=None, algo="H1", save=True,
              case_id=None):
    corpus = corpus or shared_corpus_instance()
    t0 = time.perf_counter()
    avoid = set()
    iterations = []
    final = None
    for it in range(max_iters):
        rec = run_search(spec, prefix=prefix, player=player, algo=algo,
                         budget=budget + 40 * it, time_limit=time_limit,
                         information_mode="public_info", verify=True,
                         corpus=corpus, avoid_labels=avoid)
        fb = _feedback(rec)
        entry = {
            "iter": it, "status": rec.get("status"),
            "found": rec.get("found"),
            "route_len": len(rec.get("route") or []),
            "budget": budget + 40 * it,
            "expansions": (rec.get("stats") or {}).get("decision_expansions"),
            "leaf_reasons": (rec.get("stats") or {}).get("leaf_reasons"),
            "counterexample_labels": fb[:8],
            "avoid_before": sorted(avoid),
            "elapsed_sec": (rec.get("stats") or {}).get("elapsed_sec"),
        }
        iterations.append(entry)
        final = rec
        if rec.get("found"):
            break
        added = [x for x in fb[:3] if x not in avoid]
        if not added:
            # Refinement fallback: widen beam or drop dedup on retry.
            if it == 0 and algo == "H2":
                entry["refine"] = "beam_width/fallback"
            break
        avoid.update(added)
    out = {
        "ok": bool(final and final.get("found")),
        "case_id": case_id, "algo": algo,
        "iterations": iterations,
        "final_status": final.get("status") if final else None,
        "final_route_len": len((final or {}).get("route") or []),
        "final_avoid": sorted(avoid),
        "final_record": final if (final and final.get("found")) else None,
        "elapsed_sec": round(time.perf_counter() - t0, 3),
    }
    if save:
        paths.write_json(paths.OUT / "cegar_last.json", out)
    return out


def demo_cegar(group=None, seed=1):
    group = group or "A_zhanji_vs_yaosheng"
    corpus = shared_corpus_instance()
    spec, _ = decks.build_initial_state(paths.GROUPS[group][0],
                                        paths.GROUPS[group][1],
                                        seed=seed, self_player=1)
    adv = prefix_to_turn(spec, player=1, corpus=corpus)
    return run_cegar(spec, prefix=adv["prefix"], player=1, budget=80,
                     max_iters=3, time_limit=10.0, corpus=corpus,
                     case_id=f"{group}_seed{seed}")


if __name__ == "__main__":
    print(demo_cegar())
