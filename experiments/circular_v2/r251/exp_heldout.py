"""Held-out decks: semantic extraction + forward smoke (section XVI)."""
import time

from . import actions as AC
from . import cards as C
from . import forward as FW
from . import paths as P
from . import status as ST

DECKS = ("icebarrier_40.ydk", "hero.ydk", "fiendsmith.ydk",
         "labrynth.ydk", "floowandereeze_40.ydk", "dogmatika.ydk",
         "vs.ydk", "speedroid.ydk")


def _summary(deck):
    ids = sorted(set(deck["main"] + deck["extra"]))
    actions, cards_with, caps, unmodeled = [], 0, {}, 0
    for cid in ids:
        try:
            acts = AC.card_actions(cid)
        except Exception:
            continue
        if acts:
            cards_with += 1
        actions.extend(acts)
        if any(a.get("unmodeled") for a in acts):
            unmodeled += 1
        for a in acts:
            for e in a.get("E") or ():
                if e.get("k") == "cap":
                    caps[e["cap"]] = caps.get(e["cap"], 0) + 1
    return {"cards": len(ids), "actions": len(actions),
            "cards_with_actions": cards_with, "cap_counts": caps,
            "unmodeled_cards": unmodeled}


def run(budget_nodes=20, max_depth=6):
    t0 = time.time()
    base = P.V2 / "r23" / "decks"
    out = {"schema": "r251_heldout_v1", "decks": {}}
    for fn in DECKS:
        path = base / fn
        if not path.exists():
            out["decks"][fn] = {"error": "missing"}
            continue
        t = time.time()
        deck = P.read_ydk(path)
        try:
            summ = _summary(deck)
        except Exception as exc:
            out["decks"][fn] = {"error": "compile:" + type(exc).__name__
                                + ":" + str(exc)[:100]}
            continue
        hand = list(deck["main"][:5])
        try:
            res = FW.search(deck, hand, budget_nodes=budget_nodes,
                            max_depth=max_depth)
            b = res["best"] or {}
            fwd = {
                "hand": hand,
                "states_explored": res["states_explored"],
                "frontier_remaining": res["frontier_remaining"],
                "budget_exhausted": res["budget_exhausted"],
                "best_profile": {k: v for k, v in
                                 (b.get("profile") or {}).items() if v},
                "status": ST.status_from_search(res, goal=None, mode="M3"),
            }
        except Exception as exc:
            fwd = {"error": "search:" + type(exc).__name__ + ":"
                   + str(exc)[:120]}
        out["decks"][fn] = {**summ, "forward": fwd,
                            "elapsed_s": round(time.time() - t, 2)}
    out["elapsed_s"] = round(time.time() - t0, 2)
    out["note"] = ("decks under experiments/circular_v2/r23/decks were not "
                   "used in R251 algorithm design; first 5 main-deck cards "
                   "serve as deterministic smoke hands")
    return out
