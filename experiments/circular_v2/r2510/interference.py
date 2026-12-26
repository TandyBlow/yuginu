"""One-interruption engine probes with real handtraps (R25.10 P11-J)."""
from experiments.circular_v2.r251 import cards as C

from . import engine_verify as EV
from .interference_replay import _repair
from .interference_tools import (TRAP_NAMES, _cost_filter, _fusion_zones, _opp,
                                 _replay, _zlist, _zones_state, trap_ids)


def ash_resilience(pool, route, backup_cid=96576187):
    ash = trap_ids().get("ash")
    base = EV.bind_slots(pool, route, filler_variant=0)
    if not base.get("ok"):
        return {"ok": False, "error": base}
    orig_steps = EV.steps_to_engine(route, base)
    checks = EV.final_checks(route)
    deck = {"main": base["main"], "extra": base["extra"]}
    hand = list(base["hand"])
    oh, od = _opp(ash, pool, deck["main"])
    without = _replay(deck, hand, orig_steps, checks, trap_cid=ash,
                      opp_hand=oh, opp_deck=od)
    slot_cids = {int(s["cid"]) for s in base["bindings"]}
    idx = next((j for j, c in enumerate(hand) if c not in slot_cids), None)
    hand2 = list(hand)
    if idx is not None and int(backup_cid) not in hand2:
        hand2[idx] = int(backup_cid)
    steps2 = _repair(pool, route, base, ash, hand_override=hand2)
    with_b = _replay(deck, hand2, steps2, checks, trap_cid=ash,
                     opp_hand=oh, opp_deck=od)
    return {
        "route_id": route["route_id"], "trap": "ash", "ash_cid": ash,
        "opening_without_backup": hand,
        "without_backup": {k: without[k] for k in
                           ("ok", "executed", "checks", "mismatch",
                            "injection", "unclosed_steps")},
        "opening_with_backup": hand2,
        "backup_cid": int(backup_cid), "backup_name": C.name(int(backup_cid)),
        "repaired_steps": steps2,
        "with_backup": {k: with_b[k] for k in
                        ("ok", "executed", "checks", "mismatch",
                         "injection", "zones", "unclosed_steps")},
        "resilience_gain": bool(with_b["ok"] and not without["ok"]),
    }


def probe_route(pool, route, keys=None, max_prompts=360):
    binding = EV.bind_slots(pool, route, filler_variant=0)
    if not binding.get("ok"):
        return {"route_id": route["route_id"], "ok": False,
                "error": binding}
    checks = EV.final_checks(route)
    steps = EV.steps_to_engine(route, binding)
    deck = {"main": binding["main"], "extra": binding["extra"]}
    hand = list(binding["hand"])
    ids = trap_ids()
    oh, od = _opp(max(ids.values()), pool, deck["main"])
    rows = []
    for key in (keys or ids.keys()):
        tid = ids.get(key)
        if not tid:
            continue
        oh2, od2 = _opp(tid, pool, deck["main"])
        r = _replay(deck, hand, steps, checks, trap_cid=tid,
                    max_prompts=max_prompts, opp_hand=oh2, opp_deck=od2)
        rows.append({
            "trap": key, "name": TRAP_NAMES.get(key), "cid": tid,
            "injected": bool(r["injection"]["injected"]),
            "window": r["injection"]["prompt"],
            "window_label": r["injection"]["label"],
            "ok": r["ok"], "executed": r["executed"],
            "checks": r["checks"], "mismatch": r["mismatch"],
            "unclosed_steps": r["unclosed_steps"],
            "final_field": ((r.get("zones") or {}).get("0") or {}).get(
                "mzone")})
    return {"route_id": route["route_id"], "trap_catalog": ids,
            "probes": rows,
            "summary": {
                "n_probes": len(rows),
                "injected": sum(1 for x in rows if x["injected"]),
                "survived": sum(1 for x in rows if x["injected"] and x["ok"]),
                "stopped": sum(1 for x in rows
                               if x["injected"] and not x["ok"]),
                "no_window": sum(1 for x in rows if not x["injected"])}}


def run(pool, verified_routes, backup_cid=96576187, probe_top=1):
    out = {"routes": [], "resilience": []}
    for r in verified_routes[:probe_top]:
        out["routes"].append(probe_route(pool, r))
        out["resilience"].append(ash_resilience(pool, r, backup_cid))
    return out
