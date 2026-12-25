"""Performance measurements for R25.1 modules."""
import sqlite3
import time

from . import actions as AC
from . import cards as C
from . import engine_lab as EL
from . import forward as FW
from . import paths as P
from . import probability as PR


def _rss():
    try:
        import psutil
        return int(psutil.Process().memory_info().rss // 1024)
    except Exception:
        return None


def run(budget_nodes=60):
    t0 = time.time()
    out = {"schema": "r251_performance_v1"}
    con = sqlite3.connect("file:%s?mode=ro" % P.R12_INDEX, uri=True)
    counts = {}
    for t in ("card", "requirement", "provision"):
        counts[t] = con.execute("select count(*) from %s" % t).fetchone()[0]
    con.close()
    out["index_counts"] = counts
    deck = EL.zhanji_deck()
    ids = sorted(set(deck["main"] + deck["extra"]))
    t = time.time()
    acts = []
    for cid in ids:
        try:
            acts.extend(AC.card_actions(cid))
        except Exception:
            pass
    out["compile_deck_cards"] = {"cards": len(ids), "actions": len(acts),
                                 "elapsed_s": round(time.time() - t, 3)}
    prov = [a for a in acts if any(e.get("k") == "cap" for e in a["E"])]
    t = time.time()
    res = FW.search(deck, [36521307, 27182739, 17946349, 87804365, 74652966],
                    budget_nodes=budget_nodes, max_depth=10)
    el = time.time() - t
    out["forward_search"] = {"budget_nodes": budget_nodes,
                             "states_explored": res["states_explored"],
                             "elapsed_s": round(el, 3),
                             "ms_per_state": round(el * 1000 / max(1, res["states_explored"]), 1),
                             "frontier_remaining": res["frontier_remaining"],
                             "budget_exhausted": res["budget_exhausted"]}
    t = time.time()
    comp = {0: 37, 1: 3}
    PR.condition_probability(comp, lambda c: c.get(1, 0) >= 1, 5)
    out["probability_dp_5card"] = round(time.time() - t, 4)
    out["provider_actions_in_deck"] = len(prov)
    out["peak_rss_kb"] = _rss()
    out["total_elapsed_s"] = round(time.time() - t0, 2)
    out["notes"] = ("full-pool index build is the existing R12 index; R251 "
                    "provider queries scan compiled actions of the deck pool; "
                    "full 13k-card compile timing not re-run here")
    return out
