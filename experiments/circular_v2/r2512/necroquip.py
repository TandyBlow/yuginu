"""P1 solver variants: targeted/autonomous Necroquip discovery + value."""
import math

from experiments.circular_v2.r25102 import engine_hand as EH
from experiments.circular_v2.r25102 import hand_search as HS
from experiments.circular_v2.r25112 import templates as TP12
from experiments.circular_v2.r2512 import caps as CAP2
from experiments.circular_v2.r2512 import constants as K
from experiments.circular_v2.r2512 import paths as P
from experiments.circular_v2.r2512 import runtime as RT

STARTER = 5230799
SOULKIUS = 72328962


def _run(deck, hand, forbid_necro=False, mode="strict"):
    pool = RT.get_pool()
    extra = [c for c in deck["extra"] if not (forbid_necro and
                                            int(c) == K.NECROQUIP)]
    d2 = dict(deck, extra=extra)
    opts = RT.opts_for(d2, mode)
    if forbid_necro:
        opts["forbid_use"] = [{"cid": K.NECROQUIP, "zone": "any",
                               "eid": None}]
    res_t = HS.solve_hand(
        pool, d2, hand, opts=opts, max_depth=16, max_expansions=6000,
        time_limit=45.0, max_states=14000, route_cap=0,
        goal=HS.goal_zone_has("field", K.CAESAR),
        experiment="r2512:nec_target", compute_capabilities="none",
        return_states=True)
    res_a = HS.solve_hand(
        pool, d2, hand, opts=opts, max_depth=16, max_expansions=6000,
        time_limit=45.0, max_states=14000, route_cap=0,
        experiment="r2512:nec_auto", compute_capabilities="none",
        return_states=True)

    def pick(res, normal_unused_only=False):
        best, caps = None, []
        for st in res.get("_states") or []:
            cs = CAP2.evaluate(pool, st, opts)
            if "necroquip_caesar" in cs or (
                    forbid_necro and "caesar_2mat" in cs):
                if normal_unused_only and st.get("normal_used"):
                    continue
                if best is None or len(st.get("steps") or []) < len(
                        best.get("steps") or []):
                    best, caps = st, cs
        return best, caps

    def describe(st, cs):
        route = TP12.route_of(pool, st, hand, d2, caps=sorted(cs))
        v = EH.verify_route(d2, hand, route)
        return {
            "route_id": route["route_id"],
            "steps": [(s.get("op"), s.get("card") or s.get("target"),
                       s.get("materials")) for s in route["steps"]],
            "normal_used": bool(st.get("normal_used")),
            "caps": sorted(c for c in cs if "necro" in c or
                           "terminal" in c or "caesar" in c),
            "engine_ok": bool(v.get("ok")),
            "engine_mismatch": (v.get("chosen") or {}).get("mismatch"),
            "engine_zones": (v.get("chosen") or {}).get(
                "zones_match_model"),
            "engine_diffs": (v.get("chosen") or {}).get("zone_diffs"),
            "engine_core_errors": (v.get("chosen") or {}).get(
                "core_errors")}

    out = {"status_auto": res_a.get("status"),
           "status_target": res_t.get("status"),
           "n_states": len(res_a.get("_states") or []),
           "target_goal_met": bool(res_t.get("goal_met"))}
    for tag, res in (("targeted", res_t), ("autonomous", res_a)):
        st, cs = pick(res)
        out[tag] = {"found": st is not None}
        if st is not None:
            out[tag].update(describe(st, cs))
    st_np, cs_np = pick(res_a, True)
    out["autonomous_normal_preserved"] = {"found": st_np is not None}
    if st_np is not None:
        out["autonomous_normal_preserved"].update(describe(st_np, cs_np))
    return out


def scenarios():
    fill_extra = list(K.EXTRA_FS_NEC)
    out = {}
    # 1) one Engraver in deck, starter normal summoned
    d = RT.build_legal_deck({STARTER: 3, K.COMPONENTS[0]: 1}, fill_extra)
    out["engine_1_engraver_deck"] = _run(d, RT.hand_with([STARTER]))
    # 2) one Engraver + one Tract in deck, starter in hand
    d = RT.build_legal_deck({STARTER: 3, K.COMPONENTS[0]: 1,
                             K.COMPONENTS[1]: 1}, fill_extra)
    out["engraver_plus_tract_starter_hand"] = _run(
        d, RT.hand_with([STARTER]))
    # 3) Engraver already in hand (no Engraver left in deck)
    d = RT.build_legal_deck({STARTER: 3, K.COMPONENTS[0]: 1}, fill_extra)
    out["engraver_in_hand"] = _run(d, RT.hand_with([STARTER, K.COMPONENTS[0]]))
    # 4) starting LIGHT Fiend special summoned (Tract discards Lurrie)
    d = RT.build_legal_deck({K.COMPONENTS[1]: 1, K.COMPONENTS[2]: 2,
                             K.COMPONENTS[0]: 1}, fill_extra)
    out["starter_special_summon"] = _run(
        d, RT.hand_with([K.COMPONENTS[1], K.COMPONENTS[2]]))
    # 5) starting monster has GY benefit (Solkius discard + self-revive)
    d = RT.build_legal_deck({K.COMPONENTS[1]: 1, SOULKIUS: 1,
                             K.COMPONENTS[0]: 1}, fill_extra)
    out["starter_grave_benefit"] = _run(
        d, RT.hand_with([K.COMPONENTS[1], SOULKIUS]), mode="cost_only")
    # 6) Necroquip forbidden / absent from extra
    d = RT.build_legal_deck({STARTER: 3, K.COMPONENTS[0]: 1}, fill_extra)
    out["necroquip_forbidden"] = _run(d, RT.hand_with([STARTER]),
                                      forbid_necro=True)
    return out


def value_model():
    """Exact opening probability of Necroquip route vs extra without it."""
    from experiments.circular_v2.r25112 import handspace as HS12
    C40_5 = HS12.C40_5
    rows = []
    for s in range(4):
        e = 1
        p_starter = 1.0 - math.comb(40 - s, 5) / C40_5 if 40 - s >= 5 else 1.0
        rows.append({"starter_copies": s, "engraver_copies": e,
                     "P_with_necroquip": round(p_starter, 6),
                     "P_without_necroquip": 0.0})
    return {"rows": rows,
            "note": "hand 5 from 40 = s starters + 1 Engraver + fillers; "
                    "route also works when Engraver is drawn (hand) because "
                    "Requiem e1 summons from hand or deck"}


def run():
    P.utf8_stdio()
    P.ensure()
    doc = {"scenarios": scenarios(), "value_model": value_model()}
    P.write_json("necroquip_solver.json", doc)
    return doc


if __name__ == "__main__":
    run()
