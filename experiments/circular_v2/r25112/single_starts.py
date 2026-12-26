"""P0 single-component starts with/without normal summon, both modes."""
import json

from experiments.circular_v2.r25112 import capabilities as CAPS
from experiments.circular_v2.r25112 import constants as K
from experiments.circular_v2.r25112 import engine_probe_lib as EL
from experiments.circular_v2.r25112 import paths as P
from experiments.circular_v2.r25112 import route_lib as RL
from experiments.circular_v2.r25112 import runtime as RT
from experiments.circular_v2.r25112 import templates as TP

TARGET_CAPS = ("effective_terminal_any", "caesar_2mat",
               "desirae_equip_seq", "desirae_negate_two",
               "rextremende_immune", "expand", "two_lvl6_fiends")


def _hv(i):
    v = [0] * K.N
    v[i] = 1
    return tuple(v)


def _verified_map():
    p = P.OUT / "engine_verified_routes.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def _cached(i, mode):
    hv = _hv(i)
    p = RL.hand_file(mode, hv, "main", "A")
    d = json.loads(p.read_text(encoding="utf-8"))
    vs = (_verified_map().get("%s|loose|main|A" % mode) or {}).get(
        K.hand_key(hv)) or {}
    caps = sorted(d.get("cap_union") or [])
    return {"hvec": list(hv), "normal_allowed": True,
            "status": d.get("status"), "n_states": d.get("n_states"),
            "caps": caps,
            "verified_caps": sorted(c for c, v in vs.items() if v.get("ok")),
            "evidence_route_ids": {
                c: r.get("route_id")
                for c, r in ((d.get("evidence") or {}).get("loose") or {})
                .items() if c in TARGET_CAPS},
            "present_targets": {c: c in caps for c in TARGET_CAPS}}


def _solve_ns(i, mode):
    from experiments.circular_v2.r25101 import formal_patch as FP
    FP.patch_formal()
    from experiments.circular_v2.r25102 import hand_search as HS
    from experiments.circular_v2.r25102 import engine_hand as EH
    hv = _hv(i)
    pool = RT.get_pool()
    fill = RT.fillers(pool, "A")
    hand = RT.make_hand(hv, fill)
    deck = RT.build_deck(pool, (3, 3, 3, 3), fill, "loose")
    opts = RT.opts_for(deck, mode, no_normal_summon=True)

    def goal(st, pool_, o):
        return "effective_terminal_any" in CAPS.evaluate(pool_, st, o)
    res = HS.solve_hand(
        pool, deck, hand, opts=opts, max_depth=14, max_expansions=2500,
        time_limit=25.0, max_states=8000, route_cap=0,
        compute_capabilities="none", return_states=True, goal=goal,
        experiment="r25112:p0_ns")
    states = res.get("_states") or []
    caps = set()
    best = {}
    for st in states:
        cs = set(CAPS.evaluate(pool, st, opts))
        caps |= cs
        depth = len(st.get("steps") or ())
        for c in cs:
            if c in TARGET_CAPS and (c not in best or
                                     depth < len(best[c].get("steps") or ())):
                best[c] = st
    verified = {}
    for c, st in best.items():
        route = TP.route_of(pool, st, hand, deck, caps=CAPS.evaluate(pool, st, opts))
        v = EH.verify_route(deck, hand, route)
        ch = v.get("chosen") or {}
        verified[c] = {"ok": bool(v.get("ok")),
                       "route_id": route.get("route_id"),
                       "executed": ch.get("executed"),
                       "zones_match_model": ch.get("zones_match_model"),
                       "mismatch": ch.get("mismatch")}
    return {"hvec": list(hv), "normal_allowed": False,
            "status": res.get("status"), "goal_met": res.get("goal_met"),
            "n_states": len(states), "caps": sorted(caps),
            "present_targets": {c: c in caps for c in TARGET_CAPS},
            "verified": verified}


def run():
    P.utf8_stdio()
    P.ensure()
    out = {}
    for i, cid in enumerate(K.COMPONENTS):
        for mode in K.MODES:
            key = "%s|%s" % (K.LABELS[i], mode)
            out[key] = {
                "with_normal_allowed": _cached(i, mode),
                "without_normal_summon": _solve_ns(i, mode)}
            print("P0", key,
                  "allowed_term",
                  out[key]["with_normal_allowed"]["present_targets"].get(
                      "effective_terminal_any"),
                  "no_ns_term",
                  out[key]["without_normal_summon"]["present_targets"].get(
                      "effective_terminal_any"), flush=True)
    return EL.write_probe("p0_single_starts.json", out)


if __name__ == "__main__":
    run()
