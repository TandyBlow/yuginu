"""Resource-conflict analysis for a five-card hand (15 conflict types)."""
from experiments.circular_v2.r23 import actions as AC
from experiments.circular_v2.r23 import identity as ID
from experiments.circular_v2.r231.patch_locks import _normal_slots

from . import action_model as AM
from . import conflicts_basic as CB
from . import conflicts_cost as CC
from . import solver as SV
from .conflicts_base import (TYPES, ae, by_type, conflict, starter_like)


def analyze(state, solver=None, depth=2, budget=80):
    sv = solver or SV.Solver(choice_cap=1)
    acts, seen = [], set()
    for a in AC.enumerate_actions(state):
        k = (a.get("type"), int(a.get("cid") or 0),
             (a.get("eff") or {}).get("eid"), a.get("zone"),
             a.get("inst_uid"), tuple(a.get("uids") or ()))
        if k in seen:
            continue
        seen.add(k)
        acts.append(a)
    specs = [(a, AM.describe(state, a)) for a in acts]
    starters = [(a, s) for a, s in specs if starter_like(a, s)]
    out = []
    out += CB.slot_conflicts(state, starters)
    out += CB.hopt_conflicts(specs)
    out += CB.target_conflicts(state, specs, starters)
    out += CB.board_conflicts(state, specs, starters)
    out += CC.lock_conflicts(specs, starters)
    out += CC.cost_conflicts(state, specs)
    out += CC.order_conflicts(state, specs, sv)
    seen, uniq = set(), []
    for c in out:
        k = (c["type"], str(c["actions"]), str(c["contested_resource"]))
        if k in seen:
            continue
        seen.add(k)
        uniq.append(c)
    return {"conflicts": uniq, "by_type": by_type(uniq),
            "n_initial_actions": len(acts), "n_starters": len(starters),
            "normal_slots": _normal_slots(state),
            "hand": [{"uid": x["uid"], "cid": x["cid"],
                      "name": ID.name(x["cid"])} for x in state.hand]}


def hand_conflicts(deck, hand, opts=None, solver=None):
    from . import model as MD
    st = MD.build_state(deck, hand, opts)
    return analyze(st, solver=solver)
