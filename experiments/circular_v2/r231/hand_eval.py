"""State builder and exploration helpers for arbitrary hand analysis."""
from pathlib import Path

from experiments.circular_v2.r23 import state as ST

from . import contexts_v2 as CTX
from . import decks as DK
from . import explore_v2 as EX
from . import patches
from . import paths
from . import role_v2 as R
from . import static_roles as SR


def load_deck(deck):
    if isinstance(deck, dict):
        return deck
    if isinstance(deck, str):
        p = Path(deck)
        if p.exists():
            d = DK.parse_ydk(p)
            d["name"] = p.stem
            d["path"] = str(p)
            return d
        if deck in paths.all_deck_names():
            return DK.load_deck(deck)
        raise FileNotFoundError(deck)
    raise TypeError("deck must be name, YDK path or dict")


def build_state(deck, hand, state=None):
    patches.install()
    state = state or {}
    st = CTX._base(deck, [int(x) for x in hand])
    for cid in state.get("grave") or ():
        CTX._put_grave(st, int(cid))
    for cid in state.get("field") or ():
        CTX._put_field(st, int(cid))
    for cid in state.get("banished") or state.get("removed") or ():
        CTX._put_removed(st, int(cid))
    if state.get("opp_field"):
        for cid in state.get("opp_field") or ():
            st.opp["mzone"].append(st.new_inst(int(cid), prov="opp_initial",
                                               faceup=True))
    st.normal_used = int(state.get("normal_used") or 0)
    st.extra_normal = int(state.get("extra_normal") or 0)
    for hk in state.get("used_hopt") or ():
        st.hopt.add(str(hk))
    for lk in state.get("locks") or ():
        kind = lk if isinstance(lk, str) else lk.get("kind")
        if kind:
            st.locks.append({"kind": kind, "fn": None, "resolved_on_action":
                             True, "turn": True})
    return st


def _drop_one(hand, card):
    out = list(hand)
    if card is not None and int(card) in [int(x) for x in out]:
        out.remove(int(card))
    return out


def evaluate(deck, hand, state=None, card=None, depth=3, budget=150,
             choice_cap=2):
    deck = load_deck(deck)
    st = build_state(deck, hand, state)
    res = EX.explore(st, depth=depth, budget=budget, choice_cap=choice_cap)
    base = build_state(deck, _drop_one(hand, card), state) if card is not None \
        else None
    bres = EX.explore(base, depth=depth, budget=budget,
                      choice_cap=choice_cap) if base is not None else None
    best = R._best(res, int(card), bres) if (card is not None and bres) \
        else None
    recs = res.get("records") or ()
    top = max(recs, key=lambda r: (r["capability"]["cap_count"],
                                   r["depth"]), default=None)
    return {
        "deck": deck.get("name"), "hand": list(hand),
        "effective": bool(res.get("effective")),
        "max_cap": res.get("max_effective"),
        "nodes": res.get("nodes"), "states": res.get("states"),
        "budget_exhausted": res.get("budget_exhausted"),
        "depth_exhausted": res.get("depth_exhausted"),
        "top_trace": top["trace"] if top else None,
        "top_capability": top["capability"] if top else None,
        "card_best": {
            "improves": best.get("_improves") if best else False,
            "gain": best.get("_gain") if best else 0,
            "new_items": best.get("_new_items") if best else 0,
            "trace": best.get("trace") if best else None,
        } if card is not None else None,
        "baseline_effective": bool(bres.get("effective")) if bres else None,
        "card_used": bool(best and best.get("_improves")),
    }


def conflicts(deck, hand, state=None):
    deck = load_deck(deck)
    state = state or {}
    out = {"duplicate_cards": [], "hopt_duplicates": [],
           "normal_summon_contention": [], "active_locks": list(
               state.get("locks") or ()), "same_name": []}
    counts = {}
    for cid in hand:
        counts[int(cid)] = counts.get(int(cid), 0) + 1
    for cid, n in counts.items():
        if n > 1:
            info = SR.static_info(cid, deck)
            out["duplicate_cards"].append({"cid": cid, "count": n,
                                           "hopt": info["hopt_keys"]})
            if info["hopt_keys"]:
                out["hopt_duplicates"].append({"cid": cid, "count": n,
                                               "keys": info["hopt_keys"]})
    normal_cands = []
    for cid in sorted(counts):
        info = SR.static_info(cid, deck)
        if info["normal_summonable"]:
            normal_cands.append(cid)
    if len(normal_cands) > 1 and not int(state.get("normal_used") or 0):
        out["normal_summon_contention"] = normal_cands
    return out
