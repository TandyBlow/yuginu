"""Corrected forward search over the R25.1 action model.

Heuristic ordering affects exploration order only; goal satisfaction,
terminal profiles, and completeness are reported separately.
"""
import heapq
from collections import Counter

from . import actions as AC
from . import apply as AP
from . import bindings as B
from . import caps_state as CS
from . import cards as C
from . import procedural as PR
from . import rule_summons as RS
from . import state as ST


def _hand_actions(s):
    out = []
    seen = set()
    for cid in sorted(s["hand"]):
        if cid in seen:
            continue
        seen.add(cid)
        for a in AC.card_actions(cid):
            zones = [z for p in a.get("P") or () if p.get("k") == "self_zone"
                     for z in p.get("zones") or ()]
            if a["kind"] == "hand_self_summon" and ST.in_zone(s, cid, "HAND"):
                out.append((a, None))
            elif "HAND" in zones and a["kind"] in ("activate", "ignition",
                                                   "quick"):
                out.append((a, None))
    return out


def _zone_actions(s):
    out = []
    for z, key in (("MZONE", "mzone"), ("SZONE", "szone"),
                   ("GRAVE", "grave")):
        cids = [x["cid"] for x in s[key]] if key in ("mzone", "szone") \
            else list(s["grave"])
        for cid in sorted(set(cids)):
            for a in AC.card_actions(cid):
                zones = [zz for p in a.get("P") or () if p.get("k") == "self_zone"
                         for zz in p.get("zones") or ()]
                if z in zones and a["kind"] != "hand_self_summon":
                    out.append((a, None))
    return out


def _action_children(s, optimistic=False, limit=16):
    cands = []
    for a, _ in _hand_actions(s) + _zone_actions(s):
        bs, _ = B.enumerate_bindings(s, a, optimistic=optimistic, limit=2)
        if not bs:
            continue
        if PR.handler_for(a):
            outs = PR.outcomes(s, a)
            for oc in outs[:4]:
                for b in bs[:1]:
                    ns, _ = AP.apply(s, a, b, choices={"outcome": oc})
                    if ns is not None:
                        ns["steps"][-1]["outcome"] = oc
                        cands.append(ns)
            continue
        for b in bs[:2]:
            ns, _ = AP.apply(s, a, b)
            if ns is not None:
                cands.append(ns)
    for cid in sorted(s["hand"]):
        if C.is_monster(cid) and not C.is_extra(cid):
            ns = RS.normal_summon(s, cid)
            if ns is not None:
                cands.append(ns)
        if C.is_spell(cid) or C.is_trap(cid):
            ns = RS.set_card(s, cid)
            if ns is not None:
                cands.append(ns)
    for mv in RS.rule_summons(s, limit=4):
        ns = RS.apply_extra_summon(s, mv)
        if ns is not None:
            cands.append(ns)
    return cands


def _priority(s):
    # search-order heuristic only; never used as tactical value or success test
    prof = CS.state_profile(s)
    strong = (prof.get("negate", 0) + prof.get("removal", 0) +
              prof.get("discard", 0) + prof.get("erase", 0) +
              prof.get("grave_banish", 0))
    weak = prof.get("lock", 0) + prof.get("protection", 0)
    return (prof.get("impedance", 0) * 50 + strong * 10 + weak * 0.5 +
            len(s["mzone"]) * 2 + len(s["grave"]) * 0.25 -
            0.1 * len(s["steps"]))


def search(deck, hand, budget_nodes=200, max_depth=8, opp=None,
           goal=None, optimistic=False, order="heuristic", seed_state=None,
           include_rule_summons=True):
    s0 = seed_state or ST.new_state(deck, hand, opp=opp)
    visited = {}
    heap = [(-_priority(s0) if order == "heuristic" else 0, 0, 0, s0)]
    counter = 1
    expanded = 0
    truncated = 0
    terminals = []
    profiles = []
    while heap and expanded < budget_nodes:
        _, depth, _, s = heapq.heappop(heap)
        sig = ST.sig(s)
        if sig in visited:
            continue
        visited[sig] = depth
        expanded += 1
        prof = CS.state_profile(s, optimistic=optimistic)
        profiles.append(prof)
        terminals.append({"steps": list(s["steps"]), "depth": depth,
                          "mzone": [x["cid"] for x in s["mzone"]],
                          "szone": [x["cid"] for x in s["szone"]],
                          "grave": dict(s["grave"]), "hand": dict(s["hand"]),
                          "profile": prof,
                          "optimistic": CS.state_profile(s, optimistic=True),
                          "sig": sig})
        if depth >= max_depth:
            continue
        children = _action_children(s, optimistic=optimistic)
        if not children:
            continue
        if order == "heuristic":
            children.sort(key=_priority, reverse=True)
        for ch in children[:12]:
            ch["steps"] = list(ch["steps"])
            if ST.sig(ch) in visited:
                continue
            d = depth + 1
            key = -_priority(ch) if order == "heuristic" else d
            heapq.heappush(heap, (key, d, counter, ch))
            counter += 1
    budget_exhausted = bool(heap) and expanded >= budget_nodes
    best = max(terminals, key=lambda t: (t["profile"].get("impedance", 0),
                                         t["profile"].get("removal", 0),
                                         t["profile"].get("discard", 0),
                                         t["profile"].get("negate", 0),
                                         len(t["steps"])), default=None)
    goal_met = any(CS.meets(t["profile"], goal) for t in terminals) \
        if goal else None
    return {
        "states_explored": expanded,
        "states_generated": len(visited),
        "budget_nodes": budget_nodes,
        "budget_exhausted": budget_exhausted,
        "frontier_remaining": len(heap),
        "max_depth": max_depth,
        "goal": goal,
        "goal_met": goal_met,
        "best": best,
        "terminals": terminals if len(terminals) <= 40 else
        sorted(terminals, key=lambda t: -t["profile"].get("impedance", 0))[:40],
        "terminal_count": len(terminals),
    }


def profile_key(p, keys=("impedance", "negate", "removal", "erase",
                         "grave_banish", "discard", "lock", "protection",
                         "recovery", "direct_win")):
    return tuple(p.get(k, 0) for k in keys)
