"""Targetless terminal auto-discovery: A forward, B reverse demand, C joint."""
import heapq
import time

from . import discover_constraints as DC
from . import discover_score as SC
from . import discover_state as S


def _children(s, score_fn, allow_extra=True, protect=()):
    out = []
    for a in S.play_actions(s):
        st = S.apply_play(s, a)
        cid = a["cid"]
        out.append({"type": a["type"], "target": cid, "state": st,
                    "score": score_fn(cid, s) + 2, "assume": []})
    for a in S.access_actions(s, score_fn, limit=12):
        out.append({"type": a["type"], "target": a["target"],
                    "state": a["state"],
                    "score": score_fn(a["target"], s) + 1,
                    "assume": a.get("assume") or []})
    if allow_extra:
        out.extend(SC.generic_extra_actions(s, score_fn, protect=protect))
    out.sort(key=lambda x: (-x["score"], x.get("target", 0)))
    return out[:6]


def _key(ev):
    return (ev["provider_coverage"], ev["field_impedance"], ev["ready_impedance"],
            ev["hand_interference"], ev["direct_win_units"],
            ev["field_negate"] + ev["field_removal"], -ev["depth"])


def _priority(st, providers, depth):
    ev = S.evaluate(st, providers)
    return (-(ev["provider_coverage"] * 10 + ev["field_impedance"] * 5
              + ev["ready_impedance"] * 2 - depth * 0.05))


def forward_search(deck, hand, providers, mode, target_units=6,
                   budget=100, max_depth=16, allow_extra=True):
    t0 = time.perf_counter()
    start = S.init_state(deck, hand)
    score_fn = SC.provider_score(providers) if providers else SC.generic_score
    best_state, best_ev = start, S.evaluate(start, providers)
    seen = {S.sig(start)}
    heap, seq = [(_priority(start, providers, 0), 0, start, 0)], 0
    nodes, skipped, truncated, reached, max_d = 1, 0, False, False, 0
    constraint_ev = None
    while heap and nodes < budget:
        _, _, st, depth = heapq.heappop(heap)
        max_d = max(max_d, depth)
        if depth >= max_depth:
            continue
        for ch in _children(st, score_fn, allow_extra,
                            protect=providers if providers and mode in (
                                "B", "C") else ()):
            child = ch["state"]
            sg = S.sig(child)
            if sg in seen:
                skipped += 1
                continue
            seen.add(sg)
            nodes += 1
            ev = S.evaluate(child, providers)
            if _key(ev) > _key(best_ev):
                best_state, best_ev = child, ev
            if providers:
                if mode == "C" and ev["provider_coverage"] >= len(providers):
                    ce = DC.assess(child)
                    constraint_ev = ce
                    if ce["co_usable"] >= min(target_units,
                                              ce["independent_effect_units"]):
                        best_state, best_ev, reached = child, ev, True
                        break
                elif mode == "B" and ev["provider_coverage"] >= len(providers) \
                        and ev["field_impedance"] >= 1:
                    best_state, best_ev, reached = child, ev, True
                    break
            if nodes >= budget:
                truncated = True
                break
            seq += 1
            heapq.heappush(heap, (_priority(child, providers, depth + 1),
                                  seq, child, depth + 1))
        if reached:
            break
    if constraint_ev is None and best_ev["field_impedance"] > 0:
        constraint_ev = DC.assess(best_state)
    return {
        "mode": mode, "providers": list(providers), "reached": reached,
        "nodes": nodes, "duplicates": skipped, "budget_exhausted": truncated,
        "depth_exhausted": (not reached) and (max_d >= max_depth),
        "best": best_ev, "constraints": constraint_ev,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }


def discover(deck, hand, target_units=6, budget=100, modes=("A", "B", "C")):
    out = {"schema": "r25_discover_v1", "hand": list(hand),
           "target_units": target_units, "budget": budget, "modes": {}}
    provs = SC.demand_cards(deck, hand, target_units)
    for mode in modes:
        p = [] if mode == "A" else provs
        out["modes"][mode] = forward_search(
            deck, hand, p, mode, target_units=target_units, budget=budget)
    return out
